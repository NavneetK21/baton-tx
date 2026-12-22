import build, ngs
def op(sc):
    n=build.build(sc); log=ngs.run(n)
    err=[l for l in log if 'rror' in l or 'singular' in l]
    if err: print("  ERR",err[:3])
    return lambda node: (ngs.vec(build.N(node).lower()) or [float('nan')])[-1]
def ibat(): v=ngs.vec('vbta#branch'); return -v[-1] if v else float('nan')
print("== S1 radio OFF, pack 2 x 4.2 V (storage drain)")
v=op({"name":"off"}); print(f"  battery current {ibat()*1e6:.1f} uA  VSYS {v('VSYS'):.3f} V  VSYS_SW {v('VSYS_SW'):.4f} V  +3V3 {v('+3V3'):.4f} V  VBAT_RTC {v('VBAT_RTC'):.3f} V")
for vc,label in ((4.2,"full 8.4 V"),(3.0,"empty 6.0 V")):
    print(f"== S2 radio ON ({label}), MCU holding PWR_HOLD, RF_PWR_EN high, typical loads")
    v=op({"name":"on","vcell":vc,"gpio":{"PWR_HOLD":(0,3.3),"RF_PWR_EN":(0,3.3),"AUDIO_EN":(0,3.3)},"i_mcu":0.12,"i_esp":0.10})
    for n in ("VBAT","VSYS","VSYS_SW","/Power/BUCK1_EN","/Power/BUCK1_FB","+3V3","/Power/BUCK2_FB","+3V3_RF","+3V3A","+3V3_AUD","VBAT_SENSE","VBAT_RTC","/Power/PWR_GATE_Q","/Power/PROT_VDD","/Power/BAT_N","/Power/BAT_NEG","/MCU/USB_VBUS_DET"):
        print(f"   {n:20s} {v(n):8.4f} V")
    print(f"   battery current {ibat()*1e3:.1f} mA  -> pack power {ibat()*2*vc:.2f} W")
    vb,vs=v('VBAT'),v('VSYS'); print(f"   D1 drop {vb-vs:.3f} V,  VBAT_SENSE x(1M+330k)/330k = {v('VBAT_SENSE')*1330/330:.3f} V (reads VBAT {vb:.3f})")
