# Pre-fab audits (22 Dec 2026)
- `mcu_pin_audit.py` (ST open pin data, STM32H563VGTx.xml + GPIO-STM32H56x modes): 100/100 pins match the schematic
  table, every power pin on the right net, every peripheral pin can do its job (8 ADC inputs on ADC1/2, DAC1_OUT1, SPI1,
  USART1, USB, SWD/SWO, SDMMC1 4-bit, TIM3/TIM8 trainer, HSE/LSE). Shared EXTI lines are polled inputs; the power button is
  the only interrupt user of EXTI8.
- Symbol pinouts checked against vendor pinouts: TPS54202, USBLC6-2SC6, AO3400A/AO3407A, BAT54C, PESD5V0S2BT, FS8205A,
  PAM8302A, HT7533-1, ESP32-WROOM-32E, E28-2G4M27SX, microSD, TC2030, 3225 crystal, both USB-C parts; HY2120 from its
  datasheet (pin 1 OD, 2 OC, 3 CS, 4 VC, 5 VDD, 6 VSS; R1/R2 330, R3 2k2, C 100n all inside the datasheet ranges);
  OLED J4 = Waveshare 1.54" order VCC GND DIN CLK CS DC RST. No errors.
- ESP32 boot pins: EN 10k + 1 uF, IO0 10k pull-up, IO2/IO12/IO15 open (normal boot, 3.3 V flash), IO5 = E28 NSS (harmless).
- `board_risk_audit.py`: USB-C CC pull-downs (4 x 5.1k, OK); VBUS capacitance (charge port 30 uF, above USB 2.0's 10 uF
  plug-in limit, tolerated by chargers; data port 1 uF); vias in SMD pads (RN1 pin 1, C9, SW10 pins 2/5 moved out; L1's
  1.5 x 3.6 mm pad, U11's tab edge and U3's exposed-pad vias kept); tombstoning (C2, R1, R53, C70 -> thermal reliefs);
  solder-mask web >= 0.2 mm on every fine-pitch part; back-layer signals over In2 island gaps (no USB/RF/crystal lines,
  fast lines cross only a few mm, B.Cu GND pour nearby: accepted).

## prefab_check.py (23 Dec 2026)
`"C:/Program Files/KiCad/10.0/bin/python.exe" audit/prefab_check.py kicad/baton_main.kicad_pcb kicad/net.net fab/rev-K/jlc`
Board vs schematic values, board vs JLC CPL (position, side; rotation corrections listed), CPL vs BOM, BOM value / LCSC /
footprint, and the parts JLC will not place. Result: 0 problems (the 7 key switches share the SW1 BOM line, whose comment
reads "PWR 6x6x5 THT"; same part, so this is cosmetic). JLC stock and pinout notes are in fab/rev-K/FAB_NOTES.txt.
