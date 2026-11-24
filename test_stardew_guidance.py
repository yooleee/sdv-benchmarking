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
              "turn. The game clock pauses while you think. You can move freely between the "
              "farm and the farmhouse. The other exits from the farm are closed.")


class GuidanceObjectiveTests(unittest.TestCase):
    def test_default_objective_is_the_archived_three_day_wording(self):
        # Every run since November 18 was sent this sentence. Loading with no arguments must
        # keep producing it, or older comparisons and previews silently change treatment.
        self.assertEqual(StardewGuidance.load().objective, THREE_DAY)

    def test_farm_stage_objective_names_the_last_day_and_the_area_limit(self):
        # The roadmap requires that the instructions state the area restriction. The model
        # plays Spring 1 to 6, and the runner stops it on the morning of Spring 7.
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


if __name__ == "__main__":
    unittest.main()
