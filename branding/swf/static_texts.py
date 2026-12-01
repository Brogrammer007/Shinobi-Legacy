"""Rename original names inside static texts of a SWF: system/rank terms
(e.g. the village labels "Senjutsu" and "Hunting House", plan item D6), the
names map (characters, enemies, items) and the original game title.
Terms come from branding/names/terms.py.

ActionScript strings are handled by abc_strings.py; these texts live in the
timeline as DefineText (glyph indices) and DefineEditText (initialText). This
step works on FFDec XML:
  * DefineText: each text record is decoded through its font's code table,
    terms from branding/names/ui_terms.json are replaced, and the glyph entries
    are rebuilt from the font's advance table (the record's own letter-spacing
    is kept). The record stays centred on its old midpoint.
  * DefineEditText: the visible text of initialText is rewritten (html tags kept).
A single-record DefineText whose font lacks a needed glyph becomes a
DefineEditText with the same id, drawn with another embedded font of the SWF
that has every letter (outlines kept, text centred, shrunk to the old width if
needed). Otherwise it is left as it is and reported ("WARN"). DefineEditText
uses device/embedded fonts and is always rewritten.
--labels also renames the FrameLabel tags listed in terms.SPEAKERS (only for
SWFs whose labels are driven by game data, e.g. ConfrontingDeathDialogue).

Usage: python -I static_texts.py <in.xml> <out.xml> [--labels]
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "names"))
import terms as TERMS  # noqa: E402
LABELS = {"Senjutsu": "Spirit Arts", "Senjutsu Transition": "Spirit Arts Transition"}

FONT_RX = re.compile(r'^    <item type="DefineFont[23]Tag"[^>]*fontI[Dd]="(\d+)"')
TEXT_RX = re.compile(r'^    <item type="DefineText2?Tag"[^>]*characterI[Dd]="(\d+)"')
EDIT_RX = re.compile(r'^    <item type="DefineEditTextTag"')
NUM_RX = re.compile(r"<item>(-?\d+)</item>")
REC_RX = re.compile(r'<item type="TEXTRECORD"')
GLYPH_RX = re.compile(r'<item type="GLYPHENTRY" glyphAdvance="(-?\d+)" glyphIndex="(\d+)"/>')
ATTR = lambda name: re.compile(name + r'="(-?[\w.]+)"')


def read_fonts(src):
    fonts, cur, section = {}, None, None
    with open(src, encoding="utf-8") as f:
        for line in f:
            if line.startswith("    <item"):
                m = FONT_RX.match(line)
                cur = {"codes": [], "adv": []} if m else None
                if m:
                    nm = re.search(r'fontName="([^"]*)"', line)
                    cur["name"] = (nm.group(1) if nm else "").replace("\\u0000", "").strip()
                    fonts[int(m.group(1))] = cur
                section = None
                continue
            if cur is None:
                continue
            s = line.strip()
            if s.startswith("<codeTable"):
                section = "codes"
            elif s.startswith("<fontAdvanceTable"):
                section = "adv"
            elif s.startswith("</codeTable") or s.startswith("</fontAdvanceTable"):
                section = None
            elif section:
                m = NUM_RX.search(s)
                if m:
                    cur[section].append(int(m.group(1)))
    return fonts


def main(src, dst, labels=False):
    terms = TERMS.free_pairs()
    exact = TERMS.exact()
    rx = re.compile(r"(?<![A-Za-z_])(" + "|".join(sorted(map(re.escape, terms), key=len, reverse=True)) + r")(?![A-Za-z_])")

    def rename(s):
        st = s.strip()
        if st in LABELS:
            return s.replace(st, LABELS[st])
        if st and st in exact and st not in TERMS.GENERIC:
            return s.replace(st, exact[st])
        return rx.sub(lambda m: terms[m.group(1)], s)

    fonts = read_fonts(src)
    changed = []

    def fix_text(cid, lines):
        """lines: whole DefineText tag. Returns new lines (maybe unchanged)."""
        out, font, height, i = [], None, None, 0
        new_bounds = []
        while i < len(lines):
            line = lines[i]
            if not REC_RX.search(line):
                out.append(line); i += 1; continue
            # a record runs from its TEXTRECORD line to </glyphEntries>; its own
            # closing </item> is emitted by the outer loop
            rec = [line]; i += 1
            while rec[-1].strip() not in ("</glyphEntries>", "<glyphEntries/>"):
                rec.append(lines[i]); i += 1
            head = rec[0]
            if 'styleFlagsHasFont="true"' in head:
                font = int(ATTR("fontId").search(head).group(1))
                height = int(ATTR("textHeight").search(head).group(1))
            glyphs = [(int(a), int(g)) for a, g in (GLYPH_RX.search(l).groups() for l in rec if GLYPH_RX.search(l))]
            fd = fonts.get(font)
            if not glyphs or not fd or not fd["codes"]:
                out.extend(rec); continue
            text = "".join(chr(fd["codes"][g]) for _, g in glyphs)
            new = rename(text)
            if new == text:
                out.extend(rec); continue
            code_ix = {c: k for k, c in enumerate(fd["codes"])}
            missing = [ch for ch in new if ord(ch) not in code_ix]
            if missing and text.strip() in TERMS.GLYPH_FALLBACK:
                new = text.replace(text.strip(), TERMS.GLYPH_FALLBACK[text.strip()])
                missing = [ch for ch in new if ord(ch) not in code_ix]
            if missing:
                nrec = sum(1 for l in lines if REC_RX.search(l))
                color = re.search(r'<textColor type="RGBA?"[^>]*blue="(\d+)" green="(\d+)" red="(\d+)"', "".join(rec))
                conv = to_edit(cid, lines, new.strip(), height, color, sum(a for a, _ in glyphs)) if nrec == 1 else None
                if conv:
                    return conv
                changed.append(f"  WARN text {cid}: font {font} lacks {''.join(sorted(set(missing)))!r}, kept {text!r}")
                out.extend(rec); continue
            calc = lambda g: round(fd["adv"][g] * height / 20480) if fd["adv"] else 0
            delta = round(sum(a - calc(g) for a, g in glyphs) / len(glyphs))
            new_glyphs = [(calc(code_ix[ord(ch)]) + delta, code_ix[ord(ch)]) for ch in new]
            old_w = sum(a for a, _ in glyphs)
            new_w = sum(a for a, _ in new_glyphs)
            x0 = int(ATTR("xOffset").search(head).group(1)) if 'styleFlagsHasXOffset="true"' in head else None
            shift = (old_w - new_w) // 2
            if x0 is not None:
                head = re.sub(r'xOffset="-?\d+"', f'xOffset="{x0 + shift}"', head)
            elif shift:
                head = head.replace('styleFlagsHasXOffset="false"', 'styleFlagsHasXOffset="true"')
                head = re.sub(r'xOffset="-?\d+"', f'xOffset="{shift}"', head)
            new_bounds.append((x0 or 0) + shift)
            new_bounds.append((x0 or 0) + shift + new_w)
            indent = re.match(r"\s*", [l for l in rec if GLYPH_RX.search(l)][0]).group(0)
            body = [l for l in rec[1:] if not GLYPH_RX.search(l)]
            # body = [textColor?, <glyphEntries>, </glyphEntries>] -> insert glyphs before closing tag
            close = body.pop()
            out.append(head)
            out.extend(body)
            out.extend(f'{indent}<item type="GLYPHENTRY" glyphAdvance="{a}" glyphIndex="{g}"/>\n' for a, g in new_glyphs)
            out.append(close)
            changed.append(f"  text {cid}: {text!r} -> {new!r}")
        if new_bounds:
            for k, line in enumerate(out):
                if "<textBounds" in line:
                    xmin = int(ATTR("Xmin").search(line).group(1)); xmax = int(ATTR("Xmax").search(line).group(1))
                    xmin, xmax = min(xmin, min(new_bounds)), max(xmax, max(new_bounds))
                    line = re.sub(r'Xmin="-?\d+"', f'Xmin="{xmin}"', line)
                    out[k] = re.sub(r'Xmax="-?\d+"', f'Xmax="{xmax}"', line)
                    break
        return out

    def to_edit(cid, lines, new, height, color, old_w):
        """DefineText -> DefineEditText (same id) using an embedded font that has all letters."""
        head = lines[0]
        mtx = next((l for l in lines if "<textMatrix" in l), "")
        bnd = next((l for l in lines if "<textBounds" in l), "")
        if not mtx or not bnd or 'hasScale="true"' in mtx or 'hasRotate="true"' in mtx:
            return None
        usable = [(fid, f) for fid, f in fonts.items()
                  if f["codes"] and f["adv"] and all(ord(ch) in f["codes"] for ch in new)]
        if not usable:
            return None
        fid, fd = max(usable, key=lambda kv: len(kv[1]["codes"]))
        ix = {c: k for k, c in enumerate(fd["codes"])}
        est = sum(fd["adv"][ix[ord(ch)]] for ch in new) * height / 20480
        size = height if est <= old_w * 1.05 or est == 0 else max(int(height * old_w / est), int(height * 0.6))
        tx = int(ATTR("translateX").search(mtx).group(1)); ty = int(ATTR("translateY").search(mtx).group(1))
        b = {k: int(ATTR(k).search(bnd).group(1)) for k in ("Xmin", "Xmax", "Ymin", "Ymax")}
        cx = tx + (b["Xmin"] + b["Xmax"]) // 2
        w = int(max(b["Xmax"] - b["Xmin"], est * size / height) + 160)
        x0, x1 = cx - w // 2, cx + w // 2
        y0 = ty + b["Ymin"] - 80
        y1 = y0 + int(size * 1.25) + 80
        rgb = (int(color.group(3)), int(color.group(2)), int(color.group(1))) if color else (255, 255, 255)
        hexc = "#%02x%02x%02x" % rgb
        txt = (f'<p align="center"><font face="{fd["name"]}" size="{max(1, round(size / 20))}" color="{hexc}" '
               f'letterSpacing="0.00" kerning="0">{html.escape(new, quote=False)}</font></p>')
        enc = html.escape(txt, quote=True).replace("&#x27;", "&apos;")
        nb = max(abs(v) for v in (x0, x1, y0, y1)).bit_length() + 1
        ind = re.match(r"\s*", head).group(0)
        changed.append(f"  edit-from-text {cid}: -> {new!r} (font {fid} {fd['name']}, size {size})")
        return [
            f'{ind}<item type="DefineEditTextTag" align="2" autoSize="false" border="false" characterID="{cid}" '
            f'fontHeight="{size}" fontId="{fid}" forceWriteAsLong="true" hasFont="true" hasFontClass="false" '
            f'hasLayout="true" hasMaxLength="false" hasText="true" hasTextColor="true" html="true" indent="0" '
            f'initialText="{enc}" leading="0" leftMargin="0" maxLength="0" multiline="false" noSelect="true" '
            f'password="false" readOnly="true" rightMargin="0" useOutlines="true" variableName="" wasStatic="false" '
            f'wordWrap="false">\n',
            f'{ind}  <bounds type="RECT" Xmax="{x1}" Xmin="{x0}" Ymax="{y1}" Ymin="{y0}" nbits="{nb}"/>\n',
            f'{ind}  <textColor type="RGBA" alpha="255" blue="{rgb[2]}" green="{rgb[1]}" red="{rgb[0]}"/>\n',
            f'{ind}</item>\n',
        ]

    def fix_edit(line):
        m = re.search(r'initialText="([^"]*)"', line)
        if not m:
            return line
        raw = html.unescape(m.group(1))
        if "<" in raw:
            new = re.sub(r"(>|^)([^<]+)", lambda mm: mm.group(1) + rename(mm.group(2)), raw)
        else:
            new = "\r".join(rename(p) for p in raw.split("\r"))
        if new == raw:
            return line
        cid = (re.search(r'characterI[Dd]="(\d+)"', line) or [None, "?"])[1]
        changed.append(f"  edit {cid}: {re.sub('<[^>]+>', '', raw)[:40]!r} -> {re.sub('<[^>]+>', '', new)[:40]!r}")
        enc = html.escape(new, quote=True).replace("&#x27;", "&apos;").replace("\r", "&#13;").replace("\n", "&#10;")
        return line[:m.start(1)] + enc + line[m.end(1):]

    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8", newline="") as o:
        buf, cid = None, None
        for line in f:
            if buf is not None:
                buf.append(line)
                if line.startswith("    </item>"):
                    o.writelines(fix_text(cid, buf)); buf = None
                continue
            m = TEXT_RX.match(line)
            if m:
                buf, cid = [line], m.group(1)
                continue
            if EDIT_RX.match(line):
                line = fix_edit(line)
            elif labels and 'type="FrameLabelTag"' in line:
                m = re.search(r' name="([^"]*)"', line)
                old = html.unescape(m.group(1)) if m else None
                if old in TERMS.SPEAKERS:
                    new = TERMS.SPEAKERS[old]
                    line = line[:m.start(1)] + html.escape(new, quote=True) + line[m.end(1):]
                    changed.append(f"  label {old!r} -> {new!r}")
            o.write(line)
    print("\n".join(changed))
    print(f"static texts changed: {len(changed)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--labels" in sys.argv[3:])
