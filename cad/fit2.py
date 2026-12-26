"""Functional fit: running clearance of moving parts in their holes, and snap-arm flex space."""
import numpy as np, trimesh, json
import cadquery as cq
import shells as S
from layout import *
from check import comp_mesh, to_man
F = trimesh.load("out/front_shell.stl"); Fm = to_man(F)
Bk = trimesh.load("out/back_shell.stl")
pq = trimesh.proximity.ProximityQuery(F)
pqb = trimesh.proximity.ProximityQuery(Bk)
out = {}
def gap(name, mesh, mask_fn):
    pts, _ = trimesh.sample.sample_surface_even(mesh, 8000, seed=2)
    sel = pts[mask_fn(pts)]
    d = pq.signed_distance(sel)          # >0 inside shell material
    out[name] = dict(n=int(len(sel)), min_gap=round(float(-d.max()), 3))
for k in ("key_cap", "trim_cap", "power_cap", "led_pipe"):          # rev J: no scroll wheel
    m = trimesh.load(f"out/asm_{k}.stl")
    gap(k + " (in face hole)", m, lambda p: p[:, 2] > FRONT_IN + 0.05)


def tess(sol):
    vs, fs = sol.tessellate(0.02, 0.2)
    return trimesh.Trimesh([(v.x, v.y, v.z) for v in vs], fs)


def ring_gap(name, sol, nm):
    """min gap between a top cap and both shells, for cap points that sit in the wall opening (local v < WALL)"""
    m = tess(sol)
    p0, t0, n0 = CTRL_FR[nm]
    pts, _ = trimesh.sample.sample_surface_even(m, 6000, seed=3)
    v = (pts[:, :2] - p0) @ n0
    sel = pts[(v < WALL - 0.05) & (v > -0.2)]
    d = np.maximum(pq.signed_distance(sel), pqb.signed_distance(sel))
    out[name] = dict(n=int(len(sel)), min_gap=round(float(-d.max()), 3))


for nm, s_, u_, kind in TOP_CTRL:
    if kind in ("toggle", "roller"):
        continue
    if kind == "slide":
        for sh in (-SL_TRAVEL, 0.0, SL_TRAVEL):
            ring_gap(f"slide_cap {nm} at {sh:+.0f} mm", S.slide_cap(nm, sh), nm)
    else:
        ring_gap(f"button_cap {nm}", S.btn_cap(nm), nm)
        ring_gap(f"button_cap {nm} pressed {BTN_TRAVEL} mm", S.btn_cap(nm).translate(cq.Vector(*(np.append(CTRL_FR[nm][2], 0) * BTN_TRAVEL))), nm)
# snap arm flex: arm moved 1.0 mm inward must not hit components
CM = {c["id"]: to_man(comp_mesh(c)) for c in C}
hits = []
for (x, y) in SNAPS:
    p, t, n = S.frame_at(x, y, WALL)
    arm = S.s_local_box(p, t, -3.0, 3.0, 1.55, 2.6, Z_SPLIT - LAP_H - 0.3, Z_SPLIT + 5.35)   # swept volume of a 1.05 mm flex
    vs, fs = arm.tessellate(0.05, 0.3)
    am = to_man(trimesh.Trimesh([(v.x, v.y, v.z) for v in vs], fs))
    for cid, cm in CM.items():
        v = (am ^ cm).volume()
        if v > 0.05: hits.append((x, y, cid, round(v, 2)))
    v = (am ^ Fm).volume()
    if v > 0.05: hits.append((x, y, "front_shell", round(v, 2)))
out["snap_flex_hits"] = hits
print(json.dumps(out, indent=1))
json.dump(out, open("out/fit2.json", "w"), indent=1)


# folding antenna: sweep the paddle 0..180 deg about its hinge, check it never cuts either shell (stubs sit in the lugs)
def tm(sol):
    vs, fs = sol.tessellate(0.05, 0.3)
    return trimesh.Trimesh([(v.x, v.y, v.z) for v in vs], fs)


Bm = to_man(Bk)
sweep = {}
for ang in range(0, 181, 15):
    pad = S.antenna_paddle(float(ang))  # positive angle = folding backward
    hits = []
    for nm_, shm in (("front", Fm), ("back", Bm)):
        inter = to_man(tm(pad)) ^ shm
        hits.append(round(float(inter.volume()), 3))
    sweep[ang] = hits
out["antenna_sweep_mm3_front_back"] = sweep
print("antenna sweep", sweep)
json.dump(out, open("out/fit2.json", "w"), indent=1)
