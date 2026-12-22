import build, ngs, math, ctypes
def op(sc):
    ngs.run(build.build(sc)); return lambda nd:(ngs.vec(build.N(nd).lower()) or [float('nan')])[-1]
def br(name):
    v=ngs.vec(name.lower()+'#branch'); return v[-1] if v else float('nan')
print("== S3 USB charging (IP2326 ICHG = 90000/133k = 0.68 A into the pack)")
for lab,sc in (("bottom port J1 5.0 V, radio off",{"vbus_c":5.0}),("top port J3 5.0 V via D9, radio off",{"vbus_d":5.0}),
               ("both ports 5.0 V",{"vbus_c":5.0,"vbus_d":5.0}),
               ("bottom port, radio ON while charging",{"vbus_c":5.0,"gpio":{"PWR_HOLD":(0,3.3),"RF_PWR_EN":(0,3.3)}})):
    sc.update({"name":"chg","vcell":3.7,"ichg":0.68})
    v=op(sc)
    print(f"  {lab:38s}: VBUS_C {v('/Power/VBUS_C'):.3f} V, USB in J1 {-br('vusbc')*1e3 if 'vbus_c' in sc else 0:6.0f} mA, J3 {-br('vusbd')*1e3 if 'vbus_d' in sc else 0:6.0f} mA, "
          f"USB_VBUS_DET {v('/MCU/USB_VBUS_DET'):.2f} V, pack current {br('vbta')*1e3:+.0f} mA (+ = charging)")
print("   IP2326 VIN_UVSET 1k -> input UV limit 4.25 V; any VBUS_C above it keeps the full 0.68 A")
print()
print("== S6 stick ADC input: 1k/10n filter, STM32H5 12-bit ADC sample cap 3 pF switched in for 2.5 cycles @ 75 MHz (33 ns)")
for rs,lab in ((2.5e3,"gimbal wiper mid-scale (2.5k source)"),(5e3,"face pot mid-scale (5k source)"),(248e3,"VBAT_SENSE divider (1M||330k)")):
    rf=1e3 if rs<1e5 else 0; cf=10e-9 if rs<1e5 else 100e-9
    net=[".title adc kick", "Vs src 0 1.65", f"Rs src a {rs}", f"Rf a pin {rf if rf else 0.001}", f"Cf pin 0 {cf}",
         "Ssh pin cs ctl 0 SWM", "Csh cs 0 3p ic=0", "Vctl ctl 0 PULSE(0 1 1u 1n 1n 33n 1m)", ".model SWM SW(Vt=0.5 Ron=500 Roff=1e12)",
         ".ic V(pin)=1.65 V(a)=1.65", ".tran 1n 3u 0 1n uic", ".end"]
    ngs.run(net); t=ngs.vec('time'); vp=ngs.vec('pin'); vc=ngs.vec('cs')
    k=max(i for i in range(len(t)) if t[i]<=1e-6+33e-9); err=(1.65-vc[k]); lsb=3.3/4096
    print(f"  {lab:38s}: sample-cap error at end of sampling {err*1e3:.3f} mV = {err/lsb:.2f} LSB; pin dip {(1.65-min(vp))*1e3:.3f} mV")
print()
print("== S9 +3V3 -> +3V3A filter (BLM18PG221 + C34 1u + C35 100n + C21 100n + C20 1u + C74 4.7u)")
def cv(name):
    p=ngs._lib.ngGet_Vec_Info(name.encode()); v=p.contents; a=ctypes.cast(v.v_compdata, ctypes.POINTER(ctypes.c_double*2)); return [complex(a[i][0],a[i][1]) for i in range(v.v_length)]
net=[".title 3v3a filter","Vin in 0 AC 1","Lfb in m 0.3u","Rfbs m out 0.1","Rfbp in out 220","C34 out e1 1u","Re1 e1 0 10m","C35 out e2 100n","Re2 e2 0 20m",
     "C21 out e3 100n","Re3 e3 0 20m","C20 out e4 1u","Re4 e4 0 10m","C74 out e5 4.7u","Re5 e5 0 8m","Rload out 0 100",".ac dec 50 1k 100Meg",".end"]
ngs.run(net); f=[x.real for x in cv('frequency')]; o=cv('out')
for ft in (250e3,500e3,1e6,10e6,100e6):
    k=min(range(len(f)),key=lambda i:abs(f[i]-ft)); print(f"  attenuation at {ft/1e6:7.2f} MHz: {20*math.log10(abs(o[k])):6.1f} dB")
print("   (250 kHz = PAM8302 class-D switching, 500 kHz = TPS54202)")
print()
print("== S8 trainer input: another radio drives 5 V PPM into the ring while the Baton is OFF (PC7 FT pin, abs-max 4.0 V unpowered)")
for r47 in (1e3,10e3):
    net=[".title trainer", "Vppm ring 0 5", f"R47 ring pin {r47}", "Dclamp pin vdd DESD", "Rvdd vdd 0 5", ".model DESD D(Is=1e-14 N=1)", ".op", ".end"]
    ngs.run(net); vpin=ngs.vec('pin')[-1]; i=(5-vpin)/r47
    print(f"  R47 = {r47/1e3:.0f}k: injected current {i*1e3:.2f} mA into the pin's clamp (pin {vpin:.2f} V; STM32 limit 5 mA per pin)")
