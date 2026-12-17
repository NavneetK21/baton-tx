# Rev J hand-off (17 Dec 2026)

Branch `case/rev-j`, based on `pcb/layout-v1`. Status: **enclosure in progress**. The PCB scripts in `pcb/` still target the old rev H board.

## What rev J is
The "Pebble" design from the owner's concept drawing:
- **Body:** 157.1 x 101.7 x 34.5 mm. Flat front and flat back, R5 rounded edges, straight side walls with 1 deg draft.
- **Front:**
  - display at the top centre (OY -23.5);
  - a pot above each gimbal (+/-44.5, -11.5);
  - power button at (0, -51), with the blue ELRS light pipe on its left and the red/green power light pipe on its right (+/-12.5);
  - speaker grille at (0, -67.5);
  - a tiny 5-way trim joystick at the lower inner corner of each gimbal (+/-24.6, -62);
  - 4 menu keys in a 2x2 group under the left gimbal (x -56 / -43.5, y -65 / -77.5);
  - UP / ENTER / DOWN under the right gimbal (x 49.75, y -63.5 / -72 / -80.5).
  - No scroll wheel and no encoder.
- **Top edge:** SE/SF push buttons at x +/-30, SB/SC slides at +/-54, SA/SD on the rounded corners (45 deg). Folding T-antenna hinged at the top of the back.
- **Ports:**
  - top edge: USB-C (data + charge) at x -12. It must be mid-mount, because it sits under the display.
  - bottom edge: XT60 right-angle on the board back (x -30.5), charge-only USB-C (x -11), microSD (x 4.5), 3.5 mm jack (x 21.5).
- **Battery:** a 2 x 18650 bay moulded in the back shell behind the board. Spring contacts sit in slots in the bay end walls, there is one door on the back, and **no holder on the PCB**.
- **Board:** one board that wraps round both gimbals. The analytic outline is about 101 cm² (`layout.PCB_POLY`).

## Next steps
1. `cd cad && python3 build.py && python3 check.py`. The last check before this commit was clean except two clashes, and both are fixed in this commit but not yet re-checked:
   - the XT60 touched the bay end wall: it moved to x -30.5 and the lower screws moved to y -70;
   - the key cap flanges overlapped the face by 0.01 mm.
2. `python3 pcb/rev_j_area.py` slices the built shells at the board plane. It writes `pcb/rev_j/board_area.{json,dxf,png}`: the usable board outline, holes, the height zones (<= 3.1 mm under the OLED; no back-side parts over the battery bay) and the fixed part positions in KiCad coordinates.
3. Update `fit2.py` (key / trim / LED caps) and the render scripts (`render/prep.py`, `render.py`, `xray_prep.py` still reference the wheel, trims and holder ids). Then render.
4. Regenerate the schematic for rev J:
   - 8 trim tacts become 2 x 5-way joysticks (same 8 nets, plus 2 centre-press nets);
   - the encoder and wheel click become 3 tacts: UP, ENTER, DOWN;
   - the battery holder becomes a 4-pin battery lead socket;
   - the jack moves to the bottom edge, and the top USB-C becomes a mid-mount part.
5. New PCB layout from `pcb/rev_j/board_area.*`.

## ASSUMED (measure before tooling)
- 5-way switch: 10 x 10 body, 5 mm tall, stick tip 9 mm above the board (SF303GJ26-3 / COM-10063 class).
- Gimbal depth 22 mm below the flange.
- OLED module thickness 4.5 mm.
- 18650 spring/flat contact class Keystone 209/228.
- Mid-mount USB-C mouth 0.9 mm above the board.
