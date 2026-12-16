"""One pass of dangling clean-up (unlocked items only): tracks with a free end (KiCad's own test, T-junctions count),
vias with a same-net track ending on them on fewer than two layers (pads count as a layer). Prints how many it removed;
run until it prints 0.   "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/cleanup_dangling.py
"""
import os
import pcbnew as P

PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton_main.kicad_pcb")
b = P.LoadBoard(PCB)
b.BuildConnectivity(); conn = b.GetConnectivity()
tracks = [t for t in b.GetTracks() if t.Type() != P.PCB_VIA_T]
kill = [t for t in tracks if not t.IsLocked() and conn.TestTrackEndpointDangling(t, False)]
pads = list(b.GetPads())
zones = [z for z in b.Zones() if not z.GetIsRuleArea()]
for v in [t for t in b.GetTracks() if t.Type() == P.PCB_VIA_T and not t.IsLocked()]:
    r = v.GetWidth(P.F_Cu) / 2; pos = v.GetPosition(); layers = set()
    for t in tracks:
        if t.GetNetCode() == v.GetNetCode() and any((e - pos).EuclideanNorm() <= r for e in (t.GetStart(), t.GetEnd())):
            layers.add(t.GetLayer())
    for z in zones:                                   # a pour of the via's own net that reaches it counts as a layer
        if z.GetNetCode() == v.GetNetCode():
            for L in (P.F_Cu, P.In1_Cu, P.In2_Cu, P.B_Cu):
                if z.IsOnLayer(L) and z.HitTestFilledArea(L, pos, 0):
                    layers.add(L)
    if len(layers) + (1 if any(p.GetNetCode() == v.GetNetCode() and p.GetBoundingBox().Contains(pos) for p in pads) else 0) < 2:
        kill.append(v)
for t in kill:
    b.Remove(t)
P.SaveBoard(PCB, b)
print(len(kill))
