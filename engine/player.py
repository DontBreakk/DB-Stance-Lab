# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
import math
import re

import featurelib as fl
import jsonedit as je
import money

FEATURE = 'player'
CHAR, LOOKS = 0x22a87829, 0x9653b39d
K_SETS, K_NAME, K_ATTRS, K_PROFILE = '$0xdad204f6', '$0xacec22be', '$0x749dbb9e', '$0x177caa16'
K_REL, K_REL_CAP, K_REL_LOW, K_REL_LEVEL = '$0xab1347a3', '$0x41319109', '$0xe32a3fbf', '$0x650b110b'
K_REL_OFF, K_REL_LOCKED = '$0xa166f47a', '$0x5a51aa09'
K_OUTFITS, K_PARTS, K_ARMOUR, K_MAX, K_PART_FLAG, K_CACHED = ('$0x32fe6867', '$0x5e8a4ee1', '$0x45b925e3', '$0x9f8e2fa0',
                                                              '$0x8034969a', '$0x65be54f8')
K_ACTIVE, K_SAVED, K_KITS, K_KIT = '$0x6a7e136d', '$0x05d6ce7c', '$0xfb5bb20d', '$0x65121749'
K_KIT_STATE, KIT_BASE = '$0x3eaddcd7', 0x44e21c90
K_INVENTORIES, K_INVENTORY_ID, K_WARDROBE = '$0x789bdd41', '$0x3e226822', money.K_SUBLISTS[2]
CHARACTERS = (('lucia', 'Lucia'), ('jason', 'Jason'))
NAME = dict(CHARACTERS)
SET_NAME = {'lucia': fl.joaat('lucia'), 'jason': fl.joaat('jason')}
OUTFIT_KEY = {'lucia': fl.joaat('player_lucia'), 'jason': fl.joaat('player_jason')}
INVENTORY_ID = {'lucia': 0xc0000002, 'jason': 0xc0000003}
VEST = {'lucia': fl.joaat('garment_s01_armortorsomilitary_fr1_000_001'),
        'jason': fl.joaat('garment_s01_armortorsomilitary_mr1_000_001')}
VEST_SLOT = fl.joaat('slotid_wardrobe_armor_torso')
N_ATTRS = 37
METER_SLOT, METER_FULL = 24, 100
SKILL_SLOTS = (9, 10, 13, 15, 19, 20, 35)
SKILL_MIN, SKILL_MAX = 1, 99
SKILL_CHOICES = (60, 99)
CAPACITY_SLOTS, METER_SLOTS = (0, 1, 2, 3, 30, 31, 32, 33), (17, 23)
BODY_SLOTS = (14, 29)
NEVER = CAPACITY_SLOTS + METER_SLOTS + BODY_SLOTS
PROFILE_MIN, PROFILE_MAX, PROFILE_NEW_GAME = -100.0, 4.0, -25.0
K_PROFILE_LEVEL = '$0x5a5b3473'
PROFILE_FORCE_LEVEL = 0
PROFILE_LEVEL_MIN, PROFILE_LEVEL_MAX = 0, 3
PROFILES = (('professional', 'Professional', 4.0, 0, (4.0, PROFILE_MAX), True),
            ('hardened', 'Hardened', -25.0, 0, (-27.0, -24.2), True),
            ('violent', 'Violent', -55.0, 0, None, False),
            ('psycho', 'Psycho', -100.0, 0, None, False),
            ('psycho_breaking', 'Psycho (Breaking Point)', -100.0, 2, None, False),
            ('irredeemable', 'Irredeemable', -100.0, 3, None, False))
REL_FORCE_LEVEL = 4
N_PARTS, VEST_PART, VEST_ARMOUR = 6, 1, 150.0
KEYS = ('lucia', 'jason', 'relationship', 'relationshipForce')
CHAR_KEYS = ('meter', 'skills', 'profile', 'profileLevel', 'profileForce', 'vest', 'wearVest', 'removeVest')
STORY_LIMIT = 'set by the story to limit the relationship'
PROFILE_LEVEL_UNKNOWN = 'the criminal profile\'s breaking points (3: Irredeemable): use the World tab'
CAPACITY_SET = 'use the World tab'
METER_RUNNING = 'the game updates this as you play'
REL_LOCKED = 'the story has locked the relationship at this point'
REL_OFF = 'the story has switched the relationship off at this point'

_INT = re.compile(rb'-?(?:0|[1-9][0-9]*)')
_FLOAT = re.compile(rb'-?[0-9]+\.[0-9]+')
_HASH = re.compile(rb'"0x([0-9a-fA-F]{8})"')


def _spans(t, s):
    m = fl.members(t, s)
    d = {k: (vs, ve) for k, vs, ve in m}
    if len(d) != len(m):
        raise fl.FeatureError('layout_changed')
    return d


def _hash_of(t, span):
    vs, ve = span
    if t[vs] == ord('{'):
        m = _spans(t, vs)
        if set(m) != {'$data'}:
            return None
        vs, ve = m['$data']
    g = _HASH.fullmatch(t[vs:ve])
    return int(g.group(1), 16) if g else None


def _root(t):
    s, _ = fl.walk(t, fl.CODE, fl.key(CHAR))
    return _spans(t, s)


def _sets(t, root):
    if K_SETS not in root or t[root[K_SETS][0]] != ord('['):
        raise fl.FeatureError('attributes_layout')
    who_of = {h: who for who, h in SET_NAME.items()}
    out = {}
    for es, _ in fl.elements(t, root[K_SETS][0]):
        if t[es] != ord('{'):
            raise fl.FeatureError('attributes_layout')
        m = _spans(t, es)
        who = who_of.get(_hash_of(t, m[K_NAME])) if K_NAME in m else None
        if who is None:
            continue
        if who in out:
            raise fl.FeatureError('attributes_layout')
        out[who] = m
    if set(out) != set(SET_NAME):
        raise fl.FeatureError('attributes_layout')
    return out


def _attributes(t, m):
    if K_ATTRS not in m or t[m[K_ATTRS][0]] != ord('{'):
        raise fl.FeatureError('attributes_layout')
    obj = m[K_ATTRS][0]
    om = _spans(t, obj)
    if t[slice(*om.get('$content', (0, 0)))] != b'"int_array"':
        raise fl.FeatureError('attributes_layout')
    _, toks = fl.typed_values(t, obj)
    if len(toks) != N_ATTRS or not all(_INT.fullmatch(x) for x in toks):
        raise fl.FeatureError('attributes_layout')
    return obj, toks


def _profile(t, m):
    if K_PROFILE not in m or not _FLOAT.fullmatch(t[slice(*m[K_PROFILE])]):
        raise fl.FeatureError('layout_changed')
    return m[K_PROFILE], t[slice(*m[K_PROFILE])]


def _relationship(t, root):
    out = {}
    for k, name in ((K_REL, 'value'), (K_REL_LOW, 'lowerCap'), (K_REL_CAP, 'cap'), (K_REL_LEVEL, 'level')):
        tok = t[slice(*root[k])] if k in root else b''
        if not _INT.fullmatch(tok):
            raise fl.FeatureError('layout_changed')
        out[name] = int(tok)
    for k, name in ((K_REL_LOCKED, 'locked'), (K_REL_OFF, 'disabled')):
        tok = t[slice(*root[k])] if k in root else b''
        if tok not in (b'true', b'false'):
            raise fl.FeatureError('layout_changed')
        out[name] = tok == b'true'
    if out['lowerCap'] > out['cap']:
        raise fl.FeatureError('layout_changed')
    return out, root[K_REL]


def _rel_problem(r):
    return 'relationship_disabled' if r['disabled'] else 'relationship_locked' if r['locked'] else None


def _in_outfit(t, m, vest):
    try:
        if K_ACTIVE not in m or K_SAVED not in m:
            return None
        active = _hash_of(t, m[K_ACTIVE])
        recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                if '$key' in r and _hash_of(t, r['$key']) == active]
        if active is None or len(recs) != 1 or K_KITS not in recs[0]:
            return None
        kits = [_spans(t, ks) for ks, _ in fl.elements(t, recs[0][K_KITS][0])]
        return any(K_KIT in k and _hash_of(t, k[K_KIT]) == vest for k in kits)
    except fl.FeatureError:
        return None


def _outfits(t):
    s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
    if t[s] != ord('['):
        raise fl.FeatureError('layout_changed')
    who_of = {h: who for who, h in OUTFIT_KEY.items()}
    out = {}
    for es, _ in fl.elements(t, s):
        if t[es] != ord('{'):
            raise fl.FeatureError('layout_changed')
        m = _spans(t, es)
        who = who_of.get(_hash_of(t, m['$key'])) if '$key' in m else None
        if who is None:
            continue
        if who in out or K_PARTS not in m or K_CACHED not in m or t[m[K_PARTS][0]] != ord('['):
            raise fl.FeatureError('layout_changed')
        parts = []
        for ps, _ in fl.elements(t, m[K_PARTS][0]):
            if t[ps] != ord('{'):
                raise fl.FeatureError('layout_changed')
            pm = _spans(t, ps)
            if set(pm) != {K_ARMOUR, K_MAX, K_PART_FLAG}:
                raise fl.FeatureError('layout_changed')
            parts.append(pm)
        out[who] = {'parts': parts, 'cached': m[K_CACHED], 'inOutfit': _in_outfit(t, m, VEST[who])}
    return out


def _vest_state(t, o, owns, on):
    if not o or len(o['parts']) != N_PARTS:
        return 'unknown', None, None
    vals = []
    for pm in o['parts']:
        a, mx, flag = (t[slice(*pm[k])] for k in (K_ARMOUR, K_MAX, K_PART_FLAG))
        if not (_FLOAT.fullmatch(a) and _FLOAT.fullmatch(mx)) or flag not in (b'true', b'false'):
            return 'unknown', None, None
        vals.append((float(a), float(mx), flag == b'true'))
    cached = t[slice(*o['cached'])]
    armour, top = sum(v[0] for v in vals), sum(v[1] for v in vals)
    if cached not in (b'true', b'false') or on is None or o['inOutfit'] is None or on != o['inOutfit']:
        return 'unknown', armour, top
    kept = any(v[0] or v[1] for v in vals)
    if on:
        return ('worn' if kept else 'unknown'), armour, top
    if kept:
        return 'stored', armour, top
    if cached == b'true' or any(v[2] for v in vals):
        return 'unknown', armour, top
    return ('can_add' if owns else 'no_vest'), armour, top


def _vests(inv_txt):
    invs = json.loads(inv_txt)[fl.CODE][fl.key(money.SEC_INV)][K_INVENTORIES]
    out = dict.fromkeys(INVENTORY_ID, (False, False))
    for inv in invs:
        iid = inv.get(K_INVENTORY_ID)
        who = next((w for w, i in INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who:
            w = inv.get(K_WARDROBE) or {}
            items, slots, flags = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
            vest = [i for i, x in enumerate(items) if isinstance(x, int) and x & fl.M32 == VEST[who]]
            rows = [i for i in vest if i < len(slots) and isinstance(slots[i], int) and slots[i] & fl.M32 == VEST_SLOT]
            known = all(i < len(flags) and isinstance(flags[i], bool) for i in rows)
            out[who] = (bool(vest), any(flags[i] for i in rows) if known else None)
    return out


def _vest_rows(inv_txt):
    out = dict.fromkeys(INVENTORY_ID, None)
    try:
        invs = json.loads(inv_txt)[fl.CODE][fl.key(money.SEC_INV)][K_INVENTORIES]
    except (KeyError, ValueError, TypeError):
        return out
    for nth, inv in enumerate(invs):
        iid = inv.get(K_INVENTORY_ID) if isinstance(inv, dict) else None
        who = next((w for w, i in INVENTORY_ID.items() if isinstance(iid, int) and iid & fl.M32 == i), None)
        if who is None:
            continue
        w = inv.get(K_WARDROBE) or {}
        items, slots, flags = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
        for i, x in enumerate(items):
            if (isinstance(x, int) and x & fl.M32 == VEST[who] and i < len(slots) and isinstance(slots[i], int)
                    and slots[i] & fl.M32 == VEST_SLOT and i < len(flags) and isinstance(flags[i], bool)):
                out[who] = (nth, i)
                break
    return out


def _vest_kit(who):
    return ('{"%s":{"$data":"0x%08x"},"%s":{"$data":"0x%08x"}}' % (K_KIT, VEST[who], K_KIT_STATE, KIT_BASE)).encode()


def _active_kits(t, who):
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        if t[s] != ord('['):
            return None
        for es, _ in fl.elements(t, s):
            if t[es] != ord('{'):
                return None
            m = _spans(t, es)
            if '$key' not in m or _hash_of(t, m['$key']) != OUTFIT_KEY[who]:
                continue
            if K_ACTIVE not in m or K_SAVED not in m:
                return None
            active = _hash_of(t, m[K_ACTIVE])
            recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                    if '$key' in r and _hash_of(t, r['$key']) == active]
            if active is None or len(recs) != 1 or K_KITS not in recs[0]:
                return None
            ks, ke = recs[0][K_KITS]
            if t[ks] != ord('['):
                return None
            present = any(K_KIT in k and _hash_of(t, k[K_KIT]) == VEST[who]
                          for k in (_spans(t, e) for e, _ in fl.elements(t, ks)))
            return (ks, ke), present
        return None
    except fl.FeatureError:
        return None


def _vest_garments():
    import items
    return items.VEST_GARMENTS


def _active_outfit_kits(t, who):
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        if t[s] != ord('['):
            return None
        for es, _ in fl.elements(t, s):
            if t[es] != ord('{'):
                return None
            m = _spans(t, es)
            if '$key' not in m or _hash_of(t, m['$key']) != OUTFIT_KEY[who]:
                continue
            if K_ACTIVE not in m or K_SAVED not in m or t[m[K_SAVED][0]] != ord('['):
                return None
            active = _hash_of(t, m[K_ACTIVE])
            recs = [r for r in (_spans(t, rs) for rs, _ in fl.elements(t, m[K_SAVED][0]))
                    if '$key' in r and _hash_of(t, r['$key']) == active]
            if active is None or len(recs) != 1 or K_KITS not in recs[0] or t[recs[0][K_KITS][0]] != ord('['):
                return None
            ks, ke = recs[0][K_KITS]
            els = fl.elements(t, ks)
            names = []
            for a, _ in els:
                if t[a] != ord('{'):
                    return None
                km = _spans(t, a)
                names.append(_hash_of(t, km[K_KIT]) if K_KIT in km else None)
            return (ks, ke), els, names
        return None
    except fl.FeatureError:
        return None


def _armour_off(lt, who, outfit):
    if not outfit or len(outfit['parts']) != N_PARTS:
        raise fl.FeatureError('armour_layout')
    swaps, armour = [], 0.0
    zero = b'%.6f' % 0.0
    for pm in outfit['parts']:
        if lt[slice(*pm[K_PART_FLAG])] != b'false':
            raise fl.FeatureError('armour_layout')
        for k in (K_ARMOUR, K_MAX):
            tok = lt[slice(*pm[k])]
            if not _FLOAT.fullmatch(tok):
                raise fl.FeatureError('armour_layout')
            if k == K_ARMOUR:
                armour += float(tok)
            if float(tok) != 0.0:
                swaps.append((pm[k], tok, zero))
    cached = lt[slice(*outfit['cached'])]
    if cached not in (b'true', b'false'):
        raise fl.FeatureError('armour_layout')
    if cached == b'true':
        swaps.append((outfit['cached'], cached, b'false'))
    kits = _active_outfit_kits(lt, who)
    if kits is None:
        raise fl.FeatureError('armour_layout')
    (ks, ke), els, names = kits
    vests = _vest_garments()
    in_outfit = any(n in vests for n in names)
    if in_outfit:
        kept = [lt[a:z] for (a, z), n in zip(els, names) if n not in vests]
        swaps.append(((ks, ke), lt[ks:ke], b'[' + b','.join(kept) + b']'))
    return swaps, {'armour': armour, 'inOutfit': in_outfit}


def _parsed_hash(x):
    if isinstance(x, dict):
        x = x.get('$data')
    if isinstance(x, str) and x[:2] == '0x':
        return int(x, 16)
    return x & fl.M32 if isinstance(x, int) else None


def _looks_expected(old_lt, whos):
    import copy
    exp = copy.deepcopy(fl.payload(old_lt, LOOKS))
    vests = _vest_garments()
    for ent in exp[K_OUTFITS]:
        who = next((w for w, h in OUTFIT_KEY.items() if _parsed_hash(ent.get('$key')) == h), None)
        if who not in whos:
            continue
        for part in ent[K_PARTS]:
            part[K_ARMOUR] = 0.0
            part[K_MAX] = 0.0
        ent[K_CACHED] = False
        active = _parsed_hash(ent[K_ACTIVE])
        for rec in ent[K_SAVED]:
            if _parsed_hash(rec.get('$key')) == active:
                rec[K_KITS] = [k for k in rec[K_KITS] if _parsed_hash(k.get(K_KIT)) not in vests]
    return exp


def _remove_vests(s, whos, log):
    import items
    inv_txt, lt = s.text(money.SEC_INV), s.text(LOOKS)
    try:
        outfits = _outfits(lt)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout') from e
    swaps, info = [], {}
    for who in whos:
        sw, info[who] = _armour_off(lt, who, outfits.get(who))
        info[who]['changes'] = len(sw)
        swaps += sw
    inv2, removed = items.remove_vests(inv_txt, whos)
    lt2 = lt
    for (vs, ve), old, new in sorted(swaps, key=lambda x: -x[0][0]):
        if lt2[vs:ve] != old:
            raise fl.FeatureError('verify_failed')
        lt2 = lt2[:vs] + new + lt2[ve:]
    if lt2 != lt:
        if fl.payload(lt2, LOOKS) != _looks_expected(lt, whos):
            raise fl.FeatureError('verify_failed')
    outfits2, vests2 = _outfits(lt2), _vests(inv2)
    for who in whos:
        if _vest_state(lt2, outfits2.get(who), *vests2[who])[0] != 'no_vest':
            raise fl.FeatureError('verify_failed')
    for who, name in CHARACTERS:
        if who not in whos:
            continue
        r = removed.get(who, {})
        if not r and not info[who]['changes']:
            continue
        log.append({'what': 'world', 'label': 'Body armour removed (%s)' % name, 'from': r.get('vests', 0), 'to': 0,
                    'character': who, 'vests': r.get('vests', 0), 'worn': bool(r.get('worn')) or info[who]['inOutfit'],
                    'locker': r.get('locker', 0), 'armour': info[who]['armour'], 'items': r.get('items')})
    if inv2 != inv_txt:
        s.set_text(money.SEC_INV, inv2)
    if lt2 != lt:
        s.set_text(LOOKS, lt2)


def profile_tier(v, level=0):
    if level is not None and level >= PROFILE_LEVEL_MAX:
        return 'irredeemable'
    if level:
        return 'psycho_breaking'
    if v is None:
        return None
    for key, _, score, lv, seen, _ in PROFILES:
        if lv != 0:
            continue
        if seen is not None and seen[0] <= v <= seen[1]:
            return key
        if seen is None and fl.f32(v) == fl.f32(score):
            return key
    return None


def read(b):
    s = fl.Save(b)
    t, lt = s.text(CHAR), s.text(LOOKS)
    root, sets, set_problem = None, None, 'attributes_layout'
    try:
        root = _root(t)
        sets, set_problem = _sets(t, root), None
    except fl.FeatureError as e:
        set_problem = str(e)
    try:
        outfits = _outfits(lt)
    except fl.FeatureError:
        outfits = {}
    try:
        inv_txt = s.text(money.SEC_INV)
        vests, rows = _vests(inv_txt), _vest_rows(inv_txt)
    except (KeyError, ValueError, TypeError, IndexError, AttributeError):
        vests, rows, inv_txt = {}, {}, None
    try:
        import items
        vest_rows = items.vest_status(inv_txt) if inv_txt is not None else {}
    except (fl.FeatureError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        vest_rows = {}
    chars = []
    for who, name in CHARACTERS:
        c = {'key': who, 'name': name, 'meter': None, 'skills': None, 'profile': None, 'profileTier': None, 'profileLevel': None, 'profileHeld': False,
             'attributesProblem': set_problem}
        if sets:
            try:
                _, toks = _attributes(t, sets[who])
                c['meter'] = int(toks[METER_SLOT])
                c['skills'] = [int(toks[i]) for i in SKILL_SLOTS]
            except fl.FeatureError as e:
                c['attributesProblem'] = str(e)
            lv = t[slice(*sets[who][K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in sets[who] else b''
            c['profileLevel'] = int(lv) if _INT.fullmatch(lv) else None
            c['profileHeld'] = c['profileLevel'] is not None and c['profileLevel'] != PROFILE_FORCE_LEVEL
            try:
                c['profile'] = float(_profile(t, sets[who])[1])
                c['profileTier'] = profile_tier(c['profile'], c['profileLevel'])
            except fl.FeatureError:
                pass
        owns, on = vests.get(who, (None, None))
        state, armour, top = _vest_state(lt, outfits.get(who), bool(owns), on)
        can_wear = state in ('can_add', 'stored') and rows.get(who) is not None
        c['vest'] = {'state': state, 'armour': armour, 'max': top, 'owned': owns, 'canWear': can_wear}
        vr = vest_rows.get(who) or {'problem': 'armour_layout'}
        problem = vr.get('problem')
        if problem is None:
            try:
                sw, _ = _armour_off(lt, who, outfits.get(who))
                anything = vr['vests'] or sw
            except fl.FeatureError as e:
                problem, anything = str(e), state != 'no_vest'
        else:
            anything = state != 'no_vest'
        c['vest'].update({'vests': vr.get('vests'), 'locker': vr.get('locker'), 'worn': vr.get('worn'),
                          'canRemove': problem is None and bool(anything), 'removeProblem': problem if anything else None})
        chars.append(c)
    rel = {'problem': 'layout_changed'}
    if root is not None:
        try:
            rel, _ = _relationship(t, root)
            rel['problem'] = _rel_problem(rel)
        except fl.FeatureError as e:
            rel = {'problem': str(e)}
    return {'feature': FEATURE, 'characters': chars, 'relationship': rel,
            'meterSlot': METER_SLOT, 'meterFull': METER_FULL, 'skillSlots': list(SKILL_SLOTS), 'skillMin': SKILL_MIN,
            'skillMax': SKILL_MAX, 'skillChoices': list(SKILL_CHOICES), 'profileMin': PROFILE_MIN,
            'profileMax': PROFILE_MAX, 'profileNewGame': PROFILE_NEW_GAME, 'vestArmour': VEST_ARMOUR,
            'profiles': [{'key': k, 'name': n, 'value': v, 'level': lv, 'seen': list(r) if r else [], 'tested': tested}
                         for k, n, v, lv, r, tested in PROFILES],
            'profileLevelMin': PROFILE_LEVEL_MIN, 'profileLevelMax': PROFILE_LEVEL_MAX,
            'relationshipForceLevel': REL_FORCE_LEVEL, 'profileForceLevel': PROFILE_FORCE_LEVEL,
            'risk': {'profileForce': 'experimental', 'profileLevel': 'experimental', 'meter': 'caution',
                     'skills': 'experimental', 'profile': {'jason': 'tested', 'lucia': 'experimental'},
                     'relationship': 'tested',
                     'vest': 'tested', 'wearVest': 'experimental', 'removeVest': 'tested'}}


def _number(v, whole):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise fl.FeatureError('bad_value')
    if whole:
        if isinstance(v, float) and not v.is_integer():
            raise fl.FeatureError('bad_value')
        return int(v)
    return float(v)


def _checked(edit):
    if not isinstance(edit, dict) or set(edit) - set(KEYS):
        raise fl.FeatureError('bad_request')
    out = {}
    for who in SET_NAME:
        c = edit.get(who)
        if c is None:
            continue
        if not isinstance(c, dict) or set(c) - set(CHAR_KEYS):
            raise fl.FeatureError('bad_request')
        cc = {}
        if c.get('meter') is not None:
            if c['meter'] != 'full':
                raise fl.FeatureError('bad_request')
            cc['meter'] = METER_FULL
        if c.get('skills') is not None:
            cc['skills'] = _number(c['skills'], True)
            if not SKILL_MIN <= cc['skills'] <= SKILL_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profile') is not None:
            cc['profile'] = _number(c['profile'], False)
            if not PROFILE_MIN <= cc['profile'] <= PROFILE_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profileLevel') is not None:
            cc['profileLevel'] = _number(c['profileLevel'], True)
            if not PROFILE_LEVEL_MIN <= cc['profileLevel'] <= PROFILE_LEVEL_MAX:
                raise fl.FeatureError('out_of_range')
        if c.get('profileForce') is not None:
            if c['profileForce'] is not True:
                raise fl.FeatureError('bad_request')
            if cc.get('profileLevel'):
                raise fl.FeatureError('bad_request')
            cc['profileForce'] = True
        if c.get('vest') is not None:
            if c['vest'] is not True:
                raise fl.FeatureError('bad_request')
            cc['vest'] = True
        if c.get('wearVest') is not None:
            if c['wearVest'] is not True:
                raise fl.FeatureError('bad_request')
            cc['wearVest'] = True
        if c.get('removeVest') is not None:
            if c['removeVest'] is not True or cc.get('vest') or cc.get('wearVest'):
                raise fl.FeatureError('bad_request')
            cc['removeVest'] = True
        out[who] = cc
    if edit.get('relationship') is not None and edit.get('relationshipForce') is not None:
        raise fl.FeatureError('bad_request')
    if edit.get('relationshipForce') is not None:
        if edit['relationshipForce'] is not True:
            raise fl.FeatureError('bad_request')
        out['relationshipForce'] = True
    if edit.get('relationship') is not None:
        out['relationship'] = _number(edit['relationship'], True)
    return out


def _zero(tok):
    return bool(_FLOAT.fullmatch(tok)) and float(tok) == 0.0


def profile_token(v):
    v = fl.f32(v)
    return b'%.6f' % (v if v else 0.0)


def apply(b, edit):
    edit = _checked(edit)
    s = fl.Save(b)
    t = s.text(CHAR)
    log = []
    for who, name in CHARACTERS:
        c = edit.get(who) or {}
        want = {}
        if c.get('meter'):
            want[METER_SLOT] = c['meter']
        if c.get('skills') is not None:
            want.update((i, c['skills']) for i in SKILL_SLOTS)
        if want:
            obj, toks = _attributes(t, _sets(t, _root(t))[who])
            raised = [(i, int(toks[i]), v) for i, v in sorted(want.items()) if v > int(toks[i])]
            for i, old, v in raised:
                t = fl.typed_set(t, obj, i, toks[i], b'%d' % v)
            if any(i == METER_SLOT for i, _, _ in raised):
                old = next(o for i, o, _ in raised if i == METER_SLOT)
                log.append({'what': 'world', 'label': 'Special meter (%s)' % name, 'from': old, 'to': METER_FULL})
            skills = [(i, o, v) for i, o, v in raised if i in SKILL_SLOTS]
            if skills:
                log.append({'what': 'world', 'label': 'Skills (%s)' % name, 'from': min(o for _, o, _ in skills),
                            'to': c['skills'], 'slots': [i for i, _, _ in skills]})
        if c.get('profileForce'):
            target = c['profile'] if c.get('profile') is not None else PROFILES[0][2]
            m = _sets(t, _root(t))[who]
            lv = t[slice(*m[K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in m else b''
            if not _INT.fullmatch(lv):
                raise fl.FeatureError('layout_changed')
            if int(lv) != PROFILE_FORCE_LEVEL:
                ls, le = m[K_PROFILE_LEVEL]
                t = t[:ls] + b'%d' % PROFILE_FORCE_LEVEL + t[le:]
                log.append({'what': 'world', 'label': 'Criminal profile level (%s)' % name, 'from': int(lv),
                            'to': PROFILE_FORCE_LEVEL, 'forced': True})
            elif _profile(t, m)[1] != profile_token(target):
                raise fl.FeatureError('profile_not_held')
            c = dict(c, profile=target)
        elif c.get('profileLevel') is not None:
            m = _sets(t, _root(t))[who]
            lv = t[slice(*m[K_PROFILE_LEVEL])] if K_PROFILE_LEVEL in m else b''
            if not _INT.fullmatch(lv):
                raise fl.FeatureError('layout_changed')
            if int(lv) != c['profileLevel']:
                ls, le = m[K_PROFILE_LEVEL]
                t = t[:ls] + b'%d' % c['profileLevel'] + t[le:]
                log.append({'what': 'world', 'label': 'Criminal profile level (%s)' % name, 'from': int(lv),
                            'to': c['profileLevel']})
        if c.get('profile') is not None:
            (vs, ve), tok = _profile(t, _sets(t, _root(t))[who])
            new = profile_token(c['profile'])
            if new != tok:
                t = t[:vs] + new + t[ve:]
                log.append({'what': 'world', 'label': 'Criminal profile (%s)' % name, 'from': float(tok), 'to': float(new),
                            **({'forced': True} if c.get('profileForce') else {})})
    if edit.get('relationshipForce'):
        root = _root(t)
        rel, _ = _relationship(t, root)
        value = rel['cap']
        targets = ((K_REL_LOCKED, b'true' if rel['locked'] else b'false', b'false'),
                   (K_REL_OFF, b'true' if rel['disabled'] else b'false', b'false'),
                   (K_REL, b'%d' % rel['value'], b'%d' % value),
                   (K_REL_LEVEL, b'%d' % rel['level'], b'%d' % REL_FORCE_LEVEL))
        spans = []
        for k, old, new in targets:
            ks, ke = root[k]
            if t[ks:ke] != old:
                raise fl.FeatureError('verify_failed')
            if old != new:
                spans.append((ks, ke, new))
        for ks, ke, new in sorted(spans, key=lambda x: -x[0]):
            t = t[:ks] + new + t[ke:]
        if spans:
            log.append({'what': 'world', 'label': 'Relationship', 'from': rel['value'], 'to': value, 'forced': True})
    elif edit.get('relationship') is not None:
        rel, (vs, ve) = _relationship(t, _root(t))
        if _rel_problem(rel):
            raise fl.FeatureError(_rel_problem(rel))
        v = edit['relationship']
        if not rel['lowerCap'] <= v <= rel['cap']:
            raise fl.FeatureError('out_of_range')
        if v != rel['value']:
            if t[vs:ve] != b'%d' % rel['value']:
                raise fl.FeatureError('verify_failed')
            t = t[:vs] + b'%d' % v + t[ve:]
            log.append({'what': 'world', 'label': 'Relationship', 'from': rel['value'], 'to': v})
    if t != s.text(CHAR):
        s.set_text(CHAR, t)
    vest_want = {who for who, _ in CHARACTERS if (edit.get(who) or {}).get('vest')}
    wear_want = {who for who, _ in CHARACTERS if (edit.get(who) or {}).get('wearVest')}
    if vest_want or wear_want:
        lt, inv_txt = s.text(LOOKS), s.text(money.SEC_INV)
        outfits, vests, rows = _outfits(lt), _vests(inv_txt), _vest_rows(inv_txt)
        swaps, flags = [], []
        for who, _ in CHARACTERS:
            if who not in vest_want and who not in wear_want:
                continue
            wear = who in wear_want
            state, _, _ = _vest_state(lt, outfits.get(who), *vests[who])
            if state == 'can_add':
                part = outfits[who]['parts'][VEST_PART]
                swaps += [(part[K_ARMOUR], _zero, b'%.6f' % VEST_ARMOUR), (part[K_MAX], _zero, b'%.6f' % VEST_ARMOUR),
                          (outfits[who]['cached'], lambda tok: tok == b'false', b'true')]
                log.append({'what': 'world', 'label': 'Vest (%s)' % NAME[who], 'from': 0.0, 'to': VEST_ARMOUR})
            elif state not in ('worn', 'stored'):
                raise fl.FeatureError('no_vest' if state == 'no_vest' else 'layout_changed')
            if wear and state != 'worn':
                if rows.get(who) is None:
                    raise fl.FeatureError('no_vest')
                kits = _active_kits(lt, who)
                if kits is None:
                    raise fl.FeatureError('layout_changed')
                (ks, ke), present = kits
                if not present:
                    orig = lt[ks:ke]
                    new = orig[:-1] + (b',' if orig != b'[]' else b'') + _vest_kit(who) + b']'
                    swaps.append(((ks, ke), lambda cur, o=orig: cur == o, new))
                flags.append(rows[who])
                log.append({'what': 'world', 'label': 'Wear the vest (%s)' % NAME[who], 'from': state, 'to': 'worn'})
        for (vs, ve), was, new in sorted(swaps, key=lambda x: -x[0][0]):
            if not was(lt[vs:ve]):
                raise fl.FeatureError('verify_failed')
            lt = lt[:vs] + new + lt[ve:]
        if swaps:
            s.set_text(LOOKS, lt)
        for nth, idx in flags:
            path = [fl.CODE, fl.key(money.SEC_INV), K_INVENTORIES, nth, K_WARDROBE, money.K_FLAG, idx]
            if je.get(inv_txt, path) != b'false':
                raise fl.FeatureError('verify_failed')
            inv_txt = je.put(inv_txt, path, b'true')
        if flags:
            s.set_text(money.SEC_INV, inv_txt)
    remove_want = [who for who, _ in CHARACTERS if (edit.get(who) or {}).get('removeVest')]
    if remove_want:
        _remove_vests(s, remove_want, log)
    if not log:
        return b, []
    return s.build(), log


def relationship_rule(txt, path):
    try:
        rel, _ = _relationship(txt, _root(txt))
    except (fl.FeatureError, KeyError, IndexError, ValueError):
        return STORY_LIMIT
    if rel['disabled']:
        return REL_OFF
    if rel['locked']:
        return REL_LOCKED
    return (rel['lowerCap'], rel['cap'])


def attribute_rule(txt, path):
    if len(path) < 2 or path[-2] != '$data' or not isinstance(path[-1], int):
        return None
    if path[-1] in CAPACITY_SLOTS or path[-1] in BODY_SLOTS:
        return CAPACITY_SET
    if path[-1] in METER_SLOTS:
        return METER_RUNNING
    if path[-1] == METER_SLOT:
        return (0, METER_FULL)
    if path[-1] in SKILL_SLOTS:
        return (0, SKILL_MAX)
    return None


def armour_rule(txt, path):
    try:
        return (0.0, float(je.get(txt, list(path[:-1]) + [K_MAX])))
    except (je.PathError, ValueError, IndexError):
        return None


def raw_rules():
    return {(CHAR, K_PROFILE): (PROFILE_MIN, PROFILE_MAX), (CHAR, K_PROFILE_LEVEL): PROFILE_LEVEL_UNKNOWN,
            (CHAR, K_REL): relationship_rule, (CHAR, K_ATTRS): attribute_rule,
            (CHAR, K_REL_CAP): STORY_LIMIT, (CHAR, K_REL_LOW): STORY_LIMIT, (CHAR, K_REL_LOCKED): STORY_LIMIT,
            (CHAR, K_REL_OFF): STORY_LIMIT, (LOOKS, K_ARMOUR): armour_rule, (LOOKS, K_MAX): (0.0, VEST_ARMOUR)}
