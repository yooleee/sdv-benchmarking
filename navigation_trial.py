"""Compare Luna-controlled walks to Pelican Town on the same reloaded farm morning.

A supplies structured observations and the optional world map. B additionally
sends the current rendered game window every decision. Route scores stay local.
"""

import argparse
import base64
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import json
from pathlib import Path
import time

from baseline import DEFAULT_ENV, MODEL, model_input, read_key, request_action
from memory_features import MemoryFeatures, add_memory_flags, resolve_memory
from navigation_score import TownRoute, capture_snapshot, node
from overnight import OvernightClient, point
from parsnip import TrialError
from pilot import (INTERRUPTIONS, PilotClient, model_instructions, model_tools, failure_event, observe,
                   paused_turn, run_agent, settle)

LIMIT = 300
NAVIGATION_GOAL = ("You are playing Stardew Valley. Your goal is to reach Pelican Town. "
          "Choose one game action per turn. Coordinates are absolute tiles unless marked "
          "as offsets: x increases right, y down. The clock pauses while you think.")
PROMPT = model_instructions(NAVIGATION_GOAL, MemoryFeatures())
GRID_PROMPT = model_instructions(NAVIGATION_GOAL, MemoryFeatures(exploration_grid=True))


def prepare(client, save):
    """Reload save and return the settled outside starting state at 6:20 a.m.

    Waiting for 6:10 inside lets the loading fade clear. The scripted farmhouse
    exit is setup only. All subsequent decisions belong to Luna.
    """
    client.load_game_record(save)
    deadline = time.monotonic() + 65
    while time.monotonic() < deadline:
        try:
            state = observe(client)
        except (KeyError, json.JSONDecodeError):
            time.sleep(.25)
            continue
        if (state["location"] == "FarmHouse" and state["time"] == 610
                and state["menu"]["type"] == "No Menu"):
            break
        time.sleep(.25)
    else:
        raise TrialError("Saved farmhouse morning did not become ready.")
    raw = json.loads(client.observe())
    door = next(point(w["position"]) for w in raw["Exits"] if w["target"] == "Farm")
    OvernightClient(client.port).move_exact(door)
    state = settle(client)
    while state["time"] < 620 and time.monotonic() < deadline:
        time.sleep(.15)
        state = observe(client)
    check_start(state)
    return state


def check_start(state):
    """Require the fixed outdoor trial origin and closed menus before paid decisions."""
    if (node(state) != ("Farm", 64, 15) or state["time"] != 620
            or state["menu"]["type"] != "No Menu" or state["year"] != 1 or state["season"] != "spring"):
        raise TrialError("Expected a spring farm morning at (64, 15), 6:20, with menus closed.")


def gameplay_png(client):
    """Request one newly rendered game frame and reject malformed image replies."""
    data = base64.b64decode(client._post_message("get_gameplay_png"), validate=True)
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
        raise TrialError("Expected a PNG from the current game render.")
    return data


def save_input_image(inputs, png, path):
    """Save the gameplay PNG decoded from the same data URL used by the provider."""
    message = model_input(inputs, gameplay_png=png)
    url = message[0]["content"][-1]["image_url"]
    image = base64.b64decode(url.removeprefix("data:image/png;base64,"), validate=True)
    with path.open("xb") as stream:
        stream.write(image)


def finish_town(client, state, record):
    """Confirm the location after the readiness barrier before claiming success."""
    final = settle(client)
    if final["location"] != "Town":
        raise TrialError("Town arrival was not confirmed.")
    record({"event": "finish", "state": final})
    return "completed"


def summarize_trial(path, route):
    """Summarize observed locations and movement against this save's reference graph."""
    locations = {}
    closest = None
    calls = moves = stalls = images = maps = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            e = json.loads(line)
            if e["event"] == "request":
                origin = node(e["input"]["world"])
                calls += 1
                images += "gameplay_image" in e
                maps += "map_image" in e
            if e["event"] == "dispatch":
                action = e["action"]
            if e["event"] in ("initial", "observed", "finish"):
                pos = node(e["state"])
                locations.setdefault(pos[0], e.get("turn", calls))
                d = route.distance(pos)
                if d is not None:
                    closest = d if closest is None else min(closest, d)
                if e["event"] == "observed" and action == "move":
                    moves += 1
                    stalls += pos == origin
    return dict(calls=calls, first_observed=locations, closest_steps=closest,
                moves=moves, unchanged_moves=stalls, gameplay_images=images, map_images=maps)


def compare(client, save, directory, key, *, exploration=False, reference_snapshot=None, features=None):
    """Run the four preordered legs with fresh memory and the configured ceiling per leg.

    The output holds identical-start checks, one trace per leg and a summary.
    An interruption ends the comparison explicitly to preserve the call budget.
    """
    directory.mkdir(parents=True, exist_ok=False)
    reference = None
    results = []
    order = "B" if exploration else "ABBA"
    if features is None:
        features = MemoryFeatures(exploration_grid=exploration)
    instructions = model_instructions(NAVIGATION_GOAL, features)
    tools = model_tools(features)
    for i, condition in enumerate(order, 1):
        leg = f"{i}{condition}"
        print("Starting", leg, flush=True)
        state = prepare(client, save)
        try:
            snap = capture_snapshot(client, directory / f"{leg}-snapshot.json")
            if exploration and (str(snap["save"]) != save.rsplit("_", 1)[-1] or state["day"] != 1):
                raise TrialError("Grid trial requires the named save on Spring 1.")
            if reference_snapshot is not None:
                expected = json.loads(reference_snapshot.read_text())
                if any(snap[k] != expected[k] for k in ("save", "maps", "day", "season", "year")):
                    raise TrialError("Save or geometry differs from the reference trial.")
            signature = (snap["save"], snap["maps"], state)
            if reference is None:
                reference = signature
            elif signature != reference:
                raise TrialError("Fresh state or collision geometry differs between legs.")
            path = directory / f"{leg}.jsonl"
            with path.open("x", encoding="utf-8") as stream:
                def record(event):
                    print(json.dumps({"utc": datetime.now(timezone.utc).isoformat(), **event}),
                          file=stream, flush=True)

                def decide(inputs, **images):
                    if inputs["turn"] == 1 and "gameplay_png" in images:
                        save_input_image(inputs, images["gameplay_png"], directory / f"{leg}-input.png")
                    return request_action(inputs, key=key, instructions=instructions, tools=tools,
                                          record_connection=record, **images)

                full_grid_view = features.exploration_grid and condition == "B"
                record(dict(event="start", model=MODEL, instructions=instructions, condition=condition,
                            limit=LIMIT, save=snap["save"], tools=tools, exploration=features.exploration_grid,
                            memory_features=asdict(features),
                            **({"exploration_format": "full_gameplay_regional_map_and_grid"} if full_grid_view else {})))
                try:
                    outcome = run_agent(client, decide, record, limit=LIMIT, delay=time.sleep,
                                        start_check=check_start, reached_goal=lambda s, _: s["location"] == "Town",
                                        confirm_goal=finish_town,
                                        gameplay_capture=partial(gameplay_png, client) if condition == "B" else None,
                                        map_archive=directory / "map-images",
                                        features=features, archive_gameplay=exploration)
                except INTERRUPTIONS as exc:
                    record({"event": "end", "outcome": "interrupted", "failure": failure_event(exc, None)})
                    raise
                result = dict(leg=leg, outcome=outcome, **summarize_trial(path, TownRoute(snap["maps"])))
                record({"event": "end", **result})
                results.append(result)
                (directory / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
                print(result, flush=True)
        finally:
            client.exit_to_title()
        time.sleep(2)


def main():
    """Run a model-free image preview or the paid ABBA comparison on a named save."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preview", "compare", "grid"])
    parser.add_argument("--save", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--reference-snapshot", type=Path, help="Optional evaluator-only baseline identity check")
    add_memory_flags(parser)
    args = parser.parse_args()
    features = resolve_memory(args, parser, grid_default=args.mode == "grid")
    client = PilotClient(args.port)
    if args.mode in ("compare", "grid"):
        compare(client, args.save, args.output, read_key(args.env_file), exploration=args.mode == "grid",
                reference_snapshot=args.reference_snapshot, features=features)
    else:
        state = prepare(client, args.save)
        try:
            with paused_turn(client, 0, lambda _: None):
                save_input_image({"world": state}, gameplay_png(client), args.output)
        finally:
            client.exit_to_title()
        print("Preview:", args.output, node(state))


if __name__ == "__main__":
    main()
