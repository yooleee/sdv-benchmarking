"""Local macOS lifecycle and no-spend preflight for the YAML observation pair.

The context owns only the game process it launches and restores six profile files
after that process exits. Paid orchestration is callable only with explicit consent,
and is deliberately not exposed as a CLI command during preparation.
"""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from xml.etree import ElementTree

from baseline import action_payload
from common import PROJECT, SLOT, START, TrialError, file_hash, save_fingerprint, write_json
from comparison_budget import ComparisonBudget, OUTPUT_LIMIT
from comparison_metrics import DEFINITIONS, measure
import observation_comparison as comparison
import pilot
from memory_features import FEATURES

PROFILE_FILES = ("startup_preferences", "default_options", *(f"Saves/{SLOT}/{name}" for name in
                  (SLOT, SLOT + "_old", "SaveGameInfo", "SaveGameInfo_old")))


@contextmanager
def preserve_profile(profile, backup, *, require_stopped=lambda: None):
    """Back up and restore the affected files, including their original absence.

    Args:
        profile: Stardew configuration directory, with no running game writer.
        backup: New evidence directory retaining the original bytes and hashes.
    Yields:
        Nothing. The caller must stop its game process before leaving this context.
    Why:
        Test saves and display preferences must not replace the user's own state.
    """
    backup.mkdir(parents=True, exist_ok=False)
    original = {}
    for name in PROFILE_FILES:
        source = profile / name
        if source.is_symlink():
            raise TrialError("Refusing a symlinked working profile file.")
        original[name] = file_hash(source) if source.exists() else None
        if source.exists():
            target = backup / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    write_json(backup / "hashes.json", original)
    try:
        yield
    finally:
        require_stopped()
        for name, digest in original.items():
            target = profile / name
            if digest is None:
                target.unlink(missing_ok=True)
            else:
                shutil.copy2(backup / name, target)
        matches = {name: (file_hash(profile / name) if (profile / name).exists() else None) == digest
                   for name, digest in original.items()}
        write_json(backup.parent / "restoration.json", {"original_files_match": matches})
        if not all(matches.values()):
            raise TrialError("Profile restoration could not be verified.")


def builtin_display(native):
    """Return the unique built-in screen from a native inventory, or fail closed.

    Args:
        native: JSON returned by focus_audit --display.
    Returns:
        The screen record, including its current display index and desktop bounds.
    Why:
        A primary display can be external, and screen indices change with layout.
    """
    screens = [s for s in native.get("screens", []) if s.get("builtin") is True]
    if len(screens) != 1 or type(screens[0].get("index")) is not int or screens[0]["index"] < 0:
        raise TrialError("Exactly one built-in display must be available.")
    bounds = screens[0].get("bounds_top_left", [])
    if len(bounds) != 4 or not all(isinstance(v, (int, float)) for v in bounds) or min(bounds[2:]) <= 0:
        raise TrialError("Invalid built-in display geometry.")
    return screens[0]


def require_builtin_window(native):
    """Require the largest normal game window to lie entirely on the laptop.

    Args:
        native: Target-process window and screen inventory from the native helper.
    Returns:
        None, raising TrialError for absent, tiny, or misplaced windows.
    Why:
        Framebuffer dimensions alone cannot establish physical display placement.
    """
    x, y, width, height = builtin_display(native)["bounds_top_left"]
    windows = [w["bounds"] for w in native.get("windows", []) if w.get("layer") == 0]
    window = max(windows, key=lambda b: b.get("Width", 0) * b.get("Height", 0), default={})
    wx, wy, ww, wh = (window.get(k, 0) for k in ("X", "Y", "Width", "Height"))
    if (min(ww, wh) < 500 or wx < x - 2 or wy < y - 2
            or wx + ww > x + width + 2 or wy + wh > y + height + 2):
        raise TrialError("Game window is not wholly on the built-in display.")


def stage_start(profile, *, display_index=0):
    """Install independent Spring 1 copies and fixed display preferences while stopped.

    Args:
        profile: Previously backed-up local profile directory.
        display_index: Current native index of the built-in display.
    Returns:
        None. The main save and companion are checked against the preserved source.
    Why:
        Every arm starts with identical save bytes rather than the previous arm's day.
    """
    folder = profile / "Saves" / SLOT
    folder.mkdir(parents=True, exist_ok=True)
    for name in (SLOT, SLOT + "_old", "SaveGameInfo", "SaveGameInfo_old"):
        source, target = START.with_name(name), folder / name
        if source.exists():
            if target.exists() and target.samefile(source):
                raise TrialError("Working slot aliases the preserved save.")
            shutil.copy2(source, target)
        else:
            target.unlink(missing_ok=True)
    if save_fingerprint(folder / SLOT) != save_fingerprint(START):
        raise TrialError("Working save differs from the preserved start.")
    values = {"zoomLevel": "1", "uiScale": "1", "fullscreen": "false",
              "windowedBorderlessFullscreen": "false", "windowMode": "0",
              "preferredResolutionX": "2056", "preferredResolutionY": "1329",
              "displayIndex": str(display_index)}
    for name in ("startup_preferences", "default_options"):
        path = profile / name
        tree = ElementTree.parse(path)
        for element in tree.iter():
            if element.tag in values:
                element.text = values[element.tag]
        tree.write(path, encoding="utf-8", xml_declaration=True)


REVIEWED_MODS = PROJECT / comparison.MODS


class LocalRuntime:
    """Own an isolated mod launch, native foreground checks, and its shutdown."""

    def __init__(self, game_root, profile, output, *, port=10783, mods=REVIEWED_MODS, build=None,
                 audit_seconds=3900):
        """Record the launch inputs without starting anything.

        Args:
            game_root: Folder holding the StardewValley launcher.
            profile: Stardew configuration directory whose files are staged and restored.
            output: Evidence directory for logs and focus records.
            port: StarDojo TCP port.
            mods: Isolated SMAPI mods folder to launch with.
            build: DLL the folder's StardojoMod.dll must match; the reviewed build by default.
            audit_seconds: Whole seconds the foreground audit keeps sampling after launch.
                It must exceed the episode deadline, because check_focus stops the run
                once the audit process has exited. The default covers a one-hour arm.
        Why:
            The observation comparison keeps its reviewed build by default, while a
            no-model check can name a newer build explicitly instead of replacing it.
            The audit lifetime is an input for the same reason: a longer protocol
            names its own value instead of changing the comparison's.
        """
        # focus_audit exits at once on a duration it cannot parse as a positive integer.
        if type(audit_seconds) is not int or audit_seconds <= 0:
            raise ValueError("The audit lifetime must be a positive whole number of seconds.")
        self.audit_seconds = audit_seconds
        self.game_root, self.profile, self.output, self.port = game_root, profile, output, port
        self.mods = mods
        self.build = PROJECT / comparison.BUILD if build is None else build
        self.process = self.audit = None
        self.logs = []
        self.focus_tool = PROJECT / ".venv" / "bin" / "focus_audit"

    def listener(self):
        """Return the local mod listener PID, or None when no process owns the port."""
        result = subprocess.run(["lsof", "-t", f"-iTCP:{self.port}", "-sTCP:LISTEN"],
                                capture_output=True, text=True, timeout=5)
        pids = result.stdout.split()
        if len(pids) > 1:
            raise TrialError("Multiple game listeners found.")
        return int(pids[0]) if pids else None

    def require_stopped(self):
        """Refuse profile mutation if an existing game could still write the save."""
        running = subprocess.run(["pgrep", "-x", "StardewModdingAPI"], capture_output=True, timeout=5)
        if self.listener() is not None or running.returncode == 0:
            raise TrialError("Close the existing Stardew game before preparation.")

    def start(self, mode):
        """Launch a restored arm, activate its window, and load the preserved morning.

        Args:
            mode: Selected observation endpoint.
        Returns:
            PilotClient connected only to the owned process.
        Why:
            A separate launch per arm avoids cached saves and carries no prior memory.
        """
        self.require_stopped()
        self.startup_focus_path = self.output / f"{mode}-startup-focus.jsonl"
        mods = self.mods
        if file_hash(mods / "StardojoMod/StardojoMod.dll") != file_hash(self.build):
            raise TrialError("Isolated mod differs from the expected build.")
        native = self.display_inventory(0)
        write_json(self.output / f"{mode}-display-before.json", native)
        stage_start(self.profile, display_index=builtin_display(native)["index"])
        log_path = self.output / f"{mode}-game.log"
        log = log_path.open("xb")
        self.logs.append(log)
        self.process = subprocess.Popen([str(self.game_root / "StardewValley"), "--use-current-shell", "--",
                                         "--mods-path", str(mods), "--no-routine-screenshots"],
                                        cwd=self.game_root, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            self.pid = self.listener()
            if self.pid is not None:
                if os.getpgid(self.pid) != self.process.pid:
                    raise TrialError("Listener is not part of this launched game.")
                break
            if self.process.poll() is not None:
                raise TrialError("Game exited during launch. Inspect its local log.")
            time.sleep(.25)
        else:
            raise TrialError("Game listener did not become ready.")
        # Listening starts before SMAPI and Game1 are ready to serve commands.
        deadline = time.monotonic() + 60
        while "Type 'help' for help" not in log_path.read_text(errors="replace"):
            if self.process.poll() is not None or time.monotonic() >= deadline:
                raise TrialError("SMAPI startup completion was not confirmed.")
            time.sleep(.25)
        # SMAPI completion can precede the native window becoming visible.
        # Let activation/manual focus settle before requiring an on-screen window.
        self.wait_for_focus()
        native = self.display_inventory(self.pid)
        write_json(self.output / f"{mode}-display-startup.json", native)
        require_builtin_window(native)
        client = pilot.PilotClient(self.port, observation_mode=mode)
        probe = pilot.PilotClient(self.port, observation_mode="radius3" if mode == "legacy" else mode)
        handshake = json.loads(probe.observe())["Observation"]
        if handshake.get("status") not in ("ready", "menu", "transition"):
            raise TrialError("Startup observation handshake was not responsive.")
        write_json(self.output / f"{mode}-startup.json", {"smapi_ready": True, "handshake": handshake})
        client.load_game_record(SLOT)
        subprocess.run([str(self.focus_tool), "--activate", str(self.pid)],
                       capture_output=True, timeout=5)
        deadline = time.monotonic() + 65
        while time.monotonic() < deadline:
            try:
                world = pilot.observe(client)
                if world["time"] == 610 and world["location"] == "FarmHouse" and world["menu"]["type"] == "No Menu":
                    pilot.require_start(world)
                    client.pause_game()
                    self.wait_for_focus()
                    native = self.display_inventory(self.pid)
                    require_builtin_window(native)
                    write_json(self.output / f"{mode}-display-ready.json", native)
                    self.focus_path = self.output / f"{mode}-focus.jsonl"
                    focus_log = self.focus_path.open("xb")
                    self.logs.append(focus_log)
                    self.audit = subprocess.Popen([str(self.focus_tool), str(self.pid), str(self.audit_seconds)], stdout=focus_log)
                    return client
            except (KeyError, json.JSONDecodeError, pilot.ObservationUnavailable):
                pass
            time.sleep(.2)
        raise TrialError("Restored morning did not reach the 6:10 farmhouse opening.")

    def display_inventory(self, pid):
        """Return native screens and target windows for PID, using zero for screens only.

        The helper retains no other-app window metadata. A failed native reading
        raises rather than allowing framebuffer size to stand in for placement.
        """
        result = subprocess.run([str(self.focus_tool), "--display", str(pid)],
                                check=True, capture_output=True, text=True, timeout=5)
        return json.loads(result.stdout)

    def wait_for_focus(self):
        """Recover startup focus with bounded activation and a manual-click checkpoint.

        Returns:
            None after five foreground seconds and a visible window, or raises
            after a 120-second startup allowance. At most three activations occur.
        Why:
            Window creation can undo an early activation. Later attempts require a
            visible game window and are spaced five seconds apart. Once exhausted,
            only a manual click can recover. Measured arms never auto-refocus.
        """
        started = time.monotonic()
        subprocess.run([str(self.focus_tool), "--activate", str(self.pid)],
                       capture_output=True, timeout=5)
        deadline, since = started + 120, None
        attempts, last_activation, previous = 1, time.monotonic(), None
        print("Startup: allowing up to three activations and 120 seconds for focus. "
              "Click the laptop game window if needed, then leave it focused.", flush=True)
        while time.monotonic() < deadline:
            result = subprocess.run([str(self.focus_tool), "--check-startup", str(self.pid)],
                                    capture_output=True, text=True, timeout=5)
            reading = json.loads(result.stdout)
            state = reading.get("focus", "unknown")
            identity = (state, reading.get("foreground_pid"), reading.get("foreground_bundle_id"))
            if identity != previous:
                with self.startup_focus_path.open("a") as stream:
                    print(json.dumps(reading), file=stream)
                previous = identity
            now = time.monotonic()
            if result.returncode == 0 and state == "foreground":
                since = now if since is None else since
            else:
                since = None
            stable = since is not None and now - since >= 5
            retry = since is None and attempts < 3 and now - last_activation >= 5
            if stable or retry:
                native = self.display_inventory(self.pid)
                visible = any(w.get("layer") == 0 and w["bounds"].get("Width", 0) > 100
                              and w["bounds"].get("Height", 0) > 100 for w in native["windows"])
                if visible and time.monotonic() < deadline:
                    if stable:
                        return
                    subprocess.run([str(self.focus_tool), "--activate", str(self.pid)],
                                   capture_output=True, timeout=5)
                    attempts += 1
                    last_activation = time.monotonic()
                    with self.startup_focus_path.open("a") as stream:
                        print(json.dumps({"event": "activation_retry", "attempt": attempts,
                                          "elapsed_seconds": last_activation - started}), file=stream)
                    if attempts == 3:
                        print("Startup: automatic attempts exhausted. Click the laptop game window "
                              "to continue within the remaining startup allowance.", flush=True)
            time.sleep(.25)
        raise TrialError("Startup focus did not stabilize within 120 seconds.")

    def check_focus(self):
        """Reject current or previously audited foreground loss, never auto-refocus mid-arm."""
        result = subprocess.run([str(self.focus_tool), "--check", str(self.pid)],
                                capture_output=True, text=True, timeout=5)
        if result.returncode or json.loads(result.stdout).get("focus") != "foreground":
            raise TrialError("Game is not confirmed foreground.")
        require_builtin_window(self.display_inventory(self.pid))
        if self.audit.poll() is not None:
            raise TrialError("Foreground audit stopped unexpectedly.")
        text = self.focus_path.read_text()
        lines = text.splitlines()
        # A concurrently written final partial line is checked on the next sample.
        for line in lines[:-1] if lines and not text.endswith("\n") else lines:
            if json.loads(line).get("focus") != "foreground":
                raise TrialError("Foreground audit recorded a loss of focus.")

    def stop(self):
        """Stop only owned processes and close logs before restoring any profile bytes."""
        audit_error = None
        if self.audit is not None:
            try:
                self.audit.terminate()
                try:
                    self.audit.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.audit.kill()
                    self.audit.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired) as exc:
                audit_error = exc
            finally:
                self.audit = None
        try:
            if self.process is not None:
                group = self.process.pid
                try:
                    os.killpg(group, signal.SIGTERM)
                    self.process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(group, signal.SIGKILL)
                    self.process.wait(timeout=5)
                except ProcessLookupError:
                    pass
                # The shell may exit before its managed child. No profile restore
                # is allowed until the game writer and listener are both gone.
                for escalation in (False, True):
                    deadline = time.monotonic() + 3
                    stopped = False
                    while True:
                        try:
                            self.require_stopped()
                            stopped = True
                            break
                        except TrialError:
                            if time.monotonic() >= deadline:
                                break
                            time.sleep(.1)
                    if stopped:
                        break
                    if escalation:
                        raise TrialError("Game writer remains after shutdown escalation.")
                    try:
                        os.killpg(group, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                self.process = None
        finally:
            for log in self.logs:
                log.close()
            self.logs = []
        if audit_error is not None:
            raise TrialError("Focus audit shutdown failed after game cleanup.") from audit_error


class TrialGuard:
    """Check elapsed time, foreground status and display before model/actions and after actions."""

    def __init__(self, client, focus, *, seconds=3600, clock=time.monotonic):
        self.client, self.focus, self.seconds, self.clock = client, focus, seconds, clock
        self.started = clock()

    def __call__(self, world, phase):
        """Validate world against a fresh geometry probe at each runner checkpoint.

        Args:
            world: Current model-facing state, never mutated by the guard.
            phase: Runner checkpoint name for diagnostics.
        Returns:
            None, or raises TrialError to stop before further decisions/actions.
        Why:
            Image acquisition can outlive an earlier snapshot. Probe all modes
            again before sending. Legacy's auxiliary fields never reach its memory.
        """
        if self.clock() - self.started >= self.seconds:
            raise TrialError(f"Arm deadline reached at {phase}.")
        self.focus()
        mode = getattr(self.client, "observation_mode", "legacy")
        probe_mode = "radius3" if mode == "legacy" else mode
        checked = pilot.view(json.loads(self.client._post_message(f"observe_v3%{probe_mode}")))
        differences = {k: {"expected": world[k], "observed": checked[k]}
                       for k in ("day", "location", "position", "menu") if checked[k] != world[k]}
        if differences:
            error = TrialError("Decision state and fresh display probe disagree.")
            error.state_mismatch = {"phase": phase, "differences": differences}
            raise error
        if "coverage" in world:
            before, fresh = world["coverage"], checked["coverage"]
            empty_menu = (world["menu"]["type"] != "No Menu"
                          and before.get("status") == fresh.get("status") == "menu"
                          and before.get("tile_bounds") == fresh.get("tile_bounds") == [0, 0, 0, 0]
                          and world["tiles"] == checked["tiles"] == [])
            # Opening a menu can ease the background camera even after movement
            # settled. Only its origin is irrelevant when neither view exposes ground.
            camera_start = 2 if empty_menu else 0
            differences = {f"coverage.{k}": {"expected": before.get(k), "observed": fresh.get(k)}
                           for k in ("map_size", "tile_bounds", *comparison.DISPLAY)
                           if before.get(k) != fresh.get(k)}
            if before["viewport"][camera_start:] != fresh["viewport"][camera_start:]:
                differences["coverage.viewport"] = {"expected": before["viewport"], "observed": fresh["viewport"]}
            if differences:
                error = TrialError(f"Camera or display changed during {phase}.")
                error.state_mismatch = {"phase": phase, "differences": differences}
                raise error
        differences = {f"coverage.{k}": {"expected": v, "observed": checked["coverage"].get(k)}
                       for k, v in comparison.DISPLAY.items() if checked["coverage"].get(k) != v}
        if differences:
            error = TrialError(f"Fixed display drift at {phase}.")
            error.state_mismatch = {"phase": phase, "differences": differences}
            raise error
        self.focus()
        if self.clock() - self.started >= self.seconds:
            raise TrialError(f"Arm deadline reached during {phase} check.")


def prepare_arm(client, guard, directory, guidance, *, call_limit=pilot.CALL_LIMIT, features=FEATURES,
                move_radius=pilot.MOVE_RADIUS, reasoning_summary=None, reasoning_effort="medium",
                input_list=False):
    """Capture an actual paused opening and real map request without model calls.

    Args:
        client: One selected endpoint on the restored save.
        guard: Foreground/display/deadline checks.
        directory: New arm evidence directory.
        guidance: YAML loaded from the reviewed preview, shared by both arms.
        call_limit: Decision cap written into the saved opening request. It must be the
            cap of the episode that will later be compared with this opening.
        features: Memory settings of that episode, so the saved opening request has the
            notebook, wording and tools its first turn will send.
        move_radius: The move limit of that episode, which its instructions state.
        reasoning_summary: The reasoning summary that episode asks the provider for, or None.
        reasoning_effort: The reasoning effort that episode asks for.
        input_list: Whether that episode offers do_in_order, so the saved opening request
            has the tool and the guide its first turn will send.
    Returns:
        The opening request, plus local map-image evidence stored on disk.
    Why:
        Derived offline examples cannot prove the endpoint or image attachment works.
    """
    directory.mkdir()
    with pilot.paused_observation(client, 1, lambda e: None, time.sleep) as world:
        guard(world, "opening")
        pilot.require_start(world)
        if world["time"] != 610 or world["position"] != [9, 9]:
            raise TrialError("Unexpected opening time or position.")
        raw = json.loads(client.observe())
        opening = comparison.request_preview(world, client.observation_mode, guidance, call_limit=call_limit,
                                             features=features, move_radius=move_radius,
                                             reasoning_summary=reasoning_summary,
                                             reasoning_effort=reasoning_effort, input_list=input_list)
        write_json(directory / "opening-raw.json", raw)
        write_json(directory / "opening.request.json", opening)
    client.open_map()
    try:
        with pilot.paused_observation(client, 2, lambda e: None, time.sleep) as menu:
            guard(menu, "map")
            if menu["menu"]["type"] != "Map":
                raise TrialError("Map menu not confirmed.")
            png = client.map_png()
            (directory / "map.png").write_bytes(png)
            inputs = json.loads(opening["input"])
            inputs.update(turn=2, world=menu)
            inputs.pop("local_guidance", None)
            pilot.apply_guidance(inputs, guidance)
            # This is a capture probe, not an episode: retain opening memory and label
            # the absent scripted action history in the preflight manifest.
            request = action_payload(inputs, instructions=opening["instructions"], tools=opening["tools"],
                                     map_png=png, reasoning_effort="medium", max_output_tokens=OUTPUT_LIMIT)
            request["service_tier"] = "default"
            write_json(directory / "map.request.json", request)
    finally:
        client.exit_menu()
    current, _ = pilot.settle_camera(client, pilot.settle(client))
    guard(current, "map_closed")
    # This fixed fixture checks the real v3 dispatch/readiness path without model
    # decisions. Its actions are not retained as the paid episode's opening memory.
    for number, (action, args) in enumerate((("move", {"dx": -1, "dy": 0}),
                                            ("interact", {"direction": "down"})), 1):
        guard(current, "before_scripted_action")
        after, details = pilot.dispatch(client, action, args, current, time.sleep)
        guard(after, "after_scripted_action")
        effects = pilot.changes(current, after)
        if action == "move" and (after["location"] != "FarmHouse" or after["position"] != [8, 9]):
            raise TrialError("Scripted preflight move did not reach its adjacent tile.")
        if action == "interact":
            effects = pilot.describe_target(effects, current, after, args["direction"])
            if after["menu"]["type"] != "No Menu" or effects["target"]["facts"] is None:
                raise TrialError("Empty-floor interaction did not match the preflight fixture.")
        write_json(directory / f"action-{number}.json", {"action": action, "args": args,
                   "state": after, "effects": effects, **details})
        current = after
    return opening


def run_session(output, runtime, *, reviewed_preview=None, paid=False, key=None,
                reviewed_protocol=None, reviewed_preflight=None, approve_next_arm=None):
    """Run all restored arms with one ledger, or perform no-spend endpoint preflight.

    Args:
        output: New evidence directory, never reused for restarts.
        runtime: Owned local game/profile lifecycle with foreground checks.
        reviewed_preview: Offline preview binding the exact frozen YAML and protocol.
        paid: Explicit opt-in, false during preparation. No CLI exposes this flag.
        key: Provider credential supplied only after separate paid-run approval.
        reviewed_protocol: Exact reviewed settings required for paid execution.
        reviewed_preflight: Successful no-spend directory whose opening requests were reviewed.
        approve_next_arm: Paid operator callback receiving completed mode and ledger.
            Must return True after the user's analytics review to start the next arm.
    Returns:
        Session results. Any interruption stops the sequence and preserves evidence.
    Why:
        A single process shares the budget and prevents silently restarting failed arms.
    """
    settings = comparison.protocol()
    if paid and (not key or reviewed_protocol != settings or reviewed_preflight is None):
        raise TrialError("Paid execution requires credentials and the exact reviewed protocol.")
    if paid and not settings["paid_execution_enabled"]:
        raise TrialError("Paid execution remains on hold in this protocol.")
    if paid and approve_next_arm is None:
        raise TrialError("Paid execution requires an operator checkpoint between arms.")
    if reviewed_preview is None:
        raise TrialError("Preflight requires a reviewed offline preview.")
    guidance = comparison.reviewed_guidance(reviewed_preview, settings)
    if (file_hash(runtime.build) != settings["mod_dll_sha256"]
            or file_hash(runtime.mods / "StardojoMod/StardojoMod.dll") != settings["mod_dll_sha256"]):
        raise TrialError("Runtime DLL differs from the reviewed preview.")
    if paid:
        result = json.loads((reviewed_preflight / "result.json").read_text())
        restored = json.loads((reviewed_preflight / "restoration.json").read_text())["original_files_match"]
        if (result.get("paid") is not False or result.get("all_arms_passed") is not True
                or set(restored) != set(PROFILE_FILES) or not all(v is True for v in restored.values())
                or json.loads((reviewed_preflight / "protocol.json").read_text()) != settings):
            raise TrialError("Preflight did not pass with the reviewed code/settings.")
    runtime.require_stopped()
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(reviewed_preview / "stardew_valley.yaml", output / "stardew_valley.yaml")
    write_json(output / "protocol.json", settings)
    write_json(output / "measurement-definitions.json", DEFINITIONS)
    budget = ComparisonBudget(limit_usd=settings["total_budget_usd"],
                              calls_per_arm=settings["calls_per_arm"], seconds_per_arm=settings["seconds_per_arm"])
    openings, results = {}, {}
    session_ok = False
    interruption = None
    try:
        with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
            try:
                for mode in settings["order"]:
                    if (comparison.protocol() != settings
                            or file_hash(runtime.build) != settings["mod_dll_sha256"]
                            or file_hash(runtime.mods / "StardojoMod/StardojoMod.dll") != settings["mod_dll_sha256"]):
                        raise TrialError("Reviewed inputs changed before arm launch.")
                    client = runtime.start(mode)
                    guard = TrialGuard(client, runtime.check_focus, seconds=settings["seconds_per_arm"])
                    if not paid:
                        openings[mode] = prepare_arm(client, guard, output / mode, guidance)
                        if set(openings) == set(settings["order"]):
                            comparison.check_requests(openings, guidance=guidance, modes=settings["order"])
                        results[mode] = {"status": "preflight_passed", "paid_calls": 0}
                    else:
                        budget.begin_arm(mode)
                        trace = output / f"{mode}.jsonl"
                        reference = json.loads((reviewed_preflight / mode / "opening.request.json").read_text())
                        def verify_opening(inputs):
                            """Compare the first real request to preflight, ignoring only fresh capture IDs."""
                            actual = {**action_payload(inputs, instructions=pilot.episode_instructions(FEATURES, mode, guidance),
                                tools=pilot.model_tools(FEATURES), reasoning_effort="medium", max_output_tokens=OUTPUT_LIMIT),
                                "service_tier": "default"}
                            pair = []
                            for body in (actual, reference):
                                state = json.loads(body["input"])
                                state["world"].get("coverage", {}).pop("capture_id", None)
                                pair.append({**body, "input": state})
                            write_json(output / f"{mode}-opening.request.json", actual)
                            if pair[0] != pair[1]:
                                raise TrialError("Actual opening differs from the reviewed preflight.")
                        outcome = pilot.trace_episode(client, key, trace, features=FEATURES,
                            horizon=settings["model_visible_horizon"], spend_limit=settings["calls_per_arm"], reasoning_effort="medium",
                            max_output_tokens=OUTPUT_LIMIT, budget=budget, check_state=guard, check_opening=verify_opening,
                            guidance=guidance, metadata={"arm": mode, "protocol": settings})
                        results[mode] = {"status": outcome}
                        write_json(output / f"{mode}-metrics.json", measure(json.loads(s) for s in trace.read_text().splitlines()))
                        if outcome not in ("completed", "budget_exhausted"):
                            raise TrialError(f"{mode} interrupted. No further arm will start.")
                    runtime.stop()
                    if paid and mode != settings["order"][-1]:
                        write_json(output / "checkpoint.json", {"completed_arm": mode,
                                   "status": "awaiting_user_analytics_review", "budget": budget.snapshot()})
                        if approve_next_arm(mode, budget.snapshot()) is not True:
                            raise TrialError("Next arm was not authorized at the analytics checkpoint.")
            finally:
                runtime.stop()
        session_ok = True
    except BaseException as exc:
        interruption = {"type": type(exc).__name__}
        if isinstance(exc, TrialError):
            interruption["message"] = str(exc)
        raise
    finally:
        write_json(output / "result.json", {"paid": paid, "results": results, "budget": budget.snapshot(),
                   "interruption": interruption,
                   "all_arms_passed": session_ok and set(results) == set(settings["order"]) and all(r["status"] in
                        ("completed", "budget_exhausted", "preflight_passed") for r in results.values()),
                   "map_preview_limit": "Actual map PNG and state, with opening memory retained. Not an actual model decision history."})
    return results


def main(argv=None):
    """Expose no-spend macOS preflight only. Paid orchestration has no CLI command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--reviewed-preview", type=Path, required=True,
                        help="reviewed offline preview directory with frozen YAML and protocol")
    parser.add_argument("--game-root", type=Path, default=Path.home() / "Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        parser.error("This native lifecycle currently supports macOS only.")
    runtime = LocalRuntime(args.game_root, Path.home() / ".config/StardewValley", args.output.resolve())
    print(json.dumps(run_session(args.output.resolve(), runtime,
                                 reviewed_preview=args.reviewed_preview.resolve()), indent=2))


if __name__ == "__main__":
    main()
