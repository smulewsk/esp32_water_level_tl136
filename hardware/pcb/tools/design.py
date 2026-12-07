"""Single source of truth for the design: parts + nets. Consumed by gen_sch.py and gen_pcb.py."""

R = "Resistor_SMD:R_0603_1608Metric"
C06 = "Capacitor_SMD:C_0603_1608Metric"
C08 = "Capacitor_SMD:C_0805_2012Metric"
C12 = "Capacitor_SMD:C_1206_3216Metric"   # 10uF/50V 0805 is not stocked by JLC
SOT23 = "Package_TO_SOT_SMD:SOT-23"
SOT236 = "Package_TO_SOT_SMD:SOT-23-6"
SOIC8EP = "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm"
SOT235 = "Package_TO_SOT_SMD:SOT-23-5"
LED = "LED_SMD:LED_0603_1608Metric"
HDR4 = "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
HDR3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
SW = "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92"

# (block, ref, lib, symbol, value, footprint, {pin: net}, extra)
# Pins not listed get a no-connect flag.
P = []
def add(block, ref, lib, sym, value, fp, nets, **kw):
    P.append(dict(block=block, ref=ref, lib=lib, sym=sym, value=value, fp=fp, nets=nets, **kw))

# ---- USB input + ESD
add("USB input", "J1", "Connector_Generic", "Conn_01x06", "USB PH2.0",
    "Connector_JST:JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical",
    {"1": "VBUS", "2": "USB_DM", "3": "CC1", "4": "CC2", "5": "USB_DP", "6": "GND"})
add("USB input", "R1", "Device", "R", "5.1k", R, {"1": "CC1", "2": "GND"})
add("USB input", "R2", "Device", "R", "5.1k", R, {"1": "CC2", "2": "GND"})
add("USB input", "U3", "Power_Protection", "USBLC6-2SC6", "USBLC6-2SC6", SOT236,
    {"1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "2": "GND", "5": "VBUS"})

# ---- Li-ion charger + protection
add("18650 charger + protection", "BT1", "Device", "Battery_Cell", "18650",
    "Battery:BatteryHolder_MPD_BH-18650-PC", {"1": "CELL+", "2": "BAT-"})
add("18650 charger + protection", "Q6", "Transistor_FET", "AO3401A", "AO3401A", SOT23, {"1": "BAT-", "2": "BAT+", "3": "CELL+"})
add("18650 charger + protection", "U2", "Battery_Management", "TP4056-42-ESOP8", "TP4056", SOIC8EP,
    {"1": "GND", "2": "CHG_PROG", "3": "GND", "4": "VBUS", "5": "BAT+", "6": "CHG_DONE", "7": "CHG_STAT", "8": "VBUS", "9": "GND"})
add("18650 charger + protection", "R3", "Device", "R", "2.4k", R, {"1": "CHG_PROG", "2": "GND"})
add("18650 charger + protection", "C1", "Device", "C", "4.7uF", C06, {"1": "VBUS", "2": "GND"})
add("18650 charger + protection", "C2", "Device", "C", "4.7uF", C06, {"1": "BAT+", "2": "GND"})
add("18650 charger + protection", "R4", "Device", "R", "1k", R, {"1": "+3V3", "2": "CHG_LED"})
add("18650 charger + protection", "D1", "Device", "LED", "CHG", LED, {"1": "CHG_STAT", "2": "CHG_LED"})
add("18650 charger + protection", "R17", "Device", "R", "1k", R, {"1": "+3V3", "2": "CHG_DONE_LED"})
add("18650 charger + protection", "D6", "Device", "LED", "DONE", LED, {"1": "CHG_DONE", "2": "CHG_DONE_LED"})
add("18650 charger + protection", "R5", "Device", "R", "10k", R, {"1": "+3V3", "2": "CHG_STAT"})
add("18650 charger + protection", "U4", "Battery_Management", "DW01A", "DW01A", SOT236,
    {"1": "PROT_OD", "2": "PROT_CS", "3": "PROT_OC", "5": "PROT_VCC", "6": "BAT-"})
add("18650 charger + protection", "Q1", "Transistor_FET", "AO3400A", "AO3400A", SOT23,
    {"1": "PROT_OD", "2": "BAT-", "3": "PROT_MID"})
add("18650 charger + protection", "Q2", "Transistor_FET", "AO3400A", "AO3400A", SOT23,
    {"1": "PROT_OC", "2": "GND", "3": "PROT_MID"})
add("18650 charger + protection", "R6", "Device", "R", "100", R, {"1": "BAT+", "2": "PROT_VCC"})
add("18650 charger + protection", "R7", "Device", "R", "1k", R, {"1": "PROT_CS", "2": "GND"})
add("18650 charger + protection", "C3", "Device", "C", "100nF", C06, {"1": "PROT_VCC", "2": "BAT-"})

# ---- 3V3 LDO
add("3V3 LDO", "U6", "Regulator_Linear", "AP2112K-3.3", "AP2112K-3.3", SOT235,
    {"1": "SYS", "2": "GND", "3": "SYS", "5": "+3V3"})
add("3V3 LDO", "C4", "Device", "C", "10uF", C08, {"1": "SYS", "2": "GND"})
add("3V3 LDO", "C5", "Device", "C", "22uF", C08, {"1": "+3V3", "2": "GND"})

# ---- Power path: VBUS (Schottky) or BAT+ (ideal-diode P-FET) -> SYS
add("Power path", "D7", "Device", "D_Schottky", "SS14", "Diode_SMD:D_SMA", {"1": "SYS", "2": "VBUS"})
add("Power path", "Q5", "Transistor_FET", "AO3401A", "AO3401A", SOT23, {"1": "VBUS", "2": "SYS", "3": "BAT+"})
add("Power path", "R21", "Device", "R", "100k", R, {"1": "VBUS", "2": "GND"})
add("Power path", "C14", "Device", "C", "10uF", C08, {"1": "SYS", "2": "GND"})

# ---- Boost for the 4-20 mA loop
add("Loop supply boost (MT3608 -> 24V)", "U5", "Regulator_Switching", "MT3608", "MT3608", SOT236,
    {"1": "BOOST_SW", "2": "GND", "3": "BOOST_FB", "4": "BOOST_VIN", "5": "BOOST_VIN"})
add("Loop supply boost (MT3608 -> 24V)", "L1", "Device", "L", "22uH", "Inductor_SMD:L_Taiyo-Yuden_NR-40xx",
    {"1": "BOOST_VIN", "2": "BOOST_SW"})
add("Loop supply boost (MT3608 -> 24V)", "D2", "Device", "D_Schottky", "SS14", "Diode_SMD:D_SMA",
    {"1": "LOOP_V", "2": "BOOST_SW"})
add("Loop supply boost (MT3608 -> 24V)", "C6", "Device", "C", "10uF", C08, {"1": "BOOST_VIN", "2": "GND"})
add("Loop supply boost (MT3608 -> 24V)", "C7", "Device", "C", "10uF/50V", C12, {"1": "LOOP_V", "2": "GND"})
add("Loop supply boost (MT3608 -> 24V)", "C8", "Device", "C", "10uF/50V", C12, {"1": "LOOP_V", "2": "GND"})
add("Loop supply boost (MT3608 -> 24V)", "R8", "Device", "R", "390k", R, {"1": "LOOP_V", "2": "BOOST_FB"})
add("Loop supply boost (MT3608 -> 24V)", "R9", "Device", "R", "10k", R, {"1": "BOOST_FB", "2": "GND"})
add("Loop supply boost (MT3608 -> 24V)", "Q3", "Transistor_FET", "AO3401A", "AO3401A", SOT23, {"1": "PFET_G", "2": "SYS", "3": "BOOST_VIN"})
add("Loop supply boost (MT3608 -> 24V)", "Q4", "Transistor_FET", "2N7002", "2N7002", SOT23, {"1": "BOOST_EN", "2": "GND", "3": "PFET_G"})
add("Loop supply boost (MT3608 -> 24V)", "R10", "Device", "R", "100k", R, {"1": "BOOST_EN", "2": "GND"})
add("Loop supply boost (MT3608 -> 24V)", "R19", "Device", "R", "100k", R, {"1": "SYS", "2": "PFET_G"})

# ---- TL-136 interface
add("TL-136 4-20 mA interface", "J2", "Connector_Generic", "Conn_01x02", "TL-136 (+ / -)",
    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
    {"1": "LOOP_V", "2": "SENSE_IN"})
add("TL-136 4-20 mA interface", "D4", "Device", "D_TVS", "SMAJ28CA", "Diode_SMD:D_SMA",
    {"1": "LOOP_V", "2": "GND"})
add("TL-136 4-20 mA interface", "R11", "Device", "R", "100 0.1%", R, {"1": "SENSE_IN", "2": "GND"})
add("TL-136 4-20 mA interface", "R12", "Device", "R", "1k", R, {"1": "SENSE_IN", "2": "SENSE_ADC"})
add("TL-136 4-20 mA interface", "C9", "Device", "C", "100nF", C06, {"1": "SENSE_ADC", "2": "GND"})
add("TL-136 4-20 mA interface", "D3", "Diode", "BAT54S", "BAT54S", SOT23,
    {"1": "GND", "2": "+3V3", "3": "SENSE_ADC"})
add("TL-136 4-20 mA interface", "R13", "Device", "R", "100k", R, {"1": "BAT+", "2": "VBAT_SENSE"})
add("TL-136 4-20 mA interface", "R14", "Device", "R", "100k", R, {"1": "VBAT_SENSE", "2": "GND"})
add("TL-136 4-20 mA interface", "C10", "Device", "C", "100nF", C06, {"1": "VBAT_SENSE", "2": "GND"})

# ---- MCU
add("ESP32-C6 MCU", "U1", "MCU_Espressif", "ESP32-C6-WROOM-1-N8", "ESP32-C6-WROOM-1-N8",
    "RF_Module:ESP32-C6-WROOM-1",
    dict({"1": "GND", "2": "+3V3", "3": "EN", "8": "SENSE_ADC", "9": "VBAT_SENSE", "7": "BOOST_EN",
          "6": "CHG_STAT", "11": "LED_STATUS", "15": "BOOT", "27": "BOOT", "10": "STRAP_IO8", "13": "USB_DM", "14": "USB_DP",
          },
         **{str(i): "GND" for i in range(28, 38)}),
    nc_ok=["22", "12", "24", "25"])
add("ESP32-C6 MCU", "C11", "Device", "C", "10uF", C08, {"1": "+3V3", "2": "GND"})
add("ESP32-C6 MCU", "C12", "Device", "C", "100nF", C06, {"1": "+3V3", "2": "GND"})
add("ESP32-C6 MCU", "R15", "Device", "R", "10k", R, {"1": "+3V3", "2": "EN"})
add("ESP32-C6 MCU", "C13", "Device", "C", "1uF", C06, {"1": "EN", "2": "GND"})
add("ESP32-C6 MCU", "SW2", "Switch", "SW_Push", "BOOT", SW, {"1": "BOOT", "2": "GND"})
add("ESP32-C6 MCU", "R18", "Device", "R", "10k", R, {"1": "+3V3", "2": "BOOT"})
add("ESP32-C6 MCU", "R22", "Device", "R", "10k", R, {"1": "+3V3", "2": "STRAP_IO8"})
add("ESP32-C6 MCU", "R16", "Device", "R", "1k", R, {"1": "LED_STATUS", "2": "LED_A"})
add("ESP32-C6 MCU", "D5", "Device", "LED", "STATUS", LED, {"1": "GND", "2": "LED_A"})

_BLOCKS = {
    "USB input + ESD": ["J1", "R1", "R2", "U3"],
    "Li-ion charger (TP4056)": ["U2", "R3", "C1", "C2", "R4", "D1", "R17", "D6", "R5"],
    "18650 cell + protection": ["BT1", "Q6", "U4", "Q1", "Q2", "R6", "R7", "C3"],
    "Power path (USB / battery -> SYS)": ["D7", "Q5", "R21", "C14"],
    "3V3 LDO": ["U6", "C4", "C5"],
    "Loop supply boost (MT3608 -> 24V)": ["U5", "L1", "D2", "C6", "C7", "C8", "R8", "R9", "Q3", "Q4", "R10", "R19"],
    "TL-136 4-20 mA interface": ["J2", "D4", "R11", "R12", "C9", "D3", "R13", "R14", "C10"],
    "ESP32-C6 MCU": ["U1", "C11", "C12", "R15", "C13", "SW2", "R18", "R22", "R16", "D5"],
}
for _b, _refs in _BLOCKS.items():
    for _p in P:
        if _p["ref"] in _refs:
            _p["block"] = _b
assert all(p["block"] in _BLOCKS for p in P)

FLAGS = ["GND", "CELL+", "VBUS", "BAT-", "PROT_VCC", "BOOST_VIN", "SYS"]
POWER_SYMS = {"GND": "GND", "+3V3": "+3V3", "VBUS": "VBUS"}
