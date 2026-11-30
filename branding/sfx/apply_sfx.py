"""Swap selected original sounds in a SWF for our own (branding/sfx/sounds/).

A sound is recognised by the SHA-1 (first 12 hex) of its original MP3 data, so
the same original used in several SWFs (the gacha panels share theirs) gets the
same replacement. Sounds without a file in sounds/ are left untouched: on
purpose only the most-heard sounds (client UI and battle cues, gacha rolls,
rank exams) are replaced. Idempotent: replaced sounds no longer match a hash.

Make or remake the replacements with build_sfx.py.
Usage: python -I apply_sfx.py <in.swf> <out.swf>
"""
import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import swf_sound as S  # noqa: E402

SOUNDS = Path(__file__).resolve().parent / "sounds"


def replacement(mp3_path):
    data = mp3_path.read_bytes()
    frames = S.mp3_frames(data)
    return b"".join(f for f, _ in frames), 44100, 0, sum(n for _, n in frames)


def main(src, dst):
    new = {}
    for s in S.extract(src):
        h = hashlib.sha1(s["mp3"]).hexdigest()[:12]
        p = SOUNDS / f"{h}.mp3"
        if p.exists():
            new[s["key"]] = replacement(p)
    if new:
        S.replace(src, dst, new)
    elif Path(src).resolve() != Path(dst).resolve():
        shutil.copy2(src, dst)
    print(f"sounds replaced: {len(new)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
