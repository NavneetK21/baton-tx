"""Whole-board ngspice model from KiCad's own SPICE export (kicad-cli sch export netlist --format spice).
Passives keep KiCad's nets and values; every semiconductor / IC gets a model by reference designator, wired by the
schematic's pin->net map (netK.json). Usage: build(scenario_dict) -> list of netlist lines."""
import json, re
import os; S = os.environ.get("BATON_SIM_DIR", os.path.dirname(os.path.abspath(__file__)))
J = json.load(open(S + "/netK.json"))
PINS = {}
for k, v in J["pins"].items():
    r, p = k.split("|"); PINS.setdefault(r, {})[p] = v
VAL = {r: v[0] for r, v in J["comps"].items()}
def N(n):  # ngspice-safe node name
    return "0" if n == "GND" else re.sub(r"[^A-Za-z0-9_+.]", "_", n.lstrip("/"))
def P(ref, pin): return N(PINS[ref][pin]) if pin in PINS.get(ref, {}) else f"nc_{ref}_{pin}"
def num(v):
    v = v.strip().split()[0].replace("%", "")
    m = re.match(r"^(\d+)([pnumkKMR])(\d+)$", v)          # 4u7, 2k2, 6p8, 1R5
    if m: v = f"{m.group(1)}.{m.group(3)}{m.group(2)}"
    v = v.replace("R", "").replace("K", "k")
    v = re.sub(r"[^0-9.eE+\-pnumkMg]+$", "", v)
    if v.endswith("M"): v = v[:-1] + "Meg"
    return v or "1"
MODELS = """
.model SS34 D(Is=2e-5 N=1.1 Rs=0.03 Cjo=200p BV=40 IBV=1m)
.model TVS18 D(Is=1e-12 N=1 Rs=0.05 BV=20.5 IBV=1m)
.model BAT54 D(Is=2e-7 N=1.0 Rs=1 Cjo=10p BV=30)
.model ZEN12 D(Is=1e-12 Rs=5 BV=12 IBV=5m)
.model PESD5 D(Is=1e-12 Rs=1 BV=6.2 IBV=1m Cjo=35p)
.model LEDR D(Is=1e-19 N=1.8 Rs=8 BV=5)
.model LEDG D(Is=1e-22 N=2.0 Rs=10 BV=5)
.model LEDB D(Is=1e-24 N=2.1 Rs=10 BV=5)
.model PCH VDMOS(pchan Vto=-1.4 Kp=12 Rd=0.015 Rs=0.01 Cgdmax=200p Cgdmin=60p Cgs=550p Cjo=150p Is=1e-12 Rb=0.02)
.model NCH VDMOS(Vto=1.0 Kp=25 Rd=0.01 Rs=0.01 Cgdmax=150p Cgdmin=40p Cgs=500p Cjo=100p Is=1e-12 Rb=0.02)
.model N8205 VDMOS(Vto=0.8 Kp=40 Rd=0.008 Rs=0.006 Cgdmax=120p Cgdmin=40p Cgs=800p Cjo=200p Is=1e-12 Rb=0.02)
.model SWM SW(Vt=0.5 Ron=0.05 Roff=1e9)
"""
def buck(ref, sc):
    # behavioural TPS54202 (no loop model: TI publishes no compensation values and its PSpice model is encrypted):
    # enabled when EN > 1.21 V and VIN > 4.2 V (datasheet), output ramps with the 5 ms internal soft start to
    # 0.596 x (1 + Rtop/Rbottom) using this board's actual FB divider, behind 20 mOhm, into the real inductor + output caps.
    vin, sw, fb, en = P(ref, "3"), P(ref, "2"), P(ref, "4"), P(ref, "5")
    top = [r for r, pp in PINS.items() if r.startswith("R") and fb in (N(pp.get("1","")), N(pp.get("2",""))) and any(N(x).startswith("+3V3") for x in pp.values())]
    bot = [r for r, pp in PINS.items() if r.startswith("R") and fb in (N(pp.get("1","")), N(pp.get("2",""))) and "GND" in pp.values()]
    val = lambda r: float(num(VAL[r]).replace("k","e3").replace("Meg","e6"))
    vt = 0.596 * (1 + val(top[0]) / val(bot[0]))
    r = ref
    return [
        f"B{r}ok {r}ok 0 V = (V({en})>1.21 && V({vin})>4.2) ? 1 : 0",
        f"R{r}ss {r}ok {r}ss 1.67k", f"C{r}ss {r}ss 0 1u",          # ~5 ms to 95 %
        f"B{r}sw {r}src 0 V = V({r}ss)>0.02 ? min(V({vin})-0.2, {vt:.4f}*V({r}ss)) : 0",
        f"R{r}o {r}src {sw} 0.02",
        f"B{r}in {vin} 0 I = V({r}ss)>0.02 ? max(0,V({sw})*I(V{r}lm))/(0.9*max(V({vin}),1)) + 45u : V({vin})/2.8Meg",
        f"V{r}lm {sw} {sw}_l 0",
    ], (sw, f"{sw}_l")
def build(sc):
    L = [".title Baton TX rev K whole-board model (" + sc.get("name", "") + ")"]
    rows = open(S + "/baton.cir").read().splitlines()
    swfix = {}
    for line in rows[1:]:
        t = line.split()
        if not t or t[0].startswith(".") or t[0].startswith("*"): continue
        ref = t[0]
        if ref[0] in "RC" and not ref.startswith("RV") and not ref.startswith("RN") and len(t) >= 4 and not t[1].startswith("__"):
            a, b = N(t[1]), N(t[2])
            L.append(f"{ref} {a} {b} {num(' '.join(t[3:]))}" + (" ic=0" if ref[0] == "C" else ""))
        elif ref[0] == "L" and len(t) >= 4 and not t[1].startswith("__"):
            dcr = {"L1": 0.03, "L2": 0.071, "L3": 0.071}.get(ref, 0.05)
            L.append(f"{ref} {N(t[1])} {ref}_m {num(t[3])}"); L.append(f"R{ref}dcr {ref}_m {N(t[2])} {dcr}")
    # ---- models per reference
    def add(*x): L.extend(x)
    for ref, pins in PINS.items():
        v = VAL.get(ref, "")
        if ref.startswith("Q"):
            mdl = "PCH" if "3407" in v else "NCH"
            add(f"M{ref} {P(ref,'3')} {P(ref,'1')} {P(ref,'2')} {mdl}")
        elif ref == "U2":   # dual N 8205: 1,8 D; 2,3 S1; 4 G1; 5 G2; 6,7 S2
            add(f"MU2a {P(ref,'1')} {P(ref,'4')} {P(ref,'2')} N8205", f"MU2b {P(ref,'1')} {P(ref,'5')} {P(ref,'6')} N8205")
        elif ref.startswith("D") and ref not in ("D3", "D8"):
            mdl = {"SS34": "SS34", "SMBJ18A": "TVS18", "BZT52C12": "ZEN12", "red": "LEDR", "green": "LEDG", "blue": "LEDB"}.get(v, "SS34")
            add(f"D{ref} {P(ref,'2')} {P(ref,'1')} {mdl}")
        elif ref == "D3":  # BAT54C: 1,2 anodes, 3 common cathode
            add(f"DD3a {P(ref,'1')} {P(ref,'3')} BAT54", f"DD3b {P(ref,'2')} {P(ref,'3')} BAT54")
        elif ref == "D8":  # PESD5V0S2BT: lines 1,2 to common 3, bidirectional
            for pn in ("1", "2"):
                add(f"DD8{pn}a {P(ref,pn)} d8m{pn} PESD5", f"DD8{pn}b {P(ref,'3')} d8m{pn} PESD5")
        elif ref.startswith("F"):
            add(f"R{ref} {P(ref,'1')} {P(ref,'2')} 0.035")
        elif ref.startswith("FB"):
            add(f"L{ref} {P(ref,'1')} {ref}_m 0.3u", f"R{ref}s {ref}_m {P(ref,'2')} 0.1", f"R{ref}p {P(ref,'1')} {P(ref,'2')} 220")
        elif ref.startswith("RV"):
            add(f"R{ref}a {P(ref,'3')} {P(ref,'2')} 5k", f"R{ref}b {P(ref,'2')} {P(ref,'1')} 5k")
        elif ref == "RN1":
            for a, b in (("1","8"),("2","7"),("3","6"),("4","5")): add(f"R{ref}_{a} {P(ref,a)} {P(ref,b)} 47k")
        elif ref == "BT1":
            vc = sc.get("vcell", 4.2)
            if sc.get("reversed"):
                add(f"VBTa {P(ref,'2')} bt1a {vc}", f"RBTa bt1a {P(ref,'1')} 0.04", f"VBTb {P(ref,'4')} bt1b {vc}", f"RBTb bt1b {P(ref,'3')} 0.04")
            else:
                add(f"VBTa {P(ref,'1')} bt1a {vc}", f"RBTa bt1a {P(ref,'2')} 0.04", f"VBTb {P(ref,'3')} bt1b {vc}", f"RBTb bt1b {P(ref,'4')} 0.04")
        elif ref == "U1":   # HY2120 in its normal state: OD/OC high (= VDD) through 1k, 5 uA from VDD
            add(f"RU1od {P(ref,'5')} {P(ref,'1')} 1k", f"RU1oc {P(ref,'5')} {P(ref,'2')} 1k", f"IU1q {P(ref,'5')} {P(ref,'6')} 5u")
        elif ref == "U3":   # IP2326: off unless VBUS present; charging = constant current ICHG into VBAT, input by energy balance
            vb, bat = P(ref, "13"), P(ref, "21")
            ich = sc.get("ichg", 0.0)
            add(f"BU3ch {bat} 0 I = V({vb})>4.25 ? -{ich} : 0", f"BU3in {vb} 0 I = V({vb})>4.25 ? {ich}*V({bat})/(0.9*V({vb}))+1m : 0",
                f"IU3q {bat} 0 1u", f"RU3iset {P(ref,'11')} 0 1Meg", f"BU3iset {P(ref,'11')} 0 V = V({vb})>4.25 ? 0.5 : 0")
        elif ref in ("U4", "U5"):
            lines, (a, b) = buck(ref, sc); L.extend(lines)
            # the averaged switch node drives the real inductor: the export wrote 'L.. SW OUT'; reroute its SW end through the sense source
            swfix[a] = b
        elif ref == "U11":  # HT7533-1 LDO
            add(f"BU11 {P(ref,'3')} 0 V = max(0,min(3.3, V({P(ref,'2')})-0.1))", f"IU11q {P(ref,'2')} 0 2.5u")
        elif ref == "U6":   # STM32H563: supply load, GPIO behaviour per scenario
            add(f"BU6dd +3V3 0 I = V(+3V3)>2.0 ? {sc.get('i_mcu',0.12)} : V(+3V3)*1m", "CU6adc PA_dummy 0 1p")
            for net, (t0, lvl) in sc.get("gpio", {}).items():
                src = f"DC {lvl}" if t0 <= 0 else f"PWL(0 0 {t0} 0 {t0+1e-5} {lvl})"
                add(f"VG_{N(net)} g_{N(net)} 0 {src}", f"RG_{N(net)} g_{N(net)} {N(net)} 50")
        elif ref == "U8":   # ESP32 3V3 load (pin 2)
            add(f"BU8 {P(ref,'2')} 0 I = V({P(ref,'2')})>2.3 ? {sc.get('i_esp',0.10)} : 0")
        elif ref == "U9":   # E28 PA: idle 15 mA, TX bursts per scenario
            tx = sc.get("e28_tx")
            if tx: add(f"IU9tx {P(ref,'1')} 0 PULSE(0 0.565 {tx[0]} 10u 10u {tx[1]} {tx[2]})")
            add(f"BU9 {P(ref,'1')} 0 I = V({P(ref,'1')})>2.3 ? 0.015 : 0")
        elif ref == "U10":  # PAM8302 supply (quiescent 4 mA when SD high)
            add(f"BU10 {P(ref,'6')} 0 I = V({P(ref,'1')})>1.2 ? 0.004 : 1u")
        elif ref == "J4":   # OLED module ~25 mA on +3V3
            add(f"BJ4 {P(ref,'1')} 0 I = V({P(ref,'1')})>2.5 ? {sc.get('i_oled',0.025)} : 0")
        elif ref == "J5":   # microSD idle
            add(f"BJ5 {P(ref,'4')} 0 I = V({P(ref,'4')})>2.5 ? {sc.get('i_sd',0.001)} : 0")
        elif ref in ("P5", "P6"):  # gimbal pots: 3V3A / GND / X / Y, 10 k each, wiper per scenario
            w = sc.get("stick", 0.5)
            for pn in ("3", "4"):
                add(f"R{ref}{pn}a {P(ref,'1')} {P(ref,pn)} {10e3*(1-w)+1:.0f}", f"R{ref}{pn}b {P(ref,pn)} {P(ref,'2')} {10e3*w+1:.0f}")
    # USB sources
    if sc.get("vbus_c"): add(f"VUSBC {N(PINS['J1']['A9'])} 0 {sc['vbus_c']}")
    if sc.get("vbus_d"): add(f"VUSBD {N(PINS['J3']['A4'])} 0 {sc['vbus_d']}")
    # power button
    pb = sc.get("button")
    if pb == "held": add(f"SPB {N(PINS['SW1']['1'])} 0 pbc 0 SWM", "VPB pbc 0 1")
    elif pb: add(f"SPB {N(PINS['SW1']['1'])} 0 pbc 0 SWM", f"VPB pbc 0 PWL(0 0 {pb[0]} 0 {pb[0]+1e-5} 1 {pb[1]} 1 {pb[1]+1e-5} 0)")
    # inductors: KiCad wrote L between SW and OUT; the averaged switch drives SW directly, the sense source feeds the inductor
    out = []
    for line in L:
        t = line.split()
        if t and t[0] in ("L2", "L3"):
            sw = t[1]
            if sw in swfix: line = f"{t[0]} {swfix[sw]} {t[2]} {t[3]}"
        out.append(line)
    # 1 GOhm leak on every node (pin leakage): keeps capacitor-only nodes defined for DC
    nodes=set()
    for line in out:
        t=line.split()
        if not t or t[0][0] in ".*" : continue
        k=t[0][0].upper()
        if k in "RCLDV": nodes.update(t[1:3])
        elif k=="M": nodes.update(t[1:4])
        elif k in "GBI": nodes.update(t[1:3])
        elif k=="S": nodes.update(t[1:5])
    for i,nd in enumerate(sorted(x for x in nodes if x!="0" and not x.startswith(("cur","V(","I(")) and "=" not in x)):
        out.append(f"Rlk{i} {nd} 0 1G")
    out += sc.get("extra", [])
    out += MODELS.strip().split("\n")
    out += [".options reltol=1e-3 gmin=1e-12 itl1=500 itl4=200"]
    out += sc.get("analysis", [".op"]) + [".end"]
    return out
