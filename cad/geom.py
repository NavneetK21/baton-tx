"""Shared geometry for the Baton TX manufacturing CAD.
Coordinates (mm): X right, Y up (Y=0 = top edge), Z out of the face (face Z=0, back Z=-33.5)."""
import math
import numpy as np
import shapely.geometry as sg
from svgpathtools import parse_path

PX = 3.59
BODY_D = ("M150 98C240 90 400 90 490 98C575 106 604 146 604 240C604 320 598 380 566 408C552 420 530 424 500 424"
          "L392 422Q362 420 338 414Q320 411 302 414Q278 420 248 422L140 424C110 424 88 420 74 408C42 380 36 320 36 240C36 146 65 106 150 98Z")
TOP_PX = 92.0
WALL = 2.0
FRONT_Z, BACK_Z = 0.0, -34.5            # rev G: +1 mm at the back for the board-mounted 18650 holder
FRONT_IN, BACK_IN = FRONT_Z - WALL, BACK_Z + WALL
Z_SPLIT = -16.75
DRAFT = math.tan(math.radians(1.0))
N_PTS = 256


def px2mm(x, y):
    return ((x - 320.0) / PX, -(y - TOP_PX) / PX)


def _outline():
    p = parse_path(BODY_D)
    pts = []
    for seg in p:
        for t in np.linspace(0, 1, 60, endpoint=False):
            z = seg.point(t)
            pts.append(px2mm(z.real, z.imag))
    return sg.Polygon(pts).buffer(0)


# ---- wing shoulders (rev E): a low valley in the middle for antenna / jack / USB, then each shoulder rises
# at WING_ANG to a crest and drops at WING_TIP to the side. Controls sit on the ramps, stepping up toward the tips.
# Pure XY change: still one Z pull per shell, all ramp openings are notches open to the split.
WING_X0, WING_ANG, WING_X1, WING_TIP, WING_R = 20.0, 10.0, 66.0, 55.0, 4.0


def _top_y(poly, x):
    inter = poly.exterior.intersection(sg.LineString([(x, 30), (x, -60)]))
    return max(g.y for g in getattr(inter, "geoms", [inter]))


def _wings(base):
    y0 = _top_y(base, WING_X0)
    xs = base.bounds[2]
    pts = np.array(base.exterior.coords)
    ys = float(pts[np.argmax(pts[:, 0]), 1])
    y1 = y0 + (WING_X1 - WING_X0) * math.tan(math.radians(WING_ANG))
    yc = y1 - (xs - WING_X1) * math.tan(math.radians(WING_TIP))
    p = base
    for s in (1, -1):
        keep = sg.Polygon([(s * WING_X0, y0), (s * WING_X1, y1), (s * xs, yc), (s * xs, ys), (s * WING_X0, ys)])
        p = p.difference(sg.box(min(s * WING_X0, s * 200), ys, max(s * WING_X0, s * 200), 200)).union(keep)
    p = p.buffer(0)
    r = WING_R
    p = p.buffer(r, join_style=1, resolution=32).buffer(-r, join_style=1, resolution=32)      # round the valley
    p = p.buffer(-r, join_style=1, resolution=32).buffer(r, join_style=1, resolution=32)      # round crest + tip
    return p, y0, y1, xs


OUTLINE, WING_Y0, WING_Y1, WING_XS = _wings(_outline())
WING_DIR = (math.cos(math.radians(WING_ANG)), math.sin(math.radians(WING_ANG)))


TIP_DIR = (math.cos(math.radians(WING_TIP)), -math.sin(math.radians(WING_TIP)))
TIP_LEN = (WING_XS - WING_X1) / TIP_DIR[0]                       # crest corner to side corner, before rounding
TIP_MID = 0.5 * (WING_R * math.tan(math.radians((WING_ANG + WING_TIP) / 2)) + TIP_LEN - WING_R * math.tan(math.radians((90 - WING_TIP) / 2)))


def tip_pt(side, t):
    """point on the outer wingtip face (the 55 deg face), t mm down from the crest corner"""
    return (side * (WING_X1 + t * TIP_DIR[0]), WING_Y1 + t * TIP_DIR[1])


def ramp_pt(side, u):
    """point on the outer ramp surface, u mm up the ramp from its foot (|x| = WING_X0)"""
    return (side * (WING_X0 + u * WING_DIR[0]), WING_Y0 + u * WING_DIR[1])


def off(d):
    return OUTLINE.buffer(-d, join_style=1, resolution=32) if d > 0 else OUTLINE


def resample(poly, n=N_PTS):
    ring = poly.exterior
    coords = np.array(ring.coords)[:-1]
    if not sg.LinearRing(coords).is_ccw:
        coords = coords[::-1]
    top = coords[:, 1] > coords[:, 1].mean()
    i0 = int(np.argmin(np.where(top, np.abs(coords[:, 0]), 1e9)))       # start at top centre (the valley), every section
    coords = np.vstack([coords[i0:], coords[:i0], coords[i0:i0 + 1]])
    ls = sg.LineString(coords)
    L = ls.length
    return [ls.interpolate(L * k / n).coords[0] for k in range(n)]


def ring_pts(poly):
    c = np.array(poly.exterior.coords)[:-1]
    return [tuple(p) for p in c]


def draft_front(z):          # extra inset of a front-shell wall at height z (walls lean in toward the face)
    return DRAFT * max(0.0, z - Z_SPLIT)


def draft_back(z):
    return DRAFT * max(0.0, Z_SPLIT - z)


def perim_frame(x, y, d=0.0):
    """Nearest point on the outline offset d to (x, y); returns point, unit tangent, unit inward normal."""
    ring = off(d).exterior
    s = ring.project(sg.Point(x, y))
    p = np.array(ring.interpolate(s).coords[0])
    p2 = np.array(ring.interpolate((s + 0.5) % ring.length).coords[0])
    p1 = np.array(ring.interpolate((s - 0.5) % ring.length).coords[0])
    t = (p2 - p1); t /= np.linalg.norm(t)
    n = np.array([-t[1], t[0]])
    if not off(d + 1.0).contains(sg.Point(*(p + n * 1.0))):
        n = -n
    return p, t, n


def inner_top_y(x, d=WALL):
    inter = off(d).exterior.intersection(sg.LineString([(x, 20), (x, -60)]))
    return max(g.y for g in getattr(inter, "geoms", [inter]))


def inner_bottom_y(x, d=WALL):
    inter = off(d).exterior.intersection(sg.LineString([(x, -50), (x, -130)]))
    return min(g.y for g in getattr(inter, "geoms", [inter]))


def inner_side_x(y, d=WALL, side=1):
    inter = off(d).exterior.intersection(sg.LineString([(0, y), (side * 120, y)]))
    xs = [g.x for g in getattr(inter, "geoms", [inter])]
    return max(xs) if side > 0 else min(xs)


# ---- crowned side walls: a gentle barrel (R1) through the middle plus rounded shoulders (R2) toward the face and
# the back, widest at the split. Gives a hand-filling side and natural draft both ways from the parting line.
CROWN_R1, CROWN_R2, CROWN_H2 = 120.0, 18.0, 10.0
CROWN_DRAFT = math.tan(math.radians(0.5))


def crown(z):
    h = abs(z - Z_SPLIT)
    c = h * h / (2 * CROWN_R1) + CROWN_DRAFT * h
    if h > CROWN_H2:
        d = h - CROWN_H2
        c += CROWN_R2 - math.sqrt(CROWN_R2 ** 2 - d * d)
    return c
