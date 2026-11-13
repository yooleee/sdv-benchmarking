"""Evaluate first entry to Town through the farm/bus-stop corridor without model calls.

A snapshot captures stationary collision geometry and directed ground warps.
Distance counts four-neighbour tile steps on that snapshot. The scripted walk
checks the game's location and tile after each step, including warp landings.
"""

import argparse
from collections import defaultdict, deque
from datetime import datetime, timezone
import json
from pathlib import Path

from baseline import PROJECT
from overnight import OvernightClient, point
from parsnip import TrialError
from pilot import settle


class TownRoute:
    """Reverse breadth-first search from all Town entrances on the exported graph."""

    def __init__(self, maps):
        """Index reachable nodes and a shortest next step for each exported tile.

        maps holds per-location collision rows and warp triggers. Entering a
        trigger costs one step and lands at its destination in the same step.
        Exits outside the measured corridor cut off that branch.
        """
        reverse = defaultdict(list)
        goals = set()
        walkable = {(name, x, y) for name, area in maps.items()
                    for y, row in enumerate(area["rows"]) for x, cell in enumerate(row) if cell == "."}
        for name, area in maps.items():
            warps = {tuple(w["at"]): tuple(w["to"]) for w in area["warps"]}
            for y, row in enumerate(area["rows"]):
                for x, cell in enumerate(row):
                    if cell != ".":
                        continue
                    origin = (name, x, y)
                    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                        tile = (x + dx, y + dy)
                        target = warps.get(tile, (name, *tile))
                        if target[0] == "Town":
                            goals.add(target)
                        elif target not in walkable:
                            continue
                        reverse[target].append((origin, tile))
        queue = deque(sorted(goals))
        self.distances = dict.fromkeys(queue, 0)
        self.steps = {}
        while queue:
            end = queue.popleft()
            for origin, trigger in reverse[end]:
                if origin not in self.distances:
                    self.distances[origin] = self.distances[end] + 1
                    self.steps[origin] = (trigger, end)
                    queue.append(origin)

    def distance(self, node):
        """Return scoped tile distance from (location, x, y), or None if unknown."""
        return 0 if node[0] == "Town" else self.distances.get(node)

    def progress(self, before, after):
        """Return the decrease in snapshot distance, or None for unscored endpoints."""
        a, b = self.distance(before), self.distance(after)
        return None if a is None or b is None else a - b


def node(state):
    """Identify a pilot observation's tile across location boundaries."""
    return (state["location"], *state["position"])


def capture_snapshot(client, path):
    """Write the live save's evaluator-only collision graph to a new JSON file.

    Return the same snapshot for immediate scoring. An exclusive write preserves
    the reference used for earlier scores when collecting a later snapshot.
    """
    snapshot = json.loads(client._post_message("town_navigation"))
    if not snapshot.get("maps") or not snapshot.get("save"):
        raise TrialError("StarDojo did not return a navigation snapshot for a loaded save.")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(snapshot, stream)
    return snapshot


def walk(client, output):
    """Walk from the farm to Town with the live client, persisting evidence in output.

    A farmhouse start uses its observed exit as setup. A failed or mismatched
    move stops the walk and retains the completed steps for diagnosis.
    """
    state = settle(client)
    if state["menu"]["type"] != "No Menu":
        raise TrialError("Close the game menu before walking.")
    if state["location"] == "FarmHouse":
        raw = json.loads(client.observe())
        exit_tile = next(point(w["position"]) for w in raw["Exits"] if w["target"] == "Farm")
        client.move_exact(exit_tile)
        state = settle(client)
    if state["location"] != "Farm":
        raise TrialError("Start in the farmhouse or on the farm.")
    output.mkdir(parents=True, exist_ok=False)
    snapshot = capture_snapshot(client, output / "snapshot.json")
    route = TownRoute(snapshot["maps"])
    current = node(state)
    distance = route.distance(current)
    if distance is None:
        raise TrialError(f"No walkable reference route from {current}.")
    with (output / "walk.jsonl").open("x", encoding="utf-8") as stream:
        def record(event):
            print(json.dumps(event), file=stream, flush=True)
        record({"event": "start", "node": current, "distance": distance})
        for index in range(1, distance + 1):
            trigger, expected = route.steps[current]
            record({"event": "move", "step": index, "from": current, "target": trigger,
                    "expected": expected})
            client.move_exact(trigger)
            state = settle(client)
            reached = node(state)
            record({"event": "observed", "step": index, "node": reached,
                    "distance": route.distance(reached)})
            if reached != expected or state["day"] != snapshot["day"] or state["menu"]["type"] != "No Menu":
                raise TrialError(f"Step {index}: expected {expected}, observed {reached}, menu {state['menu']['type']}.")
            current = reached
        if current[0] != "Town":
            raise TrialError(f"Route ended at {current}.")
        record({"event": "finish", "node": current, "steps": distance})
    print(f"Verified {distance} tile steps, ending at {current}. Evidence: {output}")


def score(snapshot_path, trace_path):
    """Yield per-move progress for a pilot trace against the supplied fixed snapshot.

    Caller selects the snapshot as an explicit counterfactual reference. The old
    pilot trace lacks save identity and a collision snapshot at action time.
    """
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    route = TownRoute(snapshot["maps"])
    with trace_path.open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            if event["event"] == "request":
                before = event["input"]["world"]
                move_turn = None
            elif event["event"] == "dispatch" and event["action"] == "move":
                move_turn = event["turn"]
            elif event["event"] == "observed" and event["turn"] == move_turn:
                after = event["state"]
                a, b = node(before), node(after)
                same_date = all(before[k] == after[k] for k in ("year", "season", "day"))
                yield {"turn": move_turn, "day": before["day"], "from": a, "to": b,
                       "distance_before": route.distance(a), "distance_after": route.distance(b),
                       "progress": route.progress(a, b) if same_date else None,
                       "entered_town": same_date and a[0] != "Town" and b[0] == "Town"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    live = modes.add_parser("walk", help="Walk the reference route in the loaded game.")
    live.add_argument("--port", type=int, default=10783)
    live.add_argument("--output", type=Path, default=PROJECT / "runs" /
                      f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-town")
    capture = modes.add_parser("snapshot", help="Capture the loaded save without moving the farmer.")
    capture.add_argument("output", type=Path)
    capture.add_argument("--port", type=int, default=10783)
    offline = modes.add_parser("score", help="Print one JSON row per observed move.")
    offline.add_argument("snapshot", type=Path)
    offline.add_argument("trace", type=Path)
    args = parser.parse_args()
    if args.mode == "walk":
        walk(OvernightClient(args.port), args.output)
    elif args.mode == "snapshot":
        capture_snapshot(OvernightClient(args.port), args.output)
    else:
        for row in score(args.snapshot, args.trace):
            print(json.dumps(row))
