import ngs, sys, math, time
import os; LIB=os.path.join(os.path.dirname(os.path.abspath(__file__)),"TPS54202H_ng.lib").replace("\\","/")
ngs.cmd("set ngbehavior=psa")
def caps(net, lst):
    out=[]
    for i,(c,esr,esl) in enumerate(lst):
        out += [f"Co{i} {net} co{i}a {c} ic=3.3", f"Rco{i} co{i}a co{i}b {esr}", f"Lco{i} co{i}b 0 {esl}"]
    return out
# effective capacitance at 3.3 V DC bias (Samsung CL21A226MAQNNNE 22u 25V X5R 0805 ~13 uF; 10u 0805 ~6.5 uF; 4u7 0603 ~2.5 uF)
BUCK1=[("13u","3m","0.4n")]*2+[("6.5u","4m","0.4n")]*2+[("2.5u","6m","0.4n"),("4u","100m","1n")]   # last = +3V3A bank behind the ferrite
BUCK2=[("13u","3m","0.4n")]*5
def deck(vin, outcaps, i0, i1, tstep=1.5e-3, tend=2.5e-3, inj=None, cff="56p"):
    n=[".title TPS54202 load step", f".include \"{LIB}\"",
       f"VIN vin_s 0 {vin}", "Rsrc vin_s vin 0.05",
       f"Cin1 vin cin1a 8u ic={vin}", "Rcin1 cin1a 0 5m", f"Cin2 vin 0 100n ic={vin}",
       "Ren1 vin en 100k", "Ren2 en 0 36k",
       "XU1 boot en 0 sw vin fb TPS54202H_TRANS PARAMS: STEADY_STATE=1",
       "Cbst boot sw 100n ic=5", "Csw sw 0 100p",
       "L1 sw lx 15u", "Rdcr lx out 0.09",
       *caps("out", outcaps)]
    if inj:  # Middlebrook voltage injection between the output and the divider top
        f,a=inj; n += [f"Vinj out fbtop SIN(0 {a} {f})"]
        top="fbtop"
    else: top="out"
    n += [f"R2 {top} fb 100k", f"C6 {top} fb {cff}", "R3 fb 0 22k",
          f"Iload out 0 PWL(0 {i0} {tstep} {i0} {tstep+1e-6} {i1})",
          ".options reltol=2e-3 abstol=1e-8 vntol=1e-5 method=gear rshunt=1e9 itl4=200",
          f".ic V(out)=3.3 V(vin)={vin} V(boot)=5 V(fb)=0.596", f".tran 20n {tend} 0 20n uic", ".end"]
    return n
if __name__=="__main__":
    t0=time.time()
    log=ngs.run(deck(8.4, BUCK1, 0.1, 0.1, tend=0.4e-3))
    err=[l for l in log if 'rror' in l or 'unknown' in l.lower() or 'singular' in l]
    print("errors:",err[:8]); t=ngs.vec('time'); v=ngs.vec('out')
    print("points", len(t) if t else None, "Vout end", v[-1] if v else None, f"{time.time()-t0:.0f}s")
