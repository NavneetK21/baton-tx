"""Rev J3: the top (shoulder) controls with REAL parts, checked in 2D against the board, the gimbals and the case wall.

Parts (cheap and stocked in India, Dec 2026; dimensions from the shops' and makers' listings, worst case where they disagree):
  SE / SF  MTS-103 mini toggle ON-OFF-ON (Daier / generic; Robu, Flyrobo ~Rs 32, Robocraze)
           body 13.2 (along the throw) x 7.9 x 10.0 deep, M6x0.75 bushing 9.0 long, lever 9.5 x dia 3, solder lugs ~4.5,
           max panel 5-6 mm; nut M6x0.75 ~8 AF x 2 (ASSUMED: measure)
  SB / SC  5.8 x 5.8 mm 6-pin self-locking push switch (generic / XKB PB22E type; Hubtronics ~Rs 5, Robu)
           body 5.8 x 5.8, total 10.2-10.3 incl. plunger (plunger ~3.0 ASSUMED), pins 3.5-4.0, 2 rows x 3
  SA       5.8 x 5.8 mm 6-pin NON-locking push switch (TC-64 type; Rajiv Electronics, Robu): same body, ~8.0 total
  SD       B103 10k 16 x 2 mm dial (thumbwheel) pot, 3 pins over 10.8 mm (Probots Rs 39, Kitsguru): ~6 mm tall (ASSUMED body 12 x 10)
Buy 2 of each first and measure them: the 5.8 mm switch heights differ between makers (8 / 10.2 / 10.3 / 13 mm seen).

2D only (owner): uses cad/layout.py (frames, crown profile, gimbal envelopes) and pcb/rev_j/board_in_case.json; no 3D rebuild.
Writes pcb/rev_j/top_controls_2d.png and top_controls.json.
"""
import json, os, sys, math
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "cad")))
import layout as L

OUTD = os.path.join(HERE, "rev_j")
B = json.load(open(os.path.join(OUTD, "board_in_case.json")))
board = sg.Polygon(B["outline_cad"])
C = {d["id"]: d for d in L.C}

PARTS = {
    "toggle": dict(name="MTS-103 mini toggle, ON-OFF-ON", shop="Robu / Flyrobo / Robocraze", price="Rs 20-35",
                   body=(7.9, 10.0, 13.2), bush_d=6.0, bush_l=9.0, nut_af=8.0, nut_t=2.0, lever=9.5, lever_d=3.0, lug=4.5,
                   panel=5.0, throw=25.0),
    "latch": dict(name="5.8 x 5.8 mm 6-pin self-locking push switch", shop="Hubtronics / Robu", price="Rs 5",
                  body=5.8, total=10.3, plunger=3.0, pins=4.0, pins_bent=1.5),
    "push": dict(name="5.8 x 5.8 mm 6-pin non-locking push switch", shop="Rajiv Electronics / Robu", price="Rs 5-10",
                 body=5.8, total=8.0, plunger=3.0, pins=4.0, pins_bent=1.5),
    "roller": dict(name="B103 10k 16 x 2 mm dial potentiometer, 3 pins", shop="Probots / Kitsguru", price="Rs 39",
                   wheel_d=16.0, wheel_t=2.0, height=6.0, body=(12.0, 10.0), pins_span=10.8),
}
GAP_MIN = 0.5
BOARD_BACK, BOARD_FRONT = L.PCB_Z_BACK, L.PCB_Z_FRONT
FRONT_CEIL = BOARD_FRONT + 7.9

# toggle: body top 0.5 below the board back; bushing seat at v = panel (wall 2.0 + inner boss to 5 mm panel)
T = PARTS["toggle"]
T_ZC = BOARD_BACK - 1.5 - T["body"][2] / 2   # J3c: body top 1.5 mm under the board back (was 0.5) so J3's trimmed shell legs clear SE
BTN_ZC = L.Z_SPLIT + L.BTN_W0


def frame(nm):
    p, t, n = L.CTRL_FR[nm]
    return np.array(p[:2], float), np.array(t[:2], float), np.array(n[:2], float)


def lbox(nm, u0, u1, v0, v1):
    p, t, n = frame(nm)
    pts = [p + t * u + n * v for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    return sg.Polygon(pts)


def pieces(nm, kind):
    """(label, plan polygon, z0, z1, colour) for one control; v = mm inward from the case outline along the frame normal"""
    out = []
    if kind == "toggle":
        bw, bd, bz = T["body"]
        v_seat = T["panel"]
        out.append(("lever (outside)", lbox(nm, -T["lever_d"] / 2, T["lever_d"] / 2, v_seat - T["bush_l"] - T["lever"], v_seat - T["bush_l"]),
                    T_ZC - T["lever"] * math.sin(math.radians(T["throw"])) - 1.5, T_ZC + T["lever"] * math.sin(math.radians(T["throw"])) + 1.5, "#555"))
        out.append(("nut (outside)", lbox(nm, -T["nut_af"] / 2, T["nut_af"] / 2, -T["nut_t"], 0.0), T_ZC - 4.6, T_ZC + 4.6, "#777"))
        out.append(("bushing M6", lbox(nm, -T["bush_d"] / 2, T["bush_d"] / 2, v_seat - T["bush_l"], v_seat), T_ZC - 3.0, T_ZC + 3.0, "#999"))
        out.append(("body", lbox(nm, -bw / 2, bw / 2, v_seat, v_seat + bd), T_ZC - bz / 2, T_ZC + bz / 2, "#c0392b"))
        out.append(("lugs", lbox(nm, -1.5, 1.5, v_seat + bd, v_seat + bd + T["lug"]), T_ZC - 5.9, T_ZC + 5.9, "#e67e22"))
        p_, t_, n_ = frame(nm)
        cen = -1.0 if np.dot(t_, -p_) < 0 else 1.0        # +u or -u points toward the board centre
        u0, u1 = (-bw / 2, bw / 2 + 2.0) if cen > 0 else (-bw / 2 - 2.0, bw / 2)
        out.append(("wire exit (toward the centre)", lbox(nm, u0, u1, v_seat + bd + T["lug"], v_seat + bd + T["lug"] + 1.5),
                    T_ZC - 5.9, T_ZC + 5.9, "#f5b041"))
    elif kind in ("latch", "push"):
        P_ = PARTS[kind]
        h = P_["body"] / 2
        v_pl = L.BTN_VPT
        v_body = v_pl + P_["plunger"]
        v_end = v_pl + P_["total"]
        out.append(("plunger", lbox(nm, -1.3, 1.3, v_pl, v_body), BTN_ZC - 1.3, BTN_ZC + 1.3, "#999"))
        out.append(("body", lbox(nm, -h, h, v_body, v_end), BTN_ZC - h, BTN_ZC + h, "#c0392b"))
        if nm == "SA":       # corner switch: pins bent SIDEWAYS (wires run along the wall), not further in toward the gimbal
            p_, t_, n_ = frame(nm)
            side = 1.0 if np.dot(t_, -p_) > 0 else -1.0
            u0, u1 = (h, h + P_["pins_bent"] + 1.5) if side > 0 else (-h - P_["pins_bent"] - 1.5, -h)
            out.append(("pins bent sideways + wires", lbox(nm, u0, u1, v_body + 0.5, v_end + 0.5), BTN_ZC - h - 0.5, BTN_ZC + h + 0.5, "#e67e22"))
        else:
            out.append(("pins bent 90 + wires", lbox(nm, -h - 0.5, h + 0.5, v_end, v_end + P_["pins_bent"] + 1.5), BTN_ZC - h - 0.5, BTN_ZC + h + 0.5, "#e67e22"))
    elif kind == "roller":
        R = PARTS["roller"]
        rc = np.array(L.roller_centre(), float)
        wheel = sg.Point(*rc).buffer(R["wheel_d"] / 2, 64)
        z_top = BOARD_FRONT + R["height"]
        out.append(("wheel", wheel, z_top - R["wheel_t"], z_top, "#16a085"))
        p, t, n = frame(nm)
        bw, bh = R["body"]
        body = sg.Polygon([rc + t * u + n * v for u, v in ((-bw / 2, -bh / 2), (bw / 2, -bh / 2), (bw / 2, bh / 2), (-bw / 2, bh / 2))])
        out.append(("body (on the board front)", body, BOARD_FRONT, z_top - R["wheel_t"], "#117864"))
    return out


# obstacles: (label, plan polygon, z0, z1)
OBST = []
for gid in ("GL", "GR"):
    d = C[gid]; (x, y, z), (w, h, t) = d["c"], d["s"]
    OBST.append((f"gimbal {gid[1]} body", sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), z - t / 2, z + t / 2))
for pid in ("PFL", "PFR"):
    d = C[pid]; (x, y, z), (w, h, t) = d["c"], d["s"]
    OBST.append((f"{pid} pot", sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), z - t / 2, z + t / 2))
    OBST.append((f"{pid} legs under the board", sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), BOARD_BACK - 1.5, BOARD_BACK))
OBST.append(("board", board, BOARD_BACK, BOARD_FRONT))
# top USB-C J3 (HRO TYPE-C-31-M-12, top-mount): 4 through-hole shell legs, TRIMMED to <= 1.0 mm out of the board back (incl. solder)
d = C["USBT"]; (x, y, z), (w, h, t) = d["c"], d["s"]
OBST.append(("J3 USB-C shell legs under the board", sg.box(x - 4.9, y - 2.8, x + 4.9, y + 1.6), BOARD_BACK - 1.0, BOARD_BACK))
for pd in B["wire_pads"]:
    (x, y), (w, h) = pd["cad"], pd["size"]
    OBST.append((f"pads {pd['id']} (+ solder)", sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), BOARD_BACK - 1.0, BOARD_BACK))


def gap(a, b):
    (pa, za0, za1), (pb, zb0, zb1) = a, b
    zo = min(za1, zb1) - max(za0, zb0)          # >0: overlap in z
    dxy = pa.distance(pb)
    if zo > 0:
        if dxy > 0:
            return dxy
        return -pa.intersection(pb).area ** 0.5 if pa.intersection(pb).area > 0 else 0.0
    return math.hypot(dxy, -zo)                  # apart in z (and maybe in plan too)


rows, problems = [], []
for nm, s_, pos, kind in L.TOP_CTRL:
    for lab, poly, z0, z1, col in pieces(nm, kind):
        if lab.startswith(("lever", "nut")) or (kind == "roller" and False):
            continue
        for olab, opoly, oz0, oz1 in OBST:
            if kind == "roller" and olab == "board":
                continue                                    # it is soldered on it
            if olab.startswith("pads") and kind != "toggle" and kind not in ("latch", "push"):
                continue
            if lab.startswith("wire exit") and olab.startswith("pads"):
                continue                                    # the wires go to those pads
            g = gap((poly, z0, z1), (opoly, oz0, oz1))
            if g < 4.0:
                rows.append((nm, lab, olab, round(g, 2)))
                if g < GAP_MIN and not olab.startswith("pads"):
                    problems.append(f"{nm} {lab} vs {olab}: {g:.2f} mm")
# case skin: inner wall at the body ends (v = crown(z) + wall); inner back face
for nm, s_, pos, kind in L.TOP_CTRL:
    if kind == "toggle":
        bz0 = T_ZC - T["body"][2] / 2
        inner = max(L.crown(z) for z in np.linspace(bz0, T_ZC + T["body"][2] / 2, 20)) + L.WALL
        rows.append((nm, "body seat", "inner wall (v)", round(T["panel"] - inner, 2)))
        rows.append((nm, "body bottom", "back inner face (z)", round(bz0 - L.BACK_IN, 2)))
    if kind == "roller":
        R = PARTS["roller"]
        rows.append((nm, "wheel top", "front shell ceiling (z)", round(FRONT_CEIL - (BOARD_FRONT + R["height"]), 2)))
        p_, t_, n_ = frame(nm)
        vc = float(np.dot(np.array(L.roller_centre(), float) - p_, n_))
        v_body = vc - R["body"][1] / 2
        wall_in = max(L.crown(z) for z in np.linspace(BOARD_FRONT, BOARD_FRONT + R["height"], 8)) + L.ROLLER["wall_min"]
        rows.append((nm, "body edge (12 x 10 ASSUMED)", "wall pocket at wall_min (v)", round(v_body - wall_in, 2)))
        vb = next(v for v in np.arange(0, 40, 0.05) if board.contains(sg.Point(*(p_ + n_ * v))))
        rows.append((nm, "body overhang past the board edge", "(info, mm)", round(vb - v_body, 2)))

summary = dict(parts=PARTS, toggle_zc=round(T_ZC, 2), button_zc=BTN_ZC, gap_min=GAP_MIN,
               gaps=[dict(ctrl=a, piece=b, against=c, mm=d) for a, b, c, d in rows], problems=problems)
json.dump(summary, open(os.path.join(OUTD, "top_controls.json"), "w"), indent=1)

# ---------------------------------------------------------------- 2D drawing: plan view + three sections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Rectangle

fig = plt.figure(figsize=(24, 15), dpi=130)
ax = fig.add_axes([0.02, 0.42, 0.96, 0.53])
ax.add_patch(MP(list(L.OUTLINE.exterior.coords), closed=True, fc="#e9e9e9", ec="#555", lw=1.3, zorder=0))
inner = L.off(L.WALL + L.crown(BOARD_BACK - 6))
ax.add_patch(MP(list(inner.exterior.coords), closed=True, fc="#f7f7f7", ec="#999", lw=0.8, ls="--", zorder=0))
ax.add_patch(MP(list(board.exterior.coords), closed=True, fc="#2e7d4f", ec="#0f3d22", lw=1.4, alpha=0.55, zorder=1))
for olab, opoly, oz0, oz1 in OBST:
    if olab.startswith("gimbal"):
        ax.add_patch(MP(list(opoly.exterior.coords), closed=True, fc="#d5d8dc", ec="#333", lw=1.0, zorder=2))
        ax.text(opoly.centroid.x, opoly.centroid.y, olab + "\n(z %.1f..%.1f)" % (oz0, oz1), ha="center", va="center", fontsize=8, zorder=3)
    elif olab.endswith("pot"):
        ax.add_patch(MP(list(opoly.exterior.coords), closed=True, fc="#f5b041", ec="k", lw=0.6, alpha=0.8, zorder=3))
        ax.text(opoly.centroid.x, opoly.centroid.y, olab.split()[0], ha="center", va="center", fontsize=7, zorder=4)
    elif olab.startswith("pads"):
        ax.add_patch(MP(list(opoly.exterior.coords), closed=True, fc="#d4ac0d", ec="#6e5b06", lw=0.6, zorder=6))
        ax.text(opoly.centroid.x, opoly.bounds[1] - 1.2, olab.split()[1], ha="center", va="top", fontsize=7, color="#6e5b06", zorder=6)
for nm, s_, pos, kind in L.TOP_CTRL:
    for lab, poly, z0, z1, col in pieces(nm, kind):
        ax.add_patch(MP(list(poly.exterior.coords), closed=True, fc=col, ec="k", lw=0.5, alpha=0.75, zorder=5))
    p, t, n = frame(nm)
    tp = p - n * 6.5 if kind != "roller" else p - n * 3.0
    ax.text(tp[0], tp[1] + (1.5 if kind != "roller" else 0), f"{nm}\n{PARTS[kind]['name'].split(',')[0]}", ha="center", va="bottom", fontsize=7.5,
            fontweight="bold", color="#922b21", zorder=7)
ax.set_aspect("equal"); ax.set_xlim(-84, 84); ax.set_ylim(-46, 14); ax.axis("off")
ax.set_title("Top controls with the real parts, PLAN view from the front (all switch bodies sit BEHIND the board; the dial pot sits ON its front)\n"
             "red = body, orange = lugs / pins, light orange = wire exit, grey = bushing / plunger; nut and lever outside the case",
             fontsize=11)

# sections (v inward from the outline, z up): toggle SE, latch SB, roller SD
def section(axs, nm, kind, title):
    zs = np.linspace(L.BACK_Z, L.FRONT_Z, 200)
    outer = [L.crown(z) for z in zs]
    innr = [L.crown(z) + L.WALL for z in zs]
    axs.fill_betweenx(zs, [-10] * len(zs), outer, color="white")
    axs.fill_betweenx(zs, outer, innr, color="#bdbdbd", zorder=1)
    axs.axhline(L.FRONT_IN, color="#bdbdbd", lw=6, zorder=1)
    axs.axhline(L.BACK_IN, color="#bdbdbd", lw=6, zorder=1)
    p, t, n = frame(nm)
    vb = 0
    for v in np.arange(0, 40, 0.05):
        q = p + n * v
        if board.contains(sg.Point(*q)):
            vb = v; break
    axs.add_patch(Rectangle((vb, BOARD_BACK), 40, BOARD_FRONT - BOARD_BACK, fc="#2e7d4f", ec="#0f3d22", zorder=2))
    axs.text(vb + 14, (BOARD_BACK + BOARD_FRONT) / 2, "board", color="white", fontsize=8, va="center", zorder=3)
    g = C["GL" if p[0] < 0 else "GR"]
    gy_top = g["c"][1] + g["s"][1] / 2
    # where the gimbal envelope starts along this normal
    vg = next((v for v in np.arange(0, 60, 0.05) if sg.box(g["c"][0] - g["s"][0] / 2, g["c"][1] - g["s"][1] / 2, g["c"][0] + g["s"][0] / 2, gy_top).contains(sg.Point(*(p + n * v)))), None)
    if vg is not None:
        axs.add_patch(Rectangle((vg, g["c"][2] - g["s"][2] / 2), 40, g["s"][2], fc="#d5d8dc", ec="#333", zorder=2))
        axs.text(vg + 3, g["c"][2] - 8, "gimbal body", fontsize=8, zorder=3)
    for lab, poly, z0, z1, col in pieces(nm, kind):
        if kind == "roller":
            continue
        uv = [(np.dot(np.array(c_) - p, t), np.dot(np.array(c_) - p, n)) for c_ in poly.exterior.coords]
        v0, v1 = min(v for u, v in uv), max(v for u, v in uv)
        axs.add_patch(Rectangle((v0, z0), v1 - v0, z1 - z0, fc=col, ec="k", lw=0.6, alpha=0.85, zorder=4))
        if v1 - v0 > 1.4 and z1 - z0 > 2:
            axs.text((v0 + v1) / 2, (z0 + z1) / 2, lab.split(" (")[0], ha="center", va="center", fontsize=6.5, rotation=90 if v1 - v0 < 4 else 0, zorder=5)
    if kind == "roller":
        R = PARTS["roller"]
        rc = np.array(L.roller_centre(), float)
        vc = np.dot(rc - p, n)
        zt = BOARD_FRONT + R["height"]
        axs.add_patch(Rectangle((vc - R["wheel_d"] / 2, zt - R["wheel_t"]), R["wheel_d"], R["wheel_t"], fc="#16a085", ec="k", zorder=4))
        axs.add_patch(Rectangle((vc - R["body"][1] / 2, BOARD_FRONT), R["body"][1], zt - R["wheel_t"] - BOARD_FRONT, fc="#117864", ec="k", zorder=4))
        axs.text(vc, zt - 1, "wheel 16 x 2", ha="center", va="center", fontsize=7, color="white", zorder=5)
        axs.annotate(f"rim proud of the outline: {R['wheel_d'] / 2 - vc:.1f} mm", xy=(vc - R["wheel_d"] / 2, zt - 1), xytext=(vc - 14, zt + 3),
                     fontsize=7.5, arrowprops=dict(arrowstyle="->", lw=0.7))
    axs.axvline(0, color="#555", lw=0.8, ls=":")
    axs.set_xlim(-22 if kind == "toggle" else -8, 30); axs.set_ylim(L.BACK_Z - 1, 3)
    axs.set_aspect("equal"); axs.set_xlabel("mm inward from the case outline"); axs.set_ylabel("z (mm), front face = 0")
    axs.set_title(title, fontsize=9.5)
    axs.grid(alpha=0.25)


s1 = fig.add_axes([0.03, 0.04, 0.24, 0.34]); section(s1, "SE", "toggle", "SE / SF section: MTS-103 toggle, body top 1.5 under the board\n5 mm panel (2 mm wall + inner boss), nut + 4 mm thread + 9.5 mm lever outside")
s2 = fig.add_axes([0.29, 0.04, 0.22, 0.34]); section(s2, "SB", "latch", "SB / SC section: 5.8 mm self-locking switch (10.3 tall)\nSA: same body, non-locking (8 tall)")
s3 = fig.add_axes([0.53, 0.04, 0.22, 0.34]); section(s3, "SD", "roller", "SD section: 16 x 2 mm dial pot (6 tall) on the board front")
txt = "Clearances (mm, worst case):\n" + "\n".join(f"{a}: {b} vs {c}: {d}" for a, b, c, d in sorted(rows, key=lambda r: r[3])[:14])
txt += "\n\nUnder 0.5 mm:\n" + ("none" if not problems else "\n".join(problems))
fig.text(0.765, 0.385, txt, fontsize=7.0, va="top", family="monospace", wrap=True)
fig.savefig(os.path.join(OUTD, "top_controls_2d.png"))
print(json.dumps(dict(toggle_zc=summary["toggle_zc"], problems=problems, tightest=sorted(rows, key=lambda r: r[3])[:12]), indent=1))
