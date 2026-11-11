"""Offline transition checks for the live Spring 1 to Spring 2 route."""

import json
import unittest

from overnight import run_overnight
from parsnip import TrialError


class Farm:
    """Simulate only the StarDojo command boundary, including its one-based dialogue options."""

    def __init__(self):
        self.day = 1
        self.location = "FarmHouse"
        self.tile = (9, 9)
        self.menu = {"type": "No Menu"}
        self.visits = [self.location]

    def observe(self):
        x, y = self.tile
        return json.dumps({
            "Player": {"Location": self.location, "Position": {"X": x, "Y": y}},
            "GameState": {"Year": 1, "Season": "spring", "DayOfMonth": self.day, "Time": 600},
            "CurrentMenuData": self.menu,
            "Exits": [{"target": "Farm", "position": "4, 12"}] if self.location == "FarmHouse" else [],
            "Buildings": [{"name": "Farmhouse", "doorPosition": "73, 16"}],
            "Furnitures": [{"name": "Bed", "position": "9, 9"}],
        })

    def move_exact(self, tile):
        if self.location == "FarmHouse" and tile == (4, 12):
            self.location, self.tile = "Farm", (73, 17)
            self.visits.append(self.location)
        elif tile == (9, 9) and self.day == 1:
            self.tile = tile
            self.menu = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"],
                         "responses": [{"responseKey": "No"}, {"responseKey": "Yes"}]}
        else:
            self.tile = tile

    def interact(self, direction):
        if self.location == "Farm" and direction == 0:
            self.location, self.tile = "FarmHouse", (4, 11)
            self.visits.append(self.location)

    def choose_option(self, index):
        if self.menu["type"] == "DialogueBox" and index == 2:
            self.day = 2
            self.menu = {"type": "No Menu"}


class OvernightTests(unittest.TestCase):
    def test_round_trip_and_verified_movement_on_day_two(self):
        # The farmhouse entrance is behind the farmer after exiting. Waking alone is insufficient.
        farm = Farm()
        run_overnight(farm, timeout=0, report=lambda _: None)
        self.assertEqual(farm.visits, ["FarmHouse", "Farm", "FarmHouse"])
        self.assertEqual(farm.day, 2)
        self.assertEqual(abs(farm.tile[0] - 9) + abs(farm.tile[1] - 9), 1)

    def test_wrong_start_never_moves_or_advances_day(self):
        # The same script must not silently run another night on an already advanced save.
        farm = Farm()
        farm.day = 2
        with self.assertRaisesRegex(TrialError, "Start on Spring 1"):
            run_overnight(farm, timeout=0, report=lambda _: None)
        self.assertEqual(farm.visits, ["FarmHouse"])

    def test_unapplied_wake_step_cannot_prove_playable_morning(self):
        # A motion acknowledgement during a transition can arrive without any actual movement.
        class StuckOnWake(Farm):
            def move_exact(self, tile):
                if self.day == 1:
                    super().move_exact(tile)

        with self.assertRaisesRegex(TrialError, "Movement verified"):
            run_overnight(StuckOnWake(), timeout=0, report=lambda _: None)

    def test_unrelated_yes_no_prompt_is_never_answered(self):
        # Yes can also accept a purchase. Only the observed sleep question authorizes a choice.
        class WrongQuestion(Farm):
            def move_exact(self, tile):
                super().move_exact(tile)
                if self.menu["type"] == "DialogueBox":
                    self.menu["dialogues"] = ["Buy an item?"]

        farm = WrongQuestion()
        with self.assertRaisesRegex(TrialError, "sleep dialogue"):
            run_overnight(farm, timeout=0, report=lambda _: None)
        self.assertEqual(farm.day, 1)

    def test_visible_sleep_question_can_require_two_selections(self):
        # StarDojo may use the first input to finish drawing the question.
        class RenderingQuestion(Farm):
            selections = 0

            def choose_option(self, index):
                self.selections += 1
                if self.selections == 2:
                    super().choose_option(index)

        farm = RenderingQuestion()
        run_overnight(farm, timeout=0, report=lambda _: None)
        self.assertEqual(farm.day, 2)
        self.assertEqual(farm.selections, 2)


if __name__ == "__main__":
    unittest.main()
