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
G_BEZEL = (19.0, 19.8, 0.5)                          # J2 decorative ring (J3: replaced by the raised clip-in bezel rings)
# J3 raised bezel rings (separate printed parts, accent colour): r in, r out, height above the face; 3 pegs into the face
BEZEL = dict(ri=15.2, ro=19.0, h=BEZEL_RAISE, peg_r=17.1, peg_d=1.8, peg_h=2.0)
# J3 pot scoops: round recess round each pot + a V-ramp out through the top edge (owner's concept); straight pull
POT_SCOOP = dict(r=6.5, depth=1.2, top_w=22.0, rise=0.8)
for s, nm in ((-1, "L"), (1, "R")):
    add(f"G{nm}", f"Gimbal {nm} - BetaFPV Nano hall", "rbox", c=(s * GX, GY, G_FL - G_D / 2), s=(G_W, G_H, G_D), r=3.0,
        note="35x42 frame turned 42 wide; depth 22 below flange and hole pattern ASSUMED")

# ---- display: 1.54in 128x64 OLED, SSD1309 (Waveshare-size module 43.0 x 37.5, or bare panel + adapter in the same pocket)
OX, OY = 0.0, -26.7                       # top centre (J3: 1.2 lower, under the lower traced top edge; J3b: 2 mm lower again for MCU routing room, owner)
O_W, O_H, O_T = 43.0, 37.5, 4.5           # module thickness ASSUMED
O_Z0 = FRONT_IN - 0.2                     # module front face
add("OLED", '1.54" OLED module', "box", c=(OX, OY, O_Z0 - O_T / 2), s=(O_W, O_H, O_T), note="soldered to the main board by its header on a 3.5 mm spacer; face frame locates it")
WIN_W, WIN_H = 36.4, 19.0                 # viewing window (active 35.05 x 17.52, centred on the module ASSUMED)
LENS_W, LENS_H, LENS_T = 42.0, 27.0, 1.0

# ---- main PCB plane (rev J). Shape = whatever the case leaves free at this height (see PCB_POLY at the end).
PCB_Z_FRONT, PCB_T = -10.2, 1.6
PCB_Z_BACK = PCB_Z_FRONT - PCB_T
PCB_KEEPIN = off(WALL + crown(PCB_Z_FRONT - PCB_T / 2) + 0.6)
CASE_SCREWS = [(-31.0, -16.5), (31.0, -16.5), (-67.5, -92.5), (49.0, -90.5)]     # M2 from the back, through the board (J3d, owner: upper pair between the face pots and the top USB-C / RF buck; lower pair H3 below D1, H4 below the DOWN key)
PCB_PINS = [(-26.5, -50.0), (26.5, -50.0)]                                         # locating pins in the front shell

# ---- pots above the gimbals (RK09K on the PCB front, shaft through the face)
POTS = [(-44.5, -13.0), (44.5, -13.0)]          # J2: 1.5 mm lower, clear of the top-edge snap hooks
for (fx, fy), nm in zip(POTS, ("L", "R")):
    add(f"PF{nm}", f"Face pot {nm} (RK09K, on PCB front)", "box", c=(fx, fy, PCB_Z_FRONT + 3.25), s=(9.8, 11.0, 6.5))
    add(f"PS{nm}", f"Face pot shaft {nm}", "cyl", c=(fx, fy, 2.0), r=3.0, h=10.0, axis="z")

# ---- face buttons: 6x6x5 THT tacts on the PCB front, printed caps through the face
TACT_TOP = PCB_Z_FRONT + 5.0              # actuator tip
KEY_CAP_R = 4.0                           # 8 mm round caps (concept drawing ~8.6)
# left menu keys: a cross (diamond) round (-51, -76), 8.5 mm from the centre: SYS up, MDL left, TELE right, RTN down
# J3 face grid: both key groups are centred on the gimbal axes (x = +/-GX) on three shared rows, ROWS = top / middle /
# bottom; the trims sit on the top row, the speaker grille on the middle row, the power button and LEDs on their own row.
ROW_T, ROW_M, ROW_B = -66.0, -74.5, -83.0
KX, KY, KP = -49.0, ROW_M, ROW_M - ROW_B                 # 8.5 mm pitch (J3b, owner: both groups 3 mm inboard, symmetric about the centre)
KXR = -KX           # right column mirrors the left cross; at x 49 the 6x6 THT tact legs (6.5 mm apart) clear the ESP32 on the board back by 2.85 mm
KEYS = [("K1", "SYS", KX, ROW_T), ("K2", "MDL", KX - KP, ROW_M), ("K3", "TELE", KX + KP, ROW_M), ("K4", "RTN", KX, ROW_B),
        ("KU", "UP", KXR, ROW_T), ("KE", "ENTER", KXR, ROW_M), ("KD", "DOWN", KXR, ROW_B)]
KEY_R = {"KE": 3.0}                       # ENTER cap is smaller (6 mm)
for kid, lab, x, y in KEYS:
    add(kid, f"Key {lab} tact 6x6x5 THT (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.5), s=(6.0, 6.0, 5.0))

# ---- trims: one tiny 5-way joystick per side at the lower inner corner of each gimbal (Pocket-style)
# SparkFun COM-10063 class (SF303GJ26-3), 10 x 10 x 9 mm SMD, stick tip 9 above the board: ASSUMED. Printed thumb cap.
TRIM5 = [("TL", -23.5, ROW_T), ("TR", 23.5, ROW_T)]      # J3: on the top key row, 1.2 mm clear of the lower case-screw bosses
T5_W, T5_H, T5_CAP_R, T5_HOLE_R = 10.0, 9.0, 3.0, 4.75
for tid, x, y in TRIM5:
    add(tid, f"Trim 5-way joystick {tid} body 10x10x5 (on board)", "box", c=(x, y, PCB_Z_FRONT + 2.5), s=(T5_W, T5_W, 5.0),
        note="SF303GJ26-3 / COM-10063 class; body height and stick diameter ASSUMED")
    add(tid + "s", f"Trim 5-way joystick {tid} stick", "cyl", c=(x, y, PCB_Z_FRONT + (5.0 + T5_H) / 2), r=1.2, h=T5_H - 5.0, axis="z")

# ---- power button (plain cap) + three indicator LEDs in a row above it
PWR = (0.0, -55.0)                 # J3d (owner): 2 mm lower again so three LED holes fit between it and the OLED; 6x6x5 THT tact
PWR_TACT_TOP = PCB_Z_FRONT + 5.0
add("PWRt", "Power tact 6x6x5 (PCB front): body", "box", c=(PWR[0], PWR[1], PCB_Z_FRONT + 1.75), s=(6.0, 6.0, 3.5))
add("PWRa", "Power tact actuator dia 3.5", "cyl", c=(PWR[0], PWR[1], PCB_Z_FRONT + 4.25), r=1.75, h=1.5, axis="z")
PWR_CAP_R = 4.0
# J3d (owner): three LEDs in one row above the power button, symmetric about the centre line, each under its own light hole
# (acrylic rod). Row y: rod edge 0.3 mm below the OLED module's bottom edge. CASE NOT YET UPDATED (shells.py still uses PWR[1]).
LED_Y = -47.4
LEDS = [("LB", "ELRS status LED blue 0805", -6.0), ("LG", "Power/status LED green 0805", 0.0), ("LR", "Charging LED red 0805", 6.0)]
LED_PIPE_R = 1.6                          # 3.2 mm clear light pipe (printed clear PETG / cut acrylic rod)
for lid, nm, x in LEDS:
    add(lid, nm, "box", c=(x, LED_Y, PCB_Z_FRONT + 0.4), s=(2.0, 2.0, 0.8))

# ---- speaker under the power button, front-firing through a grille; leads to board pads
# J3: no speaker grille on the face; the middle of the face/board is kept for the MCU. The speaker moves elsewhere (TBD);
# its size stays here, and it is left out of the layout until its new place is chosen.
SPK_ON_FACE = False
MCU_ZONE = (-15.0, ROW_B - 4.0, 15.0, ROW_T + 4.0)       # x0, y0, x1, y1 on the board: the freed centre of the face
SPK = (0.0, ROW_M); SPK_D, SPK_T = 12.0, 3.0
GRILLE = (20.0, 10.0, 1.1, 2.1)          # grille field w, h; hole dia; pitch
if SPK_ON_FACE:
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
# J3 shoulder line-up (owner): SA momentary push (left corner), SB latching push, SE 3-pos toggle | SF 3-pos toggle,
# SC latching push, SD roller pot (right shoulder)
TOP_CTRL = [("SE", -1, (-30.0, 0.0), "toggle"), ("SB", -1, (-54.0, 0.0), "latch"), ("SA", -1, (-68.5, -8.0 + SHOULDER_LIFT), "push"),
            ("SF", 1, (30.0, 0.0), "toggle"), ("SC", 1, (54.0, 0.0), "latch"), ("SD", 1, (67.5, -8.2 + SHOULDER_LIFT), "roller")]
# J3d: the corner controls (SA, SD) follow the shoulder lift (geom.SHOULDER_LIFT) straight up
# J3: SE/SF are 3-position (ON-OFF-ON) toggles, panel-mounted through the top wall with the nut on the outside, lever
# flicking front <-> back (along z), wired to the board (3 wires each). Sub-miniature size ASSUMED: M5 bushing, 8 mm nut,
# body (x, z, depth) 6.9 x 12.7 x 9.0 with its long side along the throw, 9 mm lever with a 3 mm ball, +/-25 deg throw.
TOGGLE = dict(bush_d=5.0, nut=8.0, lever=9.0, ball=3.0, body=(6.9, 12.7, 9.0), throw=25.0, wall=1.6)
# lever axis at zc: the body (+/-6.35 in z) then sits wholly below the board's back face, clear of the face pots and with no
# board notch; the levers sit where the index fingers rest. The 8 mm nut seat straddles the parting line.
TOGGLE["zc"] = PCB_Z_BACK - 0.15 - TOGGLE["body"][1] / 2
# J3: SD is a roller (thumbwheel) pot: the owner's 16 mm dial pot lying FLAT on the front of the board (axis along z,
# straight pins soldered into the board), on the top edge just inside the right shoulder (the spot where a 16 mm disc
# clears the right gimbal and the SC slide cage by ~1.1 mm). Its knurled rim pokes ROLLER["protrude"] out of a slot in the
# top wall (front shell) and is rolled sideways along the edge. Pin row on the body edge facing INTO the board; the body
# overhangs the board edge ~1 mm on the wall side. Part: Probots PRO2301 B103 (wheel 16 x 2, body 10 wide, per the vendor drawing;
# pin-row distance still to check on a real part, see pcb/make_dialpot.py).
# SD becomes an analogue (ADC) input.
ROLLER = dict(d=16.0, t=2.2, protrude=1.8, body=(9.5, 9.5, 2.8), slot_cl=0.6, axis="z", wall_min=1.0)
# the pot body is concentric with the wheel and only ~3 mm smaller in radius, so the rim can poke out 1.8 mm with the top
# wall thinned to wall_min behind the body (pocket from inside); exposed rim ~10 mm long
ROLLER["zc"] = PCB_Z_FRONT + ROLLER["body"][2] + ROLLER["t"] / 2          # wheel mid-plane, on top of the pot body

CTRL_FR = {nm: lframe(*pos) for nm, s, pos, k in TOP_CTRL}

def roller_centre():
    p, t, n = CTRL_FR["SD"]
    return np.array(p[:2]) + np.array(n[:2]) * (ROLLER["d"] / 2 - ROLLER["protrude"])    # n points into the case


_rc = roller_centre()
_vc = ROLLER["d"] / 2 - ROLLER["protrude"]                 # wheel centre, in from the outline along the frame normal
add_local("SD", "SD roller pot body (16 mm dial pot, flat on the board front)", CTRL_FR["SD"],
          -ROLLER["body"][0] / 2, ROLLER["body"][0] / 2, _vc - ROLLER["body"][1] / 2, _vc + ROLLER["body"][1] / 2,
          PCB_Z_FRONT, PCB_Z_FRONT + ROLLER["body"][2])
add("SDk", "SD roller wheel (rim through the top-wall slot)", "cyl", c=(_rc[0], _rc[1], ROLLER["zc"]), r=ROLLER["d"] / 2,
    h=ROLLER["t"], axis="z")
# push buttons: 5.8 x 5.8 self-locking (SA/SD/SF) or non-locking (SE) switch, 7 mm tall incl. plunger (ASSUMED)
BTN_HEX = [(-5.25, -3.7), (-2.6, -5.5), (2.6, -5.5), (5.25, -3.7), (5.25, 3.7), (2.6, 5.5), (-2.6, 5.5), (-5.25, 3.7)]   # (u, w) cap face 10.5 x 11 (J3: was 15 tall)
BTN_W0 = -1.5                              # J3: push/latch buttons centred 1.5 mm below the split (cages clear the board-level parts)
BTN_PROUD, BTN_FL = 1.2, (2.55, 3.45)
BTN_VPT, BTN_PL, BTN_BODY, BTN_TRAVEL = 4.0, 3.0, 4.0, 2.8
BTN_SW = 5.8
BTN_FLANGE_GROW = 0.7
BTN_WELL = (5.25 + BTN_FLANGE_GROW + 0.3, 5.5 + BTN_FLANGE_GROW + 0.3, 6.5)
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
        v0 = 3.2                                                       # body starts beyond the inner wall (+ the back round)
        add_local(nm, f"{nm} 3-pos ON-OFF-ON toggle (sub-mini, panel mount)", fr, -bw / 2, bw / 2, v0, v0 + bd,
                  T["zc"] - bz / 2, T["zc"] + bz / 2)
        add_local(nm + "k", f"{nm} bushing M5 through the wall", fr, -T["bush_d"] / 2, T["bush_d"] / 2, -2.0, v0,
                  T["zc"] - T["bush_d"] / 2, T["zc"] + T["bush_d"] / 2)
        add_local(nm + "p", f"{nm} lugs + wires", fr, -bw / 2, bw / 2, v0 + bd, v0 + bd + 3.0, T["zc"] - 4.0, T["zc"] + 4.0)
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


def _ys(geom):
    return [g.y for g in getattr(geom, "geoms", [geom])]


# ---- ports. Top edge: one USB-C (data + charge), left of centre, under the display (top-mount 3.26 mm: the display plugs on headers above it).
# Bottom edge (flat middle), left to right: charge-only USB-C, microSD (card from outside), 3.5 mm jack. (J2: XT60 removed;
# the radio runs from the 2 x 18650 bay only.)
PCB_TOP = max(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(0, 20), (0, -60)]))))
# J3b (owner, Keystone 1048 battery holder on the board back): top USB-C moved from x -12 to -21 so its board slot clears the
# holder's top-left solder tab (x -12.7..-6.4) by 3.8 mm. Its port opening in the top wall moves with it (3D rebuild pending).
UD_X = -25.5   # J3c board build: -21 -> -25.5 so the top-mount USB-C's through-hole shell legs clear the holder body (back)
UT_Z = PCB_Z_FRONT + 1.63                   # top-mount 16P USB-C HRO TYPE-C-31-M-12 (owner): mouth centre 1.63 above the board
_UD_DY = inner_top_y(UD_X) - inner_top_y(0.0)   # the top wall is a little lower here than at the centre
# J3c: mouth 0.25 past the edge (was 0.6) for 0.3 mm leg-to-edge copper clearance
add("USBT", "USB-C data/charge 16P top-mount (on board, top edge)", "box", c=(UD_X, PCB_TOP + _UD_DY + 0.25 - 3.675, UT_Z), s=(8.94, 7.35, 3.26))
# Keystone 1048 dual-18650 SMT holder on the board BACK (owner): body 77.1 x 39.78 x 14.86, tabs over 86.0, long axis along y.
# Replaces the cell contacts in the back-shell bay (the bay becomes a pocket for holder + cells: 3D rebuild pending).
BATT_HOLDER = dict(c=(0.0, -48.0), body=(39.78, 77.1, 14.86), tab_span=86.0, tab=(6.35, 7.34), cell_pitch=19.1,
                   tab_x=9.55, tab_y=39.33, pegs=[(-17.5, -27.6), (17.5, 27.6)], peg_d=3.45, pol=(17.5, -35.93), pol_d=2.39)   # (x, dy from c)
# Seen from the FRONT (the holder is on the back, so its top-view drawing is mirrored): A+ (BAT+) bottom RIGHT, B- (BAT-) bottom
# left, A- top right, B+ top left; polarity peg bottom right. (Fixed in the board build: the first rev J3b set was not mirrored.)


def bot_y(x, w=0.0):
    """lowest usable board y under a bottom-edge connector of width w centred at x (the wall curves, so take the worst)"""
    return max(min(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(xx, -50), (xx, -130)])))) for xx in np.linspace(x - w / 2, x + w / 2, 7))


UC_X = -18.5   # J3c board build: -11 -> -18.5 so its through-hole shell legs miss the holder's BAT- tab on the back
UC_Z = PCB_Z_FRONT + 1.63
# J3c: 0.52 mm further in than before (was - 0.6) so the GCT USB4125 front shell legs keep 0.3 mm copper-to-edge
add("USBB", "USB-C charge-only 6P top-mount (on board, faces down)", "box", c=(UC_X, bot_y(UC_X, 8.94) - 0.08 + 3.4, UC_Z), s=(8.94, 6.8, 3.26))
SD_X = 4.5
SD_Z = PCB_Z_FRONT + 0.93
add("USD", "microSD push-push TF-01A (card from outside through the bottom wall)", "box", c=(SD_X, bot_y(SD_X, 14.74) + 0.3 + 7.25, SD_Z), s=(14.74, 14.5, 1.85))
JACK_X, JACK_D = 25.25, 6.2         # J3c board build: 21.5 -> 23 so the body clears the holder's polarity-peg hole by 1 mm; J3d: 25.25 so its mech pad 5 clears the peg hole + keep-out
JACK_Z = PCB_Z_FRONT + 2.25                 # XKB PJ-327A0-SMT, barrel centre 2.25 above the board
add("JACK", "3.5 mm jack XKB PJ-327A0-SMT (on board, bottom edge)", "box", c=(JACK_X, bot_y(JACK_X, 6.1) - 0.3 + 7.025, JACK_Z), s=(6.1, 14.05, 4.5))
add("JACKb", "3.5 mm jack barrel", "cyl", c=(JACK_X, bot_y(JACK_X, 6.1) - 0.3, JACK_Z), r=2.5, h=0.6, axis="y")

# ---- board-front electronics envelopes (zones; final positions come from the PCB layout)
# J3c board build: E28 x 6 -> 4.5 so it clears the holder peg hole at (17.5, -20.4) by 1 mm
add("E28", "E28-2G4M27SX 20x16x2.9, U.FL on the module (top edge)", "box", c=(4.5, PCB_TOP - 1.5 - 8.0, PCB_Z_FRONT + 1.45), s=(20.0, 16.0, 2.9))
UFL_XY = (12.0, PCB_TOP - 4.0)
# J3b placement audit: MCU in the freed centre below the power button (MCU_ZONE): ~18 % less MCU wiring than under the OLED,
# microSD bus 486 -> 192 mm; the space under the OLED is left to the E28, USB-C, OLED header and the ESP-E28 bus vias
add("MCU", "STM32H563VIT6 LQFP-100 + decoupling (zone)", "box", c=(0.0, -68.5, PCB_Z_FRONT + 0.8), s=(16.0, 16.0, 1.6))
add("OLEDh", "OLED header on 3.5 mm spacer", "box", c=(0.0, OY - 15.8, PCB_Z_FRONT + 1.75), s=(18.0, 2.6, 3.5))
# ESP32-WROOM-32E (U8) on the FRONT of the board in the right-hand strip beside UP/ENTER/DOWN (PCB antenna only, owner).
# J3b (owner): moved from the back so its signal side (pins 25-38: SPI, UART, IO0, LED) faces the board centre, not the board edge.
# Long side on the board edge, antenna end (6.3 mm) pointing DOWN to the bottom-right lobe; no copper on any layer under the antenna or below it to the edge.
# J3c board build: x 65 -> 64.15 so the edge pads (pins 1-14) keep 0.3 mm copper-to-edge
ESP = dict(c=(64.15, -80.0), w=18.0, h=25.5, t=3.1, ant=6.3, side="F")
add("ESP", "ESP32-WROOM-32E 18x25.5x3.1 (PCB front, antenna down)", "box", c=(ESP["c"][0], ESP["c"][1], PCB_Z_FRONT + ESP["t"] / 2 + 0.05), s=(ESP["w"], ESP["h"], ESP["t"]))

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
# snaps: top pair on the near-straight arched top edge between SE/SF and SB/SC (a straight hook on the corner curve swept into
# the front shell); side pair moved up to y -48 to free
# the lower lobes for the grip grooves
SNAPS = [(-42.0, -1.6), (42.0, -1.6), (-78.2, -48.0), (78.2, -48.0), (-60.0, -106.6), (60.0, -106.6)]   # top pair on the top edge, bottom pair on the lobe bottoms (J3 traced bottom)
# side grips (concept drawing): bold grooves on each lower lobe of the BACK shell, running along Z (the pull direction) and out
# through the back edge round, so they release in the straight pull. y = where each groove meets the side wall.
SIDE_GRIP = dict(ys=(-60.0, -67.0, -74.0, -81.0), width=2.2, depth=0.8, z_top=Z_SPLIT - 3.0, slant=10.0)   # J3: slanted (concept side view)
LAP_IN, LAP_H, LAP_CL = 1.05, 1.5, 0.1

# ---- folding T-antenna paddle, hinged at the top of the back (Pocket-style: stands up to fly, folds flat on the back)
ANT_PIV = (0.0, -4.0, ANT_BLOCK["z"] - 4.0)     # J3: hinge behind the antenna block (the paddle swings clear of it)
ANT_T, ANT_STEM, ANT_STEM_W, ANT_HEAD = 5.4, 24.0, 10.0, (62.0, 10.0)
ANT_KN_R, ANT_KN_L = 3.6, 14.0
ANT_LUG_T = 3.2


# ---- the main board: everything the case leaves free at the board plane (analytic; pcb/rev_j_area.py slices the real
# shells to confirm it). Cut-outs: gimbal frames (+1 mm), shoulder-control cages (+0.5), snap hooks, antenna-lead notch.
def _ctrl_keepout(nm, kind):
    p, t, n = CTRL_FR[nm]
    if kind in ("toggle", "roller"):
        return []                         # toggle bodies hang below the board; the roller is soldered on it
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


# styling: a grip line on each lower lobe of the face (groove 7 mm in from the outline, from below the gimbal ring round the
# corner to x = +/-22). Straight-pull A-face feature, round ends; no extra tool action.
GRIP_LINE = dict(inset=7.0, width=1.0, depth=0.5, y_top=-58.0, x_in=22.0)


def grip_line_polys():
    g = GRIP_LINE
    ring = off(g["inset"]).exterior
    out = []
    for s_ in (-1, 1):
        box = sg.box(g["x_in"], -200.0, 200.0, g["y_top"]) if s_ > 0 else sg.box(-200.0, -200.0, -g["x_in"], g["y_top"])
        seg = ring.intersection(box)
        out.append(seg.buffer(g["width"] / 2, resolution=12))
    return out


PCB_X_MAX = GX + G_W / 2 + 1.0          # board ends at the outer edge of each gimbal cut-out: nothing outboard, no bridge
PCB_POLY = PCB_KEEPIN.intersection(sg.box(-PCB_X_MAX, -200.0, PCB_X_MAX, 50.0))
for _s in (-1, 1):
    PCB_POLY = PCB_POLY.difference(sg.box(_s * GX - G_W / 2 - 1.0, GY - G_H / 2 - 1.0, _s * GX + G_W / 2 + 1.0, GY + G_H / 2 + 1.0))
for nm, s_, pos, kind in TOP_CTRL:
    for kp in _ctrl_keepout(nm, kind):
        PCB_POLY = PCB_POLY.difference(kp)
for _x, _y in SNAPS:                      # board relief for the hook arms
    if _y > -10.0:                        # top edge: the arm's swept footprint + 0.5 mm (u +/-3.5, v 1.05..3.1 in from the wall)
        _p, _t, _n = perim_frame(_x, _y, WALL)
        PCB_POLY = PCB_POLY.difference(sg.Polygon([tuple(_p + _t * u + _n * v) for u, v in ((-3.5, 1.05), (3.5, 1.05), (3.5, 3.1), (-3.5, 3.1))]).buffer(0.5, join_style=1))
    else:
        PCB_POLY = PCB_POLY.difference(sg.Point(_x, _y).buffer(6.0))
PCB_POLY = PCB_POLY.difference(sg.box(UFL_XY[0] - 1.5, PCB_TOP - 1.3, UFL_XY[0] + 1.5, 5.0))      # antenna-lead notch
PCB_POLY = PCB_POLY.buffer(-0.5, join_style=1).buffer(0.5, join_style=1)
if PCB_POLY.geom_type != "Polygon":
    PCB_POLY = max(PCB_POLY.geoms, key=lambda g: g.area)
add("PCB", "Main PCB (rev J: one board round both gimbals; custom, 4-layer)", "poly", src="make", poly=PCB_POLY, z0=PCB_Z_BACK, z1=PCB_Z_FRONT,
    holes=CASE_SCREWS + PCB_PINS)
