"""Rev K board -> mechanical data for the case (rev L).

  python3 pcb/rev_k_mech.py

Reads kicad/baton_main.kicad_pcb (outline, holes, footprint positions) and fab/rev-K/docs/baton_main.step (every 3D body),
writes pcb/rev_k/board_mech.json and pcb/rev_k/board_bodies.stl. Coordinates: case CAD (x right, y up, origin = KiCad (148.5, 60));
z = 0 at the board's FRONT face, + toward the face of the radio, - behind the board (cells, ESP32 ...).
The board is the master: cad/layout.py takes every case-fixed position from this file."""
import json, math, os, re, sys
import shapely.geometry as sg, shapely.ops as so

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PCB = os.path.join(ROOT, "kicad", "baton_main.kicad_pcb")
STEP = os.path.join(ROOT, "fab", "rev-K", "docs", "baton_main.step")
OUT = os.path.join(ROOT, "pcb", "rev_k")
T = 1.6
cx = lambda x: x - 148.5
cy = lambda y: 60.0 - y


def sexp(t):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', t)
    st = [[]]
    for x in tok:
        if x == "(":
            st.append([])
        elif x == ")":
            v = st.pop(); st[-1].append(v)
        else:
            st[-1].append(x[1:-1] if x.startswith('"') else x)
    return st[0][0]


def kids(n, name): return [c for c in n if isinstance(c, list) and c and c[0] == name]
def one(n, name):
    k = kids(n, name); return k[0] if k else None


def arc_pts(p, n=24):
    (x1, y1), (x2, y2), (x3, y3) = p
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
    uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = [math.atan2(y - uy, x - ux) for x, y in p]
    sw = (a3 - a1) % (2 * math.pi); mid = (a2 - a1) % (2 * math.pi)
    if mid > sw:
        sw -= 2 * math.pi
    return [(ux + r * math.cos(a1 + sw * k / n), uy + r * math.sin(a1 + sw * k / n)) for k in range(n + 1)]


B = sexp(open(PCB).read())
segs = []
for g in B:
    if not isinstance(g, list) or g[0] not in ("gr_line", "gr_arc") or one(g, "layer")[1] != "Edge.Cuts":
        continue
    if g[0] == "gr_line":
        s, e = one(g, "start"), one(g, "end"); segs.append([(float(s[1]), float(s[2])), (float(e[1]), float(e[2]))])
    else:
        segs.append(arc_pts([(float(one(g, k)[1]), float(one(g, k)[2])) for k in ("start", "mid", "end")]))
polys = list(so.polygonize(so.unary_union([sg.LineString(s) for s in segs])))
outer = max(polys, key=lambda p: p.area)
outline = [(round(cx(x), 4), round(cy(y), 4)) for x, y in outer.exterior.coords]

fps, holes = {}, []
for f in kids(B, "footprint"):
    at = one(f, "at"); x, y = float(at[1]), float(at[2]); rot = float(at[3]) if len(at) > 3 else 0.0
    ref = next(p[2] for p in kids(f, "property") if p[1] == "Reference")
    val = next((p[2] for p in kids(f, "property") if p[1] == "Value"), "")
    side = "B" if one(f, "layer")[1] == "B.Cu" else "F"
    fps[ref] = dict(fp=f[1], val=val, side=side, x=round(cx(x), 3), y=round(cy(y), 3), rot=rot)
    for p in kids(f, "pad"):
        if p[2] == "np_thru_hole" and one(p, "drill"):
            pa = one(p, "at"); px, py = float(pa[1]), float(pa[2]); a = math.radians(rot)
            if side == "B":
                px = -px
            hx = x + px * math.cos(a) + py * math.sin(a); hy = y - px * math.sin(a) + py * math.cos(a)
            dr = one(p, "drill"); d = float(dr[1]) if dr[1] != "oval" else float(dr[2])
            holes.append(dict(ref=ref, x=round(cx(hx), 3), y=round(cy(hy), 3), d=d))

# STEP bodies: KiCad exports X = kicad x, Y = -kicad y, z = 0 board back, T board front
import cadquery as cq
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_LabelSequence, TDF_Label
from OCP.TopLoc import TopLoc_Location
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader(); r.SetNameMode(True); r.ReadFile(STEP); r.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
labs = TDF_LabelSequence(); st.GetFreeShapes(labs)


def name(l):
    a = TDataStd_Name()
    return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), a) else ""


bodies, shapes = [], []
def walk(l, loc, inst):
    if st.IsAssembly_s(l):
        ch = TDF_LabelSequence(); st.GetComponents_s(l, ch)
        for i in range(1, ch.Length() + 1):
            c = ch.Value(i); r2 = TDF_Label(); st.GetReferredShape_s(c, r2)
            walk(r2, loc * st.GetLocation_s(c), name(c) or inst)
    else:
        s = st.GetShape_s(l).Moved(loc)
        b = Bnd_Box(); BRepBndLib.Add_s(s, b); x0, y0, z0, x1, y1, z1 = b.Get()
        bodies.append(dict(inst=inst, model=name(l), x0=round(x0 - 148.5, 3), x1=round(x1 - 148.5, 3),
                           y0=round(60 + y0, 3), y1=round(60 + y1, 3), z0=round(z0 - T, 3), z1=round(z1 - T, 3)))
        shapes.append(cq.Shape.cast(s).translate(cq.Vector(-148.5, 60.0, -T)))
for i in range(1, labs.Length() + 1):
    walk(labs.Value(i), TopLoc_Location(), "")

os.makedirs(OUT, exist_ok=True)
comp = cq.Compound.makeCompound(shapes)
cq.exporters.export(comp, os.path.join(OUT, "board_bodies.stl"), tolerance=0.05, angularTolerance=0.3)
bb = outer.bounds
json.dump(dict(source=dict(pcb="kicad/baton_main.kicad_pcb", step="fab/rev-K/docs/baton_main.step"),
               thickness=T, outline=outline, bounds_cad=[cx(bb[0]), cy(bb[3]), cx(bb[2]), cy(bb[1])],
               npth=holes, footprints=fps, bodies=bodies), open(os.path.join(OUT, "board_mech.json"), "w"), indent=0)
print(f"outline {bb[2]-bb[0]:.2f} x {bb[3]-bb[1]:.2f} mm, {len(fps)} footprints, {len(holes)} NPTH holes, {len(bodies)} STEP bodies")
