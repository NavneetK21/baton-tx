"""Rotate parts in place (0/90/180/270) where that reduces ratsnest crossings. Positions never change.

Ratsnest = a minimum spanning tree per net over its pads (GND left out: it goes to the planes). Score = number of
crossings between ratsnest segments of different nets, tie-break total ratsnest length. A rotation is kept only if it
lowers the crossings and the part's courtyard stays clear of every other courtyard, the board edge (0.5 mm), the hole,
antenna and card-path keep-outs, and (tall inductors) the OLED area.

Skipped: locked (case-fixed) parts and parts whose direction matters (connectors, MCU, modules, microSD). Both sides.
Run with KiCad's Python, board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/rotate_opt.py
"""
import json, math, os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
sys.path.insert(0, HERE)
import fpgeom

T = P.ToMM
SKIP_PREFIX = ("J", "SW", "RV", "EN", "H", "TP")
SKIP = {"U6", "U8", "U9", "D5", "D6", "D7"}
TALL = {"L1", "L2", "L3"}
OLED = (127.0, 105.25, 170.0, 142.75)

b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
ANT = None                                         # the ESP32 antenna keep-out, from the board itself (current position)
for _f in b.GetFootprints():
    for _z in _f.Zones():
        if _z.GetIsRuleArea():
            _bb = _z.GetBoundingBox(); ANT = [T(_bb.GetLeft()), T(_bb.GetTop()), T(_bb.GetRight()), T(_bb.GetBottom())]
OUT = mech["outline_kicad"]
CUTS = [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]
EDGES = [(r[i], r[(i + 1) % len(r)]) for r in [OUT] + CUTS for i in range(len(r))]


def inside_poly(x, y, poly):
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_dist_pt(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def box_ok_board(bx):
    x0, y0, x1, y1 = bx
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        if not (inside_poly(x, y, OUT) and not any(inside_poly(x, y, cc) for cc in CUTS)):
            return False
        if min(seg_dist_pt(x, y, *OUT[i], *OUT[(i + 1) % len(OUT)]) for i in range(len(OUT))) < 0.5:
            return False
    for h in mech["holes"]:
        hx, hy = h["kicad"]; r = h.get("keepout_d_front", 4.6) / 2
        if x0 - r < hx < x1 + r and y0 - r < hy < y1 + r:
            nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
            if math.hypot(nx - hx, ny - hy) < r:
                return False
    if ANT and not (x1 < ANT[0] or x0 > ANT[2] or y1 < ANT[1] or y0 > ANT[3]):
        return False
    return True


def rot(x, y, d):
    a = math.radians(d); return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def crt_box(fp, deg):                              # KiCad's own outline at that rotation (right for either side)
    d0 = fp.GetOrientationDegrees(); fp.SetOrientationDegrees(deg)
    bb = fp.GetBoundingBox(False); fp.SetOrientationDegrees(d0)
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))


def overlap(a, c):
    return not (a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1])


fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
front = [r for r, fp in fps.items()]                 # both sides; overlaps are checked per side
boxes = {}
for r in front:
    try:
        boxes[r] = crt_box(fps[r], fps[r].GetOrientationDegrees())
    except Exception:
        pass


def pads_by_net():
    d = {}
    for r, fp in fps.items():
        for p in fp.Pads():
            n = p.GetNetname()
            if n and n not in ("GND", "+3V3", "+3V3_RF") and not n.startswith("unconnected"):
                q = p.GetPosition(); d.setdefault(n, []).append((T(q.x), T(q.y), r))
    return d


def mst(pts):
    if len(pts) < 2:
        return []
    inn, edges = {0}, []
    best = {i: (math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]), 0) for i in range(1, len(pts))}
    while best:
        i = min(best, key=lambda k: best[k][0]); d, j = best.pop(i); inn.add(i)
        edges.append((pts[j][0], pts[j][1], pts[i][0], pts[i][1]))
        for k in best:
            dk = math.hypot(pts[k][0] - pts[i][0], pts[k][1] - pts[i][1])
            if dk < best[k][0]:
                best[k] = (dk, i)
    return edges


def cross(e, f):
    (ax, ay, bx, by), (cx, cy, dx, dy) = e, f
    if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx) or max(ay, by) < min(cy, dy) or max(cy, dy) < min(ay, by):
        return False
    def o(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    d1, d2 = o(ax, ay, bx, by, cx, cy), o(ax, ay, bx, by, dx, dy)
    d3, d4 = o(cx, cy, dx, dy, ax, ay), o(cx, cy, dx, dy, bx, by)
    return d1 * d2 < -1e-9 and d3 * d4 < -1e-9


def all_edges():
    return {n: mst(p) for n, p in pads_by_net().items()}


def crossings_of(nets_sel, E):
    c = 0
    for n in nets_sel:
        for e in E.get(n, []):
            for m, fl in E.items():
                if m == n:
                    continue
                for f in fl:
                    if cross(e, f):
                        c += 1
    return c


def total_cross(E):
    keys = list(E); c = 0
    for i, n in enumerate(keys):
        for m in keys[i + 1:]:
            for e in E[n]:
                for f in E[m]:
                    if cross(e, f):
                        c += 1
    return c


E = all_edges()
start = total_cross(E)
print("ratsnest crossings before:", start)
changed = []
for sweep in range(2):
    for r in sorted(front):
        fp = fps[r]
        if r in SKIP or r.startswith(SKIP_PREFIX) or fp.IsLocked() or r not in boxes:
            continue
        nets = {p.GetNetname() for p in fp.Pads()} - {"GND", "", "+3V3", "+3V3_RF"}
        nets = {n for n in nets if not n.startswith("unconnected")}
        if not nets:
            continue
        deg0 = fp.GetOrientationDegrees()
        base = crossings_of(nets, E)
        base_len = sum(math.hypot(e[2] - e[0], e[3] - e[1]) for n in nets for e in E.get(n, []))
        best = (base, base_len, deg0)
        for k in (90, 180, 270):
            d = (deg0 + k) % 360
            bx = crt_box(fp, d)
            if not box_ok_board(bx) or any(overlap(bx, boxes[o]) for o in boxes if o != r and fps[o].IsFlipped() == fp.IsFlipped()):
                continue
            if r in TALL and overlap(bx, OLED):
                continue
            fp.SetOrientationDegrees(d)
            pts = pads_by_net()
            E2 = dict(E); E2.update({n: mst(pts.get(n, [])) for n in nets})
            c = crossings_of(nets, E2)
            ln = sum(math.hypot(e[2] - e[0], e[3] - e[1]) for n in nets for e in E2.get(n, []))
            if (c, ln) < (best[0], best[1] - 0.3):
                best = (c, ln, d)
            fp.SetOrientationDegrees(deg0)
        if best[2] != deg0:
            fp.SetOrientationDegrees(best[2])
            boxes[r] = crt_box(fp, best[2])
            pts = pads_by_net(); E.update({n: mst(pts.get(n, [])) for n in nets})
            changed.append((r, deg0, best[2]))
end = total_cross(E)
P.SaveBoard(PCB, b)
print("ratsnest crossings after:", end, f"({start - end} fewer)")
print("rotated:", len(changed), [f"{r} {a:.0f}->{d:.0f}" for r, a, d in changed])
