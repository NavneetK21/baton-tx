"""Rev J4 case vs the REAL rev K board: every 3D body of fab/rev-K/docs/baton_main.step (pcb/rev_k/board_bodies.stl,
made by pcb/rev_k_mech.py) placed at the board plane, checked against both shells and every loose part.
  python3 check_board.py      (after build.py)   -> out/board_check.json
Reports: interference (mm3) per board body, the tightest gaps, the board-edge gap to the inner wall, port alignment,
and the screw-boss keep-outs."""
import json, math, sys
import numpy as np, trimesh, shapely.geometry as sg
from layout import *
from check import to_man
from layout import PORT_MOUTH

OUT = "out"
bm = trimesh.load("../pcb/rev_k/board_bodies.stl")
bm.apply_translation((0, 0, PCB_Z_FRONT))
comps = bm.split(only_watertight=False)
bodies = BOARD["bodies"]


def label(c):
    lo, hi = c.bounds; cc = (lo + hi) / 2
    best, bd = None, 1e9
    for b in bodies:
        bc = np.array([(b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2, PCB_Z_FRONT + (b["z0"] + b["z1"]) / 2])
        inside = b["x0"] - 0.3 <= cc[0] <= b["x1"] + 0.3 and b["y0"] - 0.3 <= cc[1] <= b["y1"] + 0.3
        d = np.linalg.norm(bc - cc) - (100 if inside else 0)
        if d < bd:
            bd, best = d, b
    fp = min(FP.items(), key=lambda kv: math.hypot(kv[1]["x"] - cc[0], kv[1]["y"] - cc[1]))[0]
    return f'{best["model"][:40]}@{fp}'


shells = {k: trimesh.load(f"{OUT}/{k}.stl") for k in ("front_shell", "back_shell")}
parts = {k: trimesh.load(f"{OUT}/asm_{k}.stl") for k in ("battery_door", "key_cap", "trim_cap", "led_pipe", "lens", "button_cap",
                                                          "bezel_ring", "power_cap", "pot_knob")}
# board meshes from the STEP are not all closed, so no booleans: sample each body's surface (+ its vertices) and measure
# how deep any sample sits inside shell / part material (signed distance > 0 = inside; the shells and parts are watertight)
PQ = {k: trimesh.proximity.ProximityQuery(v) for k, v in {**shells, **parts}.items()}
EXPECT = {("SW_5Way", "trim_cap"), ("RK09K", "pot_knob"), ("SW_PUSH_6mm", "key_cap"), ("SW_PUSH_6mm", "power_cap")}
rep = dict(interference=[], expected_contact=[], tightest=[], n_bodies=len(comps))
gaps = []
for c in comps:
    if len(c.faces) < 4:
        continue
    lab = "PCB" if (c.extents[0] > 140 and c.extents[1] > 100) else label(c)
    pts = np.vstack([c.vertices[::max(1, len(c.vertices) // 1500)], trimesh.sample.sample_surface(c, 600, seed=1)[0]])
    if lab == "PCB":
        pts = pts[np.abs(pts[:, 2] - (PCB_Z_FRONT - PCB_T / 2)) < 2]
    gmin = 1e9
    for k, pq in PQ.items():
        m = shells.get(k) or parts[k]
        lo, hi = m.bounds
        sel = pts[np.all((pts > lo - 1.0) & (pts < hi + 1.0), axis=1)]
        if not len(sel):
            continue
        d = pq.signed_distance(sel)
        pen = float(d.max())
        if k in shells:
            gmin = min(gmin, -pen)
        if pen > 0.05:
            ent = dict(body=lab, against=k, depth=round(pen, 2), pts=int((d > 0.05).sum()))
            (rep["expected_contact"] if any(a in lab and b == k for a, b in EXPECT) else rep["interference"]).append(ent)
    if lab != "PCB" and gmin < 1e8:
        gaps.append(dict(body=lab, min_gap=round(gmin, 2)))
rep["tightest"] = sorted(gaps, key=lambda g: g["min_gap"])[:25]

# board edge to the inner wall at the board plane
zb = PCB_Z_FRONT - PCB_T / 2
inner = off(inner_inset(zb))
ring = sg.LineString(PCB_POLY.exterior.coords).segmentize(0.5)
dd = sorted((inner.exterior.distance(sg.Point(p)), p) for p in ring.coords)
rep["board_edge_gap"] = dict(min=round(dd[0][0], 2), at=[round(dd[0][1][0], 1), round(dd[0][1][1], 1)],
                             under_1p3=[[round(g, 2), round(p[0], 1), round(p[1], 1)] for g, p in dd if g < 1.3][::4])
rep["board_inside_wall"] = bool(inner.contains(PCB_POLY))

# ports: opening (shells.PORTS) vs connector mouth (STEP body bbox)
import shells as S
port_ref = {"top": [("USBT", "J3")], "bottom": [("USBB", "J1"), ("USD", "J5"), ("JACKb", "J6")]}
cmap = {c["id"]: c for c in C}
rep["ports"] = []
for (x, side, w, h, zc, r, kind), cid in zip(S.PORTS, ("USBT", "USBB", "USD", "JACKb")):
    c = cmap[cid]
    mouth_y = c["c"][1] + (c["s"][1] / 2 if side == "top" else -c["s"][1] / 2)
    wall_in = inner_top_y(x) if side == "top" else inner_bottom_y(x)
    outer = max(g.y for g in [OUTLINE.exterior.intersection(sg.LineString([(x, 20), (x, -60)]))]) if side == "top" else \
        min(g.y for g in getattr(OUTLINE.exterior.intersection(sg.LineString([(x, -50), (x, -130)])), "geoms", [OUTLINE.exterior.intersection(sg.LineString([(x, -50), (x, -130)]))]))
    rep["ports"].append(dict(port=cid, dx=round(x - c["c"][0], 2), dz=round(zc - c["c"][2], 2), opening=[w, h],
                             body=[round(c["s"][0], 2), round(c["s"][2], 2)], mouth_to_inner_wall=round(abs(wall_in - mouth_y), 2),
                             mouth_recess_from_outer_face=round(abs(outer - mouth_y), 2)))

# screw-boss keep-outs: front standoff d6.6, back boss d7.0 on H1-H4 must be free of board parts
rep["boss_keepout"] = []
for (hx, hy), nm in zip(CASE_SCREWS, ("H1", "H2", "H3", "H4")):
    for b in bodies:
        if b["x1"] - b["x0"] > 140:
            continue
        box = sg.box(b["x0"], b["y0"], b["x1"], b["y1"])
        front = b["z1"] > 0.05
        r = 3.3 if front else 3.5
        d = box.distance(sg.Point(hx, hy))
        if d < r:
            rep["boss_keepout"].append(dict(hole=nm, body=b["model"][:30], side="front" if front else "back", dist=round(d, 2)))
# J4b plug test: a plug fully seated in each port. Its body (overmould) starts 0.3 mm outside the connector mouth and
# runs 25 mm out; it must not touch either shell. USB-C overmould 12.4 x 6.5 (common) and 12.0 x 6.0 (slim);
# 3.5 mm jack plug body d8; microSD: a 3 x 3 mm fingertip/nail pad reaching the card end.
PLUGS = {"USBT": [(12.4, 6.5), (12.0, 6.0)], "USBB": [(12.4, 6.5), (12.0, 6.0)], "JACKb": [(8.0, 8.0)], "USD": [(11.0, 1.0)]}
rep["plugs"] = []
for (x, side, w, h, zc, r, kind), cid in zip(S.PORTS, ("USBT", "USBB", "USD", "JACKb")):
    for pw, ph in PLUGS[cid]:
        sgn = 1.0 if side == "top" else -1.0
        y0 = PORT_MOUTH[cid] + sgn * 0.3
        if cid == "JACKb":
            box = trimesh.creation.cylinder(radius=pw / 2, height=25.0, sections=64)
            box.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (1, 0, 0)))
        else:
            rr = 1.5 if cid != "USD" else 0.3          # overmoulds are rounded rectangles (r ~1.5-3)
            prof = sg.box(-pw / 2, -ph / 2, pw / 2, ph / 2).buffer(-rr).buffer(rr, resolution=8)
            box = trimesh.creation.extrude_polygon(prof, 25.0)
            box.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, (1, 0, 0)))   # z(extrude) -> -y
            box.apply_translation((0, 12.5, 0))
            box.apply_transform(np.eye(4))
        box.apply_translation((x, y0 + sgn * 12.5, zc) if cid == "JACKb" else (x, y0 + sgn * 12.5 - 0.0, zc))
        pts = np.vstack([box.vertices, trimesh.sample.sample_surface_even(box, 4000, seed=2)[0]])
        worst = max(float(PQ[k].signed_distance(pts).max()) for k in ("front_shell", "back_shell"))
        rep["plugs"].append(dict(port=cid, plug=[pw, ph], seats=worst <= 0.0, overlap=round(max(worst, 0.0), 2),
                                 margin=round(-worst, 2) if worst <= 0 else None))
json.dump(rep, open(f"{OUT}/board_check.json", "w"), indent=1)
print(json.dumps(rep, indent=1))
