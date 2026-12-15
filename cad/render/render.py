"""Cycles render of the Baton TX assembly. Usage: python3 render.py <view|all> [scale] [samples]"""
import bpy, os, json, math, sys, os
from mathutils import Vector, Matrix, Euler

import os as _os; CAD = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
OUT = _os.path.join(CAD, "out")
RD = OUT + "/render"
Lr = json.load(open(OUT + "/render_layout.json"))
view = sys.argv[1] if len(sys.argv) > 1 else "hero"
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 64

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.02
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.cycles.max_bounces = 8
sc.cycles.glossy_bounces = 4
sc.cycles.transmission_bounces = 6
sc.cycles.diffuse_bounces = 3
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.threads_mode = "FIXED"; sc.render.threads = 2
sc.render.resolution_x = int(1600 * SCALE); sc.render.resolution_y = int(1000 * SCALE)
sc.render.film_transparent = False
sc.view_settings.exposure = float(os.environ.get("EXPO", "-1.4"))
for vt in ("AgX", "Filmic"):
    try:
        sc.view_settings.view_transform = vt; break
    except Exception:
        pass
for lk in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast", "None"):
    try:
        sc.view_settings.look = lk; break
    except Exception:
        pass

# ------------------------------------------------------------------ materials
def mat(name, color, rough=0.5, metal=0.0, trans=0.0, ior=1.45, emit=None, bump=0.0, bump_scale=900.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k in ("Transmission Weight", "Transmission"):
        if k in b.inputs:
            b.inputs[k].default_value = trans; break
    b.inputs["IOR"].default_value = ior
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    if emit is not None:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(emit)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 3.0
        b.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    if bump > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = bump_scale
        nz.inputs["Detail"].default_value = 2.0
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.00004
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


M = dict(
    shell=mat("shell", (0.030, 0.032, 0.036), 0.55, bump=0.25, bump_scale=6.0),
    shell_back=mat("shell_back", (0.045, 0.047, 0.052), 0.6, bump=0.25, bump_scale=6.0),
    key=mat("key", (0.16, 0.165, 0.175), 0.5, bump=0.15, bump_scale=6.0),
    accent=mat("accent", (0.85, 0.30, 0.03), 0.42, bump=0.1, bump_scale=6.0),
    lens=mat("lens", (0.55, 0.56, 0.58), 0.02, trans=1.0, ior=1.49),
    screen=mat("screen", (0, 0, 0), 0.3, emit=RD + "/screen.png"),
    metal=mat("metal", (0.80, 0.80, 0.82), 0.22, metal=1.0),
    metal_dark=mat("metal_dark", (0.05, 0.05, 0.055), 0.35, metal=0.6, bump=0.2, bump_scale=8.0),
    rubber=mat("rubber", (0.018, 0.018, 0.02), 0.8),
    plastic_dark=mat("plastic_dark", (0.03, 0.03, 0.033), 0.45),
    white_ink=mat("white_ink", (0.85, 0.85, 0.85), 0.6),
    black=mat("black", (0.01, 0.01, 0.01), 0.6),
    xt60=mat("xt60", (0.85, 0.62, 0.04), 0.45),
    gold=mat("gold", (1.0, 0.77, 0.35), 0.25, metal=1.0),
    screw=mat("screw", (0.08, 0.08, 0.085), 0.3, metal=1.0),
    floor=mat("floor", (0.62, 0.62, 0.64), 0.55),
)


def glow_mat(name, color, strength):
    """translucent power cap lit from inside (green = radio on)"""
    m = mat(name, (0.75, 0.95, 0.8), 0.35, trans=0.4)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


M["glow"] = glow_mat("glow", (0.15, 1.0, 0.3), 6.0)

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
        try:
            bpy.ops.object.shade_smooth()
        except Exception:
            pass
    ob.parent = rig
    return ob


imp(OUT + "/front_shell.stl", "shell")
imp(OUT + "/back_shell.stl", "shell_back")
imp(OUT + "/battery_door.stl", "shell_back")
imp(OUT + "/asm_key_cap.stl", "key")
imp(OUT + "/asm_trim_cap.stl", "key")
imp(OUT + "/asm_scroll_wheel.stl", "accent", 20)
imp(OUT + "/asm_button_cap.stl", "accent")
imp(OUT + "/asm_slide_cap.stl", "accent")
imp(OUT + ("/asm_antenna_paddle_folded.stl" if os.environ.get("ANT_FOLD") else "/asm_antenna_paddle.stl"), "plastic_dark")   # ANT_FOLD=1: folded
imp(OUT + "/asm_power_cap.stl", "glow")
imp(OUT + "/asm_lens.stl", "lens", 10)
for g in ("metal_dark", "rubber", "plastic_dark", "white_ink", "metal", "black", "xt60", "gold", "screw"):
    p = RD + f"/v_{g}.stl"
    if os.path.exists(p):
        imp(p, g, 30)

# OLED active area (emissive) behind the lens
bpy.ops.mesh.primitive_plane_add(size=1.0)
scr = bpy.context.active_object
scr.scale = (35.05, 17.52, 1.0); scr.location = (Lr["OX"], Lr["OY"], -2.18)        # 1.54in active area
scr.data.materials.append(M["screen"]); scr.parent = rig

# printed marks
def text(body, size, loc, rot=(0, 0, 0), spacing=1.0, mat_="white_ink", bold=False):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = body; cu.size = size; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    cu.space_character = spacing; cu.extrude = 0.02
    ob = bpy.data.objects.new("t", cu); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot
    ob.data.materials.append(M[mat_]); ob.parent = rig
    return ob


text("B A T O N", 4.0, (0, -39.5, 0.03))
text("ELRS 2.4 GHz", 1.9, (0, -44.0, 0.03))
door_y = -67.6
text("BATON TX", 4.2, (0, door_y + 3.5, Lr["BACK_Z"] - 0.03), rot=(0, math.pi, 0))
text("Designed & made in India  ·  Elyvate", 2.3, (0, door_y - 2.2, Lr["BACK_Z"] - 0.03), rot=(0, math.pi, 0))
for i, lab in enumerate(("MDL", "SYS", "TELE", "RTN")):
    pass

# ------------------------------------------------------------------ studio
bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, 0))
fl = bpy.context.active_object; fl.data.materials.append(M["floor"])
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.75, 0.77, 0.80, 1); bg.inputs["Strength"].default_value = 0.08

tgt = bpy.data.objects.new("TGT", None); sc.collection.objects.link(tgt)


def area(name, loc, power, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = power; ld.size = size; ld.color = color
    try:
        ld.shape = "DISK"
    except Exception:
        pass
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc
    c = ob.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return ob


area("key", (-0.45, -0.35, 0.70), 30, 0.7, (1.0, 0.97, 0.93))
area("fill", (0.60, -0.20, 0.35), 10, 1.0, (0.92, 0.96, 1.0))
area("rim", (0.10, 0.65, 0.45), 25, 0.6)
area("top", (0.0, 0.0, 1.2), 8, 1.5)

cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam


def look(cam_loc, target, up=(0, 0, 1), lens=60, fstop=None, focus=None):
    cam.location = Vector(cam_loc); tgt.location = Vector(target)
    f = (Vector(target) - Vector(cam_loc)).normalized()
    r = f.cross(Vector(up)).normalized(); u = r.cross(f)
    cam.matrix_world = Matrix.Translation(Vector(cam_loc)) @ Matrix((r, u, -f)).transposed().to_4x4()
    cam_d.lens = lens; cam_d.clip_start = 0.01; cam_d.clip_end = 20
    cam_d.dof.use_dof = False
    if fstop:
        cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = fstop
        cam_d.dof.focus_distance = focus if focus else (Vector(target) - Vector(cam_loc)).length


Z_LOW = -35.6   # lowest point (XT60 face) when lying on the back


def pose_flat(rz=0.0):
    rig.rotation_euler = Euler((0, 0, math.radians(rz)))
    c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    rig.location = (-(0 * c - (-46) * s) * 0.001, -(0 * s + (-46) * c) * 0.001, -Z_LOW * 0.001)


VIEWS = {}


def v_hero():
    pose_flat(14)
    look((0.15, -0.34, 0.25), (0.0, 0.004, 0.012), lens=56, fstop=6.3)


def v_top():
    pose_flat(0)
    look((0.0, 0.026, 0.80), (0.0, 0.026, 0.0), up=(0, 1, 0), lens=100)


def v_back():
    # floating, back toward the camera, top edge away
    rig.rotation_euler = Euler((math.radians(-40), math.radians(180), 0), "YXZ")
    rig.location = (0, 0, 0.0)
    bpy.context.view_layer.update()
    # centre the model at (0, 0, 0.085)
    import mathutils
    up_ant = not os.environ.get("ANT_FOLD")
    cen = rig.matrix_world @ Vector((0, -22 if up_ant else -46, -16))
    rig.location = Vector((0, 0, 0.085)) - (cen - rig.location)
    look((-0.16, -0.33, 0.36), (0.0, 0.0, 0.08), lens=48 if up_ant else 60, fstop=7.0)


def v_edge():
    # in-hand angle (face tilted 50 deg toward the viewer), close on the top edge
    rig.rotation_euler = Euler((math.radians(50), 0, math.radians(8)), "XYZ")
    rig.location = (0, 0, 0)
    bpy.context.view_layer.update()
    cen = rig.matrix_world @ Vector((0, -46, -16))
    rig.location = Vector((0, 0, 0.075)) - (cen - rig.location)
    bpy.context.view_layer.update()
    top = rig.matrix_world @ Vector((0, -2, -14))
    upv = tuple(rig.matrix_world.to_3x3().normalized() @ Vector((0, 1, 0)))
    look(tuple(top + Vector((0.03, 0.05, 0.27))), tuple(top + Vector((0, -0.010, -0.004))), up=upv, lens=52, fstop=8.0)


VIEWS = dict(hero=v_hero, top=v_top, back=v_back, edge=v_edge)
todo = list(VIEWS) if view == "all" else [view]
for vname in todo:
    VIEWS[vname]()
    bpy.context.view_layer.update()
    sc.render.filepath = f"{RD}/baton_{vname}{'_folded' if os.environ.get('ANT_FOLD') else ''}{'' if SCALE >= 1 else '_test'}.png"
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath, flush=True)
