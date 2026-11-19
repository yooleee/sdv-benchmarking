"""Preview and run the three-day YAML/current guidance pair, one medium-effort leg at a time.

Preview uses recorded observations only. For each live leg, restore the preserved
Spring 1 files into the game's save slot and start SMAPI at the title screen.
The runner checks that copy before loading it. Ctrl-C interrupts an episode.
"""

import argparse
from collections import deque
from dataclasses import asdict
from difflib import unified_diff
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

import pilot
from baseline import DEFAULT_ENV, MODEL, PROJECT, action_payload, read_key
from exploration_map import ExplorationMap
from navigation_score import capture_snapshot
from parsnip import TrialError
from reasoning_replay import FEATURES, TOKEN_CAP, digest, load_morning, save_identity
from stardew_guidance import CONFIG, StardewGuidance

PAIR = PROJECT / "runs" / "20261114-one-day-retry" / "pair"
SLOT = "Run2_454153681"
START = PAIR / "starting-save" / SLOT / SLOT
SOURCES = ("prompt_comparison.py", "stardew_guidance.py", "pilot.py", "reasoning_replay.py",
           "baseline.py", "overnight.py", "parsnip.py", "navigation_score.py", "exploration_map.py",
           "memory_features.py", "tile_findings.py", "provider_connection.py", "pooled_provider.py", "tls_ack.py", "tcp_ack.c", "StarDojo/env/actions.py")
# Capture the current arm before introducing the opt-in path. This pair tests a specific control.
# Updated 2026-11-18 when the exploration grid legend gained "w": "water". The November 17
# pair and November 18 Legacy arm ran with the previous control, 6bb98b2d…5103, which
# their run folders preserve. Reproducing them exactly needs a commit before this change.
# Updated again the same day (2bd037d4… before) when HISTORY_GUIDE began explaining the
# shared action feedback fields target, no_observed_change and action_result.
CONTROL_SHA256 = "184b67c6c45039b65686c1f1a354553fb3f1e4ded0192a12f2a7050f3aa850cb"
# Each arm stops after this many decisions, matching the length of the November 17 runs.
# The model still sees the full CALL_LIMIT horizon, as it did then.
DECISIONS_PER_ARM = 850


def file_hash(path):
    """Hash file bytes so both processes can verify the same experiment inputs."""
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    """Persist one readable evidence artifact, refusing to overwrite a previous result."""
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_fingerprint(path):
    """Identify a main save by its contents and include its companion in the comparison."""
    return {**save_identity(path), "info_sha256": file_hash(path.with_name("SaveGameInfo"))}


def working_save():
    """Locate the slot that StarDojo loads by name in the local standard game profile.

    StarDojo uses the Windows roaming profile or the macOS/Linux .config directory.
    Looking the slot up here prevents a separately supplied copy from passing preflight.
    """
    if sys.platform == "win32":
        profile = Path(os.environ["APPDATA"])
    else:
        profile = Path.home() / ".config"
    return profile / "StardewValley" / "Saves" / SLOT / SLOT


def protocol():
    """Return the fixed inputs that must still match the reviewed preview at launch."""
    return {"order": ["yaml", "current"], "model": MODEL, "reasoning": "medium",
            "max_output_tokens": TOKEN_CAP, "horizon": pilot.CALL_LIMIT, "decisions_per_arm": DECISIONS_PER_ARM,
            "memory": asdict(FEATURES), "pyyaml": version("PyYAML"),
            "save": save_fingerprint(START), "config_sha256": file_hash(CONFIG),
            "source_sha256": {name: file_hash(PROJECT / name) for name in SOURCES}}


def payload(inputs, guidance):
    """Build the real text-only provider body for an already prepared opening or preview."""
    return action_payload(inputs, instructions=pilot.free_play_instructions(FEATURES, guidance),
                          tools=pilot.model_tools(FEATURES), reasoning_effort="medium",
                          max_output_tokens=TOKEN_CAP)


def shared_request(body):
    """Return the wire request with exactly the two allowed guidance differences removed."""
    inputs = json.loads(body["input"])
    inputs.pop("local_guidance", None)
    return {**body, "input": inputs, "instructions": None}


def preview(output):
    """Write exact paired requests and a readable guidance diff for archived scenes.

    Historical worlds and notebook contents are reused in both arms. The turn-120
    fixture includes the earlier replay's measured passability overlay.
    """
    settings = protocol()
    guidance = StardewGuidance.load()
    current = pilot.free_play_instructions(FEATURES)
    if sha256(current.encode()).hexdigest() != CONTROL_SHA256:
        raise TrialError("Current instructions differ from the pre-integration control.")
    scenes = {}
    sources = {}
    def collect(arm, selected):
        """Select recorded decision inputs by turn, retaining their trace locations."""
        path = PAIR / f"{arm}.jsonl"
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                e = json.loads(line)
                if e["event"] == "request" and e["turn"] in selected:
                    name = selected[e["turn"]]
                    scenes[name] = e["input"]
                    sources[name] = f"{path.relative_to(PROJECT)}, request {e['turn']}"
                    if e["turn"] == max(selected):
                        break
    collect("medium", {1: "farmhouse", 24: "chest", 33: "dry-crop", 68: "watered-crops"})
    collect("low", {106: "mail-dialogue"})
    # Rebuild opening memory from the verified local view. Every original tile
    # must still match when collision measurements are removed.
    movement = PROJECT / "runs" / "20261114-local-passability" / "verified.jsonl"
    with movement.open(encoding="utf-8") as stream:
        local = json.loads(next(stream))
    opening = scenes["farmhouse"]
    world = opening["world"]
    original_tiles = [{k: v for k, v in tile.items() if k != "static_passable"} for tile in local["tiles"]]
    if (original_tiles != world["tiles"] or any(local[k] != world[k] for k in ("menu", "position", "location"))):
        raise TrialError("Measured farmhouse view differs from the archived opening.")
    world["tiles"] = local["tiles"]
    grid = ExplorationMap()
    for turn in (0, 1):
        grid.observe(world, turn)
    opening["notebook"]["exploration_grid"] = grid.grid(world["location"])
    sources["farmhouse"] += f" with local collision from {movement.relative_to(PROJECT)}, line 1"
    bed = PROJECT / "runs" / "20261114-bed-turn120-preview" / "passability.json"
    scenes["bed"] = json.loads(read_json(bed)["input"])
    sources["bed"] = str(bed.relative_to(PROJECT))
    expected = {"farmhouse": ["bed"], "bed": ["bed"], "mail-dialogue": ["dialogue_message"],
                "dry-crop": ["farmhouse_door", "dry_crop"], "watered-crops": ["watered_crop"], "chest": ["chest"]}
    if scenes.keys() != expected.keys():
        raise TrialError("Missing archived preview scene.")
    requests = {}
    diff = list(unified_diff(current.splitlines(), pilot.free_play_instructions(FEATURES, guidance).splitlines(),
                             fromfile="current instructions", tofile="yaml instructions", lineterm="", n=0))
    matches = {}
    for name, original in scenes.items():
        # The free-play horizon is shared. Historical requests may have used a separate spending cap.
        inputs = {**original, "call_limit": pilot.CALL_LIMIT}
        treatment = inputs.copy()
        matches[name] = pilot.apply_guidance(treatment, guidance)
        both = {"current": payload(inputs, None), "yaml": payload(treatment, guidance)}
        if matches[name] != expected[name] or shared_request(both["current"]) != shared_request(both["yaml"]):
            raise TrialError(f"Unexpected guidance or unrelated request difference in {name}: {matches[name]}")
        requests[name] = both
        diff.extend(["", f"{name} ({sources[name]})", *["+ " + t for t in treatment.get("local_guidance", [])]])
    output.mkdir(parents=True, exist_ok=False)
    (output / "stardew_valley.yaml").write_bytes(CONFIG.read_bytes())
    write_json(output / "requests.json", requests)
    (output / "guidance.diff").write_text("\n".join(diff) + "\n", encoding="utf-8")
    write_json(output / "preview.json", {"protocol": settings, "scenes": sources, "matched": matches,
                                        "control_instructions_sha256": CONTROL_SHA256})
    return matches


def live_leg(arm, output, mod_dir, port, key):
    """Play one leg from a verified working copy and retain its opening before inference.

    The second leg requires a completed or cap-limited first trace. Save, runtime
    sources, mod, first request and collision geometry must match across legs.
    """
    settings = protocol()
    if settings != read_json(output / "preview.json")["protocol"]:
        raise TrialError("Experiment inputs have changed since preview.")
    frozen = output / "stardew_valley.yaml"
    if file_hash(frozen) != settings["config_sha256"]:
        raise TrialError("Archived config differs from preview.")
    live_save = working_save()
    if any(live_save.with_name(n).samefile(START.with_name(n)) for n in (SLOT, "SaveGameInfo")):
        raise TrialError("The game slot points to the preserved archive. Restore independent copies.")
    if save_fingerprint(live_save) != settings["save"]:
        raise TrialError("Restore both original Spring 1 save files before running this leg.")
    trace = output / f"{arm}.jsonl"
    opening_path = output / f"{arm}-opening.json"
    geometry = output / f"{arm}-geometry.json"
    if any(p.exists() for p in (trace, opening_path, geometry)):
        raise TrialError(f"{arm} leg already has artifacts.")
    mod = read_json(mod_dir / "manifest.json")
    runtime = {"port": port, "mod_dll_sha256": file_hash(mod_dir / mod["EntryDll"])}
    reference = None
    if arm == "current":
        with (output / "yaml.jsonl").open(encoding="utf-8") as stream:
            last = json.loads(deque(stream, maxlen=1).pop())
        if last.get("event") != "end" or last.get("outcome") not in ("completed", "budget_exhausted"):
            raise TrialError("The YAML leg has no completed or cap-limited outcome.")
        reference = read_json(output / "yaml-opening.json")
        if runtime != reference["runtime"]:
            raise TrialError("Mod or game port differs from the YAML leg.")
    guidance = StardewGuidance.load(frozen) if arm == "yaml" else None
    client = pilot.PilotClient(port)
    load_morning(client, SLOT)
    snap = capture_snapshot(client, geometry)
    if str(snap["save"]) != settings["save"]["save_id"] or snap["day"] != 1:
        raise TrialError("Game loaded an unexpected save or day.")

    def verify(inputs):
        """Check the actual paused request before a provider POST can occur."""
        world = inputs["world"]
        if (world["time"] != 610 or world["position"] != [9, 9]
                or not any(isinstance(t.get("static_passable"), bool) for t in world["tiles"])):
            raise TrialError("Expected the 6:10 farmhouse opening at [9,9] with measured passability.")
        opening = {"shared_request_sha256": digest(shared_request(payload(inputs, guidance))),
                   "geometry_sha256": digest(snap["maps"]), "runtime": runtime}
        write_json(opening_path, opening)
        if reference is not None and opening != reference:
            raise TrialError("Opening observation, settings, or geometry differs from the YAML leg.")

    outcome = pilot.trace_episode(client, key, trace, features=FEATURES, horizon=settings["horizon"],
                                  spend_limit=settings["decisions_per_arm"], check_opening=verify,
                                  guidance=guidance, reasoning_effort="medium",
                                  max_output_tokens=TOKEN_CAP, metadata={"arm": arm, "protocol": settings})
    if outcome == "interrupted":
        raise TrialError(f"{arm} leg interrupted. Inspect {trace}.")
    client.exit_to_title()
    return outcome


def main(argv=None):
    """Preview without credentials, or explicitly run one leg against a restored game save."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    offline = commands.add_parser("preview", help="write paired model inputs without contacting either service")
    offline.add_argument("output", type=Path, help="new comparison directory")
    live = commands.add_parser("run", help="execute one reviewed leg from the title screen")
    live.add_argument("output", type=Path, help="the reviewed comparison directory")
    live.add_argument("arm", choices=("yaml", "current"))
    live.add_argument("--mod-dir", required=True, type=Path, help="installed StarDojo mod folder")
    live.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    live.add_argument("--port", type=int, default=10783)
    args = parser.parse_args(argv)
    if args.command == "preview":
        print(json.dumps(preview(args.output), indent=2))
    else:
        live_leg(args.arm, args.output, args.mod_dir, args.port, read_key(args.env_file))


if __name__ == "__main__":
    try:
        main()
    except (TrialError, OSError, ValueError) as exc:
        sys.exit(str(exc))
