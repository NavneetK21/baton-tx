"""Rev J3: the main board in the case, with room for the wiring.

Starts from the board area the BUILT shells leave at the board plane (same slice as rev_j_area.py), then:
  - keeps the board edge WIRE_EDGE mm from every wall, cage and boss (wires tuck past, easy assembly),
  - opens the gimbal cut-outs GIMBAL_LEAD mm round the frames (the gimbal leads come out below the board),
  - adds a notch for the E28's U.FL coax to reach the antenna hinge behind the board,
and places the wire connectors on the back of the board with the wire routes.
Writes pcb/rev_j/board_in_case.{png,json,dxf}.   Run after `cd cad && python3 build.py`.
"""
import json, os, sys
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
WIRE_EDGE = 1.5            # board edge to any wall / cage / boss (was 0.5 with no wires)
GIMBAL_LEAD = 2.0          # extra gap round each gimbal frame for its lead
GIMBAL_LEAD_TOP = 1.0      # J3c: 1 mm on the top side only (no lead exits there) so the RK09K face-pot pads fit the strip above
COAX_NOTCH = (19.0, 3.4, 5.0)   # x centre, width, depth: U.FL coax from the E28 to the antenna hinge behind the board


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
inner_wall = L.off(L.WALL + L.crown(L.PCB_Z_FRONT - L.PCB_T / 2))
keepin = inner_wall.buffer(-WIRE_EDGE)
board = keepin.difference(mat.buffer(WIRE_EDGE, join_style=1))
gimb = [sg.box(s * L.GX - L.G_W / 2 - GIMBAL_LEAD, L.GY - L.G_H / 2 - GIMBAL_LEAD,
               s * L.GX + L.G_W / 2 + GIMBAL_LEAD, L.GY + L.G_H / 2 + GIMBAL_LEAD_TOP).buffer(-1.5).buffer(1.5) for s in (-1, 1)]
board = board.intersection(sg.box(-L.PCB_X_MAX, -200.0, L.PCB_X_MAX, 50.0))
board = board.buffer(-0.4, join_style=1).buffer(0.4, join_style=1)
if board.geom_type != "Polygon":
    board = max(board.geoms, key=lambda g: g.area)
board = sg.Polygon(board.exterior)                          # bosses become drilled holes, not islands
for g in gimb:
    board = board.difference(g)
cx_, cw_, cd_ = COAX_NOTCH
top_at = max(c[1] for c in sg.LineString([(cx_, 10), (cx_, -40)]).intersection(board.exterior).coords if c[1] > -20)
board = board.difference(sg.box(cx_ - cw_ / 2, top_at - cd_, cx_ + cw_ / 2, top_at + 1).buffer(0.6).buffer(-0.6))
if board.geom_type != "Polygon":                               # a gimbal cut-out may open to the edge: keep the main piece
    board = max(board.geoms, key=lambda g: g.area)
board = board.simplify(0.02)

# ---------------------------------------------------------------- connectors on the BACK of the board + wire routes
hwo = L.DOOR_OPEN[0] + 1.4
bay = sg.box(-hwo, L.BAY_Y1 - 1.6, hwo, L.BAY_Y0 + 1.6)
c_ = {d["id"]: d for d in L.C}
gtop = L.GY + L.G_H / 2 + GIMBAL_LEAD_TOP
PAD_Y = gtop + 2.2                                             # pad rows just above the gimbal cut-outs, below the switches
# J3b: P1 / P3 vertical at (-/+22.9, -19.3): off the MTS-103 toggle body (0.5 mm under the board back), 1.7 mm off the holder, clear of the screw boss
PITCH = 2.54                                                   # hand-solder wire pads, 1.6 x 2.4 mm, 2.54 mm pitch, net name on the silkscreen
# owner: every part that is not on the board (shoulder switches, gimbals, battery) is wired to marked solder pads; no connectors
CONN = [  # id, label, centre (cad), size (x, y), pins, pad names (silkscreen), row direction
    ("P5", "gimbal L pads (4)", (-(hwo + 2.6), L.GY), (2.6, 4 * PITCH), "3V3A, GND, X, Y", ["3V3A", "GND", "LX", "LY"], "v"),
    ("P6", "gimbal R pads (4)", ((hwo + 2.6), L.GY), (2.6, 4 * PITCH), "3V3A, GND, X, Y", ["3V3A", "GND", "RX", "RY"], "v"),
    ("P1", "SE toggle pads (3)", (-22.9, -19.3), (2.6, 3 * PITCH), "SE: up, common, down", ["SE1", "GND", "SE2"], "v"),
    ("P2", "SA + SB pads (4)", (-58.5, PAD_Y), (4 * PITCH, 2.6), "SA x2, SB x2", ["SA", "GND", "SB", "GND"], "h"),
    ("P3", "SF toggle pads (3)", (22.9, -19.3), (2.6, 3 * PITCH), "SF: up, common, down", ["SF1", "GND", "SF2"], "v"),
    ("P4", "SC pads (2)", (57.5, PAD_Y), (2 * PITCH, 2.6), "SC x2", ["SC", "GND"], "h"),
]
ROUTES = []   # (label, colour, polyline)
for s, jid in ((-1, "P5"), (1, "P6")):
    j = [c for c in CONN if c[0] == jid][0]
    ROUTES.append((f"gimbal {'L' if s < 0 else 'R'} lead", "#1f77b4",
                   [(s * (L.GX - L.G_W / 2 + 4), L.GY - 4), (s * (L.GX - L.G_W / 2 - GIMBAL_LEAD / 2), L.GY - 4), (j[2][0], j[2][1] - 2)]))
for nm, jid in (("SE", "P1"), ("SA", "P2"), ("SB", "P2"), ("SF", "P3"), ("SC", "P4")):
    j = [c for c in CONN if c[0] == jid][0]
    q = c_[nm + "p"]["c"]
    ROUTES.append((f"{nm} wires", "#c0392b", [(q[0], q[1]), (q[0], j[2][1] + 0.6)] if abs(q[0] - j[2][0]) < 3 else
                   [(q[0], q[1]), (q[0], j[2][1] + 1.6), (j[2][0], j[2][1] + 1.6), (j[2][0], j[2][1] + 0.6)]))
# J3b: Keystone 1048 holder BT1 on the back (cad/layout.py BATT_HOLDER); tabs: A+ / B- at the bottom end, A- / B+ (mid tap) at the top
BH = L.BATT_HOLDER
bhx, bhy = BH["c"]
# seen from the front (mirrored top view, holder on the back): A+ bottom right, B- bottom left
BH_TABS = [("1", BH["tab_x"], bhy - BH["tab_y"], "A+  BAT+"), ("2", BH["tab_x"], bhy + BH["tab_y"], "A-  MID"),
           ("3", -BH["tab_x"], bhy + BH["tab_y"], "B+  MID"), ("4", -BH["tab_x"], bhy - BH["tab_y"], "B-  BAT-")]
BH_HOLES = [(px, bhy + dy, BH["peg_d"]) for px, dy in BH["pegs"]] + [(BH["pol"][0], bhy + BH["pol"][1], BH["pol_d"])]
e28 = c_["E28"]["c"]
ufl = (e28[0] + 10.0 - 2.0, e28[1] + 8.0 - 2.0)                 # U.FL near the module's top-right corner (ASSUMED)
hinge_hole = (L.ANT_KN_L / 2 - 1.5, L.ANT_PIV[1] - 2.6)
ROUTES.append(("U.FL coax", "#7d3c98", [ufl, (cx_, top_at - 1.0), (cx_, top_at - cd_ / 2), hinge_hole]))
# ESP32 -> E28 SPI (9 lines) + ESP32 -> MCU UART/EN/BOOT (4) + blue LED: one bundle on the BACK, under the empty battery bay
# vias at the ESP's inner side; on the back below KD, past the BAT- tab, then up the middle of the holder between its tab columns
# J3c: rises at x 22 (right of the holder's polarity-peg hole, which is bottom right once the holder is mirrored)
BUS = [(54.0, -80.0), (54.0, -89.0), (22.0, -89.0), (22.0, -79.0), (3.0, -77.0), (3.0, -15.5), (6.0, -15.5)]
BUS_HALF_W = 2.25                                   # ~14 tracks at 0.15 / 0.15 mm
BUS_MCU = [(3.0, -68.5), (0.0, -68.5)]          # the MCU is right above on the front: vias
# front-side placement zones (J3b placement audit); keys: name, rect (x0, y0, x1, y1), colour, label
ZONES = [
    ("MCU", (-12.0, -78.5, 12.0, -58.5), "#3b6fb6", "MCU U6 block: decoupling,\nHSE/LSE crystals, SWD pads, ADC RCs"),
    ("POWER", (-45.0, -95.0, -19.5, -79.0), "#c0392b", "POWER: charger U3 + L1, protection U1/U2/Q,\nsoft latch, D1/TVS, 3V3 buck U4 + L2"),
    ("RFBUCK", (21.5, -20.0, 35.5, -6.0), "#8e44ad", "3V3_RF buck\nU5 + L3"),
    ("AUDIO", (26.0, -95.0, 44.0, -75.0), "#16a085", "AUDIO: amp U10,\nspeaker pads J7"),
    ("ESPSUP", (56.5, -67.2, 73.5, -60.3), "#117864", "ESP32 parts: caps,\nEN/BOOT RC, 33R"),
    ("UNDEROLED", (-21.5, -40.0, -5.5, -22.0), "#5b3fa8", "<= 3.1 mm: USB ESD U7,\nCC/VBUS parts,\nE28 bulk caps"),
    # holder peg holes go right through the board: keep front parts 1 mm off them (drawn on both sides)
]

# checks: connectors on the board, clear of the bay (back side) and of the holes
probs = []
for jid, lab, (x, y), (w, h), pins, *_ in CONN:
    r = sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    if not board.buffer(0.01).contains(r):
        probs.append(f"{jid} not fully on the board")
    for oid in ("USBT", "PFL", "PFR"):
        d = c_[oid]; w_, h_ = d["s"][0], d["s"][1]
        zone = sg.box(d["c"][0] - w_ / 2, d["c"][1] - h_ / 2, d["c"][0] + w_ / 2, d["c"][1] + h_ / 2)
        if oid != "USBT":
            zone = sg.box(d["c"][0] - w_ / 2, d["c"][1] - h_ / 2 - 1.0, d["c"][0] + w_ / 2, d["c"][1] - h_ / 2 + 3.0)   # THT pin row
        if r.intersects(zone):
            probs.append(f"{jid} over the {oid} {'opening' if oid == 'USBT' else 'pin row'}")
    for hx, hy in L.CASE_SCREWS + L.PCB_PINS:
        if r.distance(sg.Point(hx, hy)) < 3.6:
            probs.append(f"{jid} within 3.6 mm of the hole at ({hx}, {hy})")

E = L.ESP; ex, ey = E["c"]
esp_r = sg.box(ex - E["w"] / 2, ey - E["h"] / 2, ex + E["w"] / 2, ey + E["h"] / 2)
ant_top = ey - E["h"] / 2 + E["ant"]
edge_y = min(cc[1] for cc in sg.LineString([(ex, ant_top), (ex, -130)]).intersection(board.exterior).coords)
ant_keep = board.intersection(sg.box(ex - E["w"] / 2 - 1.0, edge_y - 5, ex + E["w"] / 2 + 1.0, ant_top))
if not board.buffer(0.01).contains(esp_r): probs.append("ESP not fully on the board")
if esp_r.intersects(bay): probs.append("ESP over the battery bay")
THT = ["K1", "K2", "K3", "K4", "KU", "KE", "KD", "PFL", "PFR", "SD"]
FRONT_PARTS_FOR_HOLES = ["E28", "USBT", "MCU", "TL", "TR", "USD", "USBB", "JACK", "PWRt", "OLEDh", "LB", "LG", "LR"]   # J3b: power tact and OLED header are SMD (bay behind them)
def legs(i):   # where a through-hole part's legs and solder joints are on the back
    d = c_[i]; x, y = d["c"][:2]
    if i[0] == "K" or i == "PWRt":
        return [sg.Point(x + sx * 3.25, y + sy * 2.25).buffer(0.9) for sx in (-1, 1) for sy in (-1, 1)]
    w, h = d["s"][0], d["s"][1]
    return [sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)]
for i in THT:
    for g in legs(i):
        if E.get("side", "B") == "B" and g.distance(esp_r) < 1.5: probs.append(f"ESP within 1.5 mm of the {i} legs ({g.distance(esp_r):.2f})")
for jid, lab, (x, y), (w, h), *_ in CONN:
    if sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2).distance(esp_r) < 1.0: probs.append(f"ESP touches pads {jid}")
bh_body = sg.box(bhx - BH["body"][0] / 2, bhy - BH["body"][1] / 2, bhx + BH["body"][0] / 2, bhy + BH["body"][1] / 2)
for num, tx, ty, nm in BH_TABS:
    t_ = sg.box(tx - BH["tab"][0] / 2, ty - BH["tab"][1] / 2, tx + BH["tab"][0] / 2, ty + BH["tab"][1] / 2)
    if not board.buffer(-0.3).contains(t_): probs.append(f"holder tab {num} too close to the board edge")
    for oid in ("USBT", "USBB", "USD", "JACK"):
        d = c_[oid]; w_, h_ = d["s"][0], d["s"][1]
        if "mid-mount" in d["name"] and t_.distance(sg.box(d["c"][0] - w_ / 2, d["c"][1] - h_ / 2, d["c"][0] + w_ / 2, d["c"][1] + h_ / 2)) < 1.0:
            probs.append(f"holder tab {num} within 1 mm of the {oid} board slot")
for hx_, hy_, hd_ in BH_HOLES:
    for oid in FRONT_PARTS_FOR_HOLES:
        d = c_[oid]; w_, h_ = d["s"][0], d["s"][1]
        if sg.Point(hx_, hy_).buffer(hd_ / 2 + 1.0).intersects(sg.box(d["c"][0] - w_ / 2, d["c"][1] - h_ / 2, d["c"][0] + w_ / 2, d["c"][1] + h_ / 2)):
            probs.append(f"holder hole at ({hx_}, {hy_}) under front part {oid}")
for jid, lab, (x, y), (w, h), *_ in CONN:
    if sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2).intersects(bh_body.buffer(1.0)): probs.append(f"pads {jid} under the battery holder")
bus_band = sg.LineString(BUS).buffer(BUS_HALF_W, cap_style=2, join_style=2)
for hx_, hy_, hd_ in BH_HOLES:
    gap_ = bus_band.distance(sg.Point(hx_, hy_).buffer(hd_ / 2))
    if gap_ < 0.5: probs.append(f"ESP bus within 0.5 mm of the holder hole at ({hx_}, {hy_}): {gap_:.2f}")
for num, tx, ty, nm in BH_TABS:
    gap_ = bus_band.distance(sg.box(tx - BH["tab"][0] / 2, ty - BH["tab"][1] / 2, tx + BH["tab"][0] / 2, ty + BH["tab"][1] / 2))
    if gap_ < 0.5: probs.append(f"ESP bus within 0.5 mm of holder tab {num}: {gap_:.2f}")
for jid, lab, (x, y), (w, h), *_ in CONN:
    if bus_band.distance(sg.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)) < 0.5: probs.append(f"ESP bus touches pads {jid}")
b = board.bounds
old = json.load(open(os.path.join(OUTD, "board_area.json")))["usable_board"] if os.path.exists(os.path.join(OUTD, "board_area.json")) else None
summary = dict(
    units="mm", origin_in_kicad=[ORIGIN_X, ORIGIN_Y],
    wire_edge_gap=WIRE_EDGE, gimbal_lead_gap=GIMBAL_LEAD, coax_notch=COAX_NOTCH,
    board=dict(width=round(b[2] - b[0], 2), height=round(b[3] - b[1], 2), area_cm2=round(board.area / 100, 1),
               bounds_cad=[round(v, 2) for v in b]),
    board_without_wire_room=old,
    wire_pads=[dict(id=j, name=lab, side="B", cad=list(c), kicad=k(*c), size=list(sz), nets=p, silkscreen=pn) for j, lab, c, sz, p, pn, _ in CONN],
    battery_holder=dict(ref="BT1", part="Keystone 1048", side="B", body_cad=[round(v, 2) for v in bh_body.bounds],
                        tabs=[dict(pad=n_, net=nm_, cad=[x_, round(y_, 2)], kicad=k(x_, y_), size=list(BH["tab"])) for n_, x_, y_, nm_ in BH_TABS],
                        npth=[dict(cad=[x_, round(y_, 2)], kicad=k(x_, y_), d=d_) for x_, y_, d_ in BH_HOLES]),
    esp32=dict(ref="U8", side=E.get("side", "B"), signal_side="pins 25-38 face the board centre", cad=[ex, ey], kicad=k(ex, ey), size=[E["w"], E["h"]], antenna="down (bottom edge)",
               antenna_keepout_cad=[round(v, 2) for v in ant_keep.bounds]),
    front_zones=[dict(name=n, rect_cad=list(r), kicad=[k(r[0], r[3]), k(r[2], r[1])], contents=t.replace("\n", " ")) for n, r, _, t in ZONES],
    mcu_cad=list(c_["MCU"]["c"][:2]),
    esp_bus_back_cad=BUS, esp_bus_branch_to_mcu_cad=BUS_MCU,
    problems=probs,
    outline_cad=[[round(x, 3), round(y, 3)] for x, y in board.exterior.coords],
    outline_kicad=[k(x, y) for x, y in board.exterior.coords],
    cutouts_cad=[[[round(x, 3), round(y, 3)] for x, y in r.coords] for r in board.interiors],
)
json.dump(summary, open(os.path.join(OUTD, "board_in_case.json"), "w"), indent=1)
import ezdxf
doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
msp = doc.modelspace()
msp.add_lwpolyline([(x, y) for x, y in board.exterior.coords], close=True)
for r in board.interiors:
    msp.add_lwpolyline([(x, y) for x, y in r.coords], close=True)
for hx, hy in L.CASE_SCREWS:
    msp.add_circle((hx, hy), 1.2)
for hx, hy in L.PCB_PINS:
    msp.add_circle((hx, hy), 1.0)
doc.saveas(os.path.join(OUTD, "board_in_case.dxf"))

# ---------------------------------------------------------------- drawings: front and back
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Rectangle, Circle

GLOSS = [
    ("PARTS ON THE BOARD FRONT", None),
    ("PFL / PFR", "Pot, Face, Left / Right: 9 mm rotary pots (RK09K) under the face knobs"),
    ("K1 SYS, K2 MDL", "left keys: SYStem menu, MoDeL select"),
    ("K3 TELE, K4 RTN", "left keys: TELEmetry screen, ReTurN (back)"),
    ("KU / KE / KD", "right keys: UP / ENTER / DOWN"),
    ("TL / TR", "Trim Left / Right: 5-way trim joysticks"),
    ("PWRt", "PoWeR button (tact switch)"),
    ("LB / LG", "LED Blue (ELRS link) / LEDs red + Green (charge, on)"),
    ("USBT / USBB", "USB-C Top (data + charge) / Bottom (charge only)"),
    ("USD", "microSD card socket (card enters through the bottom wall)"),
    ("JACK", "3.5 mm jack, bottom edge"),
    ("E28", "EBYTE E28-2G4M27SX: ExpressLRS 2.4 GHz radio (U9)"),
    ("MCU", "MicroController Unit: STM32H563, LQFP-100 (U6)"),
    ("OLED / OLEDh", "1.54 in display / its pin header (parts under it <= 3.1 mm)"),
    ("SD", "roller pot: 16 mm thumb wheel lying flat on the board"),
    ("ESP (front)", "ESP32-WROOM-32E (U8): runs ELRS, drives the E28; PCB antenna"),
    ("PARTS ON THE BOARD BACK", None),
    ("P1-P6", "solder pads for wires, name printed beside each pad; no connectors"),
    ("P1 / P3", "SE / SF toggle wires: SE1, GND, SE2 (SF1, GND, SF2)"),
    ("P2 / P4", "SA + SB wires / SC wires (switch to GND)"),
    ("P5 / P6", "gimbal wires, left / right: 3V3A, GND, X, Y"),
    ("BT1", "Keystone 1048 2x18650 holder: BAT+/BAT- tabs at the bottom, mid tap at the top"),
    ("SHOULDER SWITCHES (in the case, wired)", None),
    ("SA", "momentary push switch"),
    ("SB / SC", "latching push switches (push on, push off)"),
    ("SE / SF", "3-position toggle switches (ON-OFF-ON)"),
    ("FRONT ZONES (placement)", None),
    ("MCU / POWER", "MCU block below the power button / charger, protection, 3V3 buck"),
    ("RF buck / AUDIO", "3V3_RF buck beside the E28 / speaker amp near the jack"),
    ("TERMS", None),
    ("ELRS", "ExpressLRS, the radio link system"),
    ("U.FL", "tiny snap-on RF coax connector (E28 to the antenna)"),
    ("3V3A", "clean 3.3 V supply for the analogue inputs"),
    ("THT / SMD", "through-hole part (legs through the board) / surface-mount"),
]
FRONT = ["OLEDh", "PFL", "PFR", "K1", "K2", "K3", "K4", "KU", "KE", "KD", "TL", "TR", "PWRt", "LB", "LG", "LR", "USBT", "USBB", "USD", "JACK", "E28", "MCU", "SD"]

def draw_esp(ax, rect, lab, P, front):
    """ESP32 U8 is on the FRONT (signal pins 25-38 face the board centre); its antenna keep-out goes through every layer."""
    if front:
        ax.add_patch(rect(ex, (ey + E["h"] / 2 + ant_top) / 2, E["w"], E["h"] - E["ant"], fc="#48c9b0", ec="#0e6655", lw=1.0, zorder=8))
        ax.add_patch(rect(ex, ant_top - E["ant"] / 2, E["w"], E["ant"], fc="#a3e4d7", ec="#0e6655", lw=1.0, zorder=8))
        lab(ex, ey + 5.5, "ESP\n(U8)", fontsize=8, fontweight="bold", color="#0b3d33", zorder=9)
        lab(ex, ant_top - E["ant"] / 2, "antenna", fontsize=6.5, color="#0b3d33", zorder=9)
        lab(ex - E["w"] / 2 + 1.2, ey + 2.0, "pins 25-38:\nSPI, UART,\nIO0, LED", fontsize=5.2, ha="left", color="#0b3d33", zorder=9)
        lab(ex + E["w"] / 2 - 1.2, ey + 2.0, "pins 1-14:\n3V3, EN,\nGND only", fontsize=5.2, ha="right", color="#0b3d33", zorder=9)
    else:
        lab(ex, ey + 4.0, "ESP32 U8 is\non the front", fontsize=7, color="white", zorder=9)
    ax.add_patch(MP(P(ant_keep.exterior.coords), closed=True, fc="none", ec="#c0392b", hatch="xx", lw=0.9, zorder=8))
    lab(ex, (ant_top - E["ant"] + edge_y) / 2 - 0.5, "no copper,\nany layer", fontsize=6.5, color="white", fontweight="bold", zorder=9)


def sheet(side):
    m = -1.0 if side == "back" else 1.0                       # the back is drawn as seen from behind: mirrored left/right
    X = lambda x: m * x
    P = lambda pts: [(X(x), y) for x, y in pts]
    def rect(x, y, w, h, **kw):
        return Rectangle((X(x) - w / 2, y - h / 2), w, h, **kw)
    def lab(x, y, t, **kw):
        ax.text(X(x), y, t, ha=kw.pop("ha", "center"), va=kw.pop("va", "center"), **kw)
    fig, ax = plt.subplots(figsize=(24, 12.5), dpi=140)
    ax.add_patch(MP(P(L.OUTLINE.exterior.coords), closed=True, fc="#e9e9e9", ec="#555", lw=1.4, zorder=0))
    ax.add_patch(MP(P(inner_wall.exterior.coords), closed=True, fc="#f7f7f7", ec="#999", lw=0.8, ls="--", zorder=0))
    for p in getattr(mat, "geoms", [mat]):
        if p.area > 1.0 and not p.contains(sg.Point(0, -50)):
            ax.add_patch(MP(P(p.exterior.coords), closed=True, fc="#bdbdbd", ec="#888", lw=0.4, zorder=1))
    ax.add_patch(MP(P(board.exterior.coords), closed=True, fc="#2e7d4f" if side == "front" else "#24603d", ec="#0f3d22", lw=1.6, alpha=0.9, zorder=2))
    for r in board.interiors:
        ax.add_patch(MP(P(r.coords), closed=True, fc="#f7f7f7", ec="#0f3d22", lw=1.2, zorder=3))
    for s_ in (-1, 1):
        ax.add_patch(rect(s_ * L.GX, L.GY, L.G_W, L.G_H, fc="none", ec="#333", lw=1.0, zorder=4))
        lab(s_ * L.GX, L.GY + 3, "gimbal" + ("\n(body behind the board,\nlead exits at the inner side)" if side == "back" else ""), fontsize=8, zorder=5)
    keep_r = 3.3 if side == "front" else 3.5
    for hx, hy in L.CASE_SCREWS:
        ax.add_patch(Circle((X(hx), hy), keep_r, fc="white", ec="k", lw=0.8, zorder=5)); ax.add_patch(Circle((X(hx), hy), 1.2, fc="#333", zorder=6))
    for hx, hy in L.PCB_PINS:
        ax.add_patch(Circle((X(hx), hy), 2.3, fc="white", ec="k", lw=0.8, zorder=5)); ax.add_patch(Circle((X(hx), hy), 1.0, fc="#333", zorder=6))
    if side == "front":
        ox_, oy_ = L.OX - L.O_W / 2, L.OY - L.O_H / 2
        ax.add_patch(rect(L.OX, L.OY, L.O_W, L.O_H, fc="#8a6fd1", ec="#5b3fa8", alpha=0.22, lw=1.0, ls="--", zorder=4))
        lab(12.0, -34.0, "OLED zone:\nparts <= 3.1 mm", fontsize=7.5, color="#2a1d5c", zorder=7)
        for i in FRONT:
            d = c_[i]
            if d["kind"] == "cyl":
                ax.add_patch(Circle((X(d["c"][0]), d["c"][1]), d["r"], fc="#f5b041", ec="k", lw=0.5, alpha=0.9, zorder=6))
            else:
                ax.add_patch(rect(d["c"][0], d["c"][1], d["s"][0], d["s"][1], fc="#f5b041", ec="k", lw=0.5, alpha=0.9, zorder=6))
            lab(d["c"][0], d["c"][1], i, fontsize=6.5, zorder=7)
        ax.plot([X(ufl[0])], [ufl[1]], "s", color="#7d3c98", ms=5, zorder=9); lab(ufl[0] + 3, ufl[1] + 1.5, "U.FL", fontsize=7, color="#7d3c98", zorder=9)
        for zn, (zx0, zy0, zx1, zy1), zc, zt in ZONES:
            ax.add_patch(rect((zx0 + zx1) / 2, (zy0 + zy1) / 2, zx1 - zx0, zy1 - zy0, fc=zc, ec=zc, alpha=0.18, lw=1.4, ls="-", zorder=5))
            ax.add_patch(rect((zx0 + zx1) / 2, (zy0 + zy1) / 2, zx1 - zx0, zy1 - zy0, fc="none", ec=zc, lw=1.4, zorder=6))
            lab((zx0 + zx1) / 2, zy0 + 2.6, zt, fontsize=6.2, va="bottom", color="white", fontweight="bold", zorder=8)
        draw_esp(ax, rect, lab, P, front=True)
        for hx_, hy_, hd_ in BH_HOLES:
            ax.add_patch(Circle((X(hx_), hy_), hd_ / 2 + 1.0, fc="white", ec="#7d4e05", lw=0.8, ls="--", zorder=7))
            ax.add_patch(Circle((X(hx_), hy_), hd_ / 2, fc="#333", zorder=8))
        lab(BH_HOLES[0][0] - 4.5, BH_HOLES[0][1], "holder\npeg", fontsize=5.5, color="#7d4e05", zorder=8)
    else:
        # Keystone 1048 holder (BT1) on the back with its cells
        ax.add_patch(rect(bhx, bhy, BH["body"][0], BH["body"][1], fc="#f6ddcc", ec="#b9770e", lw=1.3, alpha=0.85, zorder=4))
        for sx_ in (-1, 1):
            ax.add_patch(rect(sx_ * BH["cell_pitch"] / 2, bhy, 2 * L.CELL_R, L.CELL_L, fc="none", ec="#7d4e05", lw=0.9, ls="--", zorder=5))
            lab(sx_ * BH["cell_pitch"] / 2, bhy + 8, "18650\ncell " + ("A" if sx_ < 0 else "B"), fontsize=7.5, color="#7d4e05", zorder=5)
        for num, tx, ty, nm in BH_TABS:
            ax.add_patch(rect(tx, ty, BH["tab"][0], BH["tab"][1], fc="#d4ac0d", ec="#6e5b06", lw=0.8, zorder=8))
            lab(tx, ty + (5.2 if ty > bhy else -5.2), nm, fontsize=6.5, color="#4a3a00", fontweight="bold", zorder=9)
        for hx_, hy_, hd_ in BH_HOLES:
            ax.add_patch(Circle((X(hx_), hy_), hd_ / 2, fc="white", ec="k", lw=0.8, zorder=8))
        lab(bhx, bhy - 20, "BT1 Keystone 1048\n2x18650 SMT holder\n(cells in the back-shell pocket)", fontsize=7.5, color="#7d4e05", fontweight="bold", zorder=6)
        # through-hole legs of the front parts
        for i in THT:
            for g in legs(i):
                if g.geom_type == "Polygon" and g.area < 4:
                    ax.add_patch(Circle((X(g.centroid.x), g.centroid.y), 0.9, fc="#aab7b8", ec="#566573", lw=0.5, zorder=6))
                else:
                    bb = g.bounds
                    ax.add_patch(rect((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, bb[2] - bb[0], bb[3] - bb[1], fc="#aab7b8", ec="#566573",
                                      lw=0.5, hatch="..", alpha=0.7, zorder=6))
            dd = c_[i]["c"]; lab(dd[0], dd[1] + (4.6 if i[0] == "K" or i == "PWRt" else 0), i + (" legs" if i[0] != "K" else ""), fontsize=6, color="#e5e8e8", zorder=7)
        # shoulder switches behind the board
        for nm in ("SE", "SF", "SA", "SB", "SC"):
            d = c_[nm]
            ax.add_patch(rect(d["c"][0], d["c"][1], d["s"][0], d["s"][1], fc="none", ec="#c0392b", lw=0.9, ls="--", zorder=6))
            lab(d["c"][0], d["c"][1] + d["s"][1] / 2 + 1.6, nm, fontsize=8.5, color="#c0392b", fontweight="bold", zorder=7)
        draw_esp(ax, rect, lab, P, front=False)
        # marked solder pads
        for jid, labl, (x, y), (w, h), pins, pnames, dr in CONN:
            n = len(pnames); pit = (w if dr == "h" else h) / n
            for i_, pn in enumerate(pnames):
                o_ = -((n - 1) / 2) * pit + i_ * pit
                px, py = (x + o_, y) if dr == "h" else (x, y - o_)
                pw_, ph_ = (pit * 0.66, 2.2) if dr == "h" else (2.2, pit * 0.66)
                ax.add_patch(rect(px, py, pw_, ph_, fc="#d4ac0d", ec="#6e5b06", lw=0.6, zorder=8))
                if dr == "h":
                    lab(px, py + (1.5 if jid != "P7" else -1.7), pn, va="bottom" if jid != "P7" else "top", fontsize=5.6, rotation=90, color="white", fontweight="bold", zorder=9)
                else:
                    inward = -1 if X(x) > 0 else 1
                    ax.text(X(x) + inward * 1.8, py, pn, ha="left" if inward > 0 else "right", va="center", fontsize=5.5, color="white", zorder=9)
            if dr == "h":
                out_ = (1 if X(x) > 0 else -1) * (-1 if jid == "P4" else 1)
                ax.text(X(x) + (w / 2 + 1.0) * out_, y, jid, ha="left" if out_ > 0 else "right", va="center", fontsize=7.5,
                        color="#f9e79f", fontweight="bold", zorder=9)
            else:
                lab(x, y + h / 2 + 1.0, jid, va="bottom", fontsize=7.5, color="#f9e79f", fontweight="bold", zorder=9)
        for pts_, w_ in ((BUS, 5.0), (BUS_MCU, 3.0)):
            xs_, ys_ = zip(*P(pts_))
            ax.plot(xs_, ys_, color="#e67e22", lw=w_, alpha=0.75, solid_capstyle="round", zorder=7)
        lab(3.0, -45.0, "ESP bus (tracks, under the holder)", fontsize=6.0, rotation=90, color="#7a3e00", fontweight="bold", zorder=9)
        for labl, col, pts in ROUTES:
            xs_, ys_ = zip(*P(pts))
            ax.plot(xs_, ys_, color=col, lw=1.8, ls=(0, (4, 2)), zorder=8)
            ax.plot([xs_[0]], [ys_[0]], "o", color=col, ms=3.5, zorder=9)
        ax_bus = None
        for i_, (t_, c0) in enumerate([("ESP bus (tracks)", "#e67e22"), ("gimbal wires", "#1f77b4"), ("shoulder switch wires", "#c0392b"), ("U.FL coax", "#7d3c98")]):
            ax.plot([42, 47], [-106.5 - i_ * 3.4] * 2, color=c0, lw=1.8, ls=(0, (4, 2))); ax.text(48, -107.2 - i_ * 3.4, t_, fontsize=8)
    # dimensions
    ax.annotate("", xy=(b[0], 9), xytext=(b[2], 9), arrowprops=dict(arrowstyle="<->", lw=1))
    ax.text(0, 10.3, f"board {b[2] - b[0]:.1f} mm", ha="center", fontsize=10)
    ax.annotate("", xy=(-91, b[1]), xytext=(-91, b[3]), arrowprops=dict(arrowstyle="<->", lw=1))
    ax.text(-93, (b[1] + b[3]) / 2, f"{b[3] - b[1]:.1f} mm", rotation=90, va="center", ha="right", fontsize=10)
    leg = [("board", "#2e7d4f"), ("case walls / cages / bosses at board height", "#bdbdbd")]
    leg += ([("parts on the front", "#f5b041"), ("ESP32 module", "#48c9b0")] if side == "front" else
            [("marked solder pads for wires", "#d4ac0d"), ("through-hole legs of front parts", "#aab7b8")])
    for i_, (t_, c0) in enumerate(leg):
        ax.add_patch(Rectangle((-98, -105 - i_ * 3.4), 3, 2.2, fc=c0, ec="k", lw=0.4)); ax.text(-94, -104.2 - i_ * 3.4, t_, fontsize=8)
    y_ = 8.0
    for k_, v_ in GLOSS:
        if v_ is None:
            y_ -= 1.4; ax.text(99, y_, k_, fontsize=8.5, fontweight="bold", color="#222"); y_ -= 3.6
        else:
            ax.text(99, y_, k_, fontsize=8, fontweight="bold", color="#0b3d33"); ax.text(124, y_, v_, fontsize=7.6, color="#222"); y_ -= 3.0
    ax.set_aspect("equal"); ax.set_xlim(-100, 180); ax.set_ylim(-122, 15); ax.axis("off")
    ttl = ("FRONT of the board (seen from the front): every part, ESP32 included" if side == "front" else
           "BACK of the board (seen from behind, so left and right are swapped): battery holder BT1, wire pads, ESP bus tracks")
    ax.set_title(f"Baton TX rev J3: {ttl}\nboard {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm, {board.area / 100:.1f} cm2   |   edge >= {WIRE_EDGE} mm from every wall/cage/boss,"
                 f" gimbal cut-outs {GIMBAL_LEAD} mm round the frames for the wires", fontsize=11)
    fig.tight_layout(); fig.savefig(os.path.join(OUTD, f"board_{side}.png")); plt.close(fig)

for sd_ in ("front", "back"):
    sheet(sd_)
print(json.dumps({kk: summary[kk] for kk in ("board", "board_without_wire_room", "esp32", "problems")}, indent=1))
