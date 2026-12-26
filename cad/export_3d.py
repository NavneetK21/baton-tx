"""Exports the J5 case, part by part, for the interactive 3D build (python3 export_3d.py OUTDIR, after build.py).
Shells, door, panel and antenna keep the case axes; repeated parts are exported once about their own origin.
places.json has where each copy goes. Bought parts (gimbals, toggles, cells, display) are reference envelopes."""
import json, sys, os
import numpy as np, trimesh, manifold3d as m3
import shells as S
from shells import *
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)


def save(name, sol, tol=0.05, ang=0.25):
    cq.exporters.export(sol, f"{OUT}/{name}.stl", tolerance=tol, angularTolerance=ang)
    m = trimesh.load(f"{OUT}/{name}.stl"); print(name, len(m.faces), m.is_watertight)


rd = lambda n: cq.importers.importStep(f"out/{n}.step").val()
for n in ("front_shell", "back_shell", "battery_door", "lens"):
    save(n, rd(n), 0.06, 0.3)
save("antenna", antenna_paddle(180.0))
for n in ("key_cap", "arrow_cap", "enter_cap", "trim_cap", "led_pipe", "bezel_ring", "pot_knob"):
    save(n, rd(n), 0.04, 0.25)
save("power_cap", rd("power_cap").translate(V(-PWR[0], -PWR[1], 0)))
flip = arrow = None
# top buttons and toggles about the wall frame's origin (u along the wall, v inward)
org, ex = np.zeros(2), np.array([1.0, 0.0])
fr0 = S.CTRL_FR["SB"]; S.CTRL_FR["SB"] = (org, ex, np.array([0.0, 1.0])); save("button_cap", btn_cap("SB")); S.CTRL_FR["SB"] = fr0
save("button_lid", button_lid(1)); save("button_lid_right", button_lid(-1))
T = TOGGLE; zc = T["zc"]
body = fuse_all(uv_cyl(0, 0, -2.0, T["panel"], 3.0), [
    s_boxz(-3.95, 3.95, T["panel"], T["panel"] + 10.0, zc - 6.6, zc + 6.6)] +
    [s_boxz(-1.0, 1.0, T["panel"] + 9.9, T["panel"] + 14.5, zc + d - 0.4, zc + d + 0.4) for d in (-4.7, 0.0, 4.7)])
save("toggle_body", body.cut(cq.Solid.makeCone(3.0, 0.9, 4.0, V(0, -2.01, zc), V(0, 1, 0))))
save("toggle_nut", cq.Workplane("XZ", origin=(0, 0, zc)).polygon(6, T["nut"] / 0.866).circle(3.05).extrude(2.0).val())
save("toggle_lever", cq.Solid.makeCone(1.5, 0.9, 11.0, V(0, -2.0 - T["lever"], zc), V(0, 1, 0)).fuse(cq.Solid.makeSphere(1.5, V(0, -2.0 - T["lever"], zc), V(0, 0, 1), -90, 90, 360)).clean())
# gimbal: base (ears + body with a ball cavity) and the stick, about the gimbal's centre
ZB = -13.6
ears = s_rrect(0, 0, G_EAR[0], G_EAR[1], 3.0, G_FL - G_EAR[2], G_FL)
gb = fuse_all(ears, [s_rrect(0, 0, G_W, G_H, 3.0, G_FL - G_EAR[2] - G_D, G_FL - G_EAR[2] + 0.1)]).cut(cq.Solid.makeSphere(14.0, V(0, 0, ZB), V(0, 0, 1), -90, 90, 360))
for hx, hy in G_HOLES:
    gb = gb.cut(s_cylz(hx, hy, -9.0, 0.0, 1.1))
save("gimbal_base", gb.cut(s_cylz(0, 0, ZB, 0.0, 13.9)))
st = fuse_all(cq.Solid.makeSphere(13.2, V(0, 0, ZB), V(0, 0, 1), 0, 90, 360), [s_cylz(0, 0, -2.0, 14.0, 1.6), s_cylz(0, 0, 10.0, 20.0, 2.9)])
for k in range(8):
    st = st.cut(s_boxz(-0.35, 0.35, 2.2, 4.0, 11.0, 21.0).rotate(V(0, 0, 0), V(0, 0, 1), 45 * k))
save("gimbal_stick", st)
# main board from the real files: outline + holes, and every STEP body (its hull) joined
pcb = s_poly(PCB_POLY, PCB_Z_BACK, PCB_Z_FRONT)
for h in BOARD["npth"]:
    if h["d"] > 1.4:
        pcb = pcb.cut(s_cylz(h["x"], h["y"], PCB_Z_BACK - 1, PCB_Z_FRONT + 1, h["d"] / 2))
save("board", pcb)
bm = trimesh.load("../pcb/rev_k/board_bodies.stl"); bm.apply_translation((0, 0, PCB_Z_FRONT))
acc = m3.Manifold(); n = 0
for c in bm.split(only_watertight=False):
    e = c.extents
    if e[0] > 140 or max(e) < 1.4 or c.bounds[0][2] < PCB_Z_BACK - 17:      # the board, dust, the cells
        continue
    try:
        h = c.convex_hull
        if c.bounds[1][2] > -8.5 and max(e[:2]) < 8:                          # pot shafts, trim sticks: slim, so caps show fitted
            q = h.centroid.copy(); h = h.copy(); h.apply_translation(-q); h.apply_scale([0.55, 0.55, 1.0]); h.apply_translation(q)
        if c.bounds[0][2] < PCB_Z_BACK - 10 and e[0] > 50:                   # the holder is a tray, not a block
            lo, hi = c.bounds
            h = trimesh.boolean.difference([trimesh.creation.box(bounds=[lo, hi]), trimesh.creation.box(bounds=[lo + [3, 1.5, -1], hi - [3, 1.5, 0.8]])], engine="manifold")
        acc = acc + m3.Manifold(m3.Mesh(np.asarray(h.vertices, np.float32), np.asarray(h.faces, np.uint32))); n += 1
    except Exception as ex_:
        print("skip", ex_)
r = acc.to_mesh(); cm = trimesh.Trimesh(np.asarray(r.vert_properties)[:, :3], np.asarray(r.tri_verts)); cm.export(f"{OUT}/board_parts.stl")
print("board_parts", n, len(cm.faces), cm.is_watertight)
fr = {}
for nm in ("SB", "SA", "SC", "SE", "SF"):
    p, t, nn = S.CTRL_FR[nm]; fr[nm] = [list(map(float, p)), list(map(float, t))]
json.dump(dict(keys=[[k, l, float(x), float(y)] for k, l, x, y in KEYS], trims=[[a, float(x), float(y)] for a, x, y in TRIM5], power=list(map(float, PWR)),
               pots=[list(map(float, p)) for p in POTS], leds=[[a, float(x), float(LED_Y)] for a, b, x in LEDS], gimbals=[[float(s * GX), float(GY)] for s in (-1, 1)],
               top=fr, cells=[list(map(float, c)) for c in CELLS], cell=[CELL_R, CELL_L], piv=list(map(float, ANT_PIV)), oled=[float(OX), float(OY), O_W, O_H, O_T, float(O_Z0)],
               toggle_z=zc, ball_z=ZB, screws=[list(map(float, s)) for s in CASE_SCREWS], pcb=[PCB_Z_BACK, PCB_Z_FRONT], back=[BACK_Z, LOBE_Z]), open(f"{OUT}/places.json", "w"), indent=1)
