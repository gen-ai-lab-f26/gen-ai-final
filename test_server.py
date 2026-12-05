import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError

from server import (
    AppHandler,
    EditRequestError,
    ModelResponseError,
    deterministic_edit_for_instruction,
    parse_model_reply,
    request_model_edit,
    validate_edit_request,
    validate_model_edit,
    load_dotenv,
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
        self.assertIn('"region":"upstage"', system_prompt)
        self.assertIn('"op":"rings","dancers":"all","count":2', system_prompt)
        self.assertIn('"op":"add_dancers","count":4', system_prompt)
        self.assertIn('"op":"set_color","dancers":"back row"', system_prompt)
        self.assertIn("[AI layout context]", output.getvalue())
        self.assertIn("[AI model ops, attempt 1]", output.getvalue())
        self.assertEqual(result["ops"][0]["op"], "move_group_to")

    def test_invalid_provider_json_is_rejected(self):
        payload = example_payload()
        invalid_reply = '{"ops": }'
        provider_result = {"choices": [{"message": {"content": invalid_reply}}]}
        calls = []

        def fake_open_url(request, timeout):
            calls.append(json.loads(request.data))
            return MockResponse(provider_result)

        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(ModelResponseError):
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

    def test_edit_audit_logs_ops_resolved_names_and_assertion_failures(self):
        audit = {
            "ops": [{"op": "layout", "kind": "circle", "dancers": "back row"}],
            "selectorResolutions": [
                {"operation": 1, "selector": "back row", "names": ["Maya", "Jo"]}
            ],
            "assertionFailure": "Maya shares a slot with Jo.",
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
        self.assertIn("[AI edit assertion failure]", logs)
        self.assertIn("Maya shares a slot with Jo.", logs)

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
