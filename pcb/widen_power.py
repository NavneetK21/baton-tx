"""Widen autorouted power tracks (they were routed narrow so they could reach small pads): each unlocked track
segment of a Power-class net is set to the widest of WIDTHS that still keeps CLR to every other-net pad, track and
via on its layer, and EDGE to the board edge. Narrow necks stay only where they are needed.
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/widen_power.py
Board closed in KiCad.
"""
import json, math, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
T, mm = P.ToMM, P.FromMM
WIDTHS = (0.8, 0.6, 0.5)
CLR, EDGE = 0.16, 0.32
POWER = {"VBAT", "BAT_MID", "BAT_N", "BAT_NEG", "VEXT", "VEXT_IN", "VSYS", "VSYS_SW", "VBUS_C", "VBUS_D", "CHG_LX", "CHG_VSYS",
         "BUCK1_SW", "BUCK2_SW"}
base = lambda n: n.split("/")[-1]

b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
OUT = mech["outline_kicad"]; OUT = OUT[:-1] if OUT[0] == OUT[-1] else OUT
CUTS = [c[:-1] if c[0] == c[-1] else c for c in mech.get("cutouts_kicad", [])]


def seg_seg(a, b_, c, d):
    def pt_seg(p, s, e):
        dx, dy = e[0] - s[0], e[1] - s[1]; L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((p[0] - s[0]) * dx + (p[1] - s[1]) * dy) / L))
        return math.hypot(p[0] - s[0] - t * dx, p[1] - s[1] - t * dy)
    def inter(p1, p2, p3, p4):
        def o(a, b_, c): return (b_[0] - a[0]) * (c[1] - a[1]) - (b_[1] - a[1]) * (c[0] - a[0])
        return o(p1, p2, p3) * o(p1, p2, p4) < 0 and o(p3, p4, p1) * o(p3, p4, p2) < 0
    if inter(a, b_, c, d):
        return 0.0
    return min(pt_seg(a, c, d), pt_seg(b_, c, d), pt_seg(c, a, b_), pt_seg(d, a, b_))


def seg_rect(a, b_, r):
    if r[0] <= a[0] <= r[2] and r[1] <= a[1] <= r[3]:
        return 0.0
    edges = [((r[0], r[1]), (r[2], r[1])), ((r[2], r[1]), (r[2], r[3])), ((r[2], r[3]), (r[0], r[3])), ((r[0], r[3]), (r[0], r[1]))]
    return min(seg_seg(a, b_, e1, e2) for e1, e2 in edges)


obst = []          # (net, layer set, kind, geometry, half-width[, key])
def key(t): return (t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
for p in b.GetPads():
    bb = p.GetBoundingBox()
    lay = {L for L in (P.F_Cu, P.B_Cu) if p.IsOnLayer(L)}
    obst.append((p.GetNetCode(), lay, "rect", (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())), 0))
for t in b.GetTracks():
    if t.Type() == P.PCB_VIA_T:
        x, y = T(t.GetPosition().x), T(t.GetPosition().y)
        obst.append((t.GetNetCode(), {P.F_Cu, P.B_Cu}, "seg", ((x, y), (x, y)), T(t.GetWidth(P.F_Cu)) / 2))
    else:
        obst.append((t.GetNetCode(), {t.GetLayer()}, "seg", ((T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))),
                     T(t.GetWidth()) / 2, key(t)))


def ok(t, w):
    a = (T(t.GetStart().x), T(t.GetStart().y)); c = (T(t.GetEnd().x), T(t.GetEnd().y))
    for (i, j) in [(r[k], r[(k + 1) % len(r)]) for r in [OUT] + CUTS for k in range(len(r))]:
        if seg_seg(a, c, i, j) < w / 2 + EDGE:
            return False
    lo = (min(a[0], c[0]) - 2, min(a[1], c[1]) - 2, max(a[0], c[0]) + 2, max(a[1], c[1]) + 2)
    for o in obst:
        if o[0] == t.GetNetCode() or t.GetLayer() not in o[1]:
            continue
        if o[2] == "rect":
            r = o[3]
            if r[2] < lo[0] or r[0] > lo[2] or r[3] < lo[1] or r[1] > lo[3]:
                continue
            if seg_rect(a, c, r) < w / 2 + CLR:
                return False
        else:
            (p1, p2) = o[3]
            if max(p1[0], p2[0]) < lo[0] or min(p1[0], p2[0]) > lo[2] or max(p1[1], p2[1]) < lo[1] or min(p1[1], p2[1]) > lo[3]:
                continue
            if seg_seg(a, c, p1, p2) < w / 2 + o[4] + CLR:
                return False
    return True


changed, kept = 0, 0
segs = [t for t in b.GetTracks() if t.Type() != P.PCB_VIA_T and not t.IsLocked() and base(t.GetNetname()) in POWER]
segs.sort(key=lambda t: -t.GetLength())          # long runs first
for t in segs:
    w0 = T(t.GetWidth())
    for w in WIDTHS:
        if w <= w0:
            break
        if ok(t, w):
            t.SetWidth(mm(w)); changed += 1
            k = key(t)                           # its obstacle entry grows too (matched by geometry, not wrapper identity)
            for i, o in enumerate(obst):
                if len(o) > 5 and o[5] == k:
                    obst[i] = o[:4] + (w / 2, k)
            break
    else:
        kept += 1
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
w = [round(T(t.GetWidth()), 2) for t in segs]
from collections import Counter
print("power segments:", len(segs), "| widened:", changed, "| width mix:", dict(sorted(Counter(w).items())))
