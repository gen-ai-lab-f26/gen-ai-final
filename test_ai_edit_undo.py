import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path


HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

if HAS_PLAYWRIGHT:
    ROOT = Path(__file__).resolve().parent
    sys.path.insert(0, str(ROOT / "evals"))
    sys.path.insert(0, str(ROOT))
    from playwright.sync_api import sync_playwright

    from evals import run_eval


@unittest.skipUnless(HAS_PLAYWRIGHT, "Playwright is not installed")
class AIAcceptUndoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http_server, cls.url = run_eval.start_local_static_server()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)
        cls.page = cls.browser.new_page()
        cls.replies = {
            "undo_swap": {
                "ops": [{"op": "swap", "a": "Jo", "b": "Alex"}],
                "explanation": "Swapped Jo and Alex.",
            },
            "undo_move_group_to": {
                "ops": [{"op": "move_group_to", "dancers": "all", "region": "center"}],
                "explanation": "Moved the group to center stage.",
            },
            "undo_move": {
                "ops": [
                    {
                        "op": "move",
                        "dancers": "all",
                        "distanceFt": 2,
                        "direction": "forward",
                    }
                ],
                "explanation": "Move the selected group forward.",
            },
            "undo_layout": {
                "ops": [
                    {
                        "op": "layout",
                        "kind": "grid",
                        "dancers": "all",
                        "rows": 4,
                        "cols": 4,
                        "anchor": "center",
                    }
                ],
                "explanation": "Arranged the dancers in a grid.",
            },
            "undo_distribute_rows": {
                "ops": [{"op": "distribute_rows", "dancers": "all"}],
                "explanation": "Evened the row spacing.",
            },
            "undo_distribute_columns": {
                "ops": [{"op": "distribute_columns", "dancers": "all"}],
                "explanation": "Evened the column spacing.",
            },
            "undo_v": {
                "ops": [{"op": "v", "dancers": "all"}],
                "explanation": "Made a V.",
            },
            "undo_tidy": {
                "ops": [{"op": "tidy", "shape": "v", "dancers": "all"}],
                "explanation": "Straightened the V.",
            },
            "undo_scale": {
                "ops": [{"op": "scale", "dancers": "all", "factor": 1.4}],
                "explanation": "Expanded the formation.",
            },
            "undo_compact": {
                "ops": [{"op": "compact", "dancers": "all"}],
                "explanation": "Tightened the formation.",
            },
            "undo_rings": {
                "ops": [{"op": "rings", "dancers": "all", "count": 2}],
                "explanation": "Make concentric rings.",
            },
            "undo_remove_dancers": {
                "ops": [{"op": "remove_dancers", "dancers": ["Jo"]}],
                "explanation": "Removed Jo.",
            },
            "undo_add_dancers": {
                "ops": [{"op": "add_dancers", "count": 2, "names": ["Taylor", "Rowan"]}],
                "explanation": "Add the requested dancers.",
            },
            "undo_add_formation": {
                "ops": [{"op": "add_formation", "name": "Finale"}],
                "explanation": "Added a new formation.",
            },
            "undo_set_color": {
                "ops": [{"op": "set_color", "dancers": "back row", "color": "blue"}],
                "explanation": "Changed the back row to blue.",
            },
        }
        run_eval.prepare_offline_route(cls.page, cls.replies)
        cls.page.goto(f"{cls.url}/index.html")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.http_server.shutdown()
        cls.http_server.server_close()

    @staticmethod
    def _state_for(case_id):
        fixture = "messy_v" if case_id == "undo_tidy" else "s1_grid16"
        state = run_eval.load_fixture(fixture)
        if case_id in {"undo_distribute_rows", "undo_distribute_columns"}:
            for dancer in state["dancers"]:
                position = state["formations"][0]["positions"][dancer["id"]]
                if case_id == "undo_distribute_rows" and position["y"] == min(
                    entry["y"] for entry in state["formations"][0]["positions"].values()
                ):
                    position["y"] += 0.01
                if case_id == "undo_distribute_columns" and position["x"] == min(
                    entry["x"] for entry in state["formations"][0]["positions"].values()
                ):
                    position["x"] += 0.01
        if case_id == "undo_scale":
            state = run_eval.load_fixture("circle")
        if case_id == "undo_rings":
            state["stage"] = {"widthFt": 40, "depthFt": 30}
        return state

    def test_accept_then_undo_restores_full_state_for_every_operation_type(self):
        case_ids = [
            "undo_swap",
            "undo_move",
            "undo_move_group_to",
            "undo_layout",
            "undo_distribute_rows",
            "undo_distribute_columns",
            "undo_v",
            "undo_tidy",
            "undo_scale",
            "undo_compact",
            "undo_rings",
            "undo_remove_dancers",
            "undo_add_dancers",
            "undo_add_formation",
            "undo_set_color",
        ]
        for case_id in case_ids:
            with self.subTest(operation=case_id.removeprefix("undo_")):
                state = self._state_for(case_id)
                run_eval.install_state(self.page, copy.deepcopy(state))
                before = run_eval.snapshot(self.page)
                case = {
                    "id": case_id,
                    "prompt": self.replies[case_id]["explanation"],
                }
                response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
                    self.page,
                    case,
                    before,
                    already_installed=True,
                )
                self.assertEqual(
                    outcome,
                    "accepted",
                    f"{case_id} was not accepted (HTTP {response.status}): {message}",
                )
                self.page.wait_for_function(
                    "() => document.querySelector('#ai-accept').disabled === false"
                )
                self.page.locator("#ai-accept").click()
                self.page.evaluate("window.undoLastAcceptedAIEdit()")
                restored = run_eval.snapshot(self.page)
                self.assertEqual(
                    json.dumps(restored, separators=(",", ":"), ensure_ascii=False),
                    json.dumps(before, separators=(",", ":"), ensure_ascii=False),
                )
