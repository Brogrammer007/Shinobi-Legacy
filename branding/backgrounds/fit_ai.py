"""Fit AI-generated images (branding/backgrounds/ai/*.png) to the exact sizes of the
client bitmaps they replace, writing branding/backgrounds/graded/<id>.png.
Usage: python -I fit_ai.py
"""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP, OUT = HERE / "_tmp", HERE / "graded"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

JOBS = [  # (source, target id, width, height, object-position)
    ("login_night_village.png", "5231", 2765, 1128, "50% 38%"),
    ("loading_rooftop.png", "1721", 1920, 1080, "50% 50%"),
    ("loading_rooftop.png", "1724", 2048, 1152, "50% 50%"),
    ("loading_rooftop.png", "1726", 2048, 1152, "50% 50%"),
    ("shop.png", "3093", 960, 550, "50% 50%"),
    ("forge.png", "3024", 960, 780, "50% 50%"),
    ("forge.png", "2601", 960, 780, "50% 50%"),
    ("academy.png", "6938", 960, 550, "50% 50%"),
    ("hall_of_fame.png", "7583", 960, 550, "50% 50%"),
    ("pet_villa.png", "2344", 960, 780, "50% 50%"),
    ("arena.png", "7880", 1920, 1080, "50% 50%"),
]


def main():
    TMP.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    for src, tid, w, h, pos in JOBS:
        s = HERE / "ai" / src
        if not s.exists():
            print("missing", src)
            continue
        html = TMP / f"fit_{tid}.html"
        html.write_text(f'<html><body style="margin:0;overflow:hidden"><img src="{s.as_uri()}" '
                        f'style="width:{w}px;height:{h}px;object-fit:cover;object-position:{pos};display:block"></body></html>',
                        encoding="utf-8")
        o = OUT / f"{tid}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={TMP / 'chrome'}",
                        "--allow-file-access-from-files", f"--window-size={w},{h}", f"--screenshot={o}", html.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        print(tid, "<-", src, o.exists())


if __name__ == "__main__":
    main()
