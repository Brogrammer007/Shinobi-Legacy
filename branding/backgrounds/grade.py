"""Color-grade existing backgrounds to the Night & Gold palette with headless Chrome.

Each source image is rendered at its original size with a moonlit grade:
darkened, cooled toward indigo, plus a warm gold lantern glow and vignette.
Usage: python -I grade.py   (reads src/, writes graded/)
"""
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, OUT, TMP = HERE / "src", HERE / "graded", HERE / "_tmp"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# id -> (strength 0..1, glow position)
JOBS = {
    "2.jpg": (0.55, "50% 35%"),      # village terrain: dusk, lighter grade
    "3093.jpg": (0.75, "50% 15%"),   # shop
    "3024.jpg": (0.75, "50% 10%"),   # blacksmith / materials
    "2344.png": (0.75, "50% 12%"),   # pet villa
    "2601.jpg": (0.75, "50% 10%"),   # reset talent
    "6938.jpg": (0.70, "30% 20%"),   # academy
    "7583.jpg": (0.65, "50% 25%"),   # wall of fame
    "7880.jpg": (0.60, "50% 40%"),   # pvp parchment
    "1501.jpg": (0.50, "50% 50%"),   # daily stamp paper
}


def size(p):
    b = p.read_bytes()
    if b[:4] == b"\x89PNG":
        return struct.unpack(">II", b[16:24])
    i = 2
    while i < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    raise ValueError(p)


def main():
    OUT.mkdir(exist_ok=True)
    TMP.mkdir(exist_ok=True)
    for name, (k, glow) in JOBS.items():
        src = SRC / name
        w, h = size(src)
        html = TMP / (name + ".html")
        html.write_text(f"""<!doctype html><html><body style="margin:0;width:{w}px;height:{h}px;overflow:hidden;background:#000">
<div style="position:relative;width:{w}px;height:{h}px">
<img src="{src.as_uri()}" style="position:absolute;inset:0;width:100%;height:100%;filter:brightness({1 - 0.38 * k:.2f}) saturate({1 - 0.15 * k:.2f}) contrast(1.05)">
<div style="position:absolute;inset:0;background:linear-gradient(180deg,#1b1d52,#2a1747);mix-blend-mode:multiply;opacity:{0.55 * k:.2f}"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,#3b3f9e,#5b2d86);mix-blend-mode:color;opacity:{0.28 * k:.2f}"></div>
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at {glow},rgba(255,196,92,.55),rgba(255,196,92,0) 45%);mix-blend-mode:screen;opacity:{0.75 * k:.2f}"></div>
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 50%,transparent 55%,rgba(5,6,20,.6));opacity:{k:.2f}"></div>
</div></body></html>""", encoding="utf-8")
        out = OUT / (Path(name).stem + ".png")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={TMP / 'chrome'}", "--allow-file-access-from-files",
                        f"--window-size={w},{h}", f"--screenshot={out}", html.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=120)
        print(name, w, h, "->", out.name, out.exists())


if __name__ == "__main__":
    main()
