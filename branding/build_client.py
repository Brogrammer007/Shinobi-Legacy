"""Build the Shinobi Legacy client SWF from the v1 base.

Steps (all reproducible, base file is never modified):
  1. replace background bitmaps with branding/backgrounds/graded/<id>.png
  2. recolor UI vector shapes to the Night & Gold palette (swf/recolor.py),
     HUD icons (swf/icons_inject.py), readable building popups
     (swf/contrast_fix.py) and renamed static texts (swf/static_texts.py)
  3. rewrite visible ActionScript strings with the rename map (swf/abc_strings.py),
     enable auto login and replace the original domains (swf/domain_patch.py)
  4. install to runtime/ and the Laravel public client folder

Usage: python -I branding/build_client.py [--no-install]
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "branding"
BASE = B / "base" / "client_v1.swf"
WORK = B / "_build"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
BITMAPS = ["5231", "1721", "1724", "1726", "3093", "3024", "2344", "2601", "6938", "7583", "7880", "1501", "5582"]
LOGO_SPRITE = "1836"


def run(args):
    print(">", " ".join(str(a) for a in args)[:160])
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    tail = [l for l in out.splitlines() if l.strip() and "WARNING" not in l][-3:]
    for l in tail:
        print("  ", l)
    if r.returncode != 0:
        raise SystemExit(f"failed: {args[0]}")


def main():
    WORK.mkdir(exist_ok=True)
    if not BASE.exists():
        BASE.parent.mkdir(exist_ok=True)
        shutil.copy2(B / "ShinobiLegacy.client.swf", BASE)
    s1, x1, x2, s2, s3 = (WORK / n for n in ["1_bitmaps.swf", "2.xml", "2_recolor.xml", "2_recolor.swf", "3_final.swf"])

    pairs = []
    for i in BITMAPS:
        # JPEG keeps the client small; 5582 is a HUD texture that may carry alpha
        p = B / "backgrounds" / "graded" / f"{i}.jpg"
        if i == "5582" or not p.exists():
            p = p.with_suffix(".png")
        if p.exists():
            pairs += [i, p]
    run([FFDEC, "-replace", BASE, s1, *pairs])
    run([FFDEC, "-swf2xml", s1, x1])
    run([sys.executable, "-I", B / "swf" / "recolor.py", x1, x2, "--exclude", LOGO_SPRITE])
    x3 = WORK / "2_icons.xml"
    run([sys.executable, "-I", B / "swf" / "icons_inject.py", x2, x3])
    x4 = WORK / "2_contrast.xml"
    run([sys.executable, "-I", B / "swf" / "contrast_fix.py", x3, x4])
    x5 = WORK / "2_texts.xml"
    run([sys.executable, "-I", B / "swf" / "static_texts.py", x4, x5])
    run([FFDEC, "-xml2swf", x5, s2])
    run([sys.executable, "-I", B / "swf" / "abc_strings.py", s2, WORK / "3_strings.swf", B / "names" / "names_map.json"])
    # one sign-in only: the web login page triggers the in-game Quick Login automatically
    run([sys.executable, "-I", B / "swf" / "autologin_patch.py", WORK / "3_strings.swf", WORK / "3_login.swf"])
    # original domains (ninjasage.id, ns-assets...) -> shinobi.legacy
    run([sys.executable, "-I", B / "swf" / "domain_patch.py", WORK / "3_login.swf", WORK / "3_domains.swf"])
    # our own UI/battle sound effects (branding/sfx/sounds, matched by original hash)
    run([sys.executable, "-I", B / "sfx" / "apply_sfx.py", WORK / "3_domains.swf", s3])
    for tmp in (x1, x2, x3, x4, x5):
        tmp.unlink(missing_ok=True)

    shutil.copy2(s3, B / "ShinobiLegacy.client.swf")
    if "--no-install" not in sys.argv:
        shutil.copy2(s3, ROOT / "runtime" / "ShinobiLegacy.swf")
        shutil.copy2(s3, ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public" / "client" / "ShinobiLegacy.swf")
        print("installed client")


if __name__ == "__main__":
    main()
