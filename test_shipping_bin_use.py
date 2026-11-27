# =============================================================================
# test_shipping_bin_use.py
# -----------------------------------------------------------------------------
# Responsible for: Checking the mod's decision about shipping the held stack
#                  against every combination of its four inputs.
# Role in project: Offline guard for StarDojo/StardojoMod/actions/
#                  ShippingBinUse.cs, which Actions.interact consults before it
#                  plants or clicks.
# Assumptions: A .NET SDK is named by SDV_DOTNET, on PATH or in ~/.dotnet-sdv. The test is skipped
#              otherwise. The game is neither loaded nor contacted.
# =============================================================================

import unittest

from test_viewport_geometry import run_isolated


HARNESS = r"""
using System;
using ActionSpace.actions;

class CheckShipping
{
    static int checks;

    static void Expect(bool facingBin, bool mayShip, bool holding, bool shippable, ShipStep expected, string scenario)
    {
        checks++;
        var actual = ShippingBinUse.Decide(facingBin, mayShip, holding, shippable);
        if (actual != expected)
            throw new Exception(scenario + ": got " + actual + ", expected " + expected);
    }

    static void Main()
    {
        // Interacting toward the bin with a shippable stack is the one case that ships.
        Expect(true, true, true, true, ShipStep.Ship, "interact, facing bin, produce");
        // An empty hand toward the bin is named, because nothing visible changes.
        Expect(true, true, false, false, ShipStep.NothingSelected, "interact, facing bin, empty hand");
        Expect(true, true, false, true, ShipStep.NothingSelected, "empty hand ignores the shippable flag");
        // A tool cannot be shipped, so the ordinary interaction proceeds.
        Expect(true, true, true, false, ShipStep.Proceed, "interact, facing bin, tool");
        // use never ships. Toward the bin it does nothing, whatever is held.
        Expect(true, false, true, true, ShipStep.NoEffect, "use, facing bin, seeds");
        Expect(true, false, true, false, ShipStep.NoEffect, "use, facing bin, unshippable item");
        Expect(true, false, false, false, ShipStep.NoEffect, "use, facing bin, empty hand");
        Expect(true, false, false, true, ShipStep.NoEffect, "use, facing bin, empty hand, flag set");
        // Facing anything else never ships, however close the bin is. On 2026-11-26
        // use with 14 seeds toward soil two tiles below the bin shipped them all.
        foreach (var mayShip in new[] { true, false })
            foreach (var holding in new[] { true, false })
                foreach (var shippable in new[] { true, false })
                    Expect(false, mayShip, holding, shippable, ShipStep.Proceed, "not facing the bin");
        Console.WriteLine($"{checks} shipping checks passed");
    }
}
"""


class ShippingBinUseTests(unittest.TestCase):
    def test_decision_for_every_input_combination(self):
        # Scenario: all sixteen combinations of facing the bin, the command being
        # allowed to ship, holding an item and the item being shippable. Why it
        # matters: the old rule shipped by position alone, which silently removed a
        # whole seed stack and let the model ship while aiming at open ground.
        output = run_isolated(self, "ShippingBinUse.cs", HARNESS)
        self.assertEqual(output, "16 shipping checks passed")


if __name__ == "__main__":
    unittest.main()
