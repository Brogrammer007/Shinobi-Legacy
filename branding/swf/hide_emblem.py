"""Hide every visible mark of the old premium "Emblem" (FFDec XML in -> XML out).

Premium accounts are gone, so emblem badges, "Buy/Get Emblem" buttons, "Emblem
User" labels and discount tags must not show anywhere. The word is reserved
for a future feature, so nothing is renamed: the marks are simply invisible.

  1. every placed instance whose name contains "emblem" (emblemMC, btn_emblem,
     emblemBtnleft, getEmblemBtn ...) is placed at scale 0, and so is every
     later timeline move of the same depth in that sprite. The objects still
     exist, so the ActionScript that refers to them keeps working; they are
     just drawn at zero size and cannot be clicked.
  2. edit texts that mention the emblem lose that sentence/bullet, or become
     empty when the whole text is about it.

Usage: python -I hide_emblem.py <in.xml> <out.xml>
"""
import html
import re
import sys

# "leftred" = the red burst behind the emblem discount tag (LimitedStore only)
NAME = re.compile(r'\bname="([^"]*emblem[^"]*|leftred)"', re.I)
DEPTH = re.compile(r'\bdepth="(\d+)"')
MATRIX = re.compile(r'<matrix [^>]*/>')
ZERO = ('<matrix type="MATRIX" hasRotate="false" hasScale="true" nRotateBits="0" nScaleBits="2" '
        'nTranslateBits="0" rotateSkew0="0.0" rotateSkew1="0.0" scaleX="0.0" scaleY="0.0" '
        'translateX="0" translateY="0"/>')
TEXT = re.compile(r'initialText="([^"]*)"')


def zero_matrix(lines, i):
    """Item at lines[i] is a PlaceObject start tag; give it a zero-scale matrix."""
    head = lines[i]
    keep = re.search(r'translateX="(-?\d+)" translateY="(-?\d+)"', lines[i + 1]) if i + 1 < len(lines) else None
    z = ZERO
    if keep:  # keep the position, only the size goes to zero
        z = z.replace('translateX="0" translateY="0"', keep.group(0)).replace(
            'nTranslateBits="0"', 'nTranslateBits="%d"' % (max(abs(int(keep.group(1))), abs(int(keep.group(2)))).bit_length() + 1))
    if 'placeFlagHasMatrix="true"' in head and i + 1 < len(lines) and MATRIX.search(lines[i + 1]):
        lines[i + 1] = MATRIX.sub(z, lines[i + 1])
    else:
        lines[i] = head.replace('placeFlagHasMatrix="false"', 'placeFlagHasMatrix="true"')
        indent = re.match(r"\s*", head).group(0) + "  "
        if head.rstrip().endswith("/>"):
            lines[i] = lines[i].rstrip()[:-2] + ">\n"
            lines.insert(i + 1, indent + z + "\n")
            lines.insert(i + 2, re.match(r"\s*", head).group(0) + "</item>\n")
        else:
            lines.insert(i + 1, indent + z + "\n")


def clean_text(raw):
    t = html.unescape(raw)
    if not re.search(r"emblem", re.sub(r"<[^>]+>", "", t), re.I):
        return None
    plain = re.sub(r"<[^>]+>", "", t)
    # bullet lists ("- a- b- Clan Leader Must Be Premium Emblem"): drop that bullet
    if plain.count("- ") >= 2:
        t2 = re.sub(r"-\s*[^-<]*emblem[^-<]*", "", t, flags=re.I)
    else:  # the text is about the emblem: empty it, keep the formatting tags
        t2 = re.sub(r">[^<>]*emblem[^<>]*<", "><", t, flags=re.I)
        if t2 == t:  # plain (non-html) text
            t2 = ""
    return html.escape(t2, quote=True)


def main(src, dst):
    lines = open(src, encoding="utf-8").readlines()
    hidden = set()
    n_place = n_text = 0
    i = 0
    while i < len(lines):
        ln = lines[i]
        if '<item type="DefineSpriteTag"' in ln or "</subTags>" in ln:
            hidden = set()
        elif '<item type="PlaceObject' in ln:
            d = DEPTH.search(ln)
            depth = d.group(1) if d else None
            if NAME.search(ln):
                hidden.add(depth)
                zero_matrix(lines, i)
                n_place += 1
            elif depth in hidden:
                if 'placeFlagHasCharacter="true"' in ln:
                    hidden.discard(depth)  # a different object replaced it
                elif 'placeFlagHasMatrix="true"' in ln:
                    zero_matrix(lines, i)
        elif '<item type="DefineEditTextTag"' in ln:
            m = TEXT.search(ln)
            if m:
                new = clean_text(m.group(1))
                if new is not None:
                    lines[i] = ln[:m.start(1)] + new + ln[m.end(1):]
                    n_text += 1
        i += 1
    open(dst, "w", encoding="utf-8").writelines(lines)
    print(f"emblem instances hidden: {n_place}, texts cleaned: {n_text}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
