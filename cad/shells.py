"""Baton TX - mould-ready enclosure (front shell, back shell) and small parts.
Rules: 2.0 mm walls, 1 deg draft on shell walls (toward the split), tapered bosses, every wall opening on the split line,
lap joint at the split, 6 snaps (hooks on the back shell, catch windows in the front shell) + 2 screws in the Nano bay."""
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


OZ = [BACK_Z, BACK_Z + 0.4, BACK_Z + 1.2, -31.0, -29.0, -27.0, -25.0, -23.0, -21.0, -19.0, Z_SPLIT,
      -14.5, -12.5, -10.5, -8.5, -6.5, -4.5, -3.0, -1.2, -0.4, FRONT_Z]


def _edge_f(z):                                     # small round where the crown meets the flat face / back
    e = 0.0
    for zf in (FRONT_Z, BACK_Z):
        d = abs(z - zf)
        if d < 1.3:
            e = max(e, 0.9 * (1 - d / 1.3) ** 2)
    return e


def outer_sections(extra=0.0):
    return [(z, crown(z) + _edge_f(z) + extra) for z in OZ]


def flute_tool(z0, z1, depth=0.4):
    """grooves = thin skin under the outer surface, kept only inside the flute slabs"""
    secs = [(z, d) for z, d in outer_sections() if z0 - 2.5 <= z <= z1 + 2.5]
    o = cq.Solid.makeLoft([_wire(d - 0.3, z) for z, d in secs], ruled=True)
    i = cq.Solid.makeLoft([_wire(d + depth, z) for z, d in secs], ruled=True)
    skin = o.cut(i)
    slabs = grip_flutes(None, z0, z1)
    return skin.intersect(cq.Compound.makeCompound(slabs))


def body_solids():
    def edge_f(z):                                  # small round where the crown meets the flat face / back
        e = 0.0
        for zf in (FRONT_Z, BACK_Z):
            d = abs(z - zf)
            if d < 1.3:
                e = max(e, 0.9 * (1 - d / 1.3) ** 2)
        return e
    outer_secs = outer_sections()
    iz = [BACK_IN, BACK_IN + 0.8, -29.0, -27.0, -25.0, -23.0, -21.0, -19.0, Z_SPLIT,
          -14.5, -12.5, -10.5, -8.5, -6.5, -4.5, FRONT_IN - 0.8, FRONT_IN]
    def fil(z):
        if abs(z - BACK_IN) < 0.01 or abs(z - FRONT_IN) < 0.01: return 0.6
        if abs(z - (BACK_IN + 0.8)) < 0.01 or abs(z - (FRONT_IN - 0.8)) < 0.01: return 0.12
        return 0.0
    inner_secs = [(z, crown(z) + WALL + fil(z)) for z in iz]
    outer = cq.Solid.makeLoft([_wire(d, z) for z, d in outer_secs], ruled=True)
    inner = cq.Solid.makeLoft([_wire(d, z) for z, d in inner_secs], ruled=True)
    return outer, inner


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


def halfspace(above):
    big = 400
    z0 = Z_SPLIT if above else Z_SPLIT - 60
    return cq.Solid.makeBox(big, big, 60, V(-big / 2, -big + 60, z0))


def ring_prism(d_out, d_in, z0, z1):
    return s_poly(sg.Polygon(resample(off(d_out))).difference(sg.Polygon(resample(off(d_in)))), z0, z1)


# ------------------------------------------------------------------ shared split-line openings (cut from both shells)
PORTS = [(JACK_X, "top", JACK_D, JACK_D, JACK_Z, 0.0, "circle"),            # 3.5 mm jack
         (UD_X, "top", 9.6, 3.8, UT_Z, 1.6, "rrect"),                       # top USB-C
         (UC_X, "bottom", 9.6, 3.8, UC_Z, 1.6, "rrect")]                    # bottom (charge) USB-C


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


def ctrl_kind(nm):
    return [k for n, s, u, k in TOP_CTRL if n == nm][0]


def ctrl_cuts(nm):
    """opening through the ramp wall; straddles the split so each shell gets a notch open to the parting line"""
    p, t, n = CTRL_FR[nm]
    if ctrl_kind(nm) == "slide":
        hole = uv_prism(rr_poly(0, 0, 2 * SL_SLOT[0], 2 * SL_SLOT[1], 1.0), -4.0, SL_FL[0] + 0.15)
    else:
        hole = uv_prism(BTN_POLY.buffer(0.2, join_style=1), -4.0, BTN_FL[0] + 0.15)
    return [place(hole, p, t)]


def ctrl_solid(nm):
    """cage material for one control (before its voids are cut; all voids are cut after every cage is fused,
    so neighbouring cages share walls instead of poking into each other's wells)"""
    p, t, n = CTRL_FR[nm]
    if ctrl_kind(nm) == "slide":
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
    return place(sol.clean(), p, t)


def ctrl_void(nm):
    p, t, n = CTRL_FR[nm]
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
    return [place(v, p, t) for v in vs]


# ------------------------------------------------------------------ FRONT SHELL
def front_shell(outer, inner):
    shell = outer.cut(inner)
    front = shell.intersect(halfspace(True))
    adds, cuts = [], []
    zi = FRONT_IN + 0.5                      # start of inner features (overlaps the face)

    # lap-joint tongue
    adds.append(ring_prism(LAP_IN, WALL, Z_SPLIT - LAP_H, Z_SPLIT + 0.05))

    # OLED frame (sides, bottom, and a short top rail clear of the trims)
    fw, fh = O_W + 0.6, O_H + 0.6
    frame = rr_poly(OX, OY, fw + 2.0, fh + 2.0, 1.5).difference(rr_poly(OX, OY, fw, fh, 0.5))
    frame = frame.difference(sg.box(-19.0 - 30, OY + fh / 2 - 0.5, -19.0, OY + fh / 2 + 5))           # gap left of top rail
    frame = frame.difference(sg.box(19.0, OY + fh / 2 - 0.5, 19.0 + 30, OY + fh / 2 + 5))
    frame = frame.difference(sg.box(-12.0, OY - fh / 2 - 5, 12.0, OY - fh / 2 + 0.5))                # FPC gap at the bottom
    adds.append(s_poly(frame, O_Z0 - 3.0, zi))

    # gimbal bosses (8) with drafted cones
    for s in (-1, 1):
        for hx, hy in G_HOLES:
            x, y = s * GX + hx, GY + hy
            adds.append(s_conez(x, y, G_FL, zi, 2.3, 2.6))
            cuts.append(s_cylz(x, y, G_FL - 0.1, G_FL + 3.0, 0.9))

    # main-board bosses (case screws land here) and locating pins
    for x, y in CASE_SCREWS:
        adds.append(s_conez(x, y, PCB_Z_FRONT, zi, 3.0, 3.3))
        if PRINT_INSERTS:
            cuts.append(s_cylz(x, y, PCB_Z_FRONT - 0.1, PCB_Z_FRONT + 4.2, 1.6))
        else:
            cuts.append(s_cylz(x, y, PCB_Z_FRONT - 0.1, PCB_Z_FRONT + 6.0, 0.9))
    for x, y in PCB_PINS:
        adds.append(s_conez(x, y, PCB_Z_FRONT, zi, 2.0, 2.2))
        adds.append(s_conez(x, y, PCB_Z_BACK - 0.6, PCB_Z_FRONT + 0.01, 0.85, 0.95))

    # menu-key comb: a common slot for the cap flanges, then one pocket per tact
    k_top, k_bot = KEY_Y[0] + KEY_PITCH / 2, KEY_Y[-1] - KEY_PITCH / 2
    adds.append(s_boxz(KEY_X - 4.6, KEY_X + 4.6, k_bot - 0.9, k_top + 0.9, TACT_TOP - 4.3, zi))
    cuts.append(s_boxz(KEY_X - 3.9, KEY_X + 3.9, k_bot, k_top, TACT_TOP + 0.2, FRONT_IN + 0.01))      # flange slot
    for y in KEY_Y:
        cuts.append(s_boxz(KEY_X - 3.1, KEY_X + 3.1, y - 3.1, y + 3.1, TACT_TOP - 4.4, TACT_TOP + 0.25))
        cuts.append(s_cylz(KEY_X, y, FRONT_IN - 0.1, 1.0, KEY_CAP_R + 0.15))                            # cap hole

    # trims: block, flange slot, two tact pockets, central fulcrum rib (rib = material left between pockets)
    for tid, x, y, o in TRIMS:
        L_ = 6.8 + 6.2
        bw, bl = 7.2 + 1.6, L_ + 0.8 + 1.6
        sx, sy = (bw, bl) if o == "v" else (bl, bw)
        adds.append(s_box(x, y, (TACT_TOP - 4.3 + zi) / 2, sx, sy, zi - (TACT_TOP - 4.3)))
        fx, fy = (7.2, L_ + 0.8) if o == "v" else (L_ + 0.8, 7.2)
        cuts.append(s_box(x, y, (TACT_TOP + 0.1 + FRONT_IN + 0.01) / 2, fx, fy, FRONT_IN + 0.01 - TACT_TOP - 0.1))
        for d in (-3.4, 3.4):
            px_, py_ = (x, y + d) if o == "v" else (x + d, y)
            cuts.append(s_box(px_, py_, (TACT_TOP - 4.4 + TACT_TOP + 0.1) / 2, 6.2, 6.2, 4.5))
        sw, sh = (5.7, 12.9) if o == "v" else (12.9, 5.7)
        cuts.append(s_rrect(x, y, sw, sh, 2.4, FRONT_IN - 0.1, 1.0))

    # scroll wheel: face slot, encoder pocket walls, axle bearing post
    cuts.append(s_rrect(WX, WY, 6.0, 13.4, 1.5, FRONT_IN - 0.1, 1.0))
    pocket = rr_poly(ENC_X, WY, ENC_T + 0.2 + 2.4, ENC_W + 0.2 + 2.4, 1.0).difference(rr_poly(ENC_X, WY, ENC_T + 0.2, ENC_W + 0.2, 0.3))
    pocket = pocket.difference(sg.box(ENC_X + ENC_T / 2 + 0.1, WY - 10, ENC_X + 5.0, WY + 10))           # open toward the wheel (rev H: wheel on +x)
    adds.append(s_poly(pocket, WZ - ENC_H + 1.0, zi))                                               # holds the upper body, stays above the cells
    # wheel click (rev H): guide walls either side of the right axle pin, above the 6x6 THT tact, and a stop bar over it
    cx0, cx1 = WCLK_X - 1.2, WCLK_X + 1.2
    for sy in (-1, 1):
        ya, yb = sorted((WY + sy * 0.85, WY + sy * 2.05))
        adds.append(s_boxz(cx0 - 0.3, cx1 + 0.3, ya, yb, PCB_Z_FRONT + WCLK_H + 0.25, zi))
    adds.append(s_boxz(cx0 - 0.3, cx1 + 0.3, WY - 3.35, WY + 3.35, WZ + 0.95, zi))
    cuts.append(cq.Solid.makeCylinder(WR + 0.5, WW + 0.8, V(WX - WW / 2 - 0.4, WY, WZ), V(1, 0, 0)))       # wheel well through the edge fillet
    cuts.append(s_boxz(ENC_X - ENC_T / 2 - 0.3, ENC_X + ENC_T / 2 + 0.3, WY - ENC_W / 2 - 0.3, WY + ENC_W / 2 + 0.3,
                       WZ + ENC_TOP - 1.0, WZ + ENC_TOP + 0.3))                                               # encoder top relief

    # power button: guide tube around the cap flange, hole through the face
    adds.append(s_poly(sg.Point(*PWR).buffer(PWR_CAP_R + 2.75, resolution=32).difference(sg.Point(*PWR).buffer(PWR_CAP_R + 1.65, resolution=32)), PWR_TACT_TOP + 1.2, zi))
    cuts.append(s_cylz(PWR[0], PWR[1], FRONT_IN - 0.5, 1.0, PWR_CAP_R + 0.3))
    # speaker: retaining ring + grille
    adds.append(s_poly(sg.Point(*SPK).buffer(SPK_D / 2 + 1.2, resolution=24).difference(sg.Point(*SPK).buffer(SPK_D / 2 + 0.2, resolution=24)),
                       FRONT_IN - 0.3 - SPK_T - 0.2, zi))
    for i, (dx, dy) in enumerate([(0, 0)] + [(2.4 * math.cos(a), 2.4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]):
        cuts.append(s_cylz(SPK[0] + dx, SPK[1] + dy, FRONT_IN - 0.1, 1.0, 0.6))

    # display window + lens recess
    cuts.append(s_rrect(OX, OY, WIN_W, WIN_H, 1.0, FRONT_IN - 0.5, 1.0))
    cuts.append(s_rrect(OX, OY, LENS_W + 0.3, LENS_H + 0.3, 1.5, -LENS_T - 0.05, 1.0))

    # gimbal openings with a lead-in chamfer, pot holes
    for s in (-1, 1):
        cuts.append(s_cylz(s * GX, GY, FRONT_IN - 1.0, 1.0, G_OPEN_D / 2))
        cuts.append(s_conez(s * GX, GY, -0.8, 0.05, G_OPEN_D / 2, G_OPEN_D / 2 + 0.85))
    for x, y in POTS:
        cuts.append(s_cylz(x, y, FRONT_IN - 1.0, 1.0, 3.5))
        cuts.append(s_conez(x, y, -0.5, 0.05, 3.5, 4.05))

    # top edge: switches in caged pockets (straddling the split); board-mounted ports open to the split
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)
        adds.append(ctrl_solid(nm).intersect(halfspace(True)))
    for args in PORTS:                                          # board-mounted jack + 2 USB-C: opening + slot to the split
        fc, _ = port_cut(*args); cuts += fc
    cuts.append(wall_cutter(XT_X, "bottom", XT_W + 0.6, XT_H + 0.6, XT_Z, 1.0)[0])   # XT60 edge opening (rev H), front half

    # snap catch windows (formed by lifters in the tool)
    for p, t, n in snap_frames():
        cuts.append(snap_window(p, t))

    cuts += split_openings()
    front = fuse_all(front, adds)
    front = _bool(front, [outer], "common") if False else clip(front, outer)
    cuts.append(flute_tool(Z_SPLIT + 1.2, -4.0))
    front = cut_all(front, cuts)
    return front


# ------------------------------------------------------------------ BACK SHELL
def back_shell(outer, inner):
    shell = outer.cut(inner)
    back = shell.intersect(halfspace(False))
    adds, cuts, late_cuts = [], [], []
    zf = BACK_IN - 0.5                      # start of floor features (overlaps the floor)

    # lap-joint groove (inner half of the wall removed for 1.6 mm)
    cuts.append(ring_prism(LAP_IN - LAP_CL, WALL + 0.1, Z_SPLIT - LAP_H - 0.1, Z_SPLIT + 0.1))

    # battery door over the board-mounted 18650 holder (centre of the back): opening + recess
    hwo, yt, yb = DOOR_OPEN
    hwr, ytr, ybr, dr = DOOR_RECESS
    late_cuts.append(s_rrect(0, (yt + yb) / 2, 2 * hwo, yt - yb, 2.0, BACK_Z - 1.0, BACK_IN + 0.3))
    late_cuts.append(s_rrect(0, (ytr + ybr) / 2, 2 * hwr, ytr - ybr, 3.0, BACK_Z - 1.0, BACK_Z + dr))
    late_cuts.append(s_rrect(0, ybr + 0.6, 12.0, 2.4, 1.0, BACK_Z - 1.0, BACK_Z + dr + 0.6))           # thumb notch

    # case screws: bosses from the back floor to the board back, counterbored from outside
    for x, y in CASE_SCREWS:
        adds.append(s_conez(x, y, zf, PCB_Z_BACK, 3.3, 3.0))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, PCB_Z_BACK + 0.1, 1.15))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, BACK_Z + 2.2, 2.15))

    # XT60 (rev H): right-angle on the board back at the bottom edge; edge opening straddles the split (both shells)
    late_cuts.append(wall_cutter(XT_X, "bottom", XT_W + 0.6, XT_H + 0.6, XT_Z, 1.0)[0])

    # tongues that fill the front-shell port slots up to each opening
    for args in PORTS:
        _, ba = port_cut(*args); adds += ba

    # folding antenna: clearance pocket for the knuckle and the coax hole into the case (lugs added after the clip)
    px_, py_, pz_ = ANT_PIV
    late_cuts.append(cq.Solid.makeCylinder(ANT_KN_R + 0.4, ANT_KN_L + 0.6, V(-ANT_KN_L / 2 - 0.3, py_, pz_), V(1, 0, 0)))
    late_cuts.append(s_cylz(ANT_KN_L / 2 - 1.5, py_ - 2.4, BACK_Z - 1.0, BACK_IN + 1.0, 1.4))

    # lower halves of the top-control cages and openings
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)
        adds.append(ctrl_solid(nm).intersect(halfspace(False)))

    # snap hooks
    for p, t, n in snap_frames():
        adds += snap_hook(p, t)

    cuts += split_openings()
    back = fuse_all(back, adds)
    back = clip(back, outer)
    back = back.fuse(antenna_lugs()).clean()
    cuts.append(flute_tool(-29.0, Z_SPLIT - 2.4))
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
    hwr, ytr, ybr, dr = DOOR_RECESS
    hwo, yt, yb = DOOR_OPEN
    cy = (yt + yb) / 2
    plate = s_rrect(0, (ytr + ybr) / 2, 2 * hwr - 0.4, ytr - ybr - 0.4, 2.8, BACK_Z, BACK_Z + dr)
    lip = s_poly(rr_poly(0, cy, 2 * hwo - 0.5, yt - yb - 0.5, 1.8).difference(rr_poly(0, cy, 2 * hwo - 2.1, yt - yb - 2.1, 1.0)),
                 BACK_Z + dr - 0.01, BACK_IN + 0.8)
    adds = [lip]
    for cx in (-9.65, 9.65):                                    # ribs that press each cell along its length
        for dx in (-3.2, 3.2):
            adds.append(s_boxz(cx + dx - 0.6, cx + dx + 0.6, HOLD_C[1] - 30.0, HOLD_C[1] + 30.0, BACK_Z + dr - 0.01, CELL_Z - CELL_R - 0.3))
    for x in (-12.0, 12.0):                                     # top tabs slide under the back wall at the top of the opening
        adds.append(s_boxz(x - 4.0, x + 4.0, yt - 0.9, yt - 0.3, BACK_Z + dr - 0.01, BACK_IN + 0.85))
        adds.append(s_boxz(x - 4.0, x + 4.0, yt - 0.9, yt + 1.6, BACK_IN + 0.05, BACK_IN + 0.85))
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


def key_cap():
    top = s_cylz(KEY_X, 0.0, FRONT_IN, 0.8, KEY_CAP_R)
    try:
        top = cq.Workplane().add(top).faces(">Z").edges().fillet(0.7).val()
    except Exception:
        pass
    flange = s_rrect(KEY_X, 0.0, 7.4, KEY_PITCH - 0.5, 1.0, FRONT_IN - 0.8, FRONT_IN + 0.01)
    stem = s_cylz(KEY_X, 0.0, TACT_TOP + 0.0, FRONT_IN - 0.79, 1.5)
    return fuse_all(top, [flange, stem])


def trim_cap():
    L_ = 6.8 + 6.2
    top = s_rrect(0, 0, 5.4, 12.6, 2.3, FRONT_IN, 0.8)
    flange = s_rrect(0, 0, 7.0, L_ + 0.6, 1.0, FRONT_IN - 0.8, FRONT_IN + 0.01)
    ridge = s_boxz(-2.5, 2.5, -0.5, 0.5, TACT_TOP + 0.1, FRONT_IN - 0.79)
    nubs = [s_cylz(0, d, TACT_TOP, FRONT_IN - 0.79, 1.2) for d in (-3.4, 3.4)]
    return fuse_all(top, [flange, ridge] + nubs)


def wheel():
    w = cq.Solid.makeCylinder(WR, WW, V(WX - WW / 2, WY, WZ), V(1, 0, 0))
    grooves = [cq.Solid.makeCylinder(0.45, WW + 1, V(WX - WW / 2 - 0.5, WY + WR * math.cos(2 * math.pi * k / 24), WZ + WR * math.sin(2 * math.pi * k / 24)), V(1, 0, 0))
               for k in range(24)]
    w = w.cut(*grooves)
    pin = cq.Solid.makeCylinder(0.72, WPIN_X1 - (WX + WW / 2), V(WX + WW / 2, WY, WZ), V(1, 0, 0))   # long right pin bears on the click tact
    hexp = cq.Workplane("YZ", origin=(WX - WW / 2 - 3.19, 0, 0)).center(WY, WZ).polygon(6, 1.7 / math.cos(math.pi / 6)).extrude(3.2).val()  # into the encoder (left)
    return fuse_all(w, [pin, hexp])


def wheel_cradle():
    """printed cradle: sits on the wheel-click tact, carries the wheel's left axle pin in a U-slot"""
    z0 = PCB_Z_FRONT + 1.5 + 0.05
    blk = s_boxz(WCLK_X - 1.2, WCLK_X + 1.2, WY - 2.0, WY + 2.0, z0, WZ + 0.2)
    blk = blk.cut(s_boxz(WCLK_X - 2, WCLK_X + 2, WY - 0.8, WY + 0.8, WZ, WZ + 1.0))
    blk = blk.cut(cq.Solid.makeCylinder(0.8, 4.0, V(WCLK_X - 2.0, WY, WZ), V(1, 0, 0)))
    return blk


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
    return place(fuse_all(body, [flange, stem]), p, t)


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


def power_cap():
    """8 mm lit power cap in translucent PC/PETG: the skirt carries light from the two LEDs up to the face, the stem presses the tact"""
    top = s_cylz(PWR[0], PWR[1], FRONT_IN, -0.4, PWR_CAP_R)                # 0.4 mm below the face: deliberate press
    flange = s_cylz(PWR[0], PWR[1], FRONT_IN - 0.8, FRONT_IN + 0.01, PWR_CAP_R + 1.4)
    stem = s_cylz(PWR[0], PWR[1], PWR_TACT_TOP, FRONT_IN - 0.79, 1.5)      # presses the tact
    skirt = s_poly(sg.Point(*PWR).buffer(PWR_SKIRT[1], resolution=32).difference(sg.Point(*PWR).buffer(PWR_SKIRT[0], resolution=32)),
                   PCB_Z_FRONT + 0.8 + 0.4, FRONT_IN - 0.79)              # light pipe: collects both LEDs, 0.4 above them
    cap = fuse_all(top, [flange, stem, skirt])
    try:
        cap = cq.Workplane().add(cap).faces(">Z").edges().fillet(0.6).val()
    except Exception:
        pass
    return cap


def lens():
    return s_rrect(OX, OY, LENS_W, LENS_H, 1.3, -LENS_T, 0.0)
