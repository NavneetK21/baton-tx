"""J5: can it really be put together? Moves whole sub-assemblies along their way in and looks for collisions.
  python3 check_assembly.py  (after build.py)"""
import numpy as np, trimesh, manifold3d as m3, json
from layout import *
from check import to_man
M = lambda k: to_man(trimesh.load(f"out/{k}.stl"))
F, B = M("front_shell"), M("back_shell")
bm = trimesh.load("../pcb/rev_k/board_bodies.stl"); bm.apply_translation((0, 0, PCB_Z_FRONT))
board, hold = m3.Manifold(), m3.Manifold()
for c in bm.split(only_watertight=False):
    try:
        e = c.extents
        if e[0] > 140 and e[1] > 100:
            continue
        h = c.convex_hull; x = m3.Manifold(m3.Mesh(np.asarray(h.vertices, np.float32), np.asarray(h.faces, np.uint32)))
        board = board + x
    except Exception:
        pass
pc = trimesh.creation.extrude_polygon(PCB_POLY, PCB_T); pc.apply_translation((0, 0, PCB_Z_BACK)); board = board + to_man(pc)


def sweep(name, mov, still, d, steps):
    out = {}
    for s in steps:
        x = mov.translate([d[0] * s, d[1] * s, d[2] * s]) ^ still
        if x.volume() > 0.05:
            b = x.bounding_box(); out[s] = [round(x.volume(), 1), [round(float(v), 1) for v in b]]
    print(name, "CLEAR" if not out else out); return out


Z = np.arange(0.0, 30.0, 0.5).round(2).tolist()
rep = dict(board=sweep("board into front shell (up from the back)", board, F, (0, 0, -1), Z),
           back=sweep("back shell onto front + board (snap hooks flex)", B, F + board, (0, 0, -1), Z))
for k in ("key_cap", "power_cap", "led_pipe"):
    rep[k] = sweep(k + " into front shell", M("asm_" + k), F, (0, 0, -1), Z)
oled = trimesh.creation.box(extents=(O_W, O_H, O_T)); oled.apply_translation((OX, OY, O_Z0 - O_T / 2))
rep["display"] = sweep("display into front shell", to_man(oled), F, (0, 0, -1), Z)
rep["door"] = sweep("door (last 0..3 mm is the latch)", M("battery_door"), B, (0, 0, -1), Z[1:])
# toggles: lowered in 8 mm behind the ring, then slid out through it (nut off)
import shells as S
for nm in ("SE", "SF"):
    p, t, n = S.CTRL_FR[nm]; Tg = TOGGLE
    body = S.fuse_all(S.uv_cyl(0, 0, -2.0, Tg["panel"], 3.0), [S.uv_box(-3.95, 3.95, Tg["panel"], Tg["panel"] + 14.5, -6.6, 6.6)])
    vs, fs = S.place(body, p, t).tessellate(0.05, 0.3); tm = to_man(trimesh.Trimesh([(v.x, v.y, v.z) for v in vs], fs))
    rep[nm + "_out"] = sweep(nm + " toggle through its ring", tm, B, (n[0], n[1], 0), np.arange(0.5, 8.5, 0.5).tolist())
    rep[nm + "_in"] = sweep(nm + " toggle lowered in", tm.translate([n[0] * 8, n[1] * 8, 0]), B, (0, 0, 1), Z)
json.dump(rep, open("out/assembly.json", "w"), indent=1, default=str)
