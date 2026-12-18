# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
from collections import Counter, defaultdict

import featurelib as fl
import gamenames
import garmentnames
import guns
import itemcatalog
import money
import weaponunlocks

FEATURE = 'items'
SEC = money.SEC_INV
J = money.joaat
M32 = fl.M32
U64 = (1 << 64) - 1
G, P, I, S, Q, F = money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG
K_WEAR = '$0x9dac6294'
K_INVS, K_HISTORY = guns.K_INVS, guns.K_HISTORY
LISTS = guns.LISTS
K_WEAPONS, K_WARDROBE = money.K_SUBLISTS[1], money.K_SUBLISTS[2]
WARDROBE_COLUMNS = (G, P, I, S, Q, F, K_WEAR)
CHARACTERS, NTH, NAME, INVENTORY_ID = guns.CHARACTERS, guns.NTH, guns.NAME, guns.INVENTORY_ID
WHO_CODE = {'lucia': 'L', 'jason': 'J'}
OWNED, UNOWNED, AMMO_SLOT = guns.OWNED_SLOT, guns.UNOWNED_SLOT, guns.AMMO_SLOT
WARDROBE, WARDROBE_SLOT = J('wardrobe'), J('slotid_wardrobe')
PHONE, PHONE_SLOT = J('phone_mod_container'), J('slotid_phone_mods')
ITEM_LIMIT, ITEM_MAX, ITEM_HEADROOM = money.ITEM_LIMIT, money.ITEM_MAX, money.ITEM_HEADROOM


def item_over(n, add):
    return money.item_over(n, add, ITEM_MAX, ITEM_HEADROOM)


def item_limit(who, n, add):
    return fl.FeatureError('item_limit', money.item_detail(who, n, add, ITEM_MAX, ITEM_HEADROOM))

ITEMS = {int(e['id'], 16): e for e in itemcatalog.ITEMS}
GUNS = {int(w, 16): g for w, g in itemcatalog.GUNS.items()}
PART_KINDS = ('attachment', 'camo', 'finish')
PHONE_KINDS = ('phone_case', 'phone_tint', 'phone_wallpaper', 'phone_ringtone')
ORDER = {'weapon': 0, 'weapon_kit': 1, 'attachment': 2, 'camo': 2, 'finish': 2}


def _h(x):
    return int(x, 16) if isinstance(x, str) else x


def _hex(x):
    if not isinstance(x, str):
        raise fl.FeatureError('bad_request')
    s = x[2:] if x[:2].lower() == '0x' else x
    if len(s) != 8 or any(c not in '0123456789abcdefABCDEF' for c in s):
        raise fl.FeatureError('bad_request')
    return int(s, 16)


GEAR_KINDS = ('weapon', 'weapon_kit') + PART_KINDS
SHOWN_ITEMS = [dict(e, t=gamenames.text(e['id'])) if e['k'] in GEAR_KINDS and not e.get('t') and gamenames.text(e['id']) else e
               for e in itemcatalog.ITEMS]
import npcgarments  # noqa: E402
import garmentfamilies  # noqa: E402

FAMILIES_PAGE = garmentfamilies.for_page()
SHOWN_ITEMS = [dict(e, **({'wb': npcgarments.WORN_BY[e['id']]} if e['id'] in npcgarments.WORN_BY else {}),
                    **({'wm': npcgarments.SAME_MODEL[e['id']]} if e['id'] in npcgarments.SAME_MODEL else {}))
               if e['id'] in npcgarments.WORN_BY or e['id'] in npcgarments.SAME_MODEL else e for e in SHOWN_ITEMS]

TRY_ON = {
    'c98f25b5': {'who': 'jason', 'cat': 'full',
                 'words': ['bondage', 'gimp', 'latex', 'bodysuit', 'body suit', 'full body', 'mask suit', 'mask', 'catsuit',
                           'one-piece', 'costume', 'black']},
}
import tryonpieces  # noqa: E402
TRY_ON.update(tryonpieces.try_on())


def _only_in():
    import gamewardrobeitems
    import outfitdata
    where = {}
    for o in outfitdata.OUTFITS:
        n = o.get('mission') or o.get('name')
        for g, _ in o['kits']:
            if n and n not in where.setdefault(g, []):
                where[g].append(n)
    out = {}
    for k, f in garmentfamilies.FAMILIES.items():
        for h in f[6]:
            if int(h, 16) in ITEMS or h in TRY_ON:
                continue
            nd = gamewardrobeitems.NOT_OFFERED.get(h)
            out[h] = {'in': sorted(where.get(h, []))[:4], 'db': nd[3] if nd else None}
    return out


ONLY_IN = _only_in()


def catalog():
    return {'tags': itemcatalog.TAGS, 'types': itemcatalog.TYPES, 'guns': itemcatalog.GUNS, 'items': SHOWN_ITEMS,
            'labels': garmentnames.LABELS, 'families': FAMILIES_PAGE, 'itemLimit': ITEM_LIMIT, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM, 'tryOn': TRY_ON, 'onlyIn': ONLY_IN}


def _column(x):
    return x if isinstance(x, list) else (x or {}).get('$data', [])


class _State:

    def __init__(self, inv, who):
        self.who = who
        try:
            self.view = guns._view(inv, who)
        except fl.FeatureError as e:
            raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
        wl = inv[K_WARDROBE]
        if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
            raise fl.FeatureError('items_layout')
        for k in WARDROBE_COLUMNS:
            guns._column(wl[k], k == F)
        self.eq = {}
        for L in LISTS:
            cols = inv[L]
            for g, e in zip(_column(cols[G]), _column(cols[F])):
                self.eq[g] = e
        rows = self.view['rows']
        self.kids = defaultdict(list)
        for r in rows:
            if r['parent_guid'] != r['guid']:
                self.kids[r['parent_guid']].append(r)
        self.have = {r['item'] for r in rows}
        root = self.view['root']

        def container(item, slot):
            cs = [r for r in self.kids[root] if r['list'] == 1 and r['item'] == item and r['slot'] == slot]
            return cs[0]['guid'] if len(cs) == 1 else None
        self.wardrobe, self.phone = container(WARDROBE, WARDROBE_SLOT), container(PHONE, PHONE_SLOT)
        self.ammo = self.view['ammo']
        self.guns = {}
        by_weapon = defaultdict(list)
        for r in rows:
            if r['list'] == 3:
                by_weapon[r['item']].append(r)
        for w, rs in by_weapon.items():
            rs.sort(key=lambda r: (r['slot'] not in (OWNED, UNOWNED), r['pos']))
            want = _h(GUNS[w]['kit']) if w in GUNS and GUNS[w].get('kit') else None
            best = None
            for r in rs:
                ks = [k for k in self.kids[r['guid']] if k['list'] == 1]
                base = next((k for k in ks if k['item'] == want), None) or next((k for k in ks if self.kids[k['guid']]), None)
                if best is None or (base is not None and best[2] is None):
                    best = (r, ks, base)
                if base is not None:
                    break
            r, ks, base = best
            self.guns[w] = {'row': ('old', r['guid']), 'kits': {k['item'] for k in ks},
                            'base': ('old', base['guid']) if base else None,
                            'parts': {c['item'] for c in self.kids[base['guid']]} if base else set(),
                            'fitted': {c['slot'] for c in self.kids[base['guid']] if self.eq.get(c['guid']) is True} if base else set(),
                            'kitInUse': any(self.eq.get(k['guid']) is True for k in ks)}


def _what(item, gun=None):
    c = ITEMS.get(item) or {}
    name = c.get('t') or c.get('n')
    out = ("'%s' (0x%08X)" % (name, item)) if name else '0x%08X' % item
    if gun is not None:
        g = ITEMS.get(gun) or {}
        out += " for the gun %s" % (("'%s' (0x%08X)" % (g['t'], gun)) if g.get('t') else '0x%08X' % gun)
    return out


def _choice(choice):
    if not isinstance(choice, dict) or set(choice) - {'add'} or not isinstance(choice.get('add', []), list):
        raise fl.FeatureError('bad_request')
    out, seen = [], set()
    for e in choice.get('add') or []:
        if not isinstance(e, dict) or set(e) - {'owner', 'item', 'gun'} or e.get('owner') not in NTH:
            raise fl.FeatureError('bad_request')
        who, item = e['owner'], _hex(e.get('item'))
        gun = _hex(e['gun']) if e.get('gun') is not None else None
        c = ITEMS.get(item)
        if c is None:
            raise fl.FeatureError('not_offered', 'Item %s is not in the catalogue' % _what(item))
        if WHO_CODE[who] not in c['c']:
            raise fl.FeatureError('not_offered', "Item %s can't be given to %s" % (_what(item), NAME[who]))
        if c['k'] in PART_KINDS or c['k'] == 'weapon_kit':
            if gun is None and c['k'] == 'weapon_kit' and len(c['g']) == 1:
                gun = _h(c['g'][0])
            if gun is None:
                raise fl.FeatureError('bad_request')
            if '%08x' % gun not in c['g']:
                raise fl.FeatureError('not_offered', "Item %s doesn't fit that gun" % _what(item, gun))
        elif gun is not None:
            raise fl.FeatureError('bad_request')
        if (who, item, gun) not in seen:
            seen.add((who, item, gun))
            out.append((who, item, gun))
    return out


class _Plan:

    def __init__(self, who, state):
        self.who, self.st = who, state
        self.rows = []
        self.history = []
        self.compendium = []
        self.new_guns = {}
        self.new_items = set()
        self.done = Counter()
        self.skipped = Counter()
        self.left_out = []

    def add(self, li, item, slot, parent, qty=1, eq=False, extra=None):
        self.rows.append({'list': li, 'item': item, 'slot': slot, 'parent': parent, 'qty': qty, 'eq': eq, 'extra': extra or {}})
        return ('new', len(self.rows) - 1)

    def gun(self, w):
        return self.new_guns.get(w) or self.st.guns.get(w)

    def weapon(self, w):
        st, g = self.st, GUNS.get(w)
        if g is None:
            raise fl.FeatureError('not_offered', 'Weapon %s has no recipe to add it from' % _what(w))
        if w in st.guns or w in self.new_guns:
            return 'has'
        thrown = bool(g.get('u'))
        if thrown and g.get('ammo') and _h(g['ammo'][0]) in st.ammo:
            return 'has'
        inv_id = INVENTORY_ID[self.who]
        row = self.add(3, w, UNOWNED if thrown else OWNED, ('old', st.view['container']), extra={
            guns.DAMAGE: 0, guns.ATTACH: M32, guns.X73: 0, guns.LOCATIONS: inv_id if thrown else 0,
            guns.SOURCES: 0 if thrown else inv_id, guns.FAVOURITE: True, guns.X08: True, guns.X59: False})
        info = {'row': row, 'kits': set(), 'base': None, 'parts': set(), 'fitted': set(), 'kitInUse': False}
        if g.get('kit'):
            kit = _h(g['kit'])
            info['base'] = self.add(1, kit, _h(g['ks']), row, eq=bool(g['keq']))
            info['kits'].add(kit)
            info['kitInUse'] = bool(g['keq'])
            for part, slot in g['p']:
                self.add(1, _h(part), _h(slot), info['base'], eq=True)
                info['parts'].add(_h(part))
                info['fitted'].add(_h(slot))
        if thrown and g.get('ammo'):
            self.add(1, _h(g['ammo'][0]), AMMO_SLOT, ('old', st.view['root']), qty=int(g['ammo'][1]))
        self.new_guns[w] = info
        if not thrown and w not in st.view['history']:
            self.history.append(w)
        self.compendium.append(w)
        return 'add'

    def kit(self, k, w):
        c, info = ITEMS[k], self.gun(w)
        if info is None:
            raise fl.FeatureError('gun_not_owned')
        if k in info['kits'] or (c.get('b') and info['base'] is not None):
            return 'has'
        slot = _h((c.get('gs') or {}).get('%08x' % w) or c['s'])
        if c.get('b'):
            eq = not info['kitInUse']
            info['base'] = self.add(1, k, slot, info['row'], eq=eq)
            info['kitInUse'] = info['kitInUse'] or eq
            for part, pslot in (GUNS.get(w) or {}).get('p', []):
                self.add(1, _h(part), _h(pslot), info['base'], eq=True)
                info['parts'].add(_h(part))
                info['fitted'].add(_h(pslot))
        else:
            self.add(1, k, slot, info['row'])
            self.compendium.append(k)
        info['kits'].add(k)
        return 'add'

    def part(self, x, w):
        c, info = ITEMS[x], self.gun(w)
        if info is None:
            raise fl.FeatureError('gun_not_owned')
        if info['base'] is None:
            self.left_out.append((x, w))
            return 'no_base_kit'
        if x in info['parts']:
            return 'has'
        slot = _h((c.get('gs') or {}).get('%08x' % w) or c['s'])
        fit = slot not in info['fitted']
        self.add(1, x, slot, info['base'], eq=fit)
        info['parts'].add(x)
        if fit:
            info['fitted'].add(slot)
        return 'add'

    def wear(self, x):
        c, st = ITEMS[x], self.st
        if x in st.have or x in self.new_items:
            return 'has'
        parent = st.phone if c['k'] in PHONE_KINDS else st.wardrobe
        if parent is None:
            raise fl.FeatureError('items_layout')
        self.add(c['l'], x, _h(c['s']), ('old', parent), extra={K_WEAR: 0} if c['l'] == 4 else None)
        self.new_items.add(x)
        return 'add'

    def entry(self, item, gun):
        k = ITEMS[item]['k']
        if k == 'weapon':
            return self.weapon(item)
        if k == 'weapon_kit':
            return self.kit(item, gun)
        if k in PART_KINDS:
            return self.part(item, gun)
        return self.wear(item)


def _plans(t, entries, strict=True):
    _, invs = guns._inventories(t)
    order = sorted(range(len(entries)), key=lambda i: (ORDER.get(ITEMS[entries[i][1]]['k'], 3), i))
    plans, results = {}, {}
    for i in order:
        who, item, gun = entries[i]
        if who not in plans:
            plans[who] = _Plan(who, _State(invs[NTH[who]], who))
        p = plans[who]
        try:
            r = p.entry(item, gun)
        except fl.FeatureError as e:
            if strict:
                raise
            r = str(e)
        results[i] = r
        if r == 'add':
            p.done[ITEMS[item]['k']] += 1
        else:
            p.skipped[r] += 1
    return plans, [results[i] for i in range(len(entries))]


def classify(b, choice):
    entries = _choice(choice)
    return entries, _plans(fl.Save(b).text(SEC), entries, strict=False)[1]


def _console(invs):
    root = None
    for inv in invs[:2]:
        parents = _column(inv.get(money.K_PARENTS))
        for L in LISTS:
            cols = inv.get(L) or {}
            root = next((g for g, p in zip(_column(cols.get(G)), _column(cols.get(P))) if 0 <= p < len(parents) and parents[p] == g), None)
            if root is not None:
                break
        if root is not None:
            break
    if root is None:
        raise fl.FeatureError('items_layout')
    high = (root & U64) >> 32
    used, low = set(), 0
    for inv in invs:
        for L in LISTS:
            for g in _column((inv.get(L) or {}).get(G)):
                used.add(g & U64)
        for g in _column(inv.get(money.K_PARENTS)):
            used.add(g & U64)
    for u in used:
        if u >> 32 == high:
            low = max(low, u & M32)
    return high, used, low


def _signed(u):
    return u - (1 << 64) if u >= 1 << 63 else u


def _token(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _append_column(t, vs, tokens):
    if not tokens:
        return t
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        return t[:ve - 1] + (b',' if ve - vs > 2 else b'') + b','.join(tokens) + t[ve - 1:]
    return fl.typed_append(t, vs, tokens)


def _insert_history(t, vs, add):
    for h in sorted(add):
        els = fl.elements(t, vs)
        tok = b'{"$data":"0x%08x"}' % h
        pos = next((a for a, z in els if int(json.loads(t[a:z])['$data'], 16) > h), None)
        if pos is None:
            ve = fl.value_end(t, vs)
            t = t[:ve - 1] + (b',' if els else b'') + tok + t[ve - 1:]
        else:
            t = t[:pos] + tok + b',' + t[pos:]
    return t


def _layout(plan, inv, next_guid):
    parents = list(_column(inv[money.K_PARENTS]))
    index = {g: i for i, g in enumerate(parents)}
    counts = {li: len(_column(inv[L][G])) for li, L in enumerate(LISTS, 1)}
    new_parents, new_items, guids = [], [], []
    values = defaultdict(lambda: defaultdict(list))
    for r in plan.rows:
        guids.append(next_guid())
    for n, r in enumerate(plan.rows):
        kind, ref = r['parent']
        pg = ref if kind == 'old' else guids[ref]
        if pg not in index:
            index[pg] = len(parents) + len(new_parents)
            new_parents.append(pg)
        li = r['list']
        cols = values[li]
        for k, v in ((G, guids[n]), (P, index[pg]), (I, r['item']), (S, r['slot']), (Q, r['qty']), (F, r['eq'])):
            cols[k].append(v)
        for k, v in r['extra'].items():
            cols[k].append(v)
        new_items.append((counts[li] << 4) | li)
        counts[li] += 1
    return values, new_parents, new_items, guids


def _edit(t, nth, inv, values, new_parents, new_items, history):
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    for k, vs, ve in reversed(mem):
        if k == K_HISTORY and history:
            t = _insert_history(t, vs, history)
        elif k == money.K_PARENTS and new_parents:
            t = fl.typed_append(t, vs, [b'%d' % g for g in new_parents])
        elif k == money.K_ITEMS and new_items:
            t = fl.typed_append(t, vs, [b'%d' % x for x in new_items])
        elif k in LISTS and values.get(LISTS.index(k) + 1):
            cols = values[LISTS.index(k) + 1]
            cm = fl.members(t, vs)
            if set(c for c, _, _ in cm) != set(cols):
                raise fl.FeatureError('items_layout')
            for ck, cvs, cve in reversed(cm):
                t = _append_column(t, cvs, [_token(v) for v in cols[ck]])
    return t


def _verify(old_inv, new_inv, who, values, new_parents, new_items, history, plan):
    guns._view(new_inv, who)
    if list(new_inv) != list(old_inv):
        raise fl.FeatureError('verify_failed')
    for k in new_inv:
        if k not in LISTS + (money.K_ITEMS, money.K_PARENTS, K_HISTORY) and new_inv[k] != old_inv[k]:
            raise fl.FeatureError('verify_failed')
    for li, L in enumerate(LISTS, 1):
        o, n = old_inv[L], new_inv[L]
        if list(o) != list(n):
            raise fl.FeatureError('verify_failed')
        want = values.get(li, {})
        for k, v in o.items():
            ov, nv = _column(v), _column(n[k])
            if isinstance(v, dict) and v.get('$content') != n[k].get('$content'):
                raise fl.FeatureError('verify_failed')
            if nv[:len(ov)] != ov or nv[len(ov):] != list(want.get(k, [])):
                raise fl.FeatureError('verify_failed')
    for k, add in ((money.K_ITEMS, new_items), (money.K_PARENTS, new_parents)):
        ov, nv = _column(old_inv[k]), _column(new_inv[k])
        if nv != ov + add:
            raise fl.FeatureError('verify_failed')
    oh = [int(x['$data'], 16) for x in old_inv[K_HISTORY]]
    nh = [int(x['$data'], 16) for x in new_inv[K_HISTORY]]
    if nh != sorted(set(oh) | set(history)) or len(nh) != len(oh) + len(history):
        raise fl.FeatureError('verify_failed')
    eq = Counter()
    pg = _column(new_inv[money.K_PARENTS])
    new_guids = set()
    for li, L in enumerate(LISTS, 1):
        cols = new_inv[L]
        gs, ps, ss, fs = (_column(cols[k]) for k in (G, P, S, F))
        new_guids |= set(gs[len(gs) - len(values.get(li, {}).get(G, [])):])
        for g, p, s, f in zip(gs, ps, ss, fs):
            if f is True:
                eq[(pg[p], s & M32)] += 1
    for li, L in enumerate(LISTS, 1):
        cols = new_inv[L]
        for g, p, s, f in zip(*(_column(cols[k]) for k in (G, P, S, F))):
            if g in new_guids and f is True and eq[(pg[p], s & M32)] != 1:
                raise fl.FeatureError('verify_failed')


def apply(b, choice):
    entries = _choice(choice)
    if not entries:
        return b, []
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans, _ = _plans(t, entries)
    left_log = _left_out_log(plans)
    plans = {w: p for w, p in plans.items() if p.rows}
    if not plans:
        return b, left_log
    high, used, low = _console(invs)

    def next_guid():
        nonlocal low
        while True:
            low += 1
            if low > M32:
                raise fl.FeatureError('guid_overflow')
            u = (high << 32) | low
            if u not in used:
                used.add(u)
                return _signed(u)
    laid = {}
    for who, nth in sorted(((w, NTH[w]) for w in plans), key=lambda x: x[1]):
        p = plans[who]
        n_items = len(_column(invs[nth][money.K_ITEMS]))
        if item_over(n_items, len(p.rows)):
            raise item_limit(who, n_items, len(p.rows))
        laid[who] = _layout(p, invs[nth], next_guid)
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):
        values, new_parents, new_items, _ = laid[who]
        t2 = _edit(t2, NTH[who], invs[NTH[who]], values, new_parents, new_items, plans[who].history)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        values, new_parents, new_items, _ = laid[who]
        p = plans[who]
        _verify(a, z, who, values, new_parents, new_items, p.history, p)
        n_old = len(_column(a[money.K_ITEMS]))
        log.append({'what': 'items', 'label': 'Items added (%s)' % NAME[who], 'from': '', 'to': sum(p.done.values()),
                    'character': who, 'added': dict(p.done), 'skipped': dict(p.skipped), 'rows': len(p.rows),
                    'items': [n_old, n_old + len(p.rows)], 'history': len(p.history)})
    s.set_text(SEC, t2)
    out = s.build()
    import checklist
    import compendium
    found = {h for h, _ in compendium._lists(fl.Save(out).text(compendium.SEC)).get(compendium.T_WEAPONS, [])}
    known = {c['hash'] for c in compendium.CANDIDATES[compendium.T_WEAPONS]}
    missing = []
    for p in plans.values():
        missing += [h for h in p.compendium if h not in found and h in known and h not in missing]
    if missing:
        out, clog = compendium.apply(out, {'groups': ['weapons'], 'ids': ['%08x' % h for h in missing], 'unverified_ok': True})
        if not any(x.get('what') == 'compendium' and x.get('added') == len(missing) for x in clog):
            raise fl.FeatureError('verify_failed')
        log += [dict(x, what='completion', step=x.get('what')) if x.get('what') == 'compendium' else x for x in clog]
        out, klog = checklist.apply(out, {'overall': 'recompute'})
        log += [dict(x, what='completion', step=x.get('what'), label='100% completion') for x in klog]
    out, ulog = weaponunlocks.after_edit(out)
    log += ulog
    log[0]['bytes'] = len(out) - len(b)
    return out, log + left_log


POCKET = J('slotid_pocket')


def held_items(b, wanted):
    t = fl.Save(b).text(SEC)
    _, invs = guns._inventories(t)
    wanted = {h & M32 for h in wanted}
    out = set()
    for inv in invs:
        for L in LISTS:
            col = (inv.get(L) or {}).get(I) if isinstance(inv, dict) else None
            if col is None:
                continue
            for x in _column(col):
                if x & M32 in wanted:
                    out.add(x & M32)
    return out


class _PocketRows:

    def __init__(self, view, ids, qty):
        self.rows = [{'list': 1, 'item': h, 'slot': POCKET, 'parent': ('old', view['root']), 'qty': qty, 'eq': False,
                      'extra': {}} for h in ids]


def add_pocket_rows(b, who, ids, qty=1):
    if who not in NTH:
        raise fl.FeatureError('bad_request')
    ids = list(dict.fromkeys(h & M32 for h in ids))
    if not ids:
        return b, 0
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    nth = NTH[who]
    try:
        view = guns._view(invs[nth], who)
    except fl.FeatureError as e:
        raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
    if item_over(len(view['items']), len(ids)):
        raise item_limit(who, len(view['items']), len(ids))
    high, used, low = _console(invs)
    at = [low]

    def next_guid():
        while True:
            at[0] += 1
            if at[0] > M32:
                raise fl.FeatureError('guid_overflow')
            u = (high << 32) | at[0]
            if u not in used:
                used.add(u)
                return _signed(u)
    values, new_parents, new_items, _ = _layout(_PocketRows(view, ids, qty), invs[nth], next_guid)
    t2 = _edit(t, nth, invs[nth], values, new_parents, new_items, [])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        if i == nth:
            _verify(a, z, who, values, new_parents, new_items, [], None)
        elif a != z:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t2)
    return s.build(), len(ids)


def _pocket_scan(inv, who, ids):
    if not any(x & M32 in ids for L in LISTS for x in _column(((inv.get(L) or {}) if isinstance(inv, dict) else {}).get(I))):
        return []
    try:
        v = guns._view(inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('items_layout' if str(e) == 'guns_layout' else str(e)) from e
    qty = _column(inv[LISTS[0]].get(Q))
    parents = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    return [(r, r['list'] == 1 and r['slot'] == POCKET and r['parent_guid'] == v['root'] and r['guid'] not in parents
             and r['pos'] < len(qty) and qty[r['pos']] == 1) for r in v['rows'] if r['item'] in ids]


def pocket_rows(b, ids):
    ids = {h & M32 for h in ids}
    _, invs = guns._inventories(fl.Save(b).text(SEC))
    out = {}
    for who, _, nth in CHARACTERS:
        inv = invs[nth] if nth < len(invs) else {}
        try:
            rows = [(r['item'], ok) for r, ok in _pocket_scan(inv, who, ids)]
        except fl.FeatureError:
            rows = [(x & M32, False) for L in LISTS for x in _column(((inv.get(L) or {}) if isinstance(inv, dict) else {}).get(I))
                    if x & M32 in ids]
        for item, ok in rows:
            out.setdefault(item, []).append((who, ok))
    return out


def drop_pocket_rows(b, ids):
    ids = {h & M32 for h in ids}
    if not ids:
        return b, {}
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans = {}
    for who, _, nth in CHARACTERS:
        rows = _pocket_scan(invs[nth], who, ids)
        if any(not ok for _, ok in rows):
            raise fl.FeatureError('items_layout')
        if rows:
            plans[who] = (sorted(r['pos'] for r, _ in rows), [r['item'] for r, _ in rows])
    if not plans:
        return b, {}
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], {1: set(plans[who][0])})
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who in plans:
            _drop_verify(a, z, who, {1: set(plans[who][0])})
        elif a != z:
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t2)
    return s.build(), {w: p[1] for w, p in plans.items()}


def _gun_name(w):
    e = ITEMS.get(w) or {}
    return e.get('t') or gamenames.text('%08x' % w) or e.get('n') or '0x%08X' % w


def _left_out_log(plans):
    out = []
    for who in sorted(plans, key=NTH.get):
        lo = plans[who].left_out
        if not lo:
            continue
        per_gun = Counter(w for _, w in lo)
        names = sorted({_gun_name(w) for w in per_gun}, key=str.lower)
        out.append({'what': 'items', 'label': 'Gun parts left out (%s), no standard kit to fit them on: %s' % (NAME[who], ', '.join(names)),
                    'from': '', 'to': len(lo), 'character': who, 'step': 'no_base_kit', 'leftOut': len(lo),
                    'guns': ['%08x' % w for w in sorted(per_gun)],
                    'parts': [{'item': '%08x' % x, 'gun': '%08x' % w} for x, w in lo]})
    return out


REMOVABLE_KINDS = frozenset({'hair', 'makeup', 'nail_polish', 'toenail_polish', 'grillz', 'tattoo'})


def _array_tokens(t, vs):
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        inner = t[vs + 1:ve - 1]
        return inner.split(b',') if inner.strip() else []
    _, toks = fl.typed_values(t, vs)
    return toks


def _rewrite_array(t, vs, tokens):
    if t[vs] == ord('['):
        ve = fl.value_end(t, vs)
        return t[:vs + 1] + b','.join(tokens) + t[ve - 1:]
    span, _ = fl.typed_values(t, vs)
    if span is None:
        return fl.typed_append(t, vs, tokens)
    s, e = span
    return t[:s] + b','.join(tokens) + t[e:]


def _items_after_drop(tokens, drop):
    import bisect
    order = {li: sorted(ps) for li, ps in drop.items()}
    out = []
    for tok in tokens:
        e = int(tok)
        ln, idx = e & 0xf, e >> 4
        if ln in drop:
            if idx in drop[ln]:
                continue
            out.append(b'%d' % (((idx - bisect.bisect_left(order[ln], idx)) << 4) | ln))
        else:
            out.append(tok)
    return out


def _drop_edit(t, nth, inv, drop, parent_drop=()):
    import bisect
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    pd = sorted(set(parent_drop))
    for k, vs, ve in reversed(mem):
        if k == money.K_ITEMS and drop:
            t = _rewrite_array(t, vs, _items_after_drop(_array_tokens(t, vs), drop))
        elif k == money.K_PARENTS and pd:
            t = _rewrite_array(t, vs, [tok for i, tok in enumerate(_array_tokens(t, vs)) if i not in pd])
        elif k in LISTS:
            dp = drop.get(LISTS.index(k) + 1, set())
            if not dp and not pd:
                continue
            for ck, cvs, cve in reversed(fl.members(t, vs)):
                if ck != P and not dp:
                    continue
                old_toks = _array_tokens(t, cvs)
                if not old_toks:
                    continue
                toks = [tok for i, tok in enumerate(old_toks) if i not in dp]
                if ck == P and pd:
                    toks = [b'%d' % (int(x) - n) if (n := bisect.bisect_left(pd, int(x))) else x for x in toks]
                t = _rewrite_array(t, cvs, toks)
    return t


def _remove_edit(t, nth, inv, del_pos):
    return _drop_edit(t, nth, inv, {1: set(del_pos)})


def _expected_after_drop(old_inv, drop, parent_drop=()):
    import bisect
    import copy
    exp = copy.deepcopy(old_inv)
    pd = sorted(set(parent_drop))
    for li, L in enumerate(LISTS, 1):
        dp = drop.get(li, set())
        if not dp and not pd:
            continue
        for ck, v in exp[L].items():
            if isinstance(v, dict) and '$data' not in v:
                continue
            vals = [x for i, x in enumerate(_column(v)) if i not in dp]
            if ck == P:
                vals = [x - bisect.bisect_left(pd, x) for x in vals]
            if isinstance(v, list):
                exp[L][ck] = vals
            else:
                v['$data'] = vals
    def put(obj, k, vals):
        if isinstance(obj[k], list):
            obj[k] = vals
        else:
            obj[k]['$data'] = vals
    put(exp, money.K_ITEMS, [int(x) for x in _items_after_drop([b'%d' % e for e in _column(old_inv[money.K_ITEMS])], drop)])
    if pd:
        put(exp, money.K_PARENTS, [g for i, g in enumerate(_column(old_inv[money.K_PARENTS])) if i not in pd])
    return exp


def _drop_verify(old_inv, new_inv, who, drop, parent_drop=()):
    exp = _expected_after_drop(old_inv, drop, parent_drop)
    if new_inv != exp or list(new_inv) != list(exp):
        raise fl.FeatureError('verify_failed')
    for L in LISTS:
        if list(new_inv[L]) != list(exp[L]):
            raise fl.FeatureError('verify_failed')
    try:
        guns._view(new_inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('verify_failed') from e


def _remove_verify(old_inv, new_inv, who, del_pos):
    guns._view(new_inv, who)
    _drop_verify(old_inv, new_inv, who, {1: set(del_pos)})


SHOP_SLOTS = {0x68146fbf: 'hair', 0xc428c925: 'hair',
              0xd1845892: 'makeup', 0x908ce235: 'nail_polish', 0x6d815602: 'toenail_polish',
              0x6c67c3c3: 'grillz',
              0x1eeeb258: 'hair', 0x104ddb0a: 'hair', 0xda736954: 'hair'}
SLOT_NAMES = {0x68146fbf: 'hair style', 0xc428c925: 'hair colour', 0xd1845892: 'make-up', 0x908ce235: 'nail polish',
              0x6d815602: 'toenail polish', 0x6c67c3c3: 'grillz', 0x1eeeb258: 'facial hair', 0x104ddb0a: 'facial hair colour',
              0xda736954: 'body hair', 0x1e13e02c: 'tattoos'}
TATTOO_SLOT = 0x1e13e02c


def _shop_kind(r, v):
    if r['list'] != 1:
        return None
    e = ITEMS.get(r['item'])
    if e is not None:
        return e['k'] if e['k'] in REMOVABLE_KINDS else None
    if r['slot'] not in SHOP_SLOTS:
        return None
    p = v['by_guid'].get(r['parent_guid'])
    if p is None or p['list'] != 1 or p['item'] != WARDROBE:
        return None
    return SHOP_SLOTS[r['slot']]


_TATTOO_LOOKS = [None, None]


def _tattoo_looks(b):
    if _TATTOO_LOOKS[0] is b:
        return _TATTOO_LOOKS[1]
    try:
        import tattoos
        out = {}
        for who, c in tattoos.read(b)['characters'].items():
            if c.get('problem'):
                continue
            out[who] = {h: {'owned': v['owned'], 'worn': v['worn'], 'listed': (ITEMS.get(int(h, 16)) or {}).get('k') == 'tattoo'}
                        for part in ('have', 'otherHave') for h, v in (c.get(part) or {}).items()}
    except Exception:
        out = {}
    _TATTOO_LOOKS[:] = [b, out]
    return out


def removable_status(b):
    looks = _tattoo_looks(b)
    try:
        _, invs = guns._inventories(fl.Save(b).text(SEC))
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'items_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            v = guns._view(invs[nth], who)
        except (fl.FeatureError, IndexError, KeyError, TypeError):
            out[who] = {'problem': 'items_layout'}
            continue
        rows = [(r, k) for r in v['rows'] if (k := _shop_kind(r, v))]
        ids = list(dict.fromkeys('%08x' % r['item'] for r, _ in rows))
        worn = [h for h, x in sorted((looks.get(who) or {}).items()) if x['listed'] and x['worn'] and not x['owned'] and h not in ids]
        kinds = Counter(k for _, k in rows) + Counter({'tattoo': len(worn)})
        out[who] = {'items': ids + worn, 'count': len(rows) + len(worn), 'byKind': dict(kinds),
                    'unlisted': sum(1 for r, _ in rows if r['item'] not in ITEMS), 'wornOnly': len(worn)}
    return out


def _shop_name(h):
    import gamewardrobeitems
    import hairdata
    e = ITEMS.get(h) or {}
    no = gamewardrobeitems.NOT_OFFERED.get('%08x' % h)
    return e.get('t') or gamenames.text('%08x' % h) or hairdata.NAMES.get('%08x' % h) or (no[0] if no else None)


def remove(b, choice):
    if not isinstance(choice, dict) or set(choice) - {'remove'} or not isinstance(choice.get('remove', []), list):
        raise fl.FeatureError('bad_request')
    targets = defaultdict(set)
    for e in choice.get('remove') or []:
        if not isinstance(e, dict) or set(e) - {'owner', 'item'} or e.get('owner') not in NTH:
            raise fl.FeatureError('bad_request')
        item = _hex(e.get('item'))
        c = ITEMS.get(item)
        if c is not None and c['k'] not in REMOVABLE_KINDS:
            raise fl.FeatureError('not_offered', "Item %s isn't a hairstyle, make-up, nail, grillz or tattoo item, so it isn't removed"
                                  % _what(item))
        targets[e['owner']].add(item)
    if not any(targets.values()):
        return b, []
    b0, tlog = b, []
    tat = [{'owner': w, 'item': '%08x' % h} for w in sorted(targets) for h in sorted(targets[w])
           if (ITEMS.get(h) or {}).get('k') == 'tattoo']
    if tat:
        import tattoos
        try:
            b, tlog = tattoos.apply(b, {'remove': tat})
        except fl.FeatureError as e:
            if str(e) != 'tattoo_layout':
                raise
        for x in tlog:
            x.pop('bytes', None)
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    plans = {}
    for who, want in targets.items():
        inv = invs[NTH[who]]
        v = guns._view(inv, who)
        parents = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
        del_pos, removed, del_rows = [], Counter(), []
        for r in v['rows']:
            if r['list'] == 1 and r['item'] in want and (kind := _shop_kind(r, v)):
                if r['guid'] in parents:
                    raise fl.FeatureError('items_layout')
                del_pos.append(r['pos'])
                del_rows.append(r)
                removed[kind] += 1
        if del_pos:
            gone = {(r['list'], r['pos']) for r in del_rows}
            still = {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone}
            if len(still) != len(_column(inv[money.K_PARENTS])):
                raise fl.FeatureError('items_layout')
            plans[who] = (sorted(set(del_pos)), removed)
    if not plans:
        if tlog:
            tlog[0]['bytes'] = len(b) - len(b0)
        return b, tlog
    t2 = t
    for who in sorted(plans, key=lambda w: -NTH[w]):
        t2 = _remove_edit(t2, NTH[who], invs[NTH[who]], plans[who][0])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    log = []
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        del_pos, removed = plans[who]
        _remove_verify(a, z, who, del_pos)
        n_old = len(_column(a[money.K_ITEMS]))
        log.append({'what': 'items', 'label': 'Items removed (%s)' % NAME[who], 'from': '', 'to': sum(removed.values()),
                    'character': who, 'removed': dict(removed), 'rows': len(del_pos), 'items': [n_old, n_old - len(del_pos)]})
    s.set_text(SEC, t2)
    out = s.build()
    log = tlog + log
    if log:
        log[0]['bytes'] = len(out) - len(b0)
    return out, log


VEST_GARMENTS = frozenset({J('garment_s01_armortorsomilitary_%s_000_%03d' % (g, v)) for g in ('fr1', 'mr1') for v in (1, 2, 3, 4)}
                          | {0xc07229a3, 0x6ef3077f})
VEST_SLOTS = frozenset(J(n) for n in ('slotid_wardrobe_armor_torso', 'slotid_locker_armor_01', 'slotid_locker_armor_02',
                                      'slotid_locker_armor_03'))
VEST_WORN_SLOT = J('slotid_wardrobe_armor_torso')
LOCKER = J('container_locker')


def _vest_plan(inv, who):
    try:
        v = guns._view(inv, who)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout' if str(e) == 'guns_layout' else str(e)) from e
    wl = inv[K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
        raise fl.FeatureError('armour_layout')
    try:
        for k in WARDROBE_COLUMNS:
            guns._column(wl[k], k == F)
    except fl.FeatureError as e:
        raise fl.FeatureError('armour_layout') from e
    flags = _column(wl[F])
    by = v['by_guid']
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    rows = []
    for r in v['rows']:
        vest = r['item'] in VEST_GARMENTS
        if not vest and r['slot'] not in VEST_SLOTS:
            continue
        if not vest or r['list'] != 4 or r['guid'] in parents_in_use:
            raise fl.FeatureError('armour_layout')
        parent = by.get(r['parent_guid'])
        if parent is None or parent['list'] != 1 or parent['item'] not in (WARDROBE, LOCKER):
            raise fl.FeatureError('armour_layout')
        rows.append(dict(r, equipped=flags[r['pos']] is True, locker=parent['item'] == LOCKER))
    if not rows:
        return {}, set(), []
    if len(_column(wl[G])) <= len(rows):
        raise fl.FeatureError('armour_layout')
    gone = {(r['list'], r['pos']) for r in rows}
    still = {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone}
    freed = set(range(len(v['parents']))) - still
    if any(by[v['parents'][i]]['item'] != LOCKER for i in freed):
        raise fl.FeatureError('armour_layout')
    return {4: {r['pos'] for r in rows}}, freed, rows


def vest_status(inv_txt):
    try:
        _, invs = guns._inventories(inv_txt)
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, IndexError):
        return {w: {'problem': 'armour_layout'} for w, _, _ in CHARACTERS}
    out = {}
    for who, _, nth in CHARACTERS:
        try:
            _, _, rows = _vest_plan(invs[nth], who)
        except fl.FeatureError as e:
            out[who] = {'problem': str(e)}
            continue
        except (IndexError, KeyError, TypeError):
            out[who] = {'problem': 'armour_layout'}
            continue
        out[who] = {'vests': len(rows), 'worn': sum(1 for r in rows if r['equipped']),
                    'locker': sum(1 for r in rows if r['locker']), 'wardrobe': sum(1 for r in rows if not r['locker'])}
    return out


def _outside_unchanged(t, t2, edited):
    s1, _ = fl.walk(t, fl.CODE, fl.key(SEC), K_INVS)
    s2, _ = fl.walk(t2, fl.CODE, fl.key(SEC), K_INVS)
    e1, e2 = fl.elements(t, s1), fl.elements(t2, s2)
    if len(e1) != len(e2) or not e1 or t[:e1[0][0]] != t2[:e2[0][0]] or t[e1[-1][1]:] != t2[e2[-1][1]:]:
        return False
    for i, ((a1, z1), (a2, z2)) in enumerate(zip(e1, e2)):
        if i not in edited and t[a1:z1] != t2[a2:z2]:
            return False
        if i + 1 < len(e1) and t[z1:e1[i + 1][0]] != t2[z2:e2[i + 1][0]]:
            return False
    return True


def remove_vests(inv_txt, whos):
    top, invs = guns._inventories(inv_txt)
    plans = {}
    for who in whos:
        drop, freed, rows = _vest_plan(invs[NTH[who]], who)
        if rows:
            plans[who] = (drop, freed, rows)
    if not plans:
        return inv_txt, {}
    t2 = inv_txt
    for who in sorted(plans, key=lambda w: -NTH[w]):
        drop, freed, _ = plans[who]
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], drop, freed)
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    if not _outside_unchanged(inv_txt, t2, {NTH[w] for w in plans}):
        raise fl.FeatureError('verify_failed')
    out = {}
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        drop, freed, rows = plans[who]
        _drop_verify(a, z, who, drop, freed)
        if _vest_plan(z, who)[2]:
            raise fl.FeatureError('verify_failed')
        out[who] = {'vests': len(rows), 'worn': sum(1 for r in rows if r['equipped']),
                    'locker': sum(1 for r in rows if r['locker']), 'wardrobe': sum(1 for r in rows if not r['locker']),
                    'items': [len(_column(a[money.K_ITEMS])), len(_column(z[money.K_ITEMS]))]}
    return t2, out


def _garment_plan(inv, who, garments):
    v = guns._view(inv, who)
    wl = inv[K_WARDROBE]
    if not isinstance(wl, dict) or tuple(wl) != WARDROBE_COLUMNS:
        raise fl.FeatureError('items_layout')
    flags = _column(wl[F])
    parents_in_use = {r['parent_guid'] for r in v['rows'] if r['parent_guid'] != r['guid']}
    rows = []
    for r in v['rows']:
        if r['item'] not in garments:
            continue
        parent = v['by_guid'].get(r['parent_guid'])
        if r['list'] != 4 or r['guid'] in parents_in_use or parent is None or parent['item'] != WARDROBE:
            raise fl.FeatureError('items_layout')
        if r['pos'] >= len(flags) or flags[r['pos']] is not False:
            raise fl.FeatureError('garment_worn')
        rows.append(r)
    if not rows:
        return {}, []
    gone = {(r['list'], r['pos']) for r in rows}
    if {r['parent'] for r in v['rows'] if (r['list'], r['pos']) not in gone} != set(range(len(v['parents']))):
        raise fl.FeatureError('items_layout')
    return {4: {r['pos'] for r in rows}}, rows


def remove_garments(inv_txt, want):
    top, invs = guns._inventories(inv_txt)
    plans = {}
    for who, garments in want.items():
        if garments:
            drop, rows = _garment_plan(invs[NTH[who]], who, set(garments))
            if rows:
                plans[who] = (drop, rows)
    if not plans:
        return inv_txt, {}
    t2 = inv_txt
    for who in sorted(plans, key=lambda w: -NTH[w]):
        t2 = _drop_edit(t2, NTH[who], invs[NTH[who]], plans[who][0])
    top2, invs2 = guns._inventories(t2)
    if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != K_INVS} != {k: v for k, v in top.items() if k != K_INVS}:
        raise fl.FeatureError('verify_failed')
    if not _outside_unchanged(inv_txt, t2, {NTH[w] for w in plans}):
        raise fl.FeatureError('verify_failed')
    out = {}
    for i, (a, z) in enumerate(zip(invs, invs2)):
        who = next((w for w, n in NTH.items() if n == i), None)
        if who not in plans:
            if a != z:
                raise fl.FeatureError('verify_failed')
            continue
        drop, rows = plans[who]
        _drop_verify(a, z, who, drop)
        if _garment_plan(z, who, set(want[who]))[1]:
            raise fl.FeatureError('verify_failed')
        out[who] = [r['item'] for r in rows]
    return t2, out


def read(b):
    s = fl.Save(b)
    t = s.text(SEC)
    try:
        _, invs = guns._inventories(t)
    except (fl.FeatureError, ValueError, KeyError, TypeError):
        invs = None
    chars = []
    guid_digits = None
    if invs is not None:
        try:
            high, used, low = _console(invs)
            guid_digits = len(str(_signed((high << 32) | min(low + 1, M32))))
        except (fl.FeatureError, ValueError, KeyError, TypeError):
            guid_digits = None
    for who, name, nth in CHARACTERS:
        c = {'key': who, 'name': name, 'problem': None, 'items': None, 'have': [], 'guns': {}, 'parents': None, 'rows': None}
        try:
            if invs is None or guid_digits is None:
                raise fl.FeatureError('items_layout')
            st = _State(invs[nth], who)
        except fl.FeatureError as e:
            c['problem'] = str(e)
            chars.append(c)
            continue
        inv = invs[nth]
        c['items'] = len(st.view['items'])
        c['parents'] = len(st.view['parents'])
        c['rows'] = {li: len(_column(inv[L][G])) for li, L in enumerate(LISTS, 1) if li in (1, 3, 4)}
        c['have'] = sorted('%08x' % h for h in st.have if h in ITEMS and ITEMS[h]['k'] not in ('weapon_kit',) + PART_KINDS)
        for w, info in st.guns.items():
            c['guns']['%08x' % w] = {'base': info['base'] is not None, 'kitInUse': info['kitInUse'],
                                     'kits': sorted('%08x' % k for k in info['kits'] if k in ITEMS),
                                     'parts': sorted('%08x' % x for x in info['parts'] if x in ITEMS)}
        c['ammoOnly'] = sorted('%08x' % w for w, g in GUNS.items() if g.get('u') and g.get('ammo') and _h(g['ammo'][0]) in st.ammo
                               and w not in st.guns)
        c['containers'] = {'wardrobe': st.wardrobe is not None, 'phone': st.phone is not None}
        pidx = {g: i for i, g in enumerate(st.view['parents'])}
        c['indexDigits'] = {k: len(str(pidx[g])) if g in pidx else len(str(len(pidx)))
                            for k, g in (('wardrobe', st.wardrobe), ('phone', st.phone), ('container', st.view['container']),
                                         ('root', st.view['root']))}
        chars.append(c)
    return {'feature': FEATURE, 'characters': chars, 'guidDigits': guid_digits, 'itemLimit': ITEM_LIMIT, 'itemMax': ITEM_MAX,
            'itemSeen': money.ITEM_SEEN, 'itemHeadroom': ITEM_HEADROOM,
            'size': len(b), 'risk': 'experimental'}
