import json, re, sys, uuid, copy
from sx import *
import design

PROJECT = "esp32c6_tl136"
OUT = sys.argv[1]
ROOT = str(uuid.uuid5(uuid.NAMESPACE_DNS, PROJECT + "-root"))
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, PROJECT + key))

def q(s):
    return '"' + str(s).replace('"', '\\"') + '"'

def flatten(lib, name):
    s = find_symbol(lib, name)
    ext = next((x for x in s if isinstance(x, list) and x[0] == 'extends'), None)
    if not ext:
        return s
    parent = copy.deepcopy(flatten(lib, val(ext[1])))
    pname = val(parent[1])
    def rename(n):
        if isinstance(n, tuple):
            if n[1].startswith(pname + "_") or n[1] == pname:
                return ('s', name + n[1][len(pname):])
            return n
        if isinstance(n, list):
            return [rename(c) for c in n]
        return n
    parent = rename(parent)
    props = {val(x[1]): x for x in s if isinstance(x, list) and x[0] == 'property'}
    out = []
    seen = set()
    for c in parent:
        if isinstance(c, list) and c and c[0] == 'property' and val(c[1]) in props:
            out.append(props[val(c[1])]); seen.add(val(c[1]))
        else:
            out.append(c)
    # insert child-only props after the name
    extra = [p for k, p in props.items() if k not in seen]
    return out[:2] + extra + out[2:]

def lib_entry(lib, name):
    s = copy.deepcopy(flatten(lib, name))
    s[1] = ('s', lib + ":" + name)
    # nested symbols keep short names; drop (extends)
    s = [c for c in s if not (isinstance(c, list) and c and c[0] == 'extends')]
    return dump(s)

parts = design.P
libs = {}   # key -> (entry text, pins)
def get_sym(lib, name):
    k = lib + ":" + name
    if k not in libs:
        libs[k] = (lib_entry(lib, name), pins(flatten(lib, name)))
    return libs[k]

for p in parts:
    p["_pins"] = get_sym(p["lib"], p["sym"])[1]
for pn in ("GND", "+3V3", "VBUS", "PWR_FLAG"):
    get_sym("power", pn)

# ---- layout: shelf packing by block
blocks = []
for p in parts:
    if p["block"] not in blocks:
        blocks.append(p["block"])
SNAP = 2.54
def snap(v): return round(v / SNAP) * SNAP
OUTWARD = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}
MARG = 20.0
PAGE_W, PAGE_H = 420.0, 297.0
NCOL = 3
COL_W = (PAGE_W - 30.0 - 10.0 * (NCOL - 1)) / NCOL
place = {}
heads = []
frames = []

def layout_block(b, x0, y0):
    members = [p for p in parts if p["block"] == b]
    x = x0 + 4; cur = y0 + 12; row_h = 0.0; maxx = x0 + 4
    for p in members:
        xs = [pp[3] for pp in p["_pins"]]; ys = [-pp[4] for pp in p["_pins"]]
        minx, maxx, miny, maxy = min(xs), max(xs), min(ys) - 6, max(ys) + 6
        for pp in p["_pins"]:
            dx, dy = OUTWARD[pp[5]]
            nn = p["nets"].get(pp[1])
            ln = 5.08 + (0.95 * len(nn) if nn and nn not in design.POWER_SYMS else 4.0)
            ex, ey = pp[3] + dx * ln, -pp[4] + dy * ln
            minx = min(minx, ex); maxx = max(maxx, ex); miny = min(miny, ey); maxy = max(maxy, ey)
        hw = max(4.0, 0.7 * len(p["value"]), 0.7 * len(p["ref"]))
        minx = min(minx, -hw); maxx = max(maxx, hw)
        w = maxx - minx + 5; h = maxy - miny + 4
        if x + w > x0 + COL_W - 2 and x > x0 + 4:
            x = x0 + 4; cur += row_h; row_h = 0.0
        ox = snap(x - minx + 2.5); oy = snap(cur - miny + 2)
        place[p["ref"]] = (ox, oy, min(ys), max(ys))
        x += w; row_h = max(row_h, h); maxx = max(maxx, x)
    return cur + row_h + 4 - y0

col_y = [12.0] * NCOL
order = sorted(blocks, key=lambda b: -sum(1 for p in parts if p["block"] == b))
for b in order:
    c = 1 if b == "3V3 LDO" else min(range(NCOL), key=lambda i: col_y[i])
    x0 = 10.0 + c * (COL_W + 10.0); y0 = col_y[c]
    h = layout_block(b, x0, y0)
    heads.append((b, x0 + 2, y0 + 6))
    frames.append((x0, y0, COL_W, h))
    col_y[c] += h + 6
print("col bottoms", [round(c - 6) for c in col_y])
assert max(col_y) - 6 < PAGE_H - 22, col_y

body = []
n_pwr = [0]
def power_sym(net, x, y, flag=False):
    n_pwr[0] += 1
    name = "PWR_FLAG" if flag else design.POWER_SYMS[net]
    ref = "#FLG%03d" % n_pwr[0] if flag else "#PWR%03d" % n_pwr[0]
    pinnum = "1"
    k = uid("pwr%d" % n_pwr[0])
    body.append(f'''	(symbol (lib_id "power:{name}") (at {x:.2f} {y:.2f} 0) (unit 1)
		(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{k}")
		(property "Reference" "{ref}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(property "Value" "{name}" (at {x:.2f} {y+3:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(pin "{pinnum}" (uuid "{uid('pwrpin%d' % n_pwr[0])}"))
		(instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1))))
	)''')

def label(net, x, y, ang):
    just = "right bottom" if ang == 180 else "left bottom"
    body.append(f'	(label {q(net)} (at {x:.2f} {y:.2f} {ang}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid("lbl%d" % len(body))}"))')

def wire(x1, y1, x2, y2):
    body.append(f'	(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid "{uid("w%d" % len(body))}"))')

def connect(net, x, y, outward):
    if net is None:
        body.append(f'	(no_connect (at {x:.2f} {y:.2f}) (uuid "{uid("nc%d" % len(body))}"))')
        return
    if net in design.POWER_SYMS:
        power_sym(net, x, y)
        return
    dx, dy = outward
    L = 5.08
    ex, ey = x + dx * L, y + dy * L
    wire(x, y, ex, ey)
    ang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[outward]
    label(net, ex, ey, ang)

netmap = {}
for p in parts:
    ox, oy, ymin, ymax = place[p["ref"]]
    sk = p["lib"] + ":" + p["sym"]
    props = [("Reference", p["ref"], oy + ymin - 4), ("Value", p["value"], oy + ymax + 4)]
    lines = [f'	(symbol (lib_id "{sk}") (at {ox:.2f} {oy:.2f} 0) (unit 1)',
             f'		(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid("sym" + p["ref"])}")']
    for k, v, py in props:
        lines.append(f'		(property {q(k)} {q(v)} (at {ox:.2f} {py:.2f} 0) (effects (font (size 1.27 1.27))))')
    lines.append(f'		(property "Footprint" {q(p["fp"])} (at {ox:.2f} {oy:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    lines.append(f'		(property "Datasheet" "" (at {ox:.2f} {oy:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    seen = set()
    for unit, num, nm, x, y, a, t in p["_pins"]:
        if num in seen: continue
        seen.add(num)
        lines.append(f'		(pin {q(num)} (uuid "{uid("pin" + p["ref"] + num)}"))')
    lines.append(f'		(instances (project "{PROJECT}" (path "/{ROOT}" (reference "{p["ref"]}") (unit 1))))')
    lines.append('	)')
    body.append("\n".join(lines))
    for unit, num, nm, x, y, a, t in p["_pins"]:
        net = p["nets"].get(num)
        connect(net, ox + x, oy - y, OUTWARD[a])
        if net: netmap.setdefault(net, []).append((p["ref"], num))
    missing = set(p["nets"]) - {pp[1] for pp in p["_pins"]}
    assert not missing, (p["ref"], missing)

# flags: tie a PWR_FLAG to the first net occurrence region via label
fx, fy = 30.48, 579.12
for i, net in enumerate(design.FLAGS):
    x = fx + i * 30.48
    power_sym(net, x, fy, flag=True)          # symbol drawn for the net's power symbol if it exists
    # the flag's own pin sits at (x, fy); connect it to the net
    if net in design.POWER_SYMS:
        power_sym(net, x, fy)
    else:
        wire(x, fy, x, fy - 5.08); label(net, x, fy - 5.08, 90)

for i, (fx0, fy0, fw, fh) in enumerate(frames):
    body.append(f'	(rectangle (start {fx0:.2f} {fy0:.2f}) (end {fx0 + fw:.2f} {fy0 + fh:.2f}) (stroke (width 0.2) (type dash)) (fill (type none)) (uuid "{uid("frame%d" % i)}"))')
for b, hx, hy in heads:
    body.append(f'	(text {q(b)} (at {hx:.2f} {hy:.2f} 0) (effects (font (size 2.5 2.5) (bold yes)) (justify left)) (uuid "{uid("head" + b)}"))')

notes = ["ESP32-C6 + 18650 + USB (PH2.0) charging + TL-136 (4-20 mA loop) level sensor",
         "Loop: boost 24V -> TL-136 -> 100R shunt (0.4-2.0V) -> 1k/100nF -> IO0 (ADC, 12 dB atten).",
         "GPIO: IO0 loop ADC, IO1 VBAT/2 ADC, IO6 CHG_STAT, IO7 boost switch (Q4 -> P-FET Q3), IO10 status LED, IO8 strap pull-up.",
         "BOOT button on IO9 + IO2 (IO2 = LP GPIO: deep-sleep wake / AP mode). IO12/13 = USB. SYS = VBUS (diode) or BAT+ (Q5 ideal diode)."]
for i, t in enumerate(notes):
    body.append(f'	(text {q(t)} (at 12 {PAGE_H - 22 + i * 3.6:.1f} 0) (effects (font (size 1.5 1.5)) (justify left)) (uuid "{uid("note%d" % i)}"))')

out = f'''(kicad_sch
	(version 20250114)
	(generator "eeschema")
	(generator_version "9.0")
	(uuid "{ROOT}")
	(paper "A3")
	(title_block (title "ESP32-C6 TL-136 level sensor") (date "2026-11-12") (rev "A"))
	(lib_symbols
{chr(10).join(e for e, _ in libs.values())}
	)
{chr(10).join(body)}
	(sheet_instances (path "/" (page "1")))
	(embedded_fonts no)
)
'''
open(OUT, "w").write(out)
json.dump({"root": ROOT, "parts": [{k: v for k, v in p.items() if k != "_pins"} | {"uuid": uid("sym" + p["ref"]), "pinnames": {pp[1]: pp[2] for pp in p["_pins"]}} for p in parts]},
          open(OUT.replace(".kicad_sch", ".design.json"), "w"), indent=1)
print("nets:", len(netmap))
