"""Rebrand the runtime-loaded panel SWFs (public/swfpanels/*.swf).

For each panel (originals are kept in branding/backup/swfpanels/):
  1. optional background replacement: branding/backgrounds/panels/<Panel>_<bitmapId>.jpg
  2. Night & Gold recolor of all vector shapes (swf/recolor.py --all)
  3. rename static texts (swf/static_texts.py) and visible ActionScript strings
     (swf/abc_strings.py); panels in LABEL_PANELS also get their speaker frame
     labels renamed (terms.SPEAKERS), matching the "npc" keys in game data
Usage: python -I branding/build_panels.py [PanelName ...]
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "branding"
PANELS = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public" / "swfpanels"
BACKUP = B / "backup" / "swfpanels"
WORK = B / "_build" / "panels"
BG = B / "backgrounds" / "panels"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
LABEL_PANELS = {"ConfrontingDeathDialogue"}
sys.path.insert(0, str(B))
from build_client import token_pairs  # noqa: E402


def run(args):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if r.returncode != 0:
        tail = [l for l in ((r.stdout or "") + (r.stderr or "")).splitlines() if "WARNING" not in l][-3:]
        raise RuntimeError(" | ".join(tail))
    return r.stdout


def build(name):
    src = BACKUP / f"{name}.swf"
    w = WORK / name
    w.mkdir(parents=True, exist_ok=True)
    s1, x1, x2, s2, s3 = w / "1.swf", w / "1.xml", w / "2.xml", w / "2.swf", w / "3.swf"
    pairs = []
    for p in sorted(list(BG.glob(f"{name}_*.jpg")) + list(BG.glob(f"{name}_*.png"))):
        pairs += [p.stem.split("_")[-1], p]
    pairs += token_pairs(name)  # old token coins -> our token icon
    if pairs:
        run([FFDEC, "-replace", src, s1, *pairs])
    else:
        shutil.copy2(src, s1)
    run([FFDEC, "-swf2xml", s1, x1])
    out = run([sys.executable, "-I", B / "swf" / "recolor.py", x1, x2, "--all"])
    x3 = w / "3.xml"
    run([sys.executable, "-I", B / "swf" / "static_texts.py", x2, x3]
        + (["--labels"] if name in LABEL_PANELS else []))
    x4 = w / "4.xml"  # old premium emblem marks hidden
    run([sys.executable, "-I", B / "swf" / "hide_emblem.py", x3, x4])
    run([FFDEC, "-xml2swf", x4, s2])
    out2 = run([sys.executable, "-I", B / "swf" / "abc_strings.py", s2, s3, B / "names" / "names_map.json"])
    # sounds stay original (own sound effects dropped 2026-12-01, see sfx/restore_sfx.py)
    shutil.copy2(s3, PANELS / f"{name}.swf")
    for t in (s1, x1, x2, x3, x4, s2):
        t.unlink(missing_ok=True)
    colors = [l for l in out.splitlines() if "colors changed" in l]
    strings = [l for l in out2.splitlines() if l.startswith("changed")]
    return (colors[0].split(":")[-1].strip() if colors else "?") + " colors, " + (strings[0].split()[1] if strings else "0") + " strings"


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for p in PANELS.glob("*.swf"):
        if not (BACKUP / p.name).exists():
            shutil.copy2(p, BACKUP / p.name)
    names = sys.argv[1:] or sorted(p.stem for p in BACKUP.glob("*.swf"))
    ok = fail = 0
    for n in names:
        try:
            print(f"{n:28s} {build(n)}", flush=True)
            ok += 1
        except Exception as e:  # keep going; a failed panel keeps its original file
            shutil.copy2(BACKUP / f"{n}.swf", PANELS / f"{n}.swf")
            print(f"{n:28s} FAILED ({e}) - original kept", flush=True)
            fail += 1
    print(f"done: {ok} ok, {fail} failed")


if __name__ == "__main__":
    main()
