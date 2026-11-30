"""Builds the seasonal event banners shown in the in-game Events panel.

Each banner is drawn as HTML and captured with headless Chrome/Edge at
960x540, then written to public/tmp/ and runtime/assets/tmp/.  The banner
URLs live in database/seeders/GameEventSeeder.php (and the game_events table).

Run:  python branding/events/build_banners.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public"
OUT_DIRS = [PUBLIC / "tmp", ROOT / "runtime" / "assets" / "tmp"]
FONT = PUBLIC / "fonts" / "NotoSans.ttf"

BANNERS = [
    {
        "file": "eternal_winter.png",
        "title": "Shirayuki|the Snow Maiden",
        "subtitle": "Eternal Winter",
        "top": "#13254a", "bottom": "#78b4dc", "accent": "#a8dcff",
    },
    {
        "file": "feast_of_gratitude.png",
        "title": "Feast of Gratitude",
        "subtitle": "Celebration",
        "top": "#4f1f0a", "bottom": "#bd6f20", "accent": "#ffd27a",
    },
    {
        "file": "confronting_death.png",
        "title": "Confronting Death",
        "subtitle": "Lord of the Underworld",
        "top": "#160b24", "bottom": "#4e1f5c", "accent": "#d79cff",
    },
]

HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Noto; src: url("{font}"); font-weight: 100 900; }}
html, body {{ margin: 0; width: 960px; height: 540px; overflow: hidden; }}
body {{ position: relative; font-family: Noto, sans-serif; color: #fff;
       background: linear-gradient({top}, {bottom}); }}
.ring {{ position: absolute; border: 3px solid {accent}; border-radius: 50%; }}
.frame {{ position: absolute; left: 40px; top: 40px; width: 878px; height: 458px;
          border: 2px solid #fff; }}
.text {{ position: absolute; left: 70px; top: 104px; width: 500px; display: flex;
         flex-direction: column; gap: 10px; }}
.brand {{ font-size: 25px; font-weight: 700; letter-spacing: 1px; }}
.title {{ font-size: {size}px; font-weight: 700; line-height: 1.08; margin-left: -2px;
          text-shadow: 0 2px 8px rgba(0,0,0,.35); }}
.sub {{ font-size: 22px; font-weight: 600; }}
.tag {{ position: absolute; left: 70px; top: 434px; font-size: 16px; font-weight: 700;
        color: {accent}; letter-spacing: .5px; }}
</style></head><body>
<div class="ring" style="left:-80px;top:-80px;width:314px;height:314px"></div>
<div class="ring" style="left:610px;top:0;width:174px;height:174px"></div>
<div class="ring" style="left:620px;top:240px;width:440px;height:440px"></div>
<div class="ring" style="left:40px;top:350px;width:234px;height:234px"></div>
<div class="frame"></div>
<div class="text">
<div class="brand">SHINOBI LEGACY</div>
<div class="title">{title}</div>
<div class="sub">{subtitle}</div>
</div>
<div class="tag">SEASONAL EVENT</div>
</body></html>"""


def find_browser() -> str:
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", "")
    for p in [
        Path(pf) / "Google/Chrome/Application/chrome.exe",
        Path(pf86) / "Google/Chrome/Application/chrome.exe",
        Path(local) / "Google/Chrome/Application/chrome.exe",
        Path(pf86) / "Microsoft/Edge/Application/msedge.exe",
        Path(pf) / "Microsoft/Edge/Application/msedge.exe",
    ]:
        if p.is_file():
            return str(p)
    for name in ("google-chrome", "chromium", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Chrome/Edge not found")


def main() -> None:
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for b in BANNERS:
            # the Events panel prints the event name over the right half of the
            # banner, so the title stays inside the left 500 px ("|" = line break)
            size = 52 if len(b["title"]) > 20 else 56
            html = HTML.format(font=FONT.as_uri(), size=size, **{**b, "title": b["title"].replace("|", "<br>")})
            page = tmp / "banner.html"
            page.write_text(html, encoding="utf-8")
            shot = tmp / b["file"]
            subprocess.run([
                browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                f"--user-data-dir={tmp / 'profile'}", "--window-size=960,540",
                "--force-device-scale-factor=1", f"--screenshot={shot}", page.as_uri(),
            ], check=True, capture_output=True, timeout=60)
            for d in OUT_DIRS:
                d.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(shot, d / b["file"])
            print("OK", b["file"])


if __name__ == "__main__":
    main()
