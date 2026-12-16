"""CHG_LX (IP2326 switch node) as a solid copper area on the charger's side over its pads: U3 LX pins, C5's LX pad, L1's LX pad.
Polygon = their bounding hull grown by 0.6 mm; the fill keeps clearance from everything else.
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/chg_lx_zone.py
"""
import os
import pcbnew as P
PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton_main.kicad_pcb")
b = P.LoadBoard(PCB); T, mm = P.ToMM, P.FromMM
for z in [b.GetArea(i) for i in range(b.GetAreaCount()) if b.GetArea(i).GetZoneName() == "CHG_LX copper"]:
    b.Remove(z)
P.SaveBoard(PCB, b); b = P.LoadBoard(PCB)
net = b.FindNet("/Power/CHG_LX")
pts = []
for p in b.GetPads():
    if p.GetNetname() == "/Power/CHG_LX":
        bb = p.GetBoundingBox(); pts += [(T(bb.GetLeft()), T(bb.GetTop())), (T(bb.GetRight()), T(bb.GetTop())), (T(bb.GetRight()), T(bb.GetBottom())), (T(bb.GetLeft()), T(bb.GetBottom()))]
def hull(ps):
    ps = sorted(set(ps))
    def cross(o, a, c): return (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0])
    lo, up = [], []
    for p in ps:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(ps):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]
h = hull(pts); cx = sum(x for x, y in h) / len(h); cy = sum(y for x, y in h) / len(h)
grow = []
for x, y in h:
    dx, dy = x - cx, y - cy; L = (dx * dx + dy * dy) ** 0.5 or 1
    grow.append((x + 0.6 * dx / L, y + 0.6 * dy / L))
LAY = P.B_Cu if b.FindFootprintByReference("U3").IsFlipped() else P.F_Cu   # the charger's side
z = P.ZONE(b); z.SetLayer(LAY); z.SetNet(net); z.SetZoneName("CHG_LX copper"); z.SetAssignedPriority(3)
z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(P.ZONE_CONNECTION_FULL); z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
o = z.Outline(); o.NewOutline()
for x, y in grow: o.Append(mm(x), mm(y))
b.Add(z); P.ZONE_FILLER(b).Fill(b.Zones()); P.SaveBoard(PCB, b)
fp = z.GetFilledPolysList(LAY)
print("CHG_LX copper: %.1f mm2 in %d piece(s)" % (z.GetFilledArea() / 1e12, fp.OutlineCount()))
