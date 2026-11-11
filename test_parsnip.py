"""Offline checks against the raw observation shape exported by StarDojo."""

import json
import unittest

from parsnip import TrialError, run_trial, target_state


class Farm:
    """Model one diggable tile and a watered neighbor at the game API boundary."""

    def __init__(self):
        self.tile = {
            "position": [11, 8], "tile_properties": "Diggable: True; ",
            "terrain_at_tile": "", "object_at_tile": "", "building_info": "",
            "furniture_at_tile": "", "debris_at_tile": "", "npc_info": "",
            "exit_info": "", "crop_at_tile": None,
        }
        self.inventory = ["Watering Can", None, "Parsnip Seeds", "Hoe"]
        self.selected = 0
        self.crops = [{"position": {"X": 12, "Y": 8}, "id": "472", "isWatered": True}]
        self.actions = []

    def observe(self):
        return json.dumps({
            "Player": {"Location": "Farm", "Position": {"X": 10, "Y": 8},
                       "Inventory": [{"Name": name} for name in self.inventory],
                       "CurrentInventory": {"Index": self.selected,
                                            "CurrentItem": self.inventory[self.selected]}},
            "GameState": {"Season": "spring", "Weather": "Sunny"},
            "CurrentMenuData": {"type": "No Menu"},
            "SurroundingsData": [self.tile], "Crops": self.crops,
        })

    def choose_item(self, slot):
        self.selected = slot

    def use(self, direction):
        assert direction == 1
        item = self.inventory[self.selected]
        self.actions.append(item)
        if item == "Hoe":
            self.tile["terrain_at_tile"] = "StardewValley.TerrainFeatures.HoeDirt"
        elif item == "Watering Can" and self.tile["crop_at_tile"]:
            self.crops[-1]["isWatered"] = True

    def interact(self, direction):
        assert direction == 1
        item = self.inventory[self.selected]
        self.actions.append(item)
        if item == "Parsnip Seeds" and self.tile["terrain_at_tile"]:
            self.tile["crop_at_tile"] = {"seed_id": "472"}
            self.crops.append({"position": {"X": 11, "Y": 8}, "id": "472", "isWatered": False})


class ParsnipTests(unittest.TestCase):
    def test_live_mod_reports_crop_position_as_text(self):
        # Taken from the first live planting. Player and crop positions use different encodings.
        state = {"Player": {"Position": {"X": 63, "Y": 18}},
                 "SurroundingsData": [{"position": [64, 18], "crop_at_tile": {"seed_id": "472"}}],
                 "Crops": [{"id": "472", "position": "64, 18", "isWatered": False}]}
        _, crop = target_state(state, (64, 18))
        self.assertEqual(crop, "dry parsnip")

    def test_planted_but_dry_is_incomplete_even_with_watered_neighbor(self):
        # The existing watered crop must never earn credit for the target tile.
        farm = Farm()
        self.assertFalse(run_trial(farm, stop_after_planting=True))
        self.assertEqual(farm.actions, ["Hoe", "Parsnip Seeds"])

    def test_waters_new_parsnip_using_actual_inventory_slots(self):
        # The slots are deliberately different from the initial toolbar order.
        farm = Farm()
        self.assertTrue(run_trial(farm))
        self.assertEqual(farm.actions, ["Hoe", "Parsnip Seeds", "Watering Can"])

    def test_occupied_target_stops_before_any_tool_use(self):
        # A previously watered target must not let a second run pass immediately.
        farm = Farm()
        farm.crops[0]["position"]["X"] = 11
        with self.assertRaisesRegex(TrialError, "occupied"):
            run_trial(farm)
        self.assertEqual(farm.actions, [])

    def test_missing_seeds_stop_before_tilling(self):
        # A bad starting inventory should leave the experiment ready for another try.
        farm = Farm()
        farm.inventory[2] = None
        with self.assertRaisesRegex(TrialError, "Missing Parsnip Seeds"):
            run_trial(farm)
        self.assertEqual(farm.actions, [])

    def test_empty_can_cannot_earn_credit_from_watered_neighbor(self):
        # The game accepts a tool command even if it has no effect on the crop.
        farm = Farm()
        original_use = farm.use

        def use_with_empty_can(direction):
            if farm.inventory[farm.selected] != "Watering Can":
                original_use(direction)

        farm.use = use_with_empty_can
        with self.assertRaisesRegex(TrialError, "saw dry parsnip"):
            run_trial(farm, wait_seconds=0)

    def test_lost_observation_after_planting_does_not_score_or_replant(self):
        # The seed may already be spent if the connection drops mid-trial.
        farm = Farm()
        original_observe = farm.observe

        def disconnect_after_seed():
            if "Parsnip Seeds" in farm.actions:
                raise ConnectionError("lost observation")
            return original_observe()

        farm.observe = disconnect_after_seed
        with self.assertRaises(ConnectionError):
            run_trial(farm)
        self.assertEqual(farm.actions, ["Hoe", "Parsnip Seeds"])
