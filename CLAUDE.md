# Baton TX – notes for Claude Code

Baton TX is a pocket-class ExpressLRS 2.4 GHz FPV transmitter (see README.md). The enclosure (rev J3, branch `case/rev-j`) and the
main-board schematic (rev B1) are done. **The current job is the main-board PCB layout in KiCad**, made from the
schematic in `kicad/` and fitted to the rev J board in `pcb/rev_j/` (the older files directly in `pcb/` are for the rev H board).

## Ground rules

- `cad/layout.py` is the source of truth for every mechanical position. The PCB must match it.
  If a case-fixed part has to move, change `cad/layout.py`, re-run `cd cad && python3 build.py && python3 check.py && python3 fit2.py`
  (needs CadQuery), then `python3 pcb/rev_j_area.py && python3 pcb/rev_j_board_in_case.py && python3 pcb/rev_j_placement.py`,
  and say so in the commit message. Never move one silently. (`pcb/export_mech.py` is the rev H board.)
- The schematic is generated. Edit `schematic/gen.py`, then:
  `python3 schematic/gen.py && kicad-cli sch export netlist -o kicad/net.net kicad/baton_main.kicad_sch && python3 schematic/verify.py`
  and keep "mismatches: 0". Symbol UUIDs are deterministic, so regenerating keeps the PCB's link to the schematic.
- Units are mm. Keep the KiCad project in `kicad/` (the PCB file is `kicad/baton_main.kicad_pcb`).
- Board: FR-4, 1.6 mm, **4 layers** (owner's decision). Use the fab's standard 4-layer stackup (e.g. JLCPCB JLC04161H-7628)
  and its impedance calculator:
  - F.Cu: all parts, most signals, short power runs
  - In1.Cu: **solid GND**, no tracks, no splits
  - In2.Cu: power planes/islands (VSYS, +3V3, +3V3_RF, +3V3A) and a few signals if really needed. J3d: 13 islands drawn
    (+ VSYS_SW, the long Q1 -> both bucks feed), corridors along a min-spanning tree of each net's pads; layer type `mixed`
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
| `pcb/rev_j/placement.csv` | **Placement list**: every case-fixed part with its schematic ref, side, KiCad x/y, body size, rotation hint (`pcb/rev_j_placement.py`; refs found from the nets). |
| `cad/layout.py` | Fixed part positions (`C` list): keys, pots, trims, ports, E28, OLED, ESP and more. |

The board edge stays 1.5 mm off every wall, cage and boss, and the gimbal cut-outs are 2 mm bigger than the frames: room for the wires.
`pcb/board_outline.*`, `pcb/placement.csv` and `pcb/placement_guide.dxf` are the rev H board and are out of date.

Parts in `cad/layout.py` are case-fixed: the case is built around that spot (a key cap, port opening, boss or socket clearance sits there):
place the footprint so the **body centre** lands on the given point, within ±0.2 mm. Everything else is free.

## Mechanical limits

- **Front (component side):** 7.9 mm from board to the front shell, but inside the OLED rectangle
  (43 × 37.5 mm centred at KiCad (148.5, 86.7)) parts must be **≤ 3.3 mm** tall. The display module has **normal 2.54 mm header pins**; the board keeps the
  **SMD 2.54 mm header J4** (owner), so the display sits higher than the old 3.5 mm spacer: the exact stack height depends on the headers used
  (3D pending: the front shell / display window must follow it). The E28 (U9, 2.9 mm) and the top USB-C J3 (top-mount, 3.26 mm) live under it.
- **Back:** only the battery holder BT1 and the wire pads P1–P6. (U8, the ESP32, is on the front at KiCad (212.65, 140.0), antenna pointing down.)
  **BT1 = Blossom Electronics BLM dual-18650 SMD holder (the production part, owner; footprint `BatteryHolder_BLM_2x18650_SMD` from the vendor STEP by `pcb/make_battery_holder_blm.py`: 4 feet 4.95 x 10 mm, ONE d1.5 locating peg -> 1.9 mm NPTH at the BAT+ corner, body 77.2 x 39.8 x 15 mm on 0.5 mm feet; J3d: board BT1 at KiCad (150.0, 109.1), 1.5 mm right / 0.9 mm up so BAT- clears J1's shell leg and BAT+ clears J5's peg hole). The text below describes the earlier Keystone-1048 drawing:** 2×18650 SMD/SMT dual holder, Keystone-1048 style (Robocraze ₹82, owner; footprint drawn from the Keystone 1048: **measure the bought part's tabs, pegs and body**), centred at CAD (0, −48) = KiCad (148.5, 108), long axis along y:
  body 77.1 × 39.78 × 14.86 mm, tabs 7.34 × 6.35 over 86.0 mm, A+ (BAT+) and B− (BAT−) at the bottom end, A− and B+ (mid tap)
  at the top. Seen from the front the holder is mirrored: **A+ (BAT+) is bottom right, B− (BAT−) bottom left**, polarity peg bottom right. Its 2 locating pegs and polarity peg need NPTH holes (`board_in_case.json` → `battery_holder`): keep front parts 1 mm off them.
  Check the peg positions against Keystone's CAD model before ordering boards. Tracks under the holder are fine.
  No through-hole part sits under the holder (SW1 and J4 are SMD for that reason; J2 TC2030 sits outside it). The USB-C shell legs (J1, J3) are
  through-hole: J3's legs run 0.44 mm beside the holder body and under the SE toggle, so **trim J3's legs to ≤ 1.0 mm** on the back after soldering. The back-shell bay becomes a pocket for holder + cells (3D pending).
- **Holes:** 4 × M2 case screws at CAD (±31, −16.5) (J3d, owner: between the face pots and J3 / the RF buck; the RF buck group U5/L3/C15/C22/C24/R22/R23 turned 180° and moved 6.25 mm left, 3.5 mm down as one block to make room) and (−67.5, −92.5) / (49, −90.5) (J3d, owner: H3 below D1, H4 below the DOWN key; case not yet rebuilt for these), drill 2.4 mm, keep copper and parts clear for Ø6.6 mm on the front and Ø7.0 mm on the back
  (the shell bosses clamp the board there). The 2 locating-pin holes H5/H6 were removed (J3d, owner; `layout.PCB_PINS` still lists them: drop at the case rebuild).
- The outline already contains the snap notches, the gimbal cut-outs and the U.FL coax notch at the top edge (x 19).
- USB-C mouths (J3 top at CAD x −25.5, J1 bottom at x −18.5: their through-hole shell legs clear the holder body and its BAT− tab), the microSD (J5) and the jack barrel (J6, bottom) sit flush with the board edge, facing outward.

## Footprints to create (`kicad/baton.pretty`, add it to `kicad/fp-lib-table` as `baton` → `${KIPRJMOD}/baton.pretty`)

Check KiCad's stock libraries first and reuse a stock footprint if one fits (then update the name in `schematic/gen.py`).

| Footprint | Ref | Notes |
|---|---|---|
| `E28-2G4M27SX` | U9 | EBYTE module, 16 × 20 × 2.9 mm, 16 pads. Pins: 1 VCC, 2/7/10/16 GND, 3 MISO, 4 MOSI, 5 SCK, 6 NSS, 8 RX_EN, 9 TX_EN, 11 NRESET, 12 BUSY, 13–15 DIO1–3. Take the pad pitch and positions from the EBYTE user manual; do not guess. Its U.FL (IPEX) is on the module; no RF trace on our board. |
| `SW_5Way_10x10_SMD` | SW9, SW10 | **Done** (`pcb/make_5way.py`): Korean Hroparts K1-1504SA-06 (Robu ₹89, LCSC C136712). Pins as on the part: 1 COM, 2 UP, 3 CENTER, 4 RIGHT, 5 DOWN, 6 LEFT. |
| `Pot_Dial_16mm_Flat` | RV3 | **Done 24 Dec 2026** (`pcb/make_dialpot.py`) from the Probots PRO2301 (B103 3-pin) dimension drawing: 3 pins on 4.0 mm pitch, one 1.3 mm shield-tab hole (the other tab is cut off the part: it would land on the board edge). Pin row 7.5 mm from the axis is scaled, not dimensioned: check on a real part. |
| (stock) `USB_C_Receptacle_HRO_TYPE-C-31-M-12` | J3 | Top-mount 16P data USB-C (3.26 mm tall), OK under the display now that it plugs on headers (owner). J1 (bottom) is the 6P charge-only port. |
| `Jack_3.5mm_PJ-327A0_SMD` | J6 | Exists; barrel to the bottom edge. |
| `WirePads_*` | P1–P6 | Done: `pcb/make_wirepads.py`. |
| `BatteryHolder_Keystone_1048_2x18650` | BT1 | Done: `pcb/make_battery_holder.py` (from the stock Keystone 1042 footprint + 1048 drawing; verify pegs). |

## Placement plan (J3b placement audit, owner-approved)

Zones are in `pcb/rev_j/board_in_case.json` → `front_zones`, drawn in `board_front.png`.
- **Battery:** Keystone 1048 holder (BT1) on the back, vertical, behind the centre (a horizontal layout needs the case 3–5 mm taller,
  both lower case screws and the left key cross moved). BAT+/BAT− tabs at the **bottom** end next to the power section; mid tap at the top.
- **MCU (U6): STM32H563VGT6** (owner, final: 1 MB flash, 640 KB RAM, LQFP-100; same pinout as the H563VIT6; EdgeTX supports the H562/563 family from v2.11). Centre, below the power button, at CAD (0, −68.5) (`MCU_ZONE`). About 18 % less MCU wiring than under the OLED;
  microSD bus 486 → 192 mm. Crystals, decoupling, SWD pads and ADC RCs in its block (CAD x ±12, y −58.5…−78.5).
- **Power section:** bottom-left, next to the charge USB-C J1 and the holder's BAT+/BAT− tabs: charger U3 + L1, protection U1/U2/Q, soft latch, D1/TVS, 3V3 buck U4.
- **3V3_RF buck (U5 + L3):** beside the E28, CAD x 21.5…35.5, y −20…−6 (its 4.5 mm inductor can't go under the OLED).
- **Audio:** amp U10 and speaker pads J7, bottom-right next to the jack.
- **Under the OLED (≤ 3.3 mm):** E28, J3 + USB ESD U7, CC/VBUS parts, OLED header J4, E28 bulk caps.
- **ESP32 (U8)** on the FRONT, bottom-right beside UP/ENTER/DOWN, antenna down, rotated so pins 25–38 (all SPI/UART/IO0/LED signals)
  face the board centre and pins 1–14 (only GND, 3V3, EN: vias under the module) face the edge. TXEN/RXEN/RST were moved to IO16/IO17/IO13
  for this (ELRS target pins are listed in `schematic/gen.py`). Its caps, EN/BOOT RC and 33 Ω resistors go just above it (zone `ESPSUP`).
- **ESP bus:** the 9 SPI lines to the E28, the 4 UART/EN/BOOT lines to the MCU and the blue-LED line leave the ESP's inner side,
  drop through vias in the gap to the keys (CAD x ≈ 55) and run as one bundle (~4.5 mm wide) on the BACK: along the bottom edge below KD,
  rising at CAD x 22 (right of the holder's polarity-peg hole), then up the middle of the holder (CAD x ≈ 3, between its tab columns) to vias under the E28; the MCU branch drops
  straight up to it at y −68.5 (`esp_bus_back_cad`). In1 GND stays solid under it.

## Top (shoulder) controls: real parts (2D check `pcb/rev_j_top_controls.py` → `pcb/rev_j/top_controls_2d.png`, `top_controls.json`)

| Ctrl | Part (India) | Key dimensions used |
|---|---|---|
| SE / SF | MTS-103 mini toggle ON-OFF-ON (Robu, Flyrobo, Robocraze, ~₹20–35) | body 13.2 (along the throw) × 7.9 × 10, M6×0.75 bushing 9, lever 9.5 × Ø3, lugs ~4.5, nut ~8 AF × 2 |
| SB / SC | 5.8 × 5.8 mm 6-pin self-locking push (Hubtronics, Robu, ~₹5) | ≤ 10.3 tall incl. plunger, pins ~4 |
| SA | 5.8 × 5.8 mm 6-pin non-locking push (Rajiv Electronics, Robu) | ~8 tall; pins bent SIDEWAYS (the gimbal is 1–2 mm away straight in) |
| SD | Probots PRO2301 B103 10 kΩ linear 16 × 2 mm dial pot, 3 pins (₹39) | wheel Ø16 × 2, body 10 wide (vendor drawing), pins 4.0 mm pitch |

- All switch bodies sit behind the board: toggles with the body top 1.5 mm under the board back (z centre −19.9, J3c: clears J3's trimmed legs), 5 mm panel
  (2 mm wall + inner boss) so only the nut, ~2 mm of thread and the lever show outside. Toggle wires leave toward the board centre to P1/P3.
- Results: no clash with the board or the face pots. Tight: SE/SF wire exit 0.34 mm and SD wheel 0.42 mm to the gimbals' box envelopes
  (the real gimbal corners are rounded); the SD body, if 12 × 10, overhangs the board edge 2.45 mm and needs 0.3 mm more wall pocket.
- **Buy two of each and measure before the PCB is ordered** (the 5.8 mm switch heights differ by maker: 8 / 10.2 / 10.3 / 13 mm).
- **3D pending (owner asked for 2D only for now):** update `TOGGLE` (M6, 13.2 × 7.9 × 10, z −18.9, 5 mm panel boss), `BTN_*` (body depth 7.3),
  `ROLLER` (height 6), the toggle bodies 1.5 mm under the board (z −19.9), the port openings moved in J3c (top USB-C x −25.5, bottom USB-C x −18.5,
  jack x 23; the outline still has the old 0.43 mm port recesses until the shells are rebuilt) and the battery pocket for the Keystone 1048, the display height on its 2.54 mm header stack in `cad/layout.py` / `shells.py`, then rebuild.

## RF and layout notes

- ESP32 (U8) is on the front in the right-hand strip beside UP/ENTER/DOWN, antenna end down to the bottom edge; the keep-out runs from the
  antenna to the board edge (`board_in_case.json` → `esp32.antenna_keepout_cad`).
- E28 (U9): solid ground under and around it, stitching vias, keep the 3V3_RF supply and its bulk caps close (TX peaks ~580 mA).
- ESP32 (U8, now WROOM-32UE on the BACK, U.FL antenna): its antenna end points to the board's bottom edge; keep all copper on every layer, inner layers included, out from under the antenna.
- USB (J5): route D+/D− as a 90 Ω differential pair (width/gap from the fab calculator for this stackup) through the USBLC6 to the MCU, over unbroken In1 ground.
- Keep the gimbal and pot ADC lines (+3V3A) away from the buck converters and the E28.
- The battery path BT1 → protection FETs → VSYS carries the whole radio's current: use wide copper and short loops there.

## Open questions (ask the owner before deciding)

- Parts still to choose: speaker location (moved off the face). Display header height (2.54 mm pins on the module, SMD 2.54 mm header J4) → display height in the case.
- Measure samples before ordering boards: top controls (above), the B103 dial pot (RV3 pin-row distance and back boss), the 5-way trims.
- Confirm with parts in hand: BetaFPV gimbal lead order, OLED header order, microSD footprint.

## Board file (J3c)

`pcb/build_board_rev_j.py` builds `kicad/baton_main.kicad_pcb` headlessly from `kicad/net.net` (4 layers, JLC04161H-7628 stackup, rules,
net classes, outline, holes H1–H6, keep-outs, every footprint with its schematic path) and places the case-fixed parts from
`pcb/rev_j/placement.csv` plus a **first-pass** placement of the rest near their ICs (check list: `pcb/rev_j/placement_check.txt`).
Re-running it **overwrites the board** (and any hand placement): once routing starts, edit the board in KiCad instead.
With KiCad 7's pcbnew run `python3 pcb/fp_downgrade.py kicad/baton.pretty /tmp/k7/baton.pretty` and set `BATON_PRETTY=/tmp/k7/baton.pretty`.
J3c moves made by the board build (all in `cad/layout.py` / `pcb/rev_j_board_in_case.py`): J3 x −21 → −25.5 and 0.35 mm in, J1 x −11 → −18.5
and 0.52 mm in, E28 x 6 → 4.5, jack x 21.5 → 23, ESP32 x 65 → 64.15, holder tabs/pegs mirrored to the real front view, ESP bus riser x 22,
bus via column x 54, gimbal cut-out 1 mm (not 2) on its top side so the RK09K pots' pads fit (pots now at 125° / 55°).

## J3d changes made on the board WITHOUT a case rebuild (owner: no case rebuild until the PCB is complete)

- `cad/layout.py` / `cad/geom.py` hold the change (source of truth): upper case screws H1/H2 at CAD y −30 (were −26); shoulders lifted
  `geom.SHOULDER_LIFT` = 2 mm from |x| 50 outward (smooth blend from |x| 35; SE/SF at ±30 unchanged), SA/SD follow it up, so the SD
  roller and RV3 sit 2 mm higher (RV3's +3V3A pin is now on the board). Board 97.9 → 99.1 cm².
- On the board, H1/H2 + their boss keep-outs were moved, RV3 moved (from `pcb/rev_j_placement.py`), and the Edge.Cuts top-edge vertices
  lifted with the same blend; the gimbal cut-outs did not move. `pcb/rev_j/board_in_case.*` and `board_area.*` are therefore STALE
  (they slice the built shells): after the final case rebuild, re-run `pcb/rev_j_area.py` and `pcb/rev_j_board_in_case.py` and compare
  their outline with the board's Edge.Cuts before ordering. Do not re-run `pcb/build_board_rev_j.py` (it wipes the hand placement).
- DRC clean-up (J3d, 18 Dec 2026), board only unless noted; carry into the case at the rebuild:
  - J6 jack 2.25 mm right (CAD x 25.25, `layout.JACK_X` updated): its mechanical pad 5 sat on the holder's front peg hole. D8 moved with it.
  - Wire pads P3 (SF) 2.05 mm right and P6 (gimbal R) 1.1 mm right: clear of the holder courtyard (wire_pads list in
    `pcb/rev_j_board_in_case.py` NOT updated).
  - U9 (E28) 0.145 mm down, RV1 0.25 mm down, RV3 0.2 mm: pads now 0.325 mm from the edge (rule 0.3). `layout.py` NOT updated (sub-mm).
  - ESP32 antenna keep-out: no longer forbids footprints (the module itself sits in it); still no tracks, vias or pours.
  - DRC exclusions (in `baton_main.kicad_pro`, with a comment): SW1 legs and J1 shell legs inside the BT1 courtyard, by design
    (legs trimmed flush on the back).
  - Lower case screws: H3 CAD (−67.5, −92.5) below D1, H4 (49, −90.5) below the DOWN key (`layout.CASE_SCREWS` updated).
  - Upper case screws: H1/H2 CAD (±31, −16.5) between the face pots and J3 / the RF buck (`layout.CASE_SCREWS` updated); In2 islands
    regenerated after the move (11 islands).
  - **Board 2 mm taller below the gimbals** (owner): a 2 mm strip inserted at KiCad y 119.5 (CAD y −59.5, the bottom of the gimbal
    cut-outs). Everything below that line moved 2 mm down: the outline (side edges lengthened, bottom edge lowered), every front part
    whose centre was below the line (MCU block, power block, keys, trims, J1, J5, J6, ESP32 + antenna keep-out, H3/H4 + keep-outs),
    the USB pair's lower end, and the GND pours. **BT1 and its 3 peg keep-outs moved 2 mm down too** (its pegs/tabs are in the lower
    half; it now sits at KiCad (148.5, 110) = CAD (0, −50)). Board 99.1 -> 102.1 cm², 148.0 x 101.1 mm. In2 islands regenerated (8).
    **NOT in `cad/layout.py` / `cad/geom.py` yet**: at the case rebuild apply the same rule (every CAD y < −59.5 moves −2, including
    BOTTOM_MM/SIDE_MM below that line, ROW_T/M/B, MCU_ZONE, TRIM5, JACK, USB-B/USD, ESP, the lower CASE_SCREWS, and the holder to y −50).
  - **Board 152.0 x 106.1 mm (J3d, owner, 19 Dec 2026): +5 mm tall, +4 mm wide round the MCU** (was 148.0 x 101.1):
    +2.5 mm strip at KiCad y 119.75 (board-wide); +2.5 mm strip below the MCU at y 142.3 for x 136.0..162.75 only (the power
    block and both key crosses are not split; the bottom-edge parts J1, J5, J6, H3, H4 and the antenna keep-out moved with the
    edge); +2 mm each side at x 132.5 (above y 140) / 136.0 (below) on the left and x 162.75 on the right (everything outboard
    moved out: gimbal cut-outs, face pots, keys, J3/U7, power block, ESP32, H1-H4). BT1 moved 2.5 mm down (KiCad (150, 111.6)).
    Then 49 loose parts spread to >= 0.5 mm gaps and 23 passives rotated (ratsnest crossings 713 -> 701).
    **The case must follow at the rebuild** (layout.py/geom.py NOT updated): same strips, gimbals 4 mm further apart.
  - Space round the MCU: R16, R40, R42, R45 (pull-ups) and C32, C58 (+3V3 bulk) stepped back; U6 now has 2.8 mm clear above it and
    ~1 mm on the other sides, where only pin-bound parts (VCAP1, ADC filter, crystal, decoupling) remain.

## Rev K (pre-fab test review, 22 Dec 2026): DRC 0 / unconnected 0 / parity 0 / ERC 0; fab files in fab/rev-K/

Six tester agents (battery/charger, regulators/latch, MCU, RF, footprints/assembly, IO/analog) checked the design against the
vendor datasheets and the routed board; analog parts were simulated with KiCad's bundled ngspice (scratch driver, ctypes).
All new parts were appended at the END of gen.py ("rev K additions") so no existing reference designator changed.
- Blockers fixed: J6 trainer jack wired to the real XKB contacts (footprint pads 1-5 = XKB 1,4,2,3,5: pad 2 tip, pad 4 ring,
  pads 1/3 sleeve); IP2326 pin 24 (VBAT_GND) and C10 to GND (datasheet application circuit; on BAT_N it sat below the IC's
  GND whenever the protection FETs opened); IP2326 LED pin SOURCES current (pin -> D4 -> R15 1k -> GND).
- Layout: C44 (22 uF) + C49 at the ESP32 3V3 pin (back side, hand/second-pass with U8); C25/C26 at the RF buck L3 output;
  C18/C19 at the 3V3 buck L2 output; FB dividers short and away from SW (pin 4 -> R19 1.1 mm, no vias); C71/C72 56 pF
  feed-forward (TI TPS54202 table 7-2); C69/C70 at the IP2326 input; 2 GND vias in the IP2326 EP (only its left column:
  BT1's + pad is under the rest on the back); BAT_MID series link is a B.Cu pour (zone "B.Cu BAT_MID series link (rev K)");
  extra vias on the VBAT_CELL and BAT_NEG tab connections; VSYS_SW widened to 0.8 mm where clearance allows.
- Circuit: soft start R52 47k + C73 10 nF gate-drain (ngspice: inrush 0.5-0.64 A, was 7-12 A, VSYS_SW up in ~0.8 ms);
  audio R50/R51 75k (PAM8302 gain 150k/(10k+75k) = 1.76, full-scale DAC 5.8 Vpp, no clipping); R54 1k on VIN_UVSET (4.25 V)
  so charging through D9 from the top port works; R9 (RCB) 120R; R55/R56 100k pull-downs on RF_TXEN/RF_RXEN; C74 4.7 uF on
  +3V3A; blue LED R34 470R; trainer ring R47 10k; TP11 on PWR_HOLD.
- J4 is a FEMALE SMD socket (HX PM2.54-1x7P TP H8.5-YQ, C46635843; same staggered land as the HX male header, drawing
  checked): the display PCB sits ~11 mm above the board, the case front must follow. J1 = HRO TYPE-C-31-M-17 (C283540).
- Known leftovers (warnings only): 3 short dead track stubs on POT1 / USB_VBUS_DET from re-routing; C27 could not get closer
  to MCU pin 11 (pin 11 is decoupled through the +3V3 plane; MCU tester rated it minor).

- Rev K narrowing (owner, 22 Dec 2026): board 152.0 -> 148.05 mm. Both outer side edges moved 2 mm in (Edge.Cuts points
  shifted x +/- 2 for |x - 148.5| >= ~69.5 KiCad, faded to 0 over 6 mm so the corners stay smooth; the top-right SC-cage dip
  at KiCad x < 212.5 is unchanged). H3 moved 4 mm UP instead of in (owner: KiCad (79.0, 155.5)); RV3 2 mm in and 0.5 mm up
  (its tab keeps 0.3 mm from the sloped top edge); FID2, FID4, P4 and the edge stitching vias moved with the edges.
  NOT in cad/layout.py / geom.py yet: at the case rebuild the side walls come 2 mm in each side, H3 and the SD roller
  (RV3) follow these positions.

### Firmware (EdgeTX board port) requirements from the review
- Power: PWR_HOLD = PB1, power button = PE8 (PWR_SW_N, active low). Standard EdgeTX press-and-hold: the button powers the
  board directly while held (BAT54C pulls Q1's gate), EdgeTX boots and shows the 4-box power-on progress, and only then
  drives PB1 high (radio stays on); released early -> power drops by itself. Power-off: EdgeTX reads PE8 held, shows the
  4-box shutdown, drives PB1 LOW (not hi-Z) and power goes when the button is released. Drive PB1 high within ~80 ms of a
  reset (100k/1 uF hold) before any LSE/RTC wait. A blank MCU cannot hold power: hold the button or pull TP11 high.
- Set USB33SV (PWR_USBSCR) before USB; UCPD dead-battery off; RCC_LSEDRIVE_HIGH (EdgeTX H5 default); PC13 RTC/tamper off;
  VREFBUF off (VREF+ = +3V3A); keep PA9/PB7/PB9 low or hi-Z while RF_PWR_EN (PD3) is low (else back-powers the ESP32).
- ELRS hardware.json (start from "DIY 2400 E28"): serial_rx 3, serial_tx 1, radio_sck 18, radio_miso 19, radio_mosi 23,
  radio_nss 5, radio_busy 21, radio_dio1 4, radio_rst 13, power_txen 16, power_rxen 17, led 22 (no radio_dcdc).
- IP2326 BAT_STAT (PB10) is low only in trickle charge; charge may not terminate while the radio runs (system load on VBAT).

## Option 1 layout (J3d, owner, 19 Dec 2026) -- current placement, NOT routed yet
- **Battery holder BT1 horizontal on the BACK**, under the MCU column (KiCad (151.25, 141.0), rot 180): pack end (BAT+ pad 1,
  BAT- pad 4) at the right, mid tap at the left. Locating pegs of SW9/SW10/J5/J6 and J1's trimmed shell legs sit under it
  (DRC exclusions with a note in `baton_main.kicad_pro`).
- **ESP32 (U8) on the BACK** below the display header (courtyard ~x 116.5..143.3, y 100.6..120.2), antenna pointing LEFT into
  the left gimbal bay; new all-layer copper keep-out "ESP32 antenna keep-out" from the bay edge to the end of its pads.
  P5 (left gimbal pads) moved up to (123.5, 92); J2 (TC2030) to (165, 110) so its guide pins clear the back parts.
- **Keys**: left 4-key cross 5 mm left, right UP/ENTER/DOWN 5 mm right.
- **USB-C J1 (charge) and jack J6 swapped** (J1 now bottom right at x 175.7, J6 at x 128); charger core (U3, L1, caps),
  protection (U1/U2), reverse FET Q3 and VBUS/CC parts moved right next to J1 and the pack terminals; audio block and the 3V3
  buck moved bottom-left; power path / latch stay left (moving them right split VSYS and was worse).
- MCU pins re-mapped again for this layout (27 nets, `gen.py` ASSIGN; spares PB13 PB14 PD13 PE7 PE9-PE15). Firmware: KEY_SYS
  (PE4) and KEY_MDL (PC4) share EXTI4 (keys are polled). A further re-map gained < 1 % and was not applied.
- 4 rounds of part moves + loosening (>= 0.4 mm) + passive rotation, then rigid block shifts: ratsnest 5149 -> 4488 mm
  (signal 4170 -> 3468), signal crossings 622 -> 486 vs the previous layout. Pin-bound parts re-checked after (charger
  BST/VSYS caps, buck FB dividers, ADC filter caps re-placed at their re-mapped pins).
- Net class **HighCurrent** (1.0 mm track, 0.2 gap, 0.8/0.4 vias): CHG_LX, BUCK1_SW, BUCK2_SW, VBUS_C, CHG_VSYS (were 0.2 / 0.6 mm).
  Power pads get a via + stub straight into their In2 island / B.Cu pour where there is room (scratch script); the rest by Freerouting.
- **Case must follow at the rebuild**: horizontal battery pocket, ESP32 antenna area plastic-only, keys 5 mm out, J1/J6 ports
  swapped, display/button unchanged.

## Placement / routing status (J3d, 18 Dec 2026)

- **MCU pins re-mapped for routing** (`schematic/gen.py` ASSIGN, `kicad/stm32_pinmap.csv`): 35 plain-GPIO nets (keys, trims, shoulder
  switches, enables, OLED CS/DC/RST, LED, detect lines) moved to the U6 side facing their far end (route length −38 %). ADC, USB, SWD,
  SDMMC, OSC, DAC, UART, trainer, SPI and power-latch pins unchanged. Spares: PB2 PB4 PB10 PE7 PE9–PE15. Firmware: SW_SB (PB8) shares
  EXTI8 with PWR_SW_N (PE8): keep the power button the only EXTI8 interrupt.
- **MCU block tidied**: crystals hand-placed left of U6 (Y2 3.0–3.2 mm, Y1 3.1 / 5.4 mm from their pins) with their load caps, VDDA,
  VBAT_RTC and NRST caps; a 0.9 mm fan-out ring kept clear round U6. C28 (pin 11) sits above the crystal cluster (the two oscillator
  pairs leave on either side of pin 11): **give pin 11 a via straight to the In2 +3V3 island**.
- **USB routed** (the only copper so far): J3 → U7 (USBLC6, now next to J3, flow-through) → U6 PA12/PA11, F.Cu, 0.30/0.15 mm, D+ bridged
  above J3's pad row, D− below it. U7's VBUS pin escapes by a via (VBUS_D still to route). C25/C26 (E28 bulk) moved by the E28's VCC pin.
- Owner-placed parts are kept as placed (see the git log); do not re-run a global placer over them.

## Before and during the KiCad 10 placement/routing session (open items, J3c)

Do first in KiCad 10 (owner, GUI):
1. Open `kicad/baton_main.kicad_pro`, save (upgrades the KiCad 7 files), then Update PCB from Schematic (F8): it should report no changes.
2. ERC is clean (0 violations, KiCad 10.0.6 CLI; gen.py now writes `kicad/baton.kicad_sym` + `sym-lib-table`). DRC: only unrouted nets
   and the locked-part items below (RV1/RV2/RV3 pads near the edge, U9 pads 0.18 mm from the top edge, J6 pad 5 on a holder peg hole,
   P1/P3 in the back screw-boss keep-outs, SW4 in a front one, BT1 vs P3/P6 courtyards, D4/D5 courtyards, U8's antenna in its own keep-out).
3. USB_90R is 0.30 / 0.15 mm, ESTIMATED (Kirschning-Jansen, 92 ohm bare, ~89-90 ohm under mask): confirm with JLCPCB's calculator for
   JLC04161H-7628. Battery class clearance is 0.2 mm (0.3 could not be met between the IP2326 / FS8205A pins).

Placement (first pass by `pcb/build_board_rev_j.py`, then spread over the board for routing room, Dec 2026; parts >= 0.8 mm apart,
decoupling caps on their own IC pins, inductors / crystals next to their IC; re-running the build script undoes this):
- The case-fixed parts are locked; everything else is placed but not tidied. Tidy every block by hand:
  MCU decoupling one cap per VDD pin, crystals Y1/Y2 hard against their pins, the 47k SD pull-ups and 22 Ω CLK resistor by J5,
  bucks U4/L2 and U5/L3 with tight input-cap/switch-node loops, USB ESD U7 between J3 and the MCU.
- **BAT+ is at the bottom RIGHT** (holder mirrored, J3c) while the power section is bottom-left: VBAT has to cross ~25 mm to the
  charger/protection. Either route it as a wide In2 or B.Cu strip (Battery net class, 1.5 mm) or shift the protection FETs/charger
  toward the middle. BAT− (bottom left) is already next to the power section.
- ESP bus: the via column sits at CAD x 54 between the keys' THT pads and the ESP's inner pads (~1.4 mm gap): stagger the vias.
- Free space: the area under the OLED right of J4 and the strip between the MCU and SW10 are empty: use them if a block is cramped.

Mechanical items to settle before ordering boards (not before placement):
- Measure: the Robocraze holder (tab span, pegs, body), RV3 dial pot (footprint PROVISIONAL; after the J3d lift its left tab is 0.12 mm
  from the edge, 0.3 needed; the web gives only the 16 x 2 mm wheel and a 10.8 mm 3-pin span),
  the 5-way trims, the 5.8 mm push switches, the MTS-103 toggles, the gimbals (mount holes ASSUMED 35 × 28, depth 22, lead order),
  the OLED header order and the 2.54 mm header stack height (display height in the case).
- Gimbals: BetaFPV LiteRadio Nano gimbal (35 × 42); the official store says it can't ship to India: find a seller or forwarder.
- Speaker location in the case (J7 pads sit by the amp, bottom right).
- Optional: case 5 mm taller in Y (owner offered) would relax the face-pot strip, J3 vs the SE toggle and the MCU block.
- 3D case rebuild list (above) before printing; the board outline keeps the old port recesses until then.

## When the layout is done

DRC clean, then export: Gerbers + drill, BOM and CPL (pick-and-place) for assembly, a STEP of the board, and a 3D view.
Report anything that moved relative to `pcb/placement.csv`.

## J3d finish (owner, 19-20 Dec 2026): fully routed, DRC 0 / unconnected 0 / parity 0 / ERC 0

- Routing: Freerouting + hand routing (scratch tools), USB pair / E28-ESP bus / neck-down tracks locked. Charger placement
  tightened (C5 by L1 for a short BST loop, C7 beside C6, C10 below U3, R15 into the VBUS_C pour); C11 moved OUT of the ESP32
  antenna keep-out; RF_TXEN re-run to free a GND via for E28 pin 10.
- Battery fuse F1 (1206, 4 A fast, 32 V) right at BT1's + tab: net /Power/VBAT_CELL (BT1 pad 1 -> F1) -> VBAT. A no-pour rule
  area keeps the B.Cu VBAT pour off BT1's + pad.
- ESP32 is now the WROOM-32UE (U.FL, same footprint): external FPC antenna on the case wall.
- Test points: TP1-TP5, TP10 on the back next to vias of their nets. TP6-TP9, TP11, TP12 dropped (no room); their refs are
  burned in gen.py so the others keep their numbers. PD8/PD9 (AUX UART) freed (spare).
- Net classes: Power3V3 0.3 (+3V3), Rail 0.4 (VSYS/VSYS_SW), Switch 0.5 (BUCK1/2_SW), RF_supply 0.5, Battery/HighCurrent 0.6
  + pours. Inner copper 0.5 oz (owner, J3d, cost): charge current cut to 0.68 A (R7 133k, ICHG = 90000/R7) so the 0.60 mm
  In2 VBUS_C run (the limit, ~1.35 A at 20 C on 0.5 oz) carries the ~2 x ICHG USB input. Pours kept 0.5 mm off the edge
  (kicad/baton_main.kicad_dru), after the Cu Circuits DFM flagged inner pours at 0.32-0.36 mm.
- GND: F.Cu and In2 GND fills at priority 0 under the power pours, In1 solid, 104 GND stitching vias (edge + RF modules),
  pour islands removed, 2nd via on the high-current layer changes. 5 fiducials (3 top, 2 bottom; board-only).
- Silk: reference designators hidden (LumenPnP build; refs go in the assembly PDF), cell +/- marks, "BATON TX rev J" label.
- Footprints checked against vendor drawings: E28 (EBYTE manual) OK, TF-01A OK (<= 0.1 mm), K1-1504SA-06 pad rows FIXED
  to +/-5.90 (were 5.10), PJ-327A0 pads re-drawn from drawing rev A1 (pin functions unchanged: 1 tip, 2 ring, 3 sleeve).
- BOM fixes: L1 = 4x4 mm 2.2 uH Isat >= 4 A (YNR4030-2R2M / ASPIAIG-S4035-2R2M-T; SRN4018TA-2R2M saturates at ~3 A),
  D9 SS54 -> SS34 (SMA land), C6/C7 22 uF 0805 must keep >= 8 uF at 8.4 V.
- Inner copper to edge (Cu Circuits DFM, limit 0.40 mm): J1/J3 shell legs, RV1 pin 1 and the RV3 tab have their unused
  inner-layer rings removed (pad 'remove unconnected layers', keep top/bottom) and a .kicad_dru rule keeps the inner planes
  from connecting to them. RV2 pin 3 stays at 0.436 mm (its +3V3A In2 track needs the ring; warning only).
- J1 part: HRO TYPE-C-31-M-17 (LCSC C283540), same land as the GCT USB4125-GF-A (out of stock at JLC; drawings compared).
  J6 PJ-327A0-SMT kept (no drop-in in stock; the stocked PJ-327 types have other pad grids): pre-order it at JLC.
- OPEN before ordering: gimbal body below the ears must be <= 37 mm tall to fit the 45 x 38 notches (owner's drawing: holes
  ~42 x 35, outline with ears ~48 x 41); multimeter check of the jack tip/ring/sleeve; L1 land drawing for the chosen part.

## Independent review fixes (24 Dec 2026): DRC 0 / unconnected 0 / parity 0; prefab_check 0 problems

An outside review (Baton_TX_revK_review) was checked against the IP2326 datasheet (pp. 5, 10, 11, 14, 15) and ST AN5711.
Parts were appended at the END of gen.py (Q4, R57, R58, TP12-TP14; refs unchanged elsewhere) and added to the board in place
(scratch script doing update_board.py's netlist sync without touching the outline/planes).
- R7 133k -> 120k (0.75 A): the plain IP2326 is specified only from 700 mA (p.11, below that the IP2326_NPD). The charger input
  runs on F.Cu VBUS_C pours; the 0.6 mm In2/B.Cu VBUS_C run only feeds D9.
- Balance P-FET Q4 AO3401A (S to R9 via net CHG_BAL_S, D to BAT_MID, G via R57 5k1 to GND and R58 3M to S), datasheet p.14.
  Placed above KEY_ENTER left of R9; BAT_MID now reaches Q4 on a B.Cu track at x 179.0 from the via at (180.79, 147.68).
- TP12 INTMOD_TX, TP13 INTMOD_RX, TP14 INTMOD_BOOT on the FRONT (the back under U6/U8 is covered by BT1's base plate).
- 16 GND stitching vias under/around the E28 (e28 clearance-checked on all layers). RN1's two in-pad +3V3 vias removed; C39's GND via
  moved off its pad. P1-P6 pad names moved off the pads (P2/P4 labels to the far side); P4 1.5 mm further left (label vs RV3).
- JLC CPL/BOM: SW1-SW8 and RV1/RV2 removed (hand-soldered THT); Q4/R57/R58 added (SOT-23 +180 in the CPL).
- Not changed: U6 pin 11 extra cap (no room on either side), VCAP1/VCAP2 join (AN5711 only recommends it; 2.2 uF each is met).
- FAB_NOTES now opens with the ORDER SPEC (standard Tg, HASL, no ENIG, no impedance control): PCB Power's CAM had picked
  ENIG / Tg 170 / impedance control from the old optional notes.
- 25 Dec 2026: two GND vias moved off the plated USB-C shell slots (drills overlapped; DRC skips same-net hole pairs):
  J3 (125.575, 70.807) -> (125.575, 71.25), J1 (179.65, 157.069) -> (179.65, 158.15). `audit/prefab_check.py` section 5 now checks
  every via drill against all via/pad holes (slots as capsules, >= 0.25 mm).

## Case J4 for the rev K board (23 Dec 2026): built and checked, NOT printed yet

Plan + as-built decisions + check results: `docs/case_J4_plan.md`. The board is the master now:
`python3 pcb/rev_k_mech.py` -> `pcb/rev_k/board_mech.json` (outline, holes, footprints, STEP body boxes) + `board_bodies.stl`;
`cad/layout.py` reads every board-mounted position from it. Pipeline: `cd cad && python3 build.py && python3 check.py &&
python3 fit2.py && python3 check_board.py` (real-board check against all STEP bodies), renders `python3 render/render_j5.py all`
(needs `pip install bpy`). Build peaks ~3.5 GB (N_PTS 192, fewer loft sections: 256 points ran out of 8 GB).
- Z: face 0, board front -16.8 (display on the H8.5 socket), split -26.5 (toggle axis), back -41.3. Case 161.8 x 113.7 x 41.3.
- Outline: traced J3 shape stretched 7 mm below y -59.5, sides widened up to 2.9 mm for the gimbal ears (`geom.WIDEN`).
- Moved vs J3d: SE/SF toggles +/-30 -> +/-41 (clash with the H1/H2 back bosses), SB/SC -> +/-56.5, top snaps -> +/-12,
  speaker flat on the back floor (left lobe, back grille), cell door in the back, pot knobs (new part).
- J4b (owner): antenna hinge INSIDE the back shell, paddle folds flush into a T recess (no block on the back); 9 slanted grip
  slots per side over both shells; full-depth plug pockets at every port (USB-C 13.2 x 7.2 r2) -- `check_board.py` seats
  real-size plugs in each port.
- J4c (owner): top controls on one line (the split) and equally spaced per side (SB/SC +/-54.3, 13.41 mm arc to SA/SD and
  SE/SF); round toggle holes + nut seats.
- The rev J pcb scripts (`pcb/rev_j_*.py`, `pcb/build_board_rev_j.py`) import `cad/layout.py` and no longer match it: do not run them.
- Open: gimbal body/depth, display module thickness, RK09K shaft, speaker size, FPC antenna spot are ASSUMED (see the plan).

## Case J5 (25 Dec 2026): reshaped on the same rev K board; supersedes J4 where they differ. NOT printed yet

- Body (`geom.HUMP`, `LOBE_RISE`): centre section 41.3 mm deep only over the cells/antenna, grips 35.3 mm; R7 grip edge; no ledges.
- One smoked 1 mm panel (`layout.PANEL`) carries display window, LEDs (behind it) and power-key hole. Trim caps d12 cover their holes.
- `shells.PORT_TONGUES` False = closed port windows (print, no seams); True = slots + tongues for a mould without side cores.
- **Assembly fixes (J4 could not be put together):** the push-switch cages and toggle bosses moved from the front shell to the back
  shell (they blocked the board); 3 printed switch covers (`button_lid`, one M2x6 self-tapper each); the SD wheel slot opens to the split
  with a back-shell tongue; chute for J3's corner; UP/ENTER/DOWN flanges 0.6 (overlapped 0.8); LED tubes tied together (were loose);
  finger scoop closed (it broke through).
- Clips by hand calc: door latch is now a 34 mm in-plane beam (~1.5 % strain, was ~49 %); shell snaps ~1.3 % (was ~5.6 %).
- Grip ribs under the gimbals. Voxel FE (0.5 mm, PETG E 1.7 GPa, allowable 28 MPa): 60 N on one grip -> 0.87 mm, 14.8 MPa (x1.9).
- Case screws: upper two M2x25, lower two M2x20. Speaker at (-61, -82).
- New check: `cad/check_assembly.py` (board, display, keys, toggles moved along their real way in). Run it after every build.
- `cad/export_3d.py OUTDIR` exports the parts for the interactive 3D build.
- 26 Dec 2026: board re-extracted after the independent-review fixes (P4 moved, Q4/R57/R58/TP12-TP14 added; outline, holes and
  case-fixed parts unchanged), case rebuilt: all checks clear. `pcb/rev_k/board_bodies.stl` is git-ignored: run
  `python3 pcb/rev_k_mech.py` once before `check_board.py`.
