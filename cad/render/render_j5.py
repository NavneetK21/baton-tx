"""Quick Cycles renders of the J4 case (rev J line) with the real rev K board inside.
  python3 render/render_revl.py [view|all] [samples]      (after build.py; needs `pip install bpy`)
Views: front (3/4 front), back (3/4 back, door, speaker grille, flush antenna), back_up (antenna standing), side (grip slots), xray (front shell see-through: board, cells, ESP32),
top (top edge: ports and shoulder controls), bottom (bottom edge ports), section (cut at x = 0)."""
import bpy, math, os, sys
from mathutils import Vector

CAD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(CAD, "out"); RD = os.path.join(OUT, "render"); os.makedirs(RD, exist_ok=True)
sys.path.insert(0, CAD)
from layout import PCB_Z_FRONT, BACK_Z  # noqa: E402

VIEW = sys.argv[1] if len(sys.argv) > 1 else "all"
SAMPLES = int(sys.argv[2]) if len(sys.argv) > 2 else 48


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"; sc.render.threads = 2
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -0.7
    except Exception:
        pass
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.80, 0.86, 0.92, 1); bg.inputs[1].default_value = 0.35
    return sc


def mat(name, color, rough=0.5, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    return m


def imp(path, m, z=0.0, scale=0.001):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    o.scale = (scale,) * 3; o.location.z = z * scale
    o.data.materials.clear(); o.data.materials.append(m)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(30))
    return o


def area(loc, power, size):
    bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
    l.data.energy = power; l.data.size = size
    d = Vector((0, -0.05, -0.015)) - Vector(loc); l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def cam(loc, target=(0, -0.055, -0.02), lens=55, ortho=None):
    bpy.ops.object.camera_add(location=loc); c = bpy.context.object
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.data.lens = lens
    if ortho:
        c.data.type = "ORTHO"; c.data.ortho_scale = ortho
    bpy.context.scene.camera = c


def scene(view):
    sc = reset()
    shell = mat("shell", (0.70, 0.69, 0.65), 0.5)
    slate = mat("slate", (0.055, 0.085, 0.115), 0.6)
    accent = mat("accent", (0.90, 0.16, 0.02), 0.4)
    caps = mat("caps", (0.055, 0.085, 0.115), 0.5)
    glass = mat("glass", (0.02, 0.02, 0.03), 0.05)
    see = mat("see", (0.2, 0.25, 0.3), 0.3, alpha=0.18)
    board = mat("board", (0.05, 0.25, 0.12), 0.5, 0.1)
    f = "front_shell" if view not in ("xray",) else None
    objs = {}
    if view != "xray":                                       # xray: front shell, caps and lens left off
        objs["front"] = imp(f"{OUT}/front_shell.stl", shell)
    objs["back"] = imp(f"{OUT}/back_shell.stl", slate)
    for k, m in (("battery_door", slate), ("key_cap", caps), ("trim_cap", accent), ("power_cap", accent), ("led_pipe", caps),
                 ("lens", glass), ("button_cap", caps), ("bezel_ring", accent), ("pot_knob", caps), ("antenna_paddle", accent), ("gimbal_ref", mat("gim", (0.05, 0.05, 0.055), 0.35)), ("oled_ref", mat("oled", (0.02, 0.05, 0.08), 0.2)), ("toggle_hw", mat("metal", (0.7, 0.7, 0.72), 0.3, 1.0))):
        if view == "xray" and k not in ("battery_door", "antenna_paddle"):
            continue
        fn = "antenna_paddle_up" if (k == "antenna_paddle" and view == "back_up") else k
        objs[k] = imp(f"{OUT}/asm_{fn}.stl", m)
    if view in ("xray", "section", "front", "top", "bottom"):
        objs["board"] = imp(os.path.join(CAD, "..", "pcb", "rev_k", "board_bodies.stl"), board, z=PCB_Z_FRONT)
    if view == "section":                                    # cut everything at x = 0 (keep x < 0)
        for o in objs.values():
            mod = o.modifiers.new("cut", "BOOLEAN")
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1, 0, 0)); cb = bpy.context.object
            cb.scale = (0.2, 0.4, 0.4); cb.hide_render = True
            mod.object = cb; mod.operation = "DIFFERENCE"; mod.solver = "EXACT"
    area((0.25, 0.15, 0.35), 22, 0.4); area((-0.3, -0.2, 0.25), 10, 0.5); area((0.0, -0.35, -0.3), 6, 0.6)
    if view == "front":
        cam((0.16, -0.30, 0.30))
    elif view in ("back", "back_up"):
        area((0.1, 0.1, -0.4), 20, 0.5); cam((0.16, -0.30, -0.26), target=(0, -0.057, -0.025))
    elif view == "side":                                     # left side: the grip slot field
        area((-0.4, -0.1, -0.1), 25, 0.5); cam((-0.34, -0.11, -0.05), target=(-0.07, -0.075, -0.022), lens=60)
    elif view == "xray":
        cam((0.0, -0.057, 0.40), target=(0, -0.057, -0.02), ortho=0.185)
    elif view == "top":
        cam((0.03, 0.30, 0.06), target=(0, -0.01, -0.02), lens=70)
    elif view == "bottom":
        cam((-0.03, -0.40, 0.02), target=(0, -0.10, -0.02), lens=70)
    elif view == "section":
        cam((0.32, -0.08, -0.03), target=(0, -0.057, -0.022), ortho=0.15)
    sc.render.filepath = f"{RD}/revJ5_{view}.png"
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath, flush=True)


for v in (["front", "back", "back_up", "side", "xray", "top", "bottom", "section"] if VIEW == "all" else [VIEW]):
    scene(v)
