"""Silkscreen cleanup: hide reference designators of small parts on the silk (they stay on F.Fab / B.Fab for assembly
drawings), shrink the remaining ones to 0.8 mm. Values stay hidden. Run with KiCad's Python, board closed in KiCad."""
import os
import pcbnew as P

PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton_main.kicad_pcb")
HIDE = ("R", "C", "L", "FB", "TP", "Y", "Q", "D")      # small passives, test points, crystals, FETs, diodes, LEDs
KEEP_D = set()                                         # diodes/LEDs whose ref should stay visible (none)
mm = P.FromMM

b = P.LoadBoard(PCB)
hidden = shown = 0
for fp in b.GetFootprints():
    r = fp.GetReference()
    prefix = "".join(ch for ch in r if ch.isalpha())
    ref = fp.Reference()
    if r.startswith("H"):
        continue
    if prefix in HIDE and r not in KEEP_D:
        ref.SetVisible(False); hidden += 1
    else:
        ref.SetVisible(True)
        ref.SetTextSize(P.VECTOR2I(mm(0.8), mm(0.8))); ref.SetTextThickness(mm(0.12)); shown += 1
    fp.Value().SetVisible(False)
P.SaveBoard(PCB, b)
print(f"silk references hidden on {hidden} small parts, {shown} kept at 0.8 mm")
