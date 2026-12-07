# Hardware

![Block diagram](../docs/img/block_diagram.svg)

## PCB `esp32c6_tl136` (revision A)

Board 90 × 72 mm with 4× M3 mounting holes, 2 layers (B.Cu is the GND plane).
Open `pcb/esp32c6_tl136.kicad_pro` in **KiCad 10**.

| Top | Bottom |
|---|---|
| ![top](../docs/img/pcb_top.png) | ![bottom](../docs/img/pcb_bottom.png) |

- **MCU:** ESP32-C6-WROOM-1-N8 (antenna at the top edge, keep-out rule area).
- **Power:** 6-pin JST PH2.0 USB input (1 VBUS, 2 D-, 3 CC1, 4 CC2, 5 D+, 6 GND)
  → USBLC6-2SC6 ESD → TP4056 (R3 = 2.4 k sets 500 mA; CHG and DONE LEDs, TEMP
  tied to GND) → Q6 (P-FET reverse-polarity protection, gate on BAT-) →
  18650 holder → DW01A + 2× AO3400A protection → power path (SS14 from VBUS,
  P-FET ideal diode Q5 from BAT+) → SYS rail → AP2112K-3.3 and the boost.
  The board runs from USB without a cell.
- **Sensor loop:** MT3608 boost (24 V; the whole stage is switched off from SYS
  by P-FET Q3, driven by IO7 via Q4) → J2 loop supply; 100 Ω 0.1 % shunt
  (4-20 mA = 0.4-2.0 V) → RC (1 k / 100 nF) → IO0; SMAJ28CA TVS, BAT54S clamp.
- **GPIO:** IO0 loop ADC, IO1 VBAT/2, IO7 boost enable, IO6 CHG_STAT, IO10 LED,
  IO9 + IO2 BOOT button (IO2 is an LP GPIO: deep-sleep wake / setup mode,
  10 k pull-up), IO8 strapping pull-up (10 k, needed for download mode),
  IO12/IO13 USB.

Design assumptions to check: the TL-136 is treated as a 2-wire 4-20 mA loop
sensor; the system runs from the battery only (no load sharing while charging).

### Open review items before ordering

> **Do not order yet.** The sensor-loop fault protection and the USB
> impedance / ground-return checks are still outstanding.

- The battery-positive trace is 0.6 mm wide, boost input and switching traces
  are 0.4 mm, and the Q2 ground return has two ground vias. Verify copper
  thickness, peak currents, voltage drop and thermal performance for the actual
  operating conditions.
- The sensor loop needs a fault-protection review (long outdoor cable, surge,
  miswiring).
- The USB pair impedance and its interrupted ground return have not been
  verified.

### Files

| Path | Content |
|---|---|
| `pcb/esp32c6_tl136.kicad_pro/.kicad_sch/.kicad_pcb` | KiCad project (authoritative layout) |
| `pcb/esp32c6_tl136.design.json` | netlist / part list used by the generators |
| `pcb/tools/` | Python generators: `gen_sch.py`, `gen_pcb.py` (KiCad's python), `router.py`, `make_fab.py`, `check_vias.py` |
| `pcb/fab/` | Gerbers + drill (`gerbers.zip`), `BOM_JLCPCB.csv`, `CPL_JLCPCB.csv`, `NOT_ASSEMBLED.txt` |

The current board includes placement and routing edits made in KiCad and is
the authoritative layout. `gen_pcb.py` uses an older placement and does not
reproduce those edits; **do not regenerate over the current board**.

### Ordering from JLCPCB

`python3 pcb/tools/make_fab.py` regenerates `pcb/fab/`. Regenerate the
fabrication files together after any board change.

- 2 layers, 90 × 72 mm, 1.6 mm, assembly on the top side only. Each BOM line
  has an LCSC number that was checked against the catalogue; nearly all are
  extended parts.
- Not assembled by JLC: J1, J2 and BT1 (through-hole) and U1 (the
  ESP32-C6-WROOM-1-N8 is not in the JLC library: consign it or solder it by
  hand).
- In the JLC preview check the orientation of the SOT-23, SOT-23-6, TP4056,
  LEDs and SMA diodes. U3, U4, U5 and U6 have an additional +90° correction and
  D1, D2, D5 and D7 an additional 180° polarity correction (`PART_ROT` in
  `make_fab.py`); confirm pin 1 and diode polarity in the preview.
- USB D+/D-: J1 and U3 sit next to ESP32 pins 13/14; the pair is routed on the
  top layer as two straight, parallel, equal-length tracks with ground below.
  The VBUS feed to the ESD chip hops under the pair once on the bottom layer.
- C7 and C8 are 1206 (no 10 µF / 50 V 0805 at JLC).

## Enclosure (`case/`)

![Assembly, top view](../docs/img/assembly_top.png)

![Assembly](../docs/img/assembly_iso.png)

**Board orientation.** `case.scad` uses the KiCad hole coordinates directly in
OpenSCAD's right-handed frame, so the real board sits **rotated by 180°**
compared with the KiCad view (it fits because the mounting holes are symmetric
in x). Seen from above with the gland on the left: the ESP32 module and its
antenna are at the bottom-left next to the gland wall, the 18650 holder at the
top and J2 at the opposite (right) wall with its wire entries facing that
wall. Run the probe cable across the board between the holder and the
components, strip the jacket just before J2 and loop the two wires into the
terminal from the wall side; keep the end of the vent tube open inside the box.

| Exploded | Inside |
|---|---|
| ![exploded](../docs/img/case_exploded.png) | ![inside](../docs/img/case_inside.png) |

`case/case.scad` (OpenSCAD) is a waterproof case, lid and TPU gasket with a
tongue-and-groove seal. Select the part with
`part = "case" | "lid" | "gasket" | "all"`.

- Outer size 118 × 82 × 35.6 mm without the lid, plus two 16 mm mounting ears
  on the top and bottom walls (5 mm thick, 22 mm wide, with a gusset and a
  5.5 mm countersunk hole).
- **Board mounting:** 4 standoffs with M3 heat-set inserts at the PCB holes
  H1-H4, plus 3 rest pads (Ø 6 mm, same height, no screw) under the lower part
  of the board that carries the 18650 holder: both bottom corners and one in
  the middle under the holder, clear of the BT1 pin tails. They take the force
  of inserting the cell.
- M3 heat-set inserts for 4 lid screws in posts in the side strips. The lid
  holes lie inside the gasket line: seal the screw heads with silicone or
  O-ring washers.
- **Left wall (ESP32 side):** PG9 cable gland (plastic, Ø 15.2 mm hole) in
  the middle and the USB panel socket 20 mm from it, beside the ESP32 module,
  mounted upright (12 × 5.3 mm body, 15.6 × 8.9 mm flange pocket, from the
  supplier drawing). The SCAD prints the clearances: 4.4 mm between the socket
  flange and a 22 mm gland hex, 4.2 mm between the socket body and the
  lid-screw post, and 1.6 mm between the socket body and the end of the
  module's antenna area. The USB cable to J1 is short. Seal the socket flange
  with silicone or a thin gasket.
- The metal USB socket sits close to the end of the PCB antenna. Check `rssi`
  in the final enclosure; if the signal is clearly weaker than with the board
  outside the box, increase `usb_dy` (moves the socket towards the gland).
- Print: case upright, lid flat with the tongue up, gasket in TPU 95A, 0.2 mm
  layers, 4+ perimeters. Mount the box on or beside the manhole, preferably
  with the left wall (gland and USB) facing down (see
  [docs/installation.md](../docs/installation.md)).

![Left wall](../docs/img/case_left.png)

The STLs were rendered with OpenSCAD 2021.01 and are manifold; the enclosure
has not been test-printed yet. Check the socket and gland you buy against the
parameters at the top of `case.scad` (`gland_d`, `gland_af`, `usb_*`).

## License

Hardware design files, enclosure and drawings: [CC BY-NC-SA 4.0](../LICENSES/CC-BY-NC-SA-4.0.txt).
