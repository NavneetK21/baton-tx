import ngs, random, statistics as st
print("== 4. One cell reversed: lumped pack model with every IC pin's ESD diodes (IP2326 VBATM->GND, HY2120 VC/VDD->VSS, FS8205 body diodes)")
for case,(va,vb) in {"cell B (BAT_MID..BAT_NEG) reversed":(4.2,-4.2),"cell A (VBAT_CELL..BAT_MID) reversed":(-4.2,4.2),"both reversed":(-4.2,-4.2)}.items():
    n=[".title rev", f"VA vcell mid_i {va}", "RA mid_i mid 0.05", f"VB mid neg_i {vb}", "RB neg_i neg 0.05",
       "Rf1 vcell vbat 0.02",
       # HY2120: VDD (via R1 330) and VC (via R2 330) ESD to VSS (=BAT_N); FS8205 between BAT_N (S1) and GND (S2), FETs off -> two back-to-back body diodes
       "R1 vbat pvdd 330", "C1 pvdd batn 100n", "Dvdd batn pvdd DE", "Dvdd2 pvdd vddmax DE", "Vclamp vddmax batn 6.5",
       "R2 mid pvc 330", "Dvc1 batn pvc DE", "Dvc2 pvc pvdd DE",
       "Rbatn neg batn 1m", "Db1 batn d DB", "Db2 0 d DB", "Rds batn d 1G",
       # IP2326: VBATM pin via R9 120, ESD diodes to GND and to its VBAT pin
       "R9 mid vbm 120", "Dm1 0 vbm DE", "Dm2 vbm vbat DE",
       # IP2326 BAT pin, SMBJ/TVS, system: D1 SS34 into VSYS (off: radio off), VBAT_SENSE divider 1M/330k
       "Dtvs 0 vbat DTVS", "Rsen1 vbat vs 1Meg", "Rsen2 vs 0 330k", "Dip 0 vbat DB",
       ".model DE D(Is=1e-14 N=1.05 Rs=5)", ".model DB D(Is=1e-12 N=1.1 Rs=0.02)", ".model DTVS D(Is=1e-12 Rs=0.05 BV=20)",
       ".op", ".end"]
    ngs.run(n); g=lambda x:ngs.vec(x)[-1]
    i9=(g('mid')-g('vbm'))/120; i2=(g('mid')-g('pvc'))/330; i1=(g('vbat')-g('pvdd'))/330; ibd=-ngs.vec('va#branch')[-1]
    print(f"  {case}: R9/VBATM pin {i9*1e3:+.1f} mA (R9 {i9*i9*120*1e3:.0f} mW, 1206 = 250 mW), HY2120 VC {i2*1e3:+.1f} mA, VDD {i1*1e3:+.1f} mA, VBAT {g('vbat'):+.2f} V, VSYS-sense pin {g('vs'):+.2f} V, cell A current {ibd*1e3:+.0f} mA")
print()
print("== 3. Monte Carlo, 20 000 boards: 1 % resistors, TPS54202 Vref 0.596 V +-1.5 %, EN threshold 1.21 V +-4 %, IP2326 ICHG +-10 %, VDDA = +3V3A")
random.seed(1); N=20000
def r(v,t=0.01): return v*(1+random.uniform(-t,t))
res={k:[] for k in ("v33","von","vbat","ich","rdet")}
for _ in range(N):
    vref=0.596*r(1,0.015)
    v33=vref*(1+r(100e3)/r(22e3)); res["v33"].append(v33)
    # buck-1 turn-on, divider 100k/30k vs EN threshold
    res["von"].append(1.21*r(1,0.04)*(r(100e3)+r(30e3))/r(30e3))
    # VBAT reading at a true 8.40 V: ADC ref is VDDA = +3V3A (= buck-1 output, uncalibrated), firmware assumes 3.300 V and 1330/330
    vs=8.40*r(330e3)/(r(1e6)+r(330e3)); code=vs/v33; res["vbat"].append(code*3.300*1330/330)
    res["ich"].append(90000/r(133e3)*r(1,0.10))
def q(x,p): x=sorted(x); return x[int(p*(len(x)-1))]
for k,lab,u in (("v33","+3V3 / +3V3_RF",""),("von","buck-1 turn-on VSYS_SW (no EN hysteresis)",""),("vbat","EdgeTX VBAT reading at a true 8.40 V",""),("ich","charge current","")):
    x=res[k]; print(f"  {lab:44s}: mean {st.mean(x):.3f}, 0.1 % {q(x,0.001):.3f}, 99.9 % {q(x,0.999):.3f}")
print("  E28 VCC limits 2.5-3.6 V, STM32 VDD 1.71-3.6 V, ESP32 3.0-3.6 V; charge current limited by the 0.6 mm In2 VBUS run (designed for 0.68 A)")
