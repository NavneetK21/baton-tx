# Baton TX firmware (22 Dec 2026: compiles and links)

## EdgeTX (`edgetx/0001-Add-Baton-TX-target.patch`)
Apply on EdgeTX main at 68d4858 (`git am firmware/edgetx/0001-Add-Baton-TX-target.patch`), then build PCB=BATON in the
`ghcr.io/edgetx/edgetx-dev` container (EdgeTX's own build image).
Based on the n14 target (BetaFPV, STM32H562, SSD1309 OLED, trainer on PC6/PC7 TIM3).
- `targets/baton/hal.h`: full pin map from `kicad/stm32_pinmap.csv` (audited: `audit/mcu_pin_audit.py`).
- `boards/hw_defs/baton.json`: 4 analog sticks, P1/P2 face pots, P3 = SD roller, VBAT (1M/330k); SA/SB/SC 2-pos, SE/SF 3-pos;
  keys RTN=EXIT, ENTER, UP=PLUS, DOWN=MINUS, MDL, SYS, TELE, 5-way centre presses = PAGE< / PAGE>; trims T1-T4 on the 5-ways.
- 1 MB linker layout (`linker/stm32h563vg`), FLASHSIZE 1 MB for RADIO_BATON.
- Audio: DAC1_OUT1 (PA4) with EdgeTX's DAC driver (TIM6 + GPDMA1 ch5); PB0 = PAM8302 SD, INVERTED_MUTE_PIN
  (board.cpp patched so boot keeps the amp off).
- Internal ELRS on USART1 (PA9/PA10), RF rail PD3; ESP IO0 (PB9) only driven low to flash, otherwise input: driving PB7/PB9
  high with the RF rail off would back-power the ESP32.
- Navigation like the T8 (no rotary encoder): UP/DOWN keys page.

### Build result (EdgeTX 68d4858 + this patch, ghcr.io/edgetx/edgetx-dev, PCB=BATON, Release)
- Links clean: text 548,740 + data 16,584 bytes = 565 KB of the 960 KB application flash (59 %); RAM ~72 KB of 640 KB.
- ModelData size check passes (6671, same as n14); `yaml_datastructs_baton.cpp` regenerated (`yaml_data` target): it
  differs from n14's (no USB-charge or status-LED settings).
- Fixes the compile found: legacy input names for the target (`radio/util/hw_defs/legacy_names.py`), SOFTWARE_VOLUME for
  DAC audio, an empty `per5ms()` (no haptic motor, `targets/baton/baton_extra.cpp`).
- `build/baton-edgetx-68d4858.bin`: the firmware image with the EdgeTX bootloader built in (loadboot): flash it at
  0x08000000 over SWD (TC2030) or STM32 USB DFU (BOOT0 high). Not run on hardware yet.

### Unit tests (23 Dec 2026)
EdgeTX's own gtests built natively for PCB=BATON (Debug, same container): 238 tests in 37 suites, all PASSED (model/YAML
storage, mixer, switches, sources, trims, CRSF, Lua and the rest). The patch now also wraps tests/haptic.cpp in
`#if defined(HAPTIC)`: upstream builds it unconditionally, which fails on a target without a vibration motor.

### Open, on hardware stick/pot directions (set `inverted` in baton.json), key and switch polarity, USART1 pins hi-Z while the RF
   rail is off (back-powering), PE8 power-button timing with the 4-box hold.

## ExpressLRS (`elrs/hardware.json`)
From the ELRS "DIY 2400 E28" layout (Unified_ESP32_2400_TX), with our pins: full-duplex UART GPIO3/GPIO1 to the MCU,
SPI 18/19/23/5, BUSY 21, DIO1 4, RST 13, TXEN 16, RXEN 17, blue LED 22. Power capped at level 4 (250 mW) like the DIY
layout; the RF rail was simulated for the E28's 580 mA bursts. Load it on the ELRS web UI hardware page after flashing.
