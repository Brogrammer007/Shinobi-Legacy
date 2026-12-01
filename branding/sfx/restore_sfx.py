"""Put the ORIGINAL sound effects back into the installed SWFs.

Our own synthesised effects (apply_sfx.py / build_hybrids.py) were dropped on
2026-12-01: the user wants the original game sounds everywhere. This copies, by
sound key, the original MP3 data back into every installed SWF whose sounds
differ from its original:
  * swfpanels/<name>.swf   <- branding/backup/swfpanels/<name>.swf
  * skills/<hybrid>.swf    <- skills/<base>.swf (database/data/hybrid_skills.json)
The client SWF is rebuilt without the sfx step (build_client.py), so it is not
handled here. Idempotent: SWFs that already carry the original sounds are skipped.

Usage: python -I branding/sfx/restore_sfx.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import swf_sound as S  # noqa: E402

CLIENT = ROOT / "ns-server" / "Custom Client" / "NS Custom Client V1"
BACKUP = ROOT / "branding" / "backup" / "swfpanels"
HYBRIDS = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "database" / "data" / "hybrid_skills.json"


def restore(installed, original):
    orig = {s["key"]: s for s in S.extract(original)}
    new = {}
    for s in S.extract(installed):
        o = orig.get(s["key"])
        if o is not None and o["mp3"] != s["mp3"]:
            new[s["key"]] = (o["mp3"], o["rate"], o["stereo"], o["samples"])
    if new:
        S.replace(installed, installed, new)
    return len(new)


def main():
    total = 0
    for orig in sorted(BACKUP.glob("*.swf")):
        inst = CLIENT / "swfpanels" / orig.name
        if inst.exists():
            n = restore(inst, orig)
            if n:
                print(f"  panel {orig.stem}: {n} sounds restored")
                total += n
    for d in json.loads(HYBRIDS.read_text(encoding="utf-8"))["skills"]:
        inst, base = CLIENT / "skills" / f"{d['id']}.swf", CLIENT / "skills" / f"{d['base']}.swf"
        if inst.exists() and base.exists():
            n = restore(inst, base)
            if n:
                print(f"  skill {d['id']}: {n} sounds restored")
                total += n
    print(f"original sounds restored: {total}")


if __name__ == "__main__":
    main()
