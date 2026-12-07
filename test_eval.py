import io
import json
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

import run_eval  # noqa: E402
import server  # noqa: E402


class FakeResponse:
    def __init__(self, body, status=200):
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def getcode(self):
        return self.status

    def read(self, _size=-1):
        return self.body


def provider_body(reply, completion_tokens=17, finish_reason="stop"):
    return json.dumps(
        {
            "choices": [{
                "message": {"content": reply},
                "finish_reason": finish_reason,
            }],
            "usage": {"completion_tokens": completion_tokens},
        }
    ).encode()


class LiveModelCaptureTests(unittest.TestCase):
    def test_force_model_bypasses_only_the_eval_deterministic_shortcut(self):
        original = server.deterministic_edit_for_instruction
        capture = run_eval.LiveModelCapture(
            server,
            open_url=lambda _request, timeout: FakeResponse(
                provider_body('{"ops": []}')
            ),
            sleep=lambda _seconds: None,
        )

        capture.install(force_model=True)
        try:
            self.assertIsNot(
                server.deterministic_edit_for_instruction,
                original,
            )
        finally:
            capture.restore()

        self.assertIs(server.deterministic_edit_for_instruction, original)
    def test_captures_raw_reply_parsed_json_metadata_and_exact_error(self):
        raw_reply = "prefix {\"ops\": []} suffix"
        parsed = {"ops": []}
        exact_error = "Operation 1 uses unknown op 'teleport'."
        capture = run_eval.LiveModelCapture(
            server,
            open_url=lambda _request, timeout: FakeResponse(
                provider_body(raw_reply, completion_tokens=29, finish_reason="length")
            ),
            sleep=lambda _seconds: None,
        )

        with capture.open_url(object(), timeout=60) as response:
            response.read()
        capture._log_model_reply(
            2,
            raw_reply,
            parsed,
            server.ModelResponseError(exact_error),
        )

        record = capture.since(0)[0]
        self.assertEqual(record["provider_http_statuses"], [200])
        self.assertEqual(record["completion_tokens"], 29)
        self.assertEqual(record["finish_reason"], "length")
        self.assertEqual(record["raw_model_reply"], raw_reply)
        self.assertTrue(record["parsed_json_available"])
        self.assertEqual(record["parsed_json"], parsed)
        self.assertEqual(record["validation_or_parse_error"], exact_error)
        self.assertNotIn("headers", record)
        self.assertNotIn("api_key", record)

    def test_captures_parse_error_when_no_json_was_produced(self):
        raw_reply = "not json"
        exact_error = "The model reply did not contain a JSON object."
        capture = run_eval.LiveModelCapture(
            server,
            open_url=lambda _request, timeout: FakeResponse(
                provider_body(raw_reply)
            ),
            sleep=lambda _seconds: None,
        )

        with capture.open_url(object(), timeout=60) as response:
            response.read()
        capture._log_model_reply(
            1,
            raw_reply,
            server._UNPARSED,
            server.ModelResponseError(exact_error),
        )

        record = capture.since(0)[0]
        self.assertFalse(record["parsed_json_available"])
        self.assertIsNone(record["parsed_json"])
        self.assertEqual(record["validation_or_parse_error"], exact_error)

    def test_retries_upstream_429_and_5xx_once(self):
        for status in (429, 503):
            with self.subTest(status=status):
                calls = []
                sleeps = []

                def open_url(_request, timeout):
                    calls.append(timeout)
                    if len(calls) == 1:
                        raise HTTPError(
                            "https://provider.invalid",
                            status,
                            "upstream error",
                            {},
                            io.BytesIO(b""),
                        )
                    return FakeResponse(provider_body('{"ops": []}'))

                capture = run_eval.LiveModelCapture(
                    server,
                    open_url=open_url,
                    sleep=sleeps.append,
                )
                with capture.open_url(object(), timeout=60) as response:
                    response.read()

                record = capture.since(0)[0]
                self.assertEqual(calls, [60, 60])
                self.assertEqual(
                    sleeps, [run_eval.UPSTREAM_RETRY_PAUSE_SECONDS]
                )
                self.assertEqual(
                    record["provider_http_statuses"], [status, 200]
                )

    def test_does_not_retry_upstream_error_more_than_once(self):
        calls = []

        def open_url(_request, timeout):
            calls.append(timeout)
            raise HTTPError(
                "https://provider.invalid",
                502,
                "upstream error",
                {},
                io.BytesIO(b""),
            )

        capture = run_eval.LiveModelCapture(
            server,
            open_url=open_url,
            sleep=lambda _seconds: None,
        )
        with self.assertRaises(HTTPError):
            capture.open_url(object(), timeout=60)
        self.assertEqual(calls, [60, 60])


if __name__ == "__main__":
    unittest.main()
