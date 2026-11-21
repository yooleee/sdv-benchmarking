"""Exercise the model/game boundary without credentials, network access, or a live save."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import baseline
from parsnip import TrialError


def reply(name="use", **args):
    """Build a completed provider reply with a reasoning record and one tool call."""
    return {"model": baseline.MODEL, "status": "completed", "usage": {"input_tokens": 99},
            "output": [{"type": "reasoning"}, {"type": "function_call", "name": name,
                       "arguments": json.dumps(args)}]}


class BaselineTests(unittest.TestCase):
    def test_key_presence_and_missing_key(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("OPENAI_API_KEY=dummy-test-value\n", encoding="utf-8")
            self.assertEqual(baseline.read_key(path), "dummy-test-value")
            path.write_text("OTHER=value\n", encoding="utf-8")
            with self.assertRaisesRegex(TrialError, "empty or missing"):
                baseline.read_key(path)

    @patch("baseline.TimedHTTPSConnection")
    def test_timeout_identifies_each_https_stage_without_request_content(self, connect):
        for method, stage in (("connect", "connect"), ("request", "send"),
                              ("getresponse", "response_headers"), ("read", "response_body")):
            with self.subTest(stage=stage):
                conn = Mock()
                connect.return_value = conn
                response = conn.getresponse.return_value
                response.status = 200
                getattr(response if method == "read" else conn, method).side_effect = TimeoutError("private")
                with self.assertRaises(TimeoutError) as caught:
                    baseline.request_action({"note": "private"}, key="private")
                details = caught.exception.transport_details
                self.assertEqual(details["stage"], stage)
                self.assertNotIn("private", json.dumps(details))
                conn.close.assert_called_once()

    @patch("baseline.TimedHTTPSConnection")
    def test_one_https_request_with_only_auth_header_containing_key(self, connect):
        conn = connect.return_value
        result = conn.getresponse.return_value
        result.status = 200
        expected = reply("choose_item", slot_index=3)
        result.read.return_value = json.dumps(expected).encode()
        self.assertEqual(baseline.request_action({"turn": 1}, key="dummy"), expected)
        method, path, body, headers = conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/responses"))
        self.assertEqual(headers["Authorization"], "Bearer dummy")
        self.assertNotIn(b"dummy", body)
        payload = json.loads(body)
        self.assertEqual(payload["model"], "gpt-6-luna")
        self.assertFalse(payload["parallel_tool_calls"])
        self.assertEqual(payload["tool_choice"], "required")
        result.status = 429
        with self.assertRaisesRegex(TrialError, "HTTP 429"):
            baseline.request_action({"turn": 2}, key="dummy")
        self.assertEqual(conn.request.call_count, 2)
        self.assertEqual(conn.close.call_count, 2)


if __name__ == "__main__":
    unittest.main()
