"""Checks the finished files: python source/check.py"""
import os
import sys

import ots
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from build import AUTHORS, CHARS, FONTS, RAISED, contours, dense
from shapely.affinity import translate
from shapely.geometry import Polygon
from shapely.ops import unary_union

# what the letters turn into: ( = very narrow O, / = tilted O, b = high waist, a = low bar, n = mirrored, e and r = moved bar
SHOW = {"slit": "(", "tilt": "/", "high": "b", "low": "a", "mirror": "n", "up": "e", "down": "r"}
WORDS = {"BLOOD": "b.(/.", "Blood": "b.(/.", "Room 237": "r(/.....", "Written in Blood": ".r.......n.b.(/.", "Take responsibility": ".a.e......n..b.....",
         "TAKE RESPONSIBILITY": ".a.e......n..b.....", "NOTEBOOK": ".....(/.", "VOODOO": ".(/.(/", "OOO": "(/.", "LONDON": "..n...", "Tomorrow": "........", "Zoö": ".(/",
         "0.0.25": "......", "hello_world": "...........", "Main": ".a..", "Release": ".......", "Bob’s Build": "b.....b....", "coordinator": ".(/...n....", "Night Clerk": "..........."}
ok = True


def shape(font, s, **features):
    b = hb.Buffer()
    b.add_str(s)
    b.guess_segment_properties()
    hb.shape(font, b, features)
    return [(font.glyph_to_string(i.codepoint), i.cluster, p.x_advance) for i, p in zip(b.glyph_infos, b.glyph_positions)]


for f in sorted(os.listdir(FONTS)):
    p = os.path.join(FONTS, f)
    r = ots.sanitize(p, capture_output=True)
    t = TTFont(p)
    for tag in t.keys():
        t[tag] if tag != "GlyphOrder" else None              # every table must open
    miss = [c for c in CHARS if ord(c) not in t.getBestCmap()]
    credit = "Cormorant Project Authors" in str(t["name"].getName(0, 3, 1)) and AUTHORS in str(t["name"].getName(0, 3, 1))
    ok &= r.returncode == 0 and not miss and credit
    print(f"{f:28} OTS {'ok' if r.returncode == 0 else 'FAILED '+str(r.stderr)}, {len(t.getGlyphOrder())} glyphs, missing: {miss or 'none'}, credits: {credit}")

path = os.path.join(FONTS, "NightClerk-Regular.ttf")
font, t = hb.Font(hb.Face(hb.Blob.from_file_path(path))), TTFont(path)
for s, want in WORDS.items():
    def seen(**features):
        got = ["."]*len(s)
        for n, c, _ in shape(font, s, **features):
            if "." in n:
                got[c] = SHOW.get(n.split(".")[1], ".")
        return "".join(got)
    calm = "".join(c if c in "(/" else "." for c in want)
    good = seen() == want and seen(calt=False) == "."*len(s) and seen(ss01=True) == calm
    ok &= good
    print(f"{s:22} -> {seen():22} {'ok' if good else 'WRONG, expected '+want}")

for typed, pasted in {"BLOOD": "\ue002L\ue000\ue001D", "Blood": "\ue002l\ue010\ue011d"}.items():       # the words to copy, for apps without `calt`
    good = [g[::2] for g in shape(font, pasted)] == [g[::2] for g in shape(font, typed)] == [g[::2] for g in shape(font, pasted, calt=False)]
    ok &= good
    print(f"{typed} to copy {'ok' if good else 'WRONG'}")


def solid(name):
    return unary_union([Polygon(dense(p, f)).buffer(0) for p, f in contours(t, name)]).simplify(.5)      # half a unit of 2000: far fewer points, same distances


# every pair of letters and figures: how far apart are they, in any direction?
cmap, letters = t.getBestCmap(), [c for c in CHARS if c.isalnum() and c not in RAISED]
form = {c: solid(cmap[ord(c)]) for c in letters}
far = sorted((form[a].distance(translate(form[b], shape(font, a+b, calt=False)[0][2], 0)), a+b) for a in letters for b in letters)
ok &= far[0][0] > 12
print(f"{len(far)} pairs of letters, closest: {', '.join(f'{p} {d:.0f}' for d, p in far[:6])} (units of 2000)")
for s in ("BLOOD", "Blood", "room", "FOOD", "in", "Take", "Written", "Zoö"):      # and the second versions
    x, last, near = 0, None, 1e9
    for n, _, w in shape(font, s):
        g = translate(solid(n), x, 0)
        near, last, x = min(near, last.distance(g) if last else 1e9), g, x+w
    ok &= near > 12
    print(f"{s:22} closest letters {near:.0f}")
sys.exit(not ok)
