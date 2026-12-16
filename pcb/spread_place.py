"""Spread placement into a bigger outline (rev H growth: stem +1 mm each side, wings +1 mm outward, top +3 mm).
Movable parts (not 'fixed' in placement.csv, no mounting holes):
  stem  (|x - 148.5| < OLD_STEM_HW, y < BAR_Y): x scaled about the centre line by NEW/OLD stem half width;
        moved up the full DY if above the MCU (owner: open space round the MCU); x scaled for the wider stem
  wings (everything else): moved outward by up to DX, in proportion to the distance past the stem edge
Fixed top-edge parts (J5, J16, U9) move by DY with the edge (cad/layout.py already has them there).
Board closed in KiCad; all tracks/vias must already be removed (positions change).
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/spread_place.py
"""
import csv, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
CX = 148.5
OLD_STEM_HW, NEW_STEM_HW = 31.5, 32.5
DX, DY = 1.0, 3.0
BAR_Y = 60 + 56.9                       # gimbal bar top in KiCad y
WING_SPAN = 45.0                        # stem edge -> outer wing tip, for the outward ramp
TOP_EDGE_FIXED = {"J5", "J16", "U9"}
T, mm = P.ToMM, P.FromMM

fixed = {r["ref"] for r in csv.DictReader(open(os.path.join(HERE, "placement.csv"))) if r["position"] == "fixed"}
b = P.LoadBoard(PCB)
assert not any(True for _ in b.GetTracks()), "remove tracks and vias first"
ys = [T(d.GetStart().y) for d in b.GetDrawings() if d.GetLayer() == P.Edge_Cuts] + \
     [T(d.GetEnd().y) for d in b.GetDrawings() if d.GetLayer() == P.Edge_Cuts]
OLD_TOP = min(ys)
u6 = b.FindFootprintByReference("U6")
MCU_TOP = min(T(p.GetBoundingBox().GetTop()) for p in u6.Pads()) - 0.3
moved = 0
for f in b.GetFootprints():
    r = f.GetReference()
    if r.startswith("H"):
        continue
    x, y = T(f.GetPosition().x), T(f.GetPosition().y)
    if r in TOP_EDGE_FIXED:
        nx, ny = x, y - DY
    elif r in fixed:
        continue
    elif abs(x - CX) < OLD_STEM_HW and y < BAR_Y:
        nx = CX + (x - CX) * NEW_STEM_HW / OLD_STEM_HW
        ny = y - DY if y < MCU_TOP else y           # everything above the MCU moves up the full DY: opens a band over it
    else:
        past = abs(x - CX) - OLD_STEM_HW
        nx = x + (1 if x > CX else -1) * DX * max(0.0, min(1.0, past / WING_SPAN))
        ny = y
    if abs(nx - x) > 1e-4 or abs(ny - y) > 1e-4:
        lk = f.IsLocked(); f.SetLocked(False); f.SetPosition(P.VECTOR2I(mm(nx), mm(ny))); f.SetLocked(lk); moved += 1
# parts with a new planned spot in placement.csv (body centre = fab outline centre): microSD, ESP32
rows = {r["ref"]: r for r in csv.DictReader(open(os.path.join(HERE, "placement.csv")))}
for ref in ("J15", "U8"):
    f = b.FindFootprintByReference(ref); tx, ty = float(rows[ref]["kicad_x"]), float(rows[ref]["kicad_y"])
    xs, ys2 = [], []
    for s in f.GraphicalItems():
        if s.GetLayer() == P.F_Fab and isinstance(s, P.PCB_SHAPE):
            for q in (s.GetStart(), s.GetEnd()):
                xs.append(T(q.x)); ys2.append(T(q.y))
    dx, dy = tx - (min(xs) + max(xs)) / 2, ty - (min(ys2) + max(ys2)) / 2
    f.Move(P.VECTOR2I(mm(dx), mm(dy))); print(f"{ref} moved to its planned spot ({dx:+.2f}, {dy:+.2f})")
# new case screw H7 (bottom middle): copy of H1 and its keep-out zones
import json
holes = [h["kicad"] for h in json.load(open(os.path.join(HERE, "board_outline.json")))["holes"]]
have = {(round(T(f.GetPosition().x), 1), round(T(f.GetPosition().y), 1)) for f in b.GetFootprints() if f.GetReference().startswith("H")}
h1 = b.FindFootprintByReference("H1")
for hx, hy in holes:
    if (round(hx, 1), round(hy, 1)) in have:
        continue
    n = 1 + max(int(f.GetReference()[1:]) for f in b.GetFootprints() if f.GetReference()[1:].isdigit() and f.GetReference().startswith("H"))
    nf = h1.Duplicate(); nf.SetReference(f"H{n}"); d = P.VECTOR2I(mm(hx), mm(hy)) - h1.GetPosition(); nf.SetPosition(P.VECTOR2I(mm(hx), mm(hy))); b.Add(nf)
    for i in range(b.GetAreaCount()):
        z = b.GetArea(i)
        if z.GetZoneName().startswith("H1 "):
            nz = z.Duplicate(); nz.SetZoneName(z.GetZoneName().replace("H1 ", f"H{n} ")); nz.Move(d); b.Add(nz)
    print(f"new hole H{n} at ({hx}, {hy}) with H1's keep-outs")
P.SaveBoard(PCB, b)
print(f"old top edge y {OLD_TOP:.2f}; parts moved: {moved}")
