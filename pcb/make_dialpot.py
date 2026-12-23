"""Footprint for the SD roller: Probots PRO2301 B103 10k linear 16 x 2 mm dial pot (3-pin single gang), lying flat on the board front.
From the Probots dimension drawing (Probots-Thumbwheel-Potentiometer-Dimensions.jpg, 24 Dec 2026): wheel 16.0 x 2.0, body 10.0 wide,
3 pins on a 4.0 mm pitch (8.0 end to end, land 3 x d0.80), 2 shield tabs 10.0 apart (land 2 x d1.20) 2.5 mm from the wheel axis on
the side away from the pins (product photos agree), pins bent 90 deg behind the wheel (2.4 mm legs).
NOT dimensioned on the drawing, CHECK on a real part: pin row to wheel axis (7.5 used, scaled from the drawing), and whether the
small boss on the shield back stands proud (no hole provided for it). Pin 1/3 = track ends, 2 = wiper.
Only the -x shield tab gets a hole: at the SD corner the +x tab would land on the board edge, so cut that tab off the part. Origin = wheel axis; +y = into the board (away from the case wall).
-> kicad/baton.pretty/Pot_Dial_16mm_Flat.kicad_mod
"""
import os, uuid
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NAME = "Pot_Dial_16mm_Flat"
NS = uuid.UUID("1e6f0c2a-91b3-4e0a-8a3e-b10316000001")
u = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
L = [f'(footprint "{NAME}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
     '  (descr "Probots PRO2301 B103 16x2 mm dial pot lying flat, 3 pins 4.0 mm pitch + 1 shield tab (cut the +x tab off); pin row 7.5 from axis to CHECK (pcb/make_dialpot.py)")',
     '  (tags "dial thumbwheel potentiometer 16mm") (attr through_hole)',
     f'  (fp_text reference "REF**" (at 0 -9.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
     f'  (fp_text value "{NAME}" (at 0 9.8) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("val")}"))',
     f'  (fp_circle (center 0 0) (end 8 0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("wheel")}"))',
     f'  (fp_rect (start -5 -4) (end 5 8) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("body")}"))',
     f'  (fp_text user "CHECK pin row 7.5" (at 0 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))) (tstamp "{u("prov")}"))',
     f'  (fp_poly (pts (xy -8.3 -8.3) (xy 8.3 -8.3) (xy 8.3 7.6) (xy 5.1 7.6) (xy 5.1 8.6) (xy -5.1 8.6) (xy -5.1 7.6) (xy -8.3 7.6)) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))']
for i, x in enumerate((-4.0, 0.0, 4.0)):
    L.append(f'  (pad "{i + 1}" thru_hole circle (at {x} 7.5) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") (tstamp "{u("pad", i)}"))')
for i, x in enumerate((-5.0,)):
    L.append(f'  (pad "" thru_hole circle (at {x} -2.5) (size 2.0 2.0) (drill 1.3) (layers "*.Cu" "*.Mask") (tstamp "{u("tab", i)}"))')
L.append(")")
open(os.path.join(OUT, NAME + ".kicad_mod"), "w", newline="\n").write("\n".join(L) + "\n")
print("wrote", NAME)
