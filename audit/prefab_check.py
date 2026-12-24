"""Pre-order consistency check of the fab package against the board.
Board footprints vs JLC CPL vs JLC BOM vs schematic netlist: every SMT part placed, positions/rotations match,
values match, nothing missing or extra, and parts JLC will not place listed for hand soldering.
Usage: KiCad python audit/prefab_check.py kicad/baton_main.kicad_pcb kicad/net.net fab/rev-K/jlc"""
import pcbnew, sys, csv, re, os
B = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
net = re.sub(r'\s+', ' ', open(sys.argv[2], encoding='utf-8').read())
sch = {m.group(1): m.group(2) for m in re.finditer(r'\(comp \(ref "([^"]+)"\) \(value "([^"]*)"\)', net)}
jd = sys.argv[3]
cpl = {r['Designator']: r for r in csv.DictReader(open(os.path.join(jd, 'cpl_top_jlc.csv'), encoding='utf-8'))}
bom = {}
for r in csv.DictReader(open(os.path.join(jd, 'bom_top_jlc_lcsc.csv'), encoding='utf-8')):
    for d in r['Designator'].split(','):
        d = d.strip()
        if d in bom: print(f"  BOM: {d} listed twice")
        bom[d] = r
bad = 0
def flag(s):
    global bad; bad += 1; print("  !! " + s)
print("== 1. Board vs schematic values")
fps = {f.GetReference(): f for f in B.GetFootprints()}
for r, f in sorted(fps.items()):
    if r in sch and sch[r] != f.GetValue(): flag(f"{r}: board '{f.GetValue()}' vs schematic '{sch[r]}'")
for r in sch:
    if r not in fps: flag(f"{r} in schematic, not on board")
print("== 2. Board vs CPL (position, rotation, side)")
hand = []
for r, f in sorted(fps.items()):
    smd = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in f.Pads())
    excl = f.IsExcludedFromBOM() or f.IsExcludedFromPosFiles() or f.IsDNP()
    top = f.GetLayer() == pcbnew.F_Cu
    if r.startswith(('FID', 'H', 'TP', 'MH', 'LOGO', 'G')) and not f.Pads(): continue
    if r in cpl:
        c = cpl[r]; x = float(c['Mid X'][:-2]); y = float(c['Mid Y'][:-2])
        px, py = mm(f.GetPosition().x), -mm(f.GetPosition().y)
        if abs(x - px) > 0.01 or abs(y - py) > 0.01: flag(f"{r}: CPL ({x},{y}) vs board ({px:.4f},{py:.4f})")
        rot = f.GetOrientationDegrees() % 360; cr = float(c['Rotation']) % 360
        if abs(rot - cr) > 0.1 and abs(abs(rot - cr) - 360) > 0.1: print(f"  {r}: CPL rot {cr} vs board {rot} (JLC offset applied?)")
        if not top: flag(f"{r}: in top CPL but on bottom")
        if r not in bom: flag(f"{r}: in CPL, not in BOM")
    else:
        if f.Pads() and not excl and not r.startswith(('FID', 'H', 'TP')): hand.append((r, f.GetValue(), 'top' if top else 'bottom', 'SMD' if smd else 'THT/mech'))
for r in bom:
    if r not in cpl: flag(f"{r}: in BOM, not in CPL")
    if r not in fps: flag(f"{r}: in BOM, not on board")
print("== 3. BOM comment vs board value, LCSC present, footprint")
for r, b in sorted(bom.items()):
    if r not in fps: continue
    f = fps[r]
    if b['Comment'].split()[0] != f.GetValue().split()[0]: flag(f"{r}: BOM '{b['Comment']}' vs board '{f.GetValue()}'")
    if not re.fullmatch(r'C\d+', b['LCSC Part #'].strip()): flag(f"{r}: LCSC '{b['LCSC Part #']}'")
    fpn = str(f.GetFPID().GetLibItemName())
    if b['Footprint'] != fpn: flag(f"{r}: BOM footprint {b['Footprint']} vs board {fpn}")
print("== 4. Not placed by JLC (hand solder / mechanical):")
for h in hand: print(f"  {h[0]:6} {h[1]:32} {h[2]:6} {h[3]}")
print("== 5. Drill-to-drill gaps (vias vs vias and pad holes, slots as capsules; KiCad DRC skips same-net pairs)")
import math
def holes():
    for t in B.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition(); r = mm(t.GetDrillValue()) / 2
            yield ("via", mm(p.x), mm(p.y), mm(p.x), mm(p.y), r)
    for f in B.GetFootprints():
        for p in f.Pads():
            ds = p.GetDrillSize()
            if ds.x <= 0: continue
            w, h = mm(ds.x), mm(ds.y); r = min(w, h) / 2; half = (max(w, h) - min(w, h)) / 2
            a = math.radians(p.GetOrientation().AsDegrees()) + (math.pi / 2 if h > w else 0)
            cx, cy = mm(p.GetPosition().x), mm(p.GetPosition().y)
            dx, dy = half * math.cos(a), -half * math.sin(a)
            yield (f"{f.GetReference()}.{p.GetNumber() or '?'}", cx - dx, cy - dy, cx + dx, cy + dy, r)
def segdist(a, b):
    def pd(px, py, x1, y1, x2, y2):
        vx, vy = x2 - x1, y2 - y1; L = vx * vx + vy * vy
        t = 0 if L == 0 else max(0, min(1, ((px - x1) * vx + (py - y1) * vy) / L))
        return math.hypot(px - x1 - t * vx, py - y1 - t * vy)
    return min(pd(a[1], a[2], *b[1:5]), pd(a[3], a[4], *b[1:5]), pd(b[1], b[2], *a[1:5]), pd(b[3], b[4], *a[1:5]))
H = list(holes()); MIN_HOLE_GAP = 0.25
for i, a in enumerate(H):
    if a[0] != "via": continue
    for b in H[:i] + H[i + 1:]:
        if b[0] == "via" and H.index(b) < i: continue
        if abs(a[1] - b[1]) > 5 or abs(a[2] - b[2]) > 5: continue
        g = segdist(a, b) - a[5] - b[5]
        if g < MIN_HOLE_GAP: flag(f"via ({a[1]:.3f},{a[2]:.3f}) to {b[0]} hole gap {g:+.3f} mm (< {MIN_HOLE_GAP})")
print(f"\nBoard footprints {len(fps)}, CPL {len(cpl)}, BOM refs {len(bom)}, BOM lines "
      f"{len(set(b['LCSC Part #'] for b in bom.values()))} unique LCSC. Problems: {bad}")
