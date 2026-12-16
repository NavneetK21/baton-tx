"""Put named parts into FREE space on the current board (keeps everything else where the owner placed it).

For each (ref, anchor, rotation): spiral out from the anchor until the courtyard (+0.25 mm) clears every other
courtyard on the same side -- and, for through-hole parts, on both sides -- plus the board edge and keep-outs.
Run with KiCad's Python, board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/place_new.py
"""
import json, math, os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
sys.path.insert(0, HERE)
import fpgeom

mm, T = P.FromMM, P.ToMM
JOBS = [("J6", (96.0, 121.5), 0), ("J18", None, 0),        # below the left gimbal cut-out, mouth down; J18 beside J6
        ("J7", (201.3, 121.5), 0), ("J19", None, 0),       # below the right gimbal cut-out
        ("D13", (160.0, 72.0), None)]                      # top-port charging diode, near J5
GROW = 0.25

b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
plan = json.load(open(os.path.join(HERE, "placement_plan.json")))
ANT = plan.get("antenna_keepout")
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


def seg_d(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def board_ok(bx):
    x0, y0, x1, y1 = bx
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        if not (inside_poly(x, y, OUT) and not any(inside_poly(x, y, cc) for cc in CUTS)) or min(seg_d(x, y, *a_, *c_) for a_, c_ in EDGES) < 0.5:
            return False
    for h in mech["holes"]:
        hx, hy = h["kicad"]; r = max(h.get("keepout_d_front", 4.6), h.get("keepout_d_back", 0)) / 2
        nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
        if math.hypot(nx - hx, ny - hy) < r:
            return False
    return not (ANT and not (x1 < ANT[0] or x0 > ANT[2] or y1 < ANT[1] or y0 > ANT[3]))


def rot(x, y, d):
    a = math.radians(d); return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def box_of(fp, ox, oy, deg, grow=0.0):
    c = fpgeom.geom(fp.GetFPID().GetUniStringLibId())["crtyd"]
    pts = [rot(-x if fp.IsFlipped() else x, y, deg if not fp.IsFlipped() else -deg)
           for x, y in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]))]
    return (ox + min(p[0] for p in pts) - grow, oy + min(p[1] for p in pts) - grow,
            ox + max(p[0] for p in pts) + grow, oy + max(p[1] for p in pts) + grow)


def ov(a, c):
    return not (a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1])


fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
moving = {r for r, _, _ in JOBS}
others = {}
for r, fp in fps.items():
    if r in moving or r.startswith("H"):
        continue
    o = fp.GetPosition()
    try:
        others[r] = (box_of(fp, T(o.x), T(o.y), fp.GetOrientationDegrees()), fp.IsFlipped(),
                     fpgeom.geom(fp.GetFPID().GetUniStringLibId())["tht"])
    except Exception:
        pass

last = None
for ref, anchor, deg in JOBS:
    fp = fps[ref]
    tht = fpgeom.geom(fp.GetFPID().GetUniStringLibId())["tht"]
    ax, ay = anchor if anchor else last
    rots = (deg,) if deg is not None else (0, 90, 180, 270)
    done = False
    r = 0.0
    while r < 40 and not done:
        n = max(1, int(2 * math.pi * r / 0.25))
        for k in range(n):
            x, y = ax + r * math.cos(2 * math.pi * k / n), ay + r * math.sin(2 * math.pi * k / n)
            for d in rots:
                bx = box_of(fp, x, y, d, GROW)
                if not board_ok(bx):
                    continue
                # same side always; through-hole parts (theirs or ours) collide on both sides
                if any(ov(bx, ob) for o, (ob, flip, otht) in others.items() if (not flip) or tht or otht):
                    continue
                fp.SetOrientationDegrees(d); fp.SetPosition(P.VECTOR2I(mm(x), mm(y)))
                others[ref] = (box_of(fp, x, y, d), False, tht)
                last = (x, y); done = True
                print(f"{ref}: ({x:.2f}, {y:.2f}) rot {d}  [{r:.1f} mm from the anchor]")
                break
            if done:
                break
        r += 0.25
    if not done:
        print(f"{ref}: no free spot within 40 mm of {ax, ay}")
P.SaveBoard(PCB, b)
