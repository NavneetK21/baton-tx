"""Write the custom footprints into kicad/baton.pretty.

Origin of every footprint = body centre (placement.csv gives body centres for the fixed parts).

U9  E28-2G4M27SX   from the EBYTE E28-2G4M27SX user manual (docs/datasheet/, chapter 3 drawing):
                   body 16.0 x 20.0 x 2.9; 16 castellated pads, 1.27 pitch; pad 1 centre 2.69 from the top edge;
                   1-8 down the left side, 16-9 down the right side (top view); castellation 0.80 wide, 1.00 deep.
                   Land: 0.80 x 1.40, from 1.00 inside the body edge to 0.40 outside it (hand-solderable; 0.4 keeps D6 clear).

PLACEHOLDERS (no datasheet / measurement yet): body size from cad/layout.py; PAD GEOMETRY IS NOT FROM A DATASHEET.
Each one carries a "PLACEHOLDER" note on F.Fab and in its description. Replace before routing:
  J1  BatteryHolder_18650x2_SMD_78x40   measure the Robu 130215 / Robocraze TIFPS0122 holder
  J3  XT60PT-M                          need the Amass XT60PT-M drawing (pin diameter, pins per contact)
  EN1 MouseEncoder_5mm_TTC              measure the TTC/Kailh encoder (pin pitch, legs, shaft height)
  SW6 SW_Tact_4x4x1.5_SMD               need the chosen 4x4x1.5 tact's datasheet
  J16 Jack_3.5mm_PJ-320A_SMD            measure the PJ-320A (pads, locating pegs)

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
             f'\t{attr}'] + self.items + [')']
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, self.name + ".kicad_mod"), "w", newline="\n") as fh:
            fh.write("\n".join(s) + "\n")
        print("wrote", self.name, sum(1 for i in self.items if "(pad " in i), "pads")


PH = "PLACEHOLDER pads - not from a datasheet"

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

# ---------------------------------------------------------------- J1 dual 18650 holder (PLACEHOLDER pads)
# body 40 (x) x 78 (y) from cad/layout.py HOLD_S; cells along y at x = +-9.65 (layout.py B1/B2).
# 2S in series: cell A + (VBAT) top / - (BAT_MID) bottom; cell B + (BAT_MID) bottom / - (BAT_N) top.
b = FP("BatteryHolder_18650x2_SMD_78x40", f"2x18650 SMD holder 78x40x15 (Robu 130215 / Robocraze TIFPS0122). {PH}: measure the real part.",
       "battery holder 18650 2S SMD PLACEHOLDER")
b.body(40.0, 78.0)
for num, (x, y) in {"1": (-9.65, -36.5), "2": (-9.65, 36.5), "3": (9.65, 36.5), "4": (9.65, -36.5)}.items():
    b.smd(num, x, y, 6.0, 4.0)
b.text("F.Fab", 0, 0, PH, 1.0)
b.text("F.SilkS", -9.65, -31.5, "+", 2.0)
b.text("F.SilkS", 9.65, -31.5, "-", 2.0)
b.text("F.Fab", 0, 3, "${REFERENCE}", 1.5)
b.write(ref_y=-40.5, val_y=40.5)

# ---------------------------------------------------------------- J3 XT60PT-M (PLACEHOLDER pads)
# body 16 (x) x 8.5 (y) from cad/layout.py; contact spacing 7.2 as every XT60. 1 = VEXT (+), 2 = GND (-).
x = FP("XT60PT-M", f"Amass XT60PT-M male, vertical PCB mount, through-hole. {PH}: need the Amass XT60PT-M drawing.",
       "XT60 XT60PT male vertical PLACEHOLDER", attr="tht")
x.body(16.0, 8.5)
x.tht("1", -3.6, 0, 3.6, 2.2, "rect")
x.tht("2", 3.6, 0, 3.6, 2.2)
x.text("F.SilkS", -3.6, -3.0, "+", 1.5)
x.text("F.Fab", 0, 2.6, PH, 0.5)
x.write(ref_y=-5.5, val_y=5.5)

# ---------------------------------------------------------------- EN1 mouse encoder (PLACEHOLDER pads)
# body 5 (x, along the shaft) x 12.4 (y) from cad/layout.py; pins 1 A, 2 C, 3 B.
n = FP("MouseEncoder_5mm_TTC", f"TTC/Kailh 5 mm mouse scroll encoder, shaft along x, 3 pins + 2 legs. {PH}: measure the encoder.",
       "mouse encoder scroll wheel TTC Kailh PLACEHOLDER", attr="tht")
n.body(5.0, 12.4)
for i, num in enumerate(("1", "2", "3")):
    n.tht(num, 0, (i - 1) * 2.5, 1.6, 0.9, "rect" if num == "1" else "circle")
for y in (-5.0, 5.0):
    n.tht("", 0, y, 2.0, 1.3)
n.text("F.Fab", 0, -7.2, "PLACEHOLDER", 0.5)
n.write(ref_y=-7.8, val_y=7.8)

# ---------------------------------------------------------------- SW6 4x4x1.5 tact (PLACEHOLDER pads)
s = FP("SW_Tact_4x4x1.5_SMD", f"4x4x1.5 mm SMD tact switch (wheel click). {PH}: need the chosen part's datasheet.",
       "tact switch 4x4 SMD PLACEHOLDER")
s.body(4.0, 4.0, silk=False, crtyd=False)
for num, (px, py) in (("1", (-2.6, -1.5)), ("1", (2.6, -1.5)), ("2", (-2.6, 1.5)), ("2", (2.6, 1.5))):
    s.smd(num, px, py, 1.0, 0.8)
s.rect("F.CrtYd", -3.35, -2.25, 3.35, 2.25, 0.05)
s.text("F.Fab", 0, 0, "PH", 0.5)
s.write(ref_y=-3.2, val_y=3.2)

# ---------------------------------------------------------------- J16 PJ-320A (PLACEHOLDER pads)
# body 6 (x) x 12 (y) from cad/layout.py; barrel opening at -y (board top edge). 1 tip, 2 ring, 3 sleeve.
j = FP("Jack_3.5mm_PJ-320A_SMD", f"PJ-320A 3.5 mm SMD jack, barrel toward -y. {PH}: measure the jack.",
       "audio jack 3.5mm PJ-320A SMD PLACEHOLDER")
j.body(6.0, 12.0)
j.smd("1", -3.6, 3.5, 1.6, 1.2)
j.smd("2", 3.6, 1.0, 1.6, 1.2)
j.smd("3", 3.6, -3.5, 1.6, 1.2)
j.text("F.Fab", 0, 0, "PLACEHOLDER", 0.5)
j.text("F.Fab", 0, -5.2, "barrel", 0.5)
j.write(ref_y=-7.0, val_y=7.0)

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
#  - thermal-pad vias 0.2 -> 0.3 mm drill (fab's standard minimum)
import re as _re
_src = open(os.path.join(STOCK_DIR := os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints"),
                         "RF_Module.pretty", "ESP32-WROOM-32.kicad_mod"), encoding="utf-8").read()
_t = _src.replace('(footprint "ESP32-WROOM-32"', '(footprint "ESP32-WROOM-32E"', 1)
_t = _re.sub(r'\(descr "[^"]*"\)', '(descr "ESP32-WROOM-32E module, stock RF_Module:ESP32-WROOM-32 adapted for Baton TX: module courtyard, '
             'antenna keep-out +-9.5 mm to past the board edge, 0.3 mm thermal vias (pcb/make_footprints.py)")', _t, count=1)
_t = _re.sub(r'\t\(fp_line\n(?:\t\t.*\n)*?\t\)\n', lambda m: "" if '(layer "F.CrtYd")' in m.group(0) else m.group(0), _t)
_t = _re.sub(r'(\(zone\b.*?\(pts\s*)\(xy [^)]*\)\s*\(xy [^)]*\)\s*\(xy [^)]*\)\s*\(xy [^)]*\)',
             r'\1(xy -9.5 -9.8) (xy 9.5 -9.8) (xy 9.5 -30.74) (xy -9.5 -30.74)', _t, count=1, flags=_re.S)
_t = _t.replace("(drill 0.2)", "(drill 0.3)")
_crt = ('\t(fp_rect (start -9.75 -16.24) (end 9.75 10.51) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") '
        f'(uuid "{u("ESP32", "crtyd")}"))\n')
_t = _t.replace("\t(fp_text user", _crt + "\t(fp_text user", 1) if "\t(fp_text user" in _t else _t.rstrip()[:-1] + _crt + ")\n"
open(os.path.join(OUT, "ESP32-WROOM-32E.kicad_mod"), "w", encoding="utf-8", newline="\n").write(_t)
print("wrote ESP32-WROOM-32E (adapted stock)")
