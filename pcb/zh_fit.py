"""Find a JST ZH (B?B-ZR, vertical, board back) position for J8-J13 inside each one's old XH envelope.
Pins pierce the board, so on the FRONT they must clear every front pad (0.25 mm) and every front body
(courtyard) -- tact bodies sit flat on the board. On the BACK the body must clear J1's courtyard and the other
sockets, and stay inside the board (0.3 mm) and out of the screw-boss keep-outs."""
import csv, json, math, sys, os
import shapely.geometry as sg
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist, fpgeom
HERE = os.path.dirname(os.path.abspath(__file__))
comps, _ = netlist.read(os.path.join(HERE, "..", "kicad", "net.net")); C = {c["ref"]: c for c in comps}
plan = json.load(open(os.path.join(HERE, "placement_plan.json")))["plan"]
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
BOARD = sg.Polygon(mech["outline_kicad"]).buffer(0)
rows = {r["ref"]: r for r in csv.DictReader(open(os.path.join(HERE, "placement.csv")))}


def rot(x, y, d):
    a = math.radians(d); return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def rect(cx, cy, w, h):
    return sg.box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


front_pads, front_bodies, back_legs = [], [], []
for r, p in plan.items():
    if p["side"] != "F":
        continue
    g = fpgeom.geom(C[r]["footprint"])
    for q in g["pads"]:
        x, y = rot(q["x"], q["y"], p["rot"]); w, h = (q["w"], q["h"]) if p["rot"] % 180 == 0 else (q["h"], q["w"])
        front_pads.append(rect(p["x"] + x, p["y"] + y, w, h))
        if q["kind"] == "thru_hole":                     # leads and fillets come through to the back
            back_legs.append(rect(p["x"] + x, p["y"] + y, w, h).buffer(0.5))
    c = g["crtyd"]; pts = [rot(x, y, p["rot"]) for x, y in ((c[0], c[1]), (c[2], c[3]))]
    front_bodies.append(sg.box(p["x"] + min(q[0] for q in pts), p["y"] + min(q[1] for q in pts), p["x"] + max(q[0] for q in pts), p["y"] + max(q[1] for q in pts)))
PADS, BODIES, LEGS = unary_union(front_pads), unary_union(front_bodies), unary_union(back_legs)
J1 = rect(148.5, 104.5, 40.5, 78.5)
BOSS = unary_union([sg.Point(*h["kicad"]).buffer(h["keepout_d_back"] / 2) for h in mech["holes"] if "keepout_d_back" in h])
INNER = BOARD.buffer(-0.3)

result, placed_back = {}, []
for ref in ("J8", "J9", "J10", "J11", "J12", "J13"):
    n = 3 if ref in ("J8", "J11") else 2
    fp = f"Connector_JST:JST_ZH_B{n}B-ZR_1x0{n}_P1.50mm_Vertical"
    g = fpgeom.geom(fp)
    r = rows[ref]; ex, ey, ew, eh = (float(r[k]) for k in ("kicad_x", "kicad_y", "body_w", "body_h"))
    env = rect(ex, ey, ew + 0.01, eh + 0.01)
    fab = g["fab"]; bl = ((fab[0] + fab[2]) / 2, (fab[1] + fab[3]) / 2); bw, bh = fab[2] - fab[0], fab[3] - fab[1]
    best = None
    strip = sg.box(117.5, 62.0, 128.5, 117.0) if ex < 148.5 else sg.box(168.5, 62.0, 179.5, 117.0)
    for area, step, span in ((env, 0.05, 40), (strip, 0.25, 110)):
      if best is not None:
          break
      for d in (0, 90, 180, 270):
        w, h = (bw, bh) if d % 180 == 0 else (bh, bw)
        for i in range(-span, span + 1):
            for j in range(-span, span + 1):
                cx, cy = ex + i * step, ey + j * step
                body = rect(cx, cy, w, h)
                if not area.contains(body) or not INNER.contains(body) or body.intersects(BOSS) or body.intersects(J1) or body.intersects(LEGS):
                    continue
                if any(body.intersects(o) for o in placed_back):
                    continue
                # back-side parts are mirrored left/right: local x -> -x, then rotated
                ok = True; pins = []
                for q in g["pads"]:
                    lx, ly = -(q["x"] - bl[0]), q["y"] - bl[1]
                    px, py = rot(lx, ly, d); pw, ph = (q["w"], q["h"]) if d % 180 == 0 else (q["h"], q["w"])
                    pin = rect(cx + px, cy + py, pw, ph)
                    if pin.buffer(0.25).intersects(PADS) or pin.buffer(0.1).intersects(BODIES) or not INNER.contains(pin):
                        ok = False; break
                    pins.append(pin)
                if ok:
                    dist = math.hypot(cx - ex, cy - ey)
                    if best is None or dist < best[0]:
                        best = (dist, cx, cy, d, w, h)
    if best is None:
        result[ref] = None; print(ref, "NO FIT inside the old XH envelope"); continue
    dist, cx, cy, d, w, h = best
    placed_back.append(rect(cx, cy, w, h).buffer(0.2))
    result[ref] = dict(footprint=fp, x=round(cx, 3), y=round(cy, 3), rot=d, body_w=round(w, 2), body_h=round(h, 2), moved=round(dist, 3))
    print(f"{ref}: body centre ({cx:.2f}, {cy:.2f}) rot {d}, body {w:.2f} x {h:.2f}, moved {dist:.2f} mm from the XH centre ({ex}, {ey})")
json.dump(result, open(os.path.join(HERE, "zh_fit.json"), "w"), indent=1)
