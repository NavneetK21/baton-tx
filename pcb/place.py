"""Phase 3 placement planner (plain Python + shapely; no pcbnew).

Writes pcb/placement_plan.json: for every reference the target, rotation and side. pcb/apply_place.py applies it.

- "fixed" parts (pcb/placement.csv): target = body centre (fab outline centre; pots: shaft centre), applied exactly.
- zone cores (MCU, microSD, ESP32, gimbal JSTs, audio amp, charger, bucks, power path, protection): set here by hand.
- every other part is packed next to the pin it serves: a part's anchor is the nearest unclaimed pad of its group's
  core that shares a non-GND net with it (decoupling caps -> supply pins, filters -> ADC pins, pull-ups -> their pins);
  candidates spiral out from the anchor and the best by wire length wins.
- keep-outs on the front: board edge (0.5 mm), screw/pin bosses, ESP32 antenna strip, power-button light-pipe skirt,
  scroll wheel, through-hole pins of back-side parts, OLED box for parts that must stay accessible.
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
ROWS = list(csv.DictReader(open(os.path.join(HERE, "placement.csv"))))
fixed = {r["ref"]: r for r in ROWS if r["position"] == "fixed"}
SPK_XY = next((float(r["kicad_x"]), float(r["kicad_y"])) for r in ROWS if r["layout_id"] == "SPK")


def rot(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def xf(x, y, deg, side="F"):
    """footprint-local point -> board offset. Back parts are mirrored left/right first, then rotated
    (apply_place.py sets orientation -deg and flips left/right, which gives exactly this)."""
    return rot(-x if side == "B" else x, y, deg)


def g(ref):
    return fpgeom.geom(C[ref]["footprint"])


def body_local(ref):
    """local point that the fixed placement refers to"""
    if C[ref]["footprint"].endswith("RK09K_Single_Vertical"):
        return (7.5, 2.5)                                   # shaft circle on F.Fab
    f = g(ref)["fab"]
    return ((f[0] + f[2]) / 2, (f[1] + f[3]) / 2)


def crt_box(ref, ox, oy, deg, grow, side="F"):
    c = g(ref)["crtyd"]
    pts = [xf(x, y, deg, side) for x, y in ((c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3]))]
    xs, ys = [p[0] + ox for p in pts], [p[1] + oy for p in pts]
    return sg.box(min(xs) - grow, min(ys) - grow, max(xs) + grow, max(ys) + grow)


def pads_world(ref, ox, oy, deg, side="F"):
    out = []
    for p in g(ref)["pads"]:
        x, y = xf(p["x"], p["y"], deg, side)
        out.append((p["num"], ox + x, oy + y))
    return out


def tht_rects(ref, ox, oy, deg, side, grow):
    out = []
    for p in g(ref)["pads"]:
        if p["kind"] in ("thru_hole", "np_thru_hole"):
            x, y = xf(p["x"], p["y"], deg, side)
            w, h = (p["w"], p["h"]) if deg % 180 == 0 else (p["h"], p["w"])
            out.append(sg.box(ox + x - w / 2 - grow, oy + y - h / 2 - grow, ox + x + w / 2 + grow, oy + y + h / 2 + grow))
    return out


plan, occ, occ_ref = {}, [], []
occB = []                       # back-side occupancy (courtyards of back parts + legs of front THT parts)
padpos = {}                     # net -> [(ref, num, x, y)]
claimed = set()


def commit(ref, ox, oy, deg, side="F", kind="zone", grow=0.15, target=None):
    plan[ref] = dict(x=round(ox, 3), y=round(oy, 3), rot=deg, side=side, kind=kind,
                     target=[round(target[0], 3), round(target[1], 3)] if target else None)
    mine, other = (occ, occB) if side == "F" else (occB, occ)
    mine.append(crt_box(ref, ox, oy, deg, grow, side))
    if side == "F":
        occ_ref.append(ref)
    other.extend(tht_rects(ref, ox, oy, deg, side, 0.35))        # through-hole legs block the other side too
    for num, x, y in pads_world(ref, ox, oy, deg, side):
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
    bx, by = xf(*body_local(ref), deg, side)
    commit(ref, tx - bx, ty - by, deg, side, "fixed", grow, target=(tx, ty))


def place_at_body(ref, tx, ty, deg, grow=0.15):
    bx, by = rot(*body_local(ref), deg)
    commit(ref, tx - bx, ty - by, deg, "F", "zone", grow, target=(tx, ty))


# ------------------------------------------------------------------ fixed parts
for ref, deg in dict(SW1=0,                                      # THT 6x6: legs left/right, LEDs above/below
                     SW2=0, SW3=0, SW4=0, SW5=0,                  # keys: legs left/right (turned, the 6.5 mm leg rows clash at 8.5 pitch)
                     SW9=0, SW10=0, SW11=0, SW12=0,               # vertical trim pairs: legs left/right
                     SW7=90, SW8=90, SW13=90, SW14=90,            # horizontal trim pairs: legs top/bottom
                     D5=0, D6=0, SW6=90, EN1=0, RV1=90, RV2=90,   # pots: pins toward the board centre (down)
                     D7=90, J16=270, J5=180, J2=0, J14=90, U9=90).items():   # J5 mouth up, J2 mouth down; E28 U.FL top right
    place_fixed(ref, deg)
for ref, deg in dict(J1=0, J3=180, J8=0, J9=0, J10=90, J11=90, J12=0, J13=90).items():   # J3 mating face down;
    place_fixed(ref, deg, "B")                                                         # J10/J13 per pcb/zh_fit.py

# ------------------------------------------------------------------ zone cores (hand-placed)
place_at_body("U6", 137.0, 117.75, 180, grow=0.3)     # MCU under the display; turned so the OSC pins face the free side
commit("J15", 139.9, 134.0, 0)                        # microSD TF-01A, mouth (+y) toward the bottom edge; latched card stays on the board
CARD_PATH = sg.box(139.9 - 7.6, 134.0 + 9.58, 139.9 + 4.4, 155.0)   # card (11 wide, centred on the contacts) + 0.5 mm, past the edge
place_at_body("U8", 158.8, 130.5, 180)                # ESP32, antenna end at the bottom edge

# ------------------------------------------------------------------ keep-outs (front)
forbid = []
for h in mech["holes"]:
    forbid.append(sg.Point(*h["kicad"]).buffer(h.get("keepout_d_front", 4.6) / 2))
esp = plan["U8"]
ax0, ay0 = rot(-9.5, -9.8, 180); ax1, ay1 = rot(9.5, -30.74, 180)
ANT = sg.box(esp["x"] + min(ax0, ax1), esp["y"] + min(ay0, ay1), esp["x"] + max(ax0, ax1), esp["y"] + max(ay0, ay1))
forbid.append(ANT)
forbid.append(CARD_PATH)                                          # nothing in front of the microSD mouth
forbid.append(sg.Point(148.5, 86.5).buffer(5.6))                  # light-pipe cap skirt round the power tact
forbid.append(sg.box(170.0, 116.0, 190.0, 132.0))                 # scroll wheel, click tact + guides, encoder (rev H)
OLED = sg.box(148.5 - 21.5, 124.0 - 18.75, 148.5 + 21.5, 124.0 + 18.75)
NO_OLED = {"J4", "J17", "L1", "L2", "L3"}   # reachable / wired, or taller than the 3.1 mm under the display (6045 inductors 4.5)
FORBID = unary_union(forbid)
forbidB = [sg.Point(*h["kicad"]).buffer(h["keepout_d_back"] / 2) for h in mech["holes"] if "keepout_d_back" in h] + [ANT]
FORBID_B = unary_union(forbidB)
BACK_OK = ("R", "C", "TP")             # small passives and test points may go on the back (outside the holder) ...
SUPPLY = re.compile(r"(\+3V3|VBAT|VSYS|VBUS|VEXT|BAT_|CHG_|BUCK|VCAP|OSC|PROT_)")   # ... but not caps on supplies,


def back_allowed(ref):                                              # switching loops, VCAP or crystals
    return False          # owner (rev H): every SMD part on the front -> one reflow pass; only THT (and J1's tabs) by hand
    if not ref.startswith(BACK_OK):
        return False
    if ref.startswith("C"):
        return not any(SUPPLY.search(n) for n in nets_of(ref))
    return True
BACK_PENALTY = 6.0                     # mm-equivalent cost: back only when the front is clearly worse (owner: prefer the front)


def free(box, ref, side="F"):
    if not INNER.contains(box):
        return False
    if side == "B":
        return not box.intersects(FORBID_B) and not any(occB[i].intersects(box) for i in treeB.query(box))
    if box.intersects(FORBID):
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


def score(ref, ox, oy, deg, ax, ay, side="F"):
    s = BACK_PENALTY if side == "B" else 0.0
    for num, x, y in pads_world(ref, ox, oy, deg, side):
        n = pinnet.get((ref, num))
        if not n or n == GND or n.startswith("unconnected"):
            continue
        others = [(px, py) for (r, _, px, py) in padpos.get(n, []) if r != ref]
        if others:
            s += min(math.hypot(x - px, y - py) for px, py in others)
    return s + 0.2 * math.hypot(ox - ax, oy - ay)


def pack(ref, ax, ay, rots=(0, 90, 180, 270), grow=0.15, rmax=70.0, want=10):
    global tree, treeB
    tree, treeB = STRtree(occ), STRtree(occB)
    sides = ("F", "B") if back_allowed(ref) else ("F",)
    found = []
    r = 0.0
    while r <= rmax and len(found) < want:
        n = max(1, int(2 * math.pi * r / 0.3))
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = ax + r * math.cos(a), ay + r * math.sin(a)
            for d in rots:
                for sd in sides:
                    c = g(ref)["crtyd"]; cx, cy = xf((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, d, sd)
                    ox, oy = x - cx, y - cy
                    box = crt_box(ref, ox, oy, d, grow, sd)
                    if free(box, ref, sd):
                        found.append((score(ref, ox, oy, d, ax, ay, sd), ox, oy, d, sd))
        r += 0.3
    if not found:
        why = {"edge": 0, "forbid": 0, "occupied": 0}
        for d in rots:
            for dx in range(-60, 61, 3):
                for dy in range(-60, 61, 3):
                    c = g(ref)["crtyd"]; cx, cy = xf((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, d)
                    box = crt_box(ref, ax + dx - cx, ay + dy - cy, d, grow)
                    if not INNER.contains(box): why["edge"] += 1
                    elif box.intersects(FORBID): why["forbid"] += 1
                    else: why["occupied"] += 1
        raise SystemExit(f"no room for {ref} near ({ax:.1f}, {ay:.1f}); rejected: {why}; crtyd {g(ref)['crtyd']}, grow {grow}")
    s, ox, oy, d, sd = min(found)
    commit(ref, ox, oy, d, side=sd, grow=grow)


GROUPS = [
    # gimbal JST-SH: cable opening toward the gimbal cut-out. The opening is on the MOUNTING-TAB side (+y in the
    # footprint; the 3D model's housing is open there and walled behind the signal pads), hence 180 / 90. The CAD zones (98.5/198.5, 119.2) put the
    # signal pads on the cut-out edge and the mounting tabs on the trim tacts' pads, so: J6 on the bar left of the
    # left trims, J7 on the stem's right edge facing the right cut-out (the bar under it holds H4, trims and the ERM).
    ("gimbal L", "J6", (100.0, 121.0, 0), ["J18"]),     # rev H: pot-gimbal sockets below the cut-out, mouth down
    ("gimbal R", "J7", (205.0, 121.0, 0), ["J19"]),
    # (name, core, core position (body centre) + rotation or None if already placed, members)
    ("E28 bulk", "U9", None, ["C48", "C49", "C50"]),
    ("MCU", "U6", None, ["Y1", "C40", "C41", "Y2", "C42", "C43",          # crystals first: right at their pins
                         "C37", "C38", "C28", "C29", "C30", "C31", "C32", "C34", "C33", "C35", "C36", "C39", "R26", "TP6", "U11",
                         "R35", "R36", "R37", "R38", "C51", "C52", "C53", "C54", "C55", "C56", "TP11", "TP12"]),
    ("+3V3A filter", "FB1", (131.0, 107.5, 90), ["C21", "C22"]),
    ("SWD", "J4", (113.5, 128.0, 0), []),
    ("status LED", "D6", None, ["R27"]),
    ("USB", "J5", None, ["U7", "R28", "R29", "R30", "R31", "C44", "D13"]),
    ("microSD", "J15", None, ["R39", "R40", "R41", "R42", "R43", "R44", "R45"]),
    ("ESP32", "U8", None, ["C45", "C46", "R32", "C47", "R33", "TP7", "TP8", "TP9", "TP10"]),
    ("ELRS LED", "D7", None, ["R34"]),
    ("OLED", "J14", None, ["C59", "C60", "C61"]),
    ("encoder", "EN1", None, ["C57", "C58"]),
    ("trainer", "J16", None, ["D12", "R46", "R47"]),
    ("buck RF", "U5", (160.0, 91.5, 0), ["L3", "C23", "C24", "C25", "C26", "C27", "R24", "R25", "R23", "TP4"]),
    ("buck 3V3", "U4", (160.0, 100.0, 0), ["L2", "C15", "C16", "C17", "C18", "C19", "C20", "R21", "R22", "R19", "R20", "TP3"]),
    ("power path", "Q1", (141.0, 95.0, 0), ["C67", "R55", "D11", "C14", "R15", "Q2", "R16", "D4", "R18", "C11", "D1", "D3",
                                            "TP1", "TP2", "R11", "R12", "C12"]),
    # XT60 input protection (rev H): TVS at the connector pins, then the over-voltage cut-off and the VEXT_IN sense
    ("XT60 input", "D8", (111.0, 131.0, 0), ["Q3", "D9", "Q4", "R52", "R53", "R54", "D10", "D2", "R13", "R14", "C13"]),
    ("protection", "U2", (213.0, 122.0, 0), ["U1", "R1", "R2", "R3", "C1", "C2"]),   # right bar, the old ERM spot
    ("charger", "U3", (204.0, 139.0, 0), ["L1", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10",
                                          "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R17"]),
    ("audio", "U10", (111.5, 137.0, 0), ["FB2", "C62", "C63", "C64", "C65", "C66", "R48", "R49", "R50", "R51"]),
    ("speaker pads", "J17", (SPK_XY[0] + 4.5, SPK_XY[1], 0), []),          # beside the speaker (placement.csv)
    ("charge TP", "TP5", (186.0, 136.0, 0), []),
    ("pack reverse protection", "J1", None, ["Q5", "R56"]),     # at the holder's negative tab
    ("RTC supply", "U11", None, ["C68", "C69", "C70"]),
]
GROW_IC, GROW_P = 0.5, 0.25       # courtyard growth: ~1.2 mm round ICs/inductors, ~0.6 mm between passives (routing room)
tree, treeB = STRtree(occ), STRtree(occB)
for name, core, pos, members in GROUPS:
    if pos is not None:
        x, y, d = pos
        rots = (d,) if core in ("J6", "J7") else (d, (d + 90) % 360)
        pack(core, x, y, rots=rots, grow=GROW_IC if core.startswith(("U", "Q")) else GROW_P)
    for ref in members:
        a = anchor_for(ref, core)
        if a is None:
            p = plan[core]; a = (p["x"], p["y"])
        grow = GROW_IC if ref[0] in "UQL" else GROW_P
        pack(ref, *a, grow=grow, rots=(0,) if ref in ("J18", "J19") else (0, 90, 180, 270))

missing = sorted(set(C) - set(plan), key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)))
if missing:
    raise SystemExit(f"not placed: {missing}")
json.dump(dict(plan=plan, antenna_keepout=list(ANT.bounds)), open(os.path.join(HERE, "placement_plan.json"), "w"), indent=1)
print("placed", len(plan), "parts")
