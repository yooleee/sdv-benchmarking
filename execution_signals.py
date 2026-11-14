# =============================================================================
# execution_signals.py
# -----------------------------------------------------------------------------
# Responsible for: Computing per-turn signals of execution quality (rejections,
#                  stalled moves, tool uses with no effect, retries after a
#                  failure, quick area returns, newly seen tiles, navigation
#                  progress) from one pilot JSONL trace, offline.
# Role in project: An evaluator-side reader of runs/ traces. It never talks to
#                  the game or a model. Its per-turn records and segment
#                  summaries are meant to be compared later with human labels.
#                  Tile memory reuses exploration_map.ExplorationMap and
#                  navigation distance reuses navigation_score.TownRoute.
# Assumptions: Traces follow the pilot schema, where each decision is a
#              request (input.world) followed by either dispatch + observed or
#              rejected. Rejected turns carry no dispatch, so the attempted
#              action is unknown. Traces whose requests lack input.world (the
#              oldest schema) are refused with ValueError.
# =============================================================================
"""Compute per-turn execution signals from a pilot trace and summarize a turn range."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

from exploration_map import OFFSETS, ExplorationMap
from navigation_score import TownRoute, node

# Quick-return window: A->B->A within this many decisions counts as a return.
DEFAULT_RETURN_WINDOW = 3


@dataclass
class TurnSignals:
    """Execution signals for one decision turn.

    None means "not applicable or not determinable", which is kept distinct from
    False ("checked and did not happen"). For example, move_unchanged is None on
    a use turn, and repeat_after_failure is None when the earlier action is unknown.
    """
    turn: int
    outcome: str                      # "observed", "rejected" or "unresolved" (no outcome logged)
    action: str | None                # None when rejected: rejections record no dispatch
    args: dict | None
    location: str                     # pre-action area, from request.input.world
    position: tuple                   # pre-action tile
    rejected: bool
    move_unchanged: bool | None       # only for observed moves
    tool_no_effect: bool | None       # only for observed uses
    target: tuple | None              # use target tile = position + direction offset
    repeat_after_failure: bool | None
    area_return: bool | None          # None for unresolved turns
    new_tiles_seen: int
    nav_progress: int | None          # only for observed moves with a snapshot


def load_events(path):
    """
    Read a JSONL trace into a list of decoded events.

    Args:
        path: Path (or str) of a pilot trace.

    Returns:
        List of event dicts in file order.

    Why:
        A list lets turn_signals make one pass and lets callers reuse the events.
    """
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _items(inventory):
    """
    Reduce an inventory to (slot, name, quantity) tuples, dropping water_left.

    Args:
        inventory: List of slot dicts from a world state.

    Returns:
        Set of (slot, name, quantity) tuples.

    Why:
        A watering can loses water on every swing, even at a dry or blocked tile,
        so its level alone must not count as an effect. Refills are checked separately.
    """
    return {(item.get("slot"), item.get("name"), item.get("quantity")) for item in inventory}


def _water(inventory):
    """
    Return the total water_left across watering cans in an inventory.

    Args:
        inventory: List of slot dicts from a world state.

    Returns:
        Sum of water_left values (0 when none is reported).

    Why:
        A rise in water means the can was refilled, which is a real effect of use.
    """
    return sum(item.get("water_left") or 0 for item in inventory)


def _tool_no_effect(before, event, memory_changes):
    """
    Decide whether a dispatched use produced no observable effect.

    Args:
        before: Pre-action world from the request.
        event: The observed event for this turn.
        memory_changes: Changed known tiles returned by ExplorationMap.observe
            for the observed state, used only when the event has no effects.

    Returns:
        True when no tile changed, no inventory quantity changed, water was not
        refilled and money did not change. False otherwise.

    Why:
        Energy and facing change on every swing, so they are deliberately ignored.
        effects.changed_tiles is the pilot's own diff. It is absent when no tile
        changed. An observation without any effects field falls back to the
        exploration memory's diff, limited to tiles listed in the pre-action world
        of the same area, which matches what pilot.changes would have compared.
        pilot.changes itself is not called because it needs every state field.
    """
    after = event["state"]
    if "effects" in event:
        tiles_changed = bool(event["effects"].get("changed_tiles"))
    else:
        listed = {tuple(tile["position"]) for tile in before["tiles"]}
        tiles_changed = before["location"] == after["location"] and any(
            change["position"] in listed for change in memory_changes)
    inventory_changed = _items(before["inventory"]) != _items(after["inventory"])
    refilled = _water(after["inventory"]) > _water(before["inventory"])
    money_changed = before.get("money") != after.get("money")
    return not (tiles_changed or inventory_changed or refilled or money_changed)


def _failed(record):
    """
    Report whether a decision is known to have failed, or None if unknown.

    Args:
        record: A TurnSignals record.

    Returns:
        True for a rejection, stalled move or no-effect use. None for an
        unresolved turn. False otherwise.

    Why:
        repeat_after_failure needs a three-way answer, because an unresolved turn
        may or may not have failed.
    """
    if record.outcome == "unresolved":
        return None
    return bool(record.rejected or record.move_unchanged or record.tool_no_effect)


def _repeat_after_failure(previous, current):
    """
    Decide whether current repeats the exact command of a failed previous decision.

    Args:
        previous: Preceding TurnSignals record, or None on the first turn.
        current: This turn's record.

    Returns:
        True or False when determinable. None when either command is unknown
        (a rejection records no action) or the previous outcome is unknown.

    Why:
        Retrying a command that just failed is a distinct execution error from
        the first failure. "Unknown" is not reported as "no repeat".
    """
    if previous is None:
        return False
    failed = _failed(previous)
    if failed is False:
        return False
    if failed is None or previous.action is None or current.action is None:
        return None
    return (previous.action, previous.args) == (current.action, current.args)


def turn_signals(events, snapshot=None, k=DEFAULT_RETURN_WINDOW):
    """
    Compute execution signals for every decision turn of one trace.

    Args:
        events: Iterable of decoded events from a single trace, in file order.
        snapshot: Optional path to a navigation snapshot JSON for nav_progress.
        k: Quick-return window in resolved decisions.

    Returns:
        List of TurnSignals in turn order.

    Raises:
        ValueError: for a request without input.world, a trace with no requests,
        or a dispatch or outcome that does not match the open request.

    Why:
        One forward pass replays tile memory from the start of the trace, the
        same order pilot.py uses, so new_tiles_seen in any segment reflects the
        full history before it.
    """
    route = None
    if snapshot is not None:
        route = TownRoute(json.loads(Path(snapshot).read_text(encoding="utf-8"))["maps"])
    memory = ExplorationMap()
    records = []
    # One entry per resolved decision: (area before, area after). Rejections count too.
    areas = []
    pending = None  # (turn, before world, action, args, tiles known at request time)

    def known_tiles():
        """
        Count tiles in episode memory across all areas.

        Args:
            None.

        Returns:
            Total number of (area, position) tiles observed so far.

        Why:
            Memory only ever adds tiles, so a count difference is the number of first sightings.
        """
        return sum(len(area.tiles) for area in memory.areas.values())

    def close(outcome, event=None):
        """
        Turn the open request into a TurnSignals record.

        Args:
            outcome: "observed", "rejected" or "unresolved".
            event: The observed or rejected event, or None when unresolved.

        Returns:
            None. Appends to records and areas.

        Why:
            All three outcomes share one constructor so their fields stay consistent.
        """
        turn, before, action, args, tiles_at_request = pending
        after = event["state"] if event is not None else None
        memory_changes = memory.observe(after, turn) if after is not None else []
        is_move = outcome == "observed" and action == "move"
        is_use = outcome == "observed" and action == "use"
        target = None
        if action == "use":
            dx, dy = OFFSETS[args["direction"]]
            target = (before["position"][0] + dx, before["position"][1] + dy)
        progress = None
        if is_move and route is not None:
            # Same guard as navigation_score.score: an overnight warp is not navigation.
            same_date = all(before.get(key) == after.get(key) for key in ("year", "season", "day"))
            if same_date:
                progress = route.progress(node(before), node(after))
        area_return = None
        if after is not None:
            here, there = before["location"], after["location"]
            # A return happens on a crossing into an area that some decision in the
            # last k (not counting this one) left.
            area_return = here != there and any(
                left == there and arrived != there for left, arrived in areas[-k:])
            areas.append((here, there))
        record = TurnSignals(
            turn=turn, outcome=outcome, action=action, args=args,
            location=before["location"], position=tuple(before["position"]),
            rejected=outcome == "rejected",
            move_unchanged=(node(after) == node(before)) if is_move else None,
            tool_no_effect=_tool_no_effect(before, event, memory_changes) if is_use else None,
            target=target, repeat_after_failure=None, area_return=area_return,
            new_tiles_seen=known_tiles() - tiles_at_request, nav_progress=progress)
        record.repeat_after_failure = _repeat_after_failure(records[-1] if records else None, record)
        records.append(record)

    for event in events:
        kind = event.get("event")
        turn = event.get("turn")
        if kind == "initial":
            memory.observe(event["state"], 0)
        elif kind == "request":
            if pending is not None:
                close("unresolved")
            world = event.get("input", {}).get("world")
            if world is None:
                raise ValueError(f"Turn {turn} request has no input.world; this trace schema is unsupported.")
            # Count before observing so first sightings in the request world are credited to this turn.
            tiles_at_request = known_tiles()
            memory.observe(world, turn)
            pending = (turn, world, None, None, tiles_at_request)
        elif kind == "dispatch":
            if pending is None or pending[0] != turn:
                raise ValueError(f"Dispatch on turn {turn} has no matching request.")
            pending = (*pending[:2], event["action"], event["args"], pending[4])
        elif kind in ("observed", "rejected"):
            if pending is None or pending[0] != turn or (kind == "observed" and pending[2] is None):
                raise ValueError(f"Outcome on turn {turn} has no matching decision.")
            close(kind, event)
            pending = None
    if pending is not None:
        close("unresolved")
    if not records:
        raise ValueError("Trace has no request events; it is not a pilot decision trace.")
    return records


def _rate(count, total):
    """
    Divide count by total, or return None when total is zero.

    Args:
        count: Numerator.
        total: Denominator.

    Returns:
        count / total as float, or None.

    Why:
        A rate over zero moves or uses is undefined, not 0.
    """
    return count / total if total else None


def segment_summary(records, first_turn, last_turn):
    """
    Aggregate signals over turns first_turn..last_turn inclusive.

    Args:
        records: Output of turn_signals for the whole trace.
        first_turn: First turn of the segment.
        last_turn: Last turn of the segment.

    Returns:
        Dict of counts and rates. decisions counts resolved turns (observed or
        rejected). Rates use their own denominators: observed moves for
        move_unchanged_rate and observed uses for tool_no_effect_rate.
        nav_progress is None when no move in the segment was scored.

    Why:
        Callers pass records from the full trace so history-dependent signals
        (new tiles, area returns, repeats) keep their earlier context.
    """
    segment = [r for r in records if first_turn <= r.turn <= last_turn]
    resolved = [r for r in segment if r.outcome != "unresolved"]
    moves = [r for r in segment if r.move_unchanged is not None]
    uses = [r for r in segment if r.tool_no_effect is not None]
    scored = [r.nav_progress for r in segment if r.nav_progress is not None]
    rejected = sum(r.rejected for r in segment)
    stalls = sum(r.move_unchanged for r in moves)
    no_effect = sum(r.tool_no_effect for r in uses)
    new_tiles = sum(r.new_tiles_seen for r in segment)
    return {
        "first_turn": first_turn, "last_turn": last_turn,
        "decisions": len(resolved),
        "unresolved": len(segment) - len(resolved),
        "rejected": rejected, "rejected_rate": _rate(rejected, len(resolved)),
        "moves": len(moves), "move_unchanged": stalls, "move_unchanged_rate": _rate(stalls, len(moves)),
        "uses": len(uses), "tool_no_effect": no_effect, "tool_no_effect_rate": _rate(no_effect, len(uses)),
        "repeat_after_failure": sum(r.repeat_after_failure is True for r in segment),
        "repeat_after_failure_unknown": sum(r.repeat_after_failure is None for r in segment),
        "area_returns": sum(r.area_return is True for r in segment),
        "new_tiles_seen": new_tiles, "new_tiles_per_decision": _rate(new_tiles, len(resolved)),
        "scored_moves": len(scored), "nav_progress": sum(scored) if scored else None,
    }


def main(argv=None):
    """
    Print the whole-trace summary for one trace.

    Args:
        argv: Optional argument list; defaults to sys.argv.

    Returns:
        None. Writes to stdout.

    Why:
        Lets any run be scored from the shell without writing Python.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--snapshot", type=Path, help="Navigation snapshot JSON for nav_progress")
    parser.add_argument("--json", action="store_true", help="Print the summary as JSON")
    args = parser.parse_args(argv)
    records = turn_signals(load_events(args.trace), snapshot=args.snapshot)
    summary = segment_summary(records, records[0].turn, records[-1].turn)
    if args.json:
        print(json.dumps(summary))
        return
    for key, value in summary.items():
        print(f"{key}: {round(value, 4) if isinstance(value, float) else value}")


if __name__ == "__main__":
    main()
