"""Build offline request previews for legacy, radius3, and viewport free play.

This CLI has no live-run command and never reads credentials or contacts the game.
Archived Spring 3 captures illustrate formats. They do not verify a future Spring 1
opening. Derived radius/legacy examples reuse only terrain present in each capture.
"""

import argparse
import base64
from copy import deepcopy
from dataclasses import asdict
from difflib import unified_diff
import json
from pathlib import Path
import random

import pilot
from baseline import MODEL, PROJECT, action_payload
from comparison_budget import CONTEXT_LIMIT, MODES, OUTPUT_LIMIT, RATES, ComparisonBudget
from exploration_map import ExplorationMap
from parsnip import TrialError
from prompt_comparison import START, file_hash, save_fingerprint, write_json
from reasoning_replay import FEATURES
from viewport_check import validate_bundle

DISPLAY = {"zoom": 1.0, "ui_scale": 1.0, "framebuffer_size": [2056, 1329]}
SEED = 20261117
SCENES = {
    "farmhouse": "runs/20261117-fixed-display/farmhouse/capture.json",
    "farm": "runs/20261117-fixed-display/native-comparison/capture.json",
    "town": "runs/20261117-fixed-display/town-settled/capture.json",
    "beach-boundary": "runs/20261117-camera-settling/after-beach-crossing/capture.json",
}
BUILD = "runs/20261117-viewport-validation/builds/final.dll"
SOURCES = ("observation_comparison.py", "comparison_budget.py", "pilot.py", "baseline.py",
           "pooled_provider.py", "exploration_map.py", "memory_features.py", "tile_findings.py",
           "parsnip.py", "overnight.py", "reasoning_replay.py", "prompt_comparison.py",
           "viewport_check.py", "patches/stardojo-observations.patch", "comparison_runtime.py",
           "comparison_metrics.py", "focus_audit.swift")


def protocol():
    """Return the proposed trial settings and fingerprints for offline review.

    Returns:
        JSON-safe settings, including the still-disabled paid-run state.
    Why:
        Fingerprints make later drift visible without claiming a reproducible build.
    """
    order = list(MODES)
    random.Random(SEED).shuffle(order)
    return {"stage": "offline_preview_only", "paid_execution_enabled": False,
            "model": MODEL, "reasoning": "medium", "max_output_tokens": OUTPUT_LIMIT,
            "order_seed": SEED, "order": order, "calls_per_arm": 300, "total_calls": 900,
            "seconds_per_arm": 3600, "total_budget_usd": "5", "model_visible_horizon": pilot.CALL_LIMIT,
            "memory": asdict(FEATURES), "display": DISPLAY, "guidance": "current_non_yaml",
            "pricing": {"checked_date": "2026-11-17", "usd_per_million": RATES,
                        "context_limit": CONTEXT_LIMIT,
                        "source": "https://developers.openai.com/api/docs/models/gpt-6-luna",
                        "cache_source": "https://developers.openai.com/api/docs/guides/prompt-caching",
                        "scope": "Standard global API, excluding taxes or regional premiums"},
            "save": save_fingerprint(START), "mod_dll_sha256": file_hash(PROJECT / BUILD),
            "source_sha256": {name: file_hash(PROJECT / name) for name in SOURCES},
            "live_checks_pending": ["restored Spring 1 save and fresh opening in each mode",
                                    "foreground, fixed display and elapsed-time stop in live runner",
                                    "one shared budget ledger across all three arms",
                                    "save and settings restoration after runs"]}


def scene_worlds(raw, *, menu=False):
    """Project all three formats from one sufficiently broad archived viewport.

    Args:
        raw: A complete raw version-three viewport observation at the fixed display.
        menu: Construct an explicitly synthetic Map-menu example from this scene.
    Returns:
        A mode-to-world mapping, with independent objects and no invented terrain.
    Why:
        Using one source state avoids mistaking differences in scene or inventory
        for differences in coverage. Missing local terrain must fail, not be filled.
    """
    original = pilot.view(raw)
    c = original.get("coverage", {})
    if c.get("mode") != "viewport" or c.get("status") != "ready":
        raise TrialError("Preview source must be a ready viewport capture.")
    if any(c.get(key) != value for key, value in DISPLAY.items()):
        raise TrialError("Preview source differs from the fixed display settings.")
    x, y = original["position"]
    width, height = c["map_size"]
    radius = [max(0, x - 3), max(0, y - 3), min(width, x + 4), min(height, y + 4)]
    available = {tuple(t["position"]) for t in raw["SurroundingsData"]}
    required = {(i, j) for i in range(radius[0], radius[2]) for j in range(radius[1], radius[3])}
    if not required <= available:
        raise TrialError("Archived viewport does not contain the complete radius-three control.")
    worlds = {}
    for mode in MODES:
        source = deepcopy(raw)
        if menu:
            source["CurrentMenuData"] = {"type": "Map"}
        if mode == "legacy":
            source.pop("Observation")
            # GetSurroundings uses x-major order in the actual legacy endpoint.
            source["SurroundingsData"] = sorted(
                (t for t in source["SurroundingsData"] if tuple(t["position"]) in required),
                key=lambda t: tuple(t["position"]))
        else:
            coverage = source["Observation"]
            coverage.update(mode=mode, capture_id=f"offline-derived-{mode}-{c['capture_id']}",
                            capture_phase="update", status="menu" if menu else "ready")
            if menu:
                coverage["tile_bounds"] = [0, 0, 0, 0]
            elif mode == "radius3":
                coverage["tile_bounds"] = radius
        worlds[mode] = pilot.view(source)
    return worlds


def request_preview(world, mode):
    """Build an unsent API payload with fresh, coverage-specific episode memory.

    Args:
        world: Projected scene for the selected mode.
        mode: Observation mode controlling the shared runtime prompt builder.
    Returns:
        The actual text-only Responses request shape. No preview labels enter it.
    Why:
        A viewport grid must not leak into radius3 or legacy memory. Each example
        therefore starts an independent illustrative episode, not a shared history.
    """
    grid = ExplorationMap()
    for turn in (0, 1):
        grid.observe(world, turn)
    memory = {**pilot.empty_notebook(), "recent_actions": [],
              "exploration_grid": grid.grid(world["location"])}
    inputs = {"turn": 1, "call_limit": pilot.CALL_LIMIT, "world": deepcopy(world), "notebook": memory}
    return {**action_payload(inputs, instructions=pilot.episode_instructions(FEATURES, mode),
                            tools=pilot.model_tools(FEATURES), reasoning_effort="medium",
                            max_output_tokens=OUTPUT_LIMIT), "service_tier": "default"}


def check_requests(requests):
    """Reject differences outside the allowed coverage, grid, and instruction fields.

    Args:
        requests: One request per mode for the same underlying scene.
    Returns:
        None. Mismatched controls raise TrialError before artifact publication.
    Why:
        Previewing three plausible payloads alone would not establish comparability.
    """
    if set(requests) != set(MODES):
        raise TrialError("Preview needs all three modes.")
    normalized = []
    for mode, request in requests.items():
        body = deepcopy(request)
        if body.pop("instructions") != pilot.episode_instructions(FEATURES, mode):
            raise TrialError("Unexpected instruction treatment.")
        inputs = json.loads(body["input"])
        world = inputs["world"]
        coverage = world.pop("coverage", None)
        if (mode == "legacy" and coverage is not None) or (mode != "legacy" and (
                coverage is None or coverage.get("mode") != mode)):
            raise TrialError("Request mode and coverage disagree.")
        world.pop("tiles")
        inputs["notebook"].pop("exploration_grid")
        body["input"] = inputs
        normalized.append(body)
    if any(body != normalized[0] for body in normalized[1:]):
        raise TrialError("Unrelated differences between observation requests.")


def preview(output):
    """Write reviewable scene requests and source hashes without service access.

    Args:
        output: New artifact directory, refused if already present.
    Returns:
        Manifest with controls, provenance, limitations, and per-request byte counts.
    Why:
        Derived examples must remain distinguishable from verified live openings.
    """
    settings = protocol()
    scenes, origins = {}, {}
    for name, relative in SCENES.items():
        path = PROJECT / relative
        bundle = json.loads(path.read_text(encoding="utf-8"))
        bundle["image"]["png"] = base64.b64encode(path.with_name("frame.png").read_bytes()).decode("ascii")
        validate_bundle(bundle)
        scenes[name] = scene_worlds(bundle["observation"])
        origins[name] = {"source": relative, "sha256": file_hash(path), "kind": "derived_from_capture"}
        if name == "farm":
            scenes["synthetic-map-menu"] = scene_worlds(bundle["observation"], menu=True)
            origins["synthetic-map-menu"] = {**origins[name], "kind": "synthetic_menu_on_archived_state"}
    requests = {name: {mode: request_preview(world, mode) for mode, world in worlds.items()}
                for name, worlds in scenes.items()}
    for example in requests.values():
        check_requests(example)
    budget = ComparisonBudget()
    budget.begin_arm(settings["order"][0])
    budget.reserve(next(iter(requests.values()))[settings["order"][0]])
    manifest = {"protocol": settings, "scenes": origins, "requests": {},
                "reservation_example": budget.snapshot(),
                "limitations": [
                    "Scenes are archived Spring 3 states, not the proposed Spring 1 opening.",
                    "Radius3 and legacy are derived projections, not independent endpoint captures.",
                    "Legacy previews reuse captured exits. A v3 capture may have omitted other legacy exits.",
                    "Each example has fresh memory. Later memory growth and model behavior are unmeasured.",
                    "Map-menu state is synthetic and text-only. Live open_map also attaches its PNG.",
                    "Request byte counts are exact. Token counts and paid-run costs remain unmeasured.",
                    "The budget reserves the full model context, including images, at the highest cache-write rate.",
                    "Time limits are checked before requests. An in-flight operation may finish after the deadline.",
                    "No paid runner or automatic restart is exposed by this CLI."]}
    output.mkdir(parents=True, exist_ok=False)
    for name, arms in requests.items():
        directory = output / name
        directory.mkdir()
        manifest["requests"][name] = {}
        for mode, body in arms.items():
            path = directory / f"{mode}.request.json"
            write_json(path, body)
            world = json.loads(body["input"])["world"]
            map_width, map_height = scenes[name]["viewport"]["coverage"]["map_size"]
            manifest["requests"][name][mode] = {
                "file": str(path.relative_to(output)), "sha256": file_hash(path),
                "request_utf8_bytes": len(json.dumps(body).encode("utf-8")),
                "listed_tiles": len(world["tiles"]),
                "ground_tiles": sum(0 <= t["position"][0] < map_width and 0 <= t["position"][1] < map_height
                                    for t in world["tiles"]),
                "boundary_entrances": sum(t.get("visibility_basis") == "boundary_entrance" for t in world["tiles"])}
        for left, right in (("legacy", "radius3"), ("radius3", "viewport")):
            # Expand input's JSON string for a readable diff, retaining the exact payloads above.
            expanded = [{**arms[mode], "input": json.loads(arms[mode]["input"])} for mode in (left, right)]
            lines = [json.dumps(value, indent=2).splitlines() for value in expanded]
            diff = unified_diff(*lines, fromfile=left, tofile=right, lineterm="")
            (directory / f"{left}-vs-{right}.diff").write_text("\n".join(diff) + "\n", encoding="utf-8")
    write_json(output / "preview.json", manifest)
    return manifest


def main(argv=None):
    """Parse the offline-only preview command and print its compact review summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("preview", help="write unsent requests from archived captures")
    command.add_argument("output", type=Path, help="new local artifact directory")
    args = parser.parse_args(argv)
    result = preview(args.output)
    print(json.dumps({"output": str(args.output), "paid_execution_enabled": False,
                      "order": result["protocol"]["order"], "requests": result["requests"]}, indent=2))


if __name__ == "__main__":
    main()
