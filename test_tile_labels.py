# =============================================================================
# test_tile_labels.py
# -----------------------------------------------------------------------------
# Responsible for: Checking the mod's tree-stage and large-debris labels against
#                  worked examples, by compiling the real C# source on its own.
# Role in project: Offline evidence for StarDojo/StardojoMod/actions/TileLabels.cs,
#                  which names what a player can see on a tile (a sapling, a grown
#                  tree, a stump, a boulder) for the observation. Runs with the
#                  rest of the suite and needs no game.
# Assumptions: A .NET SDK reachable as test_viewport_geometry.run_isolated finds
#              it. Without one the test is skipped. The numbers used here are the
#              game's own constants, printed from the installed game on
#              December 7, 2026: Tree stages seed 0, sprout 1, sapling 2, bush 3,
#              tree 5, and ResourceClump indexes stump 600, hollow log 602,
#              meteorite 622, boulder 672.
# =============================================================================

import unittest

from test_viewport_geometry import run_isolated

HARNESS = r"""
using System;
using ActionSpace.actions;

class CheckTileLabels
{
    static int checks;

    static void Equal(string actual, string expected, string scenario)
    {
        checks++;
        if (actual != expected)
            throw new Exception(scenario + ": got '" + actual + "', expected '" + expected + "'");
    }

    static void Main()
    {
        // Each growth stage the game defines, with no stump.
        Equal(TileLabels.TreeStage(0, false), "seed", "stage 0");
        Equal(TileLabels.TreeStage(1, false), "sprout", "stage 1");
        Equal(TileLabels.TreeStage(2, false), "sapling", "stage 2");
        Equal(TileLabels.TreeStage(3, false), "bush", "stage 3");
        // The game has no constant for 4. It draws the bush until the tree stage,
        // so 4 must not be reported as a grown tree.
        Equal(TileLabels.TreeStage(4, false), "bush", "stage 4 is still a bush");
        Equal(TileLabels.TreeStage(5, false), "grown", "stage 5");
        Equal(TileLabels.TreeStage(6, false), "grown", "a stage past 5 stays grown");
        // A felled tree keeps its growth stage. The stump is what the player sees.
        Equal(TileLabels.TreeStage(5, true), "stump", "stump outranks the stage");
        // A negative stage is not a state the game produces. It must not read as a seed.
        Equal(TileLabels.TreeStage(-1, false), "unknown", "negative stage");

        Equal(TileLabels.ClumpName(600), "Large Stump", "stump index");
        Equal(TileLabels.ClumpName(602), "Large Log", "hollow log index");
        Equal(TileLabels.ClumpName(622), "Meteorite", "meteorite index");
        Equal(TileLabels.ClumpName(672), "Boulder", "boulder index");
        // Kinds not on the farm (mine boulders, giant crops) keep their number
        // so that an unnamed kind is visible as such and not mistaken for another.
        Equal(TileLabels.ClumpName(752), "Clump 752", "unnamed index");
        // Why a tile is blocked when nothing else on it says so. A bush comes first
        // because bushes stand on ground that would otherwise be open.
        Equal(TileLabels.BlockedBy(true, false, false, false), "bush", "large bush");
        Equal(TileLabels.BlockedBy(true, true, false, false), "bush", "bush in front of a cliff");
        Equal(TileLabels.BlockedBy(false, true, false, false), "map", "cliff or wall tile");
        Equal(TileLabels.BlockedBy(false, false, true, false), "map", "no ground tile");
        Equal(TileLabels.BlockedBy(false, false, false, true), "map", "ground marked impassable");
        // No known cause must stay visible as such, so a new kind of obstacle is
        // found in a run and not hidden under the map label.
        Equal(TileLabels.BlockedBy(false, false, false, false), "unknown", "no known cause");
        Console.WriteLine($"{checks} tile label checks passed");
    }
}
"""


class TileLabelTests(unittest.TestCase):
    def test_compiled_tile_labels_against_worked_examples(self):
        # Scenario: the mod's own source, compiled alone, names every tree stage
        # every large-debris kind found on the farm and each cause of a blocked
        # tile. It matters because the model reads these names to choose between
        # one swing and fifteen, between a tool that works and one that needs an
        # upgrade, and between ground it can clear and ground it cannot.
        output = run_isolated(self, "TileLabels.cs", HARNESS)
        self.assertEqual(output, "20 tile label checks passed")


if __name__ == "__main__":
    unittest.main()
