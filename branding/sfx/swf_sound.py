"""Read and replace the MP3 sounds inside a SWF (pure Python, no FFDec).

Two kinds of sound exist in the game's SWFs:
  * event sounds  - DefineSound (tag 14), played by StartSound
  * stream sounds - SoundStreamHead/SoundStreamHead2 (18/45) followed by one
    SoundStreamBlock (19) per frame, inside the main timeline or a DefineSprite
Only MP3 sounds are handled; empty stream heads (PCM, 0 samples) are skipped.

extract(path) -> list of sounds {key, kind, rate, stereo, samples, fps, mp3}
replace(path, out, {key: (mp3_bytes, rate, stereo, samples)}) rewrites the
sounds; stream blocks are re-chunked so every frame still has its block.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "swf"))
from abc_strings import load_swf, save_swf  # noqa: E402

RATES = [5512, 11025, 22050, 44100]


def rate_code(rate):
    return RATES.index(rate)


def iter_tags(data, i):
    """yield (code, header_start, body_start, body_end)"""
    while i < len(data):
        cl = struct.unpack_from("<H", data, i)[0]
        code, ln = cl >> 6, cl & 0x3F
        h = 2
        if ln == 0x3F:
            ln = struct.unpack_from("<I", data, i + 2)[0]
            h = 6
        yield code, i, i + h, i + h + ln
        i += h + ln
        if code == 0:
            return


def tag_bytes(code, body):
    if len(body) < 0x3F and code not in (19, 14):
        return struct.pack("<H", (code << 6) | len(body)) + body
    return struct.pack("<HI", (code << 6) | 0x3F, len(body)) + body


def mp3_frames(data):
    """split raw MP3 data into frames; returns list of (bytes, samples)"""
    out, i = [], 0
    br = {1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
          2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]}
    sr = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}
    while i + 4 <= len(data):
        if data[i] != 0xFF or data[i + 1] & 0xE0 != 0xE0:
            i += 1
            continue
        ver = (data[i + 1] >> 3) & 3
        if ver == 1:
            i += 1
            continue
        bri = data[i + 2] >> 4
        sri = (data[i + 2] >> 2) & 3
        if bri in (0, 15) or sri == 3:
            i += 1
            continue
        pad = (data[i + 2] >> 1) & 1
        kbps = br[1 if ver == 3 else 2][bri]
        rate = sr[ver][sri]
        if ver == 3:
            size, samples = 144000 * kbps // rate + pad, 1152
        else:
            size, samples = 72000 * kbps // rate + pad, 576
        out.append((data[i:i + size], samples))
        i += size
    return out


def _scan(data, start, prefix, fps, found):
    stream = None
    for code, hs, bs, be in iter_tags(data, start):
        body = data[bs:be]
        if code == 39:
            sid = struct.unpack_from("<H", body, 0)[0]
            _scan(body, 4, f"{prefix}s{sid}/", fps, found)
        elif code == 14:
            sid = struct.unpack_from("<H", body, 0)[0]
            fl = body[2]
            if fl >> 4 == 2:
                found.append({"key": f"{prefix}d{sid}", "kind": "event", "rate": RATES[(fl >> 2) & 3],
                              "stereo": fl & 1, "samples": struct.unpack_from("<I", body, 3)[0],
                              "fps": fps, "mp3": body[9:]})
        elif code in (18, 45):
            fl = body[1]
            spb = struct.unpack_from("<H", body, 2)[0]
            stream = None
            if fl >> 4 == 2 and spb:
                stream = {"key": f"{prefix}h{hs}", "kind": "stream", "rate": RATES[(fl >> 2) & 3],
                          "stereo": fl & 1, "samples": 0, "fps": fps, "mp3": b"", "blocks": 0, "spb": spb}
                found.append(stream)
        elif code == 19 and stream is not None:
            stream["blocks"] += 1
            if len(body) >= 4:
                stream["samples"] += struct.unpack_from("<H", body, 0)[0]
                stream["mp3"] += body[4:]


def header(path):
    version, body, sig = load_swf(str(path))
    nbits = body[0] >> 3
    rect = (5 + 4 * nbits + 7) // 8
    fps = body[rect + 1] + body[rect] / 256
    return version, body, rect + 4, fps


def extract(path):
    version, body, start, fps = header(path)
    found = []
    _scan(body, start, "", fps, found)
    return found


def _rewrite(data, start, prefix, fps, new):
    out = bytearray(data[:start])
    pending = None  # (frames list, spb) for the current stream
    for code, hs, bs, be in iter_tags(data, start):
        body = data[bs:be]
        if code == 39:
            sid = struct.unpack_from("<H", body, 0)[0]
            inner = _rewrite(body, 4, f"{prefix}s{sid}/", fps, new)
            out += tag_bytes(39, inner)
            continue
        if code == 14:
            sid = struct.unpack_from("<H", body, 0)[0]
            key = f"{prefix}d{sid}"
            if key in new:
                mp3, rate, stereo, samples = new[key]
                fl = (2 << 4) | (rate_code(rate) << 2) | (1 << 1) | stereo
                body = body[:2] + bytes([fl]) + struct.pack("<I", samples) + struct.pack("<h", 0) + mp3
                out += tag_bytes(14, body)
                continue
        if code in (18, 45):
            key = f"{prefix}h{hs}"
            pending = None
            if key in new:
                mp3, rate, stereo, samples = new[key]
                spb = max(1, round(rate / fps))
                fl = (2 << 4) | (rate_code(rate) << 2) | (1 << 1) | stereo
                body = bytes([body[0] & 0xF0 | (rate_code(rate) << 2) | (1 << 1) | stereo, fl]) + \
                    struct.pack("<H", spb) + struct.pack("<h", 0)
                pending = {"frames": mp3_frames(mp3), "spb": spb, "pos": 0, "emitted": 0, "k": 0}
                out += tag_bytes(code, body)
                continue
        if code == 19 and pending is not None:
            p = pending
            p["k"] += 1
            target = p["k"] * p["spb"]
            chunk, n = bytearray(), 0
            while p["pos"] < len(p["frames"]) and p["emitted"] + n < target:
                fb, fs = p["frames"][p["pos"]]
                chunk += fb
                n += fs
                p["pos"] += 1
            p["emitted"] += n
            out += tag_bytes(19, struct.pack("<H", n) + struct.pack("<h", 0) + bytes(chunk))
            continue
        out += data[hs:be]
    return bytes(out)


def replace(path, out_path, new):
    version, body, start, fps = header(path)
    result = _rewrite(body, start, "", fps, new)
    save_swf(str(out_path), version, result, b"CWS")
