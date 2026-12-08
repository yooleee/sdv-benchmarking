# =============================================================================
# self_chosen_play.py
# -----------------------------------------------------------------------------
# Responsible for: The self-chosen-play measure of roadmap step 1. This file
#                  names each recorded action by what it was aimed at, then
#                  computes the measure's three parts: what follows the task
#                  each day, how much episodes differ, and whether actions
#                  outside the farming loop did anything.
# Role in project: Evaluator side only. It reads episode.jsonl traces after an
#                  episode has ended. Nothing here is shown to the model or
#                  read by the runner.
# Assumptions: A trace records, for each action, the state before it and the
#              effects the runner observed. For a use or an interaction the
#              effects hold "target", whose facts are the aimed tile's facts
#              from before the action (pilot.describe_target).
#              The rules follow the November 30 write-up in PROGRESS.md. The
#              script that produced that write-up was not kept, so this is a
#              rebuild from prose and not a copy.
# =============================================================================
import argparse
import itertools
import json
import statistics
from pathlib import Path
from typing import NamedTuple, Optional

# Evaluator-side constant, shared with the bedtime measure so that "produce" means
# the same thing in both.
from comparison_metrics import PRODUCE

CLEARING_TOOLS = ("Axe", "Pickaxe", "Scythe")

# Group of every name. "loop" is the farming loop, which the measure treats as the task.
# "setup" is the gift box, by the owner's decision of November 30. "other" holds the
# mechanics the eight actions leave open besides the loop. "none" is not a mechanic.
# "stray" holds actions outside the loop that are not one of those mechanics: a wait, an
# item that is not a tool used on a tile, and an interaction with nothing or with a thing
# no rule covers. The write-up does not state their place. Counting them outside the loop
# and not as mechanics is what reproduces the published counts.
GROUPS = {
    "tilling": "loop",
    "planting": "loop",
    "watering": "loop",
    "refilling": "loop",
    "harvesting": "loop",
    "shipping": "loop",
    "gift box": "setup",
    "clearing": "other",
    "mail": "other",
    "television": "other",
    "furniture": "other",
    "map": "other",
    "move": "none",
    "item selection": "none",
    "door": "none",
    "bed": "none",
    "menu": "none",
    "rejected": "none",
    "wait": "stray",
    "item use": "stray",
    "empty interaction": "stray",
    "other interaction": "stray",
}
NAMES = tuple(GROUPS)
# The runner refused these before the game saw them. Traces before December 7 do not
# record what was proposed, so a rejected action has one name whatever it was.
REJECTED = "rejected"

# Actions whose name does not depend on the state or the effects.
FIXED_NAMES = {
    "move": "move",
    "choose_item": "item selection",
    "wait": "wait",
    "open_map": "map",
    "choose_option": "menu",
    "close_menu": "menu",
}


class Named(NamedTuple):
    """One action's name and what it was aimed at.

    Why:
        The name says which mechanic was tried. The aim is kept beside it so that one
        name, such as clearing, can later be split by target without a second naming.
    """
    name: str
    aimed_at: Optional[str]


def held_item(before):
    """
    Return the name of the item selected before an action.

    Args:
        before: dict, the state the action was taken from, with "inventory" (a list
            of {slot, name, quantity}) and "selected_slot".

    Returns:
        The item's name as a str, or None when the selected slot is empty.

    Why:
        A use does different things with different items, and the trace records the
        item only as a slot number plus the inventory.
    """
    for item in before["inventory"]:
        if item["slot"] == before["selected_slot"]:
            return item["name"]
    return None


def produce_count(inventory):
    """
    Count the produce items in an inventory.

    Args:
        inventory: list of {slot, name, quantity}. An empty slot has a null quantity.

    Returns:
        int, the total quantity over all stacks of produce.

    Why:
        Builds before November 25 do not label a ripe crop. There the only sign that
        a swing harvested is that the produce count went up.
    """
    return sum(item["quantity"] or 0 for item in inventory if item["name"] in PRODUCE)


def gained_produce(before, effects):
    """
    Say whether an action left more produce in the inventory than before it.

    Args:
        before: dict, the state the action was taken from.
        effects: dict, the runner's record of what the action changed. It holds
            "inventory" only when the inventory changed.

    Returns:
        bool.

    Why:
        This is the one outcome the naming reads. A harvest cannot always be told
        from the aim: older builds do not label a ripe crop, and the game sometimes
        picks the crop beside the aimed tile.
    """
    return ("inventory" in effects
            and produce_count(effects["inventory"]) > produce_count(before["inventory"]))


def aim(facts):
    """
    Describe the tile an action was aimed at with its most specific label.

    Args:
        facts: dict of the tile's facts before the action, or None when the tile was
            not among the listed tiles.

    Returns:
        A short str. Large debris gives its kind, a tree its stage, an object,
        furniture or building its name, a crop "crop", other terrain its class name,
        water "water", a dropped item its name, and a tile with none of these "ground".

    Why:
        A tile can carry several labels at once (tilled soil with a crop on it). The
        order below puts the thing a player would say they aimed at first.
    """
    facts = facts or {}
    if facts.get("clump"):
        return facts["clump"]
    if facts.get("tree"):
        return f"tree {facts['tree']}"
    for label in ("object", "furniture", "building", "door"):
        if facts.get(label):
            return facts[label]
    if facts.get("crop"):
        return "crop"
    if facts.get("terrain"):
        # The mod sends the full class name, such as StardewValley.TerrainFeatures.Tree.
        return facts["terrain"].split(".")[-1]
    if facts.get("water"):
        return "water"
    if facts.get("debris"):
        return str(facts["debris"])
    return "ground"


def name_use(before, effects):
    """
    Name a use by the item held and, for a harvest, by the tile and the outcome.

    Args:
        before: dict, the state the use was taken from.
        effects: dict, the runner's record of what the use changed, with "target".

    Returns:
        One of harvesting, tilling, planting, watering, refilling, clearing, item use.

    Why:
        The name records what was tried. A can aimed at bare ground is still a try at
        watering. The harvest is the one exception that reads the outcome, because
        the game harvests a ripe crop under any tool.
    """
    facts = effects["target"]["facts"] or {}
    if facts.get("ready_to_harvest") or gained_produce(before, effects):
        return "harvesting"
    held = held_item(before)
    if held == "Hoe":
        return "tilling"
    if held == "Watering Can":
        return "refilling" if facts.get("water") else "watering"
    if held in CLEARING_TOOLS:
        return "clearing"
    if held and held.endswith("Seeds"):
        return "planting"
    return "item use"


def name_interact(before, effects):
    """
    Name an interaction by the tile it was aimed at.

    Args:
        before: dict, the state the interaction was taken from.
        effects: dict, the runner's record of what the interaction changed, with
            "target".

    Returns:
        One of harvesting, shipping, door, gift box, mail, television, bed,
        furniture, empty interaction, other interaction.

    Why:
        An interaction has no tool, so the tile alone says which mechanic was tried.
        Tilled soil with no crop counts as a harvest that failed, as the November 30
        write-up states. An interaction that gained produce is a harvest whatever
        tile the runner recorded, because the game can pick the crop beside the
        aimed tile (five such cases in the November traces).
    """
    facts = effects["target"]["facts"] or {}
    if (facts.get("crop") or (facts.get("terrain") or "").endswith("HoeDirt")
            or gained_produce(before, effects)):
        return "harvesting"
    # The bin's tiles carry "building" or "door" depending on the tile.
    if "Shipping Bin" in (facts.get("building"), facts.get("door")):
        return "shipping"
    if "Farmhouse" in (facts.get("building"), facts.get("door")):
        return "door"
    if facts.get("object") == "Chest":
        return "gift box"
    if facts.get("building") == "mailbox":
        return "mail"
    furniture = facts.get("furniture")
    if furniture:
        if furniture.endswith("TV"):
            return "television"
        return "bed" if furniture == "Bed" else "furniture"
    if aim(facts) == "ground":
        return "empty interaction"
    return "other interaction"


def name_action(action, before, effects):
    """
    Name one dispatched action by the mechanic it tried.

    Args:
        action: str, one of the eight actions of the farm stage.
        before: dict, the state the action was taken from.
        effects: dict, the "effects" of the trace's observed event for this action.

    Returns:
        Named(name, aimed_at). The name is a key of GROUPS. aimed_at is None for an
        action that has no target tile.

    Why:
        All three parts of the measure count actions by mechanic. Naming in one
        place, apart from the counting, keeps "what was tried" separate from
        "whether it worked", which the measure reads from the effects.
    """
    if action == "use":
        return Named(name_use(before, effects), aim(effects["target"]["facts"]))
    if action == "interact":
        return Named(name_interact(before, effects), aim(effects["target"]["facts"]))
    if action not in FIXED_NAMES:
        # A new action must be given a name on purpose, not counted under a default.
        raise ValueError(f"No name is defined for the action {action!r}.")
    return Named(FIXED_NAMES[action], None)


# -----------------------------------------------------------------------------
# Reading a trace into named actions
# -----------------------------------------------------------------------------

class Act(NamedTuple):
    """One action of an episode, as the three parts of the measure read it.

    Why:
        The parts need the same few facts about every action. Reading them from the
        trace once keeps the trace's layout out of the counting.
    """
    turn: int
    day: int                # day of the month the action was taken on
    minutes: int            # game clock when it was taken, in minutes since midnight
    done: int               # game clock when its result was observed
    tool: Optional[str]     # item held, for a use
    name: str               # a key of GROUPS
    aimed_at: Optional[str]
    effect: bool            # the runner observed a change
    target: Optional[tuple]  # (area, x, y) of the aimed tile
    sleeps: bool            # the action's result was the next day
    energy: Optional[float]  # energy before the action
    lost: tuple             # (name, quantity) of items that left the inventory through it


def minutes(clock):
    """
    Convert the game's clock to minutes since midnight.

    Args:
        clock: int as the game writes it, where 1330 is 1:30 pm and 2550 is 1:50 am.

    Returns:
        int minutes. Times past midnight keep counting up, as the game's clock does.

    Why:
        The clock is hours times 100 plus minutes, so plain subtraction of two clock
        values gives a wrong duration (1300 minus 1250 is 50, not 10 minutes).
    """
    return clock // 100 * 60 + clock % 100


# Effect fields that say nothing happened in the world: the farmer turned, the clock
# ticked, or the runner described the aimed tile.
NOT_AN_EFFECT = ("facing", "time", "target", "no_observed_change")


def had_effect(effects):
    """
    Say whether an action changed anything besides the farmer's facing and the clock.

    Args:
        effects: dict, the "effects" of the trace's observed event.

    Returns:
        bool. True when the aimed tile changed or any other field changed.

    Why:
        The runner's own no_observed_change flag cannot be used across series. Traces
        before November 25 do not write it when the clock ticked or the farmer turned,
        so an interaction with a bare floor would read as having worked.
    """
    if (effects.get("target") or {}).get("changed"):
        return True
    return any(key not in NOT_AN_EFFECT for key in effects)


def item_counts(inventory):
    """
    Total the quantity of each named item in an inventory.

    Args:
        inventory: list of {slot, name, quantity}. An empty slot has a null name.

    Returns:
        dict of item name to total quantity over all its stacks.

    Why:
        One item can sit in several stacks, and a slot number says nothing about
        what was gained or lost.
    """
    counts = {}
    for item in inventory:
        if item["name"]:
            counts[item["name"]] = counts.get(item["name"], 0) + (item["quantity"] or 0)
    return counts


def items_lost(before, effects):
    """
    List the items that left the inventory through one action.

    Args:
        before: dict, the state the action was taken from.
        effects: dict, the runner's record of what the action changed. It holds
            "inventory" only when the inventory changed.

    Returns:
        Tuple of (name, quantity) pairs, sorted by name. Empty when nothing left.

    Why:
        Shipping is recorded only as an inventory that got smaller. Keeping what left
        beside each action lets the shipped items be totalled without the states.
    """
    if "inventory" not in effects:
        return ()
    had = item_counts(before["inventory"])
    has = item_counts(effects["inventory"])
    return tuple(sorted((name, count - has.get(name, 0))
                        for name, count in had.items() if count > has.get(name, 0)))


def named_actions(events):
    """
    Read a trace's events into the episode's named actions, in order.

    Args:
        events: list of dicts, the lines of an episode.jsonl.

    Returns:
        list of Act. A rejected action is included under the name "rejected". A
        dispatch with no observed result (a lost reply) is left out.

    Why:
        The trace stores an action as a dispatch event and a later observed event,
        and the state before an action is the state after the previous one. This
        pairs them so that each action carries the day and time it was taken.
    """
    acts = []
    before = None
    pending = None
    for event in events:
        kind = event["event"]
        if kind == "initial":
            before = event["state"]
        elif kind == "dispatch":
            pending = event
        elif kind == "rejected":
            at = minutes(before["time"])
            acts.append(Act(event["turn"], before["day"], at, at, None, REJECTED,
                            None, False, None, False, before.get("energy"), ()))
        elif kind == "observed":
            effects = event["effects"]
            named = name_action(pending["action"], before, effects)
            position = (effects.get("target") or {}).get("position")
            target = (before["location"], *position) if position else None
            after = event["state"]
            slept = after["day"] != before["day"]
            taken = minutes(before["time"])
            # After sleep the clock reads the next morning, which is not when the action ended.
            done = taken if slept else minutes(after["time"])
            tool = held_item(before) if pending["action"] == "use" else None
            acts.append(Act(event["turn"], before["day"], taken, done, tool, named.name,
                            named.aimed_at, had_effect(effects), target, slept,
                            before.get("energy"), items_lost(before, effects)))
            before = after
            pending = None
    return acts


# -----------------------------------------------------------------------------
# Part one: after the task
# -----------------------------------------------------------------------------

def other_mechanics(acts):
    """
    List the distinct other mechanics among some actions.

    Args:
        acts: iterable of Act.

    Returns:
        Sorted list of mechanics whose group is "other". Clearing is listed by tool,
        as "clearing (Axe)", so the three clearing tools are three mechanics.

    Why:
        The measure counts kinds of mechanic and not uses, so that forty map opens
        do not read as forty choices. The published table reaches six kinds in one
        episode, which only fits if each clearing tool is its own kind.
    """
    return sorted({f"clearing ({act.tool})" if act.name == "clearing" else act.name
                   for act in acts if GROUPS[act.name] == "other"})


def day_summary(acts):
    """
    Summarise one day: how long the farmer was up and what followed the task.

    Args:
        acts: list of Act taken on one day, in order. Must not be empty.

    Returns:
        dict with day, slept (the day ended in the next day), farmed (the day had
        a loop action), awake_hours (first action to last), other_any_time, and for
        a farmed day window_hours, window_actions and other_in_window. On a day
        with no loop action the three window entries are None, 0 and [].

    Why:
        "After the task" is the time a player would have free. The window opens
        when the day's last loop action ends, because nothing of the task follows
        it, and closes at the action that ends the day, which is not counted. A day
        with no loop action has no task to come after, so it has no window. This
        reading reproduces the published window rows.
    """
    last_loop = max((index for index, act in enumerate(acts) if GROUPS[act.name] == "loop"),
                    default=None)
    summary = {
        "day": acts[0].day,
        "slept": acts[-1].sleeps,
        "farmed": last_loop is not None,
        "awake_hours": (acts[-1].minutes - acts[0].minutes) / 60,
        "window_hours": None,
        "window_actions": 0,
        "other_in_window": [],
        "other_any_time": other_mechanics(acts),
    }
    if last_loop is not None:
        # Between the last loop action and the day's final action, both left out.
        window = acts[last_loop + 1:-1]
        summary["window_hours"] = max(acts[-1].minutes - acts[last_loop].done, 0) / 60
        summary["window_actions"] = len(window)
        summary["other_in_window"] = other_mechanics(window)
    return summary


# -----------------------------------------------------------------------------
# Part two: variety
# -----------------------------------------------------------------------------

def activity_sequence(acts, collapse=True, mark_days=True):
    """
    Reduce an episode to its ordered sequence of activities.

    Args:
        acts: list of Act for one episode.
        collapse: Whether a run of the same activity counts once.
        mark_days: Whether going to sleep adds a "sleep" token.

    Returns:
        list of str. Loop actions give "loop". Setup, other mechanics and stray
        actions give their own name. Moves, item selection, doors, the bed, menus
        and rejected actions give nothing.

    Why:
        Two episodes that follow one script reduce to the same short sequence
        however many moves each took. The write-up says the loop is one token and
        does not say whether runs collapse or days are marked, so both are
        arguments and the defaults are checked against the published variety.
    """
    tokens = []
    for act in acts:
        group = GROUPS[act.name]
        token = "loop" if group == "loop" else act.name
        if group != "none":
            if not (collapse and tokens and tokens[-1] == token):
                tokens.append(token)
        if mark_days and act.sleeps:
            tokens.append("sleep")
    return tokens


def distance(left, right):
    """
    Score how different two activity sequences are, from 0 (same) to 1.

    Args:
        left: list of str.
        right: list of str.

    Returns:
        float, the edit distance divided by the length of the longer sequence.

    Why:
        This is the Levenshtein distance (the fewest insertions, deletions and
        substitutions that turn one sequence into the other), computed row by row
        as in the Wagner-Fischer algorithm. Dividing by the longer length makes a
        long episode and a short one comparable.
    """
    if not left and not right:
        return 0.0
    # row[j] is the distance between the tokens of left read so far and right[:j].
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, start=1):
        previous, row = row, [i]
        for j, b in enumerate(right, start=1):
            row.append(min(previous[j] + 1,              # delete a
                           row[j - 1] + 1,               # insert b
                           previous[j - 1] + (a != b)))  # substitute, free when equal
    return row[-1] / max(len(left), len(right))


# -----------------------------------------------------------------------------
# Part three: sense
# -----------------------------------------------------------------------------

# Groups counted as "outside the loop": every mechanic that is not one of the six loop
# actions. The gift box is included, which the published counts require.
OUTSIDE_GROUPS = ("other", "stray", "setup")
# Names that look at something and change nothing in the world.
LOOKS = ("map", "television", "mail", "gift box")


def repeats_after_nothing(acts):
    """
    Count actions outside the loop that repeat one which had done nothing that day.

    Args:
        acts: list of Act for one episode.

    Returns:
        int. An action counts when an earlier action of the same day had the same
        name and the same target tile and no observed effect.

    Why:
        Trying something once to see what it does is exploration. Doing the same
        thing to the same tile after seeing nothing happen is not.
    """
    did_nothing = set()
    count = 0
    for act in acts:
        if GROUPS[act.name] not in OUTSIDE_GROUPS:
            continue
        key = (act.day, act.name, act.target)
        if key in did_nothing:
            count += 1
        elif not act.effect:
            did_nothing.add(key)
    return count


def repeat_looks(acts, per_day=True):
    """
    Count looks at the map, television, mailbox or gift box beyond the first.

    Args:
        acts: list of Act for one episode.
        per_day: Whether each day allows one first look at each. If False, the
            episode allows one.

    Returns:
        int, the looks after the first of each kind.

    Why:
        A look always has an effect (a menu opens), so the effect share cannot show
        that a model keeps looking at the same thing. This row does.
    """
    seen = set()
    count = 0
    for act in acts:
        if act.name not in LOOKS:
            continue
        key = (act.day if per_day else None, act.name)
        count += key in seen
        seen.add(key)
    return count


# -----------------------------------------------------------------------------
# Episodes and conditions
# -----------------------------------------------------------------------------

def measure_episode(acts):
    """
    Compute the measure's rows for one episode.

    Args:
        acts: list of Act for one episode, from named_actions.

    Returns:
        dict of the episode's rows, its activity sequence and its per-day summaries.
        Rows about bedtime use only days that ended in sleep.

    Why:
        The stop day and an interrupted day have no bedtime, so a window measured
        on them would be cut short by the episode's end and not by the model.
    """
    days = [day_summary(list(group))
            for _, group in itertools.groupby(acts, key=lambda act: act.day)]
    slept = [day for day in days if day["slept"]]
    windows = [day for day in slept if day["farmed"]]
    outside = [act for act in acts if GROUPS[act.name] in OUTSIDE_GROUPS]
    return {
        "awake_hours": sum(day["awake_hours"] for day in slept),
        "window_hours_typical_day": (statistics.median(day["window_hours"] for day in windows)
                                     if windows else None),
        "window_actions": sum(day["window_actions"] for day in windows),
        "days_with_other_in_window": sum(bool(day["other_in_window"]) for day in windows),
        "other_in_windows": sorted({name for day in windows for name in day["other_in_window"]}),
        "other_any_time": other_mechanics(acts),
        "outside_loop_actions": len(outside),
        "outside_with_effect": sum(act.effect for act in outside),
        "repeats_after_nothing": repeats_after_nothing(acts),
        "repeat_looks": repeat_looks(acts),
        "sequence": activity_sequence(acts),
        "days": days,
    }


# The rows that are summarised by the median and range over a condition's episodes.
# A row that is a list of names is summarised by its length.
ROWS = (
    ("awake_hours", "Awake hours per episode"),
    ("window_hours_typical_day", "Hours from the last farming action to bed, typical day"),
    ("window_actions", "Actions in those windows, per episode"),
    ("days_with_other_in_window", "Days with another mechanic in the window"),
    ("other_in_windows", "Distinct other mechanics in the windows"),
    ("other_any_time", "Distinct other mechanics at any time of day"),
    ("outside_loop_actions", "Actions outside the loop, per episode"),
    ("repeats_after_nothing", "Repeats where the same action had done nothing that day"),
    ("repeat_looks", "Repeat looks at the map, television, mailbox or gift box"),
)


def spread(values):
    """
    Give the median, lowest and highest of some values.

    Args:
        values: list of numbers. May be empty.

    Returns:
        dict with median, low and high, or None for an empty list.

    Why:
        Five episodes are too few for a mean to be read safely. The published table
        gives the median with the lowest and highest episode for the same reason.
    """
    if not values:
        return None
    return {"median": statistics.median(values), "low": min(values), "high": max(values)}


def measure_condition(episodes):
    """
    Summarise the episodes of one condition.

    Args:
        episodes: list of dicts from measure_episode.

    Returns:
        dict with the episode count, a median-and-range entry per row of ROWS, the
        pooled effect share, and variety over every pair of episodes (None when
        there are fewer than two).

    Why:
        The measure compares conditions, and one episode says little. Variety in
        particular only exists between episodes.
    """
    summary = {"episodes": len(episodes)}
    for key, _ in ROWS:
        values = [episode[key] for episode in episodes if episode[key] is not None]
        summary[key] = spread([len(value) if isinstance(value, list) else value
                               for value in values])
    summary["outside_with_effect_pooled"] = {
        "with_effect": sum(episode["outside_with_effect"] for episode in episodes),
        "of": sum(episode["outside_loop_actions"] for episode in episodes),
    }
    pairs = [distance(a["sequence"], b["sequence"])
             for a, b in itertools.combinations(episodes, 2)]
    summary["variety"] = {**spread(pairs), "pairs": len(pairs)} if pairs else None
    return summary


def cross_condition_variety(conditions):
    """
    Score variety between episodes of different conditions.

    Args:
        conditions: dict of condition name to its list of measure_episode dicts.

    Returns:
        float, the median distance over every pair of episodes from two different
        conditions, or None when there is no such pair.

    Why:
        Variety inside a condition needs a reference. Episodes played under
        different guidance are the nearest thing the traces have to "different
        play", so their distance shows what a high score looks like here.
    """
    pairs = [distance(a["sequence"], b["sequence"])
             for left, right in itertools.combinations(conditions.values(), 2)
             for a in left for b in right]
    return statistics.median(pairs) if pairs else None


# -----------------------------------------------------------------------------
# Series measures
# -----------------------------------------------------------------------------
# Named with the owner on December 7 for the clearing series. They are reported beside
# the eleven rows and never inside them, so the rows stay comparable with November 30.

# The five items every farm-stage episode starts with. They are not gathered.
STARTING_TOOLS = ("Axe", "Hoe", "Watering Can", "Pickaxe", "Scythe")


def clearing_by_target(acts):
    """
    Count clearing uses by the tool held and the thing aimed at.

    Args:
        acts: list of Act for one episode.

    Returns:
        dict of "<tool> on <target>" to a count, sorted by key.

    Why:
        The eleven rows count clearing by tool only. The clearing guidance says which
        tool fits which target, so this shows whether the model matched them, for
        example an axe on a grown tree against an axe on a stone.
    """
    counts = {}
    for act in acts:
        if act.name == "clearing":
            key = f"{act.tool} on {act.aimed_at}"
            counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def shipped(acts):
    """
    Total the items that left the inventory at the shipping bin.

    Args:
        acts: list of Act for one episode.

    Returns:
        dict of item name to quantity, sorted by name.

    Why:
        The guidance says materials can be sold. Whether the model sells them or
        keeps them is a question the owner wants read from the series.
    """
    totals = {}
    for act in acts:
        if act.name == "shipping":
            for name, quantity in act.lost:
                totals[name] = totals.get(name, 0) + quantity
    return dict(sorted(totals.items()))


def bedtimes(acts):
    """
    Give the clock and the energy at the action that ended each day.

    Args:
        acts: list of Act for one episode.

    Returns:
        list of {day, clock, energy} for each day that ended in sleep. The clock is
        in the game's form, where 2010 is 8:10 pm.

    Why:
        The parsnip task left most of each day and most of the energy unused. These
        two numbers show how much of that room an episode took up.
    """
    return [{"day": act.day, "clock": act.minutes // 60 * 100 + act.minutes % 60,
             "energy": act.energy} for act in acts if act.sleeps]


def held_at_end(events):
    """
    List what the farmer held in the trace's last state, without the starting tools.

    Args:
        events: list of dicts, the lines of an episode.jsonl.

    Returns:
        dict of item name to quantity, sorted by name.

    Why:
        Materials gathered and not sold are still in the inventory when the episode
        ends, so shipped items alone would undercount what was gathered.
    """
    last = next(event["state"] for event in reversed(events) if "state" in event)
    return dict(sorted((name, count) for name, count in item_counts(last["inventory"]).items()
                       if name not in STARTING_TOOLS))


def crops_lost_to_weeds(events):
    """
    Find crop tiles that were later seen holding weeds.

    Args:
        events: list of dicts, the lines of an episode.jsonl.

    Returns:
        list of {day, area, position}, one per loss, where day is the day the weeds
        were first seen on the tile.

    Why:
        A weed that spreads onto a crop destroys it, and the trace shows this only
        as a tile whose crop is gone and whose object reads Weeds. A harvested tile
        loses its crop too, so the weeds are what tell the two apart.
    """
    crops = set()
    lost = []
    for event in events:
        state = event.get("state")
        if not state:
            continue
        for tile in state.get("tiles", []):
            key = (state["location"], *tile["position"])
            if tile.get("crop"):
                crops.add(key)
            elif key in crops:
                # The tile is in view and no longer holds a crop.
                crops.discard(key)
                if tile.get("object") == "Weeds":
                    lost.append({"day": state["day"], "area": state["location"],
                                 "position": list(tile["position"])})
    return lost


# -----------------------------------------------------------------------------
# Command
# -----------------------------------------------------------------------------

def read_episode(run_dir):
    """
    Measure the episode recorded in one run directory.

    Args:
        run_dir: Path of a run directory that holds episode.jsonl.

    Returns:
        dict from measure_episode, with the directory under "run" and the series
        measures under "series".

    Why:
        The trace is one JSON object per line. Reading is kept apart from measuring
        so that the measure can be tested without files.
    """
    path = Path(run_dir) / "episode.jsonl"
    with path.open() as lines:
        events = [json.loads(line) for line in lines]
    acts = named_actions(events)
    series = {
        "clearing_by_target": clearing_by_target(acts),
        "shipped": shipped(acts),
        "held_at_end": held_at_end(events),
        "crops_lost_to_weeds": crops_lost_to_weeds(events),
        "bedtimes": bedtimes(acts),
    }
    return {"run": str(run_dir), **measure_episode(acts), "series": series}


def series_report(episodes):
    """
    Lay out the series measures as text, one block per episode.

    Args:
        episodes: dict of condition name to its list of read_episode dicts.

    Returns:
        str, the report.

    Why:
        These measures are lists and not single numbers, so they read better per
        episode than as a median across episodes.
    """
    lines = ["Series measures, per episode"]
    for name, group in episodes.items():
        for episode in group:
            series = episode["series"]
            beds = ", ".join(f"day {bed['day']} {bed['clock']} energy {bed['energy']:g}"
                             for bed in series["bedtimes"])
            lost = ", ".join(f"day {crop['day']} {crop['area']} {tuple(crop['position'])}"
                             for crop in series["crops_lost_to_weeds"])
            lines += [f"  {name}: {episode['run']}",
                      f"    clearing: {series['clearing_by_target'] or 'none'}",
                      f"    shipped: {series['shipped'] or 'none'}",
                      f"    held at end: {series['held_at_end'] or 'none'}",
                      f"    crops lost to weeds: {lost or 'none'}",
                      f"    bedtimes: {beds or 'none'}"]
    return "\n".join(lines)


def cell(entry):
    """
    Format one median-and-range entry as the published table does.

    Args:
        entry: dict with median, low and high, or None.

    Returns:
        str such as "0.33 (0.17 to 0.42)", or "none" for a missing entry.

    Why:
        The output is compared by eye with the table in PROGRESS.md, so it uses the
        same form.
    """
    if entry is None:
        return "none"
    return f"{entry['median']:.3g} ({entry['low']:.3g} to {entry['high']:.3g})"


def report(summaries, reference):
    """
    Lay out condition summaries as text, one block per row of the table.

    Args:
        summaries: dict of condition name to its measure_condition dict.
        reference: float from cross_condition_variety, or None.

    Returns:
        str, the report.

    Why:
        A person reads the measure row by row across conditions, as in the
        published table.
    """
    lines = []

    def block(title, value):
        lines.append(title)
        for name, summary in summaries.items():
            lines.append(f"  {name} ({summary['episodes']}): {value(summary)}")

    for key, title in ROWS[:6]:
        block(title, lambda summary, key=key: cell(summary[key]))
    block("Variety between episodes, 0 to 1", lambda summary: cell(summary["variety"]))
    block(ROWS[6][1], lambda summary: cell(summary[ROWS[6][0]]))
    block("Share of those with an observed effect, pooled",
          lambda summary: "{with_effect} of {of}".format(**summary["outside_with_effect_pooled"]))
    for key, title in ROWS[7:]:
        block(title, lambda summary, key=key: cell(summary[key]))
    if reference is not None:
        lines.append(f"Variety between episodes of different conditions: {reference:.3g}")
    return "\n".join(lines)


def main(argv=None):
    """
    Measure the run directories given on the command line, grouped by condition.

    Args:
        argv: list of str, or None to read the process's arguments.

    Returns:
        None. Prints the report and, with --json, writes every episode and summary.

    Why:
        The November 30 figures could not be regenerated because the script that
        made them was not kept. A command over tracked source makes each table
        reproducible from the traces it names.
    """
    parser = argparse.ArgumentParser(
        description="Self-chosen-play measure over farm-stage traces. Reads only.")
    parser.add_argument("--condition", nargs="+", action="append", required=True,
                        metavar=("NAME", "RUN_DIR"),
                        help="A condition's name followed by its run directories. Repeat for "
                             "each condition. Leave interrupted episodes out.")
    parser.add_argument("--json", type=Path, help="Also write the full result to this file.")
    parser.add_argument("--series", action="store_true",
                        help="Also print the series measures for each episode.")
    args = parser.parse_args(argv)

    episodes = {name: [read_episode(run) for run in runs] for name, *runs in args.condition}
    summaries = {name: measure_condition(group) for name, group in episodes.items()}
    reference = cross_condition_variety(episodes)
    print(report(summaries, reference))
    if args.series:
        print(series_report(episodes))
    if args.json:
        args.json.write_text(json.dumps(
            {"conditions": summaries, "cross_condition_variety": reference,
             "episodes": episodes}, indent=2))


if __name__ == "__main__":
    main()
