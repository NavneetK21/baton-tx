import build, ngs
def run(sc):
    n=build.build(sc); log=ngs.run(n)
    err=[l for l in log if ('rror' in l or 'too small' in l)]
    if err: print("  ERR",err[:3])
    t=ngs.vec('time'); g=lambda nd:(ngs.vec(build.N(nd).lower()) or [])
    return t,g
def first(t,v,cond,after=0):
    return next((t[i] for i in range(len(t)) if t[i]>=after and cond(v[i])),None)
print("== S4 power-up: button pressed at 10 ms (held 1 s, like the EdgeTX 4-box hold), MCU drives PWR_HOLD at 60 ms,")
print("        RF_PWR_EN at 150 ms, E28 TX bursts 1 ms every 4 ms from 250 ms (580 mA peaks), button released at 1.01 s")
sc={"name":"powerup","vcell":3.6,"button":(0.010,1.010),
    "gpio":{"PWR_HOLD":(0.060,3.3),"RF_PWR_EN":(0.150,3.3)},"i_mcu":0.12,"i_esp":0.10,"e28_tx":(0.250,1e-3,4e-3),
    "analysis":[".tran 20u 1.1 0 20u uic"]}
t,g=run(sc)
vsw,v33,vrf,vh,ib=g('VSYS_SW'),g('+3V3'),g('+3V3_RF'),g('PWR_HOLD'),ngs.vec('vbta#branch')
if t:
    print(f"  VSYS_SW > 6 V at {1e3*first(t,vsw,lambda x:x>6.0):.2f} ms; +3V3 reaches 3.0 V at {1e3*first(t,v33,lambda x:x>3.0):.2f} ms (5 ms soft start)")
    print(f"  +3V3_RF reaches 3.0 V at {1e3*first(t,vrf,lambda x:x>3.0,0.15):.2f} ms after RF_PWR_EN at 150 ms")
    ipk=max(-x for x in ib); print(f"  peak pack current {ipk:.2f} A")
    w=[i for i in range(len(t)) if 0.30<t[i]<0.90]
    print(f"  during TX bursts: +3V3_RF min {min(vrf[i] for i in w):.3f} V, max {max(vrf[i] for i in w):.3f} V;  +3V3 min {min(v33[i] for i in w):.3f} V")
    k=min(range(len(t)),key=lambda i:abs(t[i]-1.09)); print(f"  after the button is released (1.09 s): VSYS_SW {vsw[k]:.2f} V, +3V3 {v33[k]:.3f} V (latched by PWR_HOLD)")
print("== S5 power-off: radio on, MCU releases PWR_HOLD at 50 ms")
sc={"name":"poweroff","vcell":3.9,"gpio":{"RF_PWR_EN":(0,3.3)},"extra":["VHOLD g_hold 0 PWL(0 3.3 0.05 3.3 0.05001 0)","RHOLD g_hold PWR_HOLD 50"],
    "analysis":[".tran 20u 0.25 0 20u"],"i_mcu":0.12,"i_esp":0.10}
t,g=run(sc)
if t:
    vsw,v33=g('VSYS_SW'),g('+3V3')
    print(f"  +3V3 below 2.0 V {1e3*(first(t,v33,lambda x:x<2.0,0.05)-0.05):.1f} ms after release; VSYS_SW below 1 V after {1e3*(first(t,vsw,lambda x:x<1.0,0.05) or float('nan')-0.05):.0f} ms")
