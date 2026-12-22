import sys, math, cmath, buck_ti, ngs
kind=sys.argv[1]; which=sys.argv[2]; vin=float(sys.argv[3])
caps=buck_ti.BUCK1 if which=="1" else buck_ti.BUCK2
if kind=="step":
    i0,i1=(0.1,0.4) if which=="1" else (0.1,0.68)
    ts=0.35e-3; te=0.75e-3
    n=buck_ti.deck(vin,caps,i0,i1,tstep=ts,tend=te)
    # step up at ts, back down at ts+0.2 ms
    n=[ (f"Iload out 0 PWL(0 {i0} {ts} {i0} {ts+1e-6} {i1} {ts+0.2e-3} {i1} {ts+0.2e-3+1e-6} {i0})" if l.startswith("Iload") else l) for l in n]
    ngs.run(n); t=ngs.vec('time'); v=ngs.vec('out')
    if not t or t[-1]<te*0.99: print(f"STEP buck{which} vin {vin}: FAILED"); sys.exit()
    def win(a,b): return [v[i] for i in range(len(t)) if a<=t[i]<b]
    pre=sum(win(ts-50e-6,ts))/len(win(ts-50e-6,ts))
    up=win(ts,ts+0.2e-3); dn=win(ts+0.2e-3,te)
    # settle time: last time |v-final| > 1 % of 3.3 after the step-up (ripple-averaged roughly)
    fin=sum(win(ts+0.15e-3,ts+0.2e-3))/len(win(ts+0.15e-3,ts+0.2e-3))
    idx=[i for i in range(len(t)) if ts<=t[i]<ts+0.2e-3 and abs(v[i]-fin)>0.025]
    st=(t[idx[-1]]-ts)*1e6 if idx else 0
    # count zero-crossings of (v - fin) after the dip, as a ringing indicator (filtered by 10 mV band)
    print(f"STEP buck{which} vin {vin:.1f} V, {i0}->{i1} A: Vout {pre:.3f} V, undershoot {1e3*(pre-min(up)):.0f} mV, settles to +-25 mV in {st:.0f} us, "
          f"final {fin:.3f}; step-down overshoot {1e3*(max(dn)-fin):.0f} mV")
else:
    f=float(sys.argv[4]); iload=float(sys.argv[5]); amp=0.01
    settle=0.2e-3; ncyc=max(4,int(math.ceil(0.1e-3*f))); te=settle+ncyc/f
    n=buck_ti.deck(vin,caps,iload,iload,tstep=1,tend=te,inj=(f,amp))
    ngs.run(n); t=ngs.vec('time'); vo=ngs.vec('out'); vx=ngs.vec('fbtop')
    if not t or t[-1]<te*0.99: print(f"LOOP buck{which} vin {vin} f {f}: FAILED"); sys.exit()
    def dft(sig):
        acc=0; 
        for i in range(1,len(t)):
            if t[i]<settle: continue
            dt=t[i]-t[i-1]; acc+=sig[i]*cmath.exp(-2j*math.pi*f*t[i])*dt
        return acc
    X=dft(vx); Y=dft(vo); T=-Y/X
    print(f"LOOP buck{which} vin {vin:.1f} f {f/1e3:6.1f} kHz |T| {20*math.log10(abs(T)):6.1f} dB phase {math.degrees(cmath.phase(T)):7.1f} deg")
