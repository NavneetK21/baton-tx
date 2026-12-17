"""Rev J: marked solder pads for every wired part (owner: no connectors).
Writes kicad/baton.pretty/WirePads_*.kicad_mod. Drawn on the front layers; the board flips them to the back.
Each pad's net name is printed on the silkscreen beside it; pad numbers match the schematic symbols (schematic/gen.py, PADS())."""
import os, uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "baton.pretty")
NS = uuid.UUID("0b7a1d52-8f3e-4c55-9f61-7a2b3c4d5e6f")
SIG = dict(pitch=2.54, w=1.6, h=2.4)          # hand-solder pads for 26-30 AWG switch and gimbal wires
BAT = dict(pitch=4.0, w=2.8, h=3.0)           # 20 AWG pack leads
PADS = {
    "WirePads_SE_1x03": (["SE1", "GND", "SE2"], SIG, "SE 3-position toggle"),
    "WirePads_SA_SB_1x04": (["SA", "GND", "SB", "GND"], SIG, "SA momentary + SB latching push switches"),
    "WirePads_SF_1x03": (["SF1", "GND", "SF2"], SIG, "SF 3-position toggle"),
    "WirePads_SC_1x02": (["SC", "GND"], SIG, "SC latching push switch"),
    "WirePads_GimbalL_1x04": (["3V3A", "GND", "LX", "LY"], SIG, "left gimbal pots (both reds on 3V3A, both browns on GND)"),
    "WirePads_GimbalR_1x04": (["3V3A", "GND", "RX", "RY"], SIG, "right gimbal pots (both reds on 3V3A, both browns on GND)"),
    "WirePads_Battery_1x02": (["BAT+", "BAT-"], BAT, "2S pack leads from the bay contacts"),
    "WirePads_BatMid_1x01": (["MID"], dict(BAT, w=3.0), "2S pack mid tap (balance lead)"),
}


def f(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def footprint(name, names, d, descr):
    u = lambda *k: str(uuid.uuid5(NS, "/".join((name,) + tuple(map(str, k)))))
    n, p, w, h = len(names), d["pitch"], d["w"], d["h"]
    xs = [(i - (n - 1) / 2) * p for i in range(n)]
    x0, x1 = xs[0] - w / 2, xs[-1] + w / 2
    txt_len = max(len(s) for s in names) * 0.75 + 0.3
    top = -h / 2 - 0.5 - txt_len                     # names stand above the pads, reading upwards
    L = [f'(footprint "{name}" (version 20221018) (generator pcbnew) (layer "F.Cu")',
         f'  (descr "Baton TX rev J marked wire pads: {descr}. Pad names on the silkscreen. pcb/make_wirepads.py")',
         '  (tags "solder pads wire") (attr smd exclude_from_pos_files exclude_from_bom)',
         f'  (fp_text reference "REF**" (at {f(x0 - 0.6)} 0 90) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))) (tstamp "{u("ref")}"))',
         f'  (fp_text value "{name}" (at 0 {f(h / 2 + 1.2)}) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))) (tstamp "{u("val")}"))']
    for i, (x, nm) in enumerate(zip(xs, names)):
        L.append(f'  (fp_text user "{nm}" (at {f(x)} {f(-h / 2 - 0.5)} 90) (layer "F.SilkS") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.13)) (justify left)) (tstamp "{u("t", i)}"))')
    L.append(f'  (fp_rect (start {f(x0 - 0.3)} {f(-h / 2 - 0.3)}) (end {f(x1 + 0.3)} {f(h / 2 + 0.3)}) (stroke (width 0.1) (type default)) '
             f'(fill none) (layer "F.Fab") (tstamp "{u("fab")}"))')
    L.append(f'  (fp_rect (start {f(x0 - 1.4)} {f(top - 0.2)}) (end {f(x1 + 0.5)} {f(h / 2 + 0.5)}) (stroke (width 0.05) (type default)) '
             f'(fill none) (layer "F.CrtYd") (tstamp "{u("crt")}"))')
    for i, x in enumerate(xs):
        L.append(f'  (pad "{i + 1}" smd roundrect (at {f(x)} 0) (size {f(w)} {f(h)}) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.15) '
                 f'(tstamp "{u("pad", i)}"))')
    L.append(")")
    open(os.path.join(OUT, name + ".kicad_mod"), "w", newline="\n").write("\n".join(L) + "\n")


for nm, (names, d, descr) in PADS.items():
    footprint(nm, names, d, descr)
    print("wrote", nm)
