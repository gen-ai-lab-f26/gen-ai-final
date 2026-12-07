#!/usr/bin/env python3
"""Run offline or live AI-edit evaluations through the application's edit UI."""

from __future__ import annotations

import argparse
import copy
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
FIXTURE_DIR = EVALS / "fixtures"
BASE_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT_MS = 135_000

sys.path.insert(0, str(ROOT))
import server  # noqa: E402

from checks import run_checks  # noqa: E402


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def load_dotenv_values(path: Path) -> dict[str, str]:
    values = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[name] = value
    return values


def materialize_fixture(data: dict[str, Any]) -> dict[str, Any]:
    dancers = [
        {"id": f"d{index + 1}", "name": name, "color": "grey"}
        for index, name in enumerate(data["dancers"])
    ]
    positions = {
        f"d{index + 1}": {"x": point[0], "y": point[1]}
        for index, point in enumerate(data["formation"]["positions"])
    }
    return {
        "performanceName": f"Eval: {data['name']}",
        "stage": copy.deepcopy(data["stage"]),
        "settings": copy.deepcopy(data["settings"]),
        "dancers": dancers,
        "formations": [
            {
                "name": data["formation"]["name"],
                "startSec": 0,
                "holdSec": 4,
                "transitionSec": 2,
                "positions": positions,
            }
        ],
    }


def read_cases(only: Optional[str]) -> list[dict[str, Any]]:
    cases = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
    if not only:
        return cases
    selected = [case_id.strip() for case_id in only.split(",") if case_id.strip()]
    known = {case["id"] for case in cases}
    unknown = sorted(set(selected) - known)
    if unknown:
        raise ValueError(f"Unknown case id(s): {', '.join(unknown)}.")
    return [case for case in cases if case["id"] in set(selected)]


def load_fixture(name: str) -> dict[str, Any]:
    path = FIXTURE_DIR / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"Unknown fixture: {name}.")
    return materialize_fixture(json.loads(path.read_text(encoding="utf-8")))


def snapshot(page, selected_formation=False):
    return page.evaluate(
        """(selected) => {
          const source = window.stageBlockingState;
          const copy = JSON.parse(JSON.stringify(source));
          if (selected) {
            const currentIndex = source.formations.indexOf(window.getCurrentFormation());
            if (currentIndex > 0) {
              const [current] = copy.formations.splice(currentIndex, 1);
              copy.formations.unshift(current);
            }
          }
          return copy;
        }""",
        selected_formation,
    )


def install_state(page, state):
    page.evaluate(
        """(state) => {
          window.FormationGeometry.replaceStateSnapshot(
            window.stageBlockingState, state
          );
          window.updateFormationControls();
          window.updateControls();
        }""",
        state,
    )


def validate_offline_payload(payload, reply):
    try:
        state, formation_index, instruction, _layout = server.validate_edit_request(payload)
        selected_ids = set(payload.get("selectedDancerIds", []))
        selected_names = [
            dancer["name"] for dancer in state["dancers"] if dancer["id"] in selected_ids
        ]
        if "revisionFeedback" in payload:
            server.validate_revision_feedback(
                payload["revisionFeedback"],
                state,
                formation_index,
                instruction,
                selected_names,
            )
        server.validate_model_edit(
            reply,
            state,
            formation_index,
            instruction,
            selected_dancer_names=selected_names,
        )
        return None
    except (server.EditRequestError, server.ModelResponseError) as error:
        return str(error)


def classify_outcome(body, status, expected=None):
    if expected:
        return expected
    explanation = body.get("explanation") or body.get("message") or body.get("error") or ""
    text = str(explanation).lower()
    if status >= 400:
        if any(word in text for word in ("ambiguous", "duplicate", "which jo", "which dancer")):
            return "clarification"
        return "rejected"
    if "?" in str(explanation):
        return "clarification"
    if any(word in text for word in ("can't", "cannot", "won't", "refuse")):
        return "refusal"
    return "accepted"


def response_message(body):
    for key in ("explanation", "message", "error", "question"):
        value = body.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def extract_cost(body):
    candidates = [
        body.get("cost"),
        body.get("total_cost"),
        (body.get("usage") or {}).get("cost"),
        (body.get("metadata") or {}).get("cost"),
    ]
    for value in candidates:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def extract_usage(body):
    usage = body.get("usage")
    if not isinstance(usage, dict):
        return None
    fields = ("cost", "prompt_tokens", "completion_tokens", "total_tokens")
    recorded = {
        key: value
        for key, value in usage.items()
        if key in fields
        and isinstance(value, (int, float))
        and not isinstance(value, bool)
    }
    return recorded or None


def prepare_offline_route(page, replies):
    def handler(route):
        request = route.request
        if request.url.endswith("/api/edit/audit"):
            route.fulfill(status=200, json={"ok": True})
            return
        try:
            payload = request.post_data_json
            case_id = page.evaluate("window.__evalCaseId")
            configured_reply = replies[case_id]
            sequence = configured_reply.get("steps", [configured_reply])
            step_index = page.evaluate("window.__evalRequestCount || 0")
            reply = copy.deepcopy(sequence[min(step_index, len(sequence) - 1)])
            page.evaluate(
                "(count) => { window.__evalRequestCount = count + 1; }",
                step_index,
            )
            page.evaluate(
                "(ops) => { window.__evalRawOps = ops; }",
                reply.get("ops"),
            )
            validation_error = validate_offline_payload(payload, reply)
            expected = reply.get("outcome")
            if validation_error:
                body = {
                    "error": reply.get("explanation") or validation_error,
                    "message": reply.get("explanation") or validation_error,
                }
                status = 400
                outcome = expected or "rejected"
            else:
                body = {key: value for key, value in reply.items() if key != "outcome"}
                status = 200
                outcome = expected or "accepted"
            page.evaluate(
                "(value) => { window.__evalResponseOutcome = value; }",
                outcome,
            )
            route.fulfill(status=status, json=body)
        except Exception as error:
            route.fulfill(status=500, json={"error": f"Offline evaluator error: {error}"})

    page.route("**/api/edit**", handler)


def submit_case(page, case, state, already_installed=False):
    if not already_installed:
        install_state(page, state)
    page.evaluate(
        "(caseId) => { window.__evalCaseId = caseId; window.__evalResponseOutcome = null; window.__evalRawOps = null; window.__evalRequestCount = 0; }",
        case["id"],
    )
    page.locator("#ai-edit-instruction").fill(case["prompt"])
    started = time.perf_counter()
    try:
        with page.expect_response(
            lambda response: response.url.endswith("/api/edit"),
            timeout=REQUEST_TIMEOUT_MS,
        ) as response_info:
            page.locator("#ai-edit-form").evaluate("(form) => form.requestSubmit()")
    except PlaywrightTimeoutError:
        latency_ms = (time.perf_counter() - started) * 1000
        message = f"Timed out waiting for /api/edit response after {latency_ms:.1f} ms."
        page.reload(wait_until="load")
        page.wait_for_function("() => Boolean(window.stageBlockingState)")
        return (
            SimpleNamespace(status=0),
            {"error": message},
            None,
            "rejected",
            message,
            latency_ms,
        )
    response = response_info.value
    latency_ms = (time.perf_counter() - started) * 1000
    try:
        body = response.json()
    except Exception:
        body = {"error": f"Server returned HTTP {response.status} with a non-JSON body."}
    page.wait_for_timeout(100)
    message = response_message(body)
    outcome = page.evaluate("window.__evalResponseOutcome")
    if not outcome:
        outcome = classify_outcome(body, response.status)
    raw_ops = body.get("ops")
    if not isinstance(raw_ops, list):
        raw_ops = page.evaluate("window.__evalRawOps")
    return response, body, raw_ops, outcome, message, latency_ms


def run_case(page, case, repeat=1):
    state = load_fixture(case["fixture"])
    runs = []
    for run_number in range(1, repeat + 1):
        before = copy.deepcopy(state)
        install_state(page, before)
        before = snapshot(page)
        response, body, raw_ops, outcome, message, latency_ms = submit_case(
            page, case, before, already_installed=True
        )
        accepted = False
        undo_ok = None
        after = snapshot(page, selected_formation=True)
        if outcome == "accepted" and raw_ops:
            try:
                page.locator("#ai-accept").wait_for(state="visible", timeout=5_000)
                page.locator("#ai-accept").click()
                if page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
                    page.locator("#ai-accept").click()
                accepted = True
                after = snapshot(page, selected_formation=True)
                page.evaluate("window.undoLastAcceptedAIEdit()")
                undo_state = snapshot(page)
                undo_ok = undo_state == before
            except PlaywrightTimeoutError:
                outcome = "rejected"
                message = page.locator("#ai-chat-status").inner_text() or message
                after = snapshot(page)
        failures = run_checks(case, before, after, outcome, message)
        if outcome == "accepted" and not accepted:
            failures.append("accept_undo: accepted ops were not applied through the preview.")
        if accepted and undo_ok is not True:
            failures.append("accept_undo: Undo did not restore the exact starting state.")
        runs.append(
            {
                "run": run_number,
                "outcome": outcome,
                "http_status": response.status,
                "raw_ops": raw_ops,
                "failed_checks": failures,
                "cost": extract_cost(body),
                "usage": extract_usage(body),
                "latency_ms": round(latency_ms, 1),
                "message": message,
                "ui_message": page.locator("#ai-chat-status").inner_text(),
                "accepted": accepted,
                "undo_ok": undo_ok,
            }
        )
    return runs


def start_local_static_server():
    handler = lambda *args, **kwargs: QuietHandler(
        *args, directory=str(ROOT), **kwargs
    )
    web_server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=web_server.serve_forever, daemon=True)
    thread.start()
    return web_server, f"http://127.0.0.1:{web_server.server_port}"


def is_server_ready(url):
    try:
        with urllib.request.urlopen(f"{url}/index.html", timeout=0.4) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, socket.timeout):
        return False


def start_live_server(model):
    values = load_dotenv_values(ROOT / ".env")
    api_key = values.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENROUTER_API_KEY in .env before running --live.")
    if is_server_ready(BASE_URL):
        if model:
            raise RuntimeError(
                "--model cannot override an already-running server; stop it and rerun."
            )
        return None, BASE_URL
    env = os.environ.copy()
    env["OPENROUTER_API_KEY"] = api_key
    if model:
        env["OPENROUTER_MODEL"] = model
    process = subprocess.Popen(
        [sys.executable, "server.py"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if is_server_ready(BASE_URL):
            return process, BASE_URL
        if process.poll() is not None:
            break
        time.sleep(0.25)
    process.terminate()
    process.wait(timeout=5)
    raise RuntimeError("Could not start server.py on 127.0.0.1:8000.")


def format_cost(value):
    return "n/a" if value is None else f"{value:.6g} (reported)"


def format_usage(usage):
    if not usage:
        return "usage unavailable"
    tokens = [
        f"{key}={usage[key]}"
        for key in ("prompt_tokens", "completion_tokens", "total_tokens")
        if key in usage
    ]
    return ", ".join(tokens) or "token counts unavailable"


def report(case_results, mode, timestamp):
    table_rows = []
    offline_passes = sum(
        result["pass"] for result in case_results if mode == "offline"
    )
    live_passes = sum(
        run["pass"] for result in case_results for run in result["runs"]
    ) if mode == "live" else 0
    live_attempts = sum(len(result["runs"]) for result in case_results) if mode == "live" else 0
    known_costs = [
        run["cost"]
        for result in case_results
        for run in result["runs"]
        if run["cost"] is not None
    ]
    total_cost = sum(known_costs) if known_costs else None
    for result in case_results:
        case = result["case"]
        if mode == "offline":
            offline_status = "PASS" if result["pass"] else "FAIL"
            live_status = "—"
        else:
            offline_status = "—"
            passes = sum(run["pass"] for run in result["runs"])
            live_status = f"{passes}/{len(result['runs'])}"
        failures = sorted({
            failure
            for run in result["runs"]
            for failure in run["failed_checks"]
        })
        cost = sum(run["cost"] for run in result["runs"] if run["cost"] is not None)
        has_cost = any(run["cost"] is not None for run in result["runs"])
        table_rows.append(
            f"| {case['id']} | {case['prompt']} | {offline_status} | "
            f"{live_status} | {('; '.join(failures) or '—')} | "
            f"{format_cost(cost) if has_cost else 'n/a'} |"
        )
    totals = (
        f"| **Total** | **{len(case_results)} cases** | "
        f"**{offline_passes}/{len(case_results)}** | "
        f"**{live_passes}/{live_attempts}** | — | **{format_cost(total_cost)}** |"
    )
    markdown = [
        f"# AI edit evaluation — {timestamp}",
        "",
        f"Mode: **{mode}**.",
        "",
        "| Case | Prompt | Offline | Live passes | Failing check | Cost |",
        "|---|---|---:|---:|---|---:|",
        *table_rows,
        totals,
        "",
        "## Run details",
        "",
    ]
    for result in case_results:
        case = result["case"]
        markdown.append(f"### {case['id']} — {case['prompt']}")
        markdown.append("")
        for run in result["runs"]:
            markdown.extend(
                [
                    f"Run {run['run']}: **{'PASS' if run['pass'] else 'FAIL'}** "
                    f"(outcome `{run['outcome']}`, HTTP {run['http_status']}, "
                    f"{run['latency_ms']:.1f} ms, provider-reported cost "
                    f"{format_cost(run['cost'])}; {format_usage(run['usage'])}).",
                    "",
                    f"Message: {run['message'] or '—'}",
                    "",
                    "Raw ops:",
                    "",
                    "```json",
                    json.dumps(run["raw_ops"], indent=2, ensure_ascii=False),
                    "```",
                    "",
                    "Failed checks:",
                    "",
                    *([f"- {failure}" for failure in run["failed_checks"]] or ["- None"]),
                    "",
                ]
            )
    results_dir = EVALS / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    result_path = results_dir / f"{timestamp.replace(':', '').replace('-', '')}.md"
    result_path.write_text("\n".join(markdown) + "\n", encoding="utf-8")
    if mode == "offline":
        summary = (
            f"Offline AI-edit eval: {offline_passes}/{len(case_results)} cases passed "
            f"({timestamp}). Full report: `{result_path.relative_to(ROOT)}`."
        )
    else:
        summary = (
            f"Live AI-edit eval: {live_passes}/{live_attempts} runs passed across "
            f"{len(case_results)} cases; provider-reported cost {format_cost(total_cost)} "
            f"({timestamp}). Full report: `{result_path.relative_to(ROOT)}`."
        )
    (EVALS / "latest_summary.md").write_text(summary + "\n", encoding="utf-8")
    print("\n".join([*markdown[4:4 + len(case_results) + 2], totals]))
    print(f"\nFull report: {result_path.relative_to(ROOT)}")
    print(f"Summary: {summary}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--offline", action="store_true", help="use canned model replies")
    mode_group.add_argument("--live", action="store_true", help="call the local real edit API")
    parser.add_argument("--only", help="comma-separated case IDs, e.g. A1,B2")
    parser.add_argument("--model", help="override OPENROUTER_MODEL for this run")
    args = parser.parse_args()

    cases = read_cases(args.only)
    replies = (
        json.loads((EVALS / "offline_replies.json").read_text(encoding="utf-8"))
        if args.offline else None
    )
    if args.offline:
        web_server, base_url = start_local_static_server()
        owned_server = web_server
    else:
        owned_server, base_url = start_live_server(args.model)
    results = []
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(10_000)
            if args.offline:
                prepare_offline_route(page, replies)
            page.goto(f"{base_url}/index.html", wait_until="load")
            for case in cases:
                run_results = run_case(
                    page,
                    case,
                    repeat=1 if args.offline else 3,
                )
                for run in run_results:
                    run["pass"] = not run["failed_checks"]
                results.append(
                    {
                        "case": case,
                        "runs": run_results,
                        "pass": all(run["pass"] for run in run_results),
                    }
                )
            browser.close()
    finally:
        if args.offline:
            owned_server.shutdown()
        elif owned_server:
            owned_server.terminate()
            owned_server.wait(timeout=5)
    report(results, "offline" if args.offline else "live", timestamp)
    return 0 if all(run["pass"] for result in results for run in result["runs"]) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as error:
        print(f"eval error: {error}", file=sys.stderr)
        raise SystemExit(2)
