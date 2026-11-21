"""Compile real dismissal routing against simulated engine menu boundaries.

The doubles expose unfinished text, queued pages, question cancellation and native
vetoes. Actual engine cleanup and clock recovery are verified by the live checks.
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
using StardewValley;
using StardewValley.Menus;
using Microsoft.Xna.Framework.Input;
namespace Microsoft.Xna.Framework.Input { public enum Keys { Escape } }
namespace StardewValley {
    public static class Game1 {
        public static IClickableMenu activeClickableMenu;
        public static bool canMove=false,dialogueUp=true;
        public static void exitActiveMenu(){activeClickableMenu=null;}
    }
}
namespace StardewValley.Menus {
    public class IClickableMenu {
        public bool clickedAway;
        public virtual void clickAway(){clickedAway=true;}
    }
    public class DialogueBox:IClickableMenu {
        public bool isQuestion,typing,blocked,answered,cancelled;
        public int pages=1;
        public Action callback;
        public void receiveLeftClick(int x,int y,bool sound=true) {
            if(blocked)return;
            if(typing){typing=false;return;}
            if(isQuestion){answered=true;return;}
            if(--pages==0) { Game1.canMove=true;Game1.dialogueUp=false;Game1.activeClickableMenu=null;callback?.Invoke(); }
        }
        public void receiveKeyPress(Keys key) {
            if(blocked)return;
            cancelled=true;Game1.canMove=true;Game1.dialogueUp=false;Game1.activeClickableMenu=null;
        }
    }
}
class Check {
    static int count;
    static void Require(bool b,string m){if(!b)throw new Exception(m);count++;}
    static void Main(){
        // Closing an ordinary dialogue must run native completion and its callback.
        var d=new DialogueBox();bool callback=false;d.callback=()=>callback=true;Game1.activeClickableMenu=d;
        MenuDismissal.CloseCurrent();
        Require(Game1.canMove && !Game1.dialogueUp && Game1.activeClickableMenu==null && callback,"native dialogue cleanup missing");
        // A completion callback may open another menu. Do not erase that replacement.
        var replacement=new IClickableMenu();d=new DialogueBox();
        d.callback=()=>Game1.activeClickableMenu=replacement;Game1.activeClickableMenu=d;
        MenuDismissal.CloseCurrent();Require(Game1.activeClickableMenu==replacement,"callback replacement menu discarded");
        // One input reveals typing or advances one page, without skipping unseen pages.
        d=new DialogueBox{typing=true,pages=2};Game1.activeClickableMenu=d;
        MenuDismissal.CloseCurrent();Require(!d.typing && d.pages==2 && Game1.activeClickableMenu==d,"typing bypassed");
        MenuDismissal.CloseCurrent();Require(d.pages==1 && Game1.activeClickableMenu==d,"queued page skipped");
        MenuDismissal.CloseCurrent();Require(Game1.activeClickableMenu==null,"final page did not close");
        // Let the game cancel questions; never turn a dismissal into selected-answer input.
        d=new DialogueBox{isQuestion=true};Game1.activeClickableMenu=d;
        MenuDismissal.CloseCurrent();Require(d.cancelled && !d.answered,"question answered rather than native cancel");
        // The game may refuse input during animations or event-owned questions.
        foreach(bool question in new[]{false,true}){
            d=new DialogueBox{isQuestion=question,blocked=true};Game1.activeClickableMenu=d;
            MenuDismissal.CloseCurrent();Require(Game1.activeClickableMenu==d && !d.cancelled && !d.answered,"native veto bypassed");
        }
        // Existing non-dialogue routing and harmless repeated close remain intact.
        var ordinary=new IClickableMenu();Game1.activeClickableMenu=ordinary;
        MenuDismissal.CloseCurrent();Require(ordinary.clickedAway && Game1.activeClickableMenu==null,"ordinary menu changed");
        MenuDismissal.CloseCurrent();Require(Game1.activeClickableMenu==null,"empty close changed state");
        Console.WriteLine($"{count} menu dismissal checks passed");
    }
}
'''


class MenuDismissalTests(unittest.TestCase):
    def test_native_cleanup_pages_cancel_veto_and_ordinary_menus(self):
        dotnet = os.environ.get('SDV_DOTNET') or shutil.which('dotnet')
        compiler = os.environ.get('SDV_CSC_DLL')
        if not dotnet or not compiler:
            self.skipTest('Set SDV_DOTNET and SDV_CSC_DLL for compiled menu checks.')
        runtime = sorted((Path(dotnet).resolve().parent / 'shared/Microsoft.NETCore.App').iterdir())[-1]
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            source=folder/'Check.cs';source.write_text(HARNESS)
            config=folder/'check.runtimeconfig.json'
            config.write_text(json.dumps({'runtimeOptions':{'tfm':'net8.0','framework':{'name':'Microsoft.NETCore.App','version':runtime.name}}}))
            dll=folder/'check.dll'
            args=['-nologo','-target:exe','-out:'+str(dll),*['-r:'+str(p) for p in runtime.glob('*.dll')],str(source),str(Path('StarDojo/StardojoMod/actions/MenuDismissal.cs').resolve())]
            subprocess.run([dotnet,'exec','--runtimeconfig',str(config),compiler,*args],capture_output=True,text=True,check=True,timeout=60)
            result=subprocess.run([dotnet,str(dll)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('10 menu dismissal checks passed',result.stdout)

if __name__=='__main__':unittest.main()
