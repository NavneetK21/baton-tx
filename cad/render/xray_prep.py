"""Component envelopes grouped by colour for the X-ray render (mm, assembly coordinates)."""
import sys, os
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
os.chdir(CAD)
import trimesh
from check import comp_mesh
from layout import C
OUT = _os.path.join(CAD, "out", "render"); os.makedirs(OUT, exist_ok=True)
GROUP = {"pcb": ["PCB"], "gimbal": ["GL", "GR"], "cell": ["B1", "B2"],
         "display": ["OLED"], "chip": ["E28", "MCU", "OLEDh"], "pot": ["PFL", "PSL", "PFR", "PSR"],
         "switch": ["K1", "K2", "K3", "K4", "KU", "KE", "KD", "TL", "TLs", "TR", "TRs", "PWRt", "PWRa"],
         "topsw": [c["id"] for c in C if c["id"][:2] in ("SA", "SB", "SC", "SD", "SE", "SF")],
         "conn": ["JACK", "JACKb", "USBT", "USBB", "USD"], "led": ["LB", "LG"]}
# rev J: no holder on the board (the 2 x 18650 bay is moulded in the back shell), no wheel/encoder, 5-way trims
by = {c["id"]: c for c in C}
grouped = {i for ids in GROUP.values() for i in ids}
missing = sorted({i for ids in GROUP.values() for i in ids} - set(by))
unassigned = [i for i in by if i not in grouped]
if missing or unassigned:
    print("WARNING ids not in layout:", missing, "| layout ids with no x-ray group:", unassigned)
for g, ids in GROUP.items():
    ms = [comp_mesh(by[i]) for i in ids if i in by]
    trimesh.util.concatenate(ms).export(f"{OUT}/x_{g}.stl")
    print(g, len(ms))
