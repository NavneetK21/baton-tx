# Baton TX

A pocket-class ExpressLRS 2.4 GHz FPV radio transmitter, designed and made in India by Elyvate Technologies.
Target cost about ₹5,000 per unit in a 100-unit batch.

![Baton TX, front](docs/images/top.jpg)

## Status

| Part | Revision | State |
|---|---|---|
| Enclosure CAD | rev G | Fit-checked: no part overlaps; folding antenna clears both shells and the door from 0° to 180° |
| Main board schematic | rev A3 | 195 parts, 143 nets; KiCad's netlist matches the intended netlist (0 mismatches) |
| Main board PCB | – | **Next step** (see [CLAUDE.md](CLAUDE.md)) |
| Firmware | – | EdgeTX board target on the STM32H563 (EdgeTX supports H562/563 from v2.11) + ExpressLRS on the ESP32/E28 |

The renders in `docs/images` were made before the rename, so the face and door still read "GARUD".
They will be redone once the PCB is laid out.

## What's inside

- **One custom 4-layer PCB**, an inverted T about 152 × 87 mm (76 cm²). The stem runs between the gimbals, the bar under them.
  - Front (all SMT): 1.54" OLED on a header, 4 menu keys, scroll wheel encoder with a mouse-style click (ENTER),
    8 trim tacts, 2 pots, lit power button (red/green LED under a light-pipe cap), top USB-C (data) and 3.5 mm trainer jack,
    bottom USB-C (charge, faces down), STM32H563VGT6, ESP32-WROOM-32E, E28-2G4M27SX, microSD, charger and power.
  - Back: 18650 dual SMD holder, XT60PT-M (through a hole in the back shell), 6 JST-XH sockets for the shoulder switches.
- **Wired to the board:** 2 BetaFPV hall gimbals (JST-SH) and 6 shoulder switches (2 slides, 4 push; JST-XH).
- **Antenna:** RadioMaster U.FL 2.4 GHz T-antenna (95 mm lead) plugged straight into the E28, inside a printed T-paddle
  that folds flat onto the back like the RadioMaster Pocket's. No RF trace on the main board.
- **Case:** two shells split at mid-thickness, every opening a notch to the split, so both shells come out of two-part moulds
  with no side actions. Six snaps and four M2 screws.

| | |
|---|---|
| ![Board plan](docs/images/board_plan.png) | ![X-ray](docs/images/xray_front.jpg) |
| ![Top edge](docs/images/top_edge.jpg) | ![Back, antenna folded](docs/images/back_antenna_folded.jpg) |

## Repository layout

```
cad/            Enclosure CAD (CadQuery). layout.py is the single source of truth for every part position.
  geom.py         body outline, wings, crown profile
  layout.py       component placement, board outline (PCB_POLY), holes, keep-outs
  shells.py       front/back shells, door, caps, wheel, antenna paddle
  build.py        builds every part -> cad/out/*.step, *.stl
  check.py        interference check (components, shells, parts) -> cad/out/fitcheck.json
  fit2.py         running clearances, snap flex, antenna fold sweep -> cad/out/fit2.json
  render/         Blender renders, X-ray renders, 2D board plan
schematic/      Schematic generator (gen.py) and netlist checker (verify.py). Edit gen.py, not the .kicad_sch files.
kicad/          Generated KiCad project: schematic sheets, BOM, STM32 pin map, schematic PDF. The PCB goes here.
pcb/            Mechanical hand-off for the PCB layout: outline, holes, placement of every case-fixed part
docs/images/    Renders and board plan
```

## Regenerate

```bash
pip install -r requirements.txt          # KiCad 10 (kicad-cli) for the schematic checks and PCB work

# enclosure
cd cad && python3 build.py && python3 check.py && python3 fit2.py

# schematic (deterministic UUIDs: regenerating keeps the link to the PCB)
python3 schematic/gen.py
kicad-cli sch export netlist -o kicad/net.net kicad/baton_main.kicad_sch
python3 schematic/verify.py               # must print "mismatches: 0"

# PCB mechanical data (after any change to cad/layout.py)
python3 pcb/export_mech.py
```

## Sourcing

Parts are chosen to be stocked by Indian shops (Robu, Robocraze, Evelta, Probots, Hubtronics) where possible,
with LCSC for the STM32H563, charger IC and OLED panel. The BOM is `kicad/baton_main_BOM.csv`.

Plan, costs and decisions: https://claude.ai/artifact/V3wCMkropcqSjFQPd2zWoH
