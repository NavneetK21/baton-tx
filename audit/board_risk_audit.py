"""Board risk checks not covered by DRC: USB-C CC pull-downs, VBUS capacitance, vias in SMD pads, tombstoning risk
(0402/0603 two-pad parts with one pad solidly in a pour), solder-mask web on fine-pitch ICs, back-layer signals crossing
In2 power-island gaps (broken return path). Usage: KiCad python audit/board_risk_audit.py kicad/baton_main.kicad_pcb kicad/net.net"""
import pcbnew, sys, re, collections
B=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM; I=pcbnew.FromMM
net=open(sys.argv[2],encoding='utf-8').read(); s2=re.sub(r'\s+',' ',net)
vals={m.group(1):m.group(2) for m in re.finditer(r'\(comp \(ref "([^"]+)"\) \(value "([^"]*)"\)',s2)}
nets=collections.defaultdict(list)
for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]*)"\)(.*?)(?=\(net \(code|\Z)',s2):
    for n in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"',m.group(2)): nets[m.group(1).split('/')[-1]].append((n.group(1),n.group(2)))
def parts_on(n): return [r for r,p in nets.get(n,[])]
print("== A. USB-C CC pull-downs (sink needs 5.1k to GND on EACH CC pin, separately)")
for cc in ('CHG_CC1','CHG_CC2','USB_CC1','USB_CC2'):
    rs=[r for r in parts_on(cc) if r.startswith('R')]
    gnd=[r for r in rs if r in parts_on('GND')]
    print(f"  {cc}: resistors {[(r,vals[r]) for r in rs]}, to GND {gnd} -> {'OK' if any(vals[r].startswith('5.1k') or vals[r].startswith('5k1') for r in gnd) else 'CHECK'}")
print("== B. Capacitance on each VBUS (USB 2.0 spec: <= 10 uF at plug-in)")
def cval(v):
    v=v.split()[0].lower().replace('u','e-6').replace('n','e-9').replace('p','e-12')
    try: return float(re.sub(r'(\d)e',r'\1e',v))
    except: return 0
for vb in ('VBUS_C','VBUS_D'):
    cs=[r for r in parts_on(vb) if r.startswith('C') and r in parts_on('GND')]
    print(f"  {vb}: {[(c,vals[c]) for c in cs]} total {sum(cval(vals[c]) for c in cs)*1e6:.1f} uF")
print("== C. Vias inside SMD pads (solder wicks into the hole)")
vias=[t for t in B.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
hits=[]
for f in B.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD: continue
        for v in vias:
            if p.HitTest(v.GetPosition()):
                hits.append((f.GetReference(),p.GetNumber(),p.GetNetname().split('/')[-1], round(mm(v.GetWidth(pcbnew.F_Cu)),2)))
ep=[h for h in hits if h[0].startswith('U') and h[1] in ('25','39','EP','17','9','7') ]
print(f"  {len(hits)} vias in SMD pads; exposed-pad thermal vias (intended): {sorted(set((h[0],h[1]) for h in ep))}")
print(f"  others: {[h for h in hits if h not in ep]}")
print("== D. Tombstoning risk: 0402/0603 parts with exactly one pad SOLID-connected into a copper pour")
zones=[z for z in B.Zones() if not z.GetIsRuleArea()]
risk=[]
for f in B.GetFootprints():
    fp=f.GetFPIDAsString()
    if not re.search(r'_0402_|_0603_|0402Metric|0603Metric',fp): continue
    pads=list(f.Pads())
    if len(pads)!=2: continue
    solid=[]
    for p in pads:
        s=False
        for z in zones:
            if z.GetNetCode()!=p.GetNetCode() or not z.IsOnLayer(p.GetLayer() if not f.IsFlipped() else pcbnew.B_Cu): continue
            if not z.HitTestFilledArea(pcbnew.F_Cu if not f.IsFlipped() else pcbnew.B_Cu, p.GetPosition()): continue
            conn=p.GetLocalZoneConnection() if p.GetLocalZoneConnection()!=pcbnew.ZONE_CONNECTION_INHERITED else z.GetPadConnection()
            if conn==pcbnew.ZONE_CONNECTION_FULL: s=True
        solid.append(s)
    if solid.count(True)==1: risk.append(f.GetReference())
print(f"  {len(risk)} parts: {risk[:40]}")
print("== E. Solder-mask web between fine-pitch IC pads (JLC needs >= 0.1 mm to keep a dam)")
ds=B.GetDesignSettings()
exp=mm(ds.m_SolderMaskExpansion); print(f"  board mask expansion {exp:.3f} mm, min web setting {mm(ds.m_SolderMaskMinWidth):.3f} mm")
for ref in ('U6','U3','U2','U10','U9','J3'):
    f=B.FindFootprintByReference(ref)
    if not f: continue
    ps=[p for p in f.Pads() if p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD]
    best=9
    for a in ps:
        for b in ps:
            if a is b: continue
            ba,bb=a.GetBoundingBox(),b.GetBoundingBox()
            dx=max(0,max(mm(ba.GetLeft()),mm(bb.GetLeft()))-min(mm(ba.GetRight()),mm(bb.GetRight())))
            dy=max(0,max(mm(ba.GetTop()),mm(bb.GetTop()))-min(mm(ba.GetBottom()),mm(bb.GetBottom())))
            g=max(dx,dy) if (dx==0 or dy==0) else 9
            if 0<g<best: best=g
    em=exp
    try: em=mm(ps[0].GetLocalSolderMaskMargin() or 0) or exp
    except Exception: pass
    print(f"  {ref}: min copper gap {best:.3f} mm -> mask web {best-2*em:.3f} mm")
print("== F. Back-layer (B.Cu) signals crossing In2 power-island gaps (return path)")
in2=[z for z in zones if z.IsOnLayer(pcbnew.In2_Cu)]
def in2net(pt):
    for z in in2:
        if z.HitTestFilledArea(pcbnew.In2_Cu, pt): return z.GetNetname().split('/')[-1]
    return None
cross=collections.Counter(); length=collections.Counter()
for t in B.GetTracks():
    if t.Type()!=pcbnew.PCB_TRACE_T or t.GetLayer()!=pcbnew.B_Cu: continue
    n=t.GetNetname().split('/')[-1]
    if n in ('GND','VBAT','VBAT_CELL','BAT_MID','BAT_NEG','VSYS','VSYS_SW') or n.startswith('+'): continue
    a,b=t.GetStart(),t.GetEnd(); L=mm((b-a).EuclideanNorm()); steps=max(2,int(L/0.25))
    prev=None
    for i in range(steps+1):
        pt=pcbnew.VECTOR2I(int(a.x+(b.x-a.x)*i/steps),int(a.y+(b.y-a.y)*i/steps))
        cur=in2net(pt)
        if prev is not None and cur!=prev: cross[n]+=1
        if cur is None: length[n]+=L/steps
        prev=cur
fast=('RF_SCK','RF_MOSI','RF_MISO','RF_SCK_E','RF_MOSI_E','RF_NSS','INTMOD_TX','INTMOD_RX','SD_','OLED_SCK','OLED_MOSI','USB_D')
for n,c in sorted(cross.items(),key=lambda x:-x[1]):
    flag='FAST' if n.startswith(fast) else ''
    print(f"  {n:16s} crosses {c:2d} island edges, {length[n]:5.1f} mm over no In2 copper {flag}")
if not cross: print("  none")
