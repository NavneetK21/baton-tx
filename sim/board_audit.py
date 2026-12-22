import pcbnew, os, re, sys, glob, math
B=pcbnew.LoadBoard(sys.argv[1]); mm=pcbnew.ToMM
ROOT=r"C:/Program Files/KiCad/10.0/share/kicad/3dmodels"; PRJ=os.path.dirname(os.path.abspath(sys.argv[1]))
cache={}
def wrl_zmax(path):
    if path in cache: return cache[path]
    z=None
    try:
        s=open(path,errors='ignore').read()
        zs=[float(m.group(3)) for m in re.finditer(r"CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-\d.Ee+]+)\s*,\s*([-\d.Ee+]+)\s*,\s*([-\d.Ee+]+)",s)]
        if zs: z=(min(zs),max(zs))
    except Exception: pass
    cache[path]=z; return z
def resolve(fn):
    fn=fn.replace("${KICAD10_3DMODEL_DIR}",ROOT).replace("${KICAD9_3DMODEL_DIR}",ROOT).replace("${KICAD8_3DMODEL_DIR}",ROOT).replace("${KICAD7_3DMODEL_DIR}",ROOT).replace("${KICAD6_3DMODEL_DIR}",ROOT).replace("${KIPRJMOD}",PRJ)
    base=os.path.splitext(fn)[0]
    for ext in (".step",".stp",".STEP",".wrl"):
        if os.path.exists(base+ext): return base+ext
    return None
oled=(148.5-21.5,86.7-18.75,148.5+21.5,86.7+18.75)
print("== 9. Height audit (3D model top above the board)")
rows=[];missing=[]
for f in B.GetFootprints():
    ref=f.GetReference(); side="B" if f.IsFlipped() else "F"
    h=None
    for m in f.Models():
        if not m.m_Show: continue
        p=resolve(m.m_Filename)
        if not p: continue
        z=wrl_zmax(p)
        if z: h=max(h or 0, z[1]*m.m_Scale.z + m.m_Offset.z)
    if h is None:
        if f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM==0 and not ref.startswith(("FID","H","TP","P")): missing.append(ref)
        continue
    bb=f.GetBoundingBox(False); x0,y0,x1,y1=mm(bb.GetLeft()),mm(bb.GetTop()),mm(bb.GetRight()),mm(bb.GetBottom())
    under=side=="F" and not (x1<oled[0] or x0>oled[2] or y1<oled[1] or y0>oled[3])
    rows.append((ref,side,h,under,f.GetValue()))
lim=lambda r: 3.3 if r[3] else (7.9 if r[1]=="F" else 99)
bad=[r for r in rows if r[2]>lim(r)+0.05]
for r in sorted(rows,key=lambda r:-r[2])[:12]: print(f"  {r[0]:6s} {r[1]} {r[2]:5.2f} mm {'(OLED zone, limit 3.3)' if r[3] else ''} {r[4][:30]}")
print(f"  over limit: {[(r[0],round(r[2],2),'OLED' if r[3] else r[1]) for r in bad]}")
print(f"  no 3D model found (height unchecked): {missing}")
print()
print("== 11. Paste / stencil (0.10-0.12 mm stencil): area ratio = aperture area / (perimeter x thickness), need >= 0.66")
low=[];ep=[]
for f in B.GetFootprints():
    for p in f.Pads():
        if not p.IsOnLayer(pcbnew.F_Paste) and not p.IsOnLayer(pcbnew.B_Paste): continue
        if p.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD: continue
        sz=p.GetSize(pcbnew.F_Cu) if hasattr(p,'GetSize') else p.GetSize()
        try: m=p.GetLocalSolderPasteMargin() or 0
        except Exception: m=0
        w,h=mm(sz.x)+2*mm(m), mm(sz.y)+2*mm(m)
        if w<=0 or h<=0: continue
        ar=(w*h)/(2*(w+h)*0.12)
        if ar<0.66: low.append((f.GetReference(),p.GetNumber(),round(w,2),round(h,2),round(ar,2)))
        if w*h>6: ep.append((f.GetReference(),p.GetNumber(),round(w,2),round(h,2)))
print(f"  apertures below 0.66 at 0.12 mm: {len(low)}  {sorted(set((r[0],r[2],r[3],r[4]) for r in low))[:15]}")
print(f"  large pads (> 6 mm2, full paste = float/voids risk if not window-paned): {ep}")
print()
print("== 10. Pin-1 / polarity table for the JLC preview (ref, footprint, rotation, side, pin-1 offset from centre in board coords)")
for f in sorted(B.GetFootprints(),key=lambda f:f.GetReference()):
    ref=f.GetReference()
    if not re.match(r'^(U|Q|D|J|Y|RN|F|L1$)',ref): continue
    p1=[p for p in f.Pads() if p.GetNumber() in ("1","A1")]
    if not p1: continue
    c=f.GetPosition(); q=p1[0].GetPosition()
    dx,dy=mm(q.x-c.x),mm(q.y-c.y); ang=math.degrees(math.atan2(-dy,dx))
    d={0:"right",90:"up",180:"left",-180:"left",-90:"down"}
    quad=min(d,key=lambda a:abs(((ang-a)+180)%360-180))
    print(f"  {ref:5s} {f.GetFPIDAsString().split(':')[-1][:34]:34s} rot {f.GetOrientationDegrees():6.1f} {'B' if f.IsFlipped() else 'F'}  pin1 {dx:+6.2f},{dy:+6.2f} ({d[quad]}{', '+('%.0f'%ang) if abs(((ang-quad)+180)%360-180)>20 else ''})")
