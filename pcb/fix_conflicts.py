"""Relocate SMD parts (either side) that break board rules the courtyard nudge does not see: too close to the board
edge or an internal cut-out, or sitting on another part's through-hole pad. Nearest free spot on the same side,
rotation kept. Board closed in KiCad."""
import math, os, sys
import pcbnew as P
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "tidy_place.py"), encoding="utf-8").read().replace("os.path.dirname(os.path.abspath(__file__))", repr(HERE))
exec(src[:src.index("# 1. fixed moves")])
STAY_PREFIX = ("J", "SW", "RV", "H", "EN")
def ovg(a, c, g=0.0):
    return not (a[2] + g <= c[0] or c[2] + g <= a[0] or a[3] + g <= c[1] or c[3] + g <= a[1])
tht = []
for f in fps.values():
    for p in f.Pads():
        if p.GetAttribute() in (P.PAD_ATTRIB_PTH, P.PAD_ATTRIB_NPTH):
            bb = p.GetBoundingBox(); tht.append((f.GetReference(), (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))))
def pad_box(f, x, y):
    o = f.GetPosition(); dx, dy = x - T(o.x), y - T(o.y); out = []
    for p in f.Pads():
        bb = p.GetBoundingBox(); out.append((T(bb.GetLeft()) + dx, T(bb.GetTop()) + dy, T(bb.GetRight()) + dx, T(bb.GetBottom()) + dy))
    return out
def bad(f, x, y):
    bx = box_of(f, x, y, 0.05)
    if not board_ok(bx, 0.35):
        return True
    for pb in pad_box(f, x, y):
        if any(r != f.GetReference() and ovg(pb, tb, 0.2) for r, tb in tht):
            return True
    return any(o is not f and o.IsFlipped() == f.IsFlipped() and o.GetReference() != "J1" and ovg(bx, box_of(o)) for o in fps.values())
moved = []
for f in list(fps.values()):
    r = f.GetReference()
    if r.startswith(STAY_PREFIX) or r in FIXED or any(p.GetAttribute() == P.PAD_ATTRIB_PTH for p in f.Pads()):
        continue
    o = f.GetPosition(); ox, oy = T(o.x), T(o.y)
    if not bad(f, ox, oy):
        continue
    done = False; rr = 0.2
    while rr < 8 and not done:
        n = max(8, int(2 * math.pi * rr / 0.2))
        for k in range(n):
            x, y = ox + rr * math.cos(2 * math.pi * k / n), oy + rr * math.sin(2 * math.pi * k / n)
            if not bad(f, x, y):
                lk = f.IsLocked(); f.SetLocked(False); f.SetPosition(P.VECTOR2I(mm(x), mm(y))); f.SetLocked(lk)
                moved.append(f"{r} {rr:.1f} mm"); done = True; break
        rr += 0.2
    if not done:
        print("no spot for", r)
P.SaveBoard(PCB, b)
print("relocated:", moved or "none")
