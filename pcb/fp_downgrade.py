"""Copy kicad/baton.pretty into a folder KiCad 7 pcbnew can read (drops KiCad 8-10 only fields and footprint-level zones).
  python3 pcb/fp_downgrade.py kicad/baton.pretty /tmp/k7/baton.pretty   (only needed when building the board with KiCad 7)"""
import re, sys, os, glob
def conv(t):
    t = re.sub(r'\(version \d+\)', '(version 20221018)', t, count=1)
    t = re.sub(r'\s*\(generator_version "[^"]*"\)', '', t)
    t = re.sub(r'\s*\(embedded_fonts (yes|no)\)', '', t)
    t = re.sub(r'\(uuid "?([0-9a-fA-F-]+)"?\)', r'(tstamp \1)', t)
    t = t.replace('(hide yes)', 'hide').replace('(hide no)', '')
    # properties: Reference / Value -> fp_text; others dropped
    def prop(m):
        name, val, body = m.group(1), m.group(2), m.group(3)
        if name in ("Reference", "Value"):
            kind = "reference" if name == "Reference" else "value"
            body = re.sub(r'\s*\(unlocked yes\)', '', body)
            return f'(fp_text {kind} "{val}"{body})'
        return ''
    out, i = [], 0
    pat = re.compile(r'\(property "([^"]+)" "([^"]*)"')
    while True:
        m = pat.search(t, i)
        if not m:
            out.append(t[i:]); break
        out.append(t[i:m.start()])
        depth, j = 0, m.start()
        while True:
            c = t[j]
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        whole = t[m.start():j + 1]
        mm = re.match(r'\(property "([^"]+)" "([^"]*)"(.*)\)$', whole, re.S)
        out.append(prop(mm))
        i = j + 1
    t = "".join(out)
    t = re.sub(r'\(fp_text (reference|value|user) "([^"]*)"\s*\(at ([^)]*)\)\s*\(layer "([^"]+)"\)', r'(fp_text \1 "\2" (at \3) (layer "\4")', t)
    t = re.sub(r'\s*\(layer "[^"]+"\)\s*\(tstamp [0-9a-f-]+\)\s*\(effects', lambda m: m.group(0), t)
    t = re.sub(r'\(attr ([^)]*)\)', lambda m: '(attr ' + m.group(1).replace('allow_missing_courtyard', '').replace('dnp', '') + ')', t)
    t = re.sub(r'\s*\(sheetname "[^"]*"\)|\s*\(sheetfile "[^"]*"\)|\s*\(teardrops[^)]*\)\)?', '', t)
    t = re.sub(r'\(fill (yes|no)\)', lambda m: '(fill solid)' if m.group(1) == 'yes' else '(fill none)', t)
    t = re.sub(r'\s*\(duplicate_pad_numbers_are_jumpers [a-z]+\)', '', t)
    L = t.split("\n"); out=[]; skip=False; d=0
    for l in L:
        if not skip and l.startswith("\t(zone") and not l.startswith("\t(zone_"):
            skip=True; d=0
        if skip:
            d += l.count("(") - l.count(")")
            if d <= 0: skip=False
            continue
        out.append(l)
    return "\n".join(out)
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
for f in glob.glob(os.path.join(src, "*.kicad_mod")):
    open(os.path.join(dst, os.path.basename(f)), "w").write(conv(open(f).read()))
