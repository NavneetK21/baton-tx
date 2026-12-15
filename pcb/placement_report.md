# Baton TX main board: placement report (phase 3)

Board: `kicad/baton_main.kicad_pcb`, placed by `pcb/place.py` (planner) and `pcb/apply_place.py` (pcbnew).
Per-part numbers: `pcb/placement_report.csv`. Renders: `kicad/outputs/placement/render_top.png`, `render_bottom.png`.

## Fixed parts (32 + J18)

29 of the 32 fixed parts sit exactly on their point (0.000 mm). Three were moved inside the ±0.2 mm tolerance:

| Ref | Planned (KiCad) | Actual | Error | Why |
|---|---|---|---|---|
| U9 E28 | 147.750, 72.288 | 147.610, 72.148 | 0.198 | its pad 6 was 0.04 mm from D6's pad (rule 0.15) and its corner sat on J5's shell leg |
| RV1 | 129.001, 80.356 | 129.201, 80.356 | 0.200 | mounting leg 0.23 mm inside the H1 screw-boss keep-out (now ~0.03 mm, see open items) |
| RV2 | 167.999, 80.356 | 167.799, 80.356 | 0.200 | same, H2 |

J18 (ERM solder pads) is listed as fixed at the motor's centre (214.5, 126.0). The motor itself sits there, so the pads
are beside it at (213.8, 133.6), as the note in placement.csv asks.

Rotations: J5 180° (mouth to the top edge), J2 0° (mouth down), U9 90° (U.FL at the top right, by the antenna notch),
RV1/RV2 90° (pins toward the board centre), J14 90° (row along x, pin 1 left), trims SW7/8/13/14 90°, SW2 90° and
SW6 90° (see below). Back: J1, J3, J8–J13, flipped left/right.

## Zone parts that moved from their suggested spot

| Ref | Suggested | Placed (body centre) | Why |
|---|---|---|---|
| U6 MCU | 138.0, 120.0 | 137.8, 117.75 | microSD below it and the OLED header above it leave no other room |
| J15 microSD | 138.0, 136.0 | socket 141.0, 135.5 | clears the MCU, the bottom-left snap notch and the ESP32 |
| U8 ESP32 | 159.0, 130.5 | 158.8, 130.5 | clears SW6's courtyard |
| J6 gimbal L | 98.5, 119.2 | 85.4, 121.3 | at 119.2 its signal pads sit on the cut-out edge; lower, its tabs hit SW7/SW8's pads |
| J7 gimbal R | 198.5, 119.2 | 174.5, 109.2, 270° | same clash with SW13/14; the bar under the right cut-out is full (H4, trims, ERM), so it sits on the stem's right edge facing the cut-out |
| J17 speaker pads | 96.5, 141.0 | 101.3, 141.0 | 4.8 mm from the speaker centre (limit 15) |

## Functional groups (front)

- **Power path and soft latch** (Q1, Q2, D4, D1–D3, sense dividers): stem, left of and below the power button.
  **2S protection** (U1, U2): just below.
- **Bucks**: U5 (+3V3_RF) and U4 (+3V3) on the stem right of the power button, close to the E28. The E28 bulk caps
  C48/C49/C50 are at its pin 1.
- **Charger** IP2326 (U3, L1 and its caps): right bar beside the charge USB-C J2.
- **MCU** under the display, with decoupling at its supply pins, VCAP caps, the 8 MHz and 32 kHz crystals, and the ADC RC
  filters at the ADC pins. FB1/C21/C22 (+3V3A) sit above it, away from the bucks.
- **USB**: USBLC6 and CC/VBUS parts at J5. **microSD** pull-ups at J15. **ESP32** caps, EN/BOOT, LED and test points at U8.
- **Audio** amp U10 in the left bar by the speaker. **Haptic** driver Q3/D8 beside J18.
- **SWD** Tag-Connect J4 left of the keys (outside the OLED box, reachable with the display fitted).

## Mechanical checks

- **Under the OLED (≤ 3.1 mm):** 55 parts. The tallest are the ESP32 at 3.1 (nominal; on the limit), the SMBJ diode
  D3 at 2.4 and the microSD at 2.0.
- **Back:** only J1, J3, J8–J13.
- **Hole keep-outs:** clear, except the pot legs (below).
- **ESP32 antenna keep-out:** all copper layers, no parts. See open items: the stock 48 × 21 mm Espressif box was narrowed.

## DRC after placement (`kicad-cli pcb drc --schematic-parity`)

Schematic parity: 0 issues. Excluding unrouted connections and silkscreen, everything left is a clash between
case-fixed parts, between a placeholder footprint and something else, or a known through-hole lead under the battery
holder:

| Item | Parts | Cause |
|---|---|---|
| short | J10 pin 2 (back, THT) ↔ SW10 pad 1 | case-fixed XH socket lands on a case-fixed trim tact's pad |
| short | J13 pin 1 (back, THT) ↔ SW12 pad 1 | same, right side |
| short | J3 pin 2 (back, THT) ↔ SW8 pad 1 | XT60 pins (placeholder size) reach SW8's pad |
| short | J5 shell leg ↔ J1 pad 1 | J1 pads are placeholders; J5's 4 shell legs pierce the board under the holder |
| edge clearance | SW3 pad 1 | its gull-wing pad reaches the inner corner where the stem meets the bar (0.0 vs 0.3 mm) |
| not allowed | RV1, RV2 | courtyard (mounting legs) ~0.03 mm into the M2 screw-boss keep-outs |
| not allowed | J1 | holder's bottom end (and placeholder BAT_MID pad) inside the ESP32 antenna keep-out |
| THT inside courtyard | J14 ×7, RV1 ×3, RV2 ×3, J5 ×4 inside J1 | leads under the holder: must be clipped flush |
| courtyard overlap | J8/J9, J11/J12, J8/J1, J11/J1, J16/RV1, J16/U9, J5/U9, D6/U9 | fixed parts whose bodies clear but whose courtyard margins touch |
