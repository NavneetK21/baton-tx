"""Export the mechanical data the PCB layout needs, straight from cad/layout.py.

Writes, next to this script:
  board_outline.dxf     Edge.Cuts outline + mounting holes (import onto Edge.Cuts)
  placement_guide.dxf   every board-mounted part as a labelled rectangle (import onto a User layer)
  board_outline.json    the same outline and holes as plain coordinates, in KiCad coordinates
  placement.csv         reference, side, KiCad x/y, size and whether the position is fixed by the case

Coordinates
  The CAD works in mm with x to the right and y UP, seen from the front; the origin is the top-centre of the case.
  KiCad uses y DOWN. This script places the CAD origin at KiCad (ORIGIN_X, ORIGIN_Y), so
      kicad_x = ORIGIN_X + x_cad,   kicad_y = ORIGIN_Y - y_cad.
  The DXFs are written in CAD coordinates (y up). Import them in KiCad with the offset (ORIGIN_X, ORIGIN_Y)
  and they land exactly where placement.csv says.

Run:  python3 pcb/export_mech.py   (needs shapely, ezdxf; cadquery is not needed)
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cad"))
import ezdxf
import layout as L

ORIGIN_X, ORIGIN_Y = 148.5, 60.0
SCREW_HOLE_D, PIN_HOLE_D = 2.4, 2.0          # M2 clearance; locating pins in the front shell are 1.9 mm


def k(x, y):
    return round(ORIGIN_X + x, 3), round(ORIGIN_Y - y, 3)


C = {}
for d in L.C:                                  # keep the first entry for a duplicated id
    C.setdefault(d["id"], d)

# ------------------------------------------------------------------ parts on the board
# (layout id, schematic ref, side, fixed-by-case?, orientation / note)
PARTS = [
    ("PWRt", "SW1", "F", "fixed", "power button 6x6 tact; light-pipe cap above it"),
    ("PWRr", "D5", "F", "fixed", "red 0805 (charging), 5 mm below the power tact centre, under the cap skirt"),
    ("PWRg", "D6", "F", "fixed", "green 0805 (on), 5 mm above the power tact centre, under the cap skirt"),
    ("PWRb", "D7", "F", "fixed", "blue 0603 (ELRS status) at the bottom of the stem by the microSD, below the display: case light window (rev H, owner)"),
    ("K1", "SW2", "F", "fixed", "KEY SYS"), ("K2", "SW3", "F", "fixed", "KEY MDL"),
    ("K3", "SW4", "F", "fixed", "KEY PAGE"), ("K4", "SW5", "F", "fixed", "KEY RTN"),
    ("WCLK", "SW6", "F", "fixed", "wheel click 6x6x4.3 THT tact under the wheel's RIGHT axle pin (rev H: assembly mirrored)"),
    ("ENC", "EN1", "F", "fixed", "mouse encoder LEFT of the wheel, shaft along x (wheel turns about x); wheel at cad x 30.0"),
    ("TVL0", "SW9", "F", "fixed", "TRIM LV_D"), ("TVL1", "SW10", "F", "fixed", "TRIM LV_U"),
    ("THL0", "SW7", "F", "fixed", "TRIM LH_L"), ("THL1", "SW8", "F", "fixed", "TRIM LH_R"),
    ("TVR0", "SW11", "F", "fixed", "TRIM RV_D"), ("TVR1", "SW12", "F", "fixed", "TRIM RV_U"),
    ("THR0", "SW13", "F", "fixed", "TRIM RH_L"), ("THR1", "SW14", "F", "fixed", "TRIM RH_R"),
    ("PFL", "RV1", "F", "fixed", "left pot RK09K, shaft centre at this point"),
    ("PFR", "RV2", "F", "fixed", "right pot RK09K, shaft centre at this point"),
    ("JACK", "J16", "F", "fixed", "3.5 mm jack, barrel opening faces the board TOP edge"),
    ("USBT", "J5", "F", "fixed", "USB-C data, mouth faces the board TOP edge, flush with it"),
    ("USBB", "J2", "F", "fixed", "USB-C 6P power-only charge port, mouth faces the board BOTTOM edge, flush with it"),
    ("OLEDh", "J14", "F", "fixed", "OLED 1x7 2.54 header, row along x; module sits above on a 3.5 mm spacer"),
    ("E28", "U9", "F", "fixed", "E28-2G4M27SX; its U.FL is near the board-top notch (antenna lead goes through the notch)"),
    ("JGL", "J6", "F", "zone", "left gimbal JST-SH; keep near the gimbal cut-out so the lead reaches"),
    ("JGR", "J7", "F", "zone", "right gimbal JST-SH"),
    ("MCU", "U6", "F", "zone", "STM32H563 LQFP-100 + decoupling; must stay under the display (height <= 3.1 mm)"),
    ("USD", "J15", "F", "zone", "microSD push-push; under the display, internal"),
    ("ESP", "U8", "F", "zone", "ESP32-WROOM-32E; antenna end must not sit over copper pour (keep its PCB antenna area clear)"),
    ("PWRZ", "U1-U5,Q*,L1-L3", "F", "zone", "charger IP2326, 2S protection, bucks"),
    ("AUDZ", "U10,J17", "F", "zone", "audio amp; speaker pads J17 near the speaker"),
    ("SPK", "J17", "F", "zone", "12 mm speaker sits in the front shell here; put the solder pads within ~15 mm"),
    ("HOLD", "J1", "B", "fixed", "18650 dual SMD holder on the BACK, cells along y"),
    ("XT60", "J3", "B", "fixed", "XT60PW-M right-angle on the BACK, mating face out through the bottom edge"),
    ("JSB", "J8", "B", "fixed", "JST-ZH 3p for SB, BACK"), ("JSE", "J9", "B", "fixed", "JST-ZH 2p for SE, BACK"),
    ("JSA", "J10", "B", "fixed", "JST-ZH 2p for SA, BACK (rev H: moved up)"), ("JSC", "J11", "B", "fixed", "JST-ZH 3p for SC, BACK (rev H: turned 90 deg, 2 mm right, clears J5)"),
    ("JSF", "J12", "B", "fixed", "JST-ZH 2p for SF, BACK"), ("JSD", "J13", "B", "fixed", "JST-ZH 2p for SD, BACK (rev H: moved up)"),
]


def size_of(d):
    if d["kind"] == "cyl":
        r, h = d["r"], d["h"]
        ax = d.get("axis", "z")
        return (2 * r, 2 * r) if ax == "z" else ((h, 2 * r) if ax == "x" else (2 * r, h))
    return d["s"][0], d["s"][1]


rows = []
for lid, ref, side, fixed, note in PARTS:
    d = C[lid]
    x, y = d["c"][0], d["c"][1]
    w, h = size_of(d)
    kx, ky = k(x, y)
    rows.append(dict(ref=ref, layout_id=lid, side=side, position=fixed, kicad_x=kx, kicad_y=ky,
                     cad_x=round(x, 3), cad_y=round(y, 3), body_w=round(w, 2), body_h=round(h, 2), note=note))
with open(os.path.join(HERE, "placement.csv"), "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]))
    wr.writeheader(); wr.writerows(rows)

# ------------------------------------------------------------------ outline + holes
poly = L.PCB_POLY.simplify(0.005)            # <= 5 um deviation; cuts ~1600 points to ~400
ext = list(poly.exterior.coords)
cuts = [list(r.coords) for r in poly.interiors]          # internal cut-outs (e.g. the wheel slot when it no longer meets an edge)
holes = [dict(kind="case_screw_M2", cad=(x, y), kicad=k(x, y), drill=SCREW_HOLE_D,
              keepout_d_front=getattr(L, "CASE_SCREW_BOSS", {}).get((x, y), (6.6, 7.0))[0],
              keepout_d_back=getattr(L, "CASE_SCREW_BOSS", {}).get((x, y), (6.6, 7.0))[1])
         for x, y in L.CASE_SCREWS]
holes += [dict(kind="locating_pin", cad=(x, y), kicad=k(x, y), drill=PIN_HOLE_D, keepout_d_front=4.6, keepout_d_back=3.0)
          for x, y in L.PCB_PINS]
b = poly.bounds
json.dump(dict(origin_in_kicad=[ORIGIN_X, ORIGIN_Y], units="mm",
               outline_kicad=[k(x, y) for x, y in ext], cutouts_kicad=[[k(x, y) for x, y in c] for c in cuts], holes=holes,
               bounds_cad=[round(v, 3) for v in b], area_cm2=round(poly.area / 100, 2)),
          open(os.path.join(HERE, "board_outline.json"), "w"), indent=1)

doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
msp = doc.modelspace()
msp.add_lwpolyline([(x, y) for x, y in ext], close=True)
for c in cuts:
    msp.add_lwpolyline([(x, y) for x, y in c], close=True)
for hd in holes:
    msp.add_circle(hd["cad"], hd["drill"] / 2)
doc.saveas(os.path.join(HERE, "board_outline.dxf"))

doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
msp = doc.modelspace()
for r in rows:
    d = C[r["layout_id"]]
    x, y, w, h = r["cad_x"], r["cad_y"], r["body_w"], r["body_h"]
    if d["kind"] == "cyl" and d.get("axis", "z") == "z":
        msp.add_circle((x, y), w / 2)
    else:
        msp.add_lwpolyline([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], close=True)
    msp.add_text(f'{r["ref"]}{" (B)" if r["side"] == "B" else ""}', dxfattribs={"height": 1.2}).set_placement((x - w / 2 + 0.3, y - 0.6))
for g in ("GL", "GR"):
    d = C[g]; x, y = d["c"][0], d["c"][1]; w, h = d["s"][0], d["s"][1]
    msp.add_lwpolyline([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], close=True)
    msp.add_text("gimbal (off board)", dxfattribs={"height": 1.5}).set_placement((x - 12, y))
oled = C["OLED"]; x, y = oled["c"][0], oled["c"][1]; w, h = oled["s"][0], oled["s"][1]
msp.add_lwpolyline([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], close=True)
msp.add_text("OLED module above (max 3.1 mm parts below)", dxfattribs={"height": 1.2}).set_placement((x - w / 2 + 0.5, y - h / 2 + 0.6))
doc.saveas(os.path.join(HERE, "placement_guide.dxf"))

print(f"outline {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm, {poly.area / 100:.1f} cm2, {len(ext)} points; {len(rows)} parts; {len(holes)} holes")
