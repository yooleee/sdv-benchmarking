# =============================================================================
# build_packet.py
# -----------------------------------------------------------------------------
# Responsible for: Selecting trace segments for blind human labelling and
#                  writing the labelling material: scoring/segments.json (the
#                  reproducible selection), scoring/labels.csv (the label
#                  sheet, keeping any labels already entered) and
#                  runs/scoring/labeling_packet.md (raw per-turn facts for the
#                  labeller).
# Role in project: Produces the human side of the check that compares
#                  automatically computed execution signals with human judgment.
#                  It deliberately computes no signal or score, so the labels
#                  stay independent of the signal code.
# Assumptions: Run from anywhere with `python3 -I scoring/build_packet.py`.
#              Uses only the standard library. Reads JSONL traces under runs/
#              in the pilot/navigation schema (start, request, dispatch,
#              observed, rejected events). Does not import pilot.py or other
#              project modules, because they need extra dependencies.
# =============================================================================

import csv
import glob
import hashlib
import json
import random
from pathlib import Path

# Repo root is the parent of scoring/, so the script works from any cwd.
REPO = Path(__file__).resolve().parent.parent
SEGMENTS_PATH = REPO / "scoring" / "segments.json"
LABELS_PATH = REPO / "scoring" / "labels.csv"
PACKET_PATH = REPO / "runs" / "scoring" / "labeling_packet.md"

SEED = 20261113
RANDOM_LENGTH = 20  # turns per random segment, before capping at the trace end
MIN_LENGTH = 10  # shortest segment a labeller can judge
N_RANDOM_FREE_PLAY = 14
N_RANDOM_NAVIGATION = 13
PLAN_CHARS = 120
# The label sheet's columns. "cause" records whether a bad stretch came from the
# model, the harness, both, or could not be told apart.
LABEL_COLUMNS = ["segment_id", "label", "confidence", "cause", "note"]

FREE_PLAY_MARKER = "through the end of Spring 3"
NAVIGATION_MARKER = "Your goal is to reach Pelican Town"

# Old schema that the packet cannot render (no world/notebook input).
INCOMPATIBLE = {"runs/20261111T001602Z-190059e4.jsonl"}
# Aborted after a single turn, excluded from the free-play pool by design.
ABORTED = {"runs/20261113T070352Z-pilot-34462036.jsonl"}
# Replay and analysis outputs that share the .jsonl extension but are not traces.
NON_TRACE_NAMES = {"responses.jsonl", "decisions.jsonl", "map-access.jsonl"}

# Tile fields shown in before->after tile descriptions. debris is included
# because it is a raw tile field that changes when the farmer clears ground.
TILE_FIELDS = ("terrain", "object", "crop", "watered", "debris")

RULE_TEXT = (
    "Named segments are fixed in NAMED_SEGMENTS of scoring/build_packet.py. "
    "Random segments use random.Random(20261113). Two strata: free play "
    "(runs/2026111*-pilot-*.jsonl, top level, excluding the aborted 1-turn "
    "20261113T070352Z-pilot-34462036) gets 14 draws, navigation "
    "(runs/20261112-*/**/*.jsonl, excluding responses/decisions/map-access "
    "files and traces without a start event) gets 13 draws. Free-play draws "
    "happen first, then navigation draws. Each draw picks a trace uniformly "
    "from its stratum, then a start turn uniformly from [first acted turn, "
    "last acted turn - 9] so every segment has at least 10 turns, and the "
    "segment runs 20 turns capped at the last acted turn. An acted turn is "
    "one with a dispatch or rejected event. A draw that overlaps an existing "
    "segment in the same trace is discarded and redrawn. Traces with fewer "
    "than 10 acted turns are left out of the pools. Presentation order in the "
    "packet is a shuffle of the segment list with a fresh "
    "random.Random(20261113)."
)

# Named cases. "first_turn"/"last_turn" are fixed, except the 57e80d40 case,
# whose start is resolved from the trace by a time rule.
NAMED_SEGMENTS = [
    {"trace": "runs/20261113T070530Z-pilot-1618446c.jsonl", "first_turn": 158, "last_turn": 182},
    {"trace": "runs/20261113T070530Z-pilot-1618446c.jsonl", "first_turn": 393, "last_turn": 405},
    {"trace": "runs/20261113T070530Z-pilot-1618446c.jsonl", "first_turn": 41, "last_turn": 60},
    {
        "trace": "runs/20261112-run2-b-five/fifth-rerun/5B.jsonl",
        "first_turn": 45,
        "last_turn": 59,
        "range_rule": "15 turns chosen by inspecting the trace around the use action at turn 51",
    },
    {"trace": "runs/20261112-run2-full-b-grid-five/trial-4/1B.jsonl", "first_turn": 58, "last_turn": 82},
    {"trace": "runs/20261112-run2-no-grid-five/trial-4/1B.jsonl", "first_turn": 1, "last_turn": 21},
    {"trace": "runs/20261112-run2-full-b-grid-five/trial-2/1B.jsonl", "first_turn": 67, "last_turn": 90},
    {
        "trace": "runs/20261112T002602Z-pilot-57e80d40.jsonl",
        "time_at_least": 1720,
        "length": 20,
        "range_rule": "20 turns starting at the first request whose world time >= 1720",
    },
]


# -----------------------------------------------------------------------------
# Trace loading
# -----------------------------------------------------------------------------


def load_events(rel_path: str) -> list:
    """
    Read every JSON event of a trace file.

    Args:
        rel_path: Repo-relative path of a JSONL trace.

    Returns:
        List of event dicts in file order. Blank lines are skipped.

    Why:
        Every later step works from the parsed list. Parsing once per trace
        keeps the indexing logic in one place.
    """
    events = []
    with open(REPO / rel_path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def sha256_of(rel_path: str) -> str:
    """
    Hash a trace file so the selection is tied to exact file contents.

    Args:
        rel_path: Repo-relative path of the trace.

    Returns:
        Hex sha256 digest string.

    Why:
        runs/ is gitignored, so a later reader cannot rely on git to confirm
        that the labelled trace is the one on disk.
    """
    return hashlib.sha256((REPO / rel_path).read_bytes()).hexdigest()


def trace_kind(events: list):
    """
    Classify a trace as free play or navigation from its start instructions.

    Args:
        events: Parsed events of one trace.

    Returns:
        "free_play", "navigation", or None when there is no start event or the
        instructions match neither marker.

    Why:
        The directory name is not a reliable task label. The instructions the
        model actually received are.
    """
    for event in events:
        if event.get("event") == "start":
            instructions = json.dumps(event.get("instructions", ""))
            if FREE_PLAY_MARKER in instructions:
                return "free_play"
            if NAVIGATION_MARKER in instructions:
                return "navigation"
            return None
    return None


def index_turns(events: list) -> dict:
    """
    Group the per-turn events of a trace by turn number.

    Args:
        events: Parsed events of one trace.

    Returns:
        Dict turn -> {"request": ev, "dispatch": ev, "observed": ev,
        "rejected": ev}, with missing events absent.

    Why:
        Each packet row needs the before state (request), the action
        (dispatch or rejected) and the after state (observed or rejected).
    """
    turns = {}
    for event in events:
        name = event.get("event")
        if name in ("request", "dispatch", "observed", "rejected"):
            # A repeated (event, turn) pair would make rows ambiguous. Traces
            # checked so far have none, so fail loudly if one appears.
            slot = turns.setdefault(event["turn"], {})
            if name in slot:
                raise ValueError(f"duplicate {name} event for turn {event['turn']}")
            slot[name] = event
    return turns


def acted_turns(turns: dict) -> list:
    """
    List the turns where the model's action was either dispatched or rejected.

    Args:
        turns: Output of index_turns.

    Returns:
        Sorted list of turn numbers.

    Why:
        A final request cut off by the call limit or an interruption has no
        action to judge, so segment ranges are drawn from acted turns only.
    """
    return sorted(t for t, ev in turns.items() if "dispatch" in ev or "rejected" in ev)


# -----------------------------------------------------------------------------
# Selection
# -----------------------------------------------------------------------------


def discover_pools() -> tuple:
    """
    Build the free-play and navigation trace pools and record skipped files.

    Args:
        None.

    Returns:
        (free_play, navigation, skipped). free_play and navigation are sorted
        lists of repo-relative paths. skipped is a list of {"trace", "reason"}.

    Why:
        Sorting fixes the pool order, so the seeded draw is reproducible as
        long as the files on disk do not change.
    """
    skipped = []
    free_play = []
    for path in sorted(glob.glob(str(REPO / "runs" / "2026111*-pilot-*.jsonl"))):
        rel = Path(path).relative_to(REPO).as_posix()
        if rel in ABORTED:
            skipped.append({"trace": rel, "reason": "aborted after one turn"})
            continue
        free_play.append(rel)

    navigation = []
    for path in sorted(glob.glob(str(REPO / "runs" / "20261112-*" / "**" / "*.jsonl"), recursive=True)):
        rel = Path(path).relative_to(REPO).as_posix()
        if Path(path).name in NON_TRACE_NAMES:
            skipped.append({"trace": rel, "reason": "replay or analysis output, not a run trace"})
            continue
        navigation.append(rel)

    kept = {"free_play": [], "navigation": []}
    for pool_name, pool in (("free_play", free_play), ("navigation", navigation)):
        for rel in pool:
            events = load_events(rel)
            kind = trace_kind(events)
            if kind is None:
                skipped.append({"trace": rel, "reason": "no start event or unrecognised instructions"})
                continue
            if kind != pool_name:
                skipped.append({"trace": rel, "reason": f"instructions say {kind}, not {pool_name}"})
                continue
            if len(acted_turns(index_turns(events))) < MIN_LENGTH:
                skipped.append({"trace": rel, "reason": f"fewer than {MIN_LENGTH} acted turns"})
                continue
            kept[pool_name].append(rel)
    return kept["free_play"], kept["navigation"], skipped


def overlaps(segments: list, trace: str, first: int, last: int) -> bool:
    """
    Check whether a turn range overlaps any already chosen segment of a trace.

    Args:
        segments: Already chosen segment dicts.
        trace: Repo-relative trace path of the candidate.
        first: Candidate first turn.
        last: Candidate last turn.

    Returns:
        True if the ranges share at least one turn in the same trace.

    Why:
        Overlapping segments would show the labeller the same turns twice and
        make the two labels dependent.
    """
    return any(
        seg["trace"] == trace and first <= seg["last_turn"] and seg["first_turn"] <= last
        for seg in segments
    )


def resolve_named(cache: dict) -> list:
    """
    Turn NAMED_SEGMENTS into concrete segment dicts with resolved turn ranges.

    Args:
        cache: Dict trace -> (events, turns, kind), filled on demand.

    Returns:
        List of segment dicts (without ids yet).

    Why:
        The 57e80d40 case is defined by a world-time rule rather than fixed
        turns, so it has to be resolved from the trace itself.
    """
    segments = []
    for spec in NAMED_SEGMENTS:
        events, turns, kind = load_cached(cache, spec["trace"])
        if "time_at_least" in spec:
            first = min(
                t for t in sorted(turns)
                if "request" in turns[t]
                and turns[t]["request"]["input"]["world"]["time"] >= spec["time_at_least"]
            )
            last = min(first + spec["length"] - 1, acted_turns(turns)[-1])
        else:
            first, last = spec["first_turn"], spec["last_turn"]
        if overlaps(segments, spec["trace"], first, last):
            raise ValueError(f"named segments overlap in {spec['trace']}")
        segment = {
            "trace": spec["trace"],
            "first_turn": first,
            "last_turn": last,
            "kind": kind,
            "selection": "named",
        }
        if "range_rule" in spec:
            segment["range_rule"] = spec["range_rule"]
        segments.append(segment)
    return segments


def load_cached(cache: dict, trace: str) -> tuple:
    """
    Load and index a trace once, reusing the result on later calls.

    Args:
        cache: Dict trace -> (events, turns, kind).
        trace: Repo-relative path.

    Returns:
        (events, turns, kind) for the trace.

    Why:
        Free-play traces run to thousands of events. Parsing each once keeps
        selection and rendering fast.
    """
    if trace not in cache:
        events = load_events(trace)
        cache[trace] = (events, index_turns(events), trace_kind(events))
    return cache[trace]


def draw_random(rng: random.Random, pool: list, count: int, segments: list, cache: dict) -> list:
    """
    Draw non-overlapping random segments from one stratum.

    Args:
        rng: The seeded generator shared by all draws.
        pool: Trace paths in this stratum.
        count: Number of segments to draw.
        segments: Segments already chosen (named and earlier draws).
        cache: Trace cache for load_cached.

    Returns:
        List of new segment dicts (without ids yet).

    Why:
        Sampling a trace first and then a start turn gives every trace in the
        stratum an equal chance, so a few long free-play runs do not dominate.
    """
    drawn = []
    attempts = 0
    while len(drawn) < count:
        attempts += 1
        if attempts > 10000:
            raise RuntimeError("could not place enough non-overlapping segments")
        trace = rng.choice(pool)
        _, turns, kind = load_cached(cache, trace)
        acted = acted_turns(turns)
        # Restrict the start so the capped segment still has MIN_LENGTH turns.
        start = rng.randint(acted[0], acted[-1] - (MIN_LENGTH - 1))
        last = min(start + RANDOM_LENGTH - 1, acted[-1])
        if overlaps(segments + drawn, trace, start, last):
            continue
        drawn.append({
            "trace": trace,
            "first_turn": start,
            "last_turn": last,
            "kind": kind,
            "selection": "random",
        })
    return drawn


# -----------------------------------------------------------------------------
# Rendering raw facts
# -----------------------------------------------------------------------------


def fmt_time(hhmm: int) -> str:
    """
    Format the game's hhmm integer clock as HH:MM.

    Args:
        hhmm: Game time such as 720 or 2510 (times past midnight exceed 2400).

    Returns:
        String such as "07:20" or "25:10".

    Why:
        The raw integer is easy to misread (720 vs 7:20). Values past 2400 are
        kept as the game reports them rather than wrapped.
    """
    return f"{hhmm // 100:02d}:{hhmm % 100:02d}"


def fmt_place(world: dict) -> str:
    """
    Format a location and tile position.

    Args:
        world: A world or state dict with "location" and "position".

    Returns:
        String such as "Farm (64,18)".

    Why:
        One compact form keeps the table columns narrow.
    """
    x, y = world["position"]
    return f"{world['location']} ({x},{y})"


def short_value(field: str, value) -> str:
    """
    Shorten one tile field value for display.

    Args:
        field: Tile field name such as "terrain" or "crop".
        value: Raw value from the trace.

    Returns:
        Short display string.

    Why:
        Terrain values carry a long .NET namespace and crops are nested dicts.
        Shortening them keeps rows readable without changing their meaning.
    """
    if value is None:
        return "none"
    if field == "terrain" and isinstance(value, str):
        return value.rsplit(".", 1)[-1]
    if field == "crop" and isinstance(value, dict):
        return f"seed {value.get('seed_id')}"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def describe_tile(tile) -> str:
    """
    Describe all listed fields of one tile.

    Args:
        tile: Tile dict from a world's "tiles" list, or None if not listed.

    Returns:
        String such as "terrain HoeDirt, crop seed 472, watered yes".

    Why:
        Used for the orientation block. A tile listed with no fields and a tile
        absent from the list are different facts, so they read differently.
    """
    if tile is None:
        return "(not in tile list)"
    parts = [f"{k} {short_value(k, v)}" for k, v in tile.items() if k != "position"]
    return ", ".join(parts) if parts else "(listed, no fields)"


def tiles_by_position(world: dict) -> dict:
    """
    Index a world's tile list by position.

    Args:
        world: World or state dict with an optional "tiles" list.

    Returns:
        Dict (x, y) -> tile dict.

    Why:
        Tile before/after comparison and neighbour lookup are both keyed by
        position.
    """
    return {tuple(t["position"]): t for t in world.get("tiles", [])}


def inventory_changes(before: dict, after: dict) -> list:
    """
    List per-slot inventory differences between two states.

    Args:
        before: World dict before the action.
        after: State dict after the action.

    Returns:
        List of strings such as "Parsnip Seeds 9→8" or
        "Watering Can water_left 19→18".

    Why:
        Quantities are the raw record of what an action consumed or gained.
    """
    changes = []
    before_slots = {item["slot"]: item for item in before.get("inventory", [])}
    after_slots = {item["slot"]: item for item in after.get("inventory", [])}
    for slot in sorted(set(before_slots) | set(after_slots)):
        old = before_slots.get(slot, {})
        new = after_slots.get(slot, {})
        if old.get("name") != new.get("name"):
            old_text = f"{old.get('name')} x{old.get('quantity')}" if old.get("name") else "(empty)"
            new_text = f"{new.get('name')} x{new.get('quantity')}" if new.get("name") else "(empty)"
            changes.append(f"slot {slot} {old_text}→{new_text}")
            continue
        if old.get("quantity") != new.get("quantity"):
            changes.append(f"{new.get('name')} {old.get('quantity')}→{new.get('quantity')}")
        if old.get("water_left") != new.get("water_left"):
            changes.append(f"{new.get('name')} water_left {old.get('water_left')}→{new.get('water_left')}")
    return changes


def tile_changes(before: dict, after: dict, effects: dict) -> list:
    """
    Describe the tiles the harness reported as changed.

    Args:
        before: World dict from the request (before the action).
        after: State dict from the observation (after the action).
        effects: The observation's sparse diff, possibly with "changed_tiles".

    Returns:
        List of strings such as "tile (64,19): terrain none→HoeDirt".

    Why:
        effects.changed_tiles names which tiles changed, but holds only the new
        tile. The before side comes from the request's tile list.
    """
    changed = effects.get("changed_tiles") or []
    before_tiles = tiles_by_position(before)
    after_tiles = tiles_by_position(after)
    lines = []
    for reported in changed:
        pos = tuple(reported["position"])
        old = before_tiles.get(pos)
        new = after_tiles.get(pos, reported)
        if old is None:
            lines.append(f"tile ({pos[0]},{pos[1]}): not in tile list before, now {describe_tile(new)}")
            continue
        diffs = [
            f"{field} {short_value(field, old.get(field))}→{short_value(field, new.get(field))}"
            for field in TILE_FIELDS
            if old.get(field) != new.get(field)
        ]
        if not diffs:
            # Only fields outside TILE_FIELDS changed (for example diggable).
            other = sorted(k for k in set(old) | set(new) if k != "position" and old.get(k) != new.get(k))
            diffs = [f"{k} {short_value(k, old.get(k))}→{short_value(k, new.get(k))}" for k in other]
        lines.append(f"tile ({pos[0]},{pos[1]}): " + ", ".join(diffs or ["fields unchanged"]))
    return lines


def observed_facts(before: dict, after, effects: dict, path_reply) -> str:
    """
    Build the raw observed-result cell for one turn.

    Args:
        before: World dict from the request.
        after: State dict after the action (observed or rejected), or None.
        effects: Sparse diff from the observation ({} for rejected turns).
        path_reply: The harness's raw movement reply string, or None.

    Returns:
        Semicolon-separated facts for the table cell.

    Why:
        The labeller must judge from raw state changes alone, so this reports
        what changed and nothing about whether the change was desirable.
    """
    if after is None:
        return "(no observation recorded)"
    facts = []
    if after["location"] != before["location"] or after["position"] != before["position"]:
        facts.append(f"now {fmt_place(after)}")
    else:
        facts.append("same position")
    if after.get("facing") != before.get("facing"):
        facts.append(f"facing {before.get('facing')}→{after.get('facing')}")
    else:
        facts.append(f"facing {after.get('facing')}")
    facts.extend(inventory_changes(before, after))
    if after.get("money") != before.get("money"):
        facts.append(f"money {before.get('money')}→{after.get('money')}")
    facts.extend(tile_changes(before, after, effects))
    old_menu = (before.get("menu") or {}).get("type")
    new_menu = (after.get("menu") or {}).get("type")
    if old_menu != new_menu:
        facts.append(f"menu {old_menu}→{new_menu}")
    if path_reply is not None:
        facts.append(f"path_reply {path_reply}")
    return "; ".join(facts)


def plan_text(turn_events: dict) -> str:
    """
    Find the plan text the model held at a turn.

    Args:
        turn_events: One entry of index_turns.

    Returns:
        The plan string ("" if none was written).

    Why:
        The dispatch carries the plan the model wrote alongside this action.
        Rejected turns have no dispatch, so the plan carried into the request
        is used. Older traces store a plain "note" string instead of a
        notebook, and the oldest put it at the input's top level.
    """
    for source in (turn_events.get("dispatch"), (turn_events.get("request") or {}).get("input")):
        if not source:
            continue
        notebook = source.get("notebook")
        if isinstance(notebook, dict) and "current_plan" in notebook:
            return notebook.get("current_plan") or ""
        if "note" in source:
            return source.get("note") or ""
    return ""


def cell(text: str) -> str:
    """
    Make text safe for a single markdown table cell.

    Args:
        text: Raw text.

    Returns:
        Text with pipes escaped and newlines flattened.

    Why:
        Model-written plans can contain pipes or newlines that would break the
        table layout.
    """
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def truncate(text: str, limit: int = PLAN_CHARS) -> str:
    """
    Shorten plan text to about `limit` characters.

    Args:
        text: Plan text.
        limit: Maximum length including the ellipsis.

    Returns:
        The text, cut with "..." if it was longer than limit.

    Why:
        Plans can run to several sentences. The opening usually states intent,
        which is what the labeller needs.
    """
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def fmt_action(turn_events: dict) -> str:
    """
    Format the action of a turn, or the rejection reason.

    Args:
        turn_events: One entry of index_turns.

    Returns:
        String such as "move dx=0 dy=-1" or "REJECTED: <reason>".

    Why:
        Rejected actions never reached the game. Showing the harness's reason
        verbatim keeps the row factual.
    """
    if "rejected" in turn_events:
        return f"REJECTED: {turn_events['rejected']['rejected']}"
    dispatch = turn_events.get("dispatch")
    if dispatch is None:
        return "(no action recorded)"
    args = dispatch.get("args") or {}
    # Strings print bare (direction=up). Lists and dicts print as JSON so
    # their structure stays visible.
    arg_text = " ".join(
        f"{k}={v if isinstance(v, (str, int, float)) else json.dumps(v)}" for k, v in args.items()
    )
    return f"{dispatch.get('action')} {arg_text}".strip()


def fmt_day(world: dict) -> str:
    """
    Format the calendar date of a world dict.

    Args:
        world: World or state dict with season, day and year.

    Returns:
        String such as "spring 1, year 1".

    Why:
        Segment headers need the date span, and segments can cross midnight.
    """
    return f"{world['season']} {world['day']}, year {world['year']}"


def describe_view(turns: dict, rows: list) -> str:
    """
    Summarize what the model was given to perceive during a segment.

    Args:
        turns: index_turns output for the segment's trace.
        rows: Turn numbers in the segment that have a request event.

    Returns:
        One markdown line naming the tile fields that appear in the text
        observation and how many turns included a screenshot or map image.

    Why:
        The protocol trial showed that a labeller cannot tell a model error
        from a perception gap without knowing what the model could see. For
        example, a tile listed with no fields may still be a wall, because no
        observation field marks walls.
    """
    fields = set()
    screenshots = maps = 0
    for t in rows:
        request = turns[t]["request"]
        for tile in request["input"]["world"].get("tiles", []):
            fields.update(k for k in tile if k != "position")
        # The trace stores image metadata (size, hash) under these keys when
        # an image was sent with the request.
        screenshots += "gameplay_image" in request
        maps += "map_image" in request
    field_text = ", ".join(sorted(fields)) if fields else "none (positions only)"
    return (
        f"Model's view: text tile list with fields {field_text}. "
        f"Screenshot on {screenshots} of {len(rows)} turns. "
        f"Map image on {maps} of {len(rows)} turns."
    )


def write_label_sheet(order: list) -> None:
    """
    Write the label sheet in packet order, keeping labels already entered.

    Args:
        order: Segment ids in presentation order.

    Returns:
        None. Writes LABELS_PATH.

    Why:
        Regenerating the packet must never erase the labeller's work. Rows are
        matched by segment id, and a sheet from an older column layout gains the
        new columns blank. A label for a segment id that is no longer in the
        selection stops the run, because silently dropping it would lose data.
    """
    existing = {}
    if LABELS_PATH.exists():
        with open(LABELS_PATH, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                # A note typed with unquoted commas spills into extra fields,
                # which DictReader collects under the key None. The note is the
                # last column, so the overflow belongs to it. Rejoining with ","
                # restores the text exactly, including any space after a comma.
                overflow = row.pop(None, None)
                if overflow:
                    row["note"] = ",".join([row.get("note") or ""] + overflow)
                existing[row["segment_id"]] = row
    orphans = [sid for sid, row in existing.items()
               if sid not in order and any((row.get(c) or "").strip() for c in LABEL_COLUMNS[1:])]
    if orphans:
        raise ValueError(f"labels exist for segments not in the selection: {orphans}")
    with open(LABELS_PATH, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(LABEL_COLUMNS)
        for segment_id in order:
            row = existing.get(segment_id, {})
            writer.writerow([segment_id] + [row.get(c) or "" for c in LABEL_COLUMNS[1:]])


def render_segment(segment: dict, turns: dict) -> list:
    """
    Render one segment as markdown lines.

    Args:
        segment: Segment dict with id, kind and turn range.
        turns: index_turns output for the segment's trace.

    Returns:
        List of markdown lines.

    Why:
        Each segment is self-contained so the labeller can judge it in
        isolation.
    """
    rows = [t for t in range(segment["first_turn"], segment["last_turn"] + 1) if t in turns]
    first_world = turns[rows[0]]["request"]["input"]["world"]
    last_events = turns[rows[-1]]
    last_state = (
        (last_events.get("observed") or {}).get("state")
        or (last_events.get("rejected") or {}).get("state")
        or last_events["request"]["input"]["world"]
    )
    start_text = f"{fmt_day(first_world)} {fmt_time(first_world['time'])}"
    if fmt_day(first_world) == fmt_day(last_state):
        span = f"{start_text} to {fmt_time(last_state['time'])}"
    else:
        span = f"{start_text} to {fmt_day(last_state)} {fmt_time(last_state['time'])}"
    kind_text = "free play" if segment["kind"] == "free_play" else "navigation"

    lines = [f"## {segment['id']} · {kind_text} · {span}", ""]
    lines.append(f"Turns {segment['first_turn']} to {segment['last_turn']}.")
    if segment["kind"] == "navigation":
        lines.append("")
        lines.append("Assigned goal: reach Pelican Town")
    lines.append("")

    # Orientation: the four neighbours of the farmer at the first turn.
    x, y = first_world["position"]
    neighbours = tiles_by_position(first_world)
    lines.append(f"Start: {fmt_place(first_world)}, facing {first_world.get('facing')}. Adjacent tiles:")
    lines.append("")
    for label, (dx, dy) in (("up", (0, -1)), ("down", (0, 1)), ("left", (-1, 0)), ("right", (1, 0))):
        nx, ny = x + dx, y + dy
        lines.append(f"- {label} ({nx},{ny}): {describe_tile(neighbours.get((nx, ny)))}")
    lines.append("")
    lines.append(describe_view(turns, rows))
    lines.append("")

    lines.append("| Turn | Time | Before | Action | Plan | Observed |")
    lines.append("|---|---|---|---|---|---|")
    previous_plan = None
    for t in rows:
        ev = turns[t]
        before = ev["request"]["input"]["world"]
        plan = plan_text(ev)
        # Plans repeat across many turns, so only show them when they change.
        if plan == previous_plan:
            plan_cell = "(same)"
        else:
            plan_cell = truncate(plan) if plan else "(empty)"
        previous_plan = plan
        if "rejected" in ev:
            after, effects, reply = ev["rejected"].get("state"), {}, None
        elif "observed" in ev:
            after = ev["observed"].get("state")
            effects = ev["observed"].get("effects") or {}
            reply = ev["observed"].get("path_reply")
        else:
            after, effects, reply = None, {}, None
        lines.append(
            "| " + " | ".join([
                str(t),
                fmt_time(before["time"]),
                cell(fmt_place(before)),
                cell(fmt_action(ev)),
                cell(plan_cell),
                cell(observed_facts(before, after, effects, reply)),
            ]) + " |"
        )
    lines.append("")
    return lines


INSTRUCTIONS = """# Execution labelling packet

Each section below is a short stretch of turns from a run in which a language model plays Stardew Valley through a harness. Each turn, the model chooses one action. The harness either sends it to the game or rejects it before it reaches the game.

## What to judge

Judge execution only. Given what the model appeared to be trying to do, did its actions carry that out effectively?

- For free play, the intent is the model's own written plan (the Plan column).
- For navigation, the intent is the assigned goal, reach Pelican Town. The Plan column shows how the model described its approach.

Exploring new ground can be good execution even when the route looks indirect. Moving or acting while nothing gets achieved is not. Do not let your label depend on whether the overall run later succeeded. You only see this stretch, and that is all you should judge.

Judge the actions, not the plan:

- Choosing a goal or writing a sensible plan earns no credit by itself. What counts is whether the actions carried the plan out.
- A wrong or even invented belief in the plan does not make a stretch bad by itself. Judge how the actions responded to what happened. Repeating an action that just failed, without changing approach, is poor execution whatever the plan said.
- Do not judge by the outcome inside the stretch either. Steady progress that has not yet reached its target can still be good.

Check the "Model's view" line before blaming the model. The text observation never marks walls, cliffs or fences as blocked, so a tile listed with no fields may still be impassable. Free-play runs see text only, plus the map image while the map is open. Navigation runs also see a screenshot each turn.

## How to record labels

Fill in `scoring/labels.csv`, one row per segment id:

- `label`: `good`, `bad` or `mixed`
- `confidence`: 1 (unsure), 2 (fairly sure) or 3 (sure)
- `cause`: for `bad` or `mixed`, what caused the poor part: `model` (it had the information and acted badly), `harness` (the interface hid or misreported what it needed), `both`, or `unclear`. Leave blank for `good`.
- `note`: optional, a few words on what drove the label, naming the turns (for example "repeated the failed move at 216 to 219")

## How to read a segment

- The header gives the segment id, the kind of run, and the in-game date and time span.
- "Start" lists the farmer's tile, facing, and the four adjacent tiles at the first turn, as the trace recorded them. "(listed, no fields)" means the model saw the tile with nothing reported about it.
- "Model's view" lists every tile field the model was shown during the stretch and how many turns came with a screenshot or map image.
- Turn: the harness's turn number.
- Time: in-game clock before the action.
- Before: location and tile position (x grows to the right, y grows downward) before the action.
- Action: the action and its arguments, or `REJECTED:` with the harness's reason. A rejected action did not reach the game.
- Plan: the model's current plan at that turn, cut to about 120 characters. "(same)" means unchanged from the row above.
- Observed: the raw state after the action. This shows the new location and position (or "same position"), facing, inventory quantity changes (before→after, including watering can `water_left`), money changes, changed tiles (before→after for terrain, object, crop, watered and debris), menu type changes, and the harness's `path_reply` for movement when present.

---
"""


def main() -> None:
    """
    Select segments and write segments.json, labels.csv and the packet.

    Args:
        None.

    Returns:
        None. Writes three files and prints a short summary.

    Why:
        One entry point regenerates every output from the traces on disk, so
        the selection and the packet cannot drift apart.
    """
    cache = {}
    free_play_pool, navigation_pool, skipped = discover_pools()
    skipped.insert(0, {"trace": next(iter(INCOMPATIBLE)), "reason": "old incompatible schema"})

    segments = resolve_named(cache)
    rng = random.Random(SEED)
    segments += draw_random(rng, free_play_pool, N_RANDOM_FREE_PLAY, segments, cache)
    segments += draw_random(rng, navigation_pool, N_RANDOM_NAVIGATION, segments, cache)

    for number, segment in enumerate(segments, start=1):
        segment["id"] = f"S{number:02d}"
        segment["sha256"] = sha256_of(segment["trace"])
        acted = set(acted_turns(load_cached(cache, segment["trace"])[1]))
        length = len([t for t in range(segment["first_turn"], segment["last_turn"] + 1) if t in acted])
        if length < MIN_LENGTH:
            raise ValueError(f"{segment['id']} has only {length} acted turns")

    # A fresh generator with the same seed, so the shuffle does not depend on
    # how many draws the selection consumed.
    order = [seg["id"] for seg in segments]
    random.Random(SEED).shuffle(order)

    key_order = ["id", "trace", "sha256", "first_turn", "last_turn", "kind", "selection", "range_rule"]
    document = {
        "seed": SEED,
        "rule": RULE_TEXT,
        "presentation_order": order,
        "pools": {"free_play": free_play_pool, "navigation": navigation_pool},
        "skipped": skipped,
        "segments": [{k: seg[k] for k in key_order if k in seg} for seg in segments],
    }
    SEGMENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SEGMENTS_PATH.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    write_label_sheet(order)

    by_id = {seg["id"]: seg for seg in segments}
    lines = [INSTRUCTIONS]
    for segment_id in order:
        segment = by_id[segment_id]
        lines.extend(render_segment(segment, load_cached(cache, segment["trace"])[1]))
    PACKET_PATH.parent.mkdir(parents=True, exist_ok=True)
    PACKET_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"wrote {len(segments)} segments")
    print(f"  {SEGMENTS_PATH.relative_to(REPO)}")
    print(f"  {LABELS_PATH.relative_to(REPO)}")
    print(f"  {PACKET_PATH.relative_to(REPO)}")


if __name__ == "__main__":
    main()
