"""Fit + DFM check for the Pebble CAD: interference volumes (manifold3d), clearances, wall thickness, draft."""
import json, math, sys
import numpy as np, trimesh, manifold3d as m3
import shapely.geometry as sg
from layout import *

OUT = "out"


def comp_mesh(c):
    k = c["kind"]
    if k == "box":
        m = trimesh.creation.box(extents=c["s"]); m.apply_translation(c["c"])
    elif k == "rbox":
        sx, sy, sz = c["s"]; r = c["r"]
        poly = sg.box(-sx / 2 + r, -sy / 2 + r, sx / 2 - r, sy / 2 - r).buffer(r, resolution=8)
        m = trimesh.creation.extrude_polygon(poly, sz); m.apply_translation((0, 0, -sz / 2)); m.apply_translation(c["c"])
    elif k == "cyl":
        m = trimesh.creation.cylinder(radius=c["r"], height=c["h"], sections=48)
        if c["axis"] == "x":
            m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
        elif c["axis"] == "y":
            m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
        m.apply_translation(c["c"])
    elif k == "obox":
        m = trimesh.creation.box(extents=c["s"])
        m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(c["ang"]), [0, 0, 1]))
        m.apply_translation(c["c"])
    elif k == "poly":
        poly = c["poly"]
        for hx, hy in c.get("holes", []):
            poly = poly.difference(sg.Point(hx, hy).buffer(1.2 if (hx, hy) in CASE_SCREWS else 1.0, resolution=12))
        m = trimesh.creation.extrude_polygon(poly, c["z1"] - c["z0"]); m.apply_translation((0, 0, c["z0"]))
    return m


def to_man(m):
    m = m.copy(); m.merge_vertices()
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(m.vertices, dtype=np.float32), tri_verts=np.asarray(m.faces, dtype=np.uint32)))


BOX = {}


def ivol(a, b, key=None):
    try:
        r = a ^ b
        v = float(r.volume())
        if key and v > 0.3:
            m = r.to_mesh(); vp = np.asarray(m.vert_properties)[:, :3]
            BOX[key] = [np.round(vp.min(0), 1).tolist(), np.round(vp.max(0), 1).tolist()]
        return v
    except Exception:
        return float("nan")


def main():
    global shells, parts, M, comps, CM
    shells = {k: trimesh.load(f"{OUT}/{k}.stl") for k in ("front_shell", "back_shell")}
    parts = {k: trimesh.load(f"{OUT}/asm_{k}.stl") for k in ("battery_door", "key_cap", "trim_cap", "led_pipe", "lens", "button_cap", "bezel_ring", "power_cap", "antenna_paddle", "pot_knob", "button_lid")}
    M = {k: to_man(v) for k, v in {**shells, **parts}.items()}
    comps = {c["id"]: comp_mesh(c) for c in C}
    CM = {k: to_man(v) for k, v in comps.items()}

    # expected contacts / pass-throughs (not reported)
    skip_shell = {"PSL", "PSR", "TLs", "TRs", "SEk", "SFk", "SDk"}   # shafts, toggle bushings, roller rim pass through openings
    pair_ok = [("PCB", "SD"), ("PCB", "PFL"), ("PCB", "PFR"), ("PFL", "PSL"), ("PFR", "PSR"), ("PWRt", "PWRa"), ("JACK", "JACKb"), ("USBT", "PCB"), ("TL", "TLs"), ("TR", "TRs"),
               ("GL", "GLe"), ("GR", "GRe"), ("BT1", "B1"), ("BT1", "B2"), ("JACKb", "PCB"), ("USBB", "PCB"), ("JACK", "PCB"), ("SD", "SDk")]
    pair_ok += [(nm, nm + sfx) for nm, *_ in TOP_CTRL for sfx in ("k", "p")]
    pair_ok = {tuple(sorted(p)) for p in pair_ok}
    expect_part = {("TLs", "trim_cap"), ("TRs", "trim_cap"), ("PSL", "pot_knob"), ("PSR", "pot_knob")}          # the thumb caps sit on the sticks
    report = dict(component_vs_shell=[], component_vs_component=[], part_vs_shell=[], part_vs_component=[], clearance=[])
    for cid, cm in CM.items():
        for sk, sm in M.items():
            if cid in skip_shell and sk in shells:
                continue
            v = ivol(cm, sm, (cid, sk))
            if v > 0.5 and (cid, sk) not in expect_part:
                (report["component_vs_shell"] if sk in shells else report["part_vs_component"]).append(dict(a=cid, b=sk, mm3=round(v, 2), box=BOX.get((cid, sk))))
    ids = list(CM)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if tuple(sorted((a, b))) in pair_ok:
                continue
            ba, bb = comps[a].bounds, comps[b].bounds
            if np.any(ba[0] > bb[1]) or np.any(bb[0] > ba[1]):
                continue
            v = ivol(CM[a], CM[b])
            if v > 0.3:
                report["component_vs_component"].append(dict(a=a, b=b, mm3=round(v, 2)))
    for pk in parts:
        for sk in shells:
            v = ivol(M[pk], M[sk], (pk, sk))
            if v > 0.5:
                report["part_vs_shell"].append(dict(a=pk, b=sk, mm3=round(v, 2), box=BOX.get((pk, sk))))
    v = ivol(M["front_shell"], M["back_shell"], "fb"); report["front_vs_back_mm3"] = round(v, 2); report["front_vs_back_box"] = BOX.get("fb")

    # clearance of each internal component to the nearest shell surface
    both = trimesh.util.concatenate([shells["front_shell"], shells["back_shell"]])
    pq = trimesh.proximity.ProximityQuery(both)
    for cid, m in comps.items():
        if cid in skip_shell:
            continue
        pts = np.vstack([m.vertices, trimesh.sample.sample_surface(m, 400, seed=3)[0]])
        d = pq.signed_distance(pts)              # >0 inside shell material
        inside = (d > 0.05).mean()
        clear = float(np.abs(d).min())
        report["clearance"].append(dict(id=cid, min_gap_mm=round(clear, 2), pts_inside_material_pct=round(100 * inside, 1)))

    # wall thickness (shell walls only): rays inward from outer-surface samples
    wt = {}
    for k, m in shells.items():
        pts, fi = trimesh.sample.sample_surface(m, 4000, seed=5)
        nrm = m.face_normals[fi]
        outer_mask = np.abs(nrm[:, 2]) < 0.3                       # side walls
        o = pts[outer_mask] - nrm[outer_mask] * 0.01
        dirs = -nrm[outer_mask]
        loc, ri, ti = m.ray.intersects_location(o, dirs, multiple_hits=False)
        th = np.linalg.norm(loc - o[ri], axis=1)
        wt[k] = dict(samples=int(len(th)), p5=round(float(np.percentile(th, 5)), 2), median=round(float(np.median(th)), 2),
                     thin_lt_1p2_pct=round(100 * float((th < 1.2).mean()), 1))
        # draft: area of faces exactly parallel to the pull direction
        nz = np.abs(m.face_normals[:, 2])
        par = m.area_faces[nz < math.sin(math.radians(0.25))].sum()
        wt[k]["zero_draft_area_cm2"] = round(float(par) / 100, 1)
        wt[k]["total_area_cm2"] = round(float(m.area) / 100, 1)
    report["walls"] = wt
    json.dump(report, open(f"{OUT}/fitcheck.json", "w"), indent=1)
    print("component_vs_shell", report["component_vs_shell"])
    print("component_vs_component", report["component_vs_component"])
    print("part_vs_shell", report["part_vs_shell"], "part_vs_component", report["part_vs_component"])
    print("front_vs_back", report["front_vs_back_mm3"], report.get("front_vs_back_box"))
    tight = sorted(report["clearance"], key=lambda r: r["min_gap_mm"])[:12]
    print("tightest", tight)
    print("walls", json.dumps(wt))


if __name__ == '__main__':
    main()
