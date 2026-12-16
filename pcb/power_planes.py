"""In2 power areas + power fan-out (no via in pad).
- In2 "+3V3 plane": the whole board outline, priority 0
- In2 "+3V3_RF top" (E28, its caps, L3, R24) and "+3V3_RF ESP" (ESP32 supply pads), priority 1: cut out of +3V3
- a via BESIDE each front SMD pad of +3V3 / +3V3_RF, joined by a short track (tracks 0.302 mm so a re-run finds them)
Board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/power_planes.py
"""
import json, math, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
mm, T = P.FromMM, P.ToMM
NETS = ("+3V3", "+3V3_RF")
VIA_D, VIA_DRILL, TRACK_W, CLR, MASK_GAP = 0.6, 0.3, 0.3, 0.2, 0.1
TAG_W = mm(0.302)
RF_AREAS = {"+3V3_RF top": [(136.0, 58.0), (160.5, 58.0), (160.5, 103.5), (136.0, 103.5)],
            "+3V3_RF ESP": [(160.0, 128.0), (176.5, 128.0), (176.5, 143.5), (160.0, 143.5)]}

b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
OUT = mech["outline_kicad"]; OUT = OUT[:-1] if OUT[0] == OUT[-1] else OUT
CUTS = [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]
EDGES = [(r[i], r[(i + 1) % len(r)]) for r in [OUT] + CUTS for i in range(len(r))]

# ---- remove what an earlier run made (tagged tracks and the vias at their ends), and earlier In2 power zones
tagged = [t for t in b.GetTracks() if t.Type() != P.PCB_VIA_T and t.GetWidth() == TAG_W]
ends = {(t.GetStart().x, t.GetStart().y) for t in tagged} | {(t.GetEnd().x, t.GetEnd().y) for t in tagged}
old = tagged + [t for t in b.GetTracks() if t.Type() == P.PCB_VIA_T and (t.GetPosition().x, t.GetPosition().y) in ends]
oldz = [b.GetArea(i) for i in range(b.GetAreaCount()) if b.GetArea(i).GetZoneName() in ("+3V3 plane", *RF_AREAS)]
if old or oldz:
    for t in old:
        b.Remove(t)
    for z in oldz:
        b.Remove(z)
    P.SaveBoard(PCB, b); b = P.LoadBoard(PCB)


def zone(name, net, pts, prio):
    z = P.ZONE(b); z.SetLayer(P.In2_Cu); z.SetNet(b.FindNet(net)); z.SetZoneName(name); z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(P.ZONE_CONNECTION_FULL); z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(mm(x), mm(y))
    b.Add(z)


# +3V3_RF islands from where its pads are now: the E28 / L3 cluster (upper stem) and the ESP32 supply (lower)
rfp = [(T(p.GetPosition().x), T(p.GetPosition().y)) for p in b.GetPads() if p.GetNetname() == "+3V3_RF"]
cut = (min(y for x, y in rfp) + max(y for x, y in rfp)) / 2
def _box(pts, m):
    xs, ys = [x for x, y in pts], [y for x, y in pts]
    return [(min(xs) - m, min(ys) - m), (max(xs) + m, min(ys) - m), (max(xs) + m, max(ys) + m), (min(xs) - m, max(ys) + m)]
RF_AREAS = {"+3V3_RF top": _box([p for p in rfp if p[1] < cut], 3.0), "+3V3_RF ESP": _box([p for p in rfp if p[1] >= cut], 2.5)}
print("+3V3_RF islands:", {k: [tuple(round(c, 1) for c in v[0]), tuple(round(c, 1) for c in v[2])] for k, v in RF_AREAS.items()})
zone("+3V3 plane", "+3V3", OUT, 0)
for name, pts in RF_AREAS.items():
    zone(name, "+3V3_RF", pts, 1)


def inside_poly(x, y, poly):
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_d(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def rect_d(px, py, r):
    return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))


pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append(dict(net=p.GetNetname(), front=p.IsOnLayer(P.F_Cu), back=p.IsOnLayer(P.B_Cu),
                         r=(T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))))
copper = []                                   # existing tracks and vias as (net, x1, y1, x2, y2, half-width, front-only)
for t in b.GetTracks():
    if t.Type() == P.PCB_VIA_T:
        x, y = T(t.GetPosition().x), T(t.GetPosition().y)
        copper.append((t.GetNetname(), x, y, x, y, T(t.GetWidth(P.F_Cu)) / 2, None))
    else:
        copper.append((t.GetNetname(), T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y),
                       T(t.GetWidth()) / 2, t.GetLayer()))
holes = [(h["kicad"][0], h["kicad"][1], max(h.get("keepout_d_front", 4.6), h.get("keepout_d_back", 0)) / 2) for h in mech["holes"]]
keepouts = [z for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]
            if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
vias = []


def via_ok(x, y, net, local, lcop):
    r = VIA_D / 2
    for q in local:
        d = rect_d(x, y, q["r"])
        if d < r + (MASK_GAP if q["net"] == net else CLR):
            return False
    for (n, x1, y1, x2, y2, hw, fo) in lcop:
        if n != net and seg_d(x, y, x1, y1, x2, y2) < r + hw + CLR:
            return False
    if not all(math.hypot(x - vx, y - vy) >= VIA_D + 0.2 for vx, vy in vias):
        return False
    if any(math.hypot(x - hx, y - hy) < hr + r for hx, hy, hr in holes):
        return False
    pt = P.VECTOR2I(mm(x), mm(y))
    if any(z.Outline().Contains(pt) for z in keepouts):
        return False
    return (inside_poly(x, y, OUT) and not any(inside_poly(x, y, cc) for cc in CUTS)) and min(seg_d(x, y, *a_, *c_) for a_, c_ in EDGES) >= r + 0.5


def track_ok(x1, y1, x2, y2, net, local, lcop):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
    for i in range(n + 1):
        x, y = x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n
        for q in local:
            if q["net"] != net and (q["front"] if CUR == P.F_Cu else q["back"]) and rect_d(x, y, q["r"]) < TRACK_W / 2 + 0.151:
                return False
        for (nn, a1, b1, a2, b2, hw, fo) in lcop:
            if nn != net and seg_d(x, y, a1, b1, a2, b2) < TRACK_W / 2 + hw + 0.151:
                if fo is None or fo == CUR:      # tracks on this side, and vias
                    return False
    return True


def fan(p, fp, extra):
    net = p.GetNetname()
    bb = p.GetBoundingBox(); r = (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
    cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    fx, fy = T(fp.GetPosition().x), T(fp.GetPosition().y)
    out = math.atan2(cy - fy, cx - fx) if (cx, cy) != (fx, fy) else 0.0
    reach = max(r[2] - r[0], r[3] - r[1]) / 2 + extra + 2.5
    local = [q for q in pads if rect_d(cx, cy, q["r"]) < reach]
    lcop = [c for c in copper if min(math.hypot(c[1] - cx, c[2] - cy), math.hypot(c[3] - cx, c[4] - cy)) < reach + 10]
    cands = []
    for k in range(24):
        a = 2 * math.pi * k / 24; ux, uy = math.cos(a), math.sin(a)
        edge = min((r[2] - r[0]) / 2 / abs(ux) if abs(ux) > 1e-9 else 1e9, (r[3] - r[1]) / 2 / abs(uy) if abs(uy) > 1e-9 else 1e9)
        dev = abs((a - out + math.pi) % (2 * math.pi) - math.pi)
        for s in [VIA_D / 2 + MASK_GAP + 0.02 + 0.1 * i for i in range(int(extra / 0.1) + 1)]:
            cands.append((s + 0.15 * dev, cx + ux * (edge + s), cy + uy * (edge + s)))
    cands.sort()
    for _, x, y in cands:
        if via_ok(x, y, net, local, lcop) and track_ok(cx, cy, x, y, net, local, lcop):
            v = P.PCB_VIA(b); v.SetPosition(P.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_DRILL))
            v.SetNet(p.GetNet()); v.SetViaType(P.VIATYPE_THROUGH); b.Add(v); vias.append((x, y))
            t = P.PCB_TRACK(b); t.SetStart(P.VECTOR2I(mm(cx), mm(cy))); t.SetEnd(P.VECTOR2I(mm(x), mm(y)))
            t.SetWidth(TAG_W); t.SetLayer(CUR); t.SetNet(p.GetNet()); b.Add(t)
            copper.append((net, x, y, x, y, VIA_D / 2, None)); copper.append((net, cx, cy, x, y, TRACK_W / 2, CUR))
            return True
    return False


done, failed = 0, []
CUR = P.F_Cu
for fp in b.GetFootprints():
    CUR = P.B_Cu if fp.IsFlipped() else P.F_Cu
    for p in fp.Pads():
        if p.GetNetname() not in NETS or p.GetAttribute() != P.PAD_ATTRIB_SMD or not p.IsOnLayer(CUR):
            continue
        bb = p.GetBoundingBox(); cx, cy = T(bb.GetCenter().x), T(bb.GetCenter().y)
        if fan(p, fp, 2.2 if fp.GetReference() == "U6" else 1.2) or fan(p, fp, 2.6):
            done += 1
        else:
            failed.append(f"{fp.GetReference()}.{p.GetNumber()}")
b.BuildConnectivity()
P.ZONE_FILLER(b).Fill(b.Zones())
# keep a fan-out via only where the In2 pour of its own net actually reaches it (the pour flows round the slow In2 traces)
mine = [x for x in b.GetTracks() if x.Type() != P.PCB_VIA_T and x.GetWidth() == TAG_W]
zin2 = [b.GetArea(i) for i in range(b.GetAreaCount()) if b.GetArea(i).GetLayer() == P.In2_Cu and not b.GetArea(i).GetIsRuleArea()]
dropped = 0
for v in [x for x in b.GetTracks() if x.Type() == P.PCB_VIA_T and not x.IsLocked()]:
    stub = [x for x in mine if x.GetEnd() == v.GetPosition()]
    if not stub:
        continue
    if not any(z.GetNetCode() == v.GetNetCode() and z.HitTestFilledArea(P.In2_Cu, v.GetPosition(), 0) for z in zin2):
        for x in stub:
            b.Remove(x)
        b.Remove(v); dropped += 1
done -= dropped
P.SaveBoard(PCB, b)
print("vias dropped (pour does not reach them):", dropped)
print("In2: +3V3 plane with", len(RF_AREAS), "+3V3_RF islands | power pads fanned out:", done, "| no room:", " ".join(failed) or "none")
