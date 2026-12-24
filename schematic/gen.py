"""Generate the Baton TX main-board schematic (KiCad 7 format, hierarchical, embedded symbols),
plus BOM CSV, pin map and a netlist used for verification."""
import json, uuid, math, csv, os, re, collections
import symlib as SL

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "kicad"))
PROJECT = "baton_main"
NS = uuid.UUID("6f1c2a3e-4b5d-4c7e-9a10-112233445566")
os.makedirs(OUT, exist_ok=True)


def U(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


G = 2.54


def snap(v, g=G):
    return round(v / g) * g


# =====================================================================================================  symbols
SYM = {}


def reg(s):
    SYM[s.name] = s
    return s


FP = dict(
    R0402="Resistor_SMD:R_0402_1005Metric", R0603="Resistor_SMD:R_0603_1608Metric", R1206="Resistor_SMD:R_1206_3216Metric",
    C0402="Capacitor_SMD:C_0402_1005Metric", C0603="Capacitor_SMD:C_0603_1608Metric", C0805="Capacitor_SMD:C_0805_2012Metric",
    L4040="Inductor_SMD:L_Bourns-SRN4018", L6045="Inductor_SMD:L_Bourns_SRN6045TA", C1206="Capacitor_SMD:C_1206_3216Metric", FB0603="Inductor_SMD:L_0603_1608Metric", F1206="Fuse:Fuse_1206_3216Metric",
    SMA="Diode_SMD:D_SMA", SMB="Diode_SMD:D_SMB", SOD123="Diode_SMD:D_SOD-123", LED0603="LED_SMD:LED_0603_1608Metric", LED0805="LED_SMD:LED_0805_2012Metric",
    SOT23="Package_TO_SOT_SMD:SOT-23", SOT236="Package_TO_SOT_SMD:SOT-23-6", TP="TestPoint:TestPoint_Pad_D1.0mm",
)
for k in ("R", "C", "L", "FB", "F", "D", "DS", "TVS", "LED", "X2", "SW", "TP"):
    reg(SL.two_pin(k if k not in ("X2",) else "Crystal", {"R": "R", "C": "C", "L": "L", "FB": "FB", "F": "F", "D": "D", "DS": "D", "TVS": "D",
                                                        "LED": "D", "X2": "Y", "SW": "SW", "TP": "TP"}[k], k))
SYM["DS"] = SYM.pop("DS"); SYM["TVS"] = SYM.pop("TVS")
reg(SL.mosfet("NMOS", "Q")); reg(SL.mosfet("PMOS", "Q", ptype=True))
reg(SL.bat54c()); reg(SL.crystal4()); reg(SL.pot())
# J3d (owner): resistor arrays (convex 0603 packs, e.g. Yageo YC164 / YC124, Bourns CAY16): element k between pin k and pin (2n+1-k)
reg(SL.ic("R_Pack04", "RN", [(1, "1"), (2, "2"), (3, "3"), (4, "4")], [(8, "8"), (7, "7"), (6, "6"), (5, "5")], footprint="Resistor_SMD:R_Array_Convex_4x0603"))
reg(SL.ic("R_Pack02", "RN", [(1, "1"), (2, "2")], [(4, "4"), (3, "3")], footprint="Resistor_SMD:R_Array_Convex_2x0603"))
for n in (1, 2, 3, 4, 5, 6, 7, 8, 10):
    reg(SL.conn(n, ""))

# -- STM32H563VGT6 (1 MB flash; same die and LQFP-100 pinout as the H563VIT6, so the VIT6 pin data is used) from ST's open pin data
pins = json.load(open(os.path.join(HERE, "lib", "stm32h563vit_pins.json")))
pinmap = {p[0]: p for p in pins}


def short(n):
    n = n.split("(")[0].split("-")[0]
    return n


def mpin(num):
    p = pinmap[num]
    nm = short(p[1])
    if num == 12: nm = "PH0-OSC_IN"
    if num == 13: nm = "PH1-OSC_OUT"
    if num == 8: nm = "PC14-OSC32_IN"
    if num == 9: nm = "PC15-OSC32_OUT"
    t = {"Power": "power_in", "Reset": "input", "Boot": "input"}.get(p[2], "bidirectional")
    return (num, nm, t)


def port_pins(port):
    lst = [p for p in pins if p[2] == "I/O" and short(p[1]).startswith("P" + port) and p[0] not in (8, 9, 12, 13)]
    return sorted(lst, key=lambda p: int(re.sub(r"\D", "", short(p[1])) or 0))


left = [mpin(n) for n in (11, 28, 50, 75, 100, 73, 6, 22, 21, 48, 98)] + [None] + [mpin(n) for n in (14, 94, 12, 13, 8, 9)] + [None] + \
       [mpin(n) for n in (10, 27, 49, 74, 99, 19, 20)] + [None] + [mpin(p[0]) for p in port_pins("A")] + [None] + [mpin(p[0]) for p in port_pins("B")]
right = [mpin(p[0]) for p in port_pins("C")] + [None] + [mpin(p[0]) for p in port_pins("D")] + [None] + [mpin(p[0]) for p in port_pins("E")]
assert len([p for p in left + right if p]) == 100, len([p for p in left + right if p])
reg(SL.ic("STM32H563VGT6", "U", left, right, footprint="Package_QFP:LQFP-100_14x14mm_P0.5mm", min_w=25.4))

reg(SL.ic("ESP32-WROOM-32E", "U",
          [(2, "3V3", "power_in"), (3, "EN", "input"), None, (25, "IO0"), (24, "IO2"), (26, "IO4"), (29, "IO5"), (14, "IO12"), (16, "IO13"),
           (13, "IO14"), (23, "IO15"), (27, "IO16"), (28, "IO17"), None, (34, "RXD0"), (35, "TXD0"), None,
           (1, "GND", "power_in"), (15, "GND", "power_in"), (38, "GND", "power_in"), (39, "EPAD", "power_in")],
          [(30, "IO18"), (31, "IO19"), (33, "IO21"), (36, "IO22"), (37, "IO23"), (10, "IO25"), (11, "IO26"), (12, "IO27"), (8, "IO32"), (9, "IO33"),
           None, (4, "SENSOR_VP"), (5, "SENSOR_VN"), (6, "IO34"), (7, "IO35"), None, (21, "SD0"), (22, "SD1"), (17, "SD2"), (18, "SD3"),
           (19, "CMD"), (20, "CLK"), (32, "NC")], footprint="baton:ESP32-WROOM-32E", min_w=17.78))
reg(SL.ic("E28-2G4M27SX", "U",
          [(1, "VCC", "power_in"), None, (6, "NSS_CTS"), (5, "SCK_RTSN"), (4, "MOSI_RX"), (3, "MISO_TX"), None, (11, "NRESET"), (12, "BUSY"),
           (13, "DIO1"), (14, "DIO2"), (15, "DIO3")],
          [(9, "TX_EN"), (8, "RX_EN"), None, (2, "GND", "power_in"), (7, "GND", "power_in"), (10, "GND", "power_in"), (16, "GND", "power_in")],
          footprint="baton:E28-2G4M27SX", min_w=15.24))
reg(SL.ic("IP2326", "U",
          [(13, "VIN", "power_in"), (12, "EN"), None, (15, "LX"), (16, "LX"), (17, "LX"), (14, "BST"), None, (1, "DM"), (2, "DP"), None,
           (11, "ISET"), (3, "VSET"), (7, "TIME_SET"), (8, "VIN_UVSET"), (9, "VIN_OVSET"), (10, "CON_SEL"), (4, "NTC")],
          [(19, "VSYS"), (20, "VSYS"), (21, "VOUT"), (22, "VOUT"), None, (23, "VBATM"), (24, "VBAT_GND"), None, (5, "BAT_STAT"), (6, "LED"), None,
           (18, "PGND", "power_in"), (25, "EPAD", "power_in")],
          footprint="Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm", min_w=17.78))
reg(SL.ic("HY2120-CB", "U", [(5, "VDD", "power_in"), (4, "VC"), (6, "VSS", "power_in")], [(1, "OD"), (2, "OC"), (3, "CS")], footprint=FP["SOT236"]))
reg(SL.ic("FS8205A", "U", [(2, "S1"), (3, "S1"), (4, "G1")], [(1, "D"), (8, "D"), None, (5, "G2"), (6, "S2"), (7, "S2")],
          footprint="Package_SO:TSSOP-8_4.4x3mm_P0.65mm"))
reg(SL.ic("TPS54202", "U", [(3, "VIN", "power_in"), (5, "EN"), (4, "FB")], [(2, "SW"), (6, "BOOT"), (1, "GND", "power_in")], footprint=FP["SOT236"]))
reg(SL.ic("HT7533-1", "U", [(2, "VIN", "power_in")], [(3, "VOUT"), (1, "GND", "power_in")], footprint="Package_TO_SOT_SMD:SOT-89-3"))
reg(SL.ic("PESD5V0S2BT", "D", [(1, "K1"), (2, "K2")], [(3, "COM")], footprint=FP["SOT23"]))
reg(SL.ic("PNP", "Q", [(1, "B")], [(2, "E"), (3, "C")], footprint=FP["SOT23"]))
reg(SL.ic("TPS563201", "U", [(3, "VIN", "power_in"), (5, "EN"), (4, "VFB")], [(2, "SW"), (6, "VBST"), (1, "GND", "power_in")], footprint=FP["SOT236"]))
reg(SL.ic("PAM8302A", "U", [(6, "VDD", "power_in"), (1, "SD"), (3, "IN+"), (4, "IN-"), (2, "NC")], [(5, "VO+"), (8, "VO-"), None, (7, "GND", "power_in")],
          footprint="Package_SO:MSOP-8_3x3mm_P0.65mm"))
reg(SL.ic("USBLC6-2SC6", "U", [(1, "IO1"), (6, "IO1"), (5, "VBUS", "power_in")], [(3, "IO2"), (4, "IO2"), (2, "GND", "power_in")], footprint=FP["SOT236"]))
reg(SL.ic("MicroSD_Socket", "J", [(4, "VDD", "power_in"), (5, "CLK"), (3, "CMD"), (7, "DAT0"), (8, "DAT1"), (1, "DAT2"), (2, "DAT3")],
          [(9, "CD"), None, (6, "VSS", "power_in"), ("SH", "SHIELD")], footprint="baton:microSD_TF-01A"))
reg(SL.ic("TC2030_SWD", "J", [(1, "VCC"), (2, "SWDIO"), (3, "NRST")], [(4, "SWCLK"), (5, "GND"), (6, "SWO")],
          footprint="Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical"))

reg(SL.ic("USB_C_16P", "J", [("A4", "VBUS", "power_in"), ("A9", "VBUS", "power_in"), ("B4", "VBUS", "power_in"), ("B9", "VBUS", "power_in"), None,
                             ("A5", "CC1"), ("B5", "CC2"), ("A6", "D+"), ("B6", "D+"), ("A7", "D-"), ("B7", "D-"), ("A8", "SBU1"), ("B8", "SBU2")],
          [("A1", "GND", "power_in"), ("A12", "GND", "power_in"), ("B1", "GND", "power_in"), ("B12", "GND", "power_in"), None, ("S1", "SHIELD")],
          footprint="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", min_w=15.24))
reg(SL.ic("USB_C_6P", "J", [("A9", "VBUS", "power_in"), ("B9", "VBUS", "power_in"), None, ("A5", "CC1"), ("B5", "CC2")],
          [("A12", "GND", "power_in"), ("B12", "GND", "power_in"), None, ("S1", "SHIELD")],
          footprint="Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal", min_w=15.24))
# rev J: 5-way trim joystick K1-1504SA-06 (Robu / LCSC C136712): pin numbers are the part's own (maker's truth table)
reg(SL.ic("SW_5Way", "SW", [("2", "UP"), ("5", "DOWN"), ("6", "LEFT"), ("4", "RIGHT"), ("3", "CENTER")], [("1", "COM")],
          footprint="baton:SW_5Way_10x10_SMD"))

POWER_NETS = ["GND", "+3V3", "+3V3A", "+3V3_RF", "+3V3_AUD", "VBAT", "VSYS", "VSYS_SW"]
for n in POWER_NETS:
    reg(SL.power_sym(n, gnd=(n == "GND")))
reg(SL.pwr_flag())


# =====================================================================================================  sheets
class Comp:
    def __init__(self, sym, ref, value, nets, fp="", mpn="", note="", dnp=False):
        self.sym, self.ref, self.value, self.nets, self.fp, self.mpn, self.note, self.dnp = SYM[sym], ref, value, nets, fp, mpn, note, dnp
        for k in nets:
            self.sym.pin(k)                       # validate pin numbers
        missing = [p["num"] for p in self.sym.pins if p["num"] not in nets]
        if missing:
            raise ValueError(f"{ref} ({sym}) pins without a net or NC: {missing}")


class Sheet:
    def __init__(self, name, file, title, paper="A3", width=400):
        self.name, self.file, self.title, self.paper, self.width = name, file, title, paper, width
        self.blocks = []
        self.uuid = U("sheet", name)

    def block(self, title, note=""):
        b = dict(title=title, note=note, comps=[])
        self.blocks.append(b)
        return b["comps"]


SHEETS = []
REFS = collections.Counter()


def nref(prefix):
    REFS[prefix] += 1
    return f"{prefix}{REFS[prefix]}"


cur = None


NOBOM_FP = ("TestPoint:", "Connector:Tag-Connect", "Connector_Wire:", "baton:WirePads_")   # pads only: nothing to buy or place


def add(sym, value, nets, prefix=None, fp="", mpn="", note="", dnp=False):
    s = SYM[sym]
    ref = nref(prefix or s.ref)
    c = Comp(sym, ref, value, {str(k): v for k, v in nets.items()}, fp or s.footprint, mpn, note, dnp)
    cur.append(c)
    return c


def R(val, a, b, fp="R0402", **k): return add("R", val, {1: a, 2: b}, fp=FP[fp], **k)
def C(val, a, b, fp="C0402", **k): return add("C", val, {1: a, 2: b}, fp=FP[fp], **k)
def Lx(val, a, b, fp="L4040", **k): return add("L", val, {1: a, 2: b}, fp=FP[fp], **k)
def FBx(val, a, b, **k): return add("FB", val, {1: a, 2: b}, fp=FP["FB0603"], **k)
def Dx(sym, val, a, kk, fp, **k): return add(sym, val, {2: a, 1: kk}, fp=FP[fp], **k)
def TP(net, **k): return add("TP", net, {1: net}, fp=FP["TP"], **k)
def NMOS(val, g, d, s, **k): return add("NMOS", val, {1: g, 3: d, 2: s}, **k)
def PMOS(val, g, d, s, **k): return add("PMOS", val, {1: g, 3: d, 2: s}, **k)
def J(n, nets, fp, mpn="", note=""): return add(f"Conn_01x{n:02d}", mpn or f"Conn {n}p", {i + 1: v for i, v in enumerate(nets)}, prefix="J", fp=fp, mpn=mpn, note=note)


def PADS(ref, nets, fp, names, note=""):
    """marked solder pads for wires (rev J, owner: no connectors). ref is fixed (P1-P8) to match the board drawing; names = silkscreen."""
    c = add(f"Conn_01x{len(nets):02d}", "wire pads", {i + 1: v for i, v in enumerate(nets)}, prefix="P", fp=f"baton:{fp}",
            mpn="solder pads (no part)", note=f"silkscreen: {' / '.join(names)}" + (f"; {note}" if note else ""))
    REFS["P"] -= 1
    c.ref = ref
    return c


def jst_sh(n): return f"Connector_JST:JST_SH_SM{n:02d}B-SRSS-TB_1x{n:02d}-1MP_P1.00mm_Horizontal"
def jst_ph(n): return f"Connector_JST:JST_PH_S{n}B-PH-SM4-TB_1x{n:02d}-1MP_P2.00mm_Horizontal"
def jst_zh(n): return f"Connector_JST:JST_ZH_B{n}B-ZR_1x{n:02d}_P1.50mm_Vertical"
def tact(net, val, fp="Button_Switch_THT:SW_PUSH_6mm_H5mm", note=""):
    return add("SW", val, {1: net, 2: "GND"}, prefix="SW", fp=fp, mpn=("6x6x4.3 mm THT tact" if "H4.3" in fp else "6x6x5 mm THT tact"), note=note)


NC = None

# ------------------------------------------------------------------------------------------------ POWER
S = Sheet("Power", "power.kicad_sch", "Power: 2S protection, IP2326 boost charger, power path, soft latch, 3V3 bucks", "A2", 560)
SHEETS.append(S)
cur = S.block("2S Li-ion pack: 2x 18650 in a Blossom BLM SMD holder on the board back, wired in series by the board + HY2120 protection",
              "Rev J (owner): the holder sits on the board back behind the centre (cells in the back-shell pocket). Its 4 tabs: A+ = BAT+ and "
              "B- = BAT- at the bottom end (next to the power section), A- and B+ joined at the top end = mid tap. "
              "OD/OC drive the dual FET in the B- leg. Pack minus after the FETs is board GND.")
add("Conn_01x04", "2x18650 holder", {1: "VBAT_CELL", 2: "BAT_MID", 3: "BAT_MID", 4: "BAT_NEG"}, prefix="BT",
    fp="baton:BatteryHolder_BLM_2x18650_SMD", mpn="2x18650 SMD dual holder, Blossom Electronics BLM style (Robocraze); footprint from the vendor STEP: 4 solder feet, one d1.5 locating peg at the A+ corner",
    note="board BACK, centre (CAD 0, -50): pad 1 A+, 2 A-, 3 B+, 4 B-; production part (owner): Blossom BLM holder, one d1.5 peg into a 1.9 mm NPTH at the A+ (BAT+) corner")
add("F", "4A fast 32V", {1: "VBAT_CELL", 2: "VBAT"}, prefix="F", fp=FP["F1206"], mpn="Littelfuse 0466004.NR (1206, 4 A fast-acting, 32 V; or Bel 0ZCJ-class equivalent rated >= 16 V)",
    note="pack short-circuit fuse right at the holder + tab (owner, J3d): every pack current (load and charge, about 1 A) passes it; opens on a hard short")
add("HY2120-CB", "HY2120-CB", {5: "PROT_VDD", 4: "PROT_VC", 6: "BAT_N", 1: "PROT_OD", 2: "PROT_OC", 3: "PROT_CS"}, mpn="HY2120-CB", note="LCSC C116509")
R("330", "VBAT", "PROT_VDD"); C("100n", "PROT_VDD", "BAT_N", note="rev K: VDD-VSS per the HY2120 datasheet (was VDD-VC)")
R("330", "BAT_MID", "PROT_VC"); C("100n", "PROT_VC", "BAT_N")
R("2k2", "PROT_CS", "GND")
add("FS8205A", "FS8205A", {2: "BAT_N", 3: "BAT_N", 4: "PROT_OD", 1: "PROT_D", 8: "PROT_D", 5: "PROT_OC", 6: "GND", 7: "GND"}, mpn="FS8205A")
add("PWR_FLAG", "PWR_FLAG", {1: "VBAT"}, prefix="#FLG")
add("PWR_FLAG", "PWR_FLAG", {1: "GND"}, prefix="#FLG")

cur = S.block("USB-C charge port -> IP2326 2S boost charger (0.75 A, 8.4 V, cell balancing)",
              "ICHG = 90000 / RISET = 0.75 A (rev K review: R7 120k; the datasheet p.11 requires the IP2326_NPD below 700 mA). CON_SEL, VSET, TIME_SET, UV/OV set left open: 2S, 8.4 V, 24 h, 4.65 V / 8.75 V defaults.")
add("USB_C_6P", "USB-C charge", {"A9": "VBUS_C", "B9": "VBUS_C", "A5": "CHG_CC1", "B5": "CHG_CC2", "A12": "GND", "B12": "GND", "S1": "GND"},
    mpn="HRO TYPE-C-31-M-17 (LCSC C283540; same land as GCT USB4125-GF-A, which is out of stock at JLC)", note="board bottom edge, faces down; 5.1k CC pull-downs = 5 V sink")
R("5k1", "CHG_CC1", "GND"); R("5k1", "CHG_CC2", "GND")
add("IP2326", "IP2326", {13: "VBUS_C", 12: "CHG_EN", 15: "CHG_LX", 16: "CHG_LX", 17: "CHG_LX", 14: "CHG_BST", 1: NC, 2: NC, 11: "CHG_ISET",
                         3: NC, 7: NC, 8: "CHG_UVSET", 9: NC, 10: NC, 4: "CHG_NTC", 19: "CHG_VSYS", 20: "CHG_VSYS", 21: "VBAT", 22: "VBAT",
                         23: "CHG_VBATM", 24: "GND", 5: "CHG_STAT_RAW", 6: "CHG_LED", 18: "GND", 25: "GND"}, mpn="IP2326", note="LCSC C2832094")
C("10u 25V", "VBUS_C", "GND", "C0805"); C("10u 25V", "VBUS_C", "GND", "C0805")
R("100k", "VBUS_C", "CHG_EN")
Lx("2.2u 4A+", "VBUS_C", "CHG_LX", mpn="2.2 uH shielded 4.0 x 4.0 mm on the SRN4018 land, Isat >= 4 A (boost peak ~2.8 A): YJYCOIN YNR4030-2R2M (LCSC C340389, ~4.9 A, ~30 mOhm) or Abracon ASPIAIG-S4035-2R2M-T (LCSC C7217583, ~4.8 A); NOT SRN4018TA-2R2M (Isat ~3 A); confirm the land drawing before ordering")
C("100n", "CHG_BST", "CHG_LX", "C0603")
C("22u 25V", "CHG_VSYS", "GND", "C0805", mpn="22 uF 25 V X5R 0805; choose a part whose DC-bias curve keeps >= 8 uF at 8.4 V"); C("22u 25V", "CHG_VSYS", "GND", "C0805", mpn="22 uF 25 V X5R 0805; choose a part whose DC-bias curve keeps >= 8 uF at 8.4 V")
C("10u 25V", "VBAT", "GND", "C0805"); C("10u 25V", "VBAT", "GND", "C0805")
R("120k 1%", "CHG_ISET", "GND", mpn="RC0402FR-07120KL (LCSC C93945)", note="rev K review: ICHG = 90000/120k = 0.75 A, the IP2326 datasheet table value; below 700 mA needs the IP2326_NPD (p.11). The charger input runs on the F.Cu VBUS_C pours; the 0.6 mm In2/B.Cu run only feeds D9 / VSYS.")
R("51k", "CHG_NTC", "GND", note="no NTC fitted: datasheet value for 'unused'")
R("120", "CHG_VBATM", "CHG_BAL_S", "R1206", note="balance current limit: datasheet RCB > 100 R, < 40 mA (rev K); to the cell mid-point through the balance P-FET (rev K review)")
C("100n", "CHG_VBATM", "GND", "C0603")
R("10k", "CHG_STAT_RAW", "CHG_STAT")

cur = S.block("Power path: internal 2S pack only (rev J: XT60 external input removed)",
              "VBAT -> D1 -> VSYS. D1 stops the charger's VSYS side back-feeding the pack's sense path; SMBJ18A clamps transients on VSYS.")
Dx("DS", "SS34", "VBAT", "VSYS", "SMA", mpn="SS34")
Dx("TVS", "SMBJ18A", "GND", "VSYS", "SMB", mpn="SMBJ18A", note="transient clamp; 2S full is 8.4 V")
C("10u 35V", "VSYS", "GND", "C1206")
add("PWR_FLAG", "PWR_FLAG", {1: "VSYS"}, prefix="#FLG")
R("1M", "VBAT", "VBAT_SENSE"); R("330k", "VBAT_SENSE", "GND"); C("100n", "VBAT_SENSE", "GND")

cur = S.block("Soft power latch (power tact on the PCB front)",
              "Press: BAT54C pulls the P-FET gate low. MCU then holds PWR_HOLD high. Long press read on PWR_SW_N; MCU releases PWR_HOLD to switch off.")
PMOS("AO3407A", "PWR_GATE_Q", "VSYS_SW", "VSYS", mpn="AO3407A", note="gate clamped to -12 V (see 'Soft-latch gate clamp')")
R("100k", "VSYS", "PWR_GATE"); C("47n 50V", "VSYS", "PWR_GATE", "C0603", note="soft start")
NMOS("AO3400A", "PWR_HOLD", "PWR_GATE", "GND", mpn="AO3400A"); R("100k", "PWR_HOLD", "GND")
add("BAT54C", "BAT54C", {1: "PWR_GATE", 2: "PWR_SW_N", 3: "PWR_BTN"}, mpn="BAT54C")
add("SW", "PWR 6x6x5 THT", {1: "PWR_BTN", 2: "GND"}, prefix="SW", fp="Button_Switch_THT:SW_PUSH_6mm_H5mm",
    mpn="6x6x5 mm THT tact (same part as the face keys)", note="J3d (owner): THT like the face keys; legs trimmed flush on the back so they clear the battery holder")
R("1k", "CHG_LED_C", "GND", note="rev K: IP2326 LED pin SOURCES the LED current (datasheet p.14: LED pin -> R -> LED -> GND, 5 mA max); 1k = ~2-3 mA")
Dx("LED", "red", "CHG_LED", "CHG_LED_C", "LED0805", mpn="NationStar NCD0805R1 red 0805 (LCSC C84256)", note="right of the three LEDs in the row above the power button (own light hole): red = charging; IP2326 LED pin drives the LED while charging, off when full, flashes on fault (rev K: wired as the datasheet application circuit)")
R("10k", "PWR_SW_N", "+3V3")
C("10u 35V", "VSYS_SW", "GND", "C1206")
add("PWR_FLAG", "PWR_FLAG", {1: "VSYS_SW"}, prefix="#FLG")

cur = S.block("3V3 main rail (MCU, OLED, SD, audio)",
              "TPS54202 (4.5-28 V). Vout = 0.596 x (1 + 100k / 22k) = 3.305 V. EN 100k/36k: on at ~4.6 V (1.21 V x 136/36). L 15 uH (TI eq. 8 gave >= 12.2 uH at the old 20 V input; fine at 8.4 V).")
add("TPS54202", "TPS54202", {3: "VSYS_SW", 5: "BUCK1_EN", 4: "BUCK1_FB", 2: "BUCK1_SW", 6: "BUCK1_BST", 1: "GND"}, mpn="TPS54202DDCR")
C("10u 35V", "VSYS_SW", "GND", "C1206"); C("100n 50V", "VSYS_SW", "GND", "C0603")
R("100k", "VSYS_SW", "BUCK1_EN"); R("36k", "BUCK1_EN", "GND", note="rev K: 36k (was 30k): turn-on ~4.6 V gives 0.7 V margin to the TX-burst sag at 2 x 3.0 V cells (ngspice + Monte Carlo); stays above the 4.2 V UVLO")
C("100n", "BUCK1_BST", "BUCK1_SW", "C0603")
Lx("15u", "BUCK1_SW", "+3V3", fp="L6045", mpn="Bourns SRN6045TA-150M (15 uH; confirm Isat >= 2.2 A)")
C("22u", "+3V3", "GND", "C0805"); C("22u", "+3V3", "GND", "C0805")
R("100k 1%", "+3V3", "BUCK1_FB"); R("22k 1%", "BUCK1_FB", "GND")
add("PWR_FLAG", "PWR_FLAG", {1: "+3V3"}, prefix="#FLG")
FBx("BLM18PG221", "+3V3", "+3V3A", mpn="BLM18PG221SN1D")
C("1u", "+3V3A", "GND"); C("100n", "+3V3A", "GND")
add("PWR_FLAG", "PWR_FLAG", {1: "+3V3A"}, prefix="#FLG")

cur = S.block("3V3_RF rail (ESP32 + E28 PA, 580 mA TX peaks), enabled by the MCU", "Internal module off until RF_PWR_EN goes high.")
add("TPS54202", "TPS54202", {3: "VSYS_SW", 5: "RF_PWR_EN", 4: "BUCK2_FB", 2: "BUCK2_SW", 6: "BUCK2_BST", 1: "GND"}, mpn="TPS54202DDCR")
C("10u 35V", "VSYS_SW", "GND", "C1206"); C("100n 50V", "VSYS_SW", "GND", "C0603")
R("100k", "RF_PWR_EN", "GND")
C("100n", "BUCK2_BST", "BUCK2_SW", "C0603")
Lx("15u", "BUCK2_SW", "+3V3_RF", fp="L6045", mpn="Bourns SRN6045TA-150M (15 uH; confirm Isat >= 2.2 A)")
C("22u", "+3V3_RF", "GND", "C0805"); C("22u", "+3V3_RF", "GND", "C0805")
R("100k 1%", "+3V3_RF", "BUCK2_FB"); R("22k 1%", "BUCK2_FB", "GND")
add("PWR_FLAG", "PWR_FLAG", {1: "+3V3_RF"}, prefix="#FLG")

cur = S.block("Test points")
for n in ("VBAT", "VSYS_SW", "+3V3", "+3V3_RF", "GND"):
    TP(n)

# ------------------------------------------------------------------------------------------------ MCU
S = Sheet("MCU", "mcu.kicad_sch", "STM32H563VGT6, clocks, SWD, USB", "A2", 560)
SHEETS.append(S)
MCU_NETS = {
    11: "+3V3", 28: "+3V3", 50: "+3V3", 75: "+3V3", 100: "+3V3", 73: "+3V3", 6: "VBAT_RTC", 22: "+3V3A", 21: "+3V3A", 48: "VCAP1", 98: "VCAP2",
    14: "NRST", 94: "BOOT0", 12: "OSC_IN", 13: "OSC_OUT", 8: "OSC32_IN", 9: "OSC32_OUT",
    10: "GND", 27: "GND", 49: "GND", 74: "GND", 99: "GND", 19: "GND", 20: "GND",
}
ASSIGN = {  # pin name -> net (J3d: 34 plain-GPIO nets re-mapped by route length to their far ends; ADC/AF pins unchanged)
    "PA0": "STICK_LH", "PA1": "STICK_LV", "PC2": "STICK_RV", "PC0": "STICK_RH", "PA4": "AUDIO_DAC", "PA5": "OLED_SCK",
    "PA6": "KEY_TELE", "PA7": "OLED_MOSI", "PD7": "LED_STATUS", "PA9": "INTMOD_TX", "PA10": "INTMOD_RX", "PA11": "USB_DM",
    "PA12": "USB_DP", "PA13": "SWDIO", "PA14": "SWCLK", "PA8": "TRIM_R_C", "PB2": "SD_DET", "PB1": "PWR_HOLD", "PB3": "SWO",
    "PB4": "SW_SE_H", "PB5": "SW_SE_L", "PB6": "USB_VBUS_DET", "PB8": "SW_SB", "PE0": "SW_SA", "PB0": "AUDIO_EN",
    "PB12": "KEY_DOWN", "PB7": "INTMOD_EN", "PB15": "KEY_ENTER", "PA2": "POT1", "PC1": "POT2", "PA3": "VBAT_SENSE",
    "PC3": "POT3", "PC5": "KEY_RTN", "PB10": "CHG_STAT", "PC6": "TRAINER_OUT", "PC7": "TRAINER_IN", "PC8": "SD_D0",
    "PC9": "SD_D1", "PC10": "SD_D2", "PC11": "SD_D3", "PC12": "SD_CK", "PC13": "TRIM_LH_R", "PA15": "SW_SC", "PD3": "RF_PWR_EN",
    "PD2": "SD_CMD", "PD0": "SW_SF_L", "PD1": "SW_SF_H", "PD4": "OLED_RST", "PD5": "OLED_DC", "PD6": "OLED_CS",
    "PD10": "TRIM_RV_D", "PD11": "TRIM_RH_L", "PD12": "TRIM_RH_R", "PB9": "INTMOD_BOOT",
    "PD14": "KEY_UP", "PD15": "TRIM_RV_U", "PE3": "TRIM_L_C", "PE2": "TRIM_LV_U", "PE4": "KEY_SYS", "PC4": "KEY_MDL",
    "PE5": "TRIM_LH_L", "PE6": "TRIM_LV_D", "PE8": "PWR_SW_N"
}
for num, p in pinmap.items():
    if num in MCU_NETS:
        continue
    nm = short(p[1])
    MCU_NETS[num] = ASSIGN.get(nm, NC)
cur = S.block("STM32H563VGT6 (LQFP-100, 250 MHz Cortex-M33, 1 MB flash, 640 KB RAM; the VIT6 (2 MB) fits the same footprint)", "Spare I/O left unconnected: PB13 PB14 PD8 PD9 PD13 PE7 PE9 PE10 PE11 PE12 PE13 PE14 PE15 (PD8/PD9 = USART3, the AUX UART: its test pads were dropped in J3d). (J3d option 1: 27 nets re-mapped again for the horizontal-battery layout.) PC3 (was VEXT_SENSE) now reads the SD roller pot.")
add("STM32H563VGT6", "STM32H563VGT6", MCU_NETS, mpn="STM32H563VGT6 (tray for prototypes, STM32H563VGT6TR for machine assembly; DigiKey India)")
cur = S.block("Decoupling, VCAP, reset, boot")
for _ in range(5):
    C("100n", "+3V3", "GND")
C("4u7", "+3V3", "GND", "C0603"); C("100n", "+3V3", "GND", note="VDDUSB")
C("1u", "+3V3A", "GND"); C("100n", "+3V3A", "GND")
C("2u2", "VCAP1", "GND", "C0603"); C("2u2", "VCAP2", "GND", "C0603")
C("100n", "NRST", "GND"); R("10k", "BOOT0", "GND"); nref("TP")   # TP6 (BOOT0) dropped, J3d: no room by R24; probe R24 pad 1 instead (ref kept free so TP7+ keep their numbers)
cur = S.block("Clocks: 8 MHz HSE, 32.768 kHz LSE (RTC for timers and logs)")
add("Crystal_GND24", "8MHz 10pF", {1: "OSC_IN", 3: "OSC_OUT", 2: "GND", 4: "GND"}, mpn="YXC YSX321SL XL2EL89CMI-111YLC-8M (LCSC C42388155): 8 MHz 3225, CL 10 pF, ESR <= 180 ohm, drive 10-200 uW (rev K: the old 10 uW part was over-driven)")
C("12p", "OSC_IN", "GND"); C("12p", "OSC_OUT", "GND")
add("Crystal", "32.768k 6pF", {1: "OSC32_IN", 2: "OSC32_OUT"}, fp="Crystal:Crystal_SMD_2012-2Pin_2.0x1.2mm", mpn="32.768 kHz 2012 crystal, CL 6 pF")
C("6p8", "OSC32_IN", "GND"); C("6p8", "OSC32_OUT", "GND")
cur = S.block("SWD (Tag-Connect TC2030 pads, no header), power-button green LED")
add("TC2030_SWD", "TC2030", {1: "+3V3", 2: "SWDIO", 3: "NRST", 4: "SWCLK", 5: "GND", 6: "SWO"}, mpn="Tag-Connect TC2030-IDC-NL footprint")
R("680", "LED_STATUS", "LED_STATUS_A"); Dx("LED", "green", "LED_STATUS_A", "GND", "LED0805", mpn="KENTO KT-0805G green 0805 (LCSC C2297)", note="middle of the three LEDs in the row above the power button (own light hole): green = radio on; blink patterns for low battery / alarms")
cur = S.block("USB-C data on the board's top edge - USB FS device (EdgeTX: joystick, mass storage, serial)")
add("USB_C_16P", "USB-C data", {"A4": "VBUS_D", "A9": "VBUS_D", "B4": "VBUS_D", "B9": "VBUS_D", "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_DP", "B6": "USB_DP",
                               "A7": "USB_DM", "B7": "USB_DM", "A8": NC, "B8": NC, "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND"},
    mpn="TYPE-C-31-M-12 16P top-mount (Hubtronics / Evelta; LCSC C165948)", note="rev J: board top edge under the display; the display sits on its 2.54 mm header pins at J4, so there is room for the normal top-mount part")
add("USBLC6-2SC6", "USBLC6-2SC6", {1: "USB_DM", 6: "USB_DM", 3: "USB_DP", 4: "USB_DP", 5: "VBUS_D", 2: "GND"}, mpn="USBLC6-2SC6")
R("5k1", "USB_CC1", "GND"); R("5k1", "USB_CC2", "GND")
R("1k", "VBUS_D", "USB_VBUS_DET", note="rev K: 1k/2k (was 10k/20k): D9 reverse leakage (SS34, up to 0.5 mA) must not fake VBUS when only the charge port is plugged (ngspice)"); R("1.5k", "USB_VBUS_DET", "GND", note="rev K: 1.5k: 3.0 V at 5 V VBUS, hot-plug spike on PB6 (FT, 4.0 V unpowered) 4.8 V instead of 5.3 V"); C("1u", "VBUS_D", "GND")

# ------------------------------------------------------------------------------------------------ RF
S = Sheet("RF", "rf.kicad_sch", "Internal ELRS 2.4 GHz module: ESP32-WROOM-32E + EBYTE E28-2G4M27SX (SX1281, 500 mW)", "A3", 380)
SHEETS.append(S)
cur = S.block("ESP32-WROOM-32E (ELRS TX firmware). CRSF on UART0 to the STM32; flashed through EdgeTX passthrough (EN/IO0 driven by the MCU)",
              "IO12 left open (flash voltage strap). Rev J: module on the board FRONT in the right-hand strip beside UP/ENTER/DOWN, antenna end pointing down to the bottom edge, signal pins facing the board centre; no copper on any layer under the antenna or between it and the edge.")
# rev J (ESP on the board front, antenna down): every signal sits on pins 25-38 (inner side) or pin 16 (top end);
# pins 1-14 face the board edge and carry only GND, 3V3 and EN. ELRS target pins: SCK 18, MISO 19, MOSI 23, NSS 5, BUSY 21,
# DIO1 4, RST 13, TXEN 16, RXEN 17, LED 22; CRSF on UART0 (TX0 / RX0); IO0 = boot.
add("ESP32-WROOM-32E", "ESP32-WROOM-32UE-N4", {2: "+3V3_RF", 3: "INTMOD_EN", 25: "INTMOD_BOOT", 24: NC, 26: "RF_DIO1", 29: "RF_NSS", 14: NC, 16: "RF_NRESET",
                                             13: NC, 23: NC, 27: "RF_TXEN", 28: "RF_RXEN", 34: "INTMOD_TX", 35: "INTMOD_RX", 1: "GND", 15: "GND", 38: "GND",
                                             39: "GND", 30: "RF_SCK_E", 31: "RF_MISO", 33: "RF_BUSY", 36: "ESP_LED", 37: "RF_MOSI_E", 10: NC, 11: NC,
                                             12: NC, 8: NC, 9: NC, 4: NC, 5: NC, 6: NC, 7: NC, 21: NC, 22: NC, 17: NC, 18: NC, 19: NC, 20: NC, 32: NC},
    mpn="ESP32-WROOM-32UE-N4 (U.FL antenna version, pin- and footprint-compatible with the 32E)", note="owner, J3d: external FPC antenna on the case wall via U.FL, away from the cells; keep the pigtail short")
C("22u", "+3V3_RF", "GND", "C0805", note="rev K: at the ESP32 3V3 pin (Espressif ref: 22 uF + 0.1 uF)"); C("100n", "+3V3_RF", "GND", note="rev K: at the ESP32 3V3 pin")
R("10k", "+3V3_RF", "INTMOD_EN"); C("1u", "INTMOD_EN", "GND")
R("10k", "+3V3_RF", "INTMOD_BOOT")
R("33", "RF_SCK_E", "RF_SCK", note="at the ESP32: damps the ~110 mm SPI run to the E28 (rev J placement)")
R("33", "RF_MOSI_E", "RF_MOSI", note="at the ESP32: damps the ~110 mm SPI run to the E28 (rev J placement)")
R("470", "ESP_LED", "ESP_LED_A"); Dx("LED", "blue", "ESP_LED_A", "GND", "LED0805", mpn="XINGLIGHT XL-2012UBC blue 0805 (LCSC C965817)", note="left of the three LEDs in the row above the power button (own light hole): ELRS link status")
nref("TP"); nref("TP"); nref("TP")   # TP7-TP9 (INTMOD_TX/RX/BOOT) dropped, J3d: no bottom-side room by their vias
TP("INTMOD_EN")
cur = S.block("E28-2G4M27SX (SX1281 + PA/LNA). Its own IPEX (U.FL) takes the RadioMaster U.FL 2.4 GHz T-antenna (95 mm) in the folding paddle; no RF on the main board", "Bulk caps right at pin 1 for the 580 mA TX bursts.")
add("E28-2G4M27SX", "E28-2G4M27SX", {1: "+3V3_RF", 6: "RF_NSS", 5: "RF_SCK", 4: "RF_MOSI", 3: "RF_MISO", 11: "RF_NRESET", 12: "RF_BUSY", 13: "RF_DIO1",
                                    14: NC, 15: NC, 9: "RF_TXEN", 8: "RF_RXEN", 2: "GND", 7: "GND", 10: "GND", 16: "GND"}, mpn="E28-2G4M27SX")
C("22u", "+3V3_RF", "GND", "C0805"); C("22u", "+3V3_RF", "GND", "C0805"); C("100n", "+3V3_RF", "GND")

# ------------------------------------------------------------------------------------------------ IO
S = Sheet("IO", "io.kicad_sch", "Gimbals, pots, SD roller, shoulder switches, keys, 5-way trims, OLED, microSD, trainer jack", "A2", 560)
SHEETS.append(S)
cur = S.block("Gimbals (BetaFPV Nano, potentiometer version), ratiometric to +3V3A; wires soldered to marked pads on the board back",
              "Rev J (owner): no connectors. Each gimbal has two 3-wire pot leads (red / yellow / brown): both reds on 3V3A, both browns on GND, "
              "yellows on X and Y. Lead order ASSUMED, confirm on the part. 1k + 10n per axis: ESD and anti-alias.")
PADS("P5", ["+3V3A", "GND", "STICK_LH_C", "STICK_LV_C"], "WirePads_GimbalL_1x04", ["3V3A", "GND", "LX", "LY"], "board BACK, inner edge of the left gimbal cut-out")
PADS("P6", ["+3V3A", "GND", "STICK_RH_C", "STICK_RV_C"], "WirePads_GimbalR_1x04", ["3V3A", "GND", "RX", "RY"], "board BACK, inner edge of the right gimbal cut-out")
for a in ("LH", "LV", "RH", "RV"):
    R("1k", f"STICK_{a}_C", f"STICK_{a}"); C("10n", f"STICK_{a}", "GND")
cur = S.block("Face pots (RK09K 10k B on the PCB front) and the SD roller pot (16 mm dial pot lying flat on the board front, rim through the case corner)")
for i in (1, 2):
    add("Pot", "10k B", {1: "GND", 2: f"POT{i}", 3: "+3V3A"}, mpn="Alps RK09K 10k B, vertical")
    C("10n", f"POT{i}", "GND")
add("Pot", "10k B dial", {1: "GND", 2: "POT3", 3: "+3V3A"}, fp="baton:Pot_Dial_16mm_Flat", mpn="Probots PRO2301 B103 10k linear 16 x 2 mm dial pot, 3 pins 4.0 mm pitch (cut the +x shield tab off); check pin row 7.5 mm from axis",
    note="SD, right top corner; axis in the board plane")
C("10n", "POT3", "GND")
cur = S.block("Shoulder switches (in the case top, wired): SE/SF MTS-103 ON-OFF-ON toggles, SA 5.8 mm non-locking push, SB/SC 5.8 mm self-locking push",
              "Rev J (owner): wires soldered to marked pads on the board back, no connectors. Switch commons to GND, internal MCU pull-ups. "
              "SD is the roller pot (analogue, POT3).")
PADS("P1", ["SW_SE_H", "GND", "SW_SE_L"], "WirePads_SE_1x03", ["SE1", "GND", "SE2"], "beside the SE toggle (MTS-103), off its body; CAD (-22.9, -19.3)")
PADS("P2", ["SW_SA", "GND", "SW_SB", "GND"], "WirePads_SA_SB_1x04", ["SA", "GND", "SB", "GND"], "between the SA and SB switches")
PADS("P3", ["SW_SF_H", "GND", "SW_SF_L"], "WirePads_SF_1x03", ["SF1", "GND", "SF2"], "beside the SF toggle (MTS-103), off its body; CAD (22.9, -19.3)")
PADS("P4", ["SW_SC", "GND"], "WirePads_SC_1x02", ["SC", "GND"], "beside the SC switch")
cur = S.block("Menu keys on the board front: SYS / MDL / TELE / RTN cross under the left gimbal, UP / ENTER / DOWN column under the right gimbal",
              "Rev J: both groups centred at x -/+49 (symmetric); 6x6x5 THT tacts. No scroll wheel or encoder.")
for _k, _n in (("SYS", "K1"), ("MDL", "K2"), ("TELE", "K3"), ("RTN", "K4"), ("UP", "KU"), ("ENTER", "KE"), ("DOWN", "KD")):
    tact(f"KEY_{_k}", f"KEY {_k}", note=f"case position {_n}")
cur = S.block("Trims: one 5-way joystick per gimbal (TL / TR) on the board front",
              "Up/down = vertical trim, left/right = horizontal trim, centre press free for a function. Common to GND, MCU pull-ups.")
for _s, _c in (("L", "TL"), ("R", "TR")):
    add("SW_5Way", "5-way 10x10", {"2": f"TRIM_{_s}V_U", "5": f"TRIM_{_s}V_D", "6": f"TRIM_{_s}H_L", "4": f"TRIM_{_s}H_R", "3": f"TRIM_{_s}_C", "1": "GND"},
        prefix="SW", mpn="Korean Hroparts K1-1504SA-06 5-way SMD 10x10 (Robu Rs 89; LCSC C136712)", note=f"case position {_c}; UP toward the top edge")
cur = S.block("1.54 inch 128x64 OLED (Waveshare module 43 x 37.5 mm, SSD1309, 4-wire SPI)")
J(7, ["+3V3", "GND", "OLED_MOSI", "OLED_SCK", "OLED_CS", "OLED_DC", "OLED_RST"], "Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical_SMD_Pin1Left",
  "1x7 2.54 mm SMD female socket, 8.5 mm (HX PM2.54-1x7P TP H8.5-YQ, LCSC C46635843)",
  "rev K (owner): FEMALE socket, the display module has male 2.54 mm pins; same staggered land as the HX male header (drawing checked). VCC GND DIN CLK CS DC RST. Display PCB sits ~11 mm above the board: the case must follow")
C("10u", "+3V3", "GND", "C0805")
cur = S.block("microSD (SDMMC1, 4-bit)", "47k pull-ups on CMD/DAT, 22R on CLK at the MCU side.")
add("MicroSD_Socket", "microSD push-push", {4: "+3V3", 5: "SD_CLK", 3: "SD_CMD", 7: "SD_D0", 8: "SD_D1", 1: "SD_D2", 2: "SD_D3", 9: "SD_DET",
                                           6: "GND", "SH": "GND"},
    mpn="Korean Hroparts TF-01A (LCSC C91145)", note="card detect switches to the shell (GND) -- confirm polarity on the part")
R("22", "SD_CK", "SD_CLK")
for n in ("SD_CMD", "SD_D0", "SD_D1", "SD_D2"):      # J3d: four 47k pull-ups became one 4x47k array; R40-R43 kept free
    nref("R")
add("R_Pack04", "4x47k", {1: "+3V3", 2: "+3V3", 3: "+3V3", 4: "+3V3", 8: "SD_CMD", 7: "SD_D0", 6: "SD_D1", 5: "SD_D2"}, prefix="RN",
    mpn="4x47k 0603 convex array (Yageo YC164-JR-0747KL / Bourns CAY16-473J4)", note="SD CMD/DAT0-2 pull-ups")
R("47k", "+3V3", "SD_D3")
R("100k", "+3V3", "SD_DET"); C("10u", "+3V3", "GND", "C0805"); C("100n", "+3V3", "GND")
cur = S.block("Trainer jack (3.5 mm, on the board's bottom edge)")
J(5, ["GND", "JACK_TIP", "GND", "JACK_RING", NC], "baton:Jack_3.5mm_PJ-327A0_SMD", "XKB PJ-327A0-SMT (LCSC C381135)",
  "3.5 mm trainer jack: tip PPM out, ring PPM in. Footprint pads = XKB pins 1,4,2,3,5: pad 1 XKB1 sleeve, pad 2 XKB4 TIP, pad 3 XKB2 sleeve, pad 4 XKB3 RING, pad 5 XKB5 tip switch (rev K fix: was tip on a sleeve contact)")
R("1k", "TRAINER_OUT", "JACK_TIP"); R("10k", "JACK_RING", "TRAINER_IN", note="rev K: limits injection into PC7 when another radio drives 5 V PPM while the Baton is off")
# TP11/TP12 (AUX_TX/RX) dropped, J3d: no bottom-side room by their vias

# ------------------------------------------------------------------------------------------------ AUDIO / HAPTIC
S = Sheet("Audio", "audio.kicad_sch", "Audio (DAC -> PAM8302A -> 12 mm speaker, location in the case OPEN); no haptic motor", "A3", 380)
SHEETS.append(S)
cur = S.block("Class-D speaker amp, off until AUDIO_EN", "DAC -> 1k/10n anti-imaging -> AC-coupled differential input.")
add("PAM8302A", "PAM8302A", {6: "+3V3_AUD", 1: "AUDIO_EN", 3: "AUD_INP", 4: "AUD_INN", 2: NC, 5: "SPK_P", 8: "SPK_N", 7: "GND"}, mpn="PAM8302AASCR")
FBx("BLM18PG221", "+3V3", "+3V3_AUD", mpn="BLM18PG221SN1D"); C("10u", "+3V3_AUD", "GND", "C0805"); C("1u", "+3V3_AUD", "GND")
add("PWR_FLAG", "PWR_FLAG", {1: "+3V3_AUD"}, prefix="#FLG")
R("100k", "AUDIO_EN", "GND")
R("1k", "AUDIO_DAC", "AUD_F"); C("10n", "AUD_F", "GND")
R("75k", "AUD_F", "AUD_R1", note="rev K: PAM8302 gain 150k/(10k+75k) = 1.76: full-scale DAC 5.8 Vpp, just under the 3.3 V bridge limit (ngspice)"); C("1u", "AUD_R1", "AUD_INP")
R("75k", "GND", "AUD_R2"); C("1u", "AUD_R2", "AUD_INN")
J(2, ["SPK_P", "SPK_N"], "Connector_Wire:SolderWire-0.25sqmm_1x02_P4.2mm_D0.65mm_OD1.7mm", "solder pads", "12 mm 8 ohm speaker leads; rev J: speaker moved off the face, location OPEN")


# =====================================================================================================  layout + serialize
def label_len(net):
    return len(net) * 1.05 + 3.5


def place_sheet(sh):
    """flow layout: block title, then parts left to right with room for their labels"""
    x0, y = 25.4, 30.48
    placed = []
    texts = []
    for b in sh.blocks:
        texts.append((b["title"], x0, y, 1.8, True))
        if b["note"]:
            texts.append((b["note"], x0, y + 3.3, 1.27, False))
        y += 8.89
        x = x0
        row_h = 0
        for c in b["comps"]:
            s = c.sym
            lw = max([label_len(c.nets[p["num"]] or "") for p in s.pins if p["ang"] == 0] + [0]) + 2.54
            rw = max([label_len(c.nets[p["num"]] or "") for p in s.pins if p["ang"] == 180] + [0]) + 2.54
            if s.power:
                lw = rw = 3.0
            w = (s.xmax - s.xmin) + lw + rw + 5.08
            h = (s.ymax - s.ymin) + 10.16
            if x + w > sh.width and x > x0:
                x = x0; y += row_h; row_h = 0
            ox = snap(x + lw - s.xmin)
            oy = snap(y + s.ymax + 3.81)
            placed.append((c, ox, oy))
            x += w
            row_h = max(row_h, h)
        y += row_h + 5.08
    return placed, texts, y


def ser(v):
    return f"{v:.4f}".rstrip("0").rstrip(".")


ROOT_UUID = U("root")
PWR_COUNT = [0]


def build_sheet(sh, page, global_nets):
    placed, texts, ymax = place_sheet(sh)
    path = f"/{ROOT_UUID}/{sh.uuid}"
    out = []
    used = set()
    for c, ox, oy in placed:
        s = c.sym
        used.add(s.name)
        su = U(sh.name, c.ref)
        props = [("Reference", c.ref, 0, s.ymax + 2.0 if not s.power else -5.08, s.power), ("Value", c.value, 0, s.ymin - 2.0 if not s.power else 3.6, False),
                 ("Footprint", c.fp, 0, 0, True), ("Datasheet", "~", 0, 0, True)]
        if c.mpn:
            props.append(("MPN", c.mpn, 0, 0, True))
        if c.note:
            props.append(("Note", c.note, 0, 0, True))
        o = [f'(symbol (lib_id "baton:{s.name}") (at {ser(ox)} {ser(oy)} 0) (unit 1) (in_bom {"no" if s.power or c.fp.startswith(NOBOM_FP) else "yes"}) (on_board {"no" if s.power else "yes"}) (dnp {"yes" if c.dnp else "no"})',
             f'  (uuid "{su}")']
        for k, v, px, py, hide in props:
            if k == "Value" and s.power:
                py = 3.6 if s.ymin >= -0.1 else -3.81
            o.append(f'  (property "{k}" {SL._q(v)} (at {ser(ox + px)} {ser(oy - py)} 0) (effects (font (size 1.27 1.27)){" hide" if hide else ""}))')
        for p in s.pins:
            o.append(f'  (pin "{p["num"]}" (uuid "{U(sh.name, c.ref, "pin", p["num"])}"))')
        o.append(f'  (instances (project "{PROJECT}" (path "{path}" (reference "{c.ref}") (unit 1))))')
        o.append(")")
        out.append("\n".join(o))
        pin_list = s.pins
        if s.power:
            if s.name != "PWR_FLAG":
                continue
            pin_list = [dict(s.pins[0], ang=90)]          # stub down from the flag to its rail symbol / label
        # runs of adjacent same-side pins on one power net share a single rail symbol
        skip_sym, extra_wires, junctions = set(), [], []
        if not s.power:
            for ang in (0, 180):
                side = sorted([p for p in s.pins if p["ang"] == ang], key=lambda p: -p["y"])
                run = []
                for p in side + [None]:
                    net = c.nets[p["num"]] if p else None
                    if run and p and net == c.nets[run[-1]["num"]] and abs(run[-1]["y"] - p["y"] - G) < 0.01 and net in POWER_NETS:
                        run.append(p); continue
                    if len(run) > 1:
                        keep = run[-1] if c.nets[run[0]["num"]] == "GND" else run[0]
                        for q in run:
                            if q is not keep:
                                skip_sym.add(q["num"])
                        xe = ox + run[0]["x"] + (-G if ang == 0 else G)
                        for q1, q2 in zip(run[:-1], run[1:]):          # one segment per pin pair: all joints at wire ends
                            extra_wires.append((xe, oy - q1["y"], xe, oy - q2["y"]))
                        for q in run[1:-1]:
                            junctions.append((xe, oy - q["y"]))
                    run = [p] if p and net in POWER_NETS else []
        for i, (jx, jy) in enumerate(junctions):
            out.append(f'(junction (at {ser(jx)} {ser(jy)}) (diameter 0) (color 0 0 0 0) (uuid "{U(sh.name, c.ref, "j", i)}"))')
        for i, (x1, y1, x2, y2) in enumerate(extra_wires):
            out.append(f'(wire (pts (xy {ser(x1)} {ser(y1)}) (xy {ser(x2)} {ser(y2)})) (stroke (width 0) (type default)) (uuid "{U(sh.name, c.ref, "rw", i)}"))')
        # stubs + labels
        for p in pin_list:
            net = c.nets[p["num"]]
            px, py = ox + p["x"], oy - p["y"]
            d = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[p["ang"]]
            if net is None:
                out.append(f'(no_connect (at {ser(px)} {ser(py)}) (uuid "{U(sh.name, c.ref, p["num"], "nc")}"))')
                continue
            ex, ey = px + d[0] * G, py + d[1] * G
            out.append(f'(wire (pts (xy {ser(px)} {ser(py)}) (xy {ser(ex)} {ser(ey)})) (stroke (width 0) (type default)) (uuid "{U(sh.name, c.ref, p["num"], "w")}"))')
            lu = U(sh.name, c.ref, p["num"], "l")
            if net in POWER_NETS and p["num"] in skip_sym:
                continue
            if net in POWER_NETS:
                ps = SYM[f"PWR_{net.replace('+', 'P')}"]
                used.add(ps.name)
                PWR_COUNT[0] += 1
                pref = f"#PWR{PWR_COUNT[0]:03d}"
                vy = ey + (3.81 if net == "GND" else -3.6)
                out.append(f'(symbol (lib_id "baton:{ps.name}") (at {ser(ex)} {ser(ey)} 0) (unit 1) (in_bom no) (on_board no) (dnp no)\n  (uuid "{lu}")\n'
                           f'  (property "Reference" "{pref}" (at {ser(ex)} {ser(ey + 5.08)} 0) (effects (font (size 1.27 1.27)) hide))\n'
                           f'  (property "Value" "{net}" (at {ser(ex)} {ser(vy)} 0) (effects (font (size 1.0 1.0))))\n'
                           f'  (property "Footprint" "" (at {ser(ex)} {ser(ey)} 0) (effects (font (size 1.27 1.27)) hide))\n'
                           f'  (property "Datasheet" "" (at {ser(ex)} {ser(ey)} 0) (effects (font (size 1.27 1.27)) hide))\n'
                           f'  (pin "1" (uuid "{U(lu, "p")}"))\n'
                           f'  (instances (project "{PROJECT}" (path "{path}" (reference "{pref}") (unit 1)))))')
                continue
            ang = 180 if d[0] < 0 else (270 if d[1] > 0 else 0)
            just = "right" if d[0] < 0 else "left"
            if net in global_nets:
                out.append(f'(global_label "{net}" (shape bidirectional) (at {ser(ex)} {ser(ey)} {ang}) (fields_autoplaced) '
                           f'(effects (font (size 1.27 1.27)) (justify {just})) (uuid "{lu}") '
                           f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ser(ex)} {ser(ey)} 0) (effects (font (size 1.27 1.27)) (justify {just}) hide)))')
            else:
                out.append(f'(label "{net}" (at {ser(ex)} {ser(ey)} {ang}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{lu}"))')
    for i, (t, x, y, sz, bold) in enumerate(texts):
        out.append(f'(text {SL._q(t)} (at {ser(x)} {ser(y)} 0) (effects (font (size {sz} {sz}){" bold" if bold else ""}) (justify left bottom)) (uuid "{U(sh.name, "t", i)}"))')
    libs = "\n  ".join(SYM[n].sexpr() for n in sorted(used))
    paper = sh.paper if ymax < {"A3": 290, "A2": 410, "A1": 585}[sh.paper] else ("A1" if ymax < 585 else "A0")
    doc = (f'(kicad_sch (version 20230121) (generator eeschema)\n  (uuid "{sh.uuid}")\n  (paper "{paper}")\n'
           f'  (title_block (title "Baton TX main board - {sh.name}") (date "2026-12-17") (rev "B1") (company "Elyvate Technologies Pvt. Ltd.")'
           f' (comment 1 {SL._q(sh.title)}) (comment 2 "Generated from gen.py - edit the generator, not this file"))\n'
           f'  (lib_symbols\n  {libs}\n  )\n' + "\n".join(out) + "\n)\n")
    open(f"{OUT}/{sh.file}", "w").write(doc)
    return paper, ymax


def build_root():
    sheets = []
    y = 50.8
    for i, sh in enumerate(SHEETS):
        x = 30.48 + (i % 3) * 120.65
        yy = y + (i // 3) * 63.5
        sheets.append(f'(sheet (at {ser(x)} {ser(yy)}) (size 101.6 38.1) (fields_autoplaced)\n'
                      f'  (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))\n  (uuid "{sh.uuid}")\n'
                      f'  (property "Sheetname" "{sh.name}" (at {ser(x)} {ser(yy - 0.7)} 0) (effects (font (size 1.6 1.6)) (justify left bottom)))\n'
                      f'  (property "Sheetfile" "{sh.file}" (at {ser(x)} {ser(yy + 38.7)} 0) (effects (font (size 1.27 1.27)) (justify left top)))\n'
                      f'  (instances (project "{PROJECT}" (path "/{ROOT_UUID}" (page "{i + 2}"))))\n)')
        sheets.append(f'(text {SL._q(sh.title)} (at {ser(x + 2.54)} {ser(yy + 10.16)} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{U("rt", i)}"))')
    notes = [
        "BATON TX - MAIN BOARD, rev B1 for case rev J3 (the only custom PCB in the radio). One board round both gimbals, about 148 x 99 mm (pcb/rev_j/board_in_case.*).",
        "Front: all parts (SMD plus THT 6x6 tacts, RK09K pots, SD dial pot), ESP32 (U8) included. Back: the BLM dual-18650 SMD battery holder BT1 and the marked wire pads P1-P6.",
        "Rails: VBAT 6.0-8.4 V (2S 18650 in the BT1 holder) | VSYS via D1 | VSYS_SW after the soft latch | +3V3 (MCU, OLED, SD) | +3V3_RF (ESP32 + E28) | +3V3A (ADC, gimbals, pots). No external XT60 input (rev J).",
        "Wired parts solder to marked pads, no connectors: P1 SE, P2 SA+SB, P3 SF, P4 SC, P5/P6 gimbals; speaker to its own pads. Battery: SMT holder BT1.",
        "Board-mounted: STM32H563VGT6, ESP32-WROOM-32E, E28-2G4M27SX, IP2326 charger, HY2120 + FS8205A protection, 2x TPS54202, PAM8302A, microSD, 2x RK09K pots, SD dial pot, 2x 5-way trims, 7 keys.",
        "Firmware note: EdgeTX supports the STM32H562/563 family from v2.11 (radio hardware spec); Baton still needs its own board target (pins, keys, ADC map).",
        "OPEN / to confirm with parts in hand: gimbal lead order, OLED header order, microSD pin map, SD dial pot pin row distance and back boss (PRO2301), speaker location.",
    ]
    nt = [f'(text {SL._q(n)} (at 30.48 {ser(25.4 + i * 3.81)} 0) (effects (font (size 1.6 1.6){" bold" if i == 0 else ""}) (justify left bottom)) (uuid "{U("note", i)}"))'
          for i, n in enumerate(notes)]
    doc = (f'(kicad_sch (version 20230121) (generator eeschema)\n  (uuid "{ROOT_UUID}")\n  (paper "A3")\n'
           f'  (title_block (title "Baton TX main board") (date "2026-12-17") (rev "B1") (company "Elyvate Technologies Pvt. Ltd.") (comment 1 "Root sheet"))\n'
           f'  (lib_symbols)\n' + "\n".join(nt + sheets) + '\n  (sheet_instances (path "/" (page "1")))\n)\n')
    open(f"{OUT}/{PROJECT}.kicad_sch", "w").write(doc)
    # keep the project file KiCad wrote (design rules, net classes, ...): only refresh its sheet list
    pp = f"{OUT}/{PROJECT}.kicad_pro"
    pro = json.load(open(pp)) if os.path.exists(pp) else {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1}}
    pro["sheets"] = [[ROOT_UUID, "Root"]] + [[s.uuid, s.name] for s in SHEETS]
    json.dump(pro, open(pp, "w"), indent=2)
    open(pp, "a").write("\n")


# ------------------------------------------------------------------------------------------------ rev H additions to the power sheet
S = SHEETS[0]
cur = S.block("Soft-latch gate clamp (rev H)", "Keeps Q1 Vgs within -12 V under VSYS transients (TVS clamp level).")
R("47k", "PWR_GATE", "PWR_GATE_Q", note="rev K: 47k + 10 nF gate-drain cap = real soft start (inrush 0.25 A, was >10 A)")
Dx("D", "BZT52C12", "PWR_GATE_Q", "VSYS", "SOD123", mpn="BZT52C12")
C("1u", "PWR_HOLD", "GND", note="with R16 (100k) holds the power latch ~100 ms: power survives a watchdog reset")
cur = S.block("Pack reverse-polarity protection (rev H)",
              "N-FET in the pack's negative lead: drain on the holder's BAT- tab (BAT_NEG), source on BAT_N, gate from VBAT. Correct pack: on (both "
              "directions, so charging works). Pack reversed: off and its body diode blocks. A single cell reversed is not covered.")
NMOS("AO3400A", "REV_G", "BAT_NEG", "BAT_N", mpn="AO3400A", note="30 V, Vgs +-12 V (2S max 8.4 V)")
R("100k", "VBAT", "REV_G")
cur = S.block("RTC backup supply (rev H)", "HT7533-1 (30 V in, ~4 uA) from the pack keeps the MCU backup domain (RTC, LSE) alive while the radio is off.")
add("HT7533-1", "HT7533-1", {2: "VBAT", 3: "VBAT_RTC", 1: "GND"}, mpn="Holtek HT7533-1 SOT-89 (LCSC C14289: 1 GND, 2 VIN, 3 VOUT)")
C("1u 25V", "VBAT", "GND", "C0603"); C("1u", "VBAT_RTC", "GND"); C("100n", "VBAT_RTC", "GND")
# supply nets fed by parts ERC cannot see as power outputs (connectors, the protection IC, the MCU's own VCAP regulator)
for _n in ("VBAT_RTC", "VBUS_C", "VBUS_D", "PROT_VDD", "BAT_N", "VCAP1", "VCAP2"):
    add("PWR_FLAG", "PWR_FLAG", {1: _n}, prefix="#FLG")
S = SHEETS[3]
cur = S.block("Trainer jack ESD (rev H)", "PESD5V0S2BT: bidirectional, 5 V stand-off, tip and ring to GND at the jack.")
add("PESD5V0S2BT", "PESD5V0S2BT", {1: "JACK_TIP", 2: "JACK_RING", 3: "GND"}, prefix="D", mpn="Nexperia PESD5V0S2BT,215 (LCSC C49338)")
S = SHEETS[0]
cur = S.block("Charging from the top USB-C too (rev H)",
              "Schottky from the data port's VBUS into the charger input. Either port charges; with both plugged the bottom port "
              "wins and neither back-feeds the other. Drop ~0.45 V at the ~2 A input current.")
Dx("DS", "SS34", "VBUS_D", "VBUS_C", "SMA", mpn="SS34 (3 A 40 V Schottky, SMA; same part as D1). Data-port charging draws < 2 A")

# ------------------------------------------------------------------------------------------------ rev K additions (pre-fab test review, Dec 2026)
# appended at the end so every existing reference designator keeps its number
S = SHEETS[0]
cur = S.block("Charger input and UV setting (rev K)",
              "IP2326 VIN decoupling at the IC (datasheet p.14), and VIN_UVSET 1k = 4.25 V input UV, so charging through D9 from the top port still runs.")
C("10u 25V", "VBUS_C", "GND", "C0805", note="rev K: at IP2326 VIN / L1 input")
C("100n", "VBUS_C", "GND", note="rev K: at IP2326 VIN pin 13")
R("1k", "CHG_UVSET", "GND", note="rev K: VIN_UVSET 1k = 4.25 V (open was 4.65 V: the D9 drop stalled top-port charging)")
cur = S.block("Buck feed-forward and soft-start capacitors (rev K)",
              "TI TPS54202 table 7-2: 56 pF across the upper FB resistor with ceramic output caps. 10 nF Q1 gate-drain with the 47k gate resistor sets the VSYS_SW slew (~0.7 ms).")
C("56p", "+3V3", "BUCK1_FB", note="rev K: feed-forward across R19 (TI C6)")
C("56p", "+3V3_RF", "BUCK2_FB", note="rev K: feed-forward across R22 (TI C6)")
C("10n 50V", "PWR_GATE_Q", "VSYS_SW", "C0603", note="rev K: Miller cap, soft start")
cur = S.block("Power-hold test point (rev K)", "Hold PWR_HOLD high here to keep a blank MCU powered for first programming.")
TP("PWR_HOLD")
S = SHEETS[1]
cur = S.block("Extra analogue-rail bulk (rev K)", "+3V3A (VREF+ / VDDA / stick pots): more bulk against class-D ripple on the ADC reference.")
C("4u7", "+3V3A", "GND", "C0603")
S = SHEETS[2]
cur = S.block("PA / LNA enables held off during ESP32 reset and boot (rev K)", "GPIO16/17 float at reset: 100k pull-downs keep the E28 TX/RX switches off.")
R("100k", "RF_TXEN", "GND"); R("100k", "RF_RXEN", "GND")
S = SHEETS[0]
cur = S.block("Balance-pin P-FET (rev K review, IP2326 datasheet p.14 / p.15 BOM: Q1 3401, R6 5.1k, R7 3.1M)",
              "Between the cell mid-point and the 120 R balance resistor. Gate to GND through 5.1k turns it on while the pack GND is "
              "connected; when the HY2120 opens the pack and GND floats up, the gate follows and the FET blocks current from the IP2326 "
              "balance pin into BAT_MID (which would drain the upper cell).")
PMOS("AO3401A", "CHG_BAL_G", "BAT_MID", "CHG_BAL_S", mpn="AO3401A (LCSC C15127)", note="rev K review: source to the 120 R, drain to the cell mid-point")
R("5k1", "CHG_BAL_G", "GND", note="datasheet R6 5.1k")
R("3M 1%", "CHG_BAL_G", "CHG_BAL_S", mpn="FRC0402F3004TS (LCSC C2998139)", note="datasheet R7 3.1M (3M is the nearest E-series value)")
S = SHEETS[2]
cur = S.block("ESP32 recovery pads (rev K review)", "UART0 TX/RX and IO0 for flashing the ESP32 directly if EdgeTX passthrough fails (GND: TP5; 3V3_RF: TP4; EN: TP10).")
TP("INTMOD_TX"); TP("INTMOD_RX"); TP("INTMOD_BOOT")


# nets that appear on more than one sheet -> global labels
net_sheets = collections.defaultdict(set)
for sh in SHEETS:
    for b in sh.blocks:
        for c in b["comps"]:
            for v in c.nets.values():
                if v:
                    net_sheets[v].add(sh.name)
GLOBAL = {n for n, s in net_sheets.items() if len(s) > 1 and n not in POWER_NETS}
pages = {}
for i, sh in enumerate(SHEETS):
    pages[sh.name] = build_sheet(sh, i + 2, GLOBAL)
build_root()


def build_symbol_library():
    """kicad/baton.kicad_sym + sym-lib-table: the symbols the sheets embed as baton:<name>, so ERC and
    'Update symbols from library' find the library (in a .kicad_sym the top-level name has no 'baton:' prefix)."""
    syms = "\n  ".join(SYM[n].sexpr().replace(f'(symbol "baton:{n}"', f'(symbol "{n}"', 1) for n in sorted(SYM))
    open(f"{OUT}/baton.kicad_sym", "w").write(
        f'(kicad_symbol_lib (version 20220914) (generator gen.py)\n  {syms}\n)\n')
    open(f"{OUT}/sym-lib-table", "w").write(
        '(sym_lib_table\n  (version 7)\n'
        '  (lib (name "baton")(type "KiCad")(uri "${KIPRJMOD}/baton.kicad_sym")(options "")(descr "Baton TX symbols, generated by schematic/gen.py"))\n)\n')


build_symbol_library()

# ------------------------------------------------------------------------------------------------ intended netlist, BOM, pin map
intended = collections.defaultdict(list)
allc = []
for sh in SHEETS:
    for b in sh.blocks:
        for c in b["comps"]:
            if c.sym.power:
                continue
            allc.append((sh.name, c))
            for k, v in c.nets.items():
                if v:
                    intended[v].append((c.ref, k))
json.dump({k: sorted(v) for k, v in intended.items()}, open(f"{OUT}/intended_netlist.json", "w"), indent=1)

rows = collections.OrderedDict()
for shn, c in allc:
    if c.sym.name == "TP":
        key = ("Test point", c.fp, "")
    else:
        key = (c.value, c.fp, c.mpn)
    rows.setdefault(key, []).append(c.ref)
with open(f"{OUT}/baton_main_BOM.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Qty", "Value", "MPN / description", "Footprint", "References"])
    for (val, fp, mpn), refs in rows.items():
        w.writerow([len(refs), val, mpn, fp, " ".join(sorted(refs, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))))])
with open(f"{OUT}/stm32_pinmap.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Pin", "Name", "Net", "Function"])
    func = {"USART1": "INTMOD_", "TIM4": "ENC_"}
    for num in sorted(pinmap):
        p = pinmap[num]
        net = MCU_NETS[num] or "(spare, NC)"
        alt = ""
        sig = p[3] if len(p) > 3 else []
        for key, pre in (("ADC1_INP", "STICK_"), ("ADC1_INP", "POT"), ("ADC1_INP", "_SENSE")):
            pass
        hint = {"STICK": "ADC1", "POT": "ADC1", "SENSE": "ADC1", "AUDIO_DAC": "DAC1_OUT1", "OLED_SCK": "SPI1_SCK", "OLED_MOSI": "SPI1_MOSI",
                "HAPTIC": "TIM3_CH1", "ENC_A": "TIM4_CH1", "ENC_B": "TIM4_CH2", "TRAINER_OUT": "TIM8_CH1", "TRAINER_IN": "TIM8_CH2 / TIM3_CH2",
                "SD_": "SDMMC1", "INTMOD_TX": "USART1_TX", "INTMOD_RX": "USART1_RX", "EXTMOD_TX": "USART2_TX (half-duplex)",
                "AUX_TX": "USART3_TX", "AUX_RX": "USART3_RX", "USB_D": "USB FS", "SWDIO": "SWD", "SWCLK": "SWD", "OSC": "RCC"}
        for k, v in hint.items():
            if net.startswith(k) or k in net:
                alt = v; break
        if net.startswith("SWO"): alt = "SWO"
        if net == "SD_DET": alt = "GPIO"
        w.writerow([num, short(p[1]), net, alt or ("power" if p[2] == "Power" else "GPIO" if MCU_NETS[num] else "")])
print("sheets:", {k: v for k, v in pages.items()})
print("parts:", len(allc), "nets:", len(intended), "global:", len(GLOBAL))
single = [n for n, v in intended.items() if len(v) < 2]
print("single-node nets:", single)
