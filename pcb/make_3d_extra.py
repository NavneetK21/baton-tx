"""Simple 3D bodies (visual only) for BT1 (BLM holder), the 5-way trims and the dial pot. Run: python pcb/make_3d_extra.py"""
import os
import cadquery as cq
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.3dshapes")
C = {k: cq.Color(*v) for k, v in dict(black=(0.08, 0.08, 0.08), metal=(0.8, 0.8, 0.78), gold=(0.85, 0.7, 0.25),
                                       cell=(0.2, 0.45, 0.85), grey=(0.55, 0.55, 0.57), beige=(0.9, 0.85, 0.7)).items()}
def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2))
def cylz(x, y, z0, r, h): return cq.Workplane().add(cq.Solid.makeCylinder(r, h, cq.Vector(x, -y, z0), cq.Vector(0, 0, 1)))
def cylx(x0, y, z, r, h): return cq.Workplane().add(cq.Solid.makeCylinder(r, h, cq.Vector(x0, -y, z), cq.Vector(1, 0, 0)))
def save(name, parts):
    a = cq.Assembly()
    for i, (s, col) in enumerate(parts): a.add(s, name=f"{name}_{i}", color=C[col])
    a.save(os.path.join(OUT, name + ".step"), "STEP"); print("wrote", name)
# Blossom BLM 2x18650 SMD holder: body 77.2 x 39.8 x 15 on 0.5 mm feet, cells along X at Y +/-9.4, feet 38.6..44.15
holder = box(-38.6, -19.9, 0.5, 38.6, 19.9, 1.7).union(box(-38.6, -19.9, 0.5, -35.6, 19.9, 15.5)).union(box(35.6, -19.9, 0.5, 38.6, 19.9, 15.5)) \
    .union(box(-35.6, -19.9, 0.5, 35.6, -18.9, 9.0)).union(box(-35.6, 18.9, 0.5, 35.6, 19.9, 9.0)).union(box(-35.6, -0.6, 0.5, 35.6, 0.6, 9.0))
feet = [box(sx * 38.6 if sx > 0 else -44.15, y - 4.95, 0, sx * 44.15 if sx > 0 else -38.6, y + 4.95, 0.5) for sx in (-1, 1) for y in (-9.4, 9.4)]
cells = [cylx(-32.6, y, 1.7 + 9.3, 9.3, 65.2) for y in (-9.4, 9.4)]
save("BatteryHolder_BLM_2x18650_SMD", [(holder, "black")] + [(f, "gold") for f in feet] + [(c, "cell") for c in cells])
# Hroparts K1-1504SA-06: body 10 x 10 x 4.4, stick dia 3.75 up to 9.2
save("SW_5Way_10x10_SMD", [(box(-5, -5, 0, 5, 5, 4.4), "black"), (cylz(0, 0, 4.4, 1.875, 4.8), "grey")])
# Probots PRO2301 B103 16 x 2 mm dial pot: body 10 wide (-4..8 from the axis, pins side +y) x 1.6, wheel dia 16 x 2 above it
save("Pot_Dial_16mm_Flat", [(box(-5, -4, 0, 5, 8, 1.6), "metal"), (cylz(0, 0, 1.6, 8.0, 2.0), "beige")])
