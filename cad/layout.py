"""Baton TX - component layout, rev J ("Pebble" design from the owner's concept drawing).
Every bought part is an envelope (box/cylinder) used for fit checks and shown in the assembly.
Dimensions marked ASSUMED must be measured on samples before tooling.

Rev J front, top to bottom: display at the top centre with a pot above each gimbal; power button under the display with
the blue ELRS light on its left and the power/charge light on its right; speaker grille under that; a tiny 5-way trim
joystick at the lower inner corner of each gimbal; 4 menu keys (2 x 2) under the left gimbal, UP / ENTER / DOWN under the
right gimbal (no scroll wheel). Top edge: SE/SF push buttons, SB/SC slides, SA/SD on the rounded corners, folding
T-antenna hinged at the top of the back. Back: flat, with a 2 x 18650 bay (spring contacts in the back shell, not on the
PCB) behind the board, under one door."""
import math
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from geom import *

C = []   # id, name, kind(box|cyl|rbox|obox|poly), params, src (buy/make), note


def add(id_, name, kind, src="buy", note="", **p):
    C.append(dict(id=id_, name=name, kind=kind, src=src, note=note, **p))


# ---- gimbals (BetaFPV Nano hall, 42 wide x 35 tall frame, 22 mm below the flange: ASSUMED)
GX, GY = 52.0, -40.0
G_W, G_H, G_D, G_FL = 42.0, 35.0, 22.0, -5.5        # flange (mounting face) at Z -5.5
G_HOLES = [(sx * 17.5, sy * 14.0) for sx in (-1, 1) for sy in (-1, 1)]   # ASSUMED 35 x 28 pattern
G_OPEN_D = 28.0
G_BEZEL = (19.0, 19.8, 0.5)                          # decorative recessed ring round each stick: r in, r out, depth
for s, nm in ((-1, "L"), (1, "R")):
    add(f"G{nm}", f"Gimbal {nm} - BetaFPV Nano hall", "rbox", c=(s * GX, GY, G_FL - G_D / 2), s=(G_W, G_H, G_D), r=3.0,
        note="35x42 frame turned 42 wide; depth 22 below flange and hole pattern ASSUMED")

# ---- display: 1.54in 128x64 OLED, SSD1309 (Waveshare-size module 43.0 x 37.5, or bare panel + adapter in the same pocket)
OX, OY = 0.0, -23.5                       # top centre: module top 4.75 below the top edge
O_W, O_H, O_T = 43.0, 37.5, 4.5           # module thickness ASSUMED
O_Z0 = FRONT_IN - 0.2                     # module front face
add("OLED", '1.54" OLED module', "box", c=(OX, OY, O_Z0 - O_T / 2), s=(O_W, O_H, O_T), note="soldered to the main board by its header on a 3.5 mm spacer; face frame locates it")
WIN_W, WIN_H = 36.4, 19.0                 # viewing window (active 35.05 x 17.52, centred on the module ASSUMED)
LENS_W, LENS_H, LENS_T = 42.0, 27.0, 1.0

# ---- main PCB plane (rev J). Shape = whatever the case leaves free at this height (see PCB_POLY at the end).
PCB_Z_FRONT, PCB_T = -10.2, 1.6
PCB_Z_BACK = PCB_Z_FRONT - PCB_T
PCB_KEEPIN = off(WALL + crown(PCB_Z_FRONT - PCB_T / 2) + 0.6)
CASE_SCREWS = [(-26.5, -26.0), (26.5, -26.0), (-33.0, -70.0), (33.0, -70.0)]     # M2 from the back, through the board
PCB_PINS = [(-26.5, -50.0), (26.5, -50.0)]                                         # locating pins in the front shell

# ---- pots above the gimbals (RK09K on the PCB front, shaft through the face)
POTS = [(-44.5, -11.5), (44.5, -11.5)]
for (fx, fy), nm in zip(POTS, ("L", "R")):
    add(f"PF{nm}", f"Face pot {nm} (RK09K, on PCB front)", "box", c=(fx, fy, PCB_Z_FRONT + 3.25), s=(9.8, 11.0, 6.5))
    add(f"PS{nm}", f"Face pot shaft {nm}", "cyl", c=(fx, fy, 2.0), r=3.0, h=10.0, axis="z")

# ---- face buttons: 6x6x5 THT tacts on the PCB front, printed caps through the face
TACT_TOP = PCB_Z_FRONT + 5.0              # actuator tip
KEY_CAP_R = 4.0                           # 8 mm round caps (concept drawing ~8.6)
KEYS = [("K1", "SYS", -56.0, -65.0), ("K2", "MDL", -43.5, -65.0), ("K3", "TELE", -56.0, -77.5), ("K4", "RTN", -43.5, -77.5),
        ("KU", "UP", 49.75, -63.5), ("KE", "ENTER", 49.75, -72.0), ("KD", "DOWN", 49.75, -80.5)]
KEY_R = {"KE": 3.0}                       # ENTER cap is smaller (6 mm)
for kid, lab, x, y in KEYS:
    add(kid, f"Key {lab} tact 6x6x5 THT (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.5), s=(6.0, 6.0, 5.0))

# ---- trims: one tiny 5-way joystick per side at the lower inner corner of each gimbal (Pocket-style)
# SparkFun COM-10063 class (SF303GJ26-3), 10 x 10 x 9 mm SMD, stick tip 9 above the board: ASSUMED. Printed thumb cap.
TRIM5 = [("TL", -24.6, -62.0), ("TR", 24.6, -62.0)]
T5_W, T5_H, T5_CAP_R, T5_HOLE_R = 10.0, 9.0, 3.0, 4.75
for tid, x, y in TRIM5:
    add(tid, f"Trim 5-way joystick {tid} body 10x10x5 (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.5), s=(T5_W, T5_W, 5.0),
        note="SF303GJ26-3 / COM-10063 class; body height and stick diameter ASSUMED")
    add(tid + "s", f"Trim 5-way joystick {tid} stick", "cyl", c=(x, y, PCB_Z_FRONT + (5.0 + T5_H) / 2), r=1.2, h=T5_H - 5.0, axis="z")

# ---- power button (plain cap) + two indicator light pipes beside it
PWR = (0.0, -51.0)
PWR_TACT_TOP = PCB_Z_FRONT + 5.0
add("PWRt", "Power tact 6x6x5 (PCB front): body", "box", c=(PWR[0], PWR[1], PCB_Z_FRONT + 1.75), s=(6.0, 6.0, 3.5))
add("PWRa", "Power tact actuator dia 3.5", "cyl", c=(PWR[0], PWR[1], PCB_Z_FRONT + 4.25), r=1.75, h=1.5, axis="z")
PWR_CAP_R = 4.0
LEDS = [("LB", "ELRS status LED blue 0805", -12.5), ("LG", "Power/charge LEDs red + green 0805 (under one pipe)", 12.5)]
LED_PIPE_R = 1.6                          # 3.2 mm clear light pipe (printed clear PETG / cut acrylic rod)
for lid, nm, x in LEDS:
    add(lid, nm, "box", c=(x, PWR[1], PCB_Z_FRONT + 0.4), s=(2.0, 2.0, 0.8))

# ---- speaker under the power button, front-firing through a grille; leads to board pads
SPK = (0.0, -67.5); SPK_D, SPK_T = 12.0, 3.0
GRILLE = (20.0, 10.0, 1.1, 2.1)          # grille field w, h; hole dia; pitch
add("SPK", "Speaker 12 mm (front-firing, leads to board pads)", "cyl", c=(SPK[0], SPK[1], FRONT_IN - 0.3 - SPK_T / 2), r=SPK_D / 2, h=SPK_T, axis="z")


# ---- top edge: six shoulder controls, each straddling the split (cap in a notch formed half by each shell, flange trapped
# inside, switch clamped by cage halves from both shells: no side actions). Rev J positions:
#   SE / SF  push buttons on the flat top, x = -/+30
#   SB / SC  3-position slides on the flat top, x = -/+54 (the concept's ovals)
#   SA / SD  latching push buttons on the rounded top corners, pressed diagonally (45 deg)
def lframe(x, y):
    """frame on the outer skin at (x, y): p, t (tangent), n (inward); local v = n, matches shells.place()"""
    p, t, n = perim_frame(x, y, 0.0)
    if t[0] * n[1] - t[1] * n[0] < 0:
        t = -t
    return p, t, n


def add_local(id_, name, fr, u0, u1, v0, v1, z0, z1, **kw):
    p, t, n = fr
    c = p + t * (u0 + u1) / 2 + n * (v0 + v1) / 2
    add(id_, name, "obox", c=(float(c[0]), float(c[1]), (z0 + z1) / 2), s=(u1 - u0, v1 - v0, z1 - z0),
        ang=math.degrees(math.atan2(t[1], t[0])), **kw)


_cr = corner_pt(1)
TOP_CTRL = [("SE", -1, (-30.0, 0.0), "push"), ("SB", -1, (-54.0, 0.0), "slide"), ("SA", -1, (-_cr[0], _cr[1]), "latch"),
            ("SF", 1, (30.0, 0.0), "latch"), ("SC", 1, (54.0, 0.0), "slide"), ("SD", 1, _cr, "latch")]
CTRL_FR = {nm: lframe(*pos) for nm, s, pos, k in TOP_CTRL}
# push buttons: 5.8 x 5.8 self-locking (SA/SD/SF) or non-locking (SE) switch, 7 mm tall incl. plunger (ASSUMED)
BTN_HEX = [(-5.25, -5.0), (-2.6, -7.5), (2.6, -7.5), (5.25, -5.0), (5.25, 5.0), (2.6, 7.5), (-2.6, 7.5), (-5.25, 5.0)]   # (u, w) cap face 10.5 x 15
BTN_PROUD, BTN_FL = 1.2, (2.55, 3.45)
BTN_VPT, BTN_PL, BTN_BODY, BTN_TRAVEL = 4.0, 3.0, 4.0, 2.8
BTN_SW = 5.8
BTN_FLANGE_GROW = 0.7
BTN_WELL = (5.25 + BTN_FLANGE_GROW + 0.3, 7.5 + BTN_FLANGE_GROW + 0.3, 6.5)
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
    else:
        h = BTN_SW / 2
        add_local(nm, f"{nm} {'momentary' if kind == 'push' else 'latching'} push switch 5.8 mm", fr, -h, h,
                  BTN_VPT + BTN_PL, BTN_VPT + BTN_PL + BTN_BODY, Z_SPLIT - h, Z_SPLIT + h)
        add_local(nm + "k", f"{nm} plunger", fr, -1.2, 1.2, BTN_VPT, BTN_VPT + BTN_PL, Z_SPLIT - 1.2, Z_SPLIT + 1.2)
        add_local(nm + "p", f"{nm} pins bent flat + wires", fr, -h, h, BTN_VPT + BTN_PL + BTN_BODY, BTN_VPT + BTN_PL + BTN_BODY + 1.2, Z_SPLIT - 2.5, Z_SPLIT + 2.5)


def top_seat(x, half):
    return min(inner_top_y(xx) for xx in np.linspace(x - half, x + half, 9)) - 0.2


def _ys(geom):
    return [g.y for g in getattr(geom, "geoms", [geom])]


# ---- ports. Top edge: one USB-C (data + charge), left of centre, under the display (mid-mount: <= 3.1 mm tall there).
# Bottom edge (flat middle), left to right: XT60 (board back), charge-only USB-C, microSD (card from outside), 3.5 mm jack.
PCB_TOP = max(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(0, 20), (0, -60)]))))
UD_X = -12.0
UT_Z = PCB_Z_FRONT + 0.9                    # mid-mount 16P USB-C (sinks into a board slot): mouth centre 0.9 above the board ASSUMED
add("USBT", "USB-C data/charge 16P mid-mount (on board, top edge)", "box", c=(UD_X, PCB_TOP + 0.6 - 3.675, UT_Z), s=(8.94, 7.35, 3.26))


def bot_y(x, w=0.0):
    """lowest usable board y under a bottom-edge connector of width w centred at x (the wall curves, so take the worst)"""
    return max(min(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(xx, -50), (xx, -130)])))) for xx in np.linspace(x - w / 2, x + w / 2, 7))


XT_X = -30.5
XT_W, XT_L, XT_H = 15.5, 18.2, 8.4
XT_Y = bot_y(XT_X, XT_W) - 0.6 + XT_L / 2
XT_Z = PCB_Z_BACK - XT_H / 2
add("XT60", "XT60PW-M right-angle board-mount (board back, faces down)", "box", c=(XT_X, XT_Y, XT_Z), s=(XT_W, XT_L, XT_H))
UC_X = -11.0
UC_Z = PCB_Z_FRONT + 1.63
add("USBB", "USB-C charge-only 6P top-mount (on board, faces down)", "box", c=(UC_X, bot_y(UC_X, 8.94) - 0.6 + 3.4, UC_Z), s=(8.94, 6.8, 3.26))
SD_X = 4.5
SD_Z = PCB_Z_FRONT + 0.93
add("USD", "microSD push-push TF-01A (card from outside through the bottom wall)", "box", c=(SD_X, bot_y(SD_X, 14.74) + 0.3 + 7.25, SD_Z), s=(14.74, 14.5, 1.85))
JACK_X, JACK_D = 21.5, 6.2
JACK_Z = PCB_Z_FRONT + 2.25                 # XKB PJ-327A0-SMT, barrel centre 2.25 above the board
add("JACK", "3.5 mm jack XKB PJ-327A0-SMT (on board, bottom edge)", "box", c=(JACK_X, bot_y(JACK_X, 6.1) - 0.3 + 7.025, JACK_Z), s=(6.1, 14.05, 4.5))
add("JACKb", "3.5 mm jack barrel", "cyl", c=(JACK_X, bot_y(JACK_X, 6.1) - 0.3, JACK_Z), r=2.5, h=0.6, axis="y")

# ---- board-front electronics envelopes (zones; final positions come from the PCB layout)
add("E28", "E28-2G4M27SX 20x16x2.9, U.FL on the module (top edge)", "box", c=(6.0, PCB_TOP - 1.5 - 8.0, PCB_Z_FRONT + 1.45), s=(20.0, 16.0, 2.9))
UFL_XY = (12.0, PCB_TOP - 4.0)
add("MCU", "STM32H563VIT6 LQFP-100 + decoupling (zone)", "box", c=(-6.0, -30.0, PCB_Z_FRONT + 0.8), s=(16.0, 16.0, 1.6))
add("OLEDh", "OLED header on 3.5 mm spacer", "box", c=(0.0, -40.5, PCB_Z_FRONT + 1.75), s=(18.0, 2.6, 3.5))

# ---- 2 x 18650 bay in the back shell, behind the board (cells along Y, side by side); spring + flat contacts slide into
# slots in the bay end walls (Keystone 209/228 class, ASSUMED); wires to a 4-pin socket on the board back.
CELL_R, CELL_L = 9.3, 65.2
BAY_X, BAY_Y0, BAY_Y1 = 9.65, -10.0, -84.0          # cell centre x (+/-), bay inner ends (contact faces 1 mm inside)
CELL_Z = BACK_IN + 0.5 + CELL_R                      # cells rest on cradle ribs 0.5 above the back floor
for sx, nm in ((-1, "1"), (1, "2")):
    add(f"B{nm}", f"18650 cell {nm}", "cyl", c=(sx * BAY_X, (BAY_Y0 + BAY_Y1) / 2, CELL_Z), r=CELL_R, h=CELL_L, axis="y")
DOOR_OPEN = (20.6, -11.5, -82.5)                     # half-width, top, bottom (through the back wall)
DOOR_RECESS = (21.8, -10.3, -83.7, 1.2)             # half-width, top, bottom, depth

# ---- snaps (6) and lap joint
SNAPS = [(-77.6, -17.5), (77.6, -17.5), (-78.2, -70.0), (78.2, -70.0), (-44.0, -100.6), (44.0, -100.6)]
LAP_IN, LAP_H, LAP_CL = 1.05, 1.5, 0.1

# ---- folding T-antenna paddle, hinged at the top of the back (Pocket-style: stands up to fly, folds flat on the back)
ANT_PIV = (0.0, -4.0, BACK_Z - 3.0)
ANT_T, ANT_STEM, ANT_STEM_W, ANT_HEAD = 5.4, 24.0, 10.0, (62.0, 10.0)
ANT_KN_R, ANT_KN_L = 3.6, 14.0
ANT_LUG_T = 3.2


# ---- the main board: everything the case leaves free at the board plane (analytic; pcb/rev_j_area.py slices the real
# shells to confirm it). Cut-outs: gimbal frames (+1 mm), shoulder-control cages (+0.5), snap hooks, antenna-lead notch.
def _ctrl_keepout(nm, kind):
    p, t, n = CTRL_FR[nm]
    if kind == "slide":
        boxes = [(-(SL_CHAN[0] + 1.0) - 0.5, (SL_CHAN[0] + 1.0) + 0.5, -5.0, SL_CHAN[2] + 0.5),
                 (-SL_FRAME[0] / 2 - 1.2 - 0.5, SL_FRAME[0] / 2 + 1.2 + 0.5, -5.0, SL_VFT + SL_FRAME[1] + 1.1 + 0.5)]
    else:
        hu = BTN_WELL[0] + 1.0
        boxes = [(-hu - 0.5, hu + 0.5, -5.0, BTN_WELL[2] + 0.5 + 0.5)]
    out = []
    for u0, u1, v0, v1 in boxes:
        q = [p + t * u + n * v for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        out.append(sg.Polygon([tuple(x) for x in q]))
    return out


PCB_POLY = PCB_KEEPIN
for _s in (-1, 1):
    PCB_POLY = PCB_POLY.difference(sg.box(_s * GX - G_W / 2 - 1.0, GY - G_H / 2 - 1.0, _s * GX + G_W / 2 + 1.0, GY + G_H / 2 + 1.0))
for nm, s_, pos, kind in TOP_CTRL:
    for kp in _ctrl_keepout(nm, kind):
        PCB_POLY = PCB_POLY.difference(kp)
for _x, _y in SNAPS:
    PCB_POLY = PCB_POLY.difference(sg.Point(_x, _y).buffer(6.0))
PCB_POLY = PCB_POLY.difference(sg.box(UFL_XY[0] - 1.5, PCB_TOP - 1.3, UFL_XY[0] + 1.5, 5.0))      # antenna-lead notch
PCB_POLY = PCB_POLY.buffer(-0.5, join_style=1).buffer(0.5, join_style=1)
if PCB_POLY.geom_type != "Polygon":
    PCB_POLY = max(PCB_POLY.geoms, key=lambda g: g.area)
add("PCB", "Main PCB (rev J: one board round both gimbals; custom, 4-layer)", "poly", src="make", poly=PCB_POLY, z0=PCB_Z_BACK, z1=PCB_Z_FRONT,
    holes=CASE_SCREWS + PCB_PINS)
