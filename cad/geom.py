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
# J4 (rev K board): display on the 8.5 mm female socket J4 -> glass ~14.6 above the board, so the board front sits at
# -16.8; the BLM holder's cells reach 20.4 below the board back (-38.8) -> back floor inside at -39.3, back face -41.3.
# Split 8.1 mm below the board back, on the toggle axis: board and every port sit in the front shell (ports open down to the split).
FRONT_Z, BACK_Z = 0.0, -41.3
FRONT_IN, BACK_IN = FRONT_Z - WALL, BACK_Z + WALL
Z_SPLIT = -26.5                         # J4: on the SE/SF toggle axis (body top 1.5 under the board back): each shell holds half of its bushing hole
DRAFT = math.tan(math.radians(1.0))
N_PTS = 192                             # J4: 256 -> 192 (memory)
EDGE_R = 4.5                            # back edge round on the centre strip (J4 4.5: the cell door reaches the bottom edge)
FRONT_R = 6.0                           # J3: rounded edge where the flat front meets the side wall
BARREL = 1.0                            # J3: the side walls tuck in toward the back (back half only), max at the back face
LOBE_RISE = 6.0                         # J5: the grips stop 6 mm short of the centre section: 35.3 mm thick in the hand, not 41.3
LOBE_Z = BACK_Z + LOBE_RISE             # back face of the grips; the cells, door and antenna stay in the centre hump
LOBE_IN = LOBE_Z + WALL
EDGE_RB = 7.0                           # J5: R7 (was 11), so the round ends below the split;                         # J3: palm round where the side meets the flat back on the grip lobes (R11: gimbal clearance under the eased back)
SPINE_W = 92.0                          # J4: centre strip (|x| <= 46) keeps the small back round: the cell door (x -31.5..37) needs a flat
                                        # back and the SE/SF toggle bodies (|x| <= 45, down to z -33) must stay off the R11 palm round


def px2mm(x, y):
    return ((x - 482.5) / PX, -(y - TOP_PX) / PX)


# J4 (rev K board, 148.0 x 106.1 mm, gimbals at x +/-53.5 with 48 x 41 ears): the traced outline is
#  - stretched STRETCH mm in y below STRETCH_Y (the bottom of the gimbal cut-outs), smooth over +/-STRETCH_RAMP, so the
#    board's lower body (now 2 x 2.5 mm taller) keeps ~1.5 mm to the wall and the bottom ports sit 0.3-0.9 mm off it;
#  - widened at the sides (WIDEN knots: y, mm), fading in from |x| 56 to 70, so the gimbal ears (x 77.5 at y -20..-61)
#    keep 0.5 mm to the inner wall at their flange height. Top centre (y 0) and the face layout are unchanged.
STRETCH, STRETCH_Y, STRETCH_RAMP = 7.0, -59.5, 4.0
WIDEN = [(5.0, 0.0), (-4.0, 0.6), (-12.0, 2.2), (-18.0, 2.9), (-26.0, 2.4), (-40.0, 1.1), (-52.0, 0.8), (-60.0, 0.6), (-70.0, 0.0), (-120.0, 0.0)]


def _revl(p):
    from scipy.interpolate import PchipInterpolator
    x, y = p
    t = min(1.0, max(0.0, (STRETCH_Y + STRETCH_RAMP - y) / (2 * STRETCH_RAMP)))
    dy = STRETCH * t * t * (3 - 2 * t)
    ky, kw = zip(*reversed(WIDEN))
    w = float(PchipInterpolator(ky, kw)(y))
    u = min(1.0, max(0.0, (abs(x) - 56.0) / 14.0))
    return (x + math.copysign(w * u * u * (3 - 2 * u), x), y - dy)


def _outline():
    # right half: traced top (centre -> shoulder -> upper side), straight side, traced bottom (side -> centre)
    right = list(TOP_MM)
    right += SIDE_MM
    right += [(x, y) for x, y in BOTTOM_MM if x > 0.05] + [(0.0, BOTTOM_MM[-1][1])]
    right = [_revl(p) for p in right]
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


def _barrel(z):
    """J3 back-half tuck: 0 at the parting line, BARREL at the back of the grips"""
    if z >= Z_SPLIT:
        return 0.0
    return BARREL * min(1.0, (Z_SPLIT - z) / (Z_SPLIT - LOBE_Z)) ** 2


def crown(z, rb=EDGE_RB, back=None):
    """outer-skin inset at height z: FRONT_R round at the front edge, rb round at the back edge, 1 deg draft both ways from
    the split and the back-half barrel tuck. back = the back face it rounds to (the grips' LOBE_Z, or BACK_Z for the hump)"""
    back = LOBE_Z if back is None else back
    c = CROWN_DRAFT * abs(z - Z_SPLIT) + _barrel(z)
    df, db = max(0.0, FRONT_Z - z), max(0.0, z - back)
    if df < FRONT_R:
        c += FRONT_R - math.sqrt(max(0.0, FRONT_R ** 2 - (FRONT_R - df) ** 2))
    elif db < rb:
        c += rb - math.sqrt(max(0.0, rb ** 2 - (rb - db) ** 2))
    return c


def inner_inset(z, rb=EDGE_RB, back=None):
    back = LOBE_Z if back is None else back
    c = CROWN_DRAFT * abs(z - Z_SPLIT) + _barrel(z)
    df, db = FRONT_Z - z, z - back
    if df < FRONT_R:
        c += FRONT_R - math.sqrt(max(0.0, (FRONT_R - WALL) ** 2 - (FRONT_R - df) ** 2))
    elif db < rb:
        c += rb - math.sqrt(max(0.0, (rb - WALL) ** 2 - (rb - db) ** 2))
    else:
        c += WALL
    return c


# ---- J5 body = grips (one loft, back at LOBE_Z) + centre hump (cells, door, antenna; back at BACK_Z). The hump's flanks are
# finger rests: a rounded edge, a slope, then a concave flare that runs out into the grips. HUMP = (z above BACK_Z, half width)
HUMP = [(0.0, 41.6), (0.35, 43.0), (1.0, 44.1), (2.0, 45.0), (3.0, 46.0), (4.0, 47.6), (5.0, 50.4), (5.6, 53.4), (6.2, 57.5), (7.2, 60.0), (14.0, 62.0)]
HUMP_TOP = 13.5                         # the hump's loft ends this far above BACK_Z, inside the grips' loft


def _hump_profile():
    pts = [(h, z) for z, h in HUMP]
    return sg.Polygon(pts + [(62.0, 40.0), (-62.0, 40.0)] + [(-h, z) for h, z in reversed(pts)])


_HP = _hump_profile()
_HPI = _HP.buffer(-WALL, join_style=1, resolution=24)


def hump_half(z, inner=False):
    P = _HPI if inner else _HP
    return P.intersection(sg.LineString([(0.0, z - BACK_Z), (200.0, z - BACK_Z)])).bounds[2]


def hump_ring(z, inner=False, extra=0.0):
    """points of the hump's section at z: the outline offset, cut at the flank, corners rounded; same point order and count at
    every z (anchored where the flanks meet the corner rounds)"""
    f = inner_inset if inner else crown
    lo = LOBE_IN if inner else LOBE_Z
    u = min(1.0, max(0.0, (z - (LOBE_Z + 5.4)) / 2.0))
    sink = 0.9 * u * u + extra          # sinks inside the grips' skin before the two would run together
    d5, dg = f(z, EDGE_R, BACK_Z) + sink, f(max(z, lo), EDGE_RB) + sink + 0.05
    h = hump_half(z, inner) - extra
    A, B = off(d5), off(max(d5, dg))
    xs = np.linspace(-h, h, 121)

    def edge(P_, x, up):
        q = P_.exterior.intersection(sg.LineString([(x, 20.0), (x, -140.0)]))
        ys = [k.y for k in getattr(q, "geoms", [q])]
        return max(ys) if up else min(ys)

    def yy(x, up):                      # J5: along the top and bottom edges the hump's round melts into the grips' round
        t = min(1.0, max(0.0, (abs(x) - 38.0) / 18.0)); t = t * t * (3 - 2 * t)
        return edge(A, x, up) * (1 - t) + edge(B, x, up) * t
    P = sg.Polygon([(x, yy(x, True)) for x in xs] + [(x, yy(x, False)) for x in xs[::-1]]).buffer(-4.0).buffer(4.0, resolution=10)
    ring = P.exterior
    c = np.array(ring.coords)[:-1]
    if not ring.is_ccw:
        c = c[::-1]
    i0 = int(np.argmin(np.where(c[:, 1] > c[:, 1].mean(), np.abs(c[:, 0]), 1e9)))
    c = np.vstack([c[i0:], c[:i0], c[i0:i0 + 1]])
    ls = sg.LineString(c)
    xm = c[:, 0].max() - 0.02
    r_ = c[c[:, 0] >= xm]; l_ = c[c[:, 0] <= -xm]
    s = [ls.project(sg.Point(*q)) for q in (l_[np.argmax(l_[:, 1])], l_[np.argmin(l_[:, 1])], r_[np.argmin(r_[:, 1])], r_[np.argmax(r_[:, 1])])]
    out = []
    for a, b, k in ((0.0, s[0], 28), (s[0], s[1], 6), (s[1], s[2], 56), (s[2], s[3], 6), (s[3], ls.length, 28)):
        out += [ls.interpolate(a + (b - a) * j / k).coords[0] for j in range(k)]
    return out


# raised gimbal bezel rings (concept top view): separate clip-in rings (accent colour), so the face still prints flat.
BEZEL_RAISE = 2.0
