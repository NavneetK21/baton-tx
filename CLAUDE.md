# Baton TX – notes for Claude Code

Baton TX is a pocket-class ExpressLRS 2.4 GHz FPV transmitter (see README.md). The enclosure (rev J3, branch `case/rev-j`) and the
main-board schematic (rev B1) are done. **The current job is the main-board PCB layout in KiCad**, made from the
schematic in `kicad/` and fitted to the rev J board in `pcb/rev_j/` (the older files directly in `pcb/` are for the rev H board).

## Ground rules

- `cad/layout.py` is the source of truth for every mechanical position. The PCB must match it.
  If a case-fixed part has to move, change `cad/layout.py`, re-run `cd cad && python3 build.py && python3 check.py && python3 fit2.py`
  (needs CadQuery) and `python3 pcb/export_mech.py`, and say so in the commit message. Never move one silently.
- The schematic is generated. Edit `schematic/gen.py`, then:
  `python3 schematic/gen.py && kicad-cli sch export netlist -o kicad/net.net kicad/baton_main.kicad_sch && python3 schematic/verify.py`
  and keep "mismatches: 0". Symbol UUIDs are deterministic, so regenerating keeps the PCB's link to the schematic.
- Units are mm. Keep the KiCad project in `kicad/` (the PCB file is `kicad/baton_main.kicad_pcb`).
- Board: FR-4, 1.6 mm, **4 layers** (owner's decision). Use the fab's standard 4-layer stackup (e.g. JLCPCB JLC04161H-7628)
  and its impedance calculator:
  - F.Cu: all parts, most signals, short power runs
  - In1.Cu: **solid GND**, no tracks, no splits
  - In2.Cu: power planes/islands (VSYS, +3V3, +3V3_RF, +3V3A) and a few signals if really needed
  - B.Cu: signals that must cross (the ESP bus), plus GND pour; the back carries only the battery holder BT1 and the wire pads P1–P6
  Fab limits: 0.15 mm track/space, 0.3 mm drill / 0.6 mm via pad (no blind/buried vias).
- Wired parts (shoulder switches, gimbals, speaker) solder to marked pads, **no connectors** (owner, rev J).
  Pad footprints: `pcb/make_wirepads.py` → `kicad/baton.pretty/WirePads_*` (net names on the silkscreen).
- Vendor datasheets go in `docs/datasheets/` (git-ignored; the owner supplies them, e.g. the EBYTE E28 user manual).

## KiCad 10

- The project files were generated in KiCad 7 format; KiCad 10 upgrades them when saved. Commit the upgraded files.
  `schematic/gen.py` still writes KiCad 7 format, which KiCad 10 opens fine.
- Headless work: `kicad-cli` for DRC/ERC and every export (Gerber, drill, BOM, CPL, STEP, 3D render).
  For placement and board setup, use KiCad's bundled `pcbnew` Python module (still present in KiCad 10, removed in 11)
  or edit `baton_main.kicad_pcb` directly. The IPC API only works with the KiCad GUI running.
- "Update PCB from Schematic" (F8) is a GUI step: ask the owner to run it and save, then continue from the saved file.

## Coordinates

CAD: x right, y **up**, seen from the front; origin = top-centre of the case. KiCad: y down.
`pcb/export_mech.py` puts the CAD origin at KiCad (148.5, 60):  `kicad_x = 148.5 + x_cad`, `kicad_y = 60 − y_cad`.

## Hand-off files (rev J)

| File | Use |
|---|---|
| `pcb/rev_j/board_in_case.json` | Board outline and cut-outs (CAD and KiCad coordinates), wire pads P1–P6, battery holder tabs and holes, ESP32 position and antenna keep-out. |
| `pcb/rev_j/board_in_case.dxf` | Same outline + holes in CAD coordinates; import onto Edge.Cuts with offset (148.5, 60). |
| `pcb/rev_j/board_front.png`, `board_back.png` | Drawings of both sides with every fixed part, pad and wire route. Made by `pcb/rev_j_board_in_case.py`. |
| `pcb/rev_j/board_area.*` | The raw board area the shells leave (no wire room); `pcb/rev_j_area.py`. |
| `cad/layout.py` | Fixed part positions (`C` list): keys, pots, trims, ports, E28, OLED, ESP and more. |

The board edge stays 1.5 mm off every wall, cage and boss, and the gimbal cut-outs are 2 mm bigger than the frames: room for the wires.
`pcb/board_outline.*`, `pcb/placement.csv` and `pcb/placement_guide.dxf` are the rev H board and are out of date.

Parts in `cad/layout.py` are case-fixed: the case is built around that spot (a key cap, port opening, boss or socket clearance sits there):
place the footprint so the **body centre** lands on the given point, within ±0.2 mm. Everything else is free.

## Mechanical limits

- **Front (component side):** 7.9 mm from board to the front shell, but inside the OLED rectangle
  (43 × 37.5 mm centred at KiCad (148.5, 86.7)) parts must be **≤ 3.1 mm** tall; the module sits on a 3.5 mm header spacer.
  The E28 (U9) lives under the display; the top USB-C (J3) sits under it too, so it must be mid-mount.
- **Back:** only the battery holder BT1 and the wire pads P1–P6. (U8, the ESP32, is on the front at KiCad (213.5, 140.0), antenna pointing down.)
  **BT1 = Keystone 1048** dual-18650 SMT holder (owner), centred at CAD (0, −48) = KiCad (148.5, 108), long axis along y:
  body 77.1 × 39.78 × 14.86 mm, tabs 7.34 × 6.35 over 86.0 mm, A+ (BAT+) and B− (BAT−) at the bottom end, A− and B+ (mid tap)
  at the top. Its 2 locating pegs and polarity peg need NPTH holes (`board_in_case.json` → `battery_holder`): keep front parts 1 mm off them.
  Check the peg positions against Keystone's CAD model before ordering boards. Tracks under the holder are fine.
  No through-hole part sits under the holder (SW1 and J4 are SMD for that reason). The back-shell bay becomes a pocket for holder + cells (3D pending).
- **Holes:** 4 × M2 case screws at CAD (±26.5, −26) and (±33, −70), drill 2.4 mm, keep copper and parts clear for Ø6.6 mm on the front and Ø7.0 mm on the back
  (the shell bosses clamp the board there). 2 × locating-pin holes, drill 2.0 mm, Ø4.6 mm clear on the front.
- The outline already contains the snap notches, the gimbal cut-outs and the U.FL coax notch at the top edge (x 19).
- USB-C mouths (J3 top, at CAD x −21 so its slot clears the holder tab; J1 bottom), the microSD (J5) and the jack barrel (J6, bottom) sit flush with the board edge, facing outward.

## Footprints to create (`kicad/baton.pretty`, add it to `kicad/fp-lib-table` as `baton` → `${KIPRJMOD}/baton.pretty`)

Check KiCad's stock libraries first and reuse a stock footprint if one fits (then update the name in `schematic/gen.py`).

| Footprint | Ref | Notes |
|---|---|---|
| `E28-2G4M27SX` | U9 | EBYTE module, 16 × 20 × 2.9 mm, 16 pads. Pins: 1 VCC, 2/7/10/16 GND, 3 MISO, 4 MOSI, 5 SCK, 6 NSS, 8 RX_EN, 9 TX_EN, 11 NRESET, 12 BUSY, 13–15 DIO1–3. Take the pad pitch and positions from the EBYTE user manual; do not guess. Its U.FL (IPEX) is on the module; no RF trace on our board. |
| `SW_5Way_10x10_SMD` | SW9, SW10 | 5-way trim joysticks (TL / TR), 10 × 10 × 5 mm class. Part and pinout open: symbol pins 1 UP, 2 DOWN, 3 LEFT, 4 RIGHT, 5 CENTER, 6 COM. |
| `Pot_Dial_16mm_Flat` | RV3 | SD roller: 16 mm thumb-wheel dial pot lying flat on the front, axis in the board plane, rim out through the top-right corner. Measure the part. |
| USB-C 16P mid-mount | J3 | Top edge, under the display (≤ 3.1 mm above the board). Pick the part, then set the footprint in `schematic/gen.py`. |
| `Jack_3.5mm_PJ-327A0_SMD` | J6 | Exists; barrel to the bottom edge. |
| `WirePads_*` | P1–P6 | Done: `pcb/make_wirepads.py`. |
| `BatteryHolder_Keystone_1048_2x18650` | BT1 | Done: `pcb/make_battery_holder.py` (from the stock Keystone 1042 footprint + 1048 drawing; verify pegs). |

## Placement plan (J3b placement audit, owner-approved)

Zones are in `pcb/rev_j/board_in_case.json` → `front_zones`, drawn in `board_front.png`.
- **Battery:** Keystone 1048 holder (BT1) on the back, vertical, behind the centre (a horizontal layout needs the case 3–5 mm taller,
  both lower case screws and the left key cross moved). BAT+/BAT− tabs at the **bottom** end next to the power section; mid tap at the top.
- **MCU (U6):** centre, below the power button, at CAD (0, −68.5) (`MCU_ZONE`). About 18 % less MCU wiring than under the OLED;
  microSD bus 486 → 192 mm. Crystals, decoupling, SWD pads and ADC RCs in its block (CAD x ±12, y −58.5…−78.5).
- **Power section:** bottom-left, next to the charge USB-C J1 and the holder's BAT+/BAT− tabs: charger U3 + L1, protection U1/U2/Q, soft latch, D1/TVS, 3V3 buck U4.
- **3V3_RF buck (U5 + L3):** beside the E28, CAD x 21.5…35.5, y −20…−6 (its 4.5 mm inductor can't go under the OLED).
- **Audio:** amp U10 and speaker pads J7, bottom-right next to the jack.
- **Under the OLED (≤ 3.1 mm):** E28, J3 + USB ESD U7, CC/VBUS parts, OLED header J4, E28 bulk caps.
- **ESP32 (U8)** on the FRONT, bottom-right beside UP/ENTER/DOWN, antenna down, rotated so pins 25–38 (all SPI/UART/IO0/LED signals)
  face the board centre and pins 1–14 (only GND, 3V3, EN: vias under the module) face the edge. TXEN/RXEN/RST were moved to IO16/IO17/IO13
  for this (ELRS target pins are listed in `schematic/gen.py`). Its caps, EN/BOOT RC and 33 Ω resistors go just above it (zone `ESPSUP`).
- **ESP bus:** the 9 SPI lines to the E28, the 4 UART/EN/BOOT lines to the MCU and the blue-LED line leave the ESP's inner side,
  drop through vias in the gap to the keys (CAD x ≈ 55) and run as one bundle (~4.5 mm wide) on the BACK: along the bottom edge below KD,
  past the BAT− tab, then up the middle of the holder (CAD x ≈ 3, between its tab columns) to vias under the E28; the MCU branch drops
  straight up to it at y −68.5 (`esp_bus_back_cad`). In1 GND stays solid under it.

## Top (shoulder) controls: real parts (2D check `pcb/rev_j_top_controls.py` → `pcb/rev_j/top_controls_2d.png`, `top_controls.json`)

| Ctrl | Part (India) | Key dimensions used |
|---|---|---|
| SE / SF | MTS-103 mini toggle ON-OFF-ON (Robu, Flyrobo, Robocraze, ~₹20–35) | body 13.2 (along the throw) × 7.9 × 10, M6×0.75 bushing 9, lever 9.5 × Ø3, lugs ~4.5, nut ~8 AF × 2 |
| SB / SC | 5.8 × 5.8 mm 6-pin self-locking push (Hubtronics, Robu, ~₹5) | ≤ 10.3 tall incl. plunger, pins ~4 |
| SA | 5.8 × 5.8 mm 6-pin non-locking push (Rajiv Electronics, Robu) | ~8 tall; pins bent SIDEWAYS (the gimbal is 1–2 mm away straight in) |
| SD | B103 10 kΩ 16 × 2 mm dial pot, 3 pins (Probots ₹39, Kitsguru) | wheel Ø16 × 2, ~6 tall; body size unknown (12 × 10 assumed) |

- All switch bodies sit behind the board: toggles with the body top 0.5 mm under the board back (z centre −18.9), 5 mm panel
  (2 mm wall + inner boss) so only the nut, ~2 mm of thread and the lever show outside. Toggle wires leave toward the board centre to P1/P3.
- Results: no clash with the board or the face pots. Tight: SE/SF wire exit 0.34 mm and SD wheel 0.42 mm to the gimbals' box envelopes
  (the real gimbal corners are rounded); the SD body, if 12 × 10, overhangs the board edge 2.45 mm and needs 0.3 mm more wall pocket.
- **Buy two of each and measure before the PCB is ordered** (the 5.8 mm switch heights differ by maker: 8 / 10.2 / 10.3 / 13 mm).
- **3D pending (owner asked for 2D only for now):** update `TOGGLE` (M6, 13.2 × 7.9 × 10, z −18.9, 5 mm panel boss), `BTN_*` (body depth 7.3),
  `ROLLER` (height 6), the top USB-C port at x −21 and the battery pocket for the Keystone 1048 in `cad/layout.py` / `shells.py`, then rebuild.

## RF and layout notes

- ESP32 (U8) is on the front in the right-hand strip beside UP/ENTER/DOWN, antenna end down to the bottom edge; the keep-out runs from the
  antenna to the board edge (`board_in_case.json` → `esp32.antenna_keepout_cad`).
- E28 (U9): solid ground under and around it, stitching vias, keep the 3V3_RF supply and its bulk caps close (TX peaks ~580 mA).
- ESP32-WROOM-32E (U8): its PCB antenna end points to the board's bottom edge; keep all copper on every layer, inner layers included, out from under the antenna.
- USB (J5): route D+/D− as a 90 Ω differential pair (width/gap from the fab calculator for this stackup) through the USBLC6 to the MCU, over unbroken In1 ground.
- Keep the gimbal and pot ADC lines (+3V3A) away from the buck converters and the E28.
- The battery path BT1 → protection FETs → VSYS carries the whole radio's current: use wide copper and short loops there.

## Open questions (ask the owner before deciding)

- Parts still to choose: 5-way trims, mid-mount USB-C, speaker location (moved off the face). Top controls chosen (above): measure samples.
- Confirm with parts in hand: BetaFPV gimbal lead order, OLED header order, microSD footprint.

## When the layout is done

DRC clean, then export: Gerbers + drill, BOM and CPL (pick-and-place) for assembly, a STEP of the board, and a 3D view.
Report anything that moved relative to `pcb/placement.csv`.
