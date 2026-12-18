"""Rev J placement list: every case-fixed or pre-placed part with its schematic reference, side and position.

Refs are found from the nets each part connects to (kicad/intended_netlist.json), so the list stays right when the schematic
is regenerated. Positions come from cad/layout.py (case-fixed bodies) and pcb/rev_j/board_in_case.json (holder, wire pads).
Writes pcb/rev_j/placement.csv (replaces the rev H pcb/placement.csv for this board).
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "cad")))
import layout as L

NET = json.load(open(os.path.join(HERE, "..", "kicad", "intended_netlist.json")))
B = json.load(open(os.path.join(HERE, "rev_j", "board_in_case.json")))
C = {d["id"]: d for d in L.C}
k = lambda x, y: (round(148.5 + x, 3), round(60.0 - y, 3))


def ref_on(net, prefix):
    pin = None
    if "@" in net:
        net, pin = net.split("@")
    refs = sorted({r for r, pn in NET[net] if r.rstrip("0123456789") == prefix and (pin is None or pn == pin)})
    if len(refs) != 1:
        raise SystemExit(f"net {net}: expected one {prefix}, got {refs}")
    return refs[0]


# layout id -> (net that identifies the part, ref prefix, rotation hint, note)
MAP = [
    ("K1", "KEY_SYS", "SW", "", "SYS key 6x6x5 THT"), ("K2", "KEY_MDL", "SW", "", "MDL key"), ("K3", "KEY_TELE", "SW", "", "TELE key"),
    ("K4", "KEY_RTN", "SW", "", "RTN key"), ("KU", "KEY_UP", "SW", "", "UP key"), ("KE", "KEY_ENTER", "SW", "", "ENTER key"),
    ("KD", "KEY_DOWN", "SW", "", "DOWN key"),
    ("TL", "TRIM_L_C", "SW", "", "left 5-way trim"), ("TR", "TRIM_R_C", "SW", "", "right 5-way trim (footprint still to make)"),
    ("PFL", "POT1", "RV", "", "left face pot RK09K"), ("PFR", "POT2", "RV", "", "right face pot RK09K"),
    ("SD", "POT3", "RV", "", "SD dial pot, wheel rim out through the top-right corner"),
    ("PWRt", "PWR_BTN", "SW", "", "power tact 6x6x5 SMD under the lit cap"),
    ("LB", "ESP_LED_A", "D", "", "blue 0805 under the LB light pipe"),
    ("USBT", "VBUS_D", "J", "", "top USB-C data/charge, HRO TYPE-C-31-M-12 top-mount, mouth flush with the board edge"),
    ("USBB", "VBUS_C", "J", "", "bottom USB-C charge-only, mouth flush with the board edge"),
    ("USD", "SD_DET", "J", "", "microSD TF-01A, card slot to the bottom edge"),
    ("JACK", "JACK_TIP", "J", "", "3.5 mm jack PJ-327A0, barrel to the bottom edge"),
    ("E28", "RF_BUSY@12", "U", "", "E28 radio module, U.FL toward the coax notch"),
    ("MCU", "OLED_CS", "U", "", "STM32H563 (zone centre; not case-fixed)"),
    ("OLEDh", "OLED_DC", "J", "", "OLED 1x7 SMD header"),
    ("ESP", "ESP_LED", "U", "180", "ESP32 antenna DOWN, pins 25-38 toward the board centre"),
]
FIXED = {"MCU": "zone"}
rows = []
for lid, net, pre, rot, note in MAP:
    d = C[lid]
    ref = ref_on(net, pre)
    x, y = d["c"][0], d["c"][1]
    w, h = (d["s"][0], d["s"][1]) if "s" in d else (2 * d["r"], 2 * d["r"])
    rows.append([ref, lid, "F", FIXED.get(lid, "fixed"), *k(x, y), round(x, 3), round(y, 3), round(w, 2), round(h, 2), rot, note])
# LG light pipe: red (charging) and green (on) 0805s side by side under one pipe
lg = C["LG"]["c"]
for net, dx, note in (("CHG_LED_A", -0.9, "red 0805 (charging) under the LG pipe"), ("LED_STATUS_A", 0.9, "green 0805 (on) under the LG pipe")):
    try:
        ref = ref_on(net, "D")
    except (SystemExit, KeyError):
        ref = "?"
    rows.append([ref, "LG", "F", "fixed", *k(lg[0] + dx, lg[1]), lg[0] + dx, lg[1], 0.8, 1.6, "90", note])
# battery holder and wire pads (back side)
bh = B["battery_holder"]
x0, y0, x1, y1 = bh["body_cad"]
rows.append(["BT1", "BATT_HOLDER", "B", "fixed", *k((x0 + x1) / 2, (y0 + y1) / 2), round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3),
             round(x1 - x0, 2), round(y1 - y0, 2), "90", "Keystone 1048; A+/B- (BAT+/BAT-) tabs at the bottom end; check pegs vs Keystone CAD"])
for p in B["wire_pads"]:
    rows.append([p["id"], "pads", "B", "fixed", *p["kicad"], *p["cad"], *p["size"], "", p["name"] + ": " + ", ".join(p["silkscreen"])])

out = os.path.join(HERE, "rev_j", "placement.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ref", "layout_id", "side", "position", "kicad_x", "kicad_y", "cad_x", "cad_y", "body_w", "body_h", "rot_hint", "note"])
    w.writerows(rows)
print(f"wrote {out}: {len(rows)} parts")
for r in rows:
    print(f"  {r[0]:5s} {r[1]:11s} {r[2]} {r[3]:5s} kicad ({r[4]:7.2f}, {r[5]:7.2f})  {r[11][:70]}")
