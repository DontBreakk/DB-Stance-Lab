# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import featurelib as fl
import gangs
import garmentnames
import items
import money

FEATURE = 'hideoutWatches'
J = money.joaat

BRANDS = {'Crowex Watch': 'crowex', 'Blanc & Giroux Watch': 'blancgiroux', 'Novak Watch': 'novak'}
LOCATION_GARMENT = {
    'compoundkoltbowlingalley': ('jason', 'garment_s01_watchcrowex_mr1_002_002'),
    'compoundlapolillanegrafishwarehouse': ('lucia', 'garment_s01_watchcrowex_fr1_002_001'),
    'compoundguardiabrothersstagingpoint': ('lucia', 'garment_s01_watchcrowex_fr1_000_001'),
    'compoundguardiabrothersdistributioncenter': ('jason', 'garment_s01_watchblancgiroux_mr1_000_003'),
    'compoundcriminalweaponsexport': ('lucia', 'garment_s01_watchcrowex_fr1_002_003'),
}
STORY_WATCHES = (('jason', 'garment_s01_watchcrowex_mr1_002_001'),)
COLLECTIBLE_GARMENT = {'blancgiroux005': ('lucia', 'garment_s01_watchblancgiroux_fr1_000_001'),
                       'blancgiroux003': ('jason', 'garment_s01_watchblancgiroux_mr1_001_001')}
WHO_CODE = {'lucia': 'L', 'jason': 'J'}


def _watches(who, brand=None):
    return {h: e['n'] for h, e in items.ITEMS.items() if 'watch' in e.get('tg', []) and e.get('c') == WHO_CODE[who]
            and (brand is None or e['n'].startswith('garment_s01_watch' + brand + '_'))}


def brand_owned(owned, brand):
    for who in ('lucia', 'jason'):
        game = {h for h in _watches(who, brand) if 'game' in items.ITEMS[h].get('tg', [])}
        if not game or not game <= owned.get(who, set()):
            return False
    return True


def _owned(b):
    _, invs = items.guns._inventories(fl.Save(b).text(money.SEC_INV))
    owned, worn = {}, {}
    for who, _, nth in items.CHARACTERS:
        inv = invs[nth]
        v = items.guns._view(inv, who)
        flags = items._column(inv[items.K_WARDROBE][items.F])
        mine = _watches(who)
        rows = [r for r in v['rows'] if r['item'] in mine and r['list'] == 4]
        owned[who] = {r['item'] for r in rows}
        worn[who] = {r['item'] for r in rows if r['pos'] < len(flags) and flags[r['pos']] is True}
    return owned, worn


def _collectibles_found(b):
    import collectibles2 as c2
    try:
        tabs = c2._tables(fl.Save(b).text(c2.SEC))
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError):
        return set()
    out = set()
    for name, h in c2.WATCHES.items():
        ps = tabs['U']['pos'].get(h & fl.M32)
        if ps and c2._entry(tabs, 'U', ps[0])[1] in (c2.DONE, c2.RETURNED):
            out.add(name)
    return out


def read(b):
    try:
        g = gangs.read(b)
        owned, worn = _owned(b)
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return {'feature': FEATURE, 'locations': [], 'problem': 'layout_changed', 'risk': 'experimental', 'offered': False}
    found = _collectibles_found(b)
    keep = {(w, J(n)) for w, n in STORY_WATCHES}
    keep |= {(w, J(n)) for c, (w, n) in COLLECTIBLE_GARMENT.items() if c in found}
    taken_watch = []
    stuck = []
    for loc in g['locations']:
        for sl in loc['items']:
            brand = BRANDS.get(sl['item'] or '')
            if brand is None:
                continue
            (taken_watch if sl['taken'] else stuck).append((loc, sl, brand))
    for loc, _, _ in taken_watch:
        if loc['owner'] in LOCATION_GARMENT:
            w, n = LOCATION_GARMENT[loc['owner']]
            keep.add((w, J(n)))
    out = []
    for loc, sl, brand in stuck:
        targets, basis = set(), 'known'
        if brand == 'novak':
            basis = 'no_garment'
        elif loc['owner'] in LOCATION_GARMENT:
            w, n = LOCATION_GARMENT[loc['owner']]
            if J(n) in owned[w]:
                targets.add((w, J(n)))
        else:
            basis = 'bulk'
            for w in ('lucia', 'jason'):
                whole = _watches(w, brand)
                mine = set(whole) & owned[w]
                if whole and (set(whole) <= owned[w] or any('edited' in items.ITEMS[h]['tg'] for h in mine)):
                    targets |= {(w, h) for h in mine}
        targets -= keep
        is_worn = sorted(items.ITEMS[h]['n'] for w, h in targets if h in worn[w])
        why = ('no_garment' if basis == 'no_garment' else 'worn' if is_worn
               else 'not_owned' if not targets else None)
        out.append({'owner': loc['owner'], 'label': loc['label'], 'gang': loc['gang'], 'item': sl['item'], 'brand': brand,
                    'slot': sl['slot'], 'basis': basis, 'canRepair': why is None, 'why': why, 'worn': is_worn,
                    'garments': [{'who': w, 'name': items.ITEMS[h]['n'], 'id': '%08x' % h, 'label': (garmentnames.parts(h) or [None])[0]}
                                 for w, h in sorted(targets, key=lambda x: (x[0] != 'lucia', items.ITEMS[x[1]]['n']))]})
    return {'feature': FEATURE, 'locations': out, 'risk': 'experimental', 'offered': any(x['canRepair'] for x in out),
            'keep': [{'who': w, 'name': items.ITEMS[h]['n']} for w, h in sorted(keep) if h in owned.get(w, ())]}


def gangs_owners():
    return {name if isinstance(name, str) else (gangs.CRACKED[name][0] if name in gangs.CRACKED else fl.hexid(name))
            for name, *_ in gangs.LOCATIONS}


def apply(b, choice=None):
    if not isinstance(choice, dict) or set(choice) - {'locations', 'watches'}:
        raise fl.FeatureError('bad_request')
    want = choice.get('locations', [])
    if want != 'all' and (not isinstance(want, list) or not all(isinstance(x, str) for x in want)):
        raise fl.FeatureError('bad_request')
    each = choice.get('watches', {})
    if not isinstance(each, dict) or not all(isinstance(k, str) and isinstance(v, list) and all(isinstance(i, str) for i in v)
                                             for k, v in each.items()):
        raise fl.FeatureError('bad_request')
    r = read(b)
    if r.get('problem'):
        raise fl.FeatureError(r['problem'])
    offered = {x['owner']: x for x in r['locations'] if x['canRepair']}
    asked = set(offered) if want == 'all' else set(want) | set(each)
    if any(x['owner'] in asked and x['why'] == 'worn' for x in r['locations']) and want != 'all':
        raise fl.FeatureError('garment_worn')
    stuck = {x['owner'] for x in r['locations']}
    if any(x not in stuck and x not in gangs_owners() for x in asked):
        raise fl.FeatureError('not_offered')
    targets = {'lucia': set(), 'jason': set()}
    picks = []
    for o in sorted(asked & set(offered)):
        loc = offered[o]
        if loc['basis'] == 'known':
            if each.get(o):
                raise fl.FeatureError('not_offered')
            if want == 'all' or o in want:
                targets_add = [(g['who'], int(g['id'], 16)) for g in loc['garments']]
            else:
                continue
        else:
            ids = {g['id']: g for g in loc['garments']}
            chosen = [x.lower() for x in each.get(o, [])]
            brand = {'%08x' % h for w in ('lucia', 'jason') for h in _watches(w, loc['brand'])}
            if any(x not in brand for x in chosen):
                raise fl.FeatureError('not_offered')
            targets_add = [(ids[x]['who'], int(x, 16)) for x in chosen if x in ids]
        if targets_add:
            picks.append(o)
        for w, h in targets_add:
            targets[w].add(h)
    if not any(targets.values()):
        return b, []
    s = fl.Save(b)
    t2, removed = items.remove_garments(s.text(money.SEC_INV), targets)
    if not removed:
        return b, []
    s.set_text(money.SEC_INV, t2)
    log = [{'what': 'completion', 'label': 'Hideout watches removed (%s)' % items.NAME[w], 'from': '', 'to': len(hs),
            'character': w, 'items': sorted(items.ITEMS[h]['n'] for h in hs),
            'hideouts': [offered[o]['label'] for o in picks]}
           for w, hs in removed.items()]
    return s.build(), log
