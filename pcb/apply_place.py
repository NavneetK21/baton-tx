"""Phase 3: apply pcb/placement_plan.json to kicad/baton_main.kicad_pcb and write the placement report.

Run with KiCad's bundled Python:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/apply_place.py
Back-side parts are flipped left/right (KiCad's default) and then moved so their body centre lands on the target.
Fixed parts are checked afterwards: body centre from the F.Fab/B.Fab outline (pots: the shaft circle).
"""
import csv, json, math, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
plan = json.load(open(os.path.join(HERE, "placement_plan.json")))
mm, T = P.FromMM, P.ToMM
V = lambda x, y: P.VECTOR2I(mm(x), mm(y))
b = P.LoadBoard(PCB)
FAB = (P.F_Fab, P.B_Fab)


def fab_points(fp):
    pts, circles = [], []
    for s in fp.GraphicalItems():
        if s.GetLayer() not in FAB or not isinstance(s, P.PCB_SHAPE):
            continue
        st = s.GetShape()
        if st == P.SHAPE_T_CIRCLE:
            c, r = s.GetCenter(), s.GetRadius()
            circles.append((T(c.x), T(c.y), T(r)))
            pts += [(T(c.x - r), T(c.y - r)), (T(c.x + r), T(c.y + r))]
        elif st == P.SHAPE_T_POLY:
            ol = s.GetPolyShape().Outline(0)
            pts += [(T(ol.CPoint(i).x), T(ol.CPoint(i).y)) for i in range(ol.PointCount())]
        else:
            pts += [(T(s.GetStart().x), T(s.GetStart().y)), (T(s.GetEnd().x), T(s.GetEnd().y))]
            if st == P.SHAPE_T_ARC:
                m = s.GetArcMid(); pts.append((T(m.x), T(m.y)))
    return pts, circles


def body_centre(fp):
    pts, circles = fab_points(fp)
    if fp.GetFPID().GetLibItemName().wx_str().endswith("RK09K_Single_Vertical"):
        shaft = [c for c in circles if abs(c[2] - 3.0) < 0.05]
        if shaft:
            return shaft[0][0], shaft[0][1]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


rows = []
for ref, p in plan["plan"].items():
    fp = b.FindFootprintByReference(ref)
    if fp.IsFlipped():
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(0)
    fp.SetPosition(V(p["x"], p["y"]))
    fp.SetOrientationDegrees(p["rot"])
    if p["side"] == "B":
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    if p["target"]:
        for _ in range(2):                              # centre the body exactly on the target
            cx, cy = body_centre(fp)
            fp.Move(V(p["target"][0] - cx, p["target"][1] - cy))
    if p["kind"] == "fixed":
        fp.SetLocked(True)

# ------------------------------------------------------------------ report
placement = {r["ref"]: r for r in csv.DictReader(open(os.path.join(HERE, "placement.csv")))}
out = ["ref,side,position,planned_x,planned_y,actual_x,actual_y,error_mm,rotation,note"]
worst = 0.0
for ref, r in placement.items():
    fp = b.FindFootprintByReference(ref) if "," not in ref else None
    if fp is None:
        continue
    cx, cy = body_centre(fp)
    px, py = float(r["kicad_x"]), float(r["kicad_y"])
    err = math.hypot(cx - px, cy - py)
    if r["position"] == "fixed":
        worst = max(worst, err)
    side = "B" if fp.IsFlipped() else "F"
    out.append(f'{ref},{side},{r["position"]},{px},{py},{cx:.3f},{cy:.3f},{err:.3f},{fp.GetOrientationDegrees():.0f},"{r["note"]}"')
open(os.path.join(HERE, "placement_report.csv"), "w").write("\n".join(out) + "\n")

back = sorted(fp.GetReference() for fp in b.GetFootprints() if fp.IsFlipped())
P.SaveBoard(PCB, b)
print("fixed parts: worst body-centre error %.3f mm" % worst)
print("on the back:", back)
