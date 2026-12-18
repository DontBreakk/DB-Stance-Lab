# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
from collections import defaultdict

import challenges
import featurelib as fl
import guns
import itemcatalog
import money

FEATURE = 'variant_unlock'
OWNED = 15
K_IDS, K_STATES = challenges.K_UNLOCK_IDS, challenges.K_UNLOCK_STATES
_KEYS = challenges._UNLOCK_KEYS
LABEL = 'Weapon variants made equippable'
GARMENT_LABEL = 'Owned garments shown in the wardrobe'
VARIANT_KITS = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if e['k'] == 'weapon_kit' and not e.get('b'))
GARMENTS = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if e['k'] == 'clothing')


def _lists(s):
    found, lists = {}, {}
    try:
        for n, (e, t) in enumerate(zip(s.ents, s.secs)):
            if not any(k in t for k in _KEYS):
                continue
            if any(t.count(k) != 1 for k in _KEYS):
                raise fl.FeatureError('unlock_layout')
            mem = {k: a for k, a, _ in fl.members(t, fl.walk(t, fl.CODE, fl.key(e[0]))[0])}
            _, ids = challenges._typed(t, mem[K_IDS], 'int_array')
            span, states = challenges._typed(t, mem[K_STATES], 'char_array')
            if len(ids) != len(states):
                raise fl.FeatureError('unlock_layout')
            for i, tok in enumerate(ids):
                if not challenges._INT.fullmatch(tok) or not -0x80000000 <= int(tok) <= fl.M32:
                    raise fl.FeatureError('unlock_layout')
                u = int(tok) & fl.M32
                if u in found or not challenges._BYTE.fullmatch(states[i]) or int(states[i]) > 255:
                    raise fl.FeatureError('unlock_layout')
                found[u] = (n, i, int(states[i]))
            lists[n] = (span, states)
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        raise fl.FeatureError('unlock_layout')
    return found, lists


def owned(s):
    out = defaultdict(list)
    try:
        _, invs = guns._inventories(s.text(money.SEC_INV))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {}
    for who, _, nth in guns.CHARACTERS:
        try:
            rows = guns._view(invs[nth], who)['rows']
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            continue
        for k in sorted({r['item'] for r in rows} & (VARIANT_KITS | GARMENTS)):
            out[k].append(who)
    return {k: tuple(v) for k, v in out.items()}


def _plan(s):
    have = owned(s)
    if not have:
        return have, {}, [], {}
    found, lists = _lists(s)
    todo, unlisted = {}, []
    for k in sorted(have):
        if k not in found:
            if k in VARIANT_KITS:
                unlisted.append(k)
            continue
        n, pos, old = found[k]
        new = old | OWNED if k in VARIANT_KITS else (OWNED if old == 0 else old)
        if new != old:
            todo[k] = (n, pos, old, new)
    return have, todo, unlisted, lists


def status(b):
    empty = {'count': 0, 'ids': [], 'owned': 0, 'unlisted': 0, 'garments': 0}
    try:
        s = fl.Save(b)
        have, todo, unlisted, _ = _plan(s)
    except fl.FeatureError as e:
        return dict(empty, problem=str(e))
    except (money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return dict(empty, problem='unlock_layout')
    variants = [k for k in todo if k in VARIANT_KITS]
    return {'count': len(variants), 'ids': [fl.hexid(k) for k in variants],
            'owned': sum(1 for k in have if k in VARIANT_KITS), 'unlisted': len(unlisted),
            'garments': len(todo) - len(variants), 'problem': None}


def apply(b, choice=True):
    if choice is not True and choice != {'variants': 'owned'}:
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    have, todo, unlisted, lists = _plan(s)
    if not todo:
        return b, []
    per = defaultdict(list)
    for k, (n, pos, old, new) in todo.items():
        per[n].append((pos, old, new))
    expect = {}
    for n, edits in per.items():
        txt = s.secs[n]
        span, toks = lists[n]
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][K_STATES]['$data']
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % new, new
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    challenges._verify(b, out, expect)
    s2 = fl.Save(out)
    found2, _ = _lists(s2)
    _, todo2, _, _ = _plan(s2)
    if todo2 or any(found2.get(k, (None, None, None))[2] != new for k, (_, _, _, new) in todo.items()):
        raise fl.FeatureError('verify_failed')
    log = []
    for label, part in ((LABEL, [k for k in todo if k in VARIANT_KITS]),
                        (GARMENT_LABEL, [k for k in todo if k not in VARIANT_KITS])):
        if part:
            log.append({'what': 'items', 'step': FEATURE, 'label': label, 'from': '', 'to': len(part),
                        'ids': [fl.hexid(k) for k in part], 'states': {fl.hexid(k): list(todo[k][2:]) for k in part},
                        'owners': {fl.hexid(k): list(have[k]) for k in part}})
    log[0]['unlisted'] = [fl.hexid(k) for k in unlisted]
    log[0]['bytes'] = len(out) - len(b)
    return out, log


def after_edit(b):
    try:
        return apply(b)
    except fl.FeatureError as e:
        if str(e) != 'unlock_layout':
            raise
        return b, []
