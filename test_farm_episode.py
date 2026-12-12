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
from dataclasses import asdict, replace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx2

from common import TrialError, write_json
from comparison_runtime import PROFILE_FILES
import farm_episode as farm
from memory_features import FEATURES, MemoryFeatures
import observation_comparison as comparison
import pilot
from test_observation_comparison import complete_scene
from test_pilot import Game, response

# The three ingredients of December 3 on together: the add-or-close step list, the runner's
# step log in place of the five-entry window, and the observed facts. The grid stays on as
# in every farm episode.
AMENDED = MemoryFeatures(exploration_grid=True, recent_actions=False, steps=True, step_log=True,
                         observed_facts=True)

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

    Walking onto the bed at FarmHouse [10, 9] opens the sleep question. As in the real
    mod, the first answer pressed on a fresh question is swallowed. A dismissed
    dialogue is still reported for two more observations, as the real game does for a
    moment. `no_closes=False` makes the No answer do nothing. `late_close=True` makes a
    close_menu on the question take effect only once the game is paused for a decision,
    which is how the second farm episode was interrupted.
    """

    observation_mode = "radius3"
    SIZES = {"FarmHouse": (12, 12), "Farm": (80, 65), "BusStop": (35, 30)}

    QUESTION = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"], "chats": [],
                "responses": [{"responseKey": "Yes", "responseText": "Yes"},
                              {"responseKey": "No", "responseText": "No"}]}

    def __init__(self, *, bus_exits=True, slip=None, no_closes=True, late_close=False):
        super().__init__()
        self.position = [9, 9]
        self.no_closes, self.late_close = no_closes, late_close
        # lingering counts the observations that still report a dismissed dialogue.
        self.lingering, self.closes_on_pause, self.fresh = None, False, False
        # bus_exits=False hides the BusStop warps. slip names a tile the farmer cannot
        # reach: a move there stops one tile short, like a blocked path.
        self.bus_exits, self.slip = bus_exits, slip
        self.moves = 0

    def observe(self):
        if self.lingering is not None:
            self.lingering -= 1
            if self.lingering < 0:
                self.menu, self.lingering = {"type": "No Menu"}, None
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
        if (self.location, target) == ("FarmHouse", [10, 9]):
            self.menu, self.fresh = self.QUESTION, True
        return "True"

    def choose_option(self, index):
        self.actions.append(("choose_option", index))
        if self.fresh:
            self.fresh = False
        elif index == 1:
            self.menu, self.day = {"type": "No Menu"}, self.day + 1
        elif self.no_closes:
            self.lingering = 2

    def pause_game(self):
        super().pause_game()
        if self.closes_on_pause:
            self.menu, self.closes_on_pause = {"type": "No Menu"}, False

    def interact(self, direction):
        if (self.location, self.position, direction) == ("Farm", [64, 15], pilot.DIRECTIONS.index("up")):
            self.location, self.position = "FarmHouse", [3, 11]
        return "Message received"

    def open_map(self):
        self.menu = {"type": "Map"}

    def exit_menu(self):
        self.actions.append("close_menu")
        if self.menu["type"] != "DialogueBox":
            self.menu = {"type": "No Menu"}
        elif self.late_close:
            self.closes_on_pause = True
        else:
            self.lingering = 2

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


def make_preflight(directory, features=FEATURES, **changes):
    """Write a preflight directory in the layout farm_episode.run_episode reads.

    features are the memory settings the preflight was made under. changes replaces whole
    files by stem, for example result={"paid": True, "passed": True}.
    """
    files = {"protocol": farm.protocol(features=features), "result": {"paid": False, "passed": True},
             "restoration": {"original_files_match": {name: True for name in PROFILE_FILES}}}
    (directory / "opening").mkdir(parents=True)
    for stem, value in {**files, **changes}.items():
        write_json(directory / f"{stem}.json", value)
    write_json(directory / farm.OPENING, comparison.request_preview(
        pilot.observe(FarmGame()), farm.MODE, farm.guidance(), call_limit=farm.CAP, features=features))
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
        # Every memory feature the farm episodes ran with is on. The step list, the step log
        # the observed facts and the plan interval came later and stay off here, so the recorded condition is unchanged.
        self.assertEqual({name for name, on in settings["memory"].items() if not on},
                         {"steps", "step_log", "observed_facts", "close_facts", "plan_interval"})
        self.assertIn("The other exits from the farm are closed.", farm.guidance().objective)

    def test_the_observation_mode_is_a_recorded_setting_with_radius3_as_default(self):
        # The Viewport series must differ from the Radius3 episodes in the observation
        # alone. The mode is therefore one named setting in the fingerprint, every
        # other value is shared, and an unknown mode is refused before anything runs.
        default, wide = farm.protocol(), farm.protocol("viewport")
        self.assertEqual(default["observation_mode"], "radius3")
        self.assertEqual(wide["observation_mode"], "viewport")
        self.assertEqual({k: v for k, v in wide.items() if k != "observation_mode"},
                         {k: v for k, v in default.items() if k != "observation_mode"})
        with self.assertRaisesRegex(TrialError, "observation mode"):
            farm.protocol("legacy")

    def test_a_preflight_in_one_mode_does_not_authorize_a_run_in_the_other(self):
        # A Radius3 preflight shows nothing about the Viewport endpoint, its opening
        # request or its scripted walk. Spending on Viewport must need its own.
        with TemporaryDirectory() as tmp:
            radius3 = make_preflight(Path(tmp) / "radius3")
            farm.verified_preflight(radius3, farm.protocol())
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(radius3, farm.protocol("viewport"))

    def test_memory_features_are_a_recorded_setting_and_need_their_own_preflight(self):
        # An episode with the amended notebook must differ from the recorded ones in the
        # memory settings alone, and a preflight made without them shows nothing about the
        # opening request they produce. Spending on them must need its own preflight.
        default, amended = farm.protocol(), farm.protocol(features=AMENDED)
        self.assertEqual(default["memory"], asdict(FEATURES))
        self.assertEqual(amended["memory"], asdict(AMENDED))
        self.assertEqual({k: v for k, v in amended.items() if k != "memory"},
                         {k: v for k, v in default.items() if k != "memory"})
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, amended)
            farm.verified_preflight(make_preflight(Path(tmp) / "amended", AMENDED), amended)

    def test_the_move_radius_is_a_recorded_setting_and_needs_its_own_preflight(self):
        # A long-move series must differ from the recorded ones in the move limit alone.
        # The limit changes the prompt and what validation accepts, so a preflight made
        # at three tiles shows nothing about an episode that may move across the view.
        default, lifted = farm.protocol(), farm.protocol(move_radius=pilot.MOVE_TO_VIEW)
        self.assertEqual((default["move_radius"], lifted["move_radius"]), (3, "view"))
        self.assertEqual({k: v for k, v in lifted.items() if k != "move_radius"},
                         {k: v for k, v in default.items() if k != "move_radius"})
        with self.assertRaisesRegex(ValueError, "Move radius"):
            farm.protocol(move_radius=0)
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, lifted)

    def test_the_reasoning_summary_is_a_recorded_setting_and_needs_its_own_preflight(self):
        # Scenario: an episode that asks the provider for reasoning summaries sends a
        # different request body. The protocol must say so, and a preflight made
        # without the setting must not start such an episode.
        default, asked = farm.protocol(), farm.protocol(reasoning_summary="auto")
        self.assertEqual((default["reasoning_summary"], asked["reasoning_summary"]), (None, "auto"))
        self.assertEqual({k: v for k, v in asked.items() if k != "reasoning_summary"},
                         {k: v for k, v in default.items() if k != "reasoning_summary"})
        with self.assertRaisesRegex(TrialError, "Reasoning summary"):
            farm.protocol(reasoning_summary="verbose")
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, asked)

    def test_the_reasoning_effort_is_a_recorded_setting_and_needs_its_own_preflight(self):
        # Scenario: a series that compares medium with high reasoning effort. The effort
        # is part of the request, so the default must stay medium, and a preflight made
        # at medium must not start a high-effort episode.
        default, high = farm.protocol(), farm.protocol(reasoning_effort="high")
        self.assertEqual((default["reasoning"], high["reasoning"]), ("medium", "high"))
        self.assertEqual({k: v for k, v in high.items() if k != "reasoning"},
                         {k: v for k, v in default.items() if k != "reasoning"})
        with self.assertRaisesRegex(TrialError, "Reasoning effort"):
            farm.protocol(reasoning_effort="extreme")
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, high)

    def test_the_objective_wording_is_a_recorded_setting_and_needs_its_own_preflight(self):
        # Scenario: a series that compares objectives (December 9, 2026). The wording is
        # the first thing the model reads, so the default must stay the recorded one, the
        # protocol must name the wording in use, and a preflight made with one wording
        # must not start an episode with another.
        default, order = farm.protocol(), farm.protocol(farm_aim="money_and_order")
        self.assertEqual((default["farm_aim"], order["farm_aim"]), ("recorded", "money_and_order"))
        self.assertEqual({k: v for k, v in order.items() if k != "farm_aim"},
                         {k: v for k, v in default.items() if k != "farm_aim"})
        self.assertIn("The farm earns money by selling what it grows.", farm.guidance().objective)
        self.assertIn("You have two aims for the farm.", farm.guidance(farm_aim="money_and_order").objective)
        with self.assertRaisesRegex(TrialError, "Objective must be one of"):
            farm.protocol(farm_aim="fun")
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, order)

    def test_the_input_list_is_a_recorded_setting_and_needs_its_own_preflight(self):
        # Scenario: the list of inputs (December 11, 2026) adds a tool and a guide to the
        # request. The default must stay one input a reply, the protocol must name the
        # setting, and a preflight made without the list must not start an episode with it.
        default, listed = farm.protocol(), farm.protocol(input_list=True)
        self.assertEqual((default["input_list"], listed["input_list"]), (False, True))
        self.assertEqual({k: v for k, v in listed.items() if k != "input_list"},
                         {k: v for k, v in default.items() if k != "input_list"})
        with TemporaryDirectory() as tmp:
            recorded = make_preflight(Path(tmp) / "recorded")
            with self.assertRaisesRegex(TrialError, "different protocol"):
                farm.verified_preflight(recorded, listed)

    def test_no_participant_text_states_three_tiles_when_the_limit_is_lifted(self):
        # The situational hints reach the model on later turns, so the opening request
        # cannot show them. Every piece of participant text is read here instead.
        lifted, recorded = farm.guidance(pilot.MOVE_TO_VIEW), farm.guidance()
        texts = [lifted.objective, lifted.common, *(rule["text"] for rule in lifted.rules.values())]
        for text in texts:
            self.assertNotRegex(text, r"(?i)\b(3|three) tiles|-3 to 3")
        self.assertIn("at most 3 tiles away in each direction", recorded.common)
        self.assertIn("at most 8 tiles away in each direction", farm.guidance(8).common)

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
        self.assertIn("The other exits from the farm are closed.", first["instructions"])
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

    def test_an_episode_with_the_amended_notebook_shows_the_log_and_facts_and_is_measured(self):
        # The series planned on December 3 turns the step list, the step log and the observed
        # facts on. A whole episode must run with them, show the runner's records to the
        # model in place of the five-entry window, and still produce its metrics.
        self.preflight = make_preflight(self.root / "amended-preflight", AMENDED)
        runtime = FakeRuntime(self.profile)

        def reply(request):
            self.sent.append(json.loads(request.content))
            if len(self.sent) == 1:
                body = response("interact", direction="right", current_plan="Sleep.",
                                step_updates={"add": ["Sleep each night."], "close": []})
            elif runtime.game.menu["type"] == "No Menu":
                body = response("interact", direction="right", current_plan=None, step_updates=None)
            else:
                body = response("choose_option", index=1, current_plan=None, step_updates=None)
            body.update(id="offline", object="response", usage=USAGE)
            return httpx2.Response(200, json=body)
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            outcome = farm.run_episode(self.root / "episode", self.preflight, "5", runtime=runtime,
                                       key="offline-not-a-key", features=AMENDED)
        self.assertEqual(outcome, "completed")
        self.assertEqual(runtime.game.day, 7)
        first, last = (json.loads(body["input"])["notebook"] for body in (self.sent[0], self.sent[-1]))
        fields = ["current_plan", "findings", "steps", "step_log", "observed", "exploration_grid"]
        self.assertEqual((list(first), list(last)), (fields, fields))
        self.assertEqual((first["step_log"], first["observed"]), ([], [{"day": 1}]))
        # The runner wrote one line for each earlier action and one facts entry for each day played.
        self.assertEqual(len(last["step_log"]), len(self.sent) - 1)
        self.assertEqual([entry["day"] for entry in last["observed"]], list(range(1, 7)))
        self.assertEqual([step["text"] for step in last["steps"]["open"]], ["Sleep each night."])
        self.assertIn("step_updates", self.sent[0]["tools"][0]["parameters"]["properties"])
        self.assertIn("step_log", self.sent[0]["instructions"])
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual(start["memory_features"], asdict(AMENDED))
        self.assertEqual(self.read("protocol.json")["protocol"]["memory"], asdict(AMENDED))
        self.assertTrue((self.root / "episode/metrics.json").exists())

    def test_a_preflight_without_the_amended_notebook_does_not_start_an_episode_with_it(self):
        # The gate runs before the game opens, so a mismatch costs nothing.
        runtime = FakeRuntime(self.profile)
        with self.assertRaisesRegex(TrialError, "different protocol"):
            self.play(runtime, features=AMENDED)
        self.assertEqual((runtime.started, self.sent, (self.root / "episode").exists()), (0, [], False))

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
        # The live check holds the game paused for two seconds. Offline the fake changes
        # state on the pause itself, so no real time needs to pass.
        hold = patch.object(farm, "DIALOGUE_HOLD_SECONDS", 0)
        hold.start()
        self.addCleanup(hold.stop)
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.profile = self.root / "profile"
        self.profile.mkdir()

    def preflight(self, game, name="preflight", **kwargs):
        runtime = FakeRuntime(self.profile, game=game)
        with redirect_stdout(io.StringIO()):
            passed = farm.run_preflight(self.root / name, runtime=runtime, **kwargs)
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
        # One indoor move by prepare_arm, five by the dialogue check, then the scripted walk.
        # No move was spent on a refusal.
        self.assertEqual(game.moves, 1 + 5 + sum(a == "move" for a, *_ in farm.WALK_OUT + farm.WALK_BACK))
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

    def test_a_preflight_with_the_amended_notebook_saves_the_opening_its_episode_sends(self):
        # The preflight builds its opening request apart from the live runner. With the
        # amended notebook the two must still agree field for field, or every paid run
        # would stop at the opening check.
        self.assertTrue(self.preflight(MapGame(), features=AMENDED)[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        notebook = json.loads(opening["input"])["notebook"]
        self.assertEqual(list(notebook), ["current_plan", "findings", "steps", "step_log", "observed",
                                          "exploration_grid"])
        self.assertEqual((notebook["steps"], notebook["step_log"], notebook["observed"]),
                         ({"open": [], "closed": []}, [], [{"day": 1}]))
        self.assertEqual(farm.check(directory, features=AMENDED)["preflight"], "matches the current protocol")
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", features=AMENDED,
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        # The request went out, so the opening check passed. The fake provider then refused it.
        self.assertEqual(len(sent), 1)

    def test_a_preflight_with_the_plan_interval_saves_the_opening_its_episode_sends(self):
        # The plan interval adds a runner-written field beside the plan. The preflight's
        # opening must hold it where the live runner puts it, or the paid run would stop
        # at the opening check.
        features = replace(AMENDED, plan_interval=True)
        self.assertTrue(self.preflight(MapGame(), features=features)[0])
        directory = self.root / "preflight"
        notebook = json.loads(json.loads((directory / farm.OPENING).read_text())["input"])["notebook"]
        self.assertEqual(list(notebook), ["current_plan", "plan_state", "findings", "steps", "step_log",
                                          "observed", "exploration_grid"])
        self.assertEqual(notebook["plan_state"], {"written_turn": None, "written_day": None, "next_edit_turn": 1})
        # A preflight made without the interval does not start an episode with it.
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory, features=AMENDED)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", features=features,
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        # The request went out, so the opening check passed. The fake provider then refused it.
        self.assertEqual(len(sent), 1)

    def test_preflight_declines_and_closes_the_sleep_question_and_stays_on_spring_1(self):
        # The second farm episode was interrupted after the model answered No to the sleep
        # question and closed it. Declining is a choice the model must be able to make, so
        # the preflight makes it on the real game: answer No, then on a second prompt use
        # close_menu, and require each time that the world the runner reports is still the
        # world a moment later, while paused as for a decision. It must never sleep.
        game = MapGame()
        passed, _, result = self.preflight(game)
        self.assertEqual((passed, result["error"]), (True, None))
        dialogue = json.loads((self.root / "preflight/dialogue.json").read_text())
        self.assertEqual(dialogue["declined_index"], 2)
        self.assertTrue(dialogue["close_menu_dismissed_question"])
        # prepare_arm closes the map before this check, so only the last two presses are its own.
        presses = [a for a in game.actions if a == "close_menu" or a[0] == "choose_option"]
        # No is pressed twice because the game swallows the first press on a fresh question.
        self.assertEqual(presses[-3:], [("choose_option", 2), ("choose_option", 2), "close_menu"])
        self.assertEqual(game.day, 1)
        # The farmer is back where the boundary walk starts, so the two checks compose.
        self.assertEqual(dialogue["steps"][-1]["position"], [8, 9])

    def test_preflight_fails_when_a_dismissed_dialogue_is_misreported(self):
        # Either fault would interrupt a paid episode, so each must fail the free check.
        cases = {"No is ignored": (MapGame(no_closes=False), "Answering No left the sleep question open"),
                 "closes during the pause": (MapGame(late_close=True), "fresh display probe disagree")}
        for name, (game, message) in cases.items():
            with self.subTest(name):
                passed, runtime, result = self.preflight(game, name)
                self.assertFalse(passed)
                self.assertRegex(result["error"], message)
                self.assertEqual((game.day, runtime.stops), (1, 1))
                # The steps taken before the failure are the evidence for diagnosing it.
                self.assertEqual(result["steps_before_failure"][-1]["position"], [10, 9])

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

    def test_a_preflight_with_long_moves_saves_the_opening_its_episode_sends(self):
        # The move limit is stated in the prompt. The preflight builds its opening request
        # apart from the live runner, so both must carry the lifted wording, or every paid
        # run would stop at the opening check. The closed exits must still be refused.
        self.assertTrue(self.preflight(MapGame(), move_radius=pilot.MOVE_TO_VIEW)[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertTrue(opening["instructions"].endswith(
            "A move can target any listed tile, including one far from the farmer. A place that is not listed is reached in several moves."))
        # Nothing the model is sent may still state a three-tile move limit. The first
        # long-move episode carried one in the guidance text and never moved further.
        # This preflight observes in radius3 mode, whose view does reach three tiles, so
        # the one sentence that says so is set aside. A Viewport episode is not sent it.
        everything = json.dumps(opening).replace(
            "radius3 covers at most three tiles in each direction from the farmer", "")
        self.assertNotRegex(everything, r"(?i)\b(3|three) tiles|-3 to 3")
        viewport = pilot.episode_instructions(pilot.MemoryFeatures(), "viewport",
                                              farm.guidance(pilot.MOVE_TO_VIEW), pilot.MOVE_TO_VIEW)
        self.assertNotRegex(viewport, r"(?i)\b(3|three) tiles|-3 to 3")
        self.assertIn("to a different listed tile at any distance.", opening["instructions"])
        boundary = json.loads((directory / "boundary.json").read_text())
        self.assertEqual([(e["exit"], e["position"]) for e in boundary["refused_exits"]],
                         [("BusStop", [80, j]) for j in range(15, 19)])
        self.assertEqual(farm.check(directory, move_radius=pilot.MOVE_TO_VIEW)["preflight"],
                         "matches the current protocol")
        # A preflight made with long moves does not start a three-tile episode.
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", move_radius=pilot.MOVE_TO_VIEW,
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        # The request went out, so the opening check passed. The fake provider then refused it.
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["instructions"], opening["instructions"])
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual(start["move_radius"], "view")

    def test_a_preflight_with_reasoning_summaries_saves_the_opening_its_episode_sends(self):
        # Scenario: the preflight builds its opening request apart from the live runner.
        # Both must ask for the summary, or every paid run would stop at the opening check.
        self.assertTrue(self.preflight(MapGame(), reasoning_summary="auto")[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertEqual(opening["reasoning"], {"effort": "medium", "summary": "auto"})
        self.assertEqual(farm.check(directory, reasoning_summary="auto")["preflight"],
                         "matches the current protocol")
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", reasoning_summary="auto",
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        # The request went out, so the opening check passed. The fake provider then refused it.
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["reasoning"], {"effort": "medium", "summary": "auto"})
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual(start["reasoning_summary"], "auto")

    def test_a_preflight_at_high_effort_saves_the_opening_its_episode_sends(self):
        # Scenario: the preflight and the live runner each build the opening request.
        # Both must carry the chosen effort, and the trace must record it, so a reader
        # can tell a high-effort episode from a medium one.
        self.assertTrue(self.preflight(MapGame(), reasoning_effort="high")[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertEqual(opening["reasoning"], {"effort": "high"})
        self.assertEqual(farm.check(directory, reasoning_effort="high")["preflight"],
                         "matches the current protocol")
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", reasoning_effort="high",
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["reasoning"], {"effort": "high"})
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual(start["reasoning_effort"], "high")

    def test_a_preflight_with_another_objective_saves_the_opening_its_episode_sends(self):
        # Scenario: the preflight and the live runner each build the opening request.
        # Both must carry the chosen objective sentence and not the recorded one, or an
        # episode would be reviewed under one wording and played under another.
        self.assertTrue(self.preflight(MapGame(), farm_aim="money_and_order")[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertIn("You have two aims for the farm.", opening["instructions"])
        self.assertNotIn("The farm earns money by selling what it grows.", opening["instructions"])
        self.assertEqual(farm.check(directory, farm_aim="money_and_order")["preflight"],
                         "matches the current protocol")
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", farm_aim="money_and_order",
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["instructions"], opening["instructions"])
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertEqual(start["protocol"]["farm_aim"], "money_and_order")
        self.assertIn("You have two aims for the farm.", start["instructions"])

    def test_a_preflight_with_the_input_list_saves_the_opening_its_episode_sends(self):
        # Scenario: the preflight and the live runner each build the opening request. Both
        # must offer do_in_order and carry its guide, or an episode would be reviewed
        # with one set of tools and played with another. Without the flag neither appears.
        self.assertTrue(self.preflight(MapGame(), input_list=True)[0])
        directory = self.root / "preflight"
        opening = json.loads((directory / farm.OPENING).read_text())
        self.assertEqual(opening["tools"][0]["name"], pilot.LIST_ACTION)
        self.assertTrue(opening["instructions"].endswith(pilot.LIST_GUIDE))
        self.assertEqual(farm.check(directory, input_list=True)["preflight"], "matches the current protocol")
        with self.assertRaisesRegex(TrialError, "different protocol"):
            farm.check(directory)
        plain = farm.opening_request(json.loads(opening["input"]), pilot.episode_instructions(farm.FEATURES, farm.MODE))
        self.assertNotIn(pilot.LIST_ACTION, [tool["name"] for tool in plain["tools"]])
        self.assertNotIn("do_in_order", plain["instructions"])
        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(401, json={"error": {"message": "offline", "type": "invalid_request_error"}})
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            farm.run_episode(self.root / "episode", directory, "5", input_list=True,
                             runtime=FakeRuntime(self.profile, game=MapGame()), key="offline-not-a-key")
        self.assertEqual(len(sent), 1)
        self.assertEqual((sent[0]["instructions"], sent[0]["tools"]), (opening["instructions"], opening["tools"]))
        start = json.loads((self.root / "episode/episode.jsonl").read_text().splitlines()[0])
        self.assertTrue(start["input_list"])
        self.assertTrue(start["protocol"]["input_list"])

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

    def test_memory_flags_select_the_notebook_and_the_check_names_what_is_on(self):
        # The owner reads the check before approving a paid run, so it must say which memory
        # the run would use. No flags must mean the recorded condition.
        amended = ["--steps", "--step-log", "--no-recent-actions", "--observed-facts"]
        for flags, features in (([], FEATURES), (amended, AMENDED)):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                self.assertEqual(json.loads(output.getvalue())["memory"],
                                 [name for name, on in asdict(features).items() if on])
        # A set of flags the memory rules reject is a usage error, before anything runs.
        with redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit) as stop:
            farm.main(["check", "--step-log"])
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("recent_actions", errors.getvalue())

    def test_the_move_radius_flag_takes_a_number_or_view_and_the_check_names_it(self):
        # The owner reads the check before approving a paid run, so it must say how far a
        # move may reach. No flag must mean the recorded three tiles.
        for flags, expected in (([], 3), (["--move-radius", "8"], 8), (["--move-radius", "view"], "view")):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                self.assertEqual(json.loads(output.getvalue())["move_radius"], expected)
        # Anything else is a usage error, before anything runs.
        for bad in ("0", "-2", "far", "2.5"):
            with self.subTest(bad=bad), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
                farm.main(["check", "--move-radius", bad])
            self.assertEqual(stop.exception.code, 2)

    def test_the_reasoning_summary_flag_is_off_by_default_and_the_check_names_it(self):
        # Scenario: the owner reads the check before approving a paid run, so it must say
        # whether summaries are asked for. No flag must mean the recorded request.
        for flags, expected in (([], None), (["--reasoning-summary", "auto"], "auto"),
                                (["--reasoning-summary", "detailed"], "detailed")):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                self.assertEqual(json.loads(output.getvalue())["reasoning_summary"], expected)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            farm.main(["check", "--reasoning-summary", "verbose"])
        self.assertEqual(stop.exception.code, 2)

    def test_the_reasoning_effort_flag_defaults_to_medium_and_the_check_names_it(self):
        # Scenario: the owner reads the check before approving a paid run, so it must
        # name the effort. No flag must mean the medium of every recorded episode.
        for flags, expected in (([], "medium"), (["--reasoning-effort", "high"], "high")):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                self.assertEqual(json.loads(output.getvalue())["reasoning_effort"], expected)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            farm.main(["check", "--reasoning-effort", "extreme"])
        self.assertEqual(stop.exception.code, 2)

    def test_the_objective_flag_defaults_to_the_recorded_wording_and_the_check_names_it(self):
        # Scenario: the owner reads the check before approving a paid run, so it must
        # name the wording and show the objective in full. No flag must mean the
        # sentence every farm-stage episode through December 9, 2026 was sent.
        for flags, aim, sentence in (([], "recorded", "The farm earns money by selling what it grows."),
                                     (["--objective", "money_and_order"], "money_and_order", "You have two aims"),
                                     (["--objective", "none"], "none", "think. You can move freely")):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                summary = json.loads(output.getvalue())
                self.assertEqual(summary["farm_aim"], aim)
                self.assertIn(sentence, summary["objective"])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            farm.main(["check", "--objective", "fun"])
        self.assertEqual(stop.exception.code, 2)

    def test_the_input_list_flag_is_off_unless_given_and_the_check_names_it(self):
        # Scenario: the owner reads the check before approving a paid run, so it must say
        # whether the model may send several inputs in one reply.
        for flags, expected in (([], False), (["--input-list"], True)):
            output = io.StringIO()
            with self.subTest(flags=flags), redirect_stdout(output):
                self.assertEqual(farm.main(["check", *flags]), 0)
                self.assertIs(json.loads(output.getvalue())["input_list"], expected)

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
