# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import copy
import json
from collections import Counter

import featurelib as fl
import guns
import money

FEATURE = 'invrepair'
SEC = money.SEC_INV
NTH = {'lucia': 0, 'jason': 1}
NAME = {'lucia': 'Lucia', 'jason': 'Jason'}
LISTS = guns.LISTS
G, P = guns.G, guns.P
FIXED = ('duplicate_rows', 'items_listed_twice', 'parent_dangling')
UNFIXED = ('guid_twice', 'parents_twice', 'items_missing', 'items_unknown', 'parent_unused')
VMOD_SUFFIXES = (
    'aerial_mounts', 'aerials', 'body_kit', 'bonnet', 'bonnet_catches', 'boost', 'brakediscs', 'bullbars', 'bumper_f',
    'bumper_r', 'diffuser', 'engine', 'exhaust', 'exhaust_vfx', 'grill', 'intakes', 'interior_shifter_head', 'kits',
    'light_tint_front', 'lights_roof', 'livery', 'manufacturer_paint', 'manufacturer_paint_type',
    'manufacturer_window_tints', 'paynspray_paint', 'plaques', 'plate_base', 'plate_front_rear', 'plate_position',
    'respray_chs_frame', 'respray_eng_exh_tips', 'respray_ext_bedliner', 'respray_ext_bonnet', 'respray_ext_bumper_f',
    'respray_ext_bumper_r',
    'respray_ext_mirrors', 'respray_ext_roof', 'respray_ext_roof_colour', 'respray_ext_spoiler_body',
    'respray_ext_trim1', 'respray_int_stitching', 'respray_wheel_brake_caliper', 'restoration_bumper_f',
    'restoration_bumper_r', 'restoration_chassis', 'restoration_trim', 'rims', 'roof', 'roof_accessories',
    'roof_attachments', 'roof_spoiler', 'seats', 'skidplate', 'skirt_splitter', 'skirts', 'snorkel', 'splitter',
    'spoiler', 'steering', 'towing', 'tracker', 'transmission', 'truckbed_accessories', 'tyre_presets',
    'tyres_sidewall_sticker', 'wear_bodywork', 'wear_engine', 'wear_exhaust', 'wear_interior', 'wear_tires',
    'wear_wheels', 'wheel_rim_size', 'wing_mirrors', 'wings',
)
_VMOD = _STORY = None
BUSY = (None,)


def _values(x):
    return x if isinstance(x, list) else (x or {}).get('$data', [])


def _rows(inv):
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv.get(L) if isinstance(inv, dict) else None
        if not isinstance(obj, dict) or any(k not in obj for k in (G, P, guns.I, guns.S)):
            raise fl.FeatureError('items_layout')
        cols = [(k, _values(v)) for k, v in obj.items()]
        if any(not isinstance(v, list) for _, v in cols) or len({len(v) for _, v in cols}) != 1:
            raise fl.FeatureError('items_layout')
        n = len(cols[0][1])
        cg, cp = _values(obj[G]), _values(obj[P])
        ci, cs = ([x & fl.M32 if isinstance(x, int) else x for x in _values(obj.get(k))] for k in (guns.I, guns.S))
        for i in range(n):
            rows.append({'list': li, 'pos': i, 'guid': cg[i], 'parent': cp[i], 'item': ci[i], 'slot': cs[i],
                         'key': tuple(json.dumps(v[i], sort_keys=True) for _, v in cols)})
    return rows


def _vmod_slots():
    global _VMOD
    if _VMOD is None:
        import garage
        J = money.joaat
        _VMOD = {}
        for m in garage.MODELS.values():
            if m.get('name'):
                for suf in VMOD_SUFFIXES:
                    _VMOD.setdefault(J('slotid_vmod_%s_base_%s' % (m['name'], suf)), m['item'] & fl.M32)
    return _VMOD


def _story_items():
    global _STORY
    if _STORY is None:
        import itemcatalog
        _STORY = frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if 'story' in e.get('tg', ()))
    return _STORY


def _orphans(kept, parents, dangling):
    J = money.joaat
    by = lambda li, item, slot: [r for r in kept if r['list'] == li and r['item'] == item and r['slot'] == slot]
    wardrobe, weapons = by(1, J('wardrobe'), J('slotid_wardrobe')), by(1, guns.CONTAINER, guns.CONTAINER_SLOT)
    vmod = _vmod_slots()
    has_kids = set(parents)
    story = _story_items()
    groups = {}
    for r in dangling:
        groups.setdefault(r['parent'], []).append(r)
    plan = {'remove': {}, 'reparent': {}, 'parents': None, 'ok': True, 'removed': 0, 'reparented': 0}
    new_parents, claimed = list(parents), set()
    for idx in sorted(groups):
        rows = groups[idx]
        inside = 0 <= idx < len(parents)
        kinds = set()
        for r in rows:
            if r['list'] == 4:
                kinds.add(('wardrobe', tuple(c['guid'] for c in wardrobe)))
            elif r['list'] == 3:
                kinds.add(('weapons', tuple(c['guid'] for c in weapons)))
            elif r['list'] == 1 and r['slot'] in vmod:
                cars = [c['guid'] for c in kept if c['list'] == 2 and c['item'] == vmod[r['slot']]]
                kinds.add(('car', vmod[r['slot']], tuple(cars) if not has_kids.intersection(cars) else BUSY))
        if len(kinds) > 1:
            plan['ok'] = False
            continue
        targets = next(iter(kinds))[-1] if kinds else ()
        if len(targets) == 1 and targets != BUSY:
            g = targets[0]
            if g in claimed:
                plan['ok'] = False
                continue
            claimed.add(g)
            if g in new_parents:
                if inside:
                    plan['ok'] = False
                    continue
                to = new_parents.index(g)
            elif inside:
                new_parents[idx] = g
                to = idx
            else:
                new_parents.append(g)
                to = len(new_parents) - 1
            for r in rows:
                plan['reparent'][(r['list'], r['pos'])] = to
            plan['reparented'] += len(rows)
            continue
        if targets:
            plan['ok'] = False
            continue
        if inside or any(r['list'] != 1 or r['guid'] in has_kids or r['item'] in story for r in rows):
            plan['ok'] = False
            continue
        for r in rows:
            plan['remove'].setdefault(r['list'], set()).add(r['pos'])
        plan['removed'] += len(rows)
    if new_parents != parents:
        plan['parents'] = new_parents
    return plan


def diagnose(inv):
    rows = _rows(inv)
    items = _values(inv.get(money.K_ITEMS))
    parents = _values(inv.get(money.K_PARENTS))
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in items + parents):
        raise fl.FeatureError('items_layout')
    probs = Counter()
    first, dups = {}, {}
    for r in rows:
        k = (r['list'], r['key'])
        if k in first:
            dups.setdefault(r['list'], set()).add(r['pos'])
            probs['duplicate_rows'] += 1
        else:
            first[k] = r
    kept = [r for r in rows if r['pos'] not in dups.get(r['list'], ())]
    gc = Counter(r['guid'] for r in kept)
    probs['guid_twice'] = sum(1 for n in gc.values() if n > 1)
    probs['parents_twice'] = len(parents) - len(set(parents))
    known = {r['guid'] for r in kept}
    dangling = [r for r in kept if not 0 <= r['parent'] < len(parents) or parents[r['parent']] not in known]
    probs['parent_dangling'] = len(dangling)
    plan = _orphans(kept, parents, dangling) if dangling else {'remove': {}, 'reparent': {}, 'parents': None, 'ok': True,
                                                               'removed': 0, 'reparented': 0}
    drop = {li: dups.get(li, set()) | plan['remove'].get(li, set()) for li in set(dups) | set(plan['remove'])}
    exists = {(r['pos'] << 4) | r['list'] for r in rows}
    want = Counter((r['pos'] << 4) | r['list'] for r in kept)

    def new_pos(li, p):
        return p - sum(1 for x in drop.get(li, ()) if x < p)

    seen, new_items = Counter(), []
    for it in items:
        li, pos = it & 0xf, it >> 4
        if it not in exists:
            probs['items_unknown'] += 1
            new_items.append(it)
            continue
        if pos in dups.get(li, ()):
            continue
        seen[it] += 1
        if seen[it] > want[it]:
            probs['items_listed_twice'] += 1
            continue
        if pos in plan['remove'].get(li, ()):
            continue
        new_items.append((new_pos(li, pos) << 4) | li)
    probs['items_missing'] = sum(max(0, n - seen[it]) for it, n in want.items())
    final_parents = plan['parents'] or parents
    used = {plan['reparent'].get((r['list'], r['pos']), r['parent']) for r in kept
            if r['pos'] not in plan['remove'].get(r['list'], ())}
    probs['parent_unused'] = 0 if dangling and not plan['ok'] else sum(1 for i in range(len(final_parents)) if i not in used)
    probs = {k: n for k, n in probs.items() if n}
    return {'problems': probs, 'drop': drop, 'items': new_items if new_items != items else None,
            'parent': plan['reparent'], 'parents': plan['parents'],
            'orphans': {'removed': plan['removed'], 'reparented': plan['reparented']},
            'fixable': bool(probs) and not any(k in probs for k in UNFIXED) and plan['ok']}


def _inventories(t):
    try:
        return guns._inventories(t)[1]
    except (fl.FeatureError, ValueError, KeyError, TypeError) as e:
        raise fl.FeatureError('items_layout') from e


def read(b):
    try:
        invs = _inventories(fl.Save(b).text(SEC))
    except fl.FeatureError:
        invs = None
    out = []
    for who, nth in NTH.items():
        c = {'key': who, 'name': NAME[who], 'state': 'layout', 'problems': {}, 'changes': None}
        try:
            if invs is None or len(invs) <= nth:
                raise fl.FeatureError('items_layout')
            d = diagnose(invs[nth])
        except fl.FeatureError:
            out.append(c)
            continue
        c['problems'] = d['problems']
        c['state'] = 'ok' if not d['problems'] else 'repairable' if d['fixable'] else 'damaged'
        if d['problems']:
            c['changes'] = {'rows': d['problems'].get('duplicate_rows', 0), 'items': d['problems'].get('items_listed_twice', 0),
                            'orphans': d['orphans']['removed'], 'reparented': d['orphans']['reparented']}
        out.append(c)
    return {'feature': FEATURE, 'characters': out, 'risk': 'experimental', 'fixed': list(FIXED), 'unfixed': list(UNFIXED)}


def _norm(choice):
    who = choice.get('characters') if isinstance(choice, dict) else None
    if not isinstance(who, list) or not who or any(w not in NTH for w in who):
        raise fl.FeatureError('bad_request')
    return sorted(set(who), key=lambda w: NTH[w])


def _expected(inv, d):
    exp = copy.deepcopy(inv)
    for li, L in enumerate(LISTS, 1):
        dropped = d['drop'].get(li, ())
        moved = {pos: to for (l2, pos), to in d['parent'].items() if l2 == li}
        if not dropped and not moved:
            continue
        for k, v in exp[L].items():
            vals = _values(v)
            if k == P:
                vals = [moved.get(i, x) for i, x in enumerate(vals)]
            vals = [x for i, x in enumerate(vals) if i not in dropped]
            if isinstance(v, list):
                exp[L][k] = vals
            else:
                v['$data'] = vals
    if d['items'] is not None:
        exp[money.K_ITEMS]['$data'] = d['items']
    if d['parents'] is not None:
        exp[money.K_PARENTS]['$data'] = d['parents']
    return exp


def _splice(t, nth, d):
    import garage
    a_invs, _ = fl.walk(t, fl.CODE, fl.key(SEC), guns.K_INVS)
    inv_at = fl.elements(t, a_invs)[nth][0]
    mem = {k: (vs, ve) for k, vs, ve in fl.members(t, inv_at)}
    edits = []
    for li, L in enumerate(LISTS, 1):
        dropped = d['drop'].get(li, ())
        moved = {pos: to for (l2, pos), to in d['parent'].items() if l2 == li}
        if not dropped and not moved:
            continue
        for k, cvs, cve in fl.members(t, mem[L][0]):
            if not dropped and k != P:
                continue
            (s0, s1), toks, _bare = garage._col_span(t, cvs, cve)
            if k == P:
                toks = [b'%d' % moved[i] if i in moved else tok for i, tok in enumerate(toks)]
            edits.append((s0, s1, b','.join(tok for i, tok in enumerate(toks) if i not in dropped)))
    if d['items'] is not None:
        (s0, s1), _toks, _bare = garage._col_span(t, *mem[money.K_ITEMS])
        edits.append((s0, s1, b','.join(b'%d' % x for x in d['items'])))
    if d['parents'] is not None:
        (s0, s1), toks, _bare = garage._col_span(t, *mem[money.K_PARENTS])
        old = _values(fl.payload(t, SEC)[guns.K_INVS][nth][money.K_PARENTS])
        edits.append((s0, s1, b','.join(toks[i] if i < len(old) and old[i] == g else b'%d' % g
                                        for i, g in enumerate(d['parents']))))
    for s0, s1, new in sorted(edits, key=lambda e: -e[0]):
        t = t[:s0] + new + t[s1:]
    return t


def _rows_kept(old, new, d):
    pcol = {li: list(old[L]).index(P) for li, L in enumerate(LISTS, 1)}
    a = [r for r in _rows(old) if r['pos'] not in d['drop'].get(r['list'], ())]
    b = _rows(new)
    if [r['list'] for r in a] != [r['list'] for r in b]:
        return False
    for x, y in zip(a, b):
        to = d['parent'].get((x['list'], x['pos']))
        want = x['key'] if to is None else x['key'][:pcol[x['list']]] + (json.dumps(to),) + x['key'][pcol[x['list']] + 1:]
        if y['key'] != want:
            return False
    return True


def apply(b, choice):
    who_list = _norm(choice)
    s = fl.Save(b)
    t0 = s.text(SEC)
    t = t0
    log = []
    for who in who_list:
        nth = NTH[who]
        invs = _inventories(t)
        d = diagnose(invs[nth])
        if not d['problems']:
            raise fl.FeatureError('inventory_ok')
        if not d['fixable']:
            raise fl.FeatureError('not_repairable')
        exp = _expected(invs[nth], d)
        t2 = _splice(t, nth, d)
        try:
            invs2 = _inventories(t2)
            json.loads(t2)
        except (fl.FeatureError, ValueError) as e:
            raise fl.FeatureError('verify_failed') from e
        if invs2[nth] != exp or any(x != y for i, (x, y) in enumerate(zip(invs, invs2)) if i != nth) or len(invs2) != len(invs) \
                or not _rows_kept(invs[nth], invs2[nth], d):
            raise fl.FeatureError('verify_failed')
        try:
            guns._view(invs2[nth], who)
        except fl.FeatureError as e:
            raise fl.FeatureError('not_repairable' if str(e) == 'inventory_damaged' else 'verify_failed') from e
        if diagnose(invs2[nth])['problems']:
            raise fl.FeatureError('verify_failed')
        n_rows, n_items = d['problems'].get('duplicate_rows', 0), d['problems'].get('items_listed_twice', 0)
        o = d['orphans']
        said = ['%d copied rows' % n_rows] * bool(n_rows) + ['%d repeated Items entries' % n_items] * bool(n_items) \
            + ['%d rows whose container is gone' % o['removed']] * bool(o['removed'])
        to = '; '.join((['%s taken out' % ' and '.join(said)] if said else [])
                       + (['%d rows put back under their container' % o['reparented']] if o['reparented'] else []))
        log.append({'what': 'items', 'feature': FEATURE, 'character': who, 'label': 'Inventory fixed (%s)' % NAME[who],
                    'from': '', 'to': to, 'rows': n_rows, 'items': n_items, 'orphans': o['removed'],
                    'reparented': o['reparented'], 'experimental': True})
        t = t2
    s.set_text(SEC, t)
    out = s.build()
    s2, s0 = fl.Save(out), fl.Save(b)
    if len(s2.secs) != len(s0.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != s0.index(SEC)) \
            or s2.text(SEC) != t:
        raise fl.FeatureError('verify_failed')
    return out, log
