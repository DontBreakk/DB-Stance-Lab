# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
import json, struct, uuid


def joaat(name):
    h = 0
    for c in name.encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


MONEY_CAT = joaat('currency_cash')
BANKS_SLOT = joaat('slotid_banks')
BOX_SLOT = joaat('slotid_currency_cash_container')
CASH_SLOT = joaat('slotid_currency_cash_20000')
PENDING_ACCOUNT = 0x72151ac3
PENDING_SLOT = joaat('slotid_currency')
PENDING_MAX_ENTRIES = 100
CASH_MAX = 20000
PROPERTY_STORAGE = joaat('property_storage')
STASH_PREFERRED_BOX = 0xf03af3b9
BIG_BOXES = ((0xa61b8949, joaat('slotid_currency_cash_400000'), 400000),
             (0x6ab81283, joaat('slotid_currency_cash_500000'), 500000),
             (0x88e64edf, joaat('slotid_currency_cash_1000000'), 1000000))
CHECKING_BOXES = ((0x26457c8e, 0x006854cf, 15000),
                  (0x33894998, 0x81cc2559, 85000),
                  (0x00fc0216, 0x9e5f7b71, 400000),
                  (0xdb44180c, 0x33aff5cf, 1500000))
TIERS = ('standard', 'silver', 'gold', 'black')
STACK_BOX, STACK_SLOT, STACK_MAX = 0x33894998, 0x81cc2559, 85000
STACK_CAP = 100
ITEM_LIMIT, ITEM_RESERVE = 4095, 300
ITEM_SEEN = 5492
ITEM_MAX = ITEM_SEEN
ITEM_HEADROOM = 300


def item_cap(n, most=None, headroom=None):
    most = ITEM_MAX if most is None else most
    return max(most + (ITEM_HEADROOM if headroom is None else headroom), n)


def item_over(n, add, most=None, headroom=None):
    return add > 0 and n + add > item_cap(n, most, headroom)


def item_detail(who, n, add, most=None, headroom=None):
    return '%s: %d in use, %d to add, at most %d' % (who, n, add, item_cap(n, most, headroom))


def _item_limit(nth, n, add):
    e = SaveError('item_limit')
    e.detail = item_detail(('lucia', 'jason')[nth] if nth in (0, 1) else 'inventory %d' % nth, n, add)
    return e


BANK_CEILING = 999999999
SAVINGS_BOXES = {0xcfefdcf1, 0xb84a2da6} | {box for box, _, _ in BIG_BOXES}
ACCOUNTS = {
    'bank': (joaat('bank_checking'), CHECKING_BOXES),
    'savings': (joaat('bank_savings'), ((0xcfefdcf1, joaat('slotid_currency_cash_5000'), 5000),
                                        (0xb84a2da6, joaat('slotid_currency_cash_95000'), 95000)) + BIG_BOXES),
}
STAT_CASH, STAT_CHECKING, STAT_CASH_PLUS_CHECKING, STAT_SAVINGS = 265, 262, 274, 275
STAT_STASH = 266
MONEY_STATS = {'cash': ('moneyownednowpocket', STAT_CASH), 'checking': ('moneyownednowbank', STAT_CHECKING),
               'combined': ('moneyownednow', STAT_CASH_PLUS_CHECKING), 'savings': ('moneyownednowsavings', STAT_SAVINGS)}
STASH_STAT = ('moneyownednowstash', STAT_STASH)
K_STAT_NAMES = '$0x50983a95'
SEC_INV, SEC_STAT, SEC_LEDGER = 0xd3f59a5e, 0x0635cbd9, 0x6296c122
K_MAIN, K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG = '$0xfc8f2620', '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
K_ITEMS, K_PARENTS = '$0xabb1e011', '$0xd558e4da'
K_SUBLISTS = ('$0x6ebbccb1', '$0xc500ddf4', '$0x9098d12e', '$0x1085013f')
LEDGER_PENDING, LEDGER_CHECKING, LEDGER_SAVINGS = '$0x92a8e532', '$0x1e1e8a08', '$0xf4a14422'
K_ENTRY, K_OWNER, K_DELTA, K_BALANCE = '$0x9d8e7980', '$0x6d0bd92f', '$0xa662d8be', '$0x818f6f6d'
K_PENDING_UUID = '$0x1d8ea5ae'
PENDING_ZERO_ENTRY = (
    b'{"$0x9d8e7980":0,"$0x6d0bd92f":0,"$0xf0e40798":{"$data":"0x00000000"},"$0x37f7ebed":{"$data":"0x00000000"},'
    b'"$0xd876c338":{"$data":"0x00000000"},"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":0,"$0x818f6f6d":0,'
    b'"$0x1d8ea5ae":{"$data":"00000000-0000-0000-0000-000000000000"}}'
)


class SaveError(Exception):
    pass


def _load(b):
    if b[:4] != b'JSAV':
        raise SaveError('not_jsav')
    n = sum(struct.unpack_from('<II', b, 8))
    ents = [list(struct.unpack_from('<IIIII', b, 16 + 20 * i)) for i in range(n)]
    secs = [b[e[3]:e[3] + e[4]] for e in ents]
    gaps = [b[ents[i][3] + ents[i][4]:ents[i + 1][3]] for i in range(n - 1)]
    end = ents[-1][3] + ents[-1][4]
    return ents, secs, gaps, b[:ents[0][3]], b[end:end + 4]


def jsav_padding(body_end):
    return bytes(2 + (-(body_end + 2)) % 16)


def repad(b):
    ents, _, _, _, tail = _load(b)
    end = ents[-1][3] + ents[-1][4] + len(tail)
    return b[:end] + jsav_padding(end)


_PARSED, _PARSED_BYTES = {}, [0]
PARSED_MAX = 64 << 20


def _parses(s):
    if not isinstance(s, bytes):
        json.loads(s)
        return
    k = hash(s)
    seen = _PARSED.get(k)
    if seen is not None and s in seen:
        return
    json.loads(s)
    if _PARSED_BYTES[0] + len(s) > PARSED_MAX:
        _PARSED.clear()
        _PARSED_BYTES[0] = 0
    _PARSED.setdefault(k, []).append(s)
    _PARSED_BYTES[0] += len(s)


def _rebuild(head, ents, secs, gaps, tail, min_len):
    out = bytearray(head)
    for i, s in enumerate(secs):
        _parses(s)
        ents[i][3], ents[i][4] = len(out), len(s); out += s
        if i < len(secs) - 1:
            out += gaps[i]
    out += tail
    for i, e in enumerate(ents):
        struct.pack_into('<IIIII', out, 16 + 20 * i, *e)
    out += jsav_padding(len(out))
    if len(out) < min_len:
        out += b'\0' * (min_len - len(out))
    return bytes(out)


def _sec(ents, h):
    for i, e in enumerate(ents):
        if e[0] == h:
            return i
    raise SaveError('layout_changed')


def _main(txt, nth):
    p = txt.index(b'"$0x789bdd41":')
    for _ in range(nth + 1):
        p = txt.index(b'"%s":' % K_MAIN.encode(), p + 1)
    return p


def _array_end(txt, nth, key):
    return txt.index(b']', txt.index(b'"%s":' % key.encode(), _main(txt, nth)))


def _append(txt, nth, key, value):
    e = _array_end(txt, nth, key)
    return txt[:e] + b',' + value + txt[e:]


def _set(txt, span, idx, old, new):
    it = txt[span[0]:span[1]].split(b',')
    if it[idx] != str(old).encode():
        raise SaveError('verify_failed')
    it[idx] = str(new).encode()
    return txt[:span[0]] + b','.join(it) + txt[span[1]:]


def _qty_span(txt, nth):
    e = _array_end(txt, nth, K_QTY)
    return txt.rindex(b'[', 0, e) + 1, e


def _stat_span(txt):
    p = txt.index(b'"$0x97232209":'); p = txt.index(b'"$0x450ce2f0":', p)
    s = txt.index(b'[', p) + 1
    return s, txt.index(b']', s)


def _ledger_set(txt, list_key, entry_id, delta, balance, new_delta, new_balance):
    s = txt.index(b'"%s":[' % list_key.encode()); e = txt.index(b']', s)
    k = txt.rfind(b'"%s":%d,' % (K_ENTRY.encode(), entry_id), s, e)
    old = b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), delta, K_BALANCE.encode(), balance)
    k = txt.find(old, k, e) if k >= 0 else -1
    if k < 0:
        raise SaveError('ledger_not_found')
    return txt[:k] + b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), new_delta, K_BALANCE.encode(), new_balance) + txt[k + len(old):]


def _pending_entry_bytes(entry_id, owner_id, delta, uid):
    return (
        b'{"$0x9d8e7980":%d,"$0x6d0bd92f":%d,"$0xf0e40798":{"$data":"0x00000000"},'
        b'"$0x37f7ebed":{"$data":"0x00000000"},"$0xd876c338":{"$data":"0x00000000"},'
        b'"$0xcfcdc72c":0,"$0x706a1287":0,"$0xa662d8be":%d,"$0x818f6f6d":-1,'
        b'"$0x1d8ea5ae":{"$data":"%s"}}'
    ) % (entry_id, owner_id, delta, uid.encode('ascii'))


def _pending_chunks(amount, chunk_size, max_entries=PENDING_MAX_ENTRIES):
    if amount <= 0:
        return []
    step = max(1, chunk_size, -(-amount // max_entries))
    n = -(-amount // step)
    return [step] * (n - 1) + [amount - step * (n - 1)]


def _is_pending_active(entry):
    return isinstance(entry, dict) and entry.get(K_DELTA, 0) > 0 and entry.get(K_BALANCE) == -1


def _is_pending_placeholder(entry):
    return (isinstance(entry, dict) and entry.get(K_ENTRY, 0) == 0
            and entry.get(K_DELTA, 0) == 0 and entry.get(K_BALANCE, 0) == 0)


def _ledger_set_pending(txt, target, chunk_size, pend_info):
    import featurelib as fl
    try:
        arr_s, arr_e = fl.walk(txt, '$0x24d043f2', fl.key(SEC_LEDGER), '$0x45a134ec', LEDGER_PENDING)
        raw_els = [txt[a:z] for a, z in fl.elements(txt, arr_s)]
    except fl.FeatureError:
        raise SaveError('ledger_not_found')
    inner_s, e = arr_s + 1, arr_e - 1
    non_active = []
    for raw in raw_els:
        ent = json.loads(raw)
        if not _is_pending_active(ent) and not _is_pending_placeholder(ent):
            non_active.append(raw)
    if target == 0:
        body = b','.join(non_active[-PENDING_MAX_ENTRIES:]) if non_active else PENDING_ZERO_ENTRY
        return txt[:inner_s] + body + txt[e:], 0
    existing = pend_info.get('active') or []
    existing_sum = sum(x[K_DELTA] for x in existing)
    next_id = pend_info.get('max_entry', 0) + 1
    owner_id = pend_info.get('owner', 0xc0000002)
    keep_raw = None
    rem = target
    if existing and target > existing_sum and existing_sum == pend_info.get('old', -1):
        extra = _pending_chunks(target - existing_sum, chunk_size, PENDING_MAX_ENTRIES)
        if len(raw_els) + len(extra) <= PENDING_MAX_ENTRIES and all(c <= chunk_size for c in extra):
            keep_raw = txt[inner_s:e]
            chunks = extra
            rem = 0
    if rem:
        chunks = _pending_chunks(target, chunk_size, PENDING_MAX_ENTRIES)
        keep_hist = non_active[-(PENDING_MAX_ENTRIES - len(chunks)):] if len(chunks) < PENDING_MAX_ENTRIES else []
        if keep_hist:
            keep_raw = b','.join(keep_hist)
    added = []
    for k, amt in enumerate(chunks):
        eid = next_id + k
        uid = str(uuid.uuid5(uuid.NAMESPACE_OID, 'save-garage:pending:%d:%d:%d' % (eid, amt, k)))
        added.append(_pending_entry_bytes(eid, owner_id, amt, uid))
    body = (keep_raw + b',' + b','.join(added)) if (keep_raw and added) else (keep_raw or b','.join(added))
    count = (len(existing) if not rem else 0) + len(added)
    return txt[:inner_s] + body + txt[e:], count


def _data(x):
    return (x.get('$data') or []) if isinstance(x, dict) else (x or [])


def money_bases(names):
    names = [h & 0xffffffff if isinstance(h, int) else None for h in names or ()]
    at = {}
    for i, h in enumerate(names):
        at.setdefault(h, i)
    return {k: at.get(joaat(name), usual if usual >= len(names) else None) for k, (name, usual) in MONEY_STATS.items()}


def stash_base(names):
    names = [h & 0xffffffff if isinstance(h, int) else None for h in names or ()]
    at = {}
    for i, h in enumerate(names):
        at.setdefault(h, i)
    name, usual = STASH_STAT
    return at.get(joaat(name), usual if usual >= len(names) else None)


def _inventory(sec_txt, nth):
    inv = json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'][nth]
    f = inv.get(K_MAIN) or {}
    v = {'guid': _data(f.get(K_GUID)), 'parent': _data(f.get(K_PARENT)), 'item': _data(f.get(K_ITEM)), 'slot': _data(f.get(K_SLOT)),
         'qty': _data(f.get(K_QTY)), 'parents': _data(inv.get(K_PARENTS))}
    v['items_n'] = len(_data(inv.get(K_ITEMS)))
    v['used'] = set(v['guid']) | set(v['parents'])
    for k in K_SUBLISTS:
        v['used'] |= set(_data((inv.get(k) or {}).get(K_GUID)))
    return v


def _children(v, row):
    g = v['guid'][row]
    if g not in v['parents']:
        return []
    p = v['parents'].index(g)
    return [r for r in range(len(v['guid'])) if v['parent'][r] == p and r != row]


def _account(v, kind):
    root_item, table = ACCOUNTS[kind]
    if root_item not in v['item']:
        return None
    caps = {box: cap for box, _, cap in table}
    out = []
    for r in _children(v, v['item'].index(root_item)):
        if v['slot'][r] != BOX_SLOT:
            continue
        rows = [c for c in _children(v, r) if v['item'][c] == MONEY_CAT]
        m = rows[0] if rows else None
        out.append({'box': v['item'][r], 'box_row': r, 'money_row': m, 'rows': rows, 'qty': sum(v['qty'][c] for c in rows),
                    'first': v['qty'][m] if m is not None else 0, 'cap': caps.get(v['item'][r]),
                    'foreign': kind == 'bank' and v['item'][r] in SAVINGS_BOXES})
    return out


def _stash(v):
    if PROPERTY_STORAGE not in v['item']:
        return None
    out = []
    for r in _children(v, v['item'].index(PROPERTY_STORAGE)):
        if v['slot'][r] != BOX_SLOT:
            continue
        rows = [c for c in _children(v, r) if v['item'][c] == MONEY_CAT]
        m = rows[0] if rows else None
        first = v['qty'][m] if m is not None else 0
        out.append({'box': v['item'][r], 'box_row': r, 'money_row': m, 'rows': rows, 'qty': sum(v['qty'][c] for c in rows),
                    'first': first, 'cap': max(CASH_MAX, first)})
    return out or None


def _pending(v):
    root = next((r for r, (it, sl) in enumerate(zip(v['item'], v['slot']))
                 if it == PENDING_ACCOUNT and sl == BANKS_SLOT), None)
    if root is None:
        return None
    rows = [c for c in _children(v, root) if v['item'][c] == MONEY_CAT]
    m = rows[0] if rows else None
    return {'root_row': root, 'rows': rows, 'money_row': m, 'qty': sum(v['qty'][c] for c in rows)}


def _checking_caps(boxes):
    caps = {}
    for box, _, cap in CHECKING_BOXES:
        held = [x['first'] for x in boxes if x['box'] == box]
        if held:
            caps[box] = max([cap] + held)
    return caps


def _own_limit(boxes):
    return sum(_checking_caps(boxes).values()) + sum(x['qty'] for x in boxes if x['cap'] is None and not x['foreign'])


def _stack_count(boxes):
    stack = next((x for x in boxes if x['box'] == STACK_BOX), None)
    return len(stack['rows'][1:]) if stack else 0


def _box_limit(boxes):
    return _own_limit(boxes) + STACK_MAX * _stack_count(boxes)


def _new_stacks(boxes, items_n):
    if not any(x['box'] == STACK_BOX for x in boxes):
        return None
    need = sum(1 for box in _checking_caps(boxes) for x in boxes if x['box'] == box and x['money_row'] is None)
    return max(0, ITEM_LIMIT - ITEM_RESERVE - items_n - need)


def _limit(kind, boxes, items_n=0):
    if kind == 'bank':
        have = _stack_count(boxes)
        lim = _own_limit(boxes) + STACK_MAX * min(have, STACK_CAP)
        n = _new_stacks(boxes, items_n)
        if n:
            n = min(n, max(0, STACK_CAP - have))
            lim = max(min(lim + STACK_MAX * n, BANK_CEILING), lim)
        return lim
    return sum(cap for _, _, cap in ACCOUNTS[kind][1]) + sum(x['qty'] for x in boxes if x['cap'] is None)


def scan(b):
    ents, secs, _, _, _ = _load(b)
    inv_txt = secs[_sec(ents, SEC_INV)]
    n_inv = len(json.loads(inv_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])
    items = []
    pend_qty = {}
    for n in range(n_inv):
        v = _inventory(inv_txt, n)
        if not v['qty']:
            continue
        seen = set()
        for kind in ('bank', 'savings'):
            boxes = _account(v, kind)
            rows = [x['money_row'] for x in boxes or [] if x['money_row'] is not None]
            empty_bank = kind == 'bank' and not rows and bool(boxes) and _own_limit(boxes) > 0
            if not rows and not empty_bank:
                continue
            seen |= {r for x in boxes for r in x['rows']}
            if empty_bank:
                first_own = next(x for x in boxes if x['cap'] is not None)
                slot_by_box = {box: sl for box, sl, _ in CHECKING_BOXES}
                idx, typ = first_own['box_row'], slot_by_box[first_own['box']]
            else:
                idx, typ = rows[0], v['slot'][rows[0]]
            item = {'inv': n, 'idx': idx, 'type': typ, 'kind': kind, 'value': sum(x['qty'] for x in boxes),
                    'max': _own_limit(boxes) if kind == 'bank' else _limit(kind, boxes, v['items_n'])}
            if empty_bank:
                item['empty'] = True
                item['experimental'] = True
            if kind == 'bank':
                item['maxStacks'] = _limit(kind, boxes, v['items_n'])
                item['spendable'] = sum(x['qty'] for x in boxes if not x['foreign'])
                item['stuck'] = item['value'] - item['spendable']
                item['boxMax'] = _box_limit(boxes)
                item['stacks'] = sum(len(x['rows'][1:]) for x in boxes if x['box'] == STACK_BOX)
                item['stackCap'] = STACK_CAP
                have = [i for i, (box, _, _) in enumerate(CHECKING_BOXES) if any(x['box'] == box for x in boxes)]
                item['tier'] = TIERS[max(have)] if have else None
                item['extraRows'] = sum(len(x['rows'][1:]) for x in boxes
                                        if x['cap'] is not None and x['box'] != STACK_BOX)
                foreign = [x for x in boxes if x['foreign']]
                caps = {box: cap for box, _, cap in ACCOUNTS['savings'][1]}
                item['foreignBoxes'] = len(foreign)
                item['extraLimit'] = sum(caps.get(x['box'], 0) for x in foreign)
            items.append(item)
        bank_it = next((x for x in items if x['inv'] == n and x['kind'] == 'bank'), None)
        pend = _pending(v)
        if pend is not None:
            seen |= set(pend['rows'])
            pend_qty[n] = pend['qty']
        if pend is not None and bank_it is not None:
            chunk = max(1, bank_it['max'] // 2)
            cap = min(BANK_CEILING, chunk * PENDING_MAX_ENTRIES)
            items.append({'inv': n, 'idx': pend['money_row'] if pend['money_row'] is not None else pend['root_row'],
                          'type': v['slot'][pend['money_row']] if pend['money_row'] is not None else PENDING_SLOT,
                          'kind': 'pending', 'value': pend['qty'], 'max': cap,
                          'chunkSize': chunk, 'maxEntries': PENDING_MAX_ENTRIES, 'entries': 0,
                          'maxStacks': max(cap, BANK_CEILING),
                          'empty': pend['money_row'] is None, 'experimental': True,
                          'tested': True})
        sboxes = _stash(v)
        if sboxes:
            seen |= {r for x in sboxes for r in x['rows']}
            srows = [x['money_row'] for x in sboxes if x['money_row'] is not None]
            items.append({'inv': n, 'idx': srows[0] if srows else sboxes[0]['box_row'],
                          'type': v['slot'][srows[0]] if srows else CASH_SLOT, 'kind': 'stash',
                          'value': sum(x['qty'] for x in sboxes), 'max': sum(x['cap'] for x in sboxes),
                          'boxes': len(sboxes), 'empty': not srows, 'experimental': True})
        for k, q in enumerate(v['qty']):
            if v['item'][k] == MONEY_CAT and k not in seen:
                cash = v['slot'][k] == CASH_SLOT
                items.append(dict({'inv': n, 'idx': k, 'type': v['slot'][k], 'kind': 'cash' if cash else 'other', 'value': q}, **({'max': CASH_MAX} if cash else {})))
    items.sort(key=lambda x: (x['inv'], x['idx']))
    root = json.loads(secs[_sec(ents, SEC_STAT)])['$0x7a47cb05']['$0x0635cbd9']
    st = root['$0x97232209']
    stats, ids, chars = st['$0x450ce2f0']['$data'], st['$0x92f37a48']['$data'], st['$0x46be9d78']['$data']
    stat_names = _data(root.get(K_STAT_NAMES))
    bases = money_bases(stat_names)
    cash = [next((v for v, sid, o in zip(stats, ids, chars) if sid == bases['cash'] and o == owner), None) for owner in (1, 2)]
    info = {'items': items, 'stats': stats, 'statIds': ids, 'statChars': chars, 'statBases': bases,
            'statStashBase': stash_base(stat_names),
            'statCash': cash,
            'ledger': None, 'savings': None, 'ledgers': {}, 'ledger_last': None, 'pending_ledger': None,
            'pending_qty': pend_qty}
    book = None
    try:
        book = json.loads(secs[_sec(ents, SEC_LEDGER)])['$0x24d043f2']['$0x6296c122']['$0x45a134ec']
    except Exception:
        pass
    if isinstance(book, dict):
        try:
            for l in book.get(LEDGER_CHECKING) or ():
                info['ledgers'][l[K_OWNER] - 0xc0000002] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
            info['ledger'] = info['ledgers'].get(0)
            both = [l for l in (book.get(LEDGER_CHECKING) or ()) if l[K_OWNER] in (0xc0000002, 0xc0000003)]
            if both:
                l = max(both, key=lambda l: l[K_ENTRY])
                info['ledger_last'] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE], 'owner': l[K_OWNER]}
        except Exception:
            pass
        try:
            sav_list = book.get(LEDGER_SAVINGS) or ()
            if sav_list:
                l = sav_list[-1]
                info['savings'] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
        except Exception:
            pass
        if isinstance(book.get(LEDGER_PENDING), list):
            raw_pend = book[LEDGER_PENDING]
            active = [l for l in raw_pend if _is_pending_active(l)]
            max_eid = max((l.get(K_ENTRY, 0) for k in (LEDGER_PENDING, LEDGER_CHECKING, LEDGER_SAVINGS)
                           for l in (book.get(k) or ()) if isinstance(l, dict)), default=0)
            owner = (info['ledger_last'] or {}).get('owner', 0xc0000002)
            info['pending_ledger'] = {'active': active, 'total': len(raw_pend), 'max_entry': max_eid, 'owner': owner}
            for x in items:
                if x['kind'] == 'pending':
                    x['entries'] = len(active)
    if info['pending_ledger'] is None:
        items[:] = [x for x in items if x['kind'] != 'pending']
    return info


def same_item(item, change):
    return item.get('src', 'inv') == change.get('src', 'inv') and item['inv'] == change['inv'] and item['idx'] == change['idx']


def _fresh_guid(v):
    g = max(v['guid']) + 1
    while g in v['used']:
        g += 1
    if g >= 2 ** 63:
        raise SaveError('out_of_range')
    v['used'].add(g)
    return g


def _add_row(txt, nth, v, parent_idx, item, slot, qty, equipped=False):
    g = _fresh_guid(v); row = len(v['guid'])
    for key, val in ((K_GUID, g), (K_PARENT, parent_idx), (K_ITEM, item), (K_SLOT, slot), (K_QTY, qty)):
        txt = _append(txt, nth, key, b'%d' % val)
    txt = _append(txt, nth, K_FLAG, b'true' if equipped else b'false')
    txt = _append(txt, nth, K_ITEMS, b'%d' % ((row << 4) | 1))
    return txt, row, g


def _parent_index(txt, nth, guid):
    v = _inventory(txt, nth)
    if guid in v['parents']:
        return txt, v['parents'].index(guid)
    return _append(txt, nth, K_PARENTS, b'%d' % guid), len(v['parents'])


class RowBatch:

    def __init__(self, txt, nth):
        self.txt, self.nth = txt, nth
        self.v = _inventory(txt, nth)
        self._calls = []

    def parent_index(self, guid):
        parents = self.v['parents']
        if guid in parents:
            return parents.index(guid)
        self._calls.append((K_PARENTS, b'%d' % guid))
        parents.append(guid)
        self.v['used'].add(guid)
        return len(parents) - 1

    def add_row(self, parent_idx, item, slot, qty, equipped=False):
        v = self.v
        g = _fresh_guid(v)
        row = len(v['guid'])
        for key, val in ((K_GUID, g), (K_PARENT, parent_idx), (K_ITEM, item), (K_SLOT, slot), (K_QTY, qty)):
            self._calls.append((key, b'%d' % val))
        self._calls.append((K_FLAG, b'true' if equipped else b'false'))
        self._calls.append((K_ITEMS, b'%d' % ((row << 4) | 1)))
        for k, val in (('guid', g), ('parent', parent_idx), ('item', item), ('slot', slot), ('qty', qty)):
            v[k].append(val)
        v['items_n'] += 1
        return row, g

    def flush(self):
        if not self._calls:
            return self.txt
        txt, nth, calls = self.txt, self.nth, self._calls
        vals = {}
        for k, val in calls:
            vals.setdefault(k, []).append(val)
        ends = {k: _array_end(txt, nth, k) for k in vals}
        if len(set(ends.values())) != len(ends):
            for k, val in calls:
                txt = _append(txt, nth, k, val)
        else:
            parts, last = [], len(txt)
            for k in sorted(ends, key=ends.get, reverse=True):
                e = ends[k]
                parts += [txt[e:last], b',' + b','.join(vals[k])]
                last = e
            parts.append(txt[:last])
            txt = b''.join(reversed(parts))
        self.txt, self._calls = txt, []
        return txt


def _set_account(txt, nth, kind, target):
    root_item, table = ACCOUNTS[kind]
    boxes = _account(_inventory(txt, nth), kind)
    left = target - sum(x['qty'] for x in boxes if x['cap'] is None and not x['foreign'])
    if left < 0:
        raise SaveError('out_of_range')
    v = _inventory(txt, nth)
    zero = {r: (v['qty'][r], 0) for x in boxes if x['foreign'] for r in x['rows'] if v['qty'][r]}
    own = _checking_caps(boxes) if kind == 'bank' else None
    need, rem = 0, left
    for box, _, cap in table:
        if own is not None:
            if box not in own:
                continue
            cap = own[box]
        amount = min(cap, rem); rem -= amount
        cur = next((x for x in boxes if x['box'] == box), None)
        if amount and (cur is None or cur['money_row'] is None):
            need += 1 if cur else 2
    if item_over(v['items_n'], need):
        raise _item_limit(nth, v['items_n'], need)
    if own is not None:
        zero.update({r: (v['qty'][r], 0) for x in boxes if x['box'] in own and x['box'] != STACK_BOX
                     for r in x['rows'][1:] if v['qty'][r]})
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    for box, slot, cap in table:
        if own is not None:
            if box not in own:
                continue
            cap = own[box]
        amount = min(cap, left); left -= amount
        v = _inventory(txt, nth)
        cur = next((x for x in _account(v, kind) if x['box'] == box), None)
        if cur and cur['money_row'] is not None:
            if cur['first'] != amount:
                txt = _set(txt, _qty_span(txt, nth), cur['money_row'], cur['first'], amount)
            continue
        if not amount:
            continue
        if cur:
            box_guid = v['guid'][cur['box_row']]
        else:
            txt, root_idx = _parent_index(txt, nth, v['guid'][v['item'].index(root_item)])
            txt, _, box_guid = _add_row(txt, nth, _inventory(txt, nth), root_idx, box, BOX_SLOT, 1)
        txt, box_idx = _parent_index(txt, nth, box_guid)
        txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, slot, amount)
    if kind == 'bank':
        txt, left = _fill_stacks(txt, nth, left)
    if left:
        raise SaveError('out_of_range')
    return txt


def _set_stash(txt, nth, target):
    v = _inventory(txt, nth)
    boxes = _stash(v)
    if not boxes:
        raise SaveError('layout_changed')
    if target > sum(x['cap'] for x in boxes):
        raise SaveError('out_of_range')
    ordered = ([x for x in boxes if x['money_row'] is not None]
               + [x for x in boxes if x['money_row'] is None and x['box'] == STASH_PREFERRED_BOX]
               + [x for x in boxes if x['money_row'] is None and x['box'] != STASH_PREFERRED_BOX])
    need, rem = 0, target
    for x in ordered:
        amount = min(x['cap'], rem); rem -= amount
        if amount and x['money_row'] is None:
            need += 1
    if item_over(v['items_n'], need):
        raise _item_limit(nth, v['items_n'], need)
    zero = {r: (v['qty'][r], 0) for x in boxes for r in x['rows'][1:] if v['qty'][r]}
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    left = target
    for x in ordered:
        amount = min(x['cap'], left); left -= amount
        v = _inventory(txt, nth)
        cur = next((b for b in _stash(v) or () if b['box_row'] == x['box_row']), None)
        if not cur:
            raise SaveError('layout_changed')
        if cur['money_row'] is not None:
            if cur['first'] != amount:
                txt = _set(txt, _qty_span(txt, nth), cur['money_row'], cur['first'], amount)
            continue
        if not amount:
            continue
        txt, box_idx = _parent_index(txt, nth, v['guid'][cur['box_row']])
        txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, CASH_SLOT, amount)
    if left:
        raise SaveError('out_of_range')
    return txt


def _set_pending(txt, nth, target):
    v = _inventory(txt, nth)
    pend = _pending(v)
    if pend is None:
        raise SaveError('layout_changed')
    zero = {r: (v['qty'][r], 0) for r in pend['rows'][1:] if v['qty'][r]}
    if zero:
        txt = _set_many(txt, _qty_span(txt, nth), zero)
    if pend['money_row'] is not None:
        cur = v['qty'][pend['money_row']]
        if cur != target:
            txt = _set(txt, _qty_span(txt, nth), pend['money_row'], cur, target)
        return txt
    if not target:
        return txt
    if item_over(v['items_n'], 1):
        raise _item_limit(nth, v['items_n'], 1)
    txt, root_idx = _parent_index(txt, nth, v['guid'][pend['root_row']])
    txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), root_idx, MONEY_CAT, PENDING_SLOT, target)
    return txt


def _set_many(txt, span, changes):
    it = txt[span[0]:span[1]].split(b',')
    for idx, (old, new) in changes.items():
        if it[idx] != str(old).encode():
            raise SaveError('verify_failed')
        it[idx] = str(new).encode()
    return txt[:span[0]] + b','.join(it) + txt[span[1]:]


def _add_rows(txt, nth, v, parent_idx, item, slot, amounts):
    row0, guids, g = len(v['guid']), [], max(v['used']) + 1
    for _ in amounts:
        while g in v['used']:
            g += 1
        if g >= 2 ** 63:
            raise SaveError('out_of_range')
        v['used'].add(g); guids.append(g)
    n = len(amounts)
    for key, vals in ((K_GUID, [b'%d' % x for x in guids]), (K_PARENT, [b'%d' % parent_idx] * n), (K_ITEM, [b'%d' % item] * n),
                      (K_SLOT, [b'%d' % slot] * n), (K_QTY, [b'%d' % q for q in amounts]), (K_FLAG, [b'false'] * n),
                      (K_ITEMS, [b'%d' % (((row0 + k) << 4) | 1) for k in range(n)])):
        txt = _append(txt, nth, key, b','.join(vals))
    return txt


def _remove_rows(txt, nth, rows):
    import featurelib as fl
    rows = set(rows)
    if not rows:
        return txt
    s, _ = fl.walk(txt, '$0x7a47cb05', '$0xd3f59a5e', '$0x789bdd41')
    inv_s, _ = fl.elements(txt, s)[nth]
    inv = {k: (vs, ve) for k, vs, ve in fl.members(txt, inv_s)}

    def span(vs, ve):
        if txt[vs:vs + 1] == b'[':
            return vs + 1, ve - 1
        m = {k: (a, z) for k, a, z in fl.members(txt, vs)}
        return (m['$data'][0] + 1, m['$data'][1] - 1) if '$data' in m else None

    def toks(sp):
        return [] if sp is None or sp[0] == sp[1] else txt[sp[0]:sp[1]].split(b',')

    main = {k: span(vs, ve) for k, vs, ve in fl.members(txt, inv[K_MAIN][0])}
    keys = (K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG)
    if set(main) != set(keys) or any(main[k] is None for k in keys):
        raise SaveError('layout_changed')
    cols = {k: toks(main[k]) for k in keys}
    n = len(cols[K_GUID])
    if any(len(c) != n for c in cols.values()) or not rows <= set(range(n)):
        raise SaveError('layout_changed')
    subs = []
    for k in K_SUBLISTS:
        if k in inv and txt[inv[k][0]:inv[k][0] + 1] == b'{':
            m = {kk: (a, z) for kk, a, z in fl.members(txt, inv[k][0])}
            if K_PARENT in m:
                sp = span(*m[K_PARENT])
                subs.append((sp, toks(sp)))
    items_sp, parents_sp = span(*inv[K_ITEMS]), span(*inv[K_PARENTS])
    items, parents = toks(items_sp), toks(parents_sp)
    gone = {int(cols[K_GUID][r]) for r in rows}
    gone_idx = {i for i, g in enumerate(parents) if int(g) in gone}
    keep = [r for r in range(n) if r not in rows]
    kept_refs = {int(cols[K_PARENT][r]) for r in keep} | {int(x) for _, t in subs for x in t}
    if kept_refs & gone_idx or any(not 0 <= i < len(parents) for i in kept_refs):
        raise SaveError('layout_changed')
    before = kept_refs | {int(cols[K_PARENT][r]) for r in rows}
    drop = gone_idx | (before - kept_refs)
    new_idx, k = {}, 0
    for i in range(len(parents)):
        if i not in drop:
            new_idx[i] = k; k += 1
    shift = sorted(rows)

    def new_row(r):
        lo, hi = 0, len(shift)
        while lo < hi:
            mid = (lo + hi) // 2
            if shift[mid] < r: lo = mid + 1
            else: hi = mid
        return r - lo

    new_items, seen = [], []
    for x in items:
        v = int(x)
        if v & 0xf == 1:
            if v >> 4 in rows:
                continue
            nr = new_row(v >> 4)
            seen.append(nr)
            new_items.append(b'%d' % ((nr << 4) | 1))
        else:
            new_items.append(x)
    if sorted(seen) != list(range(len(keep))):
        raise SaveError('layout_changed')
    edits = []
    for key in keys:
        vals = [cols[key][r] for r in keep]
        if key == K_PARENT:
            vals = [b'%d' % new_idx[int(x)] for x in vals]
        edits.append((main[key], b','.join(vals)))
    for sp, t in subs:
        if sp is not None:
            edits.append((sp, b','.join(b'%d' % new_idx[int(x)] for x in t)))
    edits.append((items_sp, b','.join(new_items)))
    edits.append((parents_sp, b','.join(parents[i] for i in range(len(parents)) if i not in drop)))
    for (a, z), new in sorted(edits, key=lambda e: -e[0][0]):
        txt = txt[:a] + new + txt[z:]
    json.loads(txt)
    return txt


def _remove_foreign(txt, nth):
    v = _inventory(txt, nth)
    boxes = [x for x in (_account(v, 'bank') or []) if x['foreign']]
    if not boxes:
        return txt, []
    if any(v['qty'][r] for x in boxes for r in x['rows']):
        raise SaveError('verify_failed')
    for x in boxes:
        if set(_children(v, x['box_row'])) - set(x['rows']):
            raise SaveError('layout_changed')
    rows = [x['box_row'] for x in boxes] + [r for x in boxes for r in x['rows']]
    return _remove_rows(txt, nth, rows), boxes


def _fill_stacks(txt, nth, left):
    v = _inventory(txt, nth)
    stack = next((x for x in _account(v, 'bank') or [] if x['box'] == STACK_BOX), None)
    if stack is None:
        return txt, left
    changes = {}
    for r in stack['rows'][1:]:
        amount = min(STACK_MAX, left); left -= amount
        if v['qty'][r] != amount:
            changes[r] = (v['qty'][r], amount)
    if changes:
        txt = _set_many(txt, _qty_span(txt, nth), changes)
    n = -(-left // STACK_MAX)
    if n <= 0:
        return txt, left
    if _inventory(txt, nth)['items_n'] + n > ITEM_LIMIT - ITEM_RESERVE:
        return txt, left
    txt, box_idx = _parent_index(txt, nth, v['guid'][stack['box_row']])
    amounts = [STACK_MAX] * (n - 1) + [left - STACK_MAX * (n - 1)]
    return _add_rows(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, STACK_SLOT, amounts), 0


def patch(b, changes):
    ents, secs, gaps, head, tail = _load(b)
    info = scan(b); log = []
    i_inv, i_stat = _sec(ents, SEC_INV), _sec(ents, SEC_STAT)
    ids, chars, vals, bases = info['statIds'], info['statChars'], list(info['stats']), info['statBases']

    def stat(si, new):
        secs[i_stat] = _set(secs[i_stat], _stat_span(secs[i_stat]), si, vals[si], new)
        vals[si] = new

    def own_rows(base, inv):
        return [si for si, (sid, o) in enumerate(zip(ids, chars)) if base is not None and sid == base and o == inv + 1]

    def account(ch):
        it = next((x for x in info['items'] if same_item(x, ch)), None)
        return it is not None and (it['kind'] in ACCOUNTS or it['kind'] in ('stash', 'pending'))

    bank_now = {x['inv']: (x['value'], x.get('spendable', x['value']), x.get('max', x['value']))
                for x in info['items'] if x['kind'] == 'bank'}
    pend_now = dict(info.get('pending_qty') or {})

    for ch in sorted(changes, key=account):
        it = next((x for x in info['items'] if same_item(x, ch)), None)
        if not it or it['value'] != ch['value']:
            raise SaveError('stale_item')
        stacks, repair = ch.get('stacks', False), ch.get('repair', False)
        if not isinstance(stacks, bool) or not isinstance(repair, bool) or (repair and it['kind'] != 'bank'):
            raise SaveError('bad_request')
        nv = int(round(ch['newValue']))
        if not 0 <= nv <= 2147483647:
            raise SaveError('out_of_range')
        lim = it.get('max', nv)
        if stacks:
            lim = it.get('maxStacks', lim)
        nv = min(nv, lim); old = it['value']
        if nv == old and not it.get('stuck'):
            if repair:
                secs[i_inv], gone = _remove_foreign(secs[i_inv], it['inv'])
                if gone:
                    log.append({'what': 'inventory', 'kind': 'bank_repair', 'from': it.get('extraLimit', 0), 'to': 0,
                                'label': 'BuckMe limit fixed', 'boxes': len(gone)})
            continue
        if it['kind'] in ACCOUNTS:
            secs[i_inv] = _set_account(secs[i_inv], it['inv'], it['kind'], nv)
            if repair:
                secs[i_inv], gone = _remove_foreign(secs[i_inv], it['inv'])
                if gone:
                    log.append({'what': 'inventory', 'kind': 'bank_repair', 'from': it.get('extraLimit', 0), 'to': 0,
                                'label': 'BuckMe limit fixed', 'boxes': len(gone)})
        elif it['kind'] == 'stash':
            secs[i_inv] = _set_stash(secs[i_inv], it['inv'], nv)
        elif it['kind'] == 'pending':
            if info['pending_ledger'] is None:
                raise SaveError('ledger_not_found')
            secs[i_inv] = _set_pending(secs[i_inv], it['inv'], nv)
        else:
            secs[i_inv] = _set(secs[i_inv], _qty_span(secs[i_inv], it['inv']), it['idx'], old, nv)
        log.append({'what': 'inventory', 'kind': it['kind'], 'from': old, 'to': nv})
        if it['kind'] == 'bank':
            spend = it.get('spendable', old)
            p_cur = pend_now.get(it['inv'], 0)
            bank_basis = None
            for si in own_rows(bases['checking'], it['inv']):
                if vals[si] == spend + p_cur:
                    basis = spend
                elif vals[si] == old + p_cur:
                    basis = old
                elif vals[si] == spend:
                    basis = spend
                elif vals[si] == old:
                    basis = old
                else:
                    continue
                bank_basis = basis
                stat(si, vals[si] - basis + nv); log.append({'what': 'stat_bank'})
            for si in own_rows(bases['combined'], it['inv']):
                if vals[si] >= spend:
                    if bank_basis is not None:
                        basis = bank_basis
                    else:
                        basis = old if vals[si] >= old + p_cur else spend
                    if vals[si] >= basis:
                        stat(si, vals[si] - basis + nv); log.append({'what': 'stat_bank'})
            bank_now[it['inv']] = (nv, nv, it.get('max', nv))
            led = info['ledger_last']
            if led:
                i_led = _sec(ents, SEC_LEDGER)
                secs[i_led] = _ledger_set(secs[i_led], LEDGER_CHECKING, led['entry'], led['amount'], led['balance'], led['amount'] + nv - led['balance'], nv)
                log.append({'what': 'ledger'})
            else:
                log.append({'what': 'ledger_skipped'})
        elif it['kind'] == 'pending':
            b_old, b_spend, b_max = bank_now.get(it['inv'], (0, 0, 0))
            expected = {b_old + old, b_spend + old, b_max + old}
            moved = False
            for si in own_rows(bases['checking'], it['inv']):
                if vals[si] in expected and vals[si] >= old:
                    stat(si, vals[si] - old + nv); moved = True; log.append({'what': 'stat_pending'})
            if moved:
                for si in own_rows(bases['combined'], it['inv']):
                    if vals[si] >= old:
                        stat(si, vals[si] - old + nv); log.append({'what': 'stat_pending'})
            pend_now[it['inv']] = nv
            i_led = _sec(ents, SEC_LEDGER)
            pinfo = dict(info['pending_ledger'], old=old)
            secs[i_led], n_ent = _ledger_set_pending(secs[i_led], nv, it.get('chunkSize', 1), pinfo)
            log.append({'what': 'pending_ledger', 'entries': n_ent})
        elif it['kind'] == 'savings':
            for si, sid in enumerate(ids):
                if sid == bases['savings'] and vals[si] == old:
                    stat(si, nv); log.append({'what': 'stat_savings'})
            sav = info['savings']
            if sav:
                i_led = _sec(ents, SEC_LEDGER)
                secs[i_led] = _ledger_set(secs[i_led], LEDGER_SAVINGS, sav['entry'], sav['amount'], sav['balance'], sav['amount'] + nv - sav['balance'], nv)
                log.append({'what': 'savings_ledger'})
        elif it['kind'] == 'stash':
            sbase = info.get('statStashBase')
            for inv_i in (0, 1):
                moved = False
                for si in own_rows(sbase, inv_i):
                    if vals[si] == old:
                        stat(si, nv); moved = True; log.append({'what': 'stat_stash'})
                if moved:
                    for si in own_rows(bases['combined'], inv_i):
                        if vals[si] >= old:
                            stat(si, vals[si] - old + nv); log.append({'what': 'stat_stash'})
        elif it['kind'] == 'cash':
            moved = False
            for si in own_rows(bases['cash'], it['inv']):
                if vals[si] == old:
                    stat(si, nv); moved = True; log.append({'what': 'stat_cash'})
            if moved:
                for si in own_rows(bases['combined'], it['inv']):
                    if vals[si] >= old:
                        stat(si, vals[si] - old + nv); log.append({'what': 'stat_cash'})
    return _rebuild(head, ents, secs, gaps, tail, len(b)), log
