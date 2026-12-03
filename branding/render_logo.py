"""Render the Shinobi Legacy logo SVGs to PNG with headless Chrome/Edge.

  branding/logo.svg      -> branding/logo.png       (900x460, emblem + title)
  branding/logo-wide.svg -> branding/logo-wide.png  (984x460, same, wider canvas)

and copy logo.png to arcade/logo.png (web sign-in page and favicon) and
logo-wide.png to branding/backgrounds/client/8750.png (the logo bitmap inside
the client, picked up by build_client.py). Rebuild the client afterwards, and
re-run swf/logo_bitmap.py / swf/image_patch.py for the panel logos that show
the emblem (see backgrounds/panels/_logo_replacements.json).

Usage: python -I branding/render_logo.py [out_dir]   (out_dir: render only, no copies)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

B = Path(__file__).resolve().parent
ROOT = B.parent
sys.path.insert(0, str(B / "events"))
from build_banners import find_browser  # noqa: E402

LOGOS = [("logo.svg", "logo.png", 900, 460), ("logo-wide.svg", "logo-wide.png", 984, 460)]


def render(svg: Path, out: Path, w: int, h: int, browser: str, tmp: Path) -> None:
    page = tmp / "logo.html"
    page.write_text(
        f'<!doctype html><html><head><style>html,body{{margin:0;width:{w}px;height:{h}px;'
        f'overflow:hidden;background:transparent}}img{{display:block}}</style></head>'
        f'<body><img src="{svg.as_uri()}" width="{w}" height="{h}"></body></html>', encoding="utf-8")
    subprocess.run([
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        f"--user-data-dir={tmp / 'profile'}", f"--window-size={w},{h}",
        "--force-device-scale-factor=1", "--default-background-color=00000000",
        f"--screenshot={out}", page.as_uri(),
    ], check=True, capture_output=True, timeout=60)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else B
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        for svg, png, w, h in LOGOS:
            render(B / svg, out_dir / png, w, h, browser, Path(tmp))
            print("OK", out_dir / png)
    if len(sys.argv) == 1:
        shutil.copyfile(B / "logo.png", ROOT / "arcade" / "logo.png")
        shutil.copyfile(B / "logo-wide.png", B / "backgrounds" / "client" / "8750.png")
        print("copied to arcade/logo.png and backgrounds/client/8750.png")


if __name__ == "__main__":
    main()
