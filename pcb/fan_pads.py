"""Via BESIDE (never in) named SMD pads, joined by a short track, avoiding pads, tracks and vias of other nets.
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/fan_pads.py U6.74 U6.99 C40.2
Board closed in KiCad. Tracks are 0.303 mm (so they can be told apart); the new items are locked.
"""
import json, math, os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
mm, T = P.FromMM, P.ToMM
VIA_D, VIA_DRILL, TRACK_W, CLR, MASK_GAP = 0.6, 0.3, 0.3, 0.2, 0.1
TAG_W = mm(0.303)
b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
OUT = mech["outline_kicad"]; OUT = OUT[:-1] if OUT[0] == OUT[-1] else OUT
CUTS = [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]
EDGES = [(r[i], r[(i + 1) % len(r)]) for r in [OUT] + CUTS for i in range(len(r))]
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
        pads.append(dict(net=p.GetNetname(), front=p.IsOnLayer(P.F_Cu),
                         r=(T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))))
copper = []                                   # existing tracks and vias as (net, x1, y1, x2, y2, half-width, front-only)
for t in b.GetTracks():
    if t.Type() == P.PCB_VIA_T:
        x, y = T(t.GetPosition().x), T(t.GetPosition().y)
        copper.append((t.GetNetname(), x, y, x, y, T(t.GetWidth(P.F_Cu)) / 2, False))
    else:
        copper.append((t.GetNetname(), T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y),
                       T(t.GetWidth()) / 2, t.GetLayer() == P.F_Cu))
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
            if q["net"] != net and q["front"] and rect_d(x, y, q["r"]) < TRACK_W / 2 + 0.151:
                return False
        for (nn, a1, b1, a2, b2, hw, fo) in lcop:
            if nn != net and seg_d(x, y, a1, b1, a2, b2) < TRACK_W / 2 + hw + 0.151:
                if fo or hw > 0.25:              # front tracks, and vias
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
            t.SetWidth(TAG_W); t.SetLayer(P.F_Cu); t.SetNet(p.GetNet()); b.Add(t)
            copper.append((net, x, y, x, y, VIA_D / 2, False)); copper.append((net, cx, cy, x, y, TRACK_W / 2, True))
            return True
    return False



for arg in sys.argv[1:]:
    ref, num = arg.split(".")
    fp = b.FindFootprintByReference(ref)
    p = [q for q in fp.Pads() if q.GetNumber() == num][0]
    ok = fan(p, fp, 1.2) or fan(p, fp, 2.6)
    print(arg, p.GetNetname(), "via added" if ok else "NO ROOM")
for t in b.GetTracks():
    if t.Type() != P.PCB_VIA_T and t.GetWidth() == TAG_W:
        t.SetLocked(True)
        for v in b.GetTracks():
            if v.Type() == P.PCB_VIA_T and v.GetPosition() == t.GetEnd():
                v.SetLocked(True)
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
