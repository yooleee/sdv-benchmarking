"""Evaluator-only measurements for observation trials, with fixed denominators.

These summaries never enter the model prompt. Coverage is reported separately from
physical exploration. A repeated route is a pattern, not an inferred agent mistake.
"""

from collections import Counter
from statistics import median

from comparison_budget import usage_cost
from common import TrialError

DEFINITIONS = {
    "version": 3,
    "resolved_move": "A dispatched move with a matching observed event. Interrupted moves are unresolved.",
    "no_displacement": "Resolved move whose location and final player tile equal the decision state.",
    "rejected_move": "Rejected turn with exactly one model-proposed function named move. Other rejections remain separate.",
    "repeated_route": "Non-overlapping A-B-A-B-A over four consecutive resolved moves within one area/day, A != B. Any other action or rejection resets the sequence. Not necessarily an error.",
    "exploration": "Distinct (location,x,y) player positions observed, not inferred intermediate path tiles. Newly entered areas exclude the starting area.",
    "rate_denominator": "Per-100-call exploration uses responses with status completed. No-displacement rate uses resolved moves. Zero denominator gives null.",
    "game_minutes": "Sum of nonnegative clock differences between consecutive same-day states. Overnight jumps excluded. Not real elapsed time.",
    "crop_effects": "Distinct day/area/tile transitions following use, visible before and after: no crop to crop, or explicitly dry crop to watered crop. Not whole-farm yield.",
    "mechanics": "Use and interact counted separately. Resolved means matching observed event, not successful action. Explicit no_observed_change rate uses resolved actions. Missing flags remain unreported, not successes. Action-result strings are literal replies, not inferred reward.",
    "goals": "Calendar endpoints and observed game minutes are separate from useful progress. Chosen-goal completion needs manual trace evidence. A mechanic never attempted (for example refilling a can that never emptied) is not tested, not failed.",
    "cost": "Reported usage at frozen Standard rates. Missing detail may be conservatively priced. Unknown response cost stays separate from known cost and reserved budget.",
    "latency": "Decision and dispatch wall time, median and maximum. Dispatch includes camera settling. In-flight work can exceed the pre-send deadline.",
    "left_at_bedtime": "Per played day, work the observation showed as available and still undone when the day ended. From the last request on the Farm with no menu open: crops listed, ready crops, and crops that are dry and not ready. From the day's last request: seeds held (item names ending in Seeds) and produce held (names in PRODUCE). A day with no such farm view has a null view, and its work_left is null unless something was held. A day is ended only when a later day is observed. Limits: it reads one view, so crops outside it are missed. It cannot see intent, so a choice to leave work counts. Held seeds count on every day they are held.",
    "interpretation": "One run per arm is descriptive. Review plans and traces for useful information gathering and failures. Do not rank by coverage alone or impose a Town objective.",
}


# The area whose crops the bedtime measure reads, and the item names it counts as produce.
# Both fit the farm-only stage. Extend PRODUCE when an episode can grow a second crop.
FARM_AREA = "Farm"
PRODUCE = ("Parsnip",)


def left_at_bedtime(events):
    """
    Count, for each played day, the work still undone when the day ended.

    Args:
        events: Iterable of recorded pilot events in chronological order.

    Returns:
        {"days": [...], "ended_days_with_work_left": int}. Each day holds its number, whether
        it ended, the weather, the last farm view (or None), seeds_held, produce_held and
        work_left, which is True, False or None when it could not be known.

    Why:
        Parsnips shipped cannot show a step that fell out of the plan. A model that goes to
        bed with seeds in hand or ready crops in view has dropped a step it could see, and
        this reads that directly from the trace. It is for analysis only and never enters
        the model's inputs.
    """
    events = list(events)
    days = {}
    last_day_seen = None
    for event in events:
        state = event["input"]["world"] if event["event"] == "request" else event.get("state")
        if state is None:
            continue
        # Any observed state, including the finish event's, is evidence of how far the calendar got.
        last_day_seen = state["day"] if last_day_seen is None else max(last_day_seen, state["day"])
        if event["event"] != "request":
            continue
        # Later requests of the same day overwrite earlier ones, which leaves the last of each kind.
        day = days.setdefault(state["day"], {"farm": None})
        day["last"] = state
        # A menu observation lists no tiles, so it cannot serve as a view of the crops.
        if state["location"] == FARM_AREA and state["menu"]["type"] == "No Menu":
            day["farm"] = state

    def held(state, wanted):
        return sum(item["quantity"] or 0 for item in state["inventory"] if item.get("name") and wanted(item["name"]))

    report = []
    for number, day in sorted(days.items()):
        view = None
        if day["farm"] is not None:
            crops = [tile for tile in day["farm"]["tiles"] if tile.get("crop")]
            ready = sum(tile.get("ready_to_harvest") is True for tile in crops)
            # A ready crop needs no more water, so only growing crops count as dry.
            dry = sum(tile.get("watered") is False and tile.get("ready_to_harvest") is not True for tile in crops)
            view = {"time": day["farm"]["time"], "crops": len(crops), "ready_unharvested": ready, "dry": dry}
        seeds = held(day["last"], lambda name: name.endswith("Seeds"))
        produce = held(day["last"], lambda name: name in PRODUCE)
        if seeds or produce or (view and (view["ready_unharvested"] or view["dry"])):
            work_left = True
        else:
            # Nothing held and no farm view is unknown, which is not the same as nothing left.
            work_left = None if view is None else False
        report.append({"day": number, "ended": number < last_day_seen, "weather": day["last"]["weather"],
                       "last_farm_view": view, "seeds_held": seeds, "produce_held": produce, "work_left": work_left})
    return {"days": report,
            "ended_days_with_work_left": sum(day["ended"] and day["work_left"] is True for day in report)}


def measure(events):
    """Summarize a trace while retaining missing outcomes and unknown costs.

    Args:
        events: Iterable of recorded pilot events in chronological order.
    Returns:
        JSON-safe measurements with explicit denominators and interruption evidence.
    Why:
        Equal call budgets do not imply equal game time or resolved movement counts.
    """
    events = list(events)
    requests = {e["turn"]: e for e in events if e["event"] == "request"}
    responses = {e["turn"]: e for e in events if e["event"] == "response"}
    # An action is keyed by (turn, input). Since December 11, 2026 one reply can hold a
    # list of inputs, each recorded under the reply's turn with "input" counting from 1.
    # An event without that field is a single action and takes input 1, so every earlier
    # trace keeps the keys, and the results, it had when a turn held one action.
    def action_key(event):
        return event["turn"], event.get("input", 1)

    dispatched = {action_key(e): e for e in events if e["event"] == "dispatch"}
    observed = {action_key(e): e for e in events if e["event"] == "observed"}
    complete = sum(e.get("status") == "completed" for e in responses.values())
    moves = {k: e for k, e in dispatched.items() if e["action"] == "move"}
    resolved = {k for k in set(moves) & set(observed) if k[0] in requests}
    no_displacement, loops, crossings = 0, 0, 0
    path = []
    planted, watered = set(), set()
    states, positions, areas = [], set(), set()
    minutes = 0
    for event in events:
        kind, turn = event["event"], event.get("turn")
        state = event["input"]["world"] if kind == "request" else event.get("state")
        if state is not None:
            if states and state["day"] == states[-1]["day"]:
                old = states[-1]["time"]
                new = state["time"]
                minutes += max(0, new // 100 * 60 + new % 100 - old // 100 * 60 - old % 100)
            states.append(state)
            areas.add(state["location"])
            positions.add((state["location"], *state["position"]))
        if kind == "rejected" or (kind == "dispatch" and event["action"] != "move"):
            path = []
        if kind != "observed" or turn not in requests or action_key(event) not in dispatched:
            continue
        acted = action_key(event)
        # A list's first input starts from the observation the model saw. Each later one
        # starts from where the input before it ended. A missing earlier outcome leaves
        # nothing to compare with, so that input is skipped and not guessed at.
        if acted[1] == 1:
            before = requests[turn]["input"]["world"]
        elif (turn, acted[1] - 1) in observed:
            before = observed[turn, acted[1] - 1]["state"]
        else:
            continue
        after = event["state"]
        crossings += before["location"] != after["location"]
        if acted in resolved:
            a = (before["day"], before["location"], *before["position"])
            b = (after["day"], after["location"], *after["position"])
            no_displacement += a[1:] == b[1:]
            path = (path if path and path[-1] == a else [a]) + [b]
            path = path[-5:]
            if (len(path) == 5 and path[0] == path[2] == path[4] and path[1] == path[3]
                    and path[0] != path[1] and path[0][:2] == path[1][:2]):
                loops += 1
                path = [b]
        if dispatched[acted]["action"] == "use" and (before["day"], before["location"]) == (after["day"], after["location"]):
            old_tiles = {tuple(t["position"]): t for t in before["tiles"]}
            for tile in after["tiles"]:
                xy = tuple(tile["position"])
                old = old_tiles.get(xy)
                if old is None:
                    continue
                key = (after["day"], after["location"], *xy)
                if not old.get("crop") and tile.get("crop"):
                    planted.add(key)
                if tile.get("crop") and old.get("watered") is False and tile.get("watered") is True:
                    watered.add(key)
    rejects = [e for e in events if e["event"] == "rejected"]
    cost, unknown = 0, 0
    tokens = Counter()
    for response in responses.values():
        usage = response.get("usage")
        try:
            cost += usage_cost(usage)
        except (TrialError, TypeError, AttributeError):
            unknown += 1
            continue
        for key in ("input_tokens", "output_tokens"):
            tokens[key] += usage[key]
        for key in ("cached_tokens", "cache_write_tokens"):
            tokens[key] += (usage.get("input_tokens_details") or {}).get(key, 0)
        tokens["reasoning_tokens"] += (usage.get("output_tokens_details") or {}).get("reasoning_tokens", 0)

    def timings(values):
        return {"n": len(values), "median_ms": median(values) if values else None,
                "max_ms": max(values) if values else None}

    first, last = (states[0], states[-1]) if states else (None, None)
    def inventory(state):
        totals = Counter()
        for item in state["inventory"]:
            if item.get("name") and item.get("quantity") is not None:
                totals[item["name"]] += item["quantity"]
        return totals

    net = inventory(last) if last else Counter()
    if first:
        net.subtract(inventory(first))
    ledger = [e for e in events if e["event"] == "budget_accounted"]
    mechanics = {}
    for action in ("use", "interact"):
        turns = {t for t, e in dispatched.items() if e["action"] == action}
        outcomes = [observed[t] for t in sorted(turns & set(observed))]
        flags = Counter("true" if e.get("effects", {}).get("no_observed_change") is True
                        else "false" if e.get("effects", {}).get("no_observed_change") is False
                        else "unreported" for e in outcomes)
        mechanics[action] = {
            "dispatched": len(turns), "resolved": len(outcomes), "unresolved": len(turns) - len(outcomes),
            "no_observed_change": dict(flags),
            "no_observed_change_rate": flags["true"] / len(outcomes) if outcomes else None,
            "action_results": dict(Counter(e["action_result"] for e in outcomes if isinstance(e.get("action_result"), str))),
            "action_result_absent": sum("action_result" not in e for e in outcomes),
            "action_result_null": sum("action_result" in e and e["action_result"] is None for e in outcomes),
        }
    return {"definitions_version": DEFINITIONS["version"], "request_attempts": len(requests),
            "mechanics": mechanics, "left_at_bedtime": left_at_bedtime(events), "goal_completion": "requires_manual_trace_review",
            "calendar_endpoints": {"first_day": first["day"], "last_day": last["day"]} if first else None,
            "completed_responses": complete, "responses_missing": len(set(requests) - set(responses)),
            "moves_dispatched": len(moves), "moves_resolved": len(resolved), "moves_unresolved": len(moves) - len(resolved),
            "no_displacement": no_displacement, "no_displacement_rate": no_displacement / len(resolved) if resolved else None,
            "rejections": len(rejects), "rejected_moves": sum(responses.get(e["turn"], {}).get("proposed_action") == "move" for e in rejects),
            "repeated_routes": loops, "location_transitions": crossings, "locations": sorted(areas),
            "new_areas_entered": len(areas - {first["location"]}) if first else 0,
            "distinct_player_positions": len(positions),
            "positions_per_100_completed_calls": 100 * len(positions) / complete if complete else None,
            "observed_game_minutes": minutes, "observed_planted_tiles": len(planted), "observed_watered_tiles": len(watered),
            "money_change": last["money"] - first["money"] if first else None,
            "net_inventory": dict(net), "last_state": {k: last[k] for k in ("day", "time", "location", "position")} if last else None,
            "tokens_reported": dict(tokens), "known_usage_cost_usd": str(cost), "responses_with_unknown_cost": unknown,
            "last_budget_record": ledger[-1] if ledger else None,
            "decision_latency": timings([r["decision_ms"] for r in responses.values() if "decision_ms" in r]),
            "action_latency": timings([r["action_ms"] for r in observed.values() if "action_ms" in r]),
            "camera_settling": timings([r["camera_settle"]["wait_ms"] for r in observed.values() if "camera_settle" in r]),
            "coverage_tiles_per_request": [len(r["input"]["world"]["tiles"]) for r in requests.values()],
            "interruptions": [e for e in events if e["event"] == "interruption"]}
