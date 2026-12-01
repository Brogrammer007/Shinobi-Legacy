"""Rename original names inside the mission SWFs (public/mission/*.swf).

Mission SWFs carry their own dialogue and labels (NPC lines, exam texts, update
notices). For every mission that still contains an original name:
  0. replaced bitmaps (branding/backgrounds/missions/<mission>_<id>.png)
  1. static texts (swf/static_texts.py: DefineText + DefineEditText)
  2. visible ActionScript strings (swf/abc_strings.py)
Terms come from branding/names/terms.py. Visuals are not touched.

Originals are kept in branding/backup/mission/ and every build starts from them,
so running it again is safe. Missions without any original name are skipped.

Usage: python -I branding/build_missions.py [mission_58 ...]
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "branding"
MISSIONS = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public" / "mission"
BACKUP = B / "backup" / "mission"
WORK = B / "_build" / "missions"
IMAGES = B / "backgrounds" / "missions"   # <mission>_<bitmapId>.png: replaced bitmaps (original logos)
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"

sys.path.insert(0, str(B / "swf"))
sys.path.insert(0, str(B / "names"))
import abc_strings  # noqa: E402
import terms  # noqa: E402


def run(args):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if r.returncode != 0:
        tail = [l for l in ((r.stdout or "") + (r.stderr or "")).splitlines() if "WARNING" not in l][-3:]
        raise RuntimeError(" | ".join(tail))
    return r.stdout


def image_pairs(name):
    out = []
    for p in sorted(IMAGES.glob(f"{name}_*.png")):
        out += [p.stem.split("_")[-1], p]
    return out


def needs_work(src, fn, rx):
    """An ABC string would change, a static text (edit or glyph text) holds an old
    name, or a bitmap of it has a replacement in branding/backgrounds/missions."""
    if image_pairs(src.stem):
        return True
    _, body, _ = abc_strings.load_swf(str(src))
    _, n = abc_strings.process(body, fn)
    if n:
        return True
    texts = re.findall(rb"<p [^\x00]{0,2000}?</p>", body)
    if any(rx.search(re.sub(r"<[^>]+>", "", t.decode("utf-8", "ignore"))) for t in texts):
        return True
    # DefineText stores glyph indices; let FFDec decode them
    out = WORK / "_text" / src.stem
    shutil.rmtree(out, ignore_errors=True)
    run([FFDEC, "-export", "text", out, src])
    found = False
    for f in out.rglob("*.txt"):
        t = re.sub(r"\[[^\]]*\]", "", f.read_text(encoding="utf-8", errors="ignore"))
        if any(rx.search(line) for line in t.splitlines()):
            found = True
            break
    shutil.rmtree(out, ignore_errors=True)
    return found


def build(name):
    src = BACKUP / f"{name}.swf"
    w = WORK / name
    w.mkdir(parents=True, exist_ok=True)
    s0, x1, x2, s2, s3 = w / "0.swf", w / "1.xml", w / "2.xml", w / "2.swf", w / "3.swf"
    pairs = image_pairs(name)
    if pairs:
        run([FFDEC, "-replace", src, s0, *pairs])
        src = s0
    run([FFDEC, "-swf2xml", src, x1])
    out1 = run([sys.executable, "-I", B / "swf" / "static_texts.py", x1, x2])
    run([FFDEC, "-xml2swf", x2, s2])
    out2 = run([sys.executable, "-I", B / "swf" / "abc_strings.py", s2, s3])
    shutil.copy2(s3, MISSIONS / f"{name}.swf")
    for t in (s0, x1, x2, s2, s3):
        t.unlink(missing_ok=True)
    texts = [l for l in out1.splitlines() if l.startswith("static texts changed")]
    warns = [l.strip() for l in out1.splitlines() if "WARN" in l]
    strings = [l for l in out2.splitlines() if l.startswith("changed")]
    msg = (texts[0].split(":")[-1].strip() if texts else "0") + " texts, " + \
          (strings[0].split()[1] if strings else "0") + " strings"
    return msg + (f" ({len(warns)} kept: font lacks glyphs)" if warns else "")


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for p in MISSIONS.glob("*.swf"):
        if not (BACKUP / p.name).exists():
            shutil.copy2(p, BACKUP / p.name)
    names = sys.argv[1:] or sorted(p.stem for p in BACKUP.glob("*.swf"))
    fn = abc_strings.make_fn()
    pairs = terms.free_pairs()
    rx = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(map(re.escape, pairs), key=len, reverse=True)) + r")(?![A-Za-z])")
    ok = skip = fail = 0
    for n in names:
        src = BACKUP / f"{n}.swf"
        try:
            if not needs_work(src, fn, rx):
                shutil.copy2(src, MISSIONS / f"{n}.swf")
                skip += 1
                continue
            print(f"{n:16s} {build(n)}", flush=True)
            ok += 1
        except Exception as e:  # keep going; a failed mission keeps its original file
            shutil.copy2(src, MISSIONS / f"{n}.swf")
            print(f"{n:16s} FAILED ({e}) - original kept", flush=True)
            fail += 1
    print(f"done: {ok} rebuilt, {skip} clean, {fail} failed")


if __name__ == "__main__":
    main()
