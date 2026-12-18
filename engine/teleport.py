# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import array
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import featurelib as fl
import jsonedit as je
import teleportdata

FEATURE = 'teleport'
PED, SPAWN = 0xe528fe31, 0xec2a7ce9
SCRIPT = '$0x24d043f2'
K_MODEL, K_POS = '$0x4e97df33', '$0x0c928991'
K_SPAWN_DATA, K_LAST_POS, K_LAST_CHAR = '$0xdee94c27', '$0x2118c848', '$0x72f469e2'
AXES = ('$x', '$y', '$z')
CHARACTERS = {fl.joaat('player_lucia'): 'lucia', fl.joaat('player_jason'): 'jason'}
GRID_FILE = Path(getattr(sys, '_MEIPASS', None) or Path(__file__).resolve().parent.parent) / 'ui' / 'map' / 'ground.bin.gz'
LIFT = 1.5
HIGH = 30.0
SHORE_Z = 1.0
SHORE_CELLS = 2
BELOW_M = 3.0
Z_RANGE = (-100.0, 1000.0)
LEVELS = ('street', 'lowest', 'upper')
NONE, WATER = 0, 1
ROAD_BIT = 0x8000
SPOTS = {s[0]: s for s in teleportdata.SPOTS}
_GRID = {}


def _planes(raw, at, n):
    lo, hi = raw[at:at + n], raw[at + n:at + 2 * n]
    if len(hi) != n:
        raise fl.FeatureError('layout_changed')
    b = bytearray(2 * n)
    b[0::2], b[1::2] = lo, hi
    a = array.array('H', bytes(b))
    if sys.byteorder == 'big':
        a.byteswap()
    return a


def grid():
    if not _GRID:
        raw = gzip.decompress(GRID_FILE.read_bytes())
        if raw[:4] != b'SGGR':
            raise fl.FeatureError('layout_changed')
        ver, cell, w, h, x_min, y_max = struct.unpack_from('<HHHHii', raw, 4)
        n = w * h
        if ver != 2 or len(raw) != 20 + 6 * n:
            raise fl.FeatureError('layout_changed')
        street, down, up = (_planes(raw, 20 + 2 * n * k, n) for k in range(3))
        _GRID.update(cell=cell, w=w, h=h, x_min=x_min, y_max=y_max, street=street, down=down, up=up)
    return _GRID


def bounds():
    g = grid()
    return {'x': (float(g['x_min']), float(g['x_min'] + g['w'] * g['cell'])),
            'y': (float(g['y_max'] - g['h'] * g['cell']), float(g['y_max'])), 'z': Z_RANGE}


def _ped_path():
    return [fl.CODE, fl.key(PED)]


def _spawn_path():
    return [SCRIPT, fl.key(SPAWN), '$0x45a134ec', K_SPAWN_DATA]


def _num(tok):
    try:
        return float(tok)
    except ValueError:
        raise fl.FeatureError('layout_changed')


def _pos(t, path):
    try:
        if set(k for k, _ in je.members(t, path)) != set(AXES):
            raise fl.FeatureError('layout_changed')
        toks = tuple(je.get(t, path + [a]) for a in AXES)
    except je.PathError as e:
        raise fl.FeatureError('layout_changed') from e
    return tuple(_num(x) for x in toks), toks


def _state(s):
    ped, spawn = s.text(PED), s.text(SPAWN)
    try:
        model = int(je.get(ped, _ped_path() + [K_MODEL])) & fl.M32
        last = int(je.get(spawn, _spawn_path() + [K_LAST_CHAR])) & fl.M32
    except (je.PathError, ValueError) as e:
        raise fl.FeatureError('layout_changed') from e
    pos, ptok = _pos(ped, _ped_path() + [K_POS])
    sp, stok = _pos(spawn, _spawn_path() + [K_LAST_POS])
    if not model or not any(pos):
        raise fl.FeatureError('teleport_no_player')
    if model not in CHARACTERS or model != last:
        raise fl.FeatureError('teleport_character')
    return {'character': CHARACTERS[model], 'ped': pos, 'spawn': sp, 'tokens': (ptok, stok)}


def label(spot):
    _, _, what, n, kind = spot[:5]
    name = ('Save spot: ' + what if what else 'Save spot') if kind == 'save' else what
    return '%s %d' % (name, n) if n else name


def _spot_dict(x):
    sid, area, what, n, kind, px, py, pz = x
    return {'id': sid, 'area': area, 'what': what, 'n': n, 'kind': kind, 'label': label(x), 'x': px, 'y': py, 'z': pz,
            'high': kind == 'save' and pz > HIGH}


def nearest(x, y):
    best = min(teleportdata.SPOTS, key=lambda p: math.hypot(p[5] - x, p[6] - y))
    return best, math.hypot(best[5] - x, best[6] - y)


def _number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def _z(v):
    return round((v - 4000) / 10.0, 1)


def ground(x, y, level='street'):
    if not (_number(x) and _number(y)) or level not in LEVELS:
        raise fl.FeatureError('bad_request')
    g, B = grid(), bounds()
    if not (B['x'][0] <= x < B['x'][1] and B['y'][0] < y <= B['y'][1]):
        raise fl.FeatureError('out_of_range')
    c, r = int((x - g['x_min']) // g['cell']), int((g['y_max'] - y) // g['cell'])
    i = r * g['w'] + c
    s, d, u = g['street'][i], g['down'][i], g['up'][i]
    deck = bool(u & ROAD_BIT)
    u &= ~ROAD_BIT
    if s == WATER:
        if level != 'upper' or not u:
            raise fl.FeatureError('teleport_water')
        street, low, high = None, None, _z(u)
    elif s == NONE:
        raise fl.FeatureError('teleport_no_ground')
    else:
        street, low, high = _z(s), _z(s - d) if d else None, _z(s + u) if u else None
    want = {'street': street, 'lowest': low, 'upper': high}[level]
    same = want is None
    surface = street if same else want
    if level == 'upper' and not same:
        conf = 'deck' if deck else 'upper'
    elif level == 'lowest' and not same:
        conf = 'lower'
    elif surface <= SHORE_Z and _near_water(g, c, r):
        conf = 'shore'
    else:
        conf = 'ground'
    return {'x': float(x), 'y': float(y), 'level': level, 'surface': surface, 'z': round(surface + LIFT, 2),
            'street': street, 'low': low, 'high': high, 'deck': deck and high is not None, 'confidence': conf, 'same': same}


def _near_water(g, c, r):
    k = SHORE_CELLS
    for rr in range(max(0, r - k), min(g['h'], r + k + 1)):
        for cc in range(max(0, c - k), min(g['w'], c + k + 1)):
            if g['street'][rr * g['w'] + cc] == WATER:
                return True
    return False


def read(b):
    out = {'feature': FEATURE, 'risk': 'experimental', 'spots': [_spot_dict(x) for x in teleportdata.SPOTS],
           'areas': list(teleportdata.AREA_ORDER), 'bounds': bounds(), 'lift': LIFT, 'belowM': BELOW_M, 'shoreZ': SHORE_Z,
           'cell': grid()['cell'], 'problem': None}
    try:
        st = _state(fl.Save(b))
    except fl.FeatureError as e:
        out['problem'] = str(e)
        return out
    x, y, z = st['spawn']
    spot, dist = nearest(x, y)
    out.update(character=st['character'], position={'x': x, 'y': y, 'z': z},
               ped={'x': st['ped'][0], 'y': st['ped'][1], 'z': st['ped'][2]},
               apart=round(math.dist(st['ped'], st['spawn']), 2), area=teleportdata.area_of(x, y),
               nearest=dict(_spot_dict(spot), distance=round(dist, 1)))
    return out


MARKER_LABEL = {'ground': 'Map marker at street level', 'shore': "Map marker at the water's edge",
                'lower': 'Map marker on the lowest level', 'upper': 'Map marker on an upper floor or roof',
                'deck': 'Map marker on a road deck (bridge or overpass)'}


def _target(choice):
    if not isinstance(choice, dict) or len(choice) != 1:
        raise fl.FeatureError('bad_request')
    if 'marker' in choice:
        c = choice['marker']
        if not isinstance(c, dict) or not {'x', 'y'} <= set(c) <= {'x', 'y', 'level'}:
            raise fl.FeatureError('bad_request')
        g = ground(c['x'], c['y'], c.get('level', 'street'))
        return (g['x'], g['y'], g['z']), MARKER_LABEL[g['confidence']]
    if 'spot' in choice:
        x = SPOTS.get(choice['spot']) if isinstance(choice['spot'], str) else None
        if not x:
            raise fl.FeatureError('bad_request')
        return (x[5], x[6], x[7]), '%s, %s' % (x[1], label(x))
    c = choice.get('custom')
    if not isinstance(c, dict) or set(c) != {'x', 'y', 'z'}:
        raise fl.FeatureError('bad_request')
    if not all(_number(c[a]) for a in ('x', 'y', 'z')):
        raise fl.FeatureError('bad_request')
    x, y, z = (float(c[a]) for a in ('x', 'y', 'z'))
    if not Z_RANGE[0] <= z <= Z_RANGE[1]:
        raise fl.FeatureError('out_of_range')
    g = ground(x, y, 'lowest')
    floor = g['surface']
    if z < floor - BELOW_M:
        raise fl.FeatureError('teleport_below_ground')
    return (x, y, z + LIFT), 'Custom position'


def apply(b, choice):
    target, label = _target(choice)
    s = fl.Save(b)
    st = _state(s)
    toks = tuple(je.fmt_float(v + 0.0) for v in target)
    if st['tokens'] == (toks, toks):
        return b, []
    for h, path in ((PED, _ped_path() + [K_POS]), (SPAWN, _spawn_path() + [K_LAST_POS])):
        t = s.text(h)
        for a, tok in zip(AXES, toks):
            t = je.put(t, path + [a], tok)
        s.set_text(h, t)
    out = s.build()
    after = _state(fl.Save(out))
    want = tuple(float(x) for x in toks)
    if after['ped'] != want or after['spawn'] != want or after['character'] != st['character']:
        raise fl.FeatureError('verify_failed')
    p = json.loads(fl.Save(out).text(PED))[fl.CODE][fl.key(PED)][K_POS]
    if (p['$x'], p['$y'], p['$z']) != want:
        raise fl.FeatureError('verify_failed')
    fmt = lambda v: '%.1f, %.1f, %.1f' % v
    return out, [{'what': 'world', 'label': 'Load-in position', 'from': fmt(st['spawn']), 'to': '%s (%s)' % (label, fmt(want))}]
