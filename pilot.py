"""Run a frozen Luna agent from Spring 1 through Spring 3 on a manually loaded save.

StarDojo supplies local observations and ordinary game controls. The calendar defines
completion. The runner records behavior without assigning tasks or gameplay rewards.
"""

import argparse
import base64
from collections import Counter, deque
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
from http.client import HTTPException
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from uuid import uuid4

from baseline import DEFAULT_ENV, DIRECTIONS, MAX_OUTPUT_TOKENS, MODEL, REASONING_EFFORT, read_key
from common import PROJECT, TrialError, point
from pooled_provider import PilotProvider
from exploration_map import ExplorationMap, LEGEND, OFFSETS
from memory_features import MemoryFeatures, add_memory_flags, resolve_memory
from tile_findings import TILE_REFERENCE, link_tiles, observe_findings
from overnight import sleep_choice
from parsnip import GameClient

CALL_LIMIT = 4500
# CALL_LIMIT stays the default and the command-line range. MAX_CALL_LIMIT is the largest cap
# any caller may pass: six game days at 1,200 decisions each, enough for a model that stays
# awake all day (archived runs took 30 to 60 decisions per game hour).
MAX_CALL_LIMIT = 7200
# The episode ends on the first observed morning of this day, so the days played are
# 1 to STOP_DAY - 1. Four is the original three-day protocol; callers may pass another.
STOP_DAY = 4
VIEW_RADIUS = 3  # Legacy observe_v2 projection only; independent of movement.
# The most tiles a move may cover on each axis. Three is the limit of every episode
# recorded before December 2026, when the view itself was three tiles. MOVE_TO_VIEW
# lifts it: a move may then target any listed tile, so the reach is what is on screen.
MOVE_RADIUS = 3
MOVE_TO_VIEW = "view"
# The mod replies to a move only when the walk ends, and the walk follows the game's
# path, not the offset. In the probe of December 6, 2026 a target six tiles away took
# 18.6 seconds around debris. Other commands keep the client's 30 seconds.
MOVE_REPLY_SECONDS = 60
DEFAULT_REPLY = "Message received"  # StarDojo's reply when an action returns nothing.
NOTE_LIMIT = 300
FINDING_SLOTS = 4
FINDING_LIMIT = 160
# The step list holds what the model means to do beyond the step in hand. The model may
# add a step or close one, never reword one: in the replay of December 1 it rewrote its
# steps on 73% of turns. At most six are open, and the ten most recently closed stay in
# view. 100 characters: of 788 step texts in that replay none was longer, and 20 were
# dropped at the earlier limit of 80.
STEP_OPEN_LIMIT = 6
STEP_CLOSED_SHOWN = 10
STEP_LIMIT = 100
# The plan changes at intervals. In the five episodes of December 3 it was rewritten on 86%
# of turns, and three of them rewrote it to "All ten parsnips are planted" with seeds in
# hand and went to bed. 25 turns allows about four plans on a first day of 100 turns.
PLAN_INTERVAL = 25
PLAN_GUIDE = (f"current_plan can be replaced on the first turn of a day, or once {PLAN_INTERVAL} turns have "
              "passed since it was last replaced. A replacement sent at another time is not applied, and "
              "the action still goes ahead. plan_state gives the turn and day the plan was written and "
              "next_edit_turn, the turn from which it can be replaced.")
TILE_GUIDE = (
    "For a tile finding, put the currently listed absolute {x,y} coordinates in tiles; "
    "use an empty list for general findings. Each link keeps its area, facts at writing, latest "
    "observed facts, and last observed change. New observations can supersede a finding."
)
# Agreed with the owner on December 2, 2026. It states how the list behaves and does not
# tell the model to use it, so that a list of tasks does not turn play into a script.
STEP_GUIDE = ("Steps hold what you mean to do beyond the step in hand. A step cannot be reworded once "
              "added. Closing a step keeps it in view with the turn and day it was closed, and the ten "
              "most recently closed are shown. Replacing current_plan does not change the steps.")
HISTORY_GUIDE = ("The notebook includes recent_actions, the last five action results. "
                 "For use and interact, effects.target names the tile acted on and its facts, "
                 "and no_observed_change means nothing visible changed. action_result, when "
                 "present, is the game's own report of the outcome.")
# The step log stands in place of recent_actions when that feature is on. The survey of
# December 2 found five action results short beside the 8 to 120 past steps other
# harnesses show, and found that the ones that got furthest let code write the record.
STEP_LOG_LINES = 100
# A guard, not a tuned value: no action in the five Viewport episodes changed more than two.
LOG_TILE_LIMIT = 4
# Agreed with the owner on December 3, 2026. "The tile the action was aimed at" holds in
# every observation mode, so this text needs no per-mode rewording.
LOG_GUIDE = ("The notebook includes step_log, a record of your last 100 actions that the game runner "
             "writes, oldest first. You cannot edit it. Each line gives the turn, day and time after the "
             "action, the action, and what changed: position, location, energy, money, items (change in "
             "count by name), water_left, menu (the type now showing, with the text of a dialogue) and "
             "tiles (each changed tile with its changed fields). For use and interact, target is the tile "
             "the action was aimed at. no_observed_change means nothing visible changed, and target_facts "
             "then describes that tile. action_result, when present, is the game's own report of the "
             "outcome. A line with rejected is an action that was refused, with the reason.")
# The name of the list action and the most inputs one list may hold (see LIST_INPUTS).
LIST_ACTION = "do_in_order"
INPUT_LIST_LIMIT = 4
# Shown only when the episode offers do_in_order. The tool's own description states the
# rules. This says how its results appear in the record the model reads, which the tool
# description has no place for.
LIST_GUIDE = (f"do_in_order carries out up to {INPUT_LIST_LIMIT} inputs from one reply, in the order given, "
              "with no new observation between them. It suits inputs you can settle from the present "
              "observation, such as walking to a tile, selecting a tool and using it, or several uses on "
              "something that takes several hits. It counts as one turn. Your record of past actions shows "
              "each input as its own entry under that turn. When a list stops early, an entry with "
              "list_stopped gives the reason and not_sent lists the inputs that were not carried out. "
              "Nothing in not_sent happens later unless you send it again.")
# What happened is taken from game state and not from the model's notes. The survey of
# December 2 found this the common guard in the harnesses that got furthest. The four
# named tile changes are read from a step-log line's tile, which holds only the fields
# that changed, so "crop" present and not null means a crop appeared on that tile.
# Named, not generic (owner's decision, December 3, 2026): what the model reads should
# be explicit. A new mechanic adds a row here.
TILLED_SOIL = "StardewValley.TerrainFeatures.HoeDirt"
TILE_FACTS = (
    ("tilled", lambda tile: tile.get("terrain") == TILLED_SOIL),
    ("planted", lambda tile: tile.get("crop") is not None),
    ("watered", lambda tile: tile.get("watered") is True),
    ("crops_removed", lambda tile: "crop" in tile and tile["crop"] is None),
)
# The order a day's entry is shown in, whatever order its counts first appeared.
FACT_ORDER = ("day", "items", "money_change", *(name for name, _ in TILE_FACTS), "refills", "action_results")
# Agreed with the owner on December 3, 2026. It names what changed and never what
# remains, which would be the evaluator's measure of work left undone. The item labels
# were "gained" and "lost" until December 10, 2026. An episode read planted seeds and
# shipped parsnips as losses ("I've lost 14 parsnips due to shipping issues"), so the
# labels now say what was counted and the guide says that leaving is not losing.
FACTS_GUIDE = ("The notebook includes observed, a count for each day of what the game runner saw change "
               "after your actions. You cannot edit it. items counts, by name, how many of each item entered "
               "and left your inventory. An item leaves when it is planted, shipped, eaten or dropped, so a "
               "count under left_inventory is not a loss. "
               "money_change is the change in money, tilled, planted, watered and crops_removed count "
               "tiles that changed in that way, refills counts the times an item's water_left rose, and "
               "action_results counts the game's own reports. It records what changed and says nothing "
               "about what is left to do.")
# Agreed with the owner on December 3, 2026. In the replay of that day a planting step was
# closed with two seeds in hand, and the day's facts in another field did not change the
# decision that followed. This puts the runner's count on the same line as the model's close.
CLOSE_FACTS_GUIDE = ("A closed step also shows observed_while_open, the game runner's count of what changed "
                     "between the turn the step was added and the turn it was closed.")
GRID_GUIDE = ("Your notebook.exploration_grid is a record of what you have already seen in "
               "the current area during this trial. Use it to recall places you have explored. "
               "Terrain and routes beyond the tiles you have observed remain unknown to the grid. "
               "Rows start at origin [x,y] and run east; successive rows "
               "run south. Unknown cells are ?. Visited lists confirmed farmer positions. "
               "passability_rows share the same origin: . open, # blocked, ? unmeasured. "
               "Doors (I) and walk-on exits (E) list observed coordinates and names. "
               "successful_approaches records the last command targeting each entrance "
               "that actually led to a change of area, including where you stood. "
               "Opening the regional map does not add tiles to the grid. Grid symbols: "
               + json.dumps(LEGEND))
# Each coverage mode in its own words. Every recorded episode was sent both, joined.
COVERAGE_MODES = {
    "viewport": "viewport follows the camera",
    "radius3": "radius3 covers at most three tiles in each direction from the farmer",
}
COVERAGE_GUIDE = (
    "world.coverage describes the supplied tile coverage: {modes}. Tile bounds "
    "are [left, top, right-exclusive, bottom-exclusive]. Partially covered ground tiles "
    "are included. These are game-state annotations, not a pixel-only reading: sprites "
    "and the HUD can obscure included ground. A boundary_entrance exit names an entrance "
    "at anchor; its position is the movement trigger and may be outside the map with "
    "no measured terrain or passability. Menus supply no fresh world tiles."
)


def require_move_radius(move_radius):
    """
    Refuse a move radius that is neither a positive whole number nor MOVE_TO_VIEW.

    Args:
        move_radius: The setting as given by a caller.

    Returns:
        None. Raises ValueError for anything else, including a boolean, zero and None.

    Why:
        The setting decides both what validate accepts and what the prompt tells the
        model. A mistyped value would otherwise change an episode without any error.
    """
    if move_radius != MOVE_TO_VIEW and (type(move_radius) is not int or move_radius < 1):
        raise ValueError(f"Move radius must be a positive whole number or {MOVE_TO_VIEW!r}.")


def move_reach_phrase(move_radius=MOVE_RADIUS):
    """
    Return the words the YAML guidance uses for how far one move may go.

    Args:
        move_radius: Tiles a move may cover on each axis, or MOVE_TO_VIEW.

    Returns:
        A phrase that completes "to a different listed tile ...", as a str. At three it
        is the wording every recorded episode was sent.

    Why:
        The guidance text states the move limit as well as the coverage guide. The
        loader (StardewGuidance.load) takes these words so both follow one setting.
    """
    require_move_radius(move_radius)
    if move_radius == MOVE_TO_VIEW:
        return "at any distance"
    return f"at most {move_radius} tiles away in each direction"


def observation_guide(move_radius=MOVE_RADIUS, observation_mode=None):
    """
    Return the coverage guide ending with the sentence for the move limit in force.

    Args:
        move_radius: Tiles a move may cover on each axis, or MOVE_TO_VIEW for no limit
            beyond the listed tiles.
        observation_mode: "viewport" or "radius3", the mode the episode observes in.
            It is used only when the move limit is not the recorded three tiles. The
            guide then describes that mode alone. At three tiles it describes both,
            as every recorded episode was sent.

    Returns:
        The guide text appended to version-three instructions, as a str.

    Why:
        The prompt must not state a limit the runner does not enforce. At the default
        of three the text is the one every recorded Radius3 and Viewport episode was sent.
    """
    require_move_radius(move_radius)
    if move_radius == MOVE_RADIUS or observation_mode is None:
        modes = ", ".join(COVERAGE_MODES.values())
    else:
        # The December 7 series read the radius3 sentence in Viewport mode, a
        # three-tile statement beside a lifted limit. A new limit is a new condition,
        # so its prompt can drop the mode that is not in use.
        modes = COVERAGE_MODES[observation_mode]
    coverage = COVERAGE_GUIDE.format(modes=modes)
    if move_radius == MOVE_TO_VIEW:
        return (coverage + " A move can target any listed tile, including one far from the farmer. "
                "A place that is not listed is reached in several moves.")
    return (coverage + f" A move's dx and dy must each be within -{move_radius} to {move_radius} "
            "even when more distant tiles are visible.")


OBSERVATION_GUIDE = observation_guide()

MECHANICS_GUIDE = """Reading the game
`location` names the current area. `position` and the positions in `tiles` are absolute tile coordinates. The tile list describes the area near the farmer. A nearby `exit` names the area it connects to. The world map shows regional geography and the player marker.

Starting supplies
On a new standard farm, the farmer starts with 500 gold. A gift package inside the farmhouse contains 15 parsnip seeds.

Movement and interaction
`move(dx, dy)` targets a listed tile by its offset from the farmer. When present, `static_passable` reports whether the tile is open with mobile occupants excluded. A building name describes its footprint, which can include open tiles. A route to an open tile can still be obstructed. The position reported after the move tells you where the farmer ended up. `interact(direction)` acts on an adjacent door, person, or object. A displayed dialogue can offer choices.

Tools and terrain
`choose_item` selects an inventory slot. `use(direction)` applies the selected tool to the adjacent tile in that direction. A pickaxe can break small stones, an axe can clear twigs or chop trees, and a scythe can cut weeds. Some objects take several hits or require an upgraded tool.

Menus, journal, and mail
The player menu opens to inventory. Your observation lists inventory slots; `choose_item` selects one. `open_map` opens the map tab and `close_menu` dismisses it. The exclamation mark beneath the clock is the quest journal. In the desktop game, E or Escape opens the player menu and F opens the journal. Your current controls expose the map tab and inventory slots, but have no action for the other tabs or the journal button.

The mailbox is to the right of the farmhouse on this farm. When nearby, it appears as a tile labeled `mailbox`. From an adjacent tile, `interact(direction)` toward it checks for mail. If a letter opens, its message appears in the menu observation; `close_menu` dismisses it.

Soil, water, and time
A hoe tills diggable soil. Seeds can be planted in tilled soil. A watering can waters soil and can be refilled from an adjacent water source. Its `water_left` field gives the amount remaining when reported. A crop’s `watered` field describes its current state. Sleeping in bed advances the day."""
INTERRUPTIONS = (OSError, HTTPException, TrialError, KeyError, TypeError, ValueError, KeyboardInterrupt)
PILOT_GOAL = (
    "You are playing Stardew Valley. You have inherited a farm near a town. You may spend "
    "your time as you choose through the end of Spring 3. The clock pauses while you think. "
    "You can end a day by going to bed and answering the sleep question. Choose one game "
    "action per turn. Coordinates are absolute tiles unless marked as offsets: x increases "
    "right, y down."
)


def notebook_instructions(features):
    """Describe the active read/write fields, preserving shared wording across ablations."""
    names, edits = [], []
    if features.current_plan:
        names.append("a current_plan (300 characters)")
        edits.append("current_plan can replace the plan")
    if features.steps:
        names.append(f"a list of steps (at most six open, {STEP_LIMIT} characters each)")
        edits.append("step_updates can add steps and close open steps by id")
    if features.findings:
        names.append("four retained findings (slots 0–3, 160 characters each)")
        edits.append("finding_update can write one slot with a short observation grounded in an earlier turn")
    parts = []
    if names:
        # Commas before a final "and". For one or two names this is the wording every
        # recorded condition was run with.
        listed = " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))
        parts.append("Your episode notebook has " + listed + ". You choose what to remember.")
        parts.append("With any action, " + ", and ".join(edits) + ". An empty string clears the field or slot.")
        if features.tile_links:
            parts.append(TILE_GUIDE)
        parts.append("Null keeps it unchanged.")
        if features.plan_interval:
            parts.append(PLAN_GUIDE)
        if features.steps:
            parts.append(STEP_GUIDE)
        if features.close_facts:
            parts.append(CLOSE_FACTS_GUIDE)
    if features.recent_actions:
        parts.append(HISTORY_GUIDE)
    if features.step_log:
        parts.append(LOG_GUIDE)
    if features.observed_facts:
        parts.append(FACTS_GUIDE)
    return " ".join(parts)


def model_instructions(goal, features, *, mechanics=MECHANICS_GUIDE):
    """Combine the runner's goal, active memory instructions and common mechanics guide."""
    notebook = notebook_instructions(features)
    prompt = " ".join(filter(None, (goal, notebook))) + "\n\n" + mechanics
    if features.exploration_grid:
        prompt += "\n\n" + GRID_GUIDE
    return prompt


def free_play_instructions(features, guidance=None):
    """Build the static free-play prompt for the selected mechanics treatment.

    Both conditions retain the exact same notebook and grid instructions.
    """
    if guidance is None:
        return model_instructions(PILOT_GOAL, features)
    return model_instructions(guidance.objective, features, mechanics=guidance.common)


def episode_instructions(features, observation_mode="legacy", guidance=None, move_radius=MOVE_RADIUS,
                         input_list=False):
    """Build the same mode-specific instructions for previews and live episodes.

    Args:
        features: Enabled episode memory fields.
        observation_mode: legacy, radius3, or viewport.
        guidance: Optional existing YAML treatment, separate from coverage mode.
        move_radius: The move limit the episode enforces (see observation_guide). The
            Legacy prompt never stated a limit and still does not.
        input_list: Whether the episode offers do_in_order. Its guide is added last, so
            the text before it is what an episode without the list is sent.
    Returns:
        The free-play prompt, with the coverage guide only for version three.
    Why:
        Offline review must exercise the exact prompt construction used at inference.
    """
    if observation_mode not in ("legacy", "radius3", "viewport"):
        raise ValueError("Unknown observation mode.")
    require_move_radius(move_radius)
    if (guidance is not None and move_radius != MOVE_RADIUS
            and move_reach_phrase(MOVE_RADIUS) in guidance.common):
        # The first long-move episode ran with exactly this contradiction.
        raise ValueError("The guidance states the three-tile move limit. Load it with the move reach in force.")
    instructions = free_play_instructions(features, guidance)
    if observation_mode != "legacy":
        # Keep the historical Legacy prompt frozen. Version-three feedback labels
        # the intended tile, which is not an independently observed engine hit.
        instructions = instructions.replace("effects.target names the tile acted on",
                                            "effects.target names the intended adjacent tile")
        instructions += "\n\n" + observation_guide(move_radius, observation_mode)
    if input_list:
        instructions += "\n\n" + LIST_GUIDE
    return instructions


def proposed_call(response):
    """
    Read the action a model reply asked for, without judging it.

    Args:
        response: The provider's reply, a dict whose "output" lists the reply's items.

    Returns:
        None when the reply does not hold exactly one function call with a name.
        Otherwise {"action": name, "args": arguments}, where arguments is the decoded
        dict without the notebook fields, or None when it cannot be decoded as a dict.

    Why:
        A rejected event used to hold only the reason. The 12 rejected moves of the
        December 7 series could not be read for where the model had aimed. This
        runs after validate has refused the reply, so it must accept anything and
        never raise.
    """
    output = response.get("output") if isinstance(response, dict) else None
    calls = [item for item in output or [] if isinstance(item, dict) and item.get("type") == "function_call"]
    if len(calls) != 1 or not isinstance(calls[0].get("name"), str):
        return None
    try:
        args = json.loads(calls[0].get("arguments"))
    except (TypeError, ValueError):
        args = None
    if not isinstance(args, dict):
        return {"action": calls[0]["name"], "args": None}
    # The notebook fields are the model's notes, not the action, and can be long.
    notes = ("current_plan", "finding_update", "step_updates")
    return {"action": calls[0]["name"], "args": {k: v for k, v in args.items() if k not in notes}}


def apply_guidance(inputs, guidance):
    """Attach visible hint texts to this decision and return their IDs for the trace.

    The caller supplies a fresh request dict. Only the evaluator sees the IDs.
    """
    matches = guidance.match(inputs["world"])
    if matches:
        inputs["local_guidance"] = list(matches.values())
    return list(matches)


INTEGER = {"type": "integer"}
DIR = {"type": "string", "enum": list(DIRECTIONS)}


# Several inputs in one reply, since December 11, 2026. In the two episodes with two aims,
# 61% of calls were a move or an item selection made directly before a tool use, and each
# was a full model call. The list holds only inputs a player presses in a row without
# reading the screen again. Menu actions are left out: a menu has to be read first.
LIST_INPUTS = {"move": {"dx": INTEGER, "dy": INTEGER}, "choose_item": {"slot_index": INTEGER},
               "use": {"direction": DIR}, "interact": {"direction": DIR}}
# A tile with only these facts holds nothing a tool could act on.
BARE_TILE_FACTS = frozenset({"static_passable", "diggable"})


def list_input_schema():
    """Return the schema of one entry of a do_in_order list: one shape for each allowed input.

    Returns:
        An anyOf of four strict object schemas. Each names its input in "action" and
        carries exactly that input's own arguments.
    Why:
        One shape per input lets the provider's strict mode refuse a move without offsets
        or a use without a direction before the reply reaches the runner. A single shape
        with every argument nullable would accept both.
    """
    return {"anyOf": [
        {"type": "object", "properties": {"action": {"type": "string", "enum": [name]}, **fields},
         "required": ["action", *fields], "additionalProperties": False}
        for name, fields in LIST_INPUTS.items()]}


def tool(name, description, features=MemoryFeatures(), **fields):
    """Return a strict action schema with named game arguments and a nullable memory update."""
    if features.current_plan:
        fields["current_plan"] = {"type": ["string", "null"]}
    if features.findings:
        props = {"slot": {"type": "integer", "enum": list(range(FINDING_SLOTS))}, "text": {"type": "string"}}
        if features.tile_links:
            props["tiles"] = {"type": "array", "items": TILE_REFERENCE}
        fields["finding_update"] = {"anyOf": [
            {"type": "null"},
            {"type": "object", "properties": props, "required": list(props), "additionalProperties": False},
        ]}
    if features.steps:
        # Two lists, so a whole day's steps can be added in one action and a finished step
        # closed in the same action that adds the next. There is no way to say "reword".
        # Lengths, ids and the open limit are checked in validate, not here, so the schema
        # stays within the keywords the existing fields already use.
        step = {"add": {"type": "array", "items": {"type": "string"}},
                "close": {"type": "array", "items": INTEGER}}
        fields["step_updates"] = {"anyOf": [
            {"type": "null"},
            {"type": "object", "properties": step, "required": list(step), "additionalProperties": False},
        ]}
    return {"name": name, "type": "function", "description": description, "strict": True,
            "parameters": {"type": "object", "properties": fields, "required": list(fields),
                           "additionalProperties": False}}


def model_tools(features, input_list=False):
    """Return the game actions with only the writable memory fields of this condition.

    input_list adds do_in_order, which carries up to INPUT_LIST_LIMIT inputs in one reply.
    It is off by default, so every recorded condition is offered the tools it was sent.
    """
    action = partial(tool, features=features)
    listed = [action(
        LIST_ACTION,
        f"Carry out 1 to {INPUT_LIST_LIMIT} inputs in the order given, without a new observation between them. "
        "Each entry is a move, choose_item, use or interact with that action's own arguments. "
        "A move's offsets count from where you stand when that move begins. The list stops early, "
        "and the rest is not sent, when an input is refused, a move does not end on its target, "
        "a menu opens, the area or the day changes, or a use or interact changes nothing.",
        inputs={"type": "array", "items": list_input_schema()})] if input_list else []
    return listed + [
        action("move", "Walk to a listed tile, including an exit, using offsets dx,dy from your position.", dx=INTEGER, dy=INTEGER),
        action("choose_item", "Select a zero-based inventory slot.", slot_index=INTEGER),
        action("use", "Use the selected tool or item toward the adjacent tile.", direction=DIR),
        action("interact", "Interact with an adjacent tile, door, person, or object.", direction=DIR),
        action("choose_option", "Choose a displayed one-based dialogue option, buy one listed shop item, "
             "or take the selected chest stack.", index=INTEGER),
        action("open_map", "Open the in-game world map. Its image appears on your next turn. Use close_menu to return."),
        action("close_menu", "Dismiss the current menu or dialogue."),
        action("wait", "Allow 1 to 20 real seconds of game time to elapse.", seconds=INTEGER),
    ]


TOOLS = model_tools(MemoryFeatures())
SCHEMAS = {t["name"]: t["parameters"]["properties"] for t in TOOLS}


class ObservationUnavailable(TrialError):
    """A versioned capture cannot yet supply a stable world for a decision."""

    def __init__(self, coverage):
        self.coverage = coverage
        super().__init__(f"World observation unavailable: {coverage.get('reason') or coverage['status']}.")


class PilotClient(GameClient):
    """Issue one move per decision and translate the mod's zero-based chest item indices."""

    def __init__(self, port, *, observation_mode="legacy"):
        """Select an observation protocol without changing the upstream action client.

        Args:
            port: Local StarDojo TCP port.
            observation_mode: legacy, radius3, or viewport. New modes require v3.

        Why:
            Existing scripts keep working with the installed v2 DLL until the new
            mod has been installed and its rendering verified separately.
        """
        if observation_mode not in ("legacy", "radius3", "viewport"):
            raise ValueError("Unknown observation mode.")
        super().__init__(port)
        self.observation_mode = observation_mode

    def observe(self):
        """Return raw JSON from the selected protocol, rejecting a silent downgrade.

        New modes require an explicit matching version/mode in the server reply.
        This keeps a stale installed DLL from masquerading as the viewport treatment.
        """
        if self.observation_mode == "legacy":
            return super().observe()
        reply = self._post_message(f"observe_v3%{self.observation_mode}")
        try:
            metadata = json.loads(reply)["Observation"]
            if metadata["version"] == 3 and metadata["mode"] == self.observation_mode:
                return reply
        except (ValueError, KeyError, TypeError):
            pass
        raise TrialError("Expected a matching version-three observation; check the installed mod.")

    def use(self, direction):
        """Face direction, use the selected item, and return the mod's reply to the use."""
        self.turn(direction)
        return self._post_message("use")

    def interact(self, direction):
        """Face direction, interact, and return the mod's reply to the interaction.

        Why:
            The upstream client discards replies. A reply other than "Message received"
            is an explicit game outcome that the model should see.
        """
        self.turn(direction)
        return self._post_message("interact")

    def move_offset(self, dx, dy):
        """Return the pathfinder's reply for one relative destination without alternate-tile retries."""
        return self._post_message(f"move_relative%{dx}%{dy}", receive_timeout=MOVE_REPLY_SECONDS)

    def take_stack(self, index, quantity):
        """Take a visible chest stack by zero-based index using its observed quantity."""
        self._post_message(f"take_from_chest%{index}%{quantity}")

    def map_png(self):
        """Return the active map rendered on demand as a PNG, or fail before inference."""
        reply = self._post_message("get_map_png")
        if reply == "map_closed":
            raise TrialError("The map closed before capture.")
        try:
            png = base64.b64decode(reply, validate=True)
        except ValueError as exc:
            raise TrialError("StarDojo did not return a map image.") from exc
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise TrialError("StarDojo returned an invalid map PNG.")
        return png


def observation_coverage(raw):
    """Validate version-three geometry, returning its public coverage metadata or None.

    Args:
        raw: One decoded mod observation, including optional Observation metadata.

    Returns:
        A whitelisted coverage dictionary, or None for an unversioned legacy reply.

    Why:
        A malformed or incomplete camera rectangle must not silently become a
        radius observation, or let unscoped game state reach the model or memory.
    """
    if "Observation" not in raw:
        return None
    source = raw["Observation"]
    if not isinstance(source, dict) or type(source.get("version")) is not int or source["version"] != 3:
        raise TrialError("Unsupported observation version.")
    if source.get("mode") not in ("radius3", "viewport") or source.get("status") not in (
            "ready", "menu", "transition", "unsupported"):
        raise TrialError("Invalid observation mode or status.")
    if (not isinstance(source.get("capture_id"), str) or not source["capture_id"]
            or source.get("capture_phase") not in ("update", "rendered")):
        raise TrialError("Missing observation capture identity.")
    coverage = {key: source[key] for key in ("version", "mode", "status", "capture_id", "capture_phase")}
    if source.get("reason") is not None:
        if not isinstance(source["reason"], str):
            raise TrialError("Invalid observation availability reason.")
        coverage["reason"] = source["reason"]
    # Unavailable envelopes name the open menu, which identifies a blocking screen.
    if coverage["status"] in ("transition", "unsupported") and source.get("menu") is not None:
        if not isinstance(source["menu"], str):
            raise TrialError("Invalid unavailable-observation menu name.")
        coverage["menu"] = source["menu"]
    if coverage["status"] == "transition":
        raise ObservationUnavailable(coverage)
    if coverage["status"] == "unsupported":
        raise TrialError(f"Unsupported world observation: {coverage.get('reason', 'unknown')}.")
    for key, length in (("viewport", 4), ("map_size", 2), ("tile_bounds", 4), ("framebuffer_size", 2)):
        value = source.get(key)
        if not isinstance(value, list) or len(value) != length or any(type(n) is not int for n in value):
            raise TrialError(f"Invalid observation {key}.")
        coverage[key] = list(value)
    size = source.get("tile_size")
    if type(size) is not int or size <= 0:
        raise TrialError("Invalid observation tile size.")
    coverage["tile_size"] = size
    for key in ("zoom", "ui_scale"):
        value = source.get(key)
        if type(value) not in (int, float) or not 0 < value < float("inf"):
            raise TrialError(f"Invalid observation {key}.")
        coverage[key] = value
    coverage["location"] = source.get("location")
    if coverage["location"] != raw["Player"]["Location"]:
        raise TrialError("Observation camera and player locations differ.")
    left, top, width, height = coverage["viewport"]
    map_width, map_height = coverage["map_size"]
    if min(width, height, map_width, map_height, *coverage["framebuffer_size"]) <= 0:
        raise TrialError("Observation dimensions must be positive.")
    menu_open = raw["CurrentMenuData"]["type"] != "No Menu"
    if menu_open != (coverage["status"] == "menu"):
        raise TrialError("Observation menu and coverage status differ.")
    if menu_open:
        expected = [0, 0, 0, 0]
    elif coverage["mode"] == "viewport":
        # Half-open pixel bounds include partial tiles, but not edge-only contact.
        expected = [max(0, min(map_width, left // size)), max(0, min(map_height, top // size)),
                    max(0, min(map_width, (left + width + size - 1) // size)),
                    max(0, min(map_height, (top + height + size - 1) // size))]
    else:
        x, y = point(raw["Player"]["Position"])
        expected = [max(0, min(map_width, x - 3)), max(0, min(map_height, y - 3)),
                    max(0, min(map_width, x + 4)), max(0, min(map_height, y + 4))]
    if coverage["tile_bounds"] != expected:
        raise TrialError("Observation tile bounds disagree with its coverage geometry.")
    return coverage


def boundary_exit_anchor(position, coverage, player_position):
    """Return the visible in-map anchor for a one-tile-outside warp, or None.

    Args:
        position: The original warp trigger's absolute tile coordinates.
        coverage: Validated version-three coverage metadata.
        player_position: Farmer coordinates used only by the radius-three control.

    Returns:
        An [x, y] boundary anchor when its edge segment is visible, otherwise None.

    Why:
        A visible map entrance can have an off-map trigger. Its label is semantic
        information about that entrance, not evidence of measured terrain outside it.
    """
    x, y = position
    width, height = coverage["map_size"]
    size = coverage["tile_size"]
    left, top, vw, vh = coverage["viewport"]
    if coverage["mode"] == "radius3":
        px, py = player_position
        if max(abs(x - px), abs(y - py)) > 3:
            return None
        left, top, vw, vh = (px - 3) * size, (py - 3) * size, 7 * size, 7 * size
    if x in (-1, width) and 0 <= y < height:
        edge = 0 if x == -1 else width * size
        if left <= edge <= left + vw and max(top, y * size) < min(top + vh, (y + 1) * size):
            return [0 if x == -1 else width - 1, y]
    if y in (-1, height) and 0 <= x < width:
        edge = 0 if y == -1 else height * size
        if top <= edge <= top + vh and max(left, x * size) < min(left + vw, (x + 1) * size):
            return [x, 0 if y == -1 else height - 1]
    return None


def view(raw):
    """Project raw StarDojo state into text, excluding images and save metadata.

    Legacy replies retain the radius-three projection. Version-three replies use
    validated coverage and require a complete ground rectangle. Boundary exit
    records supply a trigger and visible anchor, without inventing passability.
    Absolute coordinates preserve the existing memory and trace interfaces.
    """
    coverage = observation_coverage(raw)
    player, game = raw["Player"], raw["GameState"]
    x, y = point(player["Position"])

    def includes(pos):
        if coverage is None:
            return max(abs(pos[0] - x), abs(pos[1] - y)) <= VIEW_RADIUS
        left, top, right, bottom = coverage["tile_bounds"]
        return left <= pos[0] < right and top <= pos[1] < bottom

    labels = {"terrain_at_tile": "terrain", "object_at_tile": "object", "building_info": "building",
              "furniture_at_tile": "furniture", "npc_info": "person", "exit_info": "exit",
              "debris_at_tile": "debris", "crop_at_tile": "crop",
              # Sent by builds from December 7, 2026. A tree's class name is the same for
              # a sapling, a grown tree and a stump, large debris had no label at all, and
              # a cliff looked like any other blocked tile. Older builds omit all three.
              "tree_stage": "tree", "clump_at_tile": "clump", "blocked_by": "blocked_by"}
    visible = {}
    for tile in raw["SurroundingsData"]:
        if coverage is not None:
            position = tile.get("position")
            if (not isinstance(position, list) or len(position) != 2
                    or any(type(n) is not int for n in position)):
                raise TrialError("Observation ground coordinates must be integer pairs.")
        pos = tuple(tile["position"])
        if not includes(pos):
            continue
        if coverage is not None and pos in visible:
            raise TrialError("Observation contains a duplicate ground tile.")
        data = {label: tile[k] for k, label in labels.items() if tile.get(k)}
        if isinstance(tile.get("static_passable"), bool):
            data["static_passable"] = tile["static_passable"]
        diggable = "Diggable: True" in (tile.get("tile_properties") or "")
        # Viewport states the negative on every ground tile. With about 730 tiles
        # in view the model hoed unmarked ground in 14 of 20 replays of one decision,
        # and in 4 of 20 once each other tile said false (runs/20261126-hoe-replay).
        # Radius3 and legacy keep the mark-only form their recorded episodes used.
        if diggable or (coverage is not None and coverage["mode"] == "viewport"):
            data["diggable"] = diggable
        # The mod writes the game's Back-layer "Water T" flag as "Water: True".
        # Without it, the refill source the guide mentions is invisible.
        if "Water: True" in (tile.get("tile_properties") or ""):
            data["water"] = True
        visible[pos] = data
    if coverage is not None:
        left, top, right, bottom = coverage["tile_bounds"]
        if len(visible) != (right - left) * (bottom - top):
            raise TrialError("Observation is missing ground tiles within its declared coverage.")
    for crop in raw["Crops"]:
        pos = point(crop["position"])
        if pos in visible:
            visible[pos]["watered"] = crop["isWatered"]
            # The mod's ready_for_harvest is the game's own HoeDirt.readyForHarvest().
            # Builds before November 25 omit it, so absent means not reported. The tile
            # is marked only when true, and anything but a boolean is refused so that
            # a truthy string cannot mark an unready crop.
            ready = crop.get("ready_for_harvest")
            if ready is not None and type(ready) is not bool:
                raise TrialError("Invalid crop readiness flag.")
            if ready:
                visible[pos]["ready_to_harvest"] = True
            # growth_phases is the mod's count of growing phases (Crop.phaseDays without
            # its final harvest entry), and current_phase runs from 0 to that count.
            # Builds before the growth build omit the count, and a stage without its
            # total has no scale, so absent means nothing is shown. A ready crop already
            # carries its own mark and a dead crop will never advance.
            total = crop.get("growth_phases")
            if total is not None:
                phase = crop.get("current_phase")
                if (type(phase) is not int or type(total) is not int
                        or total < 1 or not 0 <= phase <= total):
                    raise TrialError("Invalid crop growth stage.")
                if not ready and not crop.get("isDead"):
                    visible[pos]["growth_stage"] = f"{phase} of {total}"
    for group, field, key in (("Buildings", "doorPosition", "door"), ("Furnitures", "position", "furniture_target")):
        for entry in raw[group]:
            if entry.get(field) and point(entry[field]) in visible:
                visible[point(entry[field])][key] = entry["name"]
    for warp in raw["Exits"]:
        pos = point(warp["position"])
        if includes(pos):
            visible.setdefault(pos, {})["exit"] = warp["target"]
        elif coverage is not None and coverage["status"] == "ready":
            anchor = boundary_exit_anchor(pos, coverage, (x, y))
            if anchor is not None and includes(anchor):
                visible[pos] = {"exit": warp["target"], "visibility_basis": "boundary_entrance", "anchor": anchor}
    menu = raw["CurrentMenuData"]
    menu_fields = ("type", "message", "dialogues", "chats", "responses", "shopMenuData", "ItemsInChest")
    inventory = []
    for index, item in enumerate(player["Inventory"]):
        slot = {"slot": index, "name": item["Name"], "quantity": item["Quantity"]}
        # An older mod omits WaterLeft. Only an observed zero means an empty can.
        if item.get("WaterLeft") is not None:
            slot["water_left"] = item["WaterLeft"]
        inventory.append(slot)
    # Counted here so the model need not count empty entries on every turn. A player sees
    # the same thing at a glance on the toolbar. On December 9, 2026 an episode spent about
    # 275 turns failing to harvest and pick up with every slot filled, and was told nothing.
    free_slots = sum(1 for slot in inventory if slot["name"] is None)
    if coverage is not None:
        visible = dict(sorted(visible.items(), key=lambda entry: (entry[0][1], entry[0][0])))
    return {"year": game["Year"], "season": game["Season"], "day": game["DayOfMonth"],
            "time": game["Time"], "weather": game["Weather"], "location": player["Location"],
            "position": [x, y], "facing": DIRECTIONS[player["FacingDirection"]],
            "health": player["Health"], "energy": player["Stamina"], "money": player["Money"],
            "selected_slot": player["CurrentInventory"]["Index"],
            "inventory": inventory, "free_slots": free_slots,
            "menu": {k: menu[k] for k in menu_fields if menu.get(k) is not None},
            "tiles": [{"position": list(pos), **data} for pos, data in visible.items()],
            **({"coverage": coverage} if coverage is not None else {})}


def observe(client):
    """Return one projected observation from the currently loaded live save."""
    return view(json.loads(client.observe()))


def observe_ready(client, *, delay=time.sleep, timeout=30):
    """Return a stable observation, allowing explicit v3 transitions to finish unpaused.

    Args:
        client: Game transport. Call only outside a paused decision.
        delay: Waiting function, injectable for offline game-boundary tests.
        timeout: Maximum seconds to keep retrying unavailable observations.

    Returns:
        A projected ready/menu world. Unsupported states and transport failures raise.
        On timeout the TrialError carries last_unavailable, the final coverage envelope.

    Why:
        Transition envelopes contain no world facts. They cannot supply decisions,
        memory updates, or movement validation, and a paused fade cannot complete.
    """
    deadline = time.monotonic() + timeout
    while True:
        try:
            return observe(client)
        except ObservationUnavailable as exc:
            client.resume_game()
            if time.monotonic() >= deadline:
                error = TrialError("Observation readiness deadline expired.")
                # Keep the mod's stated reason so the trace names what blocked the wait.
                error.last_unavailable = exc.coverage
                raise error from None
            delay(.1)


def require_start(state):
    """Require the agreed Year 1 Spring 1 farmhouse morning before spending a model call."""
    if not (state["year"] == 1 and state["season"] == "spring" and state["day"] == 1
            and 600 <= state["time"] < 1200 and state["location"] == "FarmHouse"
            and state["menu"]["type"] == "No Menu"):
        raise TrialError("Load a fresh Year 1 Spring 1 farmhouse morning and close all menus.")


def checked_finding(finding, fields, world):
    """
    Check one proposed finding and ground its tile links in the observation.

    Args:
        finding: The model's finding_update value, already known not to be None.
        fields: The chosen action's schema properties, which say whether tile links are enabled.
        world: The observation the model saw. Its listed tiles are the only ones a link may name.

    Returns:
        The finding, with any tile references replaced by area-qualified snapshots.

    Why:
        Every way a finding can be wrong raises ValueError from one place, so validate can
        turn any of them into a dropped edit without knowing the individual rules.
    """
    if (not isinstance(finding, dict) or finding.keys() not in ({"slot", "text"}, {"slot", "text", "tiles"})
            or type(finding["slot"]) is not int or finding["slot"] not in range(FINDING_SLOTS)
            or not isinstance(finding["text"], str) or len(finding["text"]) > FINDING_LIMIT):
        raise ValueError("A finding update requires slot 0–3 and at most 160 characters of text.")
    finding_schema = fields["finding_update"]["anyOf"][1]["properties"]
    if "tiles" in finding and "tiles" not in finding_schema:
        raise ValueError("Tile links are disabled.")
    if "tiles" in finding and not isinstance(finding["tiles"], list):
        raise ValueError("Finding tiles must be a list.")
    if finding.get("tiles") and not finding["text"]:
        raise ValueError("An empty finding cannot link tiles.")
    if finding.get("tiles"):
        # A copy, so the proposed value kept for the trace still holds the model's own references.
        finding = {**finding, "tiles": link_tiles(finding["tiles"], world)}
    return finding


def checked_steps(edit, listed):
    """
    Check one proposed step edit against the list it would change.

    Args:
        edit: The model's step_updates value, already known not to be None.
        listed: The notebook's steps as they stand, {"open": [...], "closed": [...], "next_id": int}.

    Returns:
        The same edit when it is valid, or None when both of its lists are empty, which
        edits nothing.

    Why:
        The edit is accepted or dropped whole. Applying the valid part of a faulty edit
        would leave the notebook in a state the model did not ask for and was not told
        about. Every rule lives here, so there is one place a step edit can be refused,
        and each refusal names its own reason because the model is shown it.
    """
    if (not isinstance(edit, dict) or edit.keys() != {"add", "close"}
            or not isinstance(edit["add"], list) or not isinstance(edit["close"], list)):
        raise ValueError("Step updates require an add list of texts and a close list of ids.")
    closing = edit["close"]
    open_ids = {step["id"] for step in listed["open"]}
    # type() and not isinstance: True is an int in Python and must not close step 1.
    if any(type(step_id) is not int or step_id not in open_ids for step_id in closing):
        raise ValueError("A step can be closed only by the id of an open step.")
    if len(set(closing)) != len(closing):
        raise ValueError("A step cannot be closed twice in one update.")
    adding = edit["add"]
    if any(not isinstance(text, str) or not 1 <= len(text) <= STEP_LIMIT for text in adding):
        raise ValueError(f"An added step requires 1 to {STEP_LIMIT} characters of text.")
    # Closes apply before adds, so a step closed in this update no longer counts as open.
    still_open = [step["text"] for step in listed["open"] if step["id"] not in closing]
    if len(set(adding)) != len(adding) or any(text in still_open for text in adding):
        raise ValueError("An added step must differ from every open step.")
    if len(still_open) + len(adding) > STEP_OPEN_LIMIT:
        raise ValueError(f"At most {STEP_OPEN_LIMIT} steps can be open. Close one before adding another.")
    return edit if adding or closing else None


def validate(response, state, *, decision_world=None, schemas=SCHEMAS, allowed_areas=None, steps=None,
             locked_plan=None, move_radius=MOVE_RADIUS):
    """Decode exactly one allowed model action and check its arguments against the observed world.

    Return (name, arguments, notebook edit, dropped edits). Ground links in decision_world,
    the paused observation shown to the model, while checking actions against the live state.
    allowed_areas, when given, names the only areas the episode may enter: a move onto a
    tile whose exit label names any other area is refused like any other invalid action.

    A notebook edit that fails its own checks never rejects the action. It is left out of the
    edit and listed in dropped edits as {field, reason, proposed}, each field judged on its
    own. A menu observation lists no tiles, so a tile-linked finding sent with close_menu
    used to reject the whole action. An invalid action still raises ValueError, and then no
    edit is applied at all.

    steps is the notebook's current step list. A step edit closes steps by id, so it can
    only be judged against the list it would change. It is needed only when the step
    list is on.

    locked_plan is given only on a turn when the plan interval keeps the plan closed. It is
    {"text": the plan as it stands, "reason": why a replacement is refused}. A different
    plan is then dropped with that reason. The same text sent again is no replacement and
    is left out without being reported.

    move_radius is the most tiles a move may cover on each axis, or MOVE_TO_VIEW. With
    MOVE_TO_VIEW only the rules below it remain: the target must be a listed tile, in the
    decision observation as well, and not a closed exit.
    """
    calls = [item for item in response["output"] if item.get("type") == "function_call"]
    if len(calls) != 1 or not isinstance(calls[0].get("name"), str) or calls[0]["name"] not in schemas:
        raise ValueError("Expected one registered action.")
    name = calls[0]["name"]
    if not isinstance(calls[0].get("arguments"), str):
        raise ValueError("Expected JSON action arguments.")
    args = json.loads(calls[0]["arguments"])
    fields = schemas[name]
    if not isinstance(args, dict) or args.keys() != fields.keys():
        raise ValueError("Wrong arguments for the chosen action.")
    plan, finding = args.pop("current_plan", None), args.pop("finding_update", None)
    dropped = []
    if plan is not None and (not isinstance(plan, str) or len(plan) > NOTE_LIMIT):
        dropped.append({"field": "current_plan", "proposed": plan,
                        "reason": "Current plan must be null or at most 300 characters."})
        plan = None
    if plan is not None and locked_plan is not None:
        if plan != locked_plan["text"]:
            dropped.append({"field": "current_plan", "proposed": plan, "reason": locked_plan["reason"]})
        plan = None
    if finding is not None:
        try:
            finding = checked_finding(finding, fields, state if decision_world is None else decision_world)
        except ValueError as exc:
            dropped.append({"field": "finding_update", "reason": str(exc), "proposed": finding})
            finding = None
    step_edit = args.pop("step_updates", None)
    if step_edit is not None:
        try:
            step_edit = checked_steps(step_edit, empty_steps() if steps is None else steps)
        except ValueError as exc:
            dropped.append({"field": "step_updates", "reason": str(exc), "proposed": step_edit})
            step_edit = None
    menu = state["menu"]
    if menu["type"] != "No Menu" and name not in ("choose_option", "close_menu", "wait"):
        raise ValueError("A menu is open.")
    if name == LIST_ACTION:
        # Only the first input can be judged now. Each later one is judged by check_action
        # against the game as it stands when its turn comes, which this state cannot show.
        args = {"inputs": checked_inputs(args["inputs"])}
        first, first_args = split_input(args["inputs"][0])
        check_action(first, first_args, LIST_INPUTS[first], state, decision_world=decision_world,
                     allowed_areas=allowed_areas, move_radius=move_radius)
    else:
        check_action(name, args, fields, state, decision_world=decision_world,
                     allowed_areas=allowed_areas, move_radius=move_radius)
    edit = None if plan is None and finding is None and step_edit is None else (plan, finding, step_edit)
    return name, args, edit, dropped


def checked_inputs(inputs):
    """Check the shape of a do_in_order list and return it unchanged.

    Args:
        inputs: The model's list. Each entry should be {"action": name, ...that input's arguments}.
    Returns:
        The same list, once every entry names an allowed input with exactly its arguments.
    Raises:
        ValueError: When the list is empty, too long, or holds a malformed entry.
    Why:
        The provider's strict mode should already refuse these. The runner checks again
        because a refused reply costs one turn, while a malformed input sent to the game
        could do something the model did not ask for.
    """
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= INPUT_LIST_LIMIT:
        raise ValueError(f"A list holds 1 to {INPUT_LIST_LIMIT} inputs.")
    for item in inputs:
        if not isinstance(item, dict) or item.get("action") not in LIST_INPUTS:
            raise ValueError("A list holds only move, choose_item, use and interact.")
        if item.keys() != {"action", *LIST_INPUTS[item["action"]]}:
            raise ValueError("Wrong arguments for an input in the list.")
    return inputs


def split_input(item):
    """Return (action name, arguments) for one checked entry of a do_in_order list."""
    return item["action"], {key: value for key, value in item.items() if key != "action"}


def check_action(name, args, fields, state, *, decision_world=None, allowed_areas=None, move_radius=MOVE_RADIUS):
    """Check one game action's arguments against the observed world, or raise ValueError.

    Args:
        name: The action, for example "move".
        args: Its game arguments only, with any notebook fields already removed.
        fields: The schema properties of those arguments.
        state: The live observation the action would be sent from.
        decision_world: The observation the model decided from, or None when the action
            is a later input of a list and the model saw no observation of this moment.
        allowed_areas: The only areas the episode may enter, or None for no limit.
        move_radius: The most tiles a move may cover on each axis, or MOVE_TO_VIEW.
    Returns:
        None. The action is acceptable when nothing is raised.
    Why:
        These checks were the second half of validate. A list sends inputs the game has
        changed under since the reply was written, so each must be checked again at the
        moment it is sent, and one function keeps both moments to the same rules.
    """
    menu = state["menu"]
    for k, value in args.items():
        if fields[k] == INTEGER and type(value) is not int:
            raise ValueError("Expected an integer.")
        if fields[k] == DIR and value not in DIRECTIONS:
            raise ValueError("Unknown direction.")
    if name == "move":
        x, y = state["position"]
        dx, dy = args["dx"], args["dy"]
        if move_radius != MOVE_TO_VIEW and max(abs(dx), abs(dy)) > move_radius:
            # "three" is spelled out because recorded episodes were sent that wording.
            limit = "three" if move_radius == MOVE_RADIUS else move_radius
            raise ValueError(f"Move offsets must each be within {limit} tiles.")
        # Two messages since December 10, 2026. One message covered both cases, and an
        # episode aimed 45 moves at the farmhouse from out of its view without learning why.
        if (dx, dy) == (0, 0):
            raise ValueError("A move must target a different tile.")
        if not any(tile["position"] == [x + dx, y + dy] for tile in state["tiles"]):
            raise ValueError("That tile is not in the current observation. A move can only target a "
                             "listed tile, so a far place takes several moves.")
        if decision_world is not None and not any(
                tile["position"] == [x + dx, y + dy] for tile in decision_world["tiles"]):
            raise ValueError("Move target was not listed in the decision observation.")
        if allowed_areas is not None:
            # An exit tile is labelled with the area it leads to (see view). The label is the
            # only evidence available before the move, so this refuses labelled exits only.
            # require_area catches any area change that happens without one.
            leads_to = next((tile.get("exit") for tile in state["tiles"]
                             if tile["position"] == [x + dx, y + dy]), None)
            if leads_to is not None and leads_to not in allowed_areas:
                raise ValueError(f"The exit to {leads_to} is closed. "
                                 f"This episode is limited to {' and '.join(allowed_areas)}.")
    if name == "choose_item" and not 0 <= args["slot_index"] < len(state["inventory"]):
        raise ValueError("Unknown inventory slot.")
    if name == "wait" and not 1 <= args["seconds"] <= 20:
        raise ValueError("Wait duration must be 1 to 20 seconds.")
    if name == "choose_option":
        # A naming screen offers one choice, to keep the suggested name. The mod reports it
        # under responses, as it does a question's answers.
        options = {"DialogueBox": "responses", "NamingMenu": "responses",
                   "ShopMenu": "shopMenuData", "Chest": "ItemsInChest"}
        entries = menu.get(options.get(menu["type"]), [])
        if not 1 <= args["index"] <= len(entries):
            raise ValueError("Choose a listed one-based option.")


def list_stop(name, args, before, after, effects):
    """Say why a do_in_order list must end after this input, or return None to go on.

    Args:
        name: The input just carried out.
        args: Its arguments.
        before: The observation it was sent from.
        after: The observation after it.
        effects: Its observed effects, with the target described for a use or interact.
    Returns:
        A sentence for the model's log, or None when the next input may be sent.
    Why:
        The model wrote the list from one observation. Each rule names a result it could
        not have counted on, so the choice of what to do next goes back to the model.
        The runner only stops. It never corrects an input or picks another.

        Recorded tool uses show why the last rule looks at the target tile. In the
        episode of December 10 a swing at bare ground still cost energy, so only 9 of 654
        uses were flagged as changing nothing, while 27 more hit an empty tile. A swing
        at a tree that is not yet felled also leaves its tile unchanged, and that one
        must be allowed to repeat. The two differ only in whether the tile holds anything.
        A tool that cannot break what it hits is not caught, and the list's length bounds
        that waste.
    """
    if after["day"] != before["day"]:
        return "The day changed."
    if after["location"] != before["location"]:
        return "The area changed."
    if after["menu"]["type"] != "No Menu":
        return "A menu opened."
    if name == "move":
        x, y = before["position"]
        if after["position"] != [x + args["dx"], y + args["dy"]]:
            return "The move did not end on its target."
    if name in ("use", "interact"):
        if effects.get("no_observed_change"):
            return f"The {name} changed nothing."
        target = effects["target"]
        bare = target["facts"] is None or set(target["facts"]) <= BARE_TILE_FACTS
        if bare and target.get("changed") is False:
            return f"The {name} met a tile with nothing on it and left it unchanged."
    return None


def empty_steps():
    """Return a step list with nothing added yet. Ids start at 1 and only rise."""
    return {"open": [], "closed": [], "next_id": 1}


def empty_notebook(steps=False):
    """Return independent empty memory for one episode, with stable finding slots.

    The steps list exists only when that feature is on, so the notebook of every other
    condition keeps the shape its traces recorded.
    """
    notebook = {"current_plan": "", "findings": [None] * FINDING_SLOTS}
    if steps:
        notebook["steps"] = empty_steps()
    return notebook


def plan_state(written, turn, first_of_day):
    """
    Say when the plan was written and from which turn it can be replaced.

    Args:
        written: None before any plan is written, else (turn, day) of the last replacement.
        turn: The turn about to be decided.
        first_of_day: Whether this is the first turn decided on its game day.

    Returns:
        (shown, open): shown is {"written_turn", "written_day", "next_edit_turn"} for the
        notebook, and open is whether a replacement sent on this turn is applied.

    Why:
        One function gives both the model's view and the runner's rule, so what the model
        is told about the next edit can never differ from what the runner enforces.
    """
    if written is None:
        return {"written_turn": None, "written_day": None, "next_edit_turn": turn}, True
    next_turn = written[0] + PLAN_INTERVAL
    shown = {"written_turn": written[0], "written_day": written[1], "next_edit_turn": next_turn}
    return shown, first_of_day or turn >= next_turn


def shown_steps(listed):
    """
    Return the part of the step list the model is shown.

    Args:
        listed: The notebook's steps, {"open": [...], "closed": [...], "next_id": int}.

    Returns:
        {"open": [...], "closed": [...]}, the same entries without the runner's counter.

    Why:
        next_id is the runner's bookkeeping. The model closes steps by the ids it can see
        and never chooses an id, so the counter would be noise in every request.
    """
    return {"open": listed["open"], "closed": listed["closed"]}


def step_changes(notebook, turn):
    """
    List the steps added and closed on one turn, for the trace.

    Args:
        notebook: The notebook after the turn's edit was applied.
        turn: The turn of that edit.

    Returns:
        {"added": [...], "closed": [...]} with whole entries, or None when the turn
        changed no step.

    Why:
        Only the ten most recently closed steps stay in the notebook. The trace must hold
        every step in full, so that one which scrolled out of view can still be counted.
        The runner stamps each entry with its turn, so the stamps identify this turn's work.
    """
    listed = notebook["steps"]
    added = [step for step in listed["open"] if step["added_turn"] == turn]
    closed = [step for step in listed["closed"] if step["closed_turn"] == turn]
    return {"added": added, "closed": closed} if added or closed else None


def update_steps(listed, edit, turn, day):
    """
    Apply a validated step edit: close first, then add.

    Args:
        listed: The step list before the edit.
        edit: {"add": [text, ...], "close": [id, ...]}, already passed by checked_steps.
        turn: The turn of the edit, stamped on every step it adds or closes.
        day: The game day, stamped beside the turn.

    Returns:
        A new step list. The input is not changed.

    Why:
        The stamps are written here by the runner and nowhere by the model. A closed step
        keeps its text and both pairs of stamps, which is what lets a later turn see that
        a goal was already set and already closed.
    """
    closing = set(edit["close"])
    closed = listed["closed"] + [{**step, "closed_turn": turn, "closed_day": day}
                                 for step in listed["open"] if step["id"] in closing]
    still_open = [step for step in listed["open"] if step["id"] not in closing]
    next_id = listed["next_id"]
    for text in edit["add"]:
        still_open.append({"id": next_id, "text": text, "added_turn": turn, "added_day": day})
        next_id += 1
    # Oldest first. Older closed steps leave the notebook and stay in the trace.
    return {"open": still_open, "closed": closed[-STEP_CLOSED_SHOWN:], "next_id": next_id}


def update_notebook(notebook, edit, turn, day=None):
    """Apply a validated edit, preserving prior snapshots for trustworthy traces.

    notebook is the last accepted memory, edit contains an optional plan, finding and step
    edit, and turn dates the write. day is the game day, stamped on each step the edit
    adds or closes. Steps survive across days.
    """
    if edit is None:
        return notebook
    plan, finding, steps = edit
    if steps is not None:
        notebook = {**notebook, "steps": update_steps(notebook["steps"], steps, turn, day)}
    slots = notebook["findings"].copy()
    if finding is not None:
        entry = {"text": finding["text"], "written_turn": turn}
        if finding.get("tiles"):
            entry["tiles"] = [{**tile, "last_seen_turn": turn} for tile in finding["tiles"]]
        slots[finding["slot"]] = entry if finding["text"] else None
    return {**notebook, "current_plan": notebook["current_plan"] if plan is None else plan, "findings": slots}


def settle(client):
    """Wait for the mod's action readiness and then return a fresh observation.

    A read-only tile query waits through tool animations and fades that observe() can skip.
    """
    state = observe_ready(client)
    tile = state["position"]
    if json.loads(client.get_tile_info(*tile))["position"] != tile:
        raise TrialError("Could not verify readiness after the action.")
    return observe_ready(client)


def settle_camera(client, state, delay=time.sleep, *, stable_for=.3, timeout=2.0):
    """Wait unpaused for sampled player/camera geometry to stop changing after an action.

    Args:
        client: Local game transport, already through the action-readiness barrier.
        state: Fresh version-three observation from that barrier.
        delay: Waiting function, injectable with the clock for offline checks.
        stable_for: Seconds of matching sampled geometry required before returning.
        timeout: Settling budget in seconds, separate from action readiness and
            transport timeouts. A blocking transport call may overrun this budget,
            but its late response must never be accepted as settled.

    Returns:
        (latest world, trace diagnostics). Menus return without a camera wait
        because they expose no fresh ground tiles. Expiry raises TrialError.

    Why:
        Movement, interaction and menu closure can precede native player/camera motion.
        Waiting preserves game behavior without forcing a snap or guessing its target.
        Intermediate observations are not returned to memory or model inference.
    """
    if not 0 < stable_for < timeout:
        raise ValueError("Camera stable interval must be positive and below its timeout.")
    started = time.monotonic()
    deadline = started + timeout
    previous = None
    unchanged_since = started
    observations = 1
    mode = state["coverage"]["mode"]
    while True:
        now = time.monotonic()
        diagnostics = {"wait_ms": round((now - started) * 1000, 2),
                       "stable_interval_ms": stable_for * 1000, "observations": observations}
        if now >= deadline:
            error = TrialError("Camera settling deadline expired after action.")
            error.camera_settle = {"status": "timeout", **diagnostics}
            raise error
        if state is not None:
            coverage = state.get("coverage", {})
            if coverage.get("version") != 3 or coverage.get("mode") != mode:
                raise TrialError("Camera settling requires the same versioned observation mode.")
            if coverage["status"] == "menu":
                return state, {"status": "menu", **diagnostics}
            geometry = (state["location"], tuple(state["position"]),
                        tuple(coverage["viewport"]), tuple(coverage["map_size"]),
                        coverage["zoom"], coverage["ui_scale"], tuple(coverage["framebuffer_size"]))
            if geometry != previous:
                previous = geometry
                unchanged_since = now
            elif now - unchanged_since >= stable_for:
                return state, {"status": "stable", **diagnostics}
        delay(min(.05, max(0, deadline - time.monotonic())))
        if time.monotonic() >= deadline:
            continue
        observations += 1
        try:
            state = observe(client)
        except ObservationUnavailable:
            # A transition invalidates the preceding stable interval. Do not
            # invoke observe_ready here: it would introduce a second deadline.
            state = None
            previous = None
            client.resume_game()


def settle_menu(client, state, delay=time.sleep, *, stable_for=.3, timeout=2.0):
    """Wait unpaused until the reported menu stops changing after a dialogue was dismissed.

    Args:
        client: Local game transport, already through the action-readiness barrier.
        state: Fresh observation from that barrier.
        delay: Waiting function, injectable with the clock for offline checks.
        stable_for: Seconds the reported menu must stay the same before returning.
        timeout: Settling budget in seconds for a menu that keeps changing. Expiry
            raises TrialError. Time in which no observation is available, such as a
            fade or a scene playing on, is not part of it: observe_ready bounds that.

    Returns:
        (latest world, trace diagnostics). The world may still show the dialogue: some
        dialogues need a second press, and that is for the model to see and decide.
        The diagnostics count the transitions waited through.

    Why:
        The game can keep reporting a dialogue for a moment after it was answered or
        closed. The runner pauses the game straight after observing, so the model was
        shown the dialogue, the dialogue then vanished, and the guard stopped the
        episode on the difference (second farm episode, 2026-11-23). Sampling until
        the menu holds still gives the model the state it will actually act on. This
        only observes. It never presses again.
    """
    if not 0 < stable_for < timeout:
        raise ValueError("Menu stable interval must be positive and below its timeout.")
    started = time.monotonic()
    deadline = started + timeout
    unchanged_since = started
    observations = 1
    transitions = 0
    while True:
        now = time.monotonic()
        diagnostics = {"wait_ms": round((now - started) * 1000, 2),
                       "stable_interval_ms": stable_for * 1000, "observations": observations,
                       "transitions": transitions}
        if now - unchanged_since >= stable_for:
            return state, {"status": "stable", **diagnostics}
        if now >= deadline:
            error = TrialError("Menu settling deadline expired after action.")
            error.menu_settle = {"status": "timeout", **diagnostics}
            raise error
        delay(.05)
        observations += 1
        try:
            fresh = observe(client)
        except ObservationUnavailable:
            # A fade, or a scene playing on, is not a menu that will not settle. It is
            # waited out under observe_ready's own limit, and the budget for the menu
            # starts again from the state that follows. Until December 2026 the time
            # counted against this budget, which a scene of more than two seconds spent.
            fresh = observe_ready(client, delay=delay)
            transitions += 1
            state = fresh
            unchanged_since = time.monotonic()
            deadline = unchanged_since + timeout
            continue
        if fresh["menu"] != state["menu"]:
            unchanged_since = time.monotonic()
        state = fresh


def dispatch(client, name, args, before, delay):
    """Execute the validated action and return (observed state, execution details).

    Only an answer to a question dialogue receives one bounded second press, and only
    when the first visibly did nothing. Ordinary actions and lost replies are never replayed.

    Why the second press:
        The mod spends the first press on a freshly opened question revealing its text
        (or ignores it while the box animates or its safety timer runs). The game is
        paused while the model thinks, so that never finishes on its own. All 48 archived
        sleep confirmations needed the second press, and the live preflight of 2026-11-24
        showed the same for No. One action by the model must be one answer in the game.

    Known risk, accepted on 2026-11-24 for Farm and FarmHouse:
        The repeat assumes that an unchanged observation means the first press had no
        effect. A dialogue whose answer has a hidden effect and then shows the identical
        question again would be answered twice. None is known in these two areas.
        Reconsider this before the model is allowed into a new area or given a new kind
        of dialogue (shops and characters in particular).
    """
    details = {}
    if name == "move":
        details["path_reply"] = client.move_offset(args["dx"], args["dy"])
    elif name == "open_map":
        client.open_map()
        after = observe_ready(client, delay=delay)
        if after["menu"]["type"] != "Map":
            raise TrialError("StarDojo did not confirm the map tab.")
        return after, details
    elif name == "choose_item":
        client.choose_item(args["slot_index"])
    elif name in ("use", "interact"):
        operation = client.use if name == "use" else client.interact
        reply = operation(DIRECTIONS.index(args["direction"]))
        # "Message received" is the mod's default for an action with nothing to report.
        if reply not in (None, DEFAULT_REPLY):
            details["action_result"] = reply
    elif name == "close_menu":
        client.exit_menu()
    elif name == "wait":
        delay(args["seconds"])
    elif name == "choose_option":
        menu, index = before["menu"], args["index"]
        if menu["type"] == "Chest":
            stack = menu["ItemsInChest"][index - 1]
            client.take_stack(index - 1, stack["Quantity"])
        elif menu["type"] == "ShopMenu":
            client.choose_option(index, 1)
        else:
            try:
                yes = sleep_choice(menu)
            except TrialError:
                yes = None
            client.choose_option(index)
            if menu["type"] == "DialogueBox" and menu.get("responses"):
                # 1.2 s is the live-tested interval of the sleep confirmation. It lets the
                # question finish opening so that a second press can register.
                delay(1.2)
                check = observe_ready(client, delay=delay)
                if all(check[k] == before[k] for k in ("year", "season", "day", "location", "position", "menu")):
                    client.choose_option(index)
                    # The sleep key predates the general rule and is kept so that old and
                    # new traces can be read the same way.
                    details["same_sleep_question_confirmed_twice" if index == yes
                            else "option_confirmed_twice"] = True
            if index == yes:
                details["sleep_selected"] = True
                deadline = time.monotonic() + 30
                while check["day"] == before["day"]:
                    if time.monotonic() >= deadline:
                        raise TrialError("Sleep was selected but the next morning could not be verified.")
                    delay(.3)
                    check = observe_ready(client, delay=delay)
    after = settle(client)
    # A sleep confirmation has already waited for the next morning above.
    if (name in ("close_menu", "choose_option") and "sleep_selected" not in details
            and before.get("menu", {}).get("type") == "DialogueBox"):
        after, details["menu_settle"] = settle_menu(client, after, delay)
    if name in ("move", "interact", "close_menu") and after.get("coverage", {}).get("version") == 3:
        after, details["camera_settle"] = settle_camera(client, after, delay)
    return after, details


def changes(before, after):
    """Describe observable action effects without giving a reward or crediting unobserved tiles."""
    effects = {k: after[k] for k in ("day", "time", "location", "position", "facing", "selected_slot",
                                     "money", "energy", "health", "inventory", "menu") if after[k] != before[k]}
    if before["location"] == after["location"]:
        old = {tuple(t["position"]): t for t in before["tiles"]}
        changed = [t for t in after["tiles"] if tuple(t["position"]) in old and old[tuple(t["position"])] != t]
        if changed:
            effects["changed_tiles"] = changed
    return effects


def describe_target(effects, before, after, direction):
    """Add the tile a use or interact aimed at, and say explicitly when nothing changed.

    Args:
        effects: Output of changes(before, after) for this action.
        before: Observation the action was taken from.
        after: Observation after the action.
        direction: up, right, down or left, as chosen by the model.
    Returns:
        A new effects dict with "target" and, when only facing changed, "no_observed_change".
    Why:
        Empty effects were ambiguous: nothing there, a misaimed direction, or a failed
        action. The target's facts show what was aimed at. facts is None when that tile
        was not listed, which differs from a listed tile with no features ({}).
    """
    dx, dy = OFFSETS[direction]
    position = [before["position"][0] + dx, before["position"][1] + dy]

    def facts(world):
        return next(({k: v for k, v in tile.items() if k != "position"}
                     for tile in world["tiles"] if tile["position"] == position), None)

    target = {"position": position, "facts": facts(before)}
    # After an area change, the same coordinates describe a different place.
    if before["location"] == after["location"]:
        target["changed"] = facts(after) != target["facts"]
    described = {**effects, "target": target}
    if set(effects) <= {"facing"}:
        described["no_observed_change"] = True
    return described


def log_line(action, before, after, effects, details, dropped):
    """
    Write one step-log line for a dispatched action: what changed, not what the world holds.

    Args:
        action: {"turn", "action", "args"} as dispatched.
        before: Observation the action was taken from.
        after: Observation after the action.
        effects: Output of changes(before, after), with describe_target applied for use and interact.
        details: The dispatcher's report, such as path_reply, action_result and sleep_selected.
        dropped: Notebook edits dropped on this turn, as validate returned them.

    Returns:
        A dict with turn, day, time, action and args, then only the keys that apply.

    Why:
        A recent_actions entry repeats the whole inventory and whole tiles, up to 1,200
        characters, which is affordable for five entries and not for a hundred. Every
        fact here was already in that entry or in the observation, so the log shows the
        model nothing new, only more of its own past.

        Left out on purpose (owner's decision, December 3, 2026), to be restored if a
        trace shows the model needed them:
        - facing. The current facing is in the world.
        - The target tile's facts before the action, except when nothing changed, where
          they explain the failure. When something changed, tiles shows what.
        A menu is reduced to its type, but a dialogue's text is kept, because nothing
        else recalls what a past dialogue said.
    """
    line = {"turn": action["turn"], "day": after["day"], "time": after["time"],
            "action": action["action"], "args": action["args"]}
    for key in ("location", "position", "selected_slot", "money", "energy"):
        if key in effects:
            line[key] = effects[key]
    if "inventory" in effects:
        def held(world):
            counts = Counter()
            for item in world["inventory"]:
                if item["name"]:
                    counts[item["name"]] += item["quantity"]
            return counts
        old, new = held(before), held(after)
        items = {name: new[name] - old[name] for name in sorted(old.keys() | new.keys()) if new[name] != old[name]}
        if items:
            line["items"] = items
        def water(world):
            return {item["name"]: item["water_left"] for item in world["inventory"] if "water_left" in item}
        # By name, so a second container of water would not be confused with the first.
        water_left = {name: left for name, left in water(after).items() if water(before).get(name) != left}
        if water_left:
            line["water_left"] = water_left
    if "menu" in effects:
        line["menu"] = effects["menu"]["type"]
        if effects["menu"].get("dialogues"):
            line["dialogue"] = effects["menu"]["dialogues"]
    if "target" in effects:
        line["target"] = effects["target"]["position"]
    if "changed_tiles" in effects:
        old_tiles = {tuple(tile["position"]): tile for tile in before["tiles"]}
        tiles = []
        for tile in effects["changed_tiles"]:
            old = old_tiles[tuple(tile["position"])]
            # A field the tile no longer has is shown as null, which differs from unchanged.
            # The tile's own keys first, then the ones it lost: a list and not a set union,
            # whose order would differ from one run of Python to the next.
            keys = list(tile) + [key for key in old if key not in tile]
            tiles.append({"position": tile["position"],
                          **{key: tile.get(key) for key in keys if tile.get(key) != old.get(key)}})
        line["tiles"] = tiles[:LOG_TILE_LIMIT]
        if len(tiles) > LOG_TILE_LIMIT:
            line["more_tiles_changed"] = len(tiles) - LOG_TILE_LIMIT
    if effects.get("no_observed_change"):
        line["no_observed_change"] = True
        line["target_facts"] = effects["target"]["facts"]
    # Settling is runner timing evidence, not model-facing action feedback.
    line.update({key: value for key, value in details.items() if key not in ("camera_settle", "menu_settle")})
    if dropped:
        line["notebook_edit_dropped"] = [{"field": d["field"], "reason": d["reason"]} for d in dropped]
    return line


def add_day(observed, day):
    """
    Make sure the observed facts hold an entry for a day the model is playing.

    Args:
        observed: The facts so far, a list of one dict per day in day order.
        day: The game day of the current observation.

    Returns:
        The same list when the day is present, otherwise a new list with {"day": day} added.

    Why:
        A day on which nothing changed must read as played and empty. Without its entry
        it would look the same as a day not yet reached, and those are different facts.
    """
    if any(entry["day"] == day for entry in observed):
        return observed
    return observed + [{"day": day}]


def add_facts(observed, line, before):
    """
    Add one step-log line's changes to the count for its day.

    Args:
        observed: The facts so far, a list of one dict per day in day order.
        line: The action's step-log line, as log_line built it.
        before: Observation the action was taken from. A line carries only the new money
            and the new water level, so the amounts before are read from here.

    Returns:
        A new list. The entry for the line's day gains the line's item changes, money
        change, named tile changes, refills and game report. Keys with nothing to count
        are absent.

    Why:
        Completion is taken from game state and not from the model's claim. Every number
        here is a sum over step-log lines, and a line restates an action result the model
        was shown, so nothing can enter that the model could not have observed. A state of
        the world, such as seeds still held or crops still dry, is not a change after an
        action and so cannot be counted. That is what keeps the evaluator's measures out.
        The line is dated by the observation after the action, so a payment that arrives
        overnight is counted on the morning the model saw it.
    """
    observed = add_day(observed, line["day"])
    entry = next(entry for entry in observed if entry["day"] == line["day"])
    # Copied two levels deep, so an earlier request's recorded notebook is never changed.
    new = {key: ({name: dict(count) if isinstance(count, dict) else count for name, count in value.items()}
                 if isinstance(value, dict) else value) for key, value in entry.items()}
    for name, change in line.get("items", {}).items():
        counts = new.setdefault("items", {}).setdefault(name, {})
        direction = "entered_inventory" if change > 0 else "left_inventory"
        counts[direction] = counts.get(direction, 0) + abs(change)
    if "money" in line:
        new["money_change"] = new.get("money_change", 0) + line["money"] - before["money"]
    for tile in line.get("tiles", []):
        for name, changed in TILE_FACTS:
            if changed(tile):
                new[name] = new.get(name, 0) + 1
    # A refill is a water level that rose. Water spent is not counted here: the level is
    # in every observation, and a pour that watered a crop is already counted as watered.
    held_before = {item["name"]: item["water_left"] for item in before["inventory"] if "water_left" in item}
    for name, left in line.get("water_left", {}).items():
        if name in held_before and left > held_before[name]:
            new["refills"] = new.get("refills", 0) + 1
    # Only the game's own words are counted. None and other values are not a report.
    if isinstance(line.get("action_result"), str):
        results = new.setdefault("action_results", {})
        results[line["action_result"]] = results.get(line["action_result"], 0) + 1
    ordered = {key: new[key] for key in FACT_ORDER if key in new}
    return [ordered if item is entry else item for item in observed]


def facts_while_open(lines, step):
    """
    Count what the runner saw change while one closed step was open.

    Args:
        lines: The episode's step-log lines so far, oldest first, as (line, before) pairs.
            before holds the money and inventory the action was taken from (see add_facts).
        step: The closed step, with its added_turn, added_day and closed_turn.

    Returns:
        Facts in the shape of the observed field, one entry per day, counted over the
        actions from the turn the step was added through the turn it was closed.

    Why:
        A close is the model's claim. The runner does not judge it. It puts its own count
        beside the claim, from the same lines and the same function as the day's facts, so
        the same guard holds: nothing is counted that the model was not shown. Both end
        turns are counted. The action sent with the add was taken with the step in mind.
        The action sent with the close is usually the one that finishes the step: in the
        replay of December 3 four of five gift steps were closed by the action that took
        the seeds, and a span that left it out would have shown them as empty. The day
        the step was added is always listed, so a step with nothing counted reads as open
        and empty, not as unknown.
    """
    observed = add_day([], step["added_day"])
    for line, before in lines:
        if step["added_turn"] <= line["turn"] <= step["closed_turn"]:
            observed = add_facts(observed, line, before)
    return observed


def stamp_closed_steps(listed, lines, turn):
    """
    Give each step closed on this turn its count of what changed while it was open.

    Args:
        listed: The step list after this turn's edit.
        lines: The episode's step-log lines, including this turn's when its action ran.
        turn: The turn just played.

    Returns:
        A new step list in which the steps closed on this turn carry observed_while_open.
        Steps closed earlier keep the count they were given.

    Why:
        The count must include the closing action, whose result exists only after it has
        run, so the stamp is written here and not when the edit is applied. The model
        first sees a closed step on the next turn, by which time the stamp is in place.
        The trace's dispatch event is written before the action and so holds the close
        without the stamp. The next request's notebook holds it with the stamp.
    """
    closed = [{**step, "observed_while_open": facts_while_open(lines, step)} if step["closed_turn"] == turn else step
              for step in listed["closed"]]
    return {**listed, "closed": closed}


def calendar(state, previous, stop_day=STOP_DAY):
    """
    Validate that the date advanced normally and report whether the episode's last morning arrived.

    Args:
        state: Projected observation carrying year, season and day.
        previous: Day of the preceding observation in this episode.
        stop_day: Day whose morning ends the episode. Days 1 to stop_day - 1 are played.

    Returns:
        True when state is on stop_day, otherwise False. A skipped day, a backward day,
        another season or year, or a day past stop_day raises TrialError.

    Why:
        The calendar defines completion, and the same check doubles as a wrong-save guard.
        The stop day is an argument because the three-day and six-day protocols share one runner.
    """
    day = state["day"]
    if (state["year"] != 1 or state["season"] != "spring" or day not in (previous, previous + 1)
            or day > stop_day):
        raise TrialError("Unexpected calendar change; check the loaded save.")
    return day == stop_day


def finish_morning(client, state, record, stop_day=STOP_DAY):
    """Confirm the stop-day observation after a readiness barrier without issuing a game action."""
    final = settle(client)
    if not (calendar(final, state["day"], stop_day) and 600 <= final["time"] < 1200
            and final["menu"]["type"] == "No Menu"):
        raise TrialError(f"Spring {stop_day} arrived but a playable morning could not be confirmed.")
    record({"event": "finish", "state": final})
    return "completed"


def require_area(state, allowed_areas):
    """
    Stop the episode if the farmer is outside the areas this episode is limited to.

    Args:
        state: Projected observation carrying the current location.
        allowed_areas: Sequence of permitted area names, or None for an unrestricted episode.

    Returns:
        None. Outside the allowed areas it raises TrialError carrying a boundary_breach
        attribute with the location and the allowed list, for the trace's interruption event.

    Why:
        validate refuses exits it can see labelled. A door, a path that crosses an
        unlabelled warp, or a game event could still change area. The runner does not walk
        the farmer back, because that would be a scripted action the model did not choose,
        so the honest outcome is an interrupted episode with the breach recorded.
    """
    if allowed_areas is not None and state["location"] not in allowed_areas:
        error = TrialError(f"The farmer is in {state['location']}, outside the allowed areas.")
        error.boundary_breach = {"location": state["location"], "allowed": list(allowed_areas)}
        raise error


def failure_event(exc, turn):
    """Return trace-safe failure details for the current turn (None during preflight).

    Transport clients annotate their original exceptions at the point of failure.
    Unclassified failures retain their type without copying arbitrary exception text.
    """
    return {"event": "interruption", "turn": turn, "error": type(exc).__name__,
            **({"camera_settle": exc.camera_settle} if hasattr(exc, "camera_settle") else {}),
            **({"menu_settle": exc.menu_settle} if hasattr(exc, "menu_settle") else {}),
            **({"last_unavailable": exc.last_unavailable} if hasattr(exc, "last_unavailable") else {}),
            **({"state_mismatch": exc.state_mismatch} if hasattr(exc, "state_mismatch") else {}),
            **({"boundary_breach": exc.boundary_breach} if hasattr(exc, "boundary_breach") else {}),
            **getattr(exc, "transport_details", {})}


@contextmanager
def paused_turn(client, turn, record):
    """Pause for a decision and attempt resume once, preserving any primary failure.

    The trace sink receives failures in occurrence order. If resume also fails,
    the original error remains the reason the episode stopped.
    """
    failed = False
    try:
        client.pause_game()
        yield
    except INTERRUPTIONS as exc:
        failed = True
        record(failure_event(exc, turn))
        raise
    finally:
        try:
            client.resume_game()
        except INTERRUPTIONS as exc:
            record({**failure_event(exc, turn), "during": "clock_resume"})
            if not failed:
                raise
        else:
            if failed:
                record({"event": "clock_resume", "turn": turn, "acknowledged": True})


@contextmanager
def paused_observation(client, turn, record, delay, *, timeout=30):
    """Yield one stable paused world, resuming between bounded transition retries.

    Args:
        client: Game transport providing pause, resume, and observations.
        turn: Upcoming model decision, unchanged by availability retries.
        record: Trace sink for wait and interruption evidence.
        delay: Waiting function used only after resuming an unavailable capture.
        timeout: Maximum seconds spent retrying captures before inference.

    Yields:
        A ready/menu world while the game is paused, with resume on every exit.

    Why:
        A transition detected after pause must not deadlock, spend a model call,
        or be misrecorded as a playable empty scene.
    """
    deadline = time.monotonic() + timeout
    while True:
        with paused_turn(client, turn, record):
            try:
                state = observe(client)
            except ObservationUnavailable as exc:
                unavailable = exc.coverage
            else:
                yield state
                return
        record({"event": "observation_wait", "turn": turn, "coverage": unavailable})
        if time.monotonic() >= deadline:
            raise TrialError("Paused observation readiness deadline expired.")
        delay(.1)


def run_pilot(client, decide, record, *, limit=CALL_LIMIT, delay=time.sleep, map_archive=None, features=MemoryFeatures(),
              spend_limit=None, check_opening=None, guidance=None, check_state=None, stop_day=STOP_DAY,
              allowed_areas=None, move_radius=MOVE_RADIUS, input_list=False):
    """Run one bounded free-play episode and return completed or budget_exhausted.

    client reads and acts on the game; decide makes one model request; record writes a trace
    event. Exceptions interrupt the episode. Keep the game unpaused on all exit paths.
    stop_day is the day whose morning completes the episode (see calendar).
    allowed_areas limits the episode to the named areas (see validate and require_area).
    move_radius is the move limit validate enforces. The caller builds the instructions
    and must give episode_instructions the same value.
    input_list accepts do_in_order (see run_agent). The caller must offer that tool.
    """
    # Spring has 28 days and the start check requires day 1, so the first possible stop is day 2.
    if type(stop_day) is not int or not 2 <= stop_day <= 28:
        raise ValueError("Stop day must be a Spring day from 2 to 28.")
    return run_agent(client, decide, record, limit=limit, delay=delay, start_check=require_start,
                     reached_goal=partial(calendar, stop_day=stop_day),
                     confirm_goal=partial(finish_morning, stop_day=stop_day), map_archive=map_archive, features=features,
                     spend_limit=spend_limit, check_opening=check_opening, guidance=guidance, check_state=check_state,
                     allowed_areas=allowed_areas, move_radius=move_radius, input_list=input_list)


def run_agent(client, decide, record, *, limit, delay, start_check, reached_goal, confirm_goal,
              gameplay_capture=None, map_archive=None, exploration=None, features=None, archive_gameplay=False,
              spend_limit=None, check_opening=None, guidance=None, check_state=None, allowed_areas=None,
              move_radius=MOVE_RADIUS, input_list=False):
    """Run one fresh decision history using the supplied start and completion checks.

    Both experiments share one paused observe/decide/validate/dispatch cycle.
    An optional capture returns a fresh PNG on the same paused observation.
    The evaluator never participates in action selection.

    input_list accepts do_in_order, one reply that holds several inputs. They are carried
    out in order under the reply's turn, each as its own dispatch and observed event. The
    game runs between them, since no model call separates them. A turn stays one model
    call, so the call limit, the plan interval and the step stamps count as before.
    """
    if not 1 <= limit <= MAX_CALL_LIMIT:
        raise ValueError(f"Call limit must be between 1 and {MAX_CALL_LIMIT}.")
    require_move_radius(move_radius)
    if spend_limit is None:
        spend_limit = limit
    if not 1 <= spend_limit <= limit:
        raise ValueError("Spending limit must be positive and within the model-visible horizon.")
    if features is None:
        features = MemoryFeatures(exploration_grid=exploration is not None)
    if features.exploration_grid and exploration is None:
        exploration = ExplorationMap()
    elif not features.exploration_grid and exploration is not None:
        raise ValueError("Cannot supply an exploration map with exploration_grid disabled.")
    schemas = {t["name"]: t["parameters"]["properties"] for t in model_tools(features, input_list)}
    state = observe_ready(client, delay=delay)
    start_check(state)
    has_collision = any("static_passable" in tile for tile in state["tiles"])
    record({"event": "initial", "state": state,
            "observation_version": state.get("coverage", {}).get("version", 2 if has_collision else 1)})
    # One record of past actions: the step log's compact lines, or the five whole results.
    history = deque(maxlen=STEP_LOG_LINES if features.step_log else 5 if features.recent_actions else 0)
    notebook = empty_notebook(steps=features.steps)
    # The runner's count of what changed each day. Never written by the model.
    observed = []
    # When the plan was last replaced, as (turn, day), and the last day a turn was decided on.
    # Used only with the plan interval.
    plan_written, day_decided, plan_open = None, None, True
    # Every action's line with the money and inventory it started from, kept for the whole
    # episode only when closed steps show what changed while they were open.
    lines = [] if features.close_facts else None
    if exploration is not None:
        exploration.observe(state, 0)
    map_requested = False
    for turn in range(1, spend_limit + 1):
        with paused_observation(client, turn, record, delay) as before:
            if check_state is not None:
                check_state(before, "before_decision")
            if turn == 1:
                start_check(before)
            # Checked before any model call, so no decision is spent in a forbidden area.
            require_area(before, allowed_areas)
            finished = reached_goal(before, state["day"])
            if not finished:
                notebook = observe_findings(notebook, before, turn)
                memory = {}
                if features.current_plan:
                    memory["current_plan"] = notebook["current_plan"]
                if features.plan_interval:
                    memory["plan_state"], plan_open = plan_state(plan_written, turn, before["day"] != day_decided)
                    day_decided = before["day"]
                if features.findings:
                    memory["findings"] = notebook["findings"]
                if features.steps:
                    memory["steps"] = shown_steps(notebook["steps"])
                if features.recent_actions:
                    memory["recent_actions"] = list(history)
                if features.step_log:
                    memory["step_log"] = list(history)
                if features.observed_facts:
                    observed = add_day(observed, before["day"])
                    memory["observed"] = observed
                if exploration is not None:
                    exploration.observe(before, turn)
                    memory["exploration_grid"] = exploration.grid(before["location"])
                inputs = {"turn": turn, "call_limit": limit, "world": before}
                if memory:
                    inputs["notebook"] = memory
                event = {"event": "request", "turn": turn, "input": inputs}
                if guidance is not None:
                    event["guidance_rules"] = apply_guidance(inputs, guidance)
                images = {}
                if map_requested and before["menu"]["type"] == "Map":
                    images["map_png"] = client.map_png()
                if gameplay_capture is not None:
                    images["gameplay_png"] = gameplay_capture()
                for field, png in images.items():
                    digest = sha256(png).hexdigest()
                    meta = {"bytes": len(png), "sha256": digest}
                    if map_archive is not None and (archive_gameplay or exploration is not None or before["menu"]["type"] == "Map"):
                        map_archive.mkdir(exist_ok=True)
                        path = map_archive / f"{digest}.png"
                        if not path.exists():
                            path.write_bytes(png)
                        meta["file"] = str(Path(map_archive.name) / path.name)
                    event[field.replace("_png", "_image")] = meta
                if turn == 1 and check_opening is not None:
                    check_opening(inputs)
                if check_state is not None:
                    check_state(before, "before_request")
                record(event)
                decision_started = time.monotonic()
                response = decide(inputs, **images)
                decision_ms = (time.monotonic() - decision_started) * 1000
                map_requested = False
                proposals = [v.get("name") for v in response.get("output", []) if v.get("type") == "function_call"]
                # The summary is kept for the reader of the trace only. Nothing below
                # reads it, so it never reaches the notebook or a later request.
                record({"event": "response", "turn": turn, "model": response.get("model"),
                        "connection_ms": response.get("connection_ms"),
                        "decision_ms": decision_ms, "proposed_action": proposals[0] if len(proposals) == 1 else None,
                        "status": response.get("status"), "usage": response.get("usage"),
                        "reasoning_summary": reasoning_summaries(response)})
        if finished:
            return confirm_goal(client, before, record)
        if response.get("status") != "completed":
            raise TrialError("Provider response was incomplete.")
        state = observe_ready(client, delay=delay)
        if check_state is not None:
            check_state(state, "before_dispatch")
        if reached_goal(state, before["day"]):
            return confirm_goal(client, state, record)
        try:
            if any(state[k] != before[k] for k in ("day", "location", "position", "selected_slot", "menu", "inventory")):
                raise ValueError("Game state changed before dispatch.")
            name, args, edit, dropped = validate(response, state, decision_world=before, schemas=schemas,
                                                 allowed_areas=allowed_areas, steps=notebook.get("steps"),
                                                 move_radius=move_radius,
                                                 locked_plan=None if plan_open else {
                                                     "text": notebook["current_plan"],
                                                     "reason": "The plan can be replaced on the first turn of a day "
                                                               f"or from turn {plan_written[0] + PLAN_INTERVAL}."})
        except ValueError as exc:
            notebook = observe_findings(notebook, state, turn)
            rejected = {"turn": turn, "rejected": str(exc)}
            if exploration is not None:
                exploration.observe(state, turn)
            history.append({"turn": turn, "day": state["day"], "time": state["time"], "rejected": str(exc)}
                           if features.step_log else rejected)
            # The proposal goes to the trace only. The model's own log line is unchanged.
            record({"event": "rejected", **rejected, "proposed": proposed_call(response), "state": state})
            continue
        # Sending the plan again word for word does not start the interval again.
        if features.plan_interval and edit is not None and edit[0] not in (None, notebook["current_plan"]):
            plan_written = (turn, state["day"])
        notebook = update_notebook(notebook, edit, turn, state["day"])
        # Read after the edit, from the runner's own stamps, so the trace holds each step whole.
        step_edits = step_changes(notebook, turn) if edit is not None and edit[2] else None
        notebook = observe_findings(notebook, state, turn)
        written_memory = {key: value for key, value in notebook.items() if getattr(features, key)}
        # A single action is a sequence of one, so both forms take the same path below.
        listed = name == LIST_ACTION
        sequence = [split_input(item) for item in args["inputs"]] if listed else [(name, args)]
        # Why the list ended early, and how many of its inputs were sent before it did.
        stopped, sent = None, 0
        for index, (name, args) in enumerate(sequence):
            if index:
                # The first input was checked by validate against the observation the model
                # saw. A later one is checked against the game as the earlier inputs left it.
                try:
                    check_action(name, args, LIST_INPUTS[name], state, allowed_areas=allowed_areas,
                                 move_radius=move_radius)
                except ValueError as exc:
                    stopped = f"Input {index + 1} was refused. {exc}"
                    break
            action = {"turn": turn, "action": name, "args": args}
            # The notebook was edited once, by the reply, so only its first input carries it.
            # "input" is present only for a list, so other traces keep their recorded shape.
            # Dropped edits are present only when an edit was dropped. The trace keeps the
            # proposed value. The model is told the field and reason only.
            record({"event": "dispatch", **action,
                    **({"input": index + 1, "inputs": len(sequence)} if listed else {}),
                    **({"notebook": written_memory,
                        **({"step_edits": step_edits} if step_edits else {}),
                        **({"dropped_edits": dropped} if dropped else {})} if index == 0 else {})})
            action_started = time.monotonic()
            after, details = dispatch(client, name, args, state, delay)
            sent = index + 1
            notebook = observe_findings(notebook, after, turn, before=state, action=name)
            if exploration is not None:
                exploration.record_outcome(name, args, after, turn)
                exploration.observe(after, turn)
            map_requested = name == "open_map"
            effects = changes(state, after)
            if name in ("use", "interact"):
                effects = describe_target(effects, state, after, args["direction"])
            record({"event": "observed", "turn": turn, **({"input": index + 1} if listed else {}),
                    "state": after, "effects": effects,
                    "action_ms": (time.monotonic() - action_started) * 1000, **details})
            # After the observed event is written, so the trace shows where the farmer ended up.
            require_area(after, allowed_areas)
            if check_state is not None:
                check_state(after, "after_dispatch")
            # One line serves both the log and the facts, so the facts cannot count anything
            # a log line would not show. The line is built even when the log itself is off.
            line = (log_line(action, state, after, effects, details, dropped if index == 0 else [])
                    if features.step_log or features.observed_facts or features.close_facts else None)
            if lines is not None:
                # Not the whole observation: a Viewport world lists hundreds of tiles a turn.
                lines.append((line, {"money": state["money"], "inventory": state["inventory"]}))
                # After the action, so a step closed with the action that finished it shows that action.
                notebook = {**notebook, "steps": stamp_closed_steps(notebook["steps"], lines, turn)}
            if features.observed_facts:
                observed = add_facts(observed, line, state)
            if features.step_log:
                history.append(line)
            else:
                # Settling is runner timing evidence, not model-facing action feedback.
                history.append({**action, "effects": effects,
                                **{key: value for key, value in details.items()
                                   if key not in ("camera_settle", "menu_settle")},
                                **({"notebook_edit_dropped": [{"field": d["field"], "reason": d["reason"]}
                                                              for d in dropped]} if dropped and index == 0 else {})})
            if reached_goal(after, state["day"]):
                return confirm_goal(client, after, record)
            sent_from, state = state, after
            if index + 1 < len(sequence):
                stopped = list_stop(name, args, sent_from, after, effects)
                if stopped:
                    break
        if stopped:
            # The model is told what was not sent, in the words it wrote, so it can decide
            # again from the next observation. The runner sends none of it later.
            not_sent = [{"action": n, **a} for n, a in sequence[sent:]]
            history.append({"turn": turn, **({"day": state["day"], "time": state["time"]} if features.step_log else {}),
                            "list_stopped": stopped, "not_sent": not_sent})
            record({"event": "list_stopped", "turn": turn, "reason": stopped, "sent": sent, "not_sent": not_sent})
    return "budget_exhausted"


def summarize(events, stop_day=STOP_DAY):
    """Aggregate trace events by observed day, retaining unknown night endings and partial days.

    Location time is counted only across observations of the same location on the same day.
    Net inventory and money describe observed changes; they do not imply a sale or purchase.
    Only played days (before stop_day) get an entry; the arrival morning is not a played day.
    """
    days = {}
    previous = None
    calls = 0
    last_action = None
    def minutes(hhmm):
        return (hhmm // 100) * 60 + hhmm % 100

    for event in events:
        kind = event["event"]
        if kind == "request":
            calls += 1
            state = event["input"]["world"]
        elif kind in ("initial", "observed", "rejected", "finish"):
            state = event["state"]
        elif kind == "dispatch":
            last_action = event
            if previous:
                days[previous["day"]]["actions"][event["action"]] += 1
                if "notebook" in event:
                    days[previous["day"]]["last_notebook"] = event["notebook"]
                    days[previous["day"]]["last_note"] = event["notebook"].get("current_plan")
                # A later input of a list carries neither field: the notebook edit belongs
                # to the reply and is recorded on the list's first input alone.
                elif "note" in event:
                    days[previous["day"]]["last_note"] = event["note"]
            continue
        else:
            continue
        day = state["day"]
        if previous and day != previous["day"]:
            ending = "selected_sleep" if event.get("sleep_selected") else "unknown"
            days[previous["day"]]["night_ending"] = ending
        if day < stop_day:
            summary = days.setdefault(day, {"locations": [], "observed_minutes": Counter(),
                                      "actions": Counter(), "net_items": Counter(), "money_change": 0,
                                      "use_turns_changing_soil_or_crops": 0,
                                      "last_note": "", "night_ending": "not_observed"})
            if state["location"] not in summary["locations"]:
                summary["locations"].append(state["location"])
            if kind == "observed" and last_action and last_action["action"] == "use" and previous:
                old = {tuple(t["position"]): t for t in previous["tiles"]}
                changed = event["effects"].get("changed_tiles", [])
                if any(old[tuple(t["position"])].get(k) != t.get(k) for t in changed if tuple(t["position"]) in old
                       for k in ("terrain", "crop", "watered")):
                    summary["use_turns_changing_soil_or_crops"] += 1
        if previous and previous["day"] < stop_day:
            prior = days[previous["day"]]
            prior["money_change"] += state["money"] - previous["money"]
            for snapshot, sign in ((previous, -1), (state, 1)):
                for item in snapshot["inventory"]:
                    if item["name"]:
                        prior["net_items"][item["name"]] += sign * item["quantity"]
            if previous["day"] == day and previous["location"] == state["location"]:
                elapsed = minutes(state["time"]) - minutes(previous["time"])
                if elapsed > 0:
                    prior["observed_minutes"][state["location"]] += elapsed
        previous = state
    for day in days.values():
        day["net_items"] = {k: v for k, v in day["net_items"].items() if v}
    last = {k: previous[k] for k in ("day", "time", "location")} if previous else None
    return {"calls_attempted": calls, "last_observed": last, "days": days}


def reasoning_summaries(response):
    """
    Collect the reasoning summary texts the provider returned with one reply.

    Args:
        response: The provider's reply as a dict, whose "output" list may hold items of
            type "reasoning", each with a "summary" list of text parts.

    Returns:
        A list of summary strings in the order received. It is empty when the request
        did not ask for a summary or the provider sent none.

    Why:
        The provider never returns the model's raw reasoning. A summary is the only
        view of it, and the runner used to drop it. The start event records whether a
        summary was asked for, so an empty list here can be read correctly.
    """
    return [part["text"] for item in response.get("output", []) if item.get("type") == "reasoning"
            for part in item.get("summary") or [] if part.get("type") == "summary_text" and part.get("text")]


def trace_episode(client, key, trace, *, features, horizon, spend_limit=None, check_opening=None,
                  reasoning_effort=REASONING_EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS, metadata=None,
                  guidance=None, budget=None, check_state=None, stop_day=STOP_DAY, allowed_areas=None,
                  move_radius=MOVE_RADIUS, reasoning_summary=None, input_list=False):
    """Play from the loaded save and return the outcome after flushing a new JSONL trace.

    input_list offers do_in_order and accepts it (see run_agent). It is recorded in the
    start event.

    The horizon goes into model inputs. A separate spending limit can end an experiment
    earlier. An optional opening check runs on the first paused input before inference.
    Provider settings and experiment metadata are saved alongside the actual prompt.
    stop_day is the day whose morning completes the episode, and allowed_areas limits where
    the farmer may go. move_radius is the move limit (see validate). All three are recorded
    in the start event. reasoning_summary, when given, asks the provider for a summary of
    the model's reasoning (see baseline.action_payload). The setting is recorded in the
    start event and each summary in its response event.
    """
    trace.parent.mkdir(exist_ok=True)
    with trace.open("x+", encoding="utf-8") as stream:
        last_turn = None
        failure_recorded = False
        def record(event):
            nonlocal last_turn, failure_recorded
            last_turn = event.get("turn", last_turn)
            failure_recorded |= event["event"] == "interruption"
            print(json.dumps({"utc": datetime.now(timezone.utc).isoformat(), **event}), file=stream, flush=True)
            if event["event"] == "observed":
                s = event["state"]
                print(f"Turn {event['turn']} | Spring {s['day']} {s['time']:04} | "
                      f"{s['location']} {s['position']}", flush=True)
        print(f"Trace: {trace}", flush=True)
        observation_mode = getattr(client, "observation_mode", "legacy")
        instructions = episode_instructions(features, observation_mode, guidance, move_radius, input_list)
        tools = model_tools(features, input_list)
        record({"event": "start", "memory_features": asdict(features), "model": MODEL, "limit": horizon, "instructions": instructions,
                "tools": tools, "provider_transport": "openai_sdk_pooled",
                "reasoning_effort": reasoning_effort, "reasoning_summary": reasoning_summary,
                "max_output_tokens": max_output_tokens,
                "observation_mode": observation_mode, "move_radius": move_radius, "input_list": input_list,
                "stop_day": stop_day,
                "allowed_areas": None if allowed_areas is None else list(allowed_areas),
                **(metadata or {})})
        reason = None
        try:
            with PilotProvider(key, record, budget=budget) as provider:
                decide = partial(provider.request_action, instructions=instructions, tools=tools,
                                 reasoning_effort=reasoning_effort, max_output_tokens=max_output_tokens,
                                 reasoning_summary=reasoning_summary)
                outcome = run_pilot(client, decide, record, limit=horizon, features=features,
                                    map_archive=trace.with_suffix(".map-images"), spend_limit=spend_limit,
                                    check_opening=check_opening, guidance=guidance, check_state=check_state,
                                    stop_day=stop_day, allowed_areas=allowed_areas, move_radius=move_radius,
                                    input_list=input_list)
        except INTERRUPTIONS as exc:
            outcome = "interrupted"
            if not failure_recorded:
                record(failure_event(exc, last_turn))
            reason = str(exc) if isinstance(exc, TrialError) else type(exc).__name__
            if info := getattr(exc, "transport_details", None):
                reason += f": {info['service']} {info['operation']} at {info['stage']} after {info['elapsed_s']}s"
        stream.seek(0)
        summary = summarize((json.loads(line) for line in stream), stop_day)
        record({"event": "end", "outcome": outcome, "reason": reason, "summary": summary})
        print(f"{outcome}: {summary['calls_attempted']} model calls; last observation {summary['last_observed']}.")
        if reason:
            print(reason, file=sys.stderr)
        return outcome


def main():
    """Run the CLI against an already loaded save and flush a unique JSONL trace after each event."""
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Load the fresh farmhouse save in SMAPI, close menus, park the pointer, and keep the "
        "game focused. Ctrl-C interrupts the pilot. Game progress saves through ordinary sleep."
    ))
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--max-calls", type=int, default=CALL_LIMIT,
                        help=f"safety cap for the entire episode (1..{CALL_LIMIT}, default {CALL_LIMIT}); stop on Spring 4")
    parser.add_argument("--check-start", action="store_true", help="read-only start check; no key or API call")
    parser.add_argument("--observation-mode", choices=("legacy", "radius3", "viewport"), default="legacy",
                        help="spatial treatment; radius3 and viewport require the rebuilt v3 mod")
    add_memory_flags(parser)
    args = parser.parse_args()
    features = resolve_memory(args, parser)
    if not 1 <= args.port <= 65535 or not 1 <= args.max_calls <= CALL_LIMIT:
        parser.error(f"port must be 1..65535 and max-calls must be 1..{CALL_LIMIT}")
    client = PilotClient(args.port, observation_mode=args.observation_mode)
    try:
        if args.check_start:
            state = observe(client)
            require_start(state)
            print(f"Ready: Spring 1, {state['time']:04}, FarmHouse at {state['position']}.")
            return 0
        key = read_key(args.env_file)
        trace = PROJECT / "runs" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-pilot-{uuid4().hex[:8]}.jsonl"
        outcome = trace_episode(client, key, trace, features=features, horizon=args.max_calls)
        return {"completed": 0, "budget_exhausted": 1, "interrupted": 2}[outcome]
    except (OSError, TrialError, KeyError, ValueError, TypeError) as exc:
        print(f"Pilot setup failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
