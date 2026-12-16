"""Tidy placement in place: fixed moves, then every small part whose courtyard overlaps another goes to the nearest
free spot (rotation kept), then silkscreen references are moved off pads and other parts (hidden if no room).
Owner placement of everything else is kept. Run with KiCad's Python, board closed in KiCad:
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/tidy_place.py
"""
import json, math, os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
sys.path.insert(0, HERE)
import fpgeom

mm, T = P.FromMM, P.ToMM
GROW = 0.1                                   # extra gap kept between courtyards when a part is moved
SMALL = ("R", "C", "D", "L", "FB", "Q", "TP", "Y", "U")
rows = [l.split(",") for l in open(os.path.join(HERE, "placement.csv")).read().splitlines()[1:]]
FIXED = {r[0] for r in rows if len(r) > 4 and r[3] == "fixed"}

# absolute moves (owner-approved intent): body centres in mm
MOVES = {"U9": ("x", 147.81), "D4": ("x", 153.969), "D1": ("x", 157.624), "RV1": ("y", 87.806), "RV2": ("y", 87.806),
         "J6": ("x", 76.4), "J18": ("x", 87.1), "J19": ("x", 209.9), "J7": ("x", 220.6)}
# parts that belong somewhere else: search for a free spot from this anchor (R11/C12 = VBAT divider, next to R12 / the ADC)
ANCHOR = {"R11": (156.1, 108.6), "C12": (156.1, 111.8)}
RADIUS = {"D1": 12.0}
TURN = {"D1"}                                # may be turned to fit
# courtyard touches that are deliberate (case-fixed pairs, LED under the light pipe, sockets under the gimbals)
ALLOW = {frozenset(p) for p in (("SW7", "SW8"), ("SW9", "SW10"), ("SW11", "SW12"), ("SW13", "SW14"), ("J9", "J10"),
                                ("J12", "J13"), ("SW1", "D7"), ("J18", "SW7"), ("J19", "SW14"))}

b = P.LoadBoard(PCB)
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
OUT = mech["outline_kicad"]
CUTS = [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]
EDGES = [(r[i], r[(i + 1) % len(r)]) for r in [OUT] + CUTS for i in range(len(r))]
plan = json.load(open(os.path.join(HERE, "placement_plan.json")))
ANT = plan.get("antenna_keepout")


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


def board_ok(bx, edge=0.3):
    x0, y0, x1, y1 = bx
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), ((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)):
        if not (inside_poly(x, y, OUT) and not any(inside_poly(x, y, cc) for cc in CUTS)) or min(seg_d(x, y, *a_, *c_) for a_, c_ in EDGES) < edge:
            return False
    for h in mech["holes"]:
        hx, hy = h["kicad"]; r = max(h.get("keepout_d_front", 4.6), h.get("keepout_d_back", 0)) / 2
        nx, ny = min(max(hx, x0), x1), min(max(hy, y0), y1)
        if math.hypot(nx - hx, ny - hy) < r:
            return False
    return not (ANT and not (x1 < ANT[0] or x0 > ANT[2] or y1 < ANT[1] or y0 > ANT[3]))


def rot(x, y, d):
    a = math.radians(d); return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


_G = {}


def g(fp):
    k = fp.GetFPID().GetUniStringLibId()
    if k not in _G:
        _G[k] = fpgeom.geom(k)
    return _G[k]


def box_of(fp, ox=None, oy=None, grow=0.0, key="crtyd"):
    o = fp.GetPosition(); ox = T(o.x) if ox is None else ox; oy = T(o.y) if oy is None else oy
    deg = fp.GetOrientationDegrees()
    c = g(fp)[key]
    pts = [rot(-x if fp.IsFlipped() else x, y, deg if not fp.IsFlipped() else -deg)
           for x, y in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]))]
    return (ox + min(p[0] for p in pts) - grow, oy + min(p[1] for p in pts) - grow,
            ox + max(p[0] for p in pts) + grow, oy + max(p[1] for p in pts) + grow)


def ov(a, c):
    return not (a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1])


def collide(fa, fb):
    """same side always; through-hole parts touch both sides (the battery holder J1 is a back body over clipped leads)."""
    if "J1" in (fa.GetReference(), fb.GetReference()):
        return False
    return fa.IsFlipped() == fb.IsFlipped()          # as KiCad's courtyard check: same side only


fps = {fp.GetReference(): fp for fp in b.GetFootprints() if not fp.GetReference().startswith("H")}

# 1. fixed moves (skipped with TIDY_NUDGE_ONLY=1: then only overlaps are nudged and labels placed)
if os.environ.get("TIDY_NUDGE_ONLY"):
    MOVES = {}; ANCHOR = {}; RADIUS = {}
for r, (k, v) in MOVES.items():
    fp = fps[r]; lock = fp.IsLocked(); fp.SetLocked(False); o = fp.GetPosition()
    x, y = T(o.x), T(o.y)
    x, y = {"x": (v, y), "y": (x, v)}[k]
    fp.SetPosition(P.VECTOR2I(mm(x), mm(y))); fp.SetLocked(lock)
    print(f"moved {r} to ({x:.3f}, {y:.3f})")


# 2. nudge small parts out of overlaps
BOX = {}


def cbox(fp):
    r = fp.GetReference()
    if r not in BOX:
        BOX[r] = box_of(fp)
    return BOX[r]


def overlaps(fp, bx=None):
    bx = bx or cbox(fp)
    return [o for o in fps.values() if o is not fp and frozenset((o.GetReference(), fp.GetReference())) not in ALLOW
            and collide(fp, o) and ov(bx, cbox(o))]


def movable(r):
    return r not in FIXED and r not in MOVES and r.rstrip("0123456789") in SMALL


for _ in range(3):
    pairs = set()
    for fp in fps.values():
        for o in overlaps(fp):
            pairs.add(frozenset((fp.GetReference(), o.GetReference())))
    if not pairs:
        break
    for pr in sorted(pairs, key=sorted):
        a, c = sorted(pr)
        cand = [r for r in (a, c) if movable(r)]
        if not cand:
            print("cannot move either of", a, c); continue
        r = min(cand, key=lambda q: (lambda bx: (bx[2] - bx[0]) * (bx[3] - bx[1]))(box_of(fps[q])))
        fp = fps[r]
        if not overlaps(fp):
            continue
        o = fp.GetPosition(); ax, ay = ANCHOR.get(r, (T(o.x), T(o.y))); done = False; rr = 0.0
        while rr < RADIUS.get(r, float(os.environ.get("TIDY_RADIUS", "3.0"))) and not done:
            n = max(1, int(2 * math.pi * rr / 0.05))
            for k in range(n):
                x, y = ax + rr * math.cos(2 * math.pi * k / n), ay + rr * math.sin(2 * math.pi * k / n)
                for d in ((fp.GetOrientationDegrees(),) + ((0, 90, 180, 270) if r in TURN else ())):
                  d0 = fp.GetOrientationDegrees(); fp.SetOrientationDegrees(d)
                  bx = box_of(fp, x, y, GROW)
                  if not overlaps(fp, bx) and board_ok(bx):
                    break
                  fp.SetOrientationDegrees(d0)
                else:
                    continue
                if True:
                    lock = fp.IsLocked(); fp.SetLocked(False)
                    fp.SetPosition(P.VECTOR2I(mm(round(x, 3)), mm(round(y, 3)))); fp.SetLocked(lock); BOX.pop(r, None)
                    print(f"nudged {r} {rr:.2f} mm to ({x:.3f}, {y:.3f}) (was on {a if r == c else c})")
                    done = True; break
            rr += 0.05 if rr < 2 else 0.1
        if not done:
            print("no free spot for", r)

left = sorted({tuple(sorted((fp.GetReference(), o.GetReference()))) for fp in fps.values() for o in overlaps(fp)})
print("courtyard overlaps left (not counting the deliberate ones):", left or "none")
P.SaveBoard(PCB, b)


# 3. silkscreen references: off pads, other text and other parts; hidden only if no spot is found
def tbox(t):
    bb = t.GetBoundingBox()
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))


pads = []
for fp in fps.values():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append((fp.GetReference(), p.IsOnLayer(P.F_Cu), p.IsOnLayer(P.B_Cu),
                     (T(bb.GetLeft()) - 0.15, T(bb.GetTop()) - 0.15, T(bb.GetRight()) + 0.15, T(bb.GetBottom()) + 0.15)))
texts = {r: fp.Reference() for r, fp in fps.items() if fp.Reference().IsVisible()
         and fp.Reference().GetLayer() in (P.F_SilkS, P.B_SilkS)}


def text_ok(r, t, bx):
    front = t.GetLayer() == P.F_SilkS
    if not board_ok(bx, 0.2):
        return False
    for pr, f, bk, pb in pads:
        if (f if front else bk) and ov(bx, pb):
            return False
    for o, ot in texts.items():
        if o != r and ot.GetLayer() == t.GetLayer() and ov(bx, tbox(ot)):
            return False
    for o, fp in fps.items():
        if o != r and fp.IsFlipped() == (not front) and o != "J1" and ov(bx, cbox(fp)):
            return False
    return True


for r, t in sorted(texts.items()):
    fp = fps[r]
    if text_ok(r, t, tbox(t)):
        continue
    c = cbox(fp); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    w, h = (lambda b: (b[2] - b[0], b[3] - b[1]))(tbox(t))
    cands = [(cx, c[1] - h / 2 - 0.15), (cx, c[3] + h / 2 + 0.15), (c[0] - w / 2 - 0.15, cy), (c[2] + w / 2 + 0.15, cy),
             (cx, cy)]
    for k in range(1, 12):
        s = 0.4 * k
        cands += [(cx + dx, cy0) for cy0 in (c[1] - h / 2 - 0.15, c[3] + h / 2 + 0.15) for dx in (-s, s)]
        cands += [(cx0, cy + dy) for cx0 in (c[0] - w / 2 - 0.15, c[2] + w / 2 + 0.15) for dy in (-s, s)]
    old = t.GetPosition(); done = False
    for x, y in cands:
        t.SetPosition(P.VECTOR2I(mm(x), mm(y)))
        if text_ok(r, t, tbox(t)):
            print(f"silk ref {r} moved to ({x:.2f}, {y:.2f})"); done = True; break
    if not done:
        t.SetPosition(old); t.SetVisible(False); print(f"silk ref {r} hidden (no clear spot; still on F.Fab)")
P.SaveBoard(PCB, b)
