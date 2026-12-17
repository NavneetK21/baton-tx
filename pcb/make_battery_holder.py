"""Keystone 1048 dual-18650 SMT battery holder footprint -> kicad/baton.pretty/BatteryHolder_Keystone_1048_2x18650.kicad_mod

Built from KiCad's stock Battery:BatteryHolder_Keystone_1042_1x18650 (same Keystone datasheet family) plus the 1048 drawing:
  tabs 7.34 x 6.35 mm, outer edges 86.0 mm apart (".289 [7.3]", ".250 [6.35]", "3.386 [86.0] MIN"),
  body 77.1 x 39.78 mm, 14.86 mm above the board, cells 19.1 mm apart (".753 [19.1]"),
  locating pegs 1.57 mm into 3.45 mm NPTH holes, 55.2 mm apart along the holder ("2.175 [55.2]") and 35.0 mm across
  ("1.378 [35.0]"), polarity hole 2.39 mm.
CHECK against Keystone's own CAD model (DigiKey "1048 Models") before ordering boards: the across-holder peg and polarity-hole
positions were read from a low-resolution drawing.

Local frame: long axis along x. Cell A at y = -9.55, cell B at y = +9.55.
Pads: 1 = A+  (x -39.33)   2 = A-  (x +39.33)   3 = B+  (x +39.33)   4 = B-  (x -39.33)
so the -x end holds the pack terminals (A+ = BAT+, B- = BAT-) and the +x end holds A- and B+, joined on the board (mid tap).
Drawn on the front layers; the board flips it to the back.
"""
import os, uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NAME = "BatteryHolder_Keystone_1048_2x18650"
NS = uuid.UUID("5d0c2f61-3b2e-4f0b-9a57-1048a18650aa")
u = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")

TAB_X, TAB_Y, TAB = 39.33, 9.55, (7.34, 6.35)
BODY = (77.1, 39.78)
PEGS, PEG_D = [(-27.6, 17.5), (27.6, -17.5)], 3.45
POL, POL_D = (-35.93, -17.5), 2.39
PADS = [("1", -TAB_X, -TAB_Y, "A+"), ("2", TAB_X, -TAB_Y, "A-"), ("3", TAB_X, TAB_Y, "B+"), ("4", -TAB_X, TAB_Y, "B-")]

L = [f'(footprint "{NAME}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
     '  (descr "Keystone 1048 dual 18650 SMT holder, series wiring on the board (pad 1 A+, 2 A-, 3 B+, 4 B-). '
     'From the stock Keystone 1042 footprint + 1048 drawing; check peg positions against Keystone CAD. pcb/make_battery_holder.py")',
     '  (tags "battery holder 18650 2 cell keystone 1048") (attr smd)',
     f'  (fp_text reference "REF**" (at 0 {f(-BODY[1] / 2 - 1.5)}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
     f'  (fp_text value "{NAME}" (at 0 {f(BODY[1] / 2 + 1.5)}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("val")}"))']
bx, by = BODY[0] / 2, BODY[1] / 2
L.append(f'  (fp_rect (start {f(-bx)} {f(-by)}) (end {f(bx)} {f(by)}) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("fab")}"))')
L.append(f'  (fp_rect (start {f(-bx - 0.15)} {f(-by - 0.15)}) (end {f(bx + 0.15)} {f(by + 0.15)}) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS") (tstamp "{u("silk")}"))')
cx = TAB_X + TAB[0] / 2 + 0.5
L.append(f'  (fp_rect (start {f(-cx)} {f(-by - 0.5)}) (end {f(cx)} {f(by + 0.5)}) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))')
for cy, nm in ((-TAB_Y, "A"), (TAB_Y, "B")):          # cell outlines on Fab
    L.append(f'  (fp_rect (start {f(-32.6)} {f(cy - 9.3)}) (end {f(32.6)} {f(cy + 9.3)}) (stroke (width 0.1) (type dash)) (fill none) (layer "F.Fab") (tstamp "{u("cell", nm)}"))')
    L.append(f'  (fp_text user "cell {nm}" (at 0 {f(cy)}) (layer "F.Fab") (effects (font (size 1.5 1.5) (thickness 0.15))) (tstamp "{u("celltxt", nm)}"))')
for num, x, y, pol in PADS:
    L.append(f'  (pad "{num}" smd rect (at {f(x)} {f(y)}) (size {f(TAB[0])} {f(TAB[1])}) (layers "F.Cu" "F.Paste" "F.Mask") (tstamp "{u("pad", num)}"))')
    tx = x - 5.2 if x > 0 else x + 5.2                 # polarity mark just inside the tab, on the body
    L.append(f'  (fp_text user "{pol[1]}" (at {f(tx)} {f(y)}) (layer "F.SilkS") (effects (font (size 2 2) (thickness 0.3))) (tstamp "{u("pol", num)}"))')
for i, (x, y) in enumerate(PEGS):
    L.append(f'  (pad "" np_thru_hole circle (at {f(x)} {f(y)}) (size {f(PEG_D)} {f(PEG_D)}) (drill {f(PEG_D)}) (layers "*.Cu" "*.Mask") (tstamp "{u("peg", i)}"))')
L.append(f'  (pad "" np_thru_hole circle (at {f(POL[0])} {f(POL[1])}) (size {f(POL_D)} {f(POL_D)}) (drill {f(POL_D)}) (layers "*.Cu" "*.Mask") (tstamp "{u("pol")}"))')
L.append(")")
open(os.path.join(OUT, NAME + ".kicad_mod"), "w", newline="\n").write("\n".join(L) + "\n")
print("wrote", NAME)
