"""Shared geometry for the Baton TX manufacturing CAD.
Coordinates (mm): X right, Y up (Y=0 = top edge), Z out of the face (face Z=0, back Z=-34.5).
Rev J ("Pebble" design): flat front and flat back, R5 rounded edges, arched top edge, near-straight side walls (1 deg draft each way
from the split). Outline traced from the owner's concept drawing (156.6 mm class, Pocket-like)."""
import math
import numpy as np
import shapely.geometry as sg
from svgpathtools import parse_path

# concept drawing (front view) in its own pixels: 0.2677 mm/px, centre x 482.5, top edge y 152
PX = 1.0 / 0.2677
# rev J2: the top edge is a gentle arch (3.5 mm lower at x = +/-61.6 than at the centre, a true parabola as a quadratic
# Bezier) running into bigger top corners (about R16, was R12). Width, height and the lower outline are unchanged.
# rev J3 top/shoulders: traced from the owner's concept drawing (cad/design_ref/top_trace_mm.json: (x, drop below the
# top centre) in the drawing's mm). Nearly flat across the display, falling ~9 mm by x = 70, a tight shoulder corner,
# then a side that leans in slightly near the top. Same scale as the bottom trace; the top centre stays at y = 0.
# rev J3 bottom: traced from the owner's concept drawing (cad/design_ref/bottom_trace_mm.json: the drawing's right half,
# smoothed, in mm, (x, height above the lobe bottom)), scaled so its 77.5 mm side meets our side at x = 78.58.
# Straight sides into big rounded lower corners, lobe bottoms at -106.73 (5 mm lower than rev J2), then ONE long gentle
# curve up to a dead-flat centre (+/-34 mm) 7.6 mm above the lobes, at -99.17.
import json as _json, os as _os
_BOT = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "design_ref", "bottom_trace_mm.json")))["pts"]
LOBE_Y = -106.73
_K = 78.58 / 77.5
BOTTOM_MM = [(x * _K, LOBE_Y + h * _K) for x, h in reversed(_BOT)]      # side -> centre
_TOP = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "design_ref", "top_trace_mm.json")))["pts"]
TOP_MM = [(x * _K, -d * _K) for x, d in _TOP]                             # centre -> side
# J3d (owner): shoulders lifted SHOULDER_LIFT mm from x = +/-50 outward (smooth blend from +/-35, so SE/SF at +/-30 stay):
# more board above the SD roller pot (its +3V3A pin was off the board, into the gimbal cut-out) and the SA corner (mirrored)
SHOULDER_LIFT, LIFT_X0, LIFT_X1 = 2.0, 35.0, 50.0


def _lift(x):
    t = min(1.0, max(0.0, (abs(x) - LIFT_X0) / (LIFT_X1 - LIFT_X0)))
    return SHOULDER_LIFT * t * t * (3 - 2 * t)


TOP_MM = [(x, y + _lift(x)) for x, y in TOP_MM]
# J3 sides: a gentle outward bulge through the grip zone (peak SIDE_BULGE beyond the 78.58 side at y = SIDE_PEAK_Y), joined
# tangent to the traced shoulder above and the traced lower corner below (x as a cubic spline of y, clamped slopes).
SIDE_BULGE, SIDE_PEAK_Y = 1.2, -62.0


def _side():
    """one clean convex bulge: monotone (PCHIP) through the shoulder end, the peak and the lower-corner start"""
    from scipy.interpolate import PchipInterpolator
    x0, y0 = TOP_MM[-1]
    x1, y1 = BOTTOM_MM[0]
    xp = 78.58 + SIDE_BULGE
    ys = [y1, y1 + 0.35 * (SIDE_PEAK_Y - y1), SIDE_PEAK_Y, y0 + 0.45 * (SIDE_PEAK_Y - y0), y0]
    xs = [x1, x1 + 0.72 * (xp - x1), xp, x0 + 0.78 * (xp - x0), x0]
    f = PchipInterpolator(ys, xs)
    yy = np.linspace(y0, y1, 50)[1:-1]
    return [(float(f(y)), float(y)) for y in yy]


SIDE_MM = _side()
TOP_PX = 152.0
WALL = 2.0
FRONT_Z, BACK_Z = 0.0, -34.5            # rev J: 2 x 18650 bay in the back shell, behind the board
FRONT_IN, BACK_IN = FRONT_Z - WALL, BACK_Z + WALL
Z_SPLIT = -16.75
DRAFT = math.tan(math.radians(1.0))
N_PTS = 256
EDGE_R = 5.0                            # back edge round on the centre strip (18650 bay); J2 used it for the front too
FRONT_R = 6.0                           # J3: rounded edge where the flat front meets the side wall
BARREL = 1.0                            # J3: the side walls tuck in toward the back (back half only), max at the back face
EDGE_RB = 11.0                          # J3: palm round where the side meets the flat back on the grip lobes (R11: gimbal clearance under the eased back)
SPINE_W = 48.0                          # centre strip (|x| <= 24) keeps the R5 back edge: antenna hinge, battery door, ports


def px2mm(x, y):
    return ((x - 482.5) / PX, -(y - TOP_PX) / PX)


def _outline():
    # right half: traced top (centre -> shoulder -> upper side), straight side, traced bottom (side -> centre)
    right = list(TOP_MM)
    right += SIDE_MM
    right += [(x, y) for x, y in BOTTOM_MM if x > 0.05] + [(0.0, BOTTOM_MM[-1][1])]
    left = [(-x, y) for x, y in reversed(right[1:-1])]
    return sg.Polygon(right + left).buffer(0)


OUTLINE = _outline()


def corner_pt(side, ang=45.0):
    """point on the outer skin at a top corner where the outward normal points ang deg up from horizontal"""
    if side < 0:                                   # the outline is mirror-symmetric: mirror the right corner exactly
        x_, y_ = corner_pt(1, ang)
        return np.array([-x_, y_])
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


def _barrel(z):
    """J3 back-half tuck: 0 at the parting line, BARREL at the back face (quadratic, so the wall blends into the split)"""
    if z >= Z_SPLIT:
        return 0.0
    return BARREL * ((Z_SPLIT - z) / (Z_SPLIT - BACK_Z)) ** 2


def crown(z, rb=EDGE_RB):
    """outer-skin inset at height z: FRONT_R round at the front edge, rb round at the back edge (rb = EDGE_RB on the grip
    lobes, EDGE_R on the centre strip), the 1 deg draft both ways from the split and the back-half barrel tuck"""
    c = CROWN_DRAFT * abs(z - Z_SPLIT) + _barrel(z)
    df, db = max(0.0, FRONT_Z - z), max(0.0, z - BACK_Z)
    if df < FRONT_R:
        c += FRONT_R - math.sqrt(max(0.0, FRONT_R ** 2 - (FRONT_R - df) ** 2))
    elif db < rb:
        c += rb - math.sqrt(max(0.0, rb ** 2 - (rb - db) ** 2))
    return c


def inner_inset(z, rb=EDGE_RB):
    c = CROWN_DRAFT * abs(z - Z_SPLIT) + _barrel(z)
    df, db = FRONT_Z - z, z - BACK_Z
    if df < FRONT_R:
        c += FRONT_R - math.sqrt(max(0.0, (FRONT_R - WALL) ** 2 - (FRONT_R - df) ** 2))
    elif db < rb:
        c += rb - math.sqrt(max(0.0, (rb - WALL) ** 2 - (rb - db) ** 2))
    else:
        c += WALL
    return c


# ---- rev J2 body sections: R13 palm round on the grip lobes, R5 on the centre strip (|x| <= SPINE_W/2) of the back.
# Each z-section is the R13 offset plus the R5 offset inside the strip; inner sections use a strip narrower by WALL so a
# 2 mm end wall closes the step. Points are resampled with fixed counts between anchors at the strip edges, so every
# section has the same point correspondence and the ruled loft stays clean.
def body_section(z, inner=False):
    if inner:
        d13, d5, h = inner_inset(z, EDGE_RB), inner_inset(z, EDGE_R), SPINE_W / 2 - WALL
    else:
        d13, d5, h = crown(z, EDGE_RB), crown(z, EDGE_R), SPINE_W / 2
    P = off(d13)
    if d5 < d13 - 0.5:                      # no hair-thin step faces near the top of the round
        P = P.union(off(d5).intersection(sg.box(-h, -300.0, h, 100.0))).buffer(0)
        if P.geom_type != "Polygon":
            P = max(P.geoms, key=lambda g: g.area)
    return P, h


def resample_anchored(poly, h, n=N_PTS, n_top=12, n_bot=24):
    ring = poly.exterior
    coords = np.array(ring.coords)[:-1]
    if not sg.LinearRing(coords).is_ccw:
        coords = coords[::-1]
    top = coords[:, 1] > coords[:, 1].mean()
    i0 = int(np.argmin(np.where(top, np.abs(coords[:, 0]), 1e9)))
    coords = np.vstack([coords[i0:], coords[:i0], coords[i0:i0 + 1]])
    ls = sg.LineString(coords)
    L = ls.length
    def anchor(x, upper):
        hit = ls.intersection(sg.LineString([(x, 200.0), (x, -300.0)]))
        pts = [g for g in getattr(hit, "geoms", [hit]) if g.geom_type == "Point"]
        p_ = max(pts, key=lambda g: g.y) if upper else min(pts, key=lambda g: g.y)
        return ls.project(p_)
    xa = h - 0.05
    s_tl, s_bl, s_br, s_tr = anchor(-xa, True), anchor(-xa, False), anchor(xa, False), anchor(xa, True)
    n_side = (n - 2 * n_top - n_bot) // 2
    spans = [(0.0, s_tl, n_top), (s_tl, s_bl, n_side), (s_bl, s_br, n_bot), (s_br, s_tr, n_side), (s_tr, L, n - 2 * n_top - n_bot - n_side + n_top)]
    out = []
    for a, b, k in spans:
        out += [ls.interpolate(a + (b - a) * j / k).coords[0] for j in range(k)]
    return out


# rev J3 back shape (sleek, after the concept top view): the centre strip (|x| <= SPINE_W/2, the 18650 bay) stays flat at
# BACK_Z; the grip lobes ease forward by BACK_CURVE["rise"] toward the sides (smooth, deepest at the centre), so the top and
# bottom views show one convex back line. No palm swell (it made the top silhouette lumpy); grip comes from the side panels.
BACK_CURVE = dict(x0=24.0, x1=72.0, rise=1.5)
PALM_SWELL = dict(depth=0.0, x_in=20.0, x_full=34.0, y_start=-46.0, y_full=-70.0)
# antenna block (concept top view): a trapezoid on the back at the top centre, w_base wide at the back face tapering to
# w_top at its back, down to z; lower edge at y_low; plan corners r. It is the deepest point of the case.
ANT_BLOCK = dict(w=70.0, w_top=52.0, y_low=-20.0, z=-40.0, r=6.0)
# raised gimbal bezel rings (concept top view): separate clip-in rings (accent colour), so the face still prints flat.
BEZEL_RAISE = 2.0
