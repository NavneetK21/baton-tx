"""Net classes and design rules written into kicad/baton_main.kicad_pro (used by build_board.py and update_board.py)."""
import json, os


def write_pro(PRO):
    pro = json.load(open(PRO)) if os.path.exists(PRO) else {}


    def nc(name, prio, track, clear, via_d, via_dr, dp_w=None, dp_gap=None):
        return {"name": name, "priority": prio, "clearance": clear, "track_width": track, "via_diameter": via_d, "via_drill": via_dr,
                "diff_pair_width": dp_w or track, "diff_pair_gap": dp_gap or 0.25, "diff_pair_via_gap": 0.25,
                "microvia_diameter": 0.3, "microvia_drill": 0.1, "bus_width": 12, "wire_width": 6, "line_style": 0,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}


    POWER = ["VBAT", "*/BAT_MID", "*/BAT_N", "*/BAT_NEG", "*/VEXT", "*/VEXT_IN", "VSYS", "VSYS_SW", "*/VBUS_C", "*/VBUS_D", "VBUS_D",
             "*/CHG_LX", "*/CHG_VSYS", "*/BUCK1_SW", "*/BUCK2_SW"]
    RAILS = ["+3V3", "+3V3_RF", "+3V3A", "+3V3_AUD"]
    USB = ["*/USB_DP", "*/USB_DM"]
    pro["net_settings"] = {
        "classes": [nc("Default", 2147483647, 0.2, 0.17, 0.6, 0.3),
                    nc("Power", 0, 0.8, 0.17, 0.8, 0.4),
                    nc("Rails", 1, 0.3, 0.17, 0.6, 0.3),
                    nc("USB_90R", 2, 0.25, 0.17, 0.6, 0.3, dp_w=0.25, dp_gap=0.2)],
        "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None,
        "netclass_patterns": [{"netclass": "Power", "pattern": p} for p in POWER] +
                             [{"netclass": "Rails", "pattern": p} for p in RAILS] +
                             [{"netclass": "USB_90R", "pattern": p} for p in USB]}
    board = pro.setdefault("board", {})
    dset = board.setdefault("design_settings", {})
    dset.setdefault("rules", {}).update({
        "min_clearance": 0.17, "min_track_width": 0.17, "min_via_diameter": 0.6, "min_via_annular_width": 0.15,
        "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.5, "min_copper_edge_clearance": 0.3,
        "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1, "min_silk_clearance": 0.0, "min_text_height": 0.8,
        "min_text_thickness": 0.12, "solder_mask_to_copper_clearance": 0.0, "use_height_for_length_calcs": True})
    dset["track_widths"] = [0.0, 0.2, 0.25, 0.3, 0.4, 0.6, 0.8, 1.2]
    dset["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}, {"diameter": 0.8, "drill": 0.4}]
    dset["diff_pair_dimensions"] = [{"width": 0.0, "gap": 0.0, "via_gap": 0.0}, {"width": 0.25, "gap": 0.2, "via_gap": 0.25}]
    pro.setdefault("meta", {})["filename"] = "baton_main.kicad_pro"
    json.dump(pro, open(PRO, "w"), indent=2)

