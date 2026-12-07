# Firmware

ESP-IDF v5.5 project for the esp32c6_tl136 board. See the main
[README](../README.md) for the MQTT interface and configuration.

| File | Purpose |
|---|---|
| `main/main.c` | wake-up cycle: measure → connect → publish → deep sleep |
| `main/board.c` | board pins: loop supply, LED, charger status, sleep hold |
| `main/level_sensor.c` | loop measurement, fault detection, level / % / litres |
| `main/drivers/tl136.c` | TL-136 4-20 mA driver (shunt ADC, current → mm) |
| `main/battery.c` | battery voltage, percentage, charging flag |
| `main/adc_manager.c` | shared ADC1 oneshot unit with eFuse calibration |
| `main/config.c` | runtime parameters in NVS, MQTT `config/<key>/set` and `/state` |
| `main/mqtt.c`, `main/wifi.c` | connectivity |
| `main/ha_discovery.c` | Home Assistant MQTT discovery |
| `main/ap_config.c` | setup access point and web form |
| `main/ota.c` | HTTPS OTA triggered over MQTT |

```bash
idf.py set-target esp32c6
idf.py menuconfig      # "Water level sensor (TL-136) configuration"
idf.py build flash monitor
```

The version string comes from `VERSION`.

License: [PolyForm Noncommercial 1.0.0](../LICENSES/PolyForm-Noncommercial-1.0.0.md).
