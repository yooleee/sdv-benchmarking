"""Offline checks for the decision logic in mechanics_check.py. No game or model is used."""

import unittest

from mechanics_check import bin_standing_tile, counter_listed, purchase_effect, stack, water_positions
from parsnip import TrialError


def world(tiles=(), inventory=(), money=500):
    """Build the smallest projected observation the helpers read."""
    return {"tiles": list(tiles), "inventory": list(inventory), "money": money}


class HelperTests(unittest.TestCase):
    def test_counter_is_reported_only_when_its_label_is_listed(self):
        # The Nov 17 question: was the counter in the observation at all?
        self.assertEqual(counter_listed(world([{"position": [9, 23], "static_passable": True}])), [])
        self.assertEqual(counter_listed(world([{"position": [4, 18], "furniture": "SeedShop Counter"}])), [[4, 18]])

    def test_only_true_water_flags_count(self):
        tiles = [{"position": [70, 28], "water": True}, {"position": [71, 27], "diggable": True}]
        self.assertEqual(water_positions(world(tiles)), [[70, 28]])

    def test_stands_below_the_leftmost_bin_tile_only_if_open(self):
        # The mod measures shipping distance from the bin's leftmost (starter) tile.
        tiles = [{"position": [72, 14], "building": "Shipping Bin"}, {"position": [71, 14], "building": "Shipping Bin"},
                 {"position": [71, 15], "static_passable": True}]
        self.assertEqual(bin_standing_tile(world(tiles)), (71, 15))
        tiles[2]["static_passable"] = False
        with self.assertRaises(TrialError):
            bin_standing_tile(world(tiles))
        with self.assertRaises(TrialError):
            bin_standing_tile(world())

    def test_purchase_must_charge_the_listed_price_for_one_item(self):
        # A purchase is credited only when money and inventory both change as listed.
        listing = {"name": "Parsnip Seeds", "price": 20}
        before = world(inventory=[{"slot": 0, "name": "Hoe", "quantity": 1}])
        after = world(inventory=[{"slot": 0, "name": "Hoe", "quantity": 1},
                                 {"slot": 1, "name": "Parsnip Seeds", "quantity": 1}], money=480)
        self.assertTrue(purchase_effect(before, after, listing)["charged_listed_price"])
        cheaper = {**after, "money": 490}
        self.assertEqual(purchase_effect(before, cheaper, listing)["money_spent"], 10)
        self.assertFalse(purchase_effect(before, cheaper, listing)["charged_listed_price"])
        self.assertEqual(stack(before, "Parsnip Seeds"), (None, 0))


if __name__ == "__main__":
    unittest.main()
