"""Game-flow fixes in the client's ActionScript (FFDec export -> edit -> replace).

1. Back to the selection screen after a battle: BattleManager.init remembers the
   feature panel (id.ninjasage.features.<X>) that was open when a mission/event/
   hunting battle started (Hunting Lodge, Mission Room, Mythbeast Garden, boss
   events...), and MissionReward.closePop reopens it instead of leaving the
   player on the village map. Multi-battle chains keep the first panel.
2. Hunting Lodge icons come from enemy/hh/<id>.swf (head-only SWFs made by
   branding/hunting/make_heads.py) instead of the full battle SWFs (~4.4 MB).
3. amfConnect: a fresh NetConnection on every attempt and 40 attempts x 5 s, so
   a battle result survives a server/edge restart instead of hanging on
   "Reconnecting..." (finish calls are made idempotent server-side).

Idempotent (marker check per class).
Usage: python -I flow_patch.py <in.swf> <out.swf>
"""
import shutil
import subprocess
import sys
from pathlib import Path

FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"


def sub(code, old, new, count=1, cls=""):
    n = code.count(old)
    if n != count:
        raise SystemExit(f"{cls}: anchor found {n}x (want {count}): {old[:70]!r}")
    return code.replace(old, new)


def patch_battle_manager(code):
    c = "BattleManager"
    code = sub(code, "      public static var MAIN:main;\n",
               "      public static var MAIN:main;\n      \n"
               "      public static var SL_RETURN:String = null;\n", cls=c)
    code = sub(code, "         BATTLE_VARS.BATTLE_MODE = param3;\n",
               "         BATTLE_VARS.BATTLE_MODE = param3;\n"
               "         if(param2 != null && param2.extSwfContent != null)\n"
               "         {\n"
               "            SL_RETURN = param3 == \"MISSION\" || param3 == \"EVENT\" || param3 == \"DRAGONHUNT\" ? String(param2.extSwfPanel) : null;\n"
               "         }\n", cls=c)
    return code


def patch_mission_reward(code):
    c = "MissionReward"
    code = sub(code, "   import Managers.NinjaSage;\n",
               "   import Combat.BattleManager;\n   import Managers.NinjaSage;\n", cls=c)
    code = sub(code, "         this._main.loadPanel(\"Panels.HUD\");\n",
               "         this._main.loadPanel(\"Panels.HUD\");\n"
               "         var slReturn:String = BattleManager.SL_RETURN;\n"
               "         BattleManager.SL_RETURN = null;\n"
               "         if(slReturn != null && !Character.is_squad_war && !Character.is_crew_war)\n"
               "         {\n"
               "            this._main.loadExternalSwfPanel(slReturn,slReturn);\n"
               "         }\n", cls=c)
    return code


def patch_hunting_house(code):
    return sub(code, 'NinjaSage.loadIconSWF("enemy",', 'NinjaSage.loadIconSWF("enemy/hh",', count=6, cls="HuntingHouse")


def patch_amf(code):
    c = "amfConnect"
    code = sub(code, "private var maxReconnectAttempt:int = 6;", "private var maxReconnectAttempt:int = 40;", cls=c)
    code = sub(code,
               "      private function connectAmf() : void\n      {\n",
               "      private function connectAmf() : void\n      {\n"
               "         if(this.netConnect != null)\n"
               "         {\n"
               "            this.netConnect.removeEventListener(NetStatusEvent.NET_STATUS,this.connectionHandler);\n"
               "            try\n"
               "            {\n"
               "               this.netConnect.close();\n"
               "            }\n"
               "            catch(e:Error)\n"
               "            {\n"
               "            }\n"
               "         }\n"
               "         this.netConnect = new NetConnection();\n", cls=c)
    return code


CLASSES = {
    "Combat.BattleManager": ("BattleManager.as", patch_battle_manager, "SL_RETURN"),
    "Popups.MissionReward": ("MissionReward.as", patch_mission_reward, "SL_RETURN"),
    "id.ninjasage.features.HuntingHouse": ("HuntingHouse.as", patch_hunting_house, "enemy/hh"),
    "amf.amfConnect": ("amfConnect.as", patch_amf, "maxReconnectAttempt:int = 40"),
}


def main(src, dst):
    work = Path(dst).parent / "as3_flow"
    if work.exists():
        shutil.rmtree(work)
    subprocess.run([FFDEC, "-selectclass", ",".join(CLASSES), "-export", "script", str(work), src],
                   capture_output=True, check=True)
    cur = Path(dst).parent / "flow_tmp.swf"
    shutil.copyfile(src, cur)
    for cls, (fname, fn, mark) in CLASSES.items():
        f = next(work.rglob(fname))
        code = f.read_text(encoding="utf-8")
        if mark in code:
            print(f"  {cls}: already patched")
            continue
        f.write_text(fn(code), encoding="utf-8")
        nxt = Path(dst).parent / "flow_tmp2.swf"
        r = subprocess.run([FFDEC, "-replace", cur, nxt, cls, f], capture_output=True, text=True)
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 0 or not nxt.exists():
            tail = [l for l in out.splitlines() if "WARNING" not in l][-8:]
            raise SystemExit(f"ffdec replace failed for {cls}: " + " | ".join(tail))
        nxt.replace(cur)
        print(f"  {cls}: patched")
    shutil.move(cur, dst)
    print("flow patch done")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
