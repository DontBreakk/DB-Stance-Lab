# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import functools

import garageconfigs as _gc
import garageplateart as _pa
import garagelights as _gl
import garagewheels as _gw
import garagemods as _gm
from garagemods import ITEM, ITEMS, LOOSE, LOOSE_SLOT, NAME, NAMES, GROUP, GROUPS, LISTS, MODS, SHARED, words  # noqa: F401
import money

J = money.joaat
CONFIG_KEY = 'active_config'
TINT_SLOT = 'light_tint_rear'
TINT_LABEL = 'Tail light tint'


def _extra_rows():
    out = {}
    for mh, rows in _gc.EXTRA.items():
        out[mh] = [(k, lab, words(o), words(s), n) for k, lab, o, s, n in rows]
    for mh in _gc.TINT_MODELS:
        out.setdefault(mh, []).append((TINT_SLOT, TINT_LABEL, tuple(_gc.TINT_REAR), (), True))
    return out


EXTRA_ROWS = _extra_rows()
EXTRA_LABELS = {}
for _rows in EXTRA_ROWS.values():
    for _k, _lab, _o, _s, _n in _rows:
        EXTRA_LABELS.setdefault(_k, _lab)
# LOCAL (DB Stance Lab, 19 Dec 2026): indicator tints, slots indicator_tint_front/rear (joaat d0fabda3/d3e631b2, the
# game's "Indicator Light Tint Color", 14 shared words each, in 173 cars' tuning lists). Written as a word only (no shop
# row); tested in game on the Feroci (owner, 19 Dec 2026): the indicators tint.
_IND_NAMES = ('Clear', 'Smoked 2%', 'Smoked 10%', 'Smoked 20%', 'Smoked 29%', 'Smoked 37%', 'Blue', 'White', 'Green', 'Yellow',
              'Orange', 'Red', 'Pink', 'Purple')
IND = {
    'indicator_tint_front': ('Front indicator tint', (0x606434c7, 0x8e58abd0, 0x7231f5b3, 0x4da807bc, 0x7023e483, 0x8e3122cd, 0x6b67bfce,
                                                      0x9be0fd10, 0x587d2bd8, 0x8e3a7586, 0xfd418471, 0xa541695b, 0x619d791b, 0x6ca41845)),
    'indicator_tint_rear': ('Rear indicator tint', (0x6ddd22dd, 0x6f0c1df1, 0x5bac716a, 0x68260ba5, 0xabef5466, 0xd191a1ee, 0x9eb4c60d,
                                                    0x59803541, 0x4d64a41c, 0x9ece0de0, 0xad04da35, 0xc3b5e57d, 0x990dafd3, 0x0efa82fc)),
}
for _k, (_lab, _ws) in IND.items():
    EXTRA_LABELS[_k] = _lab
_GM_LABELS = dict(_gm.SLOTS)
LIGHT_KEYS = tuple(k for k, *_ in _gl.LIGHTS)
for _k, _lab, _cid, _ws in _gl.LIGHTS:
    if _k not in _GM_LABELS and (EXTRA_LABELS.get(_k) or 'Hidden slot').startswith('Hidden slot'):
        EXTRA_LABELS[_k] = _lab
EXTRA_KEYS = frozenset(EXTRA_LABELS)
SLOTS = tuple(_gm.SLOTS) + tuple(sorted(EXTRA_LABELS.items(), key=lambda kv: (kv[0].startswith('x_'), kv[1])))
LABELS = dict(SLOTS)
NEW = tuple(_gm.NEW) + tuple(sorted(EXTRA_KEYS))
NOT_3D = tuple(getattr(_gm, 'NOT_3D', ())) + (TINT_SLOT,) + tuple(IND) + tuple(k for k in LIGHT_KEYS if k.startswith('x_'))
HIDDEN_NOTE = ('Hidden parts: slots the game\'s own configurations use that its mod shop never sells (rear wheels, seats, '
               'interior, light bars, plates, stickers...). Written as the game writes a configuration\'s part, with no '
               'shop row. Experimental, not tested on a PS5: keep a backup of your save.')
NAME = dict(NAME)
NAME.update(_gc.TINT_NAMES)
for _lab, _ws in IND.values():
    NAME.update(zip(_ws, _IND_NAMES))
for _k, _lab, _cid, _ws in _gl.LIGHTS:
    NAME.update({w: n for w, n, _c in _ws if w not in NAME})
NAME.update({w: n for w, n in _gc.PART_NAMES.items() if w not in NAME})


BLOCKS = {
    'respray_ext_roof': {
        0x514f58ec: (0x78370048, 0x94c04466, 0xf53403d1, 0x639d8ae5),
        0x7419b187: (0x78370048, 0x94c04466, 0xa01b7f47, 0xe105ef8f),
    },
    'wheel_colour': {
        0x6538c324: (0xa946ba61, 0xb4e3c3fc, 0x161fb7e1, 0x4190b78a, 0x1c065038, 0x8702620f),
        0x7da00df9: (0xf49ff774, 0x45794071, 0xd6dbbd12, 0xbc60640e, 0xa18066eb, 0xe3f7b94a),
    },
    'wheel_finish': {
        0xa93c3dbc: (0x80dea2ce, 0x24d289d8, 0x79bd3c46),
        0xa1546afc: (0x6c59d549, 0xc65b24b0, 0x158f6880),
        0xf06a7c51: (0x71b8a62b, 0x138a13f1, 0x7491b3a0),
    },
    'camber': {
        0x95eb379f ^ 0x5a5a5a5a: (0xa16cdac3, 0xe46beb24, 0x1c80385e, 0x95eb379f),
    },
}
_SAP = (0xfe1049af, 0x9ad65609, 0x4c0317b7, 0x56b83405, 0x218e39ca, 0x5a975e19)
_LIC = (0x7edeed60, 0xfccb5ea3, 0xf4c66348, 0x7256cbc1, 0x5abd7fef, 0xc034e258)
_ORIG = (0xbf536a49, 0x1bab7252, 0x5fa909bf, 0xac499a0a, 0xfdcfc205, 0xba1cce2d)
_ELEGY_CARBON = (0xb7a12501, 0x1b70dccf, 0x6c92c770, 0xb6618f3a, 0x83900e35, 0x6c15b886)
PAINTS = (('sap', 'Sapphire', _SAP), ('lic', 'Licorice', _LIC), ('orig', 'FR36 original (name unknown)', _ORIG),
          ('elegy_carbon', 'TEST: Elegy IF5 paint (carbon?)', _ELEGY_CARBON))
PAINT_SLOTS = (('paint_ch1', 'Color 1', 0), ('paint_ch2', 'Color 2', 2), ('paint_ch3', 'Color 3', 4))
PAINT_IDS = {}
for _sl, _lab, _at in PAINT_SLOTS:
    for _k, _n, _ws in PAINTS:
        _oid = J('sgpaint|%s|%s' % (_sl, _k))
        PAINT_IDS[(_sl, _k)] = _oid
        BLOCKS.setdefault(_sl, {})[_oid] = _ws[_at:_at + 2]
import garagepaintlib as _pl
FINISHES = tuple(('%08x' % _k, _n, _ws) for _k, _n, _ws, _f, _fl in _pl.OFFER)
FINISH_SLOTS = (('paint_fin1', 'Color 1 finish', 0), ('paint_fin2', 'Color 2 finish', 1), ('paint_fin3', 'Color 3 finish', 2))
FINISH_IDS = {}
for _sl, _lab, _i in FINISH_SLOTS:
    for _k, _n, _ws in FINISHES:
        _oid = J('sgfinish|%s|%s' % (_sl, _k))
        FINISH_IDS[(_sl, _k)] = _oid
        BLOCKS.setdefault(_sl, {})[_oid] = (_ws[_i],)
VB_WORDS = (0x42e8c7cb, 0x78013cf5, 0x27afcdf4, 0x9ede2958, 0xe8b32103)
VB_SLOTS = tuple(('vb_%08x' % w, 'Venturas BLVD extra %08x (test)' % w) for w in VB_WORDS)
for (_sl, _lab), _w in zip(VB_SLOTS, VB_WORDS):
    BLOCKS[_sl] = {_w ^ 0x5a5a5a5a: (_w,)}
SIZE_WORDS = tuple(sorted((w for w in words(LOOSE.get('wheel_rim_size', '')) if str(NAME.get(w, '')).startswith('Sizing: ')),
                           key=lambda w: int(NAME[w].split(': ')[1])))
REAR_SIZE_IDS = {w: J('sgsize|rear|%08x' % w) for w in SIZE_WORDS}
# The game has a rim size slot per axle (wheel_rim_size_front, wheel_rim_size_rear), each with a twin of every whole-car
# word: same order in the live part table, and the ten cars that ship with one measure exactly so (27 Dec 2026). A second
# whole-car word, written here before, does nothing: the game keeps the first word of a slot.
SIZE_REAR = {0x3459b82d: 0xe611c63c, 0x1c038781: 0x987e2b16, 0x9bee0758: 0x8a408e9b, 0x89c9630b: 0xbb5af0cf, 0x7f8f4e97: 0xad145442, 0x633f15f7: 0x5fb2b980, 0xe6ba1cef: 0x51791d0d, 0xd750fe1d: 0x3474e309, 0xc58a5a90: 0x26324684, 0xabf42764: 0xd716a84e, 0x50caf167: 0x6bf6556f, 0x638896e2: 0x5342a408, 0xe37716cd: 0x48db8f3a, 0xf5a93b31: 0x0fb69cf1, 0x07ebdfb6: 0x3d797876, 0x1a8104d4: 0x0e411a02, 0xbae3c59b: 0x4080fe81, 0xcc31e837: 0xe8d74f2f, 0xdf8e8ef0: 0x13ec2558, 0xf0a5b11e: 0xdd693853, 0x30f7ca29: 0x21493eee, 0xde9bf080: 0x2981dc1f, 0x9bf86b3a: 0x744c71b3, 0xc25ab7fe: 0x06221560, 0xe7aa82a1: 0x47c698a8, 0x1dc5eed7: 0x59863c27, 0xd31fd988: 0xa682d623}
SIZE_FRONT = {0x3459b82d: 0x2b860175, 0x1c038781: 0x2a0cfe83, 0x9bee0758: 0x18095a7c, 0x89c9630b: 0x06973798, 0x7f8f4e97: 0xf470934b, 0x633f15f7: 0xd69dd7aa, 0xe6ba1cef: 0x8466b33d, 0xd750fe1d: 0xab118092, 0xc58a5a90: 0xe0f0ec50, 0xabf42764: 0x97b7d9df, 0x50caf167: 0x4df242e5, 0x638896e2: 0x777e1604, 0xe37716cd: 0xeb54fdb0, 0xf5a93b31: 0x94cd50a2, 0x07ebdfb6: 0x8697b437, 0x1a8104d4: 0xacd180aa, 0xbae3c59b: 0x2074e7ef, 0xcc31e837: 0xda285b57, 0xdf8e8ef0: 0xcbddbec2, 0xf0a5b11e: 0x65adf260, 0x30f7ca29: 0x752c0dfc, 0xde9bf080: 0x46767c4c, 0x9bf86b3a: 0x09940288, 0xc25ab7fe: 0x1bdaa715, 0xe7aa82a1: 0xe325b5a8, 0x1dc5eed7: 0xff7eee5a, 0xd31fd988: 0xc692fc83}
BLOCKS['size_rear_test'] = {oid: (SIZE_REAR[w],) for w, oid in REAR_SIZE_IDS.items()}
BLOCK_DROP = {'respray_ext_roof': (0xdc4ac3ff,)}
BLOCK_ROWS = ('wheel_colour', 'wheel_finish')
BLOCK_LABELS = {'wheel_colour': 'Wheel colour', 'wheel_finish': 'Wheel finish', 'camber': 'Suspension (camber)',
                **{s: lab for s, lab, _a in PAINT_SLOTS}, **{s: lab for s, lab, _i in FINISH_SLOTS}, **dict(VB_SLOTS),
                'size_rear_test': 'Rear wheel size'}
BLOCK_NAMES = {**{w ^ 0x5a5a5a5a: 'On' for w in VB_WORDS}, **{oid: NAME.get(w) for w, oid in REAR_SIZE_IDS.items()},
               **{PAINT_IDS[(s, k)]: n for s, _l, _a in PAINT_SLOTS for k, n, _w in PAINTS},
               **{FINISH_IDS[(s, k)]: n for s, _l, _i in FINISH_SLOTS for k, n, _w in FINISHES}, 0xf06a7c51: 'Matte Solid', 0x6538c324: 'Ice White', 0x7da00df9: 'Comet S2 colour (name unknown)', 0xa93c3dbc: 'Gloss',
               0xa1546afc: 'Anodized', 0x95eb379f ^ 0x5a5a5a5a: 'Cambered'}
import garagerimpaint as _rp
RIM_SLOTS = tuple(('rim%d_colour' % z, 'Rim %d colour' % z) for z in (1, 2, 3)) + \
    tuple(('rim%d_finish' % z, 'Rim %d finish' % z) for z in (1, 2, 3))
RIM_ZONE = {}
RIM_READ = {}
RIM_PAINT = {}
for _z in (1, 2, 3):
    _cs, _fs = 'rim%d_colour' % _z, 'rim%d_finish' % _z
    RIM_ZONE[_cs] = (_rp.ALL['colour'][_z], _rp.ALL['spec'][_z])
    RIM_ZONE[_fs] = (_rp.ALL['finish'][_z],)
    for _n, _hx, _ws in _rp.COLOURS:
        _oid = J('sgrim|%s|%s' % (_cs, _n))
        BLOCKS.setdefault(_cs, {})[_oid] = _ws[_z - 1]
        RIM_READ.setdefault(_cs, {})[_ws[_z - 1][0]] = _oid
        BLOCK_NAMES[_oid] = _n
        if _hx:
            RIM_PAINT[_oid] = {'hex': _hx}
    for _n, _fx, _ws in _rp.FINISHES:
        _oid = J('sgrim|%s|%s' % (_fs, _n))
        BLOCKS.setdefault(_fs, {})[_oid] = (_ws[_z - 1],)
        RIM_READ.setdefault(_fs, {})[_ws[_z - 1]] = _oid
        BLOCK_NAMES[_oid] = _n
        RIM_PAINT[_oid] = {'fin': list(_fx) if _fx else None, 'name': _n}
BLOCK_LABELS.update(dict(RIM_SLOTS))
import garagepanels as _pn
PANEL_SLOTS = (('panel_colour_a', 'Replacement colour A', 'repl1'), ('panel_colour_b', 'Replacement colour B', 'repl2'),
               ('panel_doors_front', 'Front doors', 'doors_front'), ('panel_doors_rear', 'Rear doors', 'doors_rear'),
               ('panel_wing_l', 'Left fender', 'wing_l'), ('panel_wing_r', 'Right fender', 'wing_r'))
_DF = (('door_dside_f',), 'Driver door'); _PF = (('door_pside_f',), 'Passenger door')
_DR = (('door_dside_r',), 'Driver rear door'); _PR = (('door_pside_r',), 'Passenger rear door')
_WL = (('wing_lf', 'wing_l'), 'Left fender'); _WR = (('wing_rf', 'wing_r'), 'Right fender')
PANEL_MAP = {
    'doors_front': [(_DF, 'b'), (_DF, 'b'), (_PF, 'a'), (_PF, 'a'), (_PF, 'b'), (_PF, 'b')],
    'doors_rear': [(_DR, 'a'), (_DR, 'a'), (_DR, 'b'), (_DR, 'b'), (_PR, 'a'), (_PR, 'a'), None, None],
    'wing_l': [(_WL, 'a'), (_WL, 'b'), (_WL, 'b')],
    'wing_r': [(_WR, 'a'), (_WR, 'b'), (_WR, 'b')],
}
PANEL_HIDE = set()
PANEL_WORDS = frozenset(w for ws in _pn.PANELS.values() for w in ws)
for _sl, _lab, _k in PANEL_SLOTS:
    if _k.startswith('repl'):
        _rows = _pn.REPL[int(_k[-1])]
        RIM_ZONE[_sl] = (frozenset(w for w, _n, _h in _rows),)
        for _w, _n, _hx in _rows:
            _oid = J('sgpanel|%s|%08x' % (_sl, _w))
            BLOCKS.setdefault(_sl, {})[_oid] = (_w,)
            RIM_READ.setdefault(_sl, {})[_w] = _oid
            BLOCK_NAMES[_oid] = _n
            if _hx:
                RIM_PAINT[_oid] = {'hex': _hx}
    else:
        RIM_ZONE[_sl] = (_pn.POOL[_k],)
        for _i, _w in enumerate(_pn.PANELS[_k]):
            _oid = J('sgpanel|%s|%08x' % (_sl, _w))
            BLOCKS.setdefault(_sl, {})[_oid] = (_w,)
            RIM_READ.setdefault(_sl, {})[_w] = _oid
            _m = PANEL_MAP[_k][_i] if _i < len(PANEL_MAP[_k]) else None
            if _m is None:
                BLOCK_NAMES[_oid] = 'No visible change (variant %d)' % (_i + 1)
                PANEL_HIDE.add(_oid)
                continue
            (_bones, _nm), _c = _m
            BLOCK_NAMES[_oid] = '%s · Colour %s' % (_nm, _c.upper())
            if any(PANEL_MAP[_k][_j] == _m for _j in range(_i)):
                BLOCK_NAMES[_oid] += ' (variant %d)' % (_i + 1)
                PANEL_HIDE.add(_oid)
            RIM_PAINT[_oid] = {'panel': list(_bones), 'col': _c}
    BLOCK_LABELS[_sl] = _lab
PANEL_MODELS = {_sl: _pn.MODELS[_k] for _sl, _l, _k in PANEL_SLOTS}
for _sl, _lab, _i in FINISH_SLOTS:
    RIM_ZONE[_sl] = (_pl.ALL[_i],)
    RIM_READ[_sl] = {_ws[_i]: FINISH_IDS[(_sl, _k)] for _k, _n, _ws in FINISHES}
    for _k, _n, _ws, _f, _fl in _pl.OFFER:
        RIM_PAINT[FINISH_IDS[(_sl, '%08x' % _k)]] = {'finish': _n, 'film': _f, 'flakes': _fl}
import garagerespray as _rs
RS_OPTS = {}
RS_NAMES = {'All Doors': 'Doors', 'Wings': 'Front fenders', 'Boot': 'Trunk', 'Grill': 'Grille', 'Grill Detail': 'Grille detail',
            'Chassis Underbody': 'Underbody', 'Bonnet': 'Hood (panel)', 'Door Handle': 'Door handles', 'Wing Mirror Detail': 'Mirror detail'}
for _mh, _cats in _rs.MODELS.items():
    for _cid, _ws in _cats:
        _sl = 'rs_%08x' % _cid
        RIM_ZONE.setdefault(_sl, (frozenset(),))
        RIM_ZONE[_sl] = (RIM_ZONE[_sl][0] | frozenset(_ws),)
        _ids = []
        for _w in _ws:
            _oid = J('sgrs|%s|%08x' % (_sl, _w))
            BLOCKS.setdefault(_sl, {})[_oid] = (_w,)
            RIM_READ.setdefault(_sl, {})[_w] = _oid
            _n = _rs.NAMES.get(_w, '%08x' % _w)
            BLOCK_NAMES[_oid] = 'Factory finish' if _n == 'Default' else 'Color 1' if _n.startswith('Body Color') else _n
            _ids.append(_oid)
        RS_OPTS[(_mh, _sl)] = tuple(_ids)
        BLOCK_LABELS[_sl] = RS_NAMES.get(_rs.CATS[_cid], _rs.CATS[_cid])
RIM_ZONE['rs_body'] = (frozenset(_rs.BODY),)
for _w, _n in zip(_rs.BODY, ('Color 1', 'Twill Weave Gloss Carbon')):
    _oid = J('sgrs|rs_body|%08x' % _w)
    BLOCKS.setdefault('rs_body', {})[_oid] = (_w,)
    RIM_READ.setdefault('rs_body', {})[_w] = _oid
    BLOCK_NAMES[_oid] = _n
for _mh in _rs.BODY_MODELS:
    RS_OPTS[(_mh, 'rs_body')] = tuple(RIM_READ['rs_body'][w] for w in _rs.BODY)
BLOCK_LABELS['rs_body'] = 'Body'
RS_SLOTS = frozenset(s for _m, s in RS_OPTS)
BLOCK_MODELS = {**PANEL_MODELS, 'camber': frozenset({J('vectre')}), **{s: frozenset({J('fr36')}) for s, _l, _a in PAINT_SLOTS},
                **{s: frozenset({J('elegy')}) for s, _l in VB_SLOTS}}
EXTRA_KEYS = EXTRA_KEYS | frozenset(BLOCK_LABELS)
SLOTS = SLOTS + tuple(BLOCK_LABELS.items())
LABELS = dict(SLOTS)
NEW = NEW + tuple(BLOCK_LABELS)
NOT_3D = NOT_3D + tuple(BLOCK_LABELS)
NOT_OFFERED = frozenset({0x7da00df9}) | frozenset(PANEL_HIDE)
NAME.update(BLOCK_NAMES)
NAME.update(_pa.NAMES)
NAME.update(_pa.FRAME_NAMES)
COLOR_FINISHES = {
    'respray_ext_bumper_f': (0x2276eb8b, 0x0dacc1f7), 'respray_ext_bumper_r': (0x60b74bbd, 0x1605b65b),
    'respray_ext_bonnet': (0xc1227d5b, 0xa2d740c5), 'respray_ext_roof': (0x9dcccb73, 0x67a1df1a),
    'respray_ext_mirrors': (0xeca347e0, 0xce130ac0), 'respray_ext_spoiler_body': (0x74c76571, 0xd8382c51),
    'respray_ext_bedliner': (0x789fc36b, 0x665e9ee9)}
PAINT_CHANNELS = COLOR_FINISHES
PAINT_TESTS = {'respray_ext_mirrors': (0x184518a6,)}
for _sl, (_c2, _c3) in COLOR_FINISHES.items():
    _un = ' (untested)' if _sl == 'respray_ext_bedliner' else ''
    NAME[_c2], NAME[_c3] = 'Color 2' + _un, 'Color 3' + _un
for _sl in [s for s, _l in _gm.SLOTS if s.startswith('respray_ext_')]:
    for _w in words(LOOSE.get(_sl, '')):
        if NAME.get(_w) == 'Painted':
            NAME[_w] = 'Color 1'
NAME[0x184518a6] = 'Unknown (mirror option A)'
REAR_RIMS = {int(w, 16): n for w, n in _gw.REAR_RIMS.items()}
# LOCAL (DB Stance Lab, 27 Dec 2026): the game's rear tyre slot holds 50 tyres, each the "_rear" twin of a front one. A rear
# tyre a car's own lists lack was tried in game on the Vectre and works, so every car is offered all of them.
TYRE_TYPES = (('Street', 'car', 1), ('Low profile', 'lowpro', 2), ('Track', 'track', 2), ('Race', 'race', 2), ('Rally', 'rally', 2),
              ('Drift', 'drift', 5), ('Drag', 'drag', 2), ('Muscle', 'muscle', 2), ('Vintage', 'vintage', 2), ('Lowrider', 'lowrider', 2),
              ('Off-road', 'offroad', 2), ('Off-road 2D', 'offroad2d', 1), ('Mud', 'mud', 1), ('Monster', 'monster', 2), ('Truck', 'truck', 1),
              ('Dump truck', 'dump', 1), ('Tractor', 'tractor', 1), ('Quad off-road', 'quad_offroad', 5), ('Quad American', 'quad_american', 2),
              ('Quad race', 'quad_race', 1), ('Quad buggy', 'quad_buggy', 1), ('Bike', 'motorbike', 1), ('Bike American', 'motorbike_american', 1),
              ('Bike off-road', 'motorbike_offroad', 1), ('Bike vintage', 'motorbike_vintage', 1), ('Bicycle BMX', 'bicycle_bmx', 1),
              ('Bicycle fat', 'bicycle_fat', 1), ('Bicycle hybrid', 'bicycle_hybrid', 1), ('Bicycle mountain', 'bicycle_mountain', 1),
              ('Bicycle road', 'bicycle_road', 1))
REAR_TYRES, FRONT_TYRES = {}, {}
for _lab, _t, _c in TYRE_TYPES + (('Drag vintage', 'vdrag', 1),):
    for _i in range(1, _c + 1):
        _k = 'tyre_%s_%03d' % (_t, 2 if _t == 'vdrag' else _i)
        _n = _lab if _c == 1 else '%s %d' % (_lab, _i)
        NAME[J(_k)] = FRONT_TYRES[J(_k)] = _n
        REAR_TYRES[J(_k + '_rear')] = _n
NAME[J('tyre_aircraft_001')] = FRONT_TYRES[J('tyre_aircraft_001')] = 'Aircraft'
NAME.update({0x0757f1a8: 'Street B', 0xff386b0f: 'Tractor B'})   # the same model with another front word
FRONT_RIMS = {int(w, 16): n for w, n in _gw.FRONT_RIMS.items()}
for _w, _n in list(REAR_RIMS.items()) + list(REAR_TYRES.items()) + list(FRONT_RIMS.items()):
    NAME.setdefault(_w, _n if _w in REAR_TYRES else '%s (%08x)' % (_n, _w))
for _r, _w in _gw.REAR_OF.items():
    NAME[int(_r, 16)] = 'Rear: %s' % _gw.RIM_NAMES[_w]
REAR_GUESS = {int(r, 16): int(w, 16) for r, w in _gw.REAR_GUESS.items()}
for _r, _w in REAR_GUESS.items():
    NAME[_r] = 'Rear: %s' % _gw.RIM_NAMES['%08x' % _w]
REAR_ALL = dict(sorted({**REAR_RIMS, **REAR_GUESS}.items(),
                       key=lambda kv: (str(NAME.get(kv[0])).startswith('Rear rim from'), str(NAME.get(kv[0])).lower())))

NAME.setdefault(0xdd804ee6, 'Venturas BLVD widebody')
RETIRED_SLOTS = frozenset({'body_colour', 'paint_primary', 'paint_secondary', 'rims_second_test'})
WHEEL_LABELS = {'rims': 'Wheel', 'wheel_rim_size': 'Wheel size', 'tyres': 'Tires', 'rims_rear': 'Rear wheel',
                'size_rear_test': 'Rear wheel size', 'tyres_rear': 'Rear tires'}
STOCK_LABELS = {'rims_rear': 'Match front', 'size_rear_test': 'Match front', 'tyres_rear': 'Match front'}
LABELS.update(WHEEL_LABELS)
SLOTS = tuple((k, LABELS.get(k, lab)) for k, lab in SLOTS)
import garageride as _ride
SLOTS = SLOTS + tuple(_ride.LABELS.items())
LABELS = dict(SLOTS)
NOT_3D = NOT_3D + tuple(_ride.LABELS)
NAME.update({w: _ride.name(cm, w) for w, cm in _ride.CM.items()})
import garagefit as _fit
import garageoem as _oem
for _w, (_car, _lab) in _oem.OEM.items():
    NAME.setdefault(_w, _lab or 'Stock rims (%s)' % _car)
import garageextrarims as _xr
for _w, _n, _f in _xr.EXTRA:
    NAME[_w] = _n if _f == 'quad' else NAME.get(_w, _n)
    GROUP.setdefault(_w, _f)
for _i in range(1, 15):
    NAME[J('rim_truck_%03d' % _i)] = 'Truck %02d' % _i
    GROUP[J('rim_truck_%03d' % _i)] = 'truck'
    NAME[J('rim_truck_%03d_rear' % _i)] = 'Rear: Truck %02d' % _i
    if _i <= 13:
        REAR_ALL[J('rim_truck_%03d_rear' % _i)] = 'Rear: Truck %02d' % _i
_XN = {'%08x' % _w: _n for _w, _n, _f in _xr.EXTRA}
for _r, _w in list(_gw.REAR_OF.items()) + list(_gw.REAR_GUESS.items()):
    if _w in _XN:
        NAME[int(_r, 16)] = 'Rear: %s' % _XN[_w]
SLOTS = SLOTS + tuple(_fit.LABELS.items())
LABELS = dict(SLOTS)
NOT_3D = NOT_3D + tuple(_fit.LABELS)
NAME.update({w: _fit.name(s, v) for s, d in _fit.FIT.items() for w, v in d.items()})
SLOTS = SLOTS + (('wheel_rim_size_front', 'Front wheel size'),)
LABELS = dict(SLOTS)
NOT_3D = NOT_3D + ('wheel_rim_size_front',)
NAME.update({f: NAME[w] for w, f in SIZE_FRONT.items()})
NAME.update({r: NAME[w] for w, r in SIZE_REAR.items()})
# Every word the game has for these slots is recognised, offered or not: one left in the record would come first and win.
import garagefitall as _fa
# LOCAL (DB Stance Lab, 27 Dec 2026): a tyre's tread and sidewall surfaces are slots of their own (garagetread).
import garagetread as _tt
TREAD_LABELS = {'tyres_tread': 'Tire tread', 'tyres_wall': 'Tire sidewall', 'tyres_tread_rear': 'Rear tire tread', 'tyres_wall_rear': 'Rear tire sidewall'}
SLOTS = SLOTS + tuple(TREAD_LABELS.items())
LABELS = dict(SLOTS)
NOT_3D = NOT_3D + tuple(TREAD_LABELS)
for _w, _n in _tt.NAMES.items():
    NAME.setdefault(_w, _n)
ONE_WORD = {J(s): s for s in _fa.ALL}
LOOSE_SLOT = {**LOOSE_SLOT, **{w: s for s, d in _fa.ALL.items() if s != 'wheel_rim_size_rear' for w in d}}
LOOSE_SLOT.update({_w: 'tyres' for _w in (0x00fe6353, 0x0757f1a8, 0x2235db34, 0x259a7509, 0x8cc24139, 0x9372083c, 0xb3ebe131, 0xcf63d9bf, 0xf4b44ab0, 0xff386b0f)})
LOOSE_SLOT.update({_w: _pa.SLOT for _w in _pa.OF if _w not in LOOSE_SLOT and _w not in ITEM})
LOOSE_SLOT.update({_w: 'rims_rear' for _w in (
    0x04660d7d, 0x0f75686c, 0x12d5d7ba, 0x173ea12b, 0x23822a1e, 0x2fd03ab7, 0x364f9ac0, 0x44bfd9b3, 0x549e9722, 0x5fa697c4, 0x624f48f1, 0x6bf8b292, 0x6f876966, 0x7c6b7e2c, 0x7f2663ab,
    0x96123bdd, 0xa68fb298, 0xaa945173, 0xaf860d53, 0xc2be1df5, 0xcd74d03d, 0xcfbb473e, 0xd1413f6d, 0xdc5375a2, 0xe36c35cb, 0xe5aa2c2b, 0xf4c1c4ed, 0xf7ec214d, 0xffe11fc2)})
for _w, _s in LOOSE_SLOT.items():
    if _s in ('tyres', 'rims_rear'):
        NAME.setdefault(_w, 'Factory tires' if _s == 'tyres' else 'Factory rear wheel')
for _s, _d in _fa.ALL.items():
    for _w, (_v, _x) in _d.items():
        NAME.setdefault(_w, _fit.name(_s, _v) if _s in _fit.FIT else 'Rim offset %+d cm' % round(-_v * 100) if 'offset' in _s else 'Rim %d%% of the tire' % round(_v * 100))
LOOSE_SLOT.update({_w: _s for _s, _ws in _tt.WORDS.items() for _w in _ws})
WORDS_OF = {s: frozenset(d) for s, d in {**_fa.ALL, **_tt.WORDS}.items()}
# LOCAL (DB Stance Lab, 27 Dec 2026): the slots nobody offered yet (garagemore): tuning, wear, engine bay, chassis, interior and
# textile colours, props, racks, stickers, badges. A car gets what its own list in the game holds; written as a word only.
import garagemore as _more
# Tire color (29 Dec 2026): no car's own list has this slot; the owner tried the words in game with Hash Lab. Four more words
# (0f52db0c 767b4d3c 84b5e9b1 a939b2b8) have no known look and are not offered.
_TIRE = {0xfdd197a6: ('White', 'E8E8E8'), 0xfd9abd13: ('Red', 'B01818'), 0x42371e24: ('Orange', 'D96A12'), 0xc36f122a: ('Yellow', 'D9C01A'), 0x3da81f6b: ('Lime green', '7CC81E'),
         0xe37a4838: ('Dark green', '1F5A2C'), 0x7f900a41: ('Blue', '1F4FA8'), 0x0053b6ba: ('Purple', '6A2C91'), 0xf4998f13: ('Pink', 'E0559A')}
if all(s[0] != 0xf3bd038d for s in _more.SLOTS):
    _w8 = lambda ws: ''.join('%08x' % w for w in ws)
    _more.LOOSE[len(_more.SLOTS)] = _w8([*_TIRE, 0x0f52db0c, 0x767b4d3c, 0x84b5e9b1, 0xa939b2b8])
    _more.SLOTS += ((0xf3bd038d, 'x_f3bd038d', 'Tire color', 'respray', 'Wheels', _w8(_TIRE)),)
    _more.NAMES.update({w: n for w, (n, _h) in _TIRE.items()})
    _more.HEX.update({w: h for w, (_n, h) in _TIRE.items()})
_hexes = lambda s: tuple(int(s[i:i + 8], 16) for i in range(0, len(s), 8))
MORE = {}           # key -> (label, tab, section)
_MORE_ALL, _MORE_SETS = {}, tuple(_hexes(s) for s in _more.SETS)
_known = {w for d in BLOCKS.values() for ws in d.values() for w in ws} | set(LOOSE_SLOT) | {w for ws in _gm.LOOSE.values() for w in words(ws)}
for _i, (_h, _k, _l, _t, _s, _a) in enumerate(_more.SLOTS):
    MORE[_k] = (_l, _t, _s)
    _MORE_ALL[_k] = _hexes(_a)
    LOOSE_SLOT.update({_w: _k for _w in _hexes(_more.LOOSE.get(_i, '')) if _w not in _known})
MORE_REST = frozenset(_hexes(getattr(_more, 'REST', '')))
MORE_TAKEN = frozenset(w for i, s in _more.LOOSE.items() for w in _hexes(s) if w in _known)
SLOTS = tuple((k, MORE[k][0] if k in MORE and k not in _GM_LABELS else l) for k, l in SLOTS) + tuple((k, v[0]) for k, v in MORE.items() if k not in LABELS)
LABELS = dict(SLOTS)
NOT_3D = NOT_3D + tuple(k for k in MORE if k not in NOT_3D)
EXTRA_KEYS = EXTRA_KEYS | frozenset(k for k in MORE if k not in _GM_LABELS)
for _w, _n in _more.NAMES.items():
    NAME.setdefault(_w, _n)
SHARED_MORE = {k: tuple(dict.fromkeys(w for mh in MODS for w in _gm.slots(mh).get(k, {}).get('options', ()))) for k in ('boost', 'exhaust_vfx')}


def first_only(ws):
    """The game uses the first word of a fitment slot: any later one in the record does nothing."""
    seen, out = set(), []
    for w in ws:
        s = next((s for s, d in WORDS_OF.items() if w in d), None)
        if s is None or s not in seen:
            out.append(w)
        seen.add(s)
    return out


BLOCK_WORDS = {s: frozenset(w for ws in d.values() for w in ws) for s, d in BLOCKS.items()}


def block_of(slot, words):
    have = set(words)
    hits = [(list(words).index(ws[0]), oid) for oid, ws in BLOCKS.get(slot, {}).items() if all(w in have for w in ws)]
    return [oid for _i, oid in sorted(hits)]


def slot_hash(sl):
    return int(sl[2:], 16) if sl.startswith('x_') else J(sl)


@functools.lru_cache(maxsize=512)
def _slots(mh):
    out = dict(_gm.slots(mh))
    for k, _lab, o, s, n in EXTRA_ROWS.get(mh, ()):
        if k not in out:
            out[k] = {'options': o, 'stock': s, 'nullable': n}
    for k in BLOCK_LABELS:
        if k in RS_SLOTS:
            if (mh, k) in RS_OPTS:
                out[k] = {'options': RS_OPTS[(mh, k)], 'stock': (), 'nullable': False}
            continue
        if mh in BLOCK_MODELS.get(k, ()) or (k not in BLOCK_MODELS and 'rims' in out):
            out[k] = {'options': tuple(o for o in BLOCKS[k] if o not in NOT_OFFERED), 'stock': (), 'nullable': True}
    if 'rims' in out:
        for k, d in _ride.RIDE.items():
            out[k] = {'options': tuple(sorted(d, key=d.get)), 'stock': (), 'nullable': True}
        own = tuple(out['rims']['options'])
        out['rims'] = dict(out['rims'], options=own + tuple(w for w in _oem.OEM if w not in own)
                           + tuple(w for w, _n, _f in _xr.EXTRA if w not in own and w not in _oem.OEM))
        for k, d in _fit.FIT.items():
            out[k] = {'options': tuple(sorted(d, key=d.get)), 'stock': (), 'nullable': True}
        out['wheel_rim_size_front'] = {'options': tuple(SIZE_FRONT[w] for w in SIZE_WORDS), 'stock': (), 'nullable': True}
    if 'rims' in out:
        for k, pool in (('rims_rear', REAR_ALL), ('tyres_rear', REAR_TYRES)):
            own = tuple(out[k]['options']) if k in out else ()
            opts = own + tuple(w for w in pool if w not in own)
            if k == 'tyres_rear':
                opts = tuple(pool) + tuple(w for w in own if w not in pool)
            out[k] = {'options': opts,
                      'stock': out[k]['stock'] if k in out else (), 'nullable': True}
    if 'rims' in out or 'tyres' in out:   # LOCAL: every front tyre type on every car; a car's own extra words stay at the end
        own = out.get('tyres') or {'options': (), 'stock': (), 'nullable': True}
        out['tyres'] = dict(own, options=tuple(FRONT_TYRES) + tuple(w for w in own['options'] if w not in FRONT_TYRES))
    if 'tyres_rear' in out and 'rims' not in out:
        out['tyres_rear'] = dict(out['tyres_rear'], options=tuple(REAR_TYRES))
    if 'tyres' in out:
        for k, ws in _tt.WORDS.items():
            out[k] = {'options': ws, 'stock': (), 'nullable': True}
    for k in ('doors_front', 'doors_rear', 'wing_l', 'wing_r'):
        if k in out and 'panel_' + k in out:
            out[k] = dict(out[k], options=tuple(w for w in out[k]['options'] if w not in PANEL_WORDS))
    for src in (PAINT_CHANNELS, PAINT_TESTS):
        for k, ws in src.items():
            if k in out:
                out[k] = dict(out[k], options=tuple(out[k]['options']) + tuple(w for w in ws if w not in out[k]['options']))
    if 'rims' in out:
        for k, ws in (('light_tint_front', FRONT_TINTS), (TINT_SLOT, tuple(_gc.TINT_REAR))):
            if k not in out and ws:
                out[k] = {'options': ws, 'stock': (), 'nullable': True}
        for k, (_lab, ws) in IND.items():
            out[k] = {'options': ws, 'stock': (), 'nullable': True}
        used = {w for v in out.values() for w in v['options']}
        for k, _lab, _cid, ws in _gl.LIGHTS:
            own = tuple(w for w, _n, _c in ws if w not in used)
            if k not in out and own:
                out[k] = {'options': own, 'stock': (), 'nullable': True}
    row = _more.CARS.get(mh, ())
    mine = {_more.SLOTS[row[i]][1]: _MORE_SETS[row[i + 1]] for i in range(0, len(row), 2)}
    if 'rims' in out:
        mine.update({k: ws for k, ws in {**_MORE_ALL, **SHARED_MORE}.items() if ws and k not in mine and k not in out})
    shop = _gm.slots(mh)
    if mine:
        used = {w for k, v in out.items() if k not in mine for w in v['options']}
        for k, ws in mine.items():
            if k in shop:
                continue
            old = out.get(k) or {'options': (), 'stock': (), 'nullable': True}
            ws = tuple(w for w in ws if w not in used and w not in MORE_TAKEN and w not in old['options'])
            if old['options'] or ws:
                out[k] = dict(old, options=tuple(old['options']) + ws, nullable=True)
    if _pa.SLOT in out:                  # LOCAL (29 Dec 2026): every plate design in both sizes
        out[_pa.SLOT] = dict(out[_pa.SLOT], options=_pa.both(out[_pa.SLOT]['options']))
    return out


# LOCAL (DB Stance Lab, 19 Dec 2026): headlight and tail light tint words are shared by every car, so every car with a
# mod kit gets both tints. Where the game's own list for a model has no tint, it is experimental and written as a word
# only (no shop row), like the tail light tint.
FRONT_TINTS = tuple(sorted({w for mh in MODS for w in _gm.slots(mh).get('light_tint_front', {}).get('options', ())},
                           key=lambda w: NAME.get(w, '')))


def tint_added(mh, slot):
    return slot in ('light_tint_front', TINT_SLOT) and slot not in _gm.slots(mh) and \
        not (slot == TINT_SLOT and mh in _gc.TINT_MODELS)


def light_added(mh, slot):
    """An experimental light slot this car's own lists do not have (garagelights)."""
    return slot in LIGHT_KEYS and slot not in _gm.slots(mh) and all(k != slot for k, *_ in EXTRA_ROWS.get(mh, ()))


def word_only(mh, slot):
    """Written as a word with no shop row: tints the game's list lacks for this car, indicator tints, experimental lights."""
    return slot in IND or tint_added(mh, slot) or light_added(mh, slot) or more_added(mh, slot)


def more_added(mh, slot):
    """A slot from garagemore that this car's shop does not have."""
    return (slot in MORE or slot in SHARED_MORE) and slot not in _gm.slots(mh)


def borrowed(mh, slot):
    """Offered although this car's own list lacks the slot: shared words with a known effect."""
    row = _more.CARS.get(mh, ())
    return more_added(mh, slot) and all(_more.SLOTS[row[i]][1] != slot for i in range(0, len(row), 2))


def slots(mh):
    return {k: dict(v) for k, v in _slots(mh).items()}


def configs(mh):
    return {n: {'key': k, 'emergency': 'e' in f} for n, (k, f, _hx) in (_gc.CONFIGS.get(mh) or {}).items()}


def config_words(mh, key):
    for n, (k, _f, hx) in (_gc.CONFIGS.get(mh) or {}).items():
        if k == key:
            return n, [int(hx[i:i + 8], 16) for i in range(0, len(hx), 8)]
    return None
