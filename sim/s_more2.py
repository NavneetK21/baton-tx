import ngs, math, ctypes, build
print("== 4. One cell inserted backwards (the other correct), radio off")
# cell A correct (VBAT_CELL-BAT_MID = +4.2), cell B reversed (BAT_MID-BAT_NEG = -4.2)
sc={"name":"rev1","vcell":4.2,"analysis":[".op"]}
n=build.build(sc); n=[("VBTb bt1b_r "+l.split()[1]+" 4.2") if l.startswith("VBTb") else l for l in n]
n=[l.replace("RBTb bt1b ","RBTb bt1b_r ") if l.startswith("RBTb") else l for l in n]
ngs.run(n)
g=lambda nd:(ngs.vec(build.N(nd).lower()) or [float('nan')])[-1]
i_r9=(g('/Power/BAT_MID')-g('/Power/CHG_VBATM'))/120; i_r2=(g('/Power/BAT_MID')-g('/Power/PROT_VC'))/330
print(f"  VBAT {g('VBAT'):.2f} V, BAT_MID {g('/Power/BAT_MID'):.2f} V, BAT_NEG {g('/Power/BAT_NEG'):.2f} V, VSYS {g('VSYS'):.2f} V")
print(f"  current via R9 (120R) toward IP2326 VBATM {i_r9*1e3:.1f} mA, via R2 (330R) toward HY2120 VC {i_r2*1e3:.1f} mA (model: IC inputs only have 1 GOhm leaks -> a real IC's ESD diodes would carry this)")
print()
print("== 6. ESP32 -> E28 SPI at 17.5 MHz: routed lengths 48-66 mm on In2 (stripline, ~55 ohm), 33R series at the ESP on SCK/MOSI")
for name,rs,length in (("SCK (33R)",33,53e-3),("MOSI (33R)",33,58e-3),("MISO from SX1281 (no R)",0.01,55e-3)):
    td=length/1.5e8   # In2 stripline, er ~4.3 -> ~6.7 ns/m
    net=[".title spi", "Vd d 0 PULSE(0 3.3 5n 2n 2n 26n 57.1n)", "Rdrv d a 25", f"Rs a b {rs}", f"T1 b 0 c 0 Z0=55 TD={td}", "Cin c 0 5p", "Rin c 0 1Meg", ".tran 0.05n 120n", ".end"]
    ngs.run(net); t=ngs.vec('time'); v=ngs.vec('c')
    w=[i for i in range(len(t)) if 5e-9<t[i]<40e-9]
    print(f"  {name:24s}: receiver peak {max(v[i] for i in w):.2f} V ({100*(max(v[i] for i in w)-3.3)/3.3:+.0f} %), undershoot {min(v[i] for i in range(len(t)) if 33e-9<t[i]<60e-9):.2f} V, one-way delay {td*1e9:.2f} ns")
print("   (SX1281 / ESP32 input abs max VDD + 0.3 V = 3.6 V)")
print()
print("== 7. +3V3_RF power-delivery impedance at the E28 VCC pin (real caps: C48/C47 22u + C45 100n at the E28, C25/C26 22u at L3, C44 22u + C49 100n at the ESP32)")
def cv(name):
    p=ngs._lib.ngGet_Vec_Info(name.encode()); v=p.contents; a=ctypes.cast(v.v_compdata, ctypes.POINTER(ctypes.c_double*2)); return [complex(a[i][0],a[i][1]) for i in range(v.v_length)]
# 22 uF 0805 X5R at 3.3 V ~ 13 uF effective, ESR 5 mOhm, ESL 0.5 nH; 100 nF 0402 ESL 0.3 nH; traces: E28<->L3 ~30 mm (~25 nH, 20 mOhm), E28<->ESP ~25 mm on In2 (~20 nH)
net=[".title pdn", "Iin 0 e28 AC 1",
     "C48 e28 a48 13u", "R48 a48 b48 5m", "L48 b48 0 0.5n", "C47 e28 a47 13u", "R47 a47 b47 5m", "L47 b47 0 0.5n", "C45 e28 a45 100n", "R45 a45 b45 20m", "L45 b45 0 0.3n",
     "Lt1 e28 m1 25n", "Rt1 m1 l3 20m", "C25 l3 a25 13u", "R25 a25 b25 5m", "L25 b25 0 0.5n", "C26 l3 a26 13u", "R26 a26 b26 5m", "L26 b26 0 0.5n",
     "Rbuck l3 bk 30m", "Lbuck bk 0 3u",
     "Lt2 e28 m2 20n", "Rt2 m2 esp 25m", "C44 esp a44 13u", "R44 a44 b44 5m", "L44 b44 0 0.5n", "C49 esp a49 100n", "R49 a49 b49 20m", "L49 b49 0 0.3n",
     ".ac dec 50 1k 200Meg", ".end"]
ngs.run(net); f=[x.real for x in cv('frequency')]; z=[abs(x) for x in cv('e28')]
for ft in (10e3,50e3,100e3,500e3,1e6,10e6,50e6,100e6):
    k=min(range(len(f)),key=lambda i:abs(f[i]-ft)); print(f"  |Z| at {ft/1e6:8.3f} MHz: {z[k]*1e3:7.1f} mOhm")
print(f"   target for a 580 mA PA step with < 100 mV droop: {0.1/0.58*1e3:.0f} mOhm; peak |Z| over 1 kHz-200 MHz: {max(z)*1e3:.0f} mOhm at {f[z.index(max(z))]/1e6:.2f} MHz")
