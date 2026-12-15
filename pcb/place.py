"""Phase 3 placement planner (plain Python + shapely; no pcbnew).

Writes pcb/placement_plan.json: for every reference the target, rotation and side. pcb/apply_place.py applies it.

- "fixed" parts (pcb/placement.csv): target = body centre (fab outline centre; pots: shaft centre), applied exactly.
- zone cores (MCU, microSD, ESP32, gimbal JSTs, audio amp, charger, bucks, power path, protection): set here by hand.
- every other part is packed next to the pin it serves: a part's anchor is the nearest unclaimed pad of its group's
  core that shares a non-GND net with it (decoupling caps -> supply pins, filters -> ADC pins, pull-ups -> their pins);
  candidates spiral out from the anchor and the best by wire length wins.
- keep-outs on the front: board edge (0.5 mm), screw/pin bosses, ESP32 antenna strip, power-button light-pipe skirt,
  scroll wheel, ERM motor, through-hole pins of back-side parts, OLED box for parts that must stay accessible.
"""
import csv, json, math, os, re, sys
import shapely.geometry as sg
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist, fpgeom

comps, nets = netlist.read(os.path.join(HERE, "..", "kicad", "net.net"))
C = {c["ref"]: c for c in comps}
pinnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
GND = "GND"

mech = json.load(open(os.path.join(HERE, "board_outline.json")))
BOARD = sg.Polygon(mech["outline_kicad"]).buffer(0)
INNER = BOARD.buffer(-0.5)
fixed = {r["ref"]: r for r in csv.DictReader(open(os.path.join(HERE, "placement.csv"))) if r["position"] == "fixed"}


def rot(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def g(ref):
    return fpgeom.geom(C[ref]["footprint"])


def body_local(ref):
    """local point that the fixed placement refers to"""
    if C[ref]["footprint"].endswith("RK09K_Single_Vertical"):
        return (7.5, 2.5)                                   # shaft circle on F.Fab
    f = g(ref)["fab"]
    return ((f[0] + f[2]) / 2, (f[1] + f[3]) / 2)


def crt_box(ref, ox, oy, deg, grow):
    c = g(ref)["crtyd"]
    pts = [rot(x, y, deg) for x, y in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]))]
    xs, ys = [p[0] + ox for p in pts], [p[1] + oy for p in pts]
    return sg.box(min(xs) - grow, min(ys) - grow, max(xs) + grow, max(ys) + grow)


def pads_world(ref, ox, oy, deg):
    out = []
    for p in g(ref)["pads"]:
        x, y = rot(p["x"], p["y"], deg)
        out.append((p["num"], ox + x, oy + y))
    return out


plan, occ, occ_ref = {}, [], []
padpos = {}                     # net -> [(ref, num, x, y)]
claimed = set()


def commit(ref, ox, oy, deg, side="F", kind="zone", grow=0.15, target=None):
    plan[ref] = dict(x=round(ox, 3), y=round(oy, 3), rot=deg, side=side, kind=kind,
                     target=[round(target[0], 3), round(target[1], 3)] if target else None)
    if side == "F":
        occ.append(crt_box(ref, ox, oy, deg, grow)); occ_ref.append(ref)
        for num, x, y in pads_world(ref, ox, oy, deg):
            n = pinnet.get((ref, num))
            if n:
                padpos.setdefault(n, []).append((ref, num, x, y))


# fixed parts nudged inside the +-0.2 mm tolerance (reported in placement_report.csv)
NUDGE = {"U9": (-0.14, -0.14)}     # E28: clears D6's pad (0.15 mm rule) and J5's shell leg under its corner
NUDGE.update(RV1=(0.2, 0.0), RV2=(-0.2, 0.0))   # pot mounting legs out of the M2 screw-boss keep-outs


def place_fixed(ref, deg, side="F", grow=0.15):
    r = fixed[ref]
    dx, dy = NUDGE.get(ref, (0.0, 0.0))
    tx, ty = float(r["kicad_x"]) + dx, float(r["kicad_y"]) + dy
    if side == "B":                       # back parts: apply_place.py flips and centres the body exactly
        plan[ref] = dict(x=tx, y=ty, rot=deg, side="B", kind="fixed", target=[tx, ty])
        return
    bx, by = rot(*body_local(ref), deg)
    commit(ref, tx - bx, ty - by, deg, side, "fixed", grow, target=(tx, ty))


def place_at_body(ref, tx, ty, deg, grow=0.15):
    bx, by = rot(*body_local(ref), deg)
    commit(ref, tx - bx, ty - by, deg, "F", "zone", grow, target=(tx, ty))


# ------------------------------------------------------------------ fixed parts
for ref, deg in dict(SW1=0, SW2=90, SW3=0,   # SW2 turned: its gull-wing pads would hang off the stem edge
                      SW4=0, SW5=0, SW9=0, SW10=0, SW11=0, SW12=0,
                     SW7=90, SW8=90, SW13=90, SW14=90,              # horizontal trim pairs: pads top/bottom
                     D5=0, D6=0, SW6=90, EN1=0, RV1=90, RV2=90,      # pots: pins toward the board centre (down)
                     J16=0, J5=180, J2=0, J14=90, U9=90).items():   # J5 mouth up, J2 mouth down; E28 U.FL top right
    place_fixed(ref, deg)
for ref in ("J1", "J3", "J8", "J9", "J10", "J11", "J12", "J13"):
    place_fixed(ref, 0, "B")

# ------------------------------------------------------------------ zone cores (hand-placed)
place_at_body("U6", 137.8, 117.75, 0, grow=0.8)       # MCU under the display, 1 mm fan-out ring
commit("J15", 141.0, 135.5, 0)                        # microSD (origin = socket centre), card mouth to the bottom edge
place_at_body("U8", 158.8, 130.5, 180)                # ESP32, antenna end at the bottom edge

# ------------------------------------------------------------------ keep-outs (front)
forbid = []
for h in mech["holes"]:
    forbid.append(sg.Point(*h["kicad"]).buffer(h.get("keepout_d_front", 4.6) / 2))
esp = plan["U8"]
ax0, ay0 = rot(-9.5, -9.8, 180); ax1, ay1 = rot(9.5, -30.74, 180)
ANT = sg.box(esp["x"] + min(ax0, ax1), esp["y"] + min(ay0, ay1), esp["x"] + max(ax0, ax1), esp["y"] + max(ay0, ay1))
forbid.append(ANT)
forbid.append(sg.Point(148.5, 86.5).buffer(5.6))                  # light-pipe cap skirt round the power tact
forbid.append(sg.box(169.0, 116.0, 186.0, 132.0))                 # scroll wheel, click cradle, encoder
forbid.append(sg.Point(214.5, 126.0).buffer(4.3))                 # ERM coin motor stuck to the board front
for ref in ("J1", "J3", "J8", "J9", "J10", "J11", "J12", "J13"):  # through-hole pins of back parts
    if g(ref)["tht"]:
        r = fixed[ref]; x, y, w, h = (float(r[k]) for k in ("kicad_x", "kicad_y", "body_w", "body_h"))
        forbid.append(sg.box(x - w / 2 - 0.5, y - h / 2 - 0.5, x + w / 2 + 0.5, y + h / 2 + 0.5))
OLED = sg.box(148.5 - 21.5, 124.0 - 18.75, 148.5 + 21.5, 124.0 + 18.75)
NO_OLED = {"J4", "J17", "J18"}                                    # must stay reachable / carry wires
FORBID = unary_union(forbid)


def free(box, ref):
    if not INNER.contains(box) or box.intersects(FORBID):
        return False
    if ref in NO_OLED and box.intersects(OLED):
        return False
    return not any(occ[i].intersects(box) for i in tree.query(box))


def nets_of(ref):
    return {pinnet[(ref, p["num"])] for p in g(ref)["pads"] if (ref, p["num"]) in pinnet}


def anchor_for(ref, core):
    best = None
    for n in sorted(nets_of(ref) - {GND}):
        for (r, num, x, y) in padpos.get(n, []):
            if r == ref:
                continue
            key = (0 if r == core else 1, 1 if (r, num) in claimed else 0)
            if best is None or key < best[0]:
                best = (key, (r, num), x, y)
    if best:
        claimed.add(best[1])
        return best[2], best[3]
    return None


def score(ref, ox, oy, deg, ax, ay):
    s = 0.0
    for num, x, y in pads_world(ref, ox, oy, deg):
        n = pinnet.get((ref, num))
        if not n or n == GND or n.startswith("unconnected"):
            continue
        others = [(px, py) for (r, _, px, py) in padpos.get(n, []) if r != ref]
        if others:
            s += min(math.hypot(x - px, y - py) for px, py in others)
    return s + 0.2 * math.hypot(ox - ax, oy - ay)


def pack(ref, ax, ay, rots=(0, 90, 180, 270), grow=0.15, rmax=40.0, want=10):
    global tree
    tree = STRtree(occ)
    found = []
    r = 0.0
    while r <= rmax and len(found) < want:
        n = max(1, int(2 * math.pi * r / 0.3))
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = ax + r * math.cos(a), ay + r * math.sin(a)
            for d in rots:
                c = g(ref)["crtyd"]; cx, cy = rot((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, d)
                ox, oy = x - cx, y - cy
                box = crt_box(ref, ox, oy, d, grow)
                if free(box, ref):
                    found.append((score(ref, ox, oy, d, ax, ay), ox, oy, d))
        r += 0.3
    if not found:
        raise SystemExit(f"no room for {ref} near ({ax:.1f}, {ay:.1f})")
    s, ox, oy, d = min(found)
    commit(ref, ox, oy, d, grow=grow)


GROUPS = [
    # gimbal JST-SH: mouth (signal-pad side) toward the gimbal cut-out. The CAD zones (98.5/198.5, 119.2) put the
    # signal pads on the cut-out edge and the mounting tabs on the trim tacts' pads, so: J6 on the bar left of the
    # left trims, J7 on the stem's right edge facing the right cut-out (the bar under it holds H4, trims and the ERM).
    ("gimbal L", "J6", (85.5, 120.6, 0), []),
    ("gimbal R", "J7", (175.4, 110.0, 270), []),
    # (name, core, core position (body centre) + rotation or None if already placed, members)
    ("E28 bulk", "U9", None, ["C48", "C49", "C50"]),
    ("MCU", "U6", None, ["C37", "C38", "C28", "C29", "C30", "C31", "C32", "C34", "C33", "C35", "C36", "C39",
                         "Y1", "C40", "C41", "Y2", "C42", "C43", "R26", "TP6",
                         "R35", "R36", "R37", "R38", "C51", "C52", "C53", "C54", "C55", "C56", "TP11", "TP12"]),
    ("+3V3A filter", "FB1", (131.0, 107.5, 90), ["C21", "C22"]),
    ("SWD", "J4", (113.5, 128.0, 0), []),
    ("status LED", "D6", None, ["R27"]),
    ("USB", "J5", None, ["U7", "R28", "R29", "R30", "R31", "C44"]),
    ("microSD", "J15", None, ["R39", "R40", "R41", "R42", "R43", "R44", "R45"]),
    ("ESP32", "U8", None, ["C45", "C46", "R32", "C47", "R33", "R34", "D7", "TP7", "TP8", "TP9", "TP10"]),
    ("OLED", "J14", None, ["C59", "C60", "C61"]),
    ("encoder", "EN1", None, ["C57", "C58"]),
    ("trainer", "J16", None, ["R46", "R47"]),
    ("buck RF", "U5", (160.0, 91.5, 0), ["L3", "C23", "C24", "C25", "C26", "C27", "R24", "R25", "R23", "TP4"]),
    ("buck 3V3", "U4", (160.0, 100.0, 0), ["L2", "C15", "C16", "C17", "C18", "C19", "C20", "R21", "R22", "R19", "R20", "TP3"]),
    ("power path", "Q1", (141.0, 95.0, 0), ["C14", "R15", "Q2", "R16", "D4", "R18", "C11", "D1", "D2", "D3",
                                            "TP1", "TP2", "R11", "R12", "C12", "R13", "R14", "C13"]),
    ("protection", "U2", (137.0, 101.0, 0), ["U1", "R1", "R2", "R3", "C1", "C2"]),
    ("charger", "U3", (204.0, 139.0, 0), ["L1", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10",
                                          "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R17"]),
    ("audio", "U10", (111.5, 137.0, 0), ["FB2", "C62", "C63", "C64", "C65", "C66", "R48", "R49", "R50", "R51"]),
    ("speaker pads", "J17", (101.0, 141.0, 0), []),
    ("haptic", "J18", (214.5, 133.0, 0), ["Q3", "D8", "C67", "R52", "R53"]),
    ("charge TP", "TP5", (186.0, 136.0, 0), []),
]
tree = STRtree(occ)
for name, core, pos, members in GROUPS:
    if pos is not None:
        x, y, d = pos
        rots = (d,) if core in ("J6", "J7") else (d, (d + 90) % 360)
        pack(core, x, y, rots=rots, grow=0.4 if core.startswith(("U", "Q")) else 0.15)
    for ref in members:
        a = anchor_for(ref, core)
        if a is None:
            p = plan[core]; a = (p["x"], p["y"])
        grow = 0.4 if ref[0] in "UQL" else 0.15
        pack(ref, *a, grow=grow)

missing = sorted(set(C) - set(plan), key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)))
if missing:
    raise SystemExit(f"not placed: {missing}")
json.dump(dict(plan=plan, antenna_keepout=list(ANT.bounds)), open(os.path.join(HERE, "placement_plan.json"), "w"), indent=1)
print("placed", len(plan), "parts")
