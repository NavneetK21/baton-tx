# Baton TX rev K: SPICE simulations (ngspice, the engine KiCad ships)

`ngs.py` drives KiCad's bundled `ngspice.dll` from Python (ctypes). `build.py` turns KiCad's own SPICE export
(`kicad-cli sch export netlist --format spice -o sim/baton.cir kicad/baton_main.kicad_sch`) into a whole-board model:
every R/C/L keeps KiCad's net and value; semiconductors and ICs get models by reference designator, wired by the
schematic pin map (`sim/netK.json`, made from `kicad/net.net`). Bucks are behavioural (TI's TPS54202 PSpice model is
encrypted and the internal compensation is not published): EN 1.21 V, UVLO 4.2 V, 5 ms soft start, output from this
board's FB divider. Loop stability is NOT simulated; the design follows TI's table 7-2 (2 x 22 uF + 56 pF feed-forward).

Results (22 Dec 2026):
- Off-state pack drain 15.1 uA (2 x 2500 mAh: shelf life limited by cell self-discharge).
- On, typical loads: +3V3 / +3V3_RF 3.305 V; pack 122 mA at 8.4 V, 173 mA at 6.0 V; D1 drop 0.25 V; U4 EN 1.87 V / 1.31 V
  (threshold 1.21 V); VBAT_SENSE 2.08 V at 8.4 V.
- Power-up (button): VSYS_SW up 0.25 ms after the press, +3V3 at 3.0 V 4 ms later; button-press inrush 0.33 A
  (cell insertion spike ~16 A for ~10 us is the normal cap charge); latch holds after release; off in 14 ms.
- E28 580 mA TX bursts: +3V3_RF 3.08-3.46 V (no loop correction: pessimistic), within the E28's 2.5-3.6 V.
- USB charging: 0.68 A into the pack from either port (top port VBUS_C 4.65 V > 4.25 V UV limit); 0.55 A with the radio on.
- ADC sampling error 0.6 LSB (sticks/pots), 0.06 LSB (VBAT); +3V3A filter -12.7 dB @ 250 kHz, -26 dB @ 500 kHz.
- Trainer ring input, 5 V PPM with the radio off: 0.44 mA into PC7 with R47 10k (4.3 mA with the old 1k).
- USB_VBUS_DET with only the charge port plugged: D9 leakage faked VBUS through 10k/20k from 0.2 mA; 1k/2k (rev K) stays
  below 1.0 V up to 0.5 mA.
- Soft start (latch_standalone.py): 47k + 10 nF -> inrush 0.5-0.64 A (was 7-12 A); audio gain 1.76 (75k), no clipping.
