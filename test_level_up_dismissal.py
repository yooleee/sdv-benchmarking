# =============================================================================
# test_level_up_dismissal.py
# -----------------------------------------------------------------------------
# Responsible for: Checking the mod's decision about the overnight level-up
#                  screen against every combination of the screen's three flags.
# Role in project: Offline guard for StarDojo/StardojoMod/actions/
#                  LevelUpDismissal.cs, which ModEntry consults on each game tick.
# Assumptions: A .NET SDK is named by SDV_DOTNET, on PATH or in ~/.dotnet-sdv. The test is skipped
#              otherwise. The game is neither loaded nor contacted.
# =============================================================================

import unittest

from test_viewport_geometry import run_isolated


HARNESS = r"""
using System;
using ActionSpace.actions;

class CheckLevelUp
{
    static int checks;

    static void Expect(bool active, bool chooser, bool input, LevelUpStep expected, string scenario)
    {
        checks++;
        var actual = LevelUpDismissal.Decide(active, chooser, input);
        if (actual != expected)
            throw new Exception(scenario + ": got " + actual + ", expected " + expected);
    }

    static void Main()
    {
        // An ordinary level-up that is ready is the one case where the mod presses OK.
        Expect(true, false, true, LevelUpStep.PressOk, "ordinary level, ready");
        // The game ignores a player during its opening delay, so the mod waits too.
        Expect(true, false, false, LevelUpStep.Wait, "ordinary level, opening delay");
        // A profession choice is never answered for the model, ready or not.
        Expect(true, true, true, LevelUpStep.NeedsProfessionChoice, "profession choice, ready");
        Expect(true, true, false, LevelUpStep.NeedsProfessionChoice, "profession choice, opening delay");
        // Once OK was pressed the screen closes itself. A second press would
        // apply the level's reward twice, so every inactive case must wait.
        Expect(false, false, true, LevelUpStep.Wait, "already dismissed");
        Expect(false, false, false, LevelUpStep.Wait, "already dismissed, no input");
        Expect(false, true, true, LevelUpStep.Wait, "inactive chooser");
        Expect(false, true, false, LevelUpStep.Wait, "inactive chooser, no input");
        Console.WriteLine($"{checks} level-up checks passed");
    }
}
"""


class LevelUpDismissalTests(unittest.TestCase):
    def test_decision_for_every_flag_combination(self):
        # Scenario: all eight combinations of active, profession chooser and
        # input-ready. Why it matters: a wrong press either stalls the night
        # (episode 2 of the farm baseline) or makes a permanent choice, or grants
        # a reward twice, and none of those is visible from the Python side.
        output = run_isolated(self, "LevelUpDismissal.cs", HARNESS)
        self.assertEqual(output, "8 level-up checks passed")


if __name__ == "__main__":
    unittest.main()
