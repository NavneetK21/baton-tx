"""Prepare autorouting: GND pours (F.Cu added if missing; In1 solid, B.Cu pour already there), zones filled, board
exported to Specctra DSN for Freerouting (zones go out as planes, so GND pads connect to In1 by vias).
Run with KiCad's Python, board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/route_prep.py
"""
import json, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
OUT = os.path.join(HERE, "route"); os.makedirs(OUT, exist_ok=True)
mm = P.FromMM

b = P.LoadBoard(PCB)
pts = json.load(open(os.path.join(HERE, "board_outline.json")))["outline_kicad"]
if pts[0] == pts[-1]:
    pts = pts[:-1]
names = {b.GetArea(i).GetZoneName() for i in range(b.GetAreaCount())}
gnd = b.FindNet("GND")
if "GND F.Cu pour" not in names:
    z = P.ZONE(b)
    z.SetLayer(P.F_Cu); z.SetNet(gnd); z.SetZoneName("GND F.Cu pour"); z.SetAssignedPriority(0)
    z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(P.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(mm(x), mm(y))
    b.Add(z)
    print("added GND F.Cu pour")
for i in range(b.GetAreaCount()):                     # make sure the planes carry the GND net
    z = b.GetArea(i)
    if not z.GetIsRuleArea() and z.GetZoneName().startswith("GND"):
        z.SetNet(gnd)
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
dsn = os.path.join(OUT, "baton.dsn")
print("DSN export:", P.ExportSpecctraDSN(b, dsn), dsn)
