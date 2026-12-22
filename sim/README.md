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

Second round (22 Dec 2026, `s_more1.py`, `s_more2.py`, `s_more3.py`, `board_audit.py`):
- USB hot-plug (1 m cable, 0.75 uH): charge port VBUS_C peak 7.7 V (25 V parts: fine). Data port VBUS_D 7.9 V into the USBLC6;
  PB6 (FT, 4.0 V max unpowered) -> R29 1.5k (was 2k): 3.0 V steady, 4.8 V for a few us on a hard plug.
- Brown-out, cells 3.0 V with 0.05-0.15 ohm and 580 mA TX bursts: VSYS_SW sags to 5.33 V; buck-1 EN 1.23 V vs 1.21 V with
  100k/30k -> R18 36k (turn-on ~4.6 V, 0.7 V margin). +3V3 never drops (3.292 V min).
- Monte Carlo (20 000 boards, 1 % R, Vref +-1.5 %, EN +-4 %, ICHG +-10 %): +3V3 3.22-3.40 V; VBAT reading 8.08-8.70 V at a true
  8.40 V (calibrate the battery reading in EdgeTX once per radio); charge 0.60-0.75 A.
- One cell reversed: IP2326 VBATM pin ESD diode carries 27 mA through R9 (90 mW, 1206 OK), HY2120 VC/VDD 5-23 mA: survivable
  for seconds, not for hours. Mitigation: holder polarity marks (silk), check polarity before inserting.
- SPI to the E28 (17.5 MHz, 50-60 mm): SCK/MOSI clean with 33R; MISO (no series R) overshoots to 3.66 V for ~1 ns: acceptable.
- +3V3_RF PDN impedance at the E28: < 50 mOhm from 50 kHz to 50 MHz (target 172 mOhm for 100 mV at 580 mA).
- Crystals (AN2867): HSE gm_crit 0.31 mA/V (STM32 max ~1.5); LSE 0.75 uA/V (LSEDRIVE high ~2.7). Load caps match CL.
- Heights (STEP models): all front parts <= 7.9 mm and <= 3.3 mm in the OLED zone, except the parts that go through the case by
  design (RV1/RV2 13.5, SW9/SW10 9.2) and J4 (the display socket, 9.4). Paste area ratio >= 0.66 on every aperture.
- USB pair: JLC calculator (JLC04161H-7628, 0.15 mm gap) wants 0.247 mm for 90 ohm; ours 0.30 mm ~ 82 ohm, inside USB FS
  tolerance (90 +-15 %); STM32H5 USB is full speed only.
- Not simulated: TPS54202 loop stability (TI model encrypted; WEBENCH was down for maintenance on 22 Dec 2026).

Buck stability with TI's own model (22 Dec 2026, `ti_convert.py`, `buck_ti.py`, `buck_job.py`): TI's TPS54202H PSpice
transient model (SLVMBJ7, plain text, includes the internal compensation; the TPS54202H is the TPS54202 without spread
spectrum, same control loop) converted for ngspice. Our exact parts: 15 uH (90 mOhm), effective output C at 3.3 V
(22u 0805 ~13 uF), 100k/22k + 56 pF, EN 100k/36k. Model check: 493 kHz, 3.310 V, 23 mVpp.
- Loop gain (Middlebrook injection, VIN 6.0 V): buck 1 crossover ~20 kHz, phase margin ~63 deg; buck 2 (+3V3_RF, 5 x 22 uF)
  crossover ~15 kHz, phase margin ~63 deg; gain falls -20 dB/dec to 100 kHz (no gain-margin problem).
- Load steps: buck 1 0.1->0.4 A: -75 mV (8.4 V in) / -45 mV (5.4 V), settles in 44-76 us; buck 2 0.1->0.68 A (E28 TX):
  -80 to -105 mV, +90 mV on release, settles in 76-90 us. No ringing.
- Buck 1 turns off by its EN divider below ~4.9 V input (by design); with EN high the IC regulates down to 4.6 V.
