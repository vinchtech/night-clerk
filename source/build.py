"""Builds Night Clerk from Cormorant SC Bold: python source/build.py  ->  fonts/ and preview.html

1. Every letter is made taller and much narrower. Then its upright strokes get their width back, and its holes are drawn again.
2. Some letters get a second version: a very narrow O and a wider O that tilts, a B with a high waist, an A with a very low
   crossbar, an N the wrong way round, an E and an R with their crossbar moved. `calt` decides where they stand.
3. Letters are set so close that they nearly touch. Signs keep Cormorant's own spacing, made narrower."""
import base64
import html
import os
import unicodedata

import numpy as np
import uharfbuzz as hb
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from shapely import affinity, transform
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import polygonize, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = os.path.join(HERE, "cormorant", "CormorantSC-Bold.ttf")
FONTS = os.path.join(HERE, "..", "fonts")
NAME, FILE, VERSION = "Night Clerk", "NightClerk", "1.001"
AUTHORS = "The Night Clerk Authors"
COPYRIGHT = f"Copyright 2026 {AUTHORS}. Based on Cormorant: Copyright 2015 The Cormorant Project Authors (github.com/CatharsisFonts/Cormorant)"

TILT = 1.8                  # how far the second O of a double O tilts to the left, in degrees
TALL = 1.55                 # how much taller than Cormorant
WIDTH = .56                 # how much narrower than Cormorant
STEM, SMALL = 112, 103      # upright strokes of the capitals and of the small capitals
CLOSE = 20                  # space between two letters
SPACE = 145                 # space between two words
CAP, UPM = 1440, 2000       # height of the capitals in the finished font
K = CAP/(625*TALL)
FLOOR = 40                  # no sign comes closer to a letter than this

SLANTED = "WMNAKYVX"        # these need a little more room
ROOMY = {"W": .72, "Æ": .72, "Œ": .70, "ẞ": .70, "ß": .74, "þ": .62, "b": .62, "p": .62, "r": .62}
BAR = {"A": .5, "E": .52, "B": .54, "R": .52}          # where the crossbar sits, as a part of the height
# the second versions: width, height of the crossbar, mirrored, tilt
ODD = {"slit": ("O", .36, 0, 0, 0), "tilt": ("O", .66, 0, 1, TILT), "high": ("B", .60, .70, 0, 0), "low": ("A", .62, .17, 0, 0),
       "mirror": ("N", .60, 0, 1, 0), "up": ("E", .58, .68, 0, 0), "down": ("R", .60, .38, 0, 0)}
# the second versions have a character of their own too, for apps that ignore `calt`: capitals from U+E000, small capitals from U+E010
OWN = {0xE000+i+16*small: (c.lower() if small else c)+"."+v for i, (v, (c, *_)) in enumerate(ODD.items()) for small in (0, 1)}

CHARS = [chr(c) for c in [*range(0x20, 0x7f), *range(0xa0, 0x180), 0x218, 0x219, 0x21a, 0x21b, 0x1e9e, 0x2013, 0x2014, 0x2018, 0x2019, 0x201a, 0x201c,
         0x201d, 0x201e, 0x2020, 0x2021, 0x2022, 0x2026, 0x2030, 0x2039, 0x203a, 0x20ac, 0x2116, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x2260,
         0x2264, 0x2265, 0x2248, 0x221e] if c not in (0xad, 0xb5, 0x149, 0x17f)]
MIDDLE = {**dict.fromkeys("+=<>~×÷−±¬≠≤≥≈∞←↑→↓", (1.3, 440)), **dict.fromkeys("-–—", (1., 400)), **dict.fromkeys("·•", (1.05, 440)),
          **dict.fromkeys("«»‹›", (1.25, 400)), **dict.fromkeys("/\\|¦()[]{}", (1.38, 470)), "@": (1.35, 420), "©": (1.2, 484), "®": (1.2, 484)}
TOP = {**dict.fromkeys("'\"‘’“”*^`´¨¯°ªº¹²³™¸", 1.18)}
LOW = {**dict.fromkeys("_,‚„", 1.12)}
# signs: how much narrower
SIGN = {**dict.fromkeys(".:;,…·•‚„°", 1), **dict.fromkeys("'\"‘’“”*¨´`¯¸¹²³ªº", .8), **dict.fromkeys("-–—_", .72), **dict.fromkeys("+=<>~×÷−±¬≠≤≥≈^", .86), **dict.fromkeys("←→∞", .8),
        **dict.fromkeys("↑↓", .8), **dict.fromkeys("©®™", .8), **dict.fromkeys("()[]{}|¦!¡", .8), **dict.fromkeys("¼½¾", .85)}
RAISED = "ªº¹²³¼½¾"         # no letters, whatever Unicode says


def contours(font, name):
    c, ends, flags = font["glyf"][name].getCoordinates(font["glyf"])
    out, s = [], 0
    for e in ends:
        out.append((np.array(c[s:e+1], float), [int(f) & 1 for f in flags[s:e+1]]))
        s = e+1
    return out


def dense(p, f, n=24):
    """Points along one contour, close together."""
    q, t = [], np.linspace(0, 1, n+1)[1:, None]
    for i in range(len(p)):                                 # write down the on-curve points TrueType leaves out
        if not f[i] and not f[i-1]:
            q.append(((p[i]+p[i-1])/2, 1))
        q.append((p[i], f[i]))
    k = next(i for i, v in enumerate(q) if v[1])
    q, out, i = q[k:]+q[:k+1], [], 0
    while i < len(q)-1:
        if q[i+1][1]:
            out.append(q[i][0]+(q[i+1][0]-q[i][0])*t)
            i += 1
        else:
            out.append((1-t)**2*q[i][0]+2*t*(1-t)*q[i+1][0]+t*t*q[i+2][0])
            i += 2
    return np.vstack(out)


def filled(rings):
    """The shape a font renderer fills (nonzero winding)."""
    keep = []
    for q in polygonize(unary_union([LineString(np.vstack([r, r[:1]])) for r in rings])):
        p, wind = np.array(q.representative_point().coords[0]), 0
        for r in rings:
            a = np.arctan2(*(r-p).T[::-1])
            wind += round(np.sum((np.diff(np.append(a, a[0]))+np.pi) % (2*np.pi)-np.pi)/(2*np.pi))
        if wind:
            keep.append(q)
    return unary_union(keep)


def split(ch):
    """The letter without its accents, and its height in Cormorant."""
    d = unicodedata.normalize("NFD", ch)
    return d[0], len(d) > 1 or ch in "İ", 625 if d[0].isupper() or d[0].isdigit() else 468


def stretch(ch, cs):
    """New heights for every point, contour by contour. Gives back the letter, and its accents."""
    lo, hi = min(p[:, 1].min() for p in cs), max(p[:, 1].max() for p in cs)
    _, accented, h = split(ch)
    body, marks = [], []
    for p in cs:
        x, y, to = p[:, 0], p[:, 1].copy(), body
        a, b, w = y.min(), y.max(), np.ptp(x)
        if ch == "-":                                       # Cormorant's hyphen slopes; here it lies flat
            left, right = y[x < np.median(x)].mean(), y[x > np.median(x)].mean()
            y = y-(x-x.mean())*(right-left)/(x[x > np.median(x)].mean()-x[x < np.median(x)].mean())
        if ch in MIDDLE:
            s, mid = MIDDLE[ch]
            y = mid+(y-(lo+hi)/2)*s
        elif ch in TOP:
            y = 625*TALL-(625-y)*TOP[ch]
        elif ch in LOW:
            y = y*LOW[ch]
        elif ch == "#":
            y = (y-lo)*725/(hi-lo)
        elif ch in "Ľľ" and w < 150:
            y, to = h*TALL-(h-y)*1.18, marks
        elif accented and a > h*.93:                        # an accent on top
            y, to = h*TALL+(y-h)*1.2, marks
        elif accented and b < 30:                           # an accent below
            y, to = y*1.2, marks
        elif w < 150 and b-a < 150 and (ch in "Ŀŀ" or not ch.isalnum()):    # a dot
            y, to = y*1.05 if a < 25 else (a+b)/2*TALL+(y-(a+b)/2)*1.05, marks
        elif ch == ";":
            y, to = y*1.12, marks
        else:
            y = np.where(y > 0, y*TALL, y*1.2)
        to.append(np.column_stack([x, y]))
    return body, marks


def smooth(y, src, dst):
    """A bend without dents: a curve through the points that never turns back."""
    src, dst = np.array(src), np.array(dst)
    cut = np.diff(dst)/np.diff(src)
    m = np.array([1, *[min(1, 1.6*min(a, b)) for a, b in zip(cut, cut[1:])], 1])
    i = np.clip(np.searchsorted(src, y)-1, 0, len(cut)-1)
    w = np.diff(src)[i]
    t = (y-src[i])/w
    bent = (2*t**3-3*t*t+1)*dst[i]+(t**3-2*t*t+t)*w*m[i]+(3*t*t-2*t**3)*dst[i+1]+(t**3-t*t)*w*m[i+1]
    return np.where((y < src[1]) | (y > src[-2]), y, bent)  # the serifs stay where they are


def moved_bar(rings, c, to):
    """The crossbar goes up or down. In A it is a stroke of its own."""
    h = (625 if c.isupper() else 468)*TALL
    c = c.upper()
    if c == "A":
        legs = filled(rings[1:])
        x0, _, x1, _ = legs.bounds
        l, _, r, _ = legs.intersection(box(x0, (to+.045)*h, x1, (to+.05)*h)).bounds
        return unary_union([legs, box(l+30, to*h, r-30, (to+.045)*h)])
    at, d = BAR[c]*h, (.09 if c == "E" else .03)*h
    goal = min(max(to*h, .1*h+d), .9*h-d)
    src, dst = [-999, .06*h, at-d, at+d, .94*h, 1999], [-999, .06*h, goal-d, goal+d, .94*h, 1999]
    return filled([np.column_stack([r[:, 0], smooth(r[:, 1], src, dst)]) for r in rings])


def fitted(ring, b):
    q = Polygon(ring)
    x0, y0, x1, y1 = q.bounds
    return transform(q, lambda p: (p-(x0, y0))*((b[2]-b[0])/(x1-x0), (b[3]-b[1])/(y1-y0))+(b[0], b[1]))


def rounder(p, waves=5):
    """An evenly bending version of a round contour. Narrowing would turn small unevenness into corners."""
    q = np.vstack([p, p[:1]])
    l = np.append(0, np.cumsum(np.hypot(*np.diff(q, axis=0).T)))
    t = np.linspace(0, l[-1], 256, endpoint=False)
    f = np.fft.fft(np.interp(t, l, q[:, 0])+1j*np.interp(t, l, q[:, 1]))
    f[waves+1:-waves] = 0
    z = np.fft.ifft(f)
    return np.column_stack([z.real, z.imag])


def heavier(g, rx, ry):
    """More ink, mostly sideways. That makes holes pointed, so they are drawn again from the original shape."""
    fat = affinity.scale(affinity.scale(g, 1, rx/ry, origin=(0, 0)).buffer(rx, join_style="mitre", mitre_limit=1.6), 1, ry/rx, origin=(0, 0))
    if g.geom_type != "Polygon" or fat.geom_type != "Polygon" or len(fat.interiors) != len(g.interiors):
        return fat
    holes = [fitted(q, (b[0]+rx, b[1]+ry, b[2]-rx, b[3]-ry)) for q in g.interiors for b in [q.bounds]]
    return Polygon(fat.exterior).difference(unary_union(holes)) if holes else fat


def draw(ch, cs, odd=None):
    """One glyph as a shape, in the units of the finished font, starting at x = 0."""
    base = split(ch)[0]
    up = base.upper()
    body, marks = stretch(ch, [dense(p, f) for p, f in cs])
    _, w, bar, mirrored, tilt = ODD[odd] if odd else (0, .58 if up in "BRP" else WIDTH, 0, 0, 0)
    letter = ch.isalnum() and ch not in RAISED
    x0, x1 = min(p[:, 0].min() for p in body or marks), max(p[:, 0].max() for p in body or marks)
    parts = []
    if letter:
        old, new = (112, STEM) if base.isupper() or ch.isdigit() else (98, SMALL)
        w = w if odd else ROOMY.get(base, ROOMY.get(up, w)) if base in ROOMY or up in "WÆŒ" else w
        if up in SLANTED:
            w, new = w if up == "W" else w*1.12, new*.86
        rx, ry = max((new-old*w)/2, 1), 2
    else:
        w = SIGN.get(ch, .66)
        rx, ry = max(40*(1-w)/2, .6), .6
    if up == "O" and ch not in "ØøŒœ" or ch == "0":
        body = [rounder(p*[1, 1/TALL])*[1, TALL] for p in body]
    if body:
        g = moved_bar(body, base, bar) if bar else filled(body)
        mid = (x0+x1)/2
        g = affinity.scale(g, -w if mirrored else w, 1, origin=(mid, 0))
        thick = heavier(g, rx, ry)
        if up == "O" and ch not in "Øø" or ch == "0":       # its outside stays round too
            thick = fitted(g.exterior, thick.bounds).difference(unary_union([Polygon(q) for q in thick.interiors]))
        if tilt:
            thick = affinity.rotate(thick, tilt)
        parts.append(thick)
    else:
        mid, w = 0, SIGN.get(ch, 1)
    sets = []                                               # a ring is two contours, so contours that overlap stay together
    for p in marks:
        b = box(*p.min(0), *p.max(0))
        near = next((v for v in sets if v[0].intersects(b)), None)
        if near:
            near[0], near[1] = near[0].union(b), near[1]+[p]
        else:
            sets.append([b, [p]])
    for b, ps in sets:
        c, dot = (b.bounds[0]+b.bounds[2])/2, b.bounds[2]-b.bounds[0] < 150 and not letter
        q = filled([np.column_stack([mid+(c-mid)*(w if body or len(sets) == 1 else 1)+(p[:, 0]-c)*(1 if dot else .8 if len(ps) > 1 else .74), p[:, 1]]) for p in ps])
        parts.append(q if dot else heavier(q, 2 if len(ps) > 1 else 5, 1.5))
    g = affinity.scale(unary_union(parts), K, K, origin=(0, 0))
    return affinity.translate(g, -g.bounds[0], 0)


def curves(ring, tol=0.7):
    """Turns a row of points back into lines and curves."""
    p = np.array(ring.coords)[:-1]
    p = p[np.hypot(*(p-np.roll(p, 1, 0)).T) > .05]
    d = np.roll(p, -1, 0)-p
    a = np.arctan2(d[:, 1], d[:, 0])
    turn = np.abs((a-np.roll(a, 1)+np.pi) % (2*np.pi)-np.pi)
    corner = turn > .30
    if not corner.any():                                    # a round shape: start at its top
        corner[np.argmax(p[:, 1])] = True
        round_ = True
    else:
        round_ = False
    k = int(np.argmax(corner))
    p, corner = np.roll(p, -k, 0), np.roll(corner, -k)
    p, corner = np.vstack([p, p[:1]]), np.append(corner, True)
    out, t = [], np.linspace(0, 1, 25)[:, None]

    def way(i, j):
        v = p[j]-p[i]
        return v/max(np.hypot(*v), 1e-9)

    def fit(i, j, u, v):
        a, b = p[i], p[j]
        q, c = p[i:j+1], b-a
        n = np.hypot(*c)
        if j-i < 2 or n > 0 and min(u@c, v@c) > .9998*n and np.abs(np.cross(np.append(c/n, 0), np.column_stack([q-a, np.zeros(len(q))]))[:, 2]).max() < tol:
            out.append((b, 1))
            return
        x = u[0]*v[1]-u[1]*v[0]
        if abs(x) > .02:
            s, r = (c[0]*v[1]-c[1]*v[0])/x, (u[0]*c[1]-u[1]*c[0])/x
            if s > 0 and r > 0 and s < 3*n and r < 3*n:
                m = a+u*s
                z = (1-t)**2*a+2*t*(1-t)*m+t*t*b
                if LineString(z).hausdorff_distance(LineString(q)) < tol:
                    out.extend([(m, 0), (b, 1)])
                    return
        l = np.cumsum(np.hypot(*np.diff(q, axis=0).T))
        h = i+min(max(int(np.searchsorted(l, l[-1]/2))+1, 1), j-i-1)
        la, lb = np.hypot(*(p[h]-p[h-1])), np.hypot(*(p[h+1]-p[h]))
        w = way(h-1, h)*lb+way(h, h+1)*la                   # the direction of the curve in this point
        w = w/np.hypot(*w)
        fit(i, h, u, w)
        fit(h, j, w, v)
    at = np.flatnonzero(corner)
    for i, j in zip(at, at[1:]):
        u, v = way(i, i+1), way(j-1, j)
        if round_:
            u = v = np.array([np.sign(u[0]), 0.])
        fit(i, j, u, v)
    pts = []
    for q, on in out:
        q = np.round(q)
        if not pts or np.any(q != pts[-1][0]):
            pts.append((q, on))
    if len(pts) > 1 and np.all(pts[0][0] == pts[-1][0]):
        pts.pop(0)
    return pts


def glyph(g):
    pen = TTGlyphPen(None)
    for q in getattr(g, "geoms", [g]):
        q = orient(q, -1)                                   # TrueType contours run clockwise
        for ring in [q.exterior, *q.interiors]:
            if Polygon(ring).area < 60:
                continue
            c = curves(ring)
            while not c[0][1]:
                c = c[1:]+c[:1]
            pen.moveTo(tuple(map(int, c[0][0])))
            i = 1
            while i < len(c):
                if c[i][1]:
                    pen.lineTo(tuple(map(int, c[i][0])))
                    i += 1
                else:
                    pen.qCurveTo(tuple(map(int, c[i][0])), tuple(map(int, c[(i+1) % len(c)][0])))
                    i += 2
            pen.closePath()
    return pen.glyph()


STEP, ROWS = 24, np.arange(-500, 2400, 24)


def sides(g):
    """Left and right edge of a glyph at every height, looking a little up and down too."""
    l, r = np.full(len(ROWS), 1e5), np.full(len(ROWS), -1e5)
    if g is not None:
        p = np.vstack([np.array(r.segmentize(12).coords) for q in getattr(g, "geoms", [g]) for r in [q.exterior]])
        k = ((p[:, 1]+500)//STEP).astype(int)
        for d in (-1, 0, 1):
            np.minimum.at(l, k+d, p[:, 0])
            np.maximum.at(r, k+d, p[:, 0])
    return l, r


def main():
    src = TTFont(ORIGIN)
    cmap, order = src.getBestCmap(), set(src.getGlyphOrder())
    face = hb.Font(hb.Face(hb.Blob.from_file_path(ORIGIN)))
    glyphs, adv, chars, ink, of = {}, {}, {}, {}, {}

    def add(name, ch, g, left, right):
        g = affinity.translate(g, left, 0)
        glyphs[name], ink[name], of[name], adv[name] = glyph(g), g, ch, round(g.bounds[2]+right)
    for ch in CHARS:
        n = cmap[ord(ch)]
        o = n+".lf" if n+".lf" in order else n
        chars[ch], of[n] = n, ch
        cs = contours(src, o) if src["glyf"][o].numberOfContours else []
        if not cs:
            glyphs[n], ink[n], adv[n] = TTGlyphPen(None).glyph(), None, round(SPACE*K)
        elif ch.isalnum() and ch not in RAISED:
            add(n, ch, draw(ch, cs), CLOSE*K/2, CLOSE*K/2)
            for v, (base, *_) in ODD.items():
                if split(ch)[0].upper() == base and (ch.upper() == base or base == "O") and ch not in "Øø":
                    add(f"{n}.{v}", ch, draw(ch, cs, v), CLOSE*K/2, CLOSE*K/2)
        else:
            x0, x1, w = min(p[:, 0].min() for p, _ in cs), max(p[:, 0].max() for p, _ in cs), src["hmtx"][o][0]
            add(n, ch, draw(ch, cs), max(x0*.75+8, 14)*K, max((w-x1)*.75+8, 14)*K)
    names = list(glyphs)

    # kerning: ask Cormorant, then keep every pair of letters apart
    def width(s):
        b = hb.Buffer()
        b.add_str(s)
        b.guess_segment_properties()
        hb.shape(face, b, {"kern": True, "lnum": True, "liga": False, "calt": False, "ccmp": False, "locl": False})
        return sum(p.x_advance for p in b.glyph_positions)
    one = {c: width(c) for c in CHARS}
    edge = {n: sides(ink[n]) for n in names}
    look = {}
    table = np.zeros((len(names), len(names)), int)
    tight = {n: of[n].isalnum() and of[n] not in RAISED for n in names}

    def plain(n):                                           # accented letters follow the letter without accent
        base, dot, v = n.partition(".")
        c = split(of[n])[0]
        return chars[c]+(dot+v if n != chars[of[n]] else "") if c in chars else n
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            ca, cb = of[a], of[b]
            if " " in (ca, cb):
                continue
            gap = np.min(edge[b][0]+adv[a]-edge[a][1])
            if tight[a] and tight[b]:                       # two letters: slide in until they nearly touch
                pa, pb = plain(a), plain(b)
                k = max(CLOSE*K-np.min(edge[pb][0]+adv[pa]-edge[pa][1]), -.30*min(adv[pa], adv[pb]))
                k = max(k, CLOSE*K-gap)                     # accents need their own room
            else:
                if (ca, cb) not in look:
                    look[ca, cb] = (width(ca+cb)-one[ca]-one[cb])*K*.7
                k = max(look[ca, cb], FLOOR-gap) if ca.isalnum() or cb.isalnum() else look[ca, cb]
                if ca+cb in ("()", "[]", "{}", "<>"):
                    k = max(k, 130-gap)
            table[i, j] = round(k/8)*8
    rows, cols = {}, {}
    for i, n in enumerate(names):
        rows.setdefault(tuple(table[i]), []).append(n)
        cols.setdefault(tuple(table[:, i]), []).append(n)
    fea = ["languagesystem DFLT dflt;", "languagesystem latn dflt;"]
    fea += [f"@L{i} = [{' '.join(v)}];" for i, v in enumerate(rows.values())]+[f"@R{i} = [{' '.join(v)}];" for i, v in enumerate(cols.values())]
    pairs = [f"  pos @L{i} @R{j} {table[names.index(l[0]), names.index(r[0])]};" for i, l in enumerate(rows.values()) for j, r in enumerate(cols.values())
             if table[names.index(l[0]), names.index(r[0])]]
    fea += ["feature kern {", *pairs, "} kern;"]

    # where the second versions stand. A word gets one or two; a double O counts as one.
    group = {"O": [n for n in names if n+".slit" in glyphs], **{c: [chars[c], chars[c.lower()]] for c in "ABNER"}}
    for v, (c, *_) in ODD.items():
        group["_"+v] = [n+"."+v for n in group[c]]
    group["ODD"] = [n for v in ("high", "low", "mirror", "up", "down") for n in group["_"+v]]
    group["CAN"] = [n for c in "ABNER" for n in group[c]]
    group["W"] = [n for n in names if of[n].isalpha() and of[n] not in RAISED or of[n] in "’'"]
    group["IO"] = [chars[c] for c in "IiOo"]
    group["I"], group["KLT"] = [chars["I"], chars["i"]], [chars[c] for c in "KLTklt"]
    fea += [f"@{k} = [{' '.join(v)}];" for k, v in group.items()]
    fea += [f"lookup {v} {{ sub @{c} by @_{v}; }} {v};" for v, (c, *_) in ODD.items()]
    far = range(23)
    fea += ["feature calt {",
            "  lookup first {",                              # one odd letter, chosen by its place in the word
            *["    ignore sub @ODD"+" @W"*n+" @CAN';" for n in far],
            "    sub @IO @N' lookup mirror;",                # in, on, session
            "    ignore sub @W @B'; sub @B' lookup high;",   # Blood, Build
            "    ignore sub @W @W @A'; sub @W @A' lookup low;",       # Take, Name
            "    ignore sub @W @W @R'; sub @W @R' lookup down; sub @R' lookup down @O;",   # Written, Room
            "  } first;",
            "  lookup pair { sub @_slit @O' lookup tilt; sub @O' lookup slit @O; } pair;",
            "  lookup second {",                             # and sometimes one more, but not next to a double O
            *[f"    ignore sub {m}"+" @W"*n+" @CAN';" for n in far for m in ("@_tilt", "@_up", "@_high")],
            *["    ignore sub @CAN'"+" @W"*n+" @_tilt;" for n in far],
            "    sub @I @B' lookup high;",                   # responsibility
            "    ignore sub @E' @W; sub @KLT @E' lookup up;",         # Take, Table
            "  } second;", "} calt;",
            "feature ss01 {", f"  sub @ODD by [{' '.join(n.rsplit('.', 1)[0] for n in group['ODD'])}];", "} ss01;"]

    fb = FontBuilder(UPM, isTTF=True)
    pen = TTGlyphPen(None)
    for r in ([(120, 0), (120, CAP), (680, CAP), (680, 0)], [(190, 70), (610, 70), (610, CAP-70), (190, CAP-70)]):
        pen.moveTo(r[0]); [pen.lineTo(q) for q in r[1:]]; pen.closePath()
    glyphs = {".notdef": pen.glyph(), **glyphs}
    adv[".notdef"] = 800
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap({**{ord(c): n for c, n in chars.items()}, **OWN})
    fb.setupGlyf(glyphs)
    gt = fb.font["glyf"]
    fb.setupHorizontalMetrics({n: (adv[n], getattr(gt[n], "xMin", 0) or 0) for n in glyphs})
    up, down = 1900, 500
    fb.setupHorizontalHeader(ascent=up, descent=-down)
    fb.setupNameTable(dict(
        copyright=COPYRIGHT, familyName=NAME, styleName="Regular", uniqueFontIdentifier=f"{VERSION};{FILE}-Regular", fullName=NAME,
        version=f"Version {VERSION}", psName=f"{FILE}-Regular", manufacturer=AUTHORS,
        designer=f"{AUTHORS}, after Cormorant by Christian Thalmann (Catharsis Fonts)",
        description="A tall, narrow hotel serif for headlines. A modified version of Cormorant SC Bold, made for the community around the Blood programming language and independent of the Blood project.",
        licenseDescription="This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        licenseInfoURL="https://openfontlicense.org"), mac=False)
    fb.setupOS2(version=4, sTypoAscender=up, sTypoDescender=-down, sTypoLineGap=0, usWinAscent=max(up, max(g.yMax for g in glyphs.values() if g.numberOfContours)),
                usWinDescent=max(down, -min(g.yMin for g in glyphs.values() if g.numberOfContours)), sCapHeight=CAP, sxHeight=round(468*TALL*K), usWeightClass=400, usWidthClass=2,
                fsSelection=0x40 | 0x80, fsType=0, achVendID="NONE", ulCodePageRange1=0x93, ulUnicodeRange1=0x7, ulUnicodeRange2=1 << 28)
    fb.setupPost(underlinePosition=-200, underlineThickness=70, keepGlyphNames=True)
    fb.setupHead(unitsPerEm=UPM, fontRevision=float(VERSION), created=3850000000, modified=3850000000, flags=0b1011)
    font = fb.font
    font.recalcTimestamp = False
    addOpenTypeFeaturesFromString(font, "\n".join(fea))
    os.makedirs(FONTS, exist_ok=True)
    font.save(os.path.join(FONTS, FILE+"-Regular.ttf"))
    font.flavor = "woff2"
    font.save(os.path.join(FONTS, FILE+"-Regular.woff2"))
    with open(os.path.join(HERE, "preview.html")) as f, open(os.path.join(FONTS, FILE+"-Regular.woff2"), "rb") as w, open(os.path.join(HERE, "..", "preview.html"), "w") as o:
        every = "".join(f"<span>{html.escape(c)}</span>" for c in CHARS if c.strip())
        o.write(f.read().replace("FONT", base64.b64encode(w.read()).decode(), 1).replace("CHARS", every, 1))
    print(f"{len(chars)} characters, {len(glyphs)} glyphs, {len(rows)} x {len(cols)} kerning groups, {len(pairs)} kerning pairs")
    for f in sorted(os.listdir(FONTS)):
        print(f"  {os.path.getsize(os.path.join(FONTS, f))/1024:6.1f} KB  {f}")


if __name__ == "__main__":
    main()
