"""Compile native standing coordination against simulated game/event boundaries.

The real helper is tested for timing, destination completion and event cleanup.
Live checks separately exercise the actual native stand animation and pathfinder.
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
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
namespace Microsoft.Xna.Framework { public struct Vector2 {public float X,Y;public Vector2(float x,float y){X=x;Y=y;}} }
namespace StardewModdingAPI.Events { public class UpdateTickedEventArgs:EventArgs{} public class ReturnedToTitleEventArgs:EventArgs{} }
namespace StardewModdingAPI {
 public enum LogLevel {Warn,Error}
 public class Monitor {public void Log(string s,LogLevel l){}}
 public class Loop {
  public event EventHandler<UpdateTickedEventArgs> UpdateTicked;
  public event EventHandler<ReturnedToTitleEventArgs> ReturnedToTitle;
  public int Count => (UpdateTicked?.GetInvocationList().Length??0)+(ReturnedToTitle?.GetInvocationList().Length??0);
  public void Tick(){UpdateTicked?.Invoke(this,new UpdateTickedEventArgs());}
  public void Title(){ReturnedToTitle?.Invoke(this,new ReturnedToTitleEventArgs());}
 }
 public class FakeEvents {public Loop GameLoop=new Loop();}
 public class Helper {public FakeEvents Events=new FakeEvents();}
 public class Mod {public Helper Helper=new Helper();public Monitor Monitor=new Monitor();}
 public static class Context {public static bool IsWorldReady=true;}
}
namespace StardewValley {
 public class Farmer {public bool sitting=true,CanMove=true,fail;public int calls;public Vector2 TilePoint=new Vector2(4,4);
  public bool IsSitting()=>sitting;
  public void StopSitting(){calls++;if(fail)throw new Exception("native failure");}
 }
 public static class Game1 {public static Farmer player;public static object currentLocation,activeClickableMenu;public static bool paused;}
}
class Check {
 static int count,paths,callbacks;static bool? result;static double now;static Mod mod;
 static void Require(bool b,string m){if(!b)throw new Exception(m);count++;}
 static void Reset(){mod=new Mod();Game1.player=new Farmer();Game1.currentLocation=new object();Game1.activeClickableMenu=null;Game1.paused=false;Context.IsWorldReady=true;now=0;paths=callbacks=0;result=null;}
 static bool Start(float y=6, bool throwPath=false)=>SeatedMovement.TryPrepare(new Vector2(4,y),b=>{callbacks++;result=b;},mod,()=>{if(throwPath)throw new Exception("path failure");paths++;},()=>now);
 static void Clean(){Require(mod.Helper.Events.GameLoop.Count==0,"event handlers leaked");mod.Helper.Events.GameLoop.Tick();Require(callbacks<=1 && paths<=1,"repeated completion");}
 static void Main(){
  // An ordinary standing request must retain its original path without subscriptions.
  Reset();Game1.player.sitting=false;Require(!Start(),"standing request intercepted");Require(Game1.player.calls==0,"unneeded stand");Clean();
  // Native standing is issued once. Pathfinding must wait for seating AND controls.
  Reset();Require(Start(),"seated request not handled");Require(Game1.player.calls==1 && paths==0,"path started while seated");mod.Helper.Events.GameLoop.Tick();Require(paths==0,"path before standing");
  Game1.player.sitting=false;Game1.player.CanMove=false;mod.Helper.Events.GameLoop.Tick();Require(paths==0,"path during stand animation");
  Game1.player.TilePoint=new Vector2(4,5);Game1.player.CanMove=true;mod.Helper.Events.GameLoop.Tick();Require(paths==1 && callbacks==0,"original destination not routed");Clean();
  // If native standing itself reaches the originally requested tile, succeed once.
  Reset();Start(5);Game1.player.sitting=false;Game1.player.TilePoint=new Vector2(4,5);mod.Helper.Events.GameLoop.Tick();Require(result==true && paths==0,"already-reached target failed");Clean();
  // Native refusal or late completion must fail within the same elapsed deadline.
  foreach(bool lateReady in new[]{false,true}){Reset();Start();now=2;Game1.player.sitting=!lateReady;mod.Helper.Events.GameLoop.Tick();Require(result==false && paths==0,"deadline bypassed");Require(Game1.player.calls==1,"native stand replayed");Clean();}
  // Leaving the original player/location or opening a menu must cancel, never path.
  for(int i=0;i<5;i++){Reset();Start();if(i==0)Game1.currentLocation=new object();if(i==1)Game1.player=new Farmer();if(i==2)Context.IsWorldReady=false;if(i==3)Game1.activeClickableMenu=new object();if(i==4)Game1.paused=true;mod.Helper.Events.GameLoop.Tick();Require(result==false && paths==0,"invalid context accepted");Clean();}
  Reset();Start();mod.Helper.Events.GameLoop.Title();Require(result==false,"title did not cancel");Clean();
  Reset();Game1.player.fail=true;Require(Start(),"native exception unhandled");Require(result==false,"native exception unresolved");Clean();
  Reset();Start(6,true);Game1.player.sitting=false;mod.Helper.Events.GameLoop.Tick();Require(result==false,"path exception unresolved");Clean();
  Console.WriteLine($"{count} standing checks passed");
 }
}

'''

class SeatedMovementTests(unittest.TestCase):
    def test_native_standing_deadline_destination_and_cleanup(self):
        dotnet = os.environ.get('SDV_DOTNET') or shutil.which('dotnet')
        compiler = os.environ.get('SDV_CSC_DLL')
        if not dotnet or not compiler:
            self.skipTest('Set SDV_DOTNET and SDV_CSC_DLL for compiled standing checks.')
        runtime = sorted((Path(dotnet).resolve().parent / 'shared/Microsoft.NETCore.App').iterdir())[-1]
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            source=folder/'Check.cs';source.write_text(HARNESS)
            config=folder/'check.runtimeconfig.json'
            config.write_text(json.dumps({'runtimeOptions':{'tfm':'net8.0','framework':{'name':'Microsoft.NETCore.App','version':runtime.name}}}))
            dll=folder/'check.dll'
            args=['-nologo','-target:exe','-out:'+str(dll),*['-r:'+str(p) for p in runtime.glob('*.dll')],str(source),str(Path('StarDojo/StardojoMod/actions/SeatedMovement.cs').resolve())]
            compiled=subprocess.run([dotnet,'exec','--runtimeconfig',str(config),compiler,*args],capture_output=True,text=True,timeout=60)
            self.assertEqual(compiled.returncode,0,compiled.stdout+compiled.stderr)
            result=subprocess.run([dotnet,str(dll)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('standing checks passed',result.stdout)

if __name__=='__main__':unittest.main()
