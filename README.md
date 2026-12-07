# esp32_water_level_tl136

Battery-powered **septic tank / rain-water tank level sensor** built around an
ESP32-C6 and a **TL-136 submersible pressure probe (4-20 mA)**. The device wakes
up every 30 minutes, powers the probe for about 1.5 s, measures the water
column, and publishes the level, percentage, volume and battery state to an
MQTT broker, with Home Assistant auto-discovery.

[Polska wersja dokumentacji](docs/README.pl.md)

![System overview](docs/img/system_overview.svg)

| | |
|---|---|
| MCU | ESP32-C6-WROOM-1-N8 (WiFi 2.4 GHz) |
| Probe | TL-136 hydrostatic level transmitter, 2-wire 4-20 mA |
| Loop supply | 24 V (MT3608), switched on only for the measurement |
| Power | 1× 18650 Li-ion, USB charging (TP4056), protection (DW01A) |
| Interface | MQTT (JSON), Home Assistant discovery, setup web portal, HTTPS OTA |
| Enclosure | 3D-printed IP65-style box with TPU gasket, PG9 gland + USB socket on the side wall, mounting ears |
| Firmware | ESP-IDF v5.5 |

> **Project status: prototype.** The firmware builds and was derived from a
> working sensor firmware; the PCB revision A has **not** been manufactured and
> verified yet (see [hardware/README.md](hardware/README.md) for the open
> review items) and the enclosure has not been test-printed.

## Repository layout

```
firmware/            ESP-IDF project (C)
  main/              application: measurement, MQTT, setup portal, OTA
  main/drivers/      TL-136 4-20 mA driver
hardware/
  pcb/               KiCad 10 project, schematic, layout, generators
  pcb/fab/           Gerbers, BOM and CPL for JLCPCB
  case/              OpenSCAD enclosure + STL (case, lid, gasket)
docs/                documentation and drawings
LICENSES/            full license texts
```

## How it works

![Block diagram](docs/img/block_diagram.svg)

The TL-136 is a gauge-pressure transmitter: it converts the hydrostatic
pressure of the liquid above its membrane into a loop current of 4 mA (empty)
to 20 mA (full scale, e.g. 5 m of water). On this board the loop is fed from a
24 V boost converter that is enabled by IO7 only while measuring. The current
returns through a 100 Ω 0.1 % shunt, giving 0.4-2.0 V at the ADC input IO0.

![Measurement principle](docs/img/measurement.svg)

```
level_mm  = (I - 4 mA) / 16 mA × sensor_range_mm + sensor_offset_mm
percent   = level_mm / tank_full_mm × 100
liters    = percent × tank_capacity_l        (linear: vertical-wall tanks)
```

Loop currents below 3.5 mA are reported as `no_sensor` (open wire), above
21 mA as `overrange` (over range or short circuit).

### Wake-up cycle

![Wake-up cycle](docs/img/wake_cycle.svg)

1. Measure the battery and the loop **with the radio off** (no TX current
   peaks, less noise on the ADC).
2. Connect to WiFi and MQTT, receive retained configuration messages.
3. Publish `level`, `battery`, `rssi`, `version`, the current configuration
   and the Home Assistant discovery messages.
4. Deep sleep for `report_interval` seconds. The boost converter pin is held
   off during sleep. The BOOT button wakes the device early.

### Battery life (estimate)

| Report interval | 15 min | 30 min (default) | 1 h | 2 h | 4 h | 12 h |
|---|---|---|---|---|---|---|
| One 3000 mAh 18650 | ~5 months | ~8 months | ~12 months | ~16 months | ~19 months | ~21 months |

Calculated, not measured (typical case; range, assumptions and how to extend it
in [docs/battery.md](docs/battery.md)). Up to about 1 h the WiFi wake-ups
dominate; above that the sleep current of the board (mainly the AP2112K LDO and
the battery divider, about 90 µA) and the cell's self-discharge limit the gain.

If WiFi or MQTT is not available the device sleeps for `retry_interval`
(10 min by default). Below `bat_cutoff_mv` (and not charging) the 24 V loop is
not powered and only the battery state is reported.

## Pinout (esp32c6_tl136 PCB)

| GPIO | Function |
|---|---|
| IO0 | ADC1_CH0, 4-20 mA loop shunt (via 1 k / 100 nF, BAT54S clamp) |
| IO1 | ADC1_CH1, battery voltage / 2 (100 k / 100 k) |
| IO2 + IO9 | BOOT / setup button (active low, 10 k pull-up). IO2 is the deep-sleep wake pin |
| IO6 | TP4056 CHRG, low while charging |
| IO7 | 24 V loop supply enable (active high, R10 pull-down) |
| IO10 | Status LED (active high) |
| IO12 / IO13 | USB D- / D+ (USB Serial/JTAG: flashing and console) |
| J1 | USB in, JST-PH 6-pin: 1 VBUS, 2 D-, 3 CC1, 4 CC2, 5 D+, 6 GND |
| J2 | TL-136 loop, 5.08 mm terminal: 1 = loop + (24 V), 2 = loop - (return to the shunt) |

All pins can be changed in `idf.py menuconfig` → *Water level sensor (TL-136) configuration*.

## Building and flashing the firmware

Requirements: [ESP-IDF v5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32c6/get-started/).

```bash
cd firmware
idf.py set-target esp32c6
idf.py build
idf.py -p /dev/ttyACM0 flash monitor      # macOS: /dev/cu.usbmodem*
```

The board is programmed over the native USB on J1 (a JST-PH to USB cable to a
USB panel socket in the enclosure). If the chip does not enter download mode
automatically, hold **BOOT** while connecting USB (with the cell removed).

Compile-time defaults (WiFi, MQTT, pins, tank geometry) can be set in
`idf.py menuconfig`, but normally the device is configured at runtime.

GitHub Actions builds the firmware on every push and attaches the binaries to a
release when a `v*` tag is pushed.

## First setup

1. Insert the 18650 cell or connect USB. With no WiFi/MQTT configuration the
   device starts the setup access point automatically. Later you can enter it
   by **holding BOOT for 5 s** (the LED blinks fast while you hold, then
   slowly in setup mode).
2. Connect to the open WiFi network **`WaterLevel-Setup`** and open
   <http://192.168.4.1>.
3. Enter WiFi credentials, the MQTT broker URI (`mqtt://192.168.1.10` or
   `mqtts://host:8883`), optional user/password and the topic prefix.
4. Save. The device restarts and starts reporting. Setup mode ends after
   5 minutes without saving.

A **short press** of BOOT wakes the device and sends a report immediately,
useful while calibrating.

The setup network is open while setup mode runs; keep the 5-minute window short
and change credentials only when nobody else is in range.

## MQTT interface

Base topic: `<prefix>-<MAC>`, e.g. `water_level-A1B2C3D4E5F6`.

| Topic | Payload |
|---|---|
| `<base>/level` | `{"mm":1260,"percent":63,"ma":8.03,"raw":1045,"status":"ok","liters":6300}` |
| `<base>/battery` | `{"voltage":3.912,"mv":3912,"percent":72,"charging":false}` |
| `<base>/rssi` | `-67` |
| `<base>/version` | `0.1.0` (retained) |
| `<base>/ota` | OTA result: `started`, `rejected`, `failed` |
| `<base>/config/<key>/state` | current value (retained) |
| `<base>/config/<key>/set` | **send** a new value (use retained, the device is asleep most of the time) |

`status` is one of `ok`, `no_sensor`, `overrange`, `low_battery`, `adc_error`.
`liters` is present only when `tank_capacity_l` > 0. Measurements are published
retained by default (`MQTT_RETAIN`).

### Runtime configuration

| Key | Default | Meaning |
|---|---|---|
| `report_interval` | 1800 | seconds between reports |
| `retry_interval` | 600 | seconds to sleep after a WiFi/MQTT failure |
| `warmup_ms` | 1500 | loop supply warm-up before sampling |
| `sensor_range_mm` | 5000 | probe full scale (water column at 20 mA), see the probe label |
| `sensor_ofs_mm` | 0 | height of the probe membrane above the tank bottom |
| `tank_full_mm` | 2000 | level (from the bottom) that counts as 100 % |
| `tank_capacity_l` | 0 | volume at 100 %, 0 = do not report litres |
| `battery_min_mv` | 3300 | battery 0 % |
| `battery_max_mv` | 4150 | battery 100 % |
| `bat_cutoff_mv` | 3200 | below this the loop is not powered |

Values are range-checked and stored in NVS. Geometry, battery scaling and the
intervals take effect in the cycle in which they arrive (derived values are
computed after the configuration has been received); `warmup_ms` and
`bat_cutoff_mv` apply from the next measurement, because the loop is sampled
before the radio is switched on.

```bash
B=water_level-A1B2C3D4E5F6
mosquitto_pub -h broker -r -t $B/config/sensor_range_mm/set -m 3000
mosquitto_pub -h broker -r -t $B/config/tank_full_mm/set    -m 1800
mosquitto_pub -h broker -r -t $B/config/tank_capacity_l/set -m 9000
```

### OTA update

Publish an `https://` URL of a firmware image (e.g. a GitHub release asset) to
`<base>/config/ota_url/set` (retained). At the next wake-up the device clears
the retained trigger, reports `{"result":"started"}` on `<base>/ota`, downloads
the image and reboots into it. Failures are reported on the same topic.

### Home Assistant

With `HA_DISCOVERY` enabled (default) the device announces itself under
`homeassistant/sensor/<MAC>_*/config`: level %, level height, volume, battery,
battery voltage, loop current, sensor status and WiFi signal. Entities become
unavailable when no report arrives for 3 × `report_interval`.

## Installation and calibration

See [docs/installation.md](docs/installation.md) for mounting, wiring and
calibration of the probe. In short:

- Only the probe goes into the tank. The electronics box sits at the
  manhole, either **on the lid** (cable through a gland in the lid) or
  **beside the manhole** (cable through the side of the riser), always outside
  the tank volume and with the gland facing down.
- Hang the probe on its cable, 5-10 cm above the bottom (away from sludge),
  ideally inside a perforated pipe so it does not swing. Measure the height of
  the membrane above the bottom and set `sensor_ofs_mm`.
- The TL-136 cable contains a **vent tube** (atmospheric reference). Do not
  seal or kink it; terminate it inside the dry enclosure.
- Set `sensor_range_mm` to the probe's full scale and `tank_full_mm` to the
  level that you consider full (e.g. the inlet pipe height).
- Sewage is slightly denser than water (about 1.0-1.05 kg/L), so expect a few
  percent of over-reading in a septic tank. Correct it with `sensor_range_mm`
  if needed.

## Hardware

![PCB top](docs/img/pcb_top.png)

- [hardware/README.md](hardware/README.md) - PCB description, ordering at JLCPCB, open review items
- [hardware/case](hardware/case) - enclosure (OpenSCAD source + STL)

![Assembly](docs/img/assembly_iso.png)

## Safety

- Septic tanks contain toxic and explosive gases (H₂S, methane). Do not enter
  or lean into the tank; install the probe from outside, with ventilation, and
  never alone. This device is **not** ATEX/IECEx certified - keep the
  electronics and the battery outside the tank.
- The 18650 cell must have a reliable holder and should not be exposed to
  direct sun or freezing temperatures while charging.
- The project is provided without warranty (see the licenses).

## License

This project is **source-available for non-commercial use only**. It is not
"open source" in the OSI sense.

| Part | License |
|---|---|
| Firmware (`firmware/`) | [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.md) |
| Hardware (`hardware/`), documentation and drawings (`docs/`, `README*`) | [CC BY-NC-SA 4.0](LICENSES/CC-BY-NC-SA-4.0.txt) |

You may build, modify and share it for personal, educational, research and
other non-commercial purposes. For commercial use (selling devices, kits, PCBs,
or using it in a paid service) contact the author for a commercial license.
See [LICENSE](LICENSE).

The firmware uses ESP-IDF (Apache License 2.0) by Espressif Systems.

Copyright © 2026 Sebastian Mulewski, [Smart Prog](https://smart-prog.pl)
