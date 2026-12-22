import ngs
def sim(vbat, label):
    net = f"""
.title soft power latch {label}
* pack + fuse/protection approx 0.1 ohm, then D1 SS34 to VSYS
Vbat bat 0 {vbat}
Rbat bat vbat 0.1
D1 vbat vsys SS34
Ctvs vsys 0 10u
* Q1 AO3407A P-FET: drain VSYS_SW, gate PWR_GATE_Q, source VSYS
M1 vsw gq vsys AO3407A
Rpu vsys gate 100k
Css vsys gate 47n
Rg gate gq 4.7k
DZ gq vsys BZT12
* Q2 AO3400A on PWR_HOLD
M2 gate hold 0 AO3400A
Rh hold 0 100k
Ch hold 0 1u
* BAT54C: anodes gate / swn, common cathode btn
DA gate btn BAT54
DB swn btn BAT54
Rsw swn v33 10k
* power button: pressed 10 ms .. 310 ms
Sbtn btn 0 pb 0 SWM
Rbtnleak btn 0 100Meg
Vpb pb 0 PWL(0 0 10m 0 10.1m 1 310m 1 310.1m 0)
* MCU drives PWR_HOLD high 60 ms after +3V3 is up (modelled from t=80 ms) and low at 600 ms (power-off)
Vmcu mcu 0 PWL(0 0 80m 0 80.1m 3.3 600m 3.3 600.1m 0)
Rmcu mcu hold 100
* downstream caps on VSYS_SW: C27 10u + two buck inputs 10u+100n each (ceramics derated ~50 % at 8 V)
Cin vsw 0 15u
* bucks: off below the 5.3 V EN threshold, then ~2.5 W total load (MCU, OLED, RF idle)
Bload vsw 0 I = 2.5/max(V(vsw),1) / (1+exp(-(V(vsw)-5.3)*20))
Rleak vsw 0 1Meg
* +3V3 proxy (for the PWR_SW_N pull-up) follows the main buck
Bv33 v33 0 V = 3.3/(1+exp(-(V(vsw)-5.3)*20))
.model SS34 D(Is=2e-5 N=1.1 Rs=0.03 Cjo=200p BV=40)
.model BAT54 D(Is=2e-7 N=1.0 Rs=1 Cjo=10p BV=30)
.model BZT12 D(Is=1e-12 Rs=5 BV=12 IBV=5m)
.model AO3407A VDMOS(pchan Vto=-1.4 Kp=12 Rd=0.015 Rs=0.01 Cgdmax=200p Cgdmin=60p Cgs=550p Cjo=150p Is=1e-12 Rb=0.02)
.model AO3400A VDMOS(Vto=1.0 Kp=25 Rd=0.01 Rs=0.01 Cgdmax=150p Cgdmin=40p Cgs=500p Cjo=100p Is=1e-12 Rb=0.02)
.model SWM SW(Vt=0.5 Ron=0.1 Roff=1e9)
.options reltol=1e-3 gmin=1e-10
.tran 20u 900m 0 20u
.end"""
    log = ngs.run(net.strip().split("\n"))
    err = [l for l in log if "rror" in l]
    if err: print(label, "ERRORS:", err[:5]); return
    t = ngs.vec("time"); vsw = ngs.vec("vsw"); vs = ngs.vec("vsys"); gq = ngs.vec("gq"); swn = ngs.vec("swn")
    i1 = ngs.vec("vbat#branch")
    def at(ms, v): k = min(range(len(t)), key=lambda j: abs(t[j]-ms/1e3)); return v[k]
    vgs = [g - s for g, s in zip(gq, vs)]
    ipk = max(-x for x in i1)
    # time VSYS_SW crosses 90 % of VSYS after press
    t90 = next((t[k] for k in range(len(t)) if t[k] > 0.01 and vsw[k] > 0.9*vs[k]), None)
    toff = next((t[k] for k in range(len(t)) if t[k] > 0.6 and vsw[k] < 1.0), None)
    print(f"--- {label}: pack {vbat} V")
    print(f"  VSYS {at(5, vs):.2f} V before press; VSYS_SW before press {at(5, vsw):.3f} V (off = good)")
    print(f"  VSYS_SW reaches 90 % at {1e3*(t90-0.01):.1f} ms after the press; peak pack current (inrush) {ipk:.2f} A")
    print(f"  Q1 Vgs most negative {min(vgs):.2f} V (AO3407A limit -20 V, clamp target -12 V)")
    print(f"  PWR_SW_N while pressed {at(200, swn):.2f} V (low = press seen); after release {at(400, swn):.2f} V")
    print(f"  VSYS_SW at 500 ms (button released, MCU holding) {at(500, vsw):.2f} V  -> latch holds: {at(500, vsw) > 5.5}")
    iq=ngs.vec("m1#branch") or []
    vgs650=at(650, gq)-at(650, vs)
    toff53 = next((t[k] for k in range(len(t)) if t[k] > 0.6 and vsw[k] < 5.3), None)
    print(f"  after MCU releases PWR_HOLD at 600 ms: Q1 Vgs at 650 ms {vgs650:.2f} V (0 = off); bucks stop (VSYS_SW < 5.3 V) {1e3*(toff53-0.6):.1f} ms later" if toff53 else "  !! still above 5.3 V 300 ms after release")
    # inrush width: time pack current > 1 A
    w=sum(t[k+1]-t[k] for k in range(len(t)-1) if -i1[k]>1.0 and t[k]<0.05)
    print(f"  inrush > 1 A lasts {w*1e6:.0f} us")
sim(8.4, "full pack"); sim(6.0, "empty pack")
