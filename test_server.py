import json
import os
import tempfile
import unittest
from unittest.mock import patch

from server import (
    EditRequestError,
    ModelResponseError,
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
    def test_request_requires_selected_formation_and_instruction(self):
        payload = example_payload()
        payload["formationIndex"] = 2
        with self.assertRaises(EditRequestError):
            validate_edit_request(payload)

        payload = example_payload()
        payload["instruction"] = "  "
        with self.assertRaises(EditRequestError):
            validate_edit_request(payload)

    def test_model_output_ignores_unknown_ids_and_clamps_known_positions(self):
        payload = example_payload()
        result = validate_model_edit(
            {
                "positions": {
                    "d01": {"x": -0.5, "y": 1.4},
                    "not-a-dancer": "ignored",
                },
                "explanation": "Maya moved.\nCloser to Jo.",
            },
            payload["state"],
            0,
        )
        self.assertEqual(result["positions"], {"d01": {"x": 0.0, "y": 1.0}})
        self.assertEqual(result["explanation"], "Maya moved. Closer to Jo.")

    def test_model_output_rejects_bad_positions_and_non_json_contract(self):
        payload = example_payload()
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {"positions": {"d01": {"x": "left", "y": 0.5}}, "explanation": "Move."},
                payload["state"],
                0,
            )
        with self.assertRaises(ModelResponseError):
            validate_model_edit(
                {
                    "positions": {"d01": {"x": 0.5, "y": 0.5}},
                    "explanation": "Move.",
                    "roster": [],
                },
                payload["state"],
                0,
            )

    def test_model_request_sends_full_state_and_returns_only_valid_moves(self):
        payload = example_payload()
        provider_result = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "positions": {
                                    "d01": {"x": 0.35, "y": 0.5},
                                    "unknown": {"x": 0, "y": 0},
                                },
                                "explanation": "Maya moves toward Jo.",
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

        result = request_model_edit(payload, "test-key", open_url=fake_open_url)
        request, timeout = calls[0]
        request_body = json.loads(request.data)
        sent_context = json.loads(request_body["messages"][1]["content"])
        self.assertEqual(timeout, 60)
        self.assertEqual(sent_context["state"]["dancers"][0]["name"], "Maya")
        self.assertEqual(sent_context["state"]["dancers"][0]["color"], "--color-dancer-grey")
        self.assertEqual(sent_context["formationIndex"], 0)
        self.assertEqual(sent_context["instruction"], payload["instruction"])
        self.assertEqual(result["positions"], {"d01": {"x": 0.35, "y": 0.5}})

    def test_invalid_provider_json_is_rejected(self):
        payload = example_payload()
        provider_result = {
            "choices": [{"message": {"content": "not valid json"}}]
        }

        with self.assertRaises(ModelResponseError):
            request_model_edit(
                payload,
                "test-key",
                open_url=lambda _request, timeout: MockResponse(provider_result),
            )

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
