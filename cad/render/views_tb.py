"""Large top and bottom views of the rev J3 body (2D), next to the concept drawing's top view.

Top view: looking down at the top edge, back at the top of the picture, front face at the bottom (as in the concept drawing).
Bottom view: looking up at the bottom edge, drawn the same way up (back at the top) and mirrored left-right, as seen.
Run: cd cad && python3 render/views_tb.py [concept_top.png]   ->  cad/out/views_top_bottom.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, FancyBboxPatch, Circle
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body2d import *   # noqa: F401,F403

CONCEPT_TOP = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/2d8532ef-image.png"
ink, mid, light, acc = "#111", "#555", "#9a9a9a", "#d9822b"
ZS = G.Z_SPLIT


def silhouette():
    ok = ~np.all(np.isnan(ZB), axis=0)
    tx = xs[ok]
    zf = np.nanmax(ZF, axis=0)[ok]
    zb = np.nanmin(ZB, axis=0)[ok]
    return tx, zf, zb


def rbox(ax, x0, z0, w, h, r, **kw):
    ax.add_patch(FancyBboxPatch((x0 + r, z0 + r), max(w - 2 * r, 0.01), max(h - 2 * r, 0.01),
                                boxstyle=f"round,pad={r}", **kw))


def draw(ax, mirror=False, bottom=False):
    sx = -1 if mirror else 1
    tx, zf, zb = silhouette()
    # raised gimbal bezel rings (separate clip-in parts) on the front
    for s in (-1, 1):
        x0, x1 = s * L.GX - L.G_BEZEL[1], s * L.GX + L.G_BEZEL[1]
        rbox(ax, sx * min(x0, x1) if not mirror else -max(x0, x1), 0.0, x1 - x0, G.BEZEL_RAISE, 0.6, fill=True, fc="#f3e3cf", ec=acc, lw=1.0)
    # body silhouette
    poly = list(zip(sx * tx, zf)) + list(zip(sx * tx[::-1], zb[::-1]))
    ax.add_patch(MP(poly, closed=True, fill=True, fc="#f4f4f4", ec=ink, lw=1.8, zorder=3))
    # tangent lines of the edge rounds + parting line
    xin = G.OUTLINE.bounds[2] - 6
    ax.plot([-xin, xin], [-G.FRONT_R, -G.FRONT_R], color=light, lw=0.7, zorder=4)
    ax.plot([-xin, xin], [ZS, ZS], color=mid, lw=0.9, ls=(0, (6, 3)), zorder=4)
    bl = np.nanmin(np.where(np.abs(X) <= G.SPINE_W / 2, ZB, np.nan), axis=0)[~np.all(np.isnan(ZB), axis=0)]
    lob = zb + G.EDGE_RB * 0.55                                        # visual tangent line of the lobe round
    sel = np.abs(tx) > G.SPINE_W / 2 + 4
    for side in (-1, 1):
        m = sel & (np.sign(tx) == side) & (np.abs(tx) < xin)
        ax.plot(sx * tx[m], lob[m], color=light, lw=0.7, zorder=4)
    # antenna block (tapered) and, on the top view, the paddle end-on with its hinge knuckles
    w0, w1, zb0, z1 = AB["w"], AB["w_top"], G.BACK_Z, AB["z"]
    ax.plot([-w0 / 2, -w1 / 2, w1 / 2, w0 / 2], [zb0, z1, z1, zb0], color=mid, lw=0.8, zorder=5)
    if not bottom:
        rbox(ax, -31.0, z1 - 1.0 - 7.2, 62.0, 7.2, 1.6, fill=True, fc="#e8e8e8", ec=ink, lw=1.1, zorder=6)
        for kx in (-31 + 62 / 3, 31 - 62 / 3):
            ax.plot([kx, kx], [z1 - 8.2, z1 - 1.0], color=mid, lw=0.8, zorder=7)
        ax.text(0, z1 - 12.5, "antenna (up), end-on", ha="center", va="center", fontsize=8, color=mid)
    # sticks on the front
    for s in (-1, 1):
        xc_ = sx * s * L.GX
        rbox(ax, xc_ - 1.6, G.BEZEL_RAISE, 3.2, 11.0, 0.4, fill=True, fc="#cfcfcf", ec=ink, lw=0.8, zorder=2)
        rbox(ax, xc_ - 4.2, G.BEZEL_RAISE + 11.0, 8.4, 6.8, 1.0, fill=True, fc="#d9d9d9", ec=ink, lw=0.9, zorder=2, hatch="////")
    if not bottom:
        # top-edge controls, cap faces seen from above (u along the edge, w along z)
        for nm, s, pos, kind in L.TOP_CTRL:
            p, t, n = L.CTRL_FR[nm]
            if kind == "roller":
                pp, no, tt, cc, RR = roller_geom()
                r = RR["d"] / 2
                rbox(ax, cc[0] - r, RR["zc"] - RR["t"] / 2, 2 * r, RR["t"], 0.4, fill=False, ec=mid, lw=0.7, ls="--", zorder=6)
                ox_ = [q for q in np.linspace(cc[0] - r, cc[0] + r, 200)
                       if not G.OUTLINE.contains(G.sg.Point(q, cc[1] + np.sqrt(max(0.0, r * r - (q - cc[0]) ** 2))))]
                if ox_:
                    rbox(ax, min(ox_), RR["zc"] - RR["t"] / 2, max(ox_) - min(ox_), RR["t"], 0.3, fill=True, fc="#1f5fbf", ec="#1f5fbf", lw=0.8, zorder=7)
                ax.text(cc[0], RR["zc"] + 4.0, "SD roller", ha="center", fontsize=8, color="#1f5fbf", zorder=8)
                continue
            if kind == "toggle":
                T = L.TOGGLE
                ax.add_patch(Circle((p[0], T["zc"]), T["nut"] / 2, fc="#d8d8d8", ec=mid, lw=0.8, zorder=6))
                for s_ in (-1, 1):
                    dz = T["lever"] * np.sin(np.radians(T["throw"])) * s_
                    ax.add_patch(Circle((p[0], T["zc"] + dz), T["ball"] / 2, fill=False, ec=light, lw=0.8, ls=":", zorder=7))
                ax.add_patch(Circle((p[0], T["zc"]), T["ball"] / 2, fc="#f0c9a0", ec=acc, lw=1.0, zorder=8))
                ax.text(p[0], T["zc"] - T["nut"] / 2 - 1.2, nm, ha="center", va="bottom", fontsize=8, color=mid, zorder=8)
                continue
            if kind == "slide":
                hu, hw = L.SL_SLOT
                rbox(ax, p[0] - hu * abs(t[0]), ZS - hw, 2 * hu * abs(t[0]), 2 * hw, 1.0, fill=True, fc="#d8d8d8", ec=mid, lw=0.7, zorder=6)
                cu, cw = L.SL_CAP
                rbox(ax, p[0] - cu / 2 * abs(t[0]), ZS - cw / 2, cu * abs(t[0]), cw, 1.2, fill=True, fc="#f0c9a0", ec=acc, lw=0.9, zorder=7)
            else:
                pts = [(p[0] + t[0] * u, ZS + w) for u, w in L.BTN_HEX]
                ax.add_patch(MP(pts, closed=True, fill=True, fc="#f0c9a0" if kind == "latch" else "#e6e6e6", ec=acc if kind == "latch" else mid, lw=0.9, zorder=6))
            ax.text(p[0], ZS + 10.5, nm, ha="center", va="top", fontsize=8, color=mid, zorder=8)
        # data USB-C on the top edge
        rbox(ax, L.UD_X - 4.47, L.UT_Z - 1.63, 8.94, 3.26, 1.6, fill=True, fc="#222", ec=ink, lw=0.8, zorder=6)
        ax.text(L.UD_X, L.UT_Z - 2.6, "USB-C", ha="center", va="bottom", fontsize=7, color=mid, zorder=8)
    else:
        # bottom-edge ports (mirrored as seen from below)
        rbox(ax, sx * L.UC_X - 4.47, L.UC_Z - 1.63, 8.94, 3.26, 1.6, fill=True, fc="#222", ec=ink, lw=0.8, zorder=6)
        ax.text(sx * L.UC_X, -24.5, "USB-C\ncharge", ha="center", va="center", fontsize=7, color=mid, zorder=8)
        rbox(ax, sx * L.SD_X - 6.25, L.SD_Z - 0.9, 12.5, 1.8, 0.5, fill=True, fc="#222", ec=ink, lw=0.8, zorder=6)
        ax.text(sx * L.SD_X, -24.5, "micro\nSD", ha="center", va="center", fontsize=7, color=mid, zorder=8)
        ax.add_patch(Circle((sx * L.JACK_X, L.JACK_Z), L.JACK_D / 2, fc="#222", ec=ink, lw=0.8, zorder=6))
        ax.text(sx * L.JACK_X, -24.5, "3.5 mm\njack", ha="center", va="center", fontsize=7, color=mid, zorder=8)
        ax.text(0, -31.0, "flat centre strip (18650 bay)", ha="center", fontsize=7.5, color=mid, zorder=8)
    # dimensions
    x0_, x1_ = tx.min(), tx.max()
    ax.annotate("", (x0_, 27), (x1_, 27), arrowprops=dict(arrowstyle="<->", lw=0.7))
    ax.text(0, 28.8, f"{x1_ - x0_:.1f} mm", ha="center", va="top", fontsize=8)
    zmin = float(np.nanmin(zb))
    ax.annotate("", (x1_ + 6, G.BEZEL_RAISE), (x1_ + 6, zmin), arrowprops=dict(arrowstyle="<->", lw=0.7))
    ax.text(x1_ + 7.5, (zmin + G.BEZEL_RAISE) / 2, f"{G.BEZEL_RAISE - zmin:.1f}\n(block)", va="center", fontsize=7.5)
    ax.annotate("", (-x1_ - 6, 0), (-x1_ - 6, G.BACK_Z), arrowprops=dict(arrowstyle="<->", lw=0.7))
    ax.text(-x1_ - 7.5, G.BACK_Z / 2, f"{-G.BACK_Z:.1f}\n(body)", va="center", ha="right", fontsize=7.5)
    ax.set_aspect("equal")
    ax.set_xlim(x0_ - 16, x1_ + 16); ax.set_ylim(31, AB["z"] - 16)          # inverted: back at the top
    ax.axis("off")


fig = plt.figure(figsize=(15, 13.5), dpi=150)
gs = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 0.62], hspace=0.12)
a1, a2, a3 = (fig.add_subplot(gs[i]) for i in range(3))
draw(a1)
a1.set_title("Top view: looking down at the top edge (back at the top, front face at the bottom)", fontsize=12)
draw(a2, mirror=True, bottom=True)
a2.set_title("Bottom view: looking up at the bottom edge (back at the top, left/right as seen from below)", fontsize=12)
if os.path.exists(CONCEPT_TOP):
    a3.imshow(plt.imread(CONCEPT_TOP)); a3.set_title("Your drawing: top view", fontsize=11)
a3.axis("off")
fig.text(0.5, 0.075,
         f"Accent = SB/SC latching caps, SE/SF toggle balls (dotted: lever throw) and the clip-in gimbal bezels (raised {G.BEZEL_RAISE:.0f} mm).  Grey = SA momentary.  Blue = SD roller.  Dashed = parting line.\n"
         f"Back: flat 18650 strip at {G.BACK_Z} mm, lobes easing {G.BACK_CURVE['rise']} mm forward, sides tucking in {G.BARREL} mm, R{G.EDGE_RB:.0f} lobe round, R{G.FRONT_R:.0f} front edge.",
         ha="center", fontsize=9, color=mid)
out = os.path.join(OUT, "views_top_bottom.png")
fig.savefig(out, bbox_inches="tight")
print("wrote", out)
