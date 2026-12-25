"""Draws the logo as shapes, so no file needs a font: the Ethereum mark, the title and the line under it.

    pip install fonttools
    python3 logo.py <Sniglet-ExtraBold.ttf>

It writes docs/logo.svg (all of it), the two pictures of the review app (brand.svg, the mark and the title; mark.svg,
the mark alone) and assets/icon.svg (the mark on a dark square, for the stores).

The letters are drawn from Sniglet ExtraBold (SIL Open Font License 1.1), which is on Google Fonts."""
import os
import re
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

TITLE, UNDER = "Forkproof", "Building on Ethereum post PQAI"
FILL = [(0, "#ffff00"), (.2, "#f4fd03"), (.42, "#a6fd07"), (.66, "#3dfe0b"), (.8, "#14ff0c"), (1, "#14ff0c")]
BLUE, PINK, SHINE = "#0444f0", "#ff5fdc", "#ffffff"
GROUND = "#0c0f14"                         # the square behind the icon
SHIFT, STEPS = (6, 9), 6                   # how far the blue shadow falls, and in how many copies it is swept
BLUE_W, PINK_W = 9, 32                     # the two outlines around a shape
LEFT, WIDTH, HEIGHT = 312, 1330, 476       # where both lines start, how wide each is, and the height of the picture
BASE, UNDER_BASE = 268, 392                # the baselines of the two lines
TRACK, SPACE = 12, 60                      # between letters, and between words, at the title's size
SMALL = .56                                # the outlines, the shadow and the gaps of the line under the title
MARK = .8                                  # the size of the mark

# The mark: two soft pieces, and a drop that leaves the lower one along its own edge
ROUND = 40
UPPER = "M160 30Q232 122 278 226Q226 270 160 300Q94 270 42 226Q88 122 160 30Z"
LOWER = "M42 304Q96 348 160 376Q224 348 278 304Q234 378 160 452Q86 378 42 304Z"
DROP = "M125.4 442.1Q151 469 151 492Q151 504 146 515C144.7 517.3 144 520 144 522.8C144 531.6 151.2 538.8 160 538.8C168.8 538.8 176 531.6 176 522.8C176 520 175.3 517.3 174 515Q169 504 169 492Q169 469 194.6 442.1Z"
FACETS = "M160 12L160 174L24 226M160 174L296 226M160 174L160 318"
MARK_SHINE = "M75 178Q98 136 127 97M83 347Q99 370 118 391"

# The white shine of each letter, in hundredths of the font's units
GLOSS = {
    "B": "M1.15 4.2Q1.35 5.9 2.3 6.4", "u": "M1.02 2.9Q1.02 4.1 1.5 4.6M4.5 3.5Q4.5 4.2 4.85 4.55",
    "i": "M1.12 2.4Q1.1 3.9 1.55 4.5M1.35 6.5Q1.4 6.95 1.75 7.05", "l": "M1.08 2.4Q.98 5.6 1.5 6.8",
    "d": "M1.1 2.4Q1.2 3.8 2.3 4.3M4.65 5.7Q4.65 6.6 5.05 6.95", "n": "M1.02 2.3Q.97 4.0 1.5 4.6",
    "g": "M1.1 2.3Q1.2 4.0 2.3 4.5M2.2 -1.75Q2.9 -2.05 3.8 -1.85", "o": "M.95 2.5Q1.1 3.9 2.1 4.45",
    "E": "M1.12 4.2Q1.17 6.0 2.2 6.4", "t": "M2.55 6.2Q2.55 6.75 2.95 6.95M.8 4.45Q.85 5.0 1.4 5.2",
    "h": "M1.08 2.4Q.98 5.6 1.5 6.8", "e": "M1.05 2.6Q1.2 4.1 2.2 4.6", "r": "M.97 2.4Q.92 4.2 1.4 4.75",
    "m": "M1.12 2.3Q1.12 4.0 1.9 4.6", "p": "M1.07 1.5Q1.25 3.9 2.5 4.6", "s": "M1.15 3.7Q1.45 4.5 2.5 4.7",
    "P": "M1.27 3.6Q1.37 5.9 2.5 6.45", "Q": "M1.32 3.4Q1.52 5.6 2.9 6.25", "A": "M1.25 2.6Q1.65 4.9 2.6 6.0",
    "I": "M1.12 2.4Q1.02 5.2 1.6 6.2", "F": "M1.05 4.2Q1.1 6.1 2.15 6.5", "k": "M1.08 2.4Q.98 5.6 1.5 6.8",
    "f": "M2.2 5.3Q2.25 6.35 3.0 6.75",
}


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def moved(path, move):
    """A path with every point put through `move`."""
    return re.sub(r"(-?[\d.]+)[ ,](-?[\d.]+)", lambda m: "{} {}".format(*map(num, move(float(m[1]), float(m[2])))), path)


def words(font, text, x, y, size, k=1):
    """One line: its letters, their shine, and where it ends. `k` is the size of the gaps."""
    glyphs, names, em, body, shine = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm, "", ""
    for ch in text:
        if ch == " ":
            x += SPACE * k
            continue
        glyph, pen = glyphs[names[ord(ch)]], SVGPathPen(glyphs, ntos=num)
        glyph.draw(TransformPen(pen, (em, 0, 0, -em, x, y)))
        body += pen.getCommands()
        shine += moved(GLOSS[ch], lambda a, b, x=x: (x + a * 100 * em, y - b * 100 * em))
        x += glyph.width * em + TRACK * k
    return body, shine, x - TRACK * k


def gradient(name, top, bottom):
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in FILL)
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="0" y1="{num(top)}" x2="0" '
            f'y2="{num(bottom)}">{stops}</linearGradient>')


def draw(font, lines, ground=False):
    """The picture with the mark and these lines of text; `ground` puts it on the dark square of an icon."""
    mark = lambda x, y: (x * MARK, y * MARK)
    # id, path, its own stroke, its gradient, the size of its outlines
    shapes = [("a", moved(UPPER + LOWER, mark), ROUND * MARK, "m", 1), ("b", moved(DROP, mark), 4, "m", 1)]
    defs, shines, right = gradient("m", 30 * MARK, 445 * MARK), [], 234
    for i, (text, y, k) in enumerate(lines):
        size = 100
        for _ in range(30):                    # the size at which this line is as wide as the other
            size *= WIDTH / words(font, text, 0, 0, size, k)[2]
        body, shine, end = words(font, text, LEFT, y, size, k)
        shapes.append((f"t{i}", body, 0, f"g{i}", k))
        defs += gradient(f"g{i}", y - size * .74, y + size * .04)
        shines.append((shine, 15 if k == 1 else 5.5))
        right = max(right, end)
    defs += "".join(f'<path id="{s[0]}" d="{s[1]}"/>' for s in shapes)
    layers = ""
    for colour, width in ((PINK, PINK_W), (BLUE, BLUE_W)):
        for s in range(STEPS):
            for k in dict.fromkeys(x[4] for x in shapes):
                dx, dy = (num(v * k * s / (STEPS - 1)) for v in SHIFT)
                layers += f'<g fill="{colour}" stroke="{colour}" transform="translate({dx} {dy})">' + "".join(
                    f'<use href="#{i}" stroke-width="{num(own + width * k)}"/>' for i, _, own, _, size in shapes if size == k) + "</g>"
    layers += "".join(f'<use href="#{i}" fill="url(#{g})"' + (f' stroke="url(#{g})" stroke-width="{num(own)}"' if own else "")
                      + "/>" for i, _, own, g, _ in shapes)
    layers = (f'<g stroke-linejoin="round" stroke-linecap="round">{layers}'
              f'<path d="{moved(FACETS, mark)}" fill="none" stroke="{BLUE}" stroke-width="6"/>'
              f'<g fill="none" stroke="{SHINE}"><path d="{moved(MARK_SHINE, mark)}" stroke-width="14"/>'
              + "".join(f'<path d="{d}" stroke-width="{w}"/>' for d, w in shines) + "</g></g>")
    box, size = f"0 -12 {num(right + 28)} {HEIGHT}", ""
    if ground:                                 # a square with the mark in its middle
        box, size = "0 0 512 512", ' width="512" height="512"'
        layers = f'<rect width="512" height="512" fill="{GROUND}"/><g transform="translate(256 256) scale(.93) translate(-131 -226)">{layers}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}"{size} role="img" '
            f'aria-label="{": ".join(x[0] for x in lines) or TITLE}"><defs>{defs}</defs>{layers}</svg>\n')


def main(font_path):
    font, top = TTFont(font_path), os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    title, under = (TITLE, BASE, 1), (UNDER, UNDER_BASE, SMALL)
    web = "skills/forkproof/app/web/"
    for out, lines, ground in (("docs/logo.svg", [title, under], False), (web + "brand.svg", [title], False),
                               (web + "mark.svg", [], False), ("assets/icon.svg", [], True)):
        svg = draw(font, lines, ground)
        with open(os.path.join(top, out), "w", encoding="utf-8") as f:
            f.write(svg)
        print(out, len(svg), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
