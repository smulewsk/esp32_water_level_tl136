# run with KiCad python: lists GND vias not embedded in the filled B.Cu plane
import pcbnew, json, sys
from pcbnew import VECTOR2I, ToMM
b = pcbnew.LoadBoard(sys.argv[1])
z = [z for z in b.Zones() if not z.GetIsRuleArea()][0]
polys = z.GetFilledPolysList(pcbnew.B_Cu)
bad = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
        p = t.GetPosition()
        if not polys.Collide(VECTOR2I(p.x, p.y), 0):
            bad.append([round(ToMM(p.x), 1), round(ToMM(p.y), 1)])
old = json.load(open('/tmp/bad_vias.json')) if __import__('os').path.exists('/tmp/bad_vias.json') else []
json.dump(old + [x for x in bad if x not in old], open('/tmp/bad_vias.json', 'w'))
print("BAD", bad)
