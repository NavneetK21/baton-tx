"""Update the board IN PLACE, keeping the owner's manual placement (unlike build_board.py, which starts from scratch).

  - Edge.Cuts replaced from pcb/board_outline.json; GND plane outlines refitted to it
  - netlist sync like "Update PCB from Schematic": new parts added, footprints whose library item changed are swapped,
    every pad's net refreshed; footprints no longer in the netlist are listed (not deleted)
  - placed from pcb/placement_plan.json ONLY: new parts, swapped parts, and the refs named in MOVE
  - net classes refreshed in the .kicad_pro (same lists as build_board.py)
  - case reminder: keep-out drawn on User.Drawings at the microSD card end

Close the board in KiCad first. Run with KiCad's Python:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/update_board.py
"""
import json, math, os, re, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
KI = os.path.join(HERE, "..", "kicad")
PCB = os.path.join(KI, "baton_main.kicad_pcb")
STOCK = os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints")
sys.path.insert(0, HERE)
import netlist

MOVE = set()         # owner placement is final for everything already on the board          # rev H: blue ELRS LED moves under the power light-pipe skirt
REFRESH = set(os.environ.get("REFRESH", "").split())   # e.g. REFRESH="C13 C21": reload from the library in place
mm, T = P.FromMM, P.ToMM
V = lambda x, y: P.VECTOR2I(mm(x), mm(y))
b = P.LoadBoard(PCB)
plan = json.load(open(os.path.join(HERE, "placement_plan.json")))["plan"]
comps, nets = netlist.read(os.path.join(KI, "net.net"))

# ------------------------------------------------------------------ outline + planes
pts = json.load(open(os.path.join(HERE, "board_outline.json")))["outline_kicad"]
if pts[0] == pts[-1]:
    pts = pts[:-1]
# GND planes first (zone wrappers go stale once drawings are removed)
for _i in range(b.GetAreaCount()):
    z = b.GetArea(_i)
    if not hasattr(z, "GetIsRuleArea"):
        z = P.Cast_to_ZONE(z)
    if not z.GetIsRuleArea() and z.GetZoneName().startswith("GND"):
        o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
        for x, y in pts:
            o.Append(mm(x), mm(y))

# ------------------------------------------------------------------ nets
netinfo = {}
for name in nets:
    ni = b.FindNet(name)
    if ni is None:
        ni = P.NETINFO_ITEM(b, name); b.Add(ni)
    netinfo[name] = ni
pinnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}


def load(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(KI, "baton.pretty") if lib == "baton" else os.path.join(STOCK, lib + ".pretty")
    fp = P.FootprintLoad(path, name)
    fp.SetFPID(P.LIB_ID(lib, name))
    return fp


placed_now, swapped, added = [], [], []
SKIP = {"Footprint", "Datasheet", "Description", "Reference", "Value"}
for c in comps:
    old = b.FindFootprintByReference(c["ref"])
    want = c["footprint"]
    if old is not None and old.GetFPID().GetUniStringLibId() == want and c["ref"] not in REFRESH:
        fp = old
    else:
        fp = load(want); fp.SetParent(b)
        fp.SetReference(c["ref"]); fp.SetPath(P.KIID_PATH(c["path"]))
        fp.SetSheetname(c["props"].get("Sheetname", "")); fp.SetSheetfile(c["props"].get("Sheetfile", ""))
        if old is not None:
            fp.SetPosition(old.GetPosition())
            if old.IsFlipped():                                  # keep the side
                fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientation(old.GetOrientation())
            fp.SetLocked(old.IsLocked())
            b.Remove(old)
            if c["ref"] not in REFRESH:
                swapped.append(c["ref"])
        else:
            added.append(c["ref"])
        b.Add(fp)
    fp.SetValue(c["value"])
    for k, v in c["fields"].items():
        if k not in SKIP and v:
            fp.SetField(k, v)
            f = fp.GetField(k)
            if f:
                f.SetVisible(False); f.SetLayer(P.F_Fab)
    for pad in fp.Pads():
        n = pinnet.get((c["ref"], pad.GetNumber()))
        pad.SetNet(netinfo[n] if n else b.FindNet(""))

# ------------------------------------------------------------------ place the new / swapped / named parts from the plan
for ref in set(added) | set(swapped) | MOVE:
    p = plan.get(ref)
    fp = b.FindFootprintByReference(ref)
    if p is None or fp is None:
        continue
    if fp.IsFlipped():
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(0)
    fp.SetPosition(V(p["x"], p["y"]))
    if p["side"] == "B":
        fp.SetOrientationDegrees(-p["rot"]); fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    else:
        fp.SetOrientationDegrees(p["rot"])
    if p["target"]:                                    # fixed parts: centre the fab outline on the target
        xs, ys = [], []
        for s in fp.GraphicalItems():
            if s.GetLayer() in (P.F_Fab, P.B_Fab) and isinstance(s, P.PCB_SHAPE):
                for q in (s.GetStart(), s.GetEnd()):
                    xs.append(T(q.x)); ys.append(T(q.y))
        if xs:
            fp.Move(V(p["target"][0] - (min(xs) + max(xs)) / 2, p["target"][1] - (min(ys) + max(ys)) / 2))
    placed_now.append(ref)

refs = {c["ref"] for c in comps}
orphans = sorted(fp.GetReference() for fp in b.GetFootprints()
                 if fp.GetReference() not in refs and not fp.GetReference().startswith("H"))

# ------------------------------------------------------------------ case reminder at the microSD card end
for d in list(b.GetDrawings()):
    if d.GetLayer() == P.Dwgs_User and isinstance(d, P.PCB_TEXT) and d.GetText().startswith("CASE:"):
        b.Remove(d)
j15 = b.FindFootprintByReference("J15")
if j15:
    cx, cy = T(j15.GetPosition().x), T(j15.GetPosition().y)
    r = P.PCB_SHAPE(b, P.SHAPE_T_RECTANGLE)
    r.SetStart(V(cx - 7.6, cy + 9.58)); r.SetEnd(V(cx + 4.4, cy + 16.5)); r.SetLayer(P.Dwgs_User); r.SetWidth(mm(0.15))
    b.Add(r)
    t = P.PCB_TEXT(b)
    t.SetText("CASE: keep clear - microSD card in/out (slot in the bottom wall)")
    t.SetPosition(V(cx - 1.6, cy + 17.6)); t.SetLayer(P.Dwgs_User); t.SetTextSize(V(0.8, 0.8)); t.SetTextThickness(mm(0.12))
    b.Add(t)

# outline last (removing drawings leaves earlier pcbnew wrappers stale)
for d in list(b.GetDrawings()):
    if d.GetLayer() == P.Edge_Cuts:
        b.Remove(d)
pts = json.load(open(os.path.join(HERE, "board_outline.json")))["outline_kicad"]
if pts[0] == pts[-1]:
    pts = pts[:-1]
for ring in [pts] + [c[:-1] if c[0] == c[-1] else c for c in json.load(open(os.path.join(HERE, "board_outline.json"))).get("cutouts_kicad", [])]:
    for i in range(len(ring)):
        s = P.PCB_SHAPE(b, P.SHAPE_T_SEGMENT)
        s.SetStart(V(*ring[i])); s.SetEnd(V(*ring[(i + 1) % len(ring)])); s.SetLayer(P.Edge_Cuts); s.SetWidth(mm(0.05))
        b.Add(s)
b.BuildConnectivity()
P.SaveBoard(PCB, b)
import netclasses
netclasses.write_pro(os.path.join(KI, "baton_main.kicad_pro"))
print("added:", sorted(added)); print("swapped footprint:", sorted(swapped)); print("placed from the plan:", sorted(placed_now))
print("not in the netlist any more (left on the board, delete by hand):", orphans or "none")
