"""Baton TX - component layout for the one-custom-PCB build (v3).
Every bought part is an envelope (box/cylinder) used for fit checks and shown in the assembly.
Dimensions marked ASSUMED must be measured on samples before tooling."""
import math
import numpy as np
import shapely.geometry as sg
from geom import *

C = []   # id, name, kind(box|cyl|rbox|poly), params, src (buy/make), note


def add(id_, name, kind, src="buy", note="", **p):
    C.append(dict(id=id_, name=name, kind=kind, src=src, note=note, **p))


# ---- gimbals (BetaFPV Nano hall, 42 wide x 35 tall frame ASSUMED orientation, 22 mm below flange ASSUMED)
GX, GY = 52.8, -38.4                      # 0.8 mm inboard of the first layout: clears the crowned wall
G_W, G_H, G_D, G_FL = 42.0, 35.0, 22.0, -5.5        # flange (mounting face) at Z -5.5
G_HOLES = [(sx * 17.5, sy * 14.0) for sx in (-1, 1) for sy in (-1, 1)]   # ASSUMED 35 x 28 pattern
G_OPEN_D = 28.0
for s, nm in ((-1, "L"), (1, "R")):
    add(f"G{nm}", f"Gimbal {nm} - BetaFPV Nano hall", "rbox", c=(s * GX, GY, G_FL - G_D / 2), s=(G_W, G_H, G_D), r=3.0,
        note="35x42 frame turned 42 wide; depth 22 below flange and hole pattern ASSUMED")

# ---- display: 1.54in 128x64 OLED, SSD1309 (prototype: Waveshare module 43.0 x 37.5; production: bare panel + adapter in the same pocket)
OX, OY = 0.0, px2mm(320, 327)[1] + 1.5    # -63.96: 1.5 mm up so the module clears the crowned bottom wall
O_W, O_H, O_T = 43.0, 37.5, 4.5                   # module thickness ASSUMED
O_Z0 = FRONT_IN - 0.2                     # module front face
add("OLED", '1.54" OLED module', "box", c=(OX, OY, O_Z0 - O_T / 2), s=(O_W, O_H, O_T), note="soldered to the main board by its 7-pin header on a 3.5 mm spacer; face frame locates it")
WIN_W, WIN_H = 36.4, 19.0                 # viewing window (active 35.05 x 17.52, centred on the module ASSUMED)
LENS_W, LENS_H, LENS_T = 42.0, 27.0, 1.0

# ---- main PCB (rev G: ONE inverted-T board). Stem rises between the gimbals, bar runs under them across the grips.
# Front (all SMT, single reflow): display, 4 keys, wheel encoder, 4 trims, pots, lit power button, top USB-C + 3.5 mm
# jack, top + bottom USB-C, speaker pads, JSTs for the 6 top switches and 2 gimbals, all electronics.
# Back: only the dual 18650 holder and the XT60 (plus through-hole solder joints).
PCB_Z_FRONT, PCB_T = -10.2, 1.6
PCB_Z_BACK = PCB_Z_FRONT - PCB_T
PCB_KEEPIN = off(WALL + crown(PCB_Z_FRONT - PCB_T / 2) + 0.6)
STEM_HW, BAR_TOP = 32.5, -56.9                     # gimbals sit at |x| >= 31.8 and y >= -55.9
CASE_SCREWS = [(-27.8, -23.5), (27.8, -23.5), (-63.1, -67.0), (41.0, -76.2)]   # wheel 4 mm down: right lower screw 3.2 mm down (clears the wheel-click pins); rev H: right lower screw 11 mm down (wheel-click tact); left lower screw moved left of SW7 (frees routing space; case to follow)
CASE_SCREW_BOSS = {}   # rev H: the bottom-middle screw was dropped (owner); microSD card now enters from outside through the bottom wall
PCB_PINS = [(-28.0, -85.0), (28.0, -85.0)]
for s, nm in ((-1, "L"), (1, "R")):
    fx, fy = px2mm(320 + s * 70, 150)
    fy -= 4.15                                  # rev G: 4.2 mm lower, clears the board-mounted jack (rev H: 4.15, clears the trim tacts)
    fx -= s * 1.8                               # rev H: 1.8 mm inward, courtyard clears the M2 screw-boss keep-out
    add(f"PF{nm}", f"Face pot {nm} (RK09K, on PCB front)", "box", c=(fx, fy, PCB_Z_FRONT + 3.25), s=(9.8, 11.0, 6.5))
    add(f"PS{nm}", f"Face pot shaft {nm}", "cyl", c=(fx, fy, 2.0), r=3.0, h=10.0, axis="z")
POTS = [(x - math.copysign(1.8, x), y - 4.15) for x, y in (px2mm(250, 150), px2mm(390, 150))]   # rev H: 1.8 mm inward

# ---- menu keys: 4 x 6x6x4.3 tacts, 8.5 mm pitch, 7 mm caps, left of the display, centred on it
KEY_X, KEY_PITCH, KEY_CAP_R = -25.85, 8.5, 3.5   # rev H: 0.8 mm right, THT tact legs (6.5 apart) clear the stem edge   # between the left gimbal and the display module
KEY_Y = [OY + KEY_PITCH * (1.5 - i) for i in range(4)]
TACT_TOP = PCB_Z_FRONT + 5.0              # 6x6x5 tacts soldered on the board front (actuator tip)
for i, y in enumerate(KEY_Y):
    add(f"K{i+1}", f"Menu key {i+1} tact 6x6x5 (on board)", "box", c=(KEY_X, y, PCB_Z_FRONT + 2.5), s=(6.0, 6.0, 5.0))

# ---- trims: 8 tacts (2 per rocker), all on the board
TRIMS = []
for s, nm in ((-1, "L"), (1, "R")):
    xv, yv = px2mm(320 + s * 88.5, 226.4)
    yv += 1.3                                # 1.3 mm up: clears the display module
    xh, yh = px2mm(320 + s * 187, 333)
    TRIMS += [(f"TV{nm}", xv, yv, "v"), (f"TH{nm}", xh, yh, "h")]
for tid, x, y, o in TRIMS:
    for k, d in enumerate((-3.4, 3.4)):
        dx, dy = (0, d) if o == "v" else (d, 0)
        add(f"{tid}{k}", f"Trim tact {tid}{k} 6x6x5 (on board)", "box", c=(x + dx, y + dy, PCB_Z_FRONT + 2.5), s=(6.0, 6.0, 5.0))

# ---- scroll wheel: low-profile mouse encoder (5 mm shaft height, TTC/Kailh class), right of the display, on its centre line
ENC_W, ENC_T, ENC_H, ENC_TOP = 12.4, 5.0, 5.1, 3.6        # width (Y), thickness (X), shaft height above the board, body above shaft
WX, WY, WR, WW = 31.2, OY - 4.0, 6.5, 5.0                       # 13 mm wheel (rev H: 2.7 mm right so the mirrored encoder clears the OLED frame); dips into a board slot
WZ = PCB_Z_FRONT + ENC_H                                  # encoder soldered on the board front: wheel centre -5.1
add("WHEEL", "Scroll wheel (printed, 13 mm)", "cyl", src="make", c=(WX, WY, WZ), r=WR, h=WW, axis="x")
# rev H: assembly mirrored -- encoder LEFT of the wheel (toward the display), click switch RIGHT (more room, THT tact)
ENC_X = WX - WW / 2 - 0.5 - ENC_T / 2
# wheel click (mouse style): the wheel's right axle pin bears directly on a 6x6x4.3 THT tact's actuator -> press = Enter
# (pin bottom = ENC_H - 0.72 = 4.38 above the board, actuator top 4.3: 0.08 gap -- confirm ENC_H on the real encoder)
WCLK_H = 4.3
WCLK_X = WX + WW / 2 + 4.0                                # legs (turned 90 deg, +-2.25 in x) clear the wheel slot
WPIN_X1 = WCLK_X + 1.6                                    # end of the right axle pin, past the actuator centre
add("WCLK", "Wheel-click tact 6x6x4.3 THT (on board)", "box", c=(WCLK_X, WY, PCB_Z_FRONT + WCLK_H / 2), s=(6.0, 6.0, WCLK_H))
add("ENC", "Mouse encoder 5 mm (on board)", "box", c=(ENC_X, WY, WZ + (ENC_TOP - ENC_H) / 2), s=(ENC_T, ENC_W, ENC_H + ENC_TOP),
    note="TTC/Kailh 5 mm mouse encoder (shaft centre 5 mm above base); measure body-above-shaft before freezing")

# ---- top edge (rev E, "wings"): no levers. Each shoulder ramp carries, from the valley outward and upward:
# a 3-position slide (SB/SC), then two big push buttons (SE momentary / SF latching, then SA / SD latching).
# Every control straddles the split: the cap rides in a notch formed half by each shell and its flange is trapped
# inside, and the switch is clamped by cage halves from both shells (no nuts, no screws, no side actions).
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


# rev F: each shoulder ramp carries the slide + one button; the wingtip face carries one button (index-finger rest spot)
TOP_CTRL = [("SB", -1, ("ramp", 14.0), "slide"), ("SE", -1, ("ramp", 30.0), "push"), ("SA", -1, ("tip", TIP_MID), "latch"),
            ("SC", 1, ("ramp", 14.0), "slide"), ("SF", 1, ("ramp", 30.0), "latch"), ("SD", 1, ("tip", TIP_MID), "latch")]
CTRL_FR = {nm: lframe(*(ramp_pt(s, pos[1]) if pos[0] == "ramp" else tip_pt(s, pos[1]))) for nm, s, pos, k in TOP_CTRL}
# push buttons: 5.8 x 5.8 self-locking (SA/SD/SF) or non-locking (SE) switch, 7 mm tall incl. plunger (ASSUMED)
BTN_HEX = [(-5.25, -5.0), (-2.6, -7.5), (2.6, -7.5), (5.25, -5.0), (5.25, 5.0), (2.6, 7.5), (-2.6, 7.5), (-5.25, 5.0)]   # (u, w) cap face 10.5 x 15
BTN_PROUD, BTN_FL = 1.2, (2.55, 3.45)            # cap top 1.2 proud; flange band (v) under the wall
BTN_VPT, BTN_PL, BTN_BODY, BTN_TRAVEL = 4.0, 3.0, 4.0, 2.8      # plunger top (v), plunger proud, body height, full travel (ASSUMED)
BTN_SW = 5.8
BTN_FLANGE_GROW = 0.7                             # flange = cap outline + 0.7 (retention lip)
BTN_WELL = (5.25 + BTN_FLANGE_GROW + 0.3, 7.5 + BTN_FLANGE_GROW + 0.3, 6.5)   # flange well half-u, half-w, floor (v)
# slides: SS-13D07-type 1P3T vertical slide, 2 + 2 mm travel, turned to slide FRONT <-> BACK (along Z) so it is narrow
# along the ramp (ASSUMED: frame 12.7 x 4.5 x 4.7, knob 2 x 2 x 4 above the frame, pins 3.3)
SL_FRAME, SL_KNOB, SL_PINS, SL_TRAVEL = (4.5, 4.7, 12.7), (2.0, 4.0, 2.0), 3.3, 2.0      # (u, v, w)
SL_CAP = (8.0, 7.0)                               # cap face (u along the ramp, w front-back)
SL_SLOT = (SL_CAP[0] / 2 + 0.25, SL_CAP[1] / 2 + SL_TRAVEL + 0.25)        # slot half-sizes (4.25, 5.75)
SL_FL_HALF = (SL_SLOT[0] + 0.6, SL_SLOT[1] + SL_TRAVEL + 0.6)            # flange covers the slot at both ends of travel
SL_PROUD, SL_FL, SL_VFT = 1.6, (2.85, 3.7), 3.8   # flange rides on a flat seat (2.85) and on the frame top (3.8)
SL_CHAN = (SL_FL_HALF[0] + 0.3, SL_FL_HALF[1] + SL_TRAVEL + 0.3, SL_FL[1] + 0.2)   # flange channel half-u, half-w, bottom (v)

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


# ---- top edge ports, all soldered to the board front (rev G). The SMA is gone: the E28's U.FL feeds a RadioMaster
# U.FL 2.4 GHz T-antenna (95 mm lead) that lives in a folding T-shaped paddle hinged at the top of the back.
def _ys(geom):
    return [g.y for g in getattr(geom, "geoms", [geom])]


PCB_TOP_KEEPIN = max(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(0, 20), (0, -60)]))))
# rev H: the board's stem is 3.0 mm taller at the top so the 18650 holder's solder tabs (86.0 overall) fit.
# The top-edge ports and the E28 move up with it. THE CASE TOP WALL MUST GROW 3.0 mm AT THE STEM (case not yet updated).
PCB_TOP_GROW = 6.0                     # rev H: 3.0 for the holder tabs, +3.0 routing room (owner); THE CASE TOP WALL MUST FOLLOW
PCB_TOP = PCB_TOP_KEEPIN + PCB_TOP_GROW
JACK_X, JACK_D = -17.3, 6.2           # rev H: 3.3 mm out, 3.4 mm gap to the E28
JACK_Z = PCB_Z_FRONT + 2.25                 # XKB PJ-327A0-SMT, barrel centre 2.25 above the board (rev H)
add("JACK", "3.5 mm jack XKB PJ-327A0-SMT (on board; rev H)", "box", c=(JACK_X, PCB_TOP + 0.3 - 7.025, PCB_Z_FRONT + 2.25), s=(6.1, 14.05, 4.5))
add("JACKb", "3.5 mm jack barrel", "cyl", c=(JACK_X, PCB_TOP + 0.3, JACK_Z), r=2.5, h=0.6, axis="y")
UD_X = 19.1                                 # rev H: shell legs clear the holder's VBAT tab (left) and the turned J11 (right)
UT_Z = PCB_Z_FRONT + 1.63                   # 16-pin top-mount USB-C, mouth 0.6 past the board edge
add("USBT", "USB-C data/charge receptacle 16P top-mount (on board)", "box", c=(UD_X, PCB_TOP + 0.6 - 3.675, UT_Z), s=(8.94, 7.35, 3.26))
SMA_X, SMA_Z = 0.0, None                    # kept for older scripts; no SMA in rev G
# ---- charge USB-C on the board's bottom edge, facing down (rev G)
UC_X = 42.0
PCB_BOT_UC = min(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(UC_X, -50), (UC_X, -130)]))))
UC_Z = PCB_Z_FRONT + 1.63
# rev H: charge-only port is a 6-pin power-only USB-C (GCT USB4125 land, 8.94 x 6.8); mouth plane unchanged
add("USBB", "USB-C charge receptacle 6P power-only top-mount (on board, faces down)", "box", c=(UC_X, PCB_BOT_UC - 0.6 + 3.4, UC_Z), s=(8.94, 6.8, 3.26))
# ---- XT60 (rev H): right-angle Amass XT60PW-M on the board BACK at the bottom edge, mating face out through an edge
# opening that straddles the split (like the charge USB-C). Amass drawing: 15.5 wide, 18.2 long, 8.4 thick.
XT_X = -38.0                                # legs clear the left trims' and K4's THT legs on the front
XT_W, XT_L, XT_H = 15.5, 18.2, 8.4
PCB_BOT_XT = min(_ys(PCB_KEEPIN.exterior.intersection(sg.LineString([(XT_X, -50), (XT_X, -130)]))))
XT_Y = PCB_BOT_XT - 0.6 + XT_L / 2          # mating face 0.6 past the board edge
XT_Z = PCB_Z_BACK - XT_H / 2
add("XT60", "XT60PW-M right-angle board-mount (board back, faces down)", "box", c=(XT_X, XT_Y, XT_Z), s=(XT_W, XT_L, XT_H))
# ---- speaker in the face ring, leads soldered to pads right under it; haptic coin motor on the board front
SPK = (-62.0, -79.5); SPK_D, SPK_T = 12.0, 3.0     # rev H: 10 mm left (owner), 1 mm inside the keep-in
add("SPK", "Speaker 12 mm (front-firing, leads to board pads)", "cyl", c=(SPK[0], SPK[1], FRONT_IN - 0.3 - SPK_T / 2), r=SPK_D / 2, h=SPK_T, axis="z")
# rev H: haptic coin motor removed (not needed for this version)
CUPS = []
# ---- dual 18650 SMD holder on the board back, in the stem between the gimbals (78 x 40 x 15, Robu/Robocraze)
HOLD_C, HOLD_S = (0.0, -43.2), (39.9, 77.1, 15.0)      # rev H: vendor drawing (body 77.10 x 39.90 x 15.00, 86.00 over the tabs); 1.3 mm up
CELL_R, CELL_L, CELL_GAP = 9.3, 65.2, 1.0                     # cell bottom 1.0 above the board (ASSUMED)
CELL_Z = PCB_Z_BACK - CELL_GAP - CELL_R
add("HOLD", "18650 dual SMD holder (board back)", "box", c=(HOLD_C[0], HOLD_C[1], PCB_Z_BACK - HOLD_S[2] / 2), s=HOLD_S)
for sx, nm in ((-1, "1"), (1, "2")):
    add(f"B{nm}", f"18650 cell {nm}", "cyl", c=(sx * 9.65, HOLD_C[1], CELL_Z), r=CELL_R, h=CELL_L, axis="y")
DOOR_OPEN = (21.5, -7.0, -83.5)                 # half-width, top, bottom (through the back wall)
DOOR_RECESS = (22.7, -5.8, -84.7, 1.2)          # half-width, top, bottom, depth

# ---- snaps (6) and lap joint
SNAPS = [(-79.0, -16.0), (79.0, -16.0), (-74.9, -68.6), (74.9, -68.6)]   # rev H: the two bottom snaps replaced by the bottom-middle screw (owner)   # scanned clear of gimbals, cages, cells   # points near the wall
LAP_IN, LAP_H, LAP_CL = 1.05, 1.5, 0.1

# ---- power button: THT 6x6x5 tact on the PCB front, printed cap through the face (recessed so it is not pressed by accident)
PWR = (0.0, -24.5)                          # 2.5 mm down (rev G): clears the E28 at the top of the stem
PWR_TACT_TOP = PCB_Z_FRONT + 5.0
# lit power button from stock parts: plain 6x6x5 tact + red and green 0805 LEDs on the PCB under a translucent
# light-pipe cap (skirt ring over the LEDs, centre stem on the tact). Green = on (MCU), red = charging (IP2326 LED pin).
add("PWRt", "Power tact 6x6x5 (PCB front): body", "box", c=(PWR[0], PWR[1], PCB_Z_FRONT + 1.75), s=(6.0, 6.0, 3.5))
add("PWRa", "Power tact actuator dia 3.5", "cyl", c=(PWR[0], PWR[1], PCB_Z_FRONT + 4.25), r=1.75, h=1.5, axis="z")
PWR_LED_R = 5.0
add("PWRg", "Power LED green 0805 (PCB front, leg-free side of the tact)", "box", c=(PWR[0], PWR[1] + PWR_LED_R, PCB_Z_FRONT + 0.4), s=(2.0, 1.25, 0.8))
add("PWRr", "Power LED red 0805 (PCB front, leg-free side of the tact)", "box", c=(PWR[0], PWR[1] - PWR_LED_R, PCB_Z_FRONT + 0.4), s=(2.0, 1.25, 0.8))
# rev H (owner): blue ELRS status LED (ESP32, D7) moved off the power light-pipe to the bottom edge of the stem, by the
# microSD, below the display. THE CASE NEEDS A LIGHT WINDOW / PIPE HERE (case not yet updated).
add("PWRb", "ELRS status LED blue 0603 (bottom of the stem, below the display; case light window)", "box", c=(22.25, -86.25, PCB_Z_FRONT + 0.4), s=(0.8, 1.6, 0.8))
PWR_CAP_R = 4.0              # lit power cap: 8 mm translucent light-pipe cap, face 0.4 mm below the skin (deliberate press)
PWR_SKIRT = (4.55, 5.4)      # light-pipe skirt ring over the LEDs, clear of the tact body corners (r 4.24)


# ---- board-front electronics envelopes (rev G), all single-sided SMT on the front
# E28 at the top of the stem: its own U.FL (IPX) takes the T-antenna lead directly; no RF on the main board.
add("E28", "E28-2G4M27SX 20x16x2.9, U.FL on the module (top edge)", "box", c=(-0.55, PCB_TOP - 1.5 - 8.0, PCB_Z_FRONT + 1.45), s=(20.0, 16.0, 2.9))
UFL_XY = (7.5, PCB_TOP - 4.0)                   # module U.FL; the antenna lead wraps round a notch in the top edge
# under the display module (3.5 mm under its back): MCU, microSD, ESP32 (antenna end at the bottom edge)
add("MCU", "STM32H563VIT6 LQFP-100 + decoupling", "box", c=(-10.5, -60.0, PCB_Z_FRONT + 0.8), s=(16.0, 16.0, 1.6))
add("USD", "microSD push-push TF-01A (rev H; mouth 0.3 mm inside the flat bottom edge: card from outside through a bottom-wall slot)", "box", c=(-8.6, -81.705, PCB_Z_FRONT + 0.93), s=(14.74, 14.5, 1.85))
add("ESP", "ESP32-WROOM-32E (antenna end toward the bottom edge)", "box", c=(11.0, -75.0, PCB_Z_FRONT + 1.55), s=(18.0, 25.5, 3.1))
add("OLEDh", "OLED 7-pin header on 3.5 mm spacer", "box", c=(0.0, -47.0, PCB_Z_FRONT + 1.75), s=(18.0, 2.6, 3.5))
add("PWRZ", "Charger IP2326 (zone; rev H: protection + bucks are in the stem)", "box", c=(55.0, -79.0, PCB_Z_FRONT + 1.5), s=(14.0, 9.0, 3.0))
add("AUDZ", "Audio amp + misc (zone)", "box", c=(-37.0, -77.0, PCB_Z_FRONT + 1.5), s=(10.0, 12.0, 3.0))
# connectors (rev H): one JST-ZH (1.5 mm, vertical, B2B/B3B-ZR) per shoulder switch, on the BACK of the stem's upper
# corners beside the battery holder (3-pin for the slides, 2-pin for the buttons). SA/SD moved up between SE/SF and the
# top screw bosses (the XH spot put their pins under the trim tacts). Envelope height with the plug fitted kept at 10.
XH_H = 10.0
for nm, (x, y, w, h) in dict(SB=(-25.55, -5.9, 6.31, 3.81), SE=(-26.8, -12.0, 4.81, 3.81), SA=(-27.8, -16.8, 3.81, 4.81),
                             SC=(27.5, -5.9, 3.81, 6.31), SF=(26.8, -12.0, 4.81, 3.81), SD=(27.8, -16.8, 3.81, 4.81)).items():
    add(f"J{nm}", f"JST-ZH {'3' if nm in ('SB', 'SC') else '2'}-pin vertical for {nm} (board back, plug fitted)", "box", c=(x, y, PCB_Z_BACK - XH_H / 2), s=(w, h, XH_H))
for sx, nm in ((-1, "L"), (1, "R")):
    add(f"JG{nm}", f"JST-SH 4-pin gimbal {nm}", "box", c=(sx * 50.0, -59.2, PCB_Z_FRONT + 1.5), s=(7.0, 4.25, 3.0))

# ---- the inverted-T board outline
_stem = sg.box(-STEM_HW, BAR_TOP, STEM_HW, 20.0)
_bar = sg.box(-120.0, -130.0, 120.0, BAR_TOP)
import shapely.affinity as _sa
# rev H: board 2.0 mm wider at its outer left and right edges, stem 1.0 mm wider each side (THE CASE MUST FOLLOW)
_KEEPIN_W = PCB_KEEPIN.union(_sa.translate(PCB_KEEPIN, 3.0, 0)).union(_sa.translate(PCB_KEEPIN, -3.0, 0))   # rev H: +1 mm more each side (owner)
PCB_POLY = _stem.union(_bar).intersection(_KEEPIN_W).intersection(sg.box(-200, -200, 200, PCB_TOP))
PCB_POLY = PCB_POLY.union(sg.box(-STEM_HW, PCB_TOP_KEEPIN - 3.0, STEM_HW, PCB_TOP))
PCB_POLY = PCB_POLY.union(sg.box(-24.0, -88.6, 24.0, -80.0))   # rev H: flat bottom middle (owner): microSD / ESP32 lower; THE CASE BOTTOM WALL MUST FOLLOW            # rev H: taller stem top
for _x, _y in SNAPS:                                    # notches round the snap hooks
    PCB_POLY = PCB_POLY.difference(sg.Point(_x, _y).buffer(6.0))
PCB_POLY = PCB_POLY.difference(sg.box(WX - WW / 2 - 0.6, WY - WR - 0.6, WX + WW / 2 + 0.3, WY + WR + 0.6))   # wheel slot (rev H: encoder side left)
for _s in (-1, 1):                                      # 1 mm round the gimbal frames
    PCB_POLY = PCB_POLY.difference(sg.box(_s * GX - G_W / 2 - 1.0, GY - G_H / 2 - 1.0, _s * GX + G_W / 2 + 1.0, GY + G_H / 2 + 1.0))
PCB_POLY = PCB_POLY.difference(sg.box(2.5, PCB_TOP - 1.3, 5.5, 5.0))                                     # antenna-lead notch (rev H: 0.5 left, clears J1's tab)
PCB_POLY = PCB_POLY.buffer(-0.5, join_style=1).buffer(0.5, join_style=1)
if PCB_POLY.geom_type != "Polygon":
    PCB_POLY = max(PCB_POLY.geoms, key=lambda g: g.area)
add("PCB", "Main PCB: one inverted-T board (custom, 4-layer)", "poly", src="make", poly=PCB_POLY, z0=PCB_Z_BACK, z1=PCB_Z_FRONT, holes=CASE_SCREWS + PCB_PINS)

# ---- folding T-antenna paddle, hinged at the top of the back (Pocket-style: stands up to fly, folds flat on the back)
ANT_PIV = (0.0, -2.5, BACK_Z - 3.0)              # hinge axis along X, behind the back face
ANT_T, ANT_STEM, ANT_STEM_W, ANT_HEAD = 5.4, 24.0, 10.0, (62.0, 10.0)
ANT_KN_R, ANT_KN_L = 3.6, 14.0                   # knuckle
ANT_LUG_T = 3.2                                  # lugs on the back shell, each side of the knuckle
