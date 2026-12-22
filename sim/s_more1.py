import ngs, math, ctypes
def peak(netlist, node, t0=0):
    ngs.run(netlist); t=ngs.vec('time'); v=ngs.vec(node); return max(v[i] for i in range(len(t)) if t[i]>=t0), t, v
print("== 1. USB hot-plug: 5 V source, 1 m cable (0.75 uH, 0.05-0.25 ohm), contacts close at t=10 us")
for rc in (0.05,0.15,0.25):
    # charge port J1: VBUS_C has C3/C4 10u at J1 + C69 10u + C70 100n near U3 (ceramic ESR ~5 mOhm), IP2326 input ~1 mA at plug-in
    n=[".title hotplug C", "Vs s 0 PWL(0 0 10u 0 10.05u 5)", "Lc s a 0.75u", f"Rc a b {rc}", "Ssw b vbus ctl 0 SWM", "Vctl ctl 0 PWL(0 0 10u 0 10.001u 1)",
       "C3 vbus e3 10u", "Re3 e3 0 5m", "C4 vbus e4 10u", "Re4 e4 0 5m", "Lp vbus u3 20n", "C69 u3 e69 10u", "Re69 e69 0 5m", "C70 u3 0 100n", "Rld u3 0 5k",
       ".model SWM SW(Vt=0.5 Ron=0.01 Roff=1e9)", ".tran 5n 200u 0 5n", ".end"]
    pk,t,v=peak(n,'vbus'); print(f"  charge port, cable R {rc:.2f} ohm: VBUS_C peak {pk:.2f} V  (IP2326 VIN abs max 25 V, caps 25 V)")
for rc in (0.05,0.15):
    # data port J3: VBUS_D has only C43 1u + USBLC6 (VBUS pin clamp ~6.2 V) + R28 1k / R29 2k divider to PB6
    n=[".title hotplug D", "Vs s 0 PWL(0 0 10u 0 10.05u 5)", "Lc s a 0.75u", f"Rc a b {rc}", "Ssw b vbus ctl 0 SWM", "Vctl ctl 0 PWL(0 0 10u 0 10.001u 1)",
       "C43 vbus e43 1u", "Re43 e43 0 10m", "Dlc 0 vbus DLC", ".model DLC D(BV=6.5 IBV=1m Is=1e-12 Rs=0.5)", "R28 vbus det 1k", "R29 det 0 2k", "Dpb det vdd DESD", "Vdd vdd 0 0", ".model DESD D(Is=1e-14)",
       ".model SWM SW(Vt=0.5 Ron=0.01 Roff=1e9)", ".tran 5n 200u 0 5n", ".end"]
    ngs.run(n); t=ngs.vec('time'); vb=ngs.vec('vbus'); vd=ngs.vec('det')
    idet=max((vb[i]-vd[i])/1e3 - vd[i]/2e3 for i in range(len(t)))
    print(f"  data port, cable R {rc:.2f} ohm: VBUS_D peak {max(vb):.2f} V (USBLC6 clamps), PB6 pin peak {max(vd):.2f} V with the radio OFF, clamp current {idet*1e3:.2f} mA (limit 5 mA)")
print()
print("== 2. Low-battery brown-out: cells at 3.0 V (HY2120 cut-off 2.9 V), 0.10 ohm each + 0.03 ohm path, E28 580 mA TX bursts")
import sys; sys.path.insert(0,'.')
import build
for rcell in (0.05,0.10,0.15):
    sc={"name":"brown","vcell":3.0,"gpio":{"PWR_HOLD":(0,3.3),"RF_PWR_EN":(0,3.3)},"i_mcu":0.12,"i_esp":0.10,"e28_tx":(0.002,1e-3,4e-3),
        "analysis":[".tran 5u 0.02 0 5u"]}
    n=build.build(sc); n=[l.replace("RBTa bt1a "," RBTa bt1a ").replace(" 0.04",f" {rcell}") if l.startswith(("RBTa","RBTb")) else l for l in n]
    ngs.run(n); t=ngs.vec('time'); vsw=ngs.vec('vsys_sw'); en=ngs.vec('power_buck1_en'); v33=ngs.vec('+3v3'); vrf=ngs.vec('+3v3_rf'); vb=ngs.vec('vbat')
    w=[i for i in range(len(t)) if t[i]>0.004]
    print(f"  cell R {rcell:.2f} ohm: VBAT min {min(vb[i] for i in w):.2f} V, VSYS_SW min {min(vsw[i] for i in w):.2f} V, U4 EN min {min(en[i] for i in w):.3f} V (off below ~1.19 V),"
          f" +3V3 min {min(v33[i] for i in w):.3f} V, +3V3_RF min {min(vrf[i] for i in w):.3f} V")
