"""Reload footprints from their library in place (position, side, rotation, lock, nets, schematic link and fields kept).
  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/refresh_fp.py C13 C21 ...
Board closed in KiCad. Reads everything first, then swaps (pcbnew wrappers go stale after a Remove).
"""
import os, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "baton_main.kicad_pcb")
STOCK = os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints")
refs = sys.argv[1:]
b = P.LoadBoard(PCB)
info = {}
for fp in b.GetFootprints():
    r = fp.GetReference()
    if r in refs:
        info[r] = dict(fpid=fp.GetFPID().GetUniStringLibId(), pos=fp.GetPosition(), rot=fp.GetOrientationDegrees(),
                       flip=fp.IsFlipped(), lock=fp.IsLocked(), path=fp.GetPath().AsString(), value=fp.GetValue(),
                       sheetname=fp.GetSheetname(), sheetfile=fp.GetSheetfile(),
                       nets={p.GetNumber(): p.GetNetname() for p in fp.Pads()},
                       ref_vis=fp.Reference().IsVisible(), ref_pos=fp.Reference().GetPosition(),
                       ref_layer=fp.Reference().GetLayer(),
                       fields={f.GetName(): f.GetText() for f in fp.GetFields()
                               if f.GetName() not in ("Reference", "Value", "Footprint", "Datasheet", "Description")})
new = []
for r, d in info.items():
    lib, name = d["fpid"].split(":")
    path = os.path.join(HERE, "..", "kicad", "baton.pretty") if lib == "baton" else os.path.join(STOCK, lib + ".pretty")
    f = P.FootprintLoad(path, name); f.SetFPID(P.LIB_ID(lib, name)); f.SetParent(b)
    f.SetReference(r); f.SetValue(d["value"]); f.SetPath(P.KIID_PATH(d["path"]))
    f.SetSheetname(d["sheetname"]); f.SetSheetfile(d["sheetfile"])
    for k, v in d["fields"].items():
        if v:
            f.SetField(k, v); g = f.GetField(k); g.SetVisible(False); g.SetLayer(P.F_Fab)
    f.SetPosition(d["pos"])
    if d["flip"]:
        f.Flip(f.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(d["rot"])
    f.Reference().SetVisible(d["ref_vis"]); f.Reference().SetPosition(d["ref_pos"])
    f.Value().SetVisible(False)
    for p in f.Pads():
        n = d["nets"].get(p.GetNumber(), "")
        p.SetNet(b.FindNet(n) if n else b.FindNet(""))
    f.SetLocked(d["lock"])
    new.append(f)
old = [fp for fp in b.GetFootprints() if fp.GetReference() in info]
for fp in old:
    b.Remove(fp)
for f in new:
    b.Add(f)
b.BuildConnectivity()
P.ZONE_FILLER(b).Fill(b.Zones())
P.SaveBoard(PCB, b)
print("reloaded from the library:", " ".join(sorted(info)))
