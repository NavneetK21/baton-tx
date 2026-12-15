"""Phase 2: create kicad/baton_main.kicad_pcb from scratch.

  4 layers, 1.6 mm, JLCPCB JLC04161H-7628 stackup; fab rules 0.15/0.15, via 0.3/0.6
  net classes (Power, Rails, USB_90R, Default) written to kicad/baton_main.kicad_pro
  Edge.Cuts from pcb/board_outline.json, 6 NPTH holes with keep-outs (CLAUDE.md)
  GND planes: In1.Cu solid, B.Cu pour (unfilled here)
  OLED height-limit rectangle and placement.csv guide on user layers
  netlist import from kicad/net.net, equivalent to "Update PCB from Schematic": every footprint gets its symbol's
  UUID path, reference, value, fields and pad nets, so a later F8 in the GUI links to it with nothing to change.
  Footprints are left in a staging area right of the board; pcb/place.py places them.

Run with KiCad's bundled Python:  "C:/Program Files/KiCad/10.0/bin/python.exe" pcb/build_board.py
"""
import csv, json, math, os, re, sys
import pcbnew as P

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
KI = os.path.join(ROOT, "kicad")
PCB = os.path.join(KI, "baton_main.kicad_pcb")
PRO = os.path.join(KI, "baton_main.kicad_pro")
STOCK = os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints")
sys.path.insert(0, HERE)
import netlist

mm = P.FromMM
V = lambda x, y: P.VECTOR2I(mm(x), mm(y))

b = P.BOARD()
b.SetCopperLayerCount(4)
ds = b.GetDesignSettings()
ds.SetBoardThickness(mm(1.6))
# fab limits (JLCPCB 4-layer standard)
ds.m_TrackMinWidth = mm(0.15)
ds.m_MinClearance = mm(0.15)
ds.m_ViasMinSize = mm(0.6)
ds.m_ViasMinAnnularWidth = mm(0.15)
ds.m_MinThroughDrill = mm(0.3)
ds.m_HoleClearance = mm(0.25)
ds.m_HoleToHoleMin = mm(0.5)
ds.m_CopperEdgeClearance = mm(0.3)
ds.m_SilkClearance = mm(0.0)
ds.m_SolderMaskMinWidth = mm(0.0)
ds.m_MinSilkTextHeight = mm(0.8)
ds.m_MinSilkTextThickness = mm(0.12)

ENABLED = P.LSET.AllCuMask(4)
for l in (P.F_SilkS, P.B_SilkS, P.F_Mask, P.B_Mask, P.F_Paste, P.B_Paste, P.F_CrtYd, P.B_CrtYd, P.F_Fab, P.B_Fab,
          P.Edge_Cuts, P.Margin, P.Dwgs_User, P.Cmts_User):
    ENABLED.AddLayer(l)
b.SetEnabledLayers(ENABLED)
b.SetLayerName(P.In1_Cu, "In1.Cu")
b.SetLayerName(P.In2_Cu, "In2.Cu")
b.SetLayerType(P.In1_Cu, P.LT_POWER)
b.SetLayerType(P.In2_Cu, P.LT_POWER)

tb = b.GetTitleBlock()
tb.SetTitle("Baton TX main board")
tb.SetCompany("Elyvate Technologies Pvt. Ltd.")
tb.SetRevision("A3")
tb.SetComment(0, "4-layer FR-4 1.6 mm, JLC04161H-7628: F.Cu sig | In1 GND | In2 power | B.Cu sig + GND")

# ---------------------------------------------------------------- outline and holes
mech = json.load(open(os.path.join(HERE, "board_outline.json")))
pts = mech["outline_kicad"]
if pts[0] == pts[-1]:
    pts = pts[:-1]
for i in range(len(pts)):
    s = P.PCB_SHAPE(b, P.SHAPE_T_SEGMENT)
    s.SetStart(V(*pts[i])); s.SetEnd(V(*pts[(i + 1) % len(pts)]))
    s.SetLayer(P.Edge_Cuts); s.SetWidth(mm(0.05))
    b.Add(s)


def circle_pts(x, y, d, n=36):
    return [(x + d / 2 * math.cos(2 * math.pi * k / n), y + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]


def rule_area(name, poly, layers, tracks=True, vias=True, pads=True, fills=True, fps=False):
    z = P.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    ls = P.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowPads(pads)
    z.SetDoNotAllowZoneFills(fills); z.SetDoNotAllowFootprints(fps)
    o = z.Outline(); o.NewOutline()
    for x, y in poly:
        o.Append(mm(x), mm(y))
    b.Add(z)
    return z


INNER = (P.In1_Cu, P.In2_Cu)
for i, h in enumerate(mech["holes"], 1):
    x, y = h["kicad"]
    name = f"NPTH_{h['drill']:.1f}mm"
    fp = P.FootprintLoad(os.path.join(KI, "baton.pretty"), name)
    fp.SetFPID(P.LIB_ID("baton", name))
    fp.SetParent(b)
    fp.SetReference(f"H{i}")
    fp.SetValue("M2 case screw" if h["kind"].startswith("case") else "locating pin")
    fp.SetPosition(V(x, y))
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetLocked(True)
    b.Add(fp)
    if h["kind"].startswith("case"):
        rule_area(f"H{i} screw boss front", circle_pts(x, y, h["keepout_d_front"]), (P.F_Cu,) + INNER, pads=False, fps=True)
        rule_area(f"H{i} screw boss back", circle_pts(x, y, h["keepout_d_back"]), (P.B_Cu,), pads=False, fps=True)
    else:
        rule_area(f"H{i} locating pin front", circle_pts(x, y, h.get("keepout_d_front", 4.6)), (P.F_Cu,), pads=False, fps=True)

# ---------------------------------------------------------------- GND planes (filled in phase 4)
gnd_poly = pts


def plane(layer, name, prio=0):
    z = P.ZONE(b)
    z.SetLayer(layer)
    z.SetZoneName(name)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(P.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in gnd_poly:
        o.Append(mm(x), mm(y))
    b.Add(z)
    return z


planes = [plane(P.In1_Cu, "GND In1 solid"), plane(P.B_Cu, "GND B.Cu pour")]

# ---------------------------------------------------------------- user layers: OLED limit + placement guide
def rect(layer, cx, cy, w, h, width=0.1):
    s = P.PCB_SHAPE(b, P.SHAPE_T_RECTANGLE if hasattr(P, "SHAPE_T_RECTANGLE") else P.SHAPE_T_RECT)
    s.SetStart(V(cx - w / 2, cy - h / 2)); s.SetEnd(V(cx + w / 2, cy + h / 2))
    s.SetLayer(layer); s.SetWidth(mm(width)); b.Add(s)


def text(layer, x, y, t, size=1.0):
    s = P.PCB_TEXT(b)
    s.SetText(t); s.SetPosition(V(x, y)); s.SetLayer(layer)
    s.SetTextSize(V(size, size)); s.SetTextThickness(mm(size * 0.15)); b.Add(s)


rect(P.Dwgs_User, 148.5, 124.0, 43.0, 37.5, 0.2)
text(P.Dwgs_User, 148.5, 104.0, "OLED module above: parts <= 3.1 mm inside this box", 1.0)
with open(os.path.join(HERE, "placement.csv")) as fh:
    for r in csv.DictReader(fh):
        x, y, w, h = (float(r[k]) for k in ("kicad_x", "kicad_y", "body_w", "body_h"))
        rect(P.Cmts_User, x, y, w, h, 0.05)
        text(P.Cmts_User, x, y, f"{r['ref']} ({r['position']}{', BACK' if r['side'] == 'B' else ''})", 0.6)

# ---------------------------------------------------------------- netlist import (= Update PCB from Schematic)
comps, nets = netlist.read(os.path.join(KI, "net.net"))
netinfo = {}
for name in nets:
    ni = P.NETINFO_ITEM(b, name)
    b.Add(ni)
    netinfo[name] = ni
pinnet = {}
for name, nodes in nets.items():
    for ref, pin in nodes:
        pinnet[(ref, pin)] = name

lib_cache = {}


def load(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(KI, "baton.pretty") if lib == "baton" else os.path.join(STOCK, lib + ".pretty")
    fp = P.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(P.LIB_ID(lib, name))
    return fp


SKIP_FIELDS = {"Footprint", "Datasheet", "Description", "Reference", "Value"}
missing_pads = []
x0, y0, col = 235.0, 40.0, 0
for i, c in enumerate(sorted(comps, key=lambda c: (c["sheet_names"], re.sub(r"\d", "", c["ref"]), int(re.sub(r"\D", "", c["ref"]) or 0)))):
    fp = load(c["footprint"])
    fp.SetParent(b)
    fp.SetReference(c["ref"])
    fp.SetValue(c["value"])
    fp.SetPath(P.KIID_PATH(c["path"]))
    fp.SetSheetname(c["props"].get("Sheetname", ""))
    fp.SetSheetfile(c["props"].get("Sheetfile", ""))
    for k, v in c["fields"].items():
        if k not in SKIP_FIELDS and v:
            fp.SetField(k, v)
            f = fp.GetField(k)
            if f:
                f.SetVisible(False)
                f.SetLayer(P.F_Fab)
    if c["footprint"] == "RF_Module:ESP32-WROOM-32":
        # stock footprint's thermal-pad vias are 0.2 mm; the fab's standard minimum is 0.3 mm (pad 0.6 kept)
        for pad in fp.Pads():
            if pad.GetAttribute() == P.PAD_ATTRIB_PTH and P.ToMM(pad.GetDrillSize().x) < 0.3:
                pad.SetDrillSize(V(0.3, 0.3))
    used = set()
    for pad in fp.Pads():
        num = pad.GetNumber()
        if not num:
            continue
        n = pinnet.get((c["ref"], num))
        if n:
            pad.SetNet(netinfo[n]); used.add(num)
        else:
            missing_pads.append(f"{c['ref']}.{num}")
    for (r, pin) in pinnet:
        if r == c["ref"] and pin not in used:
            missing_pads.append(f"{c['ref']}.{pin} (no pad)")
    fp.SetPosition(V(x0 + (i % 14) * 9.0, y0 + (i // 14) * 9.0))
    b.Add(fp)

b.BuildConnectivity()
P.SaveBoard(PCB, b)

# ---------------------------------------------------------------- stackup (JLC04161H-7628), written into (setup)
STACKUP = """	(stackup
		(layer "F.SilkS" (type "Top Silk Screen"))
		(layer "F.Paste" (type "Top Solder Paste"))
		(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
		(layer "F.Cu" (type "copper") (thickness 0.035))
		(layer "dielectric 1" (type "prepreg") (color "FR4 natural") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
		(layer "In1.Cu" (type "copper") (thickness 0.0152))
		(layer "dielectric 2" (type "core") (color "FR4 natural") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
		(layer "In2.Cu" (type "copper") (thickness 0.0152))
		(layer "dielectric 3" (type "prepreg") (color "FR4 natural") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
		(layer "B.Cu" (type "copper") (thickness 0.035))
		(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
		(layer "B.Paste" (type "Bottom Solder Paste"))
		(layer "B.SilkS" (type "Bottom Silk Screen"))
		(copper_finish "HAL lead-free")
		(dielectric_constraints no)
	)
"""
t = open(PCB, encoding="utf-8").read()
t = re.sub(r"\t\(stackup\n.*?\n\t\)\n", "", t, flags=re.S)
t = t.replace("\t(setup\n", "\t(setup\n" + STACKUP.replace("\n\t", "\n\t\t").replace("\t(stackup", "\t\t(stackup", 1), 1)
open(PCB, "w", encoding="utf-8", newline="\n").write(t)

# ---------------------------------------------------------------- net classes + rules in the project file
pro = json.load(open(PRO)) if os.path.exists(PRO) else {}


def nc(name, prio, track, clear, via_d, via_dr, dp_w=None, dp_gap=None):
    return {"name": name, "priority": prio, "clearance": clear, "track_width": track, "via_diameter": via_d, "via_drill": via_dr,
            "diff_pair_width": dp_w or track, "diff_pair_gap": dp_gap or 0.25, "diff_pair_via_gap": 0.25,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "bus_width": 12, "wire_width": 6, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}


POWER = ["VBAT", "*/BAT_MID", "*/BAT_N", "*/VEXT", "VSYS", "VSYS_SW", "*/VBUS_C", "*/VBUS_D",
         "*/CHG_LX", "*/CHG_VSYS", "*/BUCK1_SW", "*/BUCK2_SW"]
RAILS = ["+3V3", "+3V3_RF", "+3V3A", "+3V3_AUD"]
USB = ["*/USB_DP", "*/USB_DM"]
pro["net_settings"] = {
    "classes": [nc("Default", 2147483647, 0.2, 0.15, 0.6, 0.3),
                nc("Power", 0, 0.8, 0.2, 0.8, 0.4),
                nc("Rails", 1, 0.4, 0.15, 0.6, 0.3),
                nc("USB_90R", 2, 0.27, 0.15, 0.6, 0.3, dp_w=0.27, dp_gap=0.15)],
    "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None,
    "netclass_patterns": [{"netclass": "Power", "pattern": p} for p in POWER] +
                         [{"netclass": "Rails", "pattern": p} for p in RAILS] +
                         [{"netclass": "USB_90R", "pattern": p} for p in USB]}
board = pro.setdefault("board", {})
dset = board.setdefault("design_settings", {})
dset.setdefault("rules", {}).update({
    "min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.6, "min_via_annular_width": 0.15,
    "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.5, "min_copper_edge_clearance": 0.3,
    "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1, "min_silk_clearance": 0.0, "min_text_height": 0.8,
    "min_text_thickness": 0.12, "solder_mask_to_copper_clearance": 0.0, "use_height_for_length_calcs": True})
dset["track_widths"] = [0.0, 0.2, 0.27, 0.4, 0.8, 1.2]
dset["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}, {"diameter": 0.8, "drill": 0.4}]
dset["diff_pair_dimensions"] = [{"width": 0.0, "gap": 0.0, "via_gap": 0.0}, {"width": 0.27, "gap": 0.15, "via_gap": 0.25}]
pro.setdefault("meta", {})["filename"] = "baton_main.kicad_pro"
json.dump(pro, open(PRO, "w"), indent=2)

print("footprints:", len(comps), "nets:", len(nets), "holes:", len(mech["holes"]))
print("pins without a matching pad / pads without a net:", missing_pads or "none")
