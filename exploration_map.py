"""Build one episode's tile memory and replay local observations from a pilot JSONL trace.

Run this module with a trace and an output HTML path for an offline before/after viewer.
Only the projected worlds and observed action outcomes populate the exploration map.
"""

import argparse
import base64
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Tile:
    facts: dict
    last_seen: int


@dataclass
class Area:
    tiles: dict = field(default_factory=dict)
    visited: set = field(default_factory=set)
    stalled_moves: list = field(default_factory=list)
    successful_approaches: dict = field(default_factory=dict)


# These describe observed features. Even a bare-looking tile may block movement.
LEGEND = {"?": "unknown", ".": "seen", "S": "stone", "W": "weeds", "T": "twig",
          "Y": "tree", "g": "grass", "D": "dropped item", "H": "building",
          "I": "interactive door", "E": "walk-on exit", "c": "dry crop", "C": "watered crop",
          "~": "empty tilled soil (moisture unknown)", "*": "crop (moisture unknown)", "w": "water",
          "+": "other feature"}
OFFSETS = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}


def symbol(facts):
    """Encode a tile's most useful visible landmark for a compact grid; retain full facts separately."""
    if facts.get("exit"):
        return "E"
    if facts.get("door"):
        return "I"
    if facts.get("object"):
        return {"Stone": "S", "Weeds": "W", "Twig": "T"}.get(facts["object"], "+")
    if facts.get("debris"):
        return "D"
    if facts.get("crop"):
        if facts.get("watered") is True:
            return "C"
        if facts.get("watered") is False:
            return "c"
        return "*"
    if facts.get("building"):
        return "H"
    # Water is the can's refill source; without a symbol it would read as plain seen ground.
    if facts.get("water"):
        return "w"
    if facts.get("terrain"):
        return {"Tree": "Y", "Grass": "g", "HoeDirt": "~"}.get(facts["terrain"].split(".")[-1], "+")
    return "+" if any(k in facts for k in ("person", "furniture", "furniture_target")) else "."


class ExplorationMap:
    """Episode-local memory. Observed positions and actual move endpoints are separate from terrain."""

    def __init__(self):
        self.areas = {}
        self.location = None
        self.position = None
        self.day = None
        self.crossings = []

    def observe(self, world, turn):
        """Replace facts for listed tiles, recording their last-seen turn and the farmer's position.

        Return coordinates and before/after facts for changed known tiles. Missing tiles are out
        of view; missing fields on a freshly observed tile can signal a removed object.
        """
        self.location = world["location"]
        self.position = tuple(world["position"])
        self.day = world.get("day")
        area = self.areas.setdefault(self.location, Area())
        area.visited.add(self.position)
        changes = []
        for entry in world["tiles"]:
            xy = tuple(entry["position"])
            facts = {k: v for k, v in entry.items() if k != "position"}
            old = area.tiles.get(xy)
            if old is not None and old.facts != facts:
                changes.append({"position": xy, "before": old.facts, "after": facts})
                if any(old.facts.get(k) != facts.get(k) for k in ("door", "exit")):
                    area.successful_approaches.pop(xy, None)
            area.tiles[xy] = Tile(facts, turn)
        return changes

    def _remember_approach(self, action, args, destination, turn):
        """Keep the latest successful command for its observed target in the source area.

        action and args are the dispatched command, destination is the observed area after
        the crossing, and turn identifies the source observation. Updates memory in place.
        A path can end on a warp before reaching its target, so retain the command that
        worked rather than inferring which intermediate tiles the farmer stepped on.
        """
        if action == "interact":
            dx, dy = OFFSETS[args["direction"]]
        elif action == "move":
            dx, dy = args["dx"], args["dy"]
        else:
            return
        x, y = self.position
        target = (x + dx, y + dy)
        area = self.areas[self.location]
        tile = area.tiles.get(target)
        if tile is None or tile.last_seen != turn:
            return
        if action == "move" and tile.facts.get("exit") != destination:
            return
        if action == "interact" and not tile.facts.get("door"):
            return
        area.successful_approaches[target] = {"target": list(target), "from": [x, y],
            "action": action, "args": dict(args), "to": destination, "turn": turn}

    def record_outcome(self, action, args, after, turn):
        """Use the pre-action origin and observed result to record crossings or unchanged moves.

        Call before merging the post-action world. A stalled multi-tile request identifies
        an attempted target, not a particular blocking tile. Returns the movement evidence.
        """
        end = tuple(after["position"])
        if self.location != after["location"]:
            # A farmer waking up at home after midnight can also change areas.
            if self.day == after.get("day"):
                self._remember_approach(action, args, after["location"], turn)
            crossing = {"turn": turn, "from": (self.location, self.position),
                        "to": (after["location"], end)}
            self.crossings.append(crossing)
            return {"crossing": crossing}
        if action == "move" and self.position == end:
            x, y = self.position
            stall = {"turn": turn, "origin": self.position, "target": (x + args["dx"], y + args["dy"])}
            self.areas[self.location].stalled_moves.append(stall)
            return {"stall": stall}
        return {}

    def grid(self, location):
        """Return a JSON-ready terrain grid for an explored area with absolute origin and overlays.

        Rows increase south and columns east. A separate visited list preserves the terrain
        beneath the farmer. Bounds grow only from the positions observed in this episode.
        """
        area = self.areas[location]
        points = area.tiles.keys() | area.visited
        xs, ys = zip(*points)
        left, top = min(xs), min(ys)
        rows = [["?"] * (max(xs) - left + 1) for _ in range(max(ys) - top + 1)]
        # Keep collision separate so landmarks on open and blocked tiles remain visible.
        passability = [["?"] * len(row) for row in rows]
        measured = False
        exits = []
        doors = []
        for (x, y), tile in area.tiles.items():
            rows[y-top][x-left] = symbol(tile.facts)
            if "static_passable" in tile.facts:
                passability[y-top][x-left] = "." if tile.facts["static_passable"] else "#"
                measured = True
            if "exit" in tile.facts:
                exits.append([x, y, tile.facts["exit"]])
            if "door" in tile.facts:
                doors.append([x, y, tile.facts["door"]])
        return {"location": location, "origin": [left, top], "rows": ["".join(r) for r in rows],
                **({"passability_rows": ["".join(r) for r in passability]} if measured else {}),
                "visited": sorted(area.visited), "seen": len(area.tiles), "exits": exits,
                "doors": doors, "successful_approaches": list(area.successful_approaches.values())}

    def diagram(self, location):
        """Render last-seen tiles and confirmed positions as a PNG, using only episode memory."""
        from io import BytesIO
        from PIL import Image, ImageDraw

        grid = self.grid(location)
        left, top = grid["origin"]
        unit, margin = 22, 32
        rows = grid["rows"]
        image = Image.new("RGB", (len(rows[0])*unit + 2*margin, len(rows)*unit + 2*margin), "#252a30")
        draw = ImageDraw.Draw(image)
        draw.text((5, 3), f"{location}   origin ({left}, {top})", fill="white")
        for j, row in enumerate(rows):
            for i, mark in enumerate(row):
                if mark == "?":
                    continue
                x, y = margin+i*unit, margin+j*unit
                draw.rectangle((x, y, x+unit-2, y+unit-2), fill="#d9e7da")
                draw.text((x+5, y+3), mark, fill="#152b21")
        for x, y in grid["visited"]:
            px, py = margin+(x-left)*unit, margin+(y-top)*unit
            draw.ellipse((px, py, px+5, py+5), fill="#117065")
        if location == self.location:
            x, y = self.position
            px, py = margin+(x-left)*unit, margin+(y-top)*unit
            draw.rectangle((px, py, px+unit-2, py+unit-2), outline="#bc2150", width=3)
        png = BytesIO()
        image.save(png, format="PNG")
        return png.getvalue()


def replay(events):
    """Build review frames in trace order, returning grids shared by frames with identical content.

    Input is an iterable of decoded events from one trace. Only requests, outcomes and the
    initial observation supply tile data. An unresolved request has a before frame only.
    """
    memory = ExplorationMap()
    grids, indices, frames = [], {}, []
    current_grids = {}
    pending = None
    action = None
    started = False

    def snapshot(location):
        """Index a copy of this area's current grid so earlier replay frames stay immutable."""
        grid = memory.grid(location)
        key = json.dumps(grid, separators=(",", ":"))
        if key not in indices:
            indices[key] = len(grids)
            grids.append(grid)
        current_grids[location] = indices[key]

    def frame(world, turn, phase, movement=None):
        """Merge this observation and capture its area grid plus any previously explored areas."""
        if movement and "crossing" in movement:
            snapshot(memory.location)
        changes = memory.observe(world, turn)
        snapshot(memory.location)
        frames.append({"turn": turn, "phase": phase, "location": memory.location,
                       "position": memory.position, "areas": current_grids.copy(), "changes": changes,
                       **(movement or {})})

    for e in events:
        kind = e["event"]
        turn = e.get("turn")
        if kind == "start":
            if started or frames:
                raise ValueError("Supply a single episode per replay.")
            started = True
        elif kind == "initial":
            frame(e["state"], 0, "Initial")
        elif kind == "request":
            frame(e["input"]["world"], turn, "Before")
            pending, action = turn, None
        elif kind == "dispatch":
            if turn != pending:
                raise ValueError(f"Dispatch on turn {turn} has no matching request.")
            action = {"name": e["action"], "args": e["args"]}
        elif kind in ("observed", "rejected"):
            if turn != pending or (kind == "observed" and action is None):
                raise ValueError(f"Outcome on turn {turn} has no matching decision.")
            movement = {}
            if kind == "observed":
                movement = memory.record_outcome(action["name"], action["args"], e["state"], turn)
            frame(e["state"], turn, "After" if kind == "observed" else "Rejected", movement)
            frames[-1]["action"] = action
            # A reply can hold a list of inputs since December 11, 2026, each with its own
            # dispatch and outcome under one turn. The turn stays open after an outcome so
            # the next input can follow. A rejection always ends its turn.
            pending, action = (turn if kind == "observed" else None), None
        elif kind == "finish":
            frame(e["state"], frames[-1]["turn"] if frames else 0, "Finish")
    if not frames:
        raise ValueError("Trace has no projected world observations.")
    return {"legend": LEGEND, "grids": grids, "frames": frames}



def review_artwork(manifest_path, save):
    """Load local full-area PNGs for a replay, checking save identity and tile alignment.

    The manifest specifies the capture save, dimensions in tiles, and pixels per tile.
    Returns embedded images for the offline viewer. The exploration map never reads them.
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not save or str(manifest["save"]) != str(save):
        raise ValueError("Reference artwork and trace must identify the same save.")
    result = {}
    for area, spec in manifest["areas"].items():
        w, h, scale = (spec[k] for k in ("width", "height", "pixels_per_tile"))
        if any(type(v) is not int or v <= 0 for v in (w, h, scale)):
            raise ValueError(f"Invalid full-area dimensions for {area}.")
        png = (manifest_path.parent / spec["file"]).read_bytes()
        if (not png.startswith(bytes.fromhex("89504e470d0a1a0a")) or png[12:16] != b"IHDR"
                or int.from_bytes(png[16:20], "big") != w * scale
                or int.from_bytes(png[20:24], "big") != h * scale):
            raise ValueError(f"{area} PNG dimensions must match the entire tile grid.")
        result[area] = {"width": w, "height": h,
                        "url": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}
    return result


def main():
    """Render a single JSONL trace into a self-contained, local HTML review."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--artwork", type=Path, help="Review-only manifest of full-area PNGs from this save")
    args = parser.parse_args()
    with args.trace.open(encoding="utf-8") as trace:
        data = replay(map(json.loads, trace))
        if args.artwork:
            trace.seek(0)
            header = json.loads(next(trace))
            data["artwork"] = review_artwork(args.artwork, header.get("save"))
    data["source"] = args.trace.name
    # The JSON lives in an HTML script element; an observed string must not close it.
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("exploration_replay.html").read_text(encoding="utf-8")
    html = template.replace("<!-- replay-data -->", payload)
    if args.output.resolve() == args.trace.resolve() or args.output.suffix.lower() != ".html":
        parser.error("Choose an HTML output distinct from the trace.")
    with args.output.open("x", encoding="utf-8") as output:
        output.write(html)
    print(f"{len(data['frames'])} observation frames written to {args.output}")


if __name__ == "__main__":
    main()
