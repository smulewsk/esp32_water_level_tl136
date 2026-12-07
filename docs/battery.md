# Battery life estimate

![Estimated battery life](img/battery_life.svg)

> **These are calculated estimates, not measurements.** Revision A has not been
> built yet. Treat the numbers as a planning aid and update the model
> ([battery_model.py](battery_model.py)) with values measured on a real board
> (e.g. with a Nordic PPK2 or Joulescope).

## Results - one 3000 mAh 18650 cell

| Report interval | Rev A board, typical | range (worst-best) | Low-Iq variant, typical | range | Rev A consumption |
|---|---|---|---|---|---|
| 5 min | 1.9 months | 1.1-3.0 | 1.9 months | 1.1-3.2 | 44.9 mAh/day |
| 15 min | 4.8 months | 2.9-7.4 | 5.3 months | 3.2-8.4 | 17.4 mAh/day |
| **30 min (default)** | **8.0 months** | 5.1-11.4 | 9.5 months | 5.9-14.2 | 10.5 mAh/day |
| 1 h | 11.8 months | 7.9-15.8 | 15.5 months | 10.3-21.6 | 7.1 mAh/day |
| 2 h | 15.6 months | 11.0-19.5 | 22.7 months | 16.1-29.2 | 5.4 mAh/day |
| 4 h | 18.6 months | 13.7-22.0 | 29.6 months | 22.6-35.5 | 4.5 mAh/day |
| 6 h | 19.8 months | 14.9-23.1 | 32.9 months | 26.1-38.2 | 4.2 mAh/day |
| 12 h | 21.3 months | 16.4-24.2 | 37.0 months | 30.9-41.4 | 3.9 mAh/day |
| 24 h | 22.1 months | 17.2-24.8 | 39.5 months | 34.0-43.1 | 3.8 mAh/day |

*Low-Iq variant*: the same board with the AP2112K replaced by a low-quiescent
LDO and the battery divider raised to 1 MΩ / 1 MΩ (see below). Results above
about 2 years are limited mainly by cell self-discharge and ageing; in
practice plan a yearly check of the cell.

**Rule of thumb:** up to about 1 h the WiFi wake-ups dominate (halving the
interval roughly halves the battery life). Above about 4 h the board's
sleep current and the cell's self-discharge dominate and longer intervals
gain little.

For a septic tank 1-4 h is usually enough (the level changes slowly); for a
rain-water tank 30 min-1 h shows filling during rain better.

## Model

### Energy per wake-up

| Phase | Duration | Current from the cell | Charge |
|---|---|---|---|
| Boot, battery ADC | 0.35 s | ~30 mA (CPU 160 MHz) | 10 mAs |
| 24 V loop on (warm-up 1.5 s + sampling) | 1.55 s | 30 mA + boost input¹ | 94-284 mAs |
| WiFi scan, association, DHCP | 1.2 / 2.0 / 4.0 s | 90-100 mA avg, TX peaks up to ~350 mA | 108-400 mAs |
| MQTT connect, 1 s for retained config, ~20 publishes (incl. HA discovery) | 1.4 / 1.8 / 2.5 s | 65-80 mA avg | 91-200 mAs |
| **Total** (best / typical / worst) | ~4.5 / 5.7 / 8.5 s | | **0.084 / 0.143 / 0.248 mAh** |

¹ Boost input current = 24 V × I_loop / (η × V_bat) with η = 0.85,
V_bat = 3.7 V: 31 mA at 4 mA (empty tank), 92 mA at 12 mA, 153 mA at 20 mA
(full scale). The 24 V loop draws its full current no matter where the
voltage drops, so a fuller tank costs more energy per measurement.

Cases: **best** = empty tank (4 mA), strong WiFi; **typical** = 12 mA, normal
WiFi; **worst** = 20 mA, weak WiFi with a long association.

### Sleep current (rev A)

| Source | Typical |
|---|---|
| ESP32-C6-WROOM-1 in deep sleep (chip 7 µA + flash standby) | ~10 µA |
| AP2112K-3.3 LDO quiescent current (55 µA typ, 80 µA max) | 55 µA |
| Battery divider R13/R14 100 k + 100 k at 3.7 V | 18.5 µA |
| DW01A protection, TP4056 battery leakage, SS14 reverse leakage into R21 | ~6 µA |
| **Total** (best / typical / worst) | **75 / 90 / 130 µA** |

The LDO and the divider make up about 80 % of the sleep current. Over a day
this is 2.2 mAh, as much as 15 wake-ups.

### Other assumptions

- 3000 mAh cell, 85 % usable above the firmware cut-off (`bat_cutoff_mv`
  3.2 V) → 2550 mAh.
- Self-discharge 1.5 %/month (about 1.5 mAh/day).
- Room temperature. In winter (below 0 °C) the available capacity drops by
  roughly 10-30 %. Lithium-ion cells must not be charged below 0 °C.
- No WiFi/MQTT failures. Every failed attempt costs about one wake-up
  (up to 10 s of radio) and is repeated after `retry_interval`.
- OTA updates and setup mode are not counted.

## How to extend battery life

Firmware / configuration:

- Longer `report_interval` - the largest effect up to about 2 h.
- Shorter `warmup_ms` if the probe settles faster (check on the real sensor):
  each 0.5 s saves about 30-90 mAs per wake-up (6-18 % of a typical wake-up).
- Static IP instead of DHCP and a fixed AP channel/BSSID speed up the
  connection (not implemented yet).
- Publish Home Assistant discovery only after boot or a configuration change
  instead of every wake-up (not implemented yet).
- Skip publishing when the level has not changed and send a heartbeat
  only every few hours (not implemented yet).

Hardware (for the next revision):

- Replace AP2112K (55 µA) with a low-Iq LDO that still delivers the WiFi
  peaks (≥ 500 mA), e.g. a part with Iq of a few µA or less.
- Raise the battery divider to 1 MΩ / 1 MΩ (C10 100 nF keeps the ADC
  sampling accurate) or switch it with a MOSFET.
- Together: sleep current about 20 µA instead of 90 µA (the "low-Iq variant"
  in the chart).

## Measuring

1. Insert a current meter that can switch ranges quickly (PPK2, Joulescope,
   µCurrent) between the cell and BT1.
2. Record one full cycle (wake-up → sleep) and the sleep current.
3. Put the measured wake-up charge (mAs) and sleep current into
   `battery_model.py` and run it to get updated numbers.

The `battery` topic (`mv`, `percent`) gives a long-term check of the trend.
Note that `percent` is derived linearly from the voltage, while the discharge
curve of a Li-ion cell is flat in the middle, so the percentage is only a rough
indication of the remaining capacity.
