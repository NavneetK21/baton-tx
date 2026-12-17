"""Shared 2D body model for the view scripts (rev J3): a depth field over the front outline.
front surface z = 0 with an R5 round; back surface BACK_Z (flat centre strip, lobes easing forward by BACK_CURVE) with an
R11 round on the grip lobes and R5 on the strip; the tapered antenna block on the back at the top centre.
"""
import os
import sys

import cv2
import numpy as np
import trimesh

CAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(CAD, "out")
sys.path.insert(0, CAD)
import geom as G          # noqa: E402
import layout as L        # noqa: E402

# ---------------------------------------------------------------- body depth field
P = G.PALM_SWELL
R5, R13, BZ = G.EDGE_R, G.EDGE_RB, G.BACK_Z
res = 0.25
x0, y0, x1, y1 = G.OUTLINE.bounds
xs = np.arange(x0 - 1, x1 + 1, res); ys = np.arange(y0 - 1, y1 + 1, res)
X, Y = np.meshgrid(xs, ys)
mask = np.zeros(X.shape, np.uint8)
poly = np.array([[(x - xs[0]) / res, (y - ys[0]) / res] for x, y in G.OUTLINE.exterior.coords], np.int32)
cv2.fillPoly(mask, [poly], 1)
D = cv2.distanceTransform(mask, cv2.DIST_L2, 5) * res          # distance in from the outline, mm
inside = mask > 0


def round_drop(d, r):                                           # how far a round of radius r falls back at inset d
    d = np.minimum(d, r)
    return r - np.sqrt(np.maximum(0.0, r * r - (r - d) ** 2))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


ax_ = np.abs(X)
wx = smooth((ax_ - P["x_in"]) / (P["x_full"] - P["x_in"]))                  # 0 on the centre strip -> 1 on the lobes
wy = smooth((P["y_start"] - Y) / (P["y_start"] - P["y_full"]))              # 0 above y_start -> 1 below y_full
swell = P["depth"] * wx * wy
wl = smooth((ax_ - G.SPINE_W / 2) / 4.0)                                    # 0 on the R5 strip -> 1 on the R11 lobes
# surfaces from the real crown() profile: at inset D from the outline, the front is the highest z with crown(z) <= D and
# the back the deepest z with crown(z, rb) <= D (crown has the edge rounds, the 1 deg draft and the back-half barrel)
_zf = np.linspace(G.FRONT_Z, G.Z_SPLIT, 600); _zb = np.linspace(G.BACK_Z, G.Z_SPLIT, 600)
_cf = np.array([G.crown(z) for z in _zf])
_cb5 = np.array([G.crown(z, R5) for z in _zb]); _cb13 = np.array([G.crown(z, R13) for z in _zb])
def _inv(c, z, d):
    """z runs from the face (front or back) to the split, c = crown along it (largest at the face). Walk from the split
    outward: the inset only grows, so take its running maximum and interpolate z at inset d."""
    cs, zs_ = c[::-1], z[::-1]
    cm = np.maximum.accumulate(cs)
    return np.interp(d, cm, zs_, left=zs_[0], right=zs_[-1])
zf_d = lambda d: _inv(_cf, _zf, d)
zb_d = lambda d, cb: _inv(cb, _zb, d)
ZF = np.where(inside, zf_d(D), np.nan)                                       # front surface
BC = G.BACK_CURVE
ease = BC["rise"] * smooth((ax_ - BC["x0"]) / (BC["x1"] - BC["x0"]))       # lobes ease forward toward the sides
ZB = np.where(inside, (1 - wl) * zb_d(D, _cb5) + wl * zb_d(D, _cb13) - swell + ease, np.nan)   # back surface
AB = G.ANT_BLOCK                                                            # tapered antenna block, top centre of the back
def block_poly(w):
    return G.sg.box(-w / 2, AB["y_low"] - (AB["w"] - w) / 2, w / 2, 10).buffer(-AB["r"]).buffer(AB["r"]).intersection(G.OUTLINE)
bmask = np.zeros(X.shape, np.uint8)
cv2.fillPoly(bmask, [np.array([[(x - xs[0]) / res, (y - ys[0]) / res] for x, y in block_poly(AB["w"]).exterior.coords], np.int32)], 1)
DB = cv2.distanceTransform(bmask, cv2.DIST_L2, 5) * res
taper = (AB["w"] - AB["w_top"]) / 2                                         # plan inset over the block's height
hb = BZ - AB["z"]
_t = np.clip(DB / taper, 0, 1)
zblk = BZ - hb * (_t * _t * (3 - 2 * _t))                                    # soft S-blend: filleted foot, rounded top edge
ZB = np.where(bmask > 0, np.minimum(ZB, zblk), ZB)

# gimbal clearance under the eased lobes: back inner surface (ZB + wall) must stay below the gimbal body (-27.5) - 0.5
gb = (np.abs(np.abs(X) - L.GX) <= L.G_W / 2) & (np.abs(Y - L.GY) <= L.G_H / 2) & inside
GIMBAL_GAP = float(np.nanmin((L.G_FL - L.G_D) - (ZB[gb] + G.WALL)))
print("gimbal-to-back-wall clearance", round(GIMBAL_GAP, 2), "mm")


def mesh(name):
    p = os.path.join(OUT, name)
    return trimesh.load(p) if os.path.exists(p) else None




def roller_geom():
    """SD roller pot: plan point p on the outline, outward normal no, axis t, wheel centre c (plan) and zc"""
    p, t, n = L.CTRL_FR["SD"]
    p = np.array(p[:2], float); no = -np.array(n[:2], float); t = np.array(t[:2], float)
    R = L.ROLLER
    c = p - no * (R["d"] / 2 - R["protrude"])
    return p, no, t, c, R

def draw_roller_front(ax, color="#1f5fbf", lw=1.2):
    """flat wheel: full disc dashed, body square dashed, pin row, the rim beyond the outline solid"""
    import matplotlib.patches as mpp
    p, no, t, c, R = roller_geom()
    r = R["d"] / 2
    ax.add_patch(mpp.Circle(tuple(c), r, fill=False, ec=color, lw=0.8, ls="--", zorder=6))
    bw, bh = R["body"][0] / 2, R["body"][1] / 2
    sq = [tuple(c + t * u * bw + no * v * bh) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ax.add_patch(mpp.Polygon(sq, closed=True, fill=False, ec=color, lw=0.6, ls=":", zorder=6))
    for k in range(5):                                   # pin row on the body edge facing into the board (ASSUMED 2.5 pitch)
        q = c - no * (bh - 0.8) + t * (k - 2) * 2.5
        ax.add_patch(mpp.Circle(tuple(q), 0.45, fc=color, ec=color, zorder=7))
    th = np.linspace(0, 2 * np.pi, 240)
    ring = np.column_stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)])
    out = np.array([not G.OUTLINE.contains(G.sg.Point(*q)) for q in ring])
    ax.plot(np.where(out, ring[:, 0], np.nan), np.where(out, ring[:, 1], np.nan), color=color, lw=4.0, solid_capstyle="butt", zorder=7)


def draw_toggle_front(ax, nm, color="#111", lw=1.0):
    """front view: nut seat edge-on on the top wall and the lever standing out of it with its ball"""
    import matplotlib.patches as mpp
    p, t, n = L.CTRL_FR[nm]; p = np.array(p[:2]); t = np.array(t[:2]); no = -np.array(n[:2])
    T = L.TOGGLE
    nut = [tuple(p + t * u * T["nut"] / 2 + no * v) for u, v in ((-1, 0), (1, 0), (1, 2.0), (-1, 2.0))]
    ax.add_patch(mpp.Polygon(nut, closed=True, fill=True, fc="#cfcfcf", ec=color, lw=0.8, zorder=7))
    a = p + no * 2.0; b = p + no * (2.0 + T["lever"])
    ax.plot([a[0], b[0]], [a[1], b[1]], color=color, lw=2.2, solid_capstyle="round", zorder=7)
    ax.add_patch(mpp.Circle(tuple(b), T["ball"] / 2, fc="#e0e0e0", ec=color, lw=0.9, zorder=8))
