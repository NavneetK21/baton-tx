"""Rev J: how much board the case leaves free. Slices the BUILT shells at the board plane (cad/out/*.stl), removes
everything they put there (walls, shoulder-switch cages, snap hooks, bosses, bay walls) plus the gimbal frames, and writes:
  pcb/rev_j/board_area.json   usable outline, holes, keep-out zones (CAD and KiCad coordinates)
  pcb/rev_j/board_area.dxf    usable outline + holes, CAD coordinates (import onto Edge.Cuts with offset 148.5, 60)
  pcb/rev_j/board_area.png    dimensioned drawing (front view) with the height zones
Run after `cd cad && python3 build.py`:  python3 pcb/rev_j_area.py
"""
import json, math, os, sys
import numpy as np
import trimesh
import shapely.geometry as sg
import shapely.ops as so

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.normpath(os.path.join(HERE, "..", "cad"))
sys.path.insert(0, CAD)
import layout as L

OUTD = os.path.join(HERE, "rev_j"); os.makedirs(OUTD, exist_ok=True)
ORIGIN_X, ORIGIN_Y = 148.5, 60.0
CLEAR = 0.5                               # board edge to any case feature
HOLE_D = {"case_screw_M2": 2.4, "locating_pin": 2.0}


def k(x, y):
    return round(ORIGIN_X + x, 3), round(ORIGIN_Y - y, 3)


def slice_xy(mesh, z):
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None:
        return []
    T = np.eye(4); T[2, 3] = -z
    p2, _ = sec.to_planar(to_2D=T, check=False)
    return [p for p in p2.polygons_full if p.is_valid and p.area > 0.01]


shells = [trimesh.load(os.path.join(CAD, "out", f"{n}.stl")) for n in ("front_shell", "back_shell")]
zs = np.linspace(L.PCB_Z_BACK - 0.3, L.PCB_Z_FRONT + 0.3, 9)
mat = so.unary_union([p for m in shells for z in zs for p in slice_xy(m, z)])
keepin = L.off(L.WALL + L.crown(L.PCB_Z_FRONT - L.PCB_T / 2) + 0.6)
usable = keepin.difference(mat.buffer(CLEAR, join_style=1))
gimb = [sg.box(s * L.GX - L.G_W / 2 - 1.0, L.GY - L.G_H / 2 - 1.0, s * L.GX + L.G_W / 2 + 1.0, L.GY + L.G_H / 2 + 1.0) for s in (-1, 1)]
for g in gimb:
    usable = usable.difference(g)
usable = usable.intersection(sg.box(-L.PCB_X_MAX, -200.0, L.PCB_X_MAX, 50.0))   # nothing outboard of the gimbals
usable = usable.buffer(-0.3, join_style=1).buffer(0.3, join_style=1)
if usable.geom_type != "Polygon":
    usable = max(usable.geoms, key=lambda g: g.area)
usable = sg.Polygon(usable.exterior)                       # bosses become drilled holes, not islands
for g in gimb:                                             # ...but the gimbal cut-outs stay holes in the board
    usable = usable.difference(g)
usable = usable.simplify(0.01)
holes = [dict(kind="case_screw_M2", cad=xy, kicad=k(*xy), drill=2.4, keepout_d_front=6.6, keepout_d_back=7.0) for xy in L.CASE_SCREWS]
holes += [dict(kind="locating_pin", cad=xy, kicad=k(*xy), drill=2.0, keepout_d_front=4.6, keepout_d_back=0.0) for xy in L.PCB_PINS]

# zones the layout must respect
oled = sg.box(L.OX - L.O_W / 2 - 0.3, L.OY - L.O_H / 2 - 0.3, L.OX + L.O_W / 2 + 0.3, L.OY + L.O_H / 2 + 0.3)
hwo = L.DOOR_OPEN[0] + 1.4
bay = sg.box(-hwo, L.BAY_Y1 - 1.6, hwo, L.BAY_Y0 + 1.6)
zones = dict(
    front_general_max_height_mm=round(L.FRONT_IN - L.PCB_Z_FRONT - 0.3, 2),
    front_under_oled=dict(box_cad=[round(v, 2) for v in oled.bounds], max_height_mm=round((L.O_Z0 - L.O_T) - L.PCB_Z_FRONT - 0.4, 2),
                          note="MCU, microSD, ESP32, E28, top USB-C (mid-mount) live here"),
    back_general_max_height_mm=round(L.PCB_Z_BACK - L.BACK_IN - 0.5, 2),
    back_battery_bay=dict(box_cad=[round(v, 2) for v in bay.bounds], max_height_mm=0.0,
                          note="2 x 18650 bay walls end 0.6 mm behind the board: NO parts on the back here (tracks and vias are fine)"),
)
fixed = {d["id"]: d for d in L.C}
FIXED_IDS = ["PFL", "PFR", "K1", "K2", "K3", "K4", "KU", "KE", "KD", "TL", "TR", "PWRt", "LB", "LG", "USBT", "USBB", "USD",
             "JACK"]
parts = []
for i in FIXED_IDS:
    d = fixed[i]
    w, h = (2 * d["r"], 2 * d["r"]) if d["kind"] == "cyl" else (d["s"][0], d["s"][1])
    parts.append(dict(id=i, name=d["name"], cad=[round(d["c"][0], 2), round(d["c"][1], 2)], kicad=k(d["c"][0], d["c"][1]),
                      body=[round(w, 2), round(h, 2)], side="F"))

b = usable.bounds
summary = dict(
    units="mm", origin_in_kicad=[ORIGIN_X, ORIGIN_Y], cad_axes="x right, y up, origin = top centre of the case",
    case_outline_mm=[round(L.OUTLINE.bounds[2] - L.OUTLINE.bounds[0], 1), round(L.OUTLINE.bounds[3] - L.OUTLINE.bounds[1], 1), round(-L.BACK_Z, 1)],
    board_plane=dict(front_z=L.PCB_Z_FRONT, back_z=L.PCB_Z_BACK, thickness=L.PCB_T),
    usable_board=dict(width=round(b[2] - b[0], 2), height=round(b[3] - b[1], 2), area_cm2=round(usable.area / 100, 1),
                      bounds_cad=[round(v, 2) for v in b], top_edge_y_at_centre=round(b[3], 2)),
    gimbal_cutouts_cad=[[round(v, 2) for v in g.bounds] for g in gimb],
    holes=holes, zones=zones, fixed_parts=parts,
    outline_cad=[[round(x, 3), round(y, 3)] for x, y in usable.exterior.coords],
    outline_kicad=[k(x, y) for x, y in usable.exterior.coords],
    cutouts_cad=[[[round(x, 3), round(y, 3)] for x, y in r.coords] for r in usable.interiors],
    cutouts_kicad=[[k(x, y) for x, y in r.coords] for r in usable.interiors],
)
json.dump(summary, open(os.path.join(OUTD, "board_area.json"), "w"), indent=1)

import ezdxf
doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
msp = doc.modelspace()
msp.add_lwpolyline([(x, y) for x, y in usable.exterior.coords], close=True)
for r in usable.interiors:
    msp.add_lwpolyline([(x, y) for x, y in r.coords], close=True)
for hd in holes:
    msp.add_circle(hd["cad"], hd["drill"] / 2)
doc.saveas(os.path.join(OUTD, "board_area.dxf"))

# ---- drawing
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Rectangle, Circle
fig, ax = plt.subplots(figsize=(16, 11), dpi=130)
ax.add_patch(MP(list(L.OUTLINE.exterior.coords), closed=True, fc="#f3f3f3", ec="#777", lw=1.2))
ax.add_patch(MP(list(usable.exterior.coords), closed=True, fc="#2e7d4f", ec="#123d24", lw=1.4, alpha=0.85))
for r in usable.interiors:
    ax.add_patch(MP(list(r.coords), closed=True, fc="#f3f3f3", ec="#123d24", lw=1.2))
for g in gimb:
    x0, y0, x1, y1 = g.bounds
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="#444", ls="--", lw=1))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, f"gimbal cut-out\n{x1 - x0:.0f} x {y1 - y0:.0f}", ha="center", va="center", fontsize=8, color="#222")
x0, y0, x1, y1 = oled.bounds
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#8a6fd1", ec="#5b3fa8", alpha=0.25, lw=1.2, ls="--"))
ax.text(0, y1 - 2.5, f"under OLED: parts <= {zones['front_under_oled']['max_height_mm']} mm (front)", ha="center", fontsize=7.5, color="#3b2a7a")
x0, y0, x1, y1 = bay.bounds
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="#b9770e", hatch="///", lw=1.2))
ax.text(0, y0 + 3, "BACK: battery bay, no parts\n(tracks/vias OK)", ha="center", fontsize=7.5, color="#7d4e05")
for hd in holes:
    ax.add_patch(Circle(hd["cad"], hd["keepout_d_front"] / 2, fc="white", ec="k", lw=0.8))
    ax.add_patch(Circle(hd["cad"], hd["drill"] / 2, fc="#333", ec="k", lw=0.5))
for p in parts:
    (cx, cy), (w, h) = p["cad"], p["body"]
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fc="#f5b041" if p["side"] == "F" else "#5dade2", ec="k", lw=0.5, alpha=0.9))
    ax.text(cx, cy, p["id"], ha="center", va="center", fontsize=6.5)
for nm, s_, pos, kind in L.TOP_CTRL:
    p0, t0, n0 = L.CTRL_FR[nm]
    ax.plot([p0[0]], [p0[1]], "o", color="#c0392b", ms=6)
    ax.text(p0[0] + n0[0] * 3, p0[1] + 4.0, nm, ha="center", fontsize=9, color="#c0392b", fontweight="bold")
# dimensions
ax.annotate("", xy=(b[0], 6), xytext=(b[2], 6), arrowprops=dict(arrowstyle="<->", lw=1))
ax.text(0, 7.2, f"usable board width {b[2] - b[0]:.1f} mm  (case {summary['case_outline_mm'][0]} mm)", ha="center", fontsize=10)
ax.annotate("", xy=(-86, b[1]), xytext=(-86, b[3]), arrowprops=dict(arrowstyle="<->", lw=1))
ax.text(-88, (b[1] + b[3]) / 2, f"{b[3] - b[1]:.1f} mm", rotation=90, va="center", ha="right", fontsize=10)
for xm in (-54.0, -30.0, 0.0, 30.0, 54.0):
    col = sg.LineString([(xm, 5), (xm, -60)]).intersection(usable)
    ys_ = [c[1] for g_ in getattr(col, "geoms", [col]) for c in g_.coords] if not col.is_empty else []
    if ys_:
        ax.text(xm, max(ys_) - 1.8, f"top {max(ys_):.1f}", ha="center", fontsize=7, color="white")
ax.set_aspect("equal"); ax.set_xlim(-95, 92); ax.set_ylim(-110, 12); ax.axis("off")
ax.set_title(f"Baton TX rev J - usable main-board area: {usable.area / 100:.1f} cm2, {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm "
             f"(front view; origin = case top centre; KiCad = (148.5 + x, 60 - y))", fontsize=11)
ax.text(-92, -108, "green = board may go here  |  red dots = shoulder switches (cages keep the board out)  |  orange = fixed front parts  |  "
        "circles = M2 screws / pins with boss keep-out", fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUTD, "board_area.png"))
print(json.dumps({k_: summary[k_] for k_ in ("case_outline_mm", "usable_board", "gimbal_cutouts_cad", "zones")}, indent=1))
