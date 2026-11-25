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

    def test_only_the_objective_differs_between_the_two_protocols(self):
        # The farm stage changes one thing in the guidance. The mechanics text and the
        # situational hints must be the same objects of study as before.
        base, farm = StardewGuidance.load(), StardewGuidance.load(end_day="Spring 6", farm_only=True)
        self.assertEqual(farm.common, base.common)
        self.assertEqual(farm.rules, base.rules)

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
