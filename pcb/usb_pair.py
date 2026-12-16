"""Route the USB D+/D- pair (J5 -> U7 -> MCU) as a coupled pair on F.Cu.
Stage 1 (KiCad Python, board closed): dumps obstacles and pin positions  -> pcb/route/usb_obst.json
Stage 2 (system Python, numpy + scipy): A* on a 0.1 mm grid for the pair centre line, clearance from a distance
         transform of all other-net F.Cu copper (pair half-span + CLR); offsets D+ / D- either side   -> usb_tracks.json
Stage 3 (KiCad Python): adds the tracks.
  python pcb/usb_pair.py          (runs all three)
"""
import json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
KPY = "C:/Program Files/KiCad/10.0/bin/python.exe"
OBST = os.path.join(HERE, "route", "usb_obst.json")
OUTJ = os.path.join(HERE, "route", "usb_tracks.json")
W, GAP, CLR, WL = 0.25, 0.20, 0.17, 0.20          # pair width, pair gap, clearance, width at the J5/U7 pads
HALF = (W + GAP) / 2                               # centre line -> each conductor centre

STAGE1 = r'''
import json, pcbnew as P
b = P.LoadBoard(r"%(pcb)s"); T = P.ToMM
DP, DM = "/MCU/USB_DP", "/MCU/USB_DM"
out = {"rects": [], "segs": [], "circles": [], "outline": [], "keep": [], "pins": {}}
for p in b.GetPads():
    n = p.GetNetname(); r = p.GetParentFootprint().GetReference()
    if n in (DP, DM):
        bb = p.GetBoundingBox()
        out["pins"][r + "." + p.GetNumber()] = [T(p.GetPosition().x), T(p.GetPosition().y), T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()), n]
        continue
    if p.IsOnLayer(P.F_Cu):
        bb = p.GetBoundingBox(); out["rects"].append([T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())])
for t in b.GetTracks():
    if t.GetNetname() in (DP, DM): continue
    if t.Type() == P.PCB_VIA_T:
        out["circles"].append([T(t.GetPosition().x), T(t.GetPosition().y), T(t.GetWidth(P.F_Cu)) / 2])
    elif t.GetLayer() == P.F_Cu:
        out["segs"].append([T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y), T(t.GetWidth()) / 2])
for d in b.GetDrawings():
    if d.GetLayer() == P.Edge_Cuts:
        out["outline"].append([T(d.GetStart().x), T(d.GetStart().y), T(d.GetEnd().x), T(d.GetEnd().y)])
for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]:
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.IsOnLayer(P.F_Cu):
        o = z.Outline().Outline(0); out["keep"].append([[T(o.CPoint(i).x), T(o.CPoint(i).y)] for i in range(o.PointCount())])
json.dump(out, open(r"%(obst)s", "w"))
print("pins:", sorted(out["pins"]))
'''

CLEAR = r'''
import pcbnew as P
f0 = r"%(pcb)s"; b = P.LoadBoard(f0)
old = [t for t in b.GetTracks() if t.GetNetname() in ("/MCU/USB_DP", "/MCU/USB_DM")]
for t in old: b.Remove(t)
P.SaveBoard(f0, b); print("old USB copper removed:", len(old))
'''

STAGE3 = r'''
import json, pcbnew as P
f0 = r"%(pcb)s"; b = P.LoadBoard(f0); mm = P.FromMM
d = json.load(open(r"%(outj)s"))
for net, segs in d["tracks"].items():
    ni = b.FindNet(net)
    for x1, y1, x2, y2, w, layer in segs:
        t = P.PCB_TRACK(b); t.SetStart(P.VECTOR2I(mm(x1), mm(y1))); t.SetEnd(P.VECTOR2I(mm(x2), mm(y2)))
        t.SetWidth(mm(w)); t.SetLayer(b.GetLayerID(layer)); t.SetNet(ni); t.SetLocked(True); b.Add(t)
for x, y, net in d["vias"]:
    v = P.PCB_VIA(b); v.SetPosition(P.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v)
P.ZONE_FILLER(b).Fill(b.Zones()); P.SaveBoard(f0, b)
print("USB tracks added:", {k: len(v) for k, v in d["tracks"].items()}, "vias:", len(d["vias"]))
'''


def stage2():
    import numpy as np
    from scipy.ndimage import distance_transform_edt
    import heapq
    o = json.load(open(OBST)); pins = o["pins"]
    DPn, DMn = "/MCU/USB_DP", "/MCU/USB_DM"
    def pin(ref, nets): return [(k, v) for k, v in pins.items() if k.startswith(ref + ".") and v[6] in nets]
    segs = {DPn: [], DMn: []}; vias = []
    def add(net, pts, w, layer="F.Cu"):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if abs(x1 - x2) + abs(y1 - y2) > 1e-6: segs[net].append([x1, y1, x2, y2, w, layer])
    # ---- J5 (pads in x order D+ D- D+ D-) straight above U7 (rows: D+ pins / VBUS-GND / D- pins)
    j = {k.split(".")[1]: v for k, v in pins.items() if k.startswith("J5.")}
    pb = max(j[p][5] for p in j); pt = min(j[p][3] for p in j)
    dpL, dpR = sorted([v for v in j.values() if v[6] == DPn], key=lambda v: v[0])
    dmL, dmR = sorted([v for v in j.values() if v[6] == DMn], key=lambda v: v[0])
    u = {k.split(".")[1]: v for k, v in pins.items() if k.startswith("U7.")}
    uDPl, uDPr = sorted([v for v in u.values() if v[6] == DPn], key=lambda v: v[0])
    uDMl, uDMr = sorted([v for v in u.values() if v[6] == DMn], key=lambda v: v[0])
    xmid = (uDPl[4] + uDPr[2]) / 2
    # D- : loop on the connector side tying its two pads, then one trace down between U7's pin columns to the D- row
    add(DMn, [(dmL[0], pt + 0.2), (dmL[0], pt - 0.55), (dmR[0], pt - 0.55), (dmR[0], pt + 0.2)], WL)
    add(DMn, [(dmL[0], pb - 0.2), (dmL[0], pb + 0.2), (xmid, pb + 0.2 + abs(xmid - dmL[0])), (xmid, uDMl[1])], WL)
    add(DMn, [(uDMl[0], uDMl[1]), (uDMr[0], uDMr[1])], WL)
    # D+ : each pad straight down into its U7 pin, the right one stepping clear of the D- trace
    xl = min(max(dpL[0], uDPl[2] + 0.15), uDPl[4] - 0.15)
    add(DPn, [(dpL[0], pb - 0.2), (dpL[0], pb + 0.2), (xl, uDPl[3] - 0.25), (xl, uDPl[1])], WL)
    xr = max(uDPr[2] + 0.15, xmid + WL + CLR + 0.02)
    add(DPn, [(dpR[0], pb - 0.2), (dpR[0], pb + 0.2), (xr, pb + 0.2 + (xr - dpR[0])), (xr, uDPr[1])], WL)
    # D+ pass-through pin <-> pin underneath on B.Cu (it would cross the D- trace on top)
    vL = (uDPl[2] - 0.55, uDPl[1]); vR = (uDPr[4] + 0.55, uDPr[1])
    vias.append(list(vL) + [DPn]); vias.append(list(vR) + [DPn])
    add(DPn, [(uDPl[0], uDPl[1]), vL], WL); add(DPn, [(uDPr[0], uDPr[1]), vR], WL)
    add(DPn, [vL, vR], WL, "B.Cu")
    dp_m, dm_m = uDPl, uDMl                            # the long run leaves from U7's MCU-side column
    # ---- long run: U7 MCU-side pins (face -x) -> MCU pins
    m = {k.split(".")[1]: v for k, v in pins.items() if k.startswith("U6.")}
    mdp = [v for v in m.values() if v[6] == DPn][0]; mdm = [v for v in m.values() if v[6] == DMn][0]
    cy_s = (dp_m[1] + dm_m[1]) / 2; S0 = (dp_m[2] - 0.6, cy_s); S = (dp_m[2] - 1.4, cy_s)   # leave U7 heading away from it
    # MCU pins: find which way they face (pad long axis and side of the package)
    horiz = (mdp[4] - mdp[2]) > (mdp[5] - mdp[3])
    if horiz:
        face = -1 if mdp[0] < 137 else 1
        ex = mdp[2] if face < 0 else mdp[4]
        up, dn = sorted([mdp, mdm], key=lambda v: v[1])
        G = (ex + face * 0.55, up[1] - 0.7); G2 = (G[0], G[1] - 1.2)     # above the pins; last 1.2 mm straight down beside the pin row
    else:
        face = -1 if mdp[1] < 118 else 1
        ey = mdp[3] if face < 0 else mdp[5]
        G = ((mdp[0] + mdm[0]) / 2, ey + face * 0.6); G2 = G
    # grid
    res = 0.1
    x0, y0 = min(S[0], G2[0]) - 18, min(S[1], G2[1]) - 18; x1, y1 = max(S[0], G2[0]) + 18, max(S[1], G2[1]) + 18
    nx, ny = int((x1 - x0) / res) + 1, int((y1 - y0) / res) + 1
    occ = np.zeros((ny, nx), bool)
    X = x0 + np.arange(nx) * res; Y = y0 + np.arange(ny) * res
    def mark_rect(r, grow=0.0):
        i0 = max(0, math.floor((r[0] - grow - x0) / res)); i1 = min(nx, math.floor((r[2] + grow - x0) / res) + 1)
        j0 = max(0, math.floor((r[1] - grow - y0) / res)); j1 = min(ny, math.floor((r[3] + grow - y0) / res) + 1)
        if i1 > i0 and j1 > j0:                        # obstacles outside the window are skipped (no negative slices)
            occ[j0:j1, i0:i1] = True
    for r in o["rects"]: mark_rect(r)
    for cx, cy, rr in o["circles"]: mark_rect([cx - rr, cy - rr, cx + rr, cy + rr])
    for k, v in pins.items():                          # the pair's own other pins still need clearance from the run
        if not k.startswith(("U6.",)): mark_rect(v[2:6])
    for xa, ya, xb, yb, hw in o["segs"]:
        n = max(2, int(math.hypot(xb - xa, yb - ya) / 0.05))
        for i in range(n + 1):
            x = xa + (xb - xa) * i / n; y = ya + (yb - ya) * i / n; mark_rect([x - hw, y - hw, x + hw, y + hw])
    dist = distance_transform_edt(~occ) * res
    # board outline (and rule-area keep-outs): distance to the edge segments
    from matplotlib.path import Path
    poly = []
    segs_o = o["outline"]
    # chain the outline into a polygon via the segment start points (they are drawn in order)
    poly = [tuple(p) for p in json.load(open(os.path.join(HERE, "board_outline.json")))["outline_kicad"]]   # ordered polygon
    gx, gy = np.meshgrid(X, Y)
    inside = Path(poly).contains_points(np.c_[gx.ravel(), gy.ravel()]).reshape(gx.shape)
    for cc in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", []):
        inside &= ~Path(cc).contains_points(np.c_[gx.ravel(), gy.ravel()]).reshape(gx.shape)
    edge_d = distance_transform_edt(inside) * res
    for kp in o["keep"]:
        kin = Path(kp).contains_points(np.c_[gx.ravel(), gy.ravel()]).reshape(gx.shape); dist[kin] = 0
    need = HALF + W / 2 + CLR + 0.10
    free = (dist >= need) & (edge_d >= HALF + W / 2 + 0.3 + 0.06)
    def cell(p): return (int(round((p[1] - y0) / res)), int(round((p[0] - x0) / res)))
    s, g = cell(S), cell(G2)
    R_END = int(4.0 / res)                             # within 4 mm of an end the pair may run single-file (break-out)
    single = W / 2 + CLR + 0.01
    for c in (s, g):
        sl = (slice(max(0, c[0] - R_END), c[0] + R_END + 1), slice(max(0, c[1] - R_END), c[1] + R_END + 1))
        free[sl] |= (dist[sl] >= single) & (edge_d[sl] >= W / 2 + 0.31)
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    def h(a): return math.hypot(a[0] - g[0], a[1] - g[1])
    d0 = 2 if S[0] < S0[0] else 3                     # first heading = S0 -> S
    start = (s, d0); best = {start: 0.0}; prev = {}; pq = [(h(s), 0.0, start)]
    found = None
    while pq:
        f, cst, (c, d) = heapq.heappop(pq)
        if c == g: found = (c, d); break
        if cst > best.get((c, d), 1e18): continue
        for k, (dy, dx) in enumerate(dirs):
            nc = (c[0] + dy, c[1] + dx)
            if not (0 <= nc[0] < ny and 0 <= nc[1] < nx) or not free[nc]: continue
            step = math.hypot(dy, dx)
            turn = 0.0 if d in (-1, k) else (0.6 if (dirs[d][0] * dy + dirs[d][1] * dx) > 0 else 3.0)
            ncst = cst + step + turn
            if ncst < best.get((nc, k), 1e18):
                best[(nc, k)] = ncst; prev[(nc, k)] = (c, d); heapq.heappush(pq, (ncst + h(nc), ncst, (nc, k)))
    if not found:
        try:
            import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(10, 12)); ax.imshow(free, origin="upper", extent=(x0, x0 + nx * res, y0 + ny * res, y0), cmap="gray")
            ax.plot([S[0], G2[0]], [S[1], G2[1]], "ro"); ax.set_title("free cells (white) for the pair centre line; red = ends")
            plt.savefig(os.path.join(HERE, "route", "usb_free.png"), dpi=80, bbox_inches="tight")
        except Exception as e:
            print("debug plot failed", e)
        print("NO PATH for the pair centre line; S", S, "free:", bool(free[s]), "G2", G2, "free:", bool(free[g]), "| free cells %.0f%%" % (100 * free.mean())); sys.exit(2)
    path = [found]
    while path[-1] in prev: path.append(prev[path[-1]])
    pts = [(x0 + c[1] * res, y0 + c[0] * res) for c, d in reversed(path)]
    # simplify: keep corners only
    simp = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b_, c = pts[i - 1], pts[i], pts[i + 1]
        if abs((b_[0] - a[0]) * (c[1] - b_[1]) - (b_[1] - a[1]) * (c[0] - b_[0])) > 1e-9: simp.append(b_)
    simp.append(pts[-1])
    cl = [S0, S] + simp[1:-1] + [G2, G]
    # offsets (miter); D+ side decided at the U7 end, checked at the MCU end
    def offset(poly, sgn):
        out = []
        for i, p in enumerate(poly):
            if i == 0: dx, dy = poly[1][0] - p[0], poly[1][1] - p[1]; n = (-dy, dx); L = math.hypot(*n); n = (n[0] / L, n[1] / L); out.append((p[0] + sgn * HALF * n[0], p[1] + sgn * HALF * n[1])); continue
            if i == len(poly) - 1: dx, dy = p[0] - poly[i - 1][0], p[1] - poly[i - 1][1]; n = (-dy, dx); L = math.hypot(*n); n = (n[0] / L, n[1] / L); out.append((p[0] + sgn * HALF * n[0], p[1] + sgn * HALF * n[1])); continue
            d1 = (p[0] - poly[i - 1][0], p[1] - poly[i - 1][1]); d2 = (poly[i + 1][0] - p[0], poly[i + 1][1] - p[1])
            l1 = math.hypot(*d1); l2 = math.hypot(*d2); n1 = (-d1[1] / l1, d1[0] / l1); n2 = (-d2[1] / l2, d2[0] / l2)
            m_ = (n1[0] + n2[0], n1[1] + n2[1]); lm = math.hypot(*m_); m_ = (m_[0] / lm, m_[1] / lm); k = HALF / max(0.3, (m_[0] * n1[0] + m_[1] * n1[1]))
            out.append((p[0] + sgn * k * m_[0], p[1] + sgn * k * m_[1]))
        return out
    A, B = offset(cl, 1), offset(cl, -1)
    dp_on_A = (A[0][1] < B[0][1]) == (dp_m[1] < dm_m[1])   # the conductor on the D+ pin's side of the start
    DPl, DMl = (A, B) if dp_on_A else (B, A)
    # MCU end: the conductor on the pin side takes the upper pin, the other the lower one; each drops to its pin's height
    pin_side = (lambda P_: P_[-1][0] * (-face)) if horiz else None
    near, far = (DPl, DMl) if (DPl[-1][0] - DMl[-1][0]) * (-face) > 0 else (DMl, DPl)
    near_net = DPn if near is DPl else DMn
    ok = near_net == up[6]
    print("centre line corners:", len(cl), "| length %.1f mm" % sum(math.dist(a, b_) for a, b_ in zip(cl, cl[1:])),
          "| pin-side conductor:", near_net.split("/")[-1], "| upper pin:", up[6].split("/")[-1], "| no cross-over needed:", ok)
    if not ok:
        print("pair would cross over at the MCU: not written"); sys.exit(3)
    def tail(Pl, pin): return Pl + [(Pl[-1][0], pin[1]), (pin[0], pin[1])]
    add(DPn, [(dp_m[0], dp_m[1]), (S0[0], dp_m[1])] + tail(DPl, mdp), W)      # straight out of the U7 pin, then turn
    add(DMn, [(dm_m[0], dm_m[1]), (S0[0], dm_m[1])] + tail(DMl, mdm), W)
    json.dump({"tracks": segs, "vias": vias}, open(OUTJ, "w"))
    print("segments:", {k: len(v) for k, v in segs.items()})


if __name__ == "__main__":
    pcb = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb").replace("\\", "/")
    if "--stage2" in sys.argv:
        stage2(); sys.exit()
    r = subprocess.run([KPY, "-c", STAGE1 % {"pcb": pcb, "obst": OBST.replace("\\", "/")}], capture_output=True, text=True)
    print([l for l in r.stdout.splitlines() if l.startswith("pins")][0] if "pins" in r.stdout else r.stderr[-800:])
    r = subprocess.run([sys.executable, __file__, "--stage2"], capture_output=True, text=True); print(r.stdout.strip() or r.stderr[-1500:])
    if r.returncode == 0 and "--dry" not in sys.argv:
        subprocess.run([KPY, "-c", CLEAR % {"pcb": pcb}], capture_output=True, text=True)
        r = subprocess.run([KPY, "-c", STAGE3 % {"pcb": pcb, "outj": OUTJ.replace("\\", "/")}], capture_output=True, text=True)
        print([l for l in r.stdout.splitlines() if "USB tracks" in l] or r.stderr[-800:])
