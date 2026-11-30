"""Rewrite visible strings inside a SWF's ActionScript 3 bytecode (DoABC tags).

The ABC string constant pool is referenced by index only, so strings can be
replaced with ones of any length; the DoABC tag is then re-emitted with its new
length. Only strings that contain whitespace or punctuation (sentences, labels)
are touched, so class/package/property identifiers stay intact; a short list
of single-word labels shown as they are (terms.DISPLAY_EXACT) is renamed too.
Terms come from branding/names/terms.py.

Usage:
    python -I abc_strings.py <in.swf> <out.swf> [names_map.json, ignored] [--dry]
"""
import re
import struct
import sys
import zlib
from pathlib import Path


def read_u30(b, i):
    r = 0
    shift = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7F) << shift
        if not x & 0x80 or shift >= 28:
            return r, i
        shift += 7


def write_u30(v):
    out = bytearray()
    while True:
        x = v & 0x7F
        v >>= 7
        if v:
            out.append(x | 0x80)
        else:
            out.append(x)
            return bytes(out)


def rewrite_abc(abc, fn):
    i = 4  # minor, major
    n, i = read_u30(abc, i)          # ints
    for _ in range(max(n - 1, 0)):
        _, i = read_u30(abc, i)
    n, i = read_u30(abc, i)          # uints
    for _ in range(max(n - 1, 0)):
        _, i = read_u30(abc, i)
    n, i = read_u30(abc, i)          # doubles
    i += 8 * max(n - 1, 0)
    start = i
    n, i = read_u30(abc, i)          # strings
    out = bytearray(write_u30(n))
    changed = 0
    for _ in range(max(n - 1, 0)):
        ln, i = read_u30(abc, i)
        s = abc[i:i + ln]
        i += ln
        try:
            t = s.decode("utf-8")
            nt = fn(t)
        except UnicodeDecodeError:
            nt = None
        if nt is not None and nt != t:
            s = nt.encode("utf-8")
            changed += 1
        out += write_u30(len(s)) + s
    return abc[:start] + bytes(out) + abc[i:], changed


def load_swf(path):
    b = open(path, "rb").read()
    sig = b[:3]
    if sig == b"FWS":
        body = b[8:]
    elif sig == b"CWS":
        body = zlib.decompress(b[8:])
    elif sig == b"ZWS":
        import lzma
        props = b[12:17]
        body = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[
            lzma._decode_filter_properties(lzma.FILTER_LZMA1, props)]).decompress(b[17:])
    else:
        raise SystemExit("not a SWF: " + path)
    return b[3], body, sig


def save_swf(path, version, body, sig=b"CWS"):
    total = 8 + len(body)
    head = struct.pack("<I", total)
    if sig == b"FWS":
        data = b"FWS" + bytes([version]) + head + body
    else:
        data = b"CWS" + bytes([version]) + head + zlib.compress(body, 9)
    open(path, "wb").write(data)


def process(body, fn):
    nbits = body[0] >> 3
    rect_len = (5 + 4 * nbits + 7) // 8
    i = rect_len + 4
    out = bytearray(body[:i])
    total = 0
    while i < len(body):
        code_len = struct.unpack_from("<H", body, i)[0]
        code, ln = code_len >> 6, code_len & 0x3F
        hdr = 2
        if ln == 0x3F:
            ln = struct.unpack_from("<I", body, i + 2)[0]
            hdr = 6
        data = body[i + hdr:i + hdr + ln]
        i += hdr + ln
        if code in (72, 82):
            if code == 82:
                flags = data[:4]
                z = data.index(b"\x00", 4)
                name = data[4:z + 1]
                abc, ch = rewrite_abc(data[z + 1:], fn)
                data = flags + name + abc
            else:
                data, ch = rewrite_abc(data, fn)
            total += ch
            out += struct.pack("<HI", (code << 6) | 0x3F, len(data)) + data
        else:
            out += body[i - hdr - ln:i]
        if code == 0:
            break
    out += body[i:]
    return bytes(out), total


def make_fn(map_path=None):
    # terms come from branding/names/terms.py (names map + ui terms + title);
    # map_path is kept for the old command line and ignored
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "names"))
    import terms
    exact = terms.exact()
    display = {s: exact.get(s.rstrip("."), s) + s[len(s.rstrip(".")):] for s in terms.DISPLAY_EXACT}
    sub = terms.text_sub()
    ident = re.compile(r"^[A-Za-z_$][\w$.:/]*$")
    url = re.compile(r"^(https?:|/|[\w.-]+\.(swf|bin|json|mp3|png|jpg)$)")

    def fn(s):
        if not s:
            return s
        if s in display:
            return display[s]
        if ident.match(s) or url.match(s):
            return s
        if s in exact:
            return exact[s]
        return sub(s)
    return fn


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, dst = args[:2]
    mp = args[2] if len(args) > 2 else None
    dry = "--dry" in sys.argv
    version, body, sig = load_swf(src)
    fn = make_fn(mp)
    if dry:
        seen = []
        def spy(s):
            r = fn(s)
            if r != s:
                seen.append((s, r))
            return r
        _, n = process(body, spy)
        for a, b in seen[:60]:
            print(repr(a[:90]), "->", repr(b[:90]))
        print("would change", n, "strings")
    else:
        new, n = process(body, fn)
        save_swf(dst, version, new, b"CWS")
        print("changed", n, "strings ->", dst)
