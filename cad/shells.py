"""Baton TX - mould-ready enclosure (front shell, back shell) and small parts. Rev J ("Pebble").
Rules: flat front and back, R5 rounded edges, 2.0 mm walls, 1 deg draft on the side walls (toward the split), tapered
bosses, every wall opening on the split line, lap joint at the split, 6 snaps (hooks on the back shell, catch windows in
the front shell) + 4 M2 screws from the back through the board."""
import math
import cadquery as cq
import numpy as np
from geom import *
from layout import *
from layout import top_seat

V = cq.Vector
PRINT_INSERTS = True          # True: 3.2 mm holes for M2 heat-set inserts (FDM). False: 1.8 mm pilots for PT screws (moulded)


# ------------------------------------------------------------------ primitives
def s_box(cx, cy, cz, sx, sy, sz):
    return cq.Solid.makeBox(sx, sy, sz, V(cx - sx / 2, cy - sy / 2, cz - sz / 2))


def s_boxz(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def s_cylz(cx, cy, z0, z1, r):
    return cq.Solid.makeCylinder(r, z1 - z0, V(cx, cy, z0))


def s_conez(cx, cy, z0, z1, r0, r1):
    return cq.Solid.makeCone(r0, r1, z1 - z0, V(cx, cy, z0))


def s_poly(poly, z0, z1):
    if poly.geom_type == "MultiPolygon":
        sols = [s_poly(g, z0, z1) for g in poly.geoms if g.area > 0.05]
        return sols[0].fuse(*sols[1:]).clean() if len(sols) > 1 else sols[0]
    wp = cq.Workplane("XY", origin=(0, 0, z0)).polyline(ring_pts(poly)).close()
    for hole in poly.interiors:
        wp = wp.polyline([tuple(p) for p in list(hole.coords)[:-1]]).close()
    return wp.extrude(z1 - z0).val()


def rr_poly(cx, cy, w, h, r):
    r = min(r, w / 2 - 0.01, h / 2 - 0.01)
    return sg.box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r).buffer(r, resolution=16)


def s_rrect(cx, cy, w, h, r, z0, z1):
    return s_poly(rr_poly(cx, cy, w, h, r), z0, z1)


def frame_at(x, y, d):
    p, t, n = perim_frame(x, y, d)
    if t[0] * n[1] - t[1] * n[0] < 0:        # make n = rot90(t)
        t = -t
    return p, t, n


def place(solid, p, t):
    a = math.degrees(math.atan2(t[1], t[0]))
    return solid.rotate(V(0, 0, 0), V(0, 0, 1), a).translate(V(p[0], p[1], 0))


def s_local_box(p, t, u0, u1, v0, v1, z0, z1):
    return place(s_boxz(u0, u1, v0, v1, z0, z1), p, t)


def wall_cutter(x_or_y, side, w, h, zc, r, kind="rrect"):
    """Opening through the outer wall. side: 'top' (x given), 'left'/'right' (y given).
    Cross-section w (along wall) x h (along Z), rounded r, centred at zc; axis = local wall normal."""
    if side == "top":
        p, t, n = frame_at(x_or_y, 10.0, 0.0)
    elif side == "bottom":
        p, t, n = frame_at(x_or_y, -120.0, 0.0)
    else:
        p, t, n = frame_at((-120 if side == "left" else 120), x_or_y, 0.0)
    # local: u along t, v along inward normal; section in (u, z), extruded along v
    if kind == "circle":
        sol = cq.Solid.makeCylinder(w / 2, 9.0, V(0, -3.0, zc), V(0, 1, 0))
    else:
        poly = rr_poly(0, zc, w, h, r)
        sol = cq.Workplane("XZ", origin=(0, 6.0, 0)).polyline(ring_pts(poly)).close().extrude(9.0).val()   # XZ normal is -Y
    return place(sol, p, t), p, t, n


def u_slot(x, d, zc, vertical=False):
    """Round hole tangent to the split plus a straight slot down to the split, so the front tool pulls it out along Z."""
    if vertical:
        p, t = np.array([x, 4.0]), np.array([-1.0, 0.0])          # local v points straight down (-Y)
        hole = place(cq.Solid.makeCylinder(d / 2, 12.0, V(0, -3.0, zc), V(0, 1, 0)), p, t)
        slot = place(s_boxz(-d / 2, d / 2, -3.0, 9.0, Z_SPLIT - 0.6, zc), p, t)
        return [hole, slot], p, t
    hole, p, t, n = wall_cutter(x, "top", d, d, zc, 0, kind="circle")
    slot = place(s_boxz(-d / 2, d / 2, -3.0, 6.0, Z_SPLIT - 0.6, zc), p, t)
    return [hole, slot], p, t


def port_cut(x, side, w, h, zc, r, kind="rrect"):
    """Edge opening for a board-mounted connector whose centre sits above the split: the front shell gets the opening
    plus a slot down to the parting line (Z pull, no side action); the back shell gets a tongue that fills that slot
    back up to the opening, in front of the board edge. Returns (front_cuts, back_adds)."""
    hole, p, t, n = wall_cutter(x, side, w, h, zc, r, kind=kind)
    slot = place(s_boxz(-w / 2, w / 2, -3.0, 6.0, Z_SPLIT - 0.6, zc), p, t)
    tongue = place(s_boxz(-w / 2 + 0.15, w / 2 - 0.15, -0.5, WALL + 0.55, Z_SPLIT - 0.2, zc), p, t)
    if kind == "circle":
        clear = place(cq.Solid.makeCylinder(w / 2 + 0.15, 12.0, V(0, -4.0, zc), V(0, 1, 0)), p, t)
    else:
        clear = place(cq.Workplane("XZ", origin=(0, 8.0, 0)).polyline(ring_pts(rr_poly(0, zc, w + 0.3, h + 0.3, r + 0.15))).close().extrude(12.0).val(), p, t)
    return [hole, slot], [tongue.cut(clear)]


def spot_face(x, d, zc):
    """Flat seat for a nut on the curved top wall."""
    p, t, n = frame_at(x, 10.0, 0.0)
    ring = OUTLINE.exterior
    pts = np.array(ring.coords)
    rel = pts - p
    u = rel @ t
    v = rel @ n
    mask = (np.abs(u) <= d / 2) & (np.abs(v) < 5)
    vmax = float(v[mask].max()) if mask.any() else 0.0
    depth = vmax + 0.25
    sol = cq.Solid.makeCylinder(d / 2, depth + 3.0, V(0, -3.0, zc), V(0, 1, 0))
    return place(sol, p, t)


FAILED = []


def _ok(t):
    try:
        return t is not None and t.isValid() and t.Volume() > 1e-6
    except Exception:
        return False


def _bool(base, tools, op):
    try:
        r = base.fuse(*tools) if op == "fuse" else base.cut(*tools)
        if r is None or r.isNull() or not r.isValid():
            raise ValueError("bad result")
        v0, v1 = base.Volume(), r.Volume()
        if (op == "fuse" and v1 < v0 - 1.0) or (op == "cut" and (v1 > v0 + 1.0 or v1 < 0.5 * v0)):
            raise ValueError("volume check failed")
        return r
    except Exception:
        if len(tools) == 1:
            FAILED.append(op)
            return base
        h = len(tools) // 2
        return _bool(_bool(base, tools[:h], op), tools[h:], op)


def clip(shape, outer):
    """keep internal features inside the crowned outer skin"""
    try:
        r = shape.intersect(outer)
        if r.isValid() and r.Volume() > 0.9 * shape.Volume():
            return r
    except Exception:
        pass
    FAILED.append("clip")
    return shape


def fuse_all(base, tools):
    tools = [t for t in tools if _ok(t)]
    return _bool(base, tools, "fuse").clean() if tools else base


def cut_all(base, tools):
    tools = [t for t in tools if _ok(t)]
    return _bool(base, tools, "cut").clean() if tools else base


# ------------------------------------------------------------------ body lofts
def _wire(d, z):
    # polyline sections + ruled loft: spline lofts gave wrong volumes and broke every boolean
    pts = resample(off(d))
    vs = [V(x, y, z) for x, y in pts]
    return cq.Wire.makePolygon(vs + [vs[0]])


def _zs(z0, z1, n):
    return [z0 + (z1 - z0) * k / n for k in range(n + 1)]


OZ = sorted(set([round(z, 4) for z in _zs(BACK_Z, BACK_Z + EDGE_RB, 16) + _zs(BACK_Z, BACK_Z + EDGE_R, 8) + [-19.0, Z_SPLIT, -14.5, -10.5, -7.0]
                 + _zs(FRONT_Z - FRONT_R, FRONT_Z, 12)]))


def _edge_f(z):
    return 0.0


def outer_sections(extra=0.0, rb=EDGE_RB):
    return [(z, crown(z, rb) + _edge_f(z) + extra) for z in OZ]


def flute_tool(z0, z1, depth=0.4):
    """grooves = thin skin under the outer surface, kept only inside the flute slabs"""
    secs = [(z, d) for z, d in outer_sections() if z0 - 2.5 <= z <= z1 + 2.5]
    o = cq.Solid.makeLoft([_wire(d - 0.3, z) for z, d in secs], ruled=True)
    i = cq.Solid.makeLoft([_wire(d + depth, z) for z, d in secs], ruled=True)
    skin = o.cut(i)
    slabs = grip_flutes(None, z0, z1)
    return skin.intersect(cq.Compound.makeCompound(slabs))


def body_solids(rb=EDGE_RB):
    outer = cq.Solid.makeLoft([_wire(d, z) for z, d in outer_sections(rb=rb)], ruled=True)
    iz = sorted(set([round(z, 4) for z in _zs(BACK_IN, BACK_Z + rb, 12) + _zs(BACK_IN, BACK_Z + EDGE_R, 6) + [-19.0, Z_SPLIT, -14.5, -10.5, -7.0]
                     + _zs(FRONT_Z - FRONT_R, FRONT_IN, 8)]))
    inner = cq.Solid.makeLoft([_wire(inner_inset(z, rb), z) for z in iz], ruled=True)
    return outer, inner


def lobe_parts(o13, i13, o5, o13p):
    """rev J2 grip lobes (|x| > SPINE_W/2): the back shell is built on the R5 body; these turn its lobes into the R13 palm
    round. Returns (trim: R5 material outside the R13 skin, wall: the R13 wall, caps: 2 mm end walls at x = +/-hw that
    close the step where the R5 centre strip stands proud). All booleans are local to the lobes."""
    hw, big = SPINE_W / 2, 200.0
    z0, z1 = BACK_Z - 2.0, Z_SPLIT - 0.01
    trim, wall, caps = [], [], []
    for sx in (-1, 1):
        lobe = s_boxz(-big, -hw, -big, 50.0, z0, z1) if sx < 0 else s_boxz(hw, big, -big, 50.0, z0, z1)
        slab = s_boxz(-hw, -hw + WALL, -big, 50.0, z0, z1) if sx < 0 else s_boxz(hw - WALL, hw, -big, 50.0, z0, z1)
        trim.append(o5.intersect(lobe).cut(o13p.intersect(lobe)))      # o13p: 0.05 mm proud, so no coincident faces
        lobe_w = s_boxz(-big, -hw, -big, 50.0, z0, BACK_Z + EDGE_RB) if sx < 0 else s_boxz(hw, big, -big, 50.0, z0, BACK_Z + EDGE_RB)
        wall.append(o13.intersect(lobe_w).cut(i13.intersect(lobe_w)))  # only where R13 differs from R5
        caps.append(o5.intersect(slab).cut(i13.intersect(slab)))
    return trim, wall, caps


def _step(name, shape, op, tool):
    v0 = shape.Volume()
    r = shape.cut(tool) if op == "cut" else shape.fuse(tool)
    v1 = r.Volume()
    print(f"  lobe {name}: {v0 / 1000:.2f} -> {v1 / 1000:.2f} cm3", flush=True)
    if (op == "cut" and v1 < v0 - tool.Volume() - 50) or (op == "fuse" and v1 < v0 - 1.0) or not r.isValid():
        FAILED.append("lobe " + name)
        return shape
    return r


def grip_flutes(outer_secs_fn, z0, z1):
    """Reeded grip on the lower side lobes: 0.7 wide x 0.4 deep flutes running along Z (releases in the Z pull)."""
    ring = sg.Polygon(off(0.0)).exterior
    L_ = ring.length
    slabs = []
    excl = [sg.Point(x, y) for x, y in SNAPS]
    s = 0.0
    while s < L_:
        pt = ring.interpolate(s); x, y = pt.x, pt.y
        ok = (y < -40.0) and (abs(x) > 27.0) and all(pt.distance(e) > 6.5 for e in excl)
        if ok:
            p, t, n = perim_frame(x, y, 0.0)
            a = math.degrees(math.atan2(t[1], t[0]))
            b = cq.Solid.makeBox(0.7, 6.0, z1 - z0, V(-0.35, -3.0, z0)).rotate(V(0, 0, 0), V(0, 0, 1), a).translate(V(x, y, 0))
            slabs.append(b)
        s += 1.5
    return slabs


def side_grip_tool():
    """rev J2 side grips: SIDE_GRIP grooves = a thin skin under the outer surface, kept only inside one slab per groove.
    Each slab runs from below the back face to z_top, so a groove opens out through the back edge round."""
    g = SIDE_GRIP
    z0, z1 = BACK_Z - 1.0, g["z_top"]
    secs = [(z, d) for z, d in outer_sections() if z <= z1 + 2.5]
    o = cq.Solid.makeLoft([_wire(d - 0.3, z) for z, d in secs], ruled=True)
    i = cq.Solid.makeLoft([_wire(d + g["depth"], z) for z, d in secs], ruled=True)
    slabs = []
    for sx in (-1, 1):
        for y in g["ys"]:
            p, t, n = perim_frame(sx * 78.0, y, 0.0)
            a = math.degrees(math.atan2(t[1], t[0]))
            w = g["width"]
            Lz = z1 - z0 + 6.0                                 # slanted (concept side view): tilt about the wall normal
            slab = cq.Solid.makeBox(w, 8.0, Lz, V(-w / 2, -4.0, -Lz / 2)).rotate(V(0, 0, 0), V(0, 1, 0), sx * g.get("slant", 0.0))
            slabs.append(slab.translate(V(0, 0, (z0 + z1) / 2)).rotate(V(0, 0, 0), V(0, 0, 1), a)
                         .translate(V(float(p[0]), float(p[1]), 0)))
    sl = cq.Compound.makeCompound(slabs)
    return o.intersect(sl).cut(i.intersect(sl))            # slabs first: hollowing the whole body peaked at 5.7 GB


def halfspace(above):
    big = 400
    z0 = Z_SPLIT if above else Z_SPLIT - 60
    return cq.Solid.makeBox(big, big, 60, V(-big / 2, -big + 60, z0))


def ring_prism(d_out, d_in, z0, z1):
    return s_poly(sg.Polygon(resample(off(d_out))).difference(sg.Polygon(resample(off(d_in)))), z0, z1)


# ------------------------------------------------------------------ shared split-line openings (cut from both shells)
PORTS = [(UD_X, "top", 9.6, 3.8, UT_Z, 1.6, "rrect"),                       # top USB-C (data + charge)
         (UC_X, "bottom", 9.6, 3.8, UC_Z, 1.6, "rrect"),                    # bottom charge-only USB-C
         (SD_X, "bottom", 12.6, 2.0, SD_Z, 0.6, "rrect"),                   # microSD card slot
         (JACK_X, "bottom", JACK_D, JACK_D, JACK_Z, 0.0, "circle")]         # 3.5 mm trainer jack


def split_openings():
    return []


# ------------------------------------------------------------------ snaps
def snap_frames():
    return [frame_at(x, y, WALL) for x, y in SNAPS]


def snap_window(p, t):
    return s_local_box(p, t, -3.7, 3.7, -1.0, 0.6, -13.9, -11.4)


def snap_hook(p, t):
    base = s_local_box(p, t, -3.6, 3.6, -0.6, 3.4, Z_SPLIT - LAP_H - 3.9, Z_SPLIT - LAP_H - 0.25)
    arm = s_local_box(p, t, -2.4, 2.4, 0.15, 1.55, Z_SPLIT - LAP_H - 0.3, -11.4)          # 4.8 wide: clears curved corner walls
    lip = cq.Workplane("YZ").polyline([(0.15, -13.3), (-0.75, -13.3), (-0.75, -12.7), (0.15, -11.5)]).close().extrude(2.4, both=True).val()
    return [base, arm, place(lip, p, t)]


def xz_prism(poly, y0, y1):
    """extrude a shapely polygon given in (X, Z) along +Y from y0 to y1"""
    flipped = sg.Polygon([(px, -pz) for px, pz in poly.exterior.coords])
    return s_poly(flipped, y0, y1).rotate(V(0, 0, 0), V(1, 0, 0), -90)


def uv_prism(poly_uw, v0, v1):
    """prism in a control's local frame: (u, w) outline (w = Z - Z_SPLIT), extruded along local v (inward) v0..v1"""
    pts = [(u, Z_SPLIT + w) for u, w in ring_pts(poly_uw)]
    return cq.Workplane("XZ", origin=(0, v1, 0)).polyline(pts).close().extrude(v1 - v0).val()     # XZ normal is -Y


def uv_box(u0, u1, v0, v1, w0, w1):
    return s_boxz(u0, u1, v0, v1, Z_SPLIT + w0, Z_SPLIT + w1)


BTN_POLY = sg.Polygon(BTN_HEX)
SL_CAP_POLY = sg.box(-SL_CAP[0] / 2, -SL_CAP[1] / 2, SL_CAP[0] / 2, SL_CAP[1] / 2).buffer(-1.0, join_style=2).buffer(1.0, join_style=3, mitre_limit=1.0)


def placeb(shape, p, t):
    """place a push/latch button feature (centred BTN_W0 below the split)"""
    return place(shape, p, t).translate(V(0, 0, BTN_W0))


def ctrl_kind(nm):
    return [k for n, s, u, k in TOP_CTRL if n == nm][0]


def ctrl_cuts(nm):
    """opening through the ramp wall; straddles the split so each shell gets a notch open to the parting line"""
    p, t, n = CTRL_FR[nm]
    k = ctrl_kind(nm)
    if k == "toggle":                      # M5 bushing hole + a flat spot-face for the nut on the outside
        T = TOGGLE; wc = T["zc"] - Z_SPLIT
        hole = uv_box(-T["bush_d"] / 2 - 0.2, T["bush_d"] / 2 + 0.2, -4.0, 3.4, wc - T["bush_d"] / 2 - 0.2, wc + T["bush_d"] / 2 + 0.2)
        hole = place(hole, p, t)
        face = place(uv_box(-T["nut"] / 2 - 1.0, T["nut"] / 2 + 1.0, -6.0, 0.35, wc - T["nut"] / 2 - 1.0, wc + T["nut"] / 2 + 1.0), p, t)
        return [hole, face]
    if k == "roller":                      # slot for the wheel rim: the wheel's own cylinder + running clearance
        R_ = ROLLER; c = roller_centre(); cl = R_["slot_cl"]
        slot = s_cylz(c[0], c[1], R_["zc"] - R_["t"] / 2 - cl, R_["zc"] + R_["t"] / 2 + cl, R_["d"] / 2 + cl)
        vc = R_["d"] / 2 - R_["protrude"]; bw, bh, bt = R_["body"]
        pocket = uv_box(-bw / 2 - 0.4, bw / 2 + 0.4, R_["wall_min"], vc + bh / 2,
                        PCB_Z_FRONT - 0.2 - Z_SPLIT, PCB_Z_FRONT + bt + 0.3 - Z_SPLIT)      # wall thinned behind the body
        return [slot, place(pocket, p, t)]
    if k == "slide":
        hole = uv_prism(rr_poly(0, 0, 2 * SL_SLOT[0], 2 * SL_SLOT[1], 1.0), -4.0, SL_FL[0] + 0.15)
    else:
        hole = uv_prism(BTN_POLY.buffer(0.2, join_style=1), -4.0, BTN_FL[0] + 0.15)
        return [placeb(hole, p, t)]
    return [place(hole, p, t)]


def ctrl_solid(nm):
    """cage material for one control (before its voids are cut; all voids are cut after every cage is fused,
    so neighbouring cages share walls instead of poking into each other's wells)"""
    p, t, n = CTRL_FR[nm]
    k = ctrl_kind(nm)
    if k == "toggle":                      # nut boss: thickens the wall round the bushing to a flat 'wall' (+ nut seat)
        T = TOGGLE; wc = T["zc"] - Z_SPLIT; r = T["nut"] / 2 + 1.2
        return place(uv_box(-r, r, 0.5, 3.0, wc - r, wc + r), p, t)
    if k == "roller":
        return None
    if k == "slide":
        cu, cw, cv = SL_CHAN
        fu, fv, fw = SL_FRAME
        v_bot = SL_VFT + fv + 0.1
        seat = uv_box(-cu - 1.0, cu + 1.0, 1.0, cv, -cw - 1.0, cw + 1.0)                  # flat seat for the flange
        tube = uv_box(-fu / 2 - 1.2, fu / 2 + 1.2, cv - 0.01, v_bot + 1.0, -fw / 2 - 1.2, fw / 2 + 1.2)
        sol = seat.fuse(tube)
    else:
        hu, hw, vf = BTN_WELL
        h = BTN_SW / 2 + 0.15
        vb1 = BTN_VPT + BTN_PL + BTN_BODY + 1.2 + 0.1
        ring = uv_box(-hu - 1.0, hu + 1.0, 1.0, vf + 0.5, -hw - 1.0, hw + 1.0)
        tube = uv_box(-h - 1.2, h + 1.2, vf, vb1 + 1.0, -h - 1.2, h + 1.2)
        sol = ring.fuse(tube)
        return placeb(sol.clean(), p, t)
    return place(sol.clean(), p, t)


def ctrl_void(nm):
    p, t, n = CTRL_FR[nm]
    if ctrl_kind(nm) in ("toggle", "roller"):
        return []
    if ctrl_kind(nm) == "slide":
        cu, cw, cv = SL_CHAN
        fu, fv, fw = SL_FRAME
        v_bot = SL_VFT + fv + 0.1
        vs = [uv_box(-cu, cu, SL_FL[0], cv, -cw, cw),                                       # flange channel
              uv_box(-fu / 2 - 0.2, fu / 2 + 0.2, cv - 0.5, v_bot, -fw / 2 - 0.2, fw / 2 + 0.2),   # frame pocket
              uv_box(-1.3, 1.3, v_bot - 0.1, v_bot + 1.2, -4.3, 4.3)]                       # pins + wires (tabs snipped)
    else:
        hu, hw, vf = BTN_WELL
        h = BTN_SW / 2 + 0.15
        vb0 = BTN_VPT + BTN_PL
        vb1 = vb0 + BTN_BODY + 1.2 + 0.1
        vs = [uv_box(-hu, hu, BTN_FL[0], vf, -hw, hw),                                       # flange well (flat seat on top)
              uv_box(-1.7, 1.7, vf - 0.1, vb0 + 0.1, -1.7, 1.7),                             # plunger through the floor
              uv_box(-h, h, vb0, vb1, -h, h),                                                 # body + bent pins
              uv_box(-2.0, 2.0, vb1 - 0.1, vb1 + 1.2, -1.4, 1.4)]                            # wire exit
        return [placeb(v, p, t) for v in vs]
    return [place(v, p, t) for v in vs]


def pot_scoop(x, y):
    """J3 pot scoop: a round recess round the pot and a V-ramp from its floor up and out through the top edge
    (loft from the recess circle to a wide slot beyond the top edge; side walls ~45 deg, straight pull, prints face-down)"""
    S_ = POT_SCOOP
    rec = s_cylz(x, y, -S_["depth"], 1.0, S_["r"])
    ty = max(c[1] for c in sg.LineString([(x, 10.0), (x, -40.0)]).intersection(OUTLINE).coords)
    n_ = 48
    hw, y1 = S_["top_w"] / 2, ty + 2.0
    slot = sg.box(x - hw, y1, x + hw, y1 + 3.0)
    circ = sg.Point(x, y).buffer(S_["r"], resolution=64)
    def ring_pts(poly):                     # n_ points by angle about the pot centre: same order on both rings
        out = []
        for k in range(n_):
            a_ = 2 * math.pi * k / n_
            ray = sg.LineString([(x, y), (x + 200 * math.cos(a_), y + 200 * math.sin(a_))])
            hit = ray.intersection(poly.exterior)
            pts_ = list(getattr(hit, "geoms", [hit]))
            q = max(pts_, key=lambda g: g.distance(sg.Point(x, y)))
            out.append((q.x, q.y))
        return out
    slot_c = sg.Polygon([(x - hw, y1), (x + hw, y1), (x + hw, y1 + 3.0), (x - hw, y1 + 3.0)]).union(sg.Point(x, y).buffer(0.5))
    slot_c = slot_c.convex_hull                  # star-shaped about the pot centre
    p0 = ring_pts(circ); p1 = ring_pts(slot_c)
    w0 = cq.Wire.makePolygon([V(px, py, -S_["depth"]) for px, py in p0] + [V(p0[0][0], p0[0][1], -S_["depth"])])
    w1 = cq.Wire.makePolygon([V(px, py, S_["rise"]) for px, py in p1] + [V(p1[0][0], p1[0][1], S_["rise"])])
    try:
        ramp = cq.Solid.makeLoft([w0, w1], ruled=True)
        if not ramp.isValid():
            return [rec]
    except Exception:
        return [rec]
    return [rec, ramp]


def antenna_block():
    """J3 tapered antenna block on the back at the top centre: loft of rounded rectangles from the back face to its top,
    narrowing with a smooth S-blend (soft foot fillet + rounded top edge); clipped to the outline so it stays flush with
    the top edge. Houses the antenna hinge lugs."""
    A = ANT_BLOCK
    secs = []
    for k in range(7):
        tt = k / 6.0
        sm = tt * tt * (3 - 2 * tt)
        w = A["w"] - (A["w"] - A["w_top"]) * sm
        inset = (A["w"] - w) / 2
        z = BACK_Z + 0.6 - (BACK_Z + 0.6 - A["z"]) * tt
        poly = sg.box(-w / 2, A["y_low"] + inset, w / 2, 6.0).buffer(-A["r"]).buffer(A["r"], resolution=12)
        pts = resample(poly, 96)
        secs.append(cq.Wire.makePolygon([V(px, py, z) for px, py in pts] + [V(pts[0][0], pts[0][1], z)]))
    blk = cq.Solid.makeLoft(secs, ruled=True)
    # keep-body: flush with the top wall (1.0 in from the outline) and an R4 round along the block's back-top edge
    r4, zs_ = 4.0, []
    for k in range(10):
        z = A["z"] + r4 * (1 - math.cos(math.radians(90 * k / 9)))       # dense near the back face of the block
        zs_.append(z)
    zs_ += [BACK_Z + 0.5, BACK_Z + 2.0]
    def d_(z):
        dz = z - A["z"]
        return 1.0 + (r4 - math.sqrt(max(0.0, r4 * r4 - (r4 - dz) ** 2)) if dz < r4 else 0.0)
    keep = cq.Solid.makeLoft([_wire(d_(z), z) for z in sorted(zs_)], ruled=True)
    return blk.intersect(keep)


# ------------------------------------------------------------------ FRONT SHELL
def key_feature(x, y, r, adds, cuts, zi):
    """round printed cap through the face: guide ring round the cap flange, hole through the face, room for the tact"""
    adds.append(s_poly(sg.Point(x, y).buffer(r + 2.6, resolution=32).difference(sg.Point(x, y).buffer(r + 1.6, resolution=32)), TACT_TOP + 1.2, zi))
    cuts.append(s_cylz(x, y, FRONT_IN - 0.5, 1.0, r + 0.2))
    cuts.append(s_cylz(x, y, TACT_TOP + 0.6, FRONT_IN, r + 1.45))          # flange well (also trims a neighbour's ring)


def front_shell(outer, inner):
    shell = outer.cut(inner)
    front = shell.intersect(halfspace(True))
    adds, cuts = [], []
    zi = FRONT_IN + 0.5                      # start of inner features (overlaps the face)

    # lap-joint tongue
    adds.append(ring_prism(LAP_IN, WALL, Z_SPLIT - LAP_H, Z_SPLIT + 0.05))

    # OLED frame (sides, top, bottom; FPC / header gap at the bottom)
    fw, fh = O_W + 0.6, O_H + 0.6
    frame = rr_poly(OX, OY, fw + 2.0, fh + 2.0, 1.5).difference(rr_poly(OX, OY, fw, fh, 0.5))
    frame = frame.difference(sg.box(-12.0, OY - fh / 2 - 5, 12.0, OY - fh / 2 + 0.5))
    adds.append(s_poly(frame, O_Z0 - 3.0, zi))

    # gimbal bosses (8) with drafted cones
    for s_ in (-1, 1):
        for hx, hy in G_HOLES:
            x, y = s_ * GX + hx, GY + hy
            adds.append(s_conez(x, y, G_FL, zi, 2.3, 2.6))
            cuts.append(s_cylz(x, y, G_FL - 0.1, G_FL + 3.0, 0.9))

    # main-board bosses (case screws land here) and locating pins
    for x, y in CASE_SCREWS:
        adds.append(s_conez(x, y, PCB_Z_FRONT, zi, 3.0, 3.3))
        cuts.append(s_cylz(x, y, PCB_Z_FRONT - 0.1, PCB_Z_FRONT + (4.2 if PRINT_INSERTS else 6.0), 1.6 if PRINT_INSERTS else 0.9))
    for x, y in PCB_PINS:
        adds.append(s_conez(x, y, PCB_Z_FRONT, zi, 2.0, 2.2))
        adds.append(s_conez(x, y, PCB_Z_BACK - 0.6, PCB_Z_FRONT + 0.01, 0.85, 0.95))

    # face keys (4 menu keys, UP / ENTER / DOWN) and the power button
    for kid, lab, x, y in KEYS:
        key_feature(x, y, KEY_R.get(kid, KEY_CAP_R), adds, cuts, zi)
    key_feature(PWR[0], PWR[1], PWR_CAP_R, adds, cuts, zi)
    # indicator light pipes beside the power button
    for lid, nm, x in LEDS:
        adds.append(s_poly(sg.Point(x, PWR[1]).buffer(LED_PIPE_R + 1.2, resolution=24).difference(sg.Point(x, PWR[1]).buffer(LED_PIPE_R + 0.1, resolution=24)),
                           PCB_Z_FRONT + 3.1, zi))
        cuts.append(s_cylz(x, PWR[1], FRONT_IN - 1.0, 1.0, LED_PIPE_R + 0.1))
        cuts.append(s_cylz(x, PWR[1], PCB_Z_FRONT + 1.0, PCB_Z_FRONT + 3.1, LED_PIPE_R + 1.1))   # room for the pipe flange
    # trim joysticks: round hole with room for the cap to tilt
    for tid, x, y in TRIM5:
        cuts.append(s_cylz(x, y, FRONT_IN - 1.0, 1.0, T5_HOLE_R))
        cuts.append(s_conez(x, y, -0.6, 0.05, T5_HOLE_R, T5_HOLE_R + 0.6))

    # speaker: retaining ring + grille field (J3: off the face, SPK_ON_FACE = False)
    if SPK_ON_FACE:
      adds.append(s_poly(sg.Point(*SPK).buffer(SPK_D / 2 + 1.2, resolution=24).difference(sg.Point(*SPK).buffer(SPK_D / 2 + 0.2, resolution=24)),
                       FRONT_IN - 0.3 - SPK_T - 0.2, zi))
      gw, gh, gd, gp = GRILLE
      field = rr_poly(SPK[0], SPK[1], gw, gh, gh / 2)
      for i in range(-12, 13):
          for j in range(-6, 7):
              hx, hy = SPK[0] + i * gp + (gp / 2 if j % 2 else 0.0), SPK[1] + j * gp * 0.866
              if field.buffer(-gd / 2).contains(sg.Point(hx, hy)):
                  cuts.append(s_cylz(hx, hy, FRONT_IN - 0.1, 1.0, gd / 2))

    # display window + lens recess
    cuts.append(s_rrect(OX, OY, WIN_W, WIN_H, 1.0, FRONT_IN - 0.5, 1.0))
    cuts.append(s_rrect(OX, OY, LENS_W + 0.3, LENS_H + 0.3, 1.5, -LENS_T - 0.05, 1.0))

    # gimbal openings with a lead-in chamfer, decorative bezel ring, pot holes
    for s_ in (-1, 1):
        cuts.append(s_cylz(s_ * GX, GY, FRONT_IN - 1.0, 1.0, G_OPEN_D / 2))
        cuts.append(s_conez(s_ * GX, GY, -0.8, 0.05, G_OPEN_D / 2, G_OPEN_D / 2 + 0.85))
        for k_ in range(3):                                # J3: peg holes for the clip-in raised bezel ring
            a_ = math.radians(90 + 120 * k_)
            cuts.append(s_cylz(s_ * GX + BEZEL["peg_r"] * math.cos(a_), GY + BEZEL["peg_r"] * math.sin(a_), -BEZEL["peg_h"] - 0.3, 1.0, BEZEL["peg_d"] / 2 + 0.1))
    for gp_ in grip_line_polys():                         # styling grip lines on the lower lobes
        cuts.append(s_poly(gp_, -GRIP_LINE["depth"], 1.0))
    for x, y in POTS:
        cuts.append(s_cylz(x, y, FRONT_IN - 1.0, 1.0, 3.5))
        cuts.append(s_conez(x, y, -0.5, 0.05, 3.5, 4.05))
        cuts += pot_scoop(x, y)

    # top edge: switches in caged pockets (straddling the split); board-mounted ports open to the split
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)
        cs_ = ctrl_solid(nm)
        if cs_ is not None:
            adds.append(cs_.intersect(halfspace(True)))
    for args in PORTS:
        fc, _ = port_cut(*args); cuts += fc

    # snap catch windows (formed by lifters in the tool)
    for p, t, n in snap_frames():
        cuts.append(snap_window(p, t))

    front = fuse_all(front, adds)
    front = clip(front, outer)
    front = cut_all(front, cuts)
    return front


# ------------------------------------------------------------------ BACK SHELL
def back_shell(outer, inner):
    o13, i13 = outer, inner                     # rev J2: R13 palm round on the grip lobes ...
    outer, inner = body_solids(EDGE_R)          # ... the shell is built on the R5 body and the lobes reshaped at the end
    shell = outer.cut(inner)
    back = shell.intersect(halfspace(False))
    adds, cuts, late_cuts = [], [], []
    zf = BACK_IN - 0.5                      # start of floor features (overlaps the floor)

    # lap-joint groove (inner half of the wall removed for 1.6 mm)
    cuts.append(ring_prism(LAP_IN - LAP_CL, WALL + 0.1, Z_SPLIT - LAP_H - 0.1, Z_SPLIT + 0.1))

    # 2 x 18650 bay behind the board: side walls, end walls with contact slots, door opening + recess + thumb notch
    hwo, yt, yb = DOOR_OPEN
    wall_top = PCB_Z_BACK - 0.6
    for sx in (-1, 1):
        xa, xb = sorted((sx * (hwo + 0.2), sx * (hwo + 1.4)))
        adds.append(s_boxz(xa, xb, BAY_Y1 - 1.6, BAY_Y0 + 1.6, zf, CELL_Z))
    for ya, yb_ in ((BAY_Y0, BAY_Y0 + 1.6), (BAY_Y1 - 1.6, BAY_Y1)):
        adds.append(s_boxz(-hwo - 1.4, hwo + 1.4, ya, yb_, zf, wall_top))
    for sx in (-1, 1):                              # contact slots (0.9 wide, open toward the board side for assembly)
        for yc in (BAY_Y0 + 0.8, BAY_Y1 - 0.8):
            cuts.append(s_boxz(sx * BAY_X - 7.5, sx * BAY_X + 7.5, yc - 0.45, yc + 0.45, CELL_Z - 7.5, wall_top + 0.5))
    hwr, ytr, ybr, dr = DOOR_RECESS
    late_cuts.append(s_rrect(0, (yt + yb) / 2, 2 * hwo, yt - yb, 2.0, BACK_Z - 1.0, BACK_IN + 0.3))
    late_cuts.append(s_rrect(0, (ytr + ybr) / 2, 2 * hwr, ytr - ybr, 3.0, BACK_Z - 1.0, BACK_Z + dr))
    late_cuts.append(s_rrect(0, ybr + 0.6, 12.0, 2.4, 1.0, BACK_Z - 1.0, BACK_Z + dr + 0.6))           # thumb notch

    # case screws: bosses from the back floor to the board back, counterbored from outside
    for x, y in CASE_SCREWS:
        adds.append(s_conez(x, y, zf, PCB_Z_BACK, 3.3, 3.0))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, PCB_Z_BACK + 0.1, 1.15))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, BACK_Z + 2.2, 2.15))


    # tongues that fill the front-shell port slots up to each opening
    for args in PORTS:
        _, ba = port_cut(*args); adds += ba

    # folding antenna: clearance pocket for the knuckle and the coax hole into the case (lugs added after the clip)
    px_, py_, pz_ = ANT_PIV
    late_cuts.append(cq.Solid.makeCylinder(ANT_KN_R + 0.4, ANT_KN_L + 0.6, V(-ANT_KN_L / 2 - 0.3, py_, pz_), V(1, 0, 0)))
    late_cuts.append(s_cylz(ANT_KN_L / 2 - 1.5, py_ - 2.6, pz_ - 1.0, BACK_IN + 1.0, 1.4))        # coax, through the block

    # lower halves of the top-control cages and openings
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)
        cs_ = ctrl_solid(nm)
        if cs_ is not None:
            adds.append(cs_.intersect(halfspace(False)))

    # snap hooks
    for p, t, n in snap_frames():
        adds += snap_hook(p, t)

    # side grip grooves on the lower lobes
    late_cuts.append(side_grip_tool())

    back = fuse_all(back, adds)
    back = clip(back, outer)
    back = back.fuse(antenna_block()).fuse(antenna_lugs()).clean()
    o13p = cq.Solid.makeLoft([_wire(d, z) for z, d in outer_sections(extra=-0.05)], ruled=True)
    trim, wall, caps = lobe_parts(o13, i13, outer, o13p)
    for k, t_ in enumerate(trim):
        back = _step(f"trim{k}", back, "cut", t_)
    for k, w_ in enumerate(wall + caps):
        back = _step(f"add{k}", back, "fuse", w_)
    back = back.clean()
    back = cut_all(back, cuts + late_cuts)
    return back


def antenna_lugs():
    """two lugs behind the top of the back; the paddle's axle stubs snap into slots open toward the back (Z pull)"""
    px_, py_, pz_ = ANT_PIV
    lugs = []
    for sx in (-1, 1):
        x0 = ANT_KN_L / 2 + 0.25
        xa, xb = sorted((sx * x0, sx * (x0 + ANT_LUG_T)))
        lug = s_boxz(xa, xb, py_ - 5.0, py_ + 3.2, pz_ - 3.0, BACK_Z + 1.6)
        lug = lug.fuse(cq.Solid.makeCylinder(3.0, ANT_LUG_T, V(xa, py_, pz_), V(1, 0, 0))).clean()
        lug = lug.cut(cq.Solid.makeCylinder(1.6, ANT_LUG_T + 2, V(xa - 1, py_, pz_), V(1, 0, 0)))          # axle seat
        lug = lug.cut(s_boxz(xa - 1, xb + 1, py_ - 1.35, py_ + 1.35, pz_ - 5.0, pz_))                       # snap-in slot (open to -Z)
        lugs.append(lug)
    return fuse_all(lugs[0], lugs[1:])


# ------------------------------------------------------------------ SMALL PARTS
def battery_door():
    """door over the 2 x 18650 bay: plate in the recess, lip, ribs under each cell, two top tabs, latch at the bottom"""
    hwr, ytr, ybr, dr = DOOR_RECESS
    hwo, yt, yb = DOOR_OPEN
    cy = (yt + yb) / 2
    plate = s_rrect(0, (ytr + ybr) / 2, 2 * hwr - 0.4, ytr - ybr - 0.4, 2.8, BACK_Z, BACK_Z + dr)
    lip = s_poly(rr_poly(0, cy, 2 * hwo - 0.5, yt - yb - 0.5, 1.8).difference(rr_poly(0, cy, 2 * hwo - 2.1, yt - yb - 2.1, 1.0)),
                 BACK_Z + dr - 0.01, BACK_IN + 0.8)
    adds = [lip]
    for cx in (-BAY_X, BAY_X):                                  # ribs that carry each cell along its length
        for dx in (-3.2, 3.2):
            top = CELL_Z - math.sqrt(CELL_R ** 2 - dx ** 2) - 0.3
            adds.append(s_boxz(cx + dx - 0.6, cx + dx + 0.6, cy - 30.0, cy + 30.0, BACK_Z + dr - 0.01, top))
    for x in (-12.0, 12.0):                                     # top tabs slide under the back wall at the top of the opening
        adds.append(s_boxz(x - 4.0, x + 4.0, yt - 0.9, yt - 0.3, BACK_Z + dr - 0.01, BACK_IN + 0.85))
        adds.append(s_boxz(x - 4.0, x + 4.0, yt - 0.9, yt + 1.35, BACK_IN + 0.05, BACK_IN + 0.85))
    arm = s_boxz(-4.8, 4.8, yb + 0.35, yb + 1.25, BACK_Z + dr - 0.01, BACK_IN + 1.1)            # latch arm
    hook = s_boxz(-4.8, 4.8, yb - 1.3, yb + 1.25, BACK_IN + 0.15, BACK_IN + 1.05)
    adds += [arm, hook]
    return fuse_all(plate, adds)


def antenna_paddle(angle=0.0):
    """T-shaped antenna case (holds the RadioMaster U.FL T-antenna): knuckle + axle stubs, stem, crossbar head.
    angle 0 = standing up; 180 = folded flat on the back."""
    px_, py_, pz_ = ANT_PIV
    t2 = ANT_T / 2
    kn = cq.Solid.makeCylinder(ANT_KN_R, ANT_KN_L, V(-ANT_KN_L / 2, py_, pz_), V(1, 0, 0))
    stubs = [cq.Solid.makeCylinder(1.45, ANT_LUG_T + 0.6, V(sx * ANT_KN_L / 2 - (ANT_LUG_T + 0.6 if sx < 0 else 0), py_, pz_), V(1, 0, 0)) for sx in (-1, 1)]
    stem = s_boxz(-ANT_STEM_W / 2, ANT_STEM_W / 2, py_, py_ + ANT_KN_R + ANT_STEM, pz_ - t2, pz_ + t2)
    hw, hh = ANT_HEAD
    y0 = py_ + ANT_KN_R + ANT_STEM
    head = s_rrect(0, y0 + hh / 2 - 1.0, hw, hh, hh / 2 - 0.5, pz_ - t2, pz_ + t2)
    pad = fuse_all(kn, stubs + [stem, head])
    chan = s_boxz(-1.3, 1.3, py_ - 1.0, y0 + 3.0, pz_ - 1.3, pz_ + 1.3).fuse(s_boxz(-hw / 2 + 3.0, hw / 2 - 3.0, y0 + 2.2, y0 + 5.0, pz_ - 1.3, pz_ + 1.3))
    pad = pad.cut(chan)
    for k in range(5):                                          # grip ribs on the stem
        yy = py_ + ANT_KN_R + 6.0 + 3.0 * k
        pad = pad.cut(s_boxz(-ANT_STEM_W / 2 - 1, ANT_STEM_W / 2 + 1, yy - 0.4, yy + 0.4, pz_ - t2 - 1, pz_ - t2 + 0.3))
    if angle:
        pad = pad.rotate(V(0, py_, pz_), V(1, py_, pz_), -angle)                          # folds BACKWARD (away from the face)
    return pad


def round_cap(x, y, r, mark=None):
    """printed face-key cap: domed top 0.8 proud, flange under the face, stem onto the 6x6 tact; optional raised arrow"""
    top = s_cylz(x, y, FRONT_IN - 0.1, 0.8, r)
    try:
        top = cq.Workplane().add(top).faces(">Z").edges().fillet(0.7).val()
    except Exception:
        pass
    flange = s_cylz(x, y, FRONT_IN - 0.8, FRONT_IN - 0.03, r + 1.2)
    stem = s_cylz(x, y, TACT_TOP, FRONT_IN - 0.79, 1.5)
    parts_ = [flange, stem]
    if mark in ("up", "down"):
        k = 1 if mark == "up" else -1
        tri = sg.Polygon([(x - 1.6, y - k * 0.9), (x + 1.6, y - k * 0.9), (x, y + k * 1.5)])
        parts_.append(s_poly(tri, 0.6, 1.05))
    return fuse_all(top, parts_)


def trim_stick_cap(x, y):
    """thumb cap pressed onto the 5-way joystick's stick (stick tip 9 above the board), 1.2 mm proud of the face"""
    cap = s_cylz(x, y, PCB_Z_FRONT + T5_H - 2.4, 1.2, T5_CAP_R)
    try:
        cap = cq.Workplane().add(cap).faces(">Z").edges().fillet(1.0).val()
    except Exception:
        pass
    for k in range(8):                                          # grip dimples round the rim
        a_ = 2 * math.pi * k / 8
        cap = cap.cut(s_cylz(x + 2.0 * math.cos(a_), y + 2.0 * math.sin(a_), 0.95, 2.0, 0.45))
    return cap.cut(s_cylz(x, y, PCB_Z_FRONT + T5_H - 2.5, PCB_Z_FRONT + T5_H + 0.2, 1.3))      # socket for the stick


def led_pipe(x, y):
    """3.2 mm clear light pipe: sits 0.8 above its LED, flange retained under the face, flush with the face"""
    rod = s_cylz(x, y, PCB_Z_FRONT + 1.6, -0.05, LED_PIPE_R - 0.05)
    flange = s_cylz(x, y, PCB_Z_FRONT + 2.1, PCB_Z_FRONT + 2.9, LED_PIPE_R + 0.9)
    return fuse_all(rod, [flange])


def btn_cap(nm):
    """big hex cap (10.5 x 15) on the ramp, straddling the split; flange trapped on a flat seat, short stem onto the plunger"""
    p, t, n = CTRL_FR[nm]
    body = uv_prism(BTN_POLY, -BTN_PROUD, BTN_FL[0] + 0.01)
    try:
        body = cq.Workplane().add(body).faces("<Y").edges().chamfer(0.5).val()
    except Exception:
        pass
    flange = uv_prism(BTN_POLY.buffer(BTN_FLANGE_GROW, join_style=1), BTN_FL[0], BTN_FL[1])
    stem = uv_box(-1.3, 1.3, BTN_FL[1] - 0.01, BTN_VPT, -1.3, 1.3)
    return placeb(fuse_all(body, [flange, stem]), p, t)


def slide_cap(nm, shift=0.0):
    """slider cap (slides front <-> back): grip ribs across the motion, flange riding on the seat and the frame, knob socket"""
    p, t, n = CTRL_FR[nm]
    body = uv_prism(SL_CAP_POLY, -SL_PROUD + 0.5, SL_FL[0] + 0.01)
    ribs = [uv_box(-SL_CAP[0] / 2 + 1.0, SL_CAP[0] / 2 - 1.0, -SL_PROUD, -SL_PROUD + 0.51, wc - 0.45, wc + 0.45) for wc in (-2.0, 0.0, 2.0)]
    fu, fw = SL_FL_HALF
    flange = uv_prism(rr_poly(0, 0, 2 * fu, 2 * fw, 1.0), SL_FL[0], SL_FL[1])
    cap = fuse_all(body, ribs + [flange])
    kx, kh, kz = SL_KNOB
    sock = uv_box(-kx / 2 - 0.25, kx / 2 + 0.25, SL_VFT - kh - 0.15, SL_FL[1] + 0.1, -kz / 2 - 0.15, kz / 2 + 0.15)
    cap = cap.cut(sock)
    return place(cap.translate(V(0, 0, shift)), p, t)


def bezel_ring(x, y):
    """J3 raised gimbal bezel ring (separate printed part, accent colour): sits on the face, 3 pegs into the face holes"""
    B = BEZEL
    ring = s_poly(sg.Point(x, y).buffer(B["ro"], resolution=96).difference(sg.Point(x, y).buffer(B["ri"], resolution=96)), 0.0, B["h"])
    try:
        ring = cq.Workplane().add(ring).faces(">Z").edges().chamfer(0.6).val()
    except Exception:
        pass
    pegs = [s_cylz(x + B["peg_r"] * math.cos(math.radians(90 + 120 * k)), y + B["peg_r"] * math.sin(math.radians(90 + 120 * k)),
                   -B["peg_h"], 0.05, B["peg_d"] / 2 - 0.1) for k in range(3)]
    return fuse_all(ring, pegs)


def power_cap():
    """8 mm power cap, 0.4 mm below the face so it is not pressed by accident"""
    top = s_cylz(PWR[0], PWR[1], FRONT_IN, -0.4, PWR_CAP_R)
    flange = s_cylz(PWR[0], PWR[1], FRONT_IN - 0.8, FRONT_IN + 0.01, PWR_CAP_R + 1.2)
    stem = s_cylz(PWR[0], PWR[1], PWR_TACT_TOP, FRONT_IN - 0.79, 1.5)
    cap = fuse_all(top, [flange, stem])
    try:
        cap = cq.Workplane().add(cap).faces(">Z").edges().fillet(0.6).val()
    except Exception:
        pass
    return cap


def lens():
    return s_rrect(OX, OY, LENS_W, LENS_H, 1.3, -LENS_T, 0.0)
