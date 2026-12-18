"""PROVISIONAL footprint for the SD roller: B103 10k 16 x 2 mm dial pot (Probots PRO2301 / Kitsguru), lying flat on the board front.
Only published data: wheel 16 x 2 mm, 3 bent pins spanning 10.8 mm (=> 5.0 mm pitch), metal shield with 2 side tabs.
Everything else is ASSUMED: body 12 x 10, pin row 6.5 mm from the wheel axis on the side facing into the board, tabs at +-7.
MEASURE a real part and update this before ordering boards. Origin = wheel axis; +y = into the board (away from the case wall).
-> kicad/baton.pretty/Pot_Dial_16mm_Flat.kicad_mod
"""
import os, uuid
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NAME = "Pot_Dial_16mm_Flat"
NS = uuid.UUID("1e6f0c2a-91b3-4e0a-8a3e-b10316000001")
u = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
L = [f'(footprint "{NAME}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
     '  (descr "PROVISIONAL: B103 16x2 mm dial pot lying flat, 3 pins 5.0 mm pitch + 2 tabs; body and pin offsets ASSUMED, measure the part (pcb/make_dialpot.py)")',
     '  (tags "dial thumbwheel potentiometer 16mm") (attr through_hole)',
     f'  (fp_text reference "REF**" (at 0 -9.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
     f'  (fp_text value "{NAME}" (at 0 9.8) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("val")}"))',
     f'  (fp_circle (center 0 0) (end 8 0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("wheel")}"))',
     f'  (fp_rect (start -6 -5) (end 6 5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (tstamp "{u("body")}"))',
     f'  (fp_text user "PROVISIONAL - measure" (at 0 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))) (tstamp "{u("prov")}"))',
     f'  (fp_rect (start -8.3 -8.3) (end 8.3 7.6) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))']
for i, x in enumerate((-5.0, 0.0, 5.0)):
    L.append(f'  (pad "{i + 1}" thru_hole circle (at {x} 6.5) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask") (tstamp "{u("pad", i)}"))')
for i, x in enumerate((-7.0, 7.0)):
    L.append(f'  (pad "" thru_hole oval (at {x} 2.0) (size 1.6 2.6) (drill oval 0.9 1.9) (layers "*.Cu" "*.Mask") (tstamp "{u("tab", i)}"))')
L.append(")")
open(os.path.join(OUT, NAME + ".kicad_mod"), "w", newline="\n").write("\n".join(L) + "\n")
print("wrote", NAME, "(PROVISIONAL)")
