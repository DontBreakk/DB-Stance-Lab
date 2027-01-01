# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import copy
import functools
import json
import re
import struct
import zlib
from collections import Counter

import os

import featurelib as fl
import gamenames
import garagedata as gd
import garagedrive as gdr
import garagemodsplus as gmods
import garagepartswap as gps
import garagepolice as gp
import garagepolicekit as gpk
import garageplates as gpl
import garageplateart as gplateart
import garagepolicevariants as gpv
import garagetracker as gt
import garagestock as gs
import garagevariants as gvar
import garagearmed as garm
import garageride as gride
import money
import savedit
import standout
import vehiclenames as vn

FEATURE = 'garage'
J = money.joaat
M32, M64 = 0xffffffff, (1 << 64) - 1
SEC_INV, SEC_VEH, SEC_TRACK, SEC_LEDGER = money.SEC_INV, 0x7e56d644, 0x39f9d084, money.SEC_LEDGER
SCRIPT = '$0x24d043f2'
K_INVS, K_INV_ID = '$0x789bdd41', '$0x3e226822'
LUCIA = 0xc0000002
LISTS = (money.K_MAIN,) + money.K_SUBLISTS
K_VEH = money.K_SUBLISTS[0]
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
MAIN_COLUMNS = (G, P, I, S, Q, F)
(V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET, V_X95, V_RADIO) = (
    '$0x3ac987de', '$0xc63eb2eb', '$0x851442d9', '$0xb3d46c50', '$0xa5a2cfed', '$0xd65b1f97', '$0x28ce0fff', '$0xfb1eff6a',
    '$0xb4ca9f4d', '$0xa0481ea1', '$0xcba9e511', '$0x953769aa', '$0x6a775761')
VEH_COLUMNS = MAIN_COLUMNS + (V_IMPOUND, V_PARK, V_SERIAL, V_B3, V_A5, V_KEY, V_BITS, V_OWNER, V_PROP, V_REPAIR, V_PRESET,
                              V_X95, V_RADIO)
BOOL_COLUMNS = {F, V_X95}
SIGNED = {V_IMPOUND, V_PARK, V_SERIAL, V_KEY, V_OWNER, V_PROP, V_PRESET, V_RADIO}
K_RECORDS, K_REC_ID, K_REC_VER, K_REC_CRC, K_REC_BYTES = '$0x74b31be3', '$0x1b60404d', '$0x68c27e33', '$0x5405a4f4', '$0x08ccb621'
K_UNLOCK_IDS, K_UNLOCK_STATES = fl.key('UnlockItemHashArray'), fl.key('UnlockItemPackedDataArray')
K_LEDGER_LISTS = ('$0x92a8e532', money.LEDGER_CHECKING, money.LEDGER_SAVINGS)
REAL_ESTATE, REAL_ESTATE_X706 = 0xbde010d8, 6980245290434382473
LEDGER_CAP = 100

PROPERTY_STORAGE, IMPOUND_STORAGE, EXCLUSIVE = J('property_storage'), J('property_storage_impound'), J('vehicle_storage_exclusive')
VEHICLE_STORAGE_PERSONAL, VEHICLE_STORAGE_POOL = J('vehicle_storage_personal'), 0xd74179c5
OWNER_JASON, OWNER_LUCIA = J('player_jason'), J('player_lucia')
OWNER_MAP = {'jason': OWNER_JASON, 'lucia': OWNER_LUCIA}
OWNER_LABEL = {0: 'Shared', OWNER_JASON: 'Jason', OWNER_LUCIA: 'Lucia'}
K_TRACK_WRAP, K_TRACK_SERIAL = '$0x45a134ec', '$0xfc9de891'
K_TRACK_PERSONAL, K_TRACK_IMPOUND, K_TRACK_ONE, K_TRACK_LAST, K_TRACK_WORLD = (
    '$0x0e889caa', '$0x464def97', '$0xdc7073fc', '$0x7babc747', '$0xe2508dec')
S_PROPERTY, S_AMBIENT, S_GARAGE = J('slotid_property'), J('slotid_garage_container_ambient'), J('slotid_garage')
S_TRUNK, S_REGISTRATION = J('slotid_trunk'), J('slotid_registration')
GARAGES = {J('garage_01'): 1, J('garage_02'): 2, J('garage_03'): 3}
SPOT = [J('slotid_vehicle_%d' % k) for k in range(3)]
SPOT_INDEX = {h: k for k, h in enumerate(SPOT)}
SPOT_ORDER = {(1, False): (0,), (2, False): (1, 0), (3, False): (0, 1, 2), (1, True): (0,), (2, True): (0, 1), (3, True): (0, 1, 2)}
TRUNK_ITEM = {n: J('vehicle_trunk_storage_%d' % n) for n in (2, 4, 6)}
PARKED_BITS = 32
ANY_CAR = os.environ.get('STANCELAB_ANYCAR', '1') == '1'
REGISTERED_BITS = 48
TAG_BIT = 0x10
REGISTRATION_ITEM = 0x1b0f3a0e
ADD_REGISTRATION_ROW = False
WEAR_ROWS = (
    ('bodywork', 0x7521f812),
    ('engine', 0xf976a238),
    ('interior', 0xd43ad209),
    ('wheels', 0x9b13bceb),
    ('tires', 0x7e417c7c),
)
NO_REG_CLASSES = frozenset({'Aircraft', 'Watercraft', 'Trains', 'Trailers'})
WEAR_CLASSES = frozenset({'Coupes', 'Muscle Cars', 'Pickups', 'SUVs', 'Sedans', 'Sports', 'Supercars', 'Vans', 'Off-Road Vehicles'})
ADVANCED_TRACKER, INTEGRATED_TRACKER = 0xbcd8a25f, 0x3a402c7e
TRACKER_WORDS = {ADVANCED_TRACKER: 'advanced', INTEGRATED_TRACKER: 'integrated'}
CALLED_TRACKER_WORDS = {0x499debec: 'aircraft', 0x6cfddd3e: 'military'}
TRACKER_ITEMS = {0x2650b00f: 'advanced', 0x24532939: 'integrated'}
WRITE_TRACKERS = False
OMITTED_PARTS = frozenset({0x41c9fac3}) | frozenset(TRACKER_WORDS)
VARIANT_OMITTED = OMITTED_PARTS | frozenset(TRACKER_ITEMS)
DEFAULT_FOOTER = 2
MAX_VEHICLES = 40
ITEM_LIMIT, ITEM_RESERVE = money.ITEM_LIMIT, money.ITEM_RESERVE
ITEM_MAX = getattr(money, 'ITEM_MAX', None)
ITEM_BUDGET = ITEM_MAX if isinstance(ITEM_MAX, int) else ITEM_LIMIT - ITEM_RESERVE
ITEM_HEADROOM = getattr(money, 'ITEM_HEADROOM', 0)


def _item_cap(n):
    return money.item_cap(n, ITEM_BUDGET, ITEM_HEADROOM) if hasattr(money, 'item_cap') else ITEM_BUDGET


def _item_check(n, add):
    if add > 0 and n + add > _item_cap(n):
        detail = money.item_detail('lucia', n, add, ITEM_BUDGET, ITEM_HEADROOM) if hasattr(money, 'item_detail') else None
        raise fl.FeatureError('item_limit', detail)
GUID_GAP = 1000
EXPERIMENTAL_KINDS = ('safehouse', 'story', 'impound', 'unavailable')
SPECIAL_VEHICLES = (0x2ea68690, 0x65bca221, 0x6827cf72,
                    0x5a9ec131, 0x49863e9c,
                    0xd80f4a44,
                    0x45990315,
                    0x0535315e)
SPECIAL_PS5_TESTED = frozenset({0x2ea68690, 0x5a9ec131, 0x49863e9c, 0xd80f4a44})
HELD_BACK = {
    J('crane'): 'crashed the game when called on a PS5 (1.48.0)',
}
EDITION_EXPERIMENTAL = frozenset({J('elegy')})
EDITION_GARAGE_ONLY = frozenset({J('dominatorbuggy'), J('stanier55')})


def _has_edition(v, edition):
    for mh, e in EDITIONS.items():
        if e['edition'] == edition and (e['garage'] in v['owned'] or any(r['item'] == MODELS[mh]['item'] for r in v['vehicles'])):
            return True
    return False
UPGRADE_KEYS = {'upgrades', 'upgrade', 'engine', 'transmission', 'turbo', 'nitrous', 'boost', 'brakes', 'suspension',
                'armour', 'armor', 'stage', 'mods', 'kers'}
UPGRADE_KEYS_TOP = UPGRADE_KEYS - {'upgrades', 'mods'}
UPGRADE_KEYS_ADD = UPGRADE_KEYS - {'mods'}
UPGRADES = {
    'turbo': {'label': 'Turbo', 'slot': 'induction', 'category': 'Performance',
              'detail': 'Forced induction for stronger acceleration',
              'item': 0xd543d54b, 'word': 0x03b0dbd7},
    'transmission': {'label': 'Transmission', 'slot': 'transmission', 'category': 'Performance',
                     'detail': 'Upgraded gearbox for quicker shifts',
                     'item': 0xd82793df, 'word': 0x20d4dd0a},
    'nitrous': {'label': 'Nitrous', 'slot': 'boost', 'category': 'Performance',
                'detail': 'Nitrous oxide boost system',
                'item': J('vehiclemod_nitrous_boost_basic'),
                'word': J('nitrous_boost_basic')},
}
UPGRADE_ORDER = ('turbo', 'transmission', 'nitrous')
INSTALLED_PART_SLOTS = (
    ('engine', 'Engine'),
    ('brakediscs', 'Brake discs'),
    ('exhaust', 'Exhaust'),
    ('intakes', 'Intakes'),
    ('body_kit', 'Body kit'),
    ('bumper_f', 'Front bumper'),
    ('bumper_r', 'Rear bumper'),
    ('bonnet', 'Hood'),
    ('bonnet_catches', 'Hood catches'),
    ('splitter', 'Splitter'),
    ('spoiler', 'Spoiler'),
    ('roof', 'Roof'),
    ('roof_attachments', 'Roof rack'),
    ('aerials', 'Aerial'),
    ('truckbed_accessories', 'Truck bed'),
    ('livery', 'Livery'),
    ('manufacturer_window_tints', 'Window tint'),
    ('light_tint_front', 'Headlight tint'),
    ('rims', 'Rims'),
    ('wheel_rim_size', 'Wheel size'),
    ('tyre_presets', 'Tyres'),
    ('tyres_sidewall_sticker', 'Tyre lettering'),
    ('seats', 'Seats'),
    ('steering', 'Steering wheel'),
    ('interior_shifter_head', 'Shifter'),
    ('plaques', 'Interior plaque'),
    ('paynspray_paint', 'Custom paint'),
    ('manufacturer_paint', 'Factory paint'),
)
_HEX = re.compile(r'(?:0x)?([0-9a-fA-F]{8})')
_SPOT = re.compile(r'(?:0x)?([0-9a-fA-F]{8})(?::(ambient))?(?::([0-9]))?')
_GUID = re.compile(r'guid:(?:0x)?([0-9a-fA-F]{16})')

MODELS = {m[1]: dict(zip(('name', 'hash', 'item', 'label', 'class', 'gameClass', 'tag', 'seen', 'trunk', 'edition', 'reason'), m))
          for m in gd.MODELS}
for _m in MODELS.values():
    if (not _m['label'] or _m['label'] == _m['name']) and gamenames.vehicle(_m['hash']):
        _m['label'] = gamenames.vehicle(_m['hash'])
EDITIONS = {J(name): dict(e, model=name) for name, e in gd.EDITION_CARS.items()}
AIRCRAFT = frozenset(mh for mh, m in MODELS.items()
                     if m['class'] == 'Aircraft' or m['gameClass'] in ('VC_PLANE', 'VC_HELICOPTER') or mh == 0xb39b0ae6)
CALLABLE = frozenset(mh for mh, m in MODELS.items()
                     if (mh in AIRCRAFT or (m['tag'] == 'garage_unseen' and m['class'] == 'Military'))
                     and mh not in HELD_BACK and mh not in EDITIONS)
SLOT_CARS = frozenset(mh for mh, m in MODELS.items()
                      if m['tag'] == 'garage_seen' and m['class'] != 'Bikes' and m['item'] and mh not in HELD_BACK
                      and mh not in EDITIONS)
SLOT_DEFAULT = 0xc1e908d2
CRASH_WARN_TEXT = ('Some players report this can crash the game when it is spawned or called in game. Keep a backup of '
                   'your save before you load it.')
CRASH_WARN_MODELS = frozenset({J('marshall'), J('pulsebike'), J('riot')})
CRASH_WARN_POLICE_SPEC = frozenset({J('sovereign107'), J('riot')})
PROPERTIES = {p[0]: dict(zip(('id', 'kind', 'name', 'label', 'storage', 'containers', 'layout', 'section', 'state', 'counted',
                              'sold', 'storyGiven'), p)) for p in gd.PROPERTIES}
UPGRADES_NOTE = ('Turbo, transmission and nitrous work on parked garage cars, confirmed on a PS5. Engine stages, '
                 'transmission levels 1 and 2 and KERS are in the Mod shop: experimental, not tested on a PS5.')
PLATE_TAG, PLATE_LEN, PLATE_HALF = 7, 8, 3
PLATE_GAP = PLATE_LEN - 2 * PLATE_HALF
PLATE_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
PLACEHOLDER = b'BOB  RU'
DONOR_PLATE = 'SAV  GAR'
_PLATE_BYTES = re.compile(rb'[A-Z0-9 ]{8}')
_PLATE_TEXT = re.compile(r'([A-Z0-9]+)(?: +([A-Z0-9]+))?')
PLATE_EDIT = (None, 'no_plate', 'street_record')


def autosave_max():
    for mod in (savedit, money):
        v = getattr(mod, 'AUTOSAVE_MAX', None)
        if isinstance(v, int) and not isinstance(v, bool):
            return v
    return 2080000


AUTOSAVE_MAX = autosave_max()


def _s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def _s64(v):
    v &= M64
    return v - (1 << 64) if v & (1 << 63) else v


def _tok(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _column(x, bools):
    if bools:
        if not isinstance(x, list) or not all(isinstance(v, bool) for v in x):
            raise fl.FeatureError('garage_layout')
        return x
    if not isinstance(x, dict) or set(x) - {'$content', '$data'} or not isinstance(x.get('$data', []), list):
        raise fl.FeatureError('garage_layout')
    vals = x.get('$data', [])
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise fl.FeatureError('garage_layout')
    return vals


def model_label(mh):
    m = MODELS.get(mh)
    return (m['label'] or m['name'] or fl.hexid(mh)) if m else fl.hexid(mh)


def property_label(pid):
    p = PROPERTIES.get(pid)
    if p and p['label']:
        return p['label']
    try:
        import itemnames
        lab = itemnames.ITEM_LABELS.get(pid)
        if lab:
            return lab
    except Exception:
        pass
    if p and p['name']:
        return p['name']
    return ('Garage ' if p and p['kind'] in ('garage', 'unavailable') else 'Property ') + fl.hexid(pid)


def _rows(inv):
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv.get(L)
        if not isinstance(obj, dict) or any(k not in obj for k in MAIN_COLUMNS):
            raise fl.FeatureError('garage_layout')
        cols = {}
        for k, x in obj.items():
            if k in MAIN_COLUMNS or li in (1, 2):
                cols[k] = _column(x, k in BOOL_COLUMNS)
            elif isinstance(x, list):
                cols[k] = x
            elif isinstance(x, dict) and isinstance(x.get('$data', []), list):
                cols[k] = x.get('$data', [])
            else:
                raise fl.FeatureError('garage_layout')
        n = len(cols[G])
        if any(len(c) != n for c in cols.values()):
            raise fl.FeatureError('garage_layout')
        for i in range(n):
            r = {'list': li, 'pos': i, 'guid': cols[G][i], 'parent': cols[P][i], 'item': cols[I][i] & M32, 'slot': cols[S][i] & M32}
            if li == 2:
                r['cols'] = {k: cols[k][i] for k in VEH_COLUMNS}
            else:
                r['qty'], r['eq'] = cols[Q][i], cols[F][i]
            rows.append(r)
    return rows


def _view(t):
    try:
        p = fl.payload(t, SEC_INV)
        invs = p[K_INVS]
    except (KeyError, ValueError, TypeError):
        raise fl.FeatureError('garage_layout')
    if not isinstance(invs, list) or not invs or not isinstance(invs[0], dict):
        raise fl.FeatureError('garage_layout')
    inv = invs[0]
    if any(k not in inv for k in (K_INV_ID,) + LISTS + (money.K_ITEMS, money.K_PARENTS)):
        raise fl.FeatureError('garage_layout')
    if not isinstance(inv[K_INV_ID], int) or inv[K_INV_ID] & M32 != LUCIA:
        raise fl.FeatureError('garage_layout')
    if tuple(inv[money.K_MAIN]) != MAIN_COLUMNS or tuple(inv[K_VEH]) != VEH_COLUMNS:
        raise fl.FeatureError('garage_layout')
    rows = _rows(inv)
    items = _column(inv[money.K_ITEMS], False)
    parents = _column(inv[money.K_PARENTS], False)
    if not items or not parents or not any(r['list'] == 1 for r in rows):
        raise fl.FeatureError('garage_layout')
    guids = [r['guid'] for r in rows]
    if len(set(guids)) != len(guids) or len(set(parents)) != len(parents):
        raise fl.FeatureError('inventory_damaged')
    if Counter(items) != Counter((r['pos'] << 4) | r['list'] for r in rows):
        raise fl.FeatureError('inventory_damaged')
    known = set(guids)
    used = Counter()
    for r in rows:
        if not 0 <= r['parent'] < len(parents) or parents[r['parent']] not in known:
            raise fl.FeatureError('inventory_damaged')
        used[r['parent']] += 1
        r['parent_guid'] = parents[r['parent']]
    if len(used) != len(parents):
        raise fl.FeatureError('inventory_damaged')
    by_guid = {r['guid']: r for r in rows}
    kids = {}
    for r in rows:
        kids.setdefault(r['parent_guid'], []).append(r)

    def one(item):
        x = [r for r in rows if r['list'] == 1 and r['item'] == item]
        if len(x) != 1:
            raise fl.FeatureError('garage_layout')
        return x[0]
    storage, impound, exclusive = one(PROPERTY_STORAGE), one(IMPOUND_STORAGE), one(EXCLUSIVE)
    owned = {}
    for r in rows:
        if r['list'] != 1 or r['slot'] != S_PROPERTY or r['parent_guid'] not in (storage['guid'], impound['guid']):
            continue
        conts = []
        for c in sorted(kids.get(r['guid'], []), key=lambda x: x['guid']):
            gars = [g for g in kids.get(c['guid'], []) if g['list'] == 1]
            conts.append({'row': c, 'garage': gars[0] if len(gars) == 1 else None, 'n_garages': len(gars)})
        known_p = PROPERTIES.get(r['item'])
        shape_ok = known_p is not None and [(c['row']['item'], c['row']['slot'], c['garage']['item'] if c['garage'] else None)
                                            for c in conts] == [(a, b, g) for a, b, _, g, _ in known_p['containers']] \
            and all(c['n_garages'] == (1 if k[3] is not None else 0) for c, k in zip(conts, known_p['containers']))
        owned[r['item']] = {'row': r, 'containers': conts, 'shape_ok': shape_ok}
    vehicles = [r for r in rows if r['list'] == 2]
    return {'inv': inv, 'invs': invs, 'payload': p, 'rows': rows, 'items': items, 'parents': parents, 'by_guid': by_guid,
            'kids': kids, 'storage': storage, 'impound': impound, 'exclusive': exclusive, 'owned': owned, 'vehicles': vehicles,
            'own_hi': (storage['guid'] & M64) >> 32}


def _all_ints(x, out):
    if isinstance(x, bool):
        return
    if isinstance(x, int):
        out.add(x & M32)
    elif isinstance(x, dict):
        for v in x.values():
            _all_ints(v, out)
    elif isinstance(x, list):
        for v in x:
            _all_ints(v, out)


def _tracked_serials(doc):
    out = set()

    def walk(x):
        if isinstance(x, dict):
            sv = x.get(K_TRACK_SERIAL)
            if isinstance(sv, int) and not isinstance(sv, bool) and (sv & M32):
                out.add(sv & M32)
            for val in x.values():
                walk(val)
        elif isinstance(x, list):
            for val in x:
                walk(val)

    walk(doc)
    return out


def _context(s, v):
    used_guids = set()
    serials, keys = set(), set()
    for inv in v['invs']:
        if not isinstance(inv, dict):
            continue
        for L in LISTS:
            obj = inv.get(L) or {}
            used_guids |= {x & M64 for x in (obj.get(G) or {}).get('$data', []) if isinstance(x, int)}
            if L == K_VEH:
                serials |= {x & M32 for x in (obj.get(V_SERIAL) or {}).get('$data', []) if isinstance(x, int)}
                keys |= {x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int)}
        used_guids |= {x & M64 for x in (inv.get(money.K_PARENTS) or {}).get('$data', []) if isinstance(x, int)}
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
        rec_by_id = {r[K_REC_ID] & M32: r for r in recs}
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    tracked, tracked_serials = set(), set()
    try:
        tdoc = json.loads(s.text(SEC_TRACK))
        _all_ints(tdoc, tracked)
        tracked_serials = _tracked_serials(tdoc)
    except (money.SaveError, ValueError, TypeError):
        pass
    unlock = {}
    for n, (e, t) in enumerate(zip(s.ents, s.secs)):
        if K_UNLOCK_IDS.encode() not in t:
            continue
        try:
            pl = json.loads(t)[fl.CODE][fl.key(e[0])]
            ids = [x & M32 for x in pl[K_UNLOCK_IDS].get('$data', [])]
            st = pl[K_UNLOCK_STATES].get('$data', [])
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
        if len(ids) != len(st):
            continue
        for i, x in enumerate(ids):
            if x in PROPERTIES:
                unlock.setdefault(x, []).append((n, e[0], i, st[i]))
    return {'guids': used_guids, 'serials': serials, 'keys': keys, 'records': rec_by_id,
            'tracked': tracked, 'tracked_serials': tracked_serials, 'unlock': unlock}


def _spot_id(pid, ambient, k):
    return '%s:%s%d' % (fl.hexid(pid), 'ambient:' if ambient else '', k)


def _garages(v, planned=()):
    out = []
    for pid, o in v['owned'].items():
        p = PROPERTIES.get(pid)
        if p is None or not o['shape_ok'] or p['kind'] == 'impound':
            continue
        for c in o['containers']:
            g = c['garage']
            if g is None or g['item'] not in GARAGES:
                continue
            out.append({'pid': pid, 'kind': p['kind'], 'ambient': c['row']['slot'] == S_AMBIENT, 'capacity': GARAGES[g['item']],
                        'row': g, 'item': g['item']})
    for pid in planned:
        p = PROPERTIES[pid]
        if p['kind'] == 'impound':
            continue
        for cont, cslot, coff, gitem, goff in p['containers']:
            if gitem in GARAGES:
                out.append({'pid': pid, 'kind': p['kind'], 'ambient': cslot == S_AMBIENT, 'capacity': GARAGES[gitem],
                            'row': None, 'item': gitem, 'goff': goff})
    return out


def _taken(v):
    taken = set()
    for r in v['vehicles']:
        par = v['by_guid'].get(r['parent_guid'])
        c = r['cols']
        if par is not None and par['slot'] == S_GARAGE:
            cont = v['by_guid'].get(par['parent_guid'])
            prop = v['by_guid'].get(cont['parent_guid']) if cont else None
            if prop is not None and r['slot'] in SPOT_INDEX:
                taken.add((prop['item'], cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']]))
        elif c[V_PROP] and (c[V_PARK] & M32) in SPOT_INDEX:
            k = SPOT_INDEX[c[V_PARK] & M32]
            taken.add((c[V_PROP] & M32, False, k))
            taken.add((c[V_PROP] & M32, True, k))
    return taken


def record_tlvs(raw):
    if len(raw) < 54 or struct.unpack_from('<IIII', raw) != (len(raw), 0, 10, 1):
        return None
    pos = 42 + 4 * struct.unpack_from('<H', raw, 38)[0]
    out = []
    while pos + 12 <= len(raw):
        tag, n, flag = struct.unpack_from('<III', raw, pos)
        if tag == M32:
            return out if pos + 12 == len(raw) and flag == 0 else None
        if not 1 <= tag <= 9 or pos + 12 + n > len(raw) - 12:
            return None
        out.append((tag, pos + 12, n, flag))
        pos += 12 + n
    return None


def record_plate(raw):
    tlvs = record_tlvs(raw)
    if tlvs is None:
        return None
    plate = [x for x in tlvs if x[0] == PLATE_TAG]
    if len(plate) != 1 or plate[0][2] != PLATE_LEN or plate[0][3] != 0:
        return None
    off = plate[0][1]
    return ('garage' if len(tlvs) == 1 else 'street'), off, raw[off:off + PLATE_LEN]


def record_words(raw):
    if record_tlvs(raw) is None:
        return None
    tag, n, flag, wc = struct.unpack_from('<IIII', raw, 26)
    if tag != 1 or flag != 0 or n != 4 * wc + 4 or 42 + 4 * wc > len(raw) - 12:
        return None
    return struct.unpack_from('<%dI' % wc, raw, 42)


def record_add_words(raw, add_words):
    words = record_words(raw)
    plate0 = record_plate(raw)
    if words is None or plate0 is None:
        raise fl.FeatureError('verify_failed')
    have = set(words)
    extra = [w & M32 for w in add_words if (w & M32) not in have]
    if not extra:
        return raw, zlib.crc32(raw) & M32
    wc = len(words)
    wc2 = wc + len(extra)
    if wc2 > 0xffff:
        raise fl.FeatureError('verify_failed')
    cut = 42 + 4 * wc
    out = bytearray(raw[:cut]) + struct.pack('<%dI' % len(extra), *extra) + raw[cut:]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * wc2 + 4)
    struct.pack_into('<I', out, 38, wc2)
    res = bytes(out)
    p2, w2 = record_plate(res), record_words(res)
    if p2 is None or w2 != words + tuple(extra) or (p2[0], p2[2]) != (plate0[0], plate0[2]) or p2[1] != plate0[1] + 4 * len(extra):
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def record_drop_words(raw, drop):
    words, tlvs = record_words(raw), record_tlvs(raw)
    if words is None or tlvs is None:
        raise fl.FeatureError('verify_failed')
    keep = [w for w in words if w not in drop]
    if len(keep) == len(words):
        return raw, zlib.crc32(raw) & M32
    cut = 4 * (len(words) - len(keep))
    out = bytearray(raw[:42]) + struct.pack('<%dI' % len(keep), *keep) + raw[42 + 4 * len(words):]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * len(keep) + 4)
    struct.pack_into('<I', out, 38, len(keep))
    res = bytes(out)
    t2 = record_tlvs(res)
    if record_words(res) != tuple(keep) or res[4:26] != raw[4:26] or t2 is None or len(t2) != len(tlvs) or \
            any((a[0], a[2], a[3], raw[a[1]:a[1] + a[2]]) != (b[0], b[2], b[3], res[b[1]:b[1] + b[2]]) or b[1] != a[1] - cut
                for a, b in zip(tlvs, t2)) or res[-12:] != raw[-12:]:
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def record_set_words(raw, words):
    old, tlvs = record_words(raw), record_tlvs(raw)
    words = tuple(w & M32 for w in words)
    if old is None or tlvs is None or len(words) > 0xffff:
        raise fl.FeatureError('verify_failed')
    if words == old:
        return raw, zlib.crc32(raw) & M32
    shift = 4 * (len(words) - len(old))
    out = bytearray(raw[:42]) + struct.pack('<%dI' % len(words), *words) + raw[42 + 4 * len(old):]
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * len(words) + 4)
    struct.pack_into('<I', out, 38, len(words))
    res = bytes(out)
    t2 = record_tlvs(res)
    if record_words(res) != words or res[4:26] != raw[4:26] or t2 is None or len(t2) != len(tlvs) or \
            any((a[0], a[2], a[3], raw[a[1]:a[1] + a[2]]) != (b[0], b[2], b[3], res[b[1]:b[1] + b[2]]) or b[1] != a[1] + shift
                for a, b in zip(tlvs, t2)) or res[-12:] != raw[-12:]:
        raise fl.FeatureError('verify_failed')
    return res, zlib.crc32(res) & M32


def plate_text(b8):
    if b8.rstrip(b' \0') == PLACEHOLDER:
        return None
    b8 = b8.rstrip(b'\0').ljust(PLATE_LEN)
    if not _PLATE_BYTES.fullmatch(b8):
        return None
    return b8.decode('ascii').rstrip(' ') or None


def plate_state(b8):
    if b8 is None:
        return None
    return 'placeholder' if b8.rstrip(b' \0') == PLACEHOLDER else 'set' if plate_text(b8) else None


def plate_halves(text):
    if not isinstance(text, str):
        raise fl.FeatureError('bad_plate')
    if any(c not in PLATE_CHARS and c != ' ' for c in text):
        raise fl.FeatureError('plate_characters')
    if len(text) == PLATE_LEN and text[0] == ' ' and ' ' not in text[1:]:
        text = text[1:]
    m = _PLATE_TEXT.fullmatch(text)
    if not m:
        raise fl.FeatureError('bad_plate')
    left, right = m.group(1), m.group(2)
    if right is None:
        s = left
        if len(s) > PLATE_LEN:
            raise fl.FeatureError('plate_too_long')
        if len(s) > 2 * PLATE_HALF:
            return s[:PLATE_HALF], s[PLATE_HALF:]
        left, right = s[:-PLATE_HALF], s[-PLATE_HALF:]
    if len(left) > PLATE_HALF or len(right) > PLATE_HALF:
        raise fl.FeatureError('plate_too_long')
    if not left or (left, right) == ('BOB', 'RU'):
        raise fl.FeatureError('bad_plate')
    return left, right


def plate_layout(left, right):
    if len(right) > PLATE_HALF:
        return (left + right).rjust(PLATE_LEN).encode('ascii')
    return (left.ljust(PLATE_HALF) + ' ' * PLATE_GAP + right.rjust(PLATE_HALF)).encode('ascii')


def plate_bytes(text):
    b8 = plate_layout(*plate_halves(text))
    if b8.rstrip(b' \0') == PLACEHOLDER:
        raise fl.FeatureError('bad_plate')
    return b8


DONOR_BYTES = plate_bytes(DONOR_PLATE)


def _record_raw(rec):
    if not isinstance(rec, dict) or set(rec) != {K_REC_ID, K_REC_VER, K_REC_CRC, K_REC_BYTES} or rec[K_REC_VER] != 1:
        return None
    if not all(isinstance(rec[k], int) and not isinstance(rec[k], bool) for k in (K_REC_ID, K_REC_CRC)):
        return None
    x = rec[K_REC_BYTES]
    if not isinstance(x, dict) or x.get('$content') != 'char_array' or not isinstance(x.get('$data'), list) or \
            not all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255 for c in x['$data']):
        return None
    raw = bytes(x['$data'])
    return raw if zlib.crc32(raw) & M32 == rec[K_REC_CRC] & M32 else None


@functools.lru_cache(maxsize=1)
def _model_maps():
    named = [m for m in MODELS.values() if m.get('name')]
    return {m['hash']: m for m in named}, {J(m['name'] + '_base_spec'): m for m in named}


def _record_owner(raw, m):
    # LOCAL (DB Stance Lab, 19 Dec 2026): the model a record really holds. Lucia's active vehicle row is a '86 Rancher item
    # whose record is a Vectre; edition cars carry an edition model hash with their base car's spec. The record wins.
    if raw is None or len(raw) < 24 or struct.unpack_from('<IIII', raw) != (len(raw), 0, 10, 1):
        return m
    spec, mh = struct.unpack_from('<II', raw, 16)
    mh = gdr.model_of(spec, mh)
    if m is not None and m.get('name') and mh == m['hash'] and spec == J(m['name'] + '_base_spec'):
        return m
    by_hash, by_spec = _model_maps()
    return by_hash.get(mh) or by_spec.get(spec) or m


def _record_model(raw):
    if raw is None or len(raw) < 24 or struct.unpack_from('<IIII', raw) != (len(raw), 0, 10, 1):
        return None
    return gdr.model_of(*struct.unpack_from('<II', raw, 16))      # a car on another drivetrain names that set there


def _display_model(row, recs, rec_by_id):
    mh_inv = next((m['hash'] for m in MODELS.values() if m['item'] == row['item']), None)
    key = row['cols'][V_KEY] & M32
    mh_rec = None
    if key:
        hits = rec_by_id.get(key, [])
        if len(hits) == 1:
            mh_rec = _record_model(_record_raw(recs[hits[0]]))
    if mh_rec in MODELS and mh_rec != mh_inv:
        return mh_rec, True, (model_label(mh_inv) if mh_inv is not None else None)
    return mh_inv, False, None


def _plate_word(raw):
    return next((fl.hexid(w) for w in record_words(raw) or () if w in gpl.PLATE_TEXT_WORDS), None)


def _drop_plate_words(raw):
    return record_drop_words(raw, gpl.PLATE_TEXT_WORDS)


def _plates(v, recs):
    by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    refs = Counter()
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    out = {}
    for r in v['vehicles']:
        key = r['cols'][V_KEY] & M32
        car = {'key': fl.hexid(key) if key else None, 'index': None, 'plate': None, 'why': None, 'offset': None, 'old': None,
               'reverts': False, 'state': 'none', 'tested': True, 'word': None}
        out[r['guid']] = car
        par = v['by_guid'].get(r['parent_guid'])
        cont = v['by_guid'].get(par['parent_guid']) if par is not None and par['slot'] == S_GARAGE else None
        prop = v['by_guid'].get(cont['parent_guid']) if cont is not None else None
        if not key:
            car['why'] = 'no_record'
            continue
        if not ANY_CAR and (prop is None or cont['slot'] == S_AMBIENT or r['slot'] not in SPOT_INDEX or
                            PROPERTIES.get(prop['item'], {}).get('kind') == 'impound'):
            car['why'] = 'not_parked'
            if refs[key] == 1 and len(by_id.get(key, [])) == 1:
                raw = _record_raw(recs[by_id[key][0]])
                p = record_plate(raw) if raw is not None else None
                if p is not None:
                    car['plate'], car['state'] = plate_text(p[2]), plate_state(p[2]) or 'none'
                    car['word'] = _plate_word(raw)
            continue
        if len(by_id.get(key, [])) == 1:
            raw0 = _record_raw(recs[by_id[key][0]]) or b''
            p = record_plate(raw0)
            if p is not None:
                car['plate'], car['state'] = plate_text(p[2]), plate_state(p[2]) or 'none'
                car['word'] = _plate_word(raw0)
        if refs[key] != 1 or len(by_id.get(key, [])) != 1:
            car['why'] = 'shared'
            continue
        car['index'] = i = by_id[key][0]
        raw = _record_raw(recs[i])
        m = next((m for m in MODELS.values() if m['item'] == r['item']), None)
        p = record_plate(raw) if raw is not None else None
        m = _record_owner(raw, m) if raw is not None else m
        if p is None or m is None or not m['name'] or struct.unpack_from('<I', raw, 16)[0] != J(m['name'] + '_base_spec'):
            car['why'] = 'layout'
            continue
        form, car['offset'], car['old'] = p
        car['plate'] = plate_text(car['old'])
        car['why'] = 'street_record' if form != 'garage' else 'no_plate' if car['plate'] is None else None
        car['tested'] = car['why'] is None
        car['reverts'] = car['why'] is None and car['old'][PLATE_LEN - 1:PLATE_LEN] in (b' ', b'\x00')
    return out


def _installed_parts(model_name, kids):
    if not model_name or not kids:
        return []
    slots = {c['slot'] for c in kids}
    return [label for suffix, label in INSTALLED_PART_SLOTS
            if J('slotid_vmod_%s_base_%s' % (model_name, suffix)) in slots]


def _upgrades(v, recs, cars):
    kids_by = {}
    for r in v['rows']:
        kids_by.setdefault(r['parent_guid'], []).append(r)
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        why = None if car['why'] in (None, 'no_plate') else car['why']
        m = by_item.get(r['item'])
        entry = {'key': car['key'], 'index': car['index'], 'model': m['name'] if m else None,
                 'why': why, 'installed': [], 'canAdd': [], 'blocked': [], 'slots': {}}
        out[r['guid']] = entry
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        if words is None or m is None or not m['name']:
            entry['why'] = 'layout'
            continue
        wset = set(words)
        kids = kids_by.get(r['guid'], ())
        for uid in UPGRADE_ORDER:
            u = UPGRADES[uid]
            slot_h = J('slotid_vmod_%s_base_%s' % (m['name'], u['slot']))
            items = [c['item'] for c in kids if c['slot'] == slot_h]
            has_item = u['item'] in items
            other = any(it != u['item'] for it in items)
            has_word = u['word'] in wset
            entry['slots'][uid] = (slot_h, has_item, has_word)
            if other:
                entry['blocked'].append(uid)
            elif has_word:
                entry['installed'].append(uid)
            else:
                entry['canAdd'].append(uid)
    return out


MODS_NOTE = ('Experimental, not tested on a PS5: changes the visible parts of a parked car (or of a car you add) the '
             'way the game writes a mod-shop purchase (the part in the car\'s record, the shop\'s item under the car). '
             'Back up your save first.')
MODS_NEW_NOTE = ('These slots are new in this version: experimental and not tested on a PS5. They are written the way '
                 'the game writes a shop purchase.')


def _mod_set(raw):
    if isinstance(raw, dict):
        pairs = list(raw.items())
    elif isinstance(raw, list) and all(isinstance(x, list) and len(x) == 2 for x in raw):
        pairs = [tuple(x) for x in raw]
    else:
        raise fl.FeatureError('bad_request')
    if not pairs:
        raise fl.FeatureError('bad_request')
    by_hash = {fl.hexid(gmods.slot_hash(sl)): sl for sl in gmods.LABELS}
    out, seen = [], set()
    for slot, part in pairs:
        if not isinstance(slot, str):
            raise fl.FeatureError('mod_unknown_slot')
        low = slot.lower()
        low = low[2:] if low.startswith('0x') else low
        name = low if low in gmods.LABELS else by_hash.get(low)
        if name is None and low in gmods.RETIRED_SLOTS:
            continue
        if name is None:
            raise fl.FeatureError('mod_unknown_slot')
        if name in seen:
            raise fl.FeatureError('mod_slot_twice')
        seen.add(name)
        if isinstance(part, list) and name in gride.RIDE:
            ws = [_hexid(w, 'mod_unknown_part') for w in part]
            if not 1 <= len(ws) <= RIDE_STACK or len(set(ws)) != len(ws):
                raise fl.FeatureError('bad_request')
            out.append((name, ws[0] if len(ws) == 1 else tuple(ws)))
            continue
        out.append((name, None if part is None else _hexid(part, 'mod_unknown_part')))
    return out


# LOCAL (DB Stance Lab): one ride word per slot. The game keeps only the first word of a slot when it spawns a car
# (game-written slot 6, 19 Dec 2026), so stacks are refused. Old stacks in a save are still read and replaced cleanly.
RIDE_STACK = 1


def _check_mods(mh, pairs, force=False):
    sl = gmods.slots(mh)
    out = {}
    for slot, part in pairs:
        if slot not in sl:
            if not force:
                raise fl.FeatureError('mod_wrong_slot')
            if part is None:
                out[slot] = (None, 0)
                continue
            if part in TRACKER_WORDS or part in TRACKER_ITEMS or part in OMITTED_PARTS \
                    or gmods.ITEM.get(part, 0) in TRACKER_ITEMS:
                raise fl.FeatureError('mod_tracker')
            out[slot] = (part, gmods.ITEM.get(part, 0))
            continue
        if isinstance(part, tuple):
            if slot not in gride.RIDE or any(w not in gride.RIDE[slot] or w not in sl[slot]['options'] for w in part):
                raise fl.FeatureError('mod_unknown_part')
            out[slot] = (part, 0)
            continue
        if part is None:
            # LOCAL (31 Dec 2026): a slot that can't be empty goes back to the car's own first stock part, the one the 3D view shows
            part = None if sl[slot]['nullable'] or force else next((w for w in sl[slot]['stock'] if w in sl[slot]['options']), None)
            if part is None and not sl[slot]['nullable'] and not force:
                raise fl.FeatureError('mod_no_stock', '%s: %s' % (model_label(mh), gmods.LABELS.get(slot, slot)))
        if part is None:
            out[slot] = (None, 0)
            continue
        if part in TRACKER_WORDS or part in TRACKER_ITEMS or part in OMITTED_PARTS:
            raise fl.FeatureError('mod_tracker')
        if part not in sl[slot]['options'] and gmods.more_added(mh, slot) and gmods.LOOSE_SLOT.get(part) == slot:
            out[slot] = (part, 0)      # the car's own part of that slot, put back
            continue
        if part not in sl[slot]['options']:
            if not force:
                if any(part in d['options'] for d in sl.values()) or gmods.LOOSE_SLOT.get(part, slot) != slot:
                    raise fl.FeatureError('mod_wrong_slot')
                raise fl.FeatureError('mod_unknown_part')
            if gmods.ITEM.get(part, 0) in TRACKER_ITEMS:
                raise fl.FeatureError('mod_tracker')
            out[slot] = (part, gmods.ITEM.get(part, 0))
            continue
        item = part if slot in gmods.BLOCK_ROWS else 0 if slot in gmods.EXTRA_KEYS else gmods.ITEM.get(part, 0)
        assert part not in TRACKER_WORDS and item not in TRACKER_ITEMS
        out[slot] = (part, item)
    return out


def _slot_words(mh, words):
    out = {}
    other = _swap_slot_of()
    words = gmods.first_only(words)
    for slot, d in gmods.slots(mh).items():
        opts = set(d['options'])
        if slot in gmods.RIM_ZONE:
            rd = gmods.RIM_READ[slot]
            out[slot] = [rd[w] for w in words if w in rd]
            continue
        blk = gmods.BLOCK_WORDS.get(slot, ())
        plain = [w for w in words if w not in blk and (w in opts or gmods.LOOSE_SLOT.get(w) == slot or other.get(w) == slot)]
        out[slot] = plain if plain and slot in gmods.BLOCKS else plain + gmods.block_of(slot, words)
    return out


def _place_label(v, r):
    par = v['by_guid'].get(r['parent_guid'])
    cont = v['by_guid'].get(par['parent_guid']) if par is not None and par['slot'] == S_GARAGE else None
    prop = v['by_guid'].get(cont['parent_guid']) if cont is not None else None
    if prop is not None and r['slot'] in SPOT_INDEX:
        return '%s, spot %d' % (property_label(prop['item']), SPOT_INDEX[r['slot']] + 1)
    return 'edition car' if par is v['exclusive'] else 'impounded' if r['cols'][V_IMPOUND] else 'not in a garage spot'


def _car_mods(v, recs, cars=None):
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    by_model = {m['hash']: m for m in MODELS.values() if m.get('name')}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        why = None if car['why'] in (None, 'no_plate', 'street_record') else car['why']
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'why': why, 'words': None,
              'slots': {}}
        out[r['guid']] = st
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        m = _record_owner(raw, m) or m
        st['model'] = m['hash'] if m else None
        if words is None or m is None or not m['name']:
            st['why'] = 'layout'
            continue
        if not gmods.slots(m['hash']):
            st['why'] = 'no_slots'
            continue
        st['words'] = list(words)
        kids = v['kids'].get(r['guid'], ())
        for slot, ws in _slot_words(m['hash'], words).items():
            sh = None if gmods.word_only(m['hash'], slot) else J('slotid_vmod_%s_base_%s' % (m['name'], slot))
            rows = [k for k in kids if k['item'] in gmods.BLOCKS[slot]] if slot in gmods.BLOCK_ROWS else                 [] if slot in gmods.EXTRA_KEYS or sh is None else [k for k in kids if k['slot'] == sh]
            if slot in gmods.BLOCK_ROWS:
                sh = rows[0]['slot'] if rows else None
            locked = len(ws) > 1 or len(rows) > 1 or any(k['list'] != 1 or v['kids'].get(k['guid']) for k in rows)
            st['slots'][slot] = {'word': ws[0] if len(ws) == 1 else None, 'words': ws, 'rows': rows, 'slot': sh,
                                 'locked': locked}
    return out


def _mod_changes(st, want):
    words = gmods.first_only(st['words'])   # a later word of a fitment slot never counts: leave none behind
    remove, add, changes = [], [], []
    # Ride slots go last, and a stack is appended at the end of the word list, as in the Vectre test that worked in game
    # (19 Dec 2026: whole -4 kept in place, front -4 -2 and rear -4 appended last).
    for slot, (new, item) in sorted(want.items(), key=lambda kv: kv[0] in gride.RIDE):
        ss = st['slots'][slot]
        if _ride_stack(slot, ss):
            put = list(new) if isinstance(new, tuple) else [] if new is None else [new]
            mine = [w for w in ss['words'] if w not in _block_held(st['slots'])]
            if put == mine:
                continue
            at = next((i for i, w in enumerate(words) if w in mine), len(words))
            keep = [w for w in words if w not in mine]
            at = len(keep) if len(put) > 1 else at - sum(1 for w in words[:at] if w in mine)
            words = keep[:at] + put + keep[at:]
            changes.append((slot, ss['word'] if len(ss['words']) <= 1 else tuple(ss['words']), new))
            continue
        if ss['locked']:
            raise fl.FeatureError('mod_slot_locked')
        old = ss['word']
        want_item = item if new is not None and ss['slot'] is not None else 0
        have = ss['rows'][0] if ss['rows'] else None
        blocks = gmods.BLOCKS.get(slot, {})
        rows_ok = (have is None and not want_item) or (have is not None and have['item'] == want_item)
        if old == new and rows_ok:
            continue
        if slot in gmods.RIM_ZONE:
            put = blocks[new] if new is not None else ()
            for i, pool in enumerate(gmods.RIM_ZONE[slot]):
                at = [j for j, w in enumerate(words) if w in pool]
                w_new = put[i] if i < len(put) else None
                if at and w_new is not None:
                    words[at[0]] = w_new
                    drop = set(at[1:])
                elif at:
                    drop = set(at)
                else:
                    drop = set()
                    if w_new is not None:
                        words.append(w_new)
                words = [w for j, w in enumerate(words) if j not in drop]
            changes.append((slot, old, new))
            continue
        if old != new and (old in blocks or new in blocks):
            out = list(blocks[old]) if old in blocks else [old] if old is not None else []
            held = {w for s2, ss2 in st['slots'].items() if s2 != slot and s2 not in gmods.RIM_ZONE and ss2.get('word') in gmods.BLOCKS.get(s2, {})
                    for w in gmods.BLOCKS[s2][ss2['word']]}
            if old in blocks and new in blocks and len(blocks[old]) == len(blocks[new]) and not set(out) & held \
                    and all(w in words for w in out) and not set(blocks[new]) & (set(words) - set(out)):
                at = {w: i for i, w in enumerate(words)}
                for w_old, w_new in zip(out, blocks[new]):
                    words[at[w_old]] = w_new
            else:
                words = [w for w in words if w not in out or w in held]
                if new in blocks:
                    words = [w for w in words if w not in gmods.BLOCK_DROP.get(slot, ())]
                put = list(blocks[new]) if new in blocks else [new] if new is not None else []
                words += [w for w in put if w not in words]
        elif old != new:
            if old is None:
                words.append(new)
            elif new is None:
                words.remove(old)
            else:
                words[words.index(old)] = new
        if not rows_ok:
            if have is not None:
                remove.append(have)
            if want_item:
                add.append((want_item, ss['slot']))
        changes.append((slot, old, new))
    if set(words) & set(TRACKER_WORDS) - set(st['words']) or any(i in TRACKER_ITEMS for i, _ in add):
        raise fl.FeatureError('verify_failed')
    return words, remove, add, changes


SWAP_MAX = 400
SWAP_ROW_SLOTS = ('engine', 'brakediscs')


def _swap_spec(raw):
    if not isinstance(raw, dict) or set(raw) - {'put', 'drop', 'rows'}:
        raise fl.FeatureError('bad_request')
    put = raw.get('put') or []
    drop = raw.get('drop') or []
    rows = raw.get('rows') or []
    if not isinstance(rows, list) or len(rows) > 4 or any(not isinstance(x, dict) or set(x) != {'item', 'slot'} or
                                                          x['slot'] not in SWAP_ROW_SLOTS for x in rows):
        raise fl.FeatureError('bad_request')
    rows = [{'item': _hexid(x['item'], 'mod_unknown_part'), 'slot': x['slot']} for x in rows]
    if any(not x['item'] or x['item'] in TRACKER_ITEMS for x in rows) or len({x['slot'] for x in rows}) != len(rows):
        raise fl.FeatureError('mod_unknown_part')
    if not isinstance(put, list) or not isinstance(drop, list) or not (put or drop or rows) or len(put) + len(drop) > SWAP_MAX:
        raise fl.FeatureError('bad_request')
    put = [_hexid(w, 'mod_unknown_part') for w in put]
    drop = [_hexid(w, 'mod_unknown_part') for w in drop]
    if any(not w for w in put + drop):
        raise fl.FeatureError('mod_unknown_part')
    if set(put) & (set(TRACKER_WORDS) | set(TRACKER_ITEMS) | set(OMITTED_PARTS)):
        raise fl.FeatureError('mod_tracker')
    return {'put': list(dict.fromkeys(put)), 'drop': list(dict.fromkeys(w for w in drop if w not in put)), 'rows': rows}


def _swap_changes(st, sw):
    words = list(st['words'])
    slot_of = {}
    for slot, ss in st['slots'].items():
        for w in ss['words']:
            slot_of[w] = slot
    import mm_gmods154 as g154
    opts = {slot: set(d['options']) for slot, d in g154.slots(st['model']).items()}
    drop = set(sw['drop'])
    put, taken = [], set()
    for w in sw['put']:
        slots = [slot for slot, o in opts.items() if w in o or g154.LOOSE_SLOT.get(w) == slot]
        if any(sl in taken for sl in slots):
            continue
        taken |= set(slots)
        put.append(w)
        for slot in slots:
            drop |= {x for x in st['slots'].get(slot, {}).get('words', ()) if x != w}
    sw = {**sw, 'put': put}
    drop -= set(TRACKER_WORDS)
    remove, gone_slots = [], set()
    for w in drop:
        sl = slot_of.get(w)
        if sl and sl in opts and sl not in gone_slots:
            ss = st['slots'][sl]
            if any(k['list'] != 1 for k in ss['rows']):
                raise fl.FeatureError('mod_slot_locked')
            remove += ss['rows']
            gone_slots.add(sl)
    at = next((i for i, w in enumerate(words) if w in drop), None)
    kept = [w for w in words if w not in drop]
    if at is not None:
        at = sum(1 for w in words[:at] if w not in drop)
    new = [w for w in sw['put'] if w not in kept]
    kept[at if at is not None else len(kept):at if at is not None else len(kept)] = new
    if set(kept) & set(TRACKER_WORDS) - set(st['words']):
        raise fl.FeatureError('verify_failed')
    return kept, remove


def _plan_mods(req, v, state):
    plan = []
    for e in req['mods']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('read_only')
        if 'mmswap' in e:
            words, remove = _swap_changes(st, e['mmswap'])
            add = []
            name = MODELS.get(st['model'], {}).get('name')
            for x in e['mmswap'].get('rows') or []:
                if not name:
                    raise fl.FeatureError('read_only')
                sh = J('slotid_vmod_%s_base_%s' % (name, x['slot']))
                old = [k for k in v['kids'].get(r['guid'], ()) if k['slot'] == sh]
                if any(k['list'] != 1 or v['kids'].get(k['guid']) for k in old):
                    raise fl.FeatureError('mod_slot_locked')
                if [k['item'] for k in old] == [x['item']]:
                    continue
                remove += [k for k in old if k not in remove]
                add.append((x['item'], sh))
            if words != list(st['words']) or remove or add:
                plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': words, 'remove': remove, 'add': add,
                             'changes': [], 'want': {}, 'swap': set(), 'mmswap': e['mmswap']})
            continue
        cfg_change, cfg_rows = None, []
        if e.get('config'):
            st, cfg_change, cfg_rows = _config_state(st, e['config'], v['kids'].get(r['guid'], ()))
        force = bool(e.get('force'))
        want = _check_mods(st['model'], e['set'], force)
        swap = _check_partswap(st['model'], e['swap']) if e.get('swap') else {}
        want.update(swap)
        if force:
            st = _forced_slots(st, r, v, want)
        words, remove, add, changes = _mod_changes(st, want)
        if cfg_change is not None:
            remove = cfg_rows + [k for k in remove if k not in cfg_rows]
            changes = [cfg_change] + changes
            st = state[r['guid']]
        if changes:
            plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': words, 'remove': remove, 'add': add,
                         'changes': changes, 'want': want, 'swap': set(swap), 'force': force})
    return plan


def _block_held(slots):
    return {w for s2, ss2 in slots.items() if s2 in gmods.BLOCKS and ss2.get('word') in gmods.BLOCKS[s2] for w in gmods.BLOCKS[s2][ss2['word']]}


def _hx(w):
    return '+'.join(fl.hexid(x) for x in w) if isinstance(w, tuple) else fl.hexid(w)


def _ride_stack(slot, ss):
    return slot in gride.RIDE and not ss['rows'] and all(w in gride.RIDE[slot] for w in ss['words'])


def _forced_slots(st, r, v, want):
    name = MODELS[st['model']]['name']
    kids = v['kids'].get(r['guid'], ())
    st = dict(st, slots=dict(st['slots']))
    for slot, (new, _it) in want.items():
        ss = st['slots'].get(slot)
        if ss is None:
            sh = J('slotid_vmod_%s_base_%s' % (name, slot))
            rows = [k for k in kids if k['slot'] == sh]
            locked = len(rows) > 1 or any(k['list'] != 1 or v['kids'].get(k['guid']) for k in rows)
            ss = {'word': None, 'words': [], 'rows': rows, 'slot': sh, 'locked': locked}
            st['slots'][slot] = ss
        if new is not None and new not in ss['words'] and new in st['words']:
            st['slots'][slot] = dict(ss, word=new, words=[new])
    return st


def _keep_words():
    keep = set(TRACKER_WORDS) | set(gpl.PLATE_TEXT_WORDS) | {u['word'] for u in UPGRADES.values()}
    for sl in ('engine', 'transmission', 'boost'):
        keep |= set(gmods.words(gmods.LOOSE.get(sl, ''))) if gmods.LOOSE.get(sl) else set()
    return keep


def _config_state(st, key, kids):
    hit = gmods.config_words(st['model'], key)
    if hit is None:
        raise fl.FeatureError('mod_unknown_config')
    n, cw = hit
    if set(cw) & (set(TRACKER_WORDS) | OMITTED_PARTS):
        raise fl.FeatureError('verify_failed')
    keep = _keep_words()
    new = list(cw) + [w for w in st['words'] if w in keep and w not in cw]
    st2 = dict(st, words=new, slots={})
    gone = []
    for slot, ws in _slot_words(st['model'], new).items():
        old = st['slots'].get(slot) or {'rows': [], 'slot': None}
        rows = list(old['rows'])
        word = ws[0] if len(ws) == 1 else None
        item = (word if slot in gmods.BLOCK_ROWS else gmods.ITEM.get(word, 0)) if word is not None else 0
        if rows and not (len(ws) == 1 and len(rows) == 1 and rows[0]['item'] == item) and slot not in ('engine', 'transmission', 'boost'):
            gone += rows
            rows = []
        st2['slots'][slot] = {'word': word, 'words': ws, 'rows': rows,
                              'slot': old['slot'] or J('slotid_vmod_%s_base_%s' % (MODELS[st['model']]['name'], slot)),
                              'locked': len(ws) > 1 or (old.get('locked') and bool(rows))}
    return st2, ('active_config', None, n), gone


def _apply_mods(b, req):
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    plan = _plan_mods(req, v, _car_mods(v, recs))
    if not plan:
        return b, []
    v0 = v
    removed = [k for p in plan for k in p['remove']]
    if removed:
        lay = _remove_layout(v, removed)
        t2 = _remove_inventory(t, v, lay)
        _verify_inventory(t2, v, _expected_after_remove(v, lay))
        s.set_text(SEC_INV, t2)
        t, v = t2, _view(t2)
    new_rows = [(p['guid'], item, slot) for p in plan for item, slot in p['add']]
    if new_rows:
        _item_check(len(v['items']), len(new_rows))
        guids = _Guids(_context(s, v)['guids'], v['own_hi'])
        block = guids.block(len(new_rows))
        rows = [_main_row(g, pg, item, slot) for g, (pg, item, slot) in zip(block, new_rows)]
        t2, new_parents, items, main, veh = _write_inventory(t, v, rows)
        _verify_inventory(t2, v, _expected_inventory(v, main, veh, new_parents, items))
        s.set_text(SEC_INV, t2)
    vt = s.text(SEC_VEH)
    whole = fl.payload(vt, SEC_VEH)
    old = whole[K_RECORDS]
    sets = [{'index': p['state']['index'], 'words': p['words']} for p in plan if p['words'] != p['state']['words']]
    if sets:
        vt2, edited = _write_record_edits(vt, old, [], [], sets=sets)
        whole2 = fl.payload(vt2, SEC_VEH)
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in sets} or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_mods(v2, recs2)
    for p in plan:
        r, st = p['row'], p['state']
        force = p.get('force')
        r2, st2 = v2['by_guid'].get(r['guid']), after.get(r['guid'])
        gone = {k['guid'] for k in p['remove']}
        changed_slots = {x[0] for x in p['changes']}
        if r2 is None or st2 is None or st2['why'] is not None or list(st2['words']) != list(p['words']) or \
                {k: x for k, x in r2['cols'].items() if k != P} != {k: x for k, x in r['cols'].items() if k != P} or \
                r2['parent_guid'] != r['parent_guid']:
            raise fl.FeatureError('verify_failed', '%s: part list' % model_label(st['model']))
        before_rows = sorted((k['guid'], k['item'], k['slot']) for k in v0['kids'].get(r['guid'], ()) if k['guid'] not in gone)
        after_rows = sorted((k['guid'], k['item'], k['slot']) for k in v2['kids'].get(r['guid'], ()))
        added = [x for x in after_rows if x not in before_rows]
        if sorted((i, sl) for _, i, sl in added) != sorted(p['add']) or [x for x in after_rows if x not in added] != before_rows \
                or any(i in TRACKER_ITEMS for _, i, _ in added):
            raise fl.FeatureError('verify_failed', '%s: inventory rows' % model_label(st['model']))
        forced_not_read = []
        held = _block_held(st2['slots'])
        for slot, (word, item) in p['want'].items():
            ss = st2['slots'].get(slot)
            row_item = item and not (slot in gmods.BLOCK_ROWS and not st['slots'][slot]['rows']) and \
                not (slot not in gmods.BLOCK_ROWS and st['slots'][slot]['slot'] is None)
            if ss is not None and slot in gride.RIDE and not ss['rows']:
                got = [w for w in ss['words'] if w not in held]
                if got != (list(word) if isinstance(word, tuple) else [] if word is None else [word]):
                    raise fl.FeatureError('verify_failed', '%s: %s' % (model_label(st['model']), gmods.LABELS.get(slot, slot)))
                continue
            ok = ss is not None and ss['word'] == word and not (slot in changed_slots and
                     [k['item'] for k in ss['rows']] != ([item] if word is not None and row_item else []))
            if not ok:
                if not force:
                    raise fl.FeatureError('verify_failed', '%s: %s' % (model_label(st['model']), gmods.LABELS.get(slot, slot)))
                forced_not_read.append(slot)
        if set(st2['words']) & set(TRACKER_WORDS) - set(st['words']):
            raise fl.FeatureError('verify_failed')
        p['forcedNotRead'] = forced_not_read
    log = []
    for p in plan:
        r = p['row']
        mh = p['state']['model']
        if 'mmswap' in p:
            log.append({'what': 'garage', 'step': 'mods', 'model': fl.hexid(mh), 'key': p['state']['key'],
                        'label': 'Parts from other cars (experimental): %s (%s)' % (model_label(mh), _place_label(v0, r)),
                        'from': '%d parts out' % len(set(p['state']['words']) - set(p['words'])),
                        'to': '%d parts in' % len(set(p['words']) - set(p['state']['words'])),
                        'rows': {'added': 0, 'removed': len(p['remove'])}, 'experimental': True, 'tested': False})
            continue
        swapped = [sl for sl, _, _ in p['changes'] if sl in p['swap']]
        log.append({'what': 'garage', 'step': 'mods', 'model': fl.hexid(mh), 'key': p['state']['key'],
                    'label': '%s (experimental): %s (%s)' % (
                        'Mods and parts from other cars' if swapped else 'Mods', model_label(mh), _place_label(v0, r)),
                    'from': ', '.join('%s %s' % (gmods.LABELS[sl], _hx(o) if o is not None else 'stock') for sl, o, _ in p['changes'] if sl != 'active_config'),
                    'to': ', '.join(('Game configuration %d' % n) if sl == 'active_config' else '%s %s' % (gmods.LABELS[sl], _hx(n) if n is not None else 'stock') for sl, _, n in p['changes']),
                    'mods': {sl: (n if sl == 'active_config' else (_hx(n) if n is not None else None)) for sl, _, n in p['changes']},
                    'rows': {'added': len(p['add']), 'removed': len(p['remove'])}, 'experimental': True, 'tested': False,
                    **({'forced': True, 'forcedNotRead': [gmods.LABELS.get(sl, sl) for sl in p.get('forcedNotRead') or ()]}
                       if p.get('force') else {})})
        if swapped:
            log[-1]['partSwaps'] = {sl: {'part': fl.hexid(p['want'][sl][0]), 'grade': partswap_grade(mh, p['want'][sl][0])[0]}
                                    for sl in swapped}
    return out, log


def _mods_view(st):
    if not st or st['why'] is not None:
        return None
    own = gmods.slots(st['model'])
    out = {'words': [fl.hexid(w) for w in st['words'] if w not in TRACKER_WORDS],
           'slots': {sl: {'part': fl.hexid(ss['word']) if ss['word'] is not None else None,
                          'item': fl.hexid(ss['rows'][0]['item']) if len(ss['rows']) == 1 else None,
                          'locked': ss['locked'] and not _ride_stack(sl, ss)} for sl, ss in st['slots'].items()}}
    for sl, ss in st['slots'].items():
        if len(ss['words']) > 1 and _ride_stack(sl, ss):
            out['slots'][sl]['parts'] = [fl.hexid(w) for w in ss['words']]
    for sl, ss in st['slots'].items():
        if ss['word'] is not None and ss['word'] not in own[sl]['options'] and ss['word'] in _swap_slot_of():
            out['slots'][sl]['other'] = fl.hexid(_swap_index()[1].get(ss['word'], st['model']))
    return out


def _mod_catalogue(mh):
    return [{'slot': sl, 'hash': fl.hexid(gmods.slot_hash(sl)), 'label': gmods.LABELS[sl], 'stock': [fl.hexid(w) for w in d['stock']],
             'options': [fl.hexid(w) for w in d['options']], 'nullable': d['nullable'], 'new': sl in gmods.NEW,
             'model3d': sl not in gmods.NOT_3D, 'hidden': sl in gmods.EXTRA_KEYS,
             **({'untested': True} if gmods.tint_added(mh, sl) else {}),
             **({'experimental': True} if gmods.light_added(mh, sl) else {}),
             **({'tab': gmods.MORE[sl][1], 'sect': gmods.MORE[sl][2]} if sl in gmods.MORE else {}),
             **({'untested': True} if gmods.borrowed(mh, sl) else {}),
             **({'stockLabel': gmods.STOCK_LABELS[sl]} if sl in gmods.STOCK_LABELS else {})}
            for sl, d in gmods.slots(mh).items()] + _drive_catalogue(mh)


def stock_build(model, police=False, variant=None, spec=False, preset=None):
    """What an added car gets before any change: the parts of the record written for it. None when the game builds it itself."""
    mh = _hexid(model, 'bad_request')
    if mh in HELD_BACK or mh not in MODELS:
        return None
    if preset:
        recipe = standout.recipe(mh, _hexid(preset, 'bad_request'))
        d = _standout_build(mh, _hexid(preset, 'bad_request'), recipe) if recipe is not None else None
    elif police or variant:
        d = _police_build(mh, _hexid(variant, 'bad_request') if variant else None)
    elif _record_mode({'model': mh, 'edition': False, 'record': 'donor' if spec else 'auto'}) == 'donor':
        d = _donor(mh, False)
    else:
        d = None
    if d is None:
        return None
    words = [w for w in _build_words(d) if w not in TRACKER_WORDS]
    slots = {sl: {'part': fl.hexid(ws[0]) if ws else None, 'item': None, 'locked': False} for sl, ws in _slot_words(mh, words).items()}
    return {'words': [fl.hexid(w) for w in words], 'slots': slots}


def mod_catalogue(models):
    out, names, groups, cfgs = {}, {}, {}, {}
    for x in models:
        try:
            mh = _hexid(x, 'bad_request')
        except fl.FeatureError:
            continue
        if gmods.configs(mh):
            cfgs[fl.hexid(mh)] = {str(n): c for n, c in gmods.configs(mh).items()}
        if gmods.slots(mh):
            out[fl.hexid(mh)] = _mod_catalogue(mh)
            if 'rims' in gmods.slots(mh) or 'tyres' in gmods.slots(mh):
                names.update({fl.hexid(w): gmods.NAME[w] for w, sl in gmods.LOOSE_SLOT.items() if (sl in gmods.WORDS_OF or sl in ('tyres', 'rims_rear')) and w in gmods.NAME})
            for d in gmods.slots(mh).values():
                for w in d['options']:
                    if w in gmods.NAME:
                        names[fl.hexid(w)] = gmods.NAME[w]
                    if w in gmods.GROUP:
                        groups[fl.hexid(w)] = gmods.GROUP[w]
    names.update({fl.hexid(w): gdr.split(w) for w in gdr.SETS})
    names.update({fl.hexid(w): gmods.NAME[w] for w in gmods.MORE_REST if w in gmods.NAME})
    for w in getattr(gmods, 'NOT_OFFERED', ()):
        if w in gmods.NAME:
            names[fl.hexid(w)] = gmods.NAME[w]
    return {'experimental': True, 'tested': False, 'note': MODS_NOTE, 'newNote': MODS_NEW_NOTE,
            'slots': [{'slot': sl, 'hash': fl.hexid(gmods.slot_hash(sl)), 'label': lab, 'new': sl in gmods.NEW}
                      for sl, lab in gmods.SLOTS],
            'models': out, 'names': names, 'groups': groups, 'configs': cfgs, 'hiddenNote': gmods.HIDDEN_NOTE,
            'rimPaint': {fl.hexid(w): x for w, x in gmods.RIM_PAINT.items()},
            'palette': [[n, hx] for n, hx, _w in __import__('garagerimpaint').COLOURS if hx],
            'treads': {fl.hexid(w): [x and fl.hexid(x) for x in o] for w, o in __import__('garagetread').OF.items()},
            'treadFiles': {fl.hexid(w): f for w, f in __import__('garagetread').FILES.items()},
            'oem': {fl.hexid(w): car for w, (car, _l) in __import__('garageoem').OEM.items()},
            'fx': {**{fl.hexid(w): t for w, t in gmods._more.FX.items() if fl.hexid(w) in names},
                   **{fl.hexid(w): 'Drives like the %s: %s' % (model_label(gdr.MODEL_OF_BASE[x[0]]), gdr.numbers(w)) for w, x in gdr.SETS.items()}},
            'plates': [[fl.hexid(x[0]), fl.hexid(x[1]), k, x[2], x[3]] for k, x in gplateart.ART.items()],
            'frameSmall': {fl.hexid(a): fl.hexid(b) for a, b in gplateart.FRAME_SMALL.items()},
            'hex': {fl.hexid(w): t for w, t in gmods._more.HEX.items() if fl.hexid(w) in names}}


def _build_words(d):
    if d.get('kind') == 'stock':
        if d.get('parts') is not None:
            return [w & M32 for w in d['parts']]
        b = bytes.fromhex(d['parts_hex'])
        return list(struct.unpack('<%dI' % (len(b) // 4), b))
    return list(record_words(bytes.fromhex(d['hex'])) or ())


def _mods_for_build(mh, d, pairs, config=None):
    if not pairs and not config:
        return d, []
    want = _check_mods(mh, pairs)
    name = MODELS[mh]['name']
    words = _build_words(d)
    if config:
        hit = gmods.config_words(mh, config)
        if hit is None:
            raise fl.FeatureError('mod_unknown_config')
        keep = _keep_words() - set(TRACKER_WORDS)
        words = list(hit[1]) + [w for w in words if w in keep and w not in hit[1]]
    st = {'words': words, 'slots': {}}
    for slot, ws in _slot_words(mh, words).items():
        st['slots'][slot] = {'word': ws[0] if len(ws) == 1 else None, 'words': ws, 'rows': [],
                             'slot': None if slot in gmods.BLOCK_ROWS or gmods.word_only(mh, slot) else J('slotid_vmod_%s_base_%s' % (name, slot)),
                             'locked': len(ws) > 1}
    new, _remove, add, _changes = _mod_changes(st, want)
    if set(new) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')
    if d.get('kind') == 'stock':
        d2 = dict(d, parts_hex=struct.pack('<%dI' % len(new), *new).hex(), words=len(new),
                  bytes=d['bytes'] + 4 * (len(new) - len(_build_words(d))))
        if d.get('parts') is not None:
            d2['parts'] = tuple(new)
    else:
        raw, crc = record_set_words(bytes.fromhex(d['hex']), new)
        d2 = dict(d, hex=raw.hex(), crc=crc, words=len(new), bytes=len(raw))
    return d2, [(item, slot, False) for item, slot in add]


PARTSWAP_NOTE = ('Experimental, not tested on a PS5: fits a part of another model on a parked car, written the way the '
                 'game writes a mod. Whether the game shows or keeps a part of another model is not known. Keep a backup '
                 'of your save.')
PARTSWAP_NEVER = frozenset(TRACKER_WORDS) | frozenset(TRACKER_ITEMS) | frozenset(CALLED_TRACKER_WORDS) | OMITTED_PARTS


@functools.lru_cache(maxsize=1)
def _swap_index():
    slot_of, donor = {}, {}
    for mh in sorted(gmods.MODS):
        for slot, d in gmods.slots(mh).items():
            if slot in gps.SLOTS:
                for w in d['options']:
                    if w not in PARTSWAP_NEVER and w not in gmods.LOOSE_SLOT:
                        slot_of[w] = slot
                        donor.setdefault(w, mh)
    return slot_of, donor


def _swap_slot_of():
    return _swap_index()[0]


def partswap_grade(mh, part):
    slot = _swap_slot_of().get(part)
    if slot is None:
        return 'unsupported', 'not_a_part'
    sl = gmods.slots(mh).get(slot)
    if sl is None:
        return 'unsupported', 'no_slot'
    if part in sl['options']:
        return 'own', None
    mount, known = gps.MOUNT.get(part), gps.known(mh)
    if not mount or not known:
        return 'mayNotShow', 'mount_unknown'
    return ('fits', None) if mount <= known else ('mayNotShow', 'mount_missing')


def _check_partswap(mh, pairs):
    sl, slot_of = gmods.slots(mh), _swap_slot_of()
    out = {}
    for slot, part in pairs:
        if part in PARTSWAP_NEVER:
            raise fl.FeatureError('mod_tracker')
        if slot not in gps.SLOTS:
            raise fl.FeatureError('mod_wrong_slot')
        if slot_of.get(part) != slot:
            raise fl.FeatureError('mod_wrong_slot' if part in slot_of or gmods.LOOSE_SLOT.get(part, slot) != slot
                                  else 'mod_unknown_part')
        grade, _why = partswap_grade(mh, part)
        if grade == 'unsupported':
            raise fl.FeatureError('partswap_unsupported')
        item = gmods.ITEM.get(part, 0) if grade == 'own' else 0
        if item in TRACKER_ITEMS:
            raise fl.FeatureError('mod_tracker')
        assert slot in sl and part not in TRACKER_WORDS
        out[slot] = (part, item)
    return out


@functools.lru_cache(maxsize=64)
def _partswap_donors(mh):
    sl = gmods.slots(mh)
    out = []
    for d in sorted(gmods.MODS):
        if d == mh:
            continue
        n = fits = 0
        for s, x in gmods.slots(d).items():
            if s in sl and s in gps.SLOTS:
                for w in x['options']:
                    if w not in sl[s]['options'] and w in _swap_slot_of():
                        n += 1
                        fits += partswap_grade(mh, w)[0] == 'fits'
        if n:
            out.append((d, n, fits))
    return tuple(out)


def partswap_catalogue(model, donor=None):
    mh = _hexid(model, 'bad_request')
    sl = {s: d for s, d in gmods.slots(mh).items() if s in gps.SLOTS} if mh else {}
    if not sl:
        raise fl.FeatureError('bad_request')
    dh = _hexid(donor, 'bad_request') if donor is not None else None
    out = {'experimental': True, 'tested': False, 'note': PARTSWAP_NOTE, 'model': fl.hexid(mh),
           'slots': [{'slot': s, 'label': gmods.LABELS[s]} for s in sl],
           'donors': [dict(model=fl.hexid(d), label=model_label(d), parts=n, fits=f) for d, n, f in _partswap_donors(mh)]}
    if dh is not None:
        if dh == mh or dh not in gmods.MODS:
            raise fl.FeatureError('bad_request')
        parts, unsupported = [], 0
        for s, x in gmods.slots(dh).items():
            if s not in gps.SLOTS:
                continue
            for w in x['options']:
                if w not in _swap_slot_of():
                    continue
                grade, why = partswap_grade(mh, w)
                if grade == 'own':
                    continue
                if grade == 'unsupported':
                    unsupported += 1
                parts.append({'slot': s, 'part': fl.hexid(w), 'name': gmods.NAME.get(w), 'grade': grade, 'why': why})
        out.update(donor=fl.hexid(dh), parts=parts, unsupported=unsupported)
    return out


def _owner_val(raw):
    if raw is None or raw == '':
        return 0
    if isinstance(raw, str) and raw.lower() in OWNER_MAP:
        return OWNER_MAP[raw.lower()]
    raise fl.FeatureError('bad_request')


def _plan_owners(req, v):
    if not req['owners']:
        return []
    plan = []
    for e in req['owners']:
        if e['kind'] == 'guid':
            r = v['by_guid'].get(e['val'])
            if r is None or r['list'] != 2:
                raise fl.FeatureError('stale_item')
        else:
            hits = [x for x in v['vehicles'] if x['cols'][V_KEY] & M32 == e['val']]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
        if not r['cols'][V_PROP] or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or r['cols'][V_IMPOUND] \
                or (r['cols'][V_OWNER] & M32) not in OWNER_LABEL:
            raise fl.FeatureError('read_only')
        old = r['cols'][V_OWNER]
        new = _s32(e['owner'])
        if old != new:
            plan.append((r, old, new))
    return plan


def _write_owners(t, v, plan):
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        vs = t.index(k, money._main(t, 0)) + len(k)
        cols = {kk: a for kk, a, _z in fl.members(t, vs)}
        if tuple(cols) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        t = fl.typed_set(t, cols[V_OWNER], r['pos'], _tok(old), _tok(new))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'], **({V_OWNER: want[a['guid']]} if a['guid'] in want else {}))
            if b['cols'] != exp:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


def _plan_names(req, v):
    plan = []
    for e in req.get('names') or ():
        if e['kind'] == 'guid':
            r = v['by_guid'].get(e['val'])
            if r is None or r['list'] != 2:
                raise fl.FeatureError('stale_item')
        else:
            hits = [x for x in v['vehicles'] if x['cols'][V_KEY] & M32 == e['val']]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
        old = (r['cols'][V_B3] & M32, r['cols'][V_A5] & M32)
        new = tuple(e['words'])
        if old != new:
            plan.append((r, old, new))
    return plan


def _write_names(t, v, plan):
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        for col, o, n in ((V_B3, old[0], new[0]), (V_A5, old[1], new[1])):
            if o == n:
                continue
            row = _view(t)['by_guid'][r['guid']]
            vs = t.index(k, money._main(t, 0)) + len(k)
            cols = {kk: a for kk, a, _z in fl.members(t, vs)}
            if tuple(cols) != VEH_COLUMNS:
                raise fl.FeatureError('garage_layout')
            t = fl.typed_set(t, cols[col], row['pos'], _tok(row['cols'][col]), _tok(_s32(n)))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'])
            if a['guid'] in want:
                exp[V_B3], exp[V_A5] = _s32(want[a['guid']][0]), _s32(want[a['guid']][1])
            if {c: x & M32 for c, x in b['cols'].items()} != {c: x & M32 for c, x in exp.items()}:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


MOVE_OUT_BITS = 0x400 | 0x800 | 0x1000


def _move_why(v, r, main_garage, recs, rec_by_id):
    where, spot = _locate_vehicle(v, r, main_garage)
    if where != 'garage' or spot is None or r['cols'][V_IMPOUND]:
        return 'not_parked'
    if spot[1]:
        return 'story_parking'
    if r['cols'][V_BITS] & MOVE_OUT_BITS:
        return 'car_out'
    mh, modded, _slot = _display_model(r, recs, rec_by_id)
    if modded or mh in CALLABLE or mh in AIRCRAFT:
        return 'called_car'
    par = v['by_guid'].get(r['parent_guid'])
    if GARAGES.get(par['item'] if par else None, 0) < 2:
        return 'one_spot'
    return None


STANDOUT_SPOT_WHY = {'edition': "it's an edition garage", 'safehouse': "it's a story safehouse",
                     'unavailable': "it's a garage the game never sells", 'story': "it's a story property"}


def _standout_spot_why(pid, ambient=False, given=False):
    p = PROPERTIES.get(pid)
    name = property_label(pid)
    if p and p['kind'] == 'edition':
        name = name.split(' (', 1)[0]
    why = ("it's a spot in the parking outside, not inside the garage" if ambient
           else "it's given in this edit, and a standout goes only in a garage the save already owns" if given
           else STANDOUT_SPOT_WHY.get(p['kind'] if p else None, "it isn't a standard garage"))
    return "%s can't take a standout: %s. A standout goes only in an indoor spot of a standard garage you own." % (name, why)


def _move_spot_ok(r, g):
    return (r['cols'][V_PRESET] & M32) not in standout.BY_PRESET or (g['kind'] == 'garage' and not g['ambient'])


def _plan_moves(req, v, recs):
    if not req['moves']:
        return []
    main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
    rec_by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    garages = {(g['pid'], g['ambient']): g for g in _garages(v)}
    at, where = {}, {}
    held = set()
    for r in v['vehicles']:
        loc, spot = _locate_vehicle(v, r, main_garage)
        if loc == 'garage' and spot is not None:
            at.setdefault(spot, r)
            where[r['guid']] = spot
        elif loc == 'exclusive' and spot is not None:
            held |= {(spot[0], False, spot[2]), (spot[0], True, spot[2])}
    orig = dict(where)
    for mv in req['moves']:
        if mv['kind'] == 'guid':
            r = v['by_guid'].get(mv['val'])
            if r is None or r['list'] != 2:
                raise fl.FeatureError('stale_item')
        else:
            hits = [x for x in v['vehicles'] if x['cols'][V_KEY] & M32 == mv['val']]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
        if where.get(r['guid']) == mv['to']:
            continue
        if _move_why(v, r, main_garage, recs, rec_by_id) is not None:
            raise fl.FeatureError('read_only')
        pid, ambient, k = mv['to']
        if pid not in PROPERTIES or PROPERTIES[pid]['kind'] == 'impound' or ambient:
            raise fl.FeatureError('bad_spot')
        if pid not in v['owned']:
            raise fl.FeatureError('not_owned')
        if not v['owned'][pid]['shape_ok']:
            raise fl.FeatureError('garage_layout')
        g = garages.get((pid, ambient))
        if g is None or not 0 <= k < g['capacity']:
            raise fl.FeatureError('bad_spot')
        to, cur = (pid, ambient, k), where[r['guid']]
        if to[:2] != cur[:2]:
            raise fl.FeatureError('other_garage')
        if to in held:
            raise fl.FeatureError('spot_taken')
        other = at.get(to)
        if not _move_spot_ok(r, g):
            raise fl.FeatureError('bad_spot', _standout_spot_why(pid, ambient=ambient))
        if other is not None:
            if _move_why(v, other, main_garage, recs, rec_by_id) is not None:
                raise fl.FeatureError('spot_taken')
            if not _move_spot_ok(other, garages[(cur[0], cur[1])]):
                raise fl.FeatureError('bad_spot')
            at[cur], where[other['guid']] = other, cur
        else:
            del at[cur]
        at[to], where[r['guid']] = r, to
    return [(r, orig[r['guid']], where[r['guid']], garages[where[r['guid']][:2]]) for r in v['vehicles']
            if r['guid'] in where and where[r['guid']] != orig[r['guid']]]


def _write_moves(t, v, plan):
    new_pg = {r['guid']: g['row']['guid'] for r, _old, _new, g in plan}
    pg = lambda r: new_pg.get(r['guid'], r['parent_guid'])
    used = {pg(r) for r in v['rows']}
    new_parents = [x for x in v['parents'] if x in used]
    for r, _old, _new, _g in plan:
        if new_pg[r['guid']] not in new_parents:
            new_parents.append(new_pg[r['guid']])
    index = {x: i for i, x in enumerate(new_parents)}
    moved = {r['pos']: (SPOT[new[2]] & M32, _s32(SPOT[new[2]]), _s32(new[0])) for r, _old, new, _g in plan}
    vcols = {S: 0, V_PARK: 1, V_PROP: 2}
    exp = copy.deepcopy(v['inv'])
    rows_of = {li: [r for r in v['rows'] if r['list'] == li] for li in range(1, len(LISTS) + 1)}
    p_changed = {li: any(index[pg(r)] != r['parent'] for r in rows) for li, rows in rows_of.items()}
    for li, L in enumerate(LISTS, 1):
        if p_changed[li]:
            _col_set(exp[L], P, [index[pg(r)] for r in rows_of[li]])
    for key, n in vcols.items():
        cur = exp[K_VEH][key]
        vals = list(cur if isinstance(cur, list) else cur['$data'])
        for pos, new in moved.items():
            vals[pos] = new[n]
        _col_set(exp[K_VEH], key, vals)
    _col_set(exp, money.K_PARENTS, new_parents)
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC_INV), K_INVS)
    inv0 = fl.elements(t, a_invs)[0][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv0)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        for key, cvs, cve in fl.members(t, mem[L][0]):
            if key == P and p_changed[li]:
                (s0, s1), toks, _bare = _col_span(t, cvs, cve)
                edits.append((s0, s1, b','.join(b'%d' % index[pg(r)] for r in rows_of[li])))
            elif li == 2 and key in vcols:
                (s0, s1), toks, _bare = _col_span(t, cvs, cve)
                for pos, new in moved.items():
                    toks[pos] = _tok(new[vcols[key]])
                edits.append((s0, s1, b','.join(toks)))
    (ps0, ps1), ptoks, _b = _col_span(t, *mem[money.K_PARENTS])
    kept = [tok for x, tok in zip(v['parents'], ptoks) if x in used]
    edits.append((ps0, ps1, b','.join(kept + [b'%d' % x for x in new_parents[len(kept):]])))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):
        t = t[:s0] + new + t[s1:]
    _verify_inventory(t, v, exp)
    v2 = _view(t)
    mg2 = {(g['pid'], g['ambient']) for g in _garages(v2)}
    want = {r['guid']: new for r, _old, new, _g in plan}
    for r in v2['vehicles']:
        if r['guid'] in want and _locate_vehicle(v2, r, mg2) != ('garage', want[r['guid']]):
            raise fl.FeatureError('verify_failed')
    before, after = _spot_counts(v), _spot_counts(v2)
    if any(n > 1 and n > before.get(spot, 0) for spot, n in after.items()):
        raise fl.FeatureError('verify_failed')
    return t, v2


def _spot_counts(v):
    mg = {(g['pid'], g['ambient']) for g in _garages(v)}
    n = Counter()
    for r in v['vehicles']:
        loc, spot = _locate_vehicle(v, r, mg)
        if spot is not None and loc == 'garage':
            n[spot] += 1
        elif spot is not None and loc == 'exclusive':
            n[(spot[0], False, spot[2])] += 1
            n[(spot[0], True, spot[2])] += 1
    return n


SIREN_KEYS = ('bar', 'livery', 'lights', 'sound')


def _siren_spec(raw):
    if not isinstance(raw, dict) or not raw or set(raw) - set(SIREN_KEYS):
        raise fl.FeatureError('bad_request')
    out = {}
    if 'bar' in raw:
        b = raw['bar']
        if b is None or b == '':
            out['bar'] = None
        else:
            bh = _hexid(b, 'bad_request')
            if bh not in gp.ROOF_BAR_BY_HASH:
                raise fl.FeatureError('bad_request')
            out['bar'] = bh
    for k, allowed in (('livery', gpk.ALL_LIVERIES), ('lights', gpk.ALL_LIGHTS)):
        if k in raw:
            h = _hexid(raw[k], 'bad_request')
            if h not in allowed:
                raise fl.FeatureError('bad_request')
            out[k] = h
    if 'sound' in raw:
        if raw['sound'] is not True:
            raise fl.FeatureError('bad_request')
        out['sound'] = True
    return out


def _police_kit(mh):
    return gpk.MODELS.get(mh) or {'sound': (), 'liveries': (), 'lights': ()}


def _livery_words(mh):
    out = {w for w, _ in _police_kit(mh)['liveries']}
    e = (gmods.MODS.get(mh) or {}).get('livery')
    if e:
        out |= set(gmods.words(e[0])) | set(gmods.words(e[1]))
    return out | set(gmods.words(gmods.LOOSE.get('livery', '')))


def _siren_ok(mh, words):
    w = set(words or ())
    kit = _police_kit(mh)
    return mh in gp.POLICE_MODEL_HASHES and (set(gp.POLICE_MARKERS) <= w or bool(w & set(gp.ROOF_BAR_BY_HASH))
                                              or bool(w & {x[0] for x in kit['lights']})
                                              or bool(w & {x for x, _ in kit['liveries']}))


def _slot_swap(words, slot_words, new_word):
    new = list(words)
    idx = next((i for i, w in enumerate(new) if w in slot_words), None)
    new = [w for w in new if w not in slot_words]
    if new_word is not None:
        new.insert(idx if idx is not None and idx <= len(new) else len(new), new_word)
    return new


def _siren_words(words, spec, mh):
    kit = _police_kit(mh)
    new = list(words)
    if 'bar' in spec:
        new = _slot_swap(new, gp.ROOF_BAR_BY_HASH, spec['bar'])
    if 'livery' in spec:
        if spec['livery'] not in {w for w, _ in kit['liveries']}:
            raise fl.FeatureError('police_kit_none')
        new = _slot_swap(new, _livery_words(mh) | {spec['livery']}, spec['livery'])
    if 'lights' in spec:
        if spec['lights'] not in {x[0] for x in kit['lights']}:
            raise fl.FeatureError('police_kit_none')
        new = _slot_swap(new, gpk.ALL_LIGHTS, spec['lights'])
    if spec.get('sound') and not set(new) & gpk.SIREN_SOUNDS:
        if not kit['sound']:
            raise fl.FeatureError('police_kit_none')
        new.append(kit['sound'][0])
    if set(new) & set(TRACKER_WORDS) - set(words):
        raise fl.FeatureError('verify_failed')
    return new


def _dept_names(keys):
    return ', '.join(gpk.DEPARTMENTS[k] for k in keys) or 'a police configuration'


def _siren_what(spec, mh):
    kit = _police_kit(mh)
    out = []
    if 'bar' in spec:
        out.append('roof light bar %s' % (gp.ROOF_BAR_BY_HASH[spec['bar']] if spec['bar'] is not None else 'none'))
    if 'livery' in spec:
        out.append('livery %s' % _dept_names(dict(kit['liveries']).get(spec['livery'], ())))
    if 'lights' in spec:
        x = next((x for x in kit['lights'] if x[0] == spec['lights']), None)
        out.append('light pattern set %s (%s)' % (fl.hexid(spec['lights']), _dept_names(x[3]) if x else '?'))
    if spec.get('sound'):
        out.append('siren sound part')
    return 'Lights and siren: ' + '; '.join(out)


def _siren_for_build(d, spec, mh):
    if not spec:
        return d
    words = _build_words(d)
    if not _siren_ok(mh, words):
        raise fl.FeatureError('bad_request')
    new = _siren_words(words, spec, mh)
    if new == words:
        return d
    if set(new) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')
    if d.get('kind') == 'stock':
        return dict(d, parts_hex=struct.pack('<%dI' % len(new), *new).hex(), words=len(new),
                    bytes=d['bytes'] + 4 * (len(new) - len(words)))
    raw, crc = record_set_words(bytes.fromhex(d['hex']), new)
    return dict(d, hex=raw.hex(), crc=crc, words=len(new), bytes=len(raw))


def _car_sirens(v, recs, cars=None):
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        why = None if car['why'] in (None, 'no_plate') else car['why']
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'why': why, 'words': None,
              'bar': None, 'livery': None, 'lights': None, 'sound': None}
        out[r['guid']] = st
        if why is not None:
            continue
        raw = _record_raw(recs[car['index']])
        words = record_words(raw) if raw is not None else None
        if words is None:
            st['why'] = 'layout'
            continue
        st['words'] = list(words)
        if not _siren_ok(st['model'], words) or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or not r['cols'][V_PROP]:
            st['why'] = 'not_police'
            continue
        st['bar'] = next((w for w in words if w in gp.ROOF_BAR_BY_HASH), None)
        st['livery'] = next((w for w in words if w in _livery_words(st['model'])), None)
        st['lights'] = next((w for w in words if w in gpk.ALL_LIGHTS), None)
        st['sound'] = next((w for w in words if w in gpk.SIREN_SOUNDS), None)
    return out


def _siren_view(st):
    if not st or st['why'] is not None:
        return None
    bar = st['bar']
    hx = lambda w: fl.hexid(w) if w is not None else None
    return {'bar': hx(bar), 'barName': gp.ROOF_BAR_BY_HASH[bar] if bar is not None else None,
            'livery': hx(st.get('livery')), 'lights': hx(st.get('lights')), 'sound': hx(st.get('sound'))}


def _apply_sirens(b, req):
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    vt = s.text(SEC_VEH)
    try:
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    state = _car_sirens(v, old)
    plan = []
    for e in req['sirens']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('read_only')
        new_words = _siren_words(st['words'], e['spec'], st['model'])
        if new_words != st['words']:
            plan.append({'guid': r['guid'], 'row': r, 'state': st, 'words': new_words, 'spec': e['spec']})
    if not plan:
        return b, []
    sets = [{'index': p['state']['index'], 'words': p['words']} for p in plan]
    vt2, edited = _write_record_edits(vt, old, [], [], sets=sets)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(old)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                        K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in sets} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_sirens(v2, recs2)
    for p in plan:
        st2 = after.get(p['guid'])
        if st2 is None or st2['words'] is None or list(st2['words']) != list(p['words']):
            raise fl.FeatureError('verify_failed')
    log = []
    for p in plan:
        r, st = p['row'], p['state']
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        mh = st['model']
        old_bar = gp.ROOF_BAR_BY_HASH[st['bar']] if st['bar'] in gp.ROOF_BAR_BY_HASH else 'none'
        new_bar_h = next((w for w in p['words'] if w in gp.ROOF_BAR_BY_HASH), None)
        new_bar = gp.ROOF_BAR_BY_HASH[new_bar_h] if new_bar_h in gp.ROOF_BAR_BY_HASH else 'none'
        log.append({'what': 'garage', 'step': 'sirens', 'model': fl.hexid(mh) if mh is not None else None,
                    'key': st['key'], 'experimental': True, 'tested': False,
                    'label': '%s (experimental): %s (%s, spot %d)' % (
                        _siren_what({k: x for k, x in p['spec'].items()
                                     if st.get(k) != x and (k != 'sound' or st['sound'] is None)} or p['spec'], mh),
                        model_label(mh) if mh is not None else st['key'],
                        property_label(v['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1),
                    'from': old_bar, 'to': new_bar})
    return out, log


POLICE_SPEC = gvar.POLICE_SPEC
POLICE_SPEC_PS5 = frozenset({J('bison1800')})


def _with_spec(d, spec):
    if d.get('kind') == 'stock':
        return dict(d, spec=spec, note='%s, police spec' % d.get('note', ''))
    raw = bytearray(bytes.fromhex(d['hex']))
    struct.pack_into('<I', raw, 16, spec & M32)
    return dict(d, hex=bytes(raw).hex(), crc=zlib.crc32(bytes(raw)) & M32, note='%s, police spec' % d.get('note', ''))


def _car_specs(v, recs, cars=None):
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'police': False,
              'why': car['why'] if car['why'] in ('no_record', 'not_parked', 'shared') or car['index'] is None else None}
        out[r['guid']] = st
        if st['why'] is not None:
            continue
        if m is None or m['hash'] not in POLICE_SPEC or not m['name']:
            st['why'] = 'no_police_spec'
            continue
        raw = _record_raw(recs[car['index']])
        if raw is None or len(raw) < 24 or (r['cols'][V_PARK] & M32) not in SPOT_INDEX or not r['cols'][V_PROP]:
            st['why'] = 'layout'
            continue
        spec, model = struct.unpack_from('<II', raw, 16)
        if model != m['hash'] or spec not in (J(m['name'] + '_base_spec'), POLICE_SPEC[m['hash']]):
            st['why'] = 'layout'
            continue
        st['police'] = spec == POLICE_SPEC[m['hash']]
        st['spec'] = spec
    return out


def _apply_specs(b, req):
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    vt = s.text(SEC_VEH)
    try:
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    state = _car_specs(v, old)
    plan = []
    for e in req['specs']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('no_police_spec' if st['why'] == 'no_police_spec' else 'read_only')
        if e['police'] and st['model'] not in POLICE_SPEC_PS5 and not req['experimental']:
            raise fl.FeatureError('experimental_only')
        if st['police'] == e['police']:
            continue
        name = MODELS[st['model']]['name']
        new = POLICE_SPEC[st['model']] if e['police'] else J(name + '_base_spec')
        plan.append({'guid': r['guid'], 'row': r, 'state': st, 'old': st['spec'], 'new': new, 'police': e['police']})
    if not plan:
        return b, []
    specs = [{'index': p['state']['index'], 'old': p['old'], 'new': p['new']} for p in plan]
    vt2, edited = _write_record_edits(vt, old, [], [], specs=specs)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(old)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                        K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {x['index'] for x in specs} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    for p in plan:
        a_, b_ = bytes(old[p['state']['index']][K_REC_BYTES]['$data']), edited[p['state']['index']][0]
        if len(a_) != len(b_) or a_[:16] != b_[:16] or a_[20:] != b_[20:] or zlib.crc32(b_) & M32 != edited[p['state']['index']][1]:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    after = _car_specs(v2, recs2)
    for p in plan:
        st2 = after.get(p['guid'])
        if st2 is None or st2['why'] is not None or st2['police'] != p['police']:
            raise fl.FeatureError('verify_failed')
    log = []
    for p in plan:
        r, st = p['row'], p['state']
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        mh = st['model']
        log.append({'what': 'garage', 'step': 'police_spec', 'model': fl.hexid(mh), 'key': st['key'],
                    'experimental': mh not in POLICE_SPEC_PS5, 'tested': mh in POLICE_SPEC_PS5,
                    'label': 'Police spec: %s (%s, spot %d)' % (model_label(mh), property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                               SPOT_INDEX[r['slot']] + 1),
                    'from': 'police spec' if st['police'] else 'normal spec', 'to': 'police spec' if p['police'] else 'normal spec'})
    return out, log


# LOCAL (DB Stance Lab, 27 Dec 2026): DRIVETRAIN, from the Garage Development Build (garagedrive.py; EXPERIMENTAL). The word
# after a parked car's spec (bytes 20-23 of its record) set to another road car's handling, or back to its own. The CRC-32 is
# worked out again; the row, the spec, the parts and the plate stay. The UI sees it as a slot, "drivetrain", of the car.
DRIVE_SLOT = 'drivetrain'


def _car_drives(v, recs, cars=None):
    """{vehicle row GUID: state} for the drive edit of a parked car (DRIVE SETS): key, index, model, set (the handling its
    record names: the model's own, or one of garagedrive.SETS) and why: None when it can be changed, else why not
    (no_drive_sets for a model none is offered for, the plate edit's reasons for a car that isn't parked with a record of
    its own, police_spec for a car on its police spec, layout for a record whose spec or handling is neither)."""
    cars = _plates(v, recs) if cars is None else cars
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        car = cars.get(r['guid']) or {'key': None, 'index': None, 'why': 'layout'}
        m = by_item.get(r['item'])
        if car['index'] is not None:                        # LOCAL: the record says which car it is, as for the parts
            m = _record_owner(_record_raw(recs[car['index']]), m)
        st = {'key': car['key'], 'index': car['index'], 'model': m['hash'] if m else None, 'set': None,
              'why': car['why'] if car['why'] in ('no_record', 'not_parked', 'shared') or car['index'] is None else None}
        out[r['guid']] = st
        if m is None or m['hash'] not in gdr.OWN:
            st['why'] = 'no_drive_sets'
        if st['why'] is not None:
            continue
        raw = _record_raw(recs[car['index']])
        # 1.69.0: a record in a layout no game-written one has is never edited (a CRC that fits says nothing of that)
        if raw is None or len(raw) < 24:
            st['why'] = 'layout'
            continue
        spec, word = struct.unpack_from('<II', raw, 16)
        if spec == POLICE_SPEC.get(m['hash']):
            st['why'] = 'police_spec'
        # 1.69.0: on any set Save Garage knows, also one it would not offer, the way back to the car's own stays open
        elif spec != J(m['name'] + '_base_spec') or (word != m['hash'] and word not in gdr.SETS):
            st['why'] = 'layout'
        else:
            st['set'] = word
            if word == m['hash'] and not gdr.choices(m['hash']):
                st['why'] = 'no_drive_sets'
    return out


def _drive_catalogue(mh):
    ws = gdr.choices(mh)
    return [{'slot': DRIVE_SLOT, 'hash': '', 'label': 'Drivetrain', 'stock': [], 'options': [fl.hexid(w) for w in ws], 'nullable': True,
             'new': False, 'model3d': False, 'hidden': False, 'tab': 'tuning', 'sect': 'Drivetrain', 'untested': True, 'far': [fl.hexid(w) for w in gdr.poor(mh)],
             'stockName': 'Stock (%s)' % gdr.split(mh)}] if ws else []


def _drive_view(mods, st):
    """The car's drivetrain as one more slot of its mods view: only for a car whose drivetrain can be written."""
    if mods is None or st is None or st['why'] is not None:
        return mods
    part = fl.hexid(st['set']) if st['set'] != st['model'] else None
    return dict(mods, slots=dict(mods['slots'], **{DRIVE_SLOT: {'part': part, 'item': None, 'locked': False}}))


def _apply_drives(b, req):
    """Put parked cars on another drive set, or back on their own (DRIVE SETS), checked as the police spec is: only the
    records named change, in that one word and the CRC-32, and each reads back with the set asked."""
    s = fl.Save(b)
    v = _view(s.text(SEC_INV))
    vt = s.text(SEC_VEH)
    try:
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        if not isinstance(old, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    state = _car_drives(v, old)
    plan = []
    for e in req['drives']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == e['key']]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        r = hits[0]
        st = state[r['guid']]
        if st['why'] is not None:
            raise fl.FeatureError('read_only')
        new = st['model'] if e['set'] is None else e['set']
        if new == st['set']:
            continue                                    # already so: applying again changes nothing
        if new != st['model'] and new not in gdr.choices(st['model']):
            raise fl.FeatureError('bad_drive_set')
        plan.append({'guid': r['guid'], 'row': r, 'state': st, 'index': st['index'], 'old': st['set'], 'new': new})
    if not plan:
        return b, []
    vt2, edited = _write_record_edits(vt, old, [], [], drives=plan)
    whole2 = fl.payload(vt2, SEC_VEH)
    expect = list(old)
    for idx, (raw_bytes, crc) in edited.items():
        expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                        K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
    if whole2[K_RECORDS] != expect or set(edited) != {p['index'] for p in plan} or \
            {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
        raise fl.FeatureError('verify_failed')
    for p in plan:                                      # nothing but that word differs
        a_, b_ = bytes(old[p['index']][K_REC_BYTES]['$data']), edited[p['index']][0]
        if len(a_) != len(b_) or a_[:20] != b_[:20] or a_[24:] != b_[24:] or zlib.crc32(b_) & M32 != edited[p['index']][1]:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC_VEH, vt2)
    out = s.build()
    s2 = fl.Save(out)
    after = _car_drives(_view(s2.text(SEC_INV)), fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS])
    log = []
    for p in plan:
        st2 = after.get(p['guid'])
        if st2 is None or st2['set'] != p['new'] or st2['model'] != p['state']['model']:
            raise fl.FeatureError('verify_failed')
        r, mh = p['row'], p['state']['model']
        try:                                            # a car can also stand in vehicle storage, which has no spots
            cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
            place = '%s, spot %d' % (property_label(v['by_guid'][cont['parent_guid']]['item']), SPOT_INDEX[r['slot']] + 1)
        except KeyError:
            place = 'vehicle storage'
        log.append({'what': 'garage', 'step': 'drive', 'model': fl.hexid(mh), 'key': p['state']['key'],
                    'experimental': True, 'tested': False,
                    'label': 'Drivetrain (experimental): %s (%s)' % (model_label(mh), place),
                    'from': gdr.say(p['old']), 'to': gdr.say(p['new']), 'set': fl.hexid(p['new'])})
    return out, log


def _write_record_edits(t, recs, plates, upgrades, drops=(), sets=(), specs=(), drives=()):
    a, _ = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    els = fl.elements(t, a)
    if len(els) != len(recs):
        raise fl.FeatureError('verify_failed')
    by_idx = {}
    for p in plates:
        by_idx.setdefault(p['index'], {})['plate'] = p
    for u in upgrades:
        if u['words']:
            by_idx.setdefault(u['index'], {})['upgrade'] = u
    for d in drops:
        by_idx.setdefault(d['index'], {})['drop'] = d
    for d in sets:
        by_idx.setdefault(d['index'], {})['set'] = d
    for d in specs:
        by_idx.setdefault(d['index'], {})['spec'] = d
    for d in drives:
        by_idx.setdefault(d['index'], {})['drive'] = d
    edits, results = [], {}
    for idx, todo in by_idx.items():
        ea, _ = els[idx]
        mem = {k: (s, e) for k, s, e in fl.members(t, ea)}
        old = recs[idx]
        raw = bytearray(old[K_REC_BYTES]['$data'])
        sp = todo.get('spec')
        if sp is not None:
            if len(raw) < 24 or struct.unpack_from('<I', raw, 16)[0] != sp['old']:
                raise fl.FeatureError('verify_failed')
            struct.pack_into('<I', raw, 16, sp['new'])
        dv = todo.get('drive')
        if dv is not None:
            if len(raw) < 24 or struct.unpack_from('<I', raw, 20)[0] != dv['old']:
                raise fl.FeatureError('verify_failed')
            struct.pack_into('<I', raw, 20, dv['new'])
        p = todo.get('plate')
        if p is not None:
            if bytes(raw[p['offset']:p['offset'] + PLATE_LEN]) != p['old']:
                raise fl.FeatureError('verify_failed')
            raw[p['offset']:p['offset'] + PLATE_LEN] = p['new']
        raw_bytes = bytes(raw)
        if p is not None:
            p['word'] = _plate_word(raw_bytes)
            raw_bytes, _ = _drop_plate_words(raw_bytes)
        u = todo.get('upgrade')
        if u is not None:
            raw_bytes, crc = record_add_words(raw_bytes, u['words'])
        else:
            crc = zlib.crc32(raw_bytes) & M32
        dr = todo.get('drop')
        if dr is not None:
            raw_bytes, crc = record_drop_words(raw_bytes, set(dr['words']))
        se = todo.get('set')
        if se is not None:
            raw_bytes, crc = record_set_words(raw_bytes, se['words'])
        span, toks = fl.typed_values(t, mem[K_REC_BYTES][0])
        if span is None or [int(x) for x in toks] != list(old[K_REC_BYTES]['$data']):
            raise fl.FeatureError('verify_failed')
        edits.append((span, b','.join(b'%d' % x for x in raw_bytes)))
        cs, ce = mem[K_REC_CRC]
        if int(t[cs:ce]) != old[K_REC_CRC]:
            raise fl.FeatureError('verify_failed')
        edits.append(((cs, ce), b'%d' % (_s32(crc) if old[K_REC_CRC] < 0 else crc)))
        results[idx] = (raw_bytes, crc)
        if p is not None:
            p['raw'], p['crc'] = raw_bytes, crc
        if u is not None:
            u['raw'], u['crc'] = raw_bytes, crc
    for (s, e), new in sorted(edits, key=lambda x: -x[0][0]):
        t = t[:s] + new + t[e:]
    return t, results


def _hexid(x, code):
    if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= M32:
        return x
    m = _HEX.fullmatch(x) if isinstance(x, str) else None
    if not m:
        raise fl.FeatureError(code)
    return int(m.group(1), 16)


def _remove_ident(x):
    if isinstance(x, str):
        mg = _GUID.fullmatch(x)
        if mg:
            val = int(mg.group(1), 16)
            if not val:
                raise fl.FeatureError('bad_request')
            return 'guid', val
        if ':' in x:
            m = _SPOT.fullmatch(x)
            if not m or m.group(3) is None:
                raise fl.FeatureError('bad_request')
            return 'spot', (int(m.group(1), 16), bool(m.group(2)), int(m.group(3)))
    key = _hexid(x, 'bad_request')
    if not key:
        raise fl.FeatureError('bad_request')
    return 'key', key


def _target_id(kind, val):
    if kind == 'spot':
        return _spot_id(*val)
    if kind == 'guid':
        return 'guid:%016x' % (val & M64)
    return fl.hexid(val)


def _choice(choice):
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    if set(choice) & UPGRADE_KEYS_TOP:
        raise fl.FeatureError('not_supported_yet')
    if set(choice) - {'add', 'properties', 'plates', 'upgrades', 'remove', 'replace', 'untag', 'untrack', 'tracker', 'experimental',
                      'autosave', 'mods', 'partSwaps', 'mmSwaps', 'sirens', 'owners', 'names', 'shared', 'moves', 'specs', 'drives'}:
        raise fl.FeatureError('bad_request')
    untrack_raw = choice.get('untrack')
    untrack_raw = [] if untrack_raw is None else untrack_raw
    if not isinstance(untrack_raw, list):
        raise fl.FeatureError('bad_request')
    untrack = []
    for x in untrack_raw:
        key = _hexid(x, 'bad_request')
        if not key:
            raise fl.FeatureError('bad_request')
        if key not in untrack:
            untrack.append(key)
    tracker = choice.get('tracker', False)
    if not isinstance(tracker, bool):
        raise fl.FeatureError('bad_request')
    untag_raw = choice.get('untag')
    if untag_raw is None:
        untag = []
    elif untag_raw == 'all':
        untag = 'all'
    elif isinstance(untag_raw, list):
        untag = []
        for x in untag_raw:
            key = _hexid(x, 'bad_request')
            if not key:
                raise fl.FeatureError('bad_request')
            if key not in untag:
                untag.append(key)
    else:
        raise fl.FeatureError('bad_request')
    plates = choice.get('plates')
    plates = [] if plates is None else plates
    if not isinstance(plates, list):
        raise fl.FeatureError('bad_request')
    edits = []
    for x in plates:
        if not isinstance(x, dict) or set(x) != {'key', 'from', 'to'} or not isinstance(x['from'], str):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in edits):
            raise fl.FeatureError('bad_request')
        new = plate_bytes(x['to'])
        edits.append({'key': key, 'from': x['from'], 'to': plate_text(new), 'new': new})
    up_raw = choice.get('upgrades')
    up_raw = [] if up_raw is None else up_raw
    if not isinstance(up_raw, list):
        raise fl.FeatureError('bad_request')
    upgrades = []
    for x in up_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'add'} or not isinstance(x['add'], list) or not x['add']:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(u['key'] == key for u in upgrades):
            raise fl.FeatureError('bad_request')
        want = []
        for name in x['add']:
            if not isinstance(name, str):
                raise fl.FeatureError('bad_request')
            low = name.lower()
            if low in UPGRADES:
                if low not in want:
                    want.append(low)
            elif low in UPGRADE_KEYS:
                raise fl.FeatureError('not_supported_yet')
            else:
                raise fl.FeatureError('bad_request')
        upgrades.append({'key': key, 'add': want})
    exp = choice.get('experimental', False)
    autosave = choice.get('autosave')
    if not isinstance(exp, bool) or not (autosave is None or isinstance(autosave, bool)):
        raise fl.FeatureError('bad_request')
    mods_raw = choice.get('mods')
    mods_raw = [] if mods_raw is None else mods_raw
    if not isinstance(mods_raw, list):
        raise fl.FeatureError('bad_request')
    mods, drives = [], []
    for x in mods_raw:
        if not isinstance(x, dict) or not {'key', 'set'} <= set(x) or set(x) - {'key', 'set', 'force'}:
            raise fl.FeatureError('bad_request')
        force = x.get('force', False)
        if not isinstance(force, bool):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in mods):
            raise fl.FeatureError('bad_request')
        mset, cfg = x['set'], None
        if isinstance(mset, dict) and DRIVE_SLOT in mset:
            mset = dict(mset)
            word = mset.pop(DRIVE_SLOT)
            if not exp:
                raise fl.FeatureError('experimental_only')
            if any(e['key'] == key for e in drives):
                raise fl.FeatureError('bad_request')
            drives.append({'key': key, 'set': None if word is None else _hexid(word, 'bad_request')})
            if not mset:
                continue
        if isinstance(mset, dict) and gmods.CONFIG_KEY in mset:
            mset = dict(mset)
            cfg = mset.pop(gmods.CONFIG_KEY)
            if not isinstance(cfg, str) or not re.fullmatch(r'[0-9a-f]{8}', cfg):
                raise fl.FeatureError('bad_request')
        e = {'key': key, 'set': _mod_set(mset) if mset or cfg is None else [], **({'force': True} if force else {})}
        if cfg is not None:
            e['config'] = cfg
        mods.append(e)
    sw_raw = choice.get('partSwaps')
    sw_raw = [] if sw_raw is None else sw_raw
    if not isinstance(sw_raw, list):
        raise fl.FeatureError('bad_request')
    mm_legacy = [x for x in sw_raw if isinstance(x, dict) and ('put' in x or 'drop' in x)]
    for x in sw_raw:
        if any(x is y for y in mm_legacy):
            continue
        if not isinstance(x, dict) or set(x) != {'key', 'set'}:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        pairs = _mod_set(x['set'])
        if not key or any(p is None for _, p in pairs):
            raise fl.FeatureError('bad_request')
        e = next((e for e in mods if e['key'] == key), None)
        if e is None:
            e = {'key': key, 'set': []}
            mods.append(e)
        if 'swap' in e:
            raise fl.FeatureError('bad_request')
        if {sl for sl, _ in pairs} & {sl for sl, _ in e['set']}:
            raise fl.FeatureError('mod_slot_twice')
        e['swap'] = pairs
    if mods and not exp:
        raise fl.FeatureError('experimental_only')
    sw_raw = choice.get('mmSwaps')
    sw_raw = [] if sw_raw is None else sw_raw
    if not isinstance(sw_raw, list):
        raise fl.FeatureError('bad_request')
    sw_raw = sw_raw + mm_legacy
    swaps = []
    for x in sw_raw:
        if not isinstance(x, dict) or 'key' not in x or set(x) - {'key', 'put', 'drop', 'rows'}:
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in swaps):
            raise fl.FeatureError('bad_request')
        swaps.append({'key': key, 'mmswap': _swap_spec({k: x[k] for k in ('put', 'drop', 'rows') if k in x})})
    sirens_raw = choice.get('sirens')
    sirens_raw = [] if sirens_raw is None else sirens_raw
    if not isinstance(sirens_raw, list):
        raise fl.FeatureError('bad_request')
    sirens = []
    for x in sirens_raw:
        if not isinstance(x, dict) or 'key' not in x or len(x) < 2 or set(x) - {'key'} - set(SIREN_KEYS):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in sirens):
            raise fl.FeatureError('bad_request')
        sirens.append({'key': key, 'spec': _siren_spec({k: x[k] for k in SIREN_KEYS if k in x})})
    if sirens and not exp:
        raise fl.FeatureError('experimental_only')
    owners_raw = choice.get('owners')
    owners_raw = [] if owners_raw is None else owners_raw
    if not isinstance(owners_raw, list):
        raise fl.FeatureError('bad_request')
    owners, owner_seen = [], set()
    for x in owners_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'owner'}:
            raise fl.FeatureError('bad_request')
        raw_k = x['key']
        if isinstance(raw_k, str) and _GUID.fullmatch(raw_k):
            kind, val = 'guid', int(_GUID.fullmatch(raw_k).group(1), 16)
            if not val:
                raise fl.FeatureError('bad_request')
            tid = 'guid:%016x' % (val & M64)
        else:
            kind, val = 'key', _hexid(raw_k, 'bad_request')
            if not val:
                raise fl.FeatureError('bad_request')
            tid = fl.hexid(val)
        if tid in owner_seen:
            raise fl.FeatureError('bad_request')
        owner_seen.add(tid)
        owners.append({'kind': kind, 'val': val, 'owner': _owner_val(x['owner'])})
    if owners and not exp:
        raise fl.FeatureError('experimental_only')
    names_raw = choice.get('names')
    names_raw = [] if names_raw is None else names_raw
    if not isinstance(names_raw, list):
        raise fl.FeatureError('bad_request')
    names, name_seen = [], set()
    for x in names_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'name'} or not isinstance(x['name'], list) or len(x['name']) != 2:
            raise fl.FeatureError('bad_request')
        raw_k = x['key']
        if isinstance(raw_k, str) and _GUID.fullmatch(raw_k):
            kind, val = 'guid', int(_GUID.fullmatch(raw_k).group(1), 16)
            tid = 'guid:%016x' % (val & M64)
        else:
            kind, val = 'key', _hexid(raw_k, 'bad_request')
            tid = fl.hexid(val)
        if not val or tid in name_seen:
            raise fl.FeatureError('bad_request')
        name_seen.add(tid)
        words = [_hexid(w, 'bad_request') if w not in (0, '00000000') else 0 for w in x['name']]
        if any(w and w not in vn.BY_HASH for w in words):
            raise fl.FeatureError('bad_request')
        names.append({'kind': kind, 'val': val, 'words': words})
    if names and not exp:
        raise fl.FeatureError('experimental_only')
    specs_raw = choice.get('specs')
    specs_raw = [] if specs_raw is None else specs_raw
    if not isinstance(specs_raw, list):
        raise fl.FeatureError('bad_request')
    specs = []
    for x in specs_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'police'} or not isinstance(x['police'], bool):
            raise fl.FeatureError('bad_request')
        key = _hexid(x['key'], 'bad_request')
        if not key or any(e['key'] == key for e in specs):
            raise fl.FeatureError('bad_request')
        specs.append({'key': key, 'police': x['police']})
    adds = choice.get('add')
    props = choice.get('properties')
    adds = [] if adds is None else adds
    props = {} if props is None else props
    if not isinstance(adds, list) or not isinstance(props, dict) or set(props) - {'give', 'ledger'}:
        raise fl.FeatureError('bad_request')
    give = props.get('give')
    give = [] if give is None else give
    ledger = props.get('ledger', True)
    if not isinstance(give, list) or not isinstance(ledger, bool):
        raise fl.FeatureError('bad_request')
    gives = []
    for x in give:
        pid = _hexid(x, 'bad_request')
        if pid not in PROPERTIES:
            raise fl.FeatureError('unknown_property')
        if PROPERTIES[pid]['kind'] in EXPERIMENTAL_KINDS and not exp:
            raise fl.FeatureError('experimental_only')
        if pid not in gives:
            gives.append(pid)
    out = []
    for a in adds:
        if not isinstance(a, dict):
            raise fl.FeatureError('bad_request')
        if set(a) & UPGRADE_KEYS_ADD:
            raise fl.FeatureError('not_supported_yet')
        if 'model' not in a or set(a) - {'model', 'spot', 'record', 'edition', 'trunk', 'plate', 'police', 'variant', 'standout', 'mods', 'siren', 'owner', 'slotModel', 'policeSpec', 'armed'}:
            raise fl.FeatureError('bad_request')
        mh = _hexid(a['model'], 'bad_request')
        if mh not in MODELS:
            raise fl.FeatureError('unknown_model')
        if mh in HELD_BACK:
            raise fl.FeatureError('model_held_back')
        edition = a.get('edition', False)
        record = a.get('record', 'auto')
        spot = a.get('spot')
        trunk = a.get('trunk')
        plate = plate_bytes(a['plate']) if a.get('plate') is not None else None
        if not isinstance(edition, bool) or record not in ('auto', 'donor', 'none') or not (spot is None or isinstance(spot, str)):
            raise fl.FeatureError('bad_request')
        if trunk is not None and (isinstance(trunk, bool) or not isinstance(trunk, int)):
            raise fl.FeatureError('bad_request')
        police = a.get('police', False)
        if not isinstance(police, bool):
            raise fl.FeatureError('bad_request')
        aowner = _owner_val(a.get('owner'))
        if aowner:
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition:
                raise fl.FeatureError('bad_request')
        variant = _variant_of(a, mh, police, exp)
        if police:
            if edition or record == 'none':
                raise fl.FeatureError('bad_request')
            if variant is None and _police_build(mh) is None:
                raise fl.FeatureError('no_police_build')
        if edition:
            if mh not in EDITIONS:
                raise fl.FeatureError('no_edition_car')
            if spot is not None:
                raise fl.FeatureError('bad_spot')
            own = EDITIONS[mh]['trunk']
        else:
            own = MODELS[mh]['trunk'] or None
        if trunk is not None and trunk != own:
            raise fl.FeatureError('not_supported_yet')
        if not edition and MODELS[mh]['tag'] == 'garage_unseen' and mh not in SPECIAL_VEHICLES and not exp and not police \
                and not a.get('policeSpec'):
            raise fl.FeatureError('model_not_garageable')
        if spot is not None:
            m = _SPOT.fullmatch(spot)
            if not m:
                raise fl.FeatureError('bad_spot')
            spot = (int(m.group(1), 16), bool(m.group(2)), None if m.group(3) is None else int(m.group(3)))
            if spot[1] and not exp:
                raise fl.FeatureError('experimental_only')
        araw, acfg = a.get('mods'), None
        if isinstance(araw, dict) and DRIVE_SLOT in araw:          # an added car starts on its own drivetrain
            araw = {k: x for k, x in araw.items() if k != DRIVE_SLOT}
        if isinstance(araw, dict) and gmods.CONFIG_KEY in araw:
            araw = dict(araw)
            acfg = araw.pop(gmods.CONFIG_KEY)
            if not isinstance(acfg, str) or not re.fullmatch(r'[0-9a-f]{8}', acfg) or gmods.config_words(mh, acfg) is None:
                raise fl.FeatureError('mod_unknown_config')
        amods = _mod_set(araw) if araw else []
        if amods or acfg:
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition or record == 'none':
                raise fl.FeatureError('bad_request')
            _check_mods(mh, amods)
        asiren = _siren_spec(a['siren']) if a.get('siren') is not None else None
        if asiren:
            if not exp:
                raise fl.FeatureError('experimental_only')
            if not police or edition or record == 'none' or 'standout' in a:
                raise fl.FeatureError('bad_request')
        pick = {'model': mh, 'edition': edition, 'record': record, 'spot': spot, 'plate': plate, 'police': police,
                'variant': variant, 'mods': amods, 'siren': asiren, 'owner': aowner, **({'config': acfg} if acfg else {})}
        pspec = a.get('policeSpec', False)
        if not isinstance(pspec, bool):
            raise fl.FeatureError('bad_request')
        if pspec:
            if mh not in POLICE_SPEC:
                raise fl.FeatureError('no_police_spec')
            if edition or record == 'none' or 'standout' in a or a.get('slotModel') is not None:
                raise fl.FeatureError('bad_request')
            if mh not in POLICE_SPEC_PS5 and not exp:
                raise fl.FeatureError('experimental_only')
            pick['police_spec'] = True
        if a.get('slotModel') is not None:
            slot_mh = _hexid(a['slotModel'], 'bad_slot_model')
            if not exp:
                raise fl.FeatureError('experimental_only')
            if record == 'none':
                raise fl.FeatureError('bad_request')
            if 'standout' in a and standout.recipe(mh, _hexid(a['standout'], 'bad_request')) is None:
                raise fl.FeatureError('unknown_standout')
            if slot_mh not in SLOT_CARS or mh not in CALLABLE or edition or police or variant is not None \
                    or ('standout' in a and not standout.called(mh, _hexid(a['standout'], 'bad_request'))):
                raise fl.FeatureError('bad_slot_model')
            pick.update(record='donor', slot_model=slot_mh)
        elif 'standout' in a and standout.called(mh, _hexid(a['standout'], 'bad_request')):
            raise fl.FeatureError('standout_call_only')
        armed = a.get('armed', False)
        if not isinstance(armed, bool) or (armed and a.get('slotModel') is None) or (armed and 'standout' in a):
            raise fl.FeatureError('bad_request')
        if armed:
            if mh not in garm.ARMED:
                raise fl.FeatureError('no_armed_build')
            if a.get('mods') or pspec:
                raise fl.FeatureError('bad_request')
            pick['armed'] = True
        if 'standout' in a:
            if not exp:
                raise fl.FeatureError('experimental_only')
            if edition or police or variant is not None or record == 'none' or trunk is not None:
                raise fl.FeatureError('bad_request')
            if spot is None or spot[2] is None:
                raise fl.FeatureError('bad_spot', 'a standout needs a spot named as "<property>:<n>"')
            if spot[1]:
                raise fl.FeatureError('bad_spot', _standout_spot_why(spot[0], ambient=True))
            preset = _hexid(a['standout'], 'bad_request')
            recipe = standout.recipe(mh, preset)
            if recipe is None:
                raise fl.FeatureError('unknown_standout')
            pick.update(standout=_standout_build(mh, preset, recipe), record='donor')
            if plate is None and (mh, preset) in standout.PLATES:
                pick['plate'] = plate_bytes(standout.PLATES[mh, preset])
        out.append(pick)
    remove_raw = choice.get('remove')
    remove_raw = [] if remove_raw is None else remove_raw
    replace_raw = choice.get('replace')
    replace_raw = [] if replace_raw is None else replace_raw
    if not isinstance(remove_raw, list) or not isinstance(replace_raw, list):
        raise fl.FeatureError('bad_request')
    remove, replace, tids = [], [], set()
    for x in remove_raw:
        kind, val = _remove_ident(x)
        tid = _target_id(kind, val)
        if tid in tids:
            continue
        tids.add(tid)
        remove.append({'tid': tid, 'kind': kind, 'val': val})
    for x in replace_raw:
        if not isinstance(x, dict) or 'key' not in x or 'model' not in x or set(x) - {'key', 'model', 'record', 'plate', 'police', 'variant', 'standout'}:
            raise fl.FeatureError('bad_request')
        kind, val = _remove_ident(x['key'])
        tid = _target_id(kind, val)
        if tid in tids:
            raise fl.FeatureError('bad_request')
        tids.add(tid)
        mh = _hexid(x['model'], 'bad_request')
        if mh not in MODELS:
            raise fl.FeatureError('unknown_model')
        if mh in HELD_BACK:
            raise fl.FeatureError('model_held_back')
        plate = plate_bytes(x['plate']) if x.get('plate') is not None else None
        if 'standout' in x:
            if set(x) - {'key', 'model', 'plate', 'standout'}:
                raise fl.FeatureError('bad_request')
            if not exp:
                raise fl.FeatureError('experimental_only')
            preset = _hexid(x['standout'], 'bad_request')
            recipe = standout.recipe(mh, preset)
            if recipe is None:
                raise fl.FeatureError('unknown_standout')
            if standout.called(mh, preset):
                raise fl.FeatureError('standout_call_only')
            build = _standout_build(mh, preset, recipe)
            if plate is None and (mh, preset) in standout.PLATES:
                plate = plate_bytes(standout.PLATES[mh, preset])
            replace.append({'tid': tid, 'target': {'kind': kind, 'val': val}, 'model': mh, 'record': 'donor',
                            'plate': plate, 'police': False, 'variant': None, 'standout': build})
            continue
        rec = x.get('record', 'auto')
        police = x.get('police', False)
        if rec not in ('auto', 'donor', 'none') or not isinstance(police, bool) or (police and rec == 'none'):
            raise fl.FeatureError('bad_request')
        variant = _variant_of(x, mh, police, exp)
        if police and variant is None and _police_build(mh) is None:
            raise fl.FeatureError('no_police_build')
        if MODELS[mh]['tag'] == 'garage_unseen' and mh not in SPECIAL_VEHICLES and not exp and not police:
            raise fl.FeatureError('model_not_garageable')
        replace.append({'tid': tid, 'target': {'kind': kind, 'val': val}, 'model': mh, 'record': rec, 'plate': plate,
                        'police': police, 'variant': variant})
    shared_raw = choice.get('shared')
    shared_raw = [] if shared_raw is None else shared_raw
    if not isinstance(shared_raw, list) or len(shared_raw) > MAX_VEHICLES:
        raise fl.FeatureError('bad_request')
    if shared_raw:
        if not exp:
            raise fl.FeatureError('experimental_only')
        import vehicleshare
        for x in shared_raw:
            sh = vehicleshare.prepare(x)
            kind, val = sh['target']
            if kind == 'replace':
                rk, rv = _remove_ident(val)
                tid = _target_id(rk, rv)
                if tid in tids:
                    raise fl.FeatureError('bad_request')
                tids.add(tid)
                replace.append({'tid': tid, 'target': {'kind': rk, 'val': rv}, 'model': sh['model'], 'record': 'shared',
                                'plate': sh['plate'], 'shared': sh})
                continue
            spot = None
            if kind == 'spot':
                m = _SPOT.fullmatch(val)
                if not m:
                    raise fl.FeatureError('bad_spot')
                spot = (int(m.group(1), 16), bool(m.group(2)), None if m.group(3) is None else int(m.group(3)))
            out.append({'model': sh['model'], 'edition': False, 'record': 'auto', 'spot': spot, 'plate': sh['plate'],
                        'police': False, 'variant': None, 'mods': [], 'siren': None, 'owner': 0, 'shared': sh})
    moves_raw = choice.get('moves')
    moves_raw = [] if moves_raw is None else moves_raw
    if not isinstance(moves_raw, list):
        raise fl.FeatureError('bad_request')
    moves, move_seen = [], set()
    for x in moves_raw:
        if not isinstance(x, dict) or set(x) != {'key', 'to'} or not isinstance(x['to'], str):
            raise fl.FeatureError('bad_request')
        raw_k = x['key']
        if isinstance(raw_k, str) and _GUID.fullmatch(raw_k):
            kind, val = 'guid', int(_GUID.fullmatch(raw_k).group(1), 16)
            tid = 'guid:%016x' % (val & M64)
        else:
            kind, val = 'key', _hexid(raw_k, 'bad_request')
            tid = fl.hexid(val)
        if not val or tid in move_seen:
            raise fl.FeatureError('bad_request')
        move_seen.add(tid)
        m = _SPOT.fullmatch(x['to'])
        if not m or m.group(3) is None:
            raise fl.FeatureError('bad_spot')
        moves.append({'kind': kind, 'val': val, 'to': (int(m.group(1), 16), bool(m.group(2)), int(m.group(3)))})
    if moves and not exp:
        raise fl.FeatureError('experimental_only')
    return {'add': out, 'give': gives, 'ledger': ledger, 'experimental': exp, 'autosave': autosave, 'plates': edits,
            'upgrades': upgrades, 'remove': remove, 'replace': replace, 'untag': untag, 'untrack': untrack, 'tracker': tracker,
            'mods': mods, 'mmSwaps': swaps, 'sirens': sirens, 'owners': owners, 'names': names, 'moves': moves, 'specs': specs,
            'drives': drives}


def _variant_of(a, mh, police, exp):
    if 'variant' not in a:
        return None
    vh = _hexid(a['variant'], 'bad_request')
    if not vh or police is not True:
        raise fl.FeatureError('bad_request')
    if _police_build(mh, vh) is None:
        raise fl.FeatureError('no_police_variant')
    if gpv.BY_KEY[vh].get('experimental') and not exp:
        raise fl.FeatureError('experimental_only')
    return vh


class _Guids:

    def __init__(self, used, hi):
        self.hi = hi
        self.lows = sorted({g & M32 for g in used if g >> 32 == hi})
        self.taken = set(self.lows)
        self.next = (self.lows[-1] if self.lows else 0) + GUID_GAP

    def block(self, n):
        lo = self.next
        if lo + n - 1 > M32 or any(x in self.taken for x in range(lo, lo + n)):
            lo = None
            edges = [-1] + sorted(self.taken) + [M32 + 1]
            for a, b in zip(edges, edges[1:]):
                if b - a - 1 >= n + 2 * GUID_GAP:
                    lo = a + 1 + GUID_GAP
                    break
            if lo is None:
                raise fl.FeatureError('guid_overflow')
        for x in range(lo, lo + n):
            self.taken.add(x)
        self.next = lo + n
        return [_s64((self.hi << 32) | x) for x in range(lo, lo + n)]


def _fresh32(seed, taken):
    k = 0
    while True:
        x = J('%s:%d' % (seed, k))
        if x not in taken and x not in (0, M32):
            taken.add(x)
            return x
        k += 1


def _vehicle_child_rows(mh, police=False, variant=None):
    if variant is not None:
        tslot = J('slotid_vmod_%s_base_tracker' % MODELS[mh]['name'])
        return [r for r in _vehicle_child_rows(mh, True) if r[0] not in gpv.TRACKER_ITEMS and r[1] != tslot]
    if police and gp.mod_rows(mh):
        return list(gp.mod_rows(mh))
    m = MODELS[mh]
    rows = []
    if m['class'] not in NO_REG_CLASSES and m['gameClass'] != 'VC_CYCLE':
        if ADD_REGISTRATION_ROW:
            rows.append((REGISTRATION_ITEM, S_REGISTRATION, True))
        if m['class'] in WEAR_CLASSES and m['name']:
            for kind, item in WEAR_ROWS:
                rows.append((item, J('slotid_vmod_%s_base_wear_%s' % (m['name'], kind)), False))
    trunk = m['trunk'] or None
    if trunk:
        rows.append((TRUNK_ITEM[trunk], S_TRUNK, False))
    return rows


def _written_child_rows(mh, police=False, variant=None):
    return [r for r in _vehicle_child_rows(mh, police, variant) if WRITE_TRACKERS or r[0] not in TRACKER_ITEMS]


def _donor(mh, edition):
    return _tracker_free(_donor_source(mh, edition))


def _armed_or_donor(mh, a):
    if a.get('armed'):
        return _tracker_free(garm.ARMED[mh])
    return _donor(mh, a.get('edition', False))


def _donor_source(mh, edition):
    if edition:
        return EDITIONS[mh]['donor']
    if mh in SPECIAL_VEHICLES:
        return gd.DONORS.get(mh) or gs.STOCK.get(mh) or gvar.GAME_STOCK.get(mh)
    stock = gs.STOCK.get(mh)
    donor = gd.DONORS.get(mh)
    if stock is not None and stock['source'] == 'native':
        return stock
    if donor is not None and not donor['upgrades']:
        return donor
    if stock is not None:
        return stock
    return donor if donor is not None else gvar.GAME_STOCK.get(mh)


def _gamebuild_gated(mh, d):
    return bool(d) and d.get('source') == 'gamedata' and mh not in SPECIAL_VEHICLES


_TRACKER_FREE = {}


def _tracker_free(d):
    if d is None or WRITE_TRACKERS:
        return d
    hit = _TRACKER_FREE.get(id(d))
    if hit is not None and hit[0] is d:
        return hit[1]
    if d.get('kind') == 'stock':
        b = bytes.fromhex(d['parts_hex'])
        words = struct.unpack('<%dI' % (len(b) // 4), b)
        keep = [w for w in words if w not in TRACKER_WORDS]
        out = d if len(keep) == len(words) else dict(d, parts_hex=struct.pack('<%dI' % len(keep), *keep).hex(),
                                                      words=len(keep), bytes=d['bytes'] - 4 * (len(words) - len(keep)))
    else:
        raw = bytes.fromhex(d['hex'])
        new, crc = record_drop_words(raw, TRACKER_WORDS)
        out = d if new == raw else dict(d, hex=new.hex(), crc=crc, words=len(record_words(new)), bytes=len(new))
    _TRACKER_FREE[id(d)] = (d, out)
    return out


def _police_build(mh, variant=None):
    v = gpv.BY_KEY.get(variant) if variant is not None else None
    if variant is not None and (v is None or v['model'] != mh):
        return None
    parts = v['parts'] if v else gp.police_parts(mh)
    m = MODELS.get(mh)
    if not parts or not m or not m['name']:
        return None
    src = gs.STOCK.get(mh) or gd.DONORS.get(mh) or gvar.GAME_STOCK.get(mh)
    spec = J(m['name'] + '_base_spec')
    pol_spec = J(m['name'] + '_police_spec')
    if src is None or src['spec'] & M32 not in (spec, pol_spec):
        return None
    if src['spec'] & M32 == pol_spec and m['item'] != J('vehiclespec_%s_base_spec_item' % m['name']):
        return None
    words = [p for p in parts if p not in (VARIANT_OMITTED if v else {0x41c9fac3, ADVANCED_TRACKER} if WRITE_TRACKERS else OMITTED_PARTS)]
    if v and v.get('list'):
        spec = pol_spec
    return {'kind': 'stock', 'model': mh, 'spec': spec, 'config': 0, 'preset': 0, 'source': 'police_variant' if v else 'police',
            'words': len(words), 'bytes': 42 + 4 * len(words) + 12 + PLATE_LEN + 12, 'upgrades': (),
            'note': ('police look: the game\'s %s on the normal car (%s)' % (
                v['label'], 'someasshole\'s data' if v['preset'] is not None else 'the game\'s vehicle data')) if v else
            'police look: a patrol car\'s parts on the normal car (%s)' % (
                'street donor' if src['spec'] & M32 == pol_spec else 'Neon Tide'),
            'parts_hex': struct.pack('<%dI' % len(words), *words).hex()}


def _police_variant(row, recs, rec_by_id):
    key = row['cols'][V_KEY] & M32
    hits = rec_by_id.get(key, []) if key else []
    if len(hits) != 1:
        return None
    raw = _record_raw(recs[hits[0]])
    mh = _record_model(raw)
    if mh is None or not gpv.of_model(mh) or MODELS.get(mh, {}).get('item') != row['item']:
        return None
    return gpv.named(mh, record_words(raw) or ())


def police_models():
    return [mh for mh in MODELS if _police_build(mh) is not None]


POLICE_GROUPS = ('police', 'sheriff_highway', 'slicktop', 'police_spec', 'fire_ems', 'other')
SHERIFF_HIGHWAY = frozenset()
POLICE_LOOK_PS5 = frozenset({0x1044926f, 0x36f2d2cf, 0x57a536c6})


def _police_group(kind, slicktop, key=None):
    if kind in ('ambulance', 'fire'):
        return 'fire_ems'
    if kind != 'police':
        return 'other'
    if slicktop or (key is not None and gpv.BY_KEY.get(key, {}).get('unmarked')):
        return 'slicktop'
    return 'sheriff_highway' if key in SHERIFF_HIGHWAY else 'police'


def _closest_config(mh):
    have = set(gp.police_parts(mh) or ())
    best = (None, 0.0)
    for v in gpv.of_model(mh):
        p = set(v['parts'])
        share = len(have & p) / max(1, len(have | p))
        if share > best[1]:
            best = (v['config'], round(share, 3))
    return best


def _kit_state(mh, words):
    w = list(words or ())
    hx = lambda x: fl.hexid(x) if x is not None else None
    return {'livery': hx(next((x for x in w if x in _livery_words(mh)), None)),
            'lights': hx(next((x for x in w if x in gpk.ALL_LIGHTS), None)),
            'sound': hx(next((x for x in w if x in gpk.SIREN_SOUNDS), None))}


def police_looks():
    out = []
    bars = {gp._joaat(n): n for v in gpv.VARIANTS for n in v['roof_bar']}
    for mh in police_models():
        cfg, share = _closest_config(mh)
        roof = [bars[p] for p in gp.police_parts(mh) if p in bars]
        out.append({'id': fl.hexid(mh), 'model': fl.hexid(mh), 'variant': None, 'label': 'Police %s' % model_label(mh),
                    'modelLabel': model_label(mh), 'modelName': MODELS[mh]['name'], 'config': cfg, 'configExact': False,
                    'configShare': share, 'kind': 'police', 'group': _police_group('police', not roof),
                    'slicktop': not roof, 'roofBar': roof, 'tested': mh in POLICE_LOOK_PS5, 'experimental': False, 'standout': False,
                    'unmarked': False, 'policeSpec': False, 'kit': _kit_state(mh, gp.police_parts(mh))})
    for v in gpv.VARIANTS:
        mh = v['model']
        if mh in HELD_BACK or _police_build(mh, v['key']) is None:
            continue
        out.append({'id': fl.hexid(v['key']), 'model': fl.hexid(mh), 'variant': fl.hexid(v['key']), 'label': v['label'],
                    'modelLabel': model_label(mh), 'modelName': v['model_name'], 'config': v['config'], 'configExact': True,
                    'configShare': 1.0, 'kind': v['kind'], 'group': _police_group(v['kind'], v['slicktop'], v['key']),
                    'slicktop': v['slicktop'], 'roofBar': list(v['roof_bar']), 'tested': v['ps5'] is not None,
                    'experimental': bool(v.get('experimental')), 'standout': v['preset'] is not None,
                    'unmarked': bool(v.get('unmarked')), 'policeSpec': False, 'kit': _kit_state(mh, v['parts']),
                    'model3d': fl.hexid(J(v['list'])) if v.get('list') else None})
    for mh in POLICE_SPEC:
        d = _donor(mh, False) if mh not in HELD_BACK and mh in MODELS else None
        if d is None:
            continue
        out.append({'id': 'spec:' + fl.hexid(mh), 'model': fl.hexid(mh), 'variant': None, 'label': '%s (police spec)' % model_label(mh),
                    'modelLabel': model_label(mh), 'modelName': MODELS[mh]['name'], 'config': d.get('configNumber'),
                    'configExact': False, 'configShare': 0.0, 'kind': 'police', 'group': 'police_spec', 'slicktop': True,
                    'roofBar': [], 'tested': mh in POLICE_SPEC_PS5, 'experimental': mh not in POLICE_SPEC_PS5,
                    'standout': False, 'unmarked': True, 'policeSpec': True})
    return out


def _is_police_look(row, recs, rec_by_id):
    key = row['cols'][V_KEY] & M32
    hits = rec_by_id.get(key, []) if key else []
    if len(hits) != 1:
        return False
    raw = _record_raw(recs[hits[0]])
    mh = _record_model(raw)
    if mh is None or not gp.police_parts(mh) or MODELS.get(mh, {}).get('item') != row['item']:
        return False
    words = set(record_words(raw) or ())
    return all(p in words for p in gp.POLICE_MARKERS)


def _record_mode(a):
    if a.get('police') or a.get('standout') or a.get('shared'):
        return 'donor'
    d = _donor(a['model'], a['edition'])
    if a['record'] == 'donor':
        if d is None:
            raise fl.FeatureError('no_donor')
        return 'donor'
    if a['record'] == 'none':
        return 'none'
    if a['edition']:
        return 'none'
    if MODELS[a['model']]['tag'] == 'garage_seen':
        return 'donor' if d is not None else 'none'
    return 'donor' if d is not None and (d.get('source') == 'native' or not d['upgrades']) else 'none'


def _plan(req, v, ctx):
    owned = v['owned']
    gives = [pid for pid in req['give'] if pid not in owned]
    adds = []
    have_slots = {r['slot'] for r in v['vehicles'] if v['by_guid'].get(r['parent_guid']) is v['exclusive']}
    taken = _taken(v)
    extra_gives = []
    for a in req['add']:
        if not a['edition']:
            continue
        e = EDITIONS[a['model']]
        if e['slot'] in have_slots:
            continue
        if a['model'] in EDITION_EXPERIMENTAL and not req['experimental']:
            raise fl.FeatureError('edition_not_delivered')
        mode = _record_mode(a)
        if a['plate'] is not None and mode != 'donor':
            raise fl.FeatureError('bad_request')
        gpid = e['garage']
        if (gpid, False, 0) in taken or (gpid, True, 0) in taken:
            raise fl.FeatureError('spot_taken')
        if mode == 'donor' and gpid not in owned and gpid not in gives and gpid not in extra_gives:
            extra_gives.append(gpid)
        have_slots.add(e['slot'])
        taken |= {(gpid, False, 0), (gpid, True, 0)}
        adds.append(dict(a, mode=mode, kind='edition'))
    gives += extra_gives
    garages = _garages(v, gives)
    look_recs = list(ctx['records'].values())
    look_ids = {r[K_REC_ID] & M32: [i] for i, r in enumerate(look_recs) if isinstance(r, dict) and isinstance(r.get(K_REC_ID), int)}

    def same_car(r, a):
        if r['item'] != MODELS[a['model']]['item']:
            return False
        pv = _police_variant(r, look_recs, look_ids)
        if a.get('variant') is not None:
            return pv is not None and pv['key'] == a['variant']
        return pv is None and _is_police_look(r, look_recs, look_ids) == bool(a.get('police'))
    for a in req['add']:
        if a['edition']:
            continue
        mode = _record_mode(a)
        if a['plate'] is not None and mode != 'donor':
            raise fl.FeatureError('bad_request')
        sh = a.get('shared')
        if sh and MODELS[a['model']]['tag'] == 'edition':
            import vehicleshare
            if not vehicleshare.has_edition(v, MODELS[a['model']]['edition']):
                raise fl.FeatureError('share_edition_missing')
        spot = a['spot']
        if spot is None:
            if not sh and not a.get('slot_model') and any(same_car(r, a) for r in v['vehicles']):
                continue
            pick = None
            prio = {'garage': 0, 'unavailable': 0, 'safehouse': 1, 'story': 1, 'edition': 2}
            for g in sorted(garages, key=lambda g: (g['ambient'], prio.get(g['kind'], 3))):
                if g['ambient'] and not req['experimental']:
                    continue
                for k in SPOT_ORDER[(g['capacity'], g['ambient'])]:
                    if (g['pid'], g['ambient'], k) not in taken:
                        pick = (g, k)
                        break
                if pick:
                    break
            if pick is None:
                if any((g['pid'], True, k) not in taken for g in garages if g['ambient']
                       for k in SPOT_ORDER[(g['capacity'], True)]):
                    raise fl.FeatureError('parking_only')
                raise fl.FeatureError('no_free_spot')
        else:
            pid, ambient, k = spot
            if pid not in PROPERTIES:
                raise fl.FeatureError('bad_spot')
            if PROPERTIES[pid]['kind'] == 'impound':
                raise fl.FeatureError('bad_spot')
            if pid not in owned and pid not in gives:
                raise fl.FeatureError('not_owned')
            if pid in owned and not owned[pid]['shape_ok']:
                raise fl.FeatureError('garage_layout')
            gs = [g for g in garages if g['pid'] == pid and g['ambient'] == ambient]
            if not gs:
                raise fl.FeatureError('bad_spot')
            g = gs[0]
            if a.get('standout') and (g['kind'] != 'garage' or g['row'] is None):
                raise fl.FeatureError('bad_spot', _standout_spot_why(pid, given=g['kind'] == 'garage'))
            if k is None:
                if not sh and not a.get('slot_model') and g['row'] is not None and any(r['parent_guid'] == g['row']['guid'] and same_car(r, a)
                                                for r in v['vehicles']):
                    continue
                k = next((x for x in SPOT_ORDER[(g['capacity'], ambient)] if (pid, ambient, x) not in taken), None)
                if k is None:
                    raise fl.FeatureError('spot_taken')
            if k >= g['capacity']:
                raise fl.FeatureError('bad_spot')
            if (pid, ambient, k) in taken:
                here = [r for r in v['vehicles'] if g['row'] is not None and r['parent_guid'] == g['row']['guid'] and r['slot'] == SPOT[k]]
                if sh:
                    if here and _same_shared(v, ctx, here[0], sh):
                        continue
                    raise fl.FeatureError('spot_taken')
                if here and a.get('slot_model'):
                    entry = ctx['records'].get(here[0]['cols'][V_KEY] & M32)
                    so = a.get('standout')
                    if here[0]['item'] == MODELS[a['slot_model']]['item'] and entry and \
                            _record_model(_record_raw(entry)) == a['model'] and (
                                so is None or (here[0]['cols'][V_PRESET] & M32 == so['preset']
                                               and tuple(record_words(_record_raw(entry)) or ()) == tuple(so['parts']))):
                        continue
                    raise fl.FeatureError('spot_taken')
                if here and here[0]['item'] == MODELS[a['model']]['item']:
                    so = a.get('standout')
                    if so is None:
                        if same_car(here[0], a):
                            continue
                        raise fl.FeatureError('spot_taken')
                    cols = here[0]['cols']
                    entry = ctx['records'].get(cols[V_KEY] & M32)
                    raw = _record_raw(entry) if entry else None
                    if (cols[V_PRESET] & M32 == so['preset'] and raw
                            and tuple(record_words(raw) or ()) == tuple(so['parts'])
                            and struct.unpack_from('<II', raw, 16) == (so['spec'], so['model'])):
                        continue
                raise fl.FeatureError('spot_taken')
            pick = (g, k)
        m_ed = MODELS[a['model']]['edition'] if MODELS[a['model']]['tag'] == 'edition' else ''
        if m_ed and not sh and not req['experimental'] and not _has_edition(v, m_ed):
            raise fl.FeatureError('edition_not_owned', m_ed)
        if mode == 'donor' and not req['experimental'] and not a.get('police') and not a.get('standout') and not sh and \
                _gamebuild_gated(a['model'], _donor(a['model'], False)):
            raise fl.FeatureError('experimental_only')
        if mode == 'none' and not req['experimental']:
            raise fl.FeatureError('no_record_asked' if a['record'] == 'none' and _donor(a['model'], False) is not None
                                  else 'no_parts_record')
        g, k = pick
        taken.add((g['pid'], g['ambient'], k))
        adds.append(dict(a, mode=mode, kind='garage', garage=g, k=k))
    return gives, adds


def _plan_plates(req, s, v):
    if not req['plates']:
        return []
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    cars = _plates(v, recs)
    plan = []
    for e in req['plates']:
        hits = [(g, c) for g, c in cars.items() if c['key'] == fl.hexid(e['key'])]
        if not hits:
            raise fl.FeatureError('stale_item')
        g, car = hits[0]
        if len(hits) != 1 or car['why'] not in PLATE_EDIT:
            raise fl.FeatureError('read_only')
        if car['old'] == e['new']:
            continue
        if (car['plate'] or '') != e['from']:
            raise fl.FeatureError('stale_item')
        r = v['by_guid'][g]
        plan.append({'guid': g, 'key': e['key'], 'index': car['index'], 'offset': car['offset'], 'old': car['old'],
                     'new': e['new'], 'from': car['plate'], 'to': e['to'], 'place': _place_label(v, r)})
    return plan


def _plan_upgrades(req, s, v):
    if not req['upgrades']:
        return []
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    cars = _plates(v, recs)
    ups = _upgrades(v, recs, cars)
    plan = []
    for e in req['upgrades']:
        hk = fl.hexid(e['key'])
        hits = [(g, u) for g, u in ups.items() if u['key'] == hk]
        if not hits:
            raise fl.FeatureError('stale_item')
        g, up = hits[0]
        if len(hits) != 1 or up['why']:
            raise fl.FeatureError('read_only')
        add, rows_spec, words = [], [], []
        for uid in e['add']:
            if uid in up['blocked']:
                raise fl.FeatureError('slot_in_use')
            if uid in up['installed']:
                continue
            slot_h, has_item, has_word = up['slots'][uid]
            spec = UPGRADES[uid]
            add.append(uid)
            if not has_item:
                rows_spec.append((spec['item'], slot_h))
            if not has_word:
                words.append(spec['word'])
        if not add:
            continue
        r = v['by_guid'][g]
        cont = v['by_guid'][v['by_guid'][r['parent_guid']]['parent_guid']]
        plan.append({'guid': g, 'key': e['key'], 'index': up['index'], 'model': up['model'],
                     'property': v['by_guid'][cont['parent_guid']]['item'], 'spot': SPOT_INDEX[r['slot']],
                     'add': add, 'rows_spec': rows_spec, 'words': words})
    return plan


def _record_numbers(s):
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    except (KeyError, ValueError, TypeError, money.SaveError):
        return {}
    out = {}
    for rec in recs if isinstance(recs, list) else ():
        raw = _record_raw(rec)
        if raw is not None and record_tlvs(raw) is not None:
            out[rec[K_REC_ID] & M32] = struct.unpack_from('<H', raw, 24)[0]
    return out


def _untag_state(v, nums):
    out = {}
    for r in v['vehicles']:
        if not r['cols'][V_BITS] & TAG_BIT:
            continue
        par = v['by_guid'].get(r['parent_guid'])
        key = r['cols'][V_KEY] & M32
        kids = v['kids'].get(r['guid'], [])
        if par is v['exclusive']:
            out[r['guid']] = 'edition'
        elif not key:
            out[r['guid']] = 'no_record'
        elif par is None or par['slot'] != S_GARAGE or r['slot'] not in SPOT_INDEX:
            out[r['guid']] = 'not_parked'
        elif any(k['slot'] == S_REGISTRATION for k in kids) or nums.get(key) == 0:
            out[r['guid']] = None
        else:
            out[r['guid']] = 'game'
    return out


def _plan_untag(req, s, v):
    if not req['untag']:
        return []
    state = _untag_state(v, _record_numbers(s))
    if req['untag'] == 'all':
        rows = [r for r in v['vehicles'] if state.get(r['guid'], 'x') is None]
    else:
        rows = []
        for key in req['untag']:
            hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == key]
            if not hits:
                raise fl.FeatureError('stale_item')
            if len(hits) != 1:
                raise fl.FeatureError('record_shared')
            r = hits[0]
            if r['guid'] not in state:
                continue
            if state[r['guid']] is not None:
                raise fl.FeatureError('read_only')
            if r not in rows:
                rows.append(r)
    return [(r, r['cols'][V_BITS], r['cols'][V_BITS] & ~TAG_BIT) for r in rows]


def _write_untag(t, v, plan):
    k = b'"%s":' % K_VEH.encode()
    for r, old, new in plan:
        vs = t.index(k, money._main(t, 0)) + len(k)
        cols = {kk: a for kk, a, _z in fl.members(t, vs)}
        if tuple(cols) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        t = fl.typed_set(t, cols[V_BITS], r['pos'], _tok(old), _tok(new))
    v2 = _view(t)
    want = {r['guid']: new for r, _old, new in plan}
    if len(v2['rows']) != len(v['rows']):
        raise fl.FeatureError('verify_failed')
    for a, b in zip(v['rows'], v2['rows']):
        if a['list'] != b['list'] or a['guid'] != b['guid'] or a['parent_guid'] != b['parent_guid'] or a['item'] != b['item'] \
                or a['slot'] != b['slot']:
            raise fl.FeatureError('verify_failed')
        if a['list'] == 2:
            exp = dict(a['cols'], **({V_BITS: want[a['guid']]} if a['guid'] in want else {}))
            if b['cols'] != exp:
                raise fl.FeatureError('verify_failed')
        elif (a['qty'], a['eq']) != (b['qty'], b['eq']):
            raise fl.FeatureError('verify_failed')
    if v2['items'] != v['items'] or v2['parents'] != v['parents']:
        raise fl.FeatureError('verify_failed')
    return t, v2


def _car_trackers(v, recs):
    by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    refs = Counter()
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    by_item = {m['item']: m for m in MODELS.values()}
    out = {}
    for r in v['vehicles']:
        key = r['cols'][V_KEY] & M32
        hits = by_id.get(key, []) if key else []
        raw = _record_raw(recs[hits[0]]) if len(hits) == 1 else None
        words = record_words(raw) if raw is not None else None
        rmodel = _record_model(raw) if raw is not None else None
        called = rmodel in CALLABLE
        tw = [w for w in words or () if w in TRACKER_WORDS or (called and w in CALLED_TRACKER_WORDS)]
        trows = [k for k in v['kids'].get(r['guid'], ()) if k['item'] in TRACKER_ITEMS]
        if not tw and not trows:
            continue
        kinds = {TRACKER_WORDS.get(w) or CALLED_TRACKER_WORDS[w] for w in tw} | {TRACKER_ITEMS[k['item']] for k in trows}
        m = by_item.get(r['item'])
        if called and m is not None and m['hash'] != rmodel and r['item'] in {MODELS[x]['item'] for x in SLOT_CARS}:
            m = MODELS[rmodel]
        par = v['by_guid'].get(r['parent_guid'])
        cont = v['by_guid'].get(par['parent_guid']) if par is not None and par['slot'] == S_GARAGE else None
        prop = v['by_guid'].get(cont['parent_guid']) if cont is not None else None
        if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound' or \
                prop is None and r['cols'][V_IMPOUND]:
            why = 'impound'
        elif prop is None or r['slot'] not in SPOT_INDEX:
            why = 'not_parked'
        elif not key:
            why = 'no_record'
        elif refs[key] != 1 or len(hits) != 1:
            why = 'shared'
        elif words is None or m is None or not m['name'] or _record_model(raw) != m['hash'] or len(trows) > 1 or \
                any(k['list'] != 1 or k['slot'] != J('slotid_vmod_%s_base_tracker' % m['name']) or v['kids'].get(k['guid'])
                    for k in trows):
            why = 'layout'
        elif cont['slot'] == S_AMBIENT:
            why = 'parking'
        else:
            why = None
        out[r['guid']] = {'key': fl.hexid(key) if key else None, 'index': hits[0] if len(hits) == 1 else None,
                          'kind': 'advanced' if 'advanced' in kinds else 'integrated' if 'integrated' in kinds else
                          'military' if 'military' in kinds else 'aircraft', 'words': tw, 'rows': trows, 'why': why}
    return out


def _plan_untrack(req, v, state):
    plan = []
    for key in req['untrack']:
        hits = [r for r in v['vehicles'] if r['cols'][V_KEY] & M32 == key]
        if not hits:
            raise fl.FeatureError('stale_item')
        if len(hits) != 1:
            raise fl.FeatureError('record_shared')
        st = state.get(hits[0]['guid'])
        if st is None:
            continue
        if st['why'] == 'parking' and not req.get('experimental'):
            raise fl.FeatureError('experimental_only')
        if st['why'] not in (None, 'parking'):
            raise fl.FeatureError('read_only')
        plan.append((hits[0], st))
    return plan


def _apply_untrack(b, req):
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    plan = _plan_untrack(req, v, _car_trackers(v, recs))
    if not plan:
        return b, []
    removed = [k for _r, st in plan for k in st['rows']]
    if removed:
        lay = _remove_layout(v, removed)
        t2 = _remove_inventory(t, v, lay)
        _verify_inventory(t2, v, _expected_after_remove(v, lay))
        s.set_text(SEC_INV, t2)
    drops = [{'index': st['index'], 'words': st['words']} for _r, st in plan if st['words']]
    want_words = {}
    if drops:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        vt2, edited = _write_record_edits(vt, old, [], [], drops)
        whole2 = fl.payload(vt2, SEC_VEH)
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        if whole2[K_RECORDS] != expect or set(edited) != {d['index'] for d in drops} or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
        for d in drops:
            want_words[d['index']] = [w for w in record_words(_record_raw(old[d['index']])) if w not in d['words']]
    out = s.build()
    s2 = fl.Save(out)
    v2 = _view(s2.text(SEC_INV))
    recs2 = fl.payload(s2.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    left = _car_trackers(v2, recs2)
    for r, st in plan:
        r2 = v2['by_guid'].get(r['guid'])
        gone = {k['guid'] for k in st['rows']}
        if r2 is None or {k: x for k, x in r2['cols'].items() if k != P} != {k: x for k, x in r['cols'].items() if k != P} or \
                r2['parent_guid'] != r['parent_guid'] or r['guid'] in left or \
                sorted((k['guid'], k['item'], k['slot']) for k in v2['kids'].get(r['guid'], ())) != \
                sorted((k['guid'], k['item'], k['slot']) for k in v['kids'].get(r['guid'], ()) if k['guid'] not in gone):
            raise fl.FeatureError('verify_failed')
        if st['index'] is not None and st['index'] in want_words:
            raw2 = _record_raw(recs2[st['index']])
            if raw2 is None or list(record_words(raw2)) != want_words[st['index']]:
                raise fl.FeatureError('verify_failed')
    log = []
    for r, st in plan:
        par = v['by_guid'][r['parent_guid']]
        cont = v['by_guid'][par['parent_guid']]
        mh = _record_model(_record_raw(recs[st['index']])) if st['index'] is not None else None
        if mh not in MODELS:
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
        log.append({'what': 'garage', 'step': 'untrack', 'model': fl.hexid(mh) if mh is not None else None, 'key': st['key'],
                    'label': 'Tracker removed: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                    property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                                    SPOT_INDEX[r['slot']] + 1),
                    'from': st['kind'] + ' tracker', 'to': 'removed', 'words': len(st['words']), 'rows': len(st['rows']),
                    'experimental': True})
    return out, log


def _main_row(guid, parent_guid, item, slot, qty=1, eq=False):
    return {'list': 1, 'guid': guid, 'parent_guid': parent_guid, G: guid, I: item & M32, S: slot & M32, Q: qty, F: eq}


def _vehicle_row(guid, parent_guid, item, slot, park, serial, key, bits, prop, preset, owner=0):
    return {'list': 2, 'guid': guid, 'parent_guid': parent_guid, G: guid, I: item & M32, S: slot & M32, Q: 1, F: False,
            V_IMPOUND: 0, V_PARK: _s32(park), V_SERIAL: _s32(serial), V_B3: 0, V_A5: 0, V_KEY: _s32(key), V_BITS: bits,
            V_OWNER: _s32(owner), V_PROP: _s32(prop), V_REPAIR: 0, V_PRESET: _s32(preset), V_X95: True, V_RADIO: 0}


def _build(v, ctx, gives, adds, upgrades=()):
    guids = _Guids(ctx['guids'], v['own_hi'])
    serial_taken = set(ctx['serials']) | set(ctx['tracked']) | {e['serial'] for e in EDITIONS.values()} | \
        {e['kit'] for e in EDITIONS.values()}
    key_taken = set(ctx['records']) | set(ctx['keys']) | set(ctx['tracked'])
    rows, records, objects = [], [], []
    garage_guid = {}
    for pid in gives:
        p = PROPERTIES[pid]
        size = 1 + max([c[2] for c in p['containers']] + [c[4] for c in p['containers'] if c[4] is not None] + [0])
        block = guids.block(size)
        parent = v['storage'] if p['storage'] == PROPERTY_STORAGE else v['impound']
        first = len(rows)
        rows.append(_main_row(block[0], parent['guid'], pid, S_PROPERTY))
        for cont, cslot, coff, gitem, goff in p['containers']:
            rows.append(_main_row(block[coff], block[0], cont, cslot))
            if gitem is not None:
                rows.append(_main_row(block[goff], block[coff], gitem, S_GARAGE))
                garage_guid[(pid, cslot == S_AMBIENT)] = block[goff]
        objects.append({'what': 'property', 'pid': pid, 'rows': rows[first:]})
    for a in adds:
        mh = a['model']
        first = len(rows)
        if a['kind'] == 'edition':
            e = EDITIONS[mh]
            block = guids.block(4)
            key = 0
            if a['mode'] == 'donor':
                key = _fresh32('sgarage/record/%08x/%d' % (mh, block[0] & M32), key_taken)
                d = _donor(mh, True)
                records.append((key, d, a['plate']))
            rows.append(_vehicle_row(block[0], v['exclusive']['guid'], MODELS[mh]['item'], e['slot'], SPOT[0], e['serial'], key,
                                     e['delivered_bits'] if key else 0, e['garage'], e['delivered_preset'] if key else 0))
            rows.append(_main_row(block[1], block[0], e['kit'], J('slotid_vmod_%s_base_kits' % e['model']), eq=True))
            rows.append(_main_row(block[2], block[0], e['registration'], S_REGISTRATION, eq=True))
            rows.append(_main_row(block[3], block[0], TRUNK_ITEM[e['trunk']], S_TRUNK, eq=True))
            objects.append({'what': 'edition_car', 'add': a, 'rows': rows[first:], 'key': key})
            continue
        g, k = a['garage'], a['k']
        so = a.get('standout')
        police = bool(a.get('police'))
        variant = a.get('variant')
        sh = a.get('shared')
        if sh:
            child_specs, rec_src = [], sh['build']
        else:
            child_specs = list(so['children']) if so else _vehicle_child_rows(mh, police, variant)
            rec_src = (so or (_police_build(mh, variant) if police else _armed_or_donor(mh, a))) if a['mode'] == 'donor' else None
        mod_rows = []
        if a.get('mods') or a.get('config'):
            if rec_src is None:
                raise fl.FeatureError('mod_no_record')
            rec_src, mod_rows = _mods_for_build(mh, rec_src, a.get('mods') or [], a.get('config'))
            touched = {J('slotid_vmod_%s_base_%s' % (MODELS[mh]['name'], sl)) for sl, _ in a.get('mods') or []}
            if a.get('config'):
                touched |= {J('slotid_vmod_%s_base_%s' % (MODELS[mh]['name'], sl)) for sl, _ in gmods.SLOTS}
            child_specs = [c for c in child_specs if c[1] not in touched]
        if a.get('siren'):
            if rec_src is None:
                raise fl.FeatureError('mod_no_record')
            rec_src = _siren_for_build(rec_src, a['siren'], mh)
        if a.get('police_spec'):
            if rec_src is None:
                raise fl.FeatureError('no_donor')
            rec_src = _with_spec(rec_src, POLICE_SPEC[mh])
        block = guids.block(1 + len(sh['rows']) if sh else 1 + len(child_specs) + len(mod_rows))
        gguid = g['row']['guid'] if g['row'] is not None else garage_guid[(g['pid'], g['ambient'])]
        serial = _fresh32('sgarage/serial/%08x/%d' % (mh, block[0] & M32), serial_taken)
        preset = rec_src.get('preset', 0) if rec_src else 0
        key = 0
        if a['mode'] == 'donor':
            key = _fresh32('sgarage/record/%08x/%d' % (mh, block[0] & M32), key_taken)
            records.append((key, rec_src, a['plate']))
        if sh:
            root = _vehicle_row(block[0], gguid, MODELS[mh]['item'], SPOT[k], SPOT[k], serial, key, PARKED_BITS, g['pid'], preset)
            root.update({V_B3: _s32(sh['n1']), V_A5: _s32(sh['n2'])})
            rows.append(root)
            for idx, (item, slot_h, eq, qty) in enumerate(sh['rows'], 1):
                rows.append(_main_row(block[idx], block[0], item, slot_h, qty=qty, eq=eq))
        else:
            inv_mh = a.get('slot_model') or mh
            rows.append(_vehicle_row(block[0], gguid, MODELS[inv_mh]['item'], SPOT[k], SPOT[k], serial, key,
                                     PARKED_BITS if key else 0, g['pid'], preset, owner=a.get('owner', 0)))
        for idx, (item, slot_h, eq) in enumerate(child_specs, 1):
            if item in TRACKER_ITEMS and not WRITE_TRACKERS:
                continue
            rows.append(_main_row(block[idx], block[0], item, slot_h, eq=eq))
        for idx, (item, slot_h, eq) in enumerate(mod_rows, 1 + len(child_specs)):
            rows.append(_main_row(block[idx], block[0], item, slot_h, eq=eq))
        objects.append({'what': 'vehicle', 'add': a, 'rows': rows[first:], 'key': key, 'spot': _spot_id(g['pid'], g['ambient'], k)})
    for u in upgrades:
        if not u['rows_spec']:
            continue
        block = guids.block(len(u['rows_spec']))
        for i, (item, slot_h) in enumerate(u['rows_spec']):
            rows.append(_main_row(block[i], u['guid'], item, slot_h))
    return rows, records, objects


def _write_inventory(t, v, rows):
    parents = list(v['parents'])
    index = {g: i for i, g in enumerate(parents)}
    new_parents, items = [], []
    n_main = sum(1 for r in v['rows'] if r['list'] == 1)
    n_veh = sum(1 for r in v['rows'] if r['list'] == 2)
    main, veh = [], []
    for r in rows:
        pg = r['parent_guid']
        if pg not in index:
            index[pg] = len(parents)
            parents.append(pg)
            new_parents.append(pg)
        r[P] = index[pg]
        if r['list'] == 1:
            items.append(((n_main + len(main)) << 4) | 1)
            main.append(r)
        else:
            items.append(((n_veh + len(veh)) << 4) | 2)
            veh.append(r)
    if new_parents:
        t = money._append(t, 0, money.K_PARENTS, b','.join(b'%d' % g for g in new_parents))
    t = money._append(t, 0, money.K_ITEMS, b','.join(b'%d' % x for x in items))
    if veh:
        k = b'"%s":' % K_VEH.encode()
        vs = t.index(k, money._main(t, 0)) + len(k)
        mem = fl.members(t, vs)
        if tuple(x[0] for x in mem) != VEH_COLUMNS:
            raise fl.FeatureError('garage_layout')
        for key, a, z in reversed(mem):
            toks = [_tok(r[key]) for r in veh]
            if t[a] == ord('['):
                t = t[:z - 1] + (b',' if z - a > 2 else b'') + b','.join(toks) + t[z - 1:]
            else:
                t = fl.typed_append(t, a, toks)
    if main:
        for key in reversed(MAIN_COLUMNS):
            t = money._append(t, 0, key, b','.join(_tok(r[key]) for r in main))
    return t, new_parents, items, main, veh


def _record_footer(recs):
    for rec in reversed(recs):
        raw = _record_raw(rec)
        if raw is not None and record_tlvs(raw) is not None:
            return struct.unpack_from('<I', raw, len(raw) - 8)[0]
    return DEFAULT_FOOTER


def _record_number(key):
    return (((key >> 16) ^ key) & 0xffff) or 1


def _stock_record_raw(d, plate=None, footer=DEFAULT_FOOTER, key=None):
    plate = DONOR_BYTES if plate is None else plate
    if not isinstance(plate, bytes) or len(plate) != PLATE_LEN:
        raise fl.FeatureError('verify_failed')
    parts = d.get('parts')
    parts_bytes = struct.pack('<%dI' % len(parts), *parts) if parts is not None else bytes.fromhex(d['parts_hex'])
    if not parts_bytes or len(parts_bytes) % 4 != 0:
        raise fl.FeatureError('verify_failed')
    wc = len(parts_bytes) // 4
    if wc > 0xffff:
        raise fl.FeatureError('verify_failed')
    parts_len = 4 * wc + 4
    total = 42 + len(parts_bytes) + 12 + PLATE_LEN + 12
    out = bytearray(total)
    struct.pack_into('<IIIIII', out, 0, total, 0, 10, 1, d['spec'] & M32, d['model'] & M32)
    struct.pack_into('<H', out, 24, _record_number(key & M32) if key else 0)
    struct.pack_into('<IIII', out, 26, 1, parts_len, 0, wc)
    out[42:42 + len(parts_bytes)] = parts_bytes
    p_at = 42 + len(parts_bytes)
    struct.pack_into('<III', out, p_at, PLATE_TAG, PLATE_LEN, 0)
    out[p_at + 12:p_at + 12 + PLATE_LEN] = plate
    struct.pack_into('<III', out, p_at + 12 + PLATE_LEN, M32, footer & M32, 0)
    raw = bytes(out)
    p = record_plate(raw)
    if p is None or p[0] != 'garage' or p[2] != plate or len(record_words(raw) or ()) != wc:
        raise fl.FeatureError('verify_failed')
    return raw, zlib.crc32(raw) & M32


def _donor_raw(d, plate=None):
    raw = bytes.fromhex(d['hex'])
    if zlib.crc32(raw) & M32 != d['crc'] or struct.unpack_from('<I', raw, 0)[0] != len(raw):
        raise fl.FeatureError('verify_failed')
    plate = DONOR_BYTES if plate is None else plate
    p = record_plate(raw)
    if p is None or p[0] != 'garage' or not isinstance(plate, bytes) or len(plate) != PLATE_LEN:
        raise fl.FeatureError('verify_failed')
    raw = raw[:p[1]] + plate + raw[p[1] + PLATE_LEN:]
    return raw, zlib.crc32(raw) & M32


def _record_raw_bytes(d, plate=None, footer=DEFAULT_FOOTER, key=None):
    raw, crc = _stock_record_raw(d, plate, footer, key) if d.get('kind') == 'stock' else _donor_raw(d, plate)
    if plate is not None and not d.get('keep_plate_words'):
        raw, crc = _drop_plate_words(raw)
        p = record_plate(raw)
        if p is None or p[0] != 'garage' or p[2] != plate or set(record_words(raw) or ()) & gpl.PLATE_TEXT_WORDS:
            raise fl.FeatureError('verify_failed')
    if not WRITE_TRACKERS and set(record_words(raw) or ()) & set(TRACKER_WORDS):
        raise fl.FeatureError('verify_failed')
    return raw, crc


STANDOUT_TRUNK_6 = frozenset({J('kamacho'), J('caracara4x4')})


def _standout_build(mh, preset, recipe):
    def hash32(x):
        return type(x) is int and 0 < x < M32

    if not isinstance(recipe, dict) or set(recipe) != {
            'name', 'source', 'item', 'spec', 'saved_preset', 'parts', 'children', 'checksum'}:
        raise fl.FeatureError('invalid_standout')
    m = MODELS.get(mh)
    if (not hash32(mh) or not hash32(preset) or not m or not m['name'] or preset in gpv.BY_PRESET or preset in gpv.BY_KEY
            or mh in HELD_BACK
            or not hash32(recipe['item']) or recipe['item'] != m['item']
            or not hash32(recipe['spec']) or recipe['spec'] != J(m['name'] + '_base_spec')
            or type(recipe['saved_preset']) is not int or recipe['saved_preset'] not in (0, preset)
            or any(not isinstance(recipe[k], str) or not recipe[k].strip() for k in ('name', 'source'))):
        raise fl.FeatureError('invalid_standout')
    parts, children = recipe['parts'], recipe['children']
    if (not isinstance(parts, tuple) or not 0 < len(parts) <= 0xffff
            or any(not hash32(word) or word in OMITTED_PARTS or word in standout.TRACKER_PARTS for word in parts)
            or not isinstance(children, tuple) or len(children) > ITEM_BUDGET):
        raise fl.FeatureError('invalid_standout')
    slots = {S_PROPERTY, S_AMBIENT, S_GARAGE, *SPOT, standout.tracker_slot(m['name'])}
    for child in children:
        if not isinstance(child, tuple) or len(child) != 3:
            raise fl.FeatureError('invalid_standout')
        item, slot, eq = child
        if (not hash32(item) or not hash32(slot) or type(eq) is not bool or slot in slots
                or item in TRACKER_ITEMS or item in standout.TRACKER_ITEMS
                or (slot == S_REGISTRATION and (item != REGISTRATION_ITEM or not eq))
                or (slot == S_TRUNK and (item not in TRUNK_ITEM.values() or eq))):
            raise fl.FeatureError('invalid_standout')
        slots.add(slot)
    if type(recipe['checksum']) is not int or recipe['checksum'] != standout.checksum(mh, preset, recipe):
        raise fl.FeatureError('invalid_standout')
    if mh in STANDOUT_TRUNK_6 and not any(slot == S_TRUNK for _, slot, _ in children):
        children += ((TRUNK_ITEM[6], S_TRUNK, False),)
    return {'kind': 'stock', 'key': preset, 'model': mh, 'preset': recipe['saved_preset'], 'spec': recipe['spec'],
            'config': 0, 'parts': parts, 'children': children, 'name': recipe['name'], 'source': recipe['source'],
            'words': len(parts), 'bytes': 42 + 4 * len(parts) + 12 + PLATE_LEN + 12,
            'upgrades': [k for k, u in UPGRADES.items() if u['word'] in parts], 'note': 'Standout Vehicle: %s' % recipe['name']}


def _write_records(t, records, footer=DEFAULT_FOOTER):
    a, z = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    toks = []
    for key, d, plate in records:
        raw, crc = _record_raw_bytes(d, plate, footer, key)
        toks.append(b'{"%s":%d,"%s":1,"%s":%d,"%s":{"$content":"char_array","$data":[%s]}}' % (
            K_REC_ID.encode(), key, K_REC_VER.encode(), K_REC_CRC.encode(), crc, K_REC_BYTES.encode(),
            b','.join(b'%d' % x for x in raw)))
    return t[:z - 1] + (b',' if z - a > 2 else b'') + b','.join(toks) + t[z - 1:]


def _write_unlock(s, changes):
    for n, edits in changes.items():
        t = s.secs[n]
        mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(s.ents[n][0]))[0])}
        span, toks = fl.typed_values(t, mem[K_UNLOCK_STATES])
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old:
                raise fl.FeatureError('verify_failed')
            toks[pos] = b'%d' % new
        s.secs[n] = t[:span[0]] + b','.join(toks) + t[span[1]:]


def _ledger(t):
    return json.loads(t)[SCRIPT][fl.key(SEC_LEDGER)]['$0x45a134ec']


def _write_ledger(t, entries, drop):
    a, z = fl.walk(t, SCRIPT, fl.key(SEC_LEDGER), '$0x45a134ec', money.LEDGER_CHECKING)
    els = fl.elements(t, a)
    keep = [t[x:y] for x, y in els[drop:]]
    return t[:a + 1] + b','.join(keep + entries) + t[z - 1:]


def _ledger_entry(entry_id, balance):
    return (b'{"$0x9d8e7980":%d,"$0x6d0bd92f":%d,"$0xf0e40798":{"$data":"0x00000000"},"$0x37f7ebed":{"$data":"0x00000000"},'
            b'"$0xd876c338":{"$data":"0x%08x"},"$0xcfcdc72c":0,"$0x706a1287":%d,"$0xa662d8be":0,"$0x818f6f6d":%d}' % (
                entry_id, LUCIA, REAL_ESTATE, REAL_ESTATE_X706, balance))


def _expected_inventory(v, main, veh, new_parents, items):
    exp = copy.deepcopy(v['inv'])

    def push(obj, key, vals):
        if not vals:
            return
        x = obj[key]
        if isinstance(x, list):
            x.extend(vals)
        else:
            x.setdefault('$data', []).extend(vals)
    for key in MAIN_COLUMNS:
        push(exp[money.K_MAIN], key, [r[key] for r in main])
    for key in VEH_COLUMNS:
        push(exp[K_VEH], key, [r[key] for r in veh])
    push(exp, money.K_ITEMS, items)
    push(exp, money.K_PARENTS, new_parents)
    return exp


def _verify_inventory(t_new, v, exp):
    p2 = fl.payload(t_new, SEC_INV)
    invs2 = p2.get(K_INVS)
    if not isinstance(invs2, list) or len(invs2) != len(v['invs']) or invs2[0] != exp or invs2[1:] != v['invs'][1:]:
        raise fl.FeatureError('verify_failed')
    if {k: x for k, x in p2.items() if k != K_INVS} != {k: x for k, x in v['payload'].items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    _view(t_new)


def _locate_vehicle(v, r, main_garage):
    par = v['by_guid'].get(r['parent_guid'])
    c = r['cols']
    if par is not None and par['slot'] == S_GARAGE:
        cont = v['by_guid'].get(par['parent_guid'])
        prop = v['by_guid'].get(cont['parent_guid']) if cont else None
        if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound':
            return 'impound', None
        if prop is not None and r['slot'] in SPOT_INDEX:
            return 'garage', (prop['item'], cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']])
        return 'garage', None
    if par is v['exclusive']:
        if c[V_PROP] and (c[V_PARK] & M32) in SPOT_INDEX:
            pid = c[V_PROP] & M32
            return 'exclusive', (pid, (pid, False) not in main_garage and (pid, True) in main_garage, SPOT_INDEX[c[V_PARK] & M32])
        return 'exclusive', None
    return ('impound' if c[V_IMPOUND] else 'storage'), None


def _subtree(v, guid):
    rows, seen, stack = [v['by_guid'][guid]], {guid}, [guid]
    while stack:
        g = stack.pop()
        for c in v['kids'].get(g, ()):
            if c['guid'] not in seen:
                seen.add(c['guid'])
                rows.append(c)
                stack.append(c['guid'])
    return rows


def _col_span(t, cvs, cve):
    if t[cvs] == ord('['):
        inner = t[cvs + 1:cve - 1]
        return (cvs + 1, cve - 1), (inner.split(b',') if inner else []), True
    span, toks = fl.typed_values(t, cvs)
    if span is None:
        raise fl.FeatureError('verify_failed')
    return span, list(toks), False


def _remove_layout(v, removed):
    drop_pos = {}
    for r in removed:
        drop_pos.setdefault(r['list'], set()).add(r['pos'])
    kept_rows = {li: [r for r in v['rows'] if r['list'] == li and r['pos'] not in drop_pos.get(li, ())]
                 for li in range(1, len(LISTS) + 1)}

    def new_pos(li, p):
        return p - sum(1 for x in drop_pos.get(li, ()) if x < p)

    kept_guids = {r['parent_guid'] for rows in kept_rows.values() for r in rows}
    new_parents = [g for g in v['parents'] if g in kept_guids]
    new_parent_index = {g: i for i, g in enumerate(new_parents)}
    new_items = [(new_pos(it & 0xf, it >> 4) << 4) | (it & 0xf) for it in v['items'] if (it >> 4) not in drop_pos.get(it & 0xf, ())]
    return {'drop_pos': drop_pos, 'kept_rows': kept_rows, 'new_parents': new_parents,
            'new_parent_index': new_parent_index, 'new_items': new_items}


def _col_set(obj, key, newlist):
    x = obj[key]
    if isinstance(x, list):
        obj[key] = newlist
    else:
        x['$data'] = newlist


def _p_changed(v, lay, li):
    return any(lay['new_parent_index'][r['parent_guid']] != r['parent'] for r in lay['kept_rows'][li])


def _expected_after_remove(v, lay):
    exp = copy.deepcopy(v['inv'])
    for li, L in enumerate(LISTS, 1):
        dropped, kept = lay['drop_pos'].get(li), lay['kept_rows'][li]
        if not dropped and not _p_changed(v, lay, li):
            continue
        obj = exp[L]
        for key in list(obj):
            cur = obj[key]
            vals = cur if isinstance(cur, list) else cur['$data']
            if key == P:
                _col_set(obj, key, [lay['new_parent_index'][r['parent_guid']] for r in kept])
            elif dropped:
                _col_set(obj, key, [vals[r['pos']] for r in kept])
    _col_set(exp, money.K_ITEMS, lay['new_items'])
    _col_set(exp, money.K_PARENTS, lay['new_parents'])
    return exp


def _remove_inventory(t, v, lay):
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC_INV), K_INVS)
    inv0 = fl.elements(t, a_invs)[0][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv0)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        dropped, kept = lay['drop_pos'].get(li), lay['kept_rows'][li]
        if not dropped and not _p_changed(v, lay, li):
            continue
        for key, cvs, cve in fl.members(t, mem[L][0]):
            (s0, s1), toks, _bare = _col_span(t, cvs, cve)
            if key == P:
                newtoks = [b'%d' % lay['new_parent_index'][r['parent_guid']] for r in kept]
            elif dropped:
                newtoks = [toks[r['pos']] for r in kept]
            else:
                continue
            edits.append((s0, s1, b','.join(newtoks)))
    (is0, is1), _it, _b = _col_span(t, *mem[money.K_ITEMS])
    edits.append((is0, is1, b','.join(b'%d' % x for x in lay['new_items'])))
    (ps0, ps1), ptoks, _b = _col_span(t, *mem[money.K_PARENTS])
    keep = set(lay['new_parents'])
    edits.append((ps0, ps1, b','.join(tok for g, tok in zip(v['parents'], ptoks) if g in keep)))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):
        t = t[:s0] + new + t[s1:]
    return t


def _remove_records(t, recs, drop):
    a, z = fl.walk(t, fl.CODE, fl.key(SEC_VEH), K_RECORDS)
    els = fl.elements(t, a)
    if len(els) != len(recs):
        raise fl.FeatureError('verify_failed')
    kept = [t[s:e] for i, (s, e) in enumerate(els) if i not in drop]
    return t[:a + 1] + b','.join(kept) + t[z - 1:]


def _zeroed(t, s0, s1):
    out, last = [], s0
    for _k, vs, ve in fl.members(t, s0):
        raw = t[vs:ve]
        if re.fullmatch(rb'-?[0-9]+', raw):
            new = b'0'
        elif raw in (b'true', b'false'):
            new = b'false'
        elif re.fullmatch(rb'\{"\$data":"0x[0-9a-fA-F]{16}"\}', raw):
            new = b'{"$data":"0x0000000000000000"}'
        else:
            raise fl.FeatureError('verify_failed')
        out += [t[last:vs], new]
        last = ve
    return b''.join(out + [t[last:s1]])


def _clean_tracking(t, drop_serials):
    if not drop_serials:
        return t, False
    try:
        doc = json.loads(t)
        wrap = doc[SCRIPT][fl.key(SEC_TRACK)][K_TRACK_WRAP]
    except (KeyError, ValueError, TypeError):
        return t, False
    if not isinstance(wrap, dict):
        return t, False
    sec_k = fl.key(SEC_TRACK)
    exp = copy.deepcopy(doc)
    exp_wrap = exp[SCRIPT][sec_k][K_TRACK_WRAP]

    def hit(x):
        sv = x.get(K_TRACK_SERIAL) if isinstance(x, dict) else None
        return isinstance(sv, int) and not isinstance(sv, bool) and (sv & M32) in drop_serials

    edits = []
    for lk in (K_TRACK_PERSONAL, K_TRACK_IMPOUND, K_TRACK_ONE, K_TRACK_LAST, K_TRACK_WORLD):
        arr = wrap.get(lk)
        if not isinstance(arr, list):
            continue
        idx = [i for i, x in enumerate(arr) if hit(x)]
        if not idx:
            continue
        a, z = fl.walk(t, SCRIPT, sec_k, K_TRACK_WRAP, lk)
        els = fl.elements(t, a)
        if len(els) != len(arr):
            raise fl.FeatureError('verify_failed')
        if lk == K_TRACK_LAST:
            for i in idx:
                mem = {k: (vs, ve) for k, vs, ve in fl.members(t, els[i][0])}
                if K_TRACK_SERIAL not in mem:
                    raise fl.FeatureError('verify_failed')
                edits.append((*mem[K_TRACK_SERIAL], b'-1'))
                exp_wrap[lk][i][K_TRACK_SERIAL] = -1
        elif lk == K_TRACK_ONE or (lk == K_TRACK_IMPOUND and len(idx) == len(arr)):
            if len(arr) != 1:
                raise fl.FeatureError('verify_failed' if lk == K_TRACK_ONE else 'vehicle_active')
            new = _zeroed(t, *els[0])
            edits.append((*els[0], new))
            exp_wrap[lk][0] = json.loads(new)
        else:
            if len(idx) == len(arr):
                raise fl.FeatureError('vehicle_active')
            kept = [t[s0:s1] for i, (s0, s1) in enumerate(els) if i not in idx]
            edits.append((a + 1, z - 1, b','.join(kept)))
            exp_wrap[lk] = [x for i, x in enumerate(arr) if i not in idx]
    if not edits:
        return t, False
    for s0, s1, new in sorted(edits, key=lambda x: -x[0]):
        t = t[:s0] + new + t[s1:]
    if json.loads(t) != exp:
        raise fl.FeatureError('verify_failed')
    return t, True


def _apply_removes(b, req):
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
    try:
        recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, money.SaveError):
        raise fl.FeatureError('garage_layout')
    refs = Counter()
    for inv in v['invs']:
        obj = (inv.get(K_VEH) or {}) if isinstance(inv, dict) else {}
        refs.update(x & M32 for x in (obj.get(V_KEY) or {}).get('$data', []) if isinstance(x, int) and x & M32)
    rec_by_id = {}
    for i, rec in enumerate(recs):
        if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
            rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
    descs = [dict(d, need_spot=False) for d in req['remove']] + \
            [dict(rep['target'], tid=rep['tid'], need_spot=True) for rep in req['replace']]
    freed, chosen, picked, remove_guids, replace_guids = {}, [], set(), set(), set()
    for d in descs:
        row = None
        for r in v['vehicles']:
            if d['kind'] == 'key':
                if (r['cols'][V_KEY] & M32) == d['val']:
                    row = r
                    break
            elif d['kind'] == 'guid':
                if (r['guid'] & M64) == d['val']:
                    row = r
                    break
            elif _locate_vehicle(v, r, main_garage)[1] == d['val']:
                row = r
                break
        if row is None:
            freed[d['tid']] = ('absent', None)
            continue
        where, spot = _locate_vehicle(v, row, main_garage)
        if d['need_spot']:
            if where != 'garage' or spot is None:
                raise fl.FeatureError('bad_spot')
            if row['guid'] in remove_guids or row['guid'] in replace_guids:
                raise fl.FeatureError('bad_request')
            replace_guids.add(row['guid'])
        else:
            remove_guids.add(row['guid'])
        freed[d['tid']] = ('ok', spot)
        if row['guid'] not in picked:
            picked.add(row['guid'])
            chosen.append((row, spot, where))
    if not chosen:
        return b, [], freed
    removed, drop_recs, log, seen, removed_serials = [], set(), [], set(), set()
    for row, spot, where in chosen:
        for r in _subtree(v, row['guid']):
            if r['list'] not in (1, 2):
                raise fl.FeatureError('remove_unsupported')
            if id(r) not in seen:
                seen.add(id(r))
                removed.append(r)
        key = row['cols'][V_KEY] & M32
        ser = row['cols'][V_SERIAL] & M32
        if ser:
            removed_serials.add(ser)
        hits = rec_by_id.get(key, []) if key else []
        if key:
            if refs[key] != 1 or len(hits) > 1:
                raise fl.FeatureError('record_shared')
            if hits:
                drop_recs.add(hits[0])
        mh, _, _ = _display_model(row, recs, rec_by_id)
        par = v['by_guid'].get(row['parent_guid'])
        loc = ('%s, spot %d' % (property_label(spot[0]), spot[2] + 1)) if spot else \
              'phone list' if where == 'storage' and par is not None and par['item'] == VEHICLE_STORAGE_POOL else \
              'personal vehicle' if where == 'storage' else \
              'impounded' if where == 'impound' else \
              'edition car' if where == 'exclusive' else where
        log.append({'what': 'garage', 'step': 'remove', 'model': fl.hexid(mh) if mh is not None else None,
                    'guid': '%016x' % (row['guid'] & M64),
                    'key': fl.hexid(key) if key else None, 'record': bool(hits),
                    'label': 'Vehicle removed: %s (%s)' % (model_label(mh) if mh is not None else fl.hexid(row['item']), loc),
                    'from': 'parked' if spot else where, 'to': 'removed',
                    'spot': _spot_id(*spot) if spot else None, 'rows': len(_subtree(v, row['guid']))})
    lay = _remove_layout(v, removed)
    t2 = _remove_inventory(t, v, lay)
    _verify_inventory(t2, v, _expected_after_remove(v, lay))
    s.set_text(SEC_INV, t2)
    if drop_recs:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        vt2 = _remove_records(vt, old, drop_recs)
        whole2 = fl.payload(vt2, SEC_VEH)
        if whole2[K_RECORDS] != [r for i, r in enumerate(old) if i not in drop_recs] or \
                {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS}:
            raise fl.FeatureError('verify_failed')
        s.set_text(SEC_VEH, vt2)
    kept_serials = {r['cols'][V_SERIAL] & M32 for r in lay['kept_rows'][2] if r['cols'][V_SERIAL] & M32}
    drop_serials = removed_serials - kept_serials
    if drop_serials:
        try:
            tt = s.text(SEC_TRACK)
        except money.SaveError:
            tt = None
        if tt is not None:
            tt2, changed = _clean_tracking(tt, drop_serials)
            if changed:
                s.set_text(SEC_TRACK, tt2)
    return s.build(), log, freed


def _replace_add(rep, spot, experimental):
    if rep.get('standout'):
        if spot[1]:
            raise fl.FeatureError('bad_spot', _standout_spot_why(spot[0], ambient=True))
        return {'model': rep['model'], 'edition': False, 'record': 'donor', 'spot': spot, 'plate': rep['plate'],
                'police': False, 'variant': None, 'standout': rep['standout']}
    if spot[1] and not experimental:
        raise fl.FeatureError('experimental_only')
    if rep.get('shared'):
        return {'model': rep['model'], 'edition': False, 'record': 'auto', 'spot': spot, 'plate': rep['plate'],
                'police': False, 'variant': None, 'mods': [], 'siren': None, 'owner': 0, 'shared': rep['shared']}
    return {'model': rep['model'], 'edition': False, 'record': rep['record'], 'spot': spot, 'plate': rep['plate'],
            'police': rep.get('police', False), 'variant': rep.get('variant')}


def apply(b, choice):
    req = _choice(choice)
    out, log = _apply(b, req)
    if req['tracker']:
        out, tlog = gt.apply(out)
        log += tlog
        if req['autosave'] and len(out) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
    return out, log


def _apply(b, req):
    log = []
    if req['remove'] or req['replace']:
        b, log, freed = _apply_removes(b, req)
        for rep in req['replace']:
            status, spot = freed.get(rep['tid'], ('absent', None))
            if status == 'ok':
                req['add'].append(_replace_add(rep, spot, req['experimental']))
    if req['untrack']:
        b, ulog = _apply_untrack(b, req)
        log += ulog
    specs_off = [x for x in req.get('specs') or () if not x['police']]
    specs_on = [x for x in req.get('specs') or () if x['police']]
    if specs_off:
        b, plog = _apply_specs(b, dict(req, specs=specs_off))
        log += plog
    if req.get('drives'):
        b, dlog = _apply_drives(b, req)
        log += dlog
    if req['mods']:
        b, mlog = _apply_mods(b, req)
        log += mlog
    if req.get('mmSwaps'):
        b, wlog = _apply_mods(b, {'mods': req['mmSwaps']})
        log += wlog
    if req['sirens']:
        b, slog = _apply_sirens(b, req)
        log += slog
    if not req['add'] and not req['give'] and not req['plates'] and not req['upgrades'] and not req['untag'] and not req['owners'] and not req.get('names') and not req['moves']:
        if specs_on:
            b, plog = _apply_specs(b, dict(req, specs=specs_on))
            log += plog
        if req['autosave'] and len(b) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
        return b, log
    s = fl.Save(b)
    t = s.text(SEC_INV)
    v = _view(t)
    if req['moves']:
        try:
            recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
            if not isinstance(recs, list):
                raise ValueError
        except (KeyError, ValueError, TypeError, money.SaveError):
            raise fl.FeatureError('garage_layout')
        moves_plan = _plan_moves(req, v, recs)
    else:
        moves_plan = []
    if moves_plan:
        t, v = _write_moves(t, v, moves_plan)
        s.set_text(SEC_INV, t)
        rec_by_id = {}
        for i, rec in enumerate(recs):
            if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
                rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
        for r, old, new, _g in moves_plan:
            mh, _m, _sm = _display_model(r, recs, rec_by_id)
            key = r['cols'][V_KEY] & M32
            log.append({'what': 'garage', 'step': 'move', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(key) if key else None, 'guid': '%016x' % (r['guid'] & M64),
                        'from': _spot_id(*old), 'to': _spot_id(*new), 'experimental': True, 'tested': False,
                        'label': 'Vehicle moved (experimental): %s (%s, spot %d to %s, spot %d)' % (
                            model_label(mh) if mh is not None else fl.hexid(r['item']),
                            property_label(old[0]), old[2] + 1, property_label(new[0]), new[2] + 1)})
    untag = _plan_untag(req, s, v)
    if untag:
        t, v = _write_untag(t, v, untag)
        s.set_text(SEC_INV, t)
        for r, old, new in untag:
            par = v['by_guid'][r['parent_guid']]
            cont = v['by_guid'][par['parent_guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'untag', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(r['cols'][V_KEY]), 'from': old, 'to': new, 'experimental': True,
                        'label': 'Red tag cleared: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                       property_label(v['by_guid'][cont['parent_guid']]['item']),
                                                                       SPOT_INDEX[r['slot']] + 1)})
    owners_plan = _plan_owners(req, v)
    if owners_plan:
        t, v = _write_owners(t, v, owners_plan)
        s.set_text(SEC_INV, t)
        for r, old, new in owners_plan:
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'owner', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(r['cols'][V_KEY]) if r['cols'][V_KEY] else 'guid:%016x' % (r['guid'] & M64),
                        'from': OWNER_LABEL.get(old & M32, fl.hexid(old)), 'to': OWNER_LABEL.get(new & M32, fl.hexid(new)),
                        'label': 'Registered character: %s' % (model_label(mh) if mh is not None else fl.hexid(r['item']))})
    names_plan = _plan_names(req, v)
    if names_plan:
        t, v = _write_names(t, v, names_plan)
        s.set_text(SEC_INV, t)
        for r, old, new in names_plan:
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'name', 'model': fl.hexid(mh) if mh is not None else None,
                        'key': fl.hexid(r['cols'][V_KEY]) if r['cols'][V_KEY] else 'guid:%016x' % (r['guid'] & M64),
                        'from': vn.text(*old) or '', 'to': vn.text(*new) or '', 'experimental': True,
                        'label': 'Phone name: %s' % (model_label(mh) if mh is not None else fl.hexid(r['item']))})
    owners_plan = owners_plan or names_plan
    ctx = _context(s, v)
    gives, adds = _plan(req, v, ctx)
    plates = _plan_plates(req, s, v)
    upgrades = _plan_upgrades(req, s, v)
    if not gives and not adds and not plates and not upgrades:
        out = s.build() if (untag or owners_plan or moves_plan) else b
        if specs_on:
            out, plog = _apply_specs(out, dict(req, specs=specs_on))
            log += plog
        if req['autosave'] and len(out) > AUTOSAVE_MAX:
            raise fl.FeatureError('autosave_too_big')
        return out, log
    rows, records, objects = _build(v, ctx, gives, adds, upgrades)
    _item_check(len(v['items']), len(rows))
    if len(v['vehicles']) + sum(1 for r in rows if r['list'] == 2) > MAX_VEHICLES and rows:
        raise fl.FeatureError('vehicle_limit')
    if rows:
        t2, new_parents, items, main, veh = _write_inventory(t, v, rows)
        _verify_inventory(t2, v, _expected_inventory(v, main, veh, new_parents, items))
        s.set_text(SEC_INV, t2)
    if records or plates or upgrades:
        vt = s.text(SEC_VEH)
        whole = fl.payload(vt, SEC_VEH)
        old = whole[K_RECORDS]
        footer = _record_footer(old)
        vt2, edited = _write_record_edits(vt, old, plates, upgrades) if (plates or upgrades) else (vt, {})
        vt2 = _write_records(vt2, records, footer=footer) if records else vt2
        whole2 = fl.payload(vt2, SEC_VEH)
        new = whole2[K_RECORDS]
        expect = list(old)
        for idx, (raw_bytes, crc) in edited.items():
            expect[idx] = dict(old[idx], **{K_REC_CRC: _s32(crc) if old[idx][K_REC_CRC] < 0 else crc,
                                            K_REC_BYTES: {'$content': 'char_array', '$data': list(raw_bytes)}})
        want = []
        for key, d, plate in records:
            raw, crc = _record_raw_bytes(d, plate, footer=footer, key=key)
            want.append({K_REC_ID: key, K_REC_VER: 1, K_REC_CRC: crc, K_REC_BYTES: {'$content': 'char_array', '$data': list(raw)}})
        changed = [new[idx] for idx in edited] + new[len(old):]
        if new != expect + want or {k: x for k, x in whole2.items() if k != K_RECORDS} != {k: x for k, x in whole.items() if k != K_RECORDS} \
                or any(zlib.crc32(bytes(r[K_REC_BYTES]['$data'])) & M32 != r[K_REC_CRC] & M32 for r in changed) \
                or any(record_plate(bytes(new[p['index']][K_REC_BYTES]['$data']))[2] != p['new'] for p in plates) \
                or any(set(record_words(bytes(new[p['index']][K_REC_BYTES]['$data'])) or ()) & gpl.PLATE_TEXT_WORDS
                       for p in plates) \
                or any(not set(u['words']).issubset(record_words(bytes(new[u['index']][K_REC_BYTES]['$data'])) or ()) for u in upgrades):
            raise fl.FeatureError('verify_failed')
        by_key = {r[K_REC_ID] & M32: r for r in new[len(old):]}
        for o in objects:
            a = o.get('add')
            if not a or not a.get('mods') or not o['key']:
                continue
            got = record_words(bytes(by_key[o['key']][K_REC_BYTES]['$data'])) or ()
            sw = _slot_words(a['model'], got)
            want = _check_mods(a['model'], a['mods'])
            bad = [sl for sl, (w, _i) in want.items() if sw[sl] != (list(w) if isinstance(w, tuple) else [w] if w is not None else [])]
            if bad or set(got) & set(TRACKER_WORDS):
                raise fl.FeatureError('verify_failed', '%s (new car): %s' % (model_label(a['model']), ', '.join(gmods.LABELS.get(sl, sl) for sl in bad) or 'tracker'))
        s.set_text(SEC_VEH, vt2)
        for p in plates:
            r = v['by_guid'][p['guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'plate', 'model': fl.hexid(mh) if mh is not None else None, 'key': fl.hexid(p['key']),
                        'label': 'Plate: %s (%s)' % (model_label(mh) if mh is not None else fl.hexid(r['item']), p['place']),
                        'from': p['from'], 'to': p['to'], 'plateWordDropped': p['word']})
        for u in upgrades:
            r = v['by_guid'][u['guid']]
            mh = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            log.append({'what': 'garage', 'step': 'upgrade', 'model': fl.hexid(mh) if mh is not None else None, 'key': fl.hexid(u['key']),
                        'label': 'Upgrades: %s (%s, spot %d)' % (model_label(mh) if mh is not None else fl.hexid(r['item']),
                                                                 property_label(u['property']), u['spot'] + 1),
                        'from': '', 'to': ', '.join(UPGRADES[k]['label'] for k in u['add']),
                        'upgrades': list(u['add']), 'experimental': True})
    changes = {}
    prop_log = {}
    for pid in gives:
        p = PROPERTIES[pid]
        entry = {'what': 'garage', 'step': 'property', 'property': fl.hexid(pid), 'kind': p['kind'],
                 'label': 'Property given: ' + property_label(pid), 'from': '', 'to': 'owned',
                 'experimental': p['kind'] in EXPERIMENTAL_KINDS, 'counted': p['counted'], 'catalog': None, 'ledger': None,
                 'rows': len(next(o for o in objects if o['what'] == 'property' and o['pid'] == pid)['rows'])}
        hits = ctx['unlock'].get(pid) or []
        if p['state'] is not None and len(hits) == 1:
            n, sec, pos, old = hits[0]
            if old != p['state']:
                changes.setdefault(n, []).append((pos, old, p['state']))
                entry['catalog'] = {'section': fl.hexid(sec), 'from': old, 'to': p['state']}
        prop_log[pid] = entry
    if changes:
        before = {n: json.loads(s.secs[n]) for n in changes}
        _write_unlock(s, changes)
        for n, edits in changes.items():
            doc = before[n]
            data = doc[fl.CODE][fl.key(s.ents[n][0])][K_UNLOCK_STATES]['$data']
            for pos, old, new in edits:
                data[pos] = new
            if json.loads(s.secs[n]) != doc:
                raise fl.FeatureError('verify_failed')
    st = fl.Stats(s.text(fl.STATS))
    counted = sum(1 for pid in gives if PROPERTIES[pid]['counted'])
    if counted:
        old = st.value('propertiesowned')
        if old is not None:
            st.set('propertiesowned', 0, old + counted, 'Properties owned')
    for o in objects:
        if o['what'] in ('vehicle', 'edition_car'):
            name = MODELS[o['add']['model']]['name']
            row = st.row('ownednow', name + '_base_spec') if name else None
            if row is not None and row['type'] == 'bool' and row['value'] is False:
                st.set('ownednow', name + '_base_spec', True, '%s owned now' % model_label(o['add']['model']))
    sold = [pid for pid in gives if PROPERTIES[pid]['sold']] if req['ledger'] else []
    if sold:
        lt = s.text(SEC_LEDGER)
        book = _ledger(lt)
        checking = book[money.LEDGER_CHECKING]
        real = [e for e in checking if e.get(money.K_OWNER) in (LUCIA, LUCIA + 1)]
        if real:
            last = max(real, key=lambda e: e[money.K_ENTRY])
            next_id = max(e[money.K_ENTRY] for L in K_LEDGER_LISTS for e in book.get(L, []) if isinstance(e, dict)) + 1
            entries = [_ledger_entry(next_id + i, last[money.K_BALANCE]) for i in range(len(sold))]
            drop = max(0, len(checking) + len(entries) - LEDGER_CAP)
            lt2 = _write_ledger(lt, entries, drop)
            book2 = _ledger(lt2)
            want = checking[drop:] + [json.loads(x) for x in entries]
            if book2[money.LEDGER_CHECKING] != want or {k: x for k, x in book2.items() if k != money.LEDGER_CHECKING} != \
                    {k: x for k, x in book.items() if k != money.LEDGER_CHECKING}:
                raise fl.FeatureError('verify_failed')
            s.set_text(SEC_LEDGER, lt2)
            for i, pid in enumerate(sold):
                prop_log[pid]['ledger'] = {'entry': next_id + i, 'amount': 0, 'balance': last[money.K_BALANCE],
                                           'dropped': checking[i][money.K_ENTRY] if i < drop else None}
        else:
            for pid in sold:
                prop_log[pid]['ledger'] = 'skipped: the ledger has no entry yet'
    for pid in gives:
        log.append(prop_log[pid])
    for o in objects:
        a = o.get('add')
        if not a:
            continue
        mh = a['model']
        m = MODELS[mh]
        sh = a.get('shared')
        if sh:
            g = a['garage']
            name = vn.text(sh['n1'], sh['n2'])
            plate = plate_text(sh['plate'])
            log.append({'what': 'garage', 'step': 'shared', 'model': fl.hexid(mh), 'key': fl.hexid(o['key']),
                        'label': 'Shared car added: %s%s (%s%s, spot %d of %d), plate %s' % (
                            model_label(mh), ' "%s"' % name if name else '', property_label(g['pid']),
                            ', parking' if g['ambient'] else '', a['k'] + 1, g['capacity'], plate or 'picked by the game'),
                        'from': '', 'to': 'added', 'spot': o['spot'], 'property': fl.hexid(g['pid']), 'record': 'shared',
                        'plate': plate, 'appName': name, 'words': len(sh['build']['parts']), 'rows': len(o['rows']),
                        'experimental': True, 'tested': True})
            continue
        so = a.get('standout')
        d = (so or (_police_build(mh, a.get('variant')) if a.get('police') else _armed_or_donor(mh, a))) if a['mode'] == 'donor' else None
        rec = {'source': d['source'], 'words': d['words'], 'bytes': d['bytes'], 'upgrades': list(d['upgrades']), 'note': d['note']} if d else None
        plate = plate_text(a['plate'] or DONOR_BYTES) if d else None
        word = next((fl.hexid(w) for w in _build_words(d) if w in gpl.PLATE_TEXT_WORDS), None) \
            if d and a['plate'] is not None else None
        if o['what'] == 'edition_car':
            e = EDITIONS[mh]
            log.append({'what': 'garage', 'step': 'edition_car', 'model': fl.hexid(mh), 'name': m['name'], 'tag': 'edition', 'edition': e['edition'],
                        'label': 'Edition car added: %s (%s)' % (model_label(mh), e['edition']), 'from': '',
                        'to': 'delivered' if o['key'] else 'waiting for delivery', 'garage': fl.hexid(e['garage']),
                        'record': a['mode'], 'donor': rec, 'plate': plate, 'plateWordDropped': word, 'trunk': e['trunk'],
                        'rows': len(o['rows'])})
        else:
            g = a['garage']
            log.append({'what': 'garage', 'step': 'vehicle', 'model': fl.hexid(mh), 'name': m['name'], 'tag': m['tag'],
                        'label': 'Vehicle added: %s%s (%s%s, spot %d of %d)' % (
                            so['name'] if so else model_label(mh),
                            ((' (%s, police look)' % gpv.BY_KEY[a['variant']]['label']) if a.get('variant')
                             else ' (police look)' if a.get('police') else
                             ' (called with ScooterBrothers as %s%s)' % (model_label(a['slot_model']), ', armed' if a.get('armed') else '')
                             if a.get('slot_model') else '')
                            + (' (police spec)' if a.get('police_spec') else ''),
                            property_label(g['pid']),
                            ', parking' if g['ambient'] else '', a['k'] + 1, g['capacity']),
                        'from': '', 'to': 'added', 'spot': o['spot'], 'property': fl.hexid(g['pid']), 'record': a['mode'],
                        'donor': rec, 'plate': plate, 'plateWordDropped': word, 'trunk': m['trunk'] or None,
                        'rows': len(o['rows']), 'police': bool(a.get('police')),
                        'variant': fl.hexid(a['variant']) if a.get('variant') else None,
                        'mods': {sl: _hx(w) if w is not None else None for sl, w in a['mods']} if a.get('mods') else None,
                        'standout': fl.hexid(so['key']) if so else None,
                        'slotModel': fl.hexid(a['slot_model']) if a.get('slot_model') else None,
                        'armed': bool(a.get('armed')),
                        'policeSpec': bool(a.get('police_spec')),
                        'experimental': bool(so) or bool(a.get('slot_model')) or g['ambient'] or PROPERTIES[g['pid']]['kind'] in EXPERIMENTAL_KINDS
                        or (a.get('police_spec') and mh not in POLICE_SPEC_PS5) or _gamebuild_gated(mh, d)
                        or bool(a.get('variant') and gpv.BY_KEY[a['variant']].get('experimental'))})
    txt, slog = st.apply()
    if slog:
        s.set_text(fl.STATS, txt)
    log += slog
    out = s.build()
    if any(o.get('add') for o in objects):
        import vehicles_compendium as vc
        listed = vc._listed(fl.Save(out).text(vc.SEC))
        names = []
        for o in objects:
            if o.get('add'):
                n = MODELS[o['add']['model']]['name']
                if n in vc.PAGE_OF and n not in vc.NOT_OFFERED and vc.key_of(n) not in listed and n not in names:
                    names.append(n)
        if names:
            import checklist
            out, clog = vc.apply(out, {'count': 'all', 'models': names})
            if not any(x.get('what') == 'compendium_vehicles' and x.get('added') == len(names) for x in clog):
                raise fl.FeatureError('verify_failed')
            log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium_vehicles' else x for x in clog]
            out, klog = checklist.apply(out, {'overall': 'recompute'})
            log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    shared = [o for o in objects if (o.get('add') or {}).get('shared')]
    if shared:
        _verify_shared(out, shared)
    if specs_on:
        out, plog = _apply_specs(out, dict(req, specs=specs_on))
        log += plog
    if req['autosave'] and len(out) > AUTOSAVE_MAX:
        raise fl.FeatureError('autosave_too_big')
    return out, log


def _shared_rows(v, r):
    return [(c['item'] & M32, c['slot'] & M32, bool(c['eq']), c['qty']) for c in sorted(v['kids'].get(r['guid'], ()), key=lambda x: x['guid'])
            if c['list'] == 1]


def _same_shared(v, ctx, row, sh):
    c = row['cols']
    if row['item'] != MODELS[sh['model']]['item'] or c[V_PRESET] & M32 != sh['build']['preset'] or \
            c[V_B3] & M32 != sh['n1'] or c[V_A5] & M32 != sh['n2'] or _shared_rows(v, row) != list(sh['rows']):
        return False
    entry = ctx['records'].get(c[V_KEY] & M32)
    raw = _record_raw(entry) if entry else None
    p = record_plate(raw) if raw else None
    return bool(p) and p[2] == sh['plate'] and tuple(record_words(raw) or ()) == tuple(sh['build']['parts'])


def _verify_shared(out, objects):
    s = fl.Save(out)
    v = _view(s.text(SEC_INV))
    recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
    for o in objects:
        a, key = o['add'], o['key']
        sh, mh = a['shared'], a['model']
        rows = [r for r in v['vehicles'] if (r['cols'][V_KEY] & M32) == key]
        hits = [x for x in recs if isinstance(x, dict) and isinstance(x.get(K_REC_ID), int) and x[K_REC_ID] & M32 == key]
        if len(rows) != 1 or len(hits) != 1:
            raise fl.FeatureError('verify_failed')
        r, c = rows[0], rows[0]['cols']
        raw = _record_raw(hits[0])
        p = record_plate(raw) if raw else None
        kids = sorted(v['kids'].get(r['guid'], ()), key=lambda x: x['guid'])
        if r['item'] != MODELS[mh]['item'] or r['slot'] != SPOT[a['k']] or c[V_PARK] & M32 != SPOT[a['k']] or \
                c[V_PROP] & M32 != a['garage']['pid'] or c[V_BITS] != PARKED_BITS or c[V_OWNER] != 0 or \
                c[V_PRESET] & M32 != sh['build']['preset'] or c[V_B3] & M32 != sh['n1'] or c[V_A5] & M32 != sh['n2'] or \
                any(k['list'] != 1 or v['kids'].get(k['guid']) for k in kids) or _shared_rows(v, r) != list(sh['rows']) or \
                p is None or p[0] != 'garage' or p[2] != sh['plate'] or \
                tuple(record_words(raw) or ()) != tuple(sh['build']['parts']) or \
                struct.unpack_from('<II', raw, 16) != (sh['build']['spec'], mh):
            raise fl.FeatureError('verify_failed')


def read(b):
    s = fl.Save(b)
    out = {'feature': FEATURE, 'problem': None, 'risk': 'experimental', 'size': len(b), 'autosaveMax': AUTOSAVE_MAX,
           'itemLimit': ITEM_LIMIT, 'itemReserve': ITEM_RESERVE, 'itemMax': ITEM_BUDGET, 'itemHeadroom': ITEM_HEADROOM,
           'itemSeen': getattr(money, 'ITEM_SEEN', ITEM_BUDGET), 'maxVehicles': MAX_VEHICLES,
           'upgrades': {'supported': list(UPGRADE_ORDER),
                        'items': [{'id': k, 'label': UPGRADES[k]['label'], 'category': UPGRADES[k]['category'],
                                   'detail': UPGRADES[k]['detail']} for k in UPGRADE_ORDER],
                        'experimental': True, 'tested': True, 'why': UPGRADES_NOTE},
           'trunks': {'supported': 'the model\'s own size only', 'why': 'No game-written row gives a model another trunk size.'},
           'plates': {'length': PLATE_LEN, 'half': PLATE_HALF, 'gap': PLATE_GAP, 'chars': PLATE_CHARS, 'donor': plate_text(DONOR_BYTES)},
           'appNames': [{'hash': fl.hexid(h), 'text': en, 'list': 'first' if label.startswith('VEH_NAME_') else 'last'}
                        for label, h, en in vn.NAMES],
           'share': {'experimental': True, 'tested': True},
           'crashWarnText': CRASH_WARN_TEXT}
    out['standouts'] = []
    for (mh, preset), recipe in standout.offered():
        try:
            row = _standout_build(mh, preset, recipe)
        except fl.FeatureError:
            continue
        out['standouts'].append({'model': fl.hexid(mh), 'preset': fl.hexid(preset), 'name': row['name'],
                                 'bytes': row['bytes'], 'children': len(row['children']),
                                 'registered': bool(row['children'] and row['children'][0][1] == S_REGISTRATION),
                                 'plate': standout.PLATES.get((mh, preset)), 'image': standout.picture(mh, preset),
                                 'look': (mh, preset) in standout.CONFIG_LOOKS, 'config': standout.config(mh, preset),
                                 'game': (mh, preset) in standout.GAME, 'note': standout.note(mh, preset),
                                 'oversized': (mh, preset) in gvar.OVERSIZED,
                                 'mmParts': ''.join('%08x' % (w & 0xffffffff) for w in (recipe.get('parts') or ()) if isinstance(w, int)),
                                 'called': standout.called(mh, preset),
                                 'crashWarn': standout.called(mh, preset),
                                 **({'mission': fl.hexid(mi[0]), 'dropped': mi[1]}
                                    if (mi := standout.mission(mh, preset)) else {'mission': None, 'dropped': 0})})
    try:
        v = _view(s.text(SEC_INV))
        ctx = _context(s, v)
    except fl.FeatureError as e:
        out['problem'] = str(e)
        v = ctx = None
    owned_models = set()
    mod_models = set()
    if v is not None:
        taken = _taken(v)
        out['items'] = len(v['items'])
        out['itemsFree'] = max(0, _item_cap(len(v['items'])) - len(v['items']))
        vehicles = []
        main_garage = {(g['pid'], g['ambient']) for g in _garages(v)}
        try:
            recs = fl.payload(s.text(SEC_VEH), SEC_VEH)[K_RECORDS]
            recs_list = recs if isinstance(recs, list) else []
            cars = _plates(v, recs_list)
            ups = _upgrades(v, recs_list, cars)
            trackers = _car_trackers(v, recs_list)
            car_mods = _car_mods(v, recs_list, cars)
            car_sirens = _car_sirens(v, recs_list, cars)
            car_specs = _car_specs(v, recs_list, cars)
            car_drives = _car_drives(v, recs_list, cars)
        except (KeyError, ValueError, TypeError, money.SaveError):
            recs_list, cars, ups, trackers, car_mods, car_sirens, car_specs, car_drives = [], {}, {}, {}, {}, {}, {}, {}
        rec_by_id = {}
        for i, rec in enumerate(recs_list):
            if isinstance(rec, dict) and isinstance(rec.get(K_REC_ID), int):
                rec_by_id.setdefault(rec[K_REC_ID] & M32, []).append(i)
        tags = _untag_state(v, _record_numbers(s))
        for r in v['vehicles']:
            par = v['by_guid'].get(r['parent_guid'])
            mh_inv = next((m['hash'] for m in MODELS.values() if m['item'] == r['item']), None)
            owned_models.add(mh_inv)
            mh, modded, slot_model = _display_model(r, recs_list, rec_by_id)
            police_of = J(gp.POLICE_ITEMS[r['item']]) if mh_inv is None and r['item'] in gp.POLICE_ITEMS else None
            where = 'garage' if par is not None and par['slot'] == S_GARAGE else \
                'exclusive' if par is v['exclusive'] else 'impound' if r['cols'][V_IMPOUND] else 'storage'
            spot_id = None
            if where == 'garage':
                cont = v['by_guid'].get(par['parent_guid'])
                prop = v['by_guid'].get(cont['parent_guid']) if cont else None
                if prop is not None and PROPERTIES.get(prop['item'], {}).get('kind') == 'impound':
                    where = 'impound'
                elif prop is not None and r['slot'] in SPOT_INDEX:
                    spot_id = _spot_id(prop['item'], cont['slot'] == S_AMBIENT, SPOT_INDEX[r['slot']])
            elif r['cols'][V_PROP] and (r['cols'][V_PARK] & M32) in SPOT_INDEX:
                pid = r['cols'][V_PROP] & M32
                spot_id = _spot_id(pid, (pid, False) not in main_garage and (pid, True) in main_garage, SPOT_INDEX[r['cols'][V_PARK] & M32])
            storage = None
            if where == 'storage':
                pitem = par['item'] if par is not None else None
                storage = 'personal' if pitem == VEHICLE_STORAGE_PERSONAL else 'pool' if pitem == VEHICLE_STORAGE_POOL else 'other'
            serial = r['cols'][V_SERIAL] & M32
            tracked = bool(serial and serial in ctx['tracked_serials'])
            ow = r['cols'][V_OWNER] & M32
            owner = 'jason' if ow == OWNER_JASON else 'lucia' if ow == OWNER_LUCIA else None
            up = ups.get(r['guid'])
            m_info = MODELS.get(mh_inv) if mh_inv is not None else None
            installed_parts = _installed_parts(m_info['name'] if m_info else None, v['kids'].get(r['guid'], ()))
            label = (model_label(police_of) if police_of in MODELS else gp.POLICE_ITEMS[r['item']]) + ' (police)' \
                if police_of is not None else model_label(mh) if mh is not None else fl.hexid(r['item'])
            pvar = _police_variant(r, recs_list, rec_by_id)
            move_why = _move_why(v, r, main_garage, recs_list, rec_by_id)
            share_why = 'share_not_parked' if where != 'garage' or spot_id is None else \
                'read_only' if ':ambient' in spot_id or modded else 'vehicle_active' if tracked else \
                'share_no_record' if not (cars.get(r['guid']) or {}).get('key') else \
                'model_held_back' if mh_inv in HELD_BACK else 'share_edition_car' if mh_inv in EDITIONS else None
            if ANY_CAR:
                share_why = 'read_only' if modded else 'share_no_record' if not (cars.get(r['guid']) or {}).get('key') else \
                    'model_held_back' if mh_inv in HELD_BACK else None
            vehicles.append({'model': fl.hexid(mh) if mh is not None else None, 'item': fl.hexid(r['item']),
                             'label': label, 'where': where,
                             'storage': storage, 'guid': '%016x' % (r['guid'] & M64), 'tracked': tracked,
                             'modded': modded, 'slotModel': slot_model, 'owner': owner,
                             'ownedFlag': bool(r['cols'][V_BITS] & PARKED_BITS),
                             'policeOf': fl.hexid(police_of) if police_of is not None else None,
                             'policeLook': pvar is not None or _is_police_look(r, recs_list, rec_by_id),
                             'policeVariant': fl.hexid(pvar['key']) if pvar else None,
                             'policeVariantLabel': pvar['label'] if pvar else None,
                             'trackerKind': (trackers.get(r['guid']) or {}).get('kind'),
                             'trackerEdit': r['guid'] in trackers and trackers[r['guid']]['why'] is None,
                             'trackerWhy': trackers[r['guid']]['why'] if r['guid'] in trackers else None,
                             'trackerExp': r['guid'] in trackers and trackers[r['guid']]['why'] == 'parking',
                             'heldBack': HELD_BACK.get(mh_inv),
                             'tagged': r['guid'] in tags, 'untagEdit': tags.get(r['guid'], 'x') is None,
                             'untagWhy': tags.get(r['guid']) if r['guid'] in tags else None,
                             'property': fl.hexid(r['cols'][V_PROP]) if r['cols'][V_PROP] else None,
                             'spot': SPOT_INDEX.get(r['cols'][V_PARK] & M32), 'spotId': spot_id, 'record': bool(r['cols'][V_KEY]),
                             'key': (cars.get(r['guid']) or {}).get('key'), 'plate': (cars.get(r['guid']) or {}).get('plate'),
                             'plateWord': (cars.get(r['guid']) or {}).get('word'),
                             'plateEdit': bool(cars.get(r['guid'])) and cars[r['guid']]['why'] in PLATE_EDIT,
                             'plateWhy': (cars.get(r['guid']) or {'why': 'layout'})['why'],
                             'plateState': (cars.get(r['guid']) or {}).get('state', 'none'),
                             'plateTested': (cars.get(r['guid']) or {}).get('tested', True),
                             'plateReverts': (cars.get(r['guid']) or {}).get('reverts', False),
                             'upgradeEdit': bool(up) and not up['why'],
                             'upgradeWhy': (up or {'why': 'layout'})['why'],
                             'upgrades': {'installed': up['installed'], 'canAdd': up['canAdd'], 'blocked': up['blocked']} if up and not up['why'] else None,
                             'installedParts': installed_parts,
                             'modEdit': r['guid'] in car_mods and car_mods[r['guid']]['why'] is None,
                             'modWhy': (car_mods.get(r['guid']) or {'why': 'layout'})['why'],
                             'mods': _drive_view(_mods_view(car_mods.get(r['guid'])), car_drives.get(r['guid'])),
                             'sirenEdit': r['guid'] in car_sirens and car_sirens[r['guid']]['why'] is None,
                             'sirenWhy': (car_sirens.get(r['guid']) or {'why': 'layout'})['why'],
                             'siren': _siren_view(car_sirens.get(r['guid'])),
                             'policeSpec': bool((car_specs.get(r['guid']) or {}).get('police')),
                             'specEdit': (car_specs.get(r['guid']) or {'why': 'layout'})['why'] is None,
                             'specWhy': (car_specs.get(r['guid']) or {'why': 'layout'})['why'],
                             'specTested': (car_specs.get(r['guid']) or {}).get('model') in POLICE_SPEC_PS5,
                             'ownerEdit': bool(r['cols'][V_PROP]) and (r['cols'][V_PARK] & M32) in SPOT_INDEX
                             and not r['cols'][V_IMPOUND] and ow in OWNER_LABEL,
                             'moveEdit': move_why is None, 'moveWhy': move_why,
                             'moveStandard': (r['cols'][V_PRESET] & M32) in standout.BY_PRESET,
                             'appName': vn.text(r['cols'][V_B3], r['cols'][V_A5]),
                             'nameWords': [fl.hexid(r['cols'][V_B3] & M32), fl.hexid(r['cols'][V_A5] & M32)],
                             'shareable': share_why is None, 'shareWhy': share_why})
            if mh is not None:
                mod_models.add(mh)
        out['vehicles'] = vehicles
        out['untag'] = {'count': sum(1 for x in tags.values() if x is None), 'experimental': True, 'tested': False}
        spots = []
        for g in _garages(v):
            for k in range(g['capacity']):
                spots.append({'id': _spot_id(g['pid'], g['ambient'], k), 'property': fl.hexid(g['pid']), 'label': property_label(g['pid']),
                              'garage': 'garage_0%d' % g['capacity'], 'ambient': g['ambient'], 'index': k,
                              'free': (g['pid'], g['ambient'], k) not in taken,
                              'experimental': g['ambient']})
        out['spots'] = spots
        if ANY_CAR:
            planned = [pid for pid in PROPERTIES if pid not in v['owned'] and PROPERTIES[pid]['kind'] != 'impound']
            out['plannedSpots'] = [{'id': _spot_id(g['pid'], g['ambient'], k), 'property': fl.hexid(g['pid']),
                                    'label': property_label(g['pid']), 'ambient': g['ambient'], 'index': k, 'free': True,
                                    'experimental': g['ambient']}
                                   for g in _garages(v, planned) if g['row'] is None for k in range(g['capacity'])]
        out['freeSpots'] = sum(1 for x in spots if x['free'] and not x['experimental'])
        st = fl.Stats(s.text(fl.STATS))
        po = st.value('propertiesowned')
        rule = sum(1 for pid in v['owned'] if pid in PROPERTIES and PROPERTIES[pid]['counted'])
        out['propertiesOwned'] = {'value': po, 'rule': rule, 'consistent': po == rule}
    props = []
    for pid, p in PROPERTIES.items():
        o = v['owned'].get(pid) if v else None
        st_ = (ctx['unlock'].get(pid) or [None])[0] if ctx else None
        props.append({'id': fl.hexid(pid), 'kind': p['kind'], 'label': property_label(pid), 'name': p['name'],
                      'owned': o is not None, 'layoutOk': o['shape_ok'] if o else None,
                      'experimental': p['kind'] in EXPERIMENTAL_KINDS, 'layout': p['layout'],
                      'garages': [{'garage': 'garage_0%d' % GARAGES[c[3]], 'ambient': c[1] == S_AMBIENT}
                                  for c in p['containers'] if c[3] in GARAGES],
                      'catalog': st_[3] if st_ else None, 'counted': p['counted'], 'sold': p['sold'],
                      'storyGiven': p['storyGiven']})
    out['properties'] = props
    cat = []
    police = set(police_models())
    for mh, m in MODELS.items():
        if mh in HELD_BACK:
            continue
        d = _donor(mh, False)
        child_rows = _vehicle_child_rows(mh)
        cat.append({'model': fl.hexid(mh), 'name': m['name'], 'label': m['label'], 'class': m['class'], 'tag': m['tag'],
                    'seen': m['seen'], 'trunk': m['trunk'], 'edition': m['edition'] or None, 'reason': m['reason'],
                    'editionMissing': bool(m['tag'] == 'edition' and m['edition'] and v is not None
                                           and not _has_edition(v, m['edition'])),
                    'owned': mh in owned_models, 'special': mh in SPECIAL_VEHICLES and d is not None,
                    'noRecord': _record_mode({'model': mh, 'edition': False, 'record': 'auto'}) == 'none',
                    'childRows': len(child_rows),
                    'policeLook': mh in police,
                    'policeRows': len(_written_child_rows(mh, True)) if mh in police else None,
                    'policeBytes': _police_build(mh)['bytes'] if mh in police else None,
                    'policeVariants': [{'id': fl.hexid(x['key']), 'label': x['label'], 'ps5': x['ps5'],
                                        'rows': len(_written_child_rows(mh, True, x['key'])),
                                        'bytes': _police_build(mh, x['key'])['bytes'],
                                        'stripped': [n for n, _ in x['stripped'] if n != 'marker'],
                                        'roofBar': list(x['roof_bar']), 'slicktop': x['slicktop'], 'kind': x['kind'],
                                        'config': x['config'], 'standout': x['preset'] is not None,
                                        'unmarked': bool(x.get('unmarked')), 'experimental': bool(x.get('experimental'))}
                                       for x in gpv.of_model(mh) if _police_build(mh, x['key']) is not None],
                    'registered': any(slot == S_REGISTRATION for _, slot, _ in child_rows),
                    'policeSpec': mh in POLICE_SPEC and d is not None, 'policeSpecTested': mh in POLICE_SPEC_PS5,
                    'gameBuild': bool(d and d.get('source') == 'gamedata'),
                    'gameBuildConfig': d.get('configNumber') if d and d.get('source') == 'gamedata' else None,
                    'donor': {'source': d['source'], 'words': d['words'], 'bytes': d['bytes'], 'upgrades': list(d['upgrades']),
                              'note': d['note']} if d else None,
                    'editionCar': EDITIONS[mh]['edition'] if mh in EDITIONS else None,
                    'callable': mh in CALLABLE and d is not None, 'slotCar': mh in SLOT_CARS,
                    'crashWarn': mh in CRASH_WARN_MODELS, 'crashWarnSpec': mh in CRASH_WARN_POLICE_SPEC,
                    'armed': {'config': garm.ARMED[mh]['configNumber'],
                              'weapons': [fl.hexid(w) for w in garm.ARMED[mh]['weapons']]}
                             if mh in garm.ARMED and mh in CALLABLE and d is not None else None})
    out['catalogue'] = cat
    out['slotDefault'] = fl.hexid(SLOT_DEFAULT)
    out['mods'] = dict(mod_catalogue(sorted(mod_models)),
                       addModels=[c['model'] for c in cat if not c['noRecord'] and not c['edition'] and gmods.slots(int(c['model'], 16))])
    out['sirens'] = {'experimental': True, 'tested': False,
                     'options': [{'hash': fl.hexid(h), 'name': name} for h, name in gp.ROOF_BARS],
                     'departments': dict(gpk.DEPARTMENTS),
                     'kits': {fl.hexid(mh): {'sound': fl.hexid(k['sound'][0]) if k['sound'] else None,
                                             'liveries': [{'hash': fl.hexid(w), 'departments': list(ds)} for w, ds in k['liveries']],
                                             'lights': [{'hash': fl.hexid(w), 'colours': col, 'patterns': n, 'departments': list(ds)}
                                                        for w, col, n, ds in k['lights']]}
                              for mh, k in gpk.MODELS.items()}}
    out['policeLooks'] = police_looks()
    out['special'] = [{'model': fl.hexid(mh), 'tested': mh in SPECIAL_PS5_TESTED}
                      for mh in SPECIAL_VEHICLES if _donor(mh, False) is not None]
    eds = []
    for mh, e in EDITIONS.items():
        have = v is not None and any(r['slot'] == e['slot'] and v['by_guid'].get(r['parent_guid']) is v['exclusive'] for r in v['vehicles'])
        eds.append({'model': fl.hexid(mh), 'name': e['model'], 'label': model_label(mh), 'edition': e['edition'],
                    'garage': fl.hexid(e['garage']), 'garageLabel': property_label(e['garage']), 'owned': have,
                    'donor': bool(e['donor']),
                    'experimental': mh in EDITION_EXPERIMENTAL,
                    'garageOnly': mh in EDITION_GARAGE_ONLY})
    out['editionCars'] = eds
    out['tags'] = dict(Counter(m['tag'] for m in MODELS.values()))
    out['tracker'] = gt.read(b)
    return out


def fill_plan(b, models=None, unseen=False):
    r = read(b)
    if r.get('problem'):
        raise fl.FeatureError(r['problem'])
    want = None if models is None else {_hexid(x, 'bad_request') for x in models}
    owned = {c['model'] for c in r['catalogue'] if c['owned']}
    room = min(r['freeSpots'], MAX_VEHICLES - len(r['vehicles']))
    ranked = []
    for c in r['catalogue']:
        mh = int(c['model'], 16)
        if c['owned'] or c['special'] or c['tag'] == 'edition' or (want is not None and mh not in want):
            continue
        if (c['tag'] == 'garage_unseen' or c['noRecord'] or c['gameBuild']) and not unseen:
            continue
        ranked.append((0 if c['donor'] and (c['donor']['source'] == 'native' or not c['donor']['upgrades']) else 1 if c['donor'] else 2, c['label'], c['model']))
    ranked.sort()
    picks = ranked[:max(0, room)]
    return {'add': [{'model': m} for _, _, m in picks], 'left': len(ranked) - len(picks), 'room': max(0, room),
            'withRecord': sum(1 for k, _, _ in picks if k < 2), 'owned': len(owned)}
