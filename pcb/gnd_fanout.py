"""GND fan-out: a via BESIDE (never in) each SMD GND pad (front or back side), joined by a short track, down to In1 GND;
a via ring stitching the E28 (U9) to ground; vias round the ESP32 (U8) centre pad, under the module.
Removes the vias/tracks it made before (tagged by net GND + this script's widths) so it can be re-run.
Board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/gnd_fanout.py
"""
import json, math, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
mm, T = P.FromMM, P.ToMM
VIA_D, VIA_DRILL, TRACK_W = 0.6, 0.3, 0.3
CLR = 0.2            # copper gap kept to other nets (rule 0.15)
MASK_GAP = 0.1       # via copper kept this far from any pad edge: no via in pad, mask web between
TAG_W = mm(0.301)    # fan-out tracks are 0.301 mm wide so a re-run can find and replace them

b = P.LoadBoard(PCB)
gnd = b.FindNet("GND")
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
OUT = mech["outline_kicad"]
OUT = OUT[:-1] if OUT[0] == OUT[-1] else OUT
CUTS = [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]
EDGES = [(r[i], r[(i + 1) % len(r)]) for r in [OUT] + CUTS for i in range(len(r))]

# ---- remove what an earlier run made
tagged = [t for t in b.GetTracks() if t.Type() != P.PCB_VIA_T and t.GetWidth() == TAG_W]   # ours, whatever net KiCad gave them
ends = {(t.GetStart().x, t.GetStart().y) for t in tagged} | {(t.GetEnd().x, t.GetEnd().y) for t in tagged}
old = tagged + [t for t in b.GetTracks() if t.Type() == P.PCB_VIA_T and
                (t.GetNetCode() == gnd.GetNetCode() or (t.GetPosition().x, t.GetPosition().y) in ends)]
if old:
    for t in old:
        b.Remove(t)
    P.SaveBoard(PCB, b)                        # pcbnew wrappers go stale after Remove: reload
    b = P.LoadBoard(PCB); gnd = b.FindNet("GND")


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


def rect_d(px, py, r):            # distance from a point to an axis-aligned rectangle (0 inside)
    dx = max(r[0] - px, 0, px - r[2]); dy = max(r[1] - py, 0, py - r[3])
    return math.hypot(dx, dy)


# copper obstacles: pad rectangles with their net and layers
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append(dict(net=p.GetNetname(), front=p.IsOnLayer(P.F_Cu), back=p.IsOnLayer(P.B_Cu),
                         r=(T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())),
                         th=p.GetAttribute() in (P.PAD_ATTRIB_PTH, P.PAD_ATTRIB_NPTH), pad=p))
holes = [(h["kicad"][0], h["kicad"][1], max(h.get("keepout_d_front", 4.6), h.get("keepout_d_back", 0)) / 2) for h in mech["holes"]]
keepouts = []                     # rule areas that forbid vias (ESP32 antenna, ...)
zones = list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()]
for z in zones:
    if z.GetIsRuleArea() and z.GetDoNotAllowVias():
        keepouts.append(z)
vias = []                         # (x, y) of vias placed


def via_ok(x, y, local=None):
    r = VIA_D / 2
    for q in (local if local is not None else pads):
        d = rect_d(x, y, q["r"])
        if q["net"] == "GND":
            if d < r + MASK_GAP:              # never in (or touching) a pad, own or not
                return False
        elif d < r + CLR:
            return False
    if not all(math.hypot(x - vx, y - vy) >= VIA_D + 0.2 for vx, vy in vias):
        return False
    if any(math.hypot(x - hx, y - hy) < hr + r for hx, hy, hr in holes):
        return False
    pt = P.VECTOR2I(mm(x), mm(y))
    if any(z.Outline().Contains(pt) for z in keepouts):
        return False
    return (inside_poly(x, y, OUT) and not any(inside_poly(x, y, cc) for cc in CUTS)) and min(seg_d(x, y, *a_, *c_) for a_, c_ in EDGES) >= r + 0.5


def track_ok(x1, y1, x2, y2, local):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
    for i in range(n + 1):
        x, y = x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n
        for q in local:
            if q["net"] != "GND" and (q["front"] if CUR == P.F_Cu else q["back"]) and rect_d(x, y, q["r"]) < TRACK_W / 2 + 0.151:
                return False
    return True


def add_via(x, y):
    v = P.PCB_VIA(b); v.SetPosition(P.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_DRILL))
    v.SetNet(gnd); v.SetViaType(P.VIATYPE_THROUGH); b.Add(v); vias.append((x, y))


def add_track(x1, y1, x2, y2):
    t = P.PCB_TRACK(b); t.SetStart(P.VECTOR2I(mm(x1), mm(y1))); t.SetEnd(P.VECTOR2I(mm(x2), mm(y2)))
    t.SetWidth(TAG_W); t.SetLayer(CUR); t.SetNet(gnd); b.Add(t)


def fan(p, fp, count=1, extra=1.2):
    """vias beside pad p: try directions all round, nearest first, outward from the footprint preferred."""
    bb = p.GetBoundingBox(); r = (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
    cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    fx, fy = T(fp.GetPosition().x), T(fp.GetPosition().y)
    out = math.atan2(cy - fy, cx - fx) if (cx, cy) != (fx, fy) else 0.0
    cands = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        ux, uy = math.cos(a), math.sin(a)
        # distance from the centre to the pad edge along (ux, uy)
        tx = (r[2] - r[0]) / 2 / abs(ux) if abs(ux) > 1e-9 else 1e9
        ty = (r[3] - r[1]) / 2 / abs(uy) if abs(uy) > 1e-9 else 1e9
        edge = min(tx, ty)
        for s in [VIA_D / 2 + MASK_GAP + 0.02 + 0.1 * i for i in range(int(extra / 0.1) + 1)]:
            dev = abs((a - out + math.pi) % (2 * math.pi) - math.pi)
            cands.append((s + 0.15 * dev, cx + ux * (edge + s), cy + uy * (edge + s), edge))
    cands.sort()
    local = [q for q in pads if rect_d(cx, cy, q["r"]) < max(r[2] - r[0], r[3] - r[1]) / 2 + extra + 2.5]
    placed = 0
    for _, x, y, edge in cands:
        if placed >= count:
            break
        if via_ok(x, y, local) and track_ok(cx, cy, x, y, local):
            add_via(x, y); add_track(cx, cy, x, y); placed += 1
    return placed


done, failed = 0, []
CUR = P.F_Cu                                     # copper side of the pad being fanned out
# 1. ESP32 centre pad: 8 vias round it, under the module
u8 = b.FindFootprintByReference("U8")
p39 = [p for p in u8.Pads() if p.GetNumber() == "39" and T(p.GetSize(P.F_Cu).x) > 3][0]
n39 = fan(p39, u8, count=8, extra=0.8)
print("U8 centre pad: vias beside it:", n39)
# 2. every other SMD GND pad, on whichever side its part is (back-side parts: stub on B.Cu)
for fp in b.GetFootprints():
    CUR = P.B_Cu if fp.IsFlipped() else P.F_Cu
    for p in fp.Pads():
        if p.GetNetname() != "GND" or p.GetAttribute() != P.PAD_ATTRIB_SMD or p is p39 or not p.IsOnLayer(CUR):
            continue
        if fp.GetReference() == "U8" and p.GetNumber() == "39":
            continue                               # the paste segments of the centre pad
        if fp.GetReference() == "U3" and p.GetNumber() == "25":
            continue                               # IP2326 exposed pad: owner decides (no via in pad)
        bb = p.GetBoundingBox(); cx, cy = T(bb.GetCenter().x), T(bb.GetCenter().y)
        if any(math.hypot(cx - vx, cy - vy) < 1.0 for vx, vy in vias):
            done += 1; continue                    # a via already sits right beside it (F.Cu pour joins them)
        if fan(p, fp, extra=2.2 if fp.GetReference() == "U6" else 1.2) or fan(p, fp, extra=2.6):   # second try: reach further
            done += 1
        else:
            failed.append(f"{fp.GetReference()}.{p.GetNumber()}")
print("GND pads fanned out:", done, "| no room for a via beside:", len(failed), " ".join(sorted(failed)))
# 3. E28 stitching ring, 0.8 mm outside its courtyard, every 1.6 mm
u9 = b.FindFootprintByReference("U9")
fab = [q for s in u9.GraphicalItems() if s.GetLayer() == P.F_Fab and isinstance(s, P.PCB_SHAPE) for q in (s.GetStart(), s.GetEnd())]
x0, y0 = min(T(q.x) for q in fab) - 1.1, min(T(q.y) for q in fab) - 1.1
x1, y1 = max(T(q.x) for q in fab) + 1.1, max(T(q.y) for q in fab) + 1.1
ring = 0
per = 2 * ((x1 - x0) + (y1 - y0)); n = int(per / 1.6)
for i in range(n):
    s = per * i / n
    if s < x1 - x0: x, y = x0 + s, y0
    elif s < (x1 - x0) + (y1 - y0): x, y = x1, y0 + s - (x1 - x0)
    elif s < 2 * (x1 - x0) + (y1 - y0): x, y = x1 - (s - (x1 - x0) - (y1 - y0)), y1
    else: x, y = x0, y1 - (s - 2 * (x1 - x0) - (y1 - y0))
    if via_ok(x, y):
        add_via(x, y); ring += 1
print("E28 stitching vias:", ring, "of", n, "ring spots")
b.BuildConnectivity()
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
print("vias total:", len(vias))
