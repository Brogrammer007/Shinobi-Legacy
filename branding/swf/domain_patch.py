"""Replace the original game's domains in a SWF's ActionScript strings with the
Shinobi Legacy host, e.g. https://ns-assets.ninjasage.id/static/lib/x.bin ->
https://shinobi.legacy/static/lib/x.bin. All of those hosts were already routed
to the same local edge (browser host-resolver rules), so behaviour is unchanged;
only the original brand disappears from the client.

  ns-assets.ninjasage.id, www.ninjasage.id, ninjasage.id -> shinobi.legacy
  <other>.ninjasage.id (ws, ws-ldns, crew, clan)          -> <other>.shinobi.legacy

Idempotent. Usage: python -I domain_patch.py <in.swf> <out.swf>
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from abc_strings import load_swf, process, save_swf  # noqa: E402

HOST = "shinobi.legacy"
RX = re.compile(r"(?<![\w.-])((?:[\w-]+\.)*?)ninjasage\.id\b", re.I)


def fn(s):
    if "ninjasage.id" not in s.lower():
        return s

    def sub(m):
        prefix = m.group(1).lower()
        if prefix in ("", "www.", "ns-assets."):
            return HOST
        return prefix + HOST
    return RX.sub(sub, s)


def main(src, dst):
    version, body, sig = load_swf(src)
    seen = []

    def spy(s):
        r = fn(s)
        if r != s:
            seen.append((s, r))
        return r
    new, n = process(body, spy)
    save_swf(dst, version, new, b"CWS")
    for a, b in seen[:20]:
        print(f"  {a[:70]!r} -> {b[:70]!r}")
    print(f"domains changed: {n}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
