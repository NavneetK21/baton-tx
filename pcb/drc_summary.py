"""Summarise a kicad-cli DRC text report: one line per violation, grouped by type."""
import re, sys, collections
txt = open(sys.argv[1], encoding="utf-8", errors="replace").read()
skip = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else set()
items = re.findall(r"^\[(\w+)\]: (.*?)\n((?:    .*\n)+)", txt, re.M)
by = collections.defaultdict(list)
for k, desc, body in items:
    locs = [re.sub(r"\s+", " ", l.strip()) for l in body.splitlines() if l.strip().startswith("@")]
    by[k].append(desc.split("(")[0].strip() + " | " + " | ".join(locs))
for k in sorted(by):
    print(f"== {k}: {len(by[k])}")
    if k in skip:
        continue
    for line in sorted(set(by[k])):
        print("  ", line[:260])
