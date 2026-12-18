# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json

import featurelib as fl
import money
import tasks
import weaponunlocks as wu

TASK = 0xe3d0f7e5
SCRIPT, DATA = '$0x24d043f2', '$0x45a134ec'
SEC_UNLOCK = 0x6df5d2cf
UNLOCK_SET = {0x74113c00: 15}
UNLOCK_OR = {0x143011d4: 2}
SEC_AO = 0x86572177
AO_LIST, AO_ID, AO_VAL, AO_KEY, AO_BIT = '$0xf0bdb803', '$0xe30a73b2', '$0x4b621302', '0x7915dfdf', 0x40
SEC_SCP = 0xc5c89169
SCP_LIST, SCP_ID, SCP_VAL = '$0x7e28a2a9', '$0x6098a50e', '$0xf4e53011'
SCP_BOOLS = ('0x1b81b212', '0x247feca8')
def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _mission_done(s):
    try:
        return any(h == TASK for h, _ in tasks.records(s))
    except (KeyError, ValueError, TypeError, IndexError, fl.FeatureError):
        raise fl.FeatureError('tracker_layout')


def _unlocks(s):
    try:
        found, lists = wu._lists(s)
    except fl.FeatureError:
        raise fl.FeatureError('tracker_layout')
    out = {}
    for k in list(UNLOCK_SET) + list(UNLOCK_OR):
        hit = found.get(k)
        if hit is None or s.ents[hit[0]][0] != SEC_UNLOCK or lists[hit[0]][0] is None:
            raise fl.FeatureError('tracker_layout')
        out[k] = hit
    return out, lists


def _ao_doc(s):
    try:
        doc = json.loads(s.text(SEC_AO))
        lst = doc[SCRIPT][fl.key(SEC_AO)][DATA].get(AO_LIST)
    except (KeyError, ValueError, TypeError, AttributeError, money.SaveError):
        raise fl.FeatureError('tracker_layout')
    return doc, lst


def _ao_entry(lst):
    if lst is None:
        return None
    if not isinstance(lst, list):
        raise fl.FeatureError('tracker_layout')
    try:
        hits = [e for e in lst if e[AO_ID]['$data'] == AO_KEY]
    except (KeyError, TypeError):
        raise fl.FeatureError('tracker_layout')
    if len(hits) > 1 or (hits and not _is_int(hits[0].get(AO_VAL))):
        raise fl.FeatureError('tracker_layout')
    return hits[0] if hits else None


def _scp_list(doc):
    try:
        lst = doc[SCRIPT][fl.key(SEC_SCP)][DATA][SCP_LIST]
        if not isinstance(lst, list):
            raise TypeError
        names = [x[SCP_ID]['$data'] for x in lst]
    except (KeyError, TypeError):
        raise fl.FeatureError('tracker_layout')
    for h in SCP_BOOLS:
        if names.count(h) > 1:
            raise fl.FeatureError('tracker_layout')
        if h in names and not isinstance(lst[names.index(h)].get(SCP_VAL), bool):
            raise fl.FeatureError('tracker_layout')
    return lst, names


def _state(s):
    if _mission_done(s):
        return 'done', []
    un, _ = _unlocks(s)
    missing = []
    for k, want in UNLOCK_SET.items():
        if un[k][2] != want:
            missing.append('unlock:%08x' % k)
    for k, bit in UNLOCK_OR.items():
        if un[k][2] & bit != bit:
            missing.append('unlock:%08x' % k)
    _, lst = _ao_doc(s)
    e = _ao_entry(lst)
    if e is None:
        return 'too_early', ['ambientObjective']
    if e[AO_VAL] & AO_BIT != AO_BIT:
        missing.append('ambientObjective')
    try:
        scp, names = _scp_list(json.loads(s.text(SEC_SCP)))
    except (ValueError, money.SaveError):
        raise fl.FeatureError('tracker_layout')
    for h in SCP_BOOLS:
        if h not in names or scp[names.index(h)][SCP_VAL] is not True:
            missing.append('bool:%s' % h[2:])
    return ('available' if missing else 'unlocked'), missing


def read(b):
    out = {'task': fl.hexid(TASK), 'experimental': True, 'tested': True, 'missing': []}
    try:
        out['state'], out['missing'] = _state(fl.Save(b))
    except (fl.FeatureError, money.SaveError):
        out['state'] = 'layout'
    return out


def apply(b):
    s = fl.Save(b)
    state, missing = _state(s)
    if state == 'done':
        return b, [{'what': 'garage', 'step': 'tracker', 'label': 'Tracker removal: unlocked by the game already',
                    'from': 'unlocked', 'to': 'unlocked', 'skipped': 'mission_done', 'experimental': True}]
    if state == 'unlocked':
        return b, []
    if state == 'too_early':
        raise fl.FeatureError('tracker_too_early')
    before = {h: s.text(h) for h in (SEC_UNLOCK, SEC_AO, SEC_SCP)}
    others = {e[0]: t for e, t in zip(s.ents, s.secs) if e[0] not in before}
    changed = []
    un, lists = _unlocks(s)
    n = un[next(iter(UNLOCK_SET))][0]
    span, toks = lists[n]
    toks = list(toks)
    for k, (_, pos, old) in un.items():
        new = UNLOCK_SET[k] if k in UNLOCK_SET else old | UNLOCK_OR[k]
        if new != old:
            if toks[pos] != b'%d' % old:
                raise fl.FeatureError('tracker_layout')
            toks[pos] = b'%d' % new
            changed.append({'what': 'garage', 'step': 'tracker', 'part': 'unlock', 'section': fl.hexid(SEC_UNLOCK),
                            'id': fl.hexid(k), 'from': old, 'to': new, 'experimental': True,
                            'label': 'Tracker removal: unlock %s' % fl.hexid(k)})
    if any(c['part'] == 'unlock' for c in changed):
        s.secs[n] = s.secs[n][:span[0]] + b','.join(toks) + s.secs[n][span[1]:]
    t = s.text(SEC_AO)
    ls, _ = fl.walk(t, SCRIPT, fl.key(SEC_AO), DATA, AO_LIST)
    hit = []
    for es, _ in fl.elements(t, ls):
        mem = {k: (a, z) for k, a, z in fl.members(t, es)}
        if AO_ID in mem and json.loads(t[slice(*mem[AO_ID])]).get('$data') == AO_KEY:
            hit.append(mem.get(AO_VAL))
    if len(hit) != 1 or hit[0] is None:
        raise fl.FeatureError('tracker_layout')
    a, z = hit[0]
    old = json.loads(t[a:z])
    if not _is_int(old):
        raise fl.FeatureError('tracker_layout')
    if old & AO_BIT != AO_BIT:
        s.set_text(SEC_AO, fl.splice(t, a, z, b'%d' % (old | AO_BIT)))
        changed.append({'what': 'garage', 'step': 'tracker', 'part': 'ambientObjective', 'section': fl.hexid(SEC_AO),
                        'id': AO_KEY[2:], 'from': old, 'to': old | AO_BIT, 'experimental': True,
                        'label': 'Tracker removal: showroom contact'})
    t = s.text(SEC_SCP)
    ls, le = fl.walk(t, SCRIPT, fl.key(SEC_SCP), DATA, SCP_LIST)
    if t[ls] != ord('[') or t[le - 1] != ord(']'):
        raise fl.FeatureError('tracker_layout')
    els = fl.elements(t, ls)
    names = [json.loads(t[x:y])[SCP_ID]['$data'] for x, y in els]
    edits, add = [], []
    for h in SCP_BOOLS:
        if h in names:
            x, _ = els[names.index(h)]
            va, vz = fl.member(t, x, SCP_VAL)
            if t[va:vz] != b'true':
                if t[va:vz] != b'false':
                    raise fl.FeatureError('tracker_layout')
                edits.append((va, vz))
                changed.append({'what': 'garage', 'step': 'tracker', 'part': 'bool', 'section': fl.hexid(SEC_SCP), 'id': h[2:],
                                'from': False, 'to': True, 'experimental': True, 'label': 'Tracker removal: flag %s' % h[2:]})
        else:
            add.append(h)
            changed.append({'what': 'garage', 'step': 'tracker', 'part': 'bool', 'section': fl.hexid(SEC_SCP), 'id': h[2:],
                            'from': None, 'to': True, 'experimental': True, 'appended': True,
                            'label': 'Tracker removal: flag %s' % h[2:]})
    if add:
        new = b','.join(b'{"%s":{"$data":"%s"},"%s":true}' % (SCP_ID.encode(), h.encode(), SCP_VAL.encode()) for h in add)
        t = t[:le - 1] + (b',' if els else b'') + new + t[le - 1:]
    for va, vz in sorted(edits, reverse=True):
        t = fl.splice(t, va, vz, b'true')
    if add or edits:
        s.set_text(SEC_SCP, t)
    out = s.build()
    _verify(b, out, before, others)
    return out, changed


def _verify(b, out, before, others):
    s2 = fl.Save(out)
    if {e[0]: t for e, t in zip(s2.ents, s2.secs) if e[0] not in before} != others:
        raise fl.FeatureError('verify_failed')
    try:
        exp = json.loads(before[SEC_UNLOCK])
        blk = exp[fl.CODE][fl.key(SEC_UNLOCK)]
        ids = [x & fl.M32 for x in blk[wu.K_IDS]['$data']]
        for k, v in UNLOCK_SET.items():
            blk[wu.K_STATES]['$data'][ids.index(k)] = v
        for k, bit in UNLOCK_OR.items():
            blk[wu.K_STATES]['$data'][ids.index(k)] |= bit
        if json.loads(s2.text(SEC_UNLOCK)) != exp:
            raise fl.FeatureError('verify_failed')
        exp = json.loads(before[SEC_AO])
        e = _ao_entry(exp[SCRIPT][fl.key(SEC_AO)][DATA][AO_LIST])
        e[AO_VAL] |= AO_BIT
        if json.loads(s2.text(SEC_AO)) != exp:
            raise fl.FeatureError('verify_failed')
        exp = json.loads(before[SEC_SCP])
        lst, names = _scp_list(exp)
        for h in SCP_BOOLS:
            if h in names:
                lst[names.index(h)][SCP_VAL] = True
            else:
                lst.append({SCP_ID: {'$data': h}, SCP_VAL: True})
        if json.loads(s2.text(SEC_SCP)) != exp:
            raise fl.FeatureError('verify_failed')
    except (KeyError, ValueError, TypeError, IndexError):
        raise fl.FeatureError('verify_failed')
    if _state(s2)[0] != 'unlocked':
        raise fl.FeatureError('verify_failed')
