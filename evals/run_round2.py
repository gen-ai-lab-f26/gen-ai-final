#!/usr/bin/env python3
"""Run the Round 2 AI-backed evaluation through Blockr's edit UI."""

from __future__ import annotations

import argparse
import copy
import json
import os
import socket
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
sys.path.insert(0, str(ROOT))

import server  # noqa: E402
import run_eval  # noqa: E402
import checks as geometry_checks  # noqa: E402
from checks import run_checks  # noqa: E402

ROUND2_CASES = ROOT / "evals" / "round2_cases.json"
REPEATS = 3


def load_manifest():
    return json.loads(ROUND2_CASES.read_text(encoding="utf-8"))


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_round2_server(model):
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    previous_url = run_eval.BASE_URL
    previous_port = os.environ.get("PORT")
    run_eval.BASE_URL = url
    os.environ["PORT"] = str(port)
    try:
        process, server_url = run_eval.start_live_server(model)
    finally:
        run_eval.BASE_URL = previous_url
        if previous_port is None:
            os.environ.pop("PORT", None)
        else:
            os.environ["PORT"] = previous_port
    return process, server_url


def source_for(state, prompt):
    return (
        "deterministic shortcut"
        if server.deterministic_edit_for_instruction(state, prompt) is not None
        else "model-backed"
    )


def custom_failures(check, before_state, after_state):
    before = geometry_checks._positions(before_state)
    after = geometry_checks._positions(after_state)
    if check["type"] == "front_row_spread":
        rows = geometry_checks._row_groups(before)
        if not rows:
            return ["front_row_spread: starting formation has no dancers."]
        front = max(rows, key=lambda row: row["anchor"])
        names = [name for name, _point in front["members"] if name in after]
        if len(names) < 2:
            return ["front_row_spread: fewer than two front-row dancers remain."]
        before_span = max(before[name][0] for name in names) - min(
            before[name][0] for name in names
        )
        after_span = max(after[name][0] for name in names) - min(
            after[name][0] for name in names
        )
        increase = check.get("minimumIncreaseFt", 0)
        if after_span < before_span + increase:
            return [
                "front_row_spread: width increased "
                f"{after_span - before_span:.2f} ft; expected at least {increase:.2f} ft."
            ]
        return []
    if check["type"] == "adjacent_dancers":
        first, second = check["dancers"]
        if first not in after or second not in after:
            return [f"adjacent_dancers: {first} or {second} is missing."]
        first_point, second_point = after[first], after[second]
        if abs(first_point[1] - second_point[1]) > 0.75:
            return ["adjacent_dancers: dancers are not in the same row."]
        low_x, high_x = sorted((first_point[0], second_point[0]))
        between = [
            name
            for name, point in after.items()
            if name not in {first, second}
            and abs(point[1] - (first_point[1] + second_point[1]) / 2) <= 0.75
            and low_x < point[0] < high_x
        ]
        if between:
            return [
                "adjacent_dancers: dancers between the requested pair: "
                f"{', '.join(sorted(between))}."
            ]
        return []
    return [f"{check['type']}: unsupported Round 2 check."]


def check_step(step, before, after, outcome, message):
    standard_step = {
        **step,
        "checks": [
            check
            for check in step["checks"]
            if check["type"] not in {"front_row_spread", "adjacent_dancers"}
        ],
    }
    failures = run_checks(standard_step, before, after, outcome, message)
    for check in step["checks"]:
        if check["type"] in {"front_row_spread", "adjacent_dancers"}:
            failures.extend(custom_failures(check, before, after))
    return failures


def app_snapshot(page):
    return page.evaluate(
        """() => ({
          state: JSON.parse(JSON.stringify(window.stageBlockingState)),
          selectedFormationIndex: window.stageBlockingState.formations.indexOf(
            window.getCurrentFormation()
          )
        })"""
    )


def differing_paths(first, second, path=""):
    if isinstance(first, dict) and isinstance(second, dict):
        paths = []
        for key in sorted(set(first) | set(second)):
            child_path = f"{path}.{key}" if path else key
            if key not in first or key not in second:
                paths.append(child_path)
            else:
                paths.extend(differing_paths(first[key], second[key], child_path))
        return paths
    if isinstance(first, list) and isinstance(second, list):
        paths = []
        for index in range(max(len(first), len(second))):
            child_path = f"{path}[{index}]"
            if index >= len(first) or index >= len(second):
                paths.append(child_path)
            else:
                paths.extend(differing_paths(first[index], second[index], child_path))
        return paths
    return [] if first == second else [path]


def drag_dancer(page, name):
    before = app_snapshot(page)
    info = page.evaluate(
        """(name) => {
          const state = window.stageBlockingState;
          const formation = window.getCurrentFormation();
          const dancer = state.dancers.find((item) => item.name === name);
          const point = dancer && formation.positions[dancer.id];
          const rect = document.querySelector("#stage-canvas").getBoundingClientRect();
          return {
            point,
            rect: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
            stage: state.stage
          };
        }""",
        name,
    )
    if not info["point"]:
        return False, "manual_edit: target dancer has no position in the selected formation."

    rect = info["rect"]
    stage = info["stage"]
    aspect = stage["widthFt"] / stage["depthFt"]
    moved = False
    for fraction in (0.9, 0.82, 0.72, 0.62):
        area_width = rect["width"] * fraction
        area_height = area_width / aspect
        if area_height > rect["height"] * fraction:
            area_height = rect["height"] * fraction
            area_width = area_height * aspect
        left = rect["x"] + (rect["width"] - area_width) / 2
        top = rect["y"] + (rect["height"] - area_height) / 2
        start_x = left + info["point"]["x"] * area_width
        start_y = top + info["point"]["y"] * area_height
        end_x = min(rect["x"] + rect["width"] - 2, start_x + 18)
        page.mouse.move(start_x, start_y)
        page.mouse.down()
        page.mouse.move(end_x, start_y, steps=4)
        page.mouse.up()
        current = app_snapshot(page)
        dancer_id = next(
            item["id"] for item in current["state"]["dancers"] if item["name"] == name
        )
        formation_index = current["selectedFormationIndex"]
        old_point = before["state"]["formations"][formation_index]["positions"][dancer_id]
        new_point = current["state"]["formations"][formation_index]["positions"][dancer_id]
        if ((old_point["x"] - new_point["x"]) ** 2 + (old_point["y"] - new_point["y"]) ** 2) ** 0.5 > 0.001:
            moved = True
            break
        if current["state"] != before["state"]:
            page.evaluate(
                """(state) => {
                  window.FormationGeometry.replaceStateSnapshot(
                    window.stageBlockingState, state
                  );
                  window.updateFormationControls();
                  window.updateControls();
                }""",
                before["state"],
            )
    if not moved:
        return False, "manual_edit: canvas drag did not move the named dancer."
    return True, ""


def run_scenario(page, scenario):
    state = run_eval.load_fixture(scenario["fixture"])
    performance_name = page.evaluate(
        """() => {
          const index = window.PerformanceLibrary.readIndex(window.localStorage);
          if (!index || !index.currentPerformanceId) return null;
          return window.PerformanceLibrary.load(
            window.localStorage, index.currentPerformanceId
          ).performanceName;
        }"""
    )
    if performance_name:
        state["performanceName"] = performance_name
    run_eval.install_state(page, state)
    step_results = []
    for step_index, step in enumerate(scenario["steps"], start=1):
        before = run_eval.snapshot(page, selected_formation=True)
        source = source_for(before, step["prompt"])
        case = {"id": f"{scenario['id']}-S{step_index}", "prompt": step["prompt"]}
        response, body, raw_ops, outcome, message, latency_ms = run_eval.submit_case(
            page, case, before, already_installed=True
        )
        accepted = False
        after = run_eval.snapshot(page, selected_formation=True)
        if outcome == "accepted" and raw_ops:
            try:
                page.locator("#ai-accept").wait_for(state="visible", timeout=5_000)
                page.locator("#ai-accept").click()
                accepted = True
                after = run_eval.snapshot(page, selected_formation=True)
            except PlaywrightTimeoutError:
                outcome = "rejected"
                message = page.locator("#ai-chat-status").inner_text() or message
                after = run_eval.snapshot(page, selected_formation=True)
        failures = check_step(step, before, after, outcome, message)
        if outcome == "accepted" and not accepted:
            failures.append("accept: accepted ops were not applied through the preview.")
        step_results.append(
            {
                "step": step_index,
                "prompt": step["prompt"],
                "expected_outcome": step["expected_outcome"],
                "outcome": outcome,
                "http_status": response.status,
                "source": source,
                "raw_ops": raw_ops,
                "message": message,
                "error": body.get("error"),
                "cost": run_eval.extract_cost(body),
                "usage": run_eval.extract_usage(body),
                "latency_ms": round(latency_ms, 1),
                "failed_checks": failures,
                "accepted": accepted,
            }
        )

    integration_result = None
    integration_checks = {}
    integration_differences = []
    if scenario.get("integration"):
        expected = app_snapshot(page)
        page.reload(wait_until="load")
        page.wait_for_function("() => Boolean(window.stageBlockingState)")
        reloaded = app_snapshot(page)
        integration_failures = []
        integration_checks["save_load"] = reloaded == expected
        if not integration_checks["save_load"]:
            integration_differences = differing_paths(expected, reloaded)[:12]
            integration_failures.append(
                "save_load: reloaded state or selected formation differs from accepted state."
            )
        if len(reloaded["state"]["formations"]) != 2:
            integration_checks["formation_sequence"] = False
            integration_failures.append("sequence: expected two saved formations.")
        else:
            integration_checks["formation_sequence"] = geometry_checks._check_circle(
                reloaded["state"],
                geometry_checks._positions(reloaded["state"], formation_index=0),
                1,
            )[0]
            if not integration_checks["formation_sequence"]:
                integration_failures.append("sequence: first saved formation is not a circle.")
        manual_ok, manual_error = drag_dancer(page, "Maya")
        integration_checks["manual_drag"] = manual_ok
        if not manual_ok:
            integration_failures.append(manual_error)
        else:
            edited = app_snapshot(page)
            page.reload(wait_until="load")
            page.wait_for_function("() => Boolean(window.stageBlockingState)")
            integration_checks["manual_edit_persistence"] = app_snapshot(page) == edited
            if not integration_checks["manual_edit_persistence"]:
                integration_failures.append(
                    "manual_edit_persistence: manual canvas movement was not retained after reload."
                )
        integration_result = integration_failures
    return {
        "id": scenario["id"],
        "name": scenario["name"],
        "steps": step_results,
        "integration_failures": integration_result or [],
        "integration_checks": integration_checks,
        "integration_differences": integration_differences,
        "pass": all(not step["failed_checks"] for step in step_results)
        and not integration_result,
    }


def all_runs(case_results, scenario_results):
    runs = [
        run
        for result in case_results
        for run in result["runs"]
    ]
    runs.extend(
        step
        for scenario in scenario_results
        for step in scenario["steps"]
    )
    return runs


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


def summarize_issues(case_results, scenario_results):
    labels = {
        "E3": "the added circle was off-center",
        "G2": "duplicate-name input was rejected instead of clarified",
        "H2": "the 50-foot offstage move was accepted",
        "H4": "the 40-dancer request was accepted, including runs that added 14",
        "R2-01": "the model ignored the request to keep Dakota and Alex adjacent",
        "R2-02": "the front-row spread follow-up was rejected without moving dancers",
        "R2-03": "the follow-up to add dancers to the V was rejected",
        "R2-05": "the vague request was accepted as an arbitrary V edit",
        "R2-06": "the circle was off-center and positions changed after reload",
    }
    failed_ids = [
        result["case"]["id"]
        for result in case_results
        if not result["pass"]
    ] + [
        result["id"]
        for result in scenario_results
        if not result["pass"]
    ]
    return "; ".join(
        labels.get(test_id, f"{test_id} failed its encoded checks")
        for test_id in failed_ids
    ) or "none in the deterministic checks"


def write_report(case_results, scenario_results, timestamp):
    runs = all_runs(case_results, scenario_results)
    passed_cases = sum(result["pass"] for result in case_results)
    passed_scenarios = sum(result["pass"] for result in scenario_results)
    passed_runs = sum(not run["failed_checks"] for run in runs)
    known_costs = [run["cost"] for run in runs if run["cost"] is not None]
    total_cost = sum(known_costs) if known_costs else None
    result_path = (
        ROOT
        / "evals"
        / "results"
        / f"{timestamp.replace(':', '').replace('-', '')}_round2.md"
    )
    lines = [
        f"# Round 2 AI-enabled evaluation — {timestamp}",
        "",
        "Live mode. Each selected prior case was run three times; each new "
        "context scenario was run once.",
        "",
        f"Cases passed: {passed_cases}/{len(case_results)}; "
        f"new scenarios passed: {passed_scenarios}/{len(scenario_results)}; "
        f"individual requests passed: {passed_runs}/{len(runs)}.",
        f"Provider-reported cost: {format_cost(total_cost)} "
        f"({len(known_costs)}/{len(runs)} requests reported cost).",
        "",
        "| ID | Test | Result | Run/request pass count | Source | Failing checks |",
        "|---|---|---:|---:|---|---|",
    ]
    for result in case_results:
        passed = sum(run["pass"] for run in result["runs"])
        sources = ", ".join(sorted({run["source"] for run in result["runs"]}))
        failures = sorted({
            failure
            for run in result["runs"]
            for failure in run["failed_checks"]
        })
        lines.append(
            f"| {result['case']['id']} | {result['case']['prompt']} | "
            f"{'PASS' if result['pass'] else 'FAIL'} | {passed}/3 | "
            f"{sources} | {'; '.join(failures) or '—'} |"
        )
    for scenario in scenario_results:
        sources = ", ".join(sorted({step["source"] for step in scenario["steps"]}))
        failures = sorted({
            failure
            for step in scenario["steps"]
            for failure in step["failed_checks"]
        } | set(scenario["integration_failures"]))
        step_passes = sum(not step["failed_checks"] for step in scenario["steps"])
        lines.append(
            f"| {scenario['id']} | {scenario['name']} | "
            f"{'PASS' if scenario['pass'] else 'FAIL'} | "
            f"{step_passes}/{len(scenario['steps'])} steps | {sources} | "
            f"{'; '.join(failures) or '—'} |"
        )

    for result in case_results:
        lines.extend(["", f"## {result['case']['id']} — {result['case']['prompt']}", ""])
        for run in result["runs"]:
            lines.extend(
                [
                    f"Run {run['run']}: **{'PASS' if run['pass'] else 'FAIL'}**; "
                    f"outcome `{run['outcome']}`, HTTP {run['http_status']}, "
                    f"source `{run['source']}`, {run['latency_ms']:.1f} ms, "
                    f"provider-reported cost {format_cost(run['cost'])}; "
                    f"{format_usage(run['usage'])}.",
                    f"Actual response: {run['message'] or run.get('ui_message') or '—'}",
                    f"Error: {run.get('error') or '—'}",
                    "Raw ops:",
                    "",
                    "```json",
                    json.dumps(run["raw_ops"], indent=2, ensure_ascii=False),
                    "```",
                    "Failed checks: " + ("; ".join(run["failed_checks"]) or "None"),
                    "",
                ]
            )
    for scenario in scenario_results:
        lines.extend(["", f"## {scenario['id']} — {scenario['name']}", ""])
        for step in scenario["steps"]:
            lines.extend(
                [
                    f"Step {step['step']} prompt: {step['prompt']}",
                    f"Expected: `{step['expected_outcome']}`; actual: "
                    f"`{step['outcome']}`; "
                    f"{'PASS' if not step['failed_checks'] else 'FAIL'}; "
                    f"HTTP {step['http_status']}; source `{step['source']}`; "
                    f"{step['latency_ms']:.1f} ms; provider-reported cost "
                    f"{format_cost(step['cost'])}; {format_usage(step['usage'])}.",
                    f"Message: {step['message'] or '—'}",
                    f"Error: {step['error'] or '—'}",
                    "Raw ops:",
                    "",
                    "```json",
                    json.dumps(step["raw_ops"], indent=2, ensure_ascii=False),
                    "```",
                    "Failed checks: " + ("; ".join(step["failed_checks"]) or "None"),
                    "",
                ]
            )
        if scenario["integration_checks"]:
            integration_status = ", ".join(
                f"{name} {'PASS' if passed else 'FAIL'}"
                for name, passed in scenario["integration_checks"].items()
            )
            lines.append(f"Integration checks: {integration_status}.")
            if scenario["integration_differences"]:
                lines.append(
                    "Save/load differences: "
                    + ", ".join(scenario["integration_differences"])
                    + "."
                )
        elif scenario["integration_failures"]:
            lines.append(
                "Integration failures: "
                + "; ".join(scenario["integration_failures"])
            )
        lines.append("")

    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    request_passed = passed_runs
    summary = (
        f"Round 2 {'full run' if len(case_results) == 15 and len(scenario_results) == 6 else 'targeted recheck'}: "
        f"{passed_cases}/{len(case_results)} representative cases and "
        f"{passed_scenarios}/{len(scenario_results)} scenarios passed; "
        f"{request_passed}/{len(runs)} requests passed. "
        f"Provider-reported cost: {format_cost(total_cost)}. Detailed report: "
        f"`{result_path.relative_to(ROOT)}` ({timestamp})."
    )
    summary_path = ROOT / "evals" / "round2_latest_summary.md"
    summary_path.write_text(summary + "\n", encoding="utf-8")
    with (ROOT / "TEST_LOG.md").open("a", encoding="utf-8") as log:
        log.write(
                "\n\n## "
                + (
                    "Second-round AI-enabled evaluation"
                    if len(case_results) == 15 and len(scenario_results) == 6
                    else "Second-round targeted recheck"
                )
                + "\n\n"
            f"- **Run:** {timestamp}\n"
                f"- **Tests:** {len(case_results)} representative cases "
                f"({len(case_results) * REPEATS} runs), {len(scenario_results)} scenarios "
            f"({sum(len(scenario['steps']) for scenario in scenario_results)} "
            f"AI requests); {len(runs)} requests total.\n"
                f"- **Results:** {passed_cases}/{len(case_results)} representative cases passed; "
                f"{passed_scenarios}/{len(scenario_results)} new scenarios passed; "
                f"{request_passed}/{len(runs)} individual requests passed.\n"
            f"- **Provider-reported cost:** {format_cost(total_cost)} "
            f"({len(known_costs)}/{len(runs)} requests reported cost; no cost "
            "was inferred for requests without usage data).\n"
            "- **Comparison:** the previous code-only/offline evaluation passed "
            "36/36 cases. It used canned ops and deterministic assertions, so it "
            "is a functional baseline, not a direct measure of live model quality.\n"
            f"- **Main issues:** {summarize_issues(case_results, scenario_results)}.\n"
            f"- **Detailed report:** `{result_path.relative_to(ROOT)}`\n"
            f"- **Paste-ready summary:** `{summary_path.relative_to(ROOT)}`\n"
        )
    print(summary)
    print(f"Detailed report: {result_path.relative_to(ROOT)}")
    print(f"Paste-ready summary: {summary_path.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="override OPENROUTER_MODEL for this run")
    parser.add_argument("--only", help="comma-separated representative case or scenario IDs")
    args = parser.parse_args()
    manifest = load_manifest()
    all_cases = run_eval.read_cases(None)
    by_id = {case["id"]: case for case in all_cases}
    unknown = set(manifest["representative_case_ids"]) - set(by_id)
    if unknown:
        raise ValueError(f"Unknown representative case(s): {', '.join(sorted(unknown))}.")
    all_ids = set(manifest["representative_case_ids"]) | {
        scenario["id"] for scenario in manifest["scenarios"]
    }
    selected_ids = (
        {value.strip() for value in args.only.split(",") if value.strip()}
        if args.only
        else all_ids
    )
    unknown_selected = selected_ids - all_ids
    if unknown_selected:
        raise ValueError(f"Unknown Round 2 test id(s): {', '.join(sorted(unknown_selected))}.")
    cases = [
        by_id[case_id]
        for case_id in manifest["representative_case_ids"]
        if case_id in selected_ids
    ]
    scenarios = [
        scenario
        for scenario in manifest["scenarios"]
        if scenario["id"] in selected_ids
    ]
    process, base_url = start_round2_server(args.model)
    case_results = []
    scenario_results = []
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(10_000)
            page.goto(f"{base_url}/index.html", wait_until="load")
            for case in cases:
                runs = run_eval.run_case(page, case, repeat=REPEATS)
                for run in runs:
                    before = run_eval.load_fixture(case["fixture"])
                    run["source"] = source_for(before, case["prompt"])
                    run["pass"] = not run["failed_checks"]
                case_results.append(
                    {
                        "case": case,
                        "runs": runs,
                        "pass": all(run["pass"] for run in runs),
                    }
                )
            for scenario in scenarios:
                scenario_results.append(run_scenario(page, scenario))
            browser.close()
    finally:
        if process:
            process.terminate()
            process.wait(timeout=5)
    write_report(case_results, scenario_results, timestamp)
    return 0 if all(
        result["pass"] for result in case_results + scenario_results
    ) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as error:
        print(f"Round 2 eval error: {error}", file=sys.stderr)
        raise SystemExit(2)
