"""Shared geometry for the Baton TX manufacturing CAD.
Coordinates (mm): X right, Y up (Y=0 = top edge), Z out of the face (face Z=0, back Z=-34.5).
Rev J ("Pebble" design): flat front and flat back, R5 rounded edges, near-straight side walls (1 deg draft each way
from the split). Outline traced from the owner's concept drawing (156.6 mm class, Pocket-like)."""
import math
import numpy as np
import shapely.geometry as sg
from svgpathtools import parse_path

# concept drawing (front view) in its own pixels: 0.2677 mm/px, centre x 482.5, top edge y 152
PX = 1.0 / 0.2677
_R = ("M482.5 152 L727 152 C752 152 772 170 772 198 C772 250 776 300 776 360 C776 430 776 470 764 498 "
      "C752 524 730 532 700 532 C660 532 640 528 610 520 C570 509 530 505 482.5 505")
TOP_PX = 152.0
WALL = 2.0
FRONT_Z, BACK_Z = 0.0, -34.5            # rev J: 2 x 18650 bay in the back shell, behind the board
FRONT_IN, BACK_IN = FRONT_Z - WALL, BACK_Z + WALL
Z_SPLIT = -16.75
DRAFT = math.tan(math.radians(1.0))
N_PTS = 256
EDGE_R = 5.0                            # rounded edges where the flat front / flat back meet the side wall


def px2mm(x, y):
    return ((x - 482.5) / PX, -(y - TOP_PX) / PX)


def _outline():
    p = parse_path(_R)
    right = []
    for seg in p:
        for t in np.linspace(0, 1, 60, endpoint=False):
            z = seg.point(t)
            right.append(px2mm(z.real, z.imag))
    right.append(px2mm(482.5, 505))
    left = [(-x, y) for x, y in reversed(right[1:-1])]
    return sg.Polygon(right + left).buffer(0)


OUTLINE = _outline()


def corner_pt(side, ang=45.0):
    """point on the outer skin at a top corner where the outward normal points ang deg up from horizontal"""
    ring = OUTLINE.exterior
    best, bd = None, 1e9
    for k in range(2000):
        s_ = ring.length * k / 2000
        p = np.array(ring.interpolate(s_).coords[0])
        if p[1] < -30 or side * p[0] < 40:
            continue
        p2 = np.array(ring.interpolate((s_ + 0.3) % ring.length).coords[0])
        t = p2 - p; t /= np.linalg.norm(t)
        nrm = np.array([t[1], -t[0]])
        if not OUTLINE.contains(sg.Point(*(p - nrm * 0.5))):
            nrm = -nrm
        a_ = math.degrees(math.atan2(nrm[1], side * nrm[0]))
        if abs(a_ - ang) < bd:
            bd, best = abs(a_ - ang), p
    return float(best[0]), float(best[1])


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


# ---- rev J side profile: flat front and back faces, R5 rounded edges, straight side walls with 1 deg draft each way
# from the split. crown(z) = how far the OUTER skin is inset from the outline at height z; inner_inset(z) is the matching
# inner skin (concentric round, so the wall stays 2.0 mm thick through the edge rounds).
CROWN_DRAFT = DRAFT


def _face_d(z):
    return min(FRONT_Z - z, z - BACK_Z)


def crown(z):
    d = max(0.0, _face_d(z))
    c = CROWN_DRAFT * abs(z - Z_SPLIT)
    if d < EDGE_R:
        c += EDGE_R - math.sqrt(max(0.0, EDGE_R ** 2 - (EDGE_R - d) ** 2))
    return c


def inner_inset(z):
    d = _face_d(z)
    c = CROWN_DRAFT * abs(z - Z_SPLIT)
    ri = EDGE_R - WALL
    if d < EDGE_R:
        c += EDGE_R - math.sqrt(max(0.0, ri ** 2 - (EDGE_R - d) ** 2))
    else:
        c += WALL
    return c
