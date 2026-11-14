"""Exercise both experimental entry points without accessing a game or provider."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pilot
import reasoning_replay as experiment
from parsnip import TrialError
from test_pilot import Game, response


class ReasoningTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "experiment"
        self.stdout = redirect_stdout(StringIO())
        self.stdout.__enter__()
        self.addCleanup(self.stdout.__exit__, None, None, None)
        folder = self.root / "Example_123"
        folder.mkdir()
        self.save = folder / folder.name
        self.save.write_text('<SaveGame><year>1</year><currentSeason>spring</currentSeason>'
                             '<dayOfMonth>1</dayOfMonth><uniqueIDForThisGame>123</uniqueIDForThisGame></SaveGame>')
        (folder / "SaveGameInfo").write_text("<Farmer/>")
        self.archive = self.root / "archive.jsonl"
        self.header = {"event": "start", "instructions": "Original wording.", "model": experiment.MODEL,
                       "reasoning_effort": "low", "max_output_tokens": 512, "tools": pilot.TOOLS}
        self.inputs = {"turn": 172, "call_limit": 4500,
                       "world": {"location": "Farm", "position": [67, 17], "menu": {"type": "No Menu"},
                                 "selected_slot": 0, "inventory": [{"name": "Watering Can", "water_left": 13}],
                                 "tiles": [{"position": [67, 18], "crop": {"seed_id": "472"}, "watered": False}]}}
        self.source_request = {"event": "request", "turn": 172, "input": self.inputs}
        self.archive.write_text('\n'.join(map(json.dumps, [self.header, self.source_request])))

    def run_replay(self):
        experiment.main(["replay", "--archive", str(self.archive), "--run", "--output", str(self.output)])

    def test_replay_matches_actual_http_bodies_and_scores_first_action(self):
        with patch.object(experiment, "read_key", return_value="dummy"), patch("baseline.TimedHTTPSConnection") as conn:
            remote = conn.return_value.getresponse.return_value
            remote.status = 200
            reply = response("use", direction="down", current_plan=None)
            reply["usage"] = {"output_tokens_details": {"reasoning_tokens": 7}}
            remote.read.return_value = json.dumps(reply).encode()
            self.run_replay()
            sent = [json.loads(call.args[2]) for call in conn.return_value.request.call_args_list]
        self.assertEqual([p.pop("reasoning")["effort"] for p in sent], ["low", "medium"] * 10)
        self.assertTrue(all(p == sent[0] for p in sent))
        self.assertEqual(sent[0]["input"], json.dumps(self.inputs))
        self.assertEqual(sent[0]["instructions"], self.header["instructions"])
        self.assertEqual(sent[0]["tools"], self.header["tools"])
        self.assertEqual(sent[0]["max_output_tokens"], 4096)
        rows = experiment.load_events(self.output / "decisions.jsonl")
        self.assertEqual(sum(r["correct"] for r in rows), 20)

    def test_replay_stops_on_three_zero_medium_responses(self):
        reply = response("use", direction="up", current_plan=None)
        reply["usage"] = {"output_tokens_details": {"reasoning_tokens": 0}}
        with patch.object(experiment, "read_key"), patch.object(experiment, "request_action", return_value=reply) as api:
            with self.assertRaisesRegex(TrialError, "three medium"):
                self.run_replay()
        self.assertEqual(api.call_count, 6)
        self.assertEqual(len(experiment.load_events(self.output / "decisions.jsonl")), 6)

    def test_incomplete_or_http_failure_stops_and_keeps_partial_record(self):
        for status in ("incomplete", "http"):
            self.output = self.root / status
            with self.subTest(status=status), patch.object(experiment, "read_key"), patch.object(experiment, "request_action") as api:
                if status == "http":
                    api.side_effect = TrialError("OpenAI returned HTTP 429.")
                else:
                    api.return_value = {"status": status}
                with self.assertRaises(TrialError):
                    self.run_replay()
                self.assertEqual(api.call_count, 1)
                self.assertEqual(len(experiment.load_events(self.output / "decisions.jsonl")), 1)

    def test_previews_never_read_a_key_or_open_connections(self):
        with patch.object(experiment, "read_key") as key, patch.object(pilot, "PilotClient") as game, patch("baseline.TimedHTTPSConnection") as provider:
            experiment.main(["replay", "--archive", str(self.archive)])
            experiment.main(["pilot", "--save-file", str(self.save)])
            key.assert_not_called()
            game.assert_not_called()
            provider.assert_not_called()

    def test_archive_with_image_is_refused(self):
        self.source_request["map_image"] = {"bytes": 12}
        self.archive.write_text('\n'.join(map(json.dumps, [self.header, self.source_request])))
        with self.assertRaisesRegex(ValueError, "text-only"):
            experiment.replay_input(self.archive)

    def play(self, effort, game):
        # Run the real pause/validate/trace pipeline. Only game and HTTPS transport
        # are replaced. A rejected zero-length move consumes a decision immediately.
        with patch.object(pilot, "PilotClient", return_value=game), patch.object(experiment, "PILOT_CALLS", 2), patch("baseline.TimedHTTPSConnection") as conn:
            remote = conn.return_value.getresponse.return_value
            remote.status = 200
            reply = response("move", dx=0, dy=0, current_plan=None)
            remote.read.return_value = json.dumps(reply).encode()
            experiment.pilot_leg(effort, self.save, self.output, 10783, "dummy")
            return [json.loads(call.args[2]) for call in conn.return_value.request.call_args_list]

    def test_fresh_legs_have_equal_inputs_independent_budgets_and_new_memory(self):
        low = self.play("low", ComparisonGame())
        medium = self.play("medium", ComparisonGame())
        for a, b in zip(low, medium, strict=True):
            self.assertEqual(a.pop("reasoning"), {"effort": "low"})
            self.assertEqual(b.pop("reasoning"), {"effort": "medium"})
            self.assertEqual(a, b)
            self.assertEqual(a["max_output_tokens"], 4096)
        comparison = json.loads((self.output / "comparison.json").read_text())
        self.assertEqual(comparison["matched_decisions"], 2)
        self.assertEqual(comparison["low"]["rejected_rate"], comparison["medium"]["rejected_rate"])
        self.assertEqual(len(low), 2)
        inputs = [json.loads(p["input"]) for p in low]
        self.assertEqual([i["call_limit"] for i in inputs], [4500, 4500])
        self.assertEqual(inputs[0]["notebook"]["recent_actions"], [])
        self.assertEqual(len(inputs[1]["notebook"]["recent_actions"]), 1)
        self.assertEqual(json.loads((self.output / "medium-summary.json").read_text())["rejected"], 2)
        self.assertEqual(self.save.read_bytes(), (self.output / "starting-save" / self.save.name / self.save.name).read_bytes())

    def test_changed_first_observation_fails_before_medium_request_and_resumes(self):
        self.play("low", ComparisonGame())
        game = ComparisonGame()
        game.money = 501
        with self.assertRaisesRegex(TrialError, "interrupted"):
            self.play("medium", game)
        trace = experiment.load_events(self.output / "medium.jsonl")
        self.assertEqual(trace[-1]["summary"]["calls_attempted"], 0)
        self.assertIn("differs from low", trace[-1]["reason"])
        self.assertFalse(game.paused)

    def test_changed_save_refused_before_loading_medium(self):
        self.play("low", ComparisonGame())
        self.save.write_text(self.save.read_text() + '\n')
        with patch.object(pilot, "PilotClient") as game, self.assertRaisesRegex(TrialError, "Save differs"):
            experiment.pilot_leg("medium", self.save, self.output, 10783, "dummy")
        game.assert_not_called()


class ComparisonGame(Game):
    money = 500

    def observe(self):
        data = json.loads(super().observe())
        data["GameState"]["Time"] = 610
        data["Player"]["Money"] = self.money
        return json.dumps(data)

    def load_game_record(self, slot):
        assert slot == "Example_123"

    def _post_message(self, command):
        # The real mod waits for an unpaused game before exporting geometry.
        assert command == "town_navigation" and not self.paused
        return json.dumps({"save": "123", "day": 1, "maps": {"Farm": {"rows": ["."], "warps": []}}})

    def exit_to_title(self):
        assert not self.paused
