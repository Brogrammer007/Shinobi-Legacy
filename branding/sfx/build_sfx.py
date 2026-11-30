"""(Re)build our own sound effects in branding/sfx/sounds/.

  1. take the original MP3 sounds of the chosen SWFs (TARGETS: client UI and
     battle cues, gacha rolls, rank exam cues) and of the base skills of the
     hybrid skills (database/data/hybrid_skills.json)
  2. decode them with JLayer (shipped with FFDec; Windows cannot decode 11 kHz MP3)
  3. synthesise new sounds with the same timing (make_sfx.py)
  4. encode 44.1 kHz mono MP3 with Windows' encoder (mf_batch.ps1)
Outputs:
  sounds/<hash12>.mp3            replacement for an original sound (apply_sfx.py)
  sounds/hybrid/<skill>_<n>.mp3  n-th sound of a hybrid skill (build_hybrids.py)

Usage: python -I branding/sfx/build_sfx.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import make_sfx  # noqa: E402
import swf_sound as S  # noqa: E402

CLIENT = ROOT / "ns-server" / "Custom Client" / "NS Custom Client V1"
TARGETS = [ROOT / "branding" / "base" / "client_v1.swf"] + [
    ROOT / "branding" / "backup" / "swfpanels" / f"{n}.swf"
    for n in ["ChristmasGacha", "DailyGacha", "HalloweenGacha", "NinjaTutorExam", "SpecialJouninExam",
              "ElementalArsPackage"]]
JLAYER = r"C:\Program Files (x86)\FFDec\lib\jlayer-1.0.2.jar"
WORK = HERE / "_work"
OUT = HERE / "sounds"
MUSIC_SECONDS = 4


def collect():
    jobs = {}  # name -> mp3 bytes
    for swf in TARGETS:
        for s in S.extract(swf):
            # long streams are background music loops: they stay original
            if s["kind"] == "stream" and s["samples"] / s["rate"] > MUSIC_SECONDS:
                continue
            jobs[hashlib.sha1(s["mp3"]).hexdigest()[:12]] = s["mp3"]
    defs = json.loads((ROOT / "ns-server/Database/Laragon/ninjasage/database/data/hybrid_skills.json")
                      .read_text(encoding="utf-8"))["skills"]
    for d in defs:
        for n, s in enumerate(S.extract(CLIENT / "skills" / f"{d['base']}.swf")):
            jobs[f"hybrid__{d['id']}_{n}"] = s["mp3"]
    return jobs


def main():
    for sub in ("orig_mp3", "orig_wav", "new_wav", "new_mp3"):
        shutil.rmtree(WORK / sub, ignore_errors=True)
        (WORK / sub).mkdir(parents=True)
    jobs = collect()
    for name, mp3 in jobs.items():
        (WORK / "orig_mp3" / f"{name}.mp3").write_bytes(mp3)
        subprocess.run(["java", "-cp", JLAYER, "javazoom.jl.converter.jlc", "-p",
                        str(WORK / "orig_wav" / f"{name}.wav"), str(WORK / "orig_mp3" / f"{name}.mp3")],
                       capture_output=True, check=True)
    make_sfx.main(WORK / "orig_wav", WORK / "new_wav", seed="shinobi-online")
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "mf_batch.ps1"),
                    "-Mode", "encode", "-InDir", str(WORK / "new_wav"), "-OutDir", str(WORK / "new_mp3"),
                    "-Bitrate", "64000", "-Channels", "1"], check=True)
    (OUT / "hybrid").mkdir(parents=True, exist_ok=True)
    for old in list(OUT.glob("*.mp3")) + list((OUT / "hybrid").glob("*.mp3")):
        old.unlink()  # drop replacements that are no longer wanted
    for f in (WORK / "new_mp3").glob("*.mp3"):
        if f.stem.startswith("hybrid__"):
            shutil.copy2(f, OUT / "hybrid" / (f.stem[len("hybrid__"):] + ".mp3"))
        else:
            shutil.copy2(f, OUT / f.name)
    print(f"sound effects built: {len(jobs)}")


if __name__ == "__main__":
    main()
