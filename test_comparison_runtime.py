"""Offline lifecycle, guard, runner and metric checks. No model or game service calls."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest
from unittest.mock import MagicMock, Mock, patch

import comparison_runtime as runtime
from comparison_budget import ComparisonBudget
from comparison_metrics import left_at_bedtime, measure
from parsnip import TrialError
import pilot
from memory_features import FEATURES
from stardew_guidance import StardewGuidance
from test_observation_comparison import complete_scene
from test_pilot import Game, response


class PreparationTests(unittest.TestCase):
    def test_guard_records_actual_state_differences_in_failure_trace(self):
        # A chair transition used to leave only a generic error, losing the
        # fresh probe needed to distinguish seating from display/focus changes.
        raw = complete_scene()
        world = pilot.view(raw)
        raw["Player"]["Position"] = {"X": 4, "Y": 4}
        client = Mock(observation_mode="viewport")
        client._post_message.return_value = json.dumps(raw)
        with self.assertRaises(TrialError) as caught:
            runtime.TrialGuard(client, lambda: None)(world, "after_dispatch")
        event = pilot.failure_event(caught.exception, 304)
        self.assertEqual(event["state_mismatch"], {
            "phase": "after_dispatch", "differences": {
                "position": {"expected": world["position"], "observed": [4, 4]}}})

    def test_startup_recovers_focus_after_window_appears(self):
        # The first activation is lost during window creation. A later visible-window
        # activation must recover without restarting or accepting a brief focus flash.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            owner = runtime.LocalRuntime(root, root, root)
            owner.pid = 1234
            owner.startup_focus_path = root / "startup.jsonl"
            clock, activations, focused = [0.0], [], [False]

            def command(argv, **kwargs):
                if "--display" in argv:
                    windows = [] if clock[0] < 6 else [
                        {"layer": 0, "bounds": {"Width": 2056, "Height": 1290}}]
                    return Mock(stdout=json.dumps({"windows": windows}), returncode=0)
                if "--activate" in argv:
                    activations.append(clock[0])
                    focused[0] = clock[0] >= 6
                reading = {"focus": "foreground" if focused[0] else "background",
                           "foreground_bundle_id": "game" if focused[0] else "test.editor",
                           "foreground_pid": 1234 if focused[0] else 99}
                return Mock(stdout=json.dumps(reading), returncode=0 if focused[0] else 1)

            with patch.object(runtime.subprocess, "run", side_effect=command), \
                    patch.object(runtime.time, "monotonic", side_effect=lambda: clock[0]), \
                    patch.object(runtime.time, "sleep", side_effect=lambda s: clock.__setitem__(0, clock[0] + s)):
                owner.wait_for_focus()
            self.assertGreaterEqual(activations[1], 6)
            self.assertGreaterEqual(clock[0] - activations[-1], 5)
            self.assertLessEqual(len(activations), 3)
            recorded = [json.loads(s) for s in owner.startup_focus_path.read_text().splitlines()]
            self.assertTrue(any(r.get("foreground_bundle_id") == "test.editor" for r in recorded))

    def test_startup_retries_are_bounded_and_manual_focus_can_recover(self):
        # An uncooperative desktop must not trigger endless activation. A manual
        # click can recover after retries stop, but a windowless app cannot pass.
        for manual_click, visible in ((30, True), (None, True), (None, False)):
            with self.subTest(manual_click=manual_click, visible=visible), TemporaryDirectory() as tmp:
                root = Path(tmp)
                owner = runtime.LocalRuntime(root, root, root)
                owner.pid = 1234
                owner.startup_focus_path = root / "startup.jsonl"
                clock, activations = [0.0], []

                def command(argv, **kwargs):
                    if "--activate" in argv:
                        activations.append(clock[0])
                    if "--display" in argv:
                        windows = [{"layer": 0, "bounds": {"Width": 2056, "Height": 1290}}] if visible else []
                        return Mock(stdout=json.dumps({"windows": windows}), returncode=0)
                    focused = manual_click is not None and clock[0] >= manual_click
                    return Mock(stdout=json.dumps({"focus": "foreground" if focused else "background"}),
                                returncode=0 if focused else 1)

                with patch.object(runtime.subprocess, "run", side_effect=command), \
                        patch.object(runtime.time, "monotonic", side_effect=lambda: clock[0]), \
                        patch.object(runtime.time, "sleep", side_effect=lambda s: clock.__setitem__(0, clock[0] + s)):
                    if manual_click is None:
                        with self.assertRaisesRegex(TrialError, "120 seconds"):
                            owner.wait_for_focus()
                        self.assertEqual(clock[0], 120)
                    else:
                        owner.wait_for_focus()
                        self.assertEqual(clock[0], 35)
                self.assertEqual(len(activations), 3 if visible else 1)
                self.assertTrue(all(b - a >= 5 for a, b in zip(activations, activations[1:])))

    def test_measured_focus_loss_is_not_hidden_by_later_recovery(self):
        # Historical loss invalidates a measured interval even if the current
        # foreground check succeeds. The guard must not activate the game itself.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            owner = runtime.LocalRuntime(root, root, root)
            owner.pid = 1234
            owner.audit = Mock(poll=lambda: None)
            owner.focus_path = root / "focus.jsonl"
            owner.focus_path.write_text('{"focus":"background"}\n{"focus":"foreground"}\n')
            native = {"screens": [{"index": 0, "builtin": True, "bounds_top_left": [0, 0, 2056, 1329]}],
                      "windows": [{"layer": 0, "bounds": {"X": 0, "Y": 39, "Width": 2056, "Height": 1290}}]}
            commands = []

            def command(argv, **kwargs):
                commands.append(argv)
                return Mock(stdout=json.dumps(native if "--display" in argv else {"focus": "foreground"}), returncode=0)

            with patch.object(runtime.subprocess, "run", side_effect=command):
                with self.assertRaisesRegex(TrialError, "recorded a loss"):
                    owner.check_focus()
            self.assertFalse(any("--activate" in argv for argv in commands))

    def test_startup_waits_for_marker_and_handshake_before_loading_once(self):
        # Simulated OS/process/socket boundaries exercise the actual lifecycle.
        # A listening socket alone must never authorize loading the save.
        import parsnip
        native = {"screens": [{"index": 1, "builtin": True, "bounds_top_left": [0, 0, 2056, 1329]}],
                  "windows": [{"layer": 0, "bounds": {"X": 0, "Y": 39, "Width": 2056, "Height": 1290}}]}
        # "long_audit" is a ready launch for an episode longer than the one-hour arms. The
        # foreground audit must be told to outlive it, because check_focus stops the run
        # as soon as the audit process has exited.
        for scenario in ("ready", "long_audit", "no_marker", "lost_handshake"):
            with self.subTest(scenario=scenario), TemporaryDirectory() as tmp:
                root = Path(tmp)
                profile = root / "profile"
                profile.mkdir()
                for name in ("startup_preferences", "default_options"):
                    (profile / name).write_text("<Options><displayIndex>0</displayIndex><zoomLevel>0.75</zoomLevel></Options>")
                owner = runtime.LocalRuntime(root, profile, root,
                                             **({"audit_seconds": 34200} if scenario == "long_audit" else {}))
                clock, sent, launched = [0.0], [], []
                raw = complete_scene()
                raw["Player"]["Position"] = {"X": 9, "Y": 9}
                raw["GameState"]["Time"] = 610
                raw["Observation"].update(mode="radius3", tile_bounds=[6, 6, 12, 12])
                def command(argv, **kwargs):
                    if argv[0] == "lsof":
                        return Mock(stdout="1234" if (root / "radius3-game.log").exists() else "", returncode=0)
                    if argv[0] == "pgrep":
                        return Mock(stdout=b"", returncode=1)
                    # SMAPI can finish before a native window becomes visible.
                    # Stable foreground must precede the on-screen placement check.
                    if "--display" in argv and clock[0] < 5:
                        return Mock(stdout=json.dumps({**native, "windows": []}), returncode=0)
                    return Mock(stdout=json.dumps(native if "--display" in argv else {"focus": "foreground"}), returncode=0)
                def launch(argv, **kwargs):
                    launched.append(argv)
                    return Mock(pid=1234, poll=lambda: None)
                def sleep(seconds):
                    clock[0] += seconds
                    if clock[0] >= 2 and scenario != "no_marker":
                        (root / "radius3-game.log").write_text("Type 'help' for help")
                def connection(*args, **kwargs):
                    conn = MagicMock()
                    conn.__enter__.return_value = conn
                    def send(data):
                        self.assertIn("Type 'help' for help", (root / "radius3-game.log").read_text())
                        sent.append(data.decode())
                        if data.startswith(b"load_game_record"):
                            self.assertEqual(sent[0], "observe_v3%radius3")
                    conn.sendall.side_effect = send
                    conn.recv.side_effect = lambda size: b"" if scenario == "lost_handshake" else (json.dumps(raw) + "<EOF>").encode()
                    return conn
                with patch.object(runtime.subprocess, "run", side_effect=command), \
                        patch.object(runtime.subprocess, "Popen", side_effect=launch), \
                        patch.object(runtime.os, "getpgid", return_value=1234), \
                        patch.object(runtime.time, "monotonic", side_effect=lambda: clock[0]), \
                        patch.object(runtime.time, "sleep", side_effect=sleep), \
                        patch.object(parsnip.socket, "create_connection", side_effect=connection):
                    try:
                        if scenario in ("ready", "long_audit"):
                            owner.start("radius3")
                            # The audit is the last process launched. Its final argument is its lifetime.
                            self.assertEqual(launched[-1][1:], ["1234", "34200" if scenario == "long_audit" else "3900"])
                            self.assertEqual(sum(s.startswith("load_game_record") for s in sent), 1)
                            self.assertIn("pause", sent[-1])
                            self.assertIn("<displayIndex>1</displayIndex>", (profile / "startup_preferences").read_text())
                        else:
                            with self.assertRaises((TrialError, ConnectionError)):
                                owner.start("radius3")
                            self.assertFalse(any(s.startswith("load_game_record") for s in sent))
                    finally:
                        for stream in owner.logs:
                            stream.close()

    def test_builtin_display_selection_and_actual_window_placement(self):
        # A same-sized game window on the external primary screen must fail.
        # Display indices can change when the laptop becomes primary.
        native = {"screens": [
            {"index": 0, "builtin": False, "bounds_top_left": [0, 0, 3840, 2160]},
            {"index": 1, "builtin": True, "bounds_top_left": [1076, 2160, 2056, 1329]}],
            "windows": [{"layer": 0, "bounds": {"X": 0, "Y": 39, "Width": 2056, "Height": 1290}}]}
        self.assertEqual(runtime.builtin_display(native)["index"], 1)
        with self.assertRaisesRegex(TrialError, "built-in"):
            runtime.require_builtin_window(native)
        native["windows"][0]["bounds"].update(X=1076, Y=2199)
        runtime.require_builtin_window(native)
        native["screens"][1]["index"] = 0
        self.assertEqual(runtime.builtin_display(native)["index"], 0)
        native["screens"] = []
        with self.assertRaisesRegex(TrialError, "built-in"):
            runtime.builtin_display(native)

    def test_yaml_preview_equals_actual_episode_wire_request(self):
        # HTTP is intercepted at the transport boundary. Real projection, memory,
        # guidance, episode construction and SDK serialization still run.
        import httpx2
        class SceneGame(Game):
            def __init__(self, mode):
                super().__init__()
                self.observation_mode = mode
            def observe(self):
                raw = complete_scene()
                raw["Observation"]["mode"] = self.observation_mode
                if self.observation_mode == "radius3":
                    raw["Observation"]["tile_bounds"] = [2, 2, 9, 9]
                next(t for t in raw["SurroundingsData"] if t["position"] == [9, 5])["tile_properties"] = "Water: True; "
                return json.dumps(raw)

        sent = []
        def reply(request):
            sent.append(json.loads(request.content))
            body = response("wait", seconds=1, current_plan=None)
            body.update(id="offline", object="response", usage={"input_tokens": 1000, "output_tokens": 200,
                        "total_tokens": 1200, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}})
            return httpx2.Response(200, json=body)

        guidance = StardewGuidance.load()
        budget = ComparisonBudget(calls_per_arm=1)
        with TemporaryDirectory() as tmp, patch.object(httpx2.HTTPTransport, "handle_request", side_effect=reply):
            for mode in ("radius3", "viewport"):
                budget.begin_arm(mode)
                game = SceneGame(mode)
                expected = runtime.comparison.request_preview(pilot.observe(game), mode, guidance)
                outcome = pilot.trace_episode(game, "offline-not-a-key", Path(tmp) / f"{mode}.jsonl",
                    features=FEATURES, horizon=pilot.CALL_LIMIT, spend_limit=1, guidance=guidance, budget=budget,
                    reasoning_effort="medium", max_output_tokens=4096)
                self.assertEqual(outcome, "budget_exhausted")
                self.assertEqual(sent[-1], expected)
        self.assertEqual(len(sent), 2)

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
        with self.assertRaisesRegex(TrialError, "Camera or display changed") as caught:
            runtime.TrialGuard(client, lambda: None)(world, "after_dispatch")
        self.assertEqual(pilot.failure_event(caught.exception, 1)["state_mismatch"], {
            "phase": "after_dispatch", "differences": {"coverage.viewport": {
                "expected": world["coverage"]["viewport"], "observed": raw["Observation"]["viewport"]}}})

    def test_matching_but_nonstandard_menu_display_is_rejected(self):
        # Matching observations alone cannot authorize a run at the wrong zoom.
        raw = complete_scene()
        raw["CurrentMenuData"] = {"type": "Map"}
        raw["SurroundingsData"] = []
        raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0], zoom=.75)
        client = Mock(observation_mode="viewport")
        client._post_message.return_value = json.dumps(raw)
        with self.assertRaisesRegex(TrialError, "Fixed display drift") as caught:
            runtime.TrialGuard(client, lambda: None)(pilot.view(raw), "before_request")
        self.assertEqual(pilot.failure_event(caught.exception, 1)["state_mismatch"], {
            "phase": "before_request", "differences": {
                "coverage.zoom": {"expected": 1.0, "observed": .75}}})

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

    def test_paid_hold_and_missing_preview_stop_before_lifecycle(self):
        # Even supplying credentials and a matching protocol cannot bypass this
        # preparation-only protocol. No runtime object is needed to reject it.
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "must-not-exist"
            with self.assertRaisesRegex(TrialError, "on hold"):
                runtime.run_session(output, None, paid=True, key="offline-not-a-key",
                                    reviewed_protocol=runtime.comparison.protocol(), reviewed_preflight=Path(tmp))
            with self.assertRaisesRegex(TrialError, "reviewed offline preview"):
                runtime.run_session(output, None)
            self.assertFalse(output.exists())

    def test_runtime_dll_must_match_preview_before_profile_or_game_access(self):
        # A caller can name its own DLL, but that must not bypass the experiment's
        # reviewed build. The mismatching file is temporary, never the installed mod.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            preview = root / "preview"
            runtime.comparison.preview(preview)
            wrong = root / "wrong.dll"
            wrong.write_bytes(b"different-build")
            owner = Mock(build=wrong, mods=runtime.REVIEWED_MODS)
            with self.assertRaisesRegex(TrialError, "Runtime DLL"):
                runtime.run_session(root / "must-not-exist", owner, reviewed_preview=preview)
            owner.require_stopped.assert_not_called()
            owner.start.assert_not_called()
            self.assertFalse((root / "must-not-exist").exists())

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

    def test_audit_lifetime_must_be_a_positive_whole_number_of_seconds(self):
        # The audit tool exits at once on a duration it cannot parse, which would surface
        # only later as "audit stopped unexpectedly" in the middle of a paid episode.
        for bad in (0, -5, 3900.5, "3900", True):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "audit"):
                runtime.LocalRuntime(Path("/unused"), Path("/unused"), Path("/unused"), audit_seconds=bad)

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

    def test_pair_preflight_checks_menu_hints_restoration_and_shutdown(self):
        # Simulate game boundaries, including real projection and payload construction.
        # Both openings succeed before the last owned-process shutdown fails.
        class OpeningGame(Game):
            def __init__(self, mode):
                super().__init__()
                self.observation_mode = mode
                self.position = [9, 9]

            def move_offset(self, dx, dy):
                self.position = [self.position[0] + dx, self.position[1] + dy]
                return "True"

            def interact(self, direction):
                return "Message received"

            def _raw(self, mode):
                raw = complete_scene()
                raw["Player"]["Position"] = dict(zip(("X", "Y"), self.position))
                raw["GameState"]["Time"] = 610
                raw["CurrentMenuData"] = self.menu
                raw["Furnitures"] = [{"position": "9, 8", "name": "Bed"}]
                raw["Observation"]["mode"] = mode
                if mode == "legacy":
                    raw.pop("Observation")
                elif self.menu["type"] == "Map":
                    raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
                elif mode == "radius3":
                    x, y = self.position
                    raw["Observation"]["tile_bounds"] = [max(0, x - 3), max(0, y - 3), min(12, x + 4), min(12, y + 4)]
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
            def __init__(self, profile, fail):
                self.profile, self.stops = profile, 0
                self.fail = fail
                self.build = runtime.PROJECT / runtime.comparison.BUILD
                self.mods = runtime.REVIEWED_MODS
            def require_stopped(self):
                pass
            def check_focus(self):
                pass
            def start(self, mode):
                return OpeningGame(mode)
            def stop(self):
                self.stops += 1
                if self.fail and self.stops >= 2:
                    raise TrialError("simulated shutdown failure")

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profile"
            profile.mkdir()
            preview = root / "preview"
            runtime.comparison.preview(preview)
            for fail in (False, True):
                with self.subTest(shutdown_failure=fail):
                    output = root / f"preflight-{fail}"
                    if fail:
                        with self.assertRaisesRegex(TrialError, "shutdown"):
                            runtime.run_session(output, FakeRuntime(profile, fail), reviewed_preview=preview)
                    else:
                        runtime.run_session(output, FakeRuntime(profile, fail), reviewed_preview=preview)
                        self.assertTrue(all(json.loads((output / "restoration.json").read_text())["original_files_match"].values()))
                    result = json.loads((output / "result.json").read_text())
                    self.assertEqual(set(result["results"]), {"radius3", "viewport"})
                    self.assertEqual(result["all_arms_passed"], not fail)
                    for mode in ("radius3", "viewport"):
                        opening = json.loads((output / mode / "opening.request.json").read_text())
                        menu = json.loads((output / mode / "map.request.json").read_text())
                        self.assertIn("local_guidance", json.loads(opening["input"]))
                        # Image requests wrap the serialized state in a text block.
                        self.assertNotIn("local_guidance", json.loads(menu["input"][0]["content"][0]["text"]))


class MeasurementTests(unittest.TestCase):
    def test_mechanic_outcomes_keep_missing_flags_and_unresolved_actions_distinct(self):
        world = pilot.observe(Game())
        events = []
        for turn, action in enumerate(("use", "use", "use", "interact", "interact"), 1):
            events.append({"event": "dispatch", "turn": turn, "action": action})
            if turn == 3:
                continue
            outcome = {"event": "observed", "turn": turn, "state": world}
            if turn == 1:
                outcome.update(effects={"no_observed_change": True}, action_result="nothing_selected_to_ship")
            if turn == 4:
                outcome.update(effects={"no_observed_change": False}, action_result=None)
            events.append(outcome)
        metrics = measure(events)["mechanics"]
        self.assertEqual((metrics["use"]["resolved"], metrics["use"]["unresolved"]), (2, 1))
        self.assertEqual(metrics["use"]["no_observed_change_rate"], .5)
        self.assertEqual(metrics["use"]["no_observed_change"]["unreported"], 1)
        self.assertEqual(metrics["use"]["action_results"], {"nothing_selected_to_ship": 1})
        self.assertEqual(metrics["interact"]["action_result_null"], 1)
        self.assertEqual(metrics["interact"]["action_result_absent"], 1)
        self.assertIsNone(measure([])["mechanics"]["use"]["no_observed_change_rate"])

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


def bedtime_request(turn, day, location="Farm", *, crops=(), items=(), menu="No Menu", time=700):
    """Build one request event that carries only what left_at_bedtime reads.

    crops is a sequence of (watered, ready) pairs. items is a sequence of (name, quantity).
    """
    tiles = []
    for index, (watered, ready) in enumerate(crops):
        tile = {"position": [index, 0], "crop": {"seed_id": "472"}, "watered": watered}
        if ready:
            tile["ready_to_harvest"] = True
        tiles.append(tile)
    inventory = [{"slot": slot, "name": name, "quantity": quantity} for slot, (name, quantity) in enumerate(items)]
    world = {"day": day, "time": time, "weather": "Sunny", "location": location, "tiles": tiles,
             "inventory": inventory, "menu": {"type": menu}}
    return {"event": "request", "turn": turn, "input": {"world": world}}


class BedtimeMeasureTests(unittest.TestCase):
    def test_work_left_is_read_from_the_last_farm_view_and_the_last_inventory_of_each_day(self):
        # Day 1: an earlier farm view shows more work than the last one, and the day ends
        # indoors. The farm counts must come from the last farm view, the inventory from
        # the day's last request. A menu view on the farm lists no tiles and must not count.
        events = [
            bedtime_request(1, 1, crops=[(False, False)] * 3, items=[("Parsnip Seeds", 9)]),
            bedtime_request(2, 1, crops=[(True, False), (False, False), (True, True)],
                            items=[("Parsnip Seeds", 5), ("Parsnip", 2)], time=810),
            bedtime_request(3, 1, menu="DialogueBox", time=820),
            bedtime_request(4, 1, "FarmHouse", items=[("Parsnip Seeds", 5), ("Parsnip", 2), ("Mixed Seeds", 1)]),
            bedtime_request(5, 2, crops=[(True, False)] * 3),
        ]
        result = left_at_bedtime(events)
        self.assertEqual(result["days"][0], {
            "day": 1, "ended": True, "weather": "Sunny",
            "last_farm_view": {"time": 810, "crops": 3, "ready_unharvested": 1, "dry": 1},
            "seeds_held": 6, "produce_held": 2, "work_left": True})
        self.assertEqual(result["ended_days_with_work_left"], 1)

    def test_a_day_never_spent_outside_is_unknown_and_not_clean(self):
        # Sleeping through a day gives no farm view. With nothing held, whether work was
        # left is unknown (None). Reporting zero would call a skipped day a finished one.
        events = [bedtime_request(1, 1, crops=[(True, False)]),
                  bedtime_request(2, 2, "FarmHouse"),
                  bedtime_request(3, 3, crops=[(True, False)])]
        first, second, third = left_at_bedtime(events)["days"]
        self.assertIs(first["work_left"], False)
        self.assertIsNone(second["last_farm_view"])
        self.assertIsNone(second["work_left"])
        # Seeds in hand are known work even without a farm view.
        held = left_at_bedtime([bedtime_request(1, 1, "FarmHouse", items=[("Parsnip Seeds", 2)]),
                                bedtime_request(2, 2, "FarmHouse")])["days"][0]
        self.assertIs(held["work_left"], True)
        # The trace's last day has no later day, so it is not a bedtime and is not counted.
        self.assertIs(third["ended"], False)

    def test_the_final_day_counts_as_ended_when_the_episode_finished(self):
        # A completed episode stops on the next morning without another request. The
        # finish event's state is the evidence that the last played day ended.
        events = [bedtime_request(1, 6, crops=[(True, True)]),
                  {"event": "finish", "state": {"day": 7}}]
        result = left_at_bedtime(events)
        self.assertIs(result["days"][0]["ended"], True)
        self.assertEqual(result["ended_days_with_work_left"], 1)
        self.assertEqual(left_at_bedtime([]), {"days": [], "ended_days_with_work_left": 0})
        # measure carries the same report. It needs complete states, so use the offline game's.
        world = pilot.observe(Game())
        full = [{"event": "request", "turn": 1, "input": {"world": world}}]
        self.assertEqual(measure(full)["left_at_bedtime"], left_at_bedtime(full))


if __name__ == "__main__":
    unittest.main()
