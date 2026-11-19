"""Offline lifecycle, guard, runner and metric checks. No model or game service calls."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest
from unittest.mock import Mock, patch

import comparison_runtime as runtime
from comparison_budget import ComparisonBudget
from comparison_metrics import measure
from parsnip import TrialError
import pilot
from reasoning_replay import FEATURES
from test_observation_comparison import complete_scene
from test_pilot import Game, response


class PreparationTests(unittest.TestCase):
    def test_profile_restoration_after_exception_includes_original_absence(self):
        # Only one original file exists. Cleanup must restore bytes and remove newly created files.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profile"
            profile.mkdir()
            (profile / "default_options").write_bytes(b"original")
            with self.assertRaisesRegex(RuntimeError, "simulated"):
                with runtime.preserve_profile(profile, root / "evidence/original-state"):
                    (profile / "default_options").write_bytes(b"changed")
                    (profile / "startup_preferences").write_bytes(b"new")
                    raise RuntimeError("simulated interrupted preparation")
            self.assertEqual((profile / "default_options").read_bytes(), b"original")
            self.assertFalse((profile / "startup_preferences").exists())
            self.assertTrue(all(json.loads((root / "evidence/restoration.json").read_text())["original_files_match"].values()))

    def test_restoration_refused_while_writer_remains_alive(self):
        # Avoid restoring bytes that a still-running game could immediately overwrite.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profile"
            profile.mkdir()
            (profile / "default_options").write_bytes(b"original")
            def still_running():
                raise TrialError("game remains alive")
            with self.assertRaises(TrialError):
                with runtime.preserve_profile(profile, root / "backup", require_stopped=still_running):
                    (profile / "default_options").write_bytes(b"working")
            self.assertEqual((root / "backup/default_options").read_bytes(), b"original")
            self.assertEqual((profile / "default_options").read_bytes(), b"working")

    def test_display_focus_and_deadline_reject_before_further_work(self):
        # Native focus and monotonic time are injected at external system boundaries.
        world = pilot.view(complete_scene())
        now = [0]
        client = Mock(observation_mode="viewport")
        client._post_message.return_value = json.dumps(complete_scene())
        guard = runtime.TrialGuard(client, lambda: None, clock=lambda: now[0])
        guard(world, "before_decision")
        bad = deepcopy(world)
        bad["coverage"]["zoom"] = .75
        with self.assertRaisesRegex(TrialError, "display"):
            guard(bad, "before_decision")
        now[0] = 3600
        with self.assertRaisesRegex(TrialError, "deadline"):
            guard(world, "before_dispatch")
        def background():
            raise TrialError("background")
        guard = runtime.TrialGuard(None, background)
        with self.assertRaisesRegex(TrialError, "background"):
            guard(world, "before_decision")

    def test_fresh_probe_catches_drift_during_map_image_capture(self):
        # The prompt snapshot can still say zoom=1 after a blocking image capture.
        # Checking only that snapshot would authorize spending on stale geometry.
        raw = complete_scene()
        world = pilot.view(raw)
        client = Mock(observation_mode="viewport")
        raw["Observation"]["zoom"] = .75
        client._post_message.return_value = json.dumps(raw)
        guard = runtime.TrialGuard(client, lambda: None)
        with self.assertRaisesRegex(TrialError, "display changed"):
            guard(world, "before_request")

    def test_matching_empty_map_observations_allow_background_camera_adjustment(self):
        # Live reproduction: opening the map changes camera Y from 438 to 439
        # without changing the player or display. No ground is exposed by a menu.
        for mode in ("radius3", "viewport"):
            with self.subTest(mode=mode):
                raw = complete_scene()
                raw["CurrentMenuData"] = {"type": "Map"}
                raw["SurroundingsData"] = []
                raw["Observation"].update(mode=mode, status="menu", tile_bounds=[0, 0, 0, 0],
                                          viewport=[3064, 438, 2056, 1329])
                world = pilot.view(raw)
                raw["Observation"]["viewport"][1] = 439
                client = Mock(observation_mode=mode)
                client._post_message.return_value = json.dumps(raw)
                runtime.TrialGuard(client, lambda: None)(world, "after_dispatch")

    def test_menu_camera_exception_still_rejects_display_and_state_changes(self):
        # Fake only the game transport. The real projection and guard must reject
        # each independent mismatch even when a harmless camera shift also occurs.
        changes = (
            ("Observation", "zoom", .75),
            ("Observation", "ui_scale", .75),
            ("Observation", "framebuffer_size", [1920, 1080]),
            ("Observation", "viewport", [3064, 439, 2055, 1329]),
            ("Observation", "viewport", [3064, 439, 2056, 1328]),
            ("Observation", "map_size", [13, 12]),
            ("Observation", "tile_bounds", [0, 0, 1, 1]),
            ("Observation", "status", "ready"),
            ("Player", "Position", {"X": 6, "Y": 5}),
            ("CurrentMenuData", "type", "Inventory"),
        )
        for mode in ("radius3", "viewport"):
            for section, key, value in changes:
                with self.subTest(mode=mode, section=section, key=key, value=value):
                    raw = complete_scene()
                    raw["CurrentMenuData"] = {"type": "Map"}
                    raw["SurroundingsData"] = []
                    raw["Observation"].update(mode=mode, status="menu", tile_bounds=[0, 0, 0, 0],
                                              viewport=[3064, 438, 2056, 1329])
                    world = pilot.view(raw)
                    raw["Observation"]["viewport"][1] = 439
                    raw[section][key] = value
                    client = Mock(observation_mode=mode)
                    client._post_message.return_value = json.dumps(raw)
                    with self.assertRaises(TrialError):
                        runtime.TrialGuard(client, lambda: None)(world, "before_request")

    def test_gameplay_camera_origin_change_is_still_rejected(self):
        # This also represents the first ready observation after closing a menu:
        # camera geometry matters again as soon as fresh ground is exposed.
        raw = complete_scene()
        world = pilot.view(raw)
        raw["Observation"]["viewport"][1] = 1
        client = Mock(observation_mode="viewport")
        client._post_message.return_value = json.dumps(raw)
        with self.assertRaisesRegex(TrialError, "Camera or display changed"):
            runtime.TrialGuard(client, lambda: None)(world, "after_dispatch")

    def test_matching_but_nonstandard_menu_display_is_rejected(self):
        # Matching observations alone cannot authorize a run at the wrong zoom.
        raw = complete_scene()
        raw["CurrentMenuData"] = {"type": "Map"}
        raw["SurroundingsData"] = []
        raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0], zoom=.75)
        client = Mock(observation_mode="viewport")
        client._post_message.return_value = json.dumps(raw)
        with self.assertRaisesRegex(TrialError, "Fixed display drift"):
            runtime.TrialGuard(client, lambda: None)(pilot.view(raw), "before_request")

    def test_guard_stops_dispatch_after_model_thinks(self):
        # Focus/display loss after a reply must prevent action, not only the next API call.
        game = Game()
        phases, events = [], []
        def check(world, phase):
            phases.append(phase)
            if phase == "before_dispatch":
                raise TrialError("display changed during inference")
        with self.assertRaises(TrialError):
            pilot.run_pilot(game, lambda inputs, **kw: response("wait", seconds=1, current_plan=None),
                            events.append, limit=1, delay=lambda _: None, check_state=check)
        self.assertEqual(phases, ["before_decision", "before_request", "before_dispatch"])
        self.assertFalse(any(e["event"] == "dispatch" for e in events))
        self.assertFalse(game.paused)

    def test_shared_budget_reaches_real_episode_provider(self):
        # Mock HTTP transport only. Three real episode calls must use the same ledger.
        import httpx2
        budget = ComparisonBudget(calls_per_arm=1)
        sent = []
        def reply(request):
            sent.append(request)
            body = response("wait", seconds=1, current_plan=None)
            body.update(id="offline", object="response", usage={"input_tokens": 1000, "output_tokens": 200,
                        "total_tokens": 1200, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}})
            return httpx2.Response(200, json=body)
        with TemporaryDirectory() as tmp, patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply):
            for mode in ("legacy", "radius3", "viewport"):
                budget.begin_arm(mode)
                outcome = pilot.trace_episode(Game(), "offline-not-a-key", Path(tmp) / f"{mode}.jsonl",
                    features=FEATURES, horizon=1, spend_limit=1, budget=budget, max_output_tokens=4096)
                self.assertEqual(outcome, "budget_exhausted")
        self.assertEqual(len(sent), 3)
        self.assertEqual(str(budget.spent_usd), "0.0006")
        self.assertEqual(budget.calls, {"legacy": 1, "radius3": 1, "viewport": 1})

    def test_paid_function_cannot_default_to_execution(self):
        # Authorization/settings checks precede even lifecycle calls and output creation.
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(TrialError, "Paid execution requires"):
                runtime.run_session(Path(tmp) / "must-not-exist", None, paid=True)
            self.assertFalse((Path(tmp) / "must-not-exist").exists())

    def test_launch_defaults_to_reviewed_build_and_refuses_a_mismatch(self):
        # The comparison must keep its reviewed build unless a caller names another.
        # A mods folder whose DLL differs from the named build must stop before any launch.
        owner = runtime.LocalRuntime(Path("/unused"), Path("/unused"), Path("/unused"))
        self.assertEqual(owner.mods, runtime.REVIEWED_MODS)
        self.assertEqual(owner.build, runtime.PROJECT / runtime.comparison.BUILD)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mods/StardojoMod").mkdir(parents=True)
            (root / "mods/StardojoMod/StardojoMod.dll").write_bytes(b"installed")
            (root / "expected.dll").write_bytes(b"reviewed")
            owner = runtime.LocalRuntime(Path("/unused"), Path("/unused"), root,
                                         mods=root / "mods", build=root / "expected.dll")
            with patch.object(owner, "require_stopped"), patch.object(runtime, "stage_start"), \
                    patch.object(runtime.subprocess, "Popen") as launch:
                with self.assertRaisesRegex(TrialError, "differs from the expected build"):
                    owner.start("radius3")
                launch.assert_not_called()
            for log in owner.logs:
                log.close()

    def test_audit_shutdown_failure_does_not_skip_game_cleanup(self):
        # External process operations are mocked so this check cannot signal a real PID.
        owner = runtime.LocalRuntime(Path("/unused"), Path("/unused"), Path("/unused"))
        owner.audit = Mock()
        owner.audit.wait.side_effect = subprocess.TimeoutExpired("audit", 5)
        owner.process = Mock(pid=987654)
        with patch.object(runtime.os, "killpg") as kill, patch.object(runtime.subprocess, "run") as command:
            command.return_value = Mock(stdout=b"", returncode=1)
            with self.assertRaisesRegex(TrialError, "audit shutdown"):
                owner.stop()
        kill.assert_called_once_with(987654, runtime.signal.SIGTERM)
        self.assertIsNone(owner.process)

    def test_surviving_child_is_killed_after_launcher_exits(self):
        # The launcher is already reaped, but its managed game child owns the port.
        # Fake monotonic time advances without sleeping through the grace period.
        owner = runtime.LocalRuntime(Path("/unused"), Path("/unused"), Path("/unused"))
        owner.process = Mock(pid=987654)
        killed = [False]
        def signal_group(group, sig):
            if sig == runtime.signal.SIGKILL:
                killed[0] = True
        def command(argv, **kwargs):
            if argv[0] == "pgrep":
                return Mock(stdout=b"" if killed[0] else b"123", returncode=1 if killed[0] else 0)
            return Mock(stdout="" if killed[0] else "123", returncode=0)
        with patch.object(runtime.os, "killpg", side_effect=signal_group) as kill, \
                patch.object(runtime.subprocess, "run", side_effect=command), \
                patch.object(runtime.time, "monotonic", side_effect=[0, 4, 5]):
            owner.stop()
        self.assertEqual([c.args[1] for c in kill.call_args_list], [runtime.signal.SIGTERM, runtime.signal.SIGKILL])
        self.assertIsNone(owner.process)

    def test_last_shutdown_failure_cannot_publish_passing_preflight(self):
        # Simulate game boundaries, including real projection and payload construction.
        # All three openings succeed before the last owned-process shutdown fails.
        class OpeningGame(Game):
            def __init__(self, mode):
                super().__init__()
                self.observation_mode = mode

            def _raw(self, mode):
                raw = complete_scene()
                raw["Player"]["Position"] = {"X": 9, "Y": 9}
                raw["GameState"]["Time"] = 610
                raw["CurrentMenuData"] = self.menu
                raw["Observation"]["mode"] = mode
                if mode == "legacy":
                    raw.pop("Observation")
                elif self.menu["type"] == "Map":
                    raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
                elif mode == "radius3":
                    raw["Observation"]["tile_bounds"] = [6, 6, 12, 12]
                return json.dumps(raw)

            def observe(self):
                return self._raw(self.observation_mode)

            def _post_message(self, command):
                return self._raw(command.split("%")[1])

            def open_map(self):
                self.menu = {"type": "Map"}

            def exit_menu(self):
                self.menu = {"type": "No Menu"}

            def map_png(self):
                import base64
                return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aOuoAAAAASUVORK5CYII=")

        class FakeRuntime:
            def __init__(self, profile):
                self.profile, self.stops = profile, 0
            def require_stopped(self):
                pass
            def check_focus(self):
                pass
            def start(self, mode):
                return OpeningGame(mode)
            def stop(self):
                self.stops += 1
                if self.stops >= 3:
                    raise TrialError("simulated shutdown failure")

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profile"
            profile.mkdir()
            output = root / "preflight"
            with self.assertRaisesRegex(TrialError, "shutdown"):
                runtime.run_session(output, FakeRuntime(profile))
            result = json.loads((output / "result.json").read_text())
            self.assertEqual(len(result["results"]), 3)
            self.assertFalse(result["all_arms_passed"])


class MeasurementTests(unittest.TestCase):
    def test_crop_changes_money_and_blocked_move_use_observed_evidence(self):
        # Two use actions plant then water the same visible tile. A following
        # move returns to the identical position and belongs in the failure rate.
        world = pilot.observe(Game())
        events = [{"event": "initial", "state": deepcopy(world)}]
        for turn, action in enumerate(("use", "use", "move"), 1):
            events.append({"event": "request", "turn": turn, "input": {"world": deepcopy(world)}})
            events.append({"event": "response", "turn": turn, "status": "completed", "proposed_action": action,
                           "usage": {"input_tokens": 1000, "output_tokens": 100,
                           "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                           "output_tokens_details": {"reasoning_tokens": 80}}})
            events.append({"event": "dispatch", "turn": turn, "action": action})
            if turn == 1:
                world["tiles"][0].update(crop={"seed_id": "472"}, watered=False)
            if turn == 2:
                world["tiles"][0]["watered"] = True
                world["money"] += 20
            events.append({"event": "observed", "turn": turn, "state": deepcopy(world)})
        result = measure(events)
        self.assertEqual((result["observed_planted_tiles"], result["observed_watered_tiles"]), (1, 1))
        self.assertEqual(result["money_change"], 20)
        self.assertEqual(result["no_displacement_rate"], 1)
        self.assertEqual(result["known_usage_cost_usd"], "0.00045")
        self.assertEqual(result["tokens_reported"]["reasoning_tokens"], 240)

    def test_resolved_unresolved_rejected_and_repeated_moves_stay_distinct(self):
        # Four completed A-B-A-B-A moves form one pattern. A fifth unresolved move
        # and a sixth rejected proposal must not inflate resolved-movement rates.
        start = pilot.observe(Game())
        events = [{"event": "initial", "state": deepcopy(start)}]
        for turn in range(1, 7):
            before = deepcopy(start)
            before["position"] = [5 + (turn - 1) % 2, 5]
            events.append({"event": "request", "turn": turn, "input": {"world": before}})
            events.append({"event": "response", "turn": turn, "status": "completed", "proposed_action": "move",
                           "usage": {"input_tokens": 1000, "output_tokens": 100}})
            if turn == 6:
                events.append({"event": "rejected", "turn": turn, "state": before})
                continue
            events.append({"event": "dispatch", "turn": turn, "action": "move", "args": {}})
            if turn == 5:
                continue
            after = deepcopy(before)
            after["position"] = [5 + turn % 2, 5]
            events.append({"event": "observed", "turn": turn, "state": after})
        result = measure(events)
        self.assertEqual((result["moves_resolved"], result["moves_unresolved"], result["rejected_moves"]), (4, 1, 1))
        self.assertEqual(result["repeated_routes"], 1)
        self.assertEqual(result["no_displacement_rate"], 0)
        self.assertEqual(result["distinct_player_positions"], 2)
        self.assertEqual(result["new_areas_entered"], 0)

    def test_no_response_is_not_zero_cost_or_successful_action(self):
        # An interrupted POST has unknown cost. Zero denominators remain null.
        state = pilot.observe(Game())
        result = measure([{"event": "request", "turn": 1, "input": {"world": state}}])
        self.assertEqual(result["responses_missing"], 1)
        self.assertIsNone(result["no_displacement_rate"])
        self.assertIsNone(result["positions_per_100_completed_calls"])


if __name__ == "__main__":
    unittest.main()
