"""Exercise the model/game boundary without credentials, network access, or a live save."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import baseline
from parsnip import TrialError
from test_parsnip import Farm


def reply(name="use", **args):
    """Build a completed provider reply with a reasoning record and one tool call."""
    return {"model": baseline.MODEL, "status": "completed", "usage": {"input_tokens": 99},
            "output": [{"type": "reasoning"}, {"type": "function_call", "name": name,
                       "arguments": json.dumps(args)}]}


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.farm = Farm()
        # The real mod waits for the animation before returning this read-only reply.
        self.farm.get_tile_info = Mock(return_value='{"position":[11,8]}')
        self.events = []
        self.sequence = [reply("choose_item", slot_index=3), reply(direction="right"),
                         reply("choose_item", slot_index=2), reply("interact", direction="right"),
                         reply("choose_item", slot_index=0), reply(direction="right")]

    def episode(self, decide):
        return baseline.run_episode(self.farm, decide, self.events.append)

    def test_wins_on_call_twelve_with_updated_observations(self):
        decide = Mock(side_effect=[reply("choose_item", slot_index=0)] * 6 + self.sequence)
        self.assertEqual(self.episode(decide), "success")
        self.assertEqual(decide.call_count, 12)
        last_input = decide.call_args.args[0]
        self.assertEqual(last_input["farm"]["target"]["crop"], "dry parsnip")
        self.assertEqual(last_input["history"][-1]["selected_slot"], 0)
        self.assertEqual(self.events[-1]["farm"]["target"]["crop"], "watered parsnip")
        self.assertEqual(self.farm.get_tile_info.call_count, 12)

    def test_dry_target_exhausts_budget_even_with_watered_neighbor(self):
        decide = Mock(side_effect=self.sequence[:4] + [reply("choose_item", slot_index=0)] * 8)
        self.assertEqual(self.episode(decide), "exhausted")
        self.assertEqual(decide.call_count, 12)
        self.assertEqual(self.events[-1]["farm"]["target"]["crop"], "dry parsnip")

    def test_invalid_or_multiple_actions_consume_turn_without_mutating_game(self):
        double = reply(direction="right")
        double["output"].append(double["output"][-1])
        bad_json = reply(direction="right")
        bad_json["output"][-1]["arguments"] = "{"
        invalid = [double, bad_json, reply("choose_item", slot_index=True),
                   reply("choose_item", slot_index=4), reply("load_game", index=0),
                   reply(direction="east", extra=0)]
        decide = Mock(side_effect=invalid * 2)
        self.assertEqual(self.episode(decide), "exhausted")
        self.assertEqual(decide.call_count, 12)
        self.farm.get_tile_info.assert_not_called()
        self.assertFalse(self.farm.actions)
        self.assertIn("rejected", decide.call_args.args[0]["history"][0])

    def test_occupied_target_never_calls_provider(self):
        self.farm.tile["object_at_tile"] = "Stone"
        decide = Mock()
        with self.assertRaisesRegex(TrialError, "occupied"):
            self.episode(decide)
        decide.assert_not_called()

    def test_lost_game_reply_after_action_is_never_replayed(self):
        self.farm.get_tile_info.side_effect = TimeoutError
        decide = Mock(side_effect=self.sequence)
        with self.assertRaises(TimeoutError):
            self.episode(decide)
        self.assertEqual(decide.call_count, 1)
        self.assertEqual(self.farm.selected, 3)
        self.assertEqual(self.events[-1]["event"], "dispatch")

    def test_projected_state_omits_personal_fields_and_distant_crops(self):
        state = json.loads(self.farm.observe())
        state["Player"]["Name"] = "PRIVATE-FARMER"
        state["Screenshot"] = "PRIVATE-PIXELS"
        state["Crops"][0]["private_marker"] = "PRIVATE-CROP"
        view = baseline.farm_view(state, (11, 8))
        self.assertNotIn("PRIVATE", json.dumps(view))
        self.assertEqual(view["target"]["crop"], "no crop")

    def test_inconsistent_crop_record_cannot_score(self):
        self.farm.crops[0]["position"]["X"] = 11
        with self.assertRaisesRegex(TrialError, "disagree"):
            baseline.farm_view(json.loads(self.farm.observe()), (11, 8))

    def test_other_species_does_not_score_as_parsnip(self):
        self.farm.crops[0].update(position="11, 8", id="475")
        self.farm.tile["crop_at_tile"] = {"seed_id": "475"}
        view = baseline.farm_view(json.loads(self.farm.observe()), (11, 8))
        self.assertEqual(view["target"]["crop"], "other crop")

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
        result.read.return_value = json.dumps(self.sequence[0]).encode()
        self.assertEqual(baseline.request_action({"turn": 1}, key="dummy"), self.sequence[0])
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
