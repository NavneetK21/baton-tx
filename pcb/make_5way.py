"""K1-1504SA-06 5-way navigation switch (Korean Hroparts, SMD 10x10 mm; Robu Rs 89, LCSC C136712) -> kicad/baton.pretty/SW_5Way_10x10_SMD

From the maker's drawing (LCSC datasheet C136712), top view, KiCad y down:
  body 10.0 x 10.0 (10.5 over the side tabs), 13.0 over the leads; rows of 3 pads 11.80 apart (pad 1.30 x 1.60, per the Hroparts land drawing)
  top row   pin 3 (-3.25), pin 2 (+0.45), pin 1 (+3.25)   [3.70 then 2.80 between pins]
  bottom row pin 6 (-3.25), pin 5 (+0.45), pin 4 (+3.25)
  2 x dia 0.70 posts -> dia 1.10 NPTH (rev K: was 0.90, only 0.1 mm radial play) at (+2.20, -2.20) and (+2.20, +2.20); the knob is at the origin
  truth table: pin 1 = common; F2 up = pin 2, F5 centre push = pin 3, F1 right = pin 4, F4 down = pin 5, F3 left = pin 6
"""
import os, uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NAME = "SW_5Way_10x10_SMD"
NS = uuid.UUID("7a3c2e10-5b44-4d21-9e1f-5a0d1504a606")
u = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")
ROW = 5.90   # J3d: datasheet K1-1504SA land pattern: pad rows 11.80 apart (was 5.10, half the foot off the pad)
PADS = [("3", -3.25, -ROW, "C"), ("2", 0.45, -ROW, "U"), ("1", 3.25, -ROW, "COM"),
        ("6", -3.25, ROW, "L"), ("5", 0.45, ROW, "D"), ("4", 3.25, ROW, "R")]
L = [f'(footprint "{NAME}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
     '  (descr "Korean Hroparts K1-1504SA-06 5-way navigation switch, SMD 10x10 mm, 6 pads + 2 posts. Pin 1 COM, 2 UP, 3 CENTER, 4 RIGHT, 5 DOWN, 6 LEFT. '
     'From the LCSC C136712 drawing (pcb/make_5way.py)")',
     '  (tags "5-way navigation joystick switch K1-1504") (attr smd)',
     f'  (fp_text reference "REF**" (at 0 -7.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
     f'  (fp_text value "{NAME}" (at 0 7.6) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("val")}"))',
     f'  (fp_rect (start -5 -5) (end 5 5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("fab")}"))',
     f'  (fp_circle (center 0 0) (end 3.6 0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("knob")}"))',
     f'  (fp_rect (start -5.25 -4.2) (end 5.25 4.2) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS") (tstamp "{u("silk")}"))',
     f'  (fp_rect (start -5.6 -6.4) (end 5.6 6.4) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))',
     f'  (fp_text user "UP" (at 0.45 -3.3) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))) (tstamp "{u("up")}"))']
for num, x, y, nm in PADS:
    L.append(f'  (pad "{num}" smd rect (at {f(x)} {f(y)}) (size 1.3 1.6) (layers "F.Cu" "F.Paste" "F.Mask") (tstamp "{u("pad", num)}"))')
for i, y in enumerate((-2.2, 2.2)):
    L.append(f'  (pad "" np_thru_hole circle (at 2.2 {f(y)}) (size 1.1 1.1) (drill 1.1) (layers "*.Cu" "*.Mask") (tstamp "{u("post", i)}"))')
L.append(")")
open(os.path.join(OUT, NAME + ".kicad_mod"), "w", newline="\n").write("\n".join(L) + "\n")
print("wrote", NAME)
