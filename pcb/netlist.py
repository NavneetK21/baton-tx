"""Minimal reader for KiCad's s-expression netlist (kicad-cli sch export netlist)."""
import re


def sexp(text):
    tok = re.finditer(r'\(|\)|"((?:[^"\\]|\\.)*)"|[^\s()"]+', text)
    stack, cur = [], []
    for m in tok:
        s = m.group(0)
        if s == "(":
            stack.append(cur); cur = []
        elif s == ")":
            done = cur; cur = stack.pop(); cur.append(done)
        elif s.startswith('"'):
            cur.append(m.group(1).replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(s)
    return cur[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def one(node, key, default=None):
    r = find(node, key)
    return r[0] if r else default


def read(path):
    root = sexp(open(path, encoding="utf-8").read())
    comps = []
    for c in find(one(root, "components"), "comp"):
        d = dict(ref=one(c, "ref")[1], value=one(c, "value")[1], footprint=one(c, "footprint", [None, ""])[1])
        sp = one(c, "sheetpath")
        d["sheet_names"] = one(sp, "names")[1]
        d["path"] = one(sp, "tstamps")[1] + one(c, "tstamps")[1]
        props = {one(p, "name")[1]: (one(p, "value") or [None, ""])[1] for p in find(c, "property")}
        d["props"] = props
        fields = {}
        f = one(c, "fields")
        if f:
            for fl in find(f, "field"):
                name = one(fl, "name")[1]
                val = [x for x in fl[1:] if isinstance(x, str)]
                fields[name] = val[0] if val else ""
        d["fields"] = fields
        comps.append(d)
    nets = {}
    for n in find(one(root, "nets"), "net"):
        name = one(n, "name")[1]
        nets[name] = [(one(x, "ref")[1], one(x, "pin")[1]) for x in find(n, "node")]
    return comps, nets
