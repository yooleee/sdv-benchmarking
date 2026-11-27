"""Compile the mod's pure geometry with .NET and check literal boundary cases offline.

dotnet is taken from SDV_DOTNET, then PATH, then ~/.dotnet-sdv. No NuGet packages,
game assemblies, native game initialization, or network access are used here.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

# The SDK installed for this project on November 24. It is not on PATH, so it is
# the last place looked and the tests need no environment variable on this Mac.
LOCAL_DOTNET = Path.home() / ".dotnet-sdv" / "dotnet"


HARNESS = r"""
using System;
using System.Linq;
using ActionSpace.actions;

class CheckGeometry
{
    static int checks;

    static void Equal(int[]? actual, int[]? expected, string scenario)
    {
        checks++;
        if (actual == null ? expected != null : expected == null || !actual.SequenceEqual(expected))
            throw new Exception(scenario + ": unexpected bounds or anchor");
    }

    static void Main()
    {
        var map = new[] {12, 12};
        // Independent worked examples include negative origins, one-pixel slivers,
        // exact tile edges, small indoor maps, and cameras entirely off the map.
        Equal(ObservationGeometry.ViewportBounds(new[] {512,256,128,129}, map, 64), new[] {8,4,10,7}, "partial row");
        Equal(ObservationGeometry.ViewportBounds(new[] {64,64,128,128}, map, 64), new[] {1,1,3,3}, "exact edges");
        Equal(ObservationGeometry.ViewportBounds(new[] {63,63,2,2}, map, 64), new[] {0,0,2,2}, "four slivers");
        Equal(ObservationGeometry.ViewportBounds(new[] {-65,-1,130,130}, map, 64), new[] {0,0,2,3}, "negative origin");
        Equal(ObservationGeometry.ViewportBounds(new[] {-128,-128,1024,1024}, map, 64), new[] {0,0,12,12}, "small map");
        Equal(ObservationGeometry.ViewportBounds(new[] {-128,-128,64,64}, map, 64), new[] {0,0,0,0}, "off northwest");
        Equal(ObservationGeometry.ViewportBounds(new[] {800,0,64,128}, map, 64), new[] {12,0,12,2}, "off east");
        Equal(ObservationGeometry.RadiusBounds(5,5,map), new[] {2,2,9,9}, "radius interior");
        Equal(ObservationGeometry.RadiusBounds(0,11,map), new[] {0,8,4,12}, "radius clipped");
        var east = new[] {640,256,128,128};
        // Warp tiles outside the map are not ground tiles. Only their boundary
        // entrance may be visible; merely touching along the edge is insufficient.
        Equal(ObservationGeometry.BoundaryAnchor(east,map,64,12,5), new[] {11,5}, "east entrance");
        Equal(ObservationGeometry.BoundaryAnchor(east,map,64,12,6), null, "offscreen exit row");
        Equal(ObservationGeometry.BoundaryAnchor(new[] {640,256,127,128},map,64,12,5), null, "just offscreen edge");
        Equal(ObservationGeometry.BoundaryAnchor(new[] {0,0,128,128},map,64,-1,1), new[] {0,1}, "west entrance");
        Equal(ObservationGeometry.BoundaryAnchor(new[] {256,640,128,128},map,64,5,12), new[] {5,11}, "south entrance");
        Equal(ObservationGeometry.BoundaryAnchor(new[] {256,0,128,128},map,64,5,-1), new[] {5,0}, "north entrance");
        Equal(ObservationGeometry.BoundaryAnchor(east,map,64,13,5), null, "distant trigger");
        Equal(ObservationGeometry.BoundaryAnchor(new[] {-64,-64,128,128},map,64,-1,-1), null, "corner trigger");
        // A building's door offset defaults to (-1,-1), the game's "no door". The
        // shipping bin at (71,14) was once given a door at (70,13) from that default.
        Equal(ObservationGeometry.DoorTile(59,11,5,3), new[] {64,14}, "farmhouse door");
        Equal(ObservationGeometry.DoorTile(71,14,-1,-1), null, "bin has no door");
        Equal(ObservationGeometry.DoorTile(10,10,0,2), new[] {10,12}, "door in the first column");
        if (!ObservationGeometry.Includes(new[] {8,4,10,7},9,6) || ObservationGeometry.Includes(new[] {8,4,10,7},10,6))
            throw new Exception("half-open membership");
        checks++;
        try
        {
            ObservationGeometry.ViewportBounds(new[] {0,0,0,128},map,64);
            throw new Exception("zero-width camera accepted");
        }
        catch (ArgumentException) { checks++; }
        Console.WriteLine($"{checks} geometry checks passed");
    }
}
"""


def run_isolated(test, source_name, harness_text):
    """
    Compile one pure mod source file with a C# harness and return the harness output.

    Args:
        test: The running unittest.TestCase, used to skip or to report failures.
        source_name: File name under StarDojo/StardojoMod/actions to compile.
        harness_text: C# program text whose Main exercises that source.

    Returns:
        The harness's standard output with surrounding whitespace removed.

    Why:
        Pure mod logic can be checked against the real source without the game.
        Sharing the compile steps keeps each such test to its own worked examples.
    """
    dotnet = os.environ.get("SDV_DOTNET") or shutil.which("dotnet")
    if not dotnet and LOCAL_DOTNET.is_file():
        dotnet = str(LOCAL_DOTNET)
    if not dotnet:
        test.skipTest("Set SDV_DOTNET or install a .NET SDK to check the mod's C# logic.")
    root = Path(dotnet).resolve().parent
    version = subprocess.check_output([dotnet, "--version"], text=True).strip()
    major = version.split(".")[0]
    refs = sorted((root / "packs" / "Microsoft.NETCore.App.Ref").glob(f"{major}.*"))[-1]
    compiler = root / "sdk" / version / "Roslyn" / "bincore" / "csc.dll"
    source = Path(__file__).resolve().parent / "StarDojo/StardojoMod/actions" / source_name
    with TemporaryDirectory(prefix="sdv-isolated-") as directory:
        temp = Path(directory)
        harness = temp / "Check.cs"
        harness.write_text(harness_text)
        assembly = temp / "Check.dll"
        args = [dotnet, str(compiler), "-nologo", "-target:exe", "-nullable:enable", f"-out:{assembly}"]
        args += [f"-r:{p}" for p in sorted((refs / "ref" / f"net{major}.0").glob("*.dll"))]
        compiled = subprocess.run([*args, str(source), str(harness)], capture_output=True, text=True, timeout=30)
        test.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
        assembly.with_suffix(".runtimeconfig.json").write_text(json.dumps({"runtimeOptions": {
            "tfm": f"net{major}.0", "framework": {"name": "Microsoft.NETCore.App", "version": f"{major}.0.0"}
        }}))
        checked = subprocess.run([dotnet, str(assembly)], capture_output=True, text=True, timeout=30)
        test.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        return checked.stdout.strip()


class ModGeometryTests(unittest.TestCase):
    def test_compiled_mod_geometry_against_worked_examples(self):
        # Compile the actual source in isolation. The installed game is neither
        # loaded nor contacted, so these checks can safely run before installation.
        output = run_isolated(self, "ObservationGeometry.cs", HARNESS)
        self.assertEqual(output, "22 geometry checks passed")


if __name__ == "__main__":
    unittest.main()
