"""Write the custom footprints into kicad/baton.pretty.

Origin of every footprint = body centre (placement.csv gives body centres for the fixed parts).

U9  E28-2G4M27SX   from the EBYTE E28-2G4M27SX user manual (docs/datasheet/, chapter 3 drawing):
                   body 16.0 x 20.0 x 2.9; 16 castellated pads, 1.27 pitch; pad 1 centre 2.69 from the top edge;
                   1-8 down the left side, 16-9 down the right side (top view); castellation 0.80 wide, 1.00 deep.
                   Land: 0.80 x 1.40, from 1.00 inside the body edge to 0.40 outside it (hand-solderable; 0.4 keeps D6 clear).

PLACEHOLDERS (no datasheet / measurement yet): body size from cad/layout.py; PAD GEOMETRY IS NOT FROM A DATASHEET.
Each one carries a "PLACEHOLDER" note on F.Fab and in its description. Replace before routing:

J3 (XT60PW-M right-angle) and SW6 (6x6x4.3 THT) use stock KiCad footprints since rev H.

Run:  python pcb/make_footprints.py
"""
import os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "kicad", "baton.pretty")
NS = uuid.UUID("6b1d4f3e-6a0e-4c1a-9a51-0b5a7d1e2c01")


def u(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


def f(v):
    return f"{v:.4f}".rstrip("0").rstrip(".")


class FP:
    def __init__(self, name, descr, tags, attr="smd"):
        self.name, self.descr, self.tags, self.attr, self.items = name, descr, tags, attr, []

    def rect(self, layer, x0, y0, x1, y1, w=0.1):
        self.items.append(f'\t(fp_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width {f(w)}) (type solid)) (fill none) (layer "{layer}") (uuid "{u(self.name, "r", len(self.items))}"))')

    def line(self, layer, x0, y0, x1, y1, w=0.12):
        self.items.append(f'\t(fp_line (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width {f(w)}) (type solid)) (layer "{layer}") (uuid "{u(self.name, "l", len(self.items))}"))')

    def circle(self, layer, x, y, r, w=0.12):
        self.items.append(f'\t(fp_circle (center {f(x)} {f(y)}) (end {f(x + r)} {f(y)}) (stroke (width {f(w)}) (type solid)) (fill none) (layer "{layer}") (uuid "{u(self.name, "c", len(self.items))}"))')

    def text(self, layer, x, y, s, size=0.8):
        self.items.append(f'\t(fp_text user "{s}" (at {f(x)} {f(y)}) (layer "{layer}") (uuid "{u(self.name, "t", len(self.items))}")\n\t\t(effects (font (size {f(size)} {f(size)}) (thickness {f(size * 0.15)}))))')

    def smd(self, num, x, y, w, h, shape="roundrect"):
        rr = " (roundrect_rratio 0.25)" if shape == "roundrect" else ""
        self.items.append(f'\t(pad "{num}" smd {shape} (at {f(x)} {f(y)}) (size {f(w)} {f(h)}) (layers "F.Cu" "F.Paste" "F.Mask"){rr} (uuid "{u(self.name, "p", num, x, y)}"))')

    def tht(self, num, x, y, d, drill, shape="circle"):
        self.items.append(f'\t(pad "{num}" thru_hole {shape} (at {f(x)} {f(y)}) (size {f(d)} {f(d)}) (drill {f(drill)}) (layers "*.Cu" "*.Mask") (uuid "{u(self.name, "p", num, x, y)}"))')

    def body(self, w, h, court=0.25, silk=True, pin1=None, crtyd=True):
        """fab + courtyard (+ silk) for a body w x h centred on the origin."""
        self.rect("F.Fab", -w / 2, -h / 2, w / 2, h / 2)
        c = court
        if crtyd:
            self.crt = [-w / 2 - c, -h / 2 - c, w / 2 + c, h / 2 + c]       # grown to cover the pads in write()
        if silk:
            s = 0.11
            self.rect("F.SilkS", -w / 2 - s, -h / 2 - s, w / 2 + s, h / 2 + s, 0.12)
        if pin1:
            self.circle("F.SilkS", pin1[0], pin1[1], 0.25)

    def write(self, ref_y=-3.0, val_y=3.0):
        crt = getattr(self, "crt", None)
        if crt:
            import re as _r
            for m in _r.finditer(r'\(pad "[^"]*" \w+ \w+ \(at ([-\d.]+) ([-\d.]+)\) \(size ([-\d.]+) ([-\d.]+)\)', "\n".join(self.items)):
                x, y, w, h = map(float, m.groups())
                crt = [min(crt[0], x - w / 2 - 0.25), min(crt[1], y - h / 2 - 0.25), max(crt[2], x + w / 2 + 0.25), max(crt[3], y + h / 2 + 0.25)]
            self.rect("F.CrtYd", *crt, 0.05)
        attr = {"smd": "(attr smd)", "tht": "(attr through_hole)"}[self.attr]
        if self.name.startswith("NPTH_"):
            attr = "(attr board_only exclude_from_pos_files exclude_from_bom)"
        s = [f'(footprint "{self.name}"', '\t(version 20240108)', '\t(generator "baton_make_footprints")', '\t(layer "F.Cu")',
             f'\t(descr "{self.descr}")', f'\t(tags "{self.tags}")',
             f'\t(property "Reference" "REF**" (at 0 {f(ref_y)} 0) (layer "F.SilkS") (uuid "{u(self.name, "ref")}")\n\t\t(effects (font (size 1 1) (thickness 0.15))))',
             f'\t(property "Value" "{self.name}" (at 0 {f(val_y)} 0) (layer "F.Fab") (uuid "{u(self.name, "val")}")\n\t\t(effects (font (size 1 1) (thickness 0.15))))',
             f'\t{attr}'] + self.items + ([f'\t(model "${{KIPRJMOD}}/baton.3dshapes/{self.name}.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))']
                                           if self.name in MODELS else []) + [')']
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, self.name + ".kicad_mod"), "w", newline="\n") as fh:
            fh.write("\n".join(s) + "\n")
        print("wrote", self.name, sum(1 for i in self.items if "(pad " in i), "pads")


PH = "PLACEHOLDER pads - not from a datasheet"
MODELS = {"MouseEncoder_TTC_H9-16", "Jack_3.5mm_PJ-327A0_SMD", "microSD_TF-01A", "E28-2G4M27SX", "BatteryHolder_18650x2_SMD_78x40", }   # pcb/make_3d.py

# ---------------------------------------------------------------- U9 E28-2G4M27SX (from the EBYTE manual)
e = FP("E28-2G4M27SX", "EBYTE E28-2G4M27SX SX1281 2.4 GHz module, 16x20x2.9 mm, 16 castellated pads, 1.27 mm pitch. "
       "Source: EBYTE E28-2G4M27SX user manual, chapter 3. U.FL (IPX) on the module, bottom end in top view.",
       "EBYTE E28 SX1281 LoRa 2.4GHz module castellated")
W, H, P, Y1 = 16.0, 20.0, 1.27, -10.0 + 2.69
IN, OUTX, PW = 1.00, 0.40, 0.80
PL = IN + OUTX
for i in range(8):
    y = Y1 + i * P
    e.smd(str(i + 1), -W / 2 + (IN - OUTX) / 2, y, PL, PW)        # left: 1..8 downwards
    e.smd(str(16 - i), W / 2 - (IN - OUTX) / 2, y, PL, PW)        # right: 16..9 downwards
e.rect("F.Fab", -W / 2, -H / 2, W / 2, H / 2)
e.rect("F.CrtYd", -W / 2 - OUTX - 0.25, -H / 2 - 0.25, W / 2 + OUTX + 0.25, H / 2 + 0.25, 0.05)
# silk: top and bottom edges only (the sides are pads), pin-1 dot outside the body
e.line("F.SilkS", -W / 2 - 0.11, -H / 2 - 0.11, W / 2 + 0.11, -H / 2 - 0.11)
e.line("F.SilkS", -W / 2 - 0.11, H / 2 + 0.11, W / 2 + 0.11, H / 2 + 0.11)
e.line("F.SilkS", -W / 2 - 0.11, -H / 2 - 0.11, -W / 2 - 0.11, Y1 - 0.9)
e.line("F.SilkS", W / 2 + 0.11, -H / 2 - 0.11, W / 2 + 0.11, Y1 - 0.9)
e.line("F.SilkS", -W / 2 - 0.11, Y1 + 7 * P + 0.9, -W / 2 - 0.11, H / 2 + 0.11)
e.line("F.SilkS", W / 2 + 0.11, Y1 + 7 * P + 0.9, W / 2 + 0.11, H / 2 + 0.11)
e.circle("F.SilkS", -W / 2 - 1.2, Y1, 0.25)
# U.FL (IPX) position scaled from the manual's drawing (approximate, for orientation only)
e.rect("F.Fab", 4.5 - 1.3, 7.6 - 1.3, 4.5 + 1.3, 7.6 + 1.3)
e.text("F.Fab", 4.5, 7.6, "IPX", 0.6)
e.text("F.Fab", 0, 0, "${REFERENCE}", 1.0)
e.write(ref_y=-11.2, val_y=11.2)

# ---------------------------------------------------------------- J1 dual 18650 SMT holder (vendor drawing, rev H)
# "2 X 18650 Cell Lithium Ion Battery Holder SMT SMD Socket" drawing: body 77.10 x 39.90 x 15.00, 86.00 over the tabs;
# PCB layout: pads 7.34 long, centres 78.66 apart lengthwise and +-9.55 across; 2 x dia 3.20 holes +-27.70 on the centreline;
# dia 1.50 locating-peg hole at 35.90 along / 17.40 across. Pad width across (6.5) is scaled from the drawing, not dimensioned.
# Drawing (X along, Y across, top view) -> footprint: x = -Y, y = X. Cells along y. 2S: VBAT + BAT_N at -y, BAT_MID x2 at +y.
b = FP("BatteryHolder_18650x2_SMD_78x40", "2x18650 SMT holder 77.1 x 39.9 x 15 (86.0 over the tabs), generic (Robu/Zbotic), "
       "from the vendor drawing; pad width 6.5 scaled. All four contacts are identical springs: + / - marked in each slot.",
       "battery holder 18650 2S SMD")
b.body(39.9, 77.1, crtyd=False)
for num, (x, y) in {"1": (-9.55, -39.33), "4": (9.55, -39.33), "2": (-9.55, 39.33), "3": (9.55, 39.33)}.items():
    b.smd(num, x, y, 6.5, 7.34, "rect")
# the two dia 3.20 holes are the holder's optional screw holes (no pegs there in the side view); not drilled: on this board
# they would land under the E28 and the microSD. The holder is held by its solder tabs, its peg and the case.
b.items.append(f'\t(pad "" np_thru_hole circle (at -17.4 35.9) (size 1.5 1.5) (drill 1.5) (layers "*.Cu" "*.Mask") (uuid "{u(b.name, "peg")}"))')
b.crt = [-20.2, -43.25, 20.2, 43.25]
# all four contacts are identical leaf springs (holder is not polarised): polarity comes only from this wiring, so mark it
# big inside each slot -- the slots are open-bottomed, the board is visible while inserting cells. Cell A (pads 1-2) + at -y;
# cell B (pads 3-4) + at +y.
for x, y, s in ((-9.55, -33.0, "+"), (-9.55, 33.0, "-"), (9.55, 33.0, "+"), (9.55, -33.0, "-")):
    b.text("F.SilkS", x, y, s, 4.0)
b.text("F.SilkS", -9.55, 0, "CELL A", 1.5)
b.text("F.SilkS", 9.55, 0, "CELL B", 1.5)
b.text("F.Fab", 0, 0, "${REFERENCE}", 1.5)
b.write(ref_y=-44.5, val_y=44.5)

# ---------------------------------------------------------------- EN1 mouse scroll encoder, TTC (H 9/10/11/12/14/16)
# TTC mouse-encoder drawing (FacFox selection guide): 3 pins A / C / B in dia 1.00 holes at 2.50 pitch; 2 mounting legs in
# 1.80 (along the pin row) x 2.10 slots, 10.80 apart, leg row 2.00 off the pin row; body 10.40 wide (11.60 over the legs);
# H = shaft-centre height above the board. Pin row along y, shaft along x. The drawing's front view does not show which
# side of the pin row the legs sit: here they are at +x (toward the wheel) -- turn EN1 180 deg if the part is the other way.
n = FP("MouseEncoder_TTC_H9-16", "TTC mouse scroll encoder (H 9-16 mm), pins A/C/B at 2.50, legs 10.80 apart in 1.8x2.1 slots "
       "(TTC drawing); shaft along x", "mouse encoder scroll wheel TTC Kailh", attr="tht")
for i, num in enumerate(("1", "2", "3")):
    n.tht(num, 0, (i - 1) * 2.5, 1.6, 1.0, "rect" if num == "1" else "circle")
for y in (-5.40, 5.40):
    n.items.append(f'\t(pad "" thru_hole oval (at 2.0 {f(y)}) (size 2.6 2.3) (drill oval 2.1 1.8) (layers "*.Cu" "*.Mask") (uuid "{u(n.name, "leg", y)}"))')
n.rect("F.Fab", -2.5, -5.2, 2.5, 5.2)
n.crt = [-2.75, -6.8, 3.6, 6.8]
n.text("F.Fab", 0, -6.4, "${REFERENCE}", 0.6)
n.write(ref_y=-7.6, val_y=7.6)

# ---------------------------------------------------------------- J16 3.5 mm jack XKB PJ-327A0-SMT (LCSC C381135)
# Geometry from LCSC's EasyEDA footprint, checked against the XKB drawing PJ-327AX-SMT: body 12.0 x 6.1 x 4.5 with a 2.0 mm
# dia 5.0 nose (barrel at -x, centre 2.25 above the board); 2 x dia 1.1 peg holes 6.0 apart. XKB pins -> ours:
# 3 tip -> 1, 2 ring -> 2, 4 sleeve -> 3, 5 tip switch -> 4, 6 ring switch -> 5.
j = FP("Jack_3.5mm_PJ-327A0_SMD", "3.5 mm SMT jack XKB PJ-327A0-SMT (LCSC C381135), barrel toward -x. Pins: 1 tip, 2 ring, 3 sleeve, "
       "4/5 tip/ring switches (XKB 3/2/4/5/6)", "audio jack 3.5mm PJ-327A0 SMT")
# J3d: pads re-drawn from the XKB drawing PJ-327AX-SMT rev A1 (2024-07-30, "dimension correction"): 5 pads 1.40 x 1.95,
# 1.75 / 3.60 / 5.70 and 2.65 / 6.50 from the barrel face, rows 7.67 apart, 2 x dia 1.25 peg holes on the centre line.
# Our pin -> A1 pin: 1 tip -> 1, 2 ring -> 4, 3 sleeve -> 2, 4 tip switch -> 3, 5 ring switch -> 5 (A1 shows the 5-4 switch).
for num, (x, y) in {"1": (-3.70, 3.83), "2": (2.80, 3.83), "3": (-4.60, -3.83), "4": (-1.00, -3.83), "5": (4.70, -3.83)}.items():
    j.smd(num, x, y, 1.40, 1.95, "rect")
for x in (-3.50, 2.66):
    j.items.append(f'\t(pad "" np_thru_hole circle (at {f(x)} 0) (size 1.25 1.25) (drill 1.25) (layers "*.Cu" "*.Mask") (uuid "{u(j.name, "peg", x)}"))')
j.rect("F.Fab", -6.35, -3.0, 5.65, 3.1)
j.rect("F.Fab", -8.43, -2.5, -6.35, 2.5)
j.line("F.SilkS", -6.46, -2.4, -6.46, 2.5); j.line("F.SilkS", 5.76, -1.7, 5.76, 1.7)
j.crt = [-8.68, -5.25, 6.0, 5.25]
j.text("F.Fab", 0, 0, "${REFERENCE}", 0.8)
j.write(ref_y=-6.2, val_y=6.2)

# ---------------------------------------------------------------- J15 microSD push-push, Korean Hroparts TF-01A (LCSC C91145)
# Geometry from LCSC's EasyEDA footprint for C91145, checked against the Hroparts TF-01A drawing (2014/9/29): 9 contacts
# 0.70 x 1.30 at 1.10 pitch (LCSC had 0.60 wide; the drawing says 9-0.70), 2 x dia 1.00 post holes 8.00 apart, shell tabs
# 2 x 2.00 and 2 x 1.40 long. Body 14.74 x 14.5 x 1.85 (JLCPCB spec). Card enters at +y (side away from the contacts);
# latched, it sits ~1.3 mm past the mouth (drawing, approximate). Pins 1-8 card, 9 = card detect, SH = shell (GND).
m = FP("microSD_TF-01A", "Push-push microSD socket, Korean Hroparts TF-01A (LCSC C91145), 14.7 x 14.5 x 1.85 mm, card detect. "
       "LCSC footprint checked against the Hroparts drawing (pcb/make_footprints.py)", "microSD TF push-push TF-01A")
for i in range(8):
    m.smd(str(i + 1), 2.24 - i * 1.10, -5.28, 0.70, 1.30, "rect")
m.smd("9", -6.56, -5.28, 0.70, 1.30, "rect")
for (x, y, w, h) in ((-7.76, -4.43, 1.2, 1.4), (6.92, -4.43, 1.2, 1.4), (-7.76, 5.28, 1.2, 2.0), (7.76, 5.28, 1.2, 2.0)):
    m.smd("SH", x, y, w, h, "rect")
for x in (-4.95, 3.05):
    m.items.append(f'\t(pad "" np_thru_hole circle (at {f(x)} 5.57) (size 1.0 1.0) (drill 1.0) (layers "*.Cu" "*.Mask") (uuid "{u(m.name, "post", x)}"))')
m.rect("F.Fab", -7.37, -4.93, 7.37, 9.58)
m.rect("F.Fab", -5.5 - 1.6, 9.58, 5.5 - 1.6, 10.9)                 # latched card end (approx.)
m.line("F.SilkS", -7.48, -3.3, -7.48, 4.0); m.line("F.SilkS", 7.48, -3.3, 7.48, 4.0)
m.line("F.SilkS", -7.48, 6.6, -7.48, 9.69); m.line("F.SilkS", -7.48, 9.69, 7.48, 9.69); m.line("F.SilkS", 7.48, 6.6, 7.48, 9.69)
m.crt = [-7.62, -5.18, 7.62, 9.83]
m.text("F.Fab", 0, 2.0, "${REFERENCE}", 1.0)
m.write(ref_y=-7.2, val_y=11.6)

# ---------------------------------------------------------------- NPTH holes for the case (board-only, no BOM / CPL)
for d, what in ((2.4, "M2 case screw clearance"), (2.0, "locating pin")):
    h = FP(f"NPTH_{d:.1f}mm", f"{what}: NPTH drill {d} mm, keep-outs are rule areas on the board", "NPTH hole case", attr="tht")
    h.items.append(f'\t(pad "" np_thru_hole circle (at 0 0) (size {f(d)} {f(d)}) (drill {f(d)}) (layers "*.Cu" "*.Mask") (uuid "{u(h.name, "p")}"))')
    h.circle("F.Fab", 0, 0, d / 2, 0.1)
    h.write(ref_y=-2.5, val_y=2.5)

# ---------------------------------------------------------------- U8 ESP32-WROOM-32E: stock footprint, adapted
# Stock RF_Module:ESP32-WROOM-32 with three changes:
#  - courtyard = the module (+0.5 mm); the stock courtyard also enclosed Espressif's 48 x 21 mm clearance box,
#    which cannot fit this board (microSD, wheel click and battery holder are inside it)
#  - antenna keep-out (all copper layers, no tracks/vias/pads/pour/footprints) = antenna section width +-9.5 mm,
#    from the antenna end of the module to 21 mm past it (past the board edge)
#  - thermal-pad vias removed: no via in pad (owner); pad 39 reaches In1 GND through vias beside it
import re as _re
_src = open(os.path.join(STOCK_DIR := os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints"),
                         "RF_Module.pretty", "ESP32-WROOM-32.kicad_mod"), encoding="utf-8").read()
_t = _src.replace('(footprint "ESP32-WROOM-32"', '(footprint "ESP32-WROOM-32E"', 1)
_t = _re.sub(r'\(descr "[^"]*"\)', '(descr "ESP32-WROOM-32E module, stock RF_Module:ESP32-WROOM-32 adapted for Baton TX: module courtyard, '
             'antenna keep-out +-9.5 mm to past the board edge, no vias in the GND pad (pcb/make_footprints.py)")', _t, count=1)
_t = _re.sub(r'\t\(fp_line\n(?:\t\t.*\n)*?\t\)\n', lambda m: "" if '(layer "F.CrtYd")' in m.group(0) else m.group(0), _t)
_t = _re.sub(r'(\(zone\b.*?\(pts\s*)\(xy [^)]*\)\s*\(xy [^)]*\)\s*\(xy [^)]*\)\s*\(xy [^)]*\)',
             r'\1(xy -9.5 -9.8) (xy 9.5 -9.8) (xy 9.5 -30.74) (xy -9.5 -30.74)', _t, count=1, flags=_re.S)
_t = _re.sub(r'\t\(pad "39" thru_hole circle\n(?:\t\t.*\n)*?\t\)\n', "", _t)   # no via in pad (owner): GND vias go beside pad 39 when routing
_crt = ('\t(fp_rect (start -9.75 -16.24) (end 9.75 10.51) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") '
        f'(uuid "{u("ESP32", "crtyd")}"))\n')
_t = _t.replace("\t(fp_text user", _crt + "\t(fp_text user", 1) if "\t(fp_text user" in _t else _t.rstrip()[:-1] + _crt + ")\n"
open(os.path.join(OUT, "ESP32-WROOM-32E.kicad_mod"), "w", encoding="utf-8", newline="\n").write(_t)
print("wrote ESP32-WROOM-32E (adapted stock)")
