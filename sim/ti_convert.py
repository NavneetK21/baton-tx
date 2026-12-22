"""Convert TI's TPS54202H PSpice transient model (SLVMBJ7, https://www.ti.com/lit/zip/slvmbj7, not redistributed here)
for KiCad's ngspice: PSpice VSWITCH switches -> smooth B-source resistors (same log interpolation between Voff and Von),
the ideal diode 'dd1' gets 5 mOhm / 20 pF. Usage: python ti_convert.py <path to TPS54202H_TRANS.LIB> -> sim/TPS54202H_ng.lib"""
import re, math, sys, os

src=sys.argv[1]; s=open(src,errors='replace').read()
def val(x):
    x=x.strip().lower().rstrip('v'); m={'meg':1e6,'g':1e9,'k':1e3,'m':1e-3,'u':1e-6,'n':1e-9}
    for k in ('meg','g','k','m','u','n'):
        if x.endswith(k): return float(x[:-len(k)])*m[k]
    return float(x)
models={}
for mo in re.finditer(r'(?im)^\.MODEL\s+(\S+)\s+VSWITCH\s*\(?([^\n]*?)\)?\s*$',s):
    models[mo.group(1).lower()]=dict((k.lower(),val(v)) for k,v in re.findall(r'(\w+)\s*=\s*([\w.+-]+)',mo.group(2)))
s=re.sub(r'(?im)^\.MODEL\s+(\S+)\s+VSWITCH[^\n]*$','',s)
def rep(mo):
    name,n1,n2,c1,c2,mod=mo.groups(); p=models[mod.lower()]
    von,voff,ron,roff=p.get('von',1),p.get('voff',0),p.get('ron',1),p.get('roff',1e6)
    lgoff,lgon=math.log(1/roff),math.log(1/ron)
    x=f"min(max((V({c1},{c2})-({voff:g}))/({von-voff:g}),0),1)"
    return f"B{name} {n1} {n2} I = V({n1},{n2})*exp({lgoff:.6g}+({lgon-lgoff:.6g})*({x})*({x})*(3-2*({x})))"
s=re.sub(r'(?im)^S(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$',rep,s)
s=s.replace(".model dd1 d\n",".model dd1 d(Rs=5m Cjo=20p N=1)\n")
open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"TPS54202H_ng.lib"),"w").write(s)
print("converted", len(models), "switches")
