"""Compile the real directional-input scope against fake game/SMAPI boundaries.

These tests check coordinates and restoration, not Stardew's gameplay rules. The
live targeting regression supplies the independent crop and door outcome checks.
Set SDV_DOTNET and SDV_CSC_DLL to a local .NET runtime and Roslyn compiler.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

HARNESS = r'''
using System;
using ActionSpace.actions;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Input;
using StardewValley;
namespace Microsoft.Xna.Framework {
    public struct Point { public int X,Y; public Point(int x,int y){X=x;Y=y;} }
    public struct Vector2 { public float X,Y; public Vector2(float x,float y){X=x;Y=y;} }
}
namespace Microsoft.Xna.Framework.Input {
    public struct MouseState {
        public int X,Y,ScrollWheelValue,LeftButton,MiddleButton,RightButton,XButton1,XButton2;
        public MouseState(int x,int y,int wheel,int left,int middle,int right,int x1,int x2) {
            X=x;Y=y;ScrollWheelValue=wheel;LeftButton=left;MiddleButton=middle;RightButton=right;XButton1=x1;XButton2=x2;
        }
    }
}
namespace StardewModdingAPI {
    public interface IReflectedField<T> { T GetValue(); void SetValue(T value); }
    public class Field<T> : IReflectedField<T> {
        public T GetValue() => (T)(object)Game1.current;
        public void SetValue(T value) => Game1.current=(MouseState)(object)value;
    }
    public class Reflection {
        public IReflectedField<T> GetField<T>(object input,string name) => new Field<T>();
    }
    public class Helper { public Reflection Reflection=new Reflection(); }
    public class Mod { public Helper Helper=new Helper(); }
}
namespace StardewValley {
    public class Farmer {
        public Point TilePoint=new Point(64,15); public int FacingDirection=0;
        public Vector2 lastClick=new Vector2(10,20); public bool UsingTool=false;
    }
    public class Options { public float uiScale=1, zoomLevel=1; }
    public static class Game1 {
        public static Farmer player=new Farmer(); public static Options options=new Options();
        public static int tileSize=64; public static bool uiMode=false,wasMouseVisibleThisFrame=false;
        public static float mouseCursorTransparency=0.25f; public static object input=new object();
        public static MouseState current=new MouseState(7,8,9,1,0,0,0,0);
        public static MouseState oldMouseState=new MouseState(70,80,90,0,0,0,0,0);
        public static Vector2 GlobalToLocal(Vector2 v) => new Vector2(v.X-3064,v.Y-344);
    }
}
class Check {
    static int count;
    static void Require(bool value,string message) { if(!value) throw new Exception(message); count++; }
    static void Main() {
        // Independent map examples: door above (64,15) and three other neighbours.
        var expected=new[]{new Vector2(4128,928),new Vector2(4192,992),new Vector2(4128,1056),new Vector2(4064,992)};
        for(int direction=0;direction<4;direction++) {
            var target=DirectionalInput.FacingTileCenter(new Point(64,15),direction,64);
            Require(target.X==expected[direction].X && target.Y==expected[direction].Y,"adjacent tile center");
        }
        try { DirectionalInput.FacingTileCenter(new Point(),4,64); throw new Exception("invalid direction accepted"); }
        catch(ArgumentOutOfRangeException){count++;}
        var current=Game1.current; var previous=Game1.oldMouseState;
        foreach(bool fail in new[]{false,true}) {
            try {
                using(var scope=new DirectionalInput(new StardewModdingAPI.Mod())) {
                    // Real game readers use both snapshots. A nearby real cursor must not leak in.
                    Require(Game1.current.X==1064 && Game1.current.Y==584,"current aim");
                    Require(Game1.oldMouseState.X==1064 && Game1.oldMouseState.Y==584,"previous aim");
                    Require(Game1.current.ScrollWheelValue==9 && Game1.current.LeftButton==1,"button state preserved");
                    Require(Game1.wasMouseVisibleThisFrame && Game1.mouseCursorTransparency==1,"mouse aim enabled");
                    Require(Game1.player.lastClick.X==4128 && Game1.player.lastClick.Y==928,"early engine aim");
                    if(fail) throw new InvalidOperationException("simulated engine action failure");
                }
            } catch(InvalidOperationException) { if(!fail) throw; }
            Require(Game1.current.Equals(current) && Game1.oldMouseState.Equals(previous),"mouse snapshots restored");
            Require(!Game1.wasMouseVisibleThisFrame && Game1.mouseCursorTransparency==0.25f,"visibility restored");
            Require(Game1.player.lastClick.X==10 && Game1.player.lastClick.Y==20,"inactive click restored");
        }
        // Once an animation starts, its pending hit must keep the selected target.
        using(var scope=new DirectionalInput(new StardewModdingAPI.Mod())) { Game1.player.UsingTool=true; }
        Require(Game1.player.lastClick.X==4128 && Game1.player.lastClick.Y==928,"animation target retained");
        Console.WriteLine($"{count} directional input checks passed");
    }
}
'''


class DirectionalInputTests(unittest.TestCase):
    def test_adjacent_target_and_exception_safe_input_restoration(self):
        # Fake input boundaries let us force an engine exception without running a
        # game. The real C# scope must restore both mouse snapshots in either path.
        dotnet = os.environ.get('SDV_DOTNET') or shutil.which('dotnet')
        compiler = os.environ.get('SDV_CSC_DLL')
        if not dotnet or not compiler:
            self.skipTest('Set SDV_DOTNET and SDV_CSC_DLL for the compiled input-scope checks.')
        root = Path(dotnet).resolve().parent
        runtime = sorted((root / 'shared/Microsoft.NETCore.App').iterdir())[-1]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / 'Check.cs'
            source.write_text(HARNESS)
            config = folder / 'check.runtimeconfig.json'
            config.write_text(json.dumps({'runtimeOptions': {'tfm': 'net8.0', 'framework': {
                'name': 'Microsoft.NETCore.App', 'version': runtime.name}}}))
            dll = folder / 'check.dll'
            arguments = ['-nologo', '-target:exe', '-out:' + str(dll),
                         *['-r:' + str(p) for p in runtime.glob('*.dll')], str(source),
                         str(Path('StarDojo/StardojoMod/actions/DirectionalInput.cs').resolve())]
            subprocess.run([dotnet, 'exec', '--runtimeconfig', str(config), compiler, *arguments],
                           capture_output=True, text=True, check=True, timeout=60)
            result = subprocess.run([dotnet, str(dll)], capture_output=True, text=True, check=True, timeout=30)
            self.assertIn('22 directional input checks passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
