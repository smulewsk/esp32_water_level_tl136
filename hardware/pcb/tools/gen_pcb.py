import json, sys
import pcbnew
from pcbnew import FromMM, VECTOR2I

FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
OUT = sys.argv[1]
import faulthandler; faulthandler.enable()
D = json.load(open(sys.argv[2]))
POWER = {"GND", "+3V3", "VBUS"}
BW, BH = 90.0, 72.0

# ref -> (x, y, rotation) in mm; one cluster per schematic block
PL = {
    # USB input + ESD, right next to the ESP32 so D+/D- form a short straight pair (see usb_pair)
    "J1": (54.5, 19.12, 270), "R1": (49.5, 23.12, 180), "R2": (49.5, 25.12, 180), "U3": (59.0, 24.12, 180),
    # Li-ion charger (TP4056)
    "U2": (28.5, 9, 0), "C1": (22, 4.5, 0), "C2": (35, 4.5, 0), "R3": (22.5, 13, 0), "R5": (35, 13.5, 0),
    "R4": (26, 19, 0), "D1": (31, 19, 0), "R17": (26, 22.5, 0), "D6": (31, 22.5, 0),
    # TL-136 4-20 mA interface (next to J2, left edge)
    "J2": (5.75, 26.2, 270), "D4": (19, 27, 0), "R11": (14.5, 31.5, 0), "R12": (19, 31.5, 0), "C9": (23.5, 31.5, 0), "D3": (16, 36, 0),
    # power path
    "D7": (31, 29, 0), "Q5": (38, 28.5, 0), "R21": (38, 32.5, 0), "C14": (30, 34, 0),
    # cell protection, in a row above the 18650 holder
    "U4": (28, 41, 0), "R6": (28, 37.5, 0), "C3": (33, 37.5, 0), "Q1": (36, 41, 0), "Q2": (44, 41, 0), "R7": (44, 37.5, 0), "Q6": (53, 41, 0),
    "R13": (60, 40, 0), "R14": (60, 43, 0), "C10": (65, 41.5, 0),
    # 3V3 LDO
    "U6": (44, 5, 0), "C4": (39.5, 5, 0), "C5": (50, 5, 0),
    # loop supply boost
    "U5": (14.5, 6.5, 0), "C6": (14.5, 2.8, 0), "Q3": (19, 8, 0), "R19": (19.2, 12.5, 0), "Q4": (19, 16.5, 0), "R10": (19.2, 20.5, 0),
    "D2": (13, 13.2, 0), "L1": (10, 9, 0), "R8": (9.5, 17.5, 0), "R9": (14, 17.5, 0), "C7": (5, 12, 0), "C8": (5, 15.5, 0),
    # ESP32-C6 MCU
    "U1": (73.5, 16.5, 0), "C11": (60.5, 8, 0), "C12": (60.5, 12, 0), "R15": (60.5, 4, 0), "C13": (56, 8, 0),
    "SW2": (79.5, 31, 0), "R18": (72.5, 28.5, 0), "R22": (72.5, 32, 0), "R16": (72.5, 36, 0), "D5": (77, 36, 0),
}
PL["BT1"] = (BW / 2 - 1.5, BH - 1.5 - 11.2, 0)

board = pcbnew.BOARD()
nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]
def pcb_net(n):
    return n if n in POWER else "/" + n

PADMAP = {}
for p in D["parts"]:
    nick, name = p["fp"].split(":")
    fp = pcbnew.FootprintLoad(FP + nick + ".pretty", name)
    fp.SetFPID(pcbnew.LIB_ID(nick, name))
    fp.SetReference(p["ref"]); fp.SetValue(p["value"])
    fp.SetPath(pcbnew.KIID_PATH("/" + D["root"] + "/" + p["uuid"]))
    x, y, r = PL[p["ref"]]
    board.Add(fp)
    if p["ref"] == "BT1":
        b = fp.GetBoundingBox(); c = b.GetCenter()
        fp.SetPosition(VECTOR2I(FromMM(x) - (c.x - fp.GetPosition().x), FromMM(y) - (c.y - fp.GetPosition().y)))
    else:
        fp.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
    fp.SetOrientationDegrees(r)
    for pad in fp.Pads():
        pn = pad.GetNumber()
        nn = p["nets"].get(pn)
        if nn:
            pad.SetNet(net(pcb_net(nn)))
        elif pn in p["pinnames"] and pn != "":
            pad.SetNet(net("unconnected-(%s-%s-Pad%s)" % (p["ref"], p["pinnames"][pn], pn)))
    if p["ref"] == "U1":
        fp.SetAttributes(pcbnew.FP_SMD)
        if fp.HasField("Datasheet"):
            fp.GetField("Datasheet").SetText("")
        for gi in list(fp.GraphicalItems()):
            if gi.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
                fp.Remove(gi)
    if p["ref"] in ("J1", "U5", "U3", "U6", "U2", "U4"):
        for pad in fp.Pads():
            if pad.GetNetname() == "GND":
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

for i, (hx, hy) in enumerate(((3.5, 3.5), (BW - 3.5, 3.5), (3.5, 43.5), (BW - 3.5, 43.5))):
    mh = pcbnew.FootprintLoad(FP + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    mh.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    mh.SetReference("H%d" % (i + 1)); mh.SetValue("M3")
    mh.Reference().SetVisible(False); mh.Value().SetVisible(False)
    mh.SetPosition(VECTOR2I(FromMM(hx), FromMM(hy)))
    mh.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    board.Add(mh)

# outline
def line(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); s.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2)))
    s.SetWidth(FromMM(0.1)); board.Add(s)
for a, b in [((0, 0), (BW, 0)), ((BW, 0), (BW, BH)), ((BW, BH), (0, BH)), ((0, BH), (0, 0))]:
    line(*a, *b)

board.SetCopperLayerCount(2)

import router as RT
widths = {"/CELL+": 0.6, "/BAT+": 0.4, "/SYS": 0.4, "/VBUS": 0.4, "+3V3": 0.4, "/+3V3": 0.4, "/BOOST_VIN": 0.4, "/BOOST_SW": 0.4, "/LOOP_V": 0.3,
          "/BAT-": 0.4, "/PROT_MID": 0.4, "VBUS": 0.4}
u1 = next(f for f in board.GetFootprints() if f.GetReference() == "U1")
ux = pcbnew.ToMM(u1.GetPosition().x); uy = pcbnew.ToMM(u1.GetPosition().y)
KO = (ux - 9.6, 0.0, ux + 9.6, uy - 9.0)
import time

import os
def reach(rt, gid):
    from collections import deque
    S = 0.2
    seen = set(); dq = deque()
    for ix in range(int(15 / S), int(75 / S)):
        for iy in range(int(48 / S), int(68 / S)):
            if rt.ok(1, ix * S, iy * S, 0.4, gid):
                seen.add((ix, iy)); dq.append((ix, iy)); break
        if len(dq) > 0 and len(seen) > 3:
            break
    while dq:
        ix, iy = dq.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = (ix + dx, iy + dy)
            if k in seen or not (0 < k[0] * S < BW and 0 < k[1] * S < BH):
                continue
            if rt.ok(1, k[0] * S, k[1] * S, 0.4, gid):
                seen.add(k); dq.append(k)
    return seen

EARLY = {"U3"}
def stitch(rt, early):
    gnd = nets["GND"]; gid = rt.nid("GND")
    nvia = 0
    BAD = json.load(open('/tmp/bad_vias.json')) if os.path.exists('/tmp/bad_vias.json') else []
    R = None if early else reach(rt, gid)
    inreach = lambda x, y: R is None or (round(x / 0.2), round(y / 0.2)) in R
    for pad in rt.pads["GND"]:
        if len(pad["layers"]) == 2 or (pad["ref"] in EARLY) != early or id(pad) in rt.stitched:
            continue
        rt.stitched.add(id(pad))
        cx, cy = pad["c"]
        done = False
        for dist in ((1.8, 2.3) if early else (1.0, 1.4, 1.8, 2.3, 3.0, 3.6, 4.4, 5.2)):
            for dx, dy in (((-1, 0),) if early else ((1, 0), (-1, 0), (0, 1), (0, -1))):
                vx, vy = round(cx + dx * dist, 1), round(cy + dy * dist, 1)
                if not (1 < vx < BW - 1 and 1 < vy < BH - 1) or not rt.via_ok(vx, vy, gid) or [vx, vy] in BAD or not inreach(vx, vy):
                    continue
                n = int(dist / 0.1)
                if all(rt.ok(0, cx + dx * k * 0.1, cy + dy * k * 0.1, 0.15, gid) for k in range(n + 1)):
                    rt.new_vias.append((vx, vy, "GND")); rt.vias.append((vx, vy))
                    rt.new_tracks.append((0, cx, cy, vx, vy, 0.3, "GND"))
                    for l in (0, 1):
                        rt.add_rect(l, vx - 0.3, vy - 0.3, vx + 0.3, vy + 0.3, gid)
                    rt.add_rect(0, min(cx, vx) - 0.15, min(cy, vy) - 0.15, max(cx, vx) + 0.15, max(cy, vy) + 0.15, gid)
                    done = True; nvia += 1; break
            if done: break
        if not done:
            cands = sorted(((abs(i) + abs(j), i, j) for i in range(-90, 91) for j in range(-90, 91) if i and j))
            for _, i, j in cands:
                vx, vy = round(cx + i * 0.1, 1), round(cy + j * 0.1, 1)
                if not (1 < vx < BW - 1 and 1 < vy < BH - 1) or not rt.via_ok(vx, vy, gid) or [vx, vy] in BAD or not inreach(vx, vy):
                    continue
                for corner in ((vx, cy), (cx, vy)):
                    segs = [(cx, cy, corner[0], corner[1]), (corner[0], corner[1], vx, vy)]
                    good = True
                    for sx, sy, ex, ey in segs:
                        n = int(max(abs(ex - sx), abs(ey - sy)) / 0.1 + 0.5)
                        if not all(rt.ok(0, sx + (ex - sx) * k / max(n, 1), sy + (ey - sy) * k / max(n, 1), 0.1, gid) for k in range(n + 1)):
                            good = False; break
                    if good:
                        for sx, sy, ex, ey in segs:
                            rt.new_tracks.append((0, sx, sy, ex, ey, 0.2, "GND"))
                            rt.add_rect(0, min(sx, ex) - 0.15, min(sy, ey) - 0.15, max(sx, ex) + 0.15, max(sy, ey) + 0.1, gid)
                        rt.new_vias.append((vx, vy, "GND")); rt.vias.append((vx, vy))
                        for l in (0, 1):
                            rt.add_rect(l, vx - 0.3, vy - 0.3, vx + 0.3, vy + 0.3, gid)
                        done = True; nvia += 1; break
                if done: break
        if not done: rt.failed.append(('GND', pad['ref'] + '.' + pad['num'], 'via'))

    return nvia

SEED = [0]
WP = 0.25   # D+/D- track width

def usb_pair(rt):
    """Pre-route J1 -> U3 -> U1 D+/D- as a symmetric, top-layer-only pair and keep B.Cu under it a pure GND plane."""
    def pc(net, ref, num):
        return next(p["c"] for p in rt.pads[net] if p["ref"] == ref and p["num"] == num)
    def trk(pts, w, name, guard):
        for a, b in zip(pts, pts[1:]):
            rt.new_tracks.append((0, a[0], a[1], b[0], b[1], w, name))
            g = w / 2 + guard
            rt.add_rect(0, min(a[0], b[0]) - g, min(a[1], b[1]) - g, max(a[0], b[0]) + g, max(a[1], b[1]) + g, rt.nid(name))
    def left(p0, p1):
        dy = abs(p1[1] - p0[1]); xa = p1[0] - 1.0 - dy
        return [p0, (xa, p0[1]), (xa + dy, p1[1]), p1]
    def right(p0, p1):
        dy = abs(p1[1] - p0[1]); xa = p0[0] + 1.5
        return [p0, (xa, p0[1]), (xa + dy, p1[1]), p1]
    for net, j, ul, ur, u1 in (("/USB_DM", "2", "4", "3", "13"), ("/USB_DP", "5", "6", "1", "14")):
        trk(left(pc(net, "J1", j), pc(net, "U3", ul)), WP, net, 0.3)
        trk([pc(net, "U3", ul), pc(net, "U3", ur)], WP, net, 0.3)
        trk(right(pc(net, "U3", ur), pc(net, "U1", u1)), WP, net, 0.3)
    # VBUS pad of U3 sits between D+ and D-, so it needs one short B.Cu hop to reach J1 pin 1
    v1 = pc("VBUS", "J1", "1"); v5 = pc("VBUS", "U3", "5"); hx = 56.0
    trk([v5, (hx, v5[1])], 0.4, "VBUS", 0.0)
    rt.new_vias.append((hx, v5[1], "VBUS")); rt.vias.append((hx, v5[1]))
    for l in (0, 1):
        rt.add_rect(l, hx - 0.3, v5[1] - 0.3, hx + 0.3, v5[1] + 0.3, rt.nid("VBUS"))
    rt.new_tracks.append((1, hx, v5[1], hx, v1[1], 0.4, "VBUS"))
    rt.new_tracks.append((1, hx, v1[1], v1[0], v1[1], 0.4, "VBUS"))
    gp = pc("GND", "U3", "2"); vx, vy = round(gp[0] + 1.26, 2), gp[1]
    trk([gp, (vx, vy)], 0.3, "GND", 0.0)
    rt.new_vias.append((vx, vy, "GND")); rt.vias.append((vx, vy))
    gid = rt.nid("GND")
    for l in (0, 1):
        rt.add_rect(l, vx - 0.3, vy - 0.3, vx + 0.3, vy + 0.3, gid)
    for p in rt.pads["GND"]:
        if p["ref"] == "U3" and p["num"] == "2":
            rt.stitched.add(id(p))
    # only GND may use B.Cu under/around the pair
    x0 = pc("VBUS", "J1", "1")[0] + 0.7; x1 = pc("/USB_DM", "U1", "13")[0] + 0.5
    y0 = pc("/USB_DM", "J1", "2")[1] - 1.0; y1 = pc("/USB_DP", "J1", "5")[1] + 1.0
    rt.add_rect(1, x0, y0, x1, y1, gid)
    rt.add_rect(0, x0, y0 + 1.5, 62.0, y1 - 1.5, -1)
    rt.pads["VBUS"] = [p for p in rt.pads["VBUS"] if not (p["ref"] == "U3" and p["num"] == "5")]
    rt.seed = {"VBUS": {("J1", "1")}}

def attempt(priority):
    rt = RT.Router(board, widths, bounds=(0, 0, BW, BH))
    rt.add_keepout(*KO)
    rt.failed = []
    rt.stitched = set()
    usb_pair(rt)
    rt.nvia = stitch(rt, True)
    order = []
    for name, pads in rt.pads.items():
        if name in ("GND", "/USB_DM", "/USB_DP"):
            continue
        xs = [p["c"][0] for p in pads]; ys = [p["c"][1] for p in pads]
        pr = priority.index(name) if name in priority else (100 if name == 'GND' else 99)
        jit = random.Random(SEED[0] * 1000 + len(name)).random() * 8 * (SEED[0] > 5)
        order.append((pr, (len(pads) > 2) + 0.0, (max(xs) - min(xs)) + (max(ys) - min(ys)) + jit, name))
    order.sort()
    for *_, name in order:
        rt.route_net(name)
    if not rt.failed:
        rt.nvia += stitch(rt, False)
    return rt

if '--place' in sys.argv:
    pcbnew.SaveBoard(OUT, board); sys.exit(0)

priority = []
import random
for i in range(14):
    SEED[0] = i
    rt = attempt(priority)
    print("attempt", i, "failed:", rt.failed, flush=True)
    if not rt.failed:
        break
    for f in rt.failed:
        if f[0] in priority: priority.remove(f[0])
        priority.insert(0, f[0])

print("gnd vias", rt.nvia)
gnd = nets["GND"]
rt.write(board, nets)

def zone(layer):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(gnd)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetMinThickness(FromMM(0.25)); z.SetThermalReliefGap(FromMM(0.3)); z.SetThermalReliefSpokeWidth(FromMM(0.35))
    z.SetLocalClearance(FromMM(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in ((0.3, 0.3), (BW - 0.3, 0.3), (BW - 0.3, BH - 0.3), (0.3, BH - 0.3)):
        o.Append(FromMM(x), FromMM(y))
    board.Add(z)
    return z
zones = [zone(pcbnew.B_Cu)]

ko = pcbnew.ZONE(board)
ko.SetIsRuleArea(True); ko.SetDoNotAllowZoneFills(True); ko.SetDoNotAllowTracks(True); ko.SetDoNotAllowVias(True)
ko.SetDoNotAllowFootprints(False); ko.SetDoNotAllowPads(False)
ko.SetLayerSet(pcbnew.LSET.AllCuMask())
o = ko.Outline(); o.NewOutline()
for x, y in ((KO[0], KO[1]), (KO[2], KO[1]), (KO[2], KO[3]), (KO[0], KO[3])):
    o.Append(FromMM(x), FromMM(y))
ko.SetZoneName("ESP32 antenna keepout")
board.Add(ko)

pcbnew.SaveBoard(OUT, board); print('pre-fill saved', flush=True)
if '--fill' in sys.argv:
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

t = pcbnew.PCB_TEXT(board)
t.SetText("ESP32-C6 TL-136 rev A"); t.SetLayer(pcbnew.F_SilkS)
t.SetPosition(VECTOR2I(FromMM(30), FromMM(2))); t.SetTextSize(VECTOR2I(FromMM(1), FromMM(1)))
board.Add(t)

pcbnew.SaveBoard(OUT, board)
print("saved", OUT)
