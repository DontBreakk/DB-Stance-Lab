# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
import re
from collections import Counter

import featurelib as fl
import gamekits
import gamelabels
import gundata
import gunvariants
import itemnames
import money
import savedit
import weaponawards

FEATURE = 'guns'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
K_INVS, K_INV_ID, K_HISTORY = '$0x789bdd41', '$0x3e226822', '$0x62edb0ef'
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59 = (
    '$0x4b22373a', '$0xc0251e62', '$0x73d707b5', '$0xce559722', '$0x37cd3fc1', '$0xc84eb3e9', '$0x0882cd47', '$0x590ad213')
LISTS = (money.K_MAIN,) + money.K_SUBLISTS
K_WEAPONS = money.K_SUBLISTS[1]
MAIN_COLUMNS = (G, P, I, S, Q, F)
WEAPON_COLUMNS = (G, P, I, S, Q, F, DAMAGE, ATTACH, X73, LOCATIONS, SOURCES, FAVOURITE, X08, X59)
BOOL_COLUMNS = {F, FAVOURITE, X08, X59}
CHARACTERS = (('lucia', 'Lucia', 0), ('jason', 'Jason', 1))
NAME = dict((k, n) for k, n, _ in CHARACTERS)
NTH = dict((k, i) for k, _, i in CHARACTERS)
INVENTORY_ID = {'lucia': 0xc0000002, 'jason': 0xc0000003}
ROOT_ITEM = J('character')
ROOT_SLOT = {'lucia': J('slotid_character_0'), 'jason': J('slotid_character_1')}
CONTAINER, CONTAINER_SLOT = J('weapon_container'), J('slotid_weapon_container')
OWNED_SLOT, UNOWNED_SLOT, AMMO_SLOT = J('slotid_owned_weapons_0'), J('slotid_unowned_weapons_0'), J('slotid_ammo')
OFFERED = {'lucia': gundata.LUCIA, 'jason': gundata.JASON}
ALL_RECIPES = {**gundata.ALL_RECIPES, **gunvariants.RECIPES, **gamekits.RECIPES}
EXPERIMENTAL = {who: tuple(sorted(set(gundata.EXPERIMENTAL[who]) | set(gunvariants.RECIPES) | set(gamekits.RECIPES)))
                for who in gundata.EXPERIMENTAL}
OTHER = {'lucia': 'jason', 'jason': 'lucia'}
UNLISTED = {J(n) for n in gunvariants.RECIPES} - gunvariants.DISCOVERED
UNARMED = J('weaponspec_unarmed_default')
THROWN_BY_HASH = {J(sp): (sp, ammo, amt) for sp, (ammo, amt) in gundata.THROWN.items()}
THROWN_COLUMNS = {J(sp): v for sp, v in gundata.THROWN_COLUMNS.items()}
NEW_155 = frozenset(gamekits.NEW_155) | frozenset(gundata.THROWN_155)
_ITEMS_BY_HASH = {J(n): n for n in itemnames.ITEM_NAMES}
ITEM_LIMIT, ITEM_RESERVE, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_RESERVE, money.ITEM_MAX, money.ITEM_HEADROOM


def _item_check(who, n, add):
    if money.item_over(n, add, ITEM_MAX, ITEM_HEADROOM):
        raise fl.FeatureError('item_limit', money.item_detail(who, n, add, ITEM_MAX, ITEM_HEADROOM))
_HEX = re.compile(r'(?:0x)?([0-9a-fA-F]{8})')
_HIST = re.compile(r'0x[0-9a-f]{8}')


def _h(x):
    return J(x) if isinstance(x, str) else x


def rows_of(spec):
    if spec in gundata.THROWN:
        return 2
    kit, _, mods = ALL_RECIPES[spec]
    return 1 + (1 + len(mods) if kit is not None else 0)


def _label(spec):
    h = J(spec)
    kind = savedit.weapon_label(spec)
    label = itemnames.ITEM_LABELS.get(h) or gamekits.LABELS.get(h) or gamelabels.QUALIFIER_LABELS.get(h)
    if not label:
        return kind, ''
    return label, ('' if kind.split(' ')[0].lower() in label.lower().replace(' ', '') else kind)


def _label_hash(h):
    spec = _ITEMS_BY_HASH.get(h)
    if spec:
        label, kind = _label(spec)
        return label, kind, spec
    return itemnames.ITEM_LABELS.get(h, ''), '', None


_LEGEND = re.compile(r'_(?:reward|excon)_')


def _legendary_table():
    import itemcatalog
    cat = {int(e['id'], 16): e for e in itemcatalog.ITEMS if e.get('k') == 'weapon_kit'}
    out = {}
    for gun in sorted(set(gunvariants.VARIANTS) | set(gunvariants.NAMED_VARIANTS)):
        ks = gunvariants.KIT_SLOT.get(gun)
        if ks is None:
            continue
        seen = tuple(gunvariants.VARIANTS.get(gun, (None, ()))[1])
        for k in seen + tuple(gunvariants.NAMED_VARIANTS.get(gun, ())):
            e = cat.get(k)
            if not e or k in out or not _LEGEND.search(e.get('n') or ''):
                continue
            tags = e.get('tg') or []
            out[k] = {'gun': gun, 'slot': ks, 'label': e.get('t') or gamelabels.QUALIFIER_LABELS.get(k) or e.get('n'),
                      'edition': 'edition' in tags, 'game': 'game' in tags, 'seen': k in seen}
    return out


LEGENDARY = {k: e for k, e in _legendary_table().items() if k not in weaponawards.AWARDS or weaponawards.AWARDS[k][1] == e['gun']}
ADD_WORKING = True
ADDED_TO = 'trunk'
LEGENDARY_WORKING = True
PS5_TESTED = {0x555e2464: 'vyriith', 0xb45b016e: 'vyriith'}
STANDOUT = weaponawards.AWARDS
STORY_STANDOUT = frozenset({0x64572c77})


def held_weapons(b):
    try:
        _, invs = _inventories(fl.Save(b).text(SEC))
    except (money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            view = _view(invs[nth], who)
        except (money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError, IndexError):
            continue
        inv = invs[nth]
        by_parent = {}
        for r in view['rows']:
            by_parent.setdefault(r['parent_guid'], []).append(r)
        rows, queue, seen = {}, [view['container']], set()
        while queue:
            g = queue.pop()
            for r in by_parent.get(g, ()):
                if r['guid'] in seen or r['guid'] == g:
                    continue
                seen.add(r['guid'])
                L = inv[LISTS[r['list'] - 1]]
                qty, flag = L[Q], L[F]
                qty = qty if isinstance(qty, list) else qty.get('$data', [])
                flag = flag if isinstance(flag, list) else flag.get('$data', [])
                rows[r['guid']] = (r['list'], r['item'], r['slot'], r['parent_guid'], qty[r['pos']], flag[r['pos']])
                queue.append(r['guid'])
        out[who] = rows
    return out


def check_kept(before, after, strict=True):
    for who, rows in before.items():
        now = after.get(who)
        if now is None:
            raise fl.FeatureError('weapons_lost', "%s's weapons can't be read after the edit" % NAME[who])
        for guid, old in rows.items():
            new = now.get(guid)
            same = new is not None and (new == old if strict else (new[0], new[1], new[3]) == (old[0], old[1], old[3]))
            if not same:
                raise fl.FeatureError('weapons_lost', '%s (%s) would be lost or changed' % (_what(old[1]), NAME[who]))


def _column(x, bools):
    if bools:
        if not isinstance(x, list) or not all(isinstance(v, bool) for v in x):
            raise fl.FeatureError('guns_layout')
        return x
    if not isinstance(x, dict) or set(x) - {'$content', '$data'} or not isinstance(x.get('$data', []), list):
        raise fl.FeatureError('guns_layout')
    vals = x.get('$data', [])
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        raise fl.FeatureError('guns_layout')
    return vals


def _view(inv, who):
    if not isinstance(inv, dict) or any(k not in inv for k in (K_INV_ID, money.K_ITEMS, money.K_PARENTS, K_HISTORY) + LISTS):
        raise fl.FeatureError('guns_layout')
    if not isinstance(inv[K_INV_ID], int) or inv[K_INV_ID] & M32 != INVENTORY_ID[who]:
        raise fl.FeatureError('guns_layout')
    rows = []
    for li, L in enumerate(LISTS, 1):
        obj = inv[L]
        if not isinstance(obj, dict) or any(k not in obj for k in MAIN_COLUMNS):
            raise fl.FeatureError('guns_layout')
        if (li == 1 and tuple(obj) != MAIN_COLUMNS) or (li == 3 and tuple(obj) != WEAPON_COLUMNS):
            raise fl.FeatureError('guns_layout')
        cols = {}
        for k, v in obj.items():
            if k in (G, P, I, S, Q) or li in (1, 3):
                cols[k] = _column(v, k in BOOL_COLUMNS)
            elif isinstance(v, list):
                cols[k] = v
            elif isinstance(v, dict) and isinstance(v.get('$data', []), list):
                cols[k] = v.get('$data', [])
            else:
                raise fl.FeatureError('guns_layout')
        n = len(cols[G])
        if any(len(v) != n for v in cols.values()):
            raise fl.FeatureError('guns_layout')
        for i in range(n):
            rows.append({'list': li, 'pos': i, 'guid': cols[G][i], 'parent': cols[P][i], 'item': cols[I][i] & M32, 'slot': cols[S][i] & M32})
    items = _column(inv[money.K_ITEMS], False)
    parents = _column(inv[money.K_PARENTS], False)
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
    if len(used) != len(parents):
        raise fl.FeatureError('inventory_damaged')
    by_guid = {r['guid']: r for r in rows}
    for r in rows:
        r['parent_guid'] = parents[r['parent']]
    roots = [r for r in rows if r['list'] == 5 and r['item'] == ROOT_ITEM and r['slot'] == ROOT_SLOT[who]]
    if len(roots) != 1:
        raise fl.FeatureError('guns_layout')
    conts = [r for r in rows if r['list'] == 1 and r['item'] == CONTAINER and r['slot'] == CONTAINER_SLOT]
    if len(conts) != 1 or conts[0]['parent_guid'] != roots[0]['guid']:
        raise fl.FeatureError('guns_layout')
    hist = inv[K_HISTORY]
    if not isinstance(hist, list) or not all(isinstance(x, dict) and set(x) == {'$data'} and isinstance(x['$data'], str)
                                             and _HIST.fullmatch(x['$data']) for x in hist):
        raise fl.FeatureError('guns_layout')
    history = [int(x['$data'], 16) for x in hist]
    if history != sorted(set(history)):
        raise fl.FeatureError('guns_layout')
    weapons = {r['item'] for r in rows if r['list'] == 3}
    ammo = {r['item'] for r in rows if r['list'] == 1 and r['slot'] == AMMO_SLOT and r['parent_guid'] == roots[0]['guid']}
    return {'rows': rows, 'by_guid': by_guid, 'items': items, 'parents': parents, 'history': history, 'weapons': weapons,
            'ammo': ammo, 'root': roots[0]['guid'], 'container': conts[0]['guid']}


def _state(spec, view):
    if J(spec) in view['weapons']:
        return 'owned'
    if spec in gundata.THROWN and J(gundata.THROWN[spec][0]) in view['ammo']:
        return 'ammo_only'
    return 'can_add'


def _plan_state(wp, view):
    if wp['item'] in view['weapons']:
        return 'owned'
    if wp['thrown'] and wp['ammo'][0] in view['ammo']:
        return 'ammo_only'
    return 'can_add'


def _gun_spec_for(gun, who):
    spec = _ITEMS_BY_HASH.get(gun)
    if spec in OFFERED[who]:
        return spec, 'verified'
    if spec in EXPERIMENTAL[who] and spec not in gundata.THROWN:
        return spec, 'experimental'
    return None, None


def _legendary_states(view, who):
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    held, owned = set(), {}
    for r in view['rows']:
        if r['list'] == 3:
            held |= {c['item'] for c in by_parent.get(r['guid'], ())}
            if r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
                owned.setdefault(r['item'], r)
    out = {}
    for k, e in LEGENDARY.items():
        if k in held:
            out[k] = 'owned'
        elif e['gun'] in owned:
            kids = [c for c in by_parent.get(owned[e['gun']]['guid'], ()) if c['list'] == 1]
            out[k] = 'add' if all(c['slot'] == e['slot'] for c in kids) else None
        elif e['gun'] not in view['weapons'] and _gun_spec_for(e['gun'], who)[0]:
            out[k] = 'with_gun'
        else:
            out[k] = None
    return out


_SHOP_KITS = {J(n): n for n in gamekits.RECIPES}


def _finish_only(view):
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    out = []
    for r in view['rows']:
        if r['list'] != 3 or r['parent_guid'] != view['container'] or r['slot'] != OWNED_SLOT:
            continue
        spec = _SHOP_KITS.get(r['item'])
        if spec is None or r['item'] not in gamekits.FINISH_ONLY_BEFORE:
            continue
        kits = {c['item'] for c in by_parent.get(r['guid'], ()) if c['list'] == 1}
        if not kits or _h(gamekits.RECIPES[spec][0]) in kits:
            continue
        label, kind = _label(spec)
        old = gamekits.FINISH_ONLY_BEFORE.get(r['item'])
        out.append({'id': fl.hexid(r['item']), 'label': label, 'kind': kind, 'name': spec,
                    'finish': fl.hexid(old) if old in kits else None})
    out.sort(key=lambda x: (x['label'].lower(), x['id']))
    return out


def _legendary_entry(k, state, who):
    e = LEGENDARY[k]
    spec = _ITEMS_BY_HASH.get(e['gun'])
    glabel = _label_hash(e['gun'])[0]
    extra = rows_of(_gun_spec_for(e['gun'], who)[0]) if state == 'with_gun' else 0
    return {'id': fl.hexid(k), 'label': e['label'], 'gun': fl.hexid(e['gun']), 'gunLabel': glabel, 'name': spec,
            'kind': glabel, 'edition': e['edition'], 'gameWritten': e['game'], 'seen': e['seen'],
            'withGun': state == 'with_gun', 'rows': 1 + extra, 'experimental': k not in PS5_TESTED, 'ps5Tested': k in PS5_TESTED}


def _recipe_plan(spec, mode):
    label, kind = _label(spec)
    if spec in gundata.THROWN:
        ammo, amount = gundata.THROWN[spec]
        return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': True,
                'ammo': (J(ammo), amount), 'tree': (), 'rows': 2, 'parts': 0, 'mode': mode}
    kit, kit_slot, mods = ALL_RECIPES[spec]
    if kit is None:
        return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
                'ammo': None, 'tree': (), 'rows': 1, 'parts': 0, 'mode': mode}
    tree = [(-1, _h(kit), _h(kit_slot), 1, True)] + [(0, _h(m), _h(sl), 1, True) for m, sl in mods]
    return {'item': J(spec), 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
            'ammo': None, 'tree': tuple(tree), 'rows': 1 + len(tree), 'parts': len(mods), 'mode': mode}


def _copy_sources(inv, view):
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    qty_col = _column(inv[money.K_MAIN][Q], False)
    flag_col = _column(inv[money.K_MAIN][F], True)

    def subtree(guid):
        tree = []
        queue = [(-1, c) for c in by_parent.get(guid, ())]
        while queue:
            pidx, node = queue.pop(0)
            if node['list'] != 1:
                return None
            q = qty_col[node['pos']]
            if q < 1:
                return None
            idx = len(tree)
            tree.append((pidx, node['item'], node['slot'], q, flag_col[node['pos']]))
            for ch in by_parent.get(node['guid'], ()):
                queue.append((idx, ch))
        return tree

    grouped = {}
    for wr in view['rows']:
        if wr['list'] == 3 and wr['parent_guid'] == view['container'] and wr['item'] != UNARMED:
            grouped.setdefault(wr['item'], []).append(wr)
    out = {}
    for h, rows in grouped.items():
        candidates = []
        for wr in rows:
            if wr['slot'] == UNOWNED_SLOT:
                if h not in THROWN_BY_HASH:
                    continue
                sp, ammo, amount = THROWN_BY_HASH[h]
                label, kind = _label(sp)
                candidates.append((1, 0, -wr['pos'], {
                    'item': h, 'name': sp, 'label': label, 'kind': kind, 'thrown': True,
                    'ammo': (J(ammo), amount), 'tree': (), 'rows': 2, 'parts': 0, 'mode': 'copy'}))
                continue
            label, kind, spec = _label_hash(h)
            if not label:
                continue
            tree = subtree(wr['guid'])
            if tree is None:
                continue
            parts = sum(1 for p, *_ in tree if p >= 0)
            candidates.append((2 if wr['slot'] == OWNED_SLOT else 1, len(tree), -wr['pos'], {
                'item': h, 'name': spec, 'label': label, 'kind': kind, 'thrown': False,
                'ammo': None, 'tree': tuple(tree), 'rows': 1 + len(tree), 'parts': parts, 'mode': 'copy'}))
        if candidates:
            candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
            out[h] = candidates[0][3]
    return out


def _inventories(t):
    p = fl.payload(t, SEC)
    invs = p.get(K_INVS) if isinstance(p, dict) else None
    if not isinstance(invs, list) or len(invs) < 2:
        raise fl.FeatureError('guns_layout')
    return p, invs


def _arrival(spec):
    return {'arrives': 'wheel' if spec in gundata.THROWN else ADDED_TO, 'new': spec in NEW_155}


def _weapon_candidates():
    import compendium
    out = {}
    for c in compendium.CANDIDATES[compendium.T_WEAPONS]:
        if c['grade'] == 'seen':
            out[c['hash']] = 'seen'
        elif (c['name'] or '').startswith('weaponkit_') and not c['name'].endswith('_001'):
            out[c['hash']] = 'named-finish'
    return out


def read(b):
    s = fl.Save(b)
    t = s.text(SEC)
    try:
        _, invs = _inventories(t)
    except (fl.FeatureError, ValueError, KeyError, TypeError):
        invs = None
    try:
        import compendium
        found = {h for h, _ in compendium._lists(s.text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    except Exception:
        found = None
    views, problems = {}, {}
    for who, _, nth in CHARACTERS:
        try:
            if invs is None:
                raise fl.FeatureError('guns_layout')
            views[who] = _view(invs[nth], who)
        except fl.FeatureError as e:
            problems[who] = str(e)
    sources = {who: _copy_sources(invs[NTH[who]], views[who]) for who in views}
    chars = []
    for who, name, nth in CHARACTERS:
        c = {'key': who, 'name': name, 'problem': problems.get(who), 'offered': [], 'owned': [], 'left': [],
             'experimental': [], 'experimentalOwned': [], 'experimentalLeft': [], 'copyable': [], 'legendary': [], 'legendaryOwned': [],
             'finishOnly': [],
             'items': None, 'itemsFree': None}
        if who not in views:
            chars.append(c)
            continue
        view = views[who]
        c['items'] = len(view['items'])
        c['itemsFree'] = money.item_cap(len(view['items']), ITEM_MAX, ITEM_HEADROOM) - len(view['items'])
        full = _ext_plan(view, who, 'all', 'all', True)
        plain = _ext_plan(view, who, 'all', 'all', False)
        c['finishes'] = {'guns': len(plain['guns']), 'variants': len(plain['seen']), 'named': len(full['named']),
                         'mods': sum(1 for r in plain['rows'] if r[3] == 'mod'), 'rows': len(plain['rows']),
                         'rowsWithNamed': len(full['rows'])}
        for spec in OFFERED[who]:
            label, kind = _label(spec)
            entry = {'id': fl.hexid(J(spec)), 'name': spec, 'label': label, 'kind': kind, 'rows': rows_of(spec),
                     'thrown': spec in gundata.THROWN, 'ammo': gundata.THROWN.get(spec, (None, None))[1],
                     'discovered': None if found is None else J(spec) in found, **_arrival(spec)}
            state = _state(spec, view)
            c['offered' if state == 'can_add' else 'owned' if state == 'owned' else 'left'].append(entry)
        for spec in EXPERIMENTAL[who]:
            label, kind = _label(spec)
            entry = {'id': fl.hexid(J(spec)), 'name': spec, 'label': label, 'kind': kind, 'rows': rows_of(spec),
                     'thrown': spec in gundata.THROWN, 'ammo': gundata.THROWN.get(spec, (None, None))[1],
                     'discovered': None if found is None else J(spec) in found, 'experimental': True, **_arrival(spec)}
            state = _state(spec, view)
            c['experimental' if state == 'can_add' else 'experimentalOwned' if state == 'owned' else 'experimentalLeft'].append(entry)
        c['finishOnly'] = _finish_only(view)
        leg = _legendary_states(view, who)
        c['legendary'] = sorted((_legendary_entry(k, st, who) for k, st in leg.items() if st in ('add', 'with_gun')),
                                key=lambda x: (x['gunLabel'].lower(), x['label'].lower())) if LEGENDARY_WORKING else []
        c['legendaryOwned'] = sorted((_legendary_entry(k, st, who) for k, st in leg.items() if st == 'owned'),
                                     key=lambda x: (x['gunLabel'].lower(), x['label'].lower()))
        other = OTHER[who]
        if other in sources:
            copy_list = []
            for h, wp in sources[other].items():
                if _plan_state(wp, view) != 'can_add':
                    continue
                copy_list.append({
                    'id': fl.hexid(h), 'name': wp['name'], 'label': wp['label'], 'kind': wp['kind'],
                    'rows': wp['rows'], 'parts': wp['parts'], 'thrown': wp['thrown'],
                    'ammo': wp['ammo'][1] if wp['thrown'] else None,
                    'from': other, 'fromName': NAME[other],
                    'discovered': None if found is None else h in found, 'experimental': True,
                    'arrives': 'wheel' if wp['thrown'] else ADDED_TO, 'new': False})
            copy_list.sort(key=lambda x: (x['label'].lower(), x['id']))
            c['copyable'] = copy_list
        chars.append(c)
    cands = _weapon_candidates()
    disc = None if found is None else {'missing': sum(1 for h, g in cands.items() if g == 'seen' and h not in found),
                                       'missingNamedFinishes': sum(1 for h, g in cands.items() if g == 'named-finish' and h not in found)}
    return {'feature': FEATURE, 'characters': chars, 'discover': disc, 'itemLimit': ITEM_LIMIT, 'itemReserve': ITEM_RESERVE, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM,
            'notOffered': {who: [dict(zip(('label', 'kind'), _label(sp)), id=fl.hexid(J(sp))) for sp in gundata.NOT_OFFERED[who]]
                           for who, _, _ in CHARACTERS},
            'legendaryWorking': LEGENDARY_WORKING, 'addWorking': ADD_WORKING, 'addedTo': ADDED_TO, 'risk': 'experimental',
            'standout': _standout_read(b, views, invs)}


K_AWARDS, K_AWARD_IDS, K_AWARD_COUNTS = '$0x767f4a33', '$0x1234eb01', '$0x1085b437'


def _catalog_label(h):
    import itemcatalog
    return next((e.get('t') or '' for e in itemcatalog.ITEMS if int(e['id'], 16) == h), '')


def _standout_label(k):
    return (LEGENDARY.get(k) or {}).get('label') or _catalog_label(k) or _what(k)


def _award_ids(inv, missing_ok=False):
    if missing_ok and isinstance(inv, dict) and K_AWARDS not in inv:
        return None
    aw = inv.get(K_AWARDS) if isinstance(inv, dict) else None
    if not isinstance(aw, dict) or set(aw) != {K_AWARD_IDS, K_AWARD_COUNTS}:
        raise fl.FeatureError('guns_layout')
    ids, counts = _column(aw[K_AWARD_IDS], False), _column(aw[K_AWARD_COUNTS], False)
    if len(ids) != len(counts):
        raise fl.FeatureError('guns_layout')
    return [x & M32 for x in ids], counts


def _active_character(b):
    import teleport
    try:
        return teleport._state(fl.Save(b))['character']
    except (fl.FeatureError, money.SaveError, savedit.SaveError, ValueError, KeyError, TypeError):
        raise fl.FeatureError('standout_character')


def _standout_char(view, inv, k):
    award, gun, slot = STANDOUT[k]
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    row = next((r for r in view['rows'] if r['list'] == 3 and r['item'] == gun and r['parent_guid'] == view['container']
                and r['slot'] == OWNED_SLOT), None)
    kids = [c for c in by_parent.get(row['guid'], ())] if row else []
    have = any(c['item'] == k for r in view['rows'] if r['list'] == 3 for c in by_parent.get(r['guid'], ()))
    return {'gun': row, 'kits': [c for c in kids if c['list'] == 1], 'have': have,
            'fits': row is not None and all(c['list'] == 1 and c['slot'] == slot for c in kids),
            'award': award in _award_ids(inv)[0]}


def _standout_states(views, invs):
    out = {}
    for k in STANDOUT:
        sides = {who: _standout_char(views[who], invs[NTH[who]], k) for who in NTH}
        if all(s['have'] and s['award'] for s in sides.values()):
            st = 'owned'
        elif any(not s['have'] and s['gun'] is None for s in sides.values()):
            st = 'needs_gun'
        elif any(not s['have'] and not s['fits'] for s in sides.values()):
            st = 'layout'
        else:
            st = 'ready'
        out[k] = (st, sides)
    return out


def _standout_read(b, views, invs):
    out = {'active': None, 'problem': None, 'weapons': [], 'owned': 0}
    try:
        out['active'] = _active_character(b)
    except fl.FeatureError as e:
        out['problem'] = str(e)
    if invs is None or set(views) != set(NTH):
        out['problem'] = out['problem'] or 'guns_layout'
        return out
    try:
        states = _standout_states(views, invs)
    except fl.FeatureError as e:
        out['problem'] = out['problem'] or str(e)
        return out
    for k, (st, sides) in states.items():
        if st == 'owned':
            out['owned'] += 1
            continue
        award, gun, _ = STANDOUT[k]
        glabel = _label_hash(gun)[0] or _catalog_label(gun)
        out['weapons'].append({'id': fl.hexid(k), 'label': _standout_label(k), 'gun': fl.hexid(gun), 'gunLabel': glabel,
                               'name': _ITEMS_BY_HASH.get(gun), 'award': fl.hexid(award), 'state': st, 'ps5Tested': k in PS5_TESTED,
                               'story': k in STORY_STANDOUT,
                               'needs': [NAME[w] for w, s in sides.items() if not s['have'] and s['gun'] is None],
                               'rows': sum(1 for s in sides.values() if not s['have'])})
    out['weapons'].sort(key=lambda x: (x['label'].lower(), x['id']))
    return out


def _parse_standout(want):
    if want is None or want == 'all':
        return want
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    out = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        h = int(m.group(1), 16)
        if h not in out:
            out.append(h)
    return out


def _flag_span(txt, nth):
    e = money._array_end(txt, nth, F)
    return txt.rindex(b'[', 0, e) + 1, e


def _award_obj(txt, nth, key):
    s, _ = fl.walk(txt, fl.CODE, fl.key(SEC), K_INVS)
    inv = fl.elements(txt, s)[nth][0]
    aw, _ = fl.member(txt, inv, K_AWARDS)
    return fl.member(txt, aw, key)[0]


def _standout(b, want):
    if not want:
        return b, [], [], {}
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    views = {who: _view(invs[NTH[who]], who) for who in NTH}
    states = _standout_states(views, invs)
    if want == 'all':
        kits = [k for k in sorted(STANDOUT) if states[k][0] == 'ready']
    else:
        kits = []
        for k in want:
            if k not in STANDOUT:
                raise fl.FeatureError('not_offered', '%s is not a standout weapon' % _what(k))
            st, sides = states[k]
            if st == 'needs_gun':
                gl = _label_hash(STANDOUT[k][1])[0] or _catalog_label(STANDOUT[k][1]) or _what(STANDOUT[k][1])
                raise fl.FeatureError('not_offered', '%s needs the %s for %s first' % (
                    _standout_label(k), gl, ' and '.join(NAME[w] for w, sd in sides.items() if not sd['have'] and sd['gun'] is None)))
            if st == 'layout':
                raise fl.FeatureError('not_offered', "%s: the gun it goes under isn't laid out the way the game writes it" % _standout_label(k))
            if st == 'ready':
                kits.append(k)
    if not kits:
        return b, [], [], {}
    active = _active_character(b)
    plans = {who: {'rows': [], 'off': [], 'awards': []} for who in NTH}
    last = {}
    for k in kits:
        if not states[k][1][active]['have']:
            last[STANDOUT[k][1]] = k
    for k in kits:
        award, gun, slot = STANDOUT[k]
        for who, side in states[k][1].items():
            p = plans[who]
            if not side['have']:
                on = who == active and last.get(gun) == k
                p['rows'].append((side['gun']['guid'], k, slot, on))
                if on:
                    p['off'] += [c for c in side['kits'] if c not in p['off']]
            if not side['award']:
                p['awards'].append(award)
    t2, unequipped = _write_kits(t, invs, views, plans)
    s.set_text(SEC, t2)
    log = []
    for who, p in plans.items():
        if p['rows'] or p['awards']:
            log.append({'what': 'guns', 'label': 'Standout weapons added (%s)' % NAME[who], 'from': '', 'to': len(p['rows']),
                        'character': who, 'standout': len(p['rows']), 'awards': len(p['awards']),
                        'equipped': who == active and bool(p['rows']),
                        'names': [_standout_label(r[1]) for r in p['rows']],
                        'rows': len(p['rows']), 'items': [len(views[who]['items']), len(views[who]['items']) + len(p['rows'])]})
    return s.build(), log, kits, unequipped


def _legendary(b, picks):
    picks = {who: kits for who, kits in picks.items() if kits}
    if not picks:
        return b, [], {}
    s = fl.Save(b)
    t = s.text(SEC)
    _, invs = _inventories(t)
    views, plans = {}, {}
    for who in sorted(picks, key=NTH.get):
        view = views[who] = _view(invs[NTH[who]], who)
        by_parent = {}
        for r in view['rows']:
            by_parent.setdefault(r['parent_guid'], []).append(r)
        held = {c['item'] for r in view['rows'] if r['list'] == 3 for c in by_parent.get(r['guid'], ())}
        owned = {}
        for r in view['rows']:
            if r['list'] == 3 and r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
                owned.setdefault(r['item'], r)
        aw = _award_ids(invs[NTH[who]], missing_ok=True)
        have_awards = None if aw is None else set(aw[0])
        kits = sorted(k for k in picks[who] if k not in held)
        last = {LEGENDARY[k]['gun']: k for k in kits}
        p = plans[who] = {'rows': [], 'off': [], 'awards': []}
        for k in kits:
            e = LEGENDARY[k]
            row = owned.get(e['gun'])
            kids = [c for c in by_parent.get(row['guid'], ()) if c['list'] == 1] if row else None
            if row is None or not all(c['slot'] == e['slot'] for c in kids):
                raise fl.FeatureError('verify_failed')
            on = last[e['gun']] == k
            p['rows'].append((row['guid'], k, e['slot'], on))
            if on:
                p['off'] += [c for c in kids if c not in p['off']]
            award = STANDOUT.get(k)
            if award and have_awards is not None and award[1] == e['gun'] and award[0] not in have_awards and award[0] not in p['awards']:
                p['awards'].append(award[0])
        if not p['rows']:
            del plans[who]
    if not plans:
        return b, [], {}
    t2, unequipped = _write_kits(t, invs, views, plans)
    s.set_text(SEC, t2)
    log = [{'what': 'guns', 'label': 'Legendary weapons added (%s)' % NAME[who], 'from': '', 'to': len(p['rows']),
            'character': who, 'legendary': len(p['rows']), 'awards': len(p['awards']), 'equipped': True,
            'names': [LEGENDARY[r[1]]['label'] for r in p['rows']],
            'rows': len(p['rows']), 'items': [len(views[who]['items']), len(views[who]['items']) + len(p['rows'])]}
           for who, p in plans.items()]
    return s.build(), log, unequipped


def _write_kits(t, invs, views, plans):
    for who, p in plans.items():
        _item_check(who, len(views[who]['items']), len(p['rows']))
    t2 = t
    unequipped = {}
    for who, p in plans.items():
        nth = NTH[who]
        inv = invs[nth]
        flags = _column(inv[money.K_MAIN][F], True)
        for c in p['off']:
            if flags[c['pos']]:
                t2 = money._set(t2, _flag_span(t2, nth), c['pos'], 'true', 'false')
                unequipped.setdefault(who, set()).add(c['guid'])
        if p['rows']:
            batch = money.RowBatch(t2, nth)
            for parent_guid, item, slot, on in p['rows']:
                batch.add_row(batch.parent_index(parent_guid), item, slot, 1, equipped=on)
            t2 = batch.flush()
        if p['awards']:
            t2 = fl.typed_append(t2, _award_obj(t2, nth, K_AWARD_COUNTS), [b'1'] * len(p['awards']))
            t2 = fl.typed_append(t2, _award_obj(t2, nth, K_AWARD_IDS), [b'%d' % a for a in p['awards']])
    _verify_standout(t, t2, invs, views, plans, unequipped)
    return t2, unequipped


def _verify_standout(t, t2, invs, views, plans, unequipped):
    top, invs2 = _inventories(t2)
    top0, _ = _inventories(t)
    if len(invs2) != len(invs) or {k: v for k, v in top.items() if k != K_INVS} != {k: v for k, v in top0.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who is None:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        p, view = plans[who], views[who]
        if K_AWARDS in a or p['awards']:
            ids0, cnt0 = _award_ids(a)
            ids1, cnt1 = _award_ids(z)
            if ids1 != ids0 + p['awards'] or cnt1 != cnt0 + [1] * len(p['awards']):
                raise fl.FeatureError('verify_failed')
        elif K_AWARDS in z:
            raise fl.FeatureError('verify_failed')
        a2, z2 = dict(a), dict(z)
        a2.pop(K_AWARDS, None), z2.pop(K_AWARDS, None)
        if list(a) != list(z):
            raise fl.FeatureError('verify_failed')
        off = {c['pos'] for c in p['off'] if c['guid'] in unequipped.get(who, ())}
        if off:
            m = dict(a2[money.K_MAIN])
            flags = list(_column(m[F], True))
            for pos in off:
                flags[pos] = False
            m[F] = flags
            a2[money.K_MAIN] = m
        if not p['rows']:
            if a2 != z2:
                raise fl.FeatureError('verify_failed')
            continue
        plan = {'rows': [(g, k, sl, 'standout') for g, k, sl, _ in p['rows']]}
        _verify_rows(a2, z2, view, who, plan, {r[1]: r[3] for r in p['rows']})


def _verify_rows(old_inv, new_inv, old_view, who, plan, equipped):
    nv = _view(new_inv, who)
    for k in new_inv:
        if k not in (money.K_MAIN, money.K_ITEMS, money.K_PARENTS) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    for k, v in old_inv[money.K_MAIN].items():
        nvals = new_inv[money.K_MAIN][k] if isinstance(v, list) else new_inv[money.K_MAIN][k].get('$data', [])
        ovals = v if isinstance(v, list) else v.get('$data', [])
        if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[money.K_MAIN][k].get('$content')):
            raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']) for r in old_view['rows']}
    added = [r for r in nv['rows'] if (r['list'], r['pos']) not in old_rows]
    if len(added) != len(plan['rows']) or any(r['list'] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    qty = _column(new_inv[money.K_MAIN][Q], False)
    flag = _column(new_inv[money.K_MAIN][F], True)
    if any(qty[r['pos']] != 1 or flag[r['pos']] is not equipped[r['item']] for r in added):
        raise fl.FeatureError('verify_failed')
    want = Counter((p, i, sl) for p, i, sl, _ in plan['rows'])
    got = Counter((r['parent_guid'], r['item'], r['slot']) for r in added)
    if want != got:
        raise fl.FeatureError('verify_failed')


def _what(h):
    label = _label_hash(h)[0]
    if not label:
        import itemcatalog
        label = next((e.get('t') for e in itemcatalog.ITEMS if int(e['id'], 16) == h), None)
    return ("Weapon '%s' (0x%08X)" % (label, h)) if label else 'Weapon 0x%08X' % h


def _parse_specs(want, allowed):
    by_id = {J(sp): sp for sp in allowed}
    if want == 'all':
        return list(allowed), False
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    specs = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        sp = by_id.get(int(m.group(1), 16))
        if sp is None:
            raise fl.FeatureError('not_offered', '%s is not offered here' % _what(int(m.group(1), 16)))
        if sp not in specs:
            specs.append(sp)
    return [sp for sp in allowed if sp in specs], True


def _parse_copy(want):
    if want == 'all':
        return 'all', False
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    hashes = []
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        h = int(m.group(1), 16)
        if h not in hashes:
            hashes.append(h)
    return hashes, True


def _choice(choice):
    if not isinstance(choice, dict) or set(choice) - (set(NTH) | {'experimental', 'copy'}):
        raise fl.FeatureError('bad_request')
    out = {'verified': {}, 'experimental': {}, 'copy': {}}
    for who in NTH:
        if choice.get(who) is not None:
            out['verified'][who] = _parse_specs(choice[who], OFFERED[who])
    for key, parser in (('experimental', lambda w, who: _parse_specs(w, EXPERIMENTAL[who])),
                        ('copy', lambda w, who: _parse_copy(w))):
        sub = choice.get(key)
        if sub is None:
            continue
        if not isinstance(sub, dict) or set(sub) - set(NTH):
            raise fl.FeatureError('bad_request')
        for who in NTH:
            if sub.get(who) is not None:
                out[key][who] = parser(sub[who], who)
    for who in NTH:
        seen = set()
        for bucket in ('verified', 'experimental', 'copy'):
            if who not in out[bucket]:
                continue
            items_, named = out[bucket][who]
            if not named:
                continue
            hashes = {J(x) if isinstance(x, str) else x for x in items_}
            if seen & hashes:
                raise fl.FeatureError('bad_request')
            seen |= hashes
    return out


def _token(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _member_span(t, nth, key):
    k = b'"%s":' % key.encode()
    vs = t.index(k, money._main(t, nth)) + len(k)
    if t[vs] not in b'{[':
        raise fl.FeatureError('guns_layout')
    return vs, fl.value_end(t, vs)


def _append_weapon_row(t, nth, values):
    ws, _ = _member_span(t, nth, K_WEAPONS)
    mem = fl.members(t, ws)
    if tuple(k for k, _, _ in mem) != WEAPON_COLUMNS:
        raise fl.FeatureError('guns_layout')
    row = len(fl.typed_values(t, mem[0][1])[1])
    for k, vs, ve in reversed(mem):
        tok = _token(values[k])
        if t[vs] == ord('['):
            t = t[:ve - 1] + (b',' if ve - vs > 2 else b'') + tok + t[ve - 1:]
        else:
            t = fl.typed_append(t, vs, [tok])
    return money._append(t, nth, money.K_ITEMS, b'%d' % ((row << 4) | 3)), row


def _add_history(t, nth, specs):
    for h in sorted(specs):
        hs, he = _member_span(t, nth, K_HISTORY)
        els = fl.elements(t, hs)
        tok = b'{"$data":"0x%08x"}' % h
        pos = next((a for a, z in els if int(json.loads(t[a:z])['$data'], 16) > h), None)
        if pos is None:
            t = t[:he - 1] + (b',' if els else b'') + tok + t[he - 1:]
        else:
            t = t[:pos] + tok + b',' + t[pos:]
    return t


def _add_planned(batch, who, wp, view):
    cidx = batch.parent_index(view['container'])
    g = money._fresh_guid(batch.v)
    thrown = wp['thrown']
    t = batch.flush()
    damage, x73 = THROWN_COLUMNS.get(wp['item'], (0, 0)) if thrown else (0, 0)
    batch.txt, _ = _append_weapon_row(t, batch.nth, {
        G: g, P: cidx, I: wp['item'], S: UNOWNED_SLOT if thrown else OWNED_SLOT, Q: 1, F: False, DAMAGE: damage, ATTACH: M32, X73: x73,
        LOCATIONS: INVENTORY_ID[who] if thrown else 0, SOURCES: 0 if thrown else INVENTORY_ID[who],
        FAVOURITE: True, X08: True, X59: False})
    batch.v['items_n'] += 1
    if thrown:
        ammo_h, amount = wp['ammo']
        ridx = batch.parent_index(view['root'])
        batch.add_row(ridx, ammo_h, AMMO_SLOT, amount)
        return
    node_guids = []
    for pidx, item_h, slot_h, qty, eq in wp['tree']:
        parent_guid = g if pidx < 0 else node_guids[pidx]
        pi = batch.parent_index(parent_guid)
        _, ng = batch.add_row(pi, item_h, slot_h, qty, equipped=eq)
        node_guids.append(ng)


def _tree_sig_planned(tree):
    children = {}
    for i, (pidx, item_h, slot_h, qty, eq) in enumerate(tree):
        children.setdefault(pidx, []).append((i, item_h, slot_h, qty, eq))

    def sig(parent):
        out = []
        for i, item_h, slot_h, qty, eq in children.get(parent, ()):
            out.append((item_h, slot_h, qty, eq, sig(i)))
        return tuple(sorted(out))
    return sig(-1)


def _tree_sig_actual(parent_guid, by_parent, main_qty, main_flag):
    out = []
    for r in by_parent.get(parent_guid, ()):
        if r['list'] != 1:
            raise fl.FeatureError('verify_failed')
        out.append((r['item'], r['slot'], main_qty[r['pos']], main_flag[r['pos']],
                    _tree_sig_actual(r['guid'], by_parent, main_qty, main_flag)))
    return tuple(sorted(out))


def _verify(old_inv, new_inv, old_view, who, planned, history_add):
    nv = _view(new_inv, who)
    if set(new_inv) != set(old_inv) or list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in LISTS + (money.K_ITEMS, money.K_PARENTS, K_HISTORY) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']): r for r in old_view['rows']}
    added = []
    for r in nv['rows']:
        o = old_rows.get((r['list'], r['pos']))
        if o is None:
            added.append(r)
            continue
        if any(r[k] != o[k] for k in ('guid', 'parent', 'item', 'slot')):
            raise fl.FeatureError('verify_failed')
    for li, L in enumerate(LISTS, 1):
        for k, v in old_inv[L].items():
            nvals = new_inv[L][k] if isinstance(v, list) else new_inv[L][k].get('$data', [])
            ovals = v if isinstance(v, list) else v.get('$data', [])
            if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[L][k].get('$content')):
                raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    if len(added) != sum(wp['rows'] for wp in planned):
        raise fl.FeatureError('verify_failed')
    added_w = [r for r in added if r['list'] == 3]
    if len(added_w) != len(planned):
        raise fl.FeatureError('verify_failed')
    by_parent = {}
    for r in added:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    main_qty = _column(new_inv[money.K_MAIN][Q], False)
    main_flag = _column(new_inv[money.K_MAIN][F], True)
    w_by_item = {r['item']: r for r in added_w}
    if len(w_by_item) != len(planned):
        raise fl.FeatureError('verify_failed')
    root_ammo_actual = []
    for r in by_parent.get(old_view['root'], ()):
        if r['list'] != 1 or r['slot'] != AMMO_SLOT:
            raise fl.FeatureError('verify_failed')
        root_ammo_actual.append((r['item'], main_qty[r['pos']], main_flag[r['pos']]))
    root_ammo_expected = []
    W = new_inv[K_WEAPONS]
    for wp in planned:
        wr = w_by_item.get(wp['item'])
        if wr is None or wr['parent_guid'] != old_view['container']:
            raise fl.FeatureError('verify_failed')
        thrown = wp['thrown']
        if wr['slot'] != (UNOWNED_SLOT if thrown else OWNED_SLOT):
            raise fl.FeatureError('verify_failed')
        val = {k: (v if isinstance(v, list) else v['$data'])[wr['pos']] for k, v in W.items()}
        damage, x73 = THROWN_COLUMNS.get(wp['item'], (0, 0)) if thrown else (0, 0)
        want = {Q: 1, F: False, DAMAGE: damage, ATTACH: M32, X73: x73, LOCATIONS: INVENTORY_ID[who] if thrown else 0,
                SOURCES: 0 if thrown else INVENTORY_ID[who], FAVOURITE: True, X08: True, X59: False}
        if any(val[k] != v for k, v in want.items()):
            raise fl.FeatureError('verify_failed')
        if thrown:
            if by_parent.get(wr['guid']):
                raise fl.FeatureError('verify_failed')
            root_ammo_expected.append((wp['ammo'][0], wp['ammo'][1], False))
        else:
            if _tree_sig_actual(wr['guid'], by_parent, main_qty, main_flag) != _tree_sig_planned(wp['tree']):
                raise fl.FeatureError('verify_failed')
    if sorted(root_ammo_actual) != sorted(root_ammo_expected):
        raise fl.FeatureError('verify_failed')
    if nv['history'] != sorted(set(old_view['history']) | set(history_add)) or len(nv['history']) != len(old_view['history']) + len(history_add):
        raise fl.FeatureError('verify_failed')
    return nv


def _add_guns(b, want):
    targets = {w for bucket in want.values() for w in bucket}
    if not targets:
        return b, [], [], False
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    need_views = set(targets) | {OTHER[w] for w in want['copy']}
    views = {who: _view(invs[NTH[who]], who) for who in need_views}
    sources = {OTHER[w]: _copy_sources(invs[NTH[OTHER[w]]], views[OTHER[w]]) for w in want['copy']}
    log, discovered, any_experimental = [], [], False
    plan = {}
    for who in sorted(targets, key=lambda w: NTH[w]):
        view = views[who]
        add, seen = [], set()
        if who in want['copy']:
            req, named = want['copy'][who]
            src = sources[OTHER[who]]
            hashes = sorted(src, key=lambda h: (src[h]['label'].lower(), h)) if req == 'all' else req
            for h in hashes:
                if h in view['weapons']:
                    continue
                wp = src.get(h)
                if wp is None:
                    if named:
                        raise fl.FeatureError('not_offered', "%s can't be copied: %s doesn't carry it" % (_what(h), NAME[OTHER[who]]))
                    continue
                state = _plan_state(wp, view)
                if state == 'ammo_only' and named:
                    raise fl.FeatureError('not_offered', '%s: %s has its ammo only, so it is left alone' % (_what(h), NAME[who]))
                if state == 'can_add' and h not in seen:
                    add.append(wp); seen.add(h); any_experimental = True
        for bucket, mode in (('verified', 'verified'), ('experimental', 'experimental')):
            if who not in want[bucket]:
                continue
            specs, named = want[bucket][who]
            for spec in specs:
                h = J(spec)
                if h in seen:
                    continue
                state = _state(spec, view)
                if state == 'ammo_only' and named:
                    raise fl.FeatureError('not_offered', '%s: %s has its ammo only, so it is left alone' % (_what(h), NAME[who]))
                if state == 'can_add':
                    add.append(_recipe_plan(spec, mode)); seen.add(h)
                    if mode == 'experimental':
                        any_experimental = True
        if not add:
            continue
        _item_check(who, len(view['items']), sum(wp['rows'] for wp in add))
        plan[who] = (view, add)
    if not plan:
        return b, [], [], False
    t2 = t
    history = {}
    for who, (view, add) in plan.items():
        nth = NTH[who]
        batch = money.RowBatch(t2, nth)
        for wp in add:
            _add_planned(batch, who, wp, view)
        t2 = batch.flush()
        history[who] = [wp['item'] for wp in add if not wp['thrown'] and wp['item'] not in view['history']]
        if history[who]:
            t2 = _add_history(t2, nth, history[who])
    top2, invs2 = _inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plan:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        view, add = plan[who]
        hist = history[who]
        _verify(a, z, view, who, add, hist)
        added_recipes = [wp for wp in add if wp['mode'] != 'copy']
        copied = [wp for wp in add if wp['mode'] == 'copy']
        n_before = len(view['items'])
        n_after = n_before + sum(wp['rows'] for wp in add)
        if added_recipes:
            log.append({'what': 'guns', 'label': 'Guns added (%s)' % NAME[who], 'from': '', 'to': len(added_recipes),
                        'character': who, 'guns': [fl.hexid(wp['item']) for wp in added_recipes],
                        'names': [wp['label'] for wp in added_recipes],
                        'rows': sum(wp['rows'] for wp in added_recipes), 'items': [n_before, n_after],
                        'history': len([wp for wp in added_recipes if wp['item'] in hist])})
        if copied:
            log.append({'what': 'guns', 'label': 'Guns copied to %s' % NAME[who], 'from': NAME[OTHER[who]],
                        'to': len(copied), 'character': who, 'guns': [fl.hexid(wp['item']) for wp in copied],
                        'names': [wp['label'] for wp in copied],
                        'rows': sum(wp['rows'] for wp in copied), 'items': [n_before, n_after],
                        'history': len([wp for wp in copied if wp['item'] in hist])})
        discovered += [wp['item'] for wp in add if wp['item'] not in discovered]
    s.set_text(SEC, t2)
    return s.build(), log, discovered, any_experimental


EXTRA_KEYS = ('variants', 'mods', 'named', 'discover', 'complete', 'legendary', 'standout')


def _parse_owned(want):
    if want == 'all':
        return 'all'
    if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
        raise fl.FeatureError('bad_request')
    out = set()
    for x in want:
        m = _HEX.fullmatch(x)
        if not m:
            raise fl.FeatureError('bad_request')
        out.add(int(m.group(1), 16))
    return out


def _extras(choice):
    out = {'variants': {}, 'mods': {}, 'named': False, 'discover': False, 'legendary': {}}
    if not isinstance(choice, dict):
        raise fl.FeatureError('bad_request')
    for k in ('named', 'discover', 'complete'):
        if k in choice and not isinstance(choice[k], bool):
            raise fl.FeatureError('bad_request')
    for key in ('variants', 'mods', 'legendary'):
        sub = choice.get(key)
        if sub is None:
            continue
        if not isinstance(sub, dict) or set(sub) - set(NTH):
            raise fl.FeatureError('bad_request')
        for who in NTH:
            if sub.get(who) is not None:
                out[key][who] = _parse_owned(sub[who])
    out['named'] = bool(choice.get('named'))
    out['discover'] = bool(choice.get('discover'))
    if choice.get('complete'):
        for who in NTH:
            out['variants'][who] = out['mods'][who] = 'all'
        out['discover'] = True
    return out


def _ext_plan(view, who, variants, mods, named, legendary=None, eq=None):
    by_parent = {}
    for r in view['rows']:
        by_parent.setdefault(r['parent_guid'], []).append(r)
    owned = {}
    for r in view['rows']:
        if r['list'] == 3 and r['parent_guid'] == view['container'] and r['slot'] == OWNED_SLOT:
            owned.setdefault(r['item'], r)
    rows, touched, kits_seen, kits_named, fit = [], set(), [], [], set()
    for h, wr in sorted(owned.items()):
        kids = [c for c in by_parent.get(wr['guid'], ()) if c['list'] == 1]
        have = {c['item'] for c in kids}
        ks = gunvariants.KIT_SLOT.get(h)
        if variants is not None and (variants == 'all' or h in variants) and ks is not None and all(c['slot'] == ks for c in kids):
            seen_k = gunvariants.VARIANTS.get(h, (None, ()))[1]
            named_k = gunvariants.NAMED_VARIANTS.get(h, ()) if named else ()
            for k in tuple(seen_k) + tuple(named_k):
                if k not in have:
                    have.add(k)
                    rows.append((wr['guid'], k, ks, 'variant'))
                    touched.add(h)
                    (kits_seen if k in seen_k else kits_named).append(k)
        em = gunvariants.EXTRA_MODS.get(h)
        if mods is not None and (mods == 'all' or h in mods) and em:
            kit_row = next((c for c in kids if c['item'] == em[0]), None)
            if kit_row is not None:
                mhave = {c['item'] for c in by_parent.get(kit_row['guid'], ())}
                fitted = {c['slot'] for c in by_parent.get(kit_row['guid'], ()) if c['guid'] in (eq or ())}
                for m, sl in em[1]:
                    if m not in mhave:
                        mhave.add(m)
                        rows.append((kit_row['guid'], m, sl, 'mod'))
                        if sl not in fitted:
                            fitted.add(sl)
                            fit.add(len(rows) - 1)
                        touched.add(h)
        if legendary and ks is not None and all(c['slot'] == ks for c in kids):
            for k in sorted(legendary):
                if LEGENDARY[k]['gun'] == h and k not in have:
                    have.add(k)
                    rows.append((wr['guid'], k, ks, 'legendary'))
                    touched.add(h)
    return {'rows': rows, 'fit': fit, 'guns': sorted(touched), 'seen': kits_seen, 'named': kits_named}


def _verify_ext(old_inv, new_inv, old_view, who, plan):
    nv = _view(new_inv, who)
    if list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in (money.K_MAIN, money.K_ITEMS, money.K_PARENTS) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    for k, v in old_inv[money.K_MAIN].items():
        nvals = new_inv[money.K_MAIN][k] if isinstance(v, list) else new_inv[money.K_MAIN][k].get('$data', [])
        ovals = v if isinstance(v, list) else v.get('$data', [])
        if nvals[:len(ovals)] != ovals or (isinstance(v, dict) and v.get('$content') != new_inv[money.K_MAIN][k].get('$content')):
            raise fl.FeatureError('verify_failed')
    if nv['items'][:len(old_view['items'])] != old_view['items'] or nv['parents'][:len(old_view['parents'])] != old_view['parents']:
        raise fl.FeatureError('verify_failed')
    old_rows = {(r['list'], r['pos']) for r in old_view['rows']}
    added = [r for r in nv['rows'] if (r['list'], r['pos']) not in old_rows]
    if len(added) != len(plan['rows']) or any(r['list'] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    qty = _column(new_inv[money.K_MAIN][Q], False)
    flag = _column(new_inv[money.K_MAIN][F], True)
    if any(qty[r['pos']] != 1 for r in added):
        raise fl.FeatureError('verify_failed')
    fit = plan.get('fit') or set()
    want = Counter((p, i, sl, n in fit) for n, (p, i, sl, _) in enumerate(plan['rows']))
    got = Counter((r['parent_guid'], r['item'], r['slot'], flag[r['pos']]) for r in added)
    if want != got:
        raise fl.FeatureError('verify_failed')
    if fit:
        on = Counter((r['parent_guid'], r['slot']) for r in nv['rows'] if r['list'] == 1 and flag[r['pos']] is True)
        if any(on[(r['parent_guid'], r['slot'])] != 1 for r in added if flag[r['pos']] is True):
            raise fl.FeatureError('verify_failed')
    return nv


def _extend(b, extra):
    who_list = sorted(set(extra['variants']) | set(extra['mods']) | set(extra['legendary']), key=NTH.get)
    if not who_list:
        return b, [], [], []
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = _inventories(t)
    plans = {}
    for who in who_list:
        view = _view(invs[NTH[who]], who)
        flags = _column(invs[NTH[who]][money.K_MAIN][F], True)
        fitted = {r['guid'] for r in view['rows'] if r['list'] == 1 and flags[r['pos']] is True}
        plan = _ext_plan(view, who, extra['variants'].get(who), extra['mods'].get(who), extra['named'], extra['legendary'].get(who), fitted)
        if not plan['rows']:
            continue
        _item_check(who, len(view['items']), len(plan['rows']))
        plans[who] = (view, plan)
    if not plans:
        return b, [], [], []
    t2 = t
    for who, (view, plan) in plans.items():
        batch = money.RowBatch(t2, NTH[who])
        for n, (parent_guid, item, slot, _) in enumerate(plan['rows']):
            batch.add_row(batch.parent_index(parent_guid), item, slot, 1, equipped=n in plan['fit'])
        t2 = batch.flush()
    top2, invs2 = _inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log, seen, named = [], [], []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        view, plan = plans[who]
        _verify_ext(a, z, view, who, plan)
        nv = sum(1 for r in plan['rows'] if r[3] == 'variant')
        nl = sum(1 for r in plan['rows'] if r[3] == 'legendary')
        log.append({'what': 'guns', 'label': 'Gun finishes and parts added (%s)' % NAME[who], 'from': '', 'to': len(plan['rows']),
                    'character': who, 'variants': nv, 'mods': len(plan['rows']) - nv - nl, 'legendary': nl,
                    'names': [LEGENDARY[r[1]]['label'] for r in plan['rows'] if r[3] == 'legendary'],
                    'guns': [fl.hexid(h) for h in plan['guns']],
                    'rows': len(plan['rows']), 'items': [len(view['items']), len(view['items']) + len(plan['rows'])]})
        seen += plan['seen']
        named += plan['named']
    s.set_text(SEC, t2)
    return s.build(), log, seen, named


def _discover(out, log, hashes, everything, named_kits):
    if not hashes and not everything:
        return out, log
    import checklist
    import compendium
    found = {h for h, _ in compendium._lists(fl.Save(out).text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    cands = {c['hash']: c for c in compendium.CANDIDATES[compendium.T_WEAPONS]}
    ids = set(hashes) - UNLISTED
    if everything:
        ids |= {h for h, c in cands.items() if c['grade'] == 'seen'}
        if named_kits:
            ids |= {h for h, c in cands.items() if (c['name'] or '').startswith('weaponkit_') and not c['name'].endswith('_001')}
    missing = sorted(h for h in ids if h not in found and h in cands)
    if not missing:
        return out, log
    req = {'groups': ['weapons'], 'ids': [fl.hexid(h) for h in missing]}
    if any(cands[h]['grade'] != 'seen' for h in missing):
        req['unverified_ok'] = True
    out, clog = compendium.apply(out, req)
    if not any(x.get('what') == 'compendium' and x.get('added') == len(missing) for x in clog):
        raise fl.FeatureError('verify_failed')
    log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium' else x for x in clog]
    out, klog = checklist.apply(out, {'overall': 'recompute'})
    log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    return out, log


def _legendary_picks(b, extra, want):
    if not extra['legendary']:
        return
    if not LEGENDARY_WORKING:
        for who, req in list(extra['legendary'].items()):
            if req != 'all' and req:
                raise fl.FeatureError('not_offered', 'Legendary weapons are not working yet (%s)' % _what(sorted(req)[0]))
            extra['legendary'][who] = set()
        return
    _, invs = _inventories(fl.Save(b).text(SEC))
    for who, req in list(extra['legendary'].items()):
        states = _legendary_states(_view(invs[NTH[who]], who), who)
        if req == 'all':
            kits = {k for k, st in states.items() if st in ('add', 'with_gun')}
        else:
            kits = set()
            for k in req:
                st = states.get(k, None)
                if k not in LEGENDARY or st is None:
                    raise fl.FeatureError('not_offered', '%s is not offered to %s' % (_what(k), NAME[who]))
                if st != 'owned':
                    kits.add(k)
        for k in sorted(kits):
            if states[k] != 'with_gun':
                continue
            spec, bucket = _gun_spec_for(LEGENDARY[k]['gun'], who)
            specs, named = want[bucket].get(who, ([], True))
            if spec not in specs:
                want[bucket][who] = (list(specs) + [spec], named)
        extra['legendary'][who] = kits


def apply(b, choice):
    extra = _extras(choice)
    want = _choice({k: v for k, v in choice.items() if k not in EXTRA_KEYS})
    if choice.get('complete'):
        for who in NTH:
            want['verified'][who] = _parse_specs('all', OFFERED[who])
            want['experimental'][who] = _parse_specs('all', EXPERIMENTAL[who])
    standout = _parse_standout(choice.get('standout'))
    before = held_weapons(b)
    _legendary_picks(b, extra, want)
    out, log, discovered, _ = _add_guns(b, want)
    out, llog, unequipped = _legendary(out, extra['legendary'])
    log += llog
    out, xlog, seen, named = _extend(out, dict(extra, legendary={}))
    log += xlog
    out, slog, picked_up, s_off = _standout(out, standout)
    log += slog
    for who, guids in s_off.items():
        unequipped.setdefault(who, set()).update(guids)
    legend = sorted({k for kits in extra['legendary'].values() for k in kits})
    out, log = _discover(out, log, list(discovered) + list(seen) + list(named) + legend + picked_up, extra['discover'], extra['named'])
    if out is not b:
        import weaponunlocks
        out, ulog = weaponunlocks.after_edit(out)
        log += ulog
    if legend:
        _, invs = _inventories(fl.Save(out).text(SEC))
        for who, kits in extra['legendary'].items():
            states = _legendary_states(_view(invs[NTH[who]], who), who)
            if any(states.get(k) != 'owned' for k in kits):
                raise fl.FeatureError('verify_failed')
    for who, guids in unequipped.items():
        for g in guids:
            if g in before.get(who, {}):
                before[who][g] = before[who][g][:5] + (False,)
    check_kept(before, held_weapons(out))
    return out, log
