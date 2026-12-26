# Baton TX case J4 (rev J line) for the rev K board: design plan

> **Superseded in part by case J5 (25 Dec 2026):** body shape, panel, clips and switch housings changed. See "Case J5" in `CLAUDE.md`.

J4 is the rev J case reworked for the routed **rev K main board** (`kicad/baton_main.kicad_pcb`, fab files in `fab/rev-K/`).
The rev J3 case (`cad/`) was built for a 99 cm² board with the battery in the back shell. Between J3d and rev K the board
changed so much that the case has to be re-laid around it. The board is now the master: the case follows it, not the other way round.

## 1. What the board asks of the case (measured from the rev K board file and its STEP)

| Item | Rev J3 case was built for | Rev K board now | Consequence |
|---|---|---|---|
| Board outline | ~143 × 99 mm | **148.0 × 106.1 mm**; bottom 7 mm lower (strips at the gimbal bottom line) | case outline stretched 7 mm in y below the gimbals |
| Gimbal notches | frames at x ±52, y −40 | notches x ±31…edge, y −21.5…−59.5 → gimbal centre **±53.5, −40.5**; ears 48 × 41, holes 42 × 35 (owner drawing) | outer ears reach x ±77.5: side walls widened where the ears sit |
| Display | module on a 3.5 mm spacer, glass 10.2 mm above the board side of the face | **J4 = 8.5 mm female socket**: module PCB 11.0 mm above the board, glass ~14.6 mm (module thickness ASSUMED 3.6) | face moves 6.6 mm further from the board (see decision D1) |
| Battery | 2 × 18650 cradle in the back shell, along y | **BLM holder on the board back, horizontal** (body 77.3 × 39.8 × 15.6, cells reach **20.4 mm** below the board) at CAD (2.75, −81) | back shell = pocket round holder + cells, cell door over it |
| ESP32 | front, right strip, PCB antenna | **WROOM-32UE on the back** at CAD (−15.7, −50.4), 3.2 mm deep, U.FL | back shell clears it; FPC antenna stuck inside the back shell |
| Ports | top USB-C −25.5; bottom: USB-C −18.5, SD 4.5, jack 25.25 | top **J3 −27.5**; bottom **jack J6 −20.5, microSD J5 4.5, charge USB-C J1 27.2** (J1/J6 swapped) | all port windows move; all now sit above the split, in the front shell only |
| Keys | cross at −49, column at 49, rows −66/−74.5/−83 | cross centre **(−56, −79)**, column **x 56**, rows **−70.5 / −79 / −87.5** | key holes and guides move |
| Trims | ±23.5, −66 | **±25.5, −70.5** (K1-1504SA, stick top 9.2 mm) | trim wells move |
| Power + LEDs | (0, −55); LEDs at −47.4 | same (0, −55); LEDs x −6 / 0 / 6 at y −47.4 | unchanged in x/y |
| Face pots | (±44.5, −13) | **RV1 (−44.53, −19.92), RV2 (40.44, −17.30)** (not symmetric) | knob holes move |
| SD roller RV3 | (67.5, −6.2) region | **(65.46, −11.38)** | roller slot moves |
| Screws | (±31, −16.5), (−67.5, −92.5), (49, −90.5) + 2 pins | **H1/H2 (±33, −16.5), H3 (−69.5, −95.5), H4 (51, −97.5)**; locating pins removed | bosses move; board located by the 4 screws |
| Wire pads (back) | P1–P6 old | P1 (−24.9, −19.3), P2 (−60.5, −19.3), P3 (28.5, −25.5), P4 (58.7, −19.3), P5 (−25, −32), P6 (29.2, −40) | wire channels to the shoulder controls / gimbals |
| E28 antenna lead | U.FL notch at x 19 top edge | notch x 19.3…22.7 top edge | antenna-lead exit unchanged |
| Speaker | not placed | pads J7 at (−63.9, −100.3), amp bottom-left | speaker gets a place (D6) |

Front heights above the board (STEP): RK09K shafts 13.5, trim sticks 9.2, J4 socket 8.5 (+ display), tacts 5.0, jack 4.75,
L2/L3 4.2, everything else ≤ 3.3. Back depths: cells 20.4, holder 15.6, ESP32 3.2, tact legs 1.9.

## 2. Design intent (unchanged from J3)

"Pebble": flat face and flat back, soft rounded edges, the owner's traced top and bottom curves, grip flutes on the lower lobes,
raised clip-in gimbal bezels, folding T-antenna on the back top, all controls reachable with thumbs and index fingers.
Two main shells (front, back) meeting at one parting line, straight-pull features only (prints flat on an A1, moulds later
without side actions where possible). 2.0 mm walls.

## 3. Key decisions (as built, 23 Dec 2026)

- **D1 Thickness (display stack).** The 8.5 mm socket puts the display glass ~14.6 mm above the board (11.0 board → display
  PCB back + 3.6 module, ASSUMED). Board front at −16.8 (J3: −10.2). Back: cells reach 20.4 below the board back (−38.8),
  0.5 clearance + 2 wall → **back face −41.3, case 41.3 mm thick** (J3: 34.5), plus the antenna block 5.5 mm behind it.
  `layout.DISP_STACK` / `O_T` set the stack; a 5.0 mm low-profile socket would take 3.5 mm off.
- **D2 Outline.** The traced J3 shape, stretched **7.0 mm** in y below y −59.5 (smooth over ±4 mm) and **widened up to 2.9 mm**
  at the sides (knots in `geom.WIDEN`, fading in from |x| 56 to 70). Case **161.8 × 113.7 mm** (J3: ~159.6 × 106.7).
  Gimbal ears (x 77.5) clear the inner wall at their flange height; the gimbal body clears it at −27.5.
- **D3 Split.** Moved to **z −26.5, on the SE/SF toggle axis** (8.1 mm below the board back), so each shell holds half of the
  toggle bushing hole and nut seat (straight pull). Board and every port are in the front shell; port windows open down to
  the split and back-shell tongues fill the slots (as J3).
- **D4 Board retention.** 4 × M2 from the back at H1–H4 (±33, −16.5), (−69.5, −95.5), (51, −97.5): back bosses Ø6.6→7 clamp the
  board onto front standoffs (heat-set inserts). No locating pins.
- **D5 Battery.** Holder stays on the board. **Cell door** in the back over the cells: opening 1.6 past the cell ends and 0.7 past
  their sides (x −31.5…37.0, y −101.1…−60.9), plate in a 1.2 mm recess, ribs along each cell, two tabs on the left edge slide
  under the wall, a flexing latch on the right edge (the bottom land is only ~1 mm, so no latch there). Flat back strip widened
  to |x| ≤ 46 (`SPINE_W` 92) and the back edge round on it is R4.5 (was R5) so the door fits the flat.
- **D6 Speaker (changed from the plan).** On edge in the lobe did not fit: the R11 palm round eats the lower 8 mm of the lobe.
  Now a **Ø20 × 4 speaker flat on the back-shell floor in the left lobe** at (−55, −84), in a retaining ring, behind a Ø16 hex
  grille in the back face; leads to J7 round the board edge. Owner to confirm (the hand covers it less than you'd think: it is
  under the palm heel, not the fingers).
- **D7 Antennas (J4b, owner).** The hinge is now **inside** the back shell at the top centre and the folded T-paddle lies in
  a same-shape **T recess, flush with the back** (the old block on the back is gone: the case is 41.3 mm thick everywhere).
  Knuckle r 2.65 (half the 5.4 paddle, so it never stands proud) in a pocket under the top edge; a notch through the
  top-back edge lets the stem stand up; a tub round the recess closes it off inside. Two d2 pins (or M2 × 6) through
  inside lugs into blind holes in the knuckle ends; the knuckle is split in the middle so the U.FL coax passes at any angle;
  finger scoop at the head. Sweep 0–180° clear of both shells. ESP32-32UE FPC: 21 × 11 × 0.3 recess in the back floor
  moved to (12, −50) (between the antenna tub and the cells), PROVISIONAL.
- **D8 Face controls.** Key/power caps on long stems with guide rings from the face (power cap 7 mm with a thin ring: the centre
  light pipe is 5.6 mm above it). Trim caps sit on the 9.2 mm sticks. **Pot knobs** (new part): knurled Ø12 cap in the pot scoop,
  Ø7.8 stem through the face grabbing the top 4.5 mm of the 13.5 mm RK09K shaft (no long-shaft pot needed). Light pipes Ø3.2
  at the LED row y −47.4, guide tubes below the display only.
- **D9 Gimbals.** Bosses on the 42 × 35 pattern at (±53.5, −40.5); ear plate 48 × 41 at −5.5; body 40 × 35 × 22 ASSUMED.
- **D10 Shoulder controls (new).** SE/SF toggles moved out **±30 → ±41**: behind the board their bodies and lugs hit the back
  bosses of H1/H2, and the left one would sit in the top USB-C's port slot. SB/SC follow to ±56.5. MTS-103 real size (M6,
  13.2 × 7.9 × 10, 5 mm panel). SD rim slot centred on the real RV3 (wheel pokes out 2.4 mm). Top snaps moved to ±12.
  **J4c (owner):** all six on one line (the split, z −26.5; buttons were 1.5 below it); SB/SC at ±54.3, exactly halfway
  between the corner control and the toggle along the curved top edge (13.41 mm arc each side); toggle holes ROUND
  (Ø6.4 for the M6 bushing, round nut spot-face, round boss inside; were square). The toggles show in the renders.
- **D11 Ports (J4b).** The mouths sit 2.4–3.0 mm under the outer face (2 mm wall + the board-edge gap), and the J4 1.4 mm
  relief still left a USB-C plug ~1 mm short of seating. Each opening now sits in a **plug pocket** that runs from the outer
  face to 0.25 mm before the mouth, along the connector axis: USB-C 13.2 × 7.2 r2 (fits 12.4 × 6.5 overmoulds; a fatter one
  will not seat), microSD 16 × 5 (fingernail on the card), jack Ø10 (plug bodies to Ø9.5). USB opening corners r 1.0.
- **D12 Side grips (J4b, owner).** 9 slanted round-ended slots per side (2.0 wide, 0.8 deep, leaning back 24°, lengths
  11–26 mm in a lens, longest mid-grip) from the back edge round up over the split into the front shell, y −57…−99.

## 4. Build steps

1. `cad/geom.py`: new Z stack (face 0, board front −16.8, back −41.3, split −26.5), outline stretch + side widening.
2. `cad/layout.py`: every case-fixed part from the rev K board (positions above), holder + cells + ESP32 as envelopes, wire pads,
   speaker, antennas.
3. `cad/shells.py`: battery pocket + cell door, ports, key/trim/pot/LED/power features, screw bosses, gimbal bosses, speaker
   pocket + grille, FPC antenna seat, wire channels.
4. Build with CadQuery (`build.py`): STEP + STL of every part, assembly.

## 5. Checks (each must pass before the owner prints)

- **Board fit with the real board**: the rev K STEP (all 194 bodies, holder and cells included) placed in the case; interference
  volume with both shells = 0 except the intended pass-throughs (pot shafts, trim sticks); minimum clearance ≥ 0.5 mm to tall parts.
- Board edge ≥ 1.5 mm from the inner wall all round; screw bosses on the board holes ±0.1 mm.
- Port windows: each connector mouth centred in its window ±0.2 mm, ≥ 0.3 mm clearance, plug overmould room outside (USB-C 12 × 6.5).
- Gimbal envelope (ears 48 × 41, body 42 × 37 × 22 ASSUMED) clear of walls, board and bosses by ≥ 0.5 mm.
- Moving parts: caps in their holes ≥ 0.2 mm running clearance; trim cap tilt ±15° clear of its well; cell door opens.
- Walls ≥ 1.6 mm everywhere (thin-wall scan), no unsupported overhang > 45° on the print orientation of each part.
- Valid solids, no failed booleans; volumes and print time estimate.
- Independent review of the result by a fresh reviewer (not the builder) against this plan.

## 6. Open items (owner)

Measure before printing for real: display module thickness and pin-plastic height, gimbal body below the ears and its depth,
RK09K shaft length, trim stick height, speaker size. Choose: low-profile socket (D1), speaker place (D6).

## 7. Check results (23 Dec 2026, `cad/out/*.json`)

| Check | Result |
|---|---|
| Real board (272 STEP bodies) vs both shells and every loose part (`check_board.py`) | **No interference.** Only contacts: trim caps on the 5-way sticks, pot knobs on the RK09K shafts (intended) |
| Tightest board-part gaps to the shells | RV3 0.2 (in its slot), J3 0.33 (in its slot), J1 0.53, J5 0.52, L3 0.61, J6 0.61, cells to door 0.74 |
| Board edge to inner wall | ≥ 1.3 mm except the RV3 corner (0.96, where the roller slot opens the wall) and the bottom-right lobe tip (1.16) |
| Ports | every opening centred on its connector (dx = dz = 0); mouths 0.35–1.0 mm behind the inner wall |
| Screw bosses | on the holes; no board part inside the Ø6.6 front / Ø7.0 back keep-outs |
| Case envelopes (`check.py`) | 0 component/shell, 0 component/component, 0 part/shell, front ↔ back 0 mm³ |
| Moving parts (`fit2.py`) | key/power caps 0.2, light pipes 0.15, shoulder caps 0.2 (0.35 pressed), snap flex clear, inside-hinge antenna sweep 0–180° clear |
| Seated plugs (J4b, `check_board.py`) | USB-C 12.4 × 6.5 and 12.0 × 6.0 overmoulds (top and bottom), Ø8 jack plug, microSD fingertip: all seat fully, 0.4 mm side room |
| Solids | all valid, no failed booleans |
| Walls | median 2.0 mm; thin samples are the lap joint (0.95 by design), guide rings and the R11 palm rounds |

Not checked (no model): the gimbal itself beyond its envelope, cables/wires, the display module's real pins.
