"""Build offline YAML-guided Radius3 and Viewport free-play request previews.

This CLI has no live-run command and never reads credentials or contacts the game.
Archived Spring 1/3 states illustrate formats. They do not verify a new-build live
opening. Historical legacy projection remains available for compatibility checks.
"""

import argparse
import base64
from copy import deepcopy
from dataclasses import asdict
from difflib import unified_diff
import json
from pathlib import Path
import yaml

import pilot
from baseline import MODEL, action_payload
from common import PROJECT, START, TrialError, file_hash, save_fingerprint, write_json
from comparison_budget import CONTEXT_LIMIT, MODES, OUTPUT_LIMIT, RATES, ComparisonBudget
from exploration_map import ExplorationMap
from memory_features import FEATURES
from stardew_guidance import CONFIG, StardewGuidance
from viewport_check import validate_bundle

DISPLAY = {"zoom": 1.0, "ui_scale": 1.0, "framebuffer_size": [2056, 1329]}
ARMS = ("radius3", "viewport")
SCENES = {
    "farmhouse": "runs/20261117-fixed-display/farmhouse/capture.json",
    "farm": "runs/20261117-fixed-display/native-comparison/capture.json",
    "town": "runs/20261117-fixed-display/town-settled/capture.json",
    "beach-boundary": "runs/20261117-camera-settling/after-beach-crossing/capture.json",
}
BUILD = "runs/20261207-blocked-build/blocked.dll"
MODS = "runs/20261207-blocked-build/mods"
OPENING = "runs/20261117-observation-live-preflight-menu-fix-final/viewport/opening-raw.json"
SOURCES = ("observation_comparison.py", "comparison_budget.py", "pilot.py", "baseline.py",
           "pooled_provider.py", "exploration_map.py", "memory_features.py", "tile_findings.py",
           "parsnip.py", "overnight.py", "common.py",
           "viewport_check.py", "patches/stardojo-observations.patch", "comparison_runtime.py",
           "comparison_metrics.py", "focus_audit.swift", "stardew_guidance.py",
           "provider_connection.py", "tls_ack.py", "tcp_ack.c", "StarDojo/env/actions.py")


def protocol():
    """Return the proposed trial settings and fingerprints for offline review.

    Returns:
        JSON-safe settings, including the still-disabled paid-run state.
    Why:
        Fingerprints make later drift visible without claiming a reproducible build.
    """
    return {"stage": "preflight_preparation", "paid_execution_enabled": False,
            "model": MODEL, "reasoning": "medium", "max_output_tokens": OUTPUT_LIMIT,
            "order": list(ARMS), "order_policy": "fixed_radius3_then_viewport",
            "between_arms": "operator summarizes results and incidents, then waits for explicit user approval",
            "calls_per_arm": 400, "total_calls": 400 * len(ARMS),
            "seconds_per_arm": 3600, "total_budget_usd": "10", "model_visible_horizon": pilot.CALL_LIMIT,
            "budget_status": "proposal_only_requires_new_paid_approval",
            "memory": asdict(FEATURES), "display": DISPLAY, "guidance": "frozen_yaml",
            "native_display_policy": "built-in screen, dynamically selected, window containment checked at runtime",
            "focus_helper_sha256": file_hash(PROJECT / ".venv/bin/focus_audit"),
            "startup_policy": "SMAPI completion marker, stable foreground, matching v3 handshake, then one load",
            "config_sha256": file_hash(CONFIG), "pyyaml": yaml.__version__,
            "pricing": {"checked_date": "2026-11-17", "usd_per_million": RATES,
                        "context_limit": CONTEXT_LIMIT,
                        "source": "https://developers.openai.com/api/docs/models/gpt-6-luna",
                        "cache_source": "https://developers.openai.com/api/docs/guides/prompt-caching",
                        "scope": "Standard global API, excluding taxes or regional premiums"},
            "save": save_fingerprint(START), "mod_build": BUILD, "mods": MODS,
            "mod_dll_sha256": file_hash(PROJECT / BUILD),
            "source_sha256": {name: file_hash(PROJECT / name) for name in SOURCES},
            "required_live_checks": ["restored Spring 1 save and fresh opening in each mode",
                                    "foreground, fixed display and elapsed-time stop in live runner",
                                    "map image, settled adjacent move and empty-floor interaction in both modes",
                                    "save and settings restoration after runs"]}


def reviewed_guidance(directory, settings):
    """Load frozen guidance only when its saved preview matches current settings.

    Args:
        directory: Reviewed offline preview directory containing the YAML copy.
        settings: Current protocol including source, save, YAML and DLL hashes.
    Returns:
        Validated player-facing guidance. Any drift raises TrialError.
    Why:
        Preflight and episodes must use the reviewed treatment, not a new file
        silently picked up from the working tree after preview generation.
    """
    if json.loads((directory / "preview.json").read_text())["protocol"] != settings:
        raise TrialError("Current protocol differs from the reviewed preview.")
    frozen = directory / "stardew_valley.yaml"
    if file_hash(frozen) != settings["config_sha256"]:
        raise TrialError("Frozen YAML differs from the reviewed preview.")
    return StardewGuidance.load(frozen)


def scene_worlds(raw, *, menu=False, modes=MODES):
    """Project all three formats from one sufficiently broad archived viewport.

    Args:
        raw: A complete raw version-three viewport observation at the fixed display.
        menu: Construct an explicitly synthetic Map-menu example from this scene.
        modes: Formats to project. The default retains historical compatibility.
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
    for mode in modes:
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


def request_preview(world, mode, guidance=None, *, call_limit=pilot.CALL_LIMIT, features=FEATURES,
                    move_radius=pilot.MOVE_RADIUS, reasoning_summary=None, reasoning_effort="medium",
                    input_list=False):
    """Build an unsent API payload with fresh, coverage-specific episode memory.

    Args:
        world: Projected scene for the selected mode.
        mode: Observation mode controlling the shared runtime prompt builder.
        guidance: Frozen YAML treatment, or None for historical compatibility.
        call_limit: Decision cap shown to the model. A protocol with another cap passes
            its own, so its preview equals the request its episode will send.
        features: Memory settings of the episode. They must keep the plan, the findings
            and the exploration grid, which every caller of this preview uses. The
            default is the setting of the recorded comparisons.
        move_radius: The move limit of the episode, which the instructions state. The
            default is the three tiles of the recorded comparisons.
        reasoning_summary: The reasoning summary the episode asks the provider for, or
            None for the recorded request, which asks for none.
        reasoning_effort: The reasoning effort the episode asks for. The default is the
            medium of the recorded comparisons.
        input_list: Whether the episode offers do_in_order, which adds one tool and its
            guide. The default is the recorded comparisons, which had neither.
    Returns:
        The actual text-only Responses request shape. No preview labels enter it.
    Why:
        A viewport grid must not leak into radius3 or legacy memory. Each example
        therefore starts an independent illustrative episode, not a shared history.
    """
    grid = ExplorationMap()
    for turn in (0, 1):
        grid.observe(world, turn)
    # The fields and their order are those pilot.run_agent sends on a first turn. The
    # opening check of an episode compares the two, so a difference stops a run for free.
    blank = pilot.empty_notebook()
    memory = {"current_plan": blank["current_plan"]}
    if features.plan_interval:
        memory["plan_state"] = pilot.plan_state(None, 1, True)[0]
    memory["findings"] = blank["findings"]
    if features.steps:
        memory["steps"] = pilot.shown_steps(pilot.empty_steps())
    if features.recent_actions:
        memory["recent_actions"] = []
    if features.step_log:
        memory["step_log"] = []
    if features.observed_facts:
        memory["observed"] = pilot.add_day([], world["day"])
    memory["exploration_grid"] = grid.grid(world["location"])
    inputs = {"turn": 1, "call_limit": call_limit, "world": deepcopy(world), "notebook": memory}
    if guidance is not None:
        pilot.apply_guidance(inputs, guidance)
    return {**action_payload(inputs, instructions=pilot.episode_instructions(features, mode, guidance, move_radius,
                                                                               input_list),
                            tools=pilot.model_tools(features, input_list), reasoning_effort=reasoning_effort,
                            max_output_tokens=OUTPUT_LIMIT, reasoning_summary=reasoning_summary),
            "service_tier": "default"}


def check_requests(requests, *, guidance=None, modes=MODES):
    """Reject differences outside coverage, grid, instructions, and validated hints.

    Args:
        requests: One request per mode for the same underlying scene.
        guidance: Shared frozen YAML whose local hints must match visible facts.
        modes: Exact experiment arms, keeping compatibility separate from selection.
    Returns:
        None. Mismatched controls raise TrialError before artifact publication.
    Why:
        Previewing plausible payloads alone would not establish comparability.
    """
    if set(requests) != set(modes):
        raise TrialError("Preview needs exactly the selected modes.")
    normalized = []
    shared_tiles = {}
    for mode, request in requests.items():
        body = deepcopy(request)
        if body.pop("instructions") != pilot.episode_instructions(FEATURES, mode, guidance):
            raise TrialError("Unexpected instruction treatment.")
        inputs = json.loads(body["input"])
        world = inputs["world"]
        expected_hints = list(guidance.match(world).values()) if guidance is not None else []
        if inputs.get("local_guidance", []) != expected_hints:
            raise TrialError("Local hints differ from this mode's visible facts.")
        inputs.pop("local_guidance", None)
        coverage = world.pop("coverage", None)
        if (mode == "legacy" and coverage is not None) or (mode != "legacy" and (
                coverage is None or coverage.get("mode") != mode)):
            raise TrialError("Request mode and coverage disagree.")
        tiles = world.pop("tiles")
        if mode != "legacy":
            for tile in tiles:
                # Viewport writes diggable: false where Radius3 omits the mark. Both
                # state the same fact, so the negative is dropped before comparing.
                tile = {k: v for k, v in tile.items() if (k, v) != ("diggable", False)}
                position = tuple(tile["position"])
                if position in shared_tiles and shared_tiles[position] != tile:
                    raise TrialError("Shared tile facts differ between observation modes.")
                shared_tiles[position] = tile
        inputs["notebook"].pop("exploration_grid")
        body["input"] = inputs
        normalized.append(body)
    if any(body != normalized[0] for body in normalized[1:]):
        raise TrialError("Unrelated differences between observation requests.")


def mechanics_fixture(raw, field, value, *, outside_radius):
    """Place one synthetic mechanics fact in otherwise synthetic empty terrain.

    Args:
        raw: Archived viewport supplying only geometry and shared player state.
        field: Raw tile field to inject, such as tile_properties.
        value: Synthetic value for that field.
        outside_radius: Whether the fact should be visible only to Viewport.
    Returns:
        Raw fixture and the chosen tile coordinate, without changing the archive.
    Why:
        Old captures cannot demonstrate every newer mechanic. Explicit fixtures
        test hint isolation without pretending to be live checks or real layouts.
    """
    fixture = deepcopy(raw)
    x, y = pilot.view(raw)["position"]
    tiles = [{"position": t["position"], "static_passable": True}
             for t in fixture["SurroundingsData"]]
    candidates = []
    for tile in tiles:
        dx, dy = abs(tile["position"][0] - x), abs(tile["position"][1] - y)
        eligible = max(dx, dy) > 3 if outside_radius else dx + dy == 1
        if eligible:
            candidates.append(tile)
    if not candidates:
        raise TrialError("Capture lacks a suitable synthetic mechanics tile.")
    candidates[0][field] = value
    fixture["SurroundingsData"] = tiles
    for group in ("Crops", "Buildings", "Furnitures", "Exits"):
        fixture[group] = []
    return fixture, candidates[0]["position"]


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
    output.mkdir(parents=True, exist_ok=False)
    frozen = output / "stardew_valley.yaml"
    frozen.write_bytes(CONFIG.read_bytes())
    if file_hash(frozen) != settings["config_sha256"]:
        raise TrialError("YAML changed while freezing the preview.")
    guidance = StardewGuidance.load(frozen)
    scenes, origins = {}, {}
    opening_path = PROJECT / OPENING
    scenes["archived-spring1-opening"] = scene_worlds(json.loads(opening_path.read_text()), modes=ARMS)
    origins["archived-spring1-opening"] = {"source": OPENING, "sha256": file_hash(opening_path),
                                          "kind": "derived_from_old_build_opening"}
    for name, relative in SCENES.items():
        path = PROJECT / relative
        bundle = json.loads(path.read_text(encoding="utf-8"))
        bundle["image"]["png"] = base64.b64encode(path.with_name("frame.png").read_bytes()).decode("ascii")
        validate_bundle(bundle)
        scenes[name] = scene_worlds(bundle["observation"], modes=ARMS)
        origins[name] = {"source": relative, "sha256": file_hash(path), "kind": "derived_from_capture"}
        if name == "farm":
            scenes["synthetic-map-menu"] = scene_worlds(bundle["observation"], menu=True, modes=ARMS)
            origins["synthetic-map-menu"] = {**origins[name], "kind": "synthetic_menu_on_archived_state"}
            for label, field, value, outside in (
                    ("water", "tile_properties", "Water: True; ", True),
                    ("counter", "furniture_at_tile", "SeedShop Counter", True),
                    ("shipping", "building_info", "Shipping Bin", False)):
                fixture, position = mechanics_fixture(bundle["observation"], field, value, outside_radius=outside)
                key = f"synthetic-{label}"
                scenes[key] = scene_worlds(fixture, modes=ARMS)
                origins[key] = {**origins[name], "kind": "synthetic_mechanics",
                                "changes": "All terrain facts replaced with empty passable tiles, semantic groups cleared, one fact injected. Not a real game layout.",
                                "injected": {"position": position, field: value}}
    requests = {name: {mode: request_preview(world, mode, guidance) for mode, world in worlds.items()}
                for name, worlds in scenes.items()}
    for example in requests.values():
        check_requests(example, guidance=guidance, modes=ARMS)
    budget = ComparisonBudget()
    budget.begin_arm(settings["order"][0])
    budget.reserve(next(iter(requests.values()))[settings["order"][0]])
    manifest = {"protocol": settings, "scenes": origins, "requests": {},
                "reservation_example": budget.snapshot(),
                "limitations": [
                    "The Spring 1 opening is an old-build archive. Other captures are Spring 3. None verifies a new-build live opening.",
                    "Radius3 is a derived projection, not an independent endpoint capture.",
                    "Synthetic mechanics fixtures test hints, not live mechanics or actual counter placement.",
                    "Each example has fresh memory. Later memory growth and model behavior are unmeasured.",
                    "Map-menu state is synthetic and text-only. Live open_map also attaches its PNG.",
                    "Request byte counts are exact. Token counts and paid-run costs remain unmeasured.",
                    "The budget reserves the full model context, including images, at the highest cache-write rate.",
                    "Time limits are checked before requests. An in-flight operation may finish after the deadline.",
                    "No paid runner or automatic restart is exposed by this CLI."]}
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
                "guidance_rules": list(guidance.match(world)),
                "instruction_utf8_bytes": len(body["instructions"].encode("utf-8")),
                "local_guidance_utf8_bytes": len(json.dumps(json.loads(body["input"]).get("local_guidance", [])).encode("utf-8")),
                "listed_tiles": len(world["tiles"]),
                "ground_tiles": sum(0 <= t["position"][0] < map_width and 0 <= t["position"][1] < map_height
                                    for t in world["tiles"]),
                "boundary_entrances": sum(t.get("visibility_basis") == "boundary_entrance" for t in world["tiles"])}
        for left, right in (("radius3", "viewport"),):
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
