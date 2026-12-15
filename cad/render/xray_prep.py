"""Component envelopes grouped by colour for the X-ray render (mm, assembly coordinates)."""
import sys, os
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
os.chdir(CAD)
import trimesh
from check import comp_mesh
from layout import C
OUT = _os.path.join(CAD, "out", "render")
GROUP = {"pcb": ["PCB"], "gimbal": ["GL", "GR"], "cell": ["B1", "B2"], "contact": [],
         "display": ["OLED"], "chip": ["ESP", "E28", "MCU", "USD", "PWRZ", "AUDZ", "OLEDh"], "pot": ["PFL", "PSL", "PFR", "PSR", "ENC"],
         "switch": ["K1", "K2", "K3", "K4", "PWRt", "PWRa", "WCLK", "TVL0", "TVL1", "THL0", "THL1", "TVR0", "TVR1", "THR0", "THR1"],
         "topsw": [c["id"] for c in C if c["id"][:2] in ("SA", "SB", "SC", "SD", "SE", "SF")],
         "conn": ["JACK", "JACKb", "USBT", "USBB", "XT60", "JSB", "JSE", "JSA", "JSC", "JSF", "JSD", "JGL", "JGR"], "audio": ["SPK", "ERM"], "holder": ["HOLD"], "led": ["PWRg", "PWRr"]}
by = {c["id"]: c for c in C}
for g, ids in GROUP.items():
    ms = [comp_mesh(by[i]) for i in ids if i in by]
    trimesh.util.concatenate(ms).export(f"{OUT}/x_{g}.stl")
    print(g, len(ms))
