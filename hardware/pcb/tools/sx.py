import re
SYM = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/"

def parse(text):
    toks = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()"]+', text)
    pos = 0
    def rd():
        nonlocal pos
        t = toks[pos]; pos += 1
        if t == '(':
            l = []
            while toks[pos] != ')':
                l.append(rd())
            pos += 1
            return l
        if t.startswith('"'):
            return ('s', t[1:-1])
        return t
    out = []
    while pos < len(toks):
        out.append(rd())
    return out

def val(x):
    return x[1] if isinstance(x, tuple) else x

_cache = {}
def load_lib(lib):
    if lib not in _cache:
        _cache[lib] = parse(open(SYM + lib + ".kicad_sym").read())[0]
    return _cache[lib]

def find_symbol(lib, name):
    for n in load_lib(lib):
        if isinstance(n, list) and n and n[0] == 'symbol' and val(n[1]) == name:
            return n
    raise KeyError(lib + ":" + name)

def dump(n, ind=0):
    """serialize back to kicad text"""
    if isinstance(n, tuple):
        return '"' + n[1] + '"'
    if isinstance(n, list):
        return '(' + ' '.join(dump(c) for c in n) + ')'
    return n

def pins(sym):
    """list of (unit, number, name, x, y, angle, type)"""
    res = []
    def walk(n, unit):
        for c in n:
            if isinstance(c, list) and c:
                if c[0] == 'symbol':
                    m = re.search(r'_(\d+)_(\d+)$', val(c[1]))
                    walk(c, int(m.group(1)))
                elif c[0] == 'pin':
                    at = next(x for x in c if isinstance(x, list) and x[0] == 'at')
                    nm = next(x for x in c if isinstance(x, list) and x[0] == 'name')
                    nu = next(x for x in c if isinstance(x, list) and x[0] == 'number')
                    res.append((unit, val(nu[1]), val(nm[1]), float(at[1]), float(at[2]), int(float(at[3])), c[1]))
    walk(sym, 0)
    return res
