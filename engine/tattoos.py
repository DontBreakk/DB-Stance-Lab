# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import copy
import json

import featurelib as fl
import guns
import items
import money
import player as P
import tattoodata as TD

FEATURE = 'tattoos'
SLOT = 0x1e13e02c
BASE = P.KIT_BASE
LOOK_RECORDS = (0x13cbed55, 0x2750d0b2, 0x3db5f65a)
EXTRA_RECORD = 0xa714bf1a
FOLLOW_RECORDS = LOOK_RECORDS + (EXTRA_RECORD,)
BASE_RECORD = 0x3db5f65a
LOOKS, K_OUTFITS, K_SAVED, K_KITS, K_KIT, K_STATE = P.LOOKS, P.K_OUTFITS, P.K_SAVED, P.K_KITS, P.K_KIT, P.K_KIT_STATE
G, F = money.K_GUID, money.K_FLAG
WHO = ('lucia', 'jason')
NAME = P.NAME
RETIRED = frozenset({0xf2fb1fc8, 0x444bc268, 0x331e200d})
SEEN_MOST = 17
KITS_MOST = 60
SEEN = frozenset(int(x, 16) for x in (
    '00875c50 02a95f3b 0378e43c 06c55c6c 0b405a7c 125e4a37 1650852d 1681dc8f 16aa589b 1ae720c5 1b4b89d4 1d0ac77c '
    '1d164075 1f3c29c6 20989039 229a0ef7 24988d7d 26fbdecd 2d1479a3 2d1e7d52 2d36f97e 2e85dbf0 2ec820b7 2eec8a83 '
    '3245c896 38379935 438efe82 4d17a931 4ea24b17 56583771 5c0ceafe 5c15b969 5c7ebe78 67215a51 6e086a46 6e3313db '
    '7090a260 748b7f50 75a2b66e 75ad0958 768488cf 7b5df603 7c24b4f3 7c3754ae 7d20ee66 7d5eaa53 862d8acd 8a9290c3 '
    '8cd09e38 8ed2ddd0 90fb728b 93c4985e 940c1071 95ba96a9 95fdd20a 964e87c0 9744fa41 97baf5df 980baafb 98ac8891 '
    '9c22f740 9c36603a 9f099a9c a38ee84f a490da55 a516645a a7470e81 a868059d ab3501b2 b28e41a5 b316b30f b56b616e '
    'b5b742a6 b7001402 bc077d0c bda7cd33 bf476e82 c34a93fd c62659dd c84d8134 d4d80399 d5bda4aa d9093af3 daf5130d '
    'dbbbc476 dc6cd1fc dfab263d e6cd04cd e77a393f eba8fa2b f07a91be f1ab0542 f2fb1fc8 f3187c1c f559ff05 f76b5ecd '
    'f776a66c f9297892 fb7850e1 0274b368').split())
OFFER = {int(i, 16): {'id': i, 'who': w, 'name': n, 'style': None if s is None else TD.STYLES[s], 'group': g,
                      'shelf': sh, 'retired': int(i, 16) in RETIRED, 'seen': int(i, 16) in SEEN,
                      'way': 'game' if int(i, 16) in SEEN else 'experimental'}
         for i, (w, n, s, g, sh) in TD.TATTOOS.items()}


def _bad(detail):
    return fl.FeatureError('tattoo_layout', detail)


def label(o):
    n = o['name'] or 'Tattoo with no name %s' % o['id']
    return '%s (%s)' % (n, o['style']) if o['style'] else n


def label_of(h):
    o = OFFER.get(h)
    if o is not None:
        return label(o)
    return items._shop_name(h) or 'Tattoo 0x%08X' % h


def _inventory(invs, who):
    try:
        st = items._State(invs[guns.NTH[who]], who)
    except (fl.FeatureError, IndexError, KeyError, TypeError) as e:
        raise _bad("%s's inventory can't be read the way the game writes it (%s)" % (NAME[who], e)) from e
    if st.wardrobe is None:
        raise _bad("%s's wardrobe container isn't in the inventory" % NAME[who])
    rows = sorted((r for r in st.view['rows'] if r['slot'] == SLOT), key=lambda r: (r['list'], r['pos']))
    inv = invs[guns.NTH[who]]
    qty = {}
    for L in guns.LISTS:
        cols = inv[L]
        for g, q in zip(items._column(cols[G]), items._column(cols[money.K_QTY])):
            qty[g] = q
    for r in rows:
        if r['list'] != 1 or r['parent_guid'] != st.wardrobe or st.kids.get(r['guid']) or qty.get(r['guid']) != 1:
            raise _bad("an owned tattoo of %s's (0x%08X) isn't stored as the game stores one" % (NAME[who], r['item']))
    return st, rows


def _looks(t, who):
    try:
        s, _ = fl.walk(t, fl.CODE, fl.key(LOOKS), K_OUTFITS)
        found = []
        for es, _ in fl.elements(t, s):
            m = P._spans(t, es)
            if '$key' in m and P._hash_of(t, m['$key']) == P.OUTFIT_KEY[who]:
                found.append(m)
        if len(found) != 1 or K_SAVED not in found[0]:
            raise _bad("%s's look entry isn't in PlayerAppearance exactly once" % NAME[who])
        out = {}
        for rs, _ in fl.elements(t, found[0][K_SAVED][0]):
            r = P._spans(t, rs)
            key = P._hash_of(t, r['$key']) if '$key' in r else None
            strict = key in FOLLOW_RECORDS
            if key is None or K_KITS not in r or t[r[K_KITS][0]] != ord('['):
                if strict:
                    raise _bad("%s's look record %08x isn't laid out as the game writes it" % (NAME[who], key))
                continue
            if key in out:
                raise _bad("%s's look record %08x is there twice" % (NAME[who], key))
            kits = []
            for ks, ke in fl.elements(t, r[K_KITS][0]):
                km = P._spans(t, ks) if t[ks] == ord('{') else {}
                kh = P._hash_of(t, km[K_KIT]) if list(km) == [K_KIT, K_STATE] else None
                sh = P._hash_of(t, km[K_STATE]) if kh is not None else None
                if kh is None or sh is None:
                    if strict:
                        raise _bad("a kit in %s's look record %08x isn't laid out as the game writes one" % (NAME[who], key))
                    kits = None
                    break
                kits.append((kh, sh, (ks, ke)))
            out[key] = (r[K_KITS], kits)
    except fl.FeatureError as e:
        if str(e) == 'tattoo_layout':
            raise
        raise _bad("PlayerAppearance isn't laid out as the game writes it") from e
    return out


def _follow(recs, rows):
    owned = {r['item'] for r in rows}
    kitted = {k: {x for x, _, _ in kits} for k, (_, kits) in recs.items() if kits}
    worn = {h for h in owned if any(h in ks for ks in kitted.values())}
    if worn:
        out = [k for k in FOLLOW_RECORDS if k in kitted and worn <= kitted[k]]
    else:
        out = [k for k in LOOK_RECORDS if k in kitted]
    if BASE_RECORD in kitted and BASE_RECORD not in out:
        out.append(BASE_RECORD)
    return out


def _kit_token(h):
    return b'{"%s":{"$data":"0x%08x"},"%s":{"$data":"0x%08x"}}' % (K_KIT.encode(), h, K_STATE.encode(), BASE)


def _character(invs, lt, who):
    st, rows = _inventory(invs, who)
    recs = _looks(lt, who)
    if not (recs.get(BASE_RECORD, (None, None))[1]):
        raise _bad("%s's base look (3db5f65a) has no kits yet, so the game hasn't written a look a tattoo can join" % NAME[who])
    return {'st': st, 'rows': rows, 'recs': recs, 'follow': _follow(recs, rows)}


def offer():
    return sorted((dict(o) for o in OFFER.values()), key=lambda o: (o['who'], o['name'] is None, (o['name'] or '').lower(),
                                                                       o['style'] or '', o['id']))


def read(b):
    out = {'feature': FEATURE, 'risk': 'experimental', 'offer': offer(), 'characters': {}, 'problem': None, 'detail': None,
           'seenMost': SEEN_MOST, 'kitsMost': KITS_MOST}
    try:
        s = fl.Save(b)
        _, invs = guns._inventories(s.text(money.SEC_INV))
        lt = s.text(LOOKS)
    except fl.FeatureError as e:
        out['problem'], out['detail'] = 'tattoo_layout', getattr(e, 'detail', None) or str(e)
        return out
    except (money.SaveError, ValueError, KeyError, TypeError, IndexError) as e:
        out['problem'], out['detail'] = 'tattoo_layout', repr(e)[:200]
        return out
    for who in WHO:
        c = out['characters'][who] = {'problem': None, 'detail': None, 'have': {}, 'other': [], 'otherHave': {}, 'looks': []}
        try:
            ch = _character(invs, lt, who)
        except fl.FeatureError as e:
            c['problem'], c['detail'] = str(e), getattr(e, 'detail', None)
            continue
        except (ValueError, KeyError, TypeError, IndexError) as e:
            c['problem'], c['detail'] = 'tattoo_layout', repr(e)[:200]
            continue
        base = {k for k, _, _ in ch['recs'][BASE_RECORD][1]}
        flagged = {r['item'] for r in ch['rows'] if ch['st'].eq.get(r['guid']) is True}
        kitted = set()
        for _, kits in ch['recs'].values():
            kitted |= {k for k, _, _ in kits or []}
        ids = {r['item'] for r in ch['rows']} | {h for h in kitted if h in OFFER or _is_tattoo(h)}
        for h in sorted(ids):
            o = OFFER.get(h)
            hv = {'owned': any(r['item'] == h for r in ch['rows']), 'worn': h in base, 'flag': h in flagged}
            if o is None or o['who'] != who:
                c['other'].append('%08x' % h)
                c['otherHave']['%08x' % h] = dict(hv, name=label_of(h) if o is not None or items._shop_name(h) else None)
                continue
            c['have']['%08x' % h] = hv
        c['looks'] = ['%08x' % k for k in ch['follow']]
        c['lookKits'] = len(ch['recs'][BASE_RECORD][1])
    return out


def _is_tattoo(h):
    e = items.ITEMS.get(h)
    return h in OFFER or (e is not None and e['k'] == 'tattoo')


def _pick(e, verb):
    if not isinstance(e, dict) or set(e) != {'owner', 'item'} or e['owner'] not in WHO:
        raise fl.FeatureError('bad_request')
    h = items._hex(e['item'])
    who = e['owner']
    o = OFFER.get(h)
    if verb == 'taken off' and h != 0x82b672d2:
        return who, h
    if o is None:
        if h in (0x82b672d2,):
            raise fl.FeatureError('not_offered', "0x82B672D2 is the text label of the Wreath, not a tattoo: pick one of its "
                                  "three styles instead")
        raise fl.FeatureError('not_offered', "0x%08X isn't a tattoo the tattoo parlours sell, so it isn't %s" % (h, verb))
    if o['who'] != who:
        raise fl.FeatureError('not_offered', "%s is one of %s's tattoos: %s's tattoo parlours don't sell it, so it isn't %s"
                              % (label(o), NAME[o['who']], NAME[who], verb))
    return who, h


def _choice(choice):
    if not isinstance(choice, dict) or set(choice) - {'add', 'remove'}:
        raise fl.FeatureError('bad_request')
    adds, removes = [], []
    for k, verb, out in (('add', 'added', adds), ('remove', 'taken off', removes)):
        if not isinstance(choice.get(k, []), list):
            raise fl.FeatureError('bad_request')
        for e in choice.get(k) or []:
            p = _pick(e, verb)
            if p not in out:
                out.append(p)
    if set(adds) & set(removes):
        raise fl.FeatureError('bad_request', 'a tattoo is both added and taken off in one edit')
    return adds, removes


def _list1_flags(t, nth, inv, setf):
    if not setf:
        return t
    s, _ = fl.walk(t, fl.CODE, fl.key(money.SEC_INV), guns.K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    vs = next(v for k, v, _ in mem if k == guns.LISTS[0])
    fvs = next(v for k, v, _ in fl.members(t, vs) if k == F)
    toks = items._array_tokens(t, fvs)
    for pos, v in setf.items():
        if toks[pos] not in (b'true', b'false'):
            raise fl.FeatureError('items_layout')
        toks[pos] = b'true' if v else b'false'
    return items._rewrite_array(t, fvs, toks)


def _with_flags(inv, setf):
    exp = copy.deepcopy(inv)
    col = exp[guns.LISTS[0]][F]
    vals = col if isinstance(col, list) else col['$data']
    for pos, v in setf.items():
        vals[pos] = v
    return exp


def _flag_plan(st, rows, last):
    out = {}
    for r in rows:
        want = r['pos'] == last
        if (st.eq.get(r['guid']) is True) != want:
            out[r['pos']] = want
    return out


def _same_outside(s0, s1, edited):
    for e, a, z in zip(s0.ents, s0.secs, s1.secs):
        if e[0] & fl.M32 not in edited and a != z:
            raise fl.FeatureError('verify_failed')


def _verify_looks(lt, lt2, want):
    try:
        exp, new = json.loads(lt), json.loads(lt2)
    except ValueError:
        raise fl.FeatureError('verify_failed')
    keys = {w: P.OUTFIT_KEY[w] for w in WHO}

    def kh(x):
        return int(x['$data'] if isinstance(x, dict) else x, 16)
    for (who, k), (adds, drops) in want.items():
        e = next(x for x in exp[fl.CODE][fl.key(LOOKS)][K_OUTFITS] if kh(x['$key']) == keys[who])
        r = next(x for x in e[K_SAVED] if '$key' in x and kh(x['$key']) == k)
        r[K_KITS] = [x for i, x in enumerate(r[K_KITS]) if i not in drops]
        for h in adds:
            r[K_KITS].append({K_KIT: {'$data': '0x%08x' % h}, K_STATE: {'$data': '0x%08x' % BASE}})
    if exp != new:
        raise fl.FeatureError('verify_failed')


def _remove(b, removes, only=None):
    s = fl.Save(b)
    it, lt = s.text(money.SEC_INV), s.text(LOOKS)
    top, invs = guns._inventories(it)
    log, plans, kit_drops = [], {}, {}
    for who in WHO:
        want = [h for w, h in removes if w == who]
        if not want:
            continue
        ch = _character(invs, lt, who)
        st, rows = ch['st'], ch['rows']
        for h in want:
            if not _is_tattoo(h) and not any(r['item'] == h for r in rows):
                raise fl.FeatureError('not_offered', "0x%08X isn't a tattoo %s has, so it isn't taken off" % (h, NAME[who]))
        drop = [r for r in rows if r['item'] in want]
        for k, (_, kits) in ch['recs'].items():
            if only is not None and k not in only:
                continue
            if kits is None:
                r_s, r_e = ch['recs'][k][0]
                if any(b'0x%08x' % h in lt[r_s:r_e] for h in want):
                    raise _bad("%s's look record %08x holds the tattoo but isn't laid out as the game writes it" % (NAME[who], k))
                continue
            pos = [i for i, (x, _, _) in enumerate(kits) if x in want]
            if pos:
                kit_drops[(who, k)] = pos
        if drop:
            if any(r['guid'] in st.kids for r in drop):
                raise _bad("a tattoo row of %s's has a row under it" % NAME[who])
            left = [r for r in rows if r not in drop]
            was = any(st.eq.get(r['guid']) is True for r in drop)
            setf = _flag_plan(st, left, left[-1]['pos']) if was and left else {}
            plans[who] = (sorted(r['pos'] for r in drop), setf)
        for h in want:
            row = any(r['item'] == h for r in drop)
            looks = ['%08x' % k for (w, k), pos in kit_drops.items() if w == who and any(ch['recs'][k][1][i][0] == h for i in pos)]
            if row or looks:
                log.append({'what': 'items', 'step': FEATURE, 'label': 'Tattoo taken off (%s): %s' % (NAME[who], label_of(h)),
                            'from': 1, 'to': 0, 'character': who, 'item': '%08x' % h, 'row': row, 'looks': looks,
                            'way': 'experimental', 'experimental': True})
    if not log:
        return b, []
    it2 = it
    for who in sorted(plans, key=lambda w: -guns.NTH[w]):
        nth = guns.NTH[who]
        pos, setf = plans[who]
        t1 = _list1_flags(it2, nth, invs[nth], setf)
        it2 = items._drop_edit(t1, nth, invs[nth], {1: set(pos)})
    if plans:
        top2, invs2 = guns._inventories(it2)
        if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != guns.K_INVS} != {k: v for k, v in top.items() if k != guns.K_INVS}:
            raise fl.FeatureError('verify_failed')
        for i, (a, z) in enumerate(zip(invs, invs2)):
            who = next((w for w, n in guns.NTH.items() if n == i), None)
            if who not in plans:
                if a != z:
                    raise fl.FeatureError('verify_failed')
                continue
            pos, setf = plans[who]
            items._drop_verify(_with_flags(a, setf), z, who, {1: set(pos)})
    lt2 = lt
    rewrites = []
    for (who, k), pos in kit_drops.items():
        (a, z), kits = _looks(lt, who)[k]
        kept = [lt[ks:ke] for i, (_, _, (ks, ke)) in enumerate(kits) if i not in pos]
        rewrites.append((a, z, b'[' + b','.join(kept) + b']'))
    for a, z, tok in sorted(rewrites, reverse=True):
        lt2 = lt2[:a] + tok + lt2[z:]
    _verify_looks(lt, lt2, {k: ((), set(v)) for k, v in kit_drops.items()})
    s0 = fl.Save(b)
    if it2 != it:
        s.set_text(money.SEC_INV, it2)
    s.set_text(LOOKS, lt2)
    out = s.build()
    _same_outside(s0, fl.Save(out), {money.SEC_INV, LOOKS})
    _flag_check(out, [w for w in plans if plans[w][1]])
    return out, log


def _places(inv, st):
    pg = items._column(inv[money.K_PARENTS])
    wi = pg.index(st.wardrobe)
    par = {li: items._column(inv[L][money.K_PARENT]) for li, L in enumerate(guns.LISTS, 1)}
    kids1 = [i for i, x in enumerate(par[1]) if x == wi]
    if kids1:
        row_at = kids1[-1] + 1
    else:
        g1 = items._column(inv[guns.LISTS[0]][G])
        row_at = g1.index(st.wardrobe) + 1
    arr = items._column(inv[money.K_ITEMS])
    kid_entries = [i for i, e in enumerate(arr) if par[e & 15][e >> 4] == wi]
    item_at = kid_entries[-1] + 1 if kid_entries else len(arr)
    return row_at, item_at


def _insert_plan(inv, st, new, next_guid):
    row_at, item_at = _places(inv, st)
    wi = items._column(inv[money.K_PARENTS]).index(st.wardrobe)
    vals = {G: [], money.K_PARENT: [], money.K_ITEM: [], money.K_SLOT: [], money.K_QTY: [], F: []}
    for h, eq in new:
        for k, v in ((G, next_guid()), (money.K_PARENT, wi), (money.K_ITEM, h), (money.K_SLOT, SLOT), (money.K_QTY, 1), (F, eq)):
            vals[k].append(v)
    n = len(new)
    arr = items._column(inv[money.K_ITEMS])
    moved = [((e >> 4) + n) << 4 | 1 if e & 15 == 1 and e >> 4 >= row_at else e for e in arr]
    entries = [((row_at + k) << 4) | 1 for k in range(n)]
    return row_at, item_at, vals, entries, moved[:item_at] + entries + moved[item_at:]


def _insert_edit(t, nth, inv, row_at, vals, items_new):
    s, _ = fl.walk(t, fl.CODE, fl.key(money.SEC_INV), guns.K_INVS)
    a, _ = fl.elements(t, s)[nth]
    mem = fl.members(t, a)
    if [k for k, _, _ in mem] != list(inv):
        raise fl.FeatureError('items_layout')
    for k, vs, ve in reversed(mem):
        if k == money.K_ITEMS:
            old = items._array_tokens(t, vs)
            olds = {int(x): x for x in old}
            t = items._rewrite_array(t, vs, [olds.get(e) or b'%d' % e for e in items_new])
        elif k == guns.LISTS[0]:
            cm = fl.members(t, vs)
            if set(c for c, _, _ in cm) != set(vals):
                raise fl.FeatureError('items_layout')
            for ck, cvs, cve in reversed(cm):
                toks = items._array_tokens(t, cvs)
                toks[row_at:row_at] = [items._token(v) for v in vals[ck]]
                t = items._rewrite_array(t, cvs, toks)
    return t


def _expected_insert(old_inv, row_at, vals, items_new):
    exp = copy.deepcopy(old_inv)
    for ck, v in exp[guns.LISTS[0]].items():
        col = v if isinstance(v, list) else v['$data']
        col[row_at:row_at] = vals[ck]
    col = exp[money.K_ITEMS]
    if isinstance(col, list):
        exp[money.K_ITEMS] = list(items_new)
    else:
        col['$data'] = list(items_new)
    return exp


def _add(b, adds):
    s = fl.Save(b)
    it, lt = s.text(money.SEC_INV), s.text(LOOKS)
    top, invs = guns._inventories(it)
    new, flags, kits_add, log, states = {}, {}, {}, [], {}
    for who in WHO:
        want = [h for w, h in adds if w == who]
        if not want:
            continue
        ch = _character(invs, lt, who)
        st, rows, recs = ch['st'], ch['rows'], ch['recs']
        have = {r['item'] for r in rows}
        new_rows = [h for h in want if h not in have]
        for h in want:
            row = h in new_rows
            add_to = [k for k in ch['follow'] if not any(x == h for x, _, _ in recs[k][1])]
            for k in add_to:
                kits_add.setdefault((who, k), []).append(h)
            if row or add_to:
                o = OFFER[h]
                log.append({'what': 'items', 'step': FEATURE, 'label': 'Tattoo added (%s): %s' % (NAME[who], label(o)),
                            'from': '', 'to': 1, 'character': who, 'item': o['id'], 'row': row,
                            'looks': ['%08x' % k for k in add_to], 'way': o['way'], 'experimental': True})
        if new_rows:
            n_items = len(items._column(invs[guns.NTH[who]][money.K_ITEMS]))
            if items.item_over(n_items, len(new_rows)):
                raise items.item_limit(who, n_items, len(new_rows))
            new[who] = [(h, h == new_rows[-1]) for h in new_rows]
            flags[who] = _flag_plan(st, rows, None)
            states[who] = st
    if not log:
        return b, []
    it2 = it
    if new:
        for who in sorted(new, key=lambda w: -guns.NTH[w]):
            it2 = _list1_flags(it2, guns.NTH[who], invs[guns.NTH[who]], flags[who])
        _, invs1 = guns._inventories(it2)
        high, used, low = items._console(invs1)

        def next_guid():
            nonlocal low
            while True:
                low += 1
                if low > fl.M32:
                    raise fl.FeatureError('guid_overflow')
                u = (high << 32) | low
                if u not in used:
                    used.add(u)
                    return items._signed(u)
        laid = {who: _insert_plan(invs1[guns.NTH[who]], states[who], new[who], next_guid)
                for who in sorted(new, key=lambda w: guns.NTH[w])}
        for who in sorted(new, key=lambda w: -guns.NTH[w]):
            row_at, _, vals, _, items_new = laid[who]
            it2 = _insert_edit(it2, guns.NTH[who], invs1[guns.NTH[who]], row_at, vals, items_new)
        top2, invs2 = guns._inventories(it2)
        if len(invs2) != len(invs) or {k: v for k, v in top2.items() if k != guns.K_INVS} != {k: v for k, v in top.items() if k != guns.K_INVS}:
            raise fl.FeatureError('verify_failed')
        for i, (a, z) in enumerate(zip(invs, invs2)):
            who = next((w for w, n in guns.NTH.items() if n == i), None)
            if who not in new:
                if a != z:
                    raise fl.FeatureError('verify_failed')
                continue
            if _with_flags(a, flags[who]) != invs1[i]:
                raise fl.FeatureError('verify_failed')
            row_at, _, vals, _, items_new = laid[who]
            if z != _expected_insert(invs1[i], row_at, vals, items_new) or list(z) != list(a):
                raise fl.FeatureError('verify_failed')
            try:
                guns._view(z, who)
            except fl.FeatureError as e:
                raise fl.FeatureError('verify_failed') from e
    lt2 = lt
    inserts = []
    for (who, k), hs in kits_add.items():
        (ks, ke), kits = _looks(lt, who)[k]
        tok = b','.join(_kit_token(h) for h in hs)
        inserts.append((ke - 1, (b',' if kits else b'') + tok))
    for at, tok in sorted(inserts, reverse=True):
        lt2 = lt2[:at] + tok + lt2[at:]
    _verify_looks(lt, lt2, {k: (v, set()) for k, v in kits_add.items()})
    s0 = fl.Save(b)
    if it2 != it:
        s.set_text(money.SEC_INV, it2)
    s.set_text(LOOKS, lt2)
    out = s.build()
    _same_outside(s0, fl.Save(out), {money.SEC_INV, LOOKS})
    _flag_check(out, list(new))
    return out, log


def apply(b, choice):
    adds, removes = _choice(choice)
    if not adds and not removes:
        return b, []
    out, log = b, []
    if removes:
        out, l1 = _remove(out, removes)
        log += l1
    if adds:
        out, l2 = _add(out, adds)
        log += l2
    if not log:
        return b, []
    after = read(out)
    if after['problem']:
        raise fl.FeatureError('verify_failed')
    for want, lst in ((True, adds), (False, removes)):
        for who, h in lst:
            c = after['characters'][who]
            if c['problem']:
                raise fl.FeatureError('verify_failed')
            hv = c['have'].get('%08x' % h) or c['otherHave'].get('%08x' % h) or {'owned': False, 'worn': False}
            if hv['owned'] != want or hv['worn'] != want:
                raise fl.FeatureError('verify_failed')
    log[0]['bytes'] = len(out) - len(b)
    return out, log


def _flag_check(b, whos):
    _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    for who in whos:
        st, rows = _inventory(invs, who)
        if rows and [r['pos'] for r in rows if st.eq.get(r['guid']) is True] != [rows[-1]['pos']]:
            raise fl.FeatureError('verify_failed')
