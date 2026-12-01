"""Weapon geometry from PNG alpha, used to fit new weapon art onto a base weapon.

The hand holds a weapon at its sprite origin. To make new art sit in the hand
exactly like the base weapon, both are measured the same way:

  tip    first opaque row (top of the blade)
  guard  where the narrow handle widens into the guard / blade: the row with the
         biggest width jump compared to the handle rows just below it
  axis   centre column of the handle right under the guard

The new art is then scaled so its blade (tip..guard) is as long as the base
blade, and moved so its guard sits on the base guard. A thick drawing therefore
keeps the base length, and the hand closes on the handle right under the guard.

Only the standard library is used (no PIL): 8-bit RGBA / RGB / grey PNGs.
"""
import struct
import zlib
from pathlib import Path


def alpha_rows(path: Path):
    """Return (width, height, rows) where rows[y][x] is alpha 0..255."""
    b = Path(path).read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n", path
    i, idat = 8, b""
    w = h = None
    ctype = depth = None
    while i < len(b):
        ln = struct.unpack(">I", b[i:i + 4])[0]
        typ = b[i + 4:i + 8]
        data = b[i + 8:i + 8 + ln]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data)
            assert depth == 8 and interlace == 0, f"unsupported PNG {path}"
        elif typ == b"IDAT":
            idat += data
        elif typ == b"IEND":
            break
        i += 12 + ln
    bpp = {6: 4, 2: 3, 0: 1, 4: 2}[ctype]
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev = [], bytearray(stride)
    p = 0
    for _ in range(h):
        f = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                c = prev[x - bpp] if x >= bpp else 0
                bb = prev[x]
                pa, pb, pc = abs(bb - c), abs(a - c), abs(a + bb - 2 * c)
                pr = a if pa <= pb and pa <= pc else (bb if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        prev = line
        if ctype == 6:
            rows.append(line[3::4])
        elif ctype == 4:
            rows.append(line[1::2])
        else:
            rows.append(bytearray([255]) * w)
    return w, h, rows


def measure(path: Path, thresh: int = 40):
    """Geometry in image pixels: dict(tip, guard, bottom, axis, width)."""
    w, h, rows = alpha_rows(path)
    spans = []
    for r in rows:
        xs = [x for x, a in enumerate(r) if a > thresh]
        spans.append((xs[0], xs[-1]) if xs else None)
    filled = [y for y, s in enumerate(spans) if s]
    tip, bottom = filled[0], filled[-1]
    width = [(s[1] - s[0] + 1) if s else 0 for s in spans]
    n = bottom - tip + 1
    look = max(4, n // 20)            # handle rows sampled under a candidate guard
    best, guard = -1.0, tip + int(n * 0.75)
    for y in range(tip + n // 8, bottom - look):
        below = [width[k] for k in range(y + 2, min(bottom, y + 2 + look)) if width[k] > 0]
        if len(below) < look * 0.8:
            continue                  # the ring / pommel end: nothing solid below
        handle = sorted(below)[len(below) // 2]
        jump = width[y] - handle
        if jump > best:
            best, guard = jump, y
    below = [spans[k] for k in range(guard + 2, min(bottom + 1, guard + 2 + look)) if spans[k]]
    axis = sum((s[0] + s[1]) / 2 for s in below) / len(below) if below else w / 2
    return {"tip": tip, "guard": guard, "bottom": bottom, "axis": axis, "width": w, "height": h}


def fit_box(base_png: Path, base_box, art_png: Path, zoom: float = 2.0, size: float = 1.0):
    """Box (x, y, w, h) in base sprite px for the whole art PNG.

    base_png is the base weapon rendered at `zoom` with its sprite bounds
    `base_box` = (x, y, w, h) (make_items.py render: zoom 2)."""
    bm = measure(base_png)
    am = measure(art_png)
    bx, by = base_box[0], base_box[1]
    g_y = by + bm["guard"] / zoom            # base guard, sprite px
    t_y = by + bm["tip"] / zoom
    g_x = bx + bm["axis"] / zoom
    blade = (g_y - t_y) * size
    s = blade / max(1, am["guard"] - am["tip"])
    w, h = am["width"] * s, am["height"] * s
    x0 = g_x - am["axis"] * s
    y0 = g_y - am["guard"] * s
    return (x0, y0, w, h), bm, am


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, measure(Path(p)))
