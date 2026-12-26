"""Baton TX - mould-ready enclosure (front shell, back shell) and small parts. Rev J5 ("Pebble", rev K board).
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
PORT_TONGUES = False          # J5: False = closed port windows (print: no seams under the ports). True = slots down to the split
                              # filled by back-shell tongues, for a mould without side cores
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


def edge_frame(x, side):
    """frame on the outline straight above (top) / below (bottom) x: a projection from far away slid ~0.7 mm along the
    sloped top wall (J4 fix: the top USB-C opening was off its connector)"""
    hit = OUTLINE.exterior.intersection(sg.LineString([(x, 30.0), (x, -150.0)]))
    ys = [g.y for g in getattr(hit, "geoms", [hit])]
    return frame_at(x, (max(ys) if side == "top" else min(ys)), 0.0)


def wall_cutter(x_or_y, side, w, h, zc, r, kind="rrect"):
    """Opening through the outer wall. side: 'top' (x given), 'left'/'right' (y given).
    Cross-section w (along wall) x h (along Z), rounded r, centred at zc; axis = local wall normal."""
    if side in ("top", "bottom"):
        p, t, n = edge_frame(x_or_y, side)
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
    if not PORT_TONGUES:
        return [hole], []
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


_MIDZ = [Z_SPLIT, -18.0, -10.0]                   # few sections: more pushed the shell boolean past 8 GB
OZ = sorted(set([round(z, 4) for z in _zs(LOBE_Z, LOBE_Z + EDGE_RB, 9) + _MIDZ + _zs(FRONT_Z - FRONT_R, FRONT_Z, 8)]))
HZ = sorted(set([round(BACK_Z + v, 4) for v in [0.0, 0.2, 0.6, 1.2, 2.0, 3.0, 4.5] + [z for z, h in HUMP if z >= 3.0] + [8.5, 10.0, 11.5, HUMP_TOP]]))


def outer_sections(extra=0.0, rb=EDGE_RB):
    return [(z, crown(z, rb) + extra) for z in OZ]


def _poly_wire(pts, z):
    vs = [V(x, y, z) for x, y in pts]
    return cq.Wire.makePolygon(vs + [vs[0]])


def body_solids():
    """J5 body: grips + centre hump, outer and inner (concentric, 2.0 mm wall), each fused into one solid"""
    grips = cq.Solid.makeLoft([_wire(d, z) for z, d in outer_sections()], ruled=True)
    hump = cq.Solid.makeLoft([_poly_wire(hump_ring(z), z) for z in HZ], ruled=True)
    iz = sorted(set([round(z, 4) for z in _zs(LOBE_IN, LOBE_Z + EDGE_RB, 7) + _MIDZ + _zs(FRONT_Z - FRONT_R, FRONT_IN, 6)]))
    igrips = cq.Solid.makeLoft([_wire(inner_inset(z), z) for z in iz], ruled=True)
    hz = [BACK_IN] + [z for z in HZ if z > BACK_IN + 0.3]
    ihump = cq.Solid.makeLoft([_poly_wire(hump_ring(z, inner=True), z) for z in hz], ruled=True)
    outer, inner = grips.fuse(hump), igrips.fuse(ihump)
    for nm, s in (("outer", outer), ("inner", inner)):
        assert s.isValid() and len(s.Solids()) == 1, "bad body: " + nm
    return outer.Solids()[0], inner.Solids()[0]


_GRIP_CACHE = []


def side_grip_slots():
    """J4b slot field: list of (p, t_oriented, n, length) per slot, both sides"""
    g = SIDE_GRIP
    out = []
    for sx in (-1, 1):
        for k in range(g["n"]):
            y = g["y0"] - k * g["pitch"]
            L_ = g["len_min"] + (g["len_max"] - g["len_min"]) * math.sin(math.pi * (k + 0.5) / g["n"])
            p, t, n = perim_frame(sx * 82.0, y, 0.0)
            t = np.array(t, float)
            if t[1] > 0:                                   # orient the tangent toward -y on both sides
                t = -t
            out.append((np.array(p, float), t, np.array(n, float), L_))
    return out


def side_grip_tool():
    """J4b side grips: a field of round-ended slanted slots, cut 0.8 deep into the outer skin of both shells. Each slot is a
    stadium in the wall's (tangent, z) plane leaning back by `slant` (its top end further down the grip), and the field's
    lengths follow a lens. Built once (cached): skin between two outline offsets, kept inside the slot prisms."""
    if _GRIP_CACHE:
        return _GRIP_CACHE[0]
    g = SIDE_GRIP
    z_hi = g["zc"] + g["len_max"] / 2 + 3.0
    secs = [(z, d) for z, d in outer_sections() if z <= z_hi + 2.5]
    o = cq.Solid.makeLoft([_wire(d - 0.3, z) for z, d in secs], ruled=True)
    i = cq.Solid.makeLoft([_wire(d + g["depth"], z) for z, d in secs], ruled=True)
    prisms = []
    for p, t, n, L_ in side_grip_slots():
        nz = np.cross(np.append(n[:2], 0.0), np.append(t[:2], 0.0))   # in-plane 'up' of a plane with xDir = t, normal = n
        up = 1.0 if nz[2] > 0 else -1.0
        ang = up * (90.0 - g["slant"])                    # from t toward +z, leaning toward t (= -y)
        pl = cq.Plane(origin=(float(p[0]), float(p[1]), g["zc"]), xDir=(float(t[0]), float(t[1]), 0.0),
                      normal=(float(n[0]), float(n[1]), 0.0))
        sol = cq.Workplane(pl).slot2D(L_, g["width"], ang).extrude(4.0, both=True).val()
        prisms.append(sol)
    sl = cq.Compound.makeCompound(prisms)
    tool = o.intersect(sl).cut(i.intersect(sl))
    _GRIP_CACHE.append(tool)
    return tool


def halfspace(above):
    big = 400
    z0 = Z_SPLIT if above else Z_SPLIT - 60
    return cq.Solid.makeBox(big, big, 60, V(-big / 2, -big + 60, z0))


def ring_prism(d_out, d_in, z0, z1):
    return s_poly(sg.Polygon(resample(off(d_out))).difference(sg.Polygon(resample(off(d_in)))), z0, z1)


# ------------------------------------------------------------------ shared split-line openings (cut from both shells)
# J4: USB openings 10.4 x 4.0 (the top wall slopes, so a 9.6 slot along its normal grazed J3's corner). J4b: each opening
# sits in a PLUG POCKET (layout.PLUG_POCKET) that runs from the outer face to 0.25 mm before the connector mouth, so a
# plug's overmould (or a fingernail on the microSD card) reaches the mouth: with the 2 mm wall + the board-edge gap the
# mouths sit 2.4-3.0 mm under the outer face, and the J4 1.4 mm relief still left a USB-C plug ~1 mm short of seating.
PORTS = [(UD_X, "top", 10.4, 4.2, UT_Z, 1.0, "rrect"),                      # top USB-C (data + charge); J4b r 1.6 -> 1.0 (corner grazed J3)
         (UC_X, "bottom", 10.4, 4.2, UC_Z, 1.0, "rrect"),                   # bottom charge-only USB-C
         (SD_X, "bottom", 12.6, 2.0, SD_Z, 0.6, "rrect"),                   # microSD card slot
         (JACK_X, "bottom", JACK_D, JACK_D, JACK_Z, 0.0, "circle")]         # 3.5 mm trainer jack
_PID = ("USBT", "USBB", "USD", "JACKb")


def _pocket(i):
    """J4b plug pocket for PORTS[i]: (w, h, depth from the outline) -- open to 0.25 mm before the connector mouth"""
    x, side = PORTS[i][0], PORTS[i][1]
    hit = OUTLINE.exterior.intersection(sg.LineString([(x, 30.0), (x, -150.0)]))
    ys = [g.y for g in getattr(hit, "geoms", [hit])]
    yo = max(ys) if side == "top" else min(ys)
    w, h = PLUG_POCKET[_PID[i]]
    return (w, h, abs(yo - PORT_MOUTH[_PID[i]]) - 0.25)


RELIEF = [_pocket(i) for i in range(len(PORTS))]


def port_relief(args, rel):
    x, side, w, h, zc, r, kind = args
    rw, rh, depth = rel
    p, t, n = edge_frame(x, side)
    t = np.array([math.copysign(1.0, t[0]), 0.0])          # J4b: pocket along the connector axis (y), not the sloped wall normal
    poly = rr_poly(0, zc, rw, rh, PLUG_POCKET_R.get(_PID[[p_[0] for p_ in PORTS].index(x)], min(rw, rh) / 2 - 0.01))
    sol = cq.Workplane("XZ", origin=(0, depth, 0)).polyline(ring_pts(poly)).close().extrude(depth + 4.0).val()
    return place(sol, p, t)


def split_openings():
    return []


# ------------------------------------------------------------------ snaps
def snap_frames():
    return [frame_at(x, y, WALL) for x, y in SNAPS]


def snap_window(p, t):
    return s_local_box(p, t, -3.7, 3.7, -1.0, 0.6, Z_SPLIT + 2.85, Z_SPLIT + 5.35)


def snap_hook(p, t):
    base = s_local_box(p, t, -3.6, 3.6, -0.6, 3.4, Z_SPLIT - LAP_H - 3.9, Z_SPLIT - LAP_H - 2.2)   # J5: arm 7.3 long x 1.05, 0.45 catch: ~1.3 % strain (was ~5.6 %)
    arm = s_local_box(p, t, -2.4, 2.4, 0.15, 1.2, Z_SPLIT - LAP_H - 2.3, Z_SPLIT + 5.35)          # 4.8 wide: clears curved corner walls
    zs = Z_SPLIT
    lip = cq.Workplane("YZ").polyline([(0.15, zs + 3.45), (-0.45, zs + 3.45), (-0.45, zs + 4.05), (0.15, zs + 5.25)]).close().extrude(2.4, both=True).val()
    return [base, arm, place(lip, p, t)]


def xz_prism(poly, y0, y1):
    """extrude a shapely polygon given in (X, Z) along +Y from y0 to y1"""
    flipped = sg.Polygon([(px, -pz) for px, pz in poly.exterior.coords])
    return s_poly(flipped, y0, y1).rotate(V(0, 0, 0), V(1, 0, 0), -90)


def uv_prism(poly_uw, v0, v1):
    """prism in a control's local frame: (u, w) outline (w = Z - Z_SPLIT), extruded along local v (inward) v0..v1"""
    pts = [(u, Z_SPLIT + w) for u, w in ring_pts(poly_uw)]
    return cq.Workplane("XZ", origin=(0, v1, 0)).polyline(pts).close().extrude(v1 - v0).val()     # XZ normal is -Y


def uv_cyl(u, w, v0, v1, r):
    """cylinder along the local wall normal v (u along the wall, w = z offset from the split), for round wall holes"""
    return cq.Solid.makeCylinder(r, v1 - v0, V(u, v0, Z_SPLIT + w), V(0, 1, 0))


def toggle_hardware(nm):
    """J4c reference model of an MTS-103 on the wall (bushing, nut, lever + ball), for renders only (bought part)"""
    T = TOGGLE; p, t, n = CTRL_FR[nm]; wc = T["zc"] - Z_SPLIT
    bush = uv_cyl(0.0, wc, -2.0, T["panel"], T["bush_d"] / 2)
    nut = cq.Workplane("XZ", origin=(0, 0, Z_SPLIT + wc)).polygon(6, T["nut"] / 0.866).extrude(2.0).val().translate(V(0, 0, 0))
    lever = uv_cyl(0.0, wc, -2.0 - T["lever"], -2.0, 1.1)
    ball = cq.Solid.makeSphere(T["ball"] / 2, V(0, -2.0 - T["lever"], Z_SPLIT + wc))
    sol = bush.fuse(nut).fuse(lever).fuse(ball).clean()
    return place(sol, p, t)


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
    if k == "toggle":                      # J4c: ROUND M6 bushing hole + round spot-face for the nut (was square)
        T = TOGGLE; wc = T["zc"] - Z_SPLIT
        hole = place(uv_cyl(0.0, wc, -4.0, T["panel"] + 0.4, T["bush_d"] / 2 + 0.2), p, t)
        face = place(uv_cyl(0.0, wc, -6.0, 0.35, T["nut"] * 0.577 + 1.0), p, t)        # nut across corners / 2 + 1
        return [hole, face]
    if k == "roller":                      # slot for the wheel rim: the wheel's own cylinder + running clearance
        R_ = ROLLER; c = roller_centre(); cl = R_["slot_cl"]
        # J4: one cylinder from just under the board face to above the wheel: rim slot + room for the pot body under it
        slot = s_cylz(c[0], c[1], PCB_Z_FRONT - 0.2, R_["zc"] + R_["t"] / 2 + cl, R_["d"] / 2 + cl)
        return [slot]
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
        return place(uv_cyl(0.0, wc, 0.5, T["panel"], r), p, t)                       # J4c: round boss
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


def panel_poly(grow=0.0):
    P_ = PANEL
    return rr_poly(P_["x"], (P_["y0"] + P_["y1"]) / 2, P_["w"] + 2 * grow, P_["y1"] - P_["y0"] + 2 * grow, P_["r"] + grow)


def roller_notch(gap):
    """J5: the dial wheel pokes through the wall, so the front shell's slot runs down to the split (the board drops straight in);
    a tongue on the back shell closes it again up to just under the wheel. gap > 0 gives the tongue"""
    c = roller_centre(); r = ROLLER["d"] / 2 + ROLLER["slot_cl"] - gap
    return s_cylz(c[0], c[1], Z_SPLIT - (LAP_H - 0.1 if gap else LAP_H + 0.2), PCB_Z_FRONT - 0.1 - 2.5 * gap, r)


def button_lid(sd=1):
    """J5: closes a top button's switch pocket (local wall frame); one M2 x 6 self-tapping screw on the side away from the toggle
    (sd = +1 for SA / SB, -1 for SC, its mirror image); the switch body keeps it from turning"""
    h = BTN_SW / 2 + 0.15; vf = BTN_WELL[2]; ve = BTN_VPT + BTN_PL + BTN_BODY + 1.3 + 1.0
    lid = uv_box(-h - 1.2, h + 1.2, vf, ve, 0.1, h + 1.2).fuse(uv_box(min(0, sd * (LID_U + 2.0)), max(0, sd * (LID_U + 2.0)), LID_V - 2.0, LID_V + 2.0, 0.1, 2.1)).clean()
    vb0 = BTN_VPT + BTN_PL
    vo = [uv_box(-1.7, 1.7, vf - 0.1, vb0 + 0.1, -1.7, 1.7), uv_box(-h, h, vb0, ve - 1.0, -h, h), uv_box(-2.0, 2.0, ve - 1.1, ve + 0.2, -1.4, 1.4)]
    vo.append(s_cylz(sd * LID_U, LID_V, Z_SPLIT - 1, Z_SPLIT + 4, 1.15))
    return cut_all(lid, vo)


LID_U, LID_V = 5.9, 9.6                                    # lid screws in the wall frame


# ------------------------------------------------------------------ FRONT SHELL
def key_feature(x, y, r, adds, cuts, zi, ring=(1.6, 2.6)):
    """round printed cap through the face: guide ring round the cap flange, hole through the face, room for the tact"""
    adds.append(s_poly(sg.Point(x, y).buffer(r + ring[1], resolution=32).difference(sg.Point(x, y).buffer(r + ring[0], resolution=32)), TACT_TOP + 1.2, zi))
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
    key_feature(PWR[0], PWR[1], PWR_CAP_R, adds, cuts, zi, ring=(1.4, 2.2))
    # indicator light pipes beside the power button
    for lid, nm, x in LEDS:                        # J4: guide tube below the display module only (the pipes pass 0.35 mm under its edge)
        adds.append(s_poly(sg.Point(x, LED_Y).buffer(LED_PIPE_R + 0.9, resolution=24).difference(sg.Point(x, LED_Y).buffer(LED_PIPE_R + 0.1, resolution=24)),
                           PCB_Z_FRONT + 3.1, O_Z0 - O_T - 0.4))
        cuts.append(s_cylz(x, LED_Y, FRONT_IN - 1.0, 1.0, LED_PIPE_R + 0.1))            # through the face, under the smoked panel
        cuts.append(s_cylz(x, LED_Y, PCB_Z_FRONT + 1.0, PCB_Z_FRONT + 3.1, LED_PIPE_R + 1.1))   # room for the pipe flange
    bores = [sg.Point(x, LED_Y).buffer(LED_PIPE_R + 0.1, resolution=24) for lid, nm, x in LEDS]
    web = sg.box(LEDS[0][2], LED_Y - 2.4, LEDS[-1][2], LED_Y - 1.5)
    for b_ in bores:
        web = web.difference(b_)
    adds.append(s_poly(web, PCB_Z_FRONT + 3.4, O_Z0 - O_T - 0.4))          # J5 fix: ties the outer LED tubes to the middle one (they were loose)
    cuts.append(s_boxz(-9.0, 9.0, OY - O_H / 2 - 0.35, OY - O_H / 2 + 2.0, PCB_Z_FRONT + 2.0, O_Z0 - O_T - 0.1))   # J5: the display passes the light tubes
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
    P_ = PANEL                                             # J5: one recess for the smoked panel (display + LEDs + power)
    cuts.append(s_poly(panel_poly(P_["cl"]), -P_["t"] - 0.05, 1.0))

    # gimbal openings with a lead-in chamfer, decorative bezel ring, pot holes
    for s_ in (-1, 1):
        cuts.append(s_cylz(s_ * GX, GY, FRONT_IN - 1.0, 1.0, G_OPEN_D / 2))
        cuts.append(s_conez(s_ * GX, GY, -0.8, 0.05, G_OPEN_D / 2, G_OPEN_D / 2 + 0.85))
        for k_ in range(3):                                # J3: peg holes for the clip-in raised bezel ring
            a_ = math.radians(90 + 120 * k_)
            cuts.append(s_cylz(s_ * GX + BEZEL["peg_r"] * math.cos(a_), GY + BEZEL["peg_r"] * math.sin(a_), -BEZEL["peg_h"] - 0.3, 1.0, BEZEL["peg_d"] / 2 + 0.1))
    for x, y in POTS:                                 # J4: knob stem (r 3.9) reaches down through the face onto the shaft
        cuts.append(s_cylz(x, y, FRONT_IN - 1.0, 1.0, POT_HOLE_R))
        cuts.append(s_conez(x, y, -0.5, 0.05, POT_HOLE_R, POT_HOLE_R + 0.55))
        cuts += pot_scoop(x, y)

    # top edge: switches in caged pockets (straddling the split); board-mounted ports open to the split
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)              # J5: no cage halves here: they stood in the board's way in
    cuts.append(roller_notch(0.0))
    u_ = next(c for c in C if c["id"] == "USBT")            # J5: chute for the top USB-C's corner as the board goes in
    cuts.append(s_boxz(u_["c"][0] - u_["s"][0] / 2 - 0.3, u_["c"][0] + u_["s"][0] / 2 + 0.3, PORT_MOUTH["USBT"] - 3.0, PORT_MOUTH["USBT"] + 0.3,
                       Z_SPLIT - LAP_H - 0.2, UT_Z))
    for args, rel in zip(PORTS, RELIEF):
        fc, _ = port_cut(*args); cuts += fc + [port_relief(args, rel)]

    # snap catch windows (formed by lifters in the tool)
    for p, t, n in snap_frames():
        cuts.append(snap_window(p, t))

    front = fuse_all(front, adds)
    front = clip(front, outer)
    front = cut_all(front, cuts + [side_grip_tool()])    # J4b: the grip slots run over the split into the front shell
    return front


# ------------------------------------------------------------------ BACK SHELL
def back_shell(outer, inner):
    shell = outer.cut(inner)
    back = shell.intersect(halfspace(False))
    adds, cuts, late_cuts, late_adds = [], [], [], []
    zf = BACK_IN - 0.5                      # start of floor features (overlaps the floor)

    # lap-joint groove (inner half of the wall removed for 1.6 mm)
    cuts.append(ring_prism(LAP_IN - LAP_CL, WALL + 0.1, Z_SPLIT - LAP_H - 0.1, Z_SPLIT + 0.1))

    # J4 cell door: the BLM holder on the board back holds the cells; the back wall gets an opening over them (0.75 past the
    # cells), a recess for the door plate, a thumb notch on the right (latch side) and a stiffening frame round the opening
    D = DOOR; g = D["grow"]
    dcx, dcy, dw, dh = (D["x0"] + D["x1"]) / 2, (D["y0"] + D["y1"]) / 2, D["x1"] - D["x0"], D["y1"] - D["y0"]
    late_cuts.append(s_rrect(dcx, dcy, dw, dh, 2.0, BACK_Z - 1.0, BACK_IN + 0.3))
    late_cuts.append(s_rrect(dcx, dcy, dw + 2 * g, dh + 2 * g, 2.6, BACK_Z - 1.0, BACK_Z + D["depth"]))
    late_cuts.append(s_rrect(D["x1"] + g - 0.6, dcy, 2.6, 14.0, 1.0, BACK_Z - 1.0, BACK_Z + D["depth"] + 0.6))     # thumb notch
    frame = rr_poly(dcx, dcy, dw + 3.2, dh + 3.2, 2.6).difference(rr_poly(dcx, dcy, dw - 0.01, dh - 0.01, 2.0))
    frame = frame.difference(sg.box(D["x1"] - 1.0, dcy - 8.0, D["x1"] + 3.0, dcy + 8.0))                           # latch arm room
    adds.append(s_poly(frame, zf, BACK_IN + 1.2))
    for y in (dcy - 10.0, dcy + 10.0):                                   # slots in the frame for the door's left tabs
        late_cuts.append(s_boxz(D["x0"] - 1.7, D["x0"] + 0.2, y - 4.3, y + 4.3, BACK_IN + 0.0, BACK_IN + 1.05))

    # speaker on the floor of the left lobe: retaining ring + grille through the back face
    adds.append(s_poly(sg.Point(*SPK).buffer(SPK_D / 2 + 1.4, resolution=32).difference(sg.Point(*SPK).buffer(SPK_D / 2 + 0.2, resolution=32)),
                       LOBE_IN - 1.5, LOBE_IN + 0.3 + SPK_T + 0.3))
    gw, gh, gd, gp = GRILLE
    field = sg.Point(*SPK).buffer(min(gw, gh) / 2, resolution=32)
    for i in range(-8, 9):
        for j in range(-8, 9):
            hx, hy = SPK[0] + i * gp + (gp / 2 if j % 2 else 0.0), SPK[1] + j * gp * 0.866
            if field.buffer(-gd / 2).contains(sg.Point(hx, hy)):
                late_cuts.append(s_cylz(hx, hy, BACK_Z - 1.0, LOBE_IN + 0.5, gd / 2))
    # J5 grip ribs: a 1.4 x 2.6 mm grid on each grip's floor under the gimbal (1.6 mm clear of its assumed underside)
    for sx in (-1, 1):
        xa, xb = sorted((sx * 53.0, sx * 79.0))
        for y in (-26.0, -39.0, -54.0, -66.0):
            adds.append(s_boxz(xa, xb, y - 0.7, y + 0.7, LOBE_IN - 0.5, LOBE_IN + 2.6))
        for x in (sx * 58.0, sx * 67.5):
            adds.append(s_boxz(x - 0.7, x + 0.7, -66.5, -13.0, LOBE_IN - 0.5, LOBE_IN + 2.6))      # runs into the top-button cage: no free rib end
    # ESP32 FPC antenna seat (0.3 deep recess in the floor)
    E_ = ESP_FPC
    late_cuts.append(s_rrect(E_["c"][0], E_["c"][1], E_["w"], E_["h"], 1.0, BACK_IN - E_["depth"], BACK_IN + 0.5))

    # case screws: bosses from the back floor to the board back, counterbored from outside
    for x, y in CASE_SCREWS:
        bz = BACK_Z if abs(x) < 42.0 else LOBE_Z            # J5: hump screws M2 x 25, grip screws M2 x 20
        adds.append(s_conez(x, y, bz + 1.0, PCB_Z_BACK, 3.6, 3.0))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, PCB_Z_BACK + 0.1, 1.15))
        late_cuts.append(s_cylz(x, y, BACK_Z - 1.0, bz + 2.2, 2.15))


    # tongues that fill the front-shell port slots up to each opening
    for args, rel in zip(PORTS, RELIEF):
        _, ba = port_cut(*args); adds += ba
        if PORT_TONGUES:
            cuts.append(port_relief(args, rel))

    # J4b folding antenna, hinge inside: T recess (paddle folds flush), notch through the top-back edge for the stem,
    # knuckle pocket, a tub round the recess inside, two pin lugs, coax hole, finger scoop at the head
    px_, py_, pz_ = ANT_PIV
    rec = ant_recess_poly()
    zr = BACK_Z + ANT_RECESS_DEPTH
    adds.append(s_poly(rec.buffer(1.2, resolution=12), zf, zr + 1.2))
    adds += antenna_lugs()
    late_cuts.append(s_poly(rec, BACK_Z - 1.0, zr))
    late_cuts.append(cq.Solid.makeCylinder(ANT_KN_R + 0.4, ANT_KN_L + 0.8, V(-ANT_KN_L / 2 - 0.4, py_, pz_), V(1, 0, 0)))
    late_cuts.append(s_cylz(0.0, py_, pz_, zr + 1.3, 1.4))                                   # coax into the case
    for sx in (-1, 1):                                                                      # pin holes through the lugs
        late_cuts.append(cq.Solid.makeCylinder(ANT_PIN["d"] / 2 + 0.05, ANT_LUG_T + 3.0,
                                               V(sx * (ANT_KN_L / 2 - 0.5) if sx > 0 else -(ANT_KN_L / 2 + ANT_LUG_T + 2.5), py_, pz_), V(1, 0, 0)))
    hy = ant_head_y()
    sy = hy - ANT_HEAD[1] / 2 - ANT_CL - 1.0                                                  # finger scoop
    late_cuts.append(s_rrect(0.0, sy, 18.0, 7.0, 3.4, BACK_Z - 1.0, BACK_Z + 2.4))
    adds.append(s_rrect(0.0, sy, 21.0, 10.0, 4.9, zf, BACK_Z + 3.8))                          # J5 fix: closed floor under it (it broke through)

    # lower halves of the top-control cages and openings
    for nm, *_ in TOP_CTRL:
        cuts += ctrl_cuts(nm) + ctrl_void(nm)
        cs_ = ctrl_solid(nm)
        p, t, n = CTRL_FR[nm]
        if ctrl_kind(nm) == "toggle":                       # J5: the whole nut boss is on the back shell, clear of the front wall
            adds.append(cs_.intersect(halfspace(False)))
            r = TOGGLE["nut"] / 2 + 1.2
            late_adds.append(place(uv_cyl(0.0, 0.0, WALL + 0.3, TOGGLE["panel"], r).intersect(uv_box(-r, r, WALL + 0.3, TOGGLE["panel"], -0.5, r))
                                   .cut(uv_cyl(0.0, 0.0, 0.0, 9.0, TOGGLE["bush_d"] / 2 + 0.2)), p, t))
        elif cs_ is not None:
            adds.append(cs_.intersect(halfspace(False)))
            for sx in ((-1,) if nm == "SC" else (1,)):          # lid screw post
                adds.append(place(s_cylz(sx * LID_U, LID_V, Z_SPLIT - 7.0, Z_SPLIT, 1.9), p, t))
                adds.append(place(s_boxz(min(sx * 4.0, sx * LID_U), max(sx * 4.0, sx * LID_U), LID_V - 1.0, LID_V + 1.0, Z_SPLIT - 7.0, Z_SPLIT), p, t))
                late_cuts.append(place(s_cylz(sx * LID_U, LID_V, Z_SPLIT - 5.5, Z_SPLIT + 1.0, 0.85), p, t))

    # snap hooks
    for p, t, n in snap_frames():
        adds += snap_hook(p, t)

    # side grip grooves on the lower lobes
    late_cuts.append(side_grip_tool())

    back = fuse_all(back, adds)
    back = clip(back, outer)
    back = back.clean()
    back = cut_all(back, cuts + late_cuts)
    ring_ = outer.cut(inner)                                 # tongue: only what lies in the wall
    late_adds.append(roller_notch(0.2).intersect(ring_).cut(halfspace(False).cut(roller_notch(0.2))))
    back = fuse_all(back, late_adds)
    return back


def ant_head_y():
    """y of the head centre when the paddle is folded (angle 180)"""
    px_, py_, pz_ = ANT_PIV
    y0 = py_ + ANT_KN_R + ANT_STEM
    return 2 * py_ - (y0 + ANT_HEAD[1] / 2 - 1.0)


def ant_recess_poly():
    """J4b: plan of the T recess in the back face (folded paddle + clearance), the knuckle zone and the stem notch
    that runs out through the top edge"""
    px_, py_, pz_ = ANT_PIV
    c = ANT_CL
    sw = ANT_STEM_W / 2 + c
    stem = sg.box(-sw, py_ - ANT_KN_R - ANT_STEM - 2.0, sw, py_ + 25.0)            # folded stem + upright notch
    kn = sg.box(-ANT_KN_L / 2 - c, py_ - ANT_KN_R - c, ANT_KN_L / 2 + c, py_ + 25.0)
    hw, hh = ANT_HEAD
    head = rr_poly(0.0, ant_head_y(), hw + 2 * c, hh + 2 * c, hh / 2 - 0.5 + c)
    return stem.union(kn).union(head).buffer(0.6, resolution=8).buffer(-0.6, resolution=8)


def antenna_lugs():
    """J4b: two lugs inside the back shell beside the knuckle; a d2 pin through each into the knuckle's blind holes"""
    px_, py_, pz_ = ANT_PIV
    lugs = []
    for sx in (-1, 1):
        x0 = ANT_KN_L / 2 + ANT_CL + 0.05
        xa, xb = sorted((sx * x0, sx * (x0 + ANT_LUG_T)))
        lugs.append(s_boxz(xa, xb, py_ - 4.0, py_ + 2.5, BACK_Z + 0.5, pz_ + 3.4))
    return lugs


# ------------------------------------------------------------------ SMALL PARTS
def battery_door():
    """J4 door over the cells: plate in the recess, lip inside the opening, two ribs under each cell (cells along x),
    two tabs on the left edge that slide under the wall, a flexing latch arm with a hook on the right edge"""
    D = DOOR; g = D["grow"]
    dcx, dcy, dw, dh = (D["x0"] + D["x1"]) / 2, (D["y0"] + D["y1"]) / 2, D["x1"] - D["x0"], D["y1"] - D["y0"]
    zt = BACK_Z + D["depth"]
    plate = s_rrect(dcx, dcy, dw + 2 * g - 0.4, dh + 2 * g - 0.4, 2.4, BACK_Z, zt)
    lip = s_poly(rr_poly(dcx, dcy, dw - 0.5, dh - 0.5, 1.8).difference(rr_poly(dcx, dcy, dw - 2.1, dh - 2.1, 1.0)), zt - 0.01, BACK_IN + 0.8)
    adds = [lip]
    for cx_, cy_, cz_ in CELLS:                                  # ribs that carry each cell along its length
        for dy in (-3.2, 3.2):
            top = cz_ - math.sqrt(CELL_R ** 2 - (abs(dy) - 0.6) ** 2) - 0.5
            adds.append(s_boxz(CELL_X0 + 4.0, CELL_X1 - 4.0, cy_ + dy - 0.6, cy_ + dy + 0.6, zt - 0.01, top))
    for y in (dcy - 10.0, dcy + 10.0):                            # left tabs slide under the wall
        adds.append(s_boxz(D["x0"] + 0.3, D["x0"] + 0.9, y - 4.0, y + 4.0, zt - 0.01, BACK_IN + 0.85))
        adds.append(s_boxz(D["x0"] - 1.35, D["x0"] + 0.9, y - 4.0, y + 4.0, BACK_IN + 0.05, BACK_IN + 0.85))
    # J5 latch: the right edge is a 34 mm beam, held at both ends and slit free of the plate; its hook sits 0.9 under the wall.
    # Push the edge left with a nail to open. 1.0 mm travel = 12 t d / L^2 = 1.5 % strain (the old 1.9 mm arm needed ~49 %)
    x1, hl = D["x1"], 17.0
    door = fuse_all(plate, adds)
    door = cut_all(door, [s_boxz(x1 - 2.95, x1 - 1.65, dcy - hl, dcy + hl, BACK_Z - 1.0, BACK_IN + 3.0),        # slit
                          s_boxz(x1 - 0.25, x1 + 3.0, dcy - hl, dcy + hl, BACK_Z - 1.0, BACK_IN + 3.0),         # nail gap
                          s_boxz(x1 - 1.66, x1 - 0.2, dcy - hl, dcy + hl, BACK_IN + 0.4, BACK_IN + 3.0)])       # beam below the cells
    beam = s_boxz(x1 - 1.65, x1 - 0.25, dcy - hl - 0.5, dcy + hl + 0.5, BACK_Z, BACK_IN + 0.4)
    hook = xz_prism(sg.Polygon([(x1 - 1.65, BACK_IN + 0.15), (x1 + 0.9, BACK_IN + 0.15), (x1 + 0.9, BACK_IN + 0.45), (x1 + 0.1, BACK_IN + 1.25),
                                (x1 - 1.65, BACK_IN + 1.25)]), dcy - 4.6, dcy + 4.6)
    return fuse_all(door, [beam, hook])


def pot_knob(x, y):
    """J4 face-pot knob: knurled cap in the scoop, stem down through the face onto the RK09K's d6 shaft (top 13.5 above the board)"""
    K = POT_KNOB
    top = PCB_Z_FRONT + 13.5
    cap = s_cylz(x, y, -POT_SCOOP["depth"] + 0.3, K["proud"], K["r"])
    try:
        cap = cq.Workplane().add(cap).faces(">Z").edges().fillet(1.0).val()
    except Exception:
        pass
    stem = s_cylz(x, y, top - K["grip"], -POT_SCOOP["depth"] + 0.31, K["stem_r"])
    k_ = fuse_all(cap, [stem])
    for i in range(18):                                          # knurl
        a_ = 2 * math.pi * i / 18
        k_ = k_.cut(s_cylz(x + K["r"] * math.cos(a_), y + K["r"] * math.sin(a_), 0.2, K["proud"] + 1.0, 0.5))
    bore = s_cylz(x, y, top - K["grip"] - 0.1, top + 0.4, K["bore_r"])
    flat = s_boxz(x - 3.2, x + 3.2, y + 1.5, y + 3.2, top - K["grip"] - 0.1, top + 0.4)      # D-flat (RK09K shaft flat 4.5 mm)
    return k_.cut(bore).fuse(flat.intersect(s_cylz(x, y, top - K["grip"] - 0.1, top + 0.4, K["bore_r"] + 0.01))).clean()


def antenna_paddle(angle=0.0):
    """T-shaped antenna case (holds the RadioMaster U.FL T-antenna). J4b: knuckle r = half the paddle thickness (never
    proud of the back), split in the middle for the coax, blind d2 pin holes in its ends; stem with the coax channel,
    crossbar head. angle 0 = standing up above the top edge; 180 = folded flush into the back recess."""
    px_, py_, pz_ = ANT_PIV
    t2 = ANT_T / 2
    kn = cq.Solid.makeCylinder(ANT_KN_R, ANT_KN_L, V(-ANT_KN_L / 2, py_, pz_), V(1, 0, 0))
    stem = s_boxz(-ANT_STEM_W / 2, ANT_STEM_W / 2, py_, py_ + ANT_KN_R + ANT_STEM, pz_ - t2, pz_ + t2)
    hw, hh = ANT_HEAD
    y0 = py_ + ANT_KN_R + ANT_STEM
    head = s_rrect(0, y0 + hh / 2 - 1.0, hw, hh, hh / 2 - 0.5, pz_ - t2, pz_ + t2)
    pad = fuse_all(kn, [stem, head])
    chan = s_boxz(-1.3, 1.3, py_ - 1.0, y0 + 3.0, pz_ - 1.3, pz_ + 1.3).fuse(s_boxz(-hw / 2 + 3.0, hw / 2 - 3.0, y0 + 2.2, y0 + 5.0, pz_ - 1.3, pz_ + 1.3))
    pad = pad.cut(chan)
    pad = pad.cut(s_boxz(-1.6, 1.6, py_ - ANT_KN_R - 0.1, py_ + 1.4, pz_ - t2 - 0.1, pz_ + t2 + 0.1))   # coax split in the knuckle
    for sx in (-1, 1):                                                                              # blind pin holes
        x_ = sx * ANT_KN_L / 2
        pad = pad.cut(cq.Solid.makeCylinder(ANT_PIN["d"] / 2 + 0.05, ANT_PIN["depth"] + 0.1,
                                            V(x_ - (ANT_PIN["depth"] if sx > 0 else -0.1) if sx > 0 else x_ - 0.1, py_, pz_), V(1, 0, 0)))
    for k in range(5):                                          # grip ribs on the stem (the face that shows when folded)
        yy = py_ + ANT_KN_R + 6.0 + 3.0 * k
        pad = pad.cut(s_boxz(-ANT_STEM_W / 2 - 1, ANT_STEM_W / 2 + 1, yy - 0.4, yy + 0.4, pz_ + t2 - 0.3, pz_ + t2 + 1))
    if angle:
        pad = pad.rotate(V(0, py_, pz_), V(1, py_, pz_), -angle)                          # folds BACKWARD (away from the face)
    return pad


def round_cap(x, y, r, mark=None, fl=1.2):
    """printed face-key cap: domed top 0.8 proud, flange under the face, stem onto the 6x6 tact; optional raised arrow"""
    top = s_cylz(x, y, FRONT_IN - 0.1, 0.8, r)
    try:
        top = cq.Workplane().add(top).faces(">Z").edges().fillet(0.7).val()
    except Exception:
        pass
    flange = s_cylz(x, y, FRONT_IN - 0.8, FRONT_IN - 0.03, r + fl)      # fl 0.6 on UP/ENTER/DOWN: 8.5 mm pitch
    stem = s_cylz(x, y, TACT_TOP, FRONT_IN - 0.79, 1.5)
    parts_ = [flange, stem]
    if mark in ("up", "down"):
        k = 1 if mark == "up" else -1
        tri = sg.Polygon([(x - 1.6, y - k * 0.9), (x + 1.6, y - k * 0.9), (x, y + k * 1.5)])
        parts_.append(s_poly(tri, 0.6, 1.05))
    return fuse_all(top, parts_)


def trim_stick_cap(x, y):
    """J5 trim cap: a d12 thumb disc that hides its hole, on a slim stem pressed over the 5-way's stick; 1.4 mm under the disc
    leaves room for the stick's tilt and press. Goes on from outside after the case is closed."""
    r, z0, z1 = T5_CAP_R, 1.4, 3.6
    stem = s_cylz(x, y, PCB_Z_FRONT + T5_H - 2.4, z0 + 0.01, 2.4)
    prof = cq.Workplane("XZ").moveTo(0, z0).lineTo(r - 1.2, z0).lineTo(r, z0 + 0.9).lineTo(r, z1 - 0.5).lineTo(r - 0.5, z1) \
        .lineTo(r - 1.3, z1).threePointArc((r * 0.45, z1 - 0.62), (0.6, z1 - 0.8)).lineTo(0, z1 - 0.8).close().revolve(360, (0, 0, 0), (0, 1, 0)).val()
    cap = fuse_all(prof.translate(V(x, y, 0)), [stem])
    for k in range(12):                                         # rim notches
        a_ = 2 * math.pi * k / 12
        cap = cap.cut(s_cylz(x + (r + 0.25) * math.cos(a_), y + (r + 0.25) * math.sin(a_), z0 - 0.5, z1 + 1.0, 0.6))
    return cap.cut(s_cylz(x, y, PCB_Z_FRONT + T5_H - 2.5, PCB_Z_FRONT + T5_H + 0.2, 1.3))      # socket for the stick


def led_pipe(x, y):
    """3.2 mm clear light pipe: sits 0.8 above its LED, flange retained under the face, flush with the face"""
    rod = s_cylz(x, y, PCB_Z_FRONT + 1.6, -PANEL["t"] - 0.1, LED_PIPE_R - 0.05)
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
    """J5 smoked panel: display window, LEDs (dead-front: dark until lit) and a hole for the power cap"""
    return s_poly(panel_poly(), -PANEL["t"], 0.0).cut(s_cylz(PWR[0], PWR[1], -3.0, 1.0, PWR_CAP_R + 0.25))


def gimbal_ref(sx):
    """reference only (bought gimbal): ear plate, body, dome and stick, so the case is shown complete"""
    x, y = sx * GX, GY
    ears = s_rrect(x, y, G_EAR[0], G_EAR[1], 3.0, G_FL - G_EAR[2], G_FL)
    body = s_rrect(x, y, G_W, G_H, 3.0, G_FL - G_EAR[2] - G_D, G_FL)
    dome = cq.Solid.makeSphere(13.2, V(x, y, -13.6), V(0, 0, 1), 0, 90, 360)
    stick = [s_cylz(x, y, -2.0, 14.0, 1.6), s_cylz(x, y, 10.0, 20.0, 2.9)]
    s = fuse_all(ears, [body, dome] + stick)
    for k in range(8):
        a_ = 2 * math.pi * k / 8
        s = s.cut(s_boxz(-0.35, 0.35, 2.1, 4.0, 11.0, 21.0).rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(a_)).translate(V(x, y, 0)))
    return s


def oled_ref():
    """reference only: the lit 128 x 64 area of the bought display, just under the panel"""
    return s_boxz(OX - 17.5, OX + 17.5, OY - 8.76, OY + 8.76, -1.6, -1.2)
