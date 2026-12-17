"""2D views of the case body (rev J3 proposal): front, back, right side and top, on one sheet, next to the concept drawing.

The body is evaluated as a depth field over the front outline (geom.OUTLINE):
  front surface  z = 0 with an R5 round at the edge,
  back surface   z = BACK_Z - palm swell, with an R13 round on the grip lobes and R5 on the centre strip (|x| <= 24).
Side and top silhouettes are projections of that field, so every view agrees with the front outline.
Run: cd cad && python3 render/views_2d.py [concept.png]   ->  cad/out/views_2d.png
"""
import os
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Polygon as MP
import numpy as np
import trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CAD)
import geom as G          # noqa: E402
import layout as L        # noqa: E402

CONCEPT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/fd68b92d-image.png"
OUT = os.path.join(CAD, "out")

from body2d import *   # noqa: F401,F403  (depth field X, Y, ZF, ZB, block_poly, AB, ...)


# ---------------------------------------------------------------- figure
fig = plt.figure(figsize=(17, 12.5), dpi=140)
gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 0.42], height_ratios=[1.0, 0.5], wspace=0.08, hspace=0.12)
axF, axB, axS = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[0, 2])
axT, axCs, axCt = fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 2]), fig.add_subplot(gs[1, 1])
ink, thin = "#111", "#666"


def circ(ax, x, y, r, **kw):
    ax.add_patch(Circle((x, y), r, fill=False, **kw))


ox, oy = G.OUTLINE.exterior.xy
# ---- front
axF.plot(ox, oy, color=ink, lw=1.6)
fx, fy = G.off(R5).exterior.xy
axF.plot(fx, fy, color=thin, lw=0.5, ls="--")
for s in (-1, 1):
    circ(axF, s * L.GX, L.GY, L.G_OPEN_D / 2, color=ink, lw=1.0)
    circ(axF, s * L.GX, L.GY, L.G_BEZEL[1], color=thin, lw=0.6)
axF.add_patch(Rectangle((-L.LENS_W / 2, L.OY - L.LENS_H / 2), L.LENS_W, L.LENS_H, fill=False, color=ink, lw=1.0))
for x, y in L.POTS:
    circ(axF, x, y, 4.6, color=ink, lw=1.0)
for k, lab, x, y in L.KEYS:
    circ(axF, x, y, L.KEY_R.get(k, L.KEY_CAP_R), color=ink, lw=1.0)
for n, x, y in L.TRIM5:
    circ(axF, x, y, L.T5_CAP_R, color=ink, lw=1.0)
circ(axF, 0, L.PWR[1], L.PWR_CAP_R, color=ink, lw=1.0)
for led in L.LEDS:
    axF.add_patch(Rectangle((led[2] - 2.5, L.PWR[1] - 0.9), 5, 1.8, fill=False, color=ink, lw=0.8))
mx0, my0, mx1, my1 = L.MCU_ZONE
axF.add_patch(Rectangle((mx0, my0), mx1 - mx0, my1 - my0, fill=False, color="#2a9d8f", lw=0.8, ls="--"))
axF.text(0, (my0 + my1) / 2, "MCU zone\n(board)", ha="center", va="center", fontsize=7, color="#2a9d8f")
for p_ in L.grip_line_polys():
    axF.add_patch(MP(list(p_.exterior.coords), closed=True, fill=False, color=thin, lw=0.6))
draw_roller_front(axF)
for _nm in [c[0] for c in L.TOP_CTRL if c[3] == "toggle"]:
    draw_toggle_front(axF, _nm)
axF.text(roller_geom()[0][0] - 4, roller_geom()[0][1] + 6.5, "SD roller", fontsize=7, color="#1f5fbf", ha="right")
axF.set_title("Front", fontsize=11)

# ---- back (seen from behind: x mirrored)
axB.plot([-x for x in ox], oy, color=ink, lw=1.6)
lev = [BZ - 0.01, BZ - 2.0, BZ - 4.0, BZ - P["depth"] + 0.5]
cs = axB.contour(-X, Y, ZB, levels=sorted(lev), colors=["#9a9a9a"], linewidths=0.6)
hw = G.SPINE_W / 2
for s in (-1, 1):                                                           # where the R5 strip meets the R13 lobes
    yy = Y[:, 0]
    col = np.argmin(np.abs(xs - s * hw))
    vals = np.where(inside[:, col])[0]
    axB.plot([-s * hw, -s * hw], [ys[vals.min()], ys[vals.max()]], color=thin, lw=0.6)
dx, dt, db = L.DOOR_OPEN
axB.add_patch(Rectangle((-dx, db), 2 * dx, dt - db, fill=False, color=ink, lw=1.1))
axB.add_patch(Rectangle((-dx + 3, db + 3), 2 * dx - 6, 5, fill=False, color=thin, lw=0.6))     # door grip
for x, y in L.CASE_SCREWS:
    circ(axB, -x, y, 2.0, color=ink, lw=0.9)
axB.add_patch(MP([(-x, y) for x, y in G.sg.box(-AB["w"] / 2, AB["y_low"], AB["w"] / 2, 10).buffer(-AB["r"]).buffer(AB["r"])
                  .intersection(G.OUTLINE).exterior.coords], closed=True, fill=False, color=ink, lw=1.1))
axB.text(0, AB["y_low"] / 2 - 1, "antenna block", ha="center", va="center", fontsize=7, color=thin)
fp = mesh("asm_antenna_paddle_folded.stl")
if fp is not None:                                   # paddle folded down over the back from the block's lower edge
    b = fp.bounds; L_ = b[1][1] - b[0][1]
    axB.add_patch(Rectangle((-b[1][0], AB["y_low"] - L_), b[1][0] - b[0][0], L_, fill=False, color=ink, lw=1.0, ls="-."))
axB.text(0, (db + dt) / 2, "battery door\n(2 x 18650)", ha="center", va="center", fontsize=7, color=thin)
axB.text(-62, -80, "grip lobe\n(R11 round)", ha="center", fontsize=7, color=thin)
axB.text(62, -80, "grip lobe\n(R11 round)", ha="center", fontsize=7, color=thin)
axB.set_title("Back  (antenna folded down from the block, dash-dot)", fontsize=11)

# ---- right side (looking at +x side): horizontal = z (front on the left), vertical = y
zmax = np.nanmax(ZF, axis=1); zmin = np.nanmin(ZB, axis=1)
ok = ~np.isnan(zmin)
sy = ys[ok]
side = list(zip(-zmax[ok], sy)) + list(zip(-zmin[ok][::-1], sy[::-1]))      # plot depth as +right
axS.add_patch(MP(side, closed=True, fill=False, color=ink, lw=1.6))
axS.plot([-Z for Z in [Z_ for Z_ in [G.Z_SPLIT, G.Z_SPLIT]]], [sy.min() + 2, sy.max() - 2], color=thin, lw=0.6, ls="--")
# side grip panel + ribs (on the lobe side, back half)
gy0, gy1 = -54.0, -92.0
z_in = -G.Z_SPLIT + 2.0
zb_at = lambda y: -np.interp(y, ys[ok], zmin[ok]) - 2.0
pad = [(z_in, gy0), (zb_at(gy0), gy0), (zb_at(gy1), gy1), (z_in, gy1)]
axS.add_patch(MP(pad, closed=True, fill=False, color=ink, lw=0.9))
for k_, yr in enumerate(np.linspace(gy0 - 7, gy1 + 7, 4)):
    axS.plot([z_in + 2.5, zb_at(yr) - 2.0], [yr + 1.5, yr - 1.5], color=ink, lw=2.2, solid_capstyle="round")
sticks = mesh("render/v_metal_dark.stl")
if sticks is not None:
    b = sticks.bounds
    axS.add_patch(Rectangle((-b[1][2], L.GY - 3), b[1][2], 6, fill=False, color=ink, lw=1.0))
    axS.add_patch(Rectangle((-b[1][2] - 0.5, L.GY - 4.5), 7, 9, fill=False, color=ink, lw=1.0))
for nm in ("asm_button_cap.stl",):
    m = mesh(nm)
    if m is not None:
        b = m.bounds
        axS.add_patch(Rectangle((-b[1][2], b[1][1] - 3.0), b[1][2] - b[0][2], 3.5, fill=False, color=ink, lw=0.8))
if fp is not None:
    b = fp.bounds; L_ = b[1][1] - b[0][1]
    axS.add_patch(Rectangle((-BZ, AB["y_low"] - L_), 4.0, L_, fill=False, color=ink, lw=0.8, ls="-."))
dep = -np.nanmin(ZB)
axS.annotate("", (0, y0 - 6), (dep, y0 - 6), arrowprops=dict(arrowstyle="<->", lw=0.7))
axS.text(dep / 2, y0 - 8, f"{dep:.1f} mm at the antenna block\n{-np.nanmin(np.where(Y < -60, ZB, np.nan)):.1f} mm at the grips (+19 sticks)", ha="center", va="top", fontsize=7)
for _nm in ("SF",):                                                     # toggle lever seen from the side
    _q = L.CTRL_FR[_nm][0]; _T = L.TOGGLE; _yt = _q[1] + 2.0
    axS.plot([-_T["zc"], -_T["zc"]], [_yt, _yt + _T["lever"]], color=ink, lw=2.2, solid_capstyle="round")
    for _s in (-1, 0, 1):
        _a = np.radians(_T["throw"] * _s)
        axS.add_patch(Circle((-_T["zc"] + _s * _T["lever"] * np.sin(_a), _yt + _T["lever"] * np.cos(_a)), _T["ball"] / 2,
                             fill=_s == 0, fc="#e0e0e0", ec=ink if _s == 0 else thin, lw=0.8, ls="-" if _s == 0 else ":"))
axS.set_title("Right side", fontsize=11)

# ---- top (looking down on the top edge): horizontal = x, vertical = z (front at the bottom)
tmax = np.nanmax(ZF, axis=0); tmin = np.nanmin(ZB, axis=0)
ok2 = ~np.isnan(tmin)
tx = xs[ok2]
top = list(zip(tx, tmax[ok2])) + list(zip(tx[::-1], tmin[ok2][::-1]))
axT.add_patch(MP(top, closed=True, fill=False, color=ink, lw=1.6))
axT.plot([tx.min() + 3, tx.max() - 3], [G.Z_SPLIT, G.Z_SPLIT], color=thin, lw=0.6, ls="--")
axT.text(0, AB["z"] + 3.0, "antenna block", ha="center", va="center", fontsize=7, color=thin)
if sticks is not None:
    for s in (-1, 1):
        axT.add_patch(Rectangle((s * L.GX - 4.5, 0), 9, sticks.bounds[1][2], fill=False, color=ink, lw=0.9))
for nm in ("asm_button_cap.stl",):
    m = mesh(nm)
    if m is not None:
        for pt in m.split(only_watertight=False):
            b = pt.bounds
            axT.add_patch(Rectangle((b[0][0], b[0][2]), b[1][0] - b[0][0], b[1][2] - b[0][2], fill=False, color=thin, lw=0.7))
axT.annotate("", (x0, 26), (x1, 26), arrowprops=dict(arrowstyle="<->", lw=0.7))
axT.text(0, 27.5, f"{x1 - x0:.1f} mm", ha="center", fontsize=8)
axT.set_title("Top  (looking down at the top edge; front face at the bottom, like your drawing)", fontsize=11)

# ---- concept crops for comparison
if os.path.exists(CONCEPT):
    im = plt.imread(CONCEPT)
    axCs.imshow(im[60:560, 880:1254]); axCs.set_title("Your drawing: side", fontsize=10)
    axCt.imshow(im[575:765, 180:840]); axCt.set_title("Your drawing: top", fontsize=10)
for a in (axCs, axCt):
    a.axis("off")

for a in (axF, axB):
    a.set_xlim(x0 - 6, x1 + 6); a.set_ylim(y0 - 8, 36)
for a in (axF, axB, axS, axT):
    a.set_aspect("equal"); a.grid(alpha=0.12); a.tick_params(labelsize=7)
axS.set_xlim(-24, 50); axS.set_ylim(y0 - 18, 36)
axT.set_xlim(x0 - 6, x1 + 6); axT.set_ylim(BZ - 12, 32)
axT.invert_yaxis()
fig.suptitle("Baton TX rev J3: front, back, side and top (2D, proposal)", fontsize=13)
out = os.path.join(OUT, "views_2d.png")
fig.savefig(out, bbox_inches="tight")
print("wrote", out, "| body depth", round(dep, 1), "mm")
