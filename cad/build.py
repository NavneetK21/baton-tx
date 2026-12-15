import time, json, os, math
import cadquery as cq
from shells import *

OUT = "out"; os.makedirs(OUT, exist_ok=True)
t0 = time.time()
outer, inner = body_solids()
parts = {}
parts["front_shell"] = front_shell(outer, inner); print("front", round(time.time() - t0, 1))
parts["back_shell"] = back_shell(outer, inner); print("back", round(time.time() - t0, 1))
parts["battery_door"] = battery_door()
kc = key_cap(); parts["key_cap"] = kc
tc = trim_cap(); parts["trim_cap"] = tc
parts["scroll_wheel"] = wheel()
parts["lens"] = lens()
parts["power_cap"] = power_cap()
parts["button_cap"] = btn_cap("SD")
parts["slide_cap"] = slide_cap("SC")
parts["antenna_paddle"] = antenna_paddle(0.0)
parts["wheel_cradle"] = wheel_cradle()
print("small", round(time.time() - t0, 1))

# placed copies for the assembly
placed = dict(front_shell=[parts["front_shell"]], back_shell=[parts["back_shell"]], battery_door=[parts["battery_door"]],
              scroll_wheel=[parts["scroll_wheel"]], lens=[parts["lens"]], power_cap=[parts["power_cap"]])
placed["button_cap"] = [btn_cap(nm) for nm, s, u, k in TOP_CTRL if k != "slide"]
placed["slide_cap"] = [slide_cap(nm) for nm, s, u, k in TOP_CTRL if k == "slide"]
placed["antenna_paddle"] = [parts["antenna_paddle"]]
placed["wheel_cradle"] = [parts["wheel_cradle"]]
placed["key_cap"] = [kc.translate(cq.Vector(0, y, 0)) for y in KEY_Y]
tcs = []
for tid, x, y, o in TRIMS:
    c = tc if o == "v" else tc.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 90)
    tcs.append(c.translate(cq.Vector(x, y, 0)))
placed["trim_cap"] = tcs

info = {}
for k, v in parts.items():
    v = v if isinstance(v, cq.Shape) else v
    cq.exporters.export(v, f"{OUT}/{k}.step")
    cq.exporters.export(v, f"{OUT}/{k}.stl", tolerance=0.03, angularTolerance=0.15)
    bb = v.BoundingBox()
    info[k] = dict(valid=v.isValid(), volume_cm3=round(v.Volume() / 1000, 2), bbox=[round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)])
for k, lst in placed.items():
    comp = cq.Compound.makeCompound(lst)
    cq.exporters.export(comp, f"{OUT}/asm_{k}.stl", tolerance=0.03, angularTolerance=0.15)
json.dump(info, open(f"{OUT}/parts.json", "w"), indent=1)
print(json.dumps(info, indent=1))
import shells as _s; print("failed booleans:", _s.FAILED)
print("done", round(time.time() - t0, 1))
