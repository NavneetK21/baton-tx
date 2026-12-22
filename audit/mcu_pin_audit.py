"""STM32H563VGT6 pin audit against ST's open pin data (github.com/STMicroelectronics/STM32_open_pin_data):
mcu/STM32H563VGTx.xml + mcu/IP/GPIO-STM32H56x_gpio_v1_0_Modes.xml. Usage: python audit/mcu_pin_audit.py <dir with both xml>"""
import sys, os, re, json, csv, collections, xml.etree.ElementTree as ET
D=sys.argv[1]; ns={'s':'http://dummy.com'}
mcu=ET.parse(os.path.join(D,'mcu.xml')).getroot(); gp=ET.parse(os.path.join(D,'gpio.xml')).getroot()
st={}
for p in mcu.findall('s:Pin',ns):
    st[int(p.get('Position'))]=(p.get('Name'),p.get('Type'),[s.get('Name') for s in p.findall('s:Signal',ns)])
af={}
for g in gp.findall('s:GPIO_Pin',ns):
    pn=g.get('Name').split('-')[0].split('(')[0]
    for s in g.findall('s:PinSignal',ns):
        v=s.find('.//s:PossibleValue',ns)
        af.setdefault(pn,{})[s.get('Name')]=v.text if v is not None else None
ours=json.load(open('schematic/lib/stm32h563vit_pins.json'))
bad=0
print("== 1. Pin numbers/names: schematic table (from the VIT6 data) vs ST's STM32H563VGTx")
for p in ours:
    n=p[0]; a=re.split(r'[-(]',p[1])[0]; b=re.split(r'[-(]',st[n][0])[0]
    if a!=b: bad+=1; print(f"  MISMATCH pin {n}: ours {p[1]} ST {st[n][0]}")
print(f"  {len(ours)} pins compared, mismatches {bad}")
net={}
for r in csv.DictReader(open('kicad/stm32_pinmap.csv')): net[int(r['Pin'])]=(r['Name'],r['Net'])
print("== 2. Power/special pins: ST type vs our net")
for n,(nm,ty,sig) in sorted(st.items()):
    if ty!='I/O':
        print(f"  {n:3d} {nm:22s} {ty:8s} -> {net.get(n,('?','?'))[1]}")
REQ={ # net: (pin name, list of acceptable signals)
 'STICK_LH':['ADC'],'STICK_LV':['ADC'],'STICK_RV':['ADC'],'STICK_RH':['ADC'],'POT1':['ADC'],'POT2':['ADC'],'POT3':['ADC'],'VBAT_SENSE':['ADC'],
 'AUDIO_DAC':['DAC1_OUT1','DAC1_OUT2'],'OLED_SCK':['SPI1_SCK'],'OLED_MOSI':['SPI1_MOSI'],
 'INTMOD_TX':['USART1_TX'],'INTMOD_RX':['USART1_RX'],'USB_DM':['USB_DM'],'USB_DP':['USB_DP'],
 'SWDIO':['DEBUG_JTMS-SWDIO'],'SWCLK':['DEBUG_JTCK-SWCLK'],'SWO':['DEBUG_JTDO-SWO','DEBUG_TRACESWO'],
 'TRAINER_OUT':['TIM3_CH1','TIM8_CH1'],'TRAINER_IN':['TIM3_CH2','TIM8_CH2'],
 'SD_D0':['SDMMC1_D0'],'SD_D1':['SDMMC1_D1'],'SD_D2':['SDMMC1_D2'],'SD_D3':['SDMMC1_D3'],'SD_CK':['SDMMC1_CK'],'SD_CMD':['SDMMC1_CMD'],
 'OSC_IN':['RCC_OSC_IN'],'OSC_OUT':['RCC_OSC_OUT'],'OSC32_IN':['RCC_OSC32_IN'],'OSC32_OUT':['RCC_OSC32_OUT'],
}
print("== 3. Alternate/analog functions")
rows=[]
for n,(pname,nt) in sorted(net.items()):
    if nt not in REQ: continue
    sig=st[n][2]; pin=re.split(r'[-(]',st[n][0])[0]
    hits=[s for s in sig if any(s.startswith(r) for r in REQ[nt])]
    afn={h:af.get(pin,{}).get(h) for h in hits}
    ok=bool(hits)
    rows.append((nt,pin,ok,hits,afn))
    desc=', '.join('%s(AF %s)'%(h,afn[h]) if afn[h] else h for h in hits) or ('NONE: '+', '.join(sig))
    print(f"  {'OK ' if ok else 'BAD'} {nt:12s} {pin:5s} {desc}")
# same SPI/USART/TIM instance checks
def inst(nt): 
    r=[x for x in rows if x[0]==nt]; return set(h.split('_')[0] for h in r[0][3]) if r else set()
print("  SPI pair instance:", inst('OLED_SCK') & inst('OLED_MOSI'), "| USART pair:", inst('INTMOD_TX') & inst('INTMOD_RX'), "| trainer timer:", inst('TRAINER_OUT') & inst('TRAINER_IN'))
print("== 4. ADC channels (which ADC can sample each analog net)")
for nt in ('STICK_LH','STICK_LV','STICK_RV','STICK_RH','POT1','POT2','POT3','VBAT_SENSE'):
    r=[x for x in rows if x[0]==nt][0]; print(f"  {nt:10s} {r[1]:5s} {', '.join(r[3])}")
print("== 5. EXTI lines (GPIO inputs sharing a line number can't both have interrupts)")
INPUTS=[nt for nt in ('KEY_TELE','KEY_DOWN','KEY_ENTER','KEY_RTN','KEY_UP','KEY_SYS','KEY_MDL','SW_SA','SW_SB','SW_SC','SW_SE_H','SW_SE_L','SW_SF_L','SW_SF_H',
   'TRIM_R_C','TRIM_LH_R','TRIM_RV_D','TRIM_RH_L','TRIM_RH_R','TRIM_RV_U','TRIM_L_C','TRIM_LV_U','TRIM_LH_L','TRIM_LV_D','PWR_SW_N','SD_DET','USB_VBUS_DET','CHG_STAT')]
ex=collections.defaultdict(list)
for n,(pname,nt) in net.items():
    if nt in INPUTS: ex[int(re.sub(r'\D','',pname[2:]))].append(f"{nt}({pname})")
for k in sorted(ex): print(f"  EXTI{k:2d}: {', '.join(ex[k])}{'   <- shared' if len(ex[k])>1 else ''}")
pw=[k for k,v in ex.items() if any('PWR_SW_N' in x for x in v)][0]
print(f"  power button on EXTI{pw}: shares with {[x for x in ex[pw] if 'PWR_SW_N' not in x]}")
print("== 6. Special pins")
for n,(pname,nt) in net.items():
    if pname.startswith(('PC13','PC14','PC15')): print(f"  {pname} -> {nt}: backup-domain pin, max 2 MHz, sink <= 3 mA, no current source; fine as a pulled-up input" )
    if pname.startswith('PA15') or pname.startswith('PB4') or pname.startswith('PB3'): print(f"  {pname} -> {nt}: JTAG pin after reset (PA15 JTDI pull-up, PB4 NJTRST pull-up, PB3 JTDO); SWD keeps working when firmware re-assigns them")
