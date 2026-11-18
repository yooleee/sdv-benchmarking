"""Offline checks for the configuration treatment and paired pilot boundaries."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import httpx2
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import prompt_comparison as pair
from parsnip import TrialError
from test_pilot import Game, response

from stardew_guidance import StardewGuidance


class GuidanceTests(unittest.TestCase):
    def test_one_record_must_explain_the_hint(self):
        # The crop and its water flag must belong to the same visible tile.
        guidance = StardewGuidance.load()
        world = {"menu": {"type": "No Menu"}, "tiles": [
            {"crop": {"seed_id": "472"}}, {"watered": False},
            {"furniture_target": "Bed"}, {"furniture_target": "Bed"}]}
        self.assertEqual(list(guidance.match(world)), ["bed"])
        world["menu"] = {"type": "DialogueBox", "responses": []}
        self.assertEqual(list(guidance.match(world)), ["dialogue_message"])
        del world["menu"]["responses"]
        self.assertEqual(guidance.match(world), {})


class ConditionBoundaryTests(unittest.TestCase):
    def test_all_local_rules_follow_visible_fields(self):
        # Mixed nearby tiles cover simultaneous hints, distinct water states and a missing field.
        guidance = StardewGuidance.load()
        tiles = [{"furniture_target": "Bed"}, {"furniture": "Budget TV"},
                 {"building": "Farmhouse", "static_passable": True}, {"door": "Farmhouse"},
                 {"building": "mailbox"}, {"crop": {"a": 1}, "watered": True},
                 {"crop": {"a": 1}, "watered": False}]
        world = {"tiles": tiles, "menu": {"type": "No Menu"}}
        self.assertEqual(list(guidance.match(world)), ["bed", "television", "farmhouse_footprint",
                                                      "farmhouse_door", "mailbox", "dry_crop", "watered_crop"])
        for menu, expected in [
            ({"type": "DialogueBox", "responses": ["Yes", "No"]}, ["dialogue_choices"]),
            ({"type": "DialogueBox", "responses": []}, ["dialogue_message"]),
            ({"type": "Chest", "ItemsInChest": ["Seeds"]}, ["chest"]),
            ({"type": "ShopMenu", "shopMenuData": ["Seeds"]}, ["shop"]),
            ({"type": "Map"}, []), ({"type": "Chest", "ItemsInChest": []}, [])]:
            with self.subTest(menu=menu):
                self.assertEqual(list(guidance.match({**world, "menu": menu})), expected)
        # Numeric zero is not an observed boolean. A bed footprint alone isn't the sleep target.
        world["tiles"] = [{"furniture": "Bed"}, {"crop": {"a": 1}, "watered": 0}]
        self.assertEqual(guidance.match(world), {})


class PairedGame(Game):
    """Simulate only the clock, sleep target and game transport for a three-day episode."""

    money = 500

    def observe(self):
        raw = json.loads(super().observe())
        raw["GameState"]["Time"] = 610
        raw["Player"].update(Position={"X": 9, "Y": 9}, Money=self.money)
        raw["SurroundingsData"] = [{"position": [10, 9], "static_passable": True}]
        raw["Furnitures"] = [{"name": "Bed", "position": "10, 9"}]
        return json.dumps(raw)

    def load_game_record(self, slot):
        assert slot == pair.SLOT

    def _post_message(self, command):
        assert command == "town_navigation"
        return json.dumps({"save": "454153681", "day": 1, "maps": {"Farm": {"rows": ["."]}}})

    def move_offset(self, dx, dy):
        assert (dx, dy) == (1, 0)
        self.interact(1)
        return "True"

    def exit_to_title(self):
        assert not self.paused


class PairTests(unittest.TestCase):
    def setUp(self):
        # Create a separate pristine and working slot. Only game and provider transports are fake.
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        archive = root / "archive" / pair.SLOT
        archive.mkdir(parents=True)
        start = archive / pair.SLOT
        start.write_text("<SaveGame><year>1</year><currentSeason>spring</currentSeason><dayOfMonth>1</dayOfMonth>"
                         "<uniqueIDForThisGame>454153681</uniqueIDForThisGame></SaveGame>")
        (archive / "SaveGameInfo").write_text("<Farmer/>")
        self.enterContext(patch("pathlib.Path.home", return_value=root))
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(root / ".config")}))
        work = root / ".config" / "StardewValley" / "Saves" / pair.SLOT
        shutil.copytree(archive, work)
        self.live = work / pair.SLOT
        self.enterContext(patch.object(pair, "START", start))
        self.mod = root / "mod"
        self.mod.mkdir()
        pair.write_json(self.mod / "manifest.json", {"EntryDll": "stub.dll"})
        (self.mod / "stub.dll").write_bytes(b"fixture")
        self.out = root / "output"
        self.out.mkdir()
        self.enterContext(redirect_stdout(StringIO()))
        self.protocol = pair.protocol()
        pair.write_json(self.out / "preview.json", {"protocol": self.protocol})
        shutil.copyfile(pair.CONFIG, self.out / "stardew_valley.yaml")

    def play(self, arm, game):
        # The simulated provider chooses sleep for speed. This only checks wiring and stopping.
        actions = iter([("move", {"dx": 1, "dy": 0}), ("choose_option", {"index": 1})] * 3)
        def respond(request):
            action, args = next(actions)
            return httpx2.Response(200, json=response(action, current_plan=None, **args))
        with (patch("pilot.PilotClient", return_value=game),
              patch("httpx2.HTTPTransport.handle_request", side_effect=respond) as http):
            pair.live_leg(arm, self.out, self.mod, 10783, "dummy")
            return [json.loads(call.args[0].content) for call in http.call_args_list]

    def test_paid_boundary_and_traces_of_both_simulated_legs(self):
        yaml = self.play("yaml", PairedGame())
        current = self.play("current", PairedGame())
        self.assertEqual(len(yaml), 6)
        self.assertEqual(len(current), 6)
        self.assertEqual(sha256(current[0]["instructions"].encode()).hexdigest(), pair.CONTROL_SHA256)
        for a, b in zip(yaml, current):
            self.assertEqual(pair.shared_request(a), pair.shared_request(b))
            self.assertEqual(a["reasoning"], {"effort": "medium"})
            self.assertEqual(a["max_output_tokens"], 4096)
            self.assertNotIn("local_guidance", json.loads(b["input"]))
            self.assertNotIn("Objects.BedFurniture", json.dumps(a))
        trace = [json.loads(line) for line in (self.out / "yaml.jsonl").read_text().splitlines()]
        requests = [event for event in trace if event["event"] == "request"]
        self.assertEqual([e["guidance_rules"] for e in requests], [["bed"], ["dialogue_choices"]] * 3)
        self.assertEqual([e["input"] for e in requests], [json.loads(p["input"]) for p in yaml])
        self.assertEqual(trace[-1]["outcome"], "completed")
        self.assertEqual(trace[-1]["summary"]["last_observed"]["day"], 4)
        self.assertEqual(pair.read_json(self.out / "yaml-opening.json"),
                         pair.read_json(self.out / "current-opening.json"))

    def test_changed_paused_observation_prevents_first_post(self):
        # Emulate an otherwise eligible first leg to isolate the opening comparison.
        fake_header = {"event": "end", "outcome": "budget_exhausted"}
        pair.write_json(self.out / "yaml-opening.json", {
            "runtime": {"port": 10783, "mod_dll_sha256": pair.file_hash(self.mod / "stub.dll")},
            "shared_request_sha256": "different world", "geometry_sha256": pair.digest({"Farm": {"rows": ["."]}})})
        (self.out / "yaml.jsonl").write_text(json.dumps(fake_header) + "\n")
        with patch("pilot.PilotClient", return_value=PairedGame()), patch("httpx2.HTTPTransport.handle_request") as https:
            with self.assertRaisesRegex(TrialError, "interrupted"):
                pair.live_leg("current", self.out, self.mod, 10783, "dummy")
            https.assert_not_called()
        end = json.loads((self.out / "current.jsonl").read_text().splitlines()[-1])
        self.assertEqual(end["summary"]["calls_attempted"], 0)
        self.assertIn("differs", end["reason"])

    def test_changed_companion_and_unfinished_first_leg_refused_before_game_load(self):
        with patch("pilot.PilotClient") as game:
            (self.out / "yaml.jsonl").write_text('{"event":"end","outcome":"interrupted"}\n')
            with self.assertRaisesRegex(TrialError, "YAML leg"):
                pair.live_leg("current", self.out, self.mod, 10783, "dummy")
            self.live.with_name("SaveGameInfo").write_text("different save info")
            with self.assertRaisesRegex(TrialError, "Restore both"):
                pair.live_leg("yaml", self.out, self.mod, 10783, "dummy")
            game.assert_not_called()
