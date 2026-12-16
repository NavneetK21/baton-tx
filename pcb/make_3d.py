"""Simple 3D bodies for the render, for footprints KiCad has no model for (CadQuery -> kicad/baton.3dshapes/*.step).

Approximate shapes for a visual check, not vendor models. Sizes come from the datasheets used for the footprints
and from cad/layout.py; heights marked ASSUMED are not from a drawing.
Model frame = KiCad's: origin at the footprint origin, x right, y UP (= -footprint y), z up from the board top.

Run (needs CadQuery):  python pcb/make_3d.py
"""
import math, os
import cadquery as cq

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.3dshapes")
os.makedirs(OUT, exist_ok=True)
C = {k: cq.Color(*v) for k, v in dict(black=(0.08, 0.08, 0.08), grey=(0.6, 0.6, 0.62), metal=(0.8, 0.8, 0.78),
                                       gold=(0.85, 0.7, 0.25), green=(0.1, 0.4, 0.2), yellow=(0.95, 0.75, 0.1),
                                       white=(0.93, 0.93, 0.9), blue=(0.15, 0.3, 0.75), cell=(0.2, 0.45, 0.85),
                                       beige=(0.9, 0.85, 0.7), red=(0.7, 0.1, 0.1), panel=(0.02, 0.02, 0.05)).items()}


def box(x0, y0, z0, x1, y1, z1):
    """box from footprint-frame corners (y down) -> model frame (y up)"""
    return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2))


def cyl(x, y, z0, r, h, axis="z"):
    d = {"z": (0, 0, 1), "x": (1, 0, 0), "y": (0, 1, 0)}[axis]
    return cq.Workplane().add(cq.Solid.makeCylinder(r, h, cq.Vector(x, -y, z0) if axis == "z" else cq.Vector(x, -y, z0), cq.Vector(*d)))


def save(name, parts):
    a = cq.Assembly()
    for i, (shape, col) in enumerate(parts):
        a.add(shape, name=f"{name}_{i}", color=C[col])
    a.save(os.path.join(OUT, name + ".step"), "STEP")
    print("wrote", name)


# E28-2G4M27SX (EBYTE drawing: 16 x 20 x 2.9, U.FL at the bottom right in top view; can outline scaled from the drawing)
save("E28-2G4M27SX", [(box(-8, -10, 0, 8, 10, 0.8), "blue"), (box(-6.1, -9.2, 0.8, 5.9, 9.0, 2.9), "metal"),
                      (box(3.2, 6.3, 0.8, 5.8, 8.9, 2.0), "gold")])
# 2x18650 holder (vendor drawing): body 77.10 x 39.90 x 15.00, tabs to 86.00 overall, cells along y, bottom 1.0 above the board
holder = box(-19.95, -38.55, 0, 19.95, 38.55, 1.2).union(box(-19.95, -38.55, 0, 19.95, -35.55, 15)).union(box(-19.95, 35.55, 0, 19.95, 38.55, 15)) \
    .union(box(-19.95, -35.55, 0, -18.95, 35.55, 8)).union(box(18.95, -35.55, 0, 19.95, 35.55, 8)).union(box(-0.6, -35.55, 0, 0.6, 35.55, 8))
tabs = [box(x - 3.0, y0, 0, x + 3.0, y1, 0.3) for x in (-9.55, 9.55) for (y0, y1) in ((-43.0, -38.55), (38.55, 43.0))]
cells = [cq.Workplane().add(cq.Solid.makeCylinder(9.3, 65.2, cq.Vector(x, -32.6, 10.3), cq.Vector(0, 1, 0))) for x in (-9.55, 9.55)]
save("BatteryHolder_18650x2_SMD_78x40", [(holder, "black")] + [(tb, "gold") for tb in tabs] + [(c, "cell") for c in cells])
# XKB PJ-327A0-SMT: body 12.0 x 6.1 x 4.5, dia 5.0 nose 2.0 long at -x, barrel centre 2.25 above the board
save("Jack_3.5mm_PJ-327A0_SMD", [(box(-6.35, -3.0, 0, 5.65, 3.1, 4.5), "black"),
                                  (cq.Workplane().add(cq.Solid.makeCylinder(2.5, 2.08, cq.Vector(-8.43, 0, 2.25), cq.Vector(1, 0, 0))), "black")])
# mouse encoder: 5 (x) x 12.4 (y), shaft 5.1 above the board, body 3.6 above the shaft (cad/layout.py, ASSUMED);
# shaft toward +x (the wheel is right of the encoder since rev H)
save("MouseEncoder_5mm_TTC", [(box(-2.5, -6.2, 0, 2.5, 6.2, 8.7), "grey"),
                               (cq.Workplane().add(cq.Solid.makeCylinder(1.0, 1.8, cq.Vector(2.5, 0, 5.1), cq.Vector(1, 0, 0))), "metal")])
# Amass XT60PW-M (Amass drawing: 15.5 wide, 18.2 long, 8.4 thick); footprint fab x -4.15..11.35, y -16.35..1.85
save("AMASS_XT60PW-M_1x02_P7.20mm_Horizontal", [(box(-4.15, -16.35, 0, 11.35, 1.85, 8.4), "yellow"),
                                                 (box(-1.5, -16.6, 1.5, 8.7, -16.35, 6.9), "gold")])
# microSD TF-01A (Hroparts drawing / JLCPCB spec: 14.74 x 14.5 x 1.85), body from the footprint fab outline
save("microSD_TF-01A", [(box(-7.37, -4.93, 0, 7.37, 9.58, 1.85), "metal")])
# 2012 crystal 2.0 x 1.2 x 0.6
save("Crystal_SMD_2012-2Pin_2.0x1.2mm", [(box(-1.0, -0.6, 0, 1.0, 0.6, 0.6), "metal")])
# JST ZH vertical B2B/B3B-ZR: footprint fab outline, height 6.0 ASSUMED
save("JST_ZH_B2B-ZR_1x02_P1.50mm_Vertical", [(box(-1.81, -1.61, 0, 3.0, 2.2, 6.0), "white")])
save("JST_ZH_B3B-ZR_1x03_P1.50mm_Vertical", [(box(-1.81, -1.61, 0, 4.5, 2.2, 6.0), "white")])
# Alps RK09K vertical: footprint fab outline (12 x 9.8), body 6.5 (cad/layout.py), 6 mm shaft at (7.5, 2.5)
save("Potentiometer_Alps_RK09K_Single_Vertical", [(box(1.0, -2.4, 0, 13.0, 7.4, 6.5), "blue"),
                                                    (cyl(7.5, 2.5, 6.5, 3.0, 7.0), "metal")])
# HRO TYPE-C-31-M-12: footprint fab 8.94 x 7.3, height 3.26 (cad/layout.py)
save("USB_C_Receptacle_HRO_TYPE-C-31-M-12", [(box(-4.47, -3.65, 0, 4.47, 3.65, 3.26), "metal")])
# parts that are not footprints, hung on the footprint they connect to (apply_place.py sets the offsets):
# 1.54" OLED module 43 x 37.5, PCB 1.6 + panel, 4.5 thick (ASSUMED), its underside 3.5 above the board (spacer)
save("OLED_1.54_module", [(cq.Workplane().box(43.0, 37.5, 1.6).translate((0, 0, 3.5 + 0.8)), "blue"),
                          (cq.Workplane().box(40.0, 30.0, 2.9).translate((0, 2.0, 3.5 + 1.6 + 1.45)), "panel")])
# 12 mm speaker in the front shell (4.9 above the board top, 3 thick)
save("Speaker_12mm", [(cq.Workplane().add(cq.Solid.makeCylinder(6.0, 3.0, cq.Vector(0, 0, 4.9), cq.Vector(0, 0, 1))), "black")])
