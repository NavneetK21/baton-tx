"""Compare KiCad's own netlist (kicad-cli export) with the netlist the generator intended."""
import json, re, sys, collections, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad"))
txt = open("net.net").read()
# KiCad 10 writes one token per line; normalise to the KiCad 7 single-line layout the regex expects.
txt = re.sub(r'\s+\)', ')', re.sub(r'\(\s+', '(', re.sub(r'\s+', ' ', txt)))
nets = {}
for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)\)\s*(?=\(net \(code|\)\s*\)\s*$)', txt, re.S):
    name, body = m.group(1), m.group(2)
    nodes = set(re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', body))
    nets[name] = nodes
want = {k: set(map(tuple, v)) for k, v in json.load(open("intended_netlist.json")).items()}
by_nodes = {frozenset(v): k for k, v in nets.items()}
bad = 0
for n, nodes in want.items():
    kn = by_nodes.get(frozenset(nodes))
    if kn is None:
        # find kicad nets touching these nodes
        hits = {k for k, v in nets.items() if v & nodes}
        print("MISMATCH", n, "->", hits); bad += 1
real = {k: v for k, v in nets.items() if not k.startswith("unconnected-")}
extra = [k for k, v in real.items() if frozenset(v) not in {frozenset(x) for x in want.values()}]
print("kicad nets:", len(nets), "connected:", len(real), "intended:", len(want), "mismatches:", bad, "unexpected kicad nets:", extra[:10])
nc = [k for k in nets if k.startswith("unconnected-")]
print("unconnected pins (intended NC):", len(nc))
