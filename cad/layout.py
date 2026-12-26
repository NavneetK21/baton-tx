"""Baton TX - component layout, J4 case for the rev K main board ("Pebble" design from the owner's concept drawing).
Every bought part is an envelope (box/cylinder) used for fit checks and shown in the assembly. The real board (every
3D body of fab/rev-K/docs/baton_main.step) is checked separately by check_board.py.
Dimensions marked ASSUMED must be measured on samples before tooling.

Rev J4: the board is the master. Every board-mounted position below is read from pcb/rev_k/board_mech.json
(made by pcb/rev_k_mech.py from kicad/baton_main.kicad_pcb + the board STEP). Front, top to bottom: display at the top
centre on the female socket J4 with a pot above each gimbal; three light pipes and the power button under it; a 5-way trim
at the lower inner corner of each gimbal; 4 menu keys (cross) under the left gimbal, UP / ENTER / DOWN under the right.
Top edge: SE/SF toggles, SB/SC latching pushes, SA push on the left corner, SD roller on the right corner, folding
T-antenna hinged inside the top of the back, folding flush into a T recess. Bottom edge (left to right): 3.5 mm jack, microSD, charge USB-C. Back: the BLM
2 x 18650 holder on the board back, cells changed through a door in the back shell; speaker behind a grille in the left lobe."""
import json as _json
import math
import os as _os
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from geom import *

C = []   # id, name, kind(box|cyl|rbox|obox|poly), params, src (buy/make), note


def add(id_, name, kind, src="buy", note="", **p):
    C.append(dict(id=id_, name=name, kind=kind, src=src, note=note, **p))


BOARD = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "pcb", "rev_k", "board_mech.json")))
FP = BOARD["footprints"]


def fp_xy(ref, dx=0.0, dy=0.0):
    """footprint origin (+ an offset given in the footprint's own KiCad frame, y down) in case CAD coordinates"""
    f = FP[ref]; a = math.radians(f["rot"])
    return (f["x"] + dx * math.cos(a) + dy * math.sin(a), f["y"] + dx * math.sin(a) - dy * math.cos(a))


# ---- display: 1.54in 128x64 OLED module (43.0 x 37.5), its male pins plug into the 8.5 mm female SMD socket J4 on the
# board, so the display PCB sits ~11 mm above the board (owner, rev K). Module thickness (PCB + panel) ASSUMED 3.6.
O_W, O_H, O_T = 43.0, 37.5, 3.6
DISP_STACK = 11.0                          # board front -> display PCB back (8.5 socket + pin shoulder): measure with parts
O_Z0 = FRONT_IN - 0.2                      # module front face (glass) just under the face wall
OX, OY = FP["J4"]["x"], FP["J4"]["y"] + 15.8   # header row 15.8 below the module centre (as rev J)
add("OLED", '1.54" OLED module', "box", c=(OX, OY, O_Z0 - O_T / 2), s=(O_W, O_H, O_T), note="plugs into J4; face frame locates it")
# J5: one smoked panel (1 mm acrylic, laser cut, or printed) carries the display window, the three LEDs behind it and the power button
PANEL = dict(x=0.0, y0=-61.6, y1=-12.0, w=47.0, r=6.0, t=1.0, cl=0.15)
WIN_W, WIN_H = 36.4, 19.0                 # viewing window (active 35.05 x 17.52, centred on the module ASSUMED)
LENS_W, LENS_H, LENS_T = 42.0, 27.0, 1.0

# ---- main PCB plane (rev K board, 148.0 x 106.1 mm)
PCB_T = BOARD["thickness"]
PCB_Z_FRONT = O_Z0 - O_T - DISP_STACK      # -16.8
PCB_Z_BACK = PCB_Z_FRONT - PCB_T
CASE_SCREWS = [(FP[h]["x"], FP[h]["y"]) for h in ("H1", "H2", "H3", "H4")]     # M2 from the back through the board
PCB_PINS = []                              # rev K: no locating pins (H5/H6 removed); the 4 screws locate the board

# ---- gimbals (BetaFPV LiteRadio Nano hall): ears 48 x 41 on 42 x 35 holes (owner's drawing), body below the ears <= 37
# tall (to fit the board's 38 mm cut-outs) and 22 deep: ASSUMED. Centres on the board cut-outs.
GX, GY = 53.5, -40.5
G_W, G_H, G_D, G_FL = 40.0, 35.0, 22.0, -5.5        # body below the ears; ear plate (mounting face) at Z -5.5
G_EAR = (48.0, 41.0, 1.6)
G_HOLES = [(sx * 21.0, sy * 17.5) for sx in (-1, 1) for sy in (-1, 1)]   # 42 x 35 hole pattern (owner's drawing, ~)
G_OPEN_D = 28.0
BEZEL = dict(ri=15.2, ro=19.0, h=BEZEL_RAISE, peg_r=17.1, peg_d=1.8, peg_h=2.0)
POT_SCOOP = dict(r=6.5, depth=1.2, top_w=22.0, rise=0.8)
for s, nm in ((-1, "L"), (1, "R")):
    add(f"G{nm}", f"Gimbal {nm} - BetaFPV Nano hall", "rbox", c=(s * GX, GY, G_FL - G_EAR[2] - G_D / 2), s=(G_W, G_H, G_D), r=3.0,
        note="body below the ears and its depth ASSUMED")
    add(f"G{nm}e", f"Gimbal {nm} ear plate", "rbox", c=(s * GX, GY, G_FL - G_EAR[2] / 2), s=G_EAR[:2] + (G_EAR[2],), r=3.0)


def _body(ref_model, ref_xy):
    """bbox of the STEP body whose model name contains ref_model and whose centre is nearest ref_xy"""
    best = None
    for b in BOARD["bodies"]:
        if ref_model in b["model"]:
            c = ((b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2)
            dd = math.hypot(c[0] - ref_xy[0], c[1] - ref_xy[1])
            if best is None or dd < best[0]:
                best = (dd, b)
    return best[1]


# ---- face pots (RK09K on the board front, shaft through the face): shaft centres from the STEP
POTS = []
for ref, nm in (("RV1", "L"), ("RV2", "R")):
    sh = _body("RK09K_Single_Vertical_1", fp_xy(ref))
    bd = _body("RK09K_Single_Vertical_0", fp_xy(ref))
    POTS.append(((sh["x0"] + sh["x1"]) / 2, (sh["y0"] + sh["y1"]) / 2))
    add(f"PF{nm}", f"Face pot {nm} (RK09K, on PCB front)", "box", c=((bd["x0"] + bd["x1"]) / 2, (bd["y0"] + bd["y1"]) / 2, PCB_Z_FRONT + 3.25),
        s=(bd["x1"] - bd["x0"], bd["y1"] - bd["y0"], 6.5))
    add(f"PS{nm}", f"Face pot shaft {nm} (13.5 above the board: knob stem reaches down 1.5 mm)", "cyl",
        c=(POTS[-1][0], POTS[-1][1], PCB_Z_FRONT + 10.0), r=3.0, h=7.0, axis="z")
POT_KNOB = dict(r=6.0, stem_r=3.9, bore_r=3.05, proud=4.0, grip=4.5)   # printed knob: bore on the d6 shaft (D-flat), skirt in the scoop
POT_HOLE_R = POT_KNOB["stem_r"] + 0.4

# ---- face buttons: 6x6x5 THT tacts on the board front (actuator 5.0 above the board), printed caps with long stems
TACT_TOP = PCB_Z_FRONT + 5.0
KEY_CAP_R = 4.0
KEY_REF = [("K1", "SYS", "SW2"), ("K2", "MDL", "SW3"), ("K3", "TELE", "SW4"), ("K4", "RTN", "SW5"),
           ("KU", "UP", "SW6"), ("KE", "ENTER", "SW7"), ("KD", "DOWN", "SW8")]
KEYS = [(kid, lab) + fp_xy(ref, 3.25, 2.25) for kid, lab, ref in KEY_REF]
KEY_R = {"KE": 3.0}
for kid, lab, x, y in KEYS:
    add(kid, f"Key {lab} tact 6x6x5 THT (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.5), s=(6.0, 6.0, 5.0))
ROW_T, ROW_M, ROW_B = KEYS[0][3], KEYS[1][3], KEYS[3][3]

# ---- trims: K1-1504SA-06 5-way (10 x 10, stick tip 9.2 above the board) at the lower inner corner of each gimbal
TRIM5 = [("TL",) + fp_xy("SW9"), ("TR",) + fp_xy("SW10")]
T5_W, T5_H, T5_CAP_R, T5_HOLE_R = 10.0, 9.2, 6.0, 4.75      # J5: cap disc r 6 covers the hole
for tid, x, y in TRIM5:
    add(tid, f"Trim 5-way {tid} body 10x10x4.4 (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.2), s=(T5_W, T5_W, 4.4))
    add(tid + "s", f"Trim 5-way {tid} stick", "cyl", c=(x, y, PCB_Z_FRONT + (4.4 + T5_H) / 2), r=1.2, h=T5_H - 4.4, axis="z")

# ---- power button + three LEDs (light pipes) above it
PWR = fp_xy("SW1", 3.25, 2.25)
PWR_TACT_TOP = PCB_Z_FRONT + 5.0
add("PWRt", "Power tact 6x6x5 (PCB front): body", "box", c=(PWR[0], PWR[1], PCB_Z_FRONT + 1.75), s=(6.0, 6.0, 3.5))
add("PWRa", "Power tact actuator dia 3.5", "cyl", c=(PWR[0], PWR[1], PCB_Z_FRONT + 4.25), r=1.75, h=1.5, axis="z")
PWR_CAP_R = 3.5                           # J4: 7 mm cap, thin guide ring (the centre light pipe is 5.6 mm above it)
LED_Y = FP["D5"]["y"]
LEDS = [("LB", "ELRS status LED blue 0805 (D6)", FP["D6"]["x"]), ("LG", "Power LED green 0805 (D5)", FP["D5"]["x"]),
        ("LR", "Charge LED red 0805 (D4)", FP["D4"]["x"])]
LED_PIPE_R = 1.6                          # 3.2 mm clear light pipe (printed clear PETG / cut acrylic rod)
for lid, nm, x in LEDS:
    add(lid, nm, "box", c=(x, LED_Y, PCB_Z_FRONT + 0.55), s=(2.0, 1.25, 1.1))

# ---- speaker: J4, flat on the back-shell floor in the left lobe, firing through a grille in the back face.
# 20 x 4 mm round 8 ohm 1 W class (ASSUMED); leads to the J7 pads (board front, bottom left) round the board edge.
SPK_ON_FACE = False
SPK = (-61.0, -82.0); SPK_D, SPK_T = 20.0, 4.0
GRILLE = (16.0, 16.0, 1.2, 2.2)          # grille field w, h; hole dia; pitch
add("SPK", "Speaker 20 x 4 (back floor, left lobe)", "cyl", c=(SPK[0], SPK[1], LOBE_IN + 0.3 + SPK_T / 2), r=SPK_D / 2, h=SPK_T, axis="z")
MCU_ZONE = (-15.0, -78.5, 15.0, -58.5)

# ---- ESP32 FPC antenna (WROOM-32UE U.FL): 20 x 10 FPC stuck on a recess in the back-shell floor, top centre-left,
# away from the cells and the E28 paddle. Position ASSUMED (try it, move it if the link is poor).
ESP_FPC = dict(c=(12.0, -50.0), w=21.0, h=11.0, depth=0.3)   # J4b: moved off the antenna recess (between it and the cells)

# ---- top edge: six shoulder controls, each straddling the split (cap in a notch formed half by each shell, flange trapped
# inside, switch clamped by cage halves from both shells: no side actions). Rev J positions:
#   SE / SF  push buttons on the flat top, x = -/+30
#   SB / SC  3-position slides on the flat top, x = -/+54 (the concept's ovals)
#   SA / SD  latching push buttons on the rounded top corners, pressed diagonally (45 deg)
def lframe(x, y):
    """frame on the outer skin at (x, y): p, t (tangent), n (inward); local v = n, matches shells.place().
    J4: y = 0 means 'on the top edge straight above x' (a projection from y 0 slid along the sloped top wall)"""
    if y == 0.0:
        hit = OUTLINE.exterior.intersection(sg.LineString([(x, 30.0), (x, -60.0)]))
        y = max(g.y for g in getattr(hit, "geoms", [hit]))
    p, t, n = perim_frame(x, y, 0.0)
    if t[0] * n[1] - t[1] * n[0] < 0:
        t = -t
    return p, t, n


def add_local(id_, name, fr, u0, u1, v0, v1, z0, z1, **kw):
    p, t, n = fr
    c = p + t * (u0 + u1) / 2 + n * (v0 + v1) / 2
    add(id_, name, "obox", c=(float(c[0]), float(c[1]), (z0 + z1) / 2), s=(u1 - u0, v1 - v0, z1 - z0),
        ang=math.degrees(math.atan2(t[1], t[0])), **kw)


# J4 shoulder line-up (unchanged from J3d): SA momentary push (left corner), SB latching push, SE 3-pos toggle |
# SF 3-pos toggle, SC latching push, SD roller pot (right corner, the dial pot RV3 on the board front). SA mirrors RV3.
RV3_C = (FP["RV3"]["x"], FP["RV3"]["y"])
# SE/SF moved out from +/-30 to +/-41 (J4): at +/-30 the toggle body and lugs (now behind the board) hit the back bosses
# of the upper case screws H1/H2 (+/-33, -16.5), and inboard the left one would sit in the top USB-C's port slot.
# SB/SC follow out to +/-56.5 to keep a 3 mm wall between the toggle nut seat and the latch cage.
# J4c (owner: top switches equidistant, in line): every top control on ONE line, the split (z -26.5); SB/SC at +/-54.3 =
# halfway between SA (corner, mirrors the RV3 roller) and SE along the curved top edge: 13.41 mm arc each side.
TOP_CTRL = [("SE", -1, (-41.0, 0.0), "toggle"), ("SB", -1, (-54.3, 0.0), "latch"), ("SA", -1, (-RV3_C[0], RV3_C[1]), "push"),
            ("SF", 1, (41.0, 0.0), "toggle"), ("SC", 1, (54.3, 0.0), "latch"), ("SD", 1, RV3_C, "roller")]
# SE/SF: MTS-103 mini toggle ON-OFF-ON (Robu / Robocraze): M6 x 0.75 bushing 9 long, nut 8 AF x 2, body 7.9 (along the
# wall) x 13.2 (along the throw = z) x 10 deep, lugs 4.5, lever 9.5 x d3. Panel 5 mm (2 wall + 3 boss) so ~2 mm of thread
# and the nut show. Axis on the split, body top 1.5 under the board back (z -19.9).
TOGGLE = dict(bush_d=6.0, nut=8.0, lever=9.5, ball=3.0, body=(7.9, 13.2, 10.0), lugs=4.5, throw=25.0, panel=5.0)
TOGGLE["zc"] = Z_SPLIT
assert abs(TOGGLE["zc"] + TOGGLE["body"][1] / 2 - (PCB_Z_BACK - 1.5)) < 0.05, "toggle body must sit 1.5 under the board back"
# SD: 16 x 2 mm dial pot RV3 flat on the board front (wheel 1.6..3.6 above the board, PROVISIONAL footprint); its rim
# pokes out of a slot in the corner wall (front shell). body = the pot under the wheel (12 x 10 x 1.6 ASSUMED).
# SD part: Probots PRO2301 B103 (wheel 16 x 2, body 10 wide, vendor drawing); pin-row distance still to check on a real part.
ROLLER = dict(d=16.0, t=2.0, body=(12.0, 10.0, 1.6), slot_cl=0.5, axis="z", wall_min=1.0)
ROLLER["zc"] = PCB_Z_FRONT + 1.6 + ROLLER["t"] / 2

CTRL_FR = {nm: lframe(*pos) for nm, s, pos, k in TOP_CTRL}
_sk = off(crown(ROLLER["zc"]))
ROLLER["protrude"] = ROLLER["d"] / 2 - _sk.exterior.distance(sg.Point(*RV3_C))     # rim beyond the outer skin


def roller_centre():
    return np.array(RV3_C)


_vc = ROLLER["d"] / 2 - ROLLER["protrude"]
add_local("SD", "SD dial pot body (RV3, flat on the board front)", CTRL_FR["SD"],
          -ROLLER["body"][0] / 2, ROLLER["body"][0] / 2, _vc - ROLLER["body"][1] / 2, _vc + ROLLER["body"][1] / 2,
          PCB_Z_FRONT, PCB_Z_FRONT + ROLLER["body"][2])
add("SDk", "SD roller wheel (rim through the corner-wall slot)", "cyl", c=(RV3_C[0], RV3_C[1], ROLLER["zc"]), r=ROLLER["d"] / 2,
    h=ROLLER["t"], axis="z")
# push buttons: 5.8 x 5.8 self-locking (SA/SD/SF) or non-locking (SE) switch, 7 mm tall incl. plunger (ASSUMED)
BTN_HEX = [(-5.25, -3.1), (-3.6, -4.75), (3.6, -4.75), (5.25, -3.1), (5.25, 3.1), (3.6, 4.75), (-3.6, 4.75), (-5.25, 3.1)]   # (u, w) cap face 10.5 x 11 (J3: was 15 tall)
BTN_W0 = 0.0                               # J4c: push/latch buttons centred ON the split, in line with the toggles (J3: 1.5 below)
BTN_PROUD, BTN_FL = 1.2, (2.55, 3.45)
BTN_VPT, BTN_PL, BTN_BODY, BTN_TRAVEL = 4.0, 3.0, 4.0, 2.8
BTN_SW = 5.8
BTN_FLANGE_GROW = 0.7
BTN_WELL = (5.25 + BTN_FLANGE_GROW + 0.3, 4.75 + BTN_FLANGE_GROW + 0.3, 6.5)
# slides: SS-13D07-type 1P3T vertical slide, 2 + 2 mm travel, turned to slide FRONT <-> BACK (along Z)
SL_FRAME, SL_KNOB, SL_PINS, SL_TRAVEL = (4.5, 4.7, 12.7), (2.0, 4.0, 2.0), 3.3, 2.0      # (u, v, w)
SL_CAP = (8.0, 7.0)
SL_SLOT = (SL_CAP[0] / 2 + 0.25, SL_CAP[1] / 2 + SL_TRAVEL + 0.25)
SL_FL_HALF = (SL_SLOT[0] + 0.6, SL_SLOT[1] + SL_TRAVEL + 0.6)
SL_PROUD, SL_FL, SL_VFT = 1.6, (2.85, 3.7), 3.8
SL_CHAN = (SL_FL_HALF[0] + 0.3, SL_FL_HALF[1] + SL_TRAVEL + 0.3, SL_FL[1] + 0.2)

for nm, s, u, kind in TOP_CTRL:
    fr = CTRL_FR[nm]
    if kind == "slide":
        fu, fv, fw = SL_FRAME
        add_local(nm, f"{nm} 3-pos slide switch (front/back)", fr, -fu / 2, fu / 2, SL_VFT, SL_VFT + fv, Z_SPLIT - fw / 2, Z_SPLIT + fw / 2)
        add_local(nm + "k", f"{nm} slide knob", fr, -SL_KNOB[0] / 2, SL_KNOB[0] / 2, SL_VFT - SL_KNOB[1], SL_VFT, Z_SPLIT - SL_KNOB[2] / 2, Z_SPLIT + SL_KNOB[2] / 2)
        add_local(nm + "p", f"{nm} pins + wires", fr, -1.0, 1.0, SL_VFT + fv, SL_VFT + fv + SL_PINS, Z_SPLIT - 4.0, Z_SPLIT + 4.0)
    elif kind == "toggle":
        T = TOGGLE
        bw, bz, bd = T["body"]
        v0 = T["panel"] + 0.05                                         # body face on the inner face of the boss
        add_local(nm, f"{nm} MTS-103 3-pos ON-OFF-ON toggle (panel mount)", fr, -bw / 2, bw / 2, v0, v0 + bd,
                  T["zc"] - bz / 2, T["zc"] + bz / 2)
        add_local(nm + "k", f"{nm} M6 bushing through the panel", fr, -T["bush_d"] / 2, T["bush_d"] / 2, -2.0, v0,
                  T["zc"] - T["bush_d"] / 2, T["zc"] + T["bush_d"] / 2)
        add_local(nm + "p", f"{nm} lugs + wires", fr, -bw / 2, bw / 2, v0 + bd, v0 + bd + T["lugs"], T["zc"] - 4.0, T["zc"] + 4.0)
    elif kind == "roller":
        pass                                                           # added after the board numbers below (ROLLER)
    else:
        h = BTN_SW / 2
        zb = Z_SPLIT + BTN_W0
        add_local(nm, f"{nm} {'momentary' if kind == 'push' else 'latching'} push switch 5.8 mm", fr, -h, h,
                  BTN_VPT + BTN_PL, BTN_VPT + BTN_PL + BTN_BODY, zb - h, zb + h)
        add_local(nm + "k", f"{nm} plunger", fr, -1.2, 1.2, BTN_VPT, BTN_VPT + BTN_PL, zb - 1.2, zb + 1.2)
        add_local(nm + "p", f"{nm} pins bent flat + wires", fr, -h, h, BTN_VPT + BTN_PL + BTN_BODY, BTN_VPT + BTN_PL + BTN_BODY + 1.2, zb - 2.5, zb + 2.5)


def top_seat(x, half):
    return min(inner_top_y(xx) for xx in np.linspace(x - half, x + half, 9)) - 0.2


def _bb(ref_model, ref_xy):
    b = _body(ref_model, ref_xy)
    return b


def add_body(id_, name, model, ref, src="buy"):
    """board part envelope straight from its STEP body (bbox), in case coordinates"""
    b = _body(model, fp_xy(ref))
    add(id_, name, "box", src=src, c=((b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2, PCB_Z_FRONT + (b["z0"] + b["z1"]) / 2),
        s=(b["x1"] - b["x0"], b["y1"] - b["y0"], b["z1"] - b["z0"]))
    return b


# ---- ports (board-mounted; mouths 1 mm past the board edge). Top edge: data USB-C J3. Bottom edge: jack J6, microSD J5,
# charge USB-C J1. Openings: front shell, with a slot down to the split filled by a back-shell tongue (straight pull).
_b = add_body("USBT", "USB-C data 16P top-mount J3 (top edge)", "HRO_TYPE-C-31-M-12", "J3")
UD_X, UT_Z = FP["J3"]["x"], PCB_Z_FRONT + 1.63
_b = add_body("USBB", "USB-C charge 6P top-mount J1 (bottom edge)", "USB4125", "J1")
UC_X, UC_Z = FP["J1"]["x"], PCB_Z_FRONT + 1.63
_b = add_body("USD", "microSD push-push TF-01A J5 (card from outside)", "TF-01A", "J5")
SD_X, SD_Z = FP["J5"]["x"] + 0.0, PCB_Z_FRONT + 0.93
_b = add_body("JACK", "3.5 mm jack PJ-327A0-SMT J6 (bottom edge)", "PJ-327A0_SMD_0", "J6")
_b = add_body("JACKb", "3.5 mm jack barrel", "PJ-327A0_SMD_1", "J6")
JACK_X, JACK_D, JACK_Z = FP["J6"]["x"], 6.2, PCB_Z_FRONT + 2.25
SD_X = (_body("TF-01A", fp_xy("J5"))["x0"] + _body("TF-01A", fp_xy("J5"))["x1"]) / 2    # card slot centre
add_body("E28", "E28-2G4M27SX 20x16x2.9, U.FL on the module", "E28-2G4M27SX_1", "U9")
UFL_XY = (12.1, -7.8)
add("J4", "OLED female socket J4 1x7 H8.5 (HX PM2.54-1x7P)", "box", c=(OX, FP["J4"]["y"], PCB_Z_FRONT + 4.25), s=(17.8, 2.6, 8.5))
add_body("ESP", "ESP32-WROOM-32UE U8 (board BACK, U.FL)", "ESP32-WROOM-32", "U8")

PORT_MOUTH = {}                                     # J4b: connector mouth (y of its outer face) per port, for the plug pockets
for _pid in ("USBT", "USBB", "USD", "JACKb"):
    _c = next(c for c in C if c["id"] == _pid)
    PORT_MOUTH[_pid] = _c["c"][1] + _c["s"][1] / 2 if _pid == "USBT" else _c["c"][1] - _c["s"][1] / 2
# plug pockets: open from the outer face to 0.25 mm before each mouth, sized for the plug body (overmould):
# USB-C 13.0 x 7.0 (typical overmoulds 12.4 x 6.5; a fatter one will not seat), microSD 16 x 5 (fingernail), jack d10.
PLUG_POCKET = {"USBT": (13.2, 7.2), "USBB": (13.2, 7.2), "USD": (16.0, 5.0), "JACKb": (10.0, 10.0)}
PLUG_POCKET_R = {"USBT": 2.0, "USBB": 2.0}         # USB pockets are rounded rectangles like the overmoulds; others stadium/round

# ---- BLM dual-18650 holder BT1 on the board BACK (horizontal, pack end right), cells changed through the back door
_hb = add_body("BT1", "BLM 2 x 18650 SMD holder BT1 (board back)", "BLM_2x18650_SMD_0", "BT1")
CELL_R, CELL_L = 9.3, 65.2
CELLS = []
for k, mdl in enumerate(("BLM_2x18650_SMD_5", "BLM_2x18650_SMD_6")):
    b = _body(mdl, fp_xy("BT1"))
    c = ((b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2, PCB_Z_FRONT + (b["z0"] + b["z1"]) / 2)
    CELLS.append(c)
    add(f"B{k + 1}", f"18650 cell {k + 1} (in BT1)", "cyl", c=c, r=CELL_R, h=CELL_L, axis="x")
CELL_X0, CELL_X1 = CELLS[0][0] - CELL_L / 2, CELLS[0][0] + CELL_L / 2
CELL_Y0, CELL_Y1 = min(c[1] for c in CELLS) - CELL_R, max(c[1] for c in CELLS) + CELL_R
CELL_ZB = CELLS[0][2] - CELL_R                       # cells' back-most point (-38.8)
assert CELL_ZB > BACK_IN + 0.4, "cells must clear the back floor"
# door: opening 1.6 past the cell ends / 0.7 past their sides (they lift straight out of the holder), recess 0.8 wider and 1.2 deep for the door
# plate; tabs on the LEFT edge slide under the wall, a flexing latch on the RIGHT edge (the bottom land is too narrow)
DOOR = dict(x0=CELL_X0 - 1.6, x1=CELL_X1 + 1.6, y0=CELL_Y0 - 0.7, y1=CELL_Y1 + 0.7, grow=0.8, depth=1.2)

# ---- snaps (6) and lap joint
SNAPS = [(-12.0, 0.0), (12.0, 0.0), (-80.8, -48.0), (80.8, -48.0), (-50.0, -111.0), (50.0, -111.0)]   # J4: top pair in from +/-42 (SE/SF moved there)
# J4b side grips (owner: "more designer slots"): a field of 9 slanted, round-ended slots on each side, running from the back
# edge round up over the split into the front shell. Lengths follow a lens (longest mid-grip), the field leans back like a
# swept fin. y = slot centre on the side, len along the slant, z centre.
SIDE_GRIP = dict(y0=-57.0, pitch=5.2, n=9, width=2.0, depth=0.8, slant=24.0, len_max=17.0, len_min=8.0, zc=-23.5, z_lo=LOBE_Z - 1.0)
LAP_IN, LAP_H, LAP_CL = 1.05, 1.5, 0.1

# ---- folding T-antenna paddle (E28). J4b (owner): the hinge is INSIDE the back shell at the top centre and the folded
# paddle lies in a T-shaped recess, its outer face flush with the back. The knuckle (r = half the paddle thickness, so it
# never stands proud) turns in a pocket under the top edge; a notch through the top-back edge lets the stem stand up.
# Two d2 pins (or M2 x 6 screws) go through the inside lugs into blind holes in the knuckle ends; the knuckle is split
# in the middle (slot 3.2 wide) so the U.FL coax passes through at any angle.
ANT_T, ANT_STEM, ANT_STEM_W, ANT_HEAD = 5.4, 24.0, 10.0, (62.0, 10.0)
ANT_KN_R, ANT_KN_L = ANT_T / 2 - 0.05, 14.0
ANT_LUG_T = 3.2
ANT_PIV = (0.0, -4.0, BACK_Z + ANT_T / 2)
ANT_PIN = dict(d=2.0, depth=3.0)
ANT_CL = 0.4                                   # recess clearance round the paddle
ANT_RECESS_DEPTH = ANT_T + 0.3

# ---- the rev K main board (outline from Edge.Cuts)
PCB_POLY = sg.Polygon(BOARD["outline"]).buffer(0)
add("PCB", "Main PCB rev K (148.0 x 106.1, 4-layer)", "poly", src="make", poly=PCB_POLY, z0=PCB_Z_BACK, z1=PCB_Z_FRONT,
    holes=CASE_SCREWS)
