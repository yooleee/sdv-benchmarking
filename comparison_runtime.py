"""Local macOS lifecycle and no-spend preflight for the three observation modes.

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

from baseline import PROJECT, action_payload
from comparison_budget import ComparisonBudget, MODES, OUTPUT_LIMIT
from comparison_metrics import DEFINITIONS, measure
import observation_comparison as comparison
from parsnip import TrialError
import pilot
from prompt_comparison import SLOT, START, file_hash, save_fingerprint, write_json
from reasoning_replay import FEATURES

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


def stage_start(profile):
    """Install independent Spring 1 copies and fixed display preferences while stopped.

    Args:
        profile: Previously backed-up local profile directory.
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
              "preferredResolutionX": "2056", "preferredResolutionY": "1329"}
    for name in ("startup_preferences", "default_options"):
        path = profile / name
        tree = ElementTree.parse(path)
        for element in tree.iter():
            if element.tag in values:
                element.text = values[element.tag]
        tree.write(path, encoding="utf-8", xml_declaration=True)


REVIEWED_MODS = PROJECT / "runs/20261117-viewport-validation/mods"


class LocalRuntime:
    """Own an isolated mod launch, native foreground checks, and its shutdown."""

    def __init__(self, game_root, profile, output, *, port=10783, mods=REVIEWED_MODS, build=None):
        """Record the launch inputs without starting anything.

        Args:
            game_root: Folder holding the StardewValley launcher.
            profile: Stardew configuration directory whose files are staged and restored.
            output: Evidence directory for logs and focus records.
            port: StarDojo TCP port.
            mods: Isolated SMAPI mods folder to launch with.
            build: DLL the folder's StardojoMod.dll must match; the reviewed build by default.
        Why:
            The observation comparison keeps its reviewed build by default, while a
            no-model check can name a newer build explicitly instead of replacing it.
        """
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
        stage_start(self.profile)
        log = (self.output / f"{mode}-game.log").open("xb")
        self.logs.append(log)
        mods = self.mods
        if file_hash(mods / "StardojoMod/StardojoMod.dll") != file_hash(self.build):
            raise TrialError("Isolated mod differs from the expected build.")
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
        subprocess.run([str(self.focus_tool), "--activate", str(self.pid)], check=True,
                       capture_output=True, timeout=5)
        self.focus_path = self.output / f"{mode}-focus.jsonl"
        focus_log = self.focus_path.open("xb")
        self.logs.append(focus_log)
        self.audit = subprocess.Popen([str(self.focus_tool), str(self.pid), "3900"], stdout=focus_log)
        client = pilot.PilotClient(self.port, observation_mode=mode)
        client.load_game_record(SLOT)
        deadline = time.monotonic() + 65
        while time.monotonic() < deadline:
            self.check_focus()
            try:
                world = pilot.observe(client)
                if world["time"] == 610 and world["location"] == "FarmHouse" and world["menu"]["type"] == "No Menu":
                    pilot.require_start(world)
                    return client
            except (KeyError, json.JSONDecodeError, pilot.ObservationUnavailable):
                pass
            time.sleep(.2)
        raise TrialError("Restored morning did not reach the 6:10 farmhouse opening.")

    def check_focus(self):
        """Reject current or previously audited foreground loss, never auto-refocus mid-arm."""
        result = subprocess.run([str(self.focus_tool), "--check", str(self.pid)],
                                capture_output=True, text=True, timeout=5)
        if result.returncode or json.loads(result.stdout).get("focus") != "foreground":
            raise TrialError("Game is not confirmed foreground.")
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
        if any(checked[k] != world[k] for k in ("day", "location", "position", "menu")):
            raise TrialError("Decision state and fresh display probe disagree.")
        if "coverage" in world:
            before, fresh = world["coverage"], checked["coverage"]
            empty_menu = (world["menu"]["type"] != "No Menu"
                          and before.get("status") == fresh.get("status") == "menu"
                          and before.get("tile_bounds") == fresh.get("tile_bounds") == [0, 0, 0, 0]
                          and world["tiles"] == checked["tiles"] == [])
            # Opening a menu can ease the background camera even after movement
            # settled. Only its origin is irrelevant when neither view exposes ground.
            camera_start = 2 if empty_menu else 0
            if (before["viewport"][camera_start:] != fresh["viewport"][camera_start:]
                    or any(before.get(k) != fresh.get(k)
                           for k in ("map_size", "tile_bounds", *comparison.DISPLAY))):
                raise TrialError(f"Camera or display changed during {phase}.")
        if any(checked["coverage"].get(k) != v for k, v in comparison.DISPLAY.items()):
            raise TrialError(f"Fixed display drift at {phase}.")
        self.focus()
        if self.clock() - self.started >= self.seconds:
            raise TrialError(f"Arm deadline reached during {phase} check.")


def prepare_arm(client, guard, directory):
    """Capture an actual paused opening and real map request without model calls.

    Args:
        client: One selected endpoint on the restored save.
        guard: Foreground/display/deadline checks.
        directory: New arm evidence directory.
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
        opening = comparison.request_preview(world, client.observation_mode)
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
            # This is a capture probe, not an episode: retain opening memory and label
            # the absent scripted action history in the preflight manifest.
            request = action_payload(inputs, instructions=opening["instructions"], tools=opening["tools"],
                                     map_png=png, reasoning_effort="medium", max_output_tokens=OUTPUT_LIMIT)
            request["service_tier"] = "default"
            write_json(directory / "map.request.json", request)
    finally:
        client.exit_menu()
    guard(pilot.observe_ready(client), "map_closed")
    return opening


def run_session(output, runtime, *, paid=False, key=None, reviewed_protocol=None, reviewed_preflight=None):
    """Run all restored arms with one ledger, or perform no-spend endpoint preflight.

    Args:
        output: New evidence directory, never reused for restarts.
        runtime: Owned local game/profile lifecycle with foreground checks.
        paid: Explicit opt-in, false during preparation. No CLI exposes this flag.
        key: Provider credential supplied only after separate paid-run approval.
        reviewed_protocol: Exact reviewed settings required for paid execution.
        reviewed_preflight: Successful no-spend directory whose opening requests were reviewed.
    Returns:
        Session results. Any interruption stops the sequence and preserves evidence.
    Why:
        A single process shares the budget and prevents silently restarting failed arms.
    """
    settings = comparison.protocol()
    if paid and (not key or reviewed_protocol != settings or reviewed_preflight is None):
        raise TrialError("Paid execution requires credentials and the exact reviewed protocol.")
    if paid:
        result = json.loads((reviewed_preflight / "result.json").read_text())
        restored = json.loads((reviewed_preflight / "restoration.json").read_text())["original_files_match"]
        if (result.get("paid") is not False or result.get("all_arms_passed") is not True
                or set(restored) != set(PROFILE_FILES) or not all(v is True for v in restored.values())
                or json.loads((reviewed_preflight / "protocol.json").read_text()) != settings):
            raise TrialError("Preflight did not pass with the reviewed code/settings.")
    runtime.require_stopped()
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "protocol.json", settings)
    write_json(output / "measurement-definitions.json", DEFINITIONS)
    budget = ComparisonBudget()
    openings, results = {}, {}
    session_ok = False
    try:
        with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
            try:
                for mode in settings["order"]:
                    client = runtime.start(mode)
                    guard = TrialGuard(client, runtime.check_focus)
                    if not paid:
                        openings[mode] = prepare_arm(client, guard, output / mode)
                        if len(openings) == 3:
                            comparison.check_requests(openings)
                        results[mode] = {"status": "preflight_passed", "paid_calls": 0}
                    else:
                        budget.begin_arm(mode)
                        trace = output / f"{mode}.jsonl"
                        reference = json.loads((reviewed_preflight / mode / "opening.request.json").read_text())
                        def verify_opening(inputs):
                            """Compare the first real request to preflight, ignoring only fresh capture IDs."""
                            actual = {**action_payload(inputs, instructions=pilot.episode_instructions(FEATURES, mode),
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
                            horizon=pilot.CALL_LIMIT, spend_limit=300, reasoning_effort="medium",
                            max_output_tokens=OUTPUT_LIMIT, budget=budget, check_state=guard, check_opening=verify_opening,
                            metadata={"arm": mode, "protocol": settings})
                        results[mode] = {"status": outcome}
                        write_json(output / f"{mode}-metrics.json", measure(json.loads(s) for s in trace.read_text().splitlines()))
                        if outcome not in ("completed", "budget_exhausted"):
                            raise TrialError(f"{mode} interrupted. No further arm will start.")
                    runtime.stop()
            finally:
                runtime.stop()
        session_ok = True
    finally:
        write_json(output / "result.json", {"paid": paid, "results": results, "budget": budget.snapshot(),
                   "all_arms_passed": session_ok and len(results) == 3 and all(r["status"] in
                        ("completed", "budget_exhausted", "preflight_passed") for r in results.values()),
                   "map_preview_limit": "Actual map PNG and state, with opening memory retained. Not an actual model decision history."})
    return results


def main(argv=None):
    """Expose no-spend macOS preflight only. Paid orchestration has no CLI command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--game-root", type=Path, default=Path.home() / "Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        parser.error("This native lifecycle currently supports macOS only.")
    runtime = LocalRuntime(args.game_root, Path.home() / ".config/StardewValley", args.output.resolve())
    print(json.dumps(run_session(args.output.resolve(), runtime), indent=2))


if __name__ == "__main__":
    main()
