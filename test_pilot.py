"""Exercise the three-day runner at its game and model boundaries, entirely offline."""

from contextlib import redirect_stderr, redirect_stdout
import base64
import errno
from functools import partial
from io import StringIO
import json
import socket
import ssl
from httpcore2._backends.sync import SyncStream
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, Mock, patch

import pilot
from comparison_metrics import measure
from exploration_map import replay
from baseline import request_action
from parsnip import TrialError
from pilot import run_pilot
from memory_features import FEATURES, MemoryFeatures

STEPS_ON = MemoryFeatures(steps=True)
# The step log takes the place of recent_actions, so that feature is off whenever it is on.
LOG_ON = MemoryFeatures(recent_actions=False, step_log=True)
FACTS_ON = MemoryFeatures(observed_facts=True)
CLOSE_FACTS_ON = MemoryFeatures(steps=True, close_facts=True)


class Game:
    """Small in-memory farmhouse. A visible sleep question advances only on an explicit Yes."""

    def __init__(self):
        self.day = 1
        self.paused = False
        self.menu = {"type": "No Menu"}
        self.actions = []
        self.location = "FarmHouse"

    def pause_game(self):
        self.paused = True

    def resume_game(self):
        self.paused = False

    def observe(self):
        return json.dumps({
            "Player": {"Name": "private-farmer", "Location": self.location, "Position": {"X": 5, "Y": 5},
                       "Health": 100, "Stamina": 270, "Money": 500, "FacingDirection": 1,
                       "Inventory": [{"Name": "Hoe", "Quantity": 1}], "CurrentInventory": {"Index": 0}},
            "GameState": {"DayOfMonth": self.day, "Year": 1, "Season": "spring", "Time": 600, "Weather": "Sunny"},
            "CurrentMenuData": self.menu, "Exits": [], "Furnitures": [], "Buildings": [], "Crops": [],
            "SurroundingsData": [{"position": [5, 5], "tile_properties": "", "furniture_at_tile": "Bed"}],
            "ScreenShot": "private-pixels",
        })

    def interact(self, direction):
        assert not self.paused
        self.actions.append(("interact", self.day))
        self.menu = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"],
                     "responses": [{"responseKey": "Yes", "responseText": "Yes"}]}

    def choose_option(self, index):
        assert not self.paused
        self.actions.append(("choose_option", self.day))
        self.menu = {"type": "No Menu"}
        self.day += 1

    def get_tile_info(self, x, y):
        assert not self.paused
        return json.dumps({"position": [x, y]})


class FarmGame(Game):
    """A strip of ground for lists of inputs: the farmer at 5,5, open ground east, a fixture at 7,5.

    It stays in the farmhouse by name, because an episode must start there.

    A move succeeds unless it targets a tile in blocked. A use costs 2 energy and changes
    no tile, as a swing at a standing tree does. The tile at 7,5 holds a fixture, so a use
    toward it is a swing at something. Every other tile is bare.
    """

    def __init__(self, blocked=()):
        super().__init__()
        self.position, self.slot, self.energy = [5, 5], 0, 270
        self.blocked = [list(tile) for tile in blocked]

    def observe(self):
        raw = json.loads(super().observe())
        raw["Player"].update(Position={"X": self.position[0], "Y": self.position[1]}, Stamina=self.energy,
                             Inventory=[{"Name": "Hoe", "Quantity": 1}, {"Name": "Axe", "Quantity": 1}],
                             CurrentInventory={"Index": self.slot})
        raw["SurroundingsData"] = [{"position": [5, 5]}, {"position": [6, 5]}, {"position": [5, 6]},
                                   {"position": [7, 5], "tile_properties": "", "furniture_at_tile": "Post"}]
        return json.dumps(raw)

    def move_offset(self, dx, dy):
        assert not self.paused
        self.actions.append(("move", dx, dy))
        target = [self.position[0] + dx, self.position[1] + dy]
        if target not in self.blocked:
            self.position = target

    def choose_item(self, slot):
        assert not self.paused
        self.actions.append(("choose_item", slot))
        self.slot = slot

    def use(self, direction):
        assert not self.paused
        self.actions.append(("use", direction))
        self.energy -= 2


def response(name, **args):
    args.setdefault("finding_update", None)
    return {"model": "gpt-6-luna", "status": "completed", "usage": {"output_tokens": 12},
            "output": [{"type": "function_call", "name": name, "arguments": json.dumps(args)}]}


def mock_socket(family=socket.AF_INET, address="192.0.2.1"):
    """Emulate the SDK stream's socket without binding or connecting to a network."""
    raw = MagicMock()
    raw.family = family
    raw.getpeername.return_value = (address, 443)
    raw.getsockname.return_value = ("127.0.0.1", 10001)
    raw.dup.return_value.__enter__.return_value = raw
    raw.getsockopt.side_effect = OSError(errno.ENOTCONN, "private-marker")
    raw.fileno.return_value = -1
    raw.send.side_effect = len
    return raw


def mock_http_reply(raw, model_reply):
    body = json.dumps(model_reply).encode()
    raw.recv.return_value = (f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {len(body)}\r\n\r\n".encode() + body)


class PilotTests(unittest.TestCase):
    def test_out_of_range_slot_and_overlong_finding_are_dropped_and_the_action_kept(self):
        # A malformed finding must not cost the game action. The edit is dropped with its
        # reason and its proposed value, so the trace keeps what the model tried to write.
        state = pilot.observe(Game())
        for slot, text in ((4, "outside notebook"), (True, "not an integer slot"), (0, "x" * 161)):
            with self.subTest(slot=slot):
                finding = {"slot": slot, "text": text}
                name, args, edit, dropped = pilot.validate(
                    response("wait", seconds=1, current_plan=None, finding_update=finding), state)
                self.assertEqual((name, args, edit), ("wait", {"seconds": 1}, None))
                self.assertEqual([d["field"] for d in dropped], ["finding_update"])
                self.assertIn("finding update", dropped[0]["reason"])
                self.assertEqual(dropped[0]["proposed"], finding)

    def test_close_menu_with_a_tile_linked_finding_is_accepted_while_a_menu_is_open(self):
        # The fault recorded in issues.md: a menu observation lists no tiles, so a finding
        # that links a tile could not be grounded and the whole close_menu was rejected.
        game = Game()
        game.menu = {"type": "DialogueBox", "dialogues": ["A letter."], "responses": []}
        state = pilot.observe(game)
        state["tiles"] = []  # Real menu observations list no tiles. The offline game still does.
        finding = {"slot": 0, "text": "Bed at (5,5).", "tiles": [{"x": 5, "y": 5}]}
        name, args, edit, dropped = pilot.validate(
            response("close_menu", current_plan=None, finding_update=finding), state)
        self.assertEqual((name, args, edit), ("close_menu", {}, None))
        self.assertEqual(dropped, [{"field": "finding_update", "proposed": finding,
                                    "reason": "A linked finding tile must be listed in the current area."}])

    def test_a_dropped_edit_does_not_cost_the_other_edit_in_the_same_action(self):
        # Each notebook field is judged on its own, in both directions.
        state = pilot.observe(Game())
        good_finding = {"slot": 1, "text": "Bed is at (5,5)."}
        _, _, edit, dropped = pilot.validate(
            response("wait", seconds=1, current_plan="x" * 301, finding_update=good_finding), state)
        self.assertEqual(edit, (None, good_finding, None))
        self.assertEqual([d["field"] for d in dropped], ["current_plan"])
        invented = {"slot": 0, "text": "Pond.", "tiles": [{"x": 99, "y": 99}]}
        _, _, edit, dropped = pilot.validate(
            response("wait", seconds=1, current_plan="Go outside.", finding_update=invented), state)
        self.assertEqual(edit, ("Go outside.", None, None))
        self.assertEqual([d["field"] for d in dropped], ["finding_update"])

    def test_a_dropped_edit_is_traced_with_its_value_and_reported_to_the_model_without_it(self):
        # End to end through the runner, with an invented tile and no menu open. The trace
        # keeps the proposed value. The model is told only which field and why.
        game, events = Game(), []
        invented = {"slot": 0, "text": "Pond.", "tiles": [{"x": 99, "y": 99}]}
        decisions = [response("wait", seconds=1, current_plan="Look around.", finding_update=invented),
                     response("wait", seconds=1, current_plan=None)]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=2, delay=lambda _: None)
        first, second = [e for e in events if e["event"] == "dispatch"]
        self.assertEqual(first["action"], "wait")
        self.assertEqual(first["notebook"], {"current_plan": "Look around.", "findings": [None] * 4})
        self.assertEqual(first["dropped_edits"][0]["proposed"], invented)
        self.assertNotIn("dropped_edits", second)  # Traces without a drop keep their old shape.
        seen = [e for e in events if e["event"] == "request"][1]["input"]["notebook"]["recent_actions"][-1]
        self.assertEqual(seen["notebook_edit_dropped"], [{
            "field": "finding_update", "reason": "A linked finding tile must be listed in the current area."}])

    def test_step_list_is_off_by_default_and_leaves_the_notebook_and_schema_alone(self):
        # Recorded conditions must stay rebuildable, so the step list changes nothing unless on.
        self.assertFalse(pilot.MemoryFeatures().steps)
        self.assertFalse(FEATURES.steps)
        self.assertEqual(set(pilot.empty_notebook()), {"current_plan", "findings"})
        for tool in pilot.model_tools(pilot.MemoryFeatures()):
            self.assertNotIn("step_updates", tool["parameters"]["properties"])
        for tool in pilot.model_tools(STEPS_ON):
            props = tool["parameters"]["properties"]
            self.assertEqual(tool["parameters"]["required"], list(props))
            edit = props["step_updates"]["anyOf"][1]
            # The model can add and close. The schema offers no slot and no way to reword.
            self.assertEqual(edit["required"], ["add", "close"])
            self.assertEqual(edit["properties"]["add"]["items"], {"type": "string"})
            self.assertEqual(edit["properties"]["close"]["items"], {"type": "integer"})

    def test_step_list_wording_describes_the_list_and_leaves_other_conditions_word_for_word(self):
        # The wording agreed with the owner informs and does not require. With the list
        # off, the paragraph must not change by a character.
        off, on = pilot.notebook_instructions(pilot.MemoryFeatures()), pilot.notebook_instructions(STEPS_ON)
        self.assertNotIn("step", off)
        self.assertTrue(off.startswith(
            "Your episode notebook has a current_plan (300 characters) and four retained findings"))
        self.assertTrue(on.startswith(
            "Your episode notebook has a current_plan (300 characters), a list of steps (at most six open, "
            "100 characters each) and four retained findings (slots 0–3, 160 characters each). You choose what "
            "to remember. With any action, current_plan can replace the plan, and step_updates can add steps "
            "and close open steps by id, and finding_update can write one slot"))
        self.assertIn("Null keeps it unchanged. Steps hold what you mean to do beyond the step in hand. A step "
                      "cannot be reworded once added. Closing a step keeps it in view with the turn and day it "
                      "was closed, and the ten most recently closed are shown. Replacing current_plan does not "
                      "change the steps. The notebook includes recent_actions", on)
        # The wording speaks of current_plan, so the list cannot be on without it.
        with self.assertRaisesRegex(ValueError, "Steps require current_plan"):
            MemoryFeatures(current_plan=False, steps=True)

    def test_a_closed_step_stays_in_view_with_the_runners_stamps_and_survives_a_rewritten_plan(self):
        # The failures this targets: a step rewritten away without being done, and a
        # finished goal written again later. A step can only be added or closed, and a
        # closed one stays visible with the turn and day the runner saw it closed.
        game, events = Game(), []
        def act(plan, steps):
            return response("wait", seconds=1, current_plan=plan, step_updates=steps)
        decisions = [
            act("Till the plot.", {"add": ["plant all 15 seeds", "water every crop", "ship the harvest"],
                                   "close": []}),
            act("Walk to the pond.", None),
            # One action closes a step and adds the next.
            act("Refill the can.", {"add": ["water the last three crops"], "close": [1]}),
            act(None, {"add": [], "close": []}),
        ]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=4, delay=lambda _: None,
                  features=STEPS_ON)
        books = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        # The model is shown the two lists and not the runner's id counter.
        self.assertEqual(books[0]["steps"], {"open": [], "closed": []})
        added = {"added_turn": 1, "added_day": 1}
        first = [{"id": 1, "text": "plant all 15 seeds", **added}, {"id": 2, "text": "water every crop", **added},
                 {"id": 3, "text": "ship the harvest", **added}]
        self.assertEqual(books[1]["steps"], {"open": first, "closed": []})
        self.assertEqual(books[2]["current_plan"], "Walk to the pond.")
        self.assertEqual(books[2]["steps"], books[1]["steps"])
        fourth = {"id": 4, "text": "water the last three crops", "added_turn": 3, "added_day": 1}
        closed = {**first[0], "closed_turn": 3, "closed_day": 1}
        self.assertEqual(books[3]["steps"], {"open": [first[1], first[2], fourth], "closed": [closed]})
        dispatches = [e for e in events if e["event"] == "dispatch"]
        self.assertEqual(dispatches[0]["step_edits"], {"added": first, "closed": []})
        self.assertNotIn("step_edits", dispatches[1])
        self.assertEqual(dispatches[2]["step_edits"], {"added": [fourth], "closed": [closed]})
        self.assertNotIn("step_edits", dispatches[3])  # Two empty lists are no edit.
        self.assertEqual(pilot.shown_steps(dispatches[3]["notebook"]["steps"]), books[3]["steps"])

    def test_the_eleventh_closed_step_leaves_the_notebook_and_ids_keep_rising(self):
        # The notebook must stay bounded however often the model closes and adds. What
        # scrolls out was recorded in the trace on the turn it closed (see step_changes).
        notebook = pilot.empty_notebook(steps=True)
        for turn in range(1, 12):
            notebook = pilot.update_notebook(notebook, (None, None, {"add": [f"step {turn}"], "close": []}), turn, 1)
            notebook = pilot.update_notebook(notebook, (None, None, {"add": [], "close": [turn]}), turn, 1)
            self.assertEqual(pilot.step_changes(notebook, turn)["closed"][0]["text"], f"step {turn}")
        self.assertEqual([step["id"] for step in notebook["steps"]["closed"]], list(range(2, 12)))
        self.assertEqual(notebook["steps"]["open"], [])
        # An id is never reused, even with nothing open and step 1 out of view.
        notebook = pilot.update_notebook(notebook, (None, None, {"add": ["again"], "close": []}), 12, 2)
        self.assertEqual(notebook["steps"]["open"], [{"id": 12, "text": "again", "added_turn": 12, "added_day": 2}])

    def test_an_invalid_step_edit_is_dropped_whole_and_the_action_and_plan_are_kept(self):
        # Same rule as findings. The whole edit is dropped on any fault, so a partly
        # applied edit never has to be explained to the model. The list below has six
        # open steps, ids 1 to 6, and nothing closed.
        state = pilot.observe(Game())
        schemas = {t["name"]: t["parameters"]["properties"] for t in pilot.model_tools(STEPS_ON)}
        full = pilot.update_steps(pilot.empty_steps(), {"add": [f"step {n}" for n in range(1, 7)], "close": []}, 1, 1)
        def check(steps, listed=full):
            name, _, edit, dropped = pilot.validate(
                response("wait", seconds=1, current_plan="Keep this.", step_updates=steps), state,
                schemas=schemas, steps=listed)
            self.assertEqual(name, "wait")
            return edit, dropped
        cases = {"a seventh open step": ({"add": ["one more"], "close": []}, "At most 6"),
                 "an id that is not open": ({"add": [], "close": [7]}, "id of an open step"),
                 "a boolean id": ({"add": [], "close": [True]}, "id of an open step"),
                 "an id closed twice": ({"add": [], "close": [2, 2]}, "closed twice"),
                 "an empty text": ({"add": [""], "close": [1]}, "1 to 100 characters"),
                 "101 characters": ({"add": ["x" * 101], "close": [1]}, "1 to 100 characters"),
                 "the text of an open step": ({"add": ["step 2"], "close": [1]}, "differ from every open step"),
                 "the same text twice": ({"add": ["new", "new"], "close": [1, 2]}, "differ from every open step"),
                 "a missing key": ({"add": ["x"]}, "add list of texts and a close list"),
                 "an extra key": ({"add": [], "close": [1], "reword": {}}, "add list of texts and a close list"),
                 "the old slot form": ([{"slot": 0, "text": "x"}], "add list of texts and a close list")}
        for label, (steps, reason) in cases.items():
            with self.subTest(label):
                edit, dropped = check(steps)
                self.assertEqual(edit, ("Keep this.", None, None))
                self.assertEqual([(d["field"], d["proposed"]) for d in dropped], [("step_updates", steps)])
                self.assertIn(reason, dropped[0]["reason"])
        # At six open, closing one makes room for one in the same edit: closes apply first.
        # 100 characters is accepted. A closed step's text may be added again.
        for steps in ({"add": ["x" * 100], "close": [3]}, {"add": ["step 3"], "close": [3]}):
            self.assertEqual(check(steps), (("Keep this.", None, steps), []))
        # With nothing open, no id can be closed. This is also what validate assumes when
        # it is not given a list.
        _, dropped = check({"add": [], "close": [1]}, listed=None)
        self.assertIn("id of an open step", dropped[0]["reason"])

    def test_step_log_is_off_by_default_and_the_model_has_no_field_that_writes_it(self):
        # Recorded conditions must stay rebuildable, and the log is the runner's record:
        # if any action schema could write it, it would be one more note the model rewrites.
        self.assertFalse(pilot.MemoryFeatures().step_log)
        self.assertFalse(FEATURES.step_log)
        self.assertEqual(pilot.model_tools(LOG_ON), pilot.model_tools(MemoryFeatures(recent_actions=False)))
        self.assertNotIn("step_log", json.dumps(pilot.model_tools(LOG_ON)))
        # Two records of the same actions would describe each action twice.
        with self.assertRaisesRegex(ValueError, "takes the place of recent_actions"):
            MemoryFeatures(step_log=True)
        off, on = pilot.notebook_instructions(pilot.MemoryFeatures()), pilot.notebook_instructions(LOG_ON)
        self.assertNotIn("step_log", off)
        self.assertNotIn("recent_actions", on)
        self.assertTrue(on.endswith(
            "Null keeps it unchanged. The notebook includes step_log, a record of your last 100 actions that "
            "the game runner writes, oldest first. You cannot edit it. Each line gives the turn, day and time "
            "after the action, the action, and what changed: position, location, energy, money, items (change "
            "in count by name), water_left, menu (the type now showing, with the text of a dialogue) and tiles "
            "(each changed tile with its changed fields). For use and interact, target is the tile the action "
            "was aimed at. no_observed_change means nothing visible changed, and target_facts then describes "
            "that tile. action_result, when present, is the game's own report of the outcome. A line with "
            "rejected is an action that was refused, with the reason."))
        # The Viewport and Radius3 prompts reword one phrase of the recent_actions text.
        # The log's text has no such phrase, so those modes add only the coverage guide.
        self.assertEqual(pilot.episode_instructions(LOG_ON, "viewport"),
                         pilot.episode_instructions(LOG_ON, "legacy") + "\n\n" + pilot.OBSERVATION_GUIDE)

    def test_a_log_line_states_what_changed_and_not_what_the_world_holds(self):
        # A recent_actions entry repeats the whole inventory and whole tiles, up to 1,200
        # characters. A hundred lines are affordable only as changes. The worlds below are
        # shaped like a Viewport observation of planting, watering and a use with no effect.
        dirt = "StardewValley.TerrainFeatures.HoeDirt"
        def world(seeds=9, water=34, tiles=(), **changed):
            return {"day": 1, "time": 730, "location": "Farm", "position": [65, 19], "facing": "right",
                    "selected_slot": 5, "money": 500, "energy": 246.0, "health": 100, "menu": {"type": "No Menu"},
                    "inventory": [{"slot": 0, "name": "Hoe", "quantity": 1},
                                  {"slot": 2, "name": "Watering Can", "quantity": 1, "water_left": water},
                                  {"slot": 5, "name": "Parsnip Seeds" if seeds else None, "quantity": seeds or None}],
                    "tiles": [{"position": list(xy), **facts} for xy, facts in tiles], **changed}
        def line(action, before, after, dropped=(), **details):
            effects = pilot.describe_target(pilot.changes(before, after), before, after, action["args"]["direction"])
            return pilot.log_line({"turn": 58, **action}, before, after, effects, details, list(dropped))
        use = {"action": "use", "args": {"direction": "right"}}
        start = {"turn": 58, "day": 1, "time": 740, **use}
        tilled = {"terrain": dirt, "static_passable": True, "diggable": True}
        crop = {"seed_id": "472", "index_harvest": "24"}

        planted = line(use, world(tiles=[((66, 19), tilled)]),
                       world(seeds=8, time=740, tiles=[((66, 19), {**tilled, "crop": crop, "watered": False})]))
        self.assertEqual(planted, {**start, "items": {"Parsnip Seeds": -1}, "target": [66, 19],
                                   "tiles": [{"position": [66, 19], "crop": crop, "watered": False}]})

        # The last seed empties its slot. The count still falls by one, by name.
        last = line(use, world(seeds=1), world(seeds=0, time=740))
        self.assertEqual(last["items"], {"Parsnip Seeds": -1})

        dry = {**tilled, "crop": crop, "watered": False}
        watered = line(use, world(tiles=[((66, 19), dry)]),
                       world(water=33, time=740, energy=244.0, tiles=[((66, 19), {**dry, "watered": True})]))
        self.assertEqual(watered, {**start, "energy": 244.0, "water_left": {"Watering Can": 33}, "target": [66, 19],
                                   "tiles": [{"position": [66, 19], "watered": True}]})

        # Harvesting removes the crop. A field that is gone reads null, not unchanged.
        ready = {**tilled, "crop": crop, "watered": True}
        harvested = line(use, world(tiles=[((66, 19), ready)]), world(time=740, tiles=[((66, 19), tilled)]))
        self.assertEqual(harvested["tiles"], [{"position": [66, 19], "crop": None, "watered": None}])

        # Nothing changed but the facing, which the log leaves out. The target's facts
        # are shown here and only here, because they explain the failure.
        stone = {"object": "Stone", "static_passable": False}
        nothing = line({"action": "use", "args": {"direction": "left"}}, world(tiles=[((64, 19), stone)]),
                       world(facing="left", tiles=[((64, 19), stone)]), action_result="Nothing happened.")
        self.assertEqual(nothing, {"turn": 58, "day": 1, "time": 730, "action": "use", "args": {"direction": "left"},
                                   "target": [64, 19], "no_observed_change": True, "target_facts": stone,
                                   "action_result": "Nothing happened."})
        self.assertNotIn("target_facts", planted)

        # More changed tiles than the limit are counted and not listed. Timing evidence
        # from the dispatcher never reaches the model.
        row = [((60 + x, 20), dry) for x in range(6)]
        rain = line(use, world(tiles=row), world(tiles=[(xy, {**dry, "watered": True}) for xy, _ in row]),
                    camera_settle={"wait_ms": 300})
        self.assertEqual((len(rain["tiles"]), rain["more_tiles_changed"]), (4, 2))
        self.assertNotIn("camera_settle", rain)

    def test_the_step_log_keeps_dialogue_rejections_and_dropped_edits_across_a_night(self):
        # The log replaces recent_actions, so it must carry everything that told the model
        # an action or an edit had failed. A dialogue's text is kept because nothing else
        # recalls what a past dialogue said. Lines written before a night are still shown after it.
        def act(name, **args):
            return response(name, current_plan=None, **args)
        decisions = [act("interact", direction="right"), act("move", dx=1, dy=0), act("choose_option", index=1),
                     response("wait", seconds=1, current_plan=None, finding_update={"slot": 9, "text": "x", "tiles": []}),
                     act("wait", seconds=1)]
        events = []
        run_pilot(Game(), Mock(side_effect=decisions), events.append, limit=5, delay=lambda _: None, features=LOG_ON)
        books = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        self.assertEqual(books[0]["step_log"], [])
        self.assertNotIn("recent_actions", books[-1])
        self.assertEqual(books[-1]["step_log"], [
            {"turn": 1, "day": 1, "time": 600, "action": "interact", "args": {"direction": "right"},
             "menu": "DialogueBox", "dialogue": ["Go to sleep for the night?"], "target": [6, 5]},
            {"turn": 2, "day": 1, "time": 600, "rejected": "A menu is open."},
            {"turn": 3, "day": 2, "time": 600, "action": "choose_option", "args": {"index": 1},
             "menu": "No Menu", "sleep_selected": True},
            {"turn": 4, "day": 2, "time": 600, "action": "wait", "args": {"seconds": 1}, "notebook_edit_dropped": [
                {"field": "finding_update",
                 "reason": "A finding update requires slot 0–3 and at most 160 characters of text."}]}])
        # The trace's own rejected event keeps the shape every earlier trace has.
        rejected = next(e for e in events if e["event"] == "rejected")
        self.assertEqual({k: rejected[k] for k in ("turn", "rejected")}, {"turn": 2, "rejected": "A menu is open."})

    def test_the_step_log_holds_one_hundred_lines_and_drops_the_oldest(self):
        # A bounded window keeps the cost of a request predictable however long a day runs.
        events = []
        decide = Mock(side_effect=lambda inputs, **images: response("wait", seconds=1, current_plan=None))
        run_pilot(Game(), decide, events.append, limit=103, delay=lambda _: None, features=LOG_ON)
        logs = [e["input"]["notebook"]["step_log"] for e in events if e["event"] == "request"]
        self.assertEqual([len(logs[n]) for n in (0, 5, 100, 102)], [0, 5, 100, 100])
        self.assertEqual([line["turn"] for line in logs[102]], list(range(3, 103)))

    def test_observed_facts_are_off_by_default_and_come_from_the_runner_alone(self):
        # Recorded conditions must stay rebuildable. The facts are the runner's count, so
        # no action schema may write them, and nothing in the runner may read the evaluator:
        # its measures of work left undone must never reach the model.
        self.assertFalse(pilot.MemoryFeatures().observed_facts)
        self.assertFalse(FEATURES.observed_facts)
        self.assertEqual(pilot.model_tools(FACTS_ON), pilot.model_tools(pilot.MemoryFeatures()))
        self.assertNotIn("comparison_metrics", Path(pilot.__file__).read_text(encoding="utf-8"))
        off, on = pilot.notebook_instructions(pilot.MemoryFeatures()), pilot.notebook_instructions(FACTS_ON)
        self.assertNotIn("observed,", off)
        self.assertEqual(on, off + (
            " The notebook includes observed, a count for each day of what the game runner saw change after "
            "your actions. You cannot edit it. items counts, by name, how many of each item entered and left "
            "your inventory. An item leaves when it is planted, shipped, eaten or dropped, so a count under "
            "left_inventory is not a loss. money_change is the change in money, tilled, planted, watered and crops_removed count tiles that changed in that "
            "way, refills counts the times an item's water_left rose, and action_results counts the game's own "
            "reports. It records what changed and says nothing about what is left to do."))

    def test_each_kind_of_change_is_counted_once_under_its_own_name_and_day(self):
        # Completion comes from game state, not from the model's note. Each line below is
        # shaped like a step-log line from the Viewport episodes: a tile holds only the
        # fields that changed.
        dirt, crop = "StardewValley.TerrainFeatures.HoeDirt", {"seed_id": "472", "index_harvest": "24"}
        def line(day, **changes):
            return {"turn": 1, "day": day, "time": 700, "action": "use", "args": {"direction": "down"}, **changes}
        def tile(**fields):
            return [{"position": [66, 19], **fields}]
        def held(water):
            # The observation before the action: 500g and a watering can at this level.
            return {"money": 500, "inventory": [{"slot": 2, "name": "Watering Can", "quantity": 1, "water_left": water}]}
        lines = [
            (line(1, items={"Parsnip Seeds": 15}, menu="Chest"), held(40)),
            (line(1, tiles=tile(terrain=dirt)), held(40)),
            (line(1, items={"Parsnip Seeds": -1}, tiles=tile(crop=crop, watered=False, growth_stage="0 of 4")), held(40)),
            (line(1, water_left={"Watering Can": 39}, tiles=tile(watered=True)), held(40)),
            # Water poured where nothing became watered changes no tile. It is neither a
            # watered tile nor a refill. The lower level is in the world and in the log.
            (line(1, water_left={"Watering Can": 38}), held(39)),
            # A weed cut down is a tile change with no name in the table. It is not counted.
            (line(1, tiles=tile(object=None, static_passable=True)), held(38)),
            # A seed planted on soil that was already wet shows a crop that is watered at once.
            (line(1, items={"Parsnip Seeds": -1}, tiles=tile(crop=crop, watered=True)), held(38)),
            # The level rose, at a pond or any other source: one refill, however much was added.
            (line(1, water_left={"Watering Can": 40}), held(0)),
            (line(5, items={"Parsnip": 1}, tiles=tile(crop=None, watered=None, ready_to_harvest=None)), held(40)),
            (line(5, items={"Parsnip": -1}, action_result="shipped"), held(40)),
            (line(5, no_observed_change=True, target_facts={}, action_result=None), held(40)),
            # The payment arrives overnight and is dated by the morning the model saw it.
            (line(6, money=535, sleep_selected=True), held(40)),
        ]
        observed = []
        for entry, before in lines:
            earlier = json.dumps(observed)
            later = pilot.add_facts(observed, entry, before)
            # An earlier request's recorded notebook must never change under it.
            self.assertEqual(json.dumps(observed), earlier)
            observed = later
        self.assertEqual(observed, [
            {"day": 1, "items": {"Parsnip Seeds": {"entered_inventory": 15, "left_inventory": 2}}, "tilled": 1, "planted": 2, "watered": 2,
             "refills": 1},
            {"day": 5, "items": {"Parsnip": {"entered_inventory": 1, "left_inventory": 1}}, "crops_removed": 1,
             "action_results": {"shipped": 1}},
            {"day": 6, "money_change": 35}])
        # Keys are shown in one fixed order, whatever order the changes arrived in.
        self.assertEqual(list(observed[0]), ["day", "items", "tilled", "planted", "watered", "refills"])
        # A day with nothing observed is present and empty: played, and nothing changed.
        self.assertEqual(pilot.add_day(observed, 7)[-1], {"day": 7})
        self.assertIs(pilot.add_day(observed, 5), observed)

    def test_observed_facts_reach_the_model_with_or_without_the_step_log(self):
        # The two fields are separate conditions for a replay. The facts are built from
        # the same line as the log, and must not need the log to be shown.
        def act(name, **args):
            return response(name, current_plan=None, **args)
        for features in (FACTS_ON, MemoryFeatures(recent_actions=False, step_log=True, observed_facts=True)):
            with self.subTest(features=features):
                events = []
                decisions = [act("interact", direction="right"), act("choose_option", index=1), act("wait", seconds=1)]
                run_pilot(Game(), Mock(side_effect=decisions), events.append, limit=3, delay=lambda _: None,
                          features=features)
                books = [e["input"]["notebook"] for e in events if e["event"] == "request"]
                self.assertEqual("step_log" in books[0], features.step_log)
                # Day 1 is listed before anything has happened on it, and stays after the night.
                self.assertEqual([book["observed"] for book in books],
                                 [[{"day": 1}], [{"day": 1}], [{"day": 1}, {"day": 2}]])

    def test_observed_facts_of_an_archived_episode_are_sums_over_its_step_log_lines(self):
        # The guard against leaking the evaluator's measures: every count must be a sum
        # over lines the model was shown. This rebuilds the lines of the first Viewport
        # episode and compares the facts with a separate recount and with known days.
        trace = Path(__file__).parent / "runs/20261127-farm-viewport-1/episode.jsonl"
        if not trace.exists():
            self.skipTest("runs/ is not tracked. The archived episode is not on this machine.")
        with trace.open(encoding="utf-8") as stored:
            events = [json.loads(text) for text in stored]
        requests = {e["turn"]: e["input"]["world"] for e in events if e["event"] == "request"}
        dispatched = {e["turn"]: e for e in events if e["event"] == "dispatch"}
        trace_only = ("event", "utc", "turn", "state", "effects", "action_ms")
        lines, observed = [], []
        for event in events:
            if event["event"] != "observed":
                continue
            before, action = requests[event["turn"]], dispatched[event["turn"]]
            line = pilot.log_line({"turn": event["turn"], "action": action["action"], "args": action["args"]},
                                  before, event["state"], event["effects"],
                                  {k: v for k, v in event.items() if k not in trace_only}, [])
            water = next(item["water_left"] for item in before["inventory"] if "water_left" in item)
            lines.append((line, before["money"], water))
            observed = pilot.add_facts(observed, line, before)
        by_day = {entry["day"]: entry for entry in observed}
        for day, entry in by_day.items():
            today = [entry for entry in lines if entry[0]["day"] == day]
            tiles = [tile for line, _, _ in today for tile in line.get("tiles", [])]
            changes = [(name, count) for line, _, _ in today for name, count in line.get("items", {}).items()]
            recount = {
                "tilled": sum(tile.get("terrain", "").endswith("HoeDirt") for tile in tiles),
                "planted": sum(bool(tile.get("crop")) for tile in tiles),
                "watered": sum(tile.get("watered") is True for tile in tiles),
                "crops_removed": sum("crop" in tile and not tile["crop"] for tile in tiles),
                "money_change": sum(line["money"] - money for line, money, _ in today if "money" in line),
                "refills": sum(line.get("water_left", {}).get("Watering Can", -1) > water for line, _, water in today),
                "gained": sum(count for _, count in changes if count > 0),
                "lost": -sum(count for _, count in changes if count < 0),
                "reports": sum(isinstance(line.get("action_result"), str) for line, _, _ in today)}
            items = entry.get("items", {}).values()
            found = {**{name: entry.get(name, 0) for name in ("tilled", "planted", "watered", "crops_removed",
                                                              "money_change", "refills")},
                     "gained": sum(item.get("entered_inventory", 0) for item in items),
                     "lost": sum(item.get("left_inventory", 0) for item in items),
                     "reports": sum(entry.get("action_results", {}).values())}
            self.assertEqual(found, recount, f"day {day}")
        # Known from the episode: 15 seeds taken and 10 planted on Spring 1, 10 parsnips
        # harvested and shipped on Spring 5, and 350g paid on the morning of Spring 6.
        self.assertEqual(by_day[1], {"day": 1, "items": {"Parsnip Seeds": {"entered_inventory": 15, "left_inventory": 10}},
                                     "tilled": 10, "planted": 10, "watered": 10})
        self.assertEqual(by_day[5], {"day": 5, "items": {"Parsnip": {"entered_inventory": 10, "left_inventory": 10}}, "watered": 3,
                                     "crops_removed": 10, "action_results": {"shipped": 1}})
        self.assertEqual(by_day[6], {"day": 6, "money_change": 350, "watered": 3})

    def test_the_plan_interval_is_off_by_default_and_adds_one_sentence_and_no_tool_field(self):
        # Recorded conditions must stay rebuildable: with this off, wording, tools and the
        # notebook are what the episodes of December 3 were run with.
        self.assertFalse(pilot.MemoryFeatures().plan_interval)
        self.assertFalse(FEATURES.plan_interval)
        with self.assertRaisesRegex(ValueError, "The plan interval requires current_plan"):
            MemoryFeatures(current_plan=False, plan_interval=True)
        on = MemoryFeatures(plan_interval=True)
        # The tool is the same on every turn, so the provider's prompt cache is not broken.
        self.assertEqual(pilot.model_tools(on), pilot.model_tools(MemoryFeatures()))
        with_rule, without = pilot.notebook_instructions(on), pilot.notebook_instructions(MemoryFeatures())
        self.assertNotIn("plan_state", without)
        self.assertEqual(with_rule.replace(" " + pilot.PLAN_GUIDE, ""), without)
        self.assertIn("Null keeps it unchanged. " + pilot.PLAN_GUIDE, with_rule)
        game, events = Game(), []
        run_pilot(game, Mock(side_effect=[response("wait", seconds=1, current_plan="x")] * 2), events.append,
                  limit=2, delay=lambda _: None)
        self.assertNotIn("plan_state", [e for e in events if e["event"] == "request"][1]["input"]["notebook"])

    def test_the_plan_is_replaced_only_on_a_days_first_turn_or_after_the_interval(self):
        # The failure this targets: in three of five episodes on December 3 the plan was
        # rewritten to "All ten parsnips are planted" a turn or two after the last planting,
        # with seeds in hand, and the model went to bed. A plan that changes at intervals
        # still reads as it was written before the work.
        game, events = Game(), []
        def act(plan, name="wait", **args):
            return response(name, current_plan=plan, **(args or {"seconds": 1}))
        decisions = ([act("Plant all 15 seeds."), act("All ten are planted. Sleep."), act("Plant all 15 seeds.")]
                     + [act(None)] * 22
                     + [act("Water the last crop."), act(None, "interact", direction="up"),
                        act(None, "choose_option", index=1), act("Water every crop."), act("All watered. Sleep."),
                        act(None)])
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=len(decisions), delay=lambda _: None,
                  features=MemoryFeatures(plan_interval=True))
        books = {e["turn"]: e["input"]["notebook"] for e in events if e["event"] == "request"}
        sent = {e["turn"]: e for e in events if e["event"] == "dispatch"}
        self.assertEqual(len(sent), len(decisions))  # No action was lost to a dropped plan.
        # The field sits beside the plan, and before any plan is written every turn is open.
        self.assertEqual(list(books[1])[:2], ["current_plan", "plan_state"])
        self.assertEqual(books[1]["plan_state"], {"written_turn": None, "written_day": None, "next_edit_turn": 1})
        first = {"written_turn": 1, "written_day": 1, "next_edit_turn": 26}
        self.assertEqual((books[2]["current_plan"], books[2]["plan_state"]), ("Plant all 15 seeds.", first))
        # Turn 2 is too early. The edit is dropped with its reason and the action goes ahead.
        self.assertEqual(sent[2]["dropped_edits"], [{
            "field": "current_plan", "proposed": "All ten are planted. Sleep.",
            "reason": "The plan can be replaced on the first turn of a day or from turn 26."}])
        self.assertEqual((books[3]["current_plan"], books[3]["plan_state"]), ("Plant all 15 seeds.", first))
        # Sending the plan again word for word is no replacement: nothing is dropped and
        # the interval does not start again.
        self.assertNotIn("dropped_edits", sent[3])
        self.assertEqual(books[26]["plan_state"], first)
        # Turn 26 is 25 turns after the plan was written.
        second = {"written_turn": 26, "written_day": 1, "next_edit_turn": 51}
        self.assertEqual((books[27]["current_plan"], books[27]["plan_state"]), ("Water the last crop.", second))
        # Turn 29 is the first turn of Spring 2, so the plan can change three turns later.
        third = {"written_turn": 29, "written_day": 2, "next_edit_turn": 54}
        self.assertEqual((books[30]["current_plan"], books[30]["plan_state"]), ("Water every crop.", third))
        # The day's second turn is closed again.
        self.assertEqual(sent[30]["dropped_edits"][0]["reason"],
                         "The plan can be replaced on the first turn of a day or from turn 54.")
        self.assertEqual((books[31]["current_plan"], books[31]["plan_state"]), ("Water every crop.", third))

    def test_close_facts_are_off_by_default_and_add_one_sentence_to_the_step_wording(self):
        # Recorded conditions must stay rebuildable, and the replay of December 3 must stay
        # comparable: with this off, the step list reads exactly as it did then.
        self.assertFalse(pilot.MemoryFeatures().close_facts)
        self.assertFalse(FEATURES.close_facts)
        with self.assertRaisesRegex(ValueError, "Close facts require steps"):
            MemoryFeatures(close_facts=True)
        self.assertEqual(pilot.model_tools(CLOSE_FACTS_ON), pilot.model_tools(STEPS_ON))
        off, on = pilot.notebook_instructions(STEPS_ON), pilot.notebook_instructions(CLOSE_FACTS_ON)
        self.assertNotIn("observed_while_open", off)
        sentence = (" A closed step also shows observed_while_open, the game runner's count of what changed "
                    "between the turn the step was added and the turn it was closed.")
        self.assertEqual(on.replace(sentence, ""), off)
        self.assertIn("Replacing current_plan does not change the steps." + sentence, on)
        # The edit itself stamps the turn and day only. The count is written after the action.
        listed = pilot.update_steps(pilot.empty_steps(), {"add": ["x"], "close": []}, 1, 1)
        self.assertNotIn("observed_while_open", pilot.update_steps(listed, {"add": [], "close": [1]}, 2, 1)["closed"][0])

    def test_a_closed_step_shows_what_changed_from_its_add_through_its_closing_action(self):
        # A close is the model's claim. In the replay of December 3 a planting step was
        # closed with two seeds in hand, and gift steps were closed by the very action
        # that took the seeds. The runner's count beside the close must cover the step's
        # own span, both end turns included, and nothing outside it.
        crop = {"seed_id": "472", "index_harvest": "24"}
        held = {"money": 500, "inventory": [{"slot": 2, "name": "Watering Can", "quantity": 1, "water_left": 40}]}
        def planted(turn, day=1):
            return ({"turn": turn, "day": day, "time": 700, "action": "use", "args": {"direction": "down"},
                     "items": {"Parsnip Seeds": -1}, "tiles": [{"position": [60 + turn, 19], "crop": crop}]}, held)
        lines = [planted(turn) for turn in range(1, 6)] + [planted(6, day=2), planted(7, day=2)]
        def close(listed, ids, turn, day, upto):
            # The runner applies the edit, runs the action, then stamps with the lines so far.
            closed = pilot.update_steps(listed, {"add": [], "close": ids}, turn, day)
            return pilot.stamp_closed_steps(closed, lines[:upto], turn)
        listed = pilot.update_steps(pilot.empty_steps(), {"add": ["early"], "close": []}, 1, 1)
        listed = pilot.update_steps(listed, {"add": ["late", "idle"], "close": []}, 3, 1)
        seen = json.dumps(listed)
        both = close(listed, [1, 2], 5, 1, upto=5)
        self.assertEqual(json.dumps(listed), seen)
        def day(number, count):
            return {"day": number, "items": {"Parsnip Seeds": {"left_inventory": count}}, "planted": count}
        # Step 1 was open over turns 1 to 5 and step 2 over turns 3 to 5.
        self.assertEqual([step["observed_while_open"] for step in both["closed"]], [[day(1, 5)], [day(1, 3)]])
        # The stamp equals the day's facts counted over the same lines, by the same function.
        recount = []
        for line, before in lines[:5]:
            recount = pilot.add_facts(recount, line, before)
        self.assertEqual(both["closed"][0]["observed_while_open"], recount)
        # A later turn's stamping leaves an earlier close as it was, though more has happened.
        later = close(both, [3], 7, 2, upto=7)
        self.assertEqual(later["closed"][:2], both["closed"])
        # A step open across a night has one entry for each day.
        self.assertEqual(later["closed"][2]["observed_while_open"], [day(1, 3), day(2, 2)])
        # A step whose span holds nothing counted shows its day as open and empty.
        idle = pilot.update_steps(pilot.empty_steps(), {"add": ["idle"], "close": []}, 9, 2)
        self.assertEqual(close(idle, [1], 10, 2, upto=7)["closed"][0]["observed_while_open"], [{"day": 2}])

    def test_close_facts_reach_the_model_and_the_trace_through_the_runner(self):
        # The runner must keep the lines itself, with no other memory feature turned on,
        # and the stamp must reach both the next request and the trace's record of the close.
        def act(name, steps, **args):
            return response(name, current_plan=None, step_updates=steps, **args)
        decisions = [act("interact", {"add": ["answer the sleep question"], "close": []}, direction="right"),
                     act("choose_option", None, index=1),
                     act("wait", {"add": [], "close": [1]}, seconds=1), act("wait", None, seconds=1)]
        events = []
        run_pilot(Game(), Mock(side_effect=decisions), events.append, limit=4, delay=lambda _: None,
                  features=CLOSE_FACTS_ON)
        books = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        self.assertEqual({"observed", "step_log"} & set(books[-1]), set())
        # This small game changes nothing countable. The step was open on both days, so both
        # are listed and empty: the action that ended the night is dated by the morning after.
        stamp = books[-1]["steps"]["closed"][0]["observed_while_open"]
        self.assertEqual(stamp, [{"day": 1}, {"day": 2}])
        # The dispatch event is written before the action runs, so it holds the close without
        # its count. The request that follows holds the step as the model saw it.
        closing = [e for e in events if e["event"] == "dispatch"][2]
        self.assertNotIn("observed_while_open", closing["step_edits"]["closed"][0])
        self.assertEqual({k: v for k, v in books[-1]["steps"]["closed"][0].items() if k != "observed_while_open"},
                         closing["step_edits"]["closed"][0])

    def test_default_tools_and_notebook_wording_still_match_an_archived_episode(self):
        # Archived traces are only comparable while their condition can be rebuilt. This
        # pins the default action schema and notebook wording to a recorded Viewport episode.
        trace = Path(__file__).parent / "runs/20261127-farm-viewport-1/episode.jsonl"
        if not trace.exists():
            self.skipTest("runs/ is not tracked. The archived episode is not on this machine.")
        with trace.open(encoding="utf-8") as lines:
            start = json.loads(next(lines))
        self.assertEqual(start["event"], "start")
        self.assertEqual(pilot.model_tools(pilot.MemoryFeatures()), start["tools"])
        recorded = pilot.MemoryFeatures(**start["memory_features"])
        self.assertIn(pilot.notebook_instructions(recorded).replace(
            "effects.target names the tile acted on", "effects.target names the intended adjacent tile"),
            start["instructions"])

    def test_validated_notebook_edits_persist_independently_and_rejections_do_not_write(self):
        game, events = Game(), []
        decisions = [
            response("wait", seconds=1, current_plan="Explore.", finding_update={"slot": 0, "text": "First observation."}),
            response("wait", seconds=1, current_plan=None, finding_update={"slot": 1, "text": "Second observation."}),
            response("wait", seconds=40, current_plan="Bad move.", finding_update={"slot": 0, "text": ""}),
            response("wait", seconds=1, current_plan="Revise plan."),
            response("wait", seconds=1, current_plan=None, finding_update={"slot": 0, "text": ""}),
        ]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=5, delay=lambda _: None)
        requests = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        self.assertEqual(requests[0], {**pilot.empty_notebook(), "recent_actions": []})
        self.assertEqual(requests[2]["findings"], requests[3]["findings"])
        self.assertEqual(requests[2]["current_plan"], requests[3]["current_plan"])
        self.assertIn("rejected", requests[3]["recent_actions"][-1])
        self.assertEqual(requests[4]["findings"], requests[2]["findings"])
        last = [e["notebook"] for e in events if e["event"] == "dispatch"][-1]
        self.assertEqual(last, {"current_plan": "Revise plan.", "findings": [
            None, {"text": "Second observation.", "written_turn": 2}, None, None]})

    def test_cli_traces_each_handshake_before_retry_or_post(self):
        # Only DNS, TCP, TLS and the game are simulated. Run the real CLI,
        # HTTP serializer, retry loop and flushed JSONL sink for all three cases.
        endpoints = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.1", 443)),
                     (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:db8::1", 443, 0, 0))]
        for failures in (0, 1, 2):
            with self.subTest(failures=failures), TemporaryDirectory() as tmp:
                game = Game()
                project = Path(tmp)
                streams = []

                def attempts_on_disk():
                    trace = next((project / "runs").glob("*.jsonl"))
                    return [r for r in map(json.loads, trace.read_text().splitlines())
                            if r["event"] == "connection_attempt"]

                def connect(**kwargs):
                    if streams:
                        self.assertEqual(attempts_on_disk()[0]["outcome"], "failed")
                    endpoint = endpoints[len(streams)]
                    raw = mock_socket(endpoint[0], endpoint[4][0])
                    if failures == 0:
                        # The optional TCP-counter duplicate can fail independently of the live socket.
                        raw.dup.side_effect = OSError(errno.EMFILE, "no spare descriptor")
                    return SyncStream(raw)

                def wrap(context, raw, *, server_hostname):
                    self.assertEqual(server_hostname, "api.openai.com")
                    self.assertTrue(context.check_hostname)
                    tls = mock_socket()
                    streams.append(tls)
                    def handshake():
                        if hasattr(context, "_msg_callback"):
                            msg = ssl._TLSMessageType
                            context._msg_callback(tls, "write", 0, 22, msg.CLIENT_HELLO, b"private-marker")
                        if len(streams) <= failures:
                            raise TimeoutError(errno.ETIMEDOUT, "private-marker")
                        if hasattr(context, "_msg_callback"):
                            context._msg_callback(tls, "read", 0, 22, msg.FINISHED, b"private-marker")
                    handshake()
                    mock_http_reply(tls, response("interact", direction="right", current_plan=None))
                    return tls

                with (patch.object(pilot, "PROJECT", project), patch.object(pilot, "PilotClient", return_value=game),
                      patch.object(pilot, "read_key", return_value="private-marker"),
                      patch("httpcore2.SyncBackend.connect_tcp", side_effect=connect),
                      patch.object(ssl.SSLContext, "wrap_socket", autospec=True, side_effect=wrap),
                      patch("sys.argv", ["pilot.py", "--max-calls", "1"]),
                      redirect_stdout(StringIO()), redirect_stderr(StringIO())):
                    self.assertEqual(pilot.main(), 2 if failures == 2 else 1)
                rows = attempts_on_disk()
                self.assertEqual([r["attempt"] for r in rows], list(range(1, len(streams) + 1)))
                self.assertEqual(len(rows), 1 if failures == 0 else 2)
                for i, r in enumerate(rows):
                    self.assertEqual(r["turn"], 1)
                    self.assertEqual(r["outcome"], "failed" if i < failures else "connected")
                    peer = {"family": endpoints[i][0].name, "address": endpoints[i][4][0]}
                    self.assertEqual(r["peer"], peer)
                    self.assertIn("tls", r["connection_ms"])
                    if failures:
                        self.assertEqual(r["timeout_s"], 45)
                        if hasattr(ssl.SSLContext, "_msg_callback"):
                            messages = r["tls_messages"]
                            self.assertEqual(messages[0]["message"], "CLIENT_HELLO")
                            self.assertEqual(messages[-1]["message"], "CLIENT_HELLO" if i < failures else "FINISHED")
                            self.assertGreaterEqual(messages[0]["elapsed_ms"], 0)
                        self.assertIn(r["tcp_counters"]["status"], ("unavailable", "unsupported"))
                    else:
                        self.assertNotIn("tls_messages", r)
                        self.assertNotIn("tcp_counters", r)
                posts = [call for stream in streams for call in stream.send.call_args_list
                         if bytes(call.args[0]).startswith(b"POST ")]
                self.assertEqual(len(posts), int(failures < 2))
                self.assertEqual(len(game.actions), int(failures < 2))
                self.assertNotIn("private-marker", next((project / "runs").glob("*.jsonl")).read_text())

    def test_interruptions_in_flushed_cli_traces(self):
        # The model and the one failing game command exercise their real transports
        # against fake sockets. The rest of the game is the in-memory farmhouse.
        for scenario in ("headers", "partial_observe", "lost_move", "headers_and_resume", "resume"):
            with self.subTest(scenario=scenario), TemporaryDirectory() as tmp:
                game, live = Game(), pilot.PilotClient(10783)
                private = "private-fixture-marker"
                link = MagicMock()
                wire = link.__enter__.return_value
                wire.recv.side_effect = ([private.encode(), TimeoutError(private)]
                                         if scenario == "partial_observe" else [TimeoutError(private)])
                if scenario == "partial_observe":
                    original = game.observe
                    # Time out reading the post-decision world, after two good reads.
                    reads = iter([original, original, live.observe])
                    game.observe = lambda: next(reads)()
                if scenario in ("headers_and_resume", "resume"):
                    game.resume_game = live.resume_game
                if scenario == "lost_move":
                    raw = json.loads(game.observe())
                    raw["SurroundingsData"].append({"position": [6, 5]})
                    game.observe = lambda: json.dumps(raw)
                    game.move_offset = live.move_offset
                with (patch.object(pilot, "PROJECT", Path(tmp)),
                      patch.object(pilot, "read_key", return_value=private),
                      patch.object(pilot, "PilotClient", return_value=game),
                      patch("parsnip.socket.create_connection", return_value=link),
                      patch("httpcore2.SyncBackend.connect_tcp") as https,
                      patch.object(ssl.SSLContext, "wrap_socket") as wrap,
                      patch("sys.argv", ["pilot.py", "--max-calls", "1"]),
                      redirect_stdout(StringIO()), redirect_stderr(StringIO())):
                    conn = mock_socket()
                    https.return_value = SyncStream(mock_socket())
                    wrap.return_value = conn
                    if scenario.startswith("headers"):
                        conn.recv.side_effect = TimeoutError(private)
                    else:
                        mock_http_reply(conn, response("move", dx=1, dy=0, current_plan=None))
                    self.assertEqual(pilot.main(), 2)
                text = next((Path(tmp) / "runs").glob("*.jsonl")).read_text()
                self.assertNotIn(private, text)
                rows = [json.loads(line) for line in text.splitlines()]
                failures = [r for r in rows if r["event"] == "interruption"]
                expected = {
                    "headers": [("OpenAI", "responses.create", "response_headers")],
                    "partial_observe": [("StarDojo", "observe_v2", "receive")],
                    "lost_move": [("StarDojo", "move_relative", "receive")],
                    "resume": [("StarDojo", "resume", "receive")],
                    "headers_and_resume": [("OpenAI", "responses.create", "response_headers"),
                                           ("StarDojo", "resume", "receive")],
                }
                self.assertEqual([(r["service"], r["operation"], r["stage"]) for r in failures], expected[scenario])
                for r in failures:
                    self.assertEqual(r["turn"], 1)
                    self.assertEqual(r["error"], "TimeoutError")
                    self.assertTrue(r["utc"].endswith("+00:00"))
                    self.assertGreaterEqual(r["elapsed_s"], 0)
                    # A move waits longer than other game commands, because the mod
                    # replies only when the walk ends (pilot.MOVE_REPLY_SECONDS).
                    self.assertEqual(r["timeout_s"], 45 if r["service"] == "OpenAI"
                                     else 60 if r["operation"] == "move_relative" else 30)
                self.assertEqual(rows[-1]["outcome"], "interrupted")
                self.assertEqual(rows[-1]["summary"]["calls_attempted"], 1)
                events = [r["event"] for r in rows]
                if scenario == "headers":
                    self.assertEqual(events[-3:], ["interruption", "clock_resume", "end"])
                elif scenario == "partial_observe":
                    self.assertEqual(failures[0]["reply_bytes"], len(private))
                elif scenario == "lost_move":
                    self.assertEqual(events[-3:], ["dispatch", "interruption", "end"])
                    self.assertEqual(failures[0]["command_outcome"], "unknown")
                    wire.sendall.assert_called_once_with(b"move_relative%1%0")
                elif scenario == "resume":
                    self.assertEqual(events[-3:], ["response", "interruption", "end"])
                else:
                    self.assertEqual(events[-3:], ["interruption", "interruption", "end"])
                    self.assertIn("OpenAI", rows[-1]["reason"])
                posts = [c for c in conn.send.call_args_list if bytes(c.args[0]).startswith(b"POST ")]
                self.assertEqual(len(posts), 1)

    @patch("baseline.TimedHTTPSConnection")
    def test_open_map_attaches_one_image_and_menu_rules_still_apply(self, connect):
        # Inspect the serialized request at the HTTP boundary without making a paid call.
        game, events = Game(), []
        png = b"map image fixture"
        game.open_map = lambda: setattr(game, "menu", {"type": "Map"})
        game.exit_menu = lambda: setattr(game, "menu", {"type": "No Menu"})
        game.map_png = Mock(return_value=png)
        conn = connect.return_value
        result = conn.getresponse.return_value
        result.status = 200
        actions = [response("open_map", current_plan=None), response("move", dx=0, dy=1, current_plan=None),
                   response("close_menu", current_plan=None), response("wait", seconds=1, current_plan=None)]
        result.read.side_effect = [json.dumps(a).encode() for a in actions]
        with TemporaryDirectory() as directory:
            run_pilot(game, partial(request_action, key="dummy", tools=pilot.TOOLS),
                      events.append, limit=4, delay=lambda _: None, map_archive=Path(directory) / "map-images")
            meta = next(e["map_image"] for e in events if "map_image" in e)
            self.assertEqual((Path(directory) / meta["file"]).read_bytes(), png)
        inputs = [json.loads(call.args[2])["input"] for call in conn.request.call_args_list]
        self.assertEqual([isinstance(i, str) for i in inputs], [True, False, True, True])
        text, image = inputs[1][0]["content"]
        self.assertEqual(json.loads(text["text"])["world"]["menu"]["type"], "Map")
        self.assertEqual(image, {"type": "input_image", "detail": "high",
                                 "image_url": "data:image/png;base64," + base64.b64encode(png).decode()})
        self.assertEqual(json.loads(inputs[-1])["world"]["menu"]["type"], "No Menu")
        self.assertEqual([e["turn"] for e in events if "map_image" in e], [2])
        self.assertEqual([e["rejected"] for e in events if e["event"] == "rejected"], ["A menu is open."])
        game.map_png.assert_called_once()

    def test_the_observation_counts_the_empty_inventory_slots(self):
        # On December 9, 2026 an episode filled all 12 slots, then spent about 275 turns
        # failing to harvest and to pick up drops, with nothing to tell it why. A player
        # sees the full toolbar at a glance. The count is of empty slots only: a filled
        # slot can still take more of the item it holds.
        raw = json.loads(Game().observe())
        held = len(raw["Player"]["Inventory"])
        self.assertEqual(pilot.view(raw)["free_slots"], 0)
        raw["Player"]["Inventory"] += [{"Name": None, "Quantity": None}, {"Name": "Fiber", "Quantity": 9},
                                       {"Name": None, "Quantity": None}]
        world = pilot.view(raw)
        self.assertEqual(world["free_slots"], 2)
        self.assertEqual(len(world["inventory"]), held + 3)

    def test_can_level_survives_projection_even_when_unselected_and_empty(self):
        raw = json.loads(Game().observe())
        can = {"Name": "Watering Can", "Quantity": 1}
        raw["Player"]["Inventory"].append(can)
        for level in (None, 0, 40, 39):
            if level is not None:
                can["WaterLeft"] = level
            slot = pilot.view(raw)["inventory"][1]
            self.assertEqual(slot["quantity"], 1)
            if level is None:
                self.assertNotIn("water_left", slot)
            else:
                self.assertEqual(slot["water_left"], level)
        self.assertNotIn("water_left", pilot.view(raw)["inventory"][0])

    def test_targeted_tile_is_named_and_an_empty_result_is_explicit(self):
        # An empty effects dict could mean "nothing there", "wrong tile" or "the game failed".
        # Naming the target and flagging no change removes the first two ambiguities.
        floor = {"location": "SeedShop", "position": [8, 23], "facing": "right",
                 "tiles": [{"position": [8, 22], "static_passable": True}]}
        turned = {**floor, "facing": "up"}
        effects = pilot.describe_target({"facing": "up"}, floor, turned, "up")
        self.assertEqual(effects, {"facing": "up", "no_observed_change": True,
                                   "target": {"position": [8, 22], "facts": {"static_passable": True},
                                              "changed": False}})
        # A tile outside the listed tiles has unknown facts, which differs from a bare tile.
        unlisted = pilot.describe_target({}, floor, floor, "left")
        self.assertIsNone(unlisted["target"]["facts"])
        self.assertTrue(unlisted["no_observed_change"])

    def test_target_after_an_area_change_reports_only_what_was_aimed_at(self):
        # Facts in a new area cannot show whether the old target changed.
        porch = {"location": "Farm", "position": [64, 15], "facing": "up",
                 "tiles": [{"position": [64, 14], "door": "Farmhouse"}]}
        inside = {"location": "FarmHouse", "position": [3, 11], "facing": "up", "tiles": []}
        effects = pilot.describe_target({"location": "FarmHouse"}, porch, inside, "up")
        self.assertEqual(effects["target"], {"position": [64, 14], "facts": {"door": "Farmhouse"}})
        self.assertNotIn("no_observed_change", effects)

    def test_nondefault_game_reply_is_kept_as_the_action_result(self):
        # The mod answers "Message received" by default; anything else is an explicit outcome.
        state = {"menu": {"type": "No Menu"}}
        for reply, expected in (("Message received", {}), (None, {}),
                                ("nothing_selected_to_ship", {"action_result": "nothing_selected_to_ship"})):
            client = Mock()
            client.interact.return_value = reply
            with self.subTest(reply=reply), patch("pilot.settle", return_value=state):
                _, details = pilot.dispatch(client, "interact", {"direction": "up"}, state, lambda s: None)
                self.assertEqual(details, expected)
                client.interact.assert_called_once_with(0)

    def test_water_tiles_survive_projection(self):
        # The guide says the can refills from adjacent water, so water must be observable.
        # Raw tile_properties render the game's "T" flag as "True"; only that flag marks water.
        raw = json.loads(Game().observe())
        raw["SurroundingsData"] = [
            {"position": [5, 4], "tile_properties": "Water: True; ", "static_passable": False},
            {"position": [5, 6], "tile_properties": "Diggable: True; "},
            {"position": [6, 5], "tile_properties": "Water: False; "}]
        tiles = {tuple(t["position"]): t for t in pilot.view(raw)["tiles"]}
        self.assertIs(tiles[(5, 4)]["water"], True)
        self.assertNotIn("water", tiles[(5, 6)])
        self.assertNotIn("water", tiles[(6, 5)])

    def test_voluntary_sleep_and_note_survive_to_day_four_without_a_fourth_day_action(self):
        # The fake model decides to sleep early. A fully played date horizon requires no reward.
        game = Game()
        events = []
        def decide(inputs):
            self.assertTrue(game.paused)
            if game.menu["type"] == "No Menu":
                if game.day > 1:
                    self.assertEqual(inputs["notebook"]["current_plan"], "I chose an early bedtime.")
                return response("interact", direction="right", current_plan="I chose an early bedtime.")
            return response("choose_option", index=1, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=6, delay=lambda _: None)
        self.assertEqual(outcome, "completed")
        self.assertEqual(game.day, 4)
        self.assertFalse(game.paused)
        self.assertEqual(len(game.actions), 6)
        self.assertFalse(any(d == 4 for _, d in game.actions))
        totals = pilot.summarize(events)
        self.assertEqual(totals["calls_attempted"], 6)
        self.assertEqual(list(totals["days"]), [1, 2, 3])
        for day in totals["days"].values():
            self.assertEqual(day["night_ending"], "selected_sleep")
            self.assertEqual(day["last_note"], "I chose an early bedtime.")

    def test_wrong_save_spends_zero_calls(self):
        # Spring 2 in the farmhouse looks playable but is not the requested experiment.
        game, decide = Game(), Mock()
        game.day = 2
        with self.assertRaisesRegex(TrialError, "Spring 1"):
            run_pilot(game, decide, lambda _: None)
        decide.assert_not_called()
        self.assertFalse(game.actions)

    def test_bad_slot_consumes_budget_without_moving_or_advancing(self):
        # A malformed integer (JSON true) must never select inventory slot 1.
        game, events = Game(), []
        decide = Mock(return_value=response("choose_item", slot_index=True, current_plan=None))
        self.assertEqual(run_pilot(game, decide, events.append, limit=121), "budget_exhausted")
        self.assertEqual(decide.call_count, 121)
        self.assertEqual(len([e for e in events if e["event"] == "rejected"]), 121)
        self.assertFalse(game.actions)
        self.assertEqual(pilot.summarize(events)["last_observed"]["day"], 1)

    def test_provider_exception_or_ctrl_c_restores_clock(self):
        # A connection failure or operator stop can happen while the game is paused.
        for error in (TimeoutError(), KeyboardInterrupt()):
            game = Game()
            with self.assertRaises(type(error)):
                run_pilot(game, Mock(side_effect=error), lambda _: None)
            self.assertFalse(game.paused)
            self.assertFalse(game.actions)

    def test_lost_game_reply_is_logged_before_dispatch_and_never_replayed(self):
        # The game may have applied the interaction before losing its reply.
        game, events = Game(), []
        game.interact = Mock(side_effect=ConnectionError())
        with self.assertRaises(ConnectionError):
            run_pilot(game, Mock(return_value=response("interact", direction="down", current_plan=None)), events.append)
        game.interact.assert_called_once_with(2)
        self.assertEqual(events[-1]["event"], "dispatch")

    def test_model_can_decline_sleep(self):
        # The runner must respect No and cannot auto-sleep to satisfy the deadline.
        game = Game()
        game.menu = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"], "responses": [
            {"responseKey": "Yes"}, {"responseKey": "No"}]}
        before = pilot.observe(game)
        # This mock ignores every press, like the real game on a fresh question. Since
        # 2026-11-24 an answer that visibly did nothing is pressed once more, and only once.
        game.choose_option = Mock()
        after, detail = pilot.dispatch(game, "choose_option", {"index": 2}, before, lambda _: None)
        self.assertEqual(game.choose_option.call_args_list, [((2,),), ((2,),)])
        self.assertEqual(after["day"], 1)
        self.assertNotIn("sleep_selected", detail)

    def test_same_sleep_prompt_is_confirmed_at_most_twice(self):
        # Match the behavior observed live: the first press only renders the question.
        game = Game()
        game.interact(1)
        before = pilot.observe(game)
        ordinary = game.choose_option
        game.choose_option = Mock()
        def answer_on_second(index):
            if game.choose_option.call_count == 2:
                ordinary(index)
        game.choose_option.side_effect = answer_on_second
        after, detail = pilot.dispatch(game, "choose_option", {"index": 1}, before, lambda _: None)
        self.assertEqual(after["day"], 2)
        self.assertTrue(detail["same_sleep_question_confirmed_twice"])

    def test_local_observation_only_and_crops_report_water(self):
        # Nearby entities describe this world. A distant building and raw save metadata stay local.
        raw = json.loads(Game().observe())
        raw["Buildings"] = [{"name": "private-distant", "doorPosition": "15, 12"}]
        raw["Exits"] = [{"target": "Farm", "position": "5, 5"}]
        raw["Crops"] = [{"position": "5, 5", "isWatered": True}]
        view = pilot.view(raw)
        self.assertNotIn("private", json.dumps(view))
        self.assertTrue(view["tiles"][0]["watered"])
        self.assertEqual(view["tiles"][0]["exit"], "Farm")

    def test_only_a_ready_crop_is_marked_ready_to_harvest(self):
        # The six baseline episodes harvested by accident, because a mature crop looked
        # the same as a seedling. The mod now reports the game's own readiness test. The
        # tile must carry it when true and stay unmarked when false, so an unready crop
        # is never shown as ready.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": False, "ready_for_harvest": True}]
        self.assertIs(pilot.view(raw)["tiles"][0]["ready_to_harvest"], True)
        raw["Crops"] = [{"position": "5, 5", "isWatered": False, "ready_for_harvest": False}]
        self.assertNotIn("ready_to_harvest", pilot.view(raw)["tiles"][0])

    def test_a_crop_record_without_the_readiness_flag_projects_as_before(self):
        # Builds before November 25 and every archived trace have no readiness flag.
        # Absent means not reported. It must not be read as ready, and it must not break
        # replaying an old observation.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True}]
        tile = pilot.view(raw)["tiles"][0]
        self.assertNotIn("ready_to_harvest", tile)
        self.assertTrue(tile["watered"])

    def test_a_readiness_flag_that_is_not_a_boolean_is_refused(self):
        # A truthy string such as "False" would otherwise mark an unready crop as ready
        # and send the model to harvest nothing.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": "False"}]
        with self.assertRaises(pilot.TrialError):
            pilot.view(raw)

    def test_a_growing_crop_shows_its_growth_stage(self):
        # In the first intervention two episodes skipped watering and could not see
        # that their crops had stopped advancing. The stage is what a player reads from
        # the crop's sprite. It must appear on a growing crop, with the crop's own total.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": False,
                         "current_phase": 2, "growth_phases": 4}]
        self.assertEqual(pilot.view(raw)["tiles"][0]["growth_stage"], "2 of 4")

    def test_a_ready_or_dead_crop_shows_no_growth_stage(self):
        # A ready crop already carries ready_to_harvest, and a second field saying
        # "4 of 4" would add nothing. A dead crop will never advance, so a stage on it
        # would read as progress that cannot continue.
        raw = json.loads(Game().observe())
        crop = {"position": "5, 5", "isWatered": True, "current_phase": 4, "growth_phases": 4}
        raw["Crops"] = [{**crop, "ready_for_harvest": True}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])
        raw["Crops"] = [{**crop, "current_phase": 1, "ready_for_harvest": False, "isDead": True}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])

    def test_a_crop_record_without_the_phase_count_shows_no_growth_stage(self):
        # Builds before the growth build and every archived trace send current_phase
        # without the total. A bare stage has no scale, so nothing is shown and old
        # observations replay as before.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "current_phase": 2}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])

    def test_a_malformed_growth_stage_is_refused(self):
        # A stage the game cannot produce (a non-integer, a negative, a stage past the
        # total or a total of zero) means the mod and runner disagree. Showing it would
        # give the model a false picture of the crop, so the observation is refused.
        raw = json.loads(Game().observe())
        for phase, total in ((True, 4), ("2", 4), (2, "4"), (-1, 4), (5, 4), (0, 0), (None, 4)):
            with self.subTest(phase=phase, total=total):
                raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": False,
                                 "current_phase": phase, "growth_phases": total}]
                with self.assertRaises(pilot.TrialError):
                    pilot.view(raw)

    def test_wrong_tile_is_visible_in_effects(self):
        # Compare absolute positions so that a wrong-side hoe hit remains visible to Luna.
        before = pilot.observe(Game())
        after = json.loads(json.dumps(before))
        after["tiles"][0]["terrain"] = "HoeDirt"
        self.assertEqual(pilot.changes(before, after)["changed_tiles"], after["tiles"])

    def test_local_collision_preserves_blocked_open_and_unmeasured_tiles(self):
        raw = json.loads(Game().observe())
        raw["SurroundingsData"] = [
            {"position": [5, 5], "building_info": "Farmhouse", "static_passable": True},
            {"position": [5, 6], "static_passable": False},
            {"position": [5, 7]}, {"position": [15, 5], "static_passable": True}]
        tiles = pilot.view(raw)["tiles"]
        self.assertEqual(tiles, [
            {"position": [5, 5], "building": "Farmhouse", "static_passable": True},
            {"position": [5, 6], "static_passable": False}, {"position": [5, 7]}])

    def test_nearby_exit_without_terrain_is_visible_and_selectable_on_different_maps(self):
        # Warps can lie beyond either edge of the map's terrain grid.
        for location, origin, offset, target in (
                ("FarmHouse", (3, 11), (0, 1), "Farm"),
                ("Farm", (40, 1), (0, -2), "Backwoods")):
            with self.subTest(location=location):
                raw = json.loads(Game().observe())
                x, y = origin
                dx, dy = offset
                warp = [x + dx, y + dy]
                raw["Player"].update(Location=location, Position={"X": x, "Y": y})
                raw["SurroundingsData"] = [{"position": list(origin)}]
                raw["Exits"] = [{"target": target, "position": f"{warp[0]}, {warp[1]}"},
                               {"target": "Distant", "position": f"{x + 4}, {y}"}]
                state = pilot.view(raw)
                self.assertEqual(state["tiles"], [{"position": list(origin)}, {"position": warp, "exit": target}])
                self.assertEqual(pilot.validate(response("move", dx=dx, dy=dy, current_plan=None), state),
                                 ("move", {"dx": dx, "dy": dy}, None, []))
                for unseen in (1, 4):
                    with self.assertRaises(ValueError):
                        pilot.validate(response("move", dx=unseen, dy=0, current_plan=None), state)

    def list_state(self):
        """A farm observation with the farmer at 5,5 and the tiles east and south listed."""
        raw = json.loads(Game().observe())
        raw["Player"].update(Location="Farm", Position={"X": 5, "Y": 5})
        raw["SurroundingsData"] = [{"position": [5, 5]}, {"position": [6, 5]}, {"position": [5, 6]}]
        return pilot.view(raw)

    def test_the_list_action_is_offered_only_when_asked_for(self):
        # Every recorded condition must be sent the tools it was sent before, so the list
        # is an addition behind a setting and changes nothing when the setting is off.
        features = MemoryFeatures()
        self.assertEqual(pilot.model_tools(features), pilot.TOOLS)
        with_list = pilot.model_tools(features, input_list=True)
        self.assertEqual(with_list[1:], pilot.TOOLS)
        listed = with_list[0]
        self.assertEqual(listed["name"], pilot.LIST_ACTION)
        # One strict shape for each input, so a move without offsets cannot be written.
        shapes = listed["parameters"]["properties"]["inputs"]["items"]["anyOf"]
        self.assertEqual([shape["properties"]["action"]["enum"] for shape in shapes],
                         [["move"], ["choose_item"], ["use"], ["interact"]])
        for shape in shapes:
            self.assertEqual(shape["required"], list(shape["properties"]))
            self.assertFalse(shape["additionalProperties"])

    def test_a_list_is_accepted_whole_and_its_first_input_is_checked_like_a_single_action(self):
        # The first input is sent from the observation the model saw, so it meets the same
        # rules as a single action. Later inputs cannot be judged yet and pass through.
        state = self.list_state()
        schemas = {t["name"]: t["parameters"]["properties"]
                   for t in pilot.model_tools(MemoryFeatures(), input_list=True)}
        inputs = [{"action": "move", "dx": 1, "dy": 0}, {"action": "choose_item", "slot_index": 0},
                  {"action": "use", "direction": "right"}, {"action": "use", "direction": "right"}]
        name, args, edit, dropped = pilot.validate(
            response(pilot.LIST_ACTION, inputs=inputs, current_plan="Clear east."), state, schemas=schemas)
        self.assertEqual((name, args, dropped), (pilot.LIST_ACTION, {"inputs": inputs}, []))
        # The notebook fields are sent once for the whole list.
        self.assertEqual(edit[0], "Clear east.")
        self.assertEqual(pilot.split_input(inputs[0]), ("move", {"dx": 1, "dy": 0}))
        # A later move to a tile that is not listed now is not refused here: by the time it
        # is sent the farmer stands elsewhere and other tiles are listed.
        later = [{"action": "move", "dx": 1, "dy": 0}, {"action": "move", "dx": 9, "dy": 0}]
        pilot.validate(response(pilot.LIST_ACTION, inputs=later, current_plan=None), state, schemas=schemas)
        for bad, reason in (
                ([{"action": "move", "dx": 2, "dy": 0}], "not in the current observation"),
                ([{"action": "choose_item", "slot_index": 40}], "Unknown inventory slot"),
                ([], "1 to 4 inputs"),
                (inputs + inputs[:1], "1 to 4 inputs"),
                ([{"action": "close_menu"}], "only move, choose_item, use and interact"),
                ([{"action": "move", "dx": 1}], "Wrong arguments for an input"),
                ([{"action": "use", "direction": "north"}], "Unknown direction")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, reason):
                pilot.validate(response(pilot.LIST_ACTION, inputs=bad, current_plan=None), state, schemas=schemas)

    def test_a_later_input_is_checked_against_the_game_as_it_then_stands(self):
        # check_action with no decision observation is what the turn loop calls for the
        # second and later inputs. It applies the listed-tile and closed-exit rules to the
        # live state alone.
        state = self.list_state()
        fields = pilot.LIST_INPUTS["move"]
        pilot.check_action("move", {"dx": 0, "dy": 1}, fields, state)
        with self.assertRaisesRegex(ValueError, "not in the current observation"):
            pilot.check_action("move", {"dx": 3, "dy": 0}, fields, state)
        state["tiles"].append({"position": [4, 5], "exit": "BusStop"})
        with self.assertRaisesRegex(ValueError, "The exit to BusStop is closed"):
            pilot.check_action("move", {"dx": -1, "dy": 0}, fields, state, allowed_areas=("Farm", "FarmHouse"))

    def test_a_list_stops_only_on_a_result_the_model_could_not_have_counted_on(self):
        # Each stop hands the choice back to the model. The cases come from recorded play:
        # a swing at bare ground costs energy, so "nothing changed" alone misses it, and a
        # swing at a standing tree leaves its tile unchanged and must be allowed to repeat.
        before = {"day": 2, "location": "Farm", "position": [5, 5], "menu": {"type": "No Menu"}}

        def after(**changed):
            return {**before, **changed}

        def use(facts, changed, **effects):
            return {**effects, "target": {"position": [6, 5], "facts": facts, "changed": changed}}

        move = {"dx": 1, "dy": 0}
        tree = {"terrain": "StardewValley.TerrainFeatures.Tree", "tree": "grown", "static_passable": False}
        bare = {"static_passable": True, "diggable": True}
        for name, args, later, effects, expected in (
                ("move", move, after(position=[6, 5]), {}, None),
                ("move", move, after(), {}, "The move did not end on its target."),
                ("move", move, after(position=[6, 6]), {}, "The move did not end on its target."),
                ("move", move, after(position=[3, 9], location="FarmHouse"), {}, "The area changed."),
                ("interact", {"direction": "right"}, after(day=3), use(bare, True), "The day changed."),
                ("interact", {"direction": "right"}, after(menu={"type": "DialogueBox"}), use(bare, False),
                 "A menu opened."),
                ("choose_item", {"slot_index": 1}, after(), {"selected_slot": 1}, None),
                ("use", {"direction": "right"}, after(), use(tree, False, energy=268), None),
                ("use", {"direction": "right"}, after(), use(bare, True, energy=268), None),
                ("use", {"direction": "right"}, after(), use(bare, False, energy=268),
                 "The use met a tile with nothing on it and left it unchanged."),
                ("use", {"direction": "right"}, after(), use(None, False, energy=268),
                 "The use met a tile with nothing on it and left it unchanged."),
                ("use", {"direction": "right"}, after(), use(tree, False, no_observed_change=True),
                 "The use changed nothing.")):
            with self.subTest(name=name, expected=expected):
                self.assertEqual(pilot.list_stop(name, args, before, later, effects), expected)

    def run_list(self, game, inputs, turns=2):
        """Send one list on turn 1, then waits, and return the recorded events."""
        events = []
        decisions = [response(pilot.LIST_ACTION, inputs=inputs, current_plan="Clear east.")]
        decisions += [response("wait", seconds=1, current_plan=None)] * (turns - 1)
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=turns, delay=lambda _: None,
                  features=LOG_ON, input_list=True)
        return events

    def test_a_list_is_carried_out_in_order_under_one_turn(self):
        # One model call, four inputs. Each input is its own dispatch and observed event
        # so the readers of a trace still see single inputs. The notebook edit belongs to
        # the reply, so only the first input carries it.
        game = FarmGame()
        inputs = [{"action": "move", "dx": 1, "dy": 0}, {"action": "choose_item", "slot_index": 1},
                  {"action": "use", "direction": "right"}, {"action": "use", "direction": "right"}]
        events = self.run_list(game, inputs)
        self.assertEqual(game.actions, [("move", 1, 0), ("choose_item", 1), ("use", 1), ("use", 1)])
        first_turn = [e for e in events if e.get("turn") == 1]
        self.assertEqual([e["event"] for e in first_turn if e["event"] in ("request", "dispatch", "observed")],
                         ["request"] + ["dispatch", "observed"] * 4)
        sent = [e for e in first_turn if e["event"] == "dispatch"]
        self.assertEqual([(e["action"], e["input"], e["inputs"]) for e in sent],
                         [("move", 1, 4), ("choose_item", 2, 4), ("use", 3, 4), ("use", 4, 4)])
        self.assertEqual(["notebook" in e for e in sent], [True, False, False, False])
        self.assertEqual([e["input"] for e in first_turn if e["event"] == "observed"], [1, 2, 3, 4])
        # The second swing at the post was allowed: its tile holds something.
        self.assertFalse([e for e in events if e["event"] == "list_stopped"])
        second = next(e for e in events if e["event"] == "request" and e["turn"] == 2)["input"]
        self.assertEqual((second["world"]["position"], second["world"]["selected_slot"], second["world"]["energy"]),
                         ([6, 5], 1, 266))
        self.assertEqual([(line["turn"], line["action"]) for line in second["notebook"]["step_log"]],
                         [(1, "move"), (1, "choose_item"), (1, "use"), (1, "use")])
        # The two readers that once assumed one action for each turn. The metrics key an
        # action by turn and input, so the move and both swings are each counted once.
        measured = measure(events)
        self.assertEqual((measured["request_attempts"], measured["moves_dispatched"], measured["moves_resolved"],
                          measured["no_displacement"]), (2, 1, 1, 0))
        self.assertEqual((measured["mechanics"]["use"]["dispatched"], measured["mechanics"]["use"]["resolved"]), (2, 2))
        # The replay follows several outcomes in one turn and shows each as its own frame.
        frames = [frame for frame in replay(events)["frames"] if frame.get("action")]
        self.assertEqual([frame["action"]["name"] for frame in frames][:4], ["move", "choose_item", "use", "use"])
        # The end-of-episode summary reads the same events. On December 12 it raised a
        # KeyError on a list's later inputs, which carry no notebook, and that error replaced
        # the real reason an episode had stopped. Each input is counted as its own action.
        day = pilot.summarize(events)["days"][1]
        self.assertEqual((day["actions"]["move"], day["actions"]["choose_item"], day["actions"]["use"]), (1, 1, 2))

    def test_a_list_stops_and_tells_the_model_what_was_not_sent(self):
        # Three ways a list ends early. In each the runner sends nothing further, records
        # why, and shows the model the unsent inputs in the words it wrote.
        swing = {"action": "use", "direction": "right"}
        for label, game, inputs, sent, reason in (
                ("a move that went nowhere", FarmGame(blocked=[(6, 5)]),
                 [{"action": "move", "dx": 1, "dy": 0}, swing, swing], 1, "The move did not end on its target."),
                ("a later input the game no longer allows", FarmGame(),
                 [{"action": "move", "dx": 1, "dy": 0}, {"action": "move", "dx": 3, "dy": 0}, swing], 1,
                 "Input 2 was refused. That tile is not in the current observation. A move can only target "
                 "a listed tile, so a far place takes several moves."),
                ("a swing at bare ground", FarmGame(),
                 [{"action": "use", "direction": "down"}, {"action": "use", "direction": "down"}], 1,
                 "The use met a tile with nothing on it and left it unchanged.")):
            with self.subTest(label):
                events = self.run_list(game, inputs)
                self.assertEqual(len(game.actions), sent)
                stopped = [e for e in events if e["event"] == "list_stopped"]
                self.assertEqual(stopped, [{"event": "list_stopped", "turn": 1, "reason": reason, "sent": sent,
                                            "not_sent": inputs[sent:]}])
                log = next(e for e in events if e["event"] == "request" and e["turn"] == 2)["input"]["notebook"]["step_log"]
                self.assertEqual(log[-1], {"turn": 1, "day": 1, "time": 600, "list_stopped": reason,
                                           "not_sent": inputs[sent:]})

    def test_a_list_is_refused_unless_the_episode_offers_it(self):
        # With the setting off the tool is not registered, so a reply that names it is an
        # unknown action and costs one rejected turn, as any other would.
        game, events = FarmGame(), []
        decisions = [response(pilot.LIST_ACTION, inputs=[{"action": "use", "direction": "right"}], current_plan=None)]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=1, delay=lambda _: None, features=LOG_ON)
        self.assertEqual(game.actions, [])
        self.assertEqual([e["rejected"] for e in events if e["event"] == "rejected"], ["Expected one registered action."])

    def test_area_boundary_refuses_only_exits_that_leave_the_allowed_areas(self):
        # The farm stage keeps the farmer on Farm and FarmHouse. The crossing between those two
        # must stay open, and a run with no boundary must accept every exit as before.
        allowed = ("Farm", "FarmHouse")
        for location, target, permitted in (("FarmHouse", "Farm", True), ("Farm", "FarmHouse", True),
                                            ("Farm", "BusStop", False), ("Farm", "FarmCave", False)):
            with self.subTest(location=location, target=target):
                raw = json.loads(Game().observe())
                raw["Player"]["Location"] = location
                raw["Exits"] = [{"target": target, "position": "6, 5"}]
                state = pilot.view(raw)
                move = response("move", dx=1, dy=0, current_plan=None)
                self.assertEqual(pilot.validate(move, state)[0], "move")
                if permitted:
                    self.assertEqual(pilot.validate(move, state, allowed_areas=allowed)[0], "move")
                else:
                    with self.assertRaisesRegex(ValueError, f"exit to {target} is closed"):
                        pilot.validate(move, state, allowed_areas=allowed)

    def test_refused_exit_sends_no_move_and_is_reported_to_the_model(self):
        # A refusal must cost the model a turn and tell it why, without the game ever
        # receiving the move. Otherwise the boundary would be a silent no-op or a real crossing.
        game = Game()
        game.move_offset = Mock()
        base = game.observe
        def observe():
            raw = json.loads(base())
            raw["Exits"] = [{"target": "BusStop", "position": "6, 5"}]
            return json.dumps(raw)
        game.observe = observe
        seen, events = [], []
        def decide(inputs):
            seen.append(inputs["notebook"]["recent_actions"])
            return response("move", dx=1, dy=0, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=2, delay=lambda _: None,
                            allowed_areas=("Farm", "FarmHouse"))
        self.assertEqual(outcome, "budget_exhausted")
        game.move_offset.assert_not_called()
        self.assertEqual(seen[1], [{"turn": 1, "rejected": "The exit to BusStop is closed. "
                                    "This episode is limited to Farm and FarmHouse."}])
        self.assertEqual([e["event"] for e in events].count("rejected"), 2)
        # The trace keeps what was refused. The December 7 series had 12 rejected moves
        # whose offsets could not be read afterwards. The model's notebook edits are left
        # out, and the model's own log line above stays as it was.
        self.assertEqual([e["proposed"] for e in events if e["event"] == "rejected"],
                         [{"action": "move", "args": {"dx": 1, "dy": 0}}] * 2)

    def test_a_rejected_reply_with_no_readable_action_records_none(self):
        # A reply can be refused before any action is decoded. The trace then says so
        # with None, and recording it must never raise in place of the rejection.
        events = []
        shell = {"model": "gpt-6-luna", "status": "completed", "usage": {"output_tokens": 12}}
        replies = iter([{**shell, "output": []},
                        {**shell, "output": [{"type": "function_call", "name": "move", "arguments": "{not json"}]}])
        run_pilot(Game(), lambda inputs: next(replies), events.append, limit=2, delay=lambda _: None)
        self.assertEqual([e["proposed"] for e in events if e["event"] == "rejected"],
                         [None, {"action": "move", "args": None}])

    def test_leaving_the_allowed_areas_stops_the_episode_with_the_evidence_recorded(self):
        # The pre-dispatch refusal reads tile labels. If the farmer leaves anyway (an unlabelled
        # warp, a door, a game event), the runner must stop instead of measuring play elsewhere.
        game, events = Game(), []
        def interact(direction):
            game.location = "BusStop"
        game.interact = interact
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        with self.assertRaisesRegex(TrialError, "outside the allowed areas") as caught:
            run_pilot(game, decide, events.append, limit=5, delay=lambda _: None,
                      allowed_areas=("Farm", "FarmHouse"))
        self.assertEqual(caught.exception.boundary_breach, {"location": "BusStop", "allowed": ["Farm", "FarmHouse"]})
        self.assertEqual(decide.call_count, 1)
        self.assertFalse(game.paused)
        # The observed event precedes the stop, so the trace shows where the farmer ended up.
        self.assertEqual(events[-1]["event"], "observed")
        self.assertEqual(events[-1]["state"]["location"], "BusStop")
        self.assertEqual(pilot.failure_event(caught.exception, 1)["boundary_breach"]["location"], "BusStop")

    def test_no_boundary_by_default(self):
        # Existing callers pass no allowed areas and must be free to change area.
        game = Game()
        def interact(direction):
            game.location = "BusStop"
        game.interact = interact
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        self.assertEqual(run_pilot(game, decide, lambda _: None, limit=2, delay=lambda _: None), "budget_exhausted")

    def test_blocked_move_reports_actual_position_and_no_fallback(self):
        game = Game()
        game.move_offset = Mock(return_value="False")
        before = pilot.observe(game)
        before["tiles"].append({"position": [6, 5]})
        name, args, _, _ = pilot.validate(response("move", dx=1, dy=0, current_plan=None), before)
        after, details = pilot.dispatch(game, name, args, before, lambda _: None)
        self.assertEqual(after["position"], before["position"])
        self.assertEqual(details["path_reply"], "False")
        game.move_offset.assert_called_once_with(1, 0)

    def test_fourth_day_detected_before_dispatch(self):
        # Day rollover between resume and dispatch discards even a valid pending action.
        game = Game()
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        orig_resume = game.resume_game
        def resume():
            orig_resume()
            game.day += 1
        game.resume_game = resume
        events = []
        self.assertEqual(run_pilot(game, decide, events.append, limit=3), "completed")
        self.assertFalse(game.actions)
        self.assertEqual(pilot.summarize(events)["days"][3]["night_ending"], "unknown")

    def test_longer_episode_plays_through_day_six_and_stops_on_the_seventh_morning(self):
        # The farm stage runs six days. Days 4 to 6 must be playable, and their record must
        # reach the summary, or a harvest on Spring 5 would be invisible to the evaluator.
        game, events = Game(), []
        def decide(inputs):
            if game.menu["type"] == "No Menu":
                return response("interact", direction="right", current_plan="Sleep.")
            return response("choose_option", index=1, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=12, delay=lambda _: None, stop_day=7)
        self.assertEqual(outcome, "completed")
        self.assertEqual(game.day, 7)
        self.assertEqual(len(game.actions), 12)
        self.assertFalse(any(d == 7 for _, d in game.actions))
        totals = pilot.summarize(events, stop_day=7)
        self.assertEqual(list(totals["days"]), [1, 2, 3, 4, 5, 6])
        self.assertEqual(totals["days"][6]["night_ending"], "selected_sleep")

    def test_stop_day_defaults_to_the_fourth_morning(self):
        # Existing three-day callers pass no stop day and must keep their exact behavior,
        # including the summary that leaves the arrival morning out of the played days.
        self.assertIs(pilot.calendar({"year": 1, "season": "spring", "day": 4}, 3), True)
        self.assertIs(pilot.calendar({"year": 1, "season": "spring", "day": 4}, 3, stop_day=7), False)
        with self.assertRaisesRegex(TrialError, "calendar"):
            pilot.calendar({"year": 1, "season": "spring", "day": 5}, 4)

    def test_calendar_still_rejects_a_skipped_or_out_of_range_day(self):
        # A longer horizon must not weaken the wrong-save guard: days advance one at a time
        # and never pass the stop day.
        for day, previous in ((6, 4), (8, 7), (2, 3)):
            with self.assertRaisesRegex(TrialError, "calendar"):
                pilot.calendar({"year": 1, "season": "spring", "day": day}, previous, stop_day=7)
        with self.assertRaises(ValueError):
            run_pilot(Game(), Mock(), lambda _: None, stop_day=1)

    def test_six_day_cap_is_accepted_and_one_more_is_refused(self):
        # The farm stage allows 1,200 decisions for each of six days. The runner must take
        # that cap, show it to the model as the true limit, and still refuse a larger one.
        game, requests = Game(), []
        def decide(inputs, **_):
            requests.append(inputs)
            raise TrialError("stop after the first request")
        with self.assertRaisesRegex(TrialError, "first request"):
            run_pilot(game, decide, lambda _: None, limit=7200, delay=lambda _: None)
        self.assertEqual(requests[0]["call_limit"], 7200)
        with self.assertRaisesRegex(ValueError, "7200"):
            run_pilot(game, Mock(), lambda _: None, limit=7201)
        # The command line keeps its own, older default and range.
        self.assertEqual(pilot.CALL_LIMIT, 4500)

    def test_cli_with_fake_provider_writes_parseable_trace_and_daily_summary(self):
        # Exercise the real CLI and file writer while replacing only the game and paid endpoint.
        game = Game()
        with TemporaryDirectory() as temporary:
            project = Path(temporary)
            env = project / ".env"
            env.write_text("OPENAI_API_KEY=dummy-test-secret\n", encoding="utf-8")
            with (patch.object(pilot, "PROJECT", project), patch.object(pilot, "PilotClient", return_value=game),
                  patch.object(pilot.PilotProvider, "request_action", return_value=response("interact", direction="right",
                                current_plan="Explore.")) as api,
                  patch("sys.argv", ["pilot.py", "--env-file", str(env), "--max-calls", "1"]),
                  redirect_stdout(StringIO())):
                self.assertEqual(pilot.main(), 1)
            text = next((project / "runs").glob("*.jsonl")).read_text()
            rows = [json.loads(line) for line in text.splitlines()]
            self.assertNotIn("dummy-test-secret", text)
            self.assertEqual(api.call_args.kwargs["tools"], pilot.TOOLS)
            self.assertEqual(rows[-1]["summary"]["days"]["1"]["actions"], {"interact": 1})
            self.assertEqual(rows[-1]["outcome"], "budget_exhausted")

    def test_read_only_check_uses_neither_key_nor_provider(self):
        # Check-start is usable before setting up any paid connection.
        with (patch.object(pilot, "PilotClient", return_value=Game()), patch.object(pilot, "read_key") as key,
              patch.object(pilot.PilotProvider, "request_action") as api, patch("sys.argv", ["pilot.py", "--check-start"]),
              redirect_stdout(StringIO())):
            self.assertEqual(pilot.main(), 0)
            key.assert_not_called()
            api.assert_not_called()

    def test_visible_menu_options_match_star_dojo_index_conventions(self):
        # StarDojo buys with one-based options, but its chest command directly indexes the stack.
        game = Game()
        game.choose_option, game.take_stack = Mock(), Mock()
        for menu in ({"type": "ShopMenu", "shopMenuData": [{"name": "Seeds", "price": 20}]},
                     {"type": "Chest", "ItemsInChest": [{"Name": "Seeds", "Quantity": 15}]}):
            game.menu = menu
            before = pilot.observe(game)
            with self.assertRaises(ValueError):
                pilot.validate(response("choose_option", index=2, current_plan=None), before)
            pilot.dispatch(game, "choose_option", {"index": 1}, before, lambda _: None)
        game.choose_option.assert_called_once_with(1, 1)
        game.take_stack.assert_called_once_with(0, 15)


if __name__ == "__main__":
    unittest.main()
