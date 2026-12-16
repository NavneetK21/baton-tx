"""Export the board for Freerouting and apply the routing rules KiCad's exporter does not write:
no vias in SMD pads, In2 as a signal layer (slow nets + the In2 power areas), fast nets in their own class and fast /
Power / USB classes on F.Cu and B.Cu only. Run after pcb/route_prep.py (or with --export to run it first).
  python pcb/route_dsn.py --export
"""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if "--export" in sys.argv:
    subprocess.run(["C:/Program Files/KiCad/10.0/bin/python.exe", os.path.join(HERE, "route_prep.py")], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
DSN = os.path.join(HERE, "route", "baton.dsn")
FAST = {"USB_DP", "USB_DM", "RF_MISO", "RF_MOSI", "RF_SCK", "RF_NSS", "RF_DIO1", "RF_DIO2", "RF_DIO3", "RF_BUSY", "RF_NRESET",
        "RF_TXEN", "RF_RXEN", "INTMOD_TX", "INTMOD_RX", "SD_D0", "SD_D1", "SD_D2", "SD_D3", "SD_CK", "SD_CLK", "SD_CMD",
        "OSC_IN", "OSC_OUT", "OSC32_IN", "OSC32_OUT", "SWDIO", "SWCLK", "SWO", "NRST", "OLED_SCK", "OLED_MOSI", "AUDIO_DAC",
        "AUD_F", "AUD_INP", "AUD_INN"}
t = open(DSN, encoding="utf-8").read()
t = t.replace("  (structure\n", "  (structure\n    (control\n      (via_at_smd off)\n    )\n", 1)
t = t.replace("    (layer In2.Cu\n      (type power)", "    (layer In2.Cu\n      (type signal)")
fast = []
for m in reversed(list(re.finditer(r"\n    \(class (\S+)(.*?)\n    \)", t, re.S))):
    name, body = m.group(1), m.group(2)
    names = re.findall(r'"[^"]+"|\S+', body.split("(circuit")[0])
    keep = [n for n in names if name == "USB_90R" or n.strip('"').split("/")[-1] not in FAST]
    fast += [n for n in names if n not in keep]
    rest = "(circuit" + body.split("(circuit", 1)[1] if "(circuit" in body else ""
    if name in ("Power", "USB_90R"):
        rest = rest.replace("(circuit", "(circuit\n        (use_layer F.Cu B.Cu)", 1)
    t = t[:m.start()] + "\n    (class " + name + " " + " ".join(keep) + "\n      " + rest.strip() + "\n    )" + t[m.end():]
i = t.index("\n    (class ")
t = t[:i] + ("\n    (class FAST " + " ".join(fast) + "\n      (circuit\n        (use_via \"Via[0-3]_600:300_um\")\n"
             "        (use_layer F.Cu B.Cu)\n      )\n      (rule\n        (width 200)\n        (clearance 150)\n      )\n    )") + t[i:]
for arg in sys.argv:                                   # --width Power=400 : route a class narrower (widened again after import)
    if arg.startswith("--width="):
        cls, w = arg.split("=", 1)[1].split(":")
        m = re.search(r"\n    \(class " + cls + r" .*?\(rule\s*\(width (\d+)", t, re.S)
        if m:
            t = t[:m.start(1)] + w + t[m.end(1):]; print("class", cls, "routed at width", w, "um")
open(DSN, "w", encoding="utf-8", newline="\n").write(t)
print("DSN ready:", len(fast), "fast nets on F.Cu/B.Cu | use_layer:", t.count("use_layer"), "| via_at_smd off:", "via_at_smd off" in t,
      "| fixed items:", t.count("(type fix)"))
