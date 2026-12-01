"""Shinobi Legacy token icon, drawn procedurally (no external art).

Violet coin, gold rim, gold four-point shuriken with a dark core, soft top-left
shine. Writes token.png (single coin) and token_pile.png (three coins) next to
this script. Pure Python (zlib PNG writer), 4x supersampled.

Usage: python -I branding/icons/token/make_token_icon.py
"""
import math
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SS = 4

OUTLINE = (24, 10, 40)
RIM_HI, RIM_LO = (255, 222, 120), (196, 128, 32)
FACE_HI, FACE_LO = (132, 78, 214), (52, 22, 102)
STAR_HI, STAR_LO = (255, 236, 150), (224, 150, 40)
CORE = (34, 14, 64)


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def star_inside(x, y, r_out, r_in, rot):
    """Point inside a 4-point star (polygon with 8 vertices) centred at 0,0."""
    pts = []
    for k in range(8):
        r = r_out if k % 2 == 0 else r_in
        a = rot + k * math.pi / 4
        pts.append((r * math.cos(a), r * math.sin(a)))
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def coin_pixel(dx, dy, R):
    """RGBA of one coin at offset (dx, dy) from its centre, radius R (or None)."""
    d = math.hypot(dx, dy)
    if d > R:
        return None
    if d > R * 0.92:
        return OUTLINE + (255,)
    shade = (-(dx + dy) / (R * 1.6)) * 0.5 + 0.5  # light from top-left
    if d > R * 0.74:
        c = lerp(RIM_LO, RIM_HI, shade)
        if R * 0.74 < d < R * 0.77:
            c = lerp(c, OUTLINE, 0.6)
        return c + (255,)
    c = lerp(FACE_LO, FACE_HI, shade * 0.9 + (1 - d / (R * 0.74)) * 0.25)
    sx, sy = dx / R, dy / R
    if math.hypot(sx, sy) < 0.12:
        return CORE + (255,)
    if star_inside(sx, sy, 0.62, 0.17, -math.pi / 4):
        c = lerp(STAR_LO, STAR_HI, shade + 0.15)
    elif star_inside(sx * 0.93, sy * 0.93, 0.62, 0.17, -math.pi / 4):
        c = OUTLINE  # thin dark border around the star
    # shine arc
    if -0.8 < sx < -0.1 and -0.8 < sy < -0.1 and 0.5 < math.hypot(sx + 0.05, sy + 0.05) < 0.62:
        c = lerp(c, (255, 255, 255), 0.45)
    return c + (255,)


def render(size, coins):
    big = size * SS
    acc = [[0, 0, 0, 0] for _ in range(size * size)]
    for y in range(big):
        for x in range(big):
            px = None
            for cx, cy, r in coins:  # later coins are drawn on top
                p = coin_pixel(x - cx * SS, y - cy * SS, r * SS)
                if p:
                    px = p
            if px:
                a = acc[(y // SS) * size + x // SS]
                a[0] += px[0]; a[1] += px[1]; a[2] += px[2]; a[3] += 255
    n = SS * SS
    out = []
    for r, g, b, a in acc:
        if a:
            k = a // 255
            out.append((r // k, g // k, b // k, a // n))
        else:
            out.append((0, 0, 0, 0))
    return out


def write_png(path, w, h, px):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(px[y * w + x])

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    s = 160
    write_png(HERE / "token.png", s, s, render(s, [(s / 2, s / 2, s / 2 - 1)]))
    write_png(HERE / "token_pile.png", s, s, render(s, [(52, 100, 46), (110, 100, 46), (80, 58, 50)]))
    print("token icons written")


if __name__ == "__main__":
    main()
