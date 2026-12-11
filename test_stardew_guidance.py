# =============================================================================
# test_stardew_guidance.py
# -----------------------------------------------------------------------------
# Responsible for: Pinning the exact objective text that StardewGuidance.load
#                  renders for the three-day protocol and for the farm stage.
# Role in project: The objective is the first thing the model reads. These tests
#                  make any change to it deliberate, and keep the three-day
#                  wording identical to what the archived runs were sent.
# Assumptions: Offline. Reads only config/stardew_valley.yaml and temporary files.
# =============================================================================

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from stardew_guidance import CONFIG, StardewGuidance

THREE_DAY = ("You have inherited a farm near a town in Stardew Valley. You may spend your "
             "time as you choose through the end of Spring 3. Choose one game action per "
             "turn. The game clock pauses while you think.")
FARM_STAGE = ("You have inherited a farm near a town in Stardew Valley. You may spend your "
              "time as you choose through the end of Spring 6. Choose one game action per "
              "turn. The game clock pauses while you think. The farm earns money by selling "
              "what it grows. You can move freely between the farm and the farmhouse. The "
              "other exits from the farm are closed.")


class GuidanceObjectiveTests(unittest.TestCase):
    def test_default_objective_is_the_archived_three_day_wording(self):
        # Every run since November 18 was sent this sentence. Loading with no arguments must
        # keep producing it, or older comparisons and previews silently change treatment.
        self.assertEqual(StardewGuidance.load().objective, THREE_DAY)

    def test_farm_stage_objective_names_the_last_day_and_the_area_limit(self):
        # The roadmap requires that the instructions state the area restriction. The model
        # plays Spring 1 to 6, and the runner stops it on the morning of Spring 7.
        # Since November 25 the objective also says what the farm is for. The baseline
        # showed the model fixing its goal from the objective on Spring 1, and an objective
        # that named no purpose produced a watering loop that never sold anything.
        guidance = StardewGuidance.load(end_day="Spring 6", farm_only=True)
        self.assertEqual(guidance.objective, FARM_STAGE)

    def test_each_farm_aim_changes_that_sentence_of_the_objective_alone(self):
        # The episodes of December 9 onward compare objectives. The comparison is clean
        # only if a named aim swaps the one sentence about what the farm is for and
        # leaves the opening, the area sentences, the mechanics and the hints untouched.
        recorded = StardewGuidance.load(end_day="Spring 6", farm_only=True)
        money = "The farm earns money by selling what it grows."
        order = ("You have two aims for the farm. One is to earn money by selling what it grows. "
                 "The other is to make the farm neat and organized, by clearing the overgrown "
                 "ground and gathering the materials that clearing leaves.")
        for aim, sentence in (("recorded", money + " "), ("money_and_order", order + " "), ("none", "")):
            with self.subTest(aim=aim):
                guidance = StardewGuidance.load(end_day="Spring 6", farm_only=True, farm_aim=aim)
                self.assertEqual(guidance.objective, FARM_STAGE.replace(money + " ", sentence))
                self.assertEqual(guidance.common, recorded.common)
                self.assertEqual(guidance.rules, recorded.rules)
        # "none" must leave single spaces, since a doubled space would be a second difference.
        self.assertNotIn("  ", StardewGuidance.load(end_day="Spring 6", farm_only=True, farm_aim="none").objective)

    def test_a_farm_aim_that_cannot_be_honoured_is_refused(self):
        # A run records the aim it asked for. Each of these cases would otherwise send
        # a different objective from the one the protocol names.
        with self.assertRaisesRegex(ValueError, "Unknown farm aim"):
            StardewGuidance.load(end_day="Spring 6", farm_only=True, farm_aim="money_and_ordr")
        with self.assertRaisesRegex(ValueError, "only with farm_only"):
            StardewGuidance.load(farm_aim="money_and_order")
        # A frozen copy from before December 9 holds the money sentence inside farm_only
        # and has no farm_aims. It must still render the recorded objective, and must
        # refuse any other aim, because it has no sentence to swap.
        data = yaml.safe_load(CONFIG.read_bytes())
        data["farm_only"] = data["farm_aims"]["recorded"] + " " + data["farm_only"]
        del data["farm_aims"]
        with TemporaryDirectory() as temporary:
            old = Path(temporary) / "stardew_valley.yaml"
            old.write_text(yaml.safe_dump(data), encoding="utf-8")
            self.assertEqual(StardewGuidance.load(old, end_day="Spring 6", farm_only=True).objective, FARM_STAGE)
            with self.assertRaisesRegex(ValueError, "no farm_aims"):
                StardewGuidance.load(old, end_day="Spring 6", farm_only=True, farm_aim="none")

    def test_only_the_objective_differs_between_the_two_protocols(self):
        # The farm stage changes one thing in the guidance. The mechanics text and the
        # situational hints must be the same objects of study as before.
        base, farm = StardewGuidance.load(), StardewGuidance.load(end_day="Spring 6", farm_only=True)
        self.assertEqual(farm.common, base.common)
        self.assertEqual(farm.rules, base.rules)

    def test_the_navigation_text_states_the_move_reach_it_is_given(self):
        # The first long-move episode (December 7) was told "any listed tile" by the
        # instructions and "at most 3 tiles away" by this text, and never moved further
        # than three. The reach is therefore supplied by the runner. The default must
        # reproduce the sentence every recorded episode was sent.
        recorded = "to a different listed tile at most 3 tiles away in each direction. Walking onto a tile"
        self.assertIn(recorded, StardewGuidance.load().common)
        self.assertNotIn("{", StardewGuidance.load().common)
        lifted = StardewGuidance.load(move_reach="at any distance")
        self.assertIn("to a different listed tile at any distance. Walking onto a tile", lifted.common)
        self.assertNotIn("3 tiles", lifted.common)
        self.assertEqual(lifted.common.replace("at any distance", "at most 3 tiles away in each direction"),
                         StardewGuidance.load().common)
        self.assertEqual(lifted.rules, StardewGuidance.load().rules)

    def test_the_clearing_text_states_what_was_measured_and_hedges_what_is_random(self):
        # Scenario: the clearing guidance of December 7. It matters because each figure
        # is from a scripted session or the owner (ten swings to fell, five for the
        # stump, a free scythe), and weed spread is random, so the text must not
        # promise it. It also must inform without telling the model what to do.
        common = StardewGuidance.load().common
        for fact in ("A scythe cuts weeds and grass in one swing and costs no energy",
                     "An axe or a pickaxe also clears a weed, at that cost",
                     "An axe cannot break a stone and a pickaxe cannot cut a twig, and such a swing still costs energy",
                     "about ten swings to fell", "about five more",
                     "Weeds can spread overnight", "more often when it rains",
                     "These materials can be sold through the shipping bin"):
            self.assertIn(fact, common)
        self.assertNotIn("Weeds spread overnight", common)
        # An axe did clear a weed in the scripted session, so the text must not say
        # that the wrong tool always clears nothing.
        self.assertNotIn("clears nothing", common)
        clearing = yaml.safe_load(CONFIG.read_text())["common"]["clearing_and_materials"]
        for word in ("should", "must be cleared", "need to", "remember"):
            self.assertNotIn(word, clearing)

    def test_the_guidance_states_what_the_first_two_aim_episode_had_to_guess(self):
        # The episode of December 9 and 10 lost about 275 turns to a full inventory it was
        # never told about, and made 104 scythe swings on grass expecting hay. The owner
        # added that grass leaves nothing and that trees give Wood and open ground. Each
        # sentence states a fact a player learns from the screen, and none tells the
        # model what to do.
        common = StardewGuidance.load().common
        for sentence in ("The inventory has the slots the observation lists, 12 at the start.",
                         "When every slot is filled, a new kind of item cannot be harvested or picked up "
                         "until a slot is emptied.",
                         "Cut grass leaves nothing, so grass is worth cutting only where the ground is wanted clear.",
                         "Trees give most of the Wood on the farm, and felling them opens more ground."):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, common)
        # Removed on December 10, 2026. With one Parsnip held and no slot free, 19 harvests
        # did nothing, because a crop of another quality keeps a stack of its own. The
        # model had reasoned from this sentence that the harvest should work.
        self.assertNotIn("still joins its stack", common)

    def test_another_move_reach_cannot_be_requested_from_a_config_that_fixes_it(self):
        # A frozen YAML copy beside an older run states three tiles in its own words.
        # It still loads as recorded. Asking it for another reach must fail loudly,
        # because its text would contradict what the runner then allows.
        text = CONFIG.read_text(encoding="utf-8")
        # The field appears once in the participant text (a comment in the file names it too).
        self.assertEqual(sum(value.count("{move_reach}") for value in yaml.safe_load(text)["common"].values()), 1)
        with TemporaryDirectory() as temporary:
            old = Path(temporary) / "stardew_valley.yaml"
            old.write_text(text.replace("{move_reach}", "at most 3 tiles away in each direction"), encoding="utf-8")
            self.assertEqual(StardewGuidance.load(old).common, StardewGuidance.load().common)
            with self.assertRaisesRegex(ValueError, "move_reach"):
                StardewGuidance.load(old, move_reach="at any distance")

    def test_area_limit_cannot_be_requested_from_a_config_that_lacks_the_sentence(self):
        # Frozen YAML copies kept beside older runs have no farm_only text. Asking for the
        # limit from one must fail loudly instead of running a restricted episode whose
        # instructions never mention the restriction.
        data = yaml.safe_load(CONFIG.read_bytes())
        del data["farm_only"]
        with TemporaryDirectory() as temporary:
            old = Path(temporary) / "stardew_valley.yaml"
            old.write_text(yaml.safe_dump(data), encoding="utf-8")
            self.assertEqual(StardewGuidance.load(old).objective, THREE_DAY)
            with self.assertRaisesRegex(ValueError, "farm_only"):
                StardewGuidance.load(old, farm_only=True)



class ReadyCropHintTests(unittest.TestCase):
    def world(self, tile):
        """
        Build the smallest projected world the matcher accepts.

        Args:
            tile: dict of one projected ground tile.

        Returns:
            A dict with that tile and no open menu.

        Why:
            The matcher reads only the tiles and the menu, so the test states only those.
        """
        return {"menu": {"type": "No Menu"}, "tiles": [tile]}

    def test_ready_crop_hint_fires_only_on_a_tile_marked_ready(self):
        # The reminder tells the model a harvest is available now. Shown beside an unready
        # crop it would teach the model to interact with seedlings for nothing.
        guidance = StardewGuidance.load(end_day="Spring 6", farm_only=True)
        crop = {"position": [5, 5], "crop": {"seed_id": "472"}, "watered": False}
        self.assertNotIn("ready_crop", guidance.match(self.world(crop)))
        self.assertIn("ready_crop", guidance.match(self.world({**crop, "ready_to_harvest": True})))

    def test_ready_crop_hint_is_silent_while_a_menu_is_open(self):
        # No ground tile is current while a menu is open, so a tile reminder must not show.
        guidance = StardewGuidance.load(end_day="Spring 6", farm_only=True)
        world = self.world({"position": [5, 5], "crop": {"seed_id": "472"}, "ready_to_harvest": True})
        world["menu"] = {"type": "DialogueBox", "responses": []}
        self.assertNotIn("ready_crop", guidance.match(world))


if __name__ == "__main__":
    unittest.main()
