"""Plan: put decoupling / filter caps next to the pin they serve (nearest free spot, best rotation).
Reads the saved board, writes pcb/route/pin_caps_plan.json (ref, x, y, rotation); the board is not changed.
Run with KiCad's Python:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/pin_caps.py
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "tidy_place.py"), encoding="utf-8").read()
src = src.replace("os.path.dirname(os.path.abspath(__file__))", repr(HERE))
exec(src[:src.index("# 1. fixed moves")])               # board, helpers (box_of, overlaps, board_ok, ...)
BOX = {}


def cbox(fp):
    r = fp.GetReference()
    if r not in BOX:
        BOX[r] = box_of(fp)
    return BOX[r]


def overlaps(fp, bx):
    return [o for o in fps.values() if o is not fp and collide(fp, o) and ov(bx, cbox(o))]


def pin(ref, num):
    p = [q for q in fps[ref].Pads() if q.GetNumber() == num][0]
    return T(p.GetPosition().x), T(p.GetPosition().y)


def gnd_pins(ref):
    return [(T(q.GetPosition().x), T(q.GetPosition().y)) for q in fps[ref].Pads() if q.GetNetname() == "GND"]


# (cap, IC, pin it serves) -- in priority order
JOBS = [("C24", "U4", "3"), ("C16", "U4", "3"), ("C17", "U5", "3"),
        ("C22", "U6", "21"), ("C36", "U6", "22"), ("C21", "U6", "21"), ("C35", "U6", "22"),
        ("C30", "U6", "11"), ("C29", "U6", "28"), ("C32", "U6", "50"), ("C28", "U6", "75"), ("C34", "U6", "73"),
        ("C61", "U6", "100"),
        ("C42", "Y2", "1"), ("C43", "Y2", "2"),
        ("C12", "U6", "17"), ("C13", "U6", "18")]
if os.environ.get("PIN_CAPS_JOBS"):                  # e.g. '[["C54","U6","",[146,117,149.2,123]]]'
    JOBS = json.loads(os.environ["PIN_CAPS_JOBS"])
FORBID = {}
for j in JOBS:
    if len(j) > 3:
        FORBID[j[0]] = j[3]
JOBS = [tuple(j[:3]) for j in JOBS]
plan = []
for ref, ic, num in JOBS:
    if not num:                                            # serve the pin of the cap's own non-GND net
        nn = [q.GetNetname() for q in fps[ref].Pads() if q.GetNetname() != "GND"][0]
        num = [q.GetNumber() for q in fps[ic].Pads() if q.GetNetname() == nn][0]
    fp = fps[ref]
    tx, ty = pin(ic, num)
    net = [q for q in fps[ic].Pads() if q.GetNumber() == num][0].GetNetname()
    gp = gnd_pins(ic)
    lock = fp.IsLocked(); fp.SetLocked(False)
    d0, o0 = fp.GetOrientationDegrees(), fp.GetPosition()
    best = None; found_at = None; rr = 0.0
    while rr < 8.0:
        n = max(1, int(2 * math.pi * rr / 0.1))
        for k in range(n):
            x, y = tx + rr * math.cos(2 * math.pi * k / n), ty + rr * math.sin(2 * math.pi * k / n)
            for d in (0, 90, 180, 270):
                fp.SetOrientationDegrees(d); fp.SetPosition(P.VECTOR2I(mm(x), mm(y)))
                bx = box_of(fp, x, y, 0.1)
                if overlaps(fp, bx) or not board_ok(bx, 0.3):
                    continue
                if ref in FORBID and ov(bx, FORBID[ref]):
                    continue
                pads = {q.GetNetname(): (T(q.GetPosition().x), T(q.GetPosition().y)) for q in fp.Pads()}
                if net not in pads:
                    continue
                s = math.hypot(pads[net][0] - tx, pads[net][1] - ty)
                if "GND" in pads and gp and ic != "Y2":
                    s += 0.5 * min(math.hypot(pads["GND"][0] - a, pads["GND"][1] - c) for a, c in gp)
                if best is None or s < best[0]:
                    best = (s, x, y, d)
        if best and found_at is None:
            found_at = rr
        if found_at is not None and rr > found_at + 0.6:
            break
        rr += 0.1
    if best:
        s, x, y, d = best
        fp.SetOrientationDegrees(d); fp.SetPosition(P.VECTOR2I(mm(round(x, 3)), mm(round(y, 3))))
        BOX.pop(ref, None)
        was = (T(o0.x), T(o0.y))
        plan.append(dict(ref=ref, ic=ic, pin=num, net=net, x=round(x, 3), y=round(y, 3), rot=d,
                         was=[round(was[0], 3), round(was[1], 3), d0],
                         pad_to_pin=round(min(math.hypot(T(q.GetPosition().x) - tx, T(q.GetPosition().y) - ty)
                                              for q in fp.Pads() if q.GetNetname() == net), 2)))
        print(f"{ref}: ({was[0]:.2f}, {was[1]:.2f}) -> ({x:.2f}, {y:.2f}) rot {d}, {plan[-1]['pad_to_pin']} mm to {ic} pin {num} ({net})")
    else:
        fp.SetOrientationDegrees(d0); fp.SetPosition(o0)
        print(f"{ref}: no free spot within 8 mm of {ic} pin {num}")
    fp.SetLocked(lock)
json.dump(plan, open(os.path.join(HERE, "route", os.environ.get("PIN_CAPS_OUT", "pin_caps_plan.json")), "w"), indent=1)
