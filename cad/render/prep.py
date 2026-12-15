"""Visual-only parts for the render (sticks, knobs, levers, antenna, connectors, screws), baked at their assembly positions (mm)."""
import json, math, os, sys
import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
sys.path.insert(0, CAD)
import numpy as np, trimesh, cadquery as cq
from PIL import Image, ImageDraw, ImageFont

OUT = _os.path.join(CAD, "out", "render"); os.makedirs(OUT, exist_ok=True)
Lr = json.load(open(_os.path.join(CAD, "out", "render_layout.json")))
V = cq.Vector
groups = {}


def put(group, shape):
    groups.setdefault(group, []).append(shape)


def cyl(r, h, base, d=(0, 0, 1)):
    return cq.Solid.makeCylinder(r, h, V(*base), V(*d))


def knurled(r, h, n, gr):
    w = cq.Workplane("XY").circle(r).extrude(h)
    try:
        w = w.faces(">Z").edges().fillet(min(0.9, r * 0.2))
    except Exception:
        pass
    s = w.val()
    cuts = [cyl(gr, h * 0.82, (r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), -0.1)) for k in range(n)]
    return s.cut(*cuts)


# ---- sticks (mode 2: left = throttle, shown at low throttle)
GX, GY = Lr["GX"], Lr["GY"]
for sx, tilt in ((-1, 14.0), (1, 0.0)):
    piv = V(sx * GX, GY, -9.0)
    shaft = cyl(1.5, 21.0, (0, 0, 0))
    end = knurled(5.6, 9.0, 28, 0.55).translate(V(0, 0, 19.0))
    cap = cq.Solid.makeSphere(4.8, V(0, 0, 0)).scale(1.0).translate(V(0, 0, 0))
    stick = shaft.fuse(end)
    stick = stick.rotate(V(0, 0, 0), V(1, 0, 0), tilt).translate(piv)
    put("metal_dark", stick)
    # gimbal top plate + rubber boot seen through the face opening
    put("rubber", cyl(13.6, 0.8, (sx * GX, GY, -5.6)))
    boot = cq.Solid.makeSphere(8.0, V(0, 0, 0)).scale(1.0)
    boot = cq.Workplane().add(boot).intersect(cq.Workplane().box(30, 30, 30).translate((0, 0, 15))).val()
    boot = boot.scale(1.0)
    m = cq.Matrix(); 
    boot = boot.transformGeometry(cq.Matrix([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0.32, 0]])).translate(V(sx * GX, GY, -5.0))
    put("rubber", boot)

# ---- face pot knobs
for (px, py) in Lr["POTS"]:
    k = knurled(4.6, 6.0, 24, 0.45).translate(V(px, -py if py > 0 else py, 0.35))
    put("plastic_dark", k)
    put("white_ink", cq.Workplane("XY").box(0.7, 3.0, 0.1).translate((px, (-py if py > 0 else py) + 2.2, 6.36)).val())

# ---- top edge: board-mounted jack + data USB-C; bottom edge: charge USB-C; back: XT60PT-M mating face
ty = {float(k): v for k, v in Lr["top_y"].items()}
by = {float(k): v for k, v in Lr["bot_y"].items()}
jx, jz = Lr["JACK_X"], Lr["JACK_Z"]; y0 = ty[jx]
put("metal", cyl(3.0, 3.2, (jx, y0 - 3.0, jz), (0, 1, 0)).cut(cyl(1.8, 5.0, (jx, y0 - 4.0, jz), (0, 1, 0))))
put("black", cyl(1.8, 0.5, (jx, y0 - 3.4, jz), (0, 1, 0)))


def usb_c():
    w, h, L = 8.94, 3.26, 7.35
    outer = cq.Workplane("XY").rect(w, h).extrude(L).edges("|Z").fillet(h / 2 - 0.01).val()
    inner = cq.Workplane("XY").rect(w - 0.5, h - 0.5).extrude(L + 1).translate((0, 0, 0.6)).edges("|Z").fillet(h / 2 - 0.26).val()
    shell = outer.cut(inner)
    tongue = cq.Workplane("XY").box(6.6, 0.7, 4.6).translate((0, 0, L - 2.3 - 0.6)).val()
    back = cq.Workplane("XY").box(w - 0.6, h - 0.6, 0.6).translate((0, 0, 0.6)).val()
    return shell, tongue.fuse(back)


sh, tg = usb_c()
c = Lr["comps"]["USBT"]["c"]
def orient_top(s, cx, cy, cz):            # mouth faces +Y
    return s.rotate(V(0, 0, 0), V(1, 0, 0), -90).translate(V(cx, cy - 7.35 / 2, cz))
put("metal", orient_top(sh, *c)); put("black", orient_top(tg, *c))
c = Lr["comps"]["USBB"]["c"]
def orient_bot(s, cx, cy, cz):            # mouth faces -Y
    return s.rotate(V(0, 0, 0), V(1, 0, 0), 90).translate(V(cx, cy + 7.35 / 2, cz))
put("metal", orient_bot(sh, *c)); put("black", orient_bot(tg, *c))

# XT60PT-M mating face (yellow nylon + gold pins), seen down the hole in the back
xx, xy_, xh = Lr["XT_X"], Lr["XT_Y"], Lr["XT_H"]
zf = Lr["PCB_Z_BACK"] - xh
hw, hh = 15.6 / 2, 7.8 / 2
pts = [(-hw, -hh), (hw - 2.2, -hh), (hw, -hh + 2.2), (hw, hh - 2.2), (hw - 2.2, hh), (-hw, hh)]
house = cq.Workplane("XY").polyline(pts).close().extrude(xh).val()
cav = cq.Workplane("XY").polyline([(x * 0.84, y * 0.74) for x, y in pts]).close().extrude(6.0).translate((0, 0, -0.01)).val()
put("xt60", house.cut(cav).translate(V(xx, xy_, zf)))
for dx in (-3.6, 3.6):
    put("gold", cyl(1.75, 5.0, (xx + dx, xy_, zf + 0.5)))

# ---- screws found by ray casting the back shell (counterbore floors)
B = trimesh.load(_os.path.join(CAD, "out", "back_shell.stl"))
def floor_z(x, y, r=1.7):
    zs = []
    for a in np.linspace(0, 2 * math.pi, 8, endpoint=False):
        o = np.array([[x + r * math.cos(a), y + r * math.sin(a), -60.0]])
        loc, ri, ti = B.ray.intersects_location(o, np.array([[0, 0, 1.0]]), multiple_hits=False)
        if len(loc): zs.append(loc[0][2])
    return min(zs) if zs else None
screws = [(x, y, 2.0) for x, y in Lr["CASE_SCREWS"]]
for x, y, r in screws:
    z = floor_z(x, y)
    if z is None: continue
    head = cyl(r, 1.4, (x, y, z - 1.4)).cut(cq.Workplane("XY").polygon(6, 1.6).extrude(1.0).val().translate(V(x, y, z - 1.45)))
    put("screw", head)
    print("screw", x, y, round(z, 2))
# ---- export
for g, lst in groups.items():
    comp = cq.Compound.makeCompound(lst)
    cq.exporters.export(comp, f"{OUT}/v_{g}.stl", tolerance=0.02, angularTolerance=0.12)
    print(g, len(lst))

# ---- OLED screen texture (128x64 monochrome, scaled)
W, H = 128, 64
im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im)
f = ImageFont.load_default()
d.text((2, 0), "BATON 01", fill=255, font=f)
d.rectangle((100, 2, 122, 9), outline=255); d.rectangle((122, 4, 124, 7), fill=255); d.rectangle((102, 4, 116, 7), fill=255)
d.line((0, 12, 127, 12), fill=255)
for i, hgt in enumerate((2, 4, 6, 8)):
    d.rectangle((86 + i * 3, 10 - hgt, 87 + i * 3, 10), fill=255)
d.text((30, 18), "00:00", fill=255, font=f)
d.text((30, 32), "7.8V  ELRS", fill=255, font=f)
d.text((30, 44), "500Hz  -48dB", fill=255, font=f)
# trim bars
for x0 in (4, 121):
    d.rectangle((x0, 16, x0 + 2, 60), outline=255); d.rectangle((x0, 37, x0 + 2, 39), fill=255)
for y0 in (61,):
    pass
d.rectangle((14, 60, 56, 62), outline=255); d.rectangle((34, 60, 36, 62), fill=255)
d.rectangle((70, 60, 112, 62), outline=255); d.rectangle((90, 60, 92, 62), fill=255)
im = im.resize((W * 8, H * 8), Image.NEAREST).convert("RGB")
im.save(f"{OUT}/screen.png")
print("ok")
