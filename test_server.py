import base64
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from functools import partial
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from server import (
    AppHandler,
    EditRequestError,
    ModelResponseError,
    deterministic_edit_for_instruction,
    parse_model_reply,
    request_model_edit,
    validate_edit_request,
    validate_model_edit,
    validate_revision_feedback,
    validate_runtime_configuration,
    load_dotenv,
    main,
)


def example_payload():
    return {
        "state": {
            "stage": {"widthFt": 40, "depthFt": 30},
            "settings": {"minSpacingFt": 3, "maxSpeedFtPerSec": 6},
            "dancers": [
                {"id": "d01", "name": "Maya", "color": "--color-dancer-grey"},
                {"id": "d02", "name": "Jo", "color": "--color-dancer-red"},
            ],
            "formations": [
                {
                    "name": "Formation 1",
                    "positions": {
                        "d01": {"x": 0.25, "y": 0.5},
                        "d02": {"x": 0.75, "y": 0.5},
                    },
                }
            ],
        },
        "formationIndex": 0,
        "instruction": "Move Maya closer to Jo.",
        "layoutContext": {
            "centroid": {"xFt": 20, "yFt": 15},
            "boundingBox": {
                "minXFt": 10,
                "maxXFt": 30,
                "minYFt": 15,
                "maxYFt": 15,
                "widthFt": 20,
                "heightFt": 0,
            },
            "medianNearestNeighborFt": 20,
            "rowCount": 1,
            "columnCount": 2,
            "allowedArea": {
                "minXFt": 2,
                "maxXFt": 38,
                "minYFt": 2,
                "maxYFt": 28,
                "widthFt": 36,
                "heightFt": 26,
            },
        },
    }


class MockResponse:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit):
        return json.dumps(self.value).encode("utf-8")


class EditApiTests(unittest.TestCase):
    def test_static_handler_only_exposes_app_assets(self):
        handler = object.__new__(AppHandler)
        root = os.path.dirname(os.path.abspath(__file__))
        self.assertEqual(handler.translate_path("/"), os.path.join(root, "index.html"))
        for path in ("/.env", "/server.py", "/README.md", "/evals/cases.json"):
            with self.subTest(path=path):
                self.assertEqual(
                    handler.translate_path(path),
                    os.path.join(root, "__blockr_static_file_not_found__"),
                )

    def test_shared_access_code_is_required_and_checked_as_basic_auth(self):
        with patch.dict(
            os.environ,
            {
                "BLOCKR_REQUIRE_ACCESS_CODE": "true",
                "BLOCKR_ACCESS_CODE": "example-tester-code",
            },
        ):
            handler = object.__new__(AppHandler)
            handler.headers = {
                "Authorization": "Basic "
                + base64.b64encode(b"tester:example-tester-code").decode("ascii")
            }
            self.assertTrue(handler.has_valid_access())
            handler.headers = {
                "Authorization": "Basic "
                + base64.b64encode(b"tester:wrong-code").decode("ascii")
            }
            self.assertFalse(handler.has_valid_access())

        with patch.dict(
            os.environ,
            {
                "BLOCKR_REQUIRE_ACCESS_CODE": "true",
                "BLOCKR_ACCESS_CODE": "",
            },
        ):
            with self.assertRaisesRegex(RuntimeError, "BLOCKR_ACCESS_CODE is required"):
                validate_runtime_configuration()
        with patch.dict(
            os.environ,
            {
                "BLOCKR_REQUIRE_ACCESS_CODE": "true",
                "BLOCKR_ACCESS_CODE": "too-short",
            },
        ):
            with self.assertRaisesRegex(RuntimeError, "at least 16 characters"):
                validate_runtime_configuration()

    def test_public_server_requires_access_and_hides_non_app_files(self):
        class QuietAppHandler(AppHandler):
            def log_message(self, _format, *_args):
                pass

        with patch.dict(
            os.environ,
            {
                "BLOCKR_REQUIRE_ACCESS_CODE": "true",
                "BLOCKR_ACCESS_CODE": "example-tester-code",
            },
        ):
            httpd = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                partial(QuietAppHandler, directory=os.path.dirname(os.path.abspath(__file__))),
            )
            thread = threading.Thread(target=httpd.serve_forever)
            thread.start()
            base_url = f"http://127.0.0.1:{httpd.server_port}"

            def status(path, authorization=None, method="GET"):
                headers = (
                    {"Authorization": authorization}
                    if authorization
                    else {}
                )
                request = Request(f"{base_url}{path}", headers=headers, method=method)
                try:
                    with urlopen(request, timeout=2) as response:
                        if path not in {"/.env", "/server.py"}:
                            response.read()
                        return response.status
                except HTTPError as error:
                    error.read()
                    return error.code

            authorized = "Basic " + base64.b64encode(
                b"tester:example-tester-code"
            ).decode("ascii")
            try:
                self.assertEqual(status("/"), 401)
                self.assertEqual(status("/", authorized), 200)
                self.assertEqual(status("/app.js", authorized), 200)
                self.assertEqual(status("/.env", authorized), 404)
                self.assertEqual(status("/server.py", authorized), 404)
                self.assertEqual(status("/api/edit", method="POST"), 401)
            finally:
                httpd.shutdown()
                thread.join(timeout=2)
                httpd.server_close()

    def test_server_uses_render_host_and_assigned_port(self):
        with patch.dict(
            os.environ,
            {
                "HOST": "0.0.0.0",
                "PORT": "12345",
                "BLOCKR_REQUIRE_ACCESS_CODE": "false",
            },
        ), patch("server.ThreadingHTTPServer") as mock_server:
            with redirect_stdout(io.StringIO()):
                main()
        self.assertEqual(mock_server.call_args.args[0], ("0.0.0.0", 12345))

    def test_plain_grid_request_is_centered_and_remove_operation_validates(self):
        state = example_payload()["state"]
        result = deterministic_edit_for_instruction(
            state,
            "make 1 line of 2",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["ops"][0]["anchor"], "center")

        accepted = validate_model_edit(
            {"ops": [
                {"op": "remove_dancers", "dancers": ["Jo"]},
                {"op": "v", "dancers": "all", "openingAngleDeg": 90},
            ]},
            state,
            0,
            "Remove Jo and reshape everyone else into a V.",
            [],
        )
        self.assertEqual(accepted["ops"][1]["op"], "v")

    def test_double_v_request_uses_dedicated_operation_and_requires_six_dancers(self):
        state = example_payload()["state"]
        for index in range(3, 7):
            dancer_id = f"d{index:02}"
            state["dancers"].append(
                {
                    "id": dancer_id,
                    "name": f"Dancer {index}",
                    "color": "--color-dancer-grey",
                }
            )
            state["formations"][0]["positions"][dancer_id] = {
                "x": index / 8,
                "y": index / 8,
            }

        result = deterministic_edit_for_instruction(state, "make a double V formation")
        self.assertEqual(result["ops"], [{
            "op": "double_v",
            "dancers": [dancer["name"] for dancer in state["dancers"]],
        }])
        validated = validate_model_edit(
            {"ops": [{"op": "double_v", "dancers": "all"}]},
            state,
            0,
            "make a double V",
        )
        self.assertEqual(validated["ops"][0]["op"], "double_v")
        spread_existing = deterministic_edit_for_instruction(
            state,
            "make the double V formation more spread out",
        )
        self.assertEqual(
            spread_existing["ops"],
            [{
                "op": "scale",
                "dancers": "all",
                "factor": 1.25,
                "about": "stage center",
            }],
        )
        make_double_v_more_spread = deterministic_edit_for_instruction(
            state,
            "make a double V more spread out",
        )
        self.assertEqual(
            make_double_v_more_spread["ops"],
            [{
                "op": "scale",
                "dancers": "all",
                "factor": 1.25,
                "about": "stage center",
            }],
        )
        explicitly_create_and_spread = deterministic_edit_for_instruction(
            state,
            "create a new double V and spread it out",
        )
        self.assertEqual(
            [operation["op"] for operation in explicitly_create_and_spread["ops"]],
            ["double_v", "scale"],
        )
        nested_follow_up = deterministic_edit_for_instruction(
            state,
            "make nested double V more spread out",
        )
        self.assertEqual(nested_follow_up["ops"][0]["op"], "scale")
        generic_follow_up = deterministic_edit_for_instruction(
            state,
            "make it more spread out",
        )
        self.assertEqual(generic_follow_up["ops"][0]["op"], "scale")
        for instruction in (
            "make this formation more spread out",
            "space them out",
            "give everyone more room",
            "widen it",
            "make the formation less cramped",
            "a bit more space",
            "increase dancer spacing",
            "more spread out",
            "spread out a bit more",
            "open up the formation",
        ):
            with self.subTest(instruction=instruction):
                result = deterministic_edit_for_instruction(state, instruction)
                self.assertEqual(
                    result["ops"],
                    [{
                        "op": "scale",
                        "dancers": "all",
                        "factor": 1.25,
                        "about": "stage center",
                    }],
                )
        for instruction in (
            "make this less spread out",
            "make the formation less spread out",
            "make it tighter",
            "bring everyone closer together",
            "make the dancers closer together",
            "make the front row less spread out",
        ):
            with self.subTest(instruction=instruction):
                result = deterministic_edit_for_instruction(state, instruction)
                expected_dancers = (
                    "front row"
                    if "front row" in instruction
                    else "all"
                )
                expected_about = (
                    "centroid"
                    if expected_dancers == "front row"
                    else "stage center"
                )
                self.assertEqual(
                    result["ops"],
                    [{
                        "op": "scale",
                        "dancers": expected_dancers,
                        "factor": 0.8,
                        "about": expected_about,
                    }],
                )
        broad_stage_request = deterministic_edit_for_instruction(
            state,
            "spread everyone out across the stage",
        )
        self.assertIsNone(broad_stage_request)
        new_shape_request = deterministic_edit_for_instruction(
            state,
            "create a new V and spread it out",
        )
        self.assertIsNone(new_shape_request)

        too_few_dancers = {
            **state,
            "dancers": state["dancers"][:5],
        }
        with self.assertRaisesRegex(ModelResponseError, "at least six dancers"):
            validate_model_edit(
                {"ops": [{"op": "double_v", "dancers": "all"}]},
                too_few_dancers,
                0,
                "make a double V",
            )

    def test_grid_request_selects_requested_roster_count_and_center_anchor(self):
        state = example_payload()["state"]
        state["dancers"].extend(
            [
                {
                    "id": f"d{index:02}",
                    "name": f"Dancer {index}",
                    "color": "--color-dancer-grey",
                }
                for index in range(3, 22)
            ]
        )
        result = deterministic_edit_for_instruction(
            state,
            "make 4 lines of 4 dancers, equally spaced and centered at the middle",
        )
        self.assertIsNotNone(result)
        operation = result["ops"][0]
        self.assertEqual((operation["rows"], operation["cols"]), (4, 4))
        self.assertEqual(
            operation["dancers"],
            [dancer["name"] for dancer in state["dancers"][:16]],
        )
        self.assertEqual(operation["anchor"], "center")
        self.assertEqual(
            result["explanation"],
            "Moved 16 of 21 dancers; 5 stayed where they were.",
        )

    def test_even_row_request_is_deterministic_instead_of_trusting_model_explanation(self):
        state = example_payload()["state"]
        result = deterministic_edit_for_instruction(
            state,
            "Make each line evenly spaced",
        )
        self.assertEqual(
            result["ops"],
            [{"op": "distribute_rows", "dancers": ["Maya", "Jo"]}],
        )

    def test_front_row_spread_uses_group_scale(self):
        state = example_payload()["state"]
        instruction = "spread the front row farther apart"
        result = deterministic_edit_for_instruction(
            state,
            instruction,
        )
        self.assertEqual(
            result["ops"],
            [{
                "op": "scale",
                "dancers": "front row",
                "factor": 1.25,
                "about": "centroid",
            }],
        )
        self.assertEqual(
            validate_model_edit(result, state, 0, instruction)["ops"],
            result["ops"],
        )

    def test_abstract_transformation_requests_are_left_for_ai_interpretation(self):
        state = example_payload()["state"]
        for instruction in (
            "make each line staggered horizontally",
            "make the lines (horizontal) staggered",
            "make the formation less rigid",
            "spread everyone out more naturally",
        ):
            with self.subTest(instruction=instruction):
                self.assertIsNone(deterministic_edit_for_instruction(state, instruction))

        instruction = "make the lines (horizontal) staggered"
        result = validate_model_edit(
            {
                "ops": [{
                    "op": "stagger_rows",
                    "dancers": "all",
                    "offsetFt": 2,
                    "direction": "stage_right",
                }],
                "explanation": "Offset alternating horizontal lines.",
            },
            state,
            0,
            instruction,
        )
        self.assertEqual(result["ops"][0]["op"], "stagger_rows")

    def test_composed_geometric_plan_and_revision_feedback_are_validated(self):
        payload = example_payload()
        operations = [
            {
                "op": "stagger_rows",
                "dancers": "all",
                "offsetFt": 2,
                "direction": "stage_right",
            },
            {"op": "scale", "dancers": "all", "factor": 1.1, "about": "centroid"},
            {"op": "rotate", "dancers": "all", "degrees": 5, "about": "stage center"},
            {"op": "distribute_rows", "dancers": "all"},
            {"op": "move_group_to", "dancers": "all", "region": "center"},
        ]
        plan = validate_model_edit(
            {"ops": operations},
            payload["state"],
            payload["formationIndex"],
            payload["instruction"],
        )
        self.assertEqual(plan["ops"], operations)
        feedback = validate_revision_feedback(
            {
                "plan": operations,
                "failure": "rotate: Maya is outside the 2 ft stage margin.",
            },
            payload["state"],
            payload["formationIndex"],
            payload["instruction"],
            [],
        )
        self.assertEqual(feedback["plan"], operations)
        with self.assertRaisesRegex(EditRequestError, "500 characters"):
            validate_revision_feedback(
                {"plan": operations, "failure": "x" * 501},
                payload["state"],
                payload["formationIndex"],
                payload["instruction"],
                [],
            )

    def test_revision_feedback_is_included_in_model_context(self):
        payload = example_payload()
        feedback = {
            "plan": [{
                "op": "rotate",
                "dancers": "all",
                "degrees": 90,
                "about": "stage center",
            }],
            "failure": "Maya is outside the 2 ft stage margin.",
        }
        raw_reply = json.dumps({
            "ops": [{
                "op": "rotate",
                "dancers": "all",
                "degrees": 30,
                "about": "centroid",
            }],
            "explanation": "Adjusted the rotation to stay within the stage.",
        })
        calls = []

        def fake_open_url(request, timeout):
            calls.append(json.loads(request.data))
            return MockResponse({"choices": [{"message": {"content": raw_reply}}]})

        with redirect_stdout(io.StringIO()):
            result = request_model_edit(
                payload,
                "test-key",
                open_url=fake_open_url,
                revision_feedback=feedback,
            )
        sent_context = json.loads(calls[0]["messages"][1]["content"])
        self.assertEqual(sent_context["revisionFeedback"], feedback)
        self.assertIn("revisionFeedback", calls[0]["messages"][0]["content"])
        self.assertEqual(result["ops"][0]["degrees"], 30)

    def test_request_requires_selected_formation_and_instruction(self):
        payload = example_payload()
        payload["formationIndex"] = 2
        with self.assertRaises(EditRequestError):
            validate_edit_request(payload)

    def test_request_requires_valid_layout_context(self):
        payload = example_payload()
        payload["layoutContext"]["rowCount"] = 0
        with self.assertRaisesRegex(EditRequestError, "rowCount"):
            validate_edit_request(payload)

        payload = example_payload()
        payload["instruction"] = "  "
        with self.assertRaises(EditRequestError):
            validate_edit_request(payload)

    def test_model_output_returns_validated_operations(self):
        payload = example_payload()
        result = validate_model_edit(
            {
                "ops": [{"op": "swap", "a": "Maya", "b": "Jo"}],
                "explanation": "Maya moved.\nCloser to Jo.",
            },
            payload["state"],
            0,
        )
        self.assertEqual(result["ops"], [{"op": "swap", "a": "Maya", "b": "Jo"}])
        self.assertEqual(result["explanation"], "Maya moved. Closer to Jo.")

    def test_relative_move_requires_positive_distance_and_supported_direction(self):
        state = example_payload()["state"]
        operation = {
            "op": "move",
            "dancers": ["Maya"],
            "distanceFt": 4,
            "direction": "stage_right",
        }
        self.assertEqual(
            validate_model_edit({"ops": [operation]}, state, 0)["ops"],
            [operation],
        )
        for invalid in (
            {**operation, "distanceFt": 0},
            {**operation, "distanceFt": -1},
            {**operation, "direction": "left"},
        ):
            with self.subTest(operation=invalid), self.assertRaises(ModelResponseError):
                validate_model_edit({"ops": [invalid]}, state, 0)

    def test_selector_operations_validate_and_require_selected_context(self):
        payload = example_payload()
        operations = [
            {"op": "distribute_rows", "dancers": "all"},
            {"op": "distribute_columns", "dancers": ["Maya", "Jo"], "toleranceFt": 1.5},
            {"op": "move_group_to", "dancers": "front row", "region": "stage_right"},
            {"op": "layout", "kind": "grid", "dancers": "all", "rows": 1, "cols": 2},
        ]
        result = validate_model_edit(
            {"ops": operations, "explanation": "Formation adjusted."},
            payload["state"],
            0,
        )
        self.assertEqual(result["ops"], operations)
        with self.assertRaisesRegex(ModelResponseError, "no dancers are selected"):
            validate_model_edit(
                {"ops": [{"op": "layout", "kind": "line", "dancers": "selected"}]},
                payload["state"],
                0,
            )
        self.assertEqual(
            validate_model_edit(
                {"ops": [{"op": "layout", "kind": "line", "dancers": "selected"}]},
                payload["state"],
                0,
                selected_dancer_names=["Maya"],
            )["ops"][0]["dancers"],
            "selected",
        )

    def test_adjacent_pairs_require_distinct_selected_known_dancers(self):
        state = example_payload()["state"]
        operation = {
            "op": "layout",
            "kind": "grid",
            "dancers": "all",
            "rows": 1,
            "cols": 2,
            "adjacentPairs": [{"dancers": ["Maya", "Jo"], "row": "front"}],
        }
        self.assertEqual(
            validate_model_edit({"ops": [operation]}, state, 0)["ops"],
            [operation],
        )
        for pair in (
            {"dancers": ["Maya", "Unknown"]},
            {"dancers": ["Maya", "Maya"]},
            {"dancers": ["Maya", "Jo"], "row": "middle"},
            {"dancers": ["Maya", "Jo"], "unexpected": True},
        ):
            invalid_operation = {**operation, "adjacentPairs": [pair]}
            with self.subTest(pair=pair), self.assertRaises(ModelResponseError):
                validate_model_edit({"ops": [invalid_operation]}, state, 0)

    def test_composable_shape_addition_and_color_operations_validate(self):
        payload = example_payload()
        operations = [
            {"op": "v", "dancers": "all"},
            {"op": "tidy", "shape": "v", "dancers": "all"},
            {"op": "scale", "dancers": "all", "factor": 0.75, "about": "stage center"},
            {"op": "compact", "dancers": "selected"},
        ]
        with self.assertRaisesRegex(ModelResponseError, "no dancers are selected"):
            validate_model_edit(
                {"ops": operations, "explanation": ""},
                payload["state"],
                0,
            )
        payload["state"]["dancers"].extend(
            [
                {"id": "d03", "name": "Alex", "color": "orange"},
                {"id": "d04", "name": "Avery", "color": "yellow"},
                {"id": "d05", "name": "Casey", "color": "green"},
                {"id": "d06", "name": "Eli", "color": "blue"},
            ]
        )
        for dancer in payload["state"]["dancers"][2:]:
            payload["state"]["formations"][0]["positions"][dancer["id"]] = {
                "x": 0.3,
                "y": 0.5,
            }
        operations = [
            {"op": "rings", "dancers": "all", "count": 2},
            {"op": "add_dancers", "count": 2, "names": ["Finley", "Lee"]},
            {"op": "set_color", "dancers": ["Finley", "Lee"], "color": "ink"},
            {"op": "add_formation", "copyFrom": "current", "name": "Finale"},
            {"op": "layout", "dancers": "all", "kind": "grid", "rows": 2, "cols": 4},
        ]
        result = validate_model_edit(
            {"ops": operations, "explanation": "Ready."},
            payload["state"],
            0,
        )
        self.assertEqual(result["ops"], operations)
        with self.assertRaisesRegex(ModelResponseError, "color must be one of"):
            validate_model_edit(
                {
                    "ops": [
                        {"op": "set_color", "dancers": "all", "color": "ultraviolet"}
                    ]
                },
                payload["state"],
                0,
            )

    def test_wide_layout_requires_clear_spread_request(self):
        payload = example_payload()
        operation = {
            "op": "layout",
            "kind": "grid",
            "dancers": "all",
            "rows": 1,
            "cols": 2,
            "extent": "wide",
        }
        with self.assertRaisesRegex(ModelResponseError, "only when the request clearly asks"):
            validate_model_edit(
                {"ops": [operation], "explanation": ""},
                payload["state"],
                0,
                "Make a neat grid.",
            )
        result = validate_model_edit(
            {"ops": [operation], "explanation": ""},
            payload["state"],
            0,
            "Spread everyone across the stage.",
        )
        self.assertEqual(result["ops"], [operation])

    def test_reply_wrapped_in_code_fences_is_parsed(self):
        parsed = parse_model_reply(
            'Here is the result:\n```json\n{"ops": [], "explanation": "No changes."}\n```\n'
        )
        self.assertEqual(parsed, {"ops": [], "explanation": "No changes."})

    def test_extra_top_level_keys_are_ignored_and_missing_explanation_is_empty(self):
        payload = example_payload()
        result = validate_model_edit(
            {
                "ops": [{"op": "swap", "a": "Maya", "b": "Jo"}],
                "trace": "ignored",
            },
            payload["state"],
            0,
        )
        self.assertEqual(result["ops"], [{"op": "swap", "a": "Maya", "b": "Jo"}])
        self.assertEqual(result["explanation"], "")

    def test_unknown_operation_name_is_rejected(self):
        payload = example_payload()
        with self.assertRaisesRegex(ModelResponseError, "unknown op"):
            validate_model_edit(
                {"ops": [{"op": "teleport"}], "explanation": ""},
                payload["state"],
                0,
            )

    def test_invalid_json_reply_is_rejected(self):
        with self.assertRaisesRegex(ModelResponseError, "invalid JSON"):
            parse_model_reply('{"ops": }')

    def test_model_output_rejects_unknown_names_bad_numbers_and_raw_coordinates(self):
        payload = example_payload()
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {
                    "ops": [{"op": "swap", "a": "Maya", "b": "Unknown"}],
                    "explanation": "Swap.",
                },
                payload["state"],
                0,
            )
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {
                    "ops": [{"op": "move", "dancers": ["Maya"], "dxFt": float("nan"), "dyFt": 1}],
                    "explanation": "Move.",
                },
                payload["state"],
                0,
            )
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {
                    "positions": {"d01": {"x": 0.5, "y": 0.5}},
                    "explanation": "Move.",
                },
                payload["state"],
                0,
            )
        with self.assertRaisesRegex(ModelResponseError, "raw coordinates"):
            validate_model_edit(
                {
                    "ops": [
                        {"op": "add_formation", "position": [0.5, 0.5]}
                    ]
                },
                payload["state"],
                0,
            )
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {"ops": [{"op": "teleport"}], "explanation": "Move."},
                payload["state"],
                0,
            )

    def test_empty_operations_are_valid_when_model_cannot_fulfill_request(self):
        payload = example_payload()
        result = validate_model_edit(
            {"ops": [], "explanation": "This request cannot be expressed as an operation."},
            payload["state"],
            0,
        )
        self.assertEqual(result["ops"], [])

    def test_model_request_sends_feet_context_and_returns_operations(self):
        payload = example_payload()
        payload["selectedDancerIds"] = ["d01"]
        provider_result = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "ops": [
                                    {
                                        "op": "move_group_to",
                                        "dancers": "selected",
                                        "region": "stage_right",
                                    }
                                ],
                                "explanation": "Move selected dancers.",
                            }
                        )
                    }
                }
            ]
        }
        calls = []

        def fake_open_url(request, timeout):
            calls.append((request, timeout))
            return MockResponse(provider_result)

        output = io.StringIO()
        with redirect_stdout(output):
            result = request_model_edit(
                payload,
                "test-key",
                model="example/model",
                open_url=fake_open_url,
            )
        request, timeout = calls[0]
        request_body = json.loads(request.data)
        sent_context = json.loads(request_body["messages"][1]["content"])
        self.assertEqual(timeout, 60)
        self.assertEqual(request_body["model"], "example/model")
        self.assertEqual(sent_context["stage"], {"widthFt": 40, "depthFt": 30})
        self.assertEqual(sent_context["layoutContext"], payload["layoutContext"])
        self.assertEqual(sent_context["dancers"][0]["name"], "Maya")
        self.assertEqual(sent_context["dancers"][0]["positionFt"], {"x": 10.0, "y": 15.0})
        self.assertEqual(sent_context["selectedDancers"], ["Maya"])
        self.assertEqual(sent_context["rosterCount"], 2)
        self.assertEqual(sent_context["formationCount"], 1)
        self.assertEqual(sent_context["allowedColorIds"], sorted({
            "grey", "red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "ink"
        }))
        self.assertEqual(sent_context["instruction"], payload["instruction"])
        system_prompt = request_body["messages"][0]["content"]
        self.assertIn("audience's LEFT", system_prompt)
        self.assertIn("Never return coordinates", system_prompt)
        self.assertIn('"kind":"grid","rows":4,"cols":4', system_prompt)
        self.assertIn('"extent":"wide"', system_prompt)
        self.assertIn('"op":"remove_dancers","dancers":["Jo"]', system_prompt)
        self.assertIn('"op":"remove_dancers","dancers":["Alex"]', system_prompt)
        self.assertIn('"op":"double_v","dancers":"all"', system_prompt)
        self.assertIn('"region":"upstage"', system_prompt)
        self.assertIn('"op":"rings","dancers":"all","count":2', system_prompt)
        self.assertIn('"op":"add_dancers","count":4', system_prompt)
        self.assertIn('"op":"set_color","dancers":"back row"', system_prompt)
        self.assertIn('"make the lines (horizontal) staggered"', system_prompt)
        self.assertIn('"op":"stagger_rows","dancers":"all","offsetFt":2', system_prompt)
        self.assertIn(
            "Do not refuse a requested layout only because dancer spacing may fall below minimum",
            system_prompt,
        )
        self.assertIn("Stage margins and valid positions remain hard constraints", system_prompt)
        self.assertIn("[AI layout context]", output.getvalue())
        self.assertIn("[AI model ops, attempt 1]", output.getvalue())
        self.assertEqual(result["ops"][0]["op"], "move_group_to")

    def test_invalid_provider_json_is_rejected(self):
        payload = example_payload()
        invalid_reply = '{"ops": }'
        provider_result = {
            "choices": [{"message": {"content": invalid_reply}}],
            "usage": {"cost": 0.001, "prompt_tokens": 10, "completion_tokens": 2},
        }
        calls = []

        def fake_open_url(request, timeout):
            calls.append(json.loads(request.data))
            return MockResponse(provider_result)

        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(ModelResponseError) as raised:
            request_model_edit(
                payload,
                "test-key",
                open_url=fake_open_url,
            )
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1]["messages"][-2]["content"], invalid_reply)
        self.assertIn("invalid JSON", calls[1]["messages"][-1]["content"])
        self.assertIn("[AI model reply raw, attempt 1]", output.getvalue())
        self.assertNotIn("test-key", output.getvalue())
        self.assertEqual(
            raised.exception.usage,
            {"cost": 0.002, "prompt_tokens": 20, "completion_tokens": 4},
        )

    def test_model_reply_with_fences_is_logged_and_validated(self):
        payload = example_payload()
        raw_reply = (
            'Sure:\n```json\n{"ops":[{"op":"swap","a":"Maya","b":"Jo"}],'
            '"explanation":"Swap."}\n```\n'
        )
        provider_result = {"choices": [{"message": {"content": raw_reply}}]}
        output = io.StringIO()
        with redirect_stdout(output):
            result = request_model_edit(
                payload,
                "test-key",
                open_url=lambda _request, timeout: MockResponse(provider_result),
            )
        self.assertEqual(result["ops"][0]["op"], "swap")
        self.assertIn("[AI model reply parsed JSON, attempt 1]", output.getvalue())
        self.assertIn('[AI model ops, attempt 1] [{"op": "swap"', output.getvalue())
        self.assertIn("[AI layout context]", output.getvalue())

    def test_invalid_operation_gets_one_corrective_retry(self):
        payload = example_payload()
        replies = [
            '{"ops":[{"op":"teleport"}],"explanation":"Move."}',
            '{"ops":[{"op":"swap","a":"Maya","b":"Jo"}],"explanation":"Swap."}',
        ]
        requests = []

        def fake_open_url(request, timeout):
            requests.append(json.loads(request.data))
            content = replies[len(requests) - 1]
            return MockResponse({"choices": [{"message": {"content": content}}]})

        output = io.StringIO()
        with redirect_stdout(output):
            result = request_model_edit(payload, "test-key", open_url=fake_open_url)
        self.assertEqual(len(requests), 2)
        self.assertEqual(result["ops"][0]["op"], "swap")
        self.assertEqual(requests[1]["messages"][-2]["content"], replies[0])
        self.assertIn("unknown op", requests[1]["messages"][-1]["content"])
        self.assertIn("[AI model validation error, attempt 1]", output.getvalue())

    def test_provider_usage_is_aggregated_across_corrective_retry(self):
        payload = example_payload()
        replies = [
            {
                "choices": [{"message": {"content": '{"ops":[{"op":"teleport"}]}'}}],
                "usage": {"cost": 0.002, "prompt_tokens": 10, "completion_tokens": 4},
            },
            {
                "choices": [{
                    "message": {
                        "content": '{"ops":[{"op":"swap","a":"Maya","b":"Jo"}],'
                        '"explanation":"Swap."}'
                    }
                }],
                "usage": {"cost": 0.003, "prompt_tokens": 20, "completion_tokens": 5},
            },
        ]
        call_count = 0

        def fake_open_url(_request, timeout):
            self.assertEqual(timeout, 60)
            nonlocal call_count
            response = replies[call_count]
            call_count += 1
            return MockResponse(response)

        with redirect_stdout(io.StringIO()):
            result = request_model_edit(payload, "test-key", open_url=fake_open_url)
        self.assertEqual(
            result["usage"],
            {
                "cost": 0.005,
                "prompt_tokens": 30,
                "completion_tokens": 9,
            },
        )

    def test_edit_audit_logs_ops_resolved_names_and_assertion_failures(self):
        audit = {
            "instruction": "Make the current formation more spread out.",
            "source": "model",
            "ops": [{"op": "layout", "kind": "circle", "dancers": "back row"}],
            "selectorResolutions": [
                {"operation": 1, "selector": "back row", "names": ["Maya", "Jo"]}
            ],
            "assertionFailure": "Maya shares a slot with Jo.",
            "trace": {
                "instruction": "Make the current formation more spread out.",
                "source": "model",
                "beforePositionsFt": {
                    "d01": {"xFt": 10, "yFt": 15},
                    "d02": {"xFt": 30, "yFt": 15},
                },
                "afterPositionsFt": {
                    "d01": {"xFt": 8, "yFt": 15},
                    "d02": {"xFt": 32, "yFt": 15},
                },
                "validation": {
                    "stageBoundsPassed": True,
                    "issueCounts": {"spacing": 1, "sprint": 0, "data": 0},
                    "reports": [],
                },
            },
        }
        body = json.dumps(audit).encode("utf-8")
        handler = object.__new__(AppHandler)
        handler.path = "/api/edit/audit"
        handler.headers = {"Content-Length": str(len(body))}
        handler.rfile = io.BytesIO(body)
        responses = []
        handler.send_json = lambda status, data: responses.append((status, data))

        output = io.StringIO()
        with redirect_stdout(output):
            handler.do_POST()

        self.assertEqual(responses, [(200, {"ok": True})])
        logs = output.getvalue()
        self.assertIn("[AI edit ops]", logs)
        self.assertIn('"kind": "circle"', logs)
        self.assertIn("[AI edit selector resolutions]", logs)
        self.assertIn('"names": ["Maya", "Jo"]', logs)
        self.assertIn("[AI edit outcome]", logs)
        self.assertIn('"source": "model"', logs)
        self.assertIn("[AI edit trace]", logs)
        self.assertIn('"xFt": 8', logs)
        self.assertIn("[AI edit assertion failure]", logs)
        self.assertIn("Maya shares a slot with Jo.", logs)

    def test_api_edit_logs_deterministic_source_and_returns_scale_operation(self):
        expected_ops = [{
            "op": "scale",
            "dancers": "all",
            "factor": 1.25,
            "about": "stage center",
        }]
        logs = []
        for instruction in (
            "make the existing double V more spread out",
            "make this formation more spread out",
            "spread out a bit more",
        ):
            with self.subTest(instruction=instruction):
                payload = example_payload()
                payload["instruction"] = instruction
                body = json.dumps(payload).encode("utf-8")
                handler = object.__new__(AppHandler)
                handler.path = "/api/edit"
                handler.headers = {"Content-Length": str(len(body))}
                handler.rfile = io.BytesIO(body)
                handler.require_access = lambda: True
                responses = []
                handler.send_json = lambda status, data: responses.append((status, data))

                output = io.StringIO()
                with redirect_stdout(output):
                    handler.do_POST()

                self.assertEqual(len(responses), 1)
                status, response = responses[0]
                self.assertEqual(status, 200)
                self.assertEqual(response["source"], "deterministic")
                self.assertEqual(response["ops"], expected_ops)
                logs.append(output.getvalue())
        self.assertIn("[AI edit request]", "".join(logs))
        self.assertIn("[AI edit source=deterministic ops]", "".join(logs))

    def test_json_mode_unsupported_falls_back_without_response_format(self):
        payload = example_payload()
        valid_result = {
            "choices": [{"message": {"content": '{"ops":[],"explanation":"No edit."}'}}]
        }
        requests = []

        def fake_open_url(request, timeout):
            requests.append(json.loads(request.data))
            if len(requests) == 1:
                body = json.dumps(
                    {"error": {"message": "response_format is not supported"}}
                ).encode("utf-8")
                raise HTTPError(
                    request.full_url,
                    400,
                    "Bad Request",
                    {},
                    io.BytesIO(body),
                )
            return MockResponse(valid_result)

        output = io.StringIO()
        with redirect_stdout(output):
            result = request_model_edit(payload, "test-key", open_url=fake_open_url)
        self.assertEqual(result["ops"], [])
        self.assertIn("response_format", requests[0])
        self.assertNotIn("response_format", requests[1])

    def test_dotenv_does_not_override_existing_environment(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as file:
            file.write("OPENROUTER_API_KEY=example\nOPENROUTER_MODEL=example-model\n")
            file.flush()
            with patch.dict(os.environ, {"OPENROUTER_API_KEY": "existing"}, clear=False):
                load_dotenv(file.name)
                self.assertEqual(os.environ["OPENROUTER_API_KEY"], "existing")
                self.assertEqual(os.environ["OPENROUTER_MODEL"], "example-model")


if __name__ == "__main__":
    unittest.main()
