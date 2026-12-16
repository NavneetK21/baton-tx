"""Move SMD groups that sit outside the battery compartment to the back side (flipped in place).
- the back is off-limits inside the battery holder J1's courtyard + MARGIN (owner: nothing on the battery compartment)
- parts that must face the front stay on top: connectors (J*), buttons (SW*), encoder, pots, LEDs under light pipes /
  windows (D5 D6 D7), the MCU, ESP32, E28, mounting holes
- groups: SMD parts sharing a signal net and within GROUP_MM of each other move together, and only if every member,
  flipped, clears the compartment, the back-side connectors' courtyards and every through-hole pad (by CLR)
Run with the board closed in KiCad. Prints what moved.
"""
import math, os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
T, mm = P.ToMM, P.FromMM
MARGIN, GROUP_MM, CLR = 1.0, 15.0, 0.25
STAY = {"U6", "U8", "U9", "D5", "D6", "D7", "EN1"}
PLANES = {"GND", "+3V3", "+3V3_RF", "+3V3A", "VSYS", "VBAT", ""}

b = P.LoadBoard(PCB)
fps = {f.GetReference(): f for f in b.GetFootprints()}
j1 = fps["J1"]
hb = j1.GetBoundingBox(False)
HOLD = (T(hb.GetLeft()) - MARGIN, T(hb.GetTop()) - MARGIN, T(hb.GetRight()) + MARGIN, T(hb.GetBottom()) + MARGIN)
print("battery compartment keep-out on the back: x %.1f..%.1f y %.1f..%.1f" % HOLD)


def box(f):
    bb = f.GetBoundingBox(False)
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))


def ov(a, c, g=0.0):
    return not (a[2] + g <= c[0] or c[2] + g <= a[0] or a[3] + g <= c[1] or c[3] + g <= a[1])


def smd_only(f):
    return all(p.GetAttribute() in (P.PAD_ATTRIB_SMD, P.PAD_ATTRIB_CONN) for p in f.Pads()) and len(list(f.Pads())) > 0


cand = [f for r, f in fps.items() if not f.IsFlipped() and smd_only(f) and r not in STAY
        and not r.startswith(("J", "SW", "RV", "H"))]
names = {f.GetReference() for f in cand}
# groups by shared signal nets within GROUP_MM
nets = {}
for f in cand:
    for p in f.Pads():
        n = p.GetNetname()
        if n not in PLANES and not n.startswith("unconnected"):
            nets.setdefault(n, set()).add(f.GetReference())
parent = {r: r for r in names}
def find(r):
    while parent[r] != r:
        parent[r] = parent[parent[r]]; r = parent[r]
    return r
for n, rs in nets.items():
    rs = sorted(rs)
    for i in range(len(rs)):
        for k in range(i + 1, len(rs)):
            a, c = fps[rs[i]], fps[rs[k]]
            if math.dist((T(a.GetPosition().x), T(a.GetPosition().y)), (T(c.GetPosition().x), T(c.GetPosition().y))) < GROUP_MM:
                parent[find(rs[i])] = find(rs[k])
groups = {}
for r in names:
    groups.setdefault(find(r), []).append(r)

# obstacles on the back: back parts' courtyards (connectors, holder) and every through-hole pad
back_boxes = [(r, box(f)) for r, f in fps.items() if f.IsFlipped() and r != "J1"]
tht = []
for f in fps.values():
    for p in f.Pads():
        if p.GetAttribute() in (P.PAD_ATTRIB_PTH, P.PAD_ATTRIB_NPTH):
            bb = p.GetBoundingBox(); tht.append((T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())))
placed_back = []
moved, kept = [], []
for g, members in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    ok = True; trial = []
    for r in members:
        f = fps[r]
        f.Flip(f.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        bx = box(f); trial.append((r, bx))
        if ov(bx, HOLD) or any(ov(bx, c, CLR) for _, c in back_boxes) or any(ov(bx, t, CLR) for t in tht) \
                or any(ov(bx, c, 0.1) for _, c in placed_back):
            ok = False
    if ok:
        placed_back += trial; moved += members
    else:
        for r in members:
            f = fps[r]; f.Flip(f.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        kept += members
P.SaveBoard(PCB, b)
print("moved to the back (%d parts, %d groups):" % (len(moved), sum(1 for g, m in groups.items() if set(m) <= set(moved))))
print("  " + " ".join(sorted(moved, key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0)))))
print("stayed on top (group touches the compartment or a pin):", len(kept))
