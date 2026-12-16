"""After importing an autorouted session: rip up what the In2 power planes replace or block, move a few parts to open
space, and rip up the routed copper they now sit on. Locked items (the GND fan-out) are never touched.
  1. unlocked tracks/vias on +3V3 / +3V3_RF (the In2 planes carry these now)
  2. every unlocked track on In2 (In2 becomes power planes)
  3. MOVES: each part goes to the nearest free courtyard spot from its anchor; unlocked tracks/vias under its new
     courtyard and tracks touching its pads are removed
  4. dangling unlocked vias and track stubs are cleaned up (repeated until nothing changes)
Board closed in KiCad:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/rip_and_move.py
"""
import math, os
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
src = open(os.path.join(HERE, "tidy_place.py"), encoding="utf-8").read().replace("os.path.dirname(os.path.abspath(__file__))", repr(HERE))
exec(src[:src.index("# 1. fixed moves")])            # b, fps, box_of, overlaps-free helpers, board_ok, ov, collide ...
mm, T = P.FromMM, P.ToMM
PLANE_NETS = {"+3V3", "+3V3_RF"}
POWER = {"VBAT", "BAT_MID", "BAT_N", "BAT_NEG", "VEXT", "VEXT_IN", "VSYS", "VSYS_SW", "VBUS_C", "VBUS_D", "CHG_LX", "CHG_VSYS",
         "BUCK1_SW", "BUCK2_SW"}
RAILS = {"+3V3", "+3V3_RF", "+3V3A", "+3V3_AUD"}
FAST = {"USB_DP", "USB_DM", "RF_MISO", "RF_MOSI", "RF_SCK", "RF_NSS", "RF_DIO1", "RF_DIO2", "RF_DIO3", "RF_BUSY", "RF_NRESET",
        "RF_TXEN", "RF_RXEN", "INTMOD_TX", "INTMOD_RX", "SD_D0", "SD_D1", "SD_D2", "SD_D3", "SD_CK", "SD_CLK", "SD_CMD",
        "OSC_IN", "OSC_OUT", "OSC32_IN", "OSC32_OUT", "SWDIO", "SWCLK", "SWO", "NRST", "OLED_SCK", "OLED_MOSI", "AUDIO_DAC",
        "AUD_F", "AUD_INP", "AUD_INN"}
MOVES = {"TP2": (176.0, 92.0), "TP3": (118.0, 104.0), "TP8": (176.0, 128.0), "TP9": (178.0, 131.0), "D4": (138.5, 89.5)}


def gone(items):
    for t in items:
        b.Remove(t)


tr = [t for t in b.GetTracks() if not t.IsLocked()]
base = lambda n: n.split("/")[-1]
OFF_IN2 = POWER | RAILS | FAST                 # hybrid: these leave In2 (slow signals stay there)
gone([t for t in tr if t.GetNetname() in PLANE_NETS or
      (t.Type() != P.PCB_VIA_T and t.GetLayer() == P.In2_Cu and base(t.GetNetname()) in OFF_IN2)])
P.SaveBoard(PCB, b); b = P.LoadBoard(PCB)
fps = {f.GetReference(): f for f in b.GetFootprints() if not f.GetReference().startswith("H")}
BOX = {}


def cbox(fp):
    r = fp.GetReference()
    if r not in BOX:
        BOX[r] = box_of(fp)
    return BOX[r]


moved = {}
for ref, (ax, ay) in MOVES.items():
    fp = fps[ref]; rr = 0.0; done = False
    while rr < 10 and not done:
        n = max(1, int(2 * math.pi * rr / 0.2))
        for k in range(n):
            x, y = ax + rr * math.cos(2 * math.pi * k / n), ay + rr * math.sin(2 * math.pi * k / n)
            bx = box_of(fp, x, y, 0.15)
            if any(o is not fp and collide(fp, o) and ov(bx, cbox(o)) for o in fps.values()) or not board_ok(bx, 0.5):
                continue
            lk = fp.IsLocked(); fp.SetLocked(False); fp.SetPosition(P.VECTOR2I(mm(x), mm(y))); fp.SetLocked(lk)
            BOX.pop(ref, None); moved[ref] = (round(x, 2), round(y, 2), bx); done = True; break
        rr += 0.2
    print(f"{ref}: " + (f"moved to {moved[ref][:2]}" if done else "no free spot"))


def seg_box(t, bx):
    x1, y1, x2, y2 = T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y)
    for i in range(21):
        x, y = x1 + (x2 - x1) * i / 20, y1 + (y2 - y1) * i / 20
        if bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]:
            return True
    return False


rip = []
for ref, (x, y, bx) in moved.items():
    for t in b.GetTracks():
        if t.IsLocked():
            continue
        if t.Type() == P.PCB_VIA_T:
            vx, vy = T(t.GetPosition().x), T(t.GetPosition().y)
            if bx[0] - 0.3 <= vx <= bx[2] + 0.3 and bx[1] - 0.3 <= vy <= bx[3] + 0.3:
                rip.append(t)
        elif seg_box(t, bx):
            rip.append(t)
gone(set(rip) if False else list({id(t): t for t in rip}.values()))
P.SaveBoard(PCB, b); b = P.LoadBoard(PCB)

# dangling clean-up with KiCad's own test for tracks (T-junctions count as connected) and, for vias, the layers on
# which a track of the same net ends on the via (within its radius) plus pads; stops if it would take 40 % of the routing
start = sum(1 for t in b.GetTracks() if not t.IsLocked())
for _ in range(30):
    b.BuildConnectivity(); conn = b.GetConnectivity()
    tracks = [t for t in b.GetTracks() if t.Type() != P.PCB_VIA_T]
    kill = [t for t in tracks if not t.IsLocked() and conn.TestTrackEndpointDangling(t, False)]
    for v in b.GetTracks():
        if v.Type() != P.PCB_VIA_T or v.IsLocked():
            continue
        r = v.GetWidth(P.F_Cu) / 2; pos = v.GetPosition(); layers = set()
        for t in tracks:
            if t.GetNetCode() == v.GetNetCode() and any((e - pos).EuclideanNorm() <= r for e in (t.GetStart(), t.GetEnd())):
                layers.add(t.GetLayer())
        on_pad = any(p.GetNetCode() == v.GetNetCode() and p.GetBoundingBox().Contains(pos) for p in b.GetPads())
        if len(layers) + (1 if on_pad else 0) < 2:
            kill.append(v)
    if not kill:
        break
    gone(list({id(t): t for t in kill}.values()))
    P.SaveBoard(PCB, b); b = P.LoadBoard(PCB)
    now = sum(1 for t in b.GetTracks() if not t.IsLocked())
    print(f"  clean-up pass: removed {len(kill)}, {now} routed items left")
    assert now > 0.6 * start, "clean-up would remove too much: stopped"
P.SaveBoard(PCB, b)
left = [t for t in b.GetTracks() if not t.IsLocked()]
print("routed copper kept:", sum(1 for t in left if t.Type() != P.PCB_VIA_T), "tracks,", sum(1 for t in left if t.Type() == P.PCB_VIA_T), "vias")
