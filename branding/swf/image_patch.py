"""Patch original logos out of SWF bitmaps (posters, corner watermarks) and put
the Shinobi Legacy logo there. The result keeps the source size.

ops (JSON list), applied in order:
  {"op": "wood",  "rect": [x, y, w, h]}
      pixels in the rect that are not wood-coloured (letters, outlines) get the
      average wood colour of the rect (for logos painted on wooden boards)
  {"op": "shade", "rect": [x, y, w, h], "color": "#140a0c", "alpha": 0.95}
      soft-edged dark patch (hides a corner watermark on artwork)
  {"op": "board", "rect": [x, y, w, h]}
      repaint the rect row by row from the colours just left and right of it
      (a plain wooden board where a painted logo was)
  {"op": "clone", "rect": [x, y, w, h], "from": [dx, dy], "feather": 8}
      cover the rect with the image area shifted by (dx, dy), soft edges
      (removes text watermarks on photos)
  {"op": "logo",  "rect": [x, y, w, h], "alpha": 1, "text_only": false}
      the logo (branding/logo.png) fitted and centred in the rect

Usage: python -I branding/swf/image_patch.py <src.png|jpg> <out.png> '<ops json>'
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

B = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(B / "events"))
from build_banners import find_browser  # noqa: E402

TEXT_BOX = (220, 222, 682, 446)   # lettering inside logo.png (900x460)

JS = r"""
const ops = __OPS__;
const img = new Image(), logo = new Image();
let left = 2;
img.onload = logo.onload = () => { if (--left === 0) run(); };
img.src = "__SRC__"; logo.src = "__LOGO__";
function run() {
  const c = document.getElementById("c");
  c.width = img.naturalWidth; c.height = img.naturalHeight;
  const g = c.getContext("2d");
  g.drawImage(img, 0, 0);
  for (const o of ops) {
    const [x, y, w, h] = o.rect;
    if (o.op === "wood") {
      const d = g.getImageData(x, y, w, h), p = d.data;
      const isWood = (r, gg, b) => r > gg && gg >= b - 6 && r - b > 28 && r < 235 && r > 45;
      let n = 0, sr = 0, sg = 0, sb = 0;
      for (let i = 0; i < p.length; i += 4) if (isWood(p[i], p[i + 1], p[i + 2])) { n++; sr += p[i]; sg += p[i + 1]; sb += p[i + 2]; }
      if (!n) continue;
      const ar = sr / n, ag = sg / n, ab = sb / n, lim = (o.tolerance ?? 55) ** 2;
      // anything far from the board's average colour (letters, dark outlines) is repainted
      const far = (r, gg, b) => (r - ar) ** 2 + (gg - ag) ** 2 + (b - ab) ** 2 > lim;
      for (let i = 0; i < p.length; i += 4) {
        if (!isWood(p[i], p[i + 1], p[i + 2]) || far(p[i], p[i + 1], p[i + 2])) {
          const k = 0.92 + Math.random() * 0.12;
          p[i] = ar * k; p[i + 1] = ag * k; p[i + 2] = ab * k;
        }
      }
      g.putImageData(d, x, y);
    } else if (o.op === "board") {
      // repaint the rect row by row, blending the colours found just left and right of it
      const d = g.getImageData(x - 2, y, w + 4, h), p = d.data, W = w + 4;
      for (let row = 0; row < h; row++) {
        const L = (row * W) * 4, R = (row * W + W - 1) * 4;
        for (let col = 2; col < W - 2; col++) {
          const t = (col - 2) / (w - 1), k = 0.97 + Math.random() * 0.06, i = (row * W + col) * 4;
          for (let ch = 0; ch < 3; ch++) p[i + ch] = (p[L + ch] * (1 - t) + p[R + ch] * t) * k;
          p[i + 3] = 255;
        }
      }
      g.putImageData(d, x - 2, y);
    } else if (o.op === "clone") {
      const [dx, dy] = o.from, f = o.feather ?? 8;
      const tmp = document.createElement("canvas"); tmp.width = w; tmp.height = h;
      const t = tmp.getContext("2d");
      t.drawImage(c, x + dx, y + dy, w, h, 0, 0, w, h);
      // feathered alpha mask: opaque inside, fading over f px at the edges
      t.globalCompositeOperation = "destination-in";
      const m = document.createElement("canvas"); m.width = w; m.height = h;
      const mg = m.getContext("2d");
      const gx = mg.createLinearGradient(0, 0, w, 0);
      gx.addColorStop(0, "rgba(0,0,0,0)"); gx.addColorStop(Math.min(.5, f / w), "#000");
      gx.addColorStop(Math.max(.5, 1 - f / w), "#000"); gx.addColorStop(1, "rgba(0,0,0,0)");
      mg.fillStyle = gx; mg.fillRect(0, 0, w, h);
      mg.globalCompositeOperation = "destination-in";
      const gy = mg.createLinearGradient(0, 0, 0, h);
      gy.addColorStop(0, "rgba(0,0,0,0)"); gy.addColorStop(Math.min(.5, f / h), "#000");
      gy.addColorStop(Math.max(.5, 1 - f / h), "#000"); gy.addColorStop(1, "rgba(0,0,0,0)");
      mg.fillStyle = gy; mg.fillRect(0, 0, w, h);
      t.drawImage(m, 0, 0);
      g.drawImage(tmp, x, y);
    } else if (o.op === "shade") {
      const cx = x + w / 2, cy = y + h / 2, r = Math.max(w, h) / 2;
      const grd = g.createRadialGradient(cx, cy, r * (o.core ?? 0.35), cx, cy, r);
      grd.addColorStop(0, o.color || "#140a0c");
      grd.addColorStop(1, (o.color || "#140a0c") + "00");
      g.globalAlpha = o.alpha ?? 0.95;
      g.fillStyle = grd; g.fillRect(x - w * 0.15, y - h * 0.15, w * 1.3, h * 1.3);
      g.globalAlpha = 1;
    } else if (o.op === "logo") {
      let sx = 0, sy = 0, sw = logo.naturalWidth, sh = logo.naturalHeight;
      if (o.text_only) { [sx, sy] = [__TB__[0], __TB__[1]]; sw = __TB__[2] - sx; sh = __TB__[3] - sy; }
      const s = Math.min(w / sw, h / sh), dw = sw * s, dh = sh * s;
      g.globalAlpha = o.alpha ?? 1;
      g.drawImage(logo, sx, sy, sw, sh, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
      g.globalAlpha = 1;
    }
  }
  document.title = "done";
}
"""


def main(src: Path, out: Path, ops: list) -> None:
    js = (JS.replace("__OPS__", json.dumps(ops)).replace("__SRC__", src.resolve().as_uri())
          .replace("__LOGO__", (B / "logo.png").as_uri()).replace("__TB__", json.dumps(TEXT_BOX)))
    # size of the source: let the browser report it by laying the canvas out 1:1
    page = f'<!doctype html><html><body style="margin:0;background:transparent"><canvas id="c" style="display:block"></canvas><script>{js}</script></body></html>'
    w, h = image_size(src)
    with tempfile.TemporaryDirectory() as t:
        hp = Path(t) / "p.html"
        hp.write_text(page, encoding="utf-8")
        subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--default-background-color=00000000", "--allow-file-access-from-files",
                        f"--user-data-dir={t}/p", f"--window-size={w},{h}", "--force-device-scale-factor=1",
                        "--virtual-time-budget=4000", f"--screenshot={out.resolve()}", hp.as_uri()],
                       check=True, capture_output=True, timeout=90)
    print("OK", out, f"{w}x{h}")


def image_size(p: Path):
    import struct
    b = p.read_bytes()
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    i = 2
    while i < len(b):
        m, ln = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if m in (0xC0, 0xC1, 0xC2):
            hh, ww = struct.unpack(">HH", b[i + 5:i + 9])
            return ww, hh
        i += 2 + ln
    raise SystemExit("unknown image size: " + str(p))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3]))
