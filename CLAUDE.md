# Baton TX – notes for Claude Code

Baton TX is a pocket-class ExpressLRS 2.4 GHz FPV transmitter (see README.md). The enclosure (rev G) and the
main-board schematic (rev A3) are done. **The current job is the main-board PCB layout in KiCad**, made from the
schematic in `kicad/` and fitted to the board outline and fixed part positions in `pcb/`.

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
  - B.Cu: signals that must cross, plus GND pour; the back carries only J1, J3 and J8–J13
  Fab limits: 0.15 mm track/space, 0.3 mm drill / 0.6 mm via pad (no blind/buried vias).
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

## Hand-off files in `pcb/`

| File | Use |
|---|---|
| `board_outline.json` | Outline polygon (~390 points) and the 6 holes, already in KiCad coordinates. Easiest way to draw Edge.Cuts. |
| `board_outline.dxf` | Same outline + holes in CAD coordinates; import onto Edge.Cuts with offset (148.5, 60). |
| `placement.csv` | Every board-mounted part: reference, side (F/B), KiCad x/y of the body centre, body size, `fixed` or `zone`, note. |
| `placement_guide.dxf` | The same parts as labelled rectangles, for a User/Dwgs layer while placing. |

`position = fixed` means the case is built around that spot (a key cap, port opening, boss or socket clearance sits there):
place the footprint so the **body centre** lands on the given point, within ±0.2 mm.
`position = zone` is a suggested area; move it if routing is better, but keep the height limits below.

## Mechanical limits

- **Front (component side, all SMT):** 8.2 mm from board to the front shell, but inside the OLED rectangle
  (43 × 37.5 mm centred at KiCad (148.5, 124.0)) parts must be **≤ 3.1 mm** tall; the module sits on a 3.5 mm header spacer.
  The MCU, microSD and ESP32 live under the display.
- **Back:** only J1 (18650 holder, 78 × 40 × 15, centred at KiCad (148.5, 104.5)), J3 (XT60PT-M) and J8–J13 (JST-XH).
  Nothing else on the back. Any through-hole leads under the holder must be clipped flush; avoid them there.
- **Holes:** 4 × M2 case screws, drill 2.4 mm, keep copper and parts clear for Ø6.6 mm on the front and Ø7.0 mm on the back
  (the shell bosses clamp the board there). 2 × locating-pin holes, drill 2.0 mm, Ø4.6 mm clear on the front.
- The outline already contains the snap notches, gimbal cut-outs, the wheel slot and the antenna-lead notch at the top edge.
- USB-C mouths (J5 top, J2 bottom) and the jack barrel (J16, top) sit flush with the board edge, facing outward.

## Footprints to create (`kicad/baton.pretty`, add it to `kicad/fp-lib-table` as `baton` → `${KIPRJMOD}/baton.pretty`)

Check KiCad's stock libraries first and reuse a stock footprint if one fits (then update the name in `schematic/gen.py`).

| Footprint | Ref | Notes |
|---|---|---|
| `E28-2G4M27SX` | U9 | EBYTE module, 16 × 20 × 2.9 mm, 16 pads. Pins: 1 VCC, 2/7/10/16 GND, 3 MISO, 4 MOSI, 5 SCK, 6 NSS, 8 RX_EN, 9 TX_EN, 11 NRESET, 12 BUSY, 13–15 DIO1–3. Take the pad pitch and positions from the EBYTE user manual; do not guess. Its U.FL (IPEX) is on the module; no RF trace on our board. |
| `XT60PT-M` | J3 | Amass XT60PT-M, **through-hole**, vertical, mounted on the back. |
| `BatteryHolder_18650x2_SMD_78x40` | J1 | 2 × 18650 SMD holder (Robu 130215 / Robocraze TIFPS0122), 78 × 40 mm. Pads: VBAT, BAT_MID (×2), BAT_N. Measure the real part. |
| `MouseEncoder_5mm_TTC` | EN1 | TTC/Kailh 5 mm mouse encoder, 3 pins (A, C, B) + mounting legs. Shaft along x. |
| `SW_Tact_4x4x1.5_SMD` | SW6 | 4 × 4 × 1.5 mm SMD tact (wheel click). |
| `Jack_3.5mm_PJ-320A_SMD` | J16 | PJ-320A 3.5 mm jack, barrel to the top edge. |

## RF and layout notes

- E28 (U9): solid ground under and around it, stitching vias, keep the 3V3_RF supply and its bulk caps close (TX peaks ~580 mA).
- ESP32-WROOM-32E (U8): its PCB antenna end points to the board's bottom edge; keep all copper on every layer, inner layers included, out from under the antenna.
- USB (J5): route D+/D− as a 90 Ω differential pair (width/gap from the fab calculator for this stackup) through the USBLC6 to the MCU, over unbroken In1 ground.
- Keep the gimbal and pot ADC lines (+3V3A) away from the buck converters and the E28.
- The battery path J1/J3 → protection FETs → VSYS carries the whole radio's current: use wide copper and short loops there.

## Open questions (ask the owner before deciding)

- Through-hole tacts (6 × 6 DIP) instead of SMD for in-house hand assembly: discussed, not decided.
- Confirm with parts in hand: BetaFPV gimbal lead pinout, OLED header order, microSD footprint, holder pad positions.

## When the layout is done

DRC clean, then export: Gerbers + drill, BOM and CPL (pick-and-place) for assembly, a STEP of the board, and a 3D view.
Report anything that moved relative to `pcb/placement.csv`.
