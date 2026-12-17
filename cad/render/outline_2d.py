"""2D front-view check of the case outline against the owner's concept drawing.

Draws the current outline (geom.OUTLINE) and face layout (layout.py) over the concept drawing, scaled so that the
drawing's traced side and lobe bottom line up with ours, plus the previous (rev J2) outline for comparison.
Writes cad/out/outline_2d.png.  Run: cd cad && python3 render/outline_2d.py [path/to/concept.png]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Polygon as MP
import numpy as np
from svgpathtools import parse_path

CAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CAD)
import geom as G          # noqa: E402
import layout as L        # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body2d import draw_roller_front, roller_geom, draw_toggle_front   # noqa: E402

CONCEPT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/fd68b92d-image.png"

# concept drawing scale, from the trace (cad/design_ref): extension lines at roi x 20 / 608 = 156.6 mm,
# roi origin (170, 120) in the image, lobe bottom at roi y 412, centre at roi x 314
S, XC, YLOW, RX0, RY0 = 156.6 / 588.0, 314.0, 412.0, 170, 120

fig, ax = plt.subplots(figsize=(13, 9.6), dpi=150)
if os.path.exists(CONCEPT):
    img = plt.imread(CONCEPT)
    h, w = img.shape[:2]
    k = G._K
    X = lambda px: (px - RX0 - XC) * S * k
    Y = lambda py: G.LOBE_Y + (YLOW - (py - RY0)) * S * k
    ax.imshow(img, extent=(X(0), X(w), Y(h), Y(0)), alpha=0.35, zorder=0)

# previous rev J2 outline (bottom with the flat lobes and S-curves), for comparison
J2 = ("M482.5 152 Q597.5 152 712.5 165.07 C742.3 168.46 774 196 774 230 C774 270 776 305 776 360 L776 483 "
      "C776 509.7 754.1 532 727.4 532 L702 532 C682 532 672 493.8 646.8 493.8 L482.5 493.8")
pts = [G.px2mm(z.real, z.imag) for seg in parse_path(J2) for z in (seg.point(t) for t in np.linspace(0, 1, 40))]
pts = pts + [(-x, y) for x, y in reversed(pts)]
ax.plot(*zip(*pts), color="#888", lw=1.0, ls=":", zorder=2, label="rev J2 outline (previous)")

# traced concept bottom (right half, mirrored)
tt = list(G.TOP_MM)
ax.plot([x for x, _ in tt], [y for _, y in tt], color="#d62728", lw=3.5, alpha=0.35, zorder=3)
ax.plot([-x for x, _ in tt], [y for _, y in tt], color="#d62728", lw=3.5, alpha=0.35, zorder=3)
tb = [(x, y) for x, y in G.BOTTOM_MM]
ax.plot([x for x, _ in tb], [y for _, y in tb], color="#d62728", lw=3.5, alpha=0.35, zorder=3, label="traced from your drawing")
ax.plot([-x for x, _ in tb], [y for _, y in tb], color="#d62728", lw=3.5, alpha=0.35, zorder=3)

# new outline + flat-face line
ox, oy = G.OUTLINE.exterior.xy
ax.plot(ox, oy, color="#111", lw=1.8, zorder=5, label="rev J3 outline (new)")
fx, fy = G.off(G.FRONT_R + G.crown(0.0) - G.FRONT_R).exterior.xy
ax.plot(fx, fy, color="#111", lw=0.6, ls="--", zorder=5, label="edge of the flat face (R5 round)")

# face layout
def circ(x, y, r, **kw):
    ax.add_patch(Circle((x, y), r, fill=False, zorder=6, **kw))

for sx in (-1, 1):
    circ(sx * L.GX, L.GY, L.G_OPEN_D / 2, color="#333", lw=1.2)
    circ(sx * L.GX, L.GY, L.G_BEZEL[1], color="#333", lw=0.6)
ax.add_patch(Rectangle((-L.LENS_W / 2, L.OY - L.LENS_H / 2), L.LENS_W, L.LENS_H, fill=False, color="#333", lw=1.2, zorder=6))
for x, y in L.POTS:
    circ(x, y, 4.6, color="#333", lw=1.2)
for k_, lab, x, y in L.KEYS:
    r = L.KEY_R.get(k_, L.KEY_CAP_R)
    circ(x, y, r, color="#1f5fbf", lw=1.6)
    ax.text(x, y, lab, ha="center", va="center", fontsize=5.5, color="#1f5fbf", zorder=7)
for n, x, y in L.TRIM5:
    circ(x, y, L.T5_CAP_R, color="#1f5fbf", lw=1.4)
circ(0, L.PWR[1], L.PWR_CAP_R, color="#333", lw=1.2)
for led in L.LEDS:
    ax.add_patch(Rectangle((led[2] - 2.5, L.PWR[1] - 0.9), 5.0, 1.8, fill=False, color="#2a9d8f", lw=1.0, zorder=6))
mx0, my0, mx1, my1 = L.MCU_ZONE                          # freed centre (no speaker grille): MCU on the board below
ax.add_patch(Rectangle((mx0, my0), mx1 - mx0, my1 - my0, fill=False, color="#2a9d8f", lw=0.9, ls="--", zorder=6))
ax.text((mx0 + mx1) / 2, (my0 + my1) / 2, "MCU zone\n(board)", ha="center", va="center", fontsize=7, color="#2a9d8f", zorder=7)
for p_ in L.grip_line_polys():
    ax.add_patch(MP(list(p_.exterior.coords), closed=True, fill=False, color="#555", lw=0.7, zorder=6))
for x, y in L.CASE_SCREWS:
    circ(x, y, 1.2, color="#999", lw=0.8)

draw_roller_front(ax)
for _nm in [c[0] for c in L.TOP_CTRL if c[3] == "toggle"]:
    draw_toggle_front(ax, _nm)
    _q = L.CTRL_FR[_nm][0]
    ax.text(_q[0], _q[1] + 14.5, f"{_nm} 3-pos toggle", ha="center", fontsize=7, zorder=8)
_p = roller_geom()[0]
ax.text(_p[0] - 4, _p[1] + 6.5, "SD roller (16 mm wheel, flat on the board)", fontsize=7, color="#1f5fbf", ha="right", zorder=8)

# dimensions
x0, x1 = G.OUTLINE.bounds[0], G.OUTLINE.bounds[2]
yb, yt = G.OUTLINE.bounds[1], G.OUTLINE.bounds[3]
yc = G.BOTTOM_MM[-1][1]
ax.annotate("", (x0, yb - 7), (x1, yb - 7), arrowprops=dict(arrowstyle="<->", lw=0.8))
ax.text(0, yb - 9.5, f"{x1 - x0:.1f} mm", ha="center", va="top", fontsize=9)
ax.annotate("", (x1 + 7, yt), (x1 + 7, yb), arrowprops=dict(arrowstyle="<->", lw=0.8))
ax.text(x1 + 9, (yt + yb) / 2, f"{yt - yb:.1f} mm\n(was 101.7)", rotation=90, va="center", fontsize=9)
ax.annotate("", (-x1 - 7, yt), (-x1 - 7, yc), arrowprops=dict(arrowstyle="<->", lw=0.8))
ax.text(-x1 - 9, (yt + yc) / 2, f"{yt - yc:.1f} mm at the centre (was 91.5)", rotation=90, va="center", ha="right", fontsize=9)
ax.text(0, yc + 2.0, f"flat centre  x = ±34 mm  (y = {yc:.1f})", ha="center", fontsize=7.5)

ax.set_aspect("equal")
ax.set_xlim(x0 - 22, x1 + 22)
ax.set_ylim(yb - 16, yt + 34)
ax.legend(loc="upper left", fontsize=7.5, framealpha=0.9)
ax.set_title("Baton TX rev J3 front outline: shoulders and bottom traced from the concept drawing, 5 mm taller", fontsize=11)
ax.set_xlabel("x (mm), origin = top centre of the case")
ax.grid(alpha=0.15)
out = os.path.join(CAD, "out", "outline_2d.png")
fig.savefig(out, bbox_inches="tight")
print("wrote", out)
