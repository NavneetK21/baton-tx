"""Read pads, courtyard and fab extents straight from .kicad_mod files (no pcbnew needed)."""
import math, os
from netlist import sexp, find, one

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.environ.get("KICAD10_FOOTPRINT_DIR", "C:/Program Files/KiCad/10.0/share/kicad/footprints")
BATON = os.path.join(HERE, "..", "kicad", "baton.pretty")
_cache = {}


def path_of(fpid):
    lib, name = fpid.split(":")
    return os.path.join(BATON if lib == "baton" else os.path.join(STOCK, lib + ".pretty"), name + ".kicad_mod")


def _pts(item):
    k = item[0]
    if k in ("fp_line", "fp_rect"):
        s, e = one(item, "start"), one(item, "end")
        return [(float(s[1]), float(s[2])), (float(e[1]), float(e[2]))]
    if k == "fp_arc":
        return [(float(one(item, n)[1]), float(one(item, n)[2])) for n in ("start", "mid", "end")]
    if k == "fp_circle":
        c, e = one(item, "center"), one(item, "end")
        cx, cy = float(c[1]), float(c[2]); r = math.hypot(float(e[1]) - cx, float(e[2]) - cy)
        return [(cx - r, cy - r), (cx + r, cy + r)]
    if k == "fp_poly":
        return [(float(x[1]), float(x[2])) for x in find(one(item, "pts"), "xy")]
    return []


def bbox(points):
    if not points:
        return None
    xs, ys = zip(*points)
    return (min(xs), min(ys), max(xs), max(ys))


def geom(fpid):
    if fpid in _cache:
        return _cache[fpid]
    root = sexp(open(path_of(fpid), encoding="utf-8").read())
    layers = {"F.CrtYd": [], "F.Fab": [], "F.SilkS": []}
    for it in root:
        if isinstance(it, list) and it and it[0] in ("fp_line", "fp_rect", "fp_arc", "fp_circle", "fp_poly"):
            ly = one(it, "layer")
            if ly and ly[1] in layers:
                layers[ly[1]] += _pts(it)
    pads = []
    for p in find(root, "pad"):
        at = one(p, "at"); sz = one(p, "size")
        x, y = float(at[1]), float(at[2]); rot = float(at[3]) if len(at) > 3 else 0.0
        w, h = float(sz[1]), float(sz[2])
        if round(rot) % 180 == 90:
            w, h = h, w
        drill = one(p, "drill")
        pads.append(dict(num=p[1], kind=p[2], x=x, y=y, w=w, h=h, drill=float(drill[1]) if drill and len(drill) > 1 and drill[1] != "oval" else (float(drill[2]) if drill and len(drill) > 2 else 0.0)))
    pad_pts = [(q["x"] - q["w"] / 2, q["y"] - q["h"] / 2) for q in pads] + [(q["x"] + q["w"] / 2, q["y"] + q["h"] / 2) for q in pads]
    g = dict(pads=pads, crtyd=bbox(layers["F.CrtYd"]) or bbox(pad_pts), fab=bbox(layers["F.Fab"]) or bbox(pad_pts),
             padbox=bbox(pad_pts), tht=any(q["kind"] == "thru_hole" for q in pads))
    _cache[fpid] = g
    return g


if __name__ == "__main__":
    import sys
    for f in sys.argv[1:]:
        g = geom(f)
        print(f, "crtyd", g["crtyd"], "fab", g["fab"], "tht", g["tht"])
        for q in g["pads"][:40]:
            print("   ", q)
