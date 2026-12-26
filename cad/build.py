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
parts["key_cap"] = round_cap(0.0, 0.0, KEY_CAP_R)
parts["arrow_cap"] = round_cap(0.0, 0.0, KEY_CAP_R, "up", 0.6)
parts["enter_cap"] = round_cap(0.0, 0.0, KEY_R["KE"], None, 0.6)
parts["trim_cap"] = trim_stick_cap(0.0, 0.0)
parts["led_pipe"] = led_pipe(0.0, 0.0)
parts["lens"] = lens()
parts["power_cap"] = power_cap()
parts["button_cap"] = btn_cap("SB")
parts["button_lid"] = button_lid()
parts["button_lid_right"] = button_lid(-1)
parts["bezel_ring"] = bezel_ring(0.0, 0.0)
parts["antenna_paddle"] = antenna_paddle(0.0)
parts["pot_knob"] = pot_knob(0.0, 0.0)
print("small", round(time.time() - t0, 1))

# placed copies for the assembly
MARK = {"KU": "up", "KD": "down"}
placed = dict(front_shell=[parts["front_shell"]], back_shell=[parts["back_shell"]], battery_door=[parts["battery_door"]],
              lens=[parts["lens"]], power_cap=[parts["power_cap"]])
placed["key_cap"] = [round_cap(x, y, KEY_R.get(kid, KEY_CAP_R), MARK.get(kid), 0.6 if kid in ("KU", "KE", "KD") else 1.2) for kid, lab, x, y in KEYS]
placed["trim_cap"] = [trim_stick_cap(x, y) for tid, x, y in TRIM5]
placed["led_pipe"] = [led_pipe(x, LED_Y) for lid, nm, x in LEDS]
placed["pot_knob"] = [pot_knob(x, y) for x, y in POTS]
placed["button_cap"] = [btn_cap(nm) for nm, s, u, k in TOP_CTRL if k in ("push", "latch")]
placed["button_lid"] = [place(button_lid(-1 if nm == "SC" else 1), *CTRL_FR[nm][:2]) for nm, s, u, k in TOP_CTRL if k in ("push", "latch")]
placed["bezel_ring"] = [bezel_ring(sx * GX, GY) for sx in (-1, 1)]       # J3 raised clip-in gimbal bezels
fold = antenna_paddle(180.0)
placed["antenna_paddle"] = [fold]
placed["gimbal_ref"] = [gimbal_ref(s_) for s_ in (-1, 1)]                   # reference only (bought)
placed["oled_ref"] = [oled_ref()]
placed["toggle_hw"] = [toggle_hardware("SE"), toggle_hardware("SF")]       # J4c: reference only (bought MTS-103), for renders                                          # J4b: shown folded flush; upright copy below

info = {}
for k, v in parts.items():
    cq.exporters.export(v, f"{OUT}/{k}.step")
    cq.exporters.export(v, f"{OUT}/{k}.stl", tolerance=0.03, angularTolerance=0.15)
    bb = v.BoundingBox()
    info[k] = dict(valid=v.isValid(), volume_cm3=round(v.Volume() / 1000, 2), bbox=[round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)])
for k, lst in placed.items():
    comp = cq.Compound.makeCompound(lst)
    cq.exporters.export(comp, f"{OUT}/asm_{k}.stl", tolerance=0.03, angularTolerance=0.15)
cq.exporters.export(parts["antenna_paddle"], f"{OUT}/asm_antenna_paddle_up.stl", tolerance=0.03, angularTolerance=0.15)
json.dump(info, open(f"{OUT}/parts.json", "w"), indent=1)
print(json.dumps(info, indent=1))
import shells as _s; print("failed booleans:", _s.FAILED)
print("done", round(time.time() - t0, 1))
