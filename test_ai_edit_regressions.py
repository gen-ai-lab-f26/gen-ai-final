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
    from playwright.sync_api import sync_playwright

    from evals import run_eval


@unittest.skipUnless(HAS_PLAYWRIGHT, "Playwright is not installed")
class AIEditRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http_server, cls.url = run_eval.start_local_static_server()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)
        cls.page = cls.browser.new_page()
        cls.replies = {
            "adjacent": {
                "ops": [
                    {
                        "op": "layout",
                        "kind": "grid",
                        "dancers": "all",
                        "rows": 4,
                        "cols": 4,
                        "anchor": "center",
                        "adjacentPairs": [
                            {"dancers": ["Dakota", "Alex"], "row": "front"}
                        ],
                    }
                ],
                "explanation": "Keep Dakota and Alex adjacent.",
                "usage": {"cost": 0.001, "prompt_tokens": 10, "completion_tokens": 4},
            },
            "circle": {
                "ops": [{"op": "layout", "kind": "circle", "dancers": "all"}],
                "explanation": "Arrange everyone in a circle.",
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

    def setUp(self):
        self.state = run_eval.load_fixture("s1_grid16")

    def _accept(self, case_id, prompt):
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        before = run_eval.snapshot(self.page)
        case = {"id": case_id, "prompt": prompt}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        self.page.locator("#ai-accept").click()
        self.page.wait_for_timeout(350)
        return run_eval.snapshot(self.page)

    def test_named_dancers_are_assigned_adjacent_grid_slots(self):
        after = self._accept(
            "adjacent",
            "Put Dakota and Alex next to each other in the front row.",
        )
        formation = after["formations"][0]
        dancers = {dancer["name"]: dancer for dancer in after["dancers"]}
        first = formation["positions"][dancers["Dakota"]["id"]]
        second = formation["positions"][dancers["Alex"]["id"]]
        self.assertAlmostEqual(first["y"], second["y"], places=8)
        self.assertGreater(
            abs(first["x"] - second["x"]),
            0,
        )
        row_x = sorted(
            position["x"]
            for dancer in after["dancers"]
            for position in [formation["positions"][dancer["id"]]]
            if abs(position["y"] - first["y"]) < 1e-8
        )
        self.assertEqual(len(row_x), 4)
        self.assertAlmostEqual(abs(first["x"] - second["x"]), row_x[1] - row_x[0], places=8)

    def test_circle_layout_defaults_to_stage_center(self):
        after = self._accept("circle", "Make a circle.")
        stage = after["stage"]
        positions = after["formations"][0]["positions"].values()
        center_x = sum(point["x"] * stage["widthFt"] for point in positions) / len(positions)
        center_y = sum(point["y"] * stage["depthFt"] for point in positions) / len(positions)
        self.assertAlmostEqual(center_x, stage["widthFt"] / 2, delta=1)
        self.assertAlmostEqual(center_y, stage["depthFt"] / 2, delta=1)

    def test_valid_positions_survive_performance_save_and_reload(self):
        self.state["formations"][0]["positions"]["d1"] = {
            "x": 0.123456789,
            "y": 0.234567891,
        }
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        before_positions = copy.deepcopy(self.state["formations"][0]["positions"])
        self.page.reload(wait_until="load")
        self.page.wait_for_function("() => Boolean(window.stageBlockingState)")
        loaded_state = run_eval.snapshot(self.page)
        loaded_positions = loaded_state["formations"][0]["positions"]
        self.assertEqual(
            json.dumps(loaded_positions, sort_keys=True),
            json.dumps(before_positions, sort_keys=True),
        )
