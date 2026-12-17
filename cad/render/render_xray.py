"""X-ray render of the Baton TX: shells as glowing glass edges, every internal part in solid colour.
Usage: python3 render_xray.py <xray|xray_front|all> [scale] [samples]"""
import bpy, json, math, sys, os
from mathutils import Vector, Matrix, Euler

import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
OUT = _os.path.join(CAD, "out")
RD = OUT + "/render"
Lr = json.load(open(OUT + "/render_layout.json"))
view = sys.argv[1] if len(sys.argv) > 1 else "xray"
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 48

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = float(os.environ.get("NOISE", "0.03"))      # NOISE=0.005 for final quality
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
sc.cycles.diffuse_bounces = 1
sc.cycles.glossy_bounces = 1
sc.cycles.transmission_bounces = 2
sc.cycles.transparent_max_bounces = 48
sc.render.threads_mode = "FIXED"; sc.render.threads = 2
sc.render.resolution_x = int(1600 * SCALE); sc.render.resolution_y = int(1000 * SCALE)
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.compression = 0                 # lossless and uncompressed: best quality, larger files
sc.view_settings.exposure = float(os.environ.get("EXPO", "-0.6"))
for vt in ("AgX", "Filmic"):
    try:
        sc.view_settings.view_transform = vt; break
    except Exception:
        pass


def xray_mat(name, color, edge=1.6, body=0.0, power=3.4):
    """transparent volume look: almost clear where the surface faces the camera, glowing at grazing angles"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = power
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = edge
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mx2 = nt.nodes.new("ShaderNodeMath"); mx2.operation = "ADD"; mx2.inputs[1].default_value = body; mx2.use_clamp = True
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    nt.links.new(pw.outputs[0], mx2.inputs[0])
    nt.links.new(mx2.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def solid(name, color, rough=0.45, metal=0.0, glow=0.25):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = glow
    return m


M = dict(
    shell=xray_mat("x_shell", (0.35, 0.75, 1.0)),
    part=xray_mat("x_part", (1.0, 0.55, 0.15), edge=3.2, body=0.06),
    pcb=solid("pcb", (0.02, 0.32, 0.12), 0.5, glow=0.35),
    gimbal=solid("gimbal", (0.55, 0.57, 0.62), 0.35, 0.6, glow=0.12),
    cell=solid("cell", (0.05, 0.38, 0.75), 0.35, glow=0.35),
    contact=solid("contact", (1.0, 0.78, 0.35), 0.25, 1.0, glow=0.2),
    display=solid("display", (0.03, 0.05, 0.12), 0.3, glow=0.2),
    chip=solid("chip", (0.08, 0.08, 0.09), 0.4, glow=0.1),
    pot=solid("pot", (0.45, 0.47, 0.5), 0.4, 0.4, glow=0.15),
    switch=solid("switch", (0.85, 0.85, 0.88), 0.4, glow=0.25),
    topsw=solid("topsw", (1.0, 0.28, 0.12), 0.4, glow=0.6),
    conn=solid("conn", (0.80, 0.80, 0.82), 0.25, 1.0, glow=0.15),
    audio=solid("audio", (0.95, 0.75, 0.1), 0.35, 0.5, glow=0.3),
    stick=solid("stick", (0.2, 0.21, 0.23), 0.4, 0.5, glow=0.08),
    glow=solid("glow", (0.2, 1.0, 0.35), 0.3, glow=4.0),
    led=solid("led", (1.0, 0.2, 0.15), 0.3, glow=3.0),
    holder=solid("holder", (0.12, 0.12, 0.14), 0.5, glow=0.1),
)

rig = bpy.data.objects.new("RIG", None); sc.collection.objects.link(rig)
rig.scale = (0.001, 0.001, 0.001)


def imp(path, material, smooth_deg=32):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=path)
    ob = bpy.context.selected_objects[0]
    ob.data.materials.append(M[material])
    bpy.context.view_layer.objects.active = ob
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_deg))
    except Exception:
        pass
    ob.parent = rig
    return ob


for f in ("front_shell", "back_shell", "battery_door"):
    imp(f"{OUT}/{f}.stl", "shell")
imp(f"{OUT}/asm_power_cap.stl", "part")
imp(f"{OUT}/asm_antenna_paddle.stl", "shell")
for f in ("key_cap", "trim_cap", "led_pipe", "button_cap", "bezel_ring"):
    imp(f"{OUT}/asm_{f}.stl", "part")
imp(f"{OUT}/asm_lens.stl", "shell")
for g in ("pcb", "gimbal", "cell", "display", "chip", "pot", "switch", "topsw", "conn", "audio", "led"):
    p = f"{RD}/x_{g}.stl"
    if os.path.exists(p):
        imp(p, g, 20)
for g in ("metal_dark", "rubber", "metal", "gold"):
    p = f"{RD}/v_{g}.stl"
    if os.path.exists(p):
        imp(p, "stick", 30)

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.006, 0.012, 0.03, 1); bg.inputs["Strength"].default_value = 1.0
tgt = bpy.data.objects.new("TGT", None); sc.collection.objects.link(tgt)


def area(name, loc, power, size):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = power; ld.size = size
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc
    c = ob.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"


area("key", (-0.4, -0.3, 0.7), 14, 0.8)
area("fill", (0.5, -0.1, 0.4), 6, 1.0)

cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam


def look(cam_loc, target, up=(0, 0, 1), lens=60):
    cam.location = Vector(cam_loc); tgt.location = Vector(target)
    f = (Vector(target) - Vector(cam_loc)).normalized()
    r = f.cross(Vector(up)).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix.Translation(Vector(cam_loc)) @ Matrix((r, u, -f)).transposed().to_4x4()
    cam_d.lens = lens; cam_d.clip_start = 0.01; cam_d.clip_end = 20


def centre(rot, at=(0, 0, 0)):
    rig.rotation_euler = rot
    rig.location = (0, 0, 0)
    bpy.context.view_layer.update()
    cen = rig.matrix_world @ Vector((0, Lr.get("CY", -53.4), Lr["BACK_Z"] / 2))      # body centre
    rig.location = Vector(at) - (cen - rig.location)
    bpy.context.view_layer.update()


def v_xray():
    centre(Euler((math.radians(-28), math.radians(18), math.radians(6)), "XYZ"))
    look((0.0, 0.0, 0.42), (0.0, 0.004, 0.0), up=(0, 1, 0), lens=62)


def v_xray_front():
    centre(Euler((0, 0, 0)))
    look((0.0, 0.0, 0.62), (0.0, 0.0, 0.0), up=(0, 1, 0), lens=88)


VIEWS = dict(xray=v_xray, xray_front=v_xray_front)
for vname in (list(VIEWS) if view == "all" else [view]):
    VIEWS[vname]()
    sc.render.filepath = f"{RD}/baton_{vname}{'' if SCALE >= 1 else '_test'}.png"
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath, flush=True)
