# Installation and calibration

![System overview](img/system_overview.svg)

## What you need

- assembled esp32c6_tl136 board in the printed enclosure (case, lid, TPU gasket)
- TL-136 probe (4-20 mA, 2-wire) with a range that covers the tank depth,
  e.g. 0-3 m or 0-5 m of water, and enough cable to reach the box
- protected 18650 Li-ion cell (or a quality unprotected cell, the board has
  its own DW01A protection)
- PG9 cable gland (plastic, the antenna is nearby), USB panel socket for
  charging and flashing, 4× M3 heat-set inserts and M3 screws, silicone

## Wiring

| TL-136 wire | J2 pin |
|---|---|
| loop + (supply) | 1 (LOOP_V, 24 V) |
| loop - (signal) | 2 (SENSE_IN, to the 100 Ω shunt) |
| shield (if present) | leave open at the probe end, connect to GND only if it improves noise |

Check the colours in the datasheet of your probe; they differ between vendors.
J2 is at the opposite wall from the gland (see the assembly drawing in
[hardware/README.md](../hardware/README.md)): leave about 12 cm of cable inside
the box, run it across the board, strip the jacket just before J2 and loop the
two wires into the terminal from the wall side.
Reversed polarity simply gives no current (`no_sensor`).

The probe cable contains a **vent tube** for the atmospheric reference. Keep
its end inside the enclosure, dry and open (do not glue it shut, do not kink
it). Seal the cable in the PG9 gland, not the tube.

## Mounting the probe

1. Lower the probe through the inspection opening on its own cable (or a
   stainless steel wire with the cable tied to it). Never hang it by the vent
   tube.
2. Keep the membrane **5-10 cm above the bottom** so sludge and sediment do
   not cover it. In a septic tank put the probe into a perforated PVC pipe
   (e.g. Ø 50 mm) so it hangs still and is protected from floating solids.
3. Measure the distance from the tank bottom to the membrane → this is
   `sensor_ofs_mm`.
4. Mount the box at the manhole, in one of two ways:

   | | Mounting | Cable path |
   |---|---|---|
   | **A** | box screwed **on top of the manhole lid** | straight up through a cable gland (M16/PG9) drilled in the lid |
   | **B** | box **beside the manhole**, on the riser or a short stake | through a gland or a sealed bushing in the side wall of the riser, above the ground |

   In both cases:
   - the box stays outside the tank volume. The gland and the USB socket are
     on the left wall: lying flat on the lid (A) they point sideways, mounted
     on a vertical surface (B) turn the left wall down so rain runs off. In
     both cases let the cable form a drip loop before it enters the gland;
   - the passage through the lid or riser must be sealed (gland or silicone)
     so tank gases and moisture do not get into the box - the probe's vent
     tube ends inside the box and has to stay dry;
   - **A:** leave enough cable slack between the probe hanger and the box, so
     the lid can be lifted and set aside without pulling on the probe; a metal
     lid does not block the radio because the box is on top of it;
   - **B:** keep the box above the expected snow and water level;
   - the box is close to the ground, so WiFi range is shorter than from a
     wall; check `rssi` after installation (aim for better than about
     -80 dBm, otherwise use a repeater or an access point closer to the tank).

## Calibration

| Step | Setting |
|---|---|
| Probe full scale from the label (water column at 20 mA) | `sensor_range_mm` |
| Membrane height above the bottom | `sensor_ofs_mm` |
| Level that counts as 100 % (inlet pipe, overflow, …) | `tank_full_mm` |
| Volume at 100 % (optional, linear) | `tank_capacity_l` |

Example for a 2 m deep concrete tank, 0-3 m probe, membrane 80 mm above the
bottom, full at 1.70 m, 8 m³ usable:

```bash
B=water_level-A1B2C3D4E5F6
mosquitto_pub -h broker -r -t $B/config/sensor_range_mm/set -m 3000
mosquitto_pub -h broker -r -t $B/config/sensor_ofs_mm/set   -m 80
mosquitto_pub -h broker -r -t $B/config/tank_full_mm/set    -m 1700
mosquitto_pub -h broker -r -t $B/config/tank_capacity_l/set -m 8000
```

Check at the next report: measure the actual level with a rod and compare it
with `mm`. If there is a constant difference, correct `sensor_ofs_mm`; if the
error grows with the level, correct `sensor_range_mm` (for example because of
the density of sewage, 1.0-1.05 kg/L).

The `ma` field shows the raw loop current: with the probe in air it should be
close to 4.0 mA. A reading below 3.5 mA means an open loop (wiring, polarity,
boost converter); above 21 mA means a short or a probe over its range.

### Volume of horizontal cylindrical tanks

`liters` is a linear function of the level, which is correct for tanks with
vertical walls (cuboid concrete tanks, upright cylinders). For lying
cylindrical tanks compute the volume in Home Assistant with a template sensor
from `mm` and the tank diameter.

## Battery life

Estimated life of one 3000 mAh cell: about **8 months at the default 30 min**
interval, about 1 year at 1 h and 1.5 years at 4 h. Details, assumptions and
ways to extend it: [battery.md](battery.md).

## Safety

Septic tanks contain toxic and explosive gases (H₂S, methane). Work from
outside the tank, ventilate, never alone, no open flame. The electronics are
not certified for explosive atmospheres - only the passive probe goes into the
tank.
