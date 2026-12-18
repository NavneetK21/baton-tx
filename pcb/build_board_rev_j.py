"""Build the rev J main board (kicad/baton_main.kicad_pcb) from the netlist, headless, with KiCad's pcbnew module.

  python3 pcb/build_board_rev_j.py            (KiCad 7 or later pcbnew; KiCad 10 upgrades the file when the owner saves it)
  With KiCad 7: python3 pcb/fp_downgrade.py kicad/baton.pretty /tmp/k7/baton.pretty, then BATON_PRETTY=/tmp/k7/baton.pretty

What it does
  * 4-layer board, JLC04161H-7628 stackup, fab rules (0.15/0.15 mm, 0.3 mm drill / 0.6 mm via), net classes in the .kicad_pro
  * Edge.Cuts from pcb/rev_j/board_in_case.json, case-screw and locating-pin NPTH holes (board-only footprints H1-H6)
  * rule areas: ESP32 antenna keep-out (all copper), screw/pin clearances, holder-peg clearance on the front
  * every footprint from kicad/net.net with its nets and schematic path (so KiCad's Update PCB from Schematic keeps the link)
  * case-fixed parts from pcb/rev_j/placement.csv, body centre on the point; the rest placed near their IC in the agreed zones
  * checks (through-board parts under the holder or its tabs, copper over the edge) -> pcb/rev_j/placement_check.txt

Placement of the free parts is a first pass for routing to start from: expect to move parts by hand.
"""
import csv, json, math, os, re, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
KIC = os.path.join(ROOT, "kicad")
PCB = os.path.join(KIC, "baton_main.kicad_pcb")
STOCK = os.environ.get("KICAD_FOOTPRINTS", "/usr/share/kicad/footprints")
BATON = os.environ.get("BATON_PRETTY", os.path.join(KIC, "baton.pretty"))
J = json.load(open(os.path.join(HERE, "rev_j", "board_in_case.json")))
mm, MM = pcbnew.FromMM, pcbnew.ToMM
V = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
K = lambda x, y: (148.5 + x, 60.0 - y)          # CAD -> KiCad


# ------------------------------------------------------------------ netlist (tiny s-expression reader)
def sexp(t):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', t)
    st = [[]]
    for x in tok:
        if x == "(":
            st.append([])
        elif x == ")":
            v = st.pop(); st[-1].append(v)
        else:
            st[-1].append(x[1:-1].replace('\\"', '"') if x.startswith('"') else x)
    return st[0][0]


def kids(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def one(node, name, default=None):
    k = kids(node, name)
    return k[0] if k else default


N = sexp(open(os.path.join(KIC, "net.net")).read())
COMPS = []
for c in kids(one(N, "components"), "comp"):
    sp = one(c, "sheetpath")
    COMPS.append(dict(ref=one(c, "ref")[1], value=one(c, "value")[1], fp=one(c, "footprint")[1],
                      path=one(sp, "tstamps")[1] + one(c, "tstamps")[1], sheet=one(sp, "names")[1],
                      fields={one(fl, "name")[1]: fl[2] for fl in kids(one(c, "fields", []), "field")
                              if len(fl) > 2 and one(fl, "name")[1] in ("MPN", "Note")}))
SHEET = {c["ref"]: c["sheet"] for c in COMPS}
NETS = {}
for n in kids(one(N, "nets"), "net"):
    NETS[one(n, "name")[1]] = [(one(x, "ref")[1], one(x, "pin")[1]) for x in kids(n, "node")]
PADNET = {(r, p): name for name, nodes in NETS.items() for r, p in nodes}

# ------------------------------------------------------------------ board and layers
board = pcbnew.NewBoard(PCB)
board.SetCopperLayerCount(4)
board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.15); ds.m_MinClearance = mm(0.15); ds.m_ViasMinSize = mm(0.6); ds.m_ViasMinAnnularWidth = mm(0.13)
ds.m_MinThroughDrill = mm(0.3); ds.m_CopperEdgeClearance = mm(0.3); ds.m_HoleClearance = mm(0.25); ds.m_HoleToHoleMin = mm(0.25)
ds.m_SilkClearance = mm(0.0)
ds.SetBoardThickness(mm(1.6))
tb = board.GetTitleBlock()
tb.SetTitle("Baton TX main board"); tb.SetRevision("J1 (placement)"); tb.SetCompany("Elyvate Technologies Pvt. Ltd.")
tb.SetComment(0, "4 layers JLC04161H-7628: F.Cu signals | In1 solid GND | In2 power | B.Cu signals + GND")

nets = {}
for name in sorted(NETS):
    ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni


def seg(layer, a, b, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(layer)
    s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetWidth(mm(w)); board.Add(s)


def rect(layer, x0, y0, x1, y1, w=0.1):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        seg(layer, a, b, w)


def text(layer, x, y, s, size=1.0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer); t.SetPosition(V(x, y))
    t.SetTextSize(V(size, size)); t.SetTextThickness(mm(size * 0.15)); board.Add(t)


# ------------------------------------------------------------------ outline
ol = J["outline_kicad"]
if ol[0] != ol[-1]:
    ol = ol + [ol[0]]
for a, b in zip(ol, ol[1:]):
    if math.dist(a, b) > 1e-4:
        seg(pcbnew.Edge_Cuts, a, b, 0.05)
for cut in J.get("cutouts_cad", []):
    pts = [K(*p) for p in cut] + [K(*cut[0])]
    for a, b in zip(pts, pts[1:]):
        seg(pcbnew.Edge_Cuts, a, b, 0.05)


edge = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(edge)
inside = lambda x, y: edge.Contains(V(x, y))


def pads_out(ref, inset=0.3):
    """number of pads of ref (taken as circles round their larger size) closer than inset to the board edge, or outside it"""
    n = 0
    for p in FP[ref].Pads():
        cx, cy = MM(p.GetPosition().x), MM(p.GetPosition().y)
        r = max(MM(p.GetSize().x), MM(p.GetSize().y)) / 2 + inset
        n += not all(inside(cx + r * math.cos(k * math.pi / 8), cy + r * math.sin(k * math.pi / 8)) for k in range(16))
    return n


# ------------------------------------------------------------------ rule areas
def rule_area(name, poly, layers, tracks=True, vias=True, pour=True, fps=False, pads=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowCopperPour(pour)
    z.SetDoNotAllowFootprints(fps); z.SetDoNotAllowPads(pads)
    o = z.Outline(); o.NewOutline()
    for x, y in poly:
        o.Append(mm(x), mm(y))
    board.Add(z)


def circle(cx, cy, d, n=24):
    return [(cx + d / 2 * math.cos(2 * math.pi * i / n), cy + d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]


CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
ax0, ay0, ax1, ay1 = J["esp32"]["antenna_keepout_cad"]
(kx0, ky1), (kx1, ky0) = K(ax0, ay0), K(ax1, ay1)
rule_area("ESP32 antenna keep-out", [(kx0, ky0), (kx1, ky0), (kx1, ky1), (kx0, ky1)], CU, fps=True)

sys.path.insert(0, os.path.join(ROOT, "cad"))
import layout as L                                              # noqa: E402
HOLES = []
for i, (x, y) in enumerate(L.CASE_SCREWS):
    kx, ky = K(x, y); HOLES.append(("H%d" % (i + 1), "NPTH_2.4mm", kx, ky))
    rule_area(f"screw {i + 1} boss (front)", circle(kx, ky, 6.6), [pcbnew.F_Cu], fps=True)
    rule_area(f"screw {i + 1} boss (back)", circle(kx, ky, 7.0), [pcbnew.B_Cu], fps=True)
for i, (x, y) in enumerate(L.PCB_PINS):
    kx, ky = K(x, y); HOLES.append(("H%d" % (i + 5), "NPTH_2.0mm", kx, ky))
    rule_area(f"locating pin {i + 1} (front)", circle(kx, ky, 4.6), [pcbnew.F_Cu], fps=True)
for h in J["battery_holder"]["npth"]:
    kx, ky = h["kicad"]
    rule_area("holder peg: front parts 1 mm off", circle(kx, ky, h["d"] + 2.0), [pcbnew.F_Cu], tracks=False, vias=False,
              pour=False, fps=True)

# drawings: OLED window (height limit), zones, ESP bus on the back
OX, OY, OW, OH = 148.5, 86.7, 43.0, 37.5
rect(pcbnew.Dwgs_User, OX - OW / 2, OY - OH / 2, OX + OW / 2, OY + OH / 2, 0.15)
text(pcbnew.Dwgs_User, OX, OY - OH / 2 + 1.5, "OLED: parts <= 3.3 mm", 1.0)
for z in J["front_zones"]:
    (x0, y0), (x1, y1) = z["kicad"]
    rect(pcbnew.Cmts_User, x0, y0, x1, y1, 0.1); text(pcbnew.Cmts_User, (x0 + x1) / 2, y0 + 0.9, z["name"], 0.8)
for path, w in ((J["esp_bus_back_cad"], 4.5), (J["esp_bus_branch_to_mcu_cad"], 2.0)):
    pts = [K(*p) for p in path]
    for a, b in zip(pts, pts[1:]):
        seg(pcbnew.Eco2_User, a, b, w)
text(pcbnew.Eco2_User, 186.0, 152.0, "ESP bus (back)", 1.0)


# ------------------------------------------------------------------ footprints
def load(fpid):
    lib, name = fpid.split(":")
    path = BATON if lib == "baton" else os.path.join(STOCK, lib + ".pretty")
    f = pcbnew.FootprintLoad(path, name)
    if f is None:
        raise SystemExit(f"cannot load {fpid} from {path}")
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    return f


FP = {}
LIBPADS = {}                     # ref -> [(number, local x, local y)] from the library footprint (unflipped, unrotated)
for c in COMPS:
    f = load(c["fp"])
    f.SetReference(c["ref"]); f.SetValue(c["value"]); f.SetPath(pcbnew.KIID_PATH(c["path"]))
    for k, v in c["fields"].items():          # MPN / Note, so Update PCB from Schematic finds nothing to add
        f.SetField(k, v)
        f.GetField(k).SetVisible(False); f.GetField(k).SetLayer(pcbnew.F_Fab)
    for p in f.Pads():
        n = PADNET.get((c["ref"], p.GetNumber()))
        if n:
            p.SetNet(nets[n])
    LIBPADS[c["ref"]] = [(p.GetNumber(), MM(p.GetPosition().x), MM(p.GetPosition().y)) for p in f.Pads()]
    board.Add(f); FP[c["ref"]] = f
for ref, name, x, y in HOLES:
    f = load("baton:" + name); f.SetReference(ref); f.SetValue(name.replace("_", " "))
    f.SetBoardOnly(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
    f.SetPosition(V(x, y)); f.SetLocked(True); board.Add(f); FP[ref] = f


def affine(f):
    """local -> world map of a placed footprint, fitted to its pads (rotation and back-side mirroring)."""
    ps = [(lx, ly, MM(p.GetPosition().x), MM(p.GetPosition().y)) for (_, lx, ly), p in zip(LIBPADS[f.GetReference()], f.Pads())]
    o = (MM(f.GetPosition().x), MM(f.GetPosition().y))
    a0 = math.radians(f.GetOrientationDegrees())
    for mx, my, sg in ((1, 1, 1), (-1, 1, 1), (1, -1, 1), (-1, 1, -1), (1, -1, -1), (1, 1, -1)):
        if (mx * my < 0) != f.IsFlipped():
            continue
        a = sg * a0

        def w(x, y, mx=mx, my=my, a=a):
            x, y = mx * x, my * y
            return o[0] + x * math.cos(a) + y * math.sin(a), o[1] - x * math.sin(a) + y * math.cos(a)
        if all(math.dist(w(lx, ly), (wx, wy)) < 1e-3 for lx, ly, wx, wy in ps):
            return w
    raise SystemExit(f"{f.GetReference()}: transform check failed")


def put(ref, x, y, rot, centre=(0.0, 0.0), back=False):
    f = FP[ref]
    if back and not f.IsFlipped():
        f.Flip(f.GetPosition(), True)
    f.SetOrientationDegrees(rot); f.SetPosition(V(0, 0))
    cx, cy = affine(f)(*centre)
    f.SetPosition(V(x - cx, y - cy))
    return affine(f)


def pick(ref, x, y, score, centre=(0.0, 0.0), back=False, steps=(0, 90, 180, 270)):
    best = min(steps, key=lambda r: score(put(ref, x, y, r, centre, back), x, y))
    put(ref, x, y, best, centre, back)
    return best


rows = {r["ref"]: r for r in csv.DictReader(open(os.path.join(HERE, "rev_j", "placement.csv")))}
pad_local = lambda ref, num: next((x, y) for n, x, y in LIBPADS[ref] if n == num)
for ref, r in rows.items():
    x, y, back = float(r["kicad_x"]), float(r["kicad_y"]), r["side"] == "B"
    fpn = FP[ref].GetFPID().GetUniStringLibItemName()
    if "SW_PUSH_6mm" in fpn:
        put(ref, x, y, 0, (3.25, 2.25))
    elif "RK09K" in fpn:                                       # shaft on the point, pins toward the board inside (down)
        pick(ref, x, y, lambda w, x, y: 100 * pads_out(ref) - w(*pad_local(ref, "2"))[1] + abs(w(*pad_local(ref, "2"))[0] - x), (7.0, 2.5),
             steps=range(0, 360, 5))
    elif "Pot_Dial" in fpn:                                    # pins toward the board centre, wheel rim to the corner
        tx, ty = 148.5 - x, 108.0 - y; n = math.hypot(tx, ty)
        pick(ref, x, y, lambda w, x, y: 100 * pads_out(ref) - ((w(*pad_local(ref, "2"))[0] - x) * tx + (w(*pad_local(ref, "2"))[1] - y) * ty) / n,
             steps=range(0, 360, 15))
    elif "TYPE-C-31" in fpn:                                   # mouth up: signal pads below the body centre
        pick(ref, x, y, lambda w, x, y: -(w(*pad_local(ref, "A1"))[1] - y))
    elif "USB4125" in fpn:                                     # mouth down
        pick(ref, x, y, lambda w, x, y: w(*pad_local(ref, "A5"))[1] - y)
    elif "microSD" in fpn:                                     # contacts up, card in from the bottom edge
        pick(ref, x, y, lambda w, x, y: w(*pad_local(ref, "1"))[1] - y, (0.0, 2.325))
    elif "Jack" in fpn:                                        # barrel (local -x) to the bottom edge
        pick(ref, x, y, lambda w, x, y: -(w(-8.0, 0.05)[1] - y), (-1.39, 0.05))
    elif "E28" in fpn:                                         # IPX nearest the coax notch
        nx, ny = K(J["coax_notch"][0], 0.0)
        pick(ref, x, y, lambda w, x, y: math.dist(w(4.5, 7.6), (nx, ny)))
    elif "PinHeader_1x07" in fpn:                              # row along x, pin 1 left
        pick(ref, x, y, lambda w, x, y: w(*pad_local(ref, "1"))[0] + 10 * abs(w(*pad_local(ref, "7"))[1] - w(*pad_local(ref, "1"))[1]))
    elif "ESP32" in fpn:                                       # antenna down, pins 25-38 toward the centre (left)
        pick(ref, x, y, lambda w, x, y: -(w(0.0, -14.0)[1] - y) + (w(*pad_local(ref, "30"))[0] - x), (0.0, -2.99))
    elif "Keystone_1048" in fpn:                               # tabs on the board_in_case.json positions
        want = {t["pad"]: t["kicad"] for t in J["battery_holder"]["tabs"]}
        pick(ref, x, y, lambda w, x, y: sum(math.dist(w(*pad_local(ref, p)), want[p]) for p in want), back=True)
    elif "WirePads" in fpn:                                    # pad row along the long side, pad 1 at the top / left
        vert = float(r["body_h"]) > float(r["body_w"])
        last = str(len(LIBPADS[ref]))

        def sc(w, x, y, ref=ref, vert=vert, last=last):
            a, b = w(*pad_local(ref, "1")), w(*pad_local(ref, last))
            return -((b[1] - a[1]) if vert else (b[0] - a[0]))
        pick(ref, x, y, sc, back=True)
    else:
        put(ref, x, y, float(r["rot_hint"] or 0))
    FP[ref].SetLocked(r["position"] == "fixed")

# ------------------------------------------------------------------ free parts: zones and clusters
ZONE = {z["name"]: z["kicad"] for z in J["front_zones"]}
ANCHOR_ZONE = {
    "U1": "POWER", "U2": "POWER", "U3": "POWER", "U4": "POWER", "U11": "POWER", "Q1": "POWER", "Q2": "POWER", "Q3": "POWER",
    "L1": "POWER", "L2": "POWER", "D1": "POWER", "D2": "POWER", "D3": "POWER", "D7": "POWER", "D9": "POWER",
    "U5": "RFBUCK", "L3": "RFBUCK", "U10": "AUDIO", "D8": "AUDIO", "U7": "UNDEROLED", "Y1": "MCU", "Y2": "MCU", "J2": "MCU",
}
GLOBAL = {"GND", "+3V3", "+3V3A", "+3V3_RF", "VSYS", "VBAT", "VSYS_SW"}
placed = set(rows)


def bbox(f):
    b = f.GetBoundingBox(False, False)
    return MM(b.GetX()), MM(b.GetY()), MM(b.GetRight()), MM(b.GetBottom())


def nets_of(ref):
    return {PADNET[(ref, p.GetNumber())] for p in FP[ref].Pads() if (ref, p.GetNumber()) in PADNET}


def overlaps(box, others, gap=0.25):
    x0, y0, x1, y1 = box
    return any(not (x1 + gap <= a0 or a1 + gap <= x0 or y1 + gap <= b0 or b1 + gap <= y0) for a0, b0, a1, b1 in others)


keep = [(kx0, ky0, kx1, ky1)] + [(x - 3.3, y - 3.3, x + 3.3, y + 3.3) for _, _, x, y in HOLES] + \
       [(h["kicad"][0] - h["d"] / 2 - 1, h["kicad"][1] - h["d"] / 2 - 1, h["kicad"][0] + h["d"] / 2 + 1, h["kicad"][1] + h["d"] / 2 + 1)
        for h in J["battery_holder"]["npth"]]
front_boxes = [bbox(FP[r]) for r in placed if not FP[r].IsFlipped()] + keep
bh_ = J["battery_holder"]["body_cad"]
(HX0, HY1), (HX1, HY0) = K(bh_[0], bh_[1]), K(bh_[2], bh_[3])
HOLDER_BOX = (HX0 - 1.0, HY0 - 1.0, HX1 + 1.0, HY1 + 1.0)
has_holes = lambda ref: any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in FP[ref].Pads())


def drop(ref, tx, ty, zone=None, rots=(0, 90)):
    """put ref at the free spot nearest (tx, ty); stay in the zone (grown 4 mm) if one is given."""
    best = None
    holes = has_holes(ref)
    for rad in [i * 0.5 for i in range(0, 70)]:
        n = max(1, int(2 * math.pi * rad / 0.5))
        for i in range(n):
            x, y = tx + rad * math.cos(2 * math.pi * i / n), ty + rad * math.sin(2 * math.pi * i / n)
            if zone:
                (z0, w0), (z1, w1) = zone
                if not (z0 - 4 <= x <= z1 + 4 and w0 - 4 <= y <= w1 + 4):
                    continue
            for rot in rots:
                put(ref, x, y, rot)
                bx = bbox(FP[ref])
                corners = ((bx[0] - .3, bx[1] - .3), (bx[2] + .3, bx[1] - .3), (bx[0] - .3, bx[3] + .3), (bx[2] + .3, bx[3] + .3))
                if all(inside(px, py) for px, py in corners) and not overlaps(bx, front_boxes) \
                        and not (holes and overlaps(bx, [HOLDER_BOX], 0)):
                    best = (x, y, rot); break
            if best:
                break
        if best:
            break
    if not best:
        if zone:
            return drop(ref, tx, ty, None, rots)
        raise SystemExit(f"no room for {ref}")
    put(ref, *best); front_boxes.append(bbox(FP[ref])); placed.add(ref)


zone_anchor_order = ["U3", "L1", "U1", "U2", "Q1", "Q2", "Q3", "D1", "D2", "D9", "D3", "D7", "U11", "U4", "L2",
                     "U5", "L3", "U10", "D8", "U7", "Y1", "Y2", "J2"]
for ref in zone_anchor_order:
    (x0, y0), (x1, y1) = ZONE[ANCHOR_ZONE[ref]]
    if ref in ("Y1", "Y2", "J2"):
        tx, ty = {"Y1": (x0 + 2, y1 - 2), "Y2": (x0 + 2, y0 + 2), "J2": (x1 + 8, y1 - 4)}[ref]
    elif ref == "U7":
        jx, jy = MM(FP["J3"].GetPosition().x), MM(FP["J3"].GetPosition().y); tx, ty = jx + 2, jy + 9
    else:
        tx, ty = (x0 + x1) / 2, (y0 + y1) / 2
    drop(ref, tx, ty, None if ref == "J2" else ZONE[ANCHOR_ZONE[ref]])

# passives and the rest: next to the pads they share a signal net with (only power/ground nets: next to the IC power pins)
MISSING = set()
SERVED = {}
ICS = [r for r in FP if r[0] in "UQLYJ" or r in ANCHOR_ZONE]
order = sorted((r for r in FP if r not in placed and not r.startswith("H")), key=lambda r: (r[0] not in "RCLFD", r))
for ref in order:
    mine = nets_of(ref)
    sig = mine - GLOBAL
    targets = []
    for n in (sig or mine):
        for r2, pn in NETS.get(n, []):
            if r2 != ref and r2 in placed and not FP[r2].IsFlipped():
                p = next((p for p in FP[r2].Pads() if p.GetNumber() == pn), None)
                if p is None:
                    MISSING.add(f"{r2} pin {pn}"); continue
                w = 3.0 if r2 in ICS else 1.0
                targets.append((MM(p.GetPosition().x), MM(p.GetPosition().y), w))
    if not sig:
        # only supply nets (decoupling): the least-served supply pin of an IC on the same schematic sheet
        pins = [(r2, pn) for n in mine - {"GND"} for r2, pn in NETS.get(n, [])
                if r2 != ref and r2[0] == "U" and r2 in placed and SHEET.get(r2) == SHEET.get(ref)]
        pins = [(r2, pn) for r2, pn in pins if any(p.GetNumber() == pn for p in FP[r2].Pads())]
        if pins:
            r2, pn = min(pins, key=lambda k: (SERVED.get(k, 0), k[0], k[1]))
            SERVED[(r2, pn)] = SERVED.get((r2, pn), 0) + 1
            p = next(p for p in FP[r2].Pads() if p.GetNumber() == pn)
            targets = [(MM(p.GetPosition().x), MM(p.GetPosition().y), 1.0)]
    if not targets:
        targets = [(148.5, 128.5, 1.0)]
    sw = sum(t[2] for t in targets)
    tx, ty = sum(t[0] * t[2] for t in targets) / sw, sum(t[1] * t[2] for t in targets) / sw
    drop(ref, tx, ty)

pcbnew.SaveBoard(PCB, board)

# ------------------------------------------------------------------ stackup (JLC04161H-7628) written into the file
STACK = """    (stackup
      (layer "F.SilkS" (type "Top Silk Screen"))
      (layer "F.Paste" (type "Top Solder Paste"))
      (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
      (layer "In1.Cu" (type "copper") (thickness 0.0152))
      (layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
      (layer "In2.Cu" (type "copper") (thickness 0.0152))
      (layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
      (layer "B.Paste" (type "Bottom Solder Paste"))
      (layer "B.SilkS" (type "Bottom Silk Screen"))
      (copper_finish "HAL lead-free")
      (dielectric_constraints no)
    )
"""
t = open(PCB).read()
t = re.sub(r"\n    \(stackup\n.*?\n    \)\n", "\n", t, flags=re.S)
t = t.replace("  (setup\n", "  (setup\n" + STACK, 1)
open(PCB, "w").write(t)

# ------------------------------------------------------------------ net classes and rules in the project file
pro_p = os.path.join(KIC, "baton_main.kicad_pro")
pro = json.load(open(pro_p))
ns = pro.setdefault("net_settings", {})
base = dict(bus_width=12, clearance=0.15, diff_pair_gap=0.15, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0,
            microvia_diameter=0.3, microvia_drill=0.1, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)",
            track_width=0.2, via_diameter=0.6, via_drill=0.3, wire_width=6)
# Battery clearance 0.2 mm, not 0.3: VBAT <= 8.4 V, and the IP2326 (U3) / FS8205A (U2) pins are 0.225-0.25 mm apart
ns["classes"] = [
    dict(base, name="Default"),
    dict(base, name="Battery", track_width=1.5, clearance=0.2, via_diameter=0.8, via_drill=0.4),
    dict(base, name="Power", track_width=0.6, clearance=0.2, via_diameter=0.8, via_drill=0.4),
    dict(base, name="RF_supply", track_width=0.8, clearance=0.2, via_diameter=0.8, via_drill=0.4),
    # 90 ohm diff pair on F.Cu over In1 GND (7628 prepreg 0.2104 mm, er 4.4, 35 um Cu): 0.30 / 0.15 mm, ESTIMATED
    # (Kirschning-Jansen: 92.3 ohm bare, ~89-90 ohm under solder mask); replace with the JLC impedance calculator's values
    dict(base, name="USB_90R", track_width=0.3, diff_pair_width=0.3, diff_pair_gap=0.15),
]
ns["netclass_patterns"] = [dict(netclass="Battery", pattern=p) for p in ("VBAT", "*BAT_NEG", "*BAT_N", "*BAT_MID", "VSYS_SW")] + \
    [dict(netclass="Power", pattern=p) for p in ("VSYS", "*VBUS_C", "VBUS_D", "*CHG_VSYS", "*CHG_VBATM", "+3V3")] + \
    [dict(netclass="RF_supply", pattern="+3V3_RF")] + \
    [dict(netclass="USB_90R", pattern=p) for p in ("*USB_DP", "*USB_DM")]
ns.setdefault("meta", {"version": 3})
rules = pro.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
rules.update(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.6, min_via_annular_width=0.13, min_through_hole_diameter=0.3,
             min_copper_edge_clearance=0.3, min_hole_clearance=0.25, min_hole_to_hole=0.25, min_silk_clearance=0.0)
json.dump(pro, open(pro_p, "w"), indent=2)

# ------------------------------------------------------------------ checks
b2 = pcbnew.LoadBoard(PCB)
probs = []
back_pads = [(f.GetReference(), p) for f in b2.GetFootprints() if f.IsFlipped() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
for f in b2.GetFootprints():
    if f.IsFlipped():
        continue
    for p in f.Pads():
        if p.GetAttribute() not in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            continue
        b = p.GetBoundingBox(); x0, y0, x1, y1 = MM(b.GetX()), MM(b.GetY()), MM(b.GetRight()), MM(b.GetBottom())
        if overlaps((x0, y0, x1, y1), [(HX0, HY0, HX1, HY1)], 0.5):
            probs.append(f"{f.GetReference()} pad {p.GetNumber() or '(hole)'} goes through the board under the battery holder body "
                         f"at ({MM(p.GetPosition().x):.2f}, {MM(p.GetPosition().y):.2f})")
        for r2, q in back_pads:
            if q.GetBoundingBox().Intersects(p.GetBoundingBox()) and q.GetNetname() != p.GetNetname():
                probs.append(f"{f.GetReference()} pad {p.GetNumber() or '(hole)'} ({p.GetNetname() or 'no net'}) hits {r2} back pad "
                             f"{q.GetNumber()} ({q.GetNetname()})")
for f in b2.GetFootprints():
    for p in f.Pads():
        b = p.GetBoundingBox()
        if any(not edge.Contains(pcbnew.VECTOR2I(x, y)) for x, y in ((b.GetX(), b.GetY()), (b.GetRight(), b.GetBottom()),
                                                                      (b.GetX(), b.GetBottom()), (b.GetRight(), b.GetY()))):
            probs.append(f"{f.GetReference()} pad {p.GetNumber()} crosses the board edge"); break
probs = sorted(set(probs))
out = os.path.join(HERE, "rev_j", "placement_check.txt")
res = [f"{f.GetReference():6s} {'B' if f.IsFlipped() else 'F'} ({MM(f.GetPosition().x):8.2f}, {MM(f.GetPosition().y):8.2f}) "
       f"rot {f.GetOrientationDegrees():6.1f} {'fixed' if f.IsLocked() else 'free'}" for f in sorted(b2.GetFootprints(), key=lambda f: f.GetReference())]
open(out, "w").write("problems:\n" + "".join(f"  {p}\n" for p in probs) + "\nparts:\n" + "\n".join(res) + "\n")
print("netlist pins with no pad:", sorted(MISSING))
print(f"{len(list(b2.GetFootprints()))} footprints, {len(NETS)} nets; problems: {len(probs)}")
for p in probs:
    print("  " + p)
