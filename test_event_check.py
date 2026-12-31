"""Offline checks for the decision logic in event_check.py. No game or model is used."""

import unittest

from common import TrialError
from event_check import STUCK_PRESSES, bed_offset, envelope, exit_offset, play_scene, press_for, watch


def raw(status, reason=None, menu=None, **menu_data):
    """Build the smallest raw observation the helpers read."""
    reply = {"Observation": {"status": status, "reason": reason, "menu": menu, "location": "Farm"}}
    if status in ("ready", "menu"):
        reply["CurrentMenuData"] = {"type": menu or "No Menu", **menu_data}
    return reply


class EnvelopeTests(unittest.TestCase):
    def test_an_unavailable_reply_keeps_only_its_status_reason_and_menu_name(self):
        # While a scene plays with nothing to press, the mod sends no world. The reason
        # is what tells a scene apart from an ordinary door fade.
        self.assertEqual(envelope(raw("transition", "event_in_progress")),
                         {"status": "transition", "reason": "event_in_progress"})
        self.assertEqual(envelope(raw("unsupported", "festival", "DialogueBox")),
                         {"status": "unsupported", "reason": "festival", "menu": "DialogueBox"})

    def test_a_menu_reply_keeps_the_text_and_the_choices(self):
        # The open question of the check: does a scene's dialogue reach the model? The
        # recorded state must therefore hold the words and the responses, not just a type.
        responses = [{"responseKey": "Yes", "responseText": "Yes"}, {"responseKey": "No", "responseText": "No"}]
        found = envelope(raw("menu", None, "DialogueBox", dialogues=["Adopt it?"], responses=responses))
        self.assertEqual(found, {"status": "menu", "menu": "DialogueBox", "dialogues": ["Adopt it?"],
                                 "responses": responses, "location": "Farm"})
        self.assertEqual(envelope(raw("ready")), {"status": "ready", "menu": "No Menu", "location": "Farm"})

    def test_a_character_speaking_keeps_the_spoken_words(self):
        # On December 13 the scene's first line arrived under chats, which the record
        # dropped. Without the words, two different lines looked like one stuck screen.
        first = envelope(raw("menu", None, "DialogueBox", chats=["You see this cat here?"]))
        second = envelope(raw("menu", None, "DialogueBox", chats=["It needs a home."]))
        self.assertEqual(first["chats"], ["You see this cat here?"])
        self.assertNotEqual(first, second)


class WatchTests(unittest.TestCase):
    def poll(self, replies, done, seconds=10):
        """Run watch over scripted replies with a clock that advances one second per poll."""
        feed, ticks, seen = iter(replies), iter(range(1000)), []
        result = watch(lambda: next(feed), seen.append, done, seconds=seconds,
                       clock=lambda: next(ticks), delay=lambda _: None)
        return result, seen

    def test_each_change_is_recorded_once_and_the_wanted_state_ends_the_wait(self):
        # A scene repeats the same state across many polls. The record must show the
        # sequence of states, and the wait must return the reply that ended it.
        waiting = raw("transition", "event_in_progress")
        talking = raw("menu", None, "DialogueBox", dialogues=["Hello."])
        (found, reply), seen = self.poll([waiting, waiting, waiting, talking], lambda s: s["status"] == "menu")
        self.assertEqual([s["status"] for s in seen], ["transition", "menu"])
        self.assertEqual((found["dialogues"], reply), (["Hello."], talking))

    def test_the_wait_gives_up_at_its_deadline(self):
        # If the scene never starts, the check must stop and say so instead of hanging.
        (found, reply), seen = self.poll([raw("ready")] * 20, lambda s: s["status"] == "menu", seconds=5)
        self.assertEqual((found, reply, len(seen)), (None, None, 1))


class PressTests(unittest.TestCase):
    def test_a_question_is_answered_by_its_key_and_a_dialogue_is_dismissed(self):
        # Only actions the model has are used: choose_option for a question, close_menu
        # for a dialogue with nothing to choose.
        responses = [{"responseKey": "No"}, {"responseKey": "Yes"}]
        question = {"status": "menu", "menu": "DialogueBox", "responses": responses}
        self.assertEqual(press_for(question, "adopt"), ("choose_option", {"index": 2}, None))
        self.assertEqual(press_for(question, "decline"), ("choose_option", {"index": 1}, None))
        self.assertEqual(press_for({"status": "menu", "menu": "DialogueBox", "dialogues": ["Hi."]}, "adopt"),
                         ("close_menu", {}, None))

    def test_a_question_without_yes_or_no_keys_is_answered_by_position_and_says_so(self):
        # The scene's response keys are not known before the first live run. A guess
        # must be marked as one in the evidence.
        question = {"status": "menu", "menu": "DialogueBox", "responses": [{"responseKey": "a"}, {"responseKey": "b"}]}
        name, args, note = press_for(question, "decline")
        self.assertEqual((name, args), ("choose_option", {"index": 2}))
        self.assertIn("position", note)

    def test_an_unknown_screen_gets_close_menu_so_its_reply_is_on_record(self):
        # A build before the naming build reports the naming screen by type alone.
        self.assertEqual(press_for({"status": "menu", "menu": "NamingMenu"}, "adopt"), ("close_menu", {}, None))

    def test_a_naming_screen_that_offers_its_choice_is_confirmed(self):
        # The naming build reports one choice, to keep the suggested name. Pressing
        # close_menu there returned to the adoption question on December 13, so the
        # check must take the choice or adoption can never complete.
        naming = {"status": "menu", "menu": "NamingMenu", "message": "Name your pet",
                  "responses": [{"responseKey": "OK", "responseText": "Keep the name Tabby"}]}
        self.assertEqual(press_for(naming, "adopt"), ("choose_option", {"index": 1}, None))


class FakeScene:
    """A scripted scene behind the four functions play_scene uses.

    screens is a list of raw observations. A screen that is not a menu passes by itself
    after `waits` reads. A menu passes after `presses_needed` presses, two by default:
    the first press on a line of dialogue only completes its text, as in the game.
    """

    def __init__(self, screens, *, presses_needed=2, waits=2):
        self.screens, self.at, self.reads, self.pressed = list(screens), 0, 0, 0
        self.presses_needed, self.waits = presses_needed, waits
        self.order, self.seen = [], []

    def read(self):
        screen = self.screens[self.at]
        if screen["Observation"]["status"] == "transition":
            self.reads += 1
            if self.reads >= self.waits:
                self.at, self.reads = self.at + 1, 0
        return screen

    def hold(self, found):
        self.order.append("hold")
        return {"unchanged": True}

    def press(self, name, args, reply):
        self.order.append(name)
        self.pressed += 1
        menu = self.screens[self.at]["CurrentMenuData"]
        # A question and an unknown screen take one press. A spoken line takes two.
        needed = 1 if menu.get("responses") or menu["type"] != "DialogueBox" else self.presses_needed
        if self.pressed >= needed and self.at < len(self.screens) - 1:
            self.at, self.pressed = self.at + 1, 0
        return {"effects": {}}

    def play(self, answer="adopt", seconds=30):
        ticks = iter(range(100000))
        return play_scene(self.read, self.hold, self.press, self.seen.append, answer, seconds=seconds,
                          clock=lambda: next(ticks), delay=lambda _: None)


class SceneTests(unittest.TestCase):
    QUESTION = [{"responseKey": "Yes"}, {"responseKey": "No"}]

    def test_a_whole_scene_is_pressed_through_in_order_until_play_returns(self):
        # The scene as it is expected to run: a wait, a spoken line that needs two
        # presses, another wait, the question, the naming screen, then ordinary play.
        # Every press must follow a paused hold, as a model's action follows its decision.
        waiting = raw("transition", "event_in_progress")
        scene = FakeScene([waiting, raw("menu", None, "DialogueBox", chats=["You see this cat here?"]), waiting,
                           raw("menu", None, "DialogueBox", dialogues=["Adopt it?"], responses=self.QUESTION),
                           raw("menu", None, "NamingMenu"), raw("ready")])
        presses = scene.play("decline")
        self.assertEqual([(p["menu"], p["action"], p["args"]) for p in presses],
                         [("DialogueBox", "close_menu", {}), ("DialogueBox", "close_menu", {}),
                          ("DialogueBox", "choose_option", {"index": 2}), ("NamingMenu", "close_menu", {})])
        self.assertEqual(presses[0]["text"], {"chats": ["You see this cat here?"]})
        self.assertEqual(scene.order, ["hold", "close_menu", "hold", "close_menu", "hold", "choose_option",
                                       "hold", "close_menu"])
        # Each distinct screen is on record once, ending with ordinary play.
        self.assertEqual([s["status"] for s in scene.seen],
                         ["transition", "menu", "transition", "menu", "menu", "ready"])

    def test_no_scene_within_the_wait_stops_the_check_and_presses_nothing(self):
        # If the scene's conditions are wrong, the farmer simply stands on the farm.
        scene = FakeScene([raw("ready")])
        with self.assertRaisesRegex(TrialError, "No scene began"):
            scene.play(seconds=5)
        self.assertEqual(scene.order, [])

    def test_a_screen_that_no_press_moves_is_reported_as_stuck_after_the_allowed_presses(self):
        # A screen the model's actions cannot pass must end the check with that screen
        # named. The count allows for the presses a real dialogue swallows.
        waiting = raw("transition", "event_in_progress")
        scene = FakeScene([waiting, raw("menu", None, "NamingMenu")])
        with self.assertRaisesRegex(TrialError, "NamingMenu"):
            scene.play()
        self.assertEqual(scene.order.count("close_menu"), STUCK_PRESSES)

    def test_two_screens_that_alternate_are_reported_as_a_loop(self):
        # December 13: Yes opened the naming screen, close_menu returned to the question,
        # and so on. Neither screen ever repeated in a row. The check must stop on the
        # first screen that has had its allowed presses, and name it.
        question = raw("menu", None, "DialogueBox", dialogues=["Adopt it?"], responses=self.QUESTION)
        screens, presses = [question, raw("menu", None, "NamingMenu")], []
        ticks = iter(range(100000))

        def press(name, args, reply):
            presses.append(name)
            return {}

        with self.assertRaisesRegex(TrialError, "came back.*Adopt it"):
            play_scene(lambda: screens[len(presses) % 2], lambda found: {"unchanged": True}, press,
                       lambda found: None, "adopt", seconds=30, clock=lambda: next(ticks), delay=lambda _: None)
        self.assertEqual((presses.count("choose_option"), presses.count("close_menu")),
                         (STUCK_PRESSES, STUCK_PRESSES))

    def test_a_scene_that_goes_quiet_for_too_long_is_reported(self):
        # After a press the scene may play on with nothing to press. A wait past the
        # limit must stop the check instead of hanging.
        waiting = raw("transition", "event_in_progress")
        scene = FakeScene([waiting, raw("menu", None, "DialogueBox", chats=["Hi."]), waiting], waits=10**9)
        scene.screens[0] = raw("menu", None, "DialogueBox", chats=["Start."])
        with self.assertRaisesRegex(TrialError, "nothing to press"):
            scene.play(seconds=5)


class OffsetTests(unittest.TestCase):
    def test_offsets_point_from_the_farmer_to_the_bed_and_to_the_door(self):
        # Positions recorded in the farmhouse on December 12: the farmer wakes at
        # (9, 9), the bed is at (10, 9) and the door at (3, 12).
        # The bed covers six tiles and the farmer wakes on one of them. Only the tile
        # labelled furniture_target asks about sleep, so the others must be passed over.
        world = {"position": [9, 9], "tiles": [{"position": [9, 8], "furniture": "Bed"},
                                                {"position": [10, 9], "furniture": "Bed", "furniture_target": "Bed"},
                                                {"position": [3, 12], "exit": "Farm"},
                                                {"position": [4, 4], "furniture": "Oak Chair"}]}
        self.assertEqual(bed_offset(world), {"dx": 1, "dy": 0})
        self.assertEqual(exit_offset(world), (-6, 3))


if __name__ == "__main__":
    unittest.main()
