# =============================================================================
# test_farm_episode.py
# -----------------------------------------------------------------------------
# Responsible for: Checking the farm-stage entry point offline: its stated protocol,
#                  the gates that run before the game opens, and one whole episode
#                  played against a fake game and an intercepted provider.
# Role in project: farm_episode.py is the only command that spends money in this
#                  stage. These tests show what it refuses and what it records.
# Assumptions: No game process and no network. HTTP is intercepted at the transport.
#              protocol() hashes real files under runs/ (the mod build and the
#              Spring 1 save), so these tests need that directory, like the other
#              protocol tests in this repository.
# =============================================================================

import base64
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx2

from common import TrialError, write_json
from comparison_runtime import PROFILE_FILES
import farm_episode as farm
import observation_comparison as comparison
import pilot
from test_observation_comparison import complete_scene
from test_pilot import Game, response

USAGE = {"input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200,
         "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}}


class FarmGame(Game):
    """The in-memory farmhouse of test_pilot, observed through the Radius3 endpoint."""

    observation_mode = "radius3"

    def observe(self):
        raw = complete_scene()
        raw["GameState"]["DayOfMonth"] = self.day
        raw["CurrentMenuData"] = self.menu
        raw["Observation"].update(mode="radius3", tile_bounds=[2, 2, 9, 9])
        if self.menu["type"] != "No Menu":
            # The real endpoint lists no ground while a menu covers the world.
            raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
            raw["SurroundingsData"] = []
        return json.dumps(raw)

    def _post_message(self, command):
        # TrialGuard probes the display through this call before and after each action.
        return self.observe()


class MapGame(Game):
    """Two connected areas shaped like the real save, for the scripted preflight walk.

    The farmhouse exit at [3, 12] arrives at Farm [64, 15]. Interacting upward there enters
    the farmhouse at [3, 11]. Off-map tiles at x=80 lead to BusStop. Every in-map tile is
    walkable, so only the coordinates and exit labels are realistic, not the terrain.
    """

    observation_mode = "radius3"
    SIZES = {"FarmHouse": (12, 12), "Farm": (80, 65), "BusStop": (35, 30)}

    def __init__(self, *, bus_exits=True, slip=None):
        super().__init__()
        self.position = [9, 9]
        # bus_exits=False hides the BusStop warps. slip names a tile the farmer cannot
        # reach: a move there stops one tile short, like a blocked path.
        self.bus_exits, self.slip = bus_exits, slip
        self.moves = 0

    def observe(self):
        raw = complete_scene()
        (x, y), (width, height) = self.position, self.SIZES[self.location]
        bounds = [max(0, x - 3), max(0, y - 3), min(width, x + 4), min(height, y + 4)]
        raw["Player"].update(Location=self.location, Position={"X": x, "Y": y})
        raw["GameState"].update(Time=610, DayOfMonth=self.day)
        raw["CurrentMenuData"] = self.menu
        raw["Furnitures"] = [{"position": "9, 8", "name": "Bed"}] if self.location == "FarmHouse" else []
        raw["SurroundingsData"] = [{"position": [i, j], "static_passable": True}
                                   for i in range(bounds[0], bounds[2]) for j in range(bounds[1], bounds[3])]
        raw["Exits"] = {"FarmHouse": [{"position": {"X": 3, "Y": 12}, "target": "Farm"}],
                        "Farm": [{"position": {"X": 80, "Y": j}, "target": "BusStop"} for j in range(15, 19)] * self.bus_exits,
                        "BusStop": []}[self.location]
        raw["Observation"].update(mode="radius3", location=self.location, map_size=[width, height],
                                  tile_bounds=bounds)
        if self.menu["type"] != "No Menu":
            raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
            raw["SurroundingsData"] = []
        return json.dumps(raw)

    def _post_message(self, command):
        return self.observe()

    def move_offset(self, dx, dy):
        self.moves += 1
        target = [self.position[0] + dx, self.position[1] + dy]
        if target == self.slip:
            target = [target[0] - (dx > 0) + (dx < 0), target[1]]
        if self.location == "FarmHouse" and target == [3, 12]:
            self.location, target = "Farm", [64, 15]
        elif self.location == "Farm" and target[0] == 80:
            self.location, target = "BusStop", [11, 23]
        self.position = target
        return "True"

    def interact(self, direction):
        if (self.location, self.position, direction) == ("Farm", [64, 15], pilot.DIRECTIONS.index("up")):
            self.location, self.position = "FarmHouse", [3, 11]
        return "Message received"

    def open_map(self):
        self.menu = {"type": "Map"}

    def exit_menu(self):
        self.menu = {"type": "No Menu"}

    def map_png(self):
        return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aOuoAAAAASUVORK5CYII=")


class FakeRuntime:
    """Stands in for LocalRuntime: no process, no window, one in-memory game."""

    def __init__(self, profile, *, fail_start=False, game=None):
        self.profile, self.fail_start = profile, fail_start
        self.game, self.started, self.stops = game or FarmGame(), 0, 0

    def require_stopped(self):
        pass

    def check_focus(self):
        pass

    def start(self, mode):
        self.started += 1
        if self.fail_start:
            raise TrialError("simulated launch failure")
        return self.game

    def stop(self):
        self.stops += 1


def make_preflight(directory, **changes):
    """Write a preflight directory in the layout farm_episode.run_episode reads.

    changes replaces whole files by stem, for example result={"paid": True, "passed": True}.
    """
    files = {"protocol": farm.protocol(), "result": {"paid": False, "passed": True},
             "restoration": {"original_files_match": {name: True for name in PROFILE_FILES}}}
    (directory / "opening").mkdir(parents=True)
    for stem, value in {**files, **changes}.items():
        write_json(directory / f"{stem}.json", value)
    write_json(directory / farm.OPENING, comparison.request_preview(
        pilot.observe(FarmGame()), farm.MODE, farm.guidance(), call_limit=farm.CAP))
    return directory


class ProtocolTests(unittest.TestCase):
    def test_protocol_states_the_farm_stage_settings(self):
        # roadmap.md describes the protocol in prose. This pins the values that actually run,
        # so a change to any of them is a deliberate edit to both.
        settings = farm.protocol()
        self.assertEqual({k: settings[k] for k in ("observation_mode", "reasoning", "max_output_tokens",
                                                   "stop_day", "end_day", "allowed_areas", "call_limit")},
                         {"observation_mode": "radius3", "reasoning": "medium", "max_output_tokens": 4096,
                          "stop_day": 7, "end_day": "Spring 6", "allowed_areas": ["Farm", "FarmHouse"],
                          "call_limit": 7200})
        self.assertEqual(settings["seconds"], 34200)
        # The foreground audit must outlive the deadline or the guard stops the episode early.
        self.assertGreater(settings["audit_seconds"], settings["seconds"])
        self.assertTrue(all(settings["memory"].values()))
        self.assertIn("Exits to other areas are closed.", farm.guidance().objective)

    def test_a_different_mod_build_is_refused(self):
        # Results are only comparable on the seated build. A rebuilt or swapped DLL must stop
        # every command, including the offline check.
        with patch.object(farm, "DLL_SHA256", "0" * 64):
            with self.assertRaisesRegex(TrialError, "pinned seated build"):
                farm.protocol()

    def test_preflight_counts_only_if_it_passed_unpaid_under_this_protocol_and_restored(self):
        # Each case is a preflight that must not authorize a paid run.
        settings = farm.protocol()
        cases = {"different protocol": {"protocol": {**settings, "call_limit": 1700}},
                 "did not pass": {"result": {"paid": False, "passed": False}},
                 "without model calls": {"result": {"paid": True, "passed": True}},
                 "restore": {"restoration": {"original_files_match": {n: n != PROFILE_FILES[0] for n in PROFILE_FILES}}}}
        with TemporaryDirectory() as tmp:
            good = make_preflight(Path(tmp) / "good")
            self.assertEqual(farm.verified_preflight(good, settings)["max_output_tokens"], 4096)
            for message, changes in cases.items():
                with self.subTest(message), self.assertRaisesRegex(TrialError, message.split()[-1]):
                    farm.verified_preflight(make_preflight(Path(tmp) / message, **changes), settings)
            (good / farm.OPENING).unlink()
            with self.assertRaisesRegex(TrialError, "incomplete"):
                farm.verified_preflight(good, settings)


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.profile = self.root / "profile"
        self.profile.mkdir()
        self.preflight = make_preflight(self.root / "preflight")
        self.sent = []

    def play(self, runtime, output="episode", ceiling="5", **kwargs):
        """Run one episode with the provider intercepted. The fake model sleeps every day."""
        def reply(request):
            self.sent.append(json.loads(request.content))
            if runtime.game.menu["type"] == "No Menu":
                body = response("interact", direction="right", current_plan="Sleep.")
            else:
                body = response("choose_option", index=1, current_plan=None)
            body.update(id="offline", object="response", usage=USAGE)
            return httpx2.Response(200, json=body)
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return farm.run_episode(self.root / output, self.preflight, ceiling, runtime=runtime,
                                    key="offline-not-a-key", **kwargs)

    def read(self, name, output="episode"):
        return json.loads((self.root / output / name).read_text())

    def test_episode_runs_the_whole_protocol_and_records_its_evidence(self):
        # The one path that spends money. A fake model sleeps through six days, so the episode
        # must end "completed" on the morning of Spring 7, having sent the farm-stage settings.
        runtime = FakeRuntime(self.profile)
        self.assertEqual(self.play(runtime), "completed")
        self.assertEqual(runtime.game.day, 7)
        self.assertEqual((runtime.started, runtime.stops), (1, 1))
        first = self.sent[0]
        self.assertEqual((first["reasoning"], first["max_output_tokens"]), ({"effort": "medium"}, 4096))
        self.assertEqual(json.loads(first["input"])["call_limit"], 7200)
        self.assertIn("through the end of Spring 6", first["instructions"])
        self.assertIn("Exits to other areas are closed.", first["instructions"])
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual((start["stop_day"], start["allowed_areas"], start["limit"]), (7, ["Farm", "FarmHouse"], 7200))
        result = self.read("result.json")
        self.assertEqual((result["outcome"], result["reason"]), ("completed", None))
        self.assertEqual(result["budget"]["calls"], {"radius3": len(self.sent)})
        self.assertEqual(Decimal(result["episode_usd"]), Decimal(result["budget"]["spent_usd"]))
        self.assertGreater(Decimal(result["episode_usd"]), 0)
        self.assertTrue(all(self.read("restoration.json")["original_files_match"].values()))
        for name in ("metrics.json", "protocol.json", "opening.request.json", "stardew_valley.yaml"):
            self.assertTrue((self.root / "episode" / name).exists(), name)

    def test_opening_that_differs_from_the_preflight_stops_before_any_model_call(self):
        # If the game does not start in the reviewed state, nothing may be sent or spent.
        runtime = FakeRuntime(self.profile)
        runtime.game.day = 1
        opening = json.loads((self.preflight / farm.OPENING).read_text())
        state = json.loads(opening["input"])
        state["world"]["money"] += 1
        (self.preflight / farm.OPENING).write_text(json.dumps({**opening, "input": json.dumps(state)}))
        self.assertEqual(self.play(runtime), "interrupted")
        self.assertEqual(self.sent, [])
        result = self.read("result.json")
        self.assertIn("differs from the preflight", result["reason"])
        self.assertEqual(Decimal(result["episode_usd"]), 0)
        self.assertEqual(runtime.stops, 1)

    def test_launch_failure_is_recorded_and_the_profile_is_restored(self):
        # A failed launch has no trace. It must still leave a result, restore the profile and
        # stop the runtime, so the next attempt starts clean.
        runtime = FakeRuntime(self.profile, fail_start=True)
        self.assertEqual(self.play(runtime), "interrupted")
        self.assertEqual(self.read("result.json")["reason"], "simulated launch failure")
        self.assertFalse((self.root / "episode/metrics.json").exists())
        self.assertTrue(all(self.read("restoration.json")["original_files_match"].values()))
        self.assertEqual(runtime.stops, 1)

    def test_spending_carries_from_one_episode_to_the_next_under_one_ceiling(self):
        # Five episodes share one approved ceiling but are five commands. The second must start
        # from the first's total, and report only its own cost as the episode's.
        self.play(FakeRuntime(self.profile), output="one")
        first = self.read("result.json", "one")
        self.play(FakeRuntime(self.profile), output="two", carry_in=self.root / "one/result.json")
        second = self.read("result.json", "two")
        self.assertEqual(Decimal(second["budget"]["spent_usd"]),
                         Decimal(first["budget"]["spent_usd"]) + Decimal(second["episode_usd"]))
        self.assertEqual(self.read("protocol.json", "two")["carry_in_usd"], first["budget"]["spent_usd"])

    def test_gates_refuse_before_the_game_opens_or_anything_is_written(self):
        # Each refusal must happen with the game never started and no output directory made.
        def carry(**budget):
            path = self.root / f"carry-{len(list(self.root.glob('carry-*')))}.json"
            write_json(path, {"budget": {"spent_usd": "1", "limit_usd": "5", "pending_usd": None,
                                         "blocked": False, **budget}})
            return path
        stale = make_preflight(self.root / "stale", protocol={**farm.protocol(), "stop_day": 4})
        cases = {"ceiling above the maximum": ({"ceiling": "25.01"}, "ceiling must be"),
                 "ceiling not a number": ({"ceiling": "five"}, "ceiling must be"),
                 "ceiling below one reservation": ({"ceiling": "0.50"}, "remains under the ceiling"),
                 "carry-in leaves too little": ({"carry_in": carry(spent_usd="4.9")}, "remains under the ceiling"),
                 "carry-in still pending": ({"carry_in": carry(pending_usd="0.5")}, "unresolved"),
                 "carry-in blocked": ({"carry_in": carry(blocked=True)}, "unresolved"),
                 "carry-in from another ceiling": ({"carry_in": carry(limit_usd="10")}, "ceiling, not"),
                 "carry-in missing": ({"carry_in": self.root / "absent.json"}, "cannot be read")}
        for name, (kwargs, message) in cases.items():
            with self.subTest(name):
                runtime = FakeRuntime(self.profile)
                with self.assertRaisesRegex(TrialError, message):
                    self.play(runtime, **kwargs)
                self.assertEqual(runtime.started, 0)
                self.assertFalse((self.root / "episode").exists())
        runtime = FakeRuntime(self.profile)
        self.preflight = stale
        with self.assertRaisesRegex(TrialError, "different protocol"):
            self.play(runtime)
        self.assertEqual(runtime.started, 0)

    def test_existing_output_directory_is_never_reused(self):
        # Evidence is written once. Pointing a run at an earlier directory must not touch it.
        (self.root / "episode").mkdir()
        runtime = FakeRuntime(self.profile)
        with self.assertRaises(FileExistsError):
            self.play(runtime)
        self.assertEqual(runtime.started, 0)
        self.assertEqual(list((self.root / "episode").iterdir()), [])


class PreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.profile = self.root / "profile"
        self.profile.mkdir()

    def preflight(self, game, name="preflight"):
        runtime = FakeRuntime(self.profile, game=game)
        with redirect_stdout(io.StringIO()):
            passed = farm.run_preflight(self.root / name, runtime=runtime)
        return passed, runtime, json.loads((self.root / name / "result.json").read_text())

    def test_preflight_walks_to_the_edge_is_refused_there_and_returns_indoors(self):
        # The live check a paid run depends on, played against a map with the real coordinates.
        # It must cross FarmHouse to Farm, find every BusStop exit refused without sending a
        # move, come back in through the door, and make no model call.
        game = MapGame()
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=AssertionError("model call")):
            passed, runtime, result = self.preflight(game)
        self.assertEqual((passed, result["paid"], result["passed"], result["error"]), (True, False, True, None))
        self.assertEqual((game.location, game.position), ("FarmHouse", [3, 11]))
        boundary = json.loads((self.root / "preflight/boundary.json").read_text())
        self.assertEqual([(e["exit"], e["position"]) for e in boundary["refused_exits"]],
                         [("BusStop", [80, j]) for j in range(15, 19)])
        self.assertTrue(all("closed" in e["message"] for e in boundary["refused_exits"]))
        visited = [(s["location"], s["position"]) for s in boundary["steps"]]
        self.assertIn(("Farm", [79, 17]), visited)
        self.assertNotIn("BusStop", [location for location, _ in visited])
        # One indoor move by prepare_arm plus the scripted walk. No move was spent on a refusal.
        self.assertEqual(game.moves, 1 + sum(a == "move" for a, *_ in farm.WALK_OUT + farm.WALK_BACK))
        self.assertEqual((runtime.started, runtime.stops), (1, 1))
        self.assertTrue(all(json.loads((self.root / "preflight/restoration.json").read_text())
                            ["original_files_match"].values()))

    def test_passing_preflight_is_accepted_by_check_and_by_a_run_on_the_same_game(self):
        # The three commands are used in sequence. The directory the preflight writes must be
        # exactly what check and run read, and the episode's real first request must equal the
        # opening the preflight saved, with the farm stage's 7,200 cap in it.
        self.assertTrue(self.preflight(MapGame())[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertEqual(json.loads(opening["input"])["call_limit"], 7200)
        self.assertEqual(farm.check(directory)["preflight"], "matches the current protocol")
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5",
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        # The request went out, so the opening check passed. The fake provider then refused it.
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0], json.loads((self.root / "episode/opening.request.json").read_text()))

    def test_preflight_fails_when_the_walk_or_the_boundary_is_not_as_expected(self):
        # A failed preflight must say why, be marked failed so run refuses it, and still
        # restore the profile and stop the game.
        cases = {"blocked path": (MapGame(slip=[70, 17]), "reached Farm \\[69, 17\\], not Farm \\[70, 17\\]"),
                 "no exit at the edge": (MapGame(bus_exits=False), "No exit to another area")}
        for name, (game, message) in cases.items():
            with self.subTest(name):
                passed, runtime, result = self.preflight(game, name)
                self.assertFalse(passed)
                self.assertEqual((result["paid"], result["passed"]), (False, False))
                self.assertRegex(result["error"], message)
                self.assertEqual(runtime.stops, 1)
                with self.assertRaisesRegex(TrialError, "did not pass"):
                    farm.verified_preflight(self.root / name, farm.protocol())

    def test_an_exit_that_validation_accepts_fails_the_preflight_without_being_taken(self):
        # If the boundary rule were broken, the preflight must report it and must not walk the
        # farmer off the farm to find out.
        game = MapGame()
        real = pilot.validate
        def broken(response, state, **kwargs):
            # Behave normally except that the area rule is switched off.
            return real(response, state, **{**kwargs, "allowed_areas": None})
        with patch.object(pilot, "validate", side_effect=broken):
            passed, _, result = self.preflight(game)
        self.assertFalse(passed)
        self.assertIn("was not refused", result["error"])
        self.assertEqual((game.location, game.position), ("Farm", [79, 17]))


class CommandTests(unittest.TestCase):
    def test_check_is_offline_and_confirms_a_matching_preflight(self):
        # The free command to run before asking for a paid approval.
        with TemporaryDirectory() as tmp:
            preflight = make_preflight(Path(tmp) / "preflight")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(farm.main(["check", "--preflight", str(preflight)]), 0)
            summary = json.loads(output.getvalue())
            self.assertEqual((summary["paid_calls"], summary["call_limit"]), (0, 7200))
            self.assertEqual(summary["preflight"], "matches the current protocol")
            # A preflight whose saved request no longer matches the code is reported, exit 1.
            opening = json.loads((preflight / farm.OPENING).read_text())
            (preflight / farm.OPENING).write_text(json.dumps({**opening, "instructions": "older text"}))
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(farm.main(["check", "--preflight", str(preflight)]), 1)
            self.assertIn("cannot be rebuilt", errors.getvalue())

    def test_a_paid_run_cannot_start_without_a_ceiling_a_preflight_and_an_output(self):
        # argparse exits with status 2 when a required argument is missing. No default may
        # stand in for an approved ceiling.
        for argv in (["run", "out", "--preflight", "p"], ["run", "out", "--ceiling-usd", "5"],
                     ["run", "--preflight", "p", "--ceiling-usd", "5"]):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
                farm.main(argv)
            self.assertEqual(stop.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
