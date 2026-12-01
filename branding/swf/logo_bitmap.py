"""Render the Shinobi Legacy logo (branding/logo.png) into a transparent PNG of
an exact size, to replace original logo bitmaps inside SWFs.

The logo is scaled to fit and centred. Put the result where the build picks it
up, e.g. branding/backgrounds/panels/<Panel>_<bitmapId>.png for build_panels.py.

Usage: python -I branding/swf/logo_bitmap.py <width> <height> <out.png>
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

B = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(B / "events"))
from build_banners import find_browser  # noqa: E402


# the "SHINOBI LEGACY" lettering inside logo.png (900x460), without the emblem
TEXT_BOX = (220, 222, 682, 446)   # x0, y0, x1, y1


def main(w: int, h: int, out: Path) -> None:
    logo = (B / "logo.png").as_uri()
    if w / h > 1.6:
        # wide slots (like the original title logos): lettering only, filling the box
        x0, y0, x1, y1 = TEXT_BOX
        s = min(w / (x1 - x0), h / (y1 - y0))
        body = (f'<div style="width:{(x1 - x0) * s:.0f}px;height:{(y1 - y0) * s:.0f}px;'
                f'background:url({logo}) {-x0 * s:.1f}px {-y0 * s:.1f}px / {900 * s:.1f}px {460 * s:.1f}px no-repeat"></div>')
    else:
        body = f'<img src="{logo}" style="max-width:{w}px;max-height:{h}px">'
    page = f"""<!doctype html><html><head><style>
html, body {{ margin: 0; width: {w}px; height: {h}px; overflow: hidden; background: transparent; }}
body {{ display: flex; align-items: center; justify-content: center; }}
</style></head><body>{body}</body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "logo.html").write_text(page, encoding="utf-8")
        shot = tmp / "shot.png"
        subprocess.run([
            find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--default-background-color=00000000", f"--user-data-dir={tmp / 'profile'}",
            f"--window-size={w},{h}", "--force-device-scale-factor=1",
            f"--screenshot={shot}", (tmp / "logo.html").as_uri(),
        ], check=True, capture_output=True, timeout=60)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(shot, out)
    print("OK", out)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]))
