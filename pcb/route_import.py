"""Import Freerouting's session (pcb/route/baton.ses) into the board, refill the zones, save.
Run with KiCad's Python, board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/route_import.py
"""
import os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
SES = os.path.join(HERE, "route", "baton.ses")
b = P.LoadBoard(PCB)
ok = P.ImportSpecctraSES(b, SES)
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
tracks = [t for t in b.GetTracks()]
vias = sum(1 for t in tracks if t.Type() == P.PCB_VIA_T)
print("SES import:", ok, "| tracks:", len(tracks) - vias, "| vias:", vias)
