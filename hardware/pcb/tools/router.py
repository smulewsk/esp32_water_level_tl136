"""Minimal two-layer Manhattan maze router for pcbnew boards (pure python)."""
import heapq, math
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I

GRID = 0.1
CL = 0.2
VIA_D, VIA_DRILL = 0.6, 0.3
EDGE = 0.4

class Router:
    def __init__(self, board, widths, default_w=0.2, bounds=(0, 0, 100, 80)):
        self.b = board
        self.widths = widths
        self.dw = default_w
        self.x0, self.y0, self.x1, self.y1 = bounds
        self.nx = int(round((self.x1 - self.x0) / GRID)) + 1
        self.ny = int(round((self.y1 - self.y0) / GRID)) + 1
        self.buckets = [dict(), dict()]  # per layer
        self.BS = 2.0
        self.netid = {}
        self.pads = {}
        self.new_tracks = []  # (layer, x1,y1,x2,y2,w,netname)
        self.new_vias = []
        self.vias = []
        self.failed = []
        self._load()

    def nid(self, name):
        if name not in self.netid:
            self.netid[name] = len(self.netid) + 1
        return self.netid[name]

    def add_rect(self, layer, x0, y0, x1, y1, net):
        bs = self.BS
        for bx in range(int((x0 - 1) // bs), int((x1 + 1) // bs) + 1):
            for by in range(int((y0 - 1) // bs), int((y1 + 1) // bs) + 1):
                self.buckets[layer].setdefault((bx, by), []).append((x0, y0, x1, y1, net))

    def _load(self):
        b = self.b
        for fp in b.GetFootprints():
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                r = (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom()))
                name = pad.GetNetname()
                net = self.nid(name) if name else -1
                layers = []
                if pad.IsOnLayer(pcbnew.F_Cu): layers.append(0)
                if pad.IsOnLayer(pcbnew.B_Cu): layers.append(1)
                for l in layers:
                    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        self.add_rect(l, r[0] - 0.1, r[1] - 0.1, r[2] + 0.1, r[3] + 0.1, -1)
                    else:
                        self.add_rect(l, *r, net)
                if not layers and pad.GetDrillSizeX() > 0:
                    m = 0.1
                    for l in (0, 1):
                        self.add_rect(l, r[0] - m, r[1] - m, r[2] + m, r[3] + m, -1)
                if net != -1:
                    c = pad.GetPosition()
                    self.pads.setdefault(name, []).append(
                        dict(r=r, c=(ToMM(c.x), ToMM(c.y)), layers=layers, ref=fp.GetReference(), num=pad.GetNumber()))
        for l in (0, 1):
            e = EDGE
            self.add_rect(l, self.x0 - 5, self.y0 - 5, self.x1 + 5, self.y0 + e, -1)
            self.add_rect(l, self.x0 - 5, self.y1 - e, self.x1 + 5, self.y1 + 5, -1)
            self.add_rect(l, self.x0 - 5, self.y0 - 5, self.x0 + e, self.y1 + 5, -1)
            self.add_rect(l, self.x1 - e, self.y0 - 5, self.x1 + 5, self.y1 + 5, -1)

    def add_keepout(self, x0, y0, x1, y1):
        for l in (0, 1):
            self.add_rect(l, x0, y0, x1, y1, -1)

    def ok(self, layer, x, y, h, net):
        r = h + CL
        bs = self.BS
        for rect in self.buckets[layer].get((int(x // bs), int(y // bs)), ()):
            if rect[4] == net:
                continue
            if rect[0] - r < x < rect[2] + r and rect[1] - r < y < rect[3] + r:
                return False
        return True

    def via_ok(self, x, y, net):
        for vx, vy in self.vias:
            if abs(vx - x) < 1.0 and abs(vy - y) < 1.0:
                return False
        r = VIA_D / 2
        return self.ok(0, x, y, r, net) and self.ok(1, x, y, r, net)

    def route_net(self, name, pairs_order=None):
        pads = self.pads[name]
        net = self.nid(name)
        w = self.widths.get(name, self.dw)
        h = w / 2
        # Prim on pad centres
        seed = getattr(self, "seed", {}).get(name)
        connected = [i for i, p in enumerate(pads) if seed and (p["ref"], p["num"]) in seed] or [0]
        rest = [i for i in range(len(pads)) if i not in connected]
        while rest:
            best = None
            for j in rest:
                for i in connected:
                    d = abs(pads[i]["c"][0] - pads[j]["c"][0]) + abs(pads[i]["c"][1] - pads[j]["c"][1])
                    if best is None or d < best[0]:
                        best = (d, i, j)
            _, i, j = best
            path = self.astar(pads[i], pads[j], net, h)
            if path is None:
                self.failed.append((name, pads[i]["ref"] + "." + pads[i]["num"], pads[j]["ref"] + "." + pads[j]["num"]))
            else:
                self.commit(path, name, net, w, pads[i], pads[j])
            connected.append(j); rest.remove(j)

    def cells_in_pad(self, pad, h=0.0):
        x0, y0, x1, y1 = pad["r"]
        mx = min(h, (x1 - x0) / 2); my = min(h, (y1 - y0) / 2)
        x0 += mx; x1 -= mx; y0 += my; y1 -= my
        ix0 = math.ceil((x0 - self.x0) / GRID - 1e-9); ix1 = math.floor((x1 - self.x0) / GRID + 1e-9)
        iy0 = math.ceil((y0 - self.y0) / GRID - 1e-9); iy1 = math.floor((y1 - self.y0) / GRID + 1e-9)
        out = []
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                out.append((ix, iy))
        return out

    def astar(self, pa, pb, net, h):
        nx, ny = self.nx, self.ny
        gx = {c for c in self.cells_in_pad(pb, h)}
        if not gx:
            return None
        tcx = (pb["r"][0] + pb["r"][2]) / 2; tcy = (pb["r"][1] + pb["r"][3]) / 2
        tix = (tcx - self.x0) / GRID; tiy = (tcy - self.y0) / GRID
        glayers = pb["layers"]
        open_ = []
        gbest = {}
        parent = {}
        def key(ix, iy, l, d): return (ix, iy, l, d)
        for (ix, iy) in self.cells_in_pad(pa, h):
            for l in pa["layers"]:
                k = key(ix, iy, l, 4)
                gbest[k] = 0
                f = abs(ix - tix) + abs(iy - tiy)
                heapq.heappush(open_, (f * 1.4, 0.0, k))
                parent[k] = None
        DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
        count = 0
        ok = self.ok
        while open_:
            f, g, k = heapq.heappop(open_)
            if g > gbest.get(k, 1e18) + 1e-9:
                continue
            ix, iy, l, d = k
            count += 1
            if count > 400000:
                return None
            if (ix, iy) in gx and l in glayers:
                path = []
                while k is not None:
                    path.append(k); k = parent[k]
                return path[::-1]
            for nd, (dx, dy) in enumerate(DIRS):
                jx, jy = ix + dx, iy + dy
                if not (0 <= jx < nx and 0 <= jy < ny):
                    continue
                x = self.x0 + jx * GRID; y = self.y0 + jy * GRID
                if not ok(l, x, y, h, net):
                    continue
                ng = g + 1.0 + (0.6 if (d != 4 and d != nd) else 0.0) + (2.5 if l == 1 else 0.0)
                nk = (jx, jy, l, nd)
                if ng < gbest.get(nk, 1e18):
                    gbest[nk] = ng; parent[nk] = k
                    heapq.heappush(open_, (ng + 1.4 * (abs(jx - tix) + abs(jy - tiy)), ng, nk))
            # via
            x = self.x0 + ix * GRID; y = self.y0 + iy * GRID
            nl = 1 - l
            nk = (ix, iy, nl, 4)
            ng = g + 30.0
            if ng < gbest.get(nk, 1e18) and self.via_ok(x, y, net) and ok(nl, x, y, h, net):
                gbest[nk] = ng; parent[nk] = k
                heapq.heappush(open_, (ng + 1.4 * (abs(ix - tix) + abs(iy - tiy)), ng, nk))
        return None

    def commit(self, path, name, net, w, pa, pb):
        pts = [(self.x0 + ix * GRID, self.y0 + iy * GRID, l) for ix, iy, l, d in path]
        # collapse into segments / vias
        segs = []
        i = 0
        cur = [pts[0]]
        for p in pts[1:]:
            if p[2] != cur[-1][2]:
                segs.append(("track", cur)); segs.append(("via", p[:2])); cur = [p]
            else:
                cur.append(p)
        segs.append(("track", cur))
        for (pad, p) in ((pa, pts[0]), (pb, pts[-1])):
            cx, cy = pad["c"]
            if (p[0], p[1]) != (cx, cy):
                self.new_tracks.append((p[2], p[0], p[1], cx, p[1], w, name))
                self.new_tracks.append((p[2], cx, p[1], cx, cy, w, name))
        for kind, data in segs:
            if kind == "via":
                self.new_vias.append((data[0], data[1], name)); self.vias.append((data[0], data[1]))
                r = VIA_D / 2
                for l in (0, 1):
                    self.add_rect(l, data[0] - r, data[1] - r, data[0] + r, data[1] + r, net)
                continue
            # merge collinear
            pts2 = data
            l = pts2[0][2]
            start = pts2[0]; prev = pts2[0]; dirv = None
            for p in pts2[1:]:
                dv = (round(p[0] - prev[0], 3), round(p[1] - prev[1], 3))
                if dirv is None:
                    dirv = dv
                elif dv != dirv:
                    self._seg(l, start, prev, w, name, net)
                    start = prev; dirv = dv
                prev = p
            if prev != start:
                self._seg(l, start, prev, w, name, net)

    def _seg(self, l, a, b, w, name, net):
        h = w / 2
        self.new_tracks.append((l, a[0], a[1], b[0], b[1], w, name))
        self.add_rect(l, min(a[0], b[0]) - h, min(a[1], b[1]) - h, max(a[0], b[0]) + h, max(a[1], b[1]) + h, net)

    def write(self, board, nets):
        for l, x1, y1, x2, y2, w, name in self.new_tracks:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); t.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2)))
            t.SetWidth(FromMM(w)); t.SetLayer(pcbnew.F_Cu if l == 0 else pcbnew.B_Cu)
            t.SetNet(nets[name]); board.Add(t)
        for x, y, name in self.new_vias:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
            v.SetWidth(FromMM(VIA_D)); v.SetDrill(FromMM(VIA_DRILL))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(nets[name]); board.Add(v)
