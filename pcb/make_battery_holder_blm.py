"""Blossom Electronics BLM dual-18650 SMD holder footprint -> kicad/baton.pretty/BatteryHolder_BLM_2x18650_SMD.kicad_mod

This is the holder actually bought (Robocraze "2x18650 SMD holder"); it replaces the Keystone 1048 drawing.
Geometry read from the vendor STEP "BLM Blossom Electronics STM THM FOR 18650 Battery Holder With Nickel Strip V1.2"
(model frame: body x 0..77.2, y -39.8..0, z 0..15; solder feet z -0.5..0):
  body 77.2 x 39.8 x 15 mm, sits 0.5 mm up on its feet (15.5 mm above the board), cells 18.8 mm apart (model y -29.3 / -10.5),
  4 solder feet 4.95 x 10.0 mm (model x -5.15..-0.20 and 77.40..82.35, y +/-5.0 about each cell axis),
  ONE locating peg d1.5 x 1.5 long under the body at model (74.4, -37.0) (shorter than the 1.6 mm board: it does not poke through),
  two d3.18 holes in the holder floor at model (11.0 / 66.2, -19.9) (optional screws; no board hole needed).
Cell polarity in the model: the cell at model y -29.3 has its + button at the peg end (x ~71), the other cell at the far end.

Local frame (same as the old Keystone footprint, so the board keeps its orientation): long axis along x,
X = -(model_x - 38.6), Y = model_y + 19.9 (a 180 deg rotation of the model's top view; no mirror).
Cell A at Y = -9.4, cell B at Y = +9.4.  Pads: 1 = A+ (X -41.78), 2 = A- (X +41.78), 3 = B+ (X +41.78), 4 = B- (X -41.78):
the -X end (the peg end) holds the pack terminals (A+ = BAT+, B- = BAT-); the +X end holds A- and B+, joined on the board (mid tap).
Drawn on the front layers; the board flips it to the back.
"""
import os, uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NAME = "BatteryHolder_BLM_2x18650_SMD"
NS = uuid.UUID("7b1d4e02-6c3a-4d5e-8f10-b1a118650bbb")
u = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")

BODY = (77.2, 39.8)
CELL_Y = 9.4
FOOT_IN, FOOT_OUT, FOOT_W = 38.8, 43.75, 10.0          # foot from X 38.8 (under the body) to 43.75 (tip), 10 mm wide
PAD_IN, PAD_OUT, PAD_W = 38.6, 44.15, 10.2            # pad: 0.4 mm past the tip (J5 peg hole / J1 shell leg are close), 0.1 mm each side
PAD_X, PAD_L = (PAD_IN + PAD_OUT) / 2, PAD_OUT - PAD_IN
PEG, PEG_HOLE = (-35.8, -17.1), 1.9                   # d1.5 peg -> 1.9 mm NPTH
PADS = [("1", -PAD_X, -CELL_Y, "A+"), ("2", PAD_X, -CELL_Y, "A-"), ("3", PAD_X, CELL_Y, "B+"), ("4", -PAD_X, CELL_Y, "B-")]

bx, by = BODY[0] / 2, BODY[1] / 2
L = [f'(footprint "{NAME}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
     '  (descr "Blossom Electronics BLM dual 18650 SMD holder (Robocraze), series wiring on the board (pad 1 A+, 2 A-, 3 B+, 4 B-). '
     'From the vendor STEP V1.2: one d1.5 locating peg at the A+ corner. pcb/make_battery_holder_blm.py")',
     '  (tags "battery holder 18650 2 cell smd blossom blm") (attr smd)',
     f'  (fp_text reference "REF**" (at 0 {f(-by - 1.5)}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
     f'  (fp_text value "{NAME}" (at 0 {f(by + 1.5)}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("val")}"))',
     f'  (fp_rect (start {f(-bx)} {f(-by)}) (end {f(bx)} {f(by)}) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("fab")}"))',
     f'  (fp_rect (start {f(-bx - 0.15)} {f(-by - 0.15)}) (end {f(bx + 0.15)} {f(by + 0.15)}) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS") (tstamp "{u("silk")}"))',
     f'  (fp_rect (start {f(-PAD_OUT - 0.5)} {f(-by - 0.5)}) (end {f(PAD_OUT + 0.5)} {f(by + 0.5)}) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))']
for cy, lab in ((-CELL_Y, "cell A"), (CELL_Y, "cell B")):          # cell outlines (18.4 mm cells, 65 mm long) on Fab
    L.append(f'  (fp_rect (start -32.6 {f(cy - 9.2)}) (end 32.6 {f(cy + 9.2)}) (stroke (width 0.1) (type dash)) (fill none) (layer "F.Fab") (tstamp "{u("cell", lab)}"))')
    L.append(f'  (fp_text user "{lab}" (at 0 {f(cy)}) (layer "F.Fab") (effects (font (size 1.5 1.5) (thickness 0.15))) (tstamp "{u("celltxt", lab)}"))')
for num, x, y, lab in PADS:
    L.append(f'  (pad "{num}" smd rect (at {f(x)} {f(y)}) (size {f(PAD_L)} {f(PAD_W)}) (layers "F.Cu" "F.Paste" "F.Mask") (tstamp "{u("pad", num)}"))')
    sx = x - 5.2 if x > 0 else x + 5.2
    L.append(f'  (fp_text user "{lab[-1]}" (at {f(sx)} {f(y)}) (layer "F.SilkS") (effects (font (size 2 2) (thickness 0.3))) (tstamp "{u("sign", num)}"))')
L.append(f'  (pad "" np_thru_hole circle (at {f(PEG[0])} {f(PEG[1])}) (size {f(PEG_HOLE)} {f(PEG_HOLE)}) (drill {f(PEG_HOLE)}) (layers "*.Cu" "*.Mask") (tstamp "{u("peg")}"))')
L.append(f'  (fp_circle (center {f(PEG[0])} {f(PEG[1])}) (end {f(PEG[0] + 1.3)} {f(PEG[1])}) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("pegfab")}"))')
L.append(')')
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, NAME + ".kicad_mod"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", NAME, "pads at X +/-%.3f, Y +/-%.1f, size %.2f x %.2f; peg hole %.1f at %s" % (PAD_X, CELL_Y, PAD_L, PAD_W, PEG_HOLE, PEG))
