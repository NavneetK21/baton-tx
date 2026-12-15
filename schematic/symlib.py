"""Embedded KiCad symbols for the Baton TX main board (KiCad 7 s-expression format).
Every symbol keeps its pins on the left/right sides so net labels run horizontally."""
import json

G = 2.54


def _f(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def _q(s):
    return '"' + str(s).replace('"', "'") + '"'


class Sym:
    def __init__(self, name, ref, pins, body, hide_names=False, hide_nums=False, power=False, footprint="", value=None):
        self.name, self.ref, self.pins, self.body = name, ref, pins, body
        self.hide_names, self.hide_nums, self.power = hide_names, hide_nums, power
        self.footprint, self.value = footprint, value or name
        xs = [p["x"] for p in pins] + [b[1] for b in body if b[0] == "rect"] + [b[3] for b in body if b[0] == "rect"]
        ys = [p["y"] for p in pins] + [b[2] for b in body if b[0] == "rect"] + [b[4] for b in body if b[0] == "rect"]
        self.xmin, self.xmax = min(xs + [0]), max(xs + [0])
        self.ymin, self.ymax = min(ys + [0]), max(ys + [0])

    def pin(self, num):
        for p in self.pins:
            if p["num"] == str(num):
                return p
        raise KeyError(f"{self.name} has no pin {num}")

    def sexpr(self):
        fl = " (power)" if self.power else ""
        pn = "(pin_names (offset 0) hide)" if self.hide_names else "(pin_names (offset 1.016))"
        pnum = " (pin_numbers hide)" if self.hide_nums else ""
        top = self.ymax + 2.0
        bot = self.ymin - 2.0
        o = [f'(symbol "baton:{self.name}"{fl}{pnum} {pn} (in_bom {"no" if self.power else "yes"}) (on_board {"no" if self.power else "yes"})']
        if self.power:
            o.append(f'(property "Reference" "#PWR" (at 0 -5.08 0) (effects (font (size 1.27 1.27)) hide))')
            o.append(f'(property "Value" {_q(self.value)} (at 0 {_f(3.556 if self.ymin >= -0.1 else -3.81)} 0) (effects (font (size 1.27 1.27))))')
        else:
            o.append(f'(property "Reference" {_q(self.ref)} (at 0 {_f(top)} 0) (effects (font (size 1.27 1.27))))')
            o.append(f'(property "Value" {_q(self.value)} (at 0 {_f(bot)} 0) (effects (font (size 1.27 1.27))))')
        o.append(f'(property "Footprint" {_q(self.footprint)} (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
        o.append('(property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
        g = []
        for b in self.body:
            if b[0] == "rect":
                g.append(f'(rectangle (start {_f(b[1])} {_f(b[2])}) (end {_f(b[3])} {_f(b[4])}) (stroke (width 0.254) (type default)) (fill (type {b[5] if len(b) > 5 else "background"})))')
            elif b[0] == "poly":
                pts = " ".join(f"(xy {_f(x)} {_f(y)})" for x, y in b[1])
                g.append(f'(polyline (pts {pts}) (stroke (width {b[2] if len(b) > 2 else 0.254}) (type default)) (fill (type {b[3] if len(b) > 3 else "none"})))')
            elif b[0] == "circle":
                g.append(f'(circle (center {_f(b[1])} {_f(b[2])}) (radius {_f(b[3])}) (stroke (width 0.254) (type default)) (fill (type none)))')
            elif b[0] == "text":
                g.append(f'(text {_q(b[1])} (at {_f(b[2])} {_f(b[3])} 0) (effects (font (size 1.0 1.0))))')
        o.append(f'(symbol "{self.name}_0_1" ' + " ".join(g) + ")")
        ps = []
        for p in self.pins:
            hide = " hide" if p.get("hide") else ""
            ps.append(f'(pin {p["type"]} line (at {_f(p["x"])} {_f(p["y"])} {p["ang"]}) (length {_f(p["len"])}){hide} '
                      f'(name {_q(p["name"])} (effects (font (size 1.016 1.016)))) (number {_q(p["num"])} (effects (font (size 1.016 1.016)))))')
        o.append(f'(symbol "{self.name}_1_1" ' + " ".join(ps) + ")")
        o.append(")")
        return "\n    ".join(o)


def P(num, name, x, y, ang, typ="passive", length=G, hide=False):
    return dict(num=str(num), name=name, x=x, y=y, ang=ang, type=typ, len=length, hide=hide)


# ---------------------------------------------------------------- generic IC: pins on left/right, groups separated by None
def ic(name, ref, left, right, footprint="", min_w=10.16, value=None):
    def h(lst):
        return len(lst)
    n = max(h(left), h(right))
    lname = max([len(p[1]) for p in left if p] + [0])
    rname = max([len(p[1]) for p in right if p] + [0])
    w = max(min_w, (lname + rname) * 1.0 + 6.0)
    w = round(w / G + 0.49) * G
    top = (n - 1) * G / 2
    top = round(top / G + 0.49) * G
    pins = []
    for i, p in enumerate(left):
        if p:
            pins.append(P(p[0], p[1], -w / 2 - G, top - i * G, 0, p[2] if len(p) > 2 else "passive"))
    for i, p in enumerate(right):
        if p:
            pins.append(P(p[0], p[1], w / 2 + G, top - i * G, 180, p[2] if len(p) > 2 else "passive"))
    yb = top - (n - 1) * G - G
    body = [("rect", -w / 2, top + G, w / 2, yb)]
    return Sym(name, ref, pins, body, footprint=footprint, value=value)


# ---------------------------------------------------------------- two-pin parts (pin 1 left, 2 right unless noted)
def two_pin(name, ref, kind, footprint=""):
    L = 3.81
    body = []
    p1, p2 = P(1, "1", -L, 0, 0, length=1.27), P(2, "2", L, 0, 180, length=1.27)
    if kind == "R":
        body = [("rect", -1.778, 0.762, 1.778, -0.762, "none")]
    elif kind == "C":
        body = [("poly", [(-0.508, 1.524), (-0.508, -1.524)], 0.3), ("poly", [(0.508, 1.524), (0.508, -1.524)], 0.3),
                ("poly", [(-2.54, 0), (-0.508, 0)], 0.15), ("poly", [(0.508, 0), (2.54, 0)], 0.15)]
    elif kind == "L":
        body = [("poly", [(-2.54, 0), (-1.9, 0.6), (-1.27, 0), (-0.63, 0.6), (0, 0), (0.63, 0.6), (1.27, 0), (1.9, 0.6), (2.54, 0)], 0.254)]
    elif kind == "FB":
        body = [("rect", -1.778, 0.889, 1.778, -0.889, "outline"), ("text", "FB", 0, 1.9)]
    elif kind == "F":
        body = [("rect", -1.778, 0.635, 1.778, -0.635, "none"), ("poly", [(-2.54, 0), (2.54, 0)], 0.15)]
    elif kind in ("D", "DS", "TVS", "LED"):
        # pin 2 = anode on the left, pin 1 = cathode on the right (KiCad convention 1 = K)
        p1, p2 = P(1, "K", L, 0, 180, length=1.27), P(2, "A", -L, 0, 0, length=1.27)
        body = [("poly", [(-1.27, 1.27), (-1.27, -1.27), (1.27, 0), (-1.27, 1.27)], 0.254), ("poly", [(1.27, 1.27), (1.27, -1.27)], 0.254),
                ("poly", [(-2.54, 0), (2.54, 0)], 0.15)]
        if kind == "DS":
            body.append(("poly", [(1.27, 1.27), (1.8, 1.27)], 0.254)); body.append(("poly", [(1.27, -1.27), (0.74, -1.27)], 0.254))
        if kind == "TVS":
            body.append(("poly", [(1.27, 1.27), (0.74, 1.6)], 0.254)); body.append(("poly", [(1.27, -1.27), (1.8, -1.6)], 0.254))
        if kind == "LED":
            body.append(("poly", [(0.0, 1.8), (1.0, 2.8)], 0.15)); body.append(("poly", [(0.8, 1.6), (1.8, 2.6)], 0.15))
    elif kind == "X2":
        body = [("rect", -0.762, 1.524, 0.762, -1.524, "none"), ("poly", [(-1.524, 1.27), (-1.524, -1.27)], 0.3),
                ("poly", [(1.524, 1.27), (1.524, -1.27)], 0.3)]
    elif kind == "SW":
        body = [("circle", -1.524, 0, 0.4), ("circle", 1.524, 0, 0.4), ("poly", [(-1.524, 0.6), (1.524, 1.3)], 0.254),
                ("poly", [(0, 1.0), (0, 2.2)], 0.254), ("poly", [(-1.0, 2.2), (1.0, 2.2)], 0.254)]
    elif kind == "TP":
        p1 = P(1, "1", -L, 0, 0, length=1.27)
        return Sym(name, ref, [p1], [("circle", -1.778, 0, 0.6)], hide_names=True, hide_nums=True, footprint=footprint)
    return Sym(name, ref, [p1, p2], body, hide_names=True, hide_nums=True, footprint=footprint)


def mosfet(name, ref, ptype=False, footprint="Package_TO_SOT_SMD:SOT-23"):
    pins = [P(1, "G", -5.08, 0, 0, length=2.54), P(3, "D", 5.08, 2.54, 180, length=2.54), P(2, "S", 5.08, -2.54, 180, length=2.54)]
    arrow = [(0.9, 0), (1.9, 0.5), (1.9, -0.5), (0.9, 0)] if not ptype else [(2.2, 0), (1.2, 0.5), (1.2, -0.5), (2.2, 0)]
    body = [("poly", [(-2.54, 0), (-0.25, 0)], 0.254), ("poly", [(-0.25, 1.6), (-0.25, -1.6)], 0.254),
            ("poly", [(0.5, 1.9), (0.5, 1.0)], 0.3), ("poly", [(0.5, 0.45), (0.5, -0.45)], 0.3), ("poly", [(0.5, -1.0), (0.5, -1.9)], 0.3),
            ("poly", [(0.5, 1.45), (2.54, 1.45), (2.54, 2.54)], 0.254), ("poly", [(0.5, -1.45), (2.54, -1.45), (2.54, -2.54)], 0.254),
            ("poly", [(0.5, 0), (2.54, 0), (2.54, -1.45)], 0.254), ("poly", arrow, 0.15, "outline"), ("circle", 1.0, 0, 2.6)]
    return Sym(name, ref, pins, body, hide_names=False, hide_nums=True, footprint=footprint)


def bat54c(footprint="Package_TO_SOT_SMD:SOT-23"):
    pins = [P(1, "A1", -5.08, 1.27, 0), P(2, "A2", -5.08, -1.27, 0), P(3, "K", 5.08, 0, 180)]
    body = [("rect", -2.54, 2.54, 2.54, -2.54, "background"), ("text", "2xD", 0, 0)]
    return Sym("BAT54C", "D", pins, body, footprint=footprint)


def crystal4(footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm"):
    pins = [P(1, "X1", -5.08, 0, 0, length=2.54), P(3, "X2", 5.08, 0, 180, length=2.54),
            P(2, "GND", -5.08, -2.54, 0, length=2.54), P(4, "GND", 5.08, -2.54, 180, length=2.54)]
    body = [("rect", -0.762, 1.524, 0.762, -1.524, "none"), ("poly", [(-1.524, 1.27), (-1.524, -1.27)], 0.3),
            ("poly", [(1.524, 1.27), (1.524, -1.27)], 0.3), ("poly", [(-2.54, 0), (-1.524, 0)], 0.15), ("poly", [(1.524, 0), (2.54, 0)], 0.15),
            ("poly", [(-2.54, -2.54), (2.54, -2.54)], 0.1)]
    return Sym("Crystal_GND24", "Y", pins, body, hide_names=True, footprint=footprint)


def pot(footprint="Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Vertical"):
    pins = [P(1, "1", -5.08, 0, 0, length=1.27), P(3, "3", 5.08, 0, 180, length=1.27), P(2, "W", 5.08, -2.54, 180, length=1.27)]
    body = [("rect", -2.54, 0.762, 2.54, -0.762, "none"), ("poly", [(-3.81, 0), (-2.54, 0)], 0.15), ("poly", [(2.54, 0), (3.81, 0)], 0.15),
            ("poly", [(3.81, -2.54), (0, -2.54), (0, -0.9)], 0.15), ("poly", [(-0.5, -1.5), (0, -0.9), (0.5, -1.5)], 0.15)]
    return Sym("Pot", "RV", pins, body, hide_names=True, hide_nums=True, footprint=footprint)


def conn(n, footprint):
    pins = [P(i + 1, str(i + 1), 5.08, (n - 1) * G / 2 - i * G, 180, length=2.54) for i in range(n)]
    top = (n - 1) * G / 2 + 1.27
    body = [("rect", -1.27, top, 2.54, -top, "background")]
    return Sym(f"Conn_01x{n:02d}", "J", pins, body, hide_names=True, footprint=footprint)


def power_sym(net, gnd=False):
    if gnd:
        body = [("poly", [(0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27)], 0)]
        pin = P(1, net, 0, 0, 270, "power_in", length=0, hide=True)
    else:
        body = [("poly", [(-0.762, 1.27), (0, 2.54), (0.762, 1.27)], 0), ("poly", [(0, 0), (0, 2.54)], 0)]
        pin = P(1, net, 0, 0, 90, "power_in", length=0, hide=True)
    s = Sym(f"PWR_{net.replace('+', 'P')}", "#PWR", [pin], body, power=True, value=net)
    s.ymin = -2.54 if gnd else 0
    return s


def pwr_flag():
    pin = P(1, "pwr", 0, 0, 90, "power_out", length=0, hide=False)
    body = [("poly", [(0, 0), (0, 1.27), (-1.016, 1.905), (0, 2.54), (1.016, 1.905), (0, 1.27)], 0)]
    s = Sym("PWR_FLAG", "#FLG", [pin], body, power=True, value="PWR_FLAG")
    return s
