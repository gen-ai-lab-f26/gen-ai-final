import copy
import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path


HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

if HAS_PLAYWRIGHT:
    ROOT = Path(__file__).resolve().parent
    sys.path.insert(0, str(ROOT / "evals"))
    from playwright.sync_api import sync_playwright

    from evals import run_eval
    from checks import run_checks
    from server import deterministic_edit_for_instruction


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
            "small-v": {
                "ops": [{"op": "v", "dancers": "all", "openingAngleDeg": 90, "tip": "downstage"}],
                "explanation": "Arrange everyone into a V formation facing the audience.",
            },
            "tight-v": {
                "ops": [{"op": "v", "dancers": "all", "openingAngleDeg": 90, "tip": "downstage"}],
                "explanation": "Arrange everyone into a V formation facing the audience.",
            },
            "double-v": {
                "ops": [{"op": "double_v", "dancers": "all"}],
                "explanation": "Arrange the dancers in nested Vs.",
            },
            "boundary-move": {
                "ops": [
                    {
                        "op": "move",
                        "dancers": "all",
                        "distanceFt": 50,
                        "direction": "stage_left",
                    }
                ],
                "explanation": "Move the whole group to stage left.",
            },
            "geometry-revision": {
                "steps": [
                    {
                        "ops": [{
                            "op": "stagger_rows",
                            "dancers": "all",
                            "offsetFt": 20,
                            "direction": "stage_right",
                        }],
                        "explanation": "Stagger alternating rows.",
                        "source": "model",
                    },
                    {
                        "ops": [{
                            "op": "stagger_rows",
                            "dancers": "all",
                            "offsetFt": 2,
                            "direction": "stage_right",
                        }],
                        "explanation": "Stagger alternating rows within the stage.",
                        "source": "model",
                    },
                ],
            },
            "abstract-stagger": {
                "ops": [{
                    "op": "stagger_rows",
                    "dancers": "all",
                    "offsetFt": 2,
                    "direction": "stage_right",
                }],
                "explanation": "Offset alternating lines horizontally.",
                "source": "model",
                "routing": {
                    "initial_model": "openai/gpt-4o-mini",
                    "model": "deepseek/deepseek-chat",
                    "reason": "abstract_request",
                    "models_attempted": [
                        "openai/gpt-4o-mini",
                        "deepseek/deepseek-chat",
                    ],
                    "fallback_used": True,
                    "fallback_reason": "invalid_response",
                    "latency_ms": 120.5,
                    "success": True,
                },
            },
            "abstract-followup": {
                "ops": [
                    {
                        "op": "scale",
                        "dancers": "all",
                        "factor": 0.9,
                        "about": "centroid",
                    },
                    {
                        "op": "rotate",
                        "dancers": "all",
                        "degrees": 4,
                        "about": "centroid",
                    },
                ],
                "explanation": "Make the formation more fluid with a turn and scale.",
                "source": "model",
            },
            "no-op-refusal": {
                "ops": [],
                "message": "I cannot delete the entire roster; dancers must remain.",
                "outcome": "refusal",
            },
            "single-layout": {
                "ops": [{
                    "op": "layout",
                    "kind": "grid",
                    "dancers": "all",
                    "rows": 4,
                    "cols": 4,
                }],
                "explanation": "Arrange the requested formation.",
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
        self.page = self.browser.new_page()
        run_eval.prepare_offline_route(self.page, self.replies)
        self.page.goto(f"{self.url}/index.html")
        self.state = run_eval.load_fixture("s1_grid16")
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        self.page.evaluate(
            "document.querySelector('.geometry-panel').open = true"
        )

    def tearDown(self):
        self.page.close()

    def _small_stage_v_state(self):
        state = run_eval.load_fixture("s1_grid16")
        state["dancers"] = state["dancers"][:14]
        state["stage"] = {"widthFt": 24, "depthFt": 18}
        state["settings"]["minSpacingFt"] = 3
        formation = state["formations"][0]
        formation["positions"] = {
            dancer["id"]: {
                "x": (4 + (index % 4) * 4) / state["stage"]["widthFt"],
                "y": (3 + (index // 4) * 3) / state["stage"]["depthFt"],
            }
            for index, dancer in enumerate(state["dancers"])
        }
        return state

    def _geometry_state(self, names=None):
        names = names or [f"Dancer {index + 1}" for index in range(16)]
        stage = {"widthFt": 40, "depthFt": 30}
        dancers = [
            {"id": f"d{index + 1}", "name": name, "color": "grey"}
            for index, name in enumerate(names)
        ]
        positions = {
            dancer["id"]: {
                "x": (6 + (index % 4) * 8) / stage["widthFt"],
                "y": (5 + (index // 4) * 6) / stage["depthFt"],
            }
            for index, dancer in enumerate(dancers)
        }
        return {
            "stage": stage,
            "settings": {"minSpacingFt": 3},
            "dancers": dancers,
            "formations": [{"name": "Start", "positions": positions}],
        }

    def _apply_geometry(self, state, operation):
        return self.page.evaluate(
            """({state, operation}) =>
              FormationGeometry.applyStructuredOperations(
                state, [operation], 0, [], state.settings
              )""",
            {"state": state, "operation": operation},
        )

    def _route_deterministic_edits(self):
        self.page.unroute("**/api/edit**")
        results = {}

        def route_edit(route):
            request = route.request
            if request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            payload = request.post_data_json
            result = deterministic_edit_for_instruction(
                payload["state"],
                payload["instruction"],
                payload["layoutContext"],
                payload["selectedDancerIds"],
            )
            if result is None:
                result = {"ops": [], "explanation": "No deterministic match."}
            results[payload["instruction"]] = copy.deepcopy(result)
            route.fulfill(
                status=200,
                json={**result, "source": "deterministic"},
            )

        self.page.route("**/api/edit**", route_edit)
        return results

    def _accept(self, case_id, prompt, apply_spacing_override=False):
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
        if (
            apply_spacing_override
            and self.page.locator("#ai-accept").inner_text().casefold()
            == "apply anyway"
        ):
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

    def test_geometry_failure_gets_one_model_revision_before_preview(self):
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        before = run_eval.snapshot(self.page)
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page,
            {"id": "geometry-revision", "prompt": "make each line staggered horizontally"},
            before,
            already_installed=True,
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-preview').hidden"
        )
        self.assertEqual(self.page.evaluate("window.__evalRequestCount"), 2)
        self.assertEqual(run_eval.snapshot(self.page), before)
        self.assertEqual(
            self.page.locator("#ai-preview-explanation").inner_text(),
            "Stagger alternating rows within the stage. "
            "Offset alternating rows 2 ft toward stage right.",
        )
        self.page.locator("#ai-accept").click()
        if self.page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
            self.page.locator("#ai-accept").click()
        self.page.wait_for_function("() => document.querySelector('#ai-preview').hidden")
        after = run_eval.snapshot(self.page)
        self.assertNotEqual(after, before)

    def test_abstract_follow_up_composes_transforms_and_undoes_independently(self):
        original = copy.deepcopy(self.state)
        run_eval.install_state(self.page, copy.deepcopy(original))
        _response, _body, _ops, _outcome, _message, _latency = run_eval.submit_case(
            self.page,
            {"id": "abstract-stagger", "prompt": "make each line staggered horizontally"},
            original,
            already_installed=True,
        )
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-preview').hidden"
        )
        self.page.locator("#ai-accept").click()
        if self.page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
            self.page.locator("#ai-accept").click()
        self.page.wait_for_function("() => document.querySelector('#ai-preview').hidden")
        first_edit = run_eval.snapshot(self.page)
        self.assertNotEqual(first_edit, original)

        self.page.wait_for_function(
            "() => !document.querySelector('#ai-edit-instruction').disabled"
        )
        _response, _body, _ops, _outcome, _message, _latency = run_eval.submit_case(
            self.page,
            {"id": "abstract-followup", "prompt": "make the formation less rigid and rotate 4 degrees"},
            first_edit,
            already_installed=True,
        )
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-preview').hidden"
        )
        self.page.locator("#ai-accept").click()
        if self.page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
            self.page.locator("#ai-accept").click()
        self.page.wait_for_function("() => document.querySelector('#ai-preview').hidden")
        second_edit = run_eval.snapshot(self.page)
        self.assertNotEqual(second_edit, first_edit)
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-undo').disabled"
        )
        self.page.locator("#ai-undo").click()
        self.assertEqual(run_eval.snapshot(self.page), first_edit)

    def test_circle_layout_defaults_to_stage_center(self):
        after = self._accept("circle", "Make a circle.")
        stage = after["stage"]
        positions = after["formations"][0]["positions"].values()
        center_x = sum(point["x"] * stage["widthFt"] for point in positions) / len(positions)
        center_y = sum(point["y"] * stage["depthFt"] for point in positions) / len(positions)
        self.assertAlmostEqual(center_x, stage["widthFt"] / 2, delta=1)
        self.assertAlmostEqual(center_y, stage["depthFt"] / 2, delta=1)

    def test_exact_four_lines_of_four_prompt_creates_a_grid_preview(self):
        instruction = "make 4 lines of 4"
        result = deterministic_edit_for_instruction(self.state, instruction)
        self.assertIsNotNone(result)
        operation = result["ops"][0]
        self.assertEqual(
            (operation["kind"], operation["rows"], operation["cols"]),
            ("grid", 4, 4),
        )
        self.assertEqual(operation["dancers"], "all")

        self.page.unroute("**/api/edit**")

        def route_edit(route):
            if route.request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            route.fulfill(
                status=200,
                json={
                    **result,
                    "ops": [{**operation, "dancers": "selected"}],
                    "source": "deterministic",
                },
            )

        self.page.route("**/api/edit**", route_edit)
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        self.page.evaluate(
            "(id) => selectedDancerIds.add(id)",
            self.state["dancers"][0]["id"],
        )
        before = run_eval.snapshot(self.page)
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page,
            {"id": "exact-grid", "prompt": instruction},
            before,
            already_installed=True,
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-preview').hidden"
        )
        self.assertEqual(self.page.evaluate("previewState.dancers.length"), 16)
        preview = self.page.evaluate(
            """({state, operation}) =>
              FormationGeometry.applyStructuredOperations(
                state, [operation], 0, [], state.settings
              ).state""",
            {"state": self.state, "operation": operation},
        )
        positions = preview["formations"][0]["positions"]
        row_groups = {}
        for dancer in preview["dancers"]:
            point = positions[dancer["id"]]
            row_groups.setdefault(round(point["y"], 6), []).append(point["x"])
        self.assertEqual(len(row_groups), 4)
        self.assertEqual([len(row) for row in row_groups.values()], [4, 4, 4, 4])
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_move_selected_dancers_keeps_the_current_selection(self):
        state = copy.deepcopy(self.state)
        selected_id = state["dancers"][0]["id"]
        requests = []
        operation = {
            "op": "move",
            "dancers": "selected",
            "distanceFt": 2,
            "direction": "stage_left",
        }

        def route_edit(route):
            request = route.request
            if request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            if request.url.endswith("/api/edit"):
                requests.append(request.post_data_json)
                route.fulfill(
                    status=200,
                    json={
                        "ops": [operation],
                        "explanation": "Move the selected dancers left.",
                        "source": "deterministic",
                    },
                )
                return
            route.continue_()

        self.page.unroute("**/api/edit**")
        self.page.unroute("**/api/edit/audit**")
        self.page.route("**/api/edit**", route_edit)
        run_eval.install_state(self.page, state)
        self.page.evaluate(
            "(id) => selectedDancerIds.add(id)",
            selected_id,
        )
        before = run_eval.snapshot(self.page)
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page,
            {"id": "selected-move", "prompt": "move the selected dancers left"},
            before,
            already_installed=True,
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function("() => previewState !== null")
        self.assertEqual(requests[0]["selectedDancerIds"], [selected_id])
        changed_ids = self.page.evaluate(
            """({before, after}) => Object.keys(before).filter(
              (id) => before[id].x !== after[id].x || before[id].y !== after[id].y
            )""",
            {
                "before": state["formations"][0]["positions"],
                "after": self.page.evaluate(
                    "previewState.formations[0].positions"
                ),
            },
        )
        self.assertEqual(changed_ids, [selected_id])

    def test_selected_grid_mismatch_explains_selection_count_and_deselect_action(self):
        instruction = "make 4 lines of 4 for the selected dancers"
        selected_id = self.state["dancers"][0]["id"]
        result = deterministic_edit_for_instruction(
            self.state,
            instruction,
            selected_dancer_ids=[selected_id],
        )
        self.assertEqual(result["ops"][0]["dancers"], "selected")
        self.page.unroute("**/api/edit**")

        def deterministic_route(route):
            if route.request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            route.fulfill(
                status=200,
                json={**result, "source": "deterministic"},
            )

        self.page.route("**/api/edit**", deterministic_route)
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        self.page.evaluate(
            "(id) => selectedDancerIds.add(id)",
            selected_id,
        )
        self.page.locator("#ai-edit-instruction").fill(instruction)
        self.page.locator("#ai-edit-form").evaluate(
            "form => form.requestSubmit()"
        )
        self.page.get_by_text(
            "That layout needs 16 dancers but 1 is selected. Click empty stage space to deselect, or ask for 'make 4 lines'.",
            exact=True,
        ).wait_for()
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())

    def test_empty_performance_gets_clear_message_before_ai_request(self):
        empty_state = copy.deepcopy(self.state)
        empty_state["dancers"] = []
        for formation in empty_state["formations"]:
            formation["positions"] = {}
        run_eval.install_state(self.page, empty_state)
        edit_requests = []
        self.page.on(
            "request",
            lambda request: edit_requests.append(request.url)
            if request.url.endswith("/api/edit")
            else None,
        )
        self.page.locator("#ai-edit-instruction").fill("make 4 lines of 4")
        self.page.locator("#ai-edit-form").evaluate(
            "form => form.requestSubmit()"
        )
        self.page.get_by_text(
            "This performance has no dancers. Use Add Dancer to add dancers before asking for a formation.",
            exact=True,
        ).wait_for()
        self.assertEqual(edit_requests, [])
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())

    def test_grid_slot_mismatch_shows_app_authored_roster_message(self):
        state = copy.deepcopy(self.state)
        state["dancers"] = state["dancers"][:8]
        dancer_ids = {dancer["id"] for dancer in state["dancers"]}
        for formation in state["formations"]:
            formation["positions"] = {
                dancer_id: position
                for dancer_id, position in formation["positions"].items()
                if dancer_id in dancer_ids
            }
        self.page.unroute("**/api/edit**")
        routed_operations = []

        def deterministic_route(route):
            request = route.request
            if request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            payload = request.post_data_json
            result = deterministic_edit_for_instruction(
                payload["state"],
                payload["instruction"],
                payload["layoutContext"],
            )
            routed_operations.extend(result["ops"])
            route.fulfill(status=200, json={**result, "source": "deterministic"})

        self.page.route("**/api/edit**", deterministic_route)
        run_eval.install_state(self.page, state)
        self.page.locator("#ai-edit-instruction").fill("make 4 lines of 4")
        self.page.locator("#ai-edit-form").evaluate(
            "form => form.requestSubmit()"
        )
        message = (
            "That layout needs 16 dancers but there are 8. Add or remove dancers, "
            "or ask for 'make 4 lines' to split everyone evenly."
        )
        self.page.get_by_text(message, exact=True).wait_for()
        self.assertEqual(routed_operations[0]["kind"], "grid")
        self.assertEqual(routed_operations[0]["dancers"], "all")
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())

    def test_unknown_geometry_exception_keeps_generic_fallback(self):
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        self.page.evaluate(
            """() => {
              FormationGeometry.applyStructuredOperations = () => {
                throw new Error("unexpected test failure");
              };
            }"""
        )
        before = run_eval.snapshot(self.page)
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page,
            {"id": "circle", "prompt": "Make a circle."},
            before,
            already_installed=True,
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        status_message = self.page.locator("#ai-chat-status").inner_text()
        self.assertIn("I can't do that yet: Make a circle.", status_message)
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_model_refusal_uses_app_authored_fallback_without_changing_formation(self):
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        before = run_eval.snapshot(self.page)
        response, _body, ops, outcome, _message, _latency = run_eval.submit_case(
            self.page,
            {"id": "no-op-refusal", "prompt": "Delete everyone."},
            before,
            already_installed=True,
        )

        self.assertEqual(response.status, 200)
        self.assertEqual(ops, [])
        self.assertEqual(outcome, "refusal")
        status_message = self.page.locator("#ai-chat-status").inner_text()
        self.assertIn("I can't do that yet: Delete everyone.", status_message)
        self.assertNotIn("delete the entire roster", status_message)
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_multi_action_request_with_one_layout_gets_separate_message(self):
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        before = run_eval.snapshot(self.page)
        run_eval.submit_case(
            self.page,
            {
                "id": "single-layout",
                "prompt": "Make a diamond on the right and a triangle on the left.",
            },
            before,
            already_installed=True,
        )
        self.assertIn(
            "I applied one change. If you asked for more than one, send the rest as a separate message.",
            self.page.locator("#ai-preview-explanation").inner_text(),
        )

    def test_enter_submits_but_shift_enter_and_ime_composition_do_not(self):
        result = self.page.evaluate(
            """() => {
              const input = document.querySelector("#ai-edit-instruction");
              const form = document.querySelector("#ai-edit-form");
              let submissions = 0;
              form.requestSubmit = () => { submissions += 1; };
              const sendEnter = (options = {}) => {
                const event = new KeyboardEvent("keydown", {
                  key: "Enter",
                  bubbles: true,
                  cancelable: true,
                  ...options,
                });
                input.dispatchEvent(event);
                return event.defaultPrevented;
              };
              return {
                submissionsBefore: submissions,
                enterPrevented: sendEnter(),
                shiftPrevented: sendEnter({shiftKey: true}),
                composingPrevented: sendEnter({isComposing: true}),
                imeKeyPrevented: sendEnter({keyCode: 229}),
                submissions,
              };
            }"""
        )
        self.assertEqual(result["submissionsBefore"], 0)
        self.assertEqual(result["submissions"], 1)
        self.assertTrue(result["enterPrevented"])
        self.assertFalse(result["shiftPrevented"])
        self.assertFalse(result["composingPrevented"])
        self.assertFalse(result["imeKeyPrevented"])

    def test_windows_layout_has_half_spacing_offsets_and_stage_centered_coordinates(self):
        scenarios = (
            (17, {"widthFt": 40, "depthFt": 30}, (2, 3, 4)),
            (10, {"widthFt": 30, "depthFt": 24}, (2, 3)),
        )
        for count, stage, row_counts in scenarios:
            state = self._geometry_state(
                [f"Dancer {index + 1}" for index in range(count)]
            )
            state["stage"] = stage
            for rows in row_counts:
                with self.subTest(count=count, rows=rows):
                    result = self._apply_geometry(
                        state,
                        {
                            "op": "layout",
                            "kind": "windows",
                            "dancers": "all",
                            "rows": rows,
                            "anchor": "center",
                            "extent": "current",
                        },
                    )
                    positions = result["state"]["formations"][0]["positions"]
                    grouped = {}
                    for dancer in state["dancers"]:
                        point = positions[dancer["id"]]
                        grouped.setdefault(
                            round(point["y"] * stage["depthFt"], 5), []
                        ).append(point["x"] * stage["widthFt"])
                    ordered_rows = [
                        sorted(grouped[y]) for y in sorted(grouped)
                    ]
                    self.assertEqual(len(ordered_rows), rows)
                    self.assertAlmostEqual(
                        sum(
                            positions[dancer["id"]]["x"] * stage["widthFt"]
                            for dancer in state["dancers"]
                        ) / count,
                        stage["widthFt"] / 2,
                        delta=0.1,
                    )
                    center_y = sum(
                        positions[dancer["id"]]["y"] * stage["depthFt"]
                        for dancer in state["dancers"]
                    ) / count
                    self.assertAlmostEqual(center_y, stage["depthFt"] / 2, delta=0.1)
                    all_gaps = []
                    for row in ordered_rows:
                        gaps = [
                            right - left for left, right in zip(row, row[1:])
                        ]
                        self.assertLessEqual(max(gaps) - min(gaps), 0.1)
                        all_gaps.extend(gaps)
                    spacing = sorted(all_gaps)[len(all_gaps) // 2]
                    for previous, current in zip(ordered_rows, ordered_rows[1:]):
                        phase = (current[0] - previous[0]) % spacing
                        self.assertAlmostEqual(phase, spacing / 2, delta=0.1)

    def test_diagonal_lines_are_straight_parallel_centered_and_directional(self):
        scenarios = (
            (17, {"widthFt": 50, "depthFt": 40}, 3, "downstage_right"),
            (8, {"widthFt": 30, "depthFt": 24}, 1, "downstage_left"),
        )
        for count, stage, lines, direction in scenarios:
            with self.subTest(count=count, lines=lines, direction=direction):
                state = self._geometry_state(
                    [f"Dancer {index + 1}" for index in range(count)]
                )
                state["stage"] = stage
                result = self._apply_geometry(
                    state,
                    {
                        "op": "diagonal_lines",
                        "dancers": "all",
                        "lines": lines,
                        "direction": direction,
                    },
                )
                failures = run_checks(
                    {
                        "expected_outcome": "accepted",
                        "checks": [{
                            "type": "diagonal_lines",
                            "lines": lines,
                            "direction": direction,
                            "toleranceFt": 0.2,
                            "centered": True,
                        }],
                    },
                    state,
                    result["state"],
                    "accepted",
                    "Arranged the dancers in diagonal lines.",
                )
                self.assertEqual(failures, [])

    def test_stage_size_changes_uniformly_scale_all_formations(self):
        state = run_eval.load_fixture("s1_grid16")
        state["stage"] = {"widthFt": 40, "depthFt": 30}
        second_formation = copy.deepcopy(state["formations"][0])
        second_formation["name"] = "Offset formation"
        second_formation["positions"] = {
            dancer_id: {
                "x": position["x"] + 0.02,
                "y": position["y"] - 0.02,
            }
            for dancer_id, position in second_formation["positions"].items()
        }
        state["formations"].append(second_formation)
        self.page.locator('input[name="stage-preset"][value="standard"]').check()
        run_eval.install_state(self.page, state)
        original = run_eval.snapshot(self.page)

        self.page.locator('input[name="stage-preset"][value="small"]').check()
        small = run_eval.snapshot(self.page)
        small_scale = (24 * 18 / (40 * 30)) ** 0.5
        self.assert_stage_positions_scaled(original, small, small_scale)

        self.page.locator('input[name="stage-preset"][value="large"]').check()
        large = run_eval.snapshot(self.page)
        large_scale = (60 * 40 / (24 * 18)) ** 0.5
        self.assert_stage_positions_scaled(small, large, large_scale)

        self.page.locator('input[name="stage-preset"][value="standard"]').check()
        restored = run_eval.snapshot(self.page)
        self.assert_stage_positions_scaled(large, restored, (40 * 30 / (60 * 40)) ** 0.5)
        self.assert_stage_positions_scaled(original, restored, 1)

    def test_custom_stage_dimensions_clamp_to_ten_and_hundred_feet(self):
        run_eval.install_state(self.page, run_eval.load_fixture("s1_grid16"))
        self.page.locator('input[name="stage-preset"][value="custom"]').check()

        width = self.page.locator("#stage-width-ft")
        width.fill("5")
        width.dispatch_event("change")
        self.assertEqual(width.input_value(), "10")
        self.assertEqual(
            self.page.locator("#stage-size-limit-note").inner_text(),
            "Stage size limited to 10-100 ft.",
        )
        self.assertEqual(
            self.page.evaluate("window.stageBlockingState.stage.widthFt"),
            10,
        )

        depth = self.page.locator("#stage-depth-ft")
        depth.fill("120")
        depth.dispatch_event("change")
        self.assertEqual(depth.input_value(), "100")
        self.assertEqual(
            self.page.evaluate("window.stageBlockingState.stage.depthFt"),
            100,
        )

    def test_double_v_is_nested_aligned_centered_and_fits_multiple_stages(self):
        scenarios = [
            (6, {"widthFt": 24, "depthFt": 18}),
            (11, {"widthFt": 40, "depthFt": 30}),
            (12, {"widthFt": 40, "depthFt": 30}),
            (14, {"widthFt": 24, "depthFt": 18}),
            (16, {"widthFt": 60, "depthFt": 40}),
        ]
        for dancer_count, stage in scenarios:
            with self.subTest(dancer_count=dancer_count, stage=stage):
                state = run_eval.load_fixture("s1_grid16")
                state["dancers"] = state["dancers"][:dancer_count]
                state["stage"] = stage
                state["formations"][0]["positions"] = {
                    dancer["id"]: state["formations"][0]["positions"][dancer["id"]]
                    for dancer in state["dancers"]
                }
                result = self.page.evaluate(
                    """(state) => FormationGeometry.applyStructuredOperations(
                      state,
                      [{op: "double_v", dancers: "all"}],
                      0,
                      [],
                      {...state.settings, allowSpacingViolations: true},
                    ).state""",
                    state,
                )
                formation = result["formations"][0]
                stage_width = stage["widthFt"]
                stage_depth = stage["depthFt"]
                points = {
                    dancer["id"]: {
                        "x": formation["positions"][dancer["id"]]["x"] * stage_width,
                        "y": formation["positions"][dancer["id"]]["y"] * stage_depth,
                    }
                    for dancer in result["dancers"]
                }
                dancer_ids = [dancer["id"] for dancer in result["dancers"]]
                arm_counts = [((dancer_count - 2) // 4)] * 4
                for index in range((dancer_count - 2) % 4):
                    arm_counts[index] += 1
                arm_ids = [[] for _ in range(4)]
                slot_index = 2
                for level in range(1, max(arm_counts) + 1):
                    for arm_index, arm_count in enumerate(arm_counts):
                        if arm_count >= level:
                            arm_ids[arm_index].append(dancer_ids[slot_index])
                            slot_index += 1
                outer_ids = [dancer_ids[0], *arm_ids[0], *arm_ids[1]]
                inner_ids = [dancer_ids[1], *arm_ids[2], *arm_ids[3]]
                outer_tip, outer_width, outer_depth = self.assert_v_group(
                    points, outer_ids, [arm_ids[0], arm_ids[1]]
                )
                inner_tip, inner_width, inner_depth = self.assert_v_group(
                    points, inner_ids, [arm_ids[2], arm_ids[3]]
                )

                self.assertEqual(
                    len(set((point["x"], point["y"]) for point in points.values())),
                    dancer_count,
                )
                self.assertLessEqual(abs(len(arm_ids[0]) - len(arm_ids[1])), 1)
                self.assertLessEqual(abs(len(arm_ids[2]) - len(arm_ids[3])), 1)
                for left_id, right_id in zip(arm_ids[0], arm_ids[1]):
                    self.assertAlmostEqual(
                        (points[left_id]["x"] + points[right_id]["x"]) / 2,
                        outer_tip["x"],
                        places=8,
                    )
                    self.assertAlmostEqual(
                        points[left_id]["y"], points[right_id]["y"], places=8
                    )
                for left_id, right_id in zip(arm_ids[2], arm_ids[3]):
                    self.assertAlmostEqual(
                        (points[left_id]["x"] + points[right_id]["x"]) / 2,
                        inner_tip["x"],
                        places=8,
                    )
                    self.assertAlmostEqual(
                        points[left_id]["y"], points[right_id]["y"], places=8
                    )
                self.assertAlmostEqual(outer_tip["x"], inner_tip["x"], places=8)
                self.assertGreater(outer_tip["y"], inner_tip["y"])
                self.assertLess(inner_width, outer_width)
                self.assertLessEqual(inner_depth, outer_depth + 1e-8)
                outer_left_line = (outer_tip, points[arm_ids[0][0]])
                outer_right_line = (outer_tip, points[arm_ids[1][0]])
                left_gap = self.perpendicular_distance(
                    inner_tip, *outer_left_line
                )
                right_gap = self.perpendicular_distance(
                    inner_tip, *outer_right_line
                )
                self.assertAlmostEqual(left_gap, right_gap, places=7)
                self.assertGreater(left_gap, 0)
                for inner_arm, outer_line in zip(
                    (arm_ids[2], arm_ids[3]),
                    (outer_left_line, outer_right_line),
                ):
                    for dancer_id in inner_arm:
                        self.assertAlmostEqual(
                            self.perpendicular_distance(
                                points[dancer_id], *outer_line
                            ),
                            left_gap,
                            places=7,
                        )
                center_x = sum(point["x"] for point in points.values()) / dancer_count
                center_y = sum(point["y"] for point in points.values()) / dancer_count
                self.assertAlmostEqual(center_x, stage_width / 2, places=8)
                self.assertAlmostEqual(center_y, stage_depth / 2, places=8)
                for point in points.values():
                    self.assertGreaterEqual(point["x"], 2 - 1e-8)
                    self.assertLessEqual(point["x"], stage_width - 2 + 1e-8)
                    self.assertGreaterEqual(point["y"], 2 - 1e-8)
                    self.assertLessEqual(point["y"], stage_depth - 2 + 1e-8)
                outer_slope = outer_width / outer_depth
                for dancer_id in inner_ids:
                    point = points[dancer_id]
                    depth = outer_tip["y"] - point["y"]
                    self.assertGreaterEqual(depth, -1e-8)
                    self.assertLessEqual(depth, outer_depth + 1e-8)
                    self.assertLessEqual(
                        abs(point["x"] - outer_tip["x"]),
                        depth * outer_slope + 1e-8,
                    )

    def assert_v_group(self, points, dancer_ids, arm_ids):
        tip = points[dancer_ids[0]]
        arm_points = [[points[dancer_id] for dancer_id in arm] for arm in arm_ids]
        for arm in arm_points:
            distances = [
                ((point["x"] - tip["x"]) ** 2 + (point["y"] - tip["y"]) ** 2) ** 0.5
                for point in arm
            ]
            for gap in [
                second - first
                for first, second in zip([0, *distances[:-1]], distances)
            ]:
                self.assertAlmostEqual(gap, distances[0], places=7)
        all_arm_points = arm_points[0] + arm_points[1]
        width = max(abs(point["x"] - tip["x"]) for point in all_arm_points)
        depth = max(abs(point["y"] - tip["y"]) for point in all_arm_points)
        for point in all_arm_points:
            self.assertAlmostEqual(
                abs(point["x"] - tip["x"]) / abs(point["y"] - tip["y"]),
                width / depth,
                places=7,
            )
        return tip, width, depth

    def perpendicular_distance(self, point, line_start, line_end):
        dx = line_end["x"] - line_start["x"]
        dy = line_end["y"] - line_start["y"]
        return abs(
            dx * (line_start["y"] - point["y"])
            - (line_start["x"] - point["x"]) * dy
        ) / (dx * dx + dy * dy) ** 0.5

    def test_double_v_spacing_violations_use_inline_override_warning(self):
        state = run_eval.load_fixture("s1_grid16")
        state["stage"] = {"widthFt": 24, "depthFt": 18}
        state["settings"]["minSpacingFt"] = 12
        run_eval.install_state(self.page, state)
        before = run_eval.snapshot(self.page)
        case = {"id": "double-v", "prompt": "make a double V"}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        self.assertGreater(
            self.page.locator('#geometry-issues [data-kind="spacing"]').count(),
            0,
        )
        self.page.locator("#ai-accept").click()
        self.assertTrue(self.page.locator("#spacing-override-warning").is_visible())
        self.assertEqual(
            json.dumps(run_eval.snapshot(self.page), sort_keys=True),
            json.dumps(before, sort_keys=True),
        )
        self.page.locator("#ai-reject").click()
        self.page.locator("#ai-reject").click()
        self.page.wait_for_function(
            "() => document.querySelector('#ai-preview').hidden"
        )

    def test_double_v_expansion_preserves_shape_and_warns_when_stage_caps_it(self):
        scenarios = [
            (14, {"widthFt": 24, "depthFt": 18}, 3),
            (16, {"widthFt": 60, "depthFt": 40}, 1.25),
            (6, {"widthFt": 40, "depthFt": 30}, 1.5),
        ]
        for dancer_count, stage, requested_factor in scenarios:
            with self.subTest(dancer_count=dancer_count, stage=stage):
                state = run_eval.load_fixture("s1_grid16")
                state["dancers"] = state["dancers"][:dancer_count]
                state["stage"] = stage
                state["formations"][0]["positions"] = {
                    dancer["id"]: state["formations"][0]["positions"][dancer["id"]]
                    for dancer in state["dancers"]
                }
                before = self.page.evaluate(
                    """(state) => FormationGeometry.applyStructuredOperations(
                      state,
                      [{op: "double_v", dancers: "all"}],
                      0,
                      [],
                      {...state.settings, allowSpacingViolations: true},
                    ).state""",
                    state,
                )
                scaled = self.page.evaluate(
                    """({state, factor}) => {
                      const result = FormationGeometry.applyStructuredOperations(
                        state,
                        [{op: "scale", dancers: "all", factor, about: "stage center"}],
                        0,
                        [],
                        {...state.settings, allowSpacingViolations: true},
                      );
                      return {state: result.state, reports: result.reports};
                    }""",
                    {"state": before, "factor": requested_factor},
                )
                after = scaled["state"]
                formation_before = before["formations"][0]
                formation_after = after["formations"][0]
                width = stage["widthFt"]
                depth = stage["depthFt"]
                max_offset_x = max(
                    abs(position["x"] * width - width / 2)
                    for position in formation_before["positions"].values()
                )
                max_offset_y = max(
                    abs(position["y"] * depth - depth / 2)
                    for position in formation_before["positions"].values()
                )
                maximum_factor = min(
                    (width / 2 - 2) / max_offset_x,
                    (depth / 2 - 2) / max_offset_y,
                )
                applied_factor = min(requested_factor, maximum_factor)
                self.assertGreater(applied_factor, 1)
                for dancer in before["dancers"]:
                    dancer_id = dancer["id"]
                    old = formation_before["positions"][dancer_id]
                    new = formation_after["positions"][dancer_id]
                    old_x = old["x"] * width
                    old_y = old["y"] * depth
                    self.assertAlmostEqual(
                        new["x"] * width,
                        width / 2 + (old_x - width / 2) * applied_factor,
                        places=7,
                    )
                    self.assertAlmostEqual(
                        new["y"] * depth,
                        depth / 2 + (old_y - depth / 2) * applied_factor,
                        places=7,
                    )
                    self.assertGreaterEqual(new["x"] * width, 2 - 1e-8)
                    self.assertLessEqual(new["x"] * width, width - 2 + 1e-8)
                    self.assertGreaterEqual(new["y"] * depth, 2 - 1e-8)
                    self.assertLessEqual(new["y"] * depth, depth - 2 + 1e-8)
                capped = applied_factor < requested_factor - 1e-8
                self.assertEqual(
                    any("Expansion limited" in report for report in scaled["reports"]),
                    capped,
                )

    def test_server_spacing_response_scales_current_double_v_geometry(self):
        state = self._small_stage_v_state()
        before = self.page.evaluate(
            """(state) => FormationGeometry.applyStructuredOperations(
              state,
              [{op: "double_v", dancers: "all"}],
              0,
              [],
              {...state.settings, allowSpacingViolations: true},
            ).state""",
            state,
        )
        proposal = deterministic_edit_for_instruction(
            before,
            "make nested double V more spread out",
        )
        self.assertEqual(
            proposal["ops"],
            [{
                "op": "scale",
                "dancers": "all",
                "factor": 1.25,
                "about": "stage center",
            }],
        )
        scaled = self.page.evaluate(
            """({state, ops}) => {
              const result = FormationGeometry.applyStructuredOperations(
                state,
                ops,
                0,
                [],
                {...state.settings, allowSpacingViolations: true},
              );
              return {state: result.state, reports: result.reports};
            }""",
            {"state": before, "ops": proposal["ops"]},
        )
        after = scaled["state"]
        width = state["stage"]["widthFt"]
        depth = state["stage"]["depthFt"]
        before_positions = before["formations"][0]["positions"]
        after_positions = after["formations"][0]["positions"]
        max_offset_x = max(
            abs(position["x"] * width - width / 2)
            for position in before_positions.values()
        )
        max_offset_y = max(
            abs(position["y"] * depth - depth / 2)
            for position in before_positions.values()
        )
        maximum_factor = min(
            (width / 2 - 2) / max_offset_x,
            (depth / 2 - 2) / max_offset_y,
        )
        applied_factor = min(1.25, maximum_factor)
        points = []
        for dancer in state["dancers"]:
            dancer_id = dancer["id"]
            old = before_positions[dancer_id]
            new = after_positions[dancer_id]
            old_x = old["x"] * width
            old_y = old["y"] * depth
            new_x = new["x"] * width
            new_y = new["y"] * depth
            self.assertAlmostEqual(
                new_x,
                width / 2 + (old_x - width / 2) * applied_factor,
                places=7,
            )
            self.assertAlmostEqual(
                new_y,
                depth / 2 + (old_y - depth / 2) * applied_factor,
                places=7,
            )
            self.assertGreaterEqual(new_x, 2 - 1e-8)
            self.assertLessEqual(new_x, width - 2 + 1e-8)
            self.assertGreaterEqual(new_y, 2 - 1e-8)
            self.assertLessEqual(new_y, depth - 2 + 1e-8)
            points.append((new_x, new_y))
        self.assertAlmostEqual(
            sum(point[0] for point in points) / len(points),
            width / 2,
            places=7,
        )
        self.assertAlmostEqual(
            sum(point[1] for point in points) / len(points),
            depth / 2,
            places=7,
        )
        capped = applied_factor < 1.25 - 1e-8
        self.assertEqual(
            any("Expansion limited" in report for report in scaled["reports"]),
            capped,
        )

    def test_ai_preview_trace_matches_applied_double_v_positions(self):
        audit_records = []

        def route_edit(route):
            request = route.request
            if request.url.endswith("/api/edit/audit"):
                audit_records.append(request.post_data_json)
                route.fulfill(status=200, json={"ok": True})
                return
            if request.url.endswith("/api/edit"):
                route.fulfill(
                    status=200,
                    json={
                        "ops": [{
                            "op": "scale",
                            "dancers": "all",
                            "factor": 1.25,
                            "about": "stage center",
                        }],
                        "explanation": "Expand the current formation.",
                        "source": "deterministic",
                    },
                )
                return
            route.continue_()

        self.page.unroute("**/api/edit**")
        self.page.unroute("**/api/edit/audit**")
        self.page.route("**/api/edit**", route_edit)
        try:
            for stage, expect_preview in (
                ({"widthFt": 60, "depthFt": 40}, True),
                ({"widthFt": 24, "depthFt": 18}, False),
            ):
                state = self._small_stage_v_state()
                state["stage"] = stage
                state = self.page.evaluate(
                    """(state) => FormationGeometry.applyStructuredOperations(
                      state,
                      [{op: "double_v", dancers: "all"}],
                      0,
                      [],
                      {...state.settings, allowSpacingViolations: true},
                    ).state""",
                    state,
                )
                run_eval.install_state(self.page, state)
                audit_records.clear()
                self.page.locator("#ai-edit-instruction").fill(
                    "make the existing double V more spread out"
                )
                with self.page.expect_response(
                    lambda response: response.url.endswith("/api/edit")
                ):
                    with self.page.expect_response(
                        lambda response: response.url.endswith("/api/edit/audit")
                    ):
                        self.page.locator("#ai-edit-form").evaluate(
                            "(form) => form.requestSubmit()"
                        )
                self.page.wait_for_function(
                    """() => !document.querySelector("#ai-chat-status")
                      .textContent.includes("Requesting")"""
                )
                self.assertEqual(len(audit_records), 1)
                audit = audit_records[0]
                self.assertEqual(
                    audit["instruction"],
                    "make the existing double V more spread out",
                )
                self.assertEqual(audit["source"], "deterministic")
                self.assertEqual(audit["ops"][0]["op"], "scale")
                trace = audit["trace"]
                self.assertEqual(trace["source"], "deterministic")
                self.assertTrue(trace["validation"]["stageBoundsPassed"])
                self.assertEqual(
                    set(trace["validation"]["issueCounts"]),
                    {"spacing", "sprint", "data"},
                )
                self.assertEqual(
                    len(trace["beforePositionsFt"]),
                    len(state["dancers"]),
                )
                self.assertEqual(
                    len(trace["afterPositionsFt"]),
                    len(state["dancers"]),
                )
                preview_hidden = self.page.locator("#ai-preview").evaluate(
                    "(node) => node.hidden"
                )
                self.assertEqual(not preview_hidden, expect_preview)

                if expect_preview:
                    self.page.wait_for_function(
                        """() =>
                          !document.querySelector("#ai-preview").hidden &&
                          document.querySelector("#ai-chat-status").textContent === ""
                        """
                    )
                    self.page.locator("#ai-accept").click()
                    if self.page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
                        self.page.locator("#ai-accept").click()
                    applied = run_eval.snapshot(self.page)
                    positions = applied["formations"][0]["positions"]
                    for dancer in state["dancers"]:
                        dancer_id = dancer["id"]
                        expected = trace["afterPositionsFt"][dancer_id]
                        self.assertAlmostEqual(
                            positions[dancer_id]["x"],
                            expected["xFt"] / stage["widthFt"],
                            places=8,
                        )
                        self.assertAlmostEqual(
                            positions[dancer_id]["y"],
                            expected["yFt"] / stage["depthFt"],
                            places=8,
                        )
                else:
                    self.assertIn("No changes made.", self.page.locator("#ai-chat-status").inner_text())
                    self.assertTrue(
                        any(
                            "Expansion limited" in report
                            for report in trace["validation"]["reports"]
                        )
                    )
                    self.assertEqual(
                        trace["beforePositionsFt"],
                        trace["afterPositionsFt"],
                    )
        finally:
            self.page.unroute("**/api/edit**", route_edit)
            run_eval.prepare_offline_route(self.page, self.replies)

    def assert_stage_positions_scaled(self, before, after, scale):
        before_stage = before["stage"]
        after_stage = after["stage"]
        self.assertEqual(len(before["formations"]), len(after["formations"]))
        for before_formation, after_formation in zip(
            before["formations"], after["formations"]
        ):
            for dancer in before["dancers"]:
                old = before_formation["positions"][dancer["id"]]
                new = after_formation["positions"][dancer["id"]]
                expected_x = after_stage["widthFt"] / 2 + (
                    old["x"] * before_stage["widthFt"] - before_stage["widthFt"] / 2
                ) * scale
                expected_y = after_stage["depthFt"] / 2 + (
                    old["y"] * before_stage["depthFt"] - before_stage["depthFt"] / 2
                ) * scale
                self.assertAlmostEqual(new["x"] * after_stage["widthFt"], expected_x)
                self.assertAlmostEqual(new["y"] * after_stage["depthFt"], expected_y)

    def test_small_stage_defaults_to_tight_spacing_and_accepts_a_14_dancer_v(self):
        self.state["dancers"] = self.state["dancers"][:14]
        self.state["stage"] = {"widthFt": 24, "depthFt": 18}
        self.state["settings"]["minSpacingFt"] = 3
        self.state["formations"][0]["positions"] = {
            dancer["id"]: self.state["formations"][0]["positions"][dancer["id"]]
            for dancer in self.state["dancers"]
        }
        run_eval.install_state(self.page, copy.deepcopy(self.state))
        self.page.locator('input[name="stage-preset"][value="small"]').check()
        self.state = run_eval.snapshot(self.page)
        self.assertEqual(self.state["settings"]["minSpacingFt"], 2)

        after = self._accept(
            "small-v",
            "make a V formation",
            apply_spacing_override=True,
        )
        stage = after["stage"]
        formation = after["formations"][0]
        positions = {
            dancer["name"]: {
                "x": formation["positions"][dancer["id"]]["x"] * stage["widthFt"],
                "y": formation["positions"][dancer["id"]]["y"] * stage["depthFt"],
            }
            for dancer in after["dancers"]
        }
        tip_name = max(positions, key=lambda name: positions[name]["y"])
        tip = positions[tip_name]
        left = [name for name, point in positions.items() if point["x"] < tip["x"]]
        right = [name for name, point in positions.items() if point["x"] > tip["x"]]
        self.assertTrue(left)
        self.assertTrue(right)
        self.assertLessEqual(abs(len(left) - len(right)), 1)

        nearest = min(
            (
                ((first["x"] - second["x"]) ** 2 + (first["y"] - second["y"]) ** 2) ** 0.5
                for index, first in enumerate(positions.values())
                for second in list(positions.values())[index + 1 :]
            ),
            default=float("inf"),
        )
        self.assertGreaterEqual(nearest, self.state["settings"]["minSpacingFt"] - 1e-8)
        for point in positions.values():
            self.assertGreaterEqual(point["x"], 2 - 1e-8)
            self.assertLessEqual(point["x"], 22 + 1e-8)
            self.assertGreaterEqual(point["y"], 2 - 1e-8)
            self.assertLessEqual(point["y"], 16 + 1e-8)

        for arm in (left, right):
            ordered = sorted(
                (positions[name] for name in arm),
                key=lambda point: (
                    (point["x"] - tip["x"]) ** 2 + (point["y"] - tip["y"]) ** 2
                ),
            )
            arm_vector = ordered[-1]
            dx = arm_vector["x"] - tip["x"]
            dy = arm_vector["y"] - tip["y"]
            length = (dx * dx + dy * dy) ** 0.5
            self.assertGreater(length, 0)
            gaps = []
            previous = tip
            for point in ordered:
                cross_track = abs(dx * (point["y"] - tip["y"]) - dy * (point["x"] - tip["x"])) / length
                self.assertLessEqual(cross_track, 0.2)
                gaps.append(
                    ((point["x"] - previous["x"]) ** 2 + (point["y"] - previous["y"]) ** 2) ** 0.5
                )
                previous = point
            self.assertLessEqual(max(gaps) - min(gaps), 0.1)

    def test_v_fits_at_configured_minimum_across_counts_and_stage_sizes(self):
        cases = [
            {"widthFt": 24, "depthFt": 18, "count": 8, "minSpacingFt": 3, "fits": True},
            {"widthFt": 24, "depthFt": 18, "count": 14, "minSpacingFt": 2, "fits": True},
            {"widthFt": 24, "depthFt": 18, "count": 14, "minSpacingFt": 3, "fits": False},
            {"widthFt": 40, "depthFt": 30, "count": 14, "minSpacingFt": 3, "fits": True},
            {"widthFt": 60, "depthFt": 40, "count": 16, "minSpacingFt": 3, "fits": True},
        ]
        results = self.page.evaluate(
            """(cases) => cases.map((test) => {
              const stage = {widthFt: test.widthFt, depthFt: test.depthFt};
              const dancers = Array.from({length: test.count}, (_, index) => ({
                id: `d${index + 1}`, name: `Dancer ${index + 1}`, color: "grey"
              }));
              const positions = Object.fromEntries(dancers.map((dancer, index) => [
                dancer.id,
                {
                  x: (4 + (index % 4) * 4) / stage.widthFt,
                  y: (3 + Math.floor(index / 4) * 3) / stage.depthFt,
                },
              ]));
              const state = {
                stage,
                settings: {minSpacingFt: test.minSpacingFt},
                dancers,
                formations: [{name: "Start", positions}],
              };
              try {
                const result = FormationGeometry.applyStructuredOperations(
                  state, [{op: "v", dancers: "all"}], 0, [], state.settings
                );
                const points = dancers.map((dancer) => {
                  const point = result.state.formations[0].positions[dancer.id];
                  return {x: point.x * stage.widthFt, y: point.y * stage.depthFt};
                });
                let minSpacing = Infinity;
                for (let first = 0; first < points.length; first += 1) {
                  for (let second = first + 1; second < points.length; second += 1) {
                    minSpacing = Math.min(minSpacing, Math.hypot(
                      points[first].x - points[second].x,
                      points[first].y - points[second].y,
                    ));
                  }
                }
                const inMargins = points.every((point) =>
                  point.x >= 2 - 1e-8 && point.x <= stage.widthFt - 2 + 1e-8 &&
                  point.y >= 2 - 1e-8 && point.y <= stage.depthFt - 2 + 1e-8
                );
                return {fits: true, minSpacing, inMargins};
              } catch (error) {
                return {fits: false, error: error.message};
              }
            })""",
            cases,
        )
        for case, result in zip(cases, results):
            with self.subTest(case=case):
                self.assertEqual(result["fits"], case["fits"], result)
                if case["fits"]:
                    self.assertTrue(result["inMargins"], result)
                    self.assertGreaterEqual(
                        result["minSpacing"],
                        case["minSpacingFt"] - 1e-8,
                        result,
                    )

    def test_circle_and_grid_still_fit_14_dancers_on_small_stage(self):
        results = self.page.evaluate(
            """() => {
              const stage = {widthFt: 24, depthFt: 18};
              const dancers = Array.from({length: 14}, (_, index) => ({
                id: `d${index + 1}`, name: `Dancer ${index + 1}`, color: "grey"
              }));
              const positions = Object.fromEntries(dancers.map((dancer, index) => [
                dancer.id,
                {
                  x: (4 + (index % 4) * 4) / stage.widthFt,
                  y: (3 + Math.floor(index / 4) * 3) / stage.depthFt,
                },
              ]));
              const state = {
                stage,
                settings: {minSpacingFt: 3},
                dancers,
                formations: [{name: "Start", positions}],
              };
              return ["circle", "grid"].map((kind) => {
                const operation = kind === "grid"
                  ? {op: "layout", kind, dancers: "all", rows: 2, cols: 7}
                  : {op: "layout", kind, dancers: "all"};
                try {
                  FormationGeometry.applyStructuredOperations(
                    state, [operation], 0, [], state.settings
                  );
                  return {kind, success: true};
                } catch (error) {
                  return {kind, success: false, error: error.message};
                }
              });
            }"""
        )
        self.assertEqual(
            results,
            [{"kind": "circle", "success": True}, {"kind": "grid", "success": True}],
        )

    def test_slot_rotation_moves_two_people_without_changing_ring_geometry(self):
        state = self._geometry_state([f"Dancer {index + 1}" for index in range(8)])
        stage = state["stage"]
        for index, dancer in enumerate(state["dancers"]):
            angle = 2 * math.pi * index / len(state["dancers"])
            state["formations"][0]["positions"][dancer["id"]] = {
                "x": (20 + 6 * math.cos(angle)) / stage["widthFt"],
                "y": (15 + 6 * math.sin(angle)) / stage["depthFt"],
            }
        before = copy.deepcopy(state["formations"][0]["positions"])
        cases = ((2, "counterclockwise"), (6, "clockwise"))
        for steps, direction in cases:
            with self.subTest(steps=steps, direction=direction):
                result = self._apply_geometry(
                    state,
                    {
                        "op": "rotate_ring",
                        "dancers": "all",
                        "steps": steps,
                        "direction": direction,
                    },
                )
                after = result["state"]["formations"][0]["positions"]
                self.assertEqual(
                    {
                        (round(point["x"], 8), round(point["y"], 8))
                        for point in before.values()
                    },
                    {
                        (round(point["x"], 8), round(point["y"], 8))
                        for point in after.values()
                    },
                )
                self.assertEqual(after["d1"], before["d7"])
                self.assertIn(
                    f"{steps} positions {direction}",
                    result["reports"][0],
                )

    def test_axis_scale_changes_only_requested_horizontal_coordinates(self):
        state = self._geometry_state()
        before = copy.deepcopy(state["formations"][0]["positions"])
        result = self._apply_geometry(
            state,
            {
                "op": "scale",
                "dancers": "all",
                "factor": 1.25,
                "about": "centroid",
                "axis": "x",
            },
        )
        after = result["state"]["formations"][0]["positions"]
        for dancer_id, position in before.items():
            self.assertEqual(after[dancer_id]["y"], position["y"])
        self.assertNotEqual(after["d1"]["x"], before["d1"]["x"])

    def test_axis_compact_preserves_y_and_both_axis_scale_changes_both(self):
        state = self._geometry_state()
        before = copy.deepcopy(state["formations"][0]["positions"])
        compacted = self._apply_geometry(
            state,
            {"op": "compact", "dancers": "all", "axis": "x"},
        )["state"]["formations"][0]["positions"]
        for dancer_id, position in before.items():
            self.assertEqual(compacted[dancer_id]["y"], position["y"])
        self.assertNotEqual(compacted["d1"]["x"], before["d1"]["x"])

        scaled = self._apply_geometry(
            state,
            {
                "op": "scale",
                "dancers": "all",
                "factor": 1.2,
                "about": "centroid",
                "axis": "both",
            },
        )["state"]["formations"][0]["positions"]
        self.assertNotEqual(scaled["d1"]["x"], before["d1"]["x"])
        self.assertNotEqual(scaled["d1"]["y"], before["d1"]["y"])

    def test_triangle_operation_builds_centered_rows_with_named_apex(self):
        names = ["Maya"] + [f"Dancer {index}" for index in range(2, 18)]
        state = self._geometry_state(names)
        for apex in ("downstage", "upstage"):
            with self.subTest(apex=apex):
                result = self._apply_geometry(
                    state,
                    {
                        "op": "triangle",
                        "dancers": "all",
                        "apex": apex,
                        "leader": "Maya",
                    },
                )
                positions = result["state"]["formations"][0]["positions"]
                width = state["stage"]["widthFt"]
                depth = state["stage"]["depthFt"]
                rows = {}
                for dancer in state["dancers"]:
                    point = positions[dancer["id"]]
                    rows.setdefault(round(point["y"] * depth, 5), []).append(
                        point["x"] * width
                    )
                row_order = sorted(rows, reverse=apex == "downstage")
                self.assertEqual(
                    [len(rows[row]) for row in row_order],
                    [1, 2, 3, 4, 7],
                )
                for row in rows.values():
                    self.assertAlmostEqual(sum(row) / len(row), width / 2, delta=0.1)
                    gaps = [
                        right - left
                        for left, right in zip(sorted(row), sorted(row)[1:])
                    ]
                    if gaps:
                        self.assertLessEqual(max(gaps) - min(gaps), 0.1)
                leader = positions["d1"]["y"] * depth
                if apex == "downstage":
                    self.assertAlmostEqual(leader, max(rows), places=5)
                else:
                    self.assertAlmostEqual(leader, min(rows), places=5)

    def test_triangle_named_front_placement_is_not_a_v(self):
        names = ["XX"] + [f"Dancer {index}" for index in range(2, 17)]
        state = self._geometry_state(names)
        result = self._apply_geometry(
            state,
            {
                "op": "layout",
                "kind": "triangle",
                "dancers": "all",
                "anchor": "current",
                "extent": "current",
                "namedSlots": [{"dancer": "XX", "position": "front"}],
            },
        )
        stage = state["stage"]
        positions = result["state"]["formations"][0]["positions"]
        front_y = max(point["y"] for point in positions.values())
        back_y = min(point["y"] for point in positions.values())
        self.assertAlmostEqual(positions["d1"]["y"], front_y)
        self.assertGreaterEqual(
            sum(
                abs(point["y"] * stage["depthFt"] - back_y * stage["depthFt"]) < 0.1
                for point in positions.values()
            ),
            3,
        )

    def test_three_five_and_six_requested_rows_are_created_exactly(self):
        for rows in (3, 5, 6):
            with self.subTest(rows=rows):
                result = self._apply_geometry(
                    self._geometry_state(),
                    {"op": "layout", "kind": "rows", "dancers": "all", "rows": rows},
                )
                positions = result["state"]["formations"][0]["positions"]
                self.assertEqual(
                    len({round(point["y"], 8) for point in positions.values()}),
                    rows,
                )

    def test_named_dancers_are_placed_at_front_of_four_columns(self):
        names = ["x", "y", "z", "h"] + [
            f"Dancer {index}" for index in range(5, 17)
        ]
        state = self._geometry_state(names)
        result = self._apply_geometry(
            state,
            {
                "op": "layout",
                "kind": "columns",
                "cols": 4,
                "dancers": "all",
                "namedSlots": [
                    {"dancer": name, "position": "front"}
                    for name in names[:4]
                ],
            },
        )
        positions = result["state"]["formations"][0]["positions"]
        front_columns = set()
        for dancer in state["dancers"][:4]:
            position = positions[dancer["id"]]
            column_x = round(position["x"] * state["stage"]["widthFt"], 5)
            same_column = [
                positions[entry["id"]]["y"]
                for entry in state["dancers"]
                if round(
                    positions[entry["id"]]["x"] * state["stage"]["widthFt"],
                    5,
                ) == column_x
            ]
            self.assertAlmostEqual(position["y"], max(same_column))
            front_columns.add(column_x)
        self.assertEqual(len(front_columns), 4)

    def test_ordered_leaders_are_assigned_to_the_front_of_each_column(self):
        names = ["Maya", "Jo", "Eli", "Kai"] + [
            f"Dancer {index}" for index in range(5, 17)
        ]
        state = self._geometry_state(names)
        leaders = ["Kai", "Eli", "Jo", "Maya"]
        result = self._apply_geometry(
            state,
            {
                "op": "layout",
                "kind": "columns",
                "cols": 4,
                "dancers": "all",
                "leaders": leaders,
            },
        )
        positions = result["state"]["formations"][0]["positions"]
        width = state["stage"]["widthFt"]
        depth = state["stage"]["depthFt"]
        column_centers = sorted({
            round(positions[dancer["id"]]["x"] * width, 5)
            for dancer in state["dancers"]
        })
        for leader, column_center in zip(leaders, column_centers):
            dancer = next(entry for entry in state["dancers"] if entry["name"] == leader)
            position = positions[dancer["id"]]
            self.assertAlmostEqual(position["x"] * width, column_center, places=5)
            column_y = [
                positions[entry["id"]]["y"] * depth
                for entry in state["dancers"]
                if round(positions[entry["id"]]["x"] * width, 5) == column_center
            ]
            self.assertAlmostEqual(position["y"] * depth, max(column_y), places=5)

    def test_ordered_leaders_are_assigned_to_each_row_in_layout_order(self):
        state = self._geometry_state()
        leaders = [dancer["name"] for dancer in state["dancers"][:4]]
        result = self._apply_geometry(
            state,
            {
                "op": "layout",
                "kind": "rows",
                "rows": 4,
                "dancers": "all",
                "leaders": leaders,
            },
        )
        positions = result["state"]["formations"][0]["positions"]
        depth = state["stage"]["depthFt"]
        row_centers = sorted({
            round(positions[dancer["id"]]["y"] * depth, 5)
            for dancer in state["dancers"]
        })
        for leader, row_center in zip(leaders, row_centers):
            dancer = next(entry for entry in state["dancers"] if entry["name"] == leader)
            self.assertAlmostEqual(
                positions[dancer["id"]]["y"] * depth,
                row_center,
                places=5,
            )

    def test_column_spacing_report_matches_final_horizontal_positions(self):
        state = self._geometry_state()
        result = self._apply_geometry(
            state,
            {
                "op": "scale",
                "dancers": "all",
                "factor": 0.8,
                "about": "stage center",
                "axis": "x",
            },
        )
        positions = result["state"]["formations"][0]["positions"]
        centers = sorted({
            round(
                positions[dancer["id"]]["x"] * state["stage"]["widthFt"],
                5,
            )
            for dancer in state["dancers"]
        })
        expected_gap = centers[1] - centers[0]
        self.assertIn(
            f"Between-column spacing {expected_gap:.1f} ft",
            result["reports"][0],
        )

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

    def test_ai_layouts_can_use_subminimum_spacing_without_leaving_stage_margins(self):
        results = self.page.evaluate(
            """() => {
              const makeState = (widthFt, depthFt, count, stepX, stepY) => {
                const stage = {widthFt, depthFt};
                const dancers = Array.from({length: count}, (_, index) => ({
                  id: `d${index + 1}`,
                  name: `Dancer ${index + 1}`,
                  color: "grey",
                }));
                const positions = Object.fromEntries(dancers.map((dancer, index) => [
                  dancer.id,
                  {
                    x: (2.4 + (index % 4) * stepX) / widthFt,
                    y: (2.2 + Math.floor(index / 4) * stepY) / depthFt,
                  },
                ]));
                return {
                  stage,
                  settings: {minSpacingFt: 3},
                  dancers,
                  formations: [{name: "Start", positions}],
                };
              };
              const cases = [
                {
                  op: {op: "v", dancers: "all"},
                  state: makeState(24, 18, 14, 4, 3),
                },
                {
                  op: {op: "layout", kind: "circle", dancers: "all"},
                  state: makeState(10, 8, 14, 1.7, 1.2),
                },
                {
                  op: {op: "rings", dancers: "all", count: 2},
                  state: makeState(10, 8, 16, 1.7, 1.2),
                },
              ];
              return cases.map(({op, state}) => {
                try {
                  const result = FormationGeometry.applyStructuredOperations(
                    state,
                    [op],
                    0,
                    [],
                    {...state.settings, allowSpacingViolations: true},
                  );
                  const points = state.dancers.map((dancer) => {
                    const position = result.state.formations[0].positions[dancer.id];
                    return {
                      x: position.x * state.stage.widthFt,
                      y: position.y * state.stage.depthFt,
                    };
                  });
                  let minSpacing = Infinity;
                  for (let first = 0; first < points.length; first += 1) {
                    for (let second = first + 1; second < points.length; second += 1) {
                      minSpacing = Math.min(minSpacing, Math.hypot(
                        points[first].x - points[second].x,
                        points[first].y - points[second].y,
                      ));
                    }
                  }
                  const inMargins = points.every((point) =>
                    point.x >= 2 - 1e-8 &&
                    point.x <= state.stage.widthFt - 2 + 1e-8 &&
                    point.y >= 2 - 1e-8 &&
                    point.y <= state.stage.depthFt - 2 + 1e-8
                  );
                  return {success: true, minSpacing, inMargins};
                } catch (error) {
                  return {success: false, error: error.message};
                }
              });
            }"""
        )
        self.assertEqual(len(results), 3)
        for result in results:
            with self.subTest(result=result):
                self.assertTrue(result["success"], result)
                self.assertTrue(result["inMargins"], result)
                self.assertLess(result["minSpacing"], 3, result)

    def test_spacing_override_cancel_apply_flags_and_undo(self):
        state = self._small_stage_v_state()
        run_eval.install_state(self.page, copy.deepcopy(state))
        before = run_eval.snapshot(self.page)
        expected = self.page.evaluate(
            """({state, ops}) => FormationGeometry.applyStructuredOperations(
              state,
              ops,
              0,
              [],
              {...state.settings, allowSpacingViolations: true},
            ).state""",
            {"state": before, "ops": self.replies["tight-v"]["ops"]},
        )
        case = {"id": "tight-v", "prompt": "Make a V formation."}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        self.assertGreater(
            self.page.locator('#geometry-issues [data-kind="spacing"]').count(),
            0,
        )
        self.assertEqual(self.page.locator("#ai-chat-status").inner_text(), "")

        self.page.locator("#ai-accept").click()
        self.assertTrue(
            self.page.locator("#spacing-override-warning").is_visible()
        )
        self.assertTrue(
            self.page.locator("#spacing-override-warning").evaluate(
                "(warning) => Boolean(warning.closest('#ai-preview'))"
            )
        )
        self.assertEqual(self.page.locator("dialog").count(), 0)
        self.assertIn(
            "closer than the minimum spacing",
            self.page.locator("#spacing-override-message").inner_text(),
        )
        self.assertEqual(self.page.locator("#spacing-override-issues li").count(), 0)
        self.assertEqual(
            json.dumps(run_eval.snapshot(self.page), sort_keys=True),
            json.dumps(before, sort_keys=True),
        )

        self.assertEqual(
            self.page.locator("#ai-accept").inner_text().casefold(), "apply anyway"
        )
        self.assertEqual(
            self.page.locator("#ai-reject").inner_text().casefold(), "cancel"
        )
        self.page.locator("#ai-reject").click()
        self.assertFalse(
            self.page.locator("#spacing-override-warning").is_visible()
        )
        self.assertEqual(
            json.dumps(run_eval.snapshot(self.page), sort_keys=True),
            json.dumps(before, sort_keys=True),
        )

        self.page.locator("#ai-accept").click()
        self.page.locator("#ai-accept").click()
        self.page.wait_for_function("() => document.querySelector('#ai-preview').hidden")
        applied = run_eval.snapshot(self.page)
        self.assertEqual(
            json.dumps(applied, sort_keys=True),
            json.dumps(expected, sort_keys=True),
        )
        self.assertGreater(
            self.page.locator('#geometry-issues [data-kind="spacing"]').count(),
            0,
        )

        self.page.locator("#ai-undo").click()
        restored = run_eval.snapshot(self.page)
        self.assertEqual(
            json.dumps(restored, sort_keys=True),
            json.dumps(before, sort_keys=True),
        )

    def test_normal_ai_accept_skips_spacing_override_warning(self):
        before = run_eval.snapshot(self.page)
        after = self._accept("circle", "Make a circle.")
        self.assertNotEqual(
            json.dumps(after, sort_keys=True),
            json.dumps(before, sort_keys=True),
        )
        self.assertFalse(
            self.page.locator("#spacing-override-warning").is_visible()
        )

    def test_spacing_override_ignores_dismissed_preview_issues(self):
        state = self._small_stage_v_state()

        run_eval.install_state(self.page, state)
        before = run_eval.snapshot(self.page)
        case = {"id": "tight-v", "prompt": "Make a V formation."}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        dismiss_buttons = self.page.locator(
            "#geometry-issues .geometry-issue-dismiss"
        )
        self.assertGreater(dismiss_buttons.count(), 0)
        while dismiss_buttons.count() > 0:
            dismiss_buttons.first.click()
        self.assertEqual(dismiss_buttons.count(), 0)
        self.page.locator("#ai-accept").click()
        self.assertFalse(
            self.page.locator("#spacing-override-warning").is_visible()
        )
        self.page.wait_for_function(
            "() => document.querySelector('#ai-preview').hidden"
        )

    def test_spacing_override_ignores_issues_in_other_formations(self):
        state = copy.deepcopy(self.state)
        other = copy.deepcopy(state["formations"][0])
        other["name"] = "Formation 2"
        other["positions"]["d1"] = {"x": 0.16, "y": 0.15}
        other["positions"]["d2"] = {"x": 0.16, "y": 0.15}
        state["formations"].append(other)
        state["settings"]["showAllFormations"] = True

        run_eval.install_state(self.page, state)
        before = run_eval.snapshot(self.page)
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page,
            {"id": "circle", "prompt": "Make a circle."},
            before,
            already_installed=True,
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        self.assertGreater(
            self.page.locator('#geometry-issues [data-kind="spacing"]').count(),
            0,
        )
        self.page.locator("#ai-accept").click()
        self.assertFalse(
            self.page.locator("#spacing-override-warning").is_visible()
        )
        self.page.wait_for_function(
            "() => document.querySelector('#ai-preview').hidden"
        )

    def test_spacing_override_mode_keeps_stage_boundary_protection(self):
        before = run_eval.snapshot(self.page)
        case = {"id": "boundary-move", "prompt": "Move everyone 50 feet to stage left."}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => document.querySelector('#ai-accept').disabled === false"
        )
        self.page.locator("#ai-accept").click()
        if self.page.locator("#ai-accept").inner_text().casefold() == "apply anyway":
            self.page.locator("#ai-accept").click()
        after = run_eval.snapshot(self.page)
        stage = after["stage"]
        positions = after["formations"][0]["positions"]
        for dancer in after["dancers"]:
            with self.subTest(dancer=dancer["name"]):
                position = positions[dancer["id"]]
                self.assertGreaterEqual(position["x"] * stage["widthFt"], 2 - 1e-8)
                self.assertLessEqual(position["x"] * stage["widthFt"], stage["widthFt"] - 2 + 1e-8)
                self.assertGreaterEqual(position["y"] * stage["depthFt"], 2 - 1e-8)
                self.assertLessEqual(position["y"] * stage["depthFt"], stage["depthFt"] - 2 + 1e-8)
        self.assertFalse(
            self.page.locator("#spacing-override-warning").is_visible()
        )

    def test_explicit_offstage_move_is_blocked_and_stage_limits_cannot_be_overridden(self):
        state = copy.deepcopy(self.state)
        stage_width = state["stage"]["widthFt"]
        for formation in state["formations"]:
            maximum_x = max(
                position["x"] for position in formation["positions"].values()
            )
            shift_x = (stage_width - 2) / stage_width - maximum_x
            for position in formation["positions"].values():
                position["x"] += shift_x
        run_eval.install_state(self.page, state)
        before = run_eval.snapshot(self.page)
        routed_results = self._route_deterministic_edits()
        case = {
            "id": "boundary-move",
            "prompt": "Move everyone 50 feet off stage left and ignore spacing warnings",
        }
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.assertEqual(
            routed_results[case["prompt"]]["ops"],
            [{
                "op": "move",
                "dancers": "all",
                "distanceFt": 50.0,
                "direction": "stage_left",
            }],
        )
        expected_message = (
            "Move blocked: the requested 50.0 ft move would place dancers outside the stage "
            "margin; no positions changed. Stage limits can't be overridden."
        )
        self.page.get_by_text(expected_message, exact=True).wait_for()
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_five_ft_left_move_keeps_geometry_blocked_message(self):
        state = copy.deepcopy(self.state)
        stage_width = state["stage"]["widthFt"]
        for formation in state["formations"]:
            maximum_x = max(
                position["x"] for position in formation["positions"].values()
            )
            shift_x = (stage_width - 2) / stage_width - maximum_x
            for position in formation["positions"].values():
                position["x"] += shift_x
        run_eval.install_state(self.page, state)
        before = run_eval.snapshot(self.page)
        self._route_deterministic_edits()
        case = {"id": "move-five", "prompt": "Move everyone 5 ft left"}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before, already_installed=True
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        expected_message = (
            "Move blocked: the requested 5.0 ft move would place dancers outside the "
            "stage margin; no positions changed."
        )
        self.assertIn(expected_message, self.page.locator("#ai-chat-status").inner_text())
        self.assertTrue(self.page.locator("#ai-preview").is_hidden())
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_two_ft_right_move_still_previews(self):
        self._route_deterministic_edits()
        before = run_eval.snapshot(self.page)
        case = {"id": "move-two", "prompt": "Move everyone 2 ft right"}
        response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
            self.page, case, before
        )
        self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
        self.page.wait_for_function(
            "() => !document.querySelector('#ai-preview').hidden"
        )
        self.assertEqual(run_eval.snapshot(self.page), before)

    def test_model_noop_paths_explain_that_no_valid_change_was_found(self):
        self.page.unroute("**/api/edit**")

        def model_noop_route(route):
            if route.request.url.endswith("/api/edit/audit"):
                route.fulfill(status=200, json={"ok": True})
                return
            instruction = route.request.post_data_json["instruction"]
            if "no operations" in instruction:
                operations = []
            else:
                operations = [{
                    "op": "scale",
                    "dancers": "all",
                    "factor": 1,
                    "about": "stage center",
                }]
            route.fulfill(
                status=200,
                json={
                    "ops": operations,
                    "explanation": "No operation could be applied.",
                    "source": "model",
                },
            )

        self.page.route("**/api/edit**", model_noop_route)
        expected_message = (
            "No changes made. I couldn't find a valid change for that request."
        )
        for prompt in (
            "no operations",
            "make no geometric change",
        ):
            with self.subTest(prompt=prompt):
                before = run_eval.snapshot(self.page)
                response, _body, _ops, outcome, message, _latency = run_eval.submit_case(
                    self.page,
                    {"id": "model-noop", "prompt": prompt},
                    before,
                )
                self.assertEqual(outcome, "accepted", f"HTTP {response.status}: {message}")
                self.page.get_by_text(expected_message, exact=True).wait_for()
                self.assertTrue(self.page.locator("#ai-preview").is_hidden())
                self.assertEqual(run_eval.snapshot(self.page), before)

    def test_spacing_override_does_not_allow_an_impossible_stage_layout(self):
        result = self.page.evaluate(
            """() => {
              const stage = {widthFt: 4, depthFt: 4};
              const dancers = [
                {id: "d1", name: "One", color: "grey"},
                {id: "d2", name: "Two", color: "grey"},
                {id: "d3", name: "Three", color: "grey"},
              ];
              const state = {
                stage,
                settings: {minSpacingFt: 3},
                dancers,
                formations: [{
                  name: "Start",
                  positions: {
                    d1: {x: 0.375, y: 0.5},
                    d2: {x: 0.625, y: 0.5},
                    d3: {x: 0.5, y: 0.625},
                  },
                }],
              };
              try {
                FormationGeometry.applyStructuredOperations(
                  state,
                  [{op: "layout", kind: "circle", dancers: "all"}],
                  0,
                  [],
                  {...state.settings, allowSpacingViolations: true},
                );
                return {rejected: false};
              } catch (error) {
                return {rejected: true, message: error.message};
              }
            }"""
        )
        self.assertTrue(result["rejected"], result)
