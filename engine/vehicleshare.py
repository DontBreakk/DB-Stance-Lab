# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import base64
import difflib
import json
import re
import struct
import zlib

import featurelib as fl
import garage as g
import garagedata as gd
import garagelooks as gl
import garagemods as gm
import garagestock as gs
import sharecode2 as sc2
import standoutdata as sd
import vehiclenames as vn
import vehicleshare_data as vd

VERSION = 1
PREFIX = 'SGV%d' % VERSION
VERSION2 = 2
PREFIX2 = 'SGV%d' % VERSION2      # what encode writes, as Save Garage since 1.57; SGV1 codes are still read
FILE_FORMAT, FILE_VERSION, FILE_EXT = 'save-garage-vehicles', 1, '.sgvehicle.json'
MAX_CODE = 8000
MAX_FILE = 1024 * 1024
MAX_CARS = 40
TESTED = True
MAX_WORDS = 1024
MAX_ROWS = 256
MAX_QTY = 0xffff
MAX_NAME = 100
M32 = 0xffffffff
J = g.J
HEX8 = re.compile(r'[0-9a-fA-F]{8}')
B64 = re.compile(r'[A-Za-z0-9_-]*')
CTRL = re.compile(r'[\x00-\x1f\x7f<>]')
PLATE_ALPHABET = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
PLACEHOLDERS = ('BOB  RU\x00', 'BOB  RU ')
CAR_KEYS = {'model', 'preset', 'name', 'plate', 'words', 'rows'}
FILE_CAR_KEYS = CAR_KEYS | {'label', 'note'}
MARKER = 0x41c9fac3
NEVER_SLOTS = frozenset({g.S_PROPERTY, g.S_AMBIENT, g.S_GARAGE, *g.SPOT})
SHARED_SLOTS = frozenset({'rims', 'livery', 'aerials', 'aerial_mounts', 'towing'}) | frozenset(gm.SHARED)

WORD_INDEX = {w: i for i, w in enumerate(vd.WORDS)}
ITEM_INDEX = {w: i for i, w in enumerate(vd.ITEMS)}
SUFFIX_INDEX = {s: i for i, s in enumerate(vd.SUFFIXES)}
WORD_TIERS = ((0b0, 1, 8, 0), (0b10, 2, 12, 256), (0b110, 3, 15, 256 + 4096))
ITEM_BITS = 13
SUFFIX_BITS = 7
BASE_NONE, BASE_STOCK, BASE_DONOR, BASE_BUILD = 0, 1, 2, 3
assert len(vd.ITEMS) <= 1 << ITEM_BITS and len(vd.SUFFIXES) <= 1 << SUFFIX_BITS
assert len(vd.WORDS) <= 256 + 4096 + (1 << 15) and len(vn.NAMES) < 128


def _err(code, detail=None):
    e = fl.FeatureError(code)
    if detail:
        e.detail = detail
    return e


def _h(v):
    return '%08x' % (v & M32)


class _Writer:
    def __init__(self):
        self.v, self.n = 0, 0

    def put(self, x, k):
        self.v = (self.v << k) | (x & ((1 << k) - 1))
        self.n += k

    def gamma(self, n):
        x = n + 1
        L = x.bit_length()
        self.put(0, L - 1)
        self.put(x, L)

    def data(self):
        pad = -self.n % 8
        return (self.v << pad).to_bytes((self.n + pad) // 8, 'big')


class _Reader:
    def __init__(self, data):
        self.v, self.n, self.at = int.from_bytes(data, 'big'), 8 * len(data), 0

    def get(self, k):
        if self.at + k > self.n:
            raise ValueError('bytes missing')
        x = (self.v >> (self.n - self.at - k)) & ((1 << k) - 1)
        self.at += k
        return x

    def gamma(self):
        z = 0
        while self.get(1) == 0:
            z += 1
            if z > 24:
                raise ValueError('number too large')
        return ((1 << z) | self.get(z)) - 1

    def end(self):
        rest = self.n - self.at
        if rest >= 8 or self.get(rest) != 0:
            raise ValueError('bytes left over')


def _put_word(w, x):
    i = WORD_INDEX.get(x)
    if i is not None:
        for prefix, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                w.put(prefix, plen)
                w.put(i - base, bits)
                return
    w.put(0b111, 3)
    w.put(x, 32)


def _get_word(r):
    for prefix, plen, bits, base in WORD_TIERS:
        if r.get(1) == 0:
            i = base + r.get(bits)
            if i >= len(vd.WORDS):
                raise ValueError('word index')
            return vd.WORDS[i]
    return r.get(32)


def _word_bits(x):
    i = WORD_INDEX.get(x)
    if i is not None:
        for _, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                return plen + bits
    return 35


def _gamma_bits(n):
    return 2 * (n + 1).bit_length() - 1


def bases(mh):
    out = []
    d = gs.STOCK.get(mh)
    if d is not None:
        out.append((BASE_STOCK, 0, gm.words(d['parts_hex'])))
    d = gd.DONORS.get(mh)
    if d is not None:
        ws = g.record_words(bytes.fromhex(d['hex']))
        if ws:
            out.append((BASE_DONOR, 0, tuple(ws)))
    for table in (sd.RECIPES, gl.LOOKS):
        for (m, key), r in sorted(table.items()):
            if m == mh:
                out.append((BASE_BUILD, key, tuple(r['parts'])))
    out += [(k, key, ws) for m, k, key, ws in sc2.D.EXTRA_BASES if m == mh and all((k, key) != x[:2] for x in out)]
    return out


def _base(mh, kind, key):
    for k, kk, ws in bases(mh):
        if k == kind and (kind != BASE_BUILD or kk == key):
            return ws
    return None


def _fingerprint(ws):
    return zlib.crc32(b''.join(struct.pack('<I', w) for w in ws)) & 0xffff


def _diff(base, words):
    out = []
    copy = dele = 0
    ins = []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(a=base, b=words, autojunk=False).get_opcodes():
        if op == 'equal':
            if dele or ins:
                out.append((copy, dele, ins))
                copy, dele, ins = 0, 0, []
            copy += a1 - a0
        else:
            dele += a1 - a0
            ins = ins + list(words[b0:b1])
    out.append((copy, dele, ins))
    return out


def _diff_bits(ops):
    return sum(_gamma_bits(c) + _gamma_bits(d) + _gamma_bits(len(i)) + sum(_word_bits(x) for x in i) for c, d, i in ops)


def _hex8(v, what, code):
    if not isinstance(v, str) or not HEX8.fullmatch(v):
        raise _err(code, what)
    return int(v, 16)


def _plate_ok(p):
    return isinstance(p, str) and len(p) == 8 and (p in PLACEHOLDERS or all(c in PLATE_ALPHABET for c in p))


def check_car(car, code='share_bad_code'):
    if not isinstance(car, dict) or set(car) - CAR_KEYS or not CAR_KEYS <= set(car):
        raise _err(code, 'fields')
    model = _hex8(car['model'], 'model', code)
    preset = _hex8(car['preset'], 'preset', code)
    name = car['name']
    if not isinstance(name, list) or len(name) != 2:
        raise _err(code, 'name')
    n = [_hex8(x, 'name', code) for x in name]
    if any(x and x not in vn.BY_HASH for x in n):
        raise _err(code, 'name')
    if not _plate_ok(car['plate']):
        raise _err(code, 'plate')
    words, rows = car['words'], car['rows']
    if not isinstance(words, list) or not 1 <= len(words) <= MAX_WORDS:
        raise _err(code, 'words')
    ws = [_hex8(x, 'words', code) for x in words]
    if any(w in (0, M32) for w in ws) or len(set(ws)) != len(ws):
        raise _err(code, 'words')
    if not model:
        raise _err(code, 'model')
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise _err(code, 'rows')
    rs = []
    for r in rows:
        if not isinstance(r, list) or len(r) != 4 or not isinstance(r[2], bool) or type(r[3]) is not int:
            raise _err(code, 'rows')
        item, slot = _hex8(r[0], 'rows', code), _hex8(r[1], 'rows', code)
        if not item or not slot or slot in NEVER_SLOTS or not 1 <= r[3] <= MAX_QTY:
            raise _err(code, 'rows')
        rs.append([_h(item), _h(slot), r[2], r[3]])
    if len({r[1] for r in rs}) != len(rs):
        raise _err(code, 'rows')
    return {'model': _h(model), 'preset': _h(preset), 'name': [_h(x) for x in n], 'plate': car['plate'],
            'words': [_h(w) for w in ws], 'rows': rs}


def encode(car, use_base=True):
    """A car dict -> its code, SGV2."""
    return encode2(car, use_base)


def encode_v1(car, use_base=True):
    car = check_car(car)
    mh = int(car['model'], 16)
    m = g.MODELS.get(mh)
    if m is None:
        raise _err('share_unknown_model')
    w = _Writer()
    w.put(mh, 32)
    preset = int(car['preset'], 16)
    w.put(1 if preset else 0, 1)
    if preset:
        w.put(preset, 32)
    n1, n2 = (int(x, 16) for x in car['name'])
    w.put(1 if (n1 or n2) else 0, 1)
    if n1 or n2:
        w.put(vn.INDEX[n1] if n1 else 0, 7)
        w.put(vn.INDEX[n2] if n2 else 0, 7)
    plate = car['plate']
    if plate in PLACEHOLDERS:
        w.put(PLACEHOLDERS.index(plate), 2)
    else:
        w.put(2, 2)
        for c in plate:
            w.put(PLATE_ALPHABET.index(c), 6)
    words = [int(x, 16) for x in car['words']]
    best = (_gamma_bits(len(words) - 1) + sum(_word_bits(x) for x in words), None)
    if use_base:
        for kind, key, base in bases(mh):
            ops = _diff(base, words)
            bits = 2 + (32 if kind == BASE_BUILD else 0) + 16 + _diff_bits(ops)
            if bits < best[0]:
                best = (bits, (kind, key, base, ops))
    if best[1] is None:
        w.put(BASE_NONE, 2)
        w.gamma(len(words) - 1)
        for x in words:
            _put_word(w, x)
    else:
        kind, key, base, ops = best[1]
        w.put(kind, 2)
        if kind == BASE_BUILD:
            w.put(key, 32)
        w.put(_fingerprint(base), 16)
        for c, d, ins in ops:
            w.gamma(c)
            w.gamma(d)
            w.gamma(len(ins))
            for x in ins:
                _put_word(w, x)
    sfx = {J('slotid_vmod_%s_base_%s' % (m['name'], s)) & M32: i for s, i in SUFFIX_INDEX.items()} if m['name'] else {}
    w.gamma(len(car['rows']))
    for item, slot, eq, qty in car['rows']:
        item, slot = int(item, 16), int(slot, 16)
        if item in ITEM_INDEX:
            w.put(0, 1)
            w.put(ITEM_INDEX[item], ITEM_BITS)
        else:
            w.put(1, 1)
            w.put(item, 32)
        if slot in sfx:
            w.put(0, 1)
            w.put(sfx[slot], SUFFIX_BITS)
        elif slot == g.S_TRUNK:
            w.put(0b10, 2)
        elif slot == g.S_REGISTRATION:
            w.put(0b110, 3)
        else:
            w.put(0b111, 3)
            w.put(slot, 32)
        w.put(1 if eq else 0, 1)
        w.put(1 if qty != 1 else 0, 1)
        if qty != 1:
            w.gamma(qty - 2)
    body = w.data()
    crc = zlib.crc32(PREFIX.encode('ascii') + body) & M32
    return '%s-%s' % (PREFIX, base64.urlsafe_b64encode(body + struct.pack('>I', crc)).decode('ascii').rstrip('='))


def plain_length(car):
    n = 4 + 4 + 2 + 8 + 2 + 4 * len(car['words']) + 2 + 9 * len(car['rows']) + 4
    return len(PREFIX) + 1 + (4 * n + 2) // 3


# what a chat or a phone puts in a pasted code: zero-width characters, a dash made typographic, curly quotes
INVISIBLE = re.compile('[\u00ad\u200b-\u200f\u2060\ufeff]')
DASHES = re.compile('[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]')


def clean(text):
    if not isinstance(text, str):
        raise _err('share_empty')
    if len(text) > MAX_CODE * 4:
        raise _err('share_too_long')
    t = re.sub(r'\s+', '', DASHES.sub('-', INVISIBLE.sub('', text))).strip('`\'"<>\u201c\u201d\u2018\u2019')
    if not t:
        raise _err('share_empty')
    if len(t) > MAX_CODE:
        raise _err('share_too_long')
    return t


def decode(text):
    t = clean(text)
    if re.fullmatch(r'(?i)SG\d{1,3}-[LJ]-.*', t):
        raise _err('share_outfit_code')
    m = re.fullmatch(r'(?i)SGV(\d{1,3})-(.*)', t)
    if not m:
        raise _err('share_not_code')
    if int(m.group(1)) == VERSION2:
        return _decode2(m.group(2))[0]
    if int(m.group(1)) != VERSION:
        raise _err('share_version', m.group(1))
    data = m.group(2)
    if not B64.fullmatch(data) or len(data) % 4 == 1:
        raise _err('share_checksum')
    raw = base64.urlsafe_b64decode(data + '=' * (-len(data) % 4))
    if base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=') != data or len(raw) < 5:
        raise _err('share_checksum')
    body, (crc,) = raw[:-4], struct.unpack('>I', raw[-4:])
    if zlib.crc32(PREFIX.encode('ascii') + body) & M32 != crc:
        raise _err('share_checksum')
    try:
        r = _Reader(body)
        mh = r.get(32)
        preset = r.get(32) if r.get(1) else 0
        n1 = n2 = 0
        if r.get(1):
            i1, i2 = r.get(7), r.get(7)
            if i1 > len(vn.NAMES) or i2 > len(vn.NAMES) or not (i1 or i2):
                raise ValueError('name')
            n1 = vn.NAMES[i1 - 1][1] if i1 else 0
            n2 = vn.NAMES[i2 - 1][1] if i2 else 0
        pk = r.get(2)
        if pk == 3:
            raise ValueError('plate')
        plate = PLACEHOLDERS[pk] if pk < 2 else ''.join(PLATE_ALPHABET[_index(r.get(6), len(PLATE_ALPHABET))] for _ in range(8))
        kind = r.get(2)
        if kind == BASE_NONE:
            n = r.gamma() + 1
            if n > MAX_WORDS:
                raise ValueError('words')
            words = [_get_word(r) for _ in range(n)]
        else:
            key = r.get(32) if kind == BASE_BUILD else 0
            fp = r.get(16)
            m = g.MODELS.get(mh)
            if m is None:
                raise _err('share_unknown_model')
            base = _base(mh, kind, key)
            if base is None or _fingerprint(base) != fp:
                raise _err('share_base_changed')
            words, at = [], 0
            while True:
                c, d, k = r.gamma(), r.gamma(), r.gamma()
                if at + c + d > len(base) or len(words) + c + k > MAX_WORDS:
                    raise ValueError('words')
                words += base[at:at + c]
                at += c + d
                words += [_get_word(r) for _ in range(k)]
                if at == len(base):
                    break
        m = g.MODELS.get(mh)
        if m is None:
            raise _err('share_unknown_model')
        sfx = vd.SUFFIXES
        nrows = r.gamma()
        if nrows > MAX_ROWS:
            raise ValueError('rows')
        rows = []
        for _ in range(nrows):
            item = vd.ITEMS[_index(r.get(ITEM_BITS), len(vd.ITEMS))] if r.get(1) == 0 else r.get(32)
            if r.get(1) == 0:
                if not m['name']:
                    raise ValueError('slot')
                slot = J('slotid_vmod_%s_base_%s' % (m['name'], sfx[_index(r.get(SUFFIX_BITS), len(sfx))])) & M32
            elif r.get(1) == 0:
                slot = g.S_TRUNK
            elif r.get(1) == 0:
                slot = g.S_REGISTRATION
            else:
                slot = r.get(32)
            eq = bool(r.get(1))
            qty = r.gamma() + 2 if r.get(1) else 1
            rows.append([_h(item), _h(slot), eq, qty])
        r.end()
    except ValueError as e:
        raise _err('share_bad_code', str(e)) from e
    car = {'model': _h(mh), 'preset': _h(preset), 'name': [_h(n1), _h(n2)], 'plate': plate,
           'words': [_h(w) for w in words], 'rows': rows}
    return check_car(car)


def _index(i, n):
    if i >= n:
        raise ValueError('index')
    return i


# ---------------------------------------------------------------- the SGV2 code (1.57.0, sharecode2.py)
# After the checksum (sharecode2.to_base62), as bits:
#   gamma(set - 1)                       the table set (sharecode2.py TABLE SETS)
#   ref MODELS                           the model
#   1 bit (+ ref PRESETS)                the preset, or none
#   1 bit (+7+7), 2 bits (+48)           the name and the plate, as SGV1
#   2 bits and the words                 as SGV1 (a build's key as ref PRESETS), a word against WORDS2: SGV1's frozen
#                                        words, then the set's sharecode2 words, in SGV1's tiers
#   gamma(rows), then each row: its slot (SGV1's codes, the suffix against SUFFIXES2), its item, equipped, quantity (SGV1)
#   (1 bit)                              1.58.0, only for a car on its police spec: a 1 (LIVERIES AND THE POLICE SPEC)
#   An item: where the car has part words whose mod-shop item goes at this slot (ROWITEMS, "cands"), 0 and its place
#   among them (1 bit and no more for most rows); else where it is the item of one of the car's part words (any slot,
#   "own"), 10 and its place among those; else 11 and ref ITEMS2 (SGV1's frozen items, then the set's). A choice that
#   can't be taken isn't written (no cands: no first bit; no own: no second).
_V2 = {}


def _v2(t):
    """The SGV2 tables of set t: (word index, words, item index, items, suffixes, {word: [(item, suffix)]})."""
    if t not in _V2:
        words = vd.WORDS + sc2.table('words', t)
        items = vd.ITEMS + sc2.table('items', t)
        rows = {}
        for w, it, s in sc2.table('rowitems', t):
            rows.setdefault(w, []).append((it, s))
        _V2[t] = ({w: i for i, w in enumerate(words)}, words, {x: i for i, x in enumerate(items)}, items,
                  vd.SUFFIXES + sc2.table('suffixes', t), rows)
    return _V2[t]


def _put_word2(w, x, T):
    i = T[0].get(x)
    if i is not None:
        for prefix, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                w.put(prefix, plen)
                w.put(i - base, bits)
                return
    w.put(0b111, 3)
    w.put(x, 32)


def _word2_bits(x, T):
    i = T[0].get(x)
    if i is not None:
        for _, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                return plen + bits
    return 35


def _get_word2(r, T):
    for prefix, plen, bits, base in WORD_TIERS:
        if r.get(1) == 0:
            i = base + r.get(bits)
            if i >= len(T[1]):
                raise ValueError('word index')
            return T[1][i]
    return r.get(32)


def _uniq(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def _row_choices(words, slot, mname, T):
    """(cands, own): the items the car's part words put at this slot, and the items of any of its part words."""
    own, cands = [], []
    for wd in words:
        for it, s in T[5].get(wd, ()):
            own.append(it)
            if mname and J('slotid_vmod_%s_base_%s' % (mname, s)) & M32 == slot:
                cands.append(it)
    return _uniq(cands), _uniq(own)


def _width(n):
    return max(n - 1, 0).bit_length()


def _put_item2(w, item, cands, own, t, T):
    if cands:
        if item in cands:
            w.put(0, 1)
            w.put(cands.index(item), _width(len(cands)))
            return
        w.put(1, 1)
    if own:
        if item in own:
            w.put(0, 1)
            w.put(own.index(item), _width(len(own)))
            return
        w.put(1, 1)
    n = len(T[3])
    k = n.bit_length()
    i = T[2].get(item)
    if i is None:
        w.put(n, k)
        w.put(item, 32)
    else:
        w.put(i, k)


def _get_item2(r, cands, own, T):
    if cands and r.get(1) == 0:
        return cands[_index(r.get(_width(len(cands))), len(cands))]
    if own and r.get(1) == 0:
        return own[_index(r.get(_width(len(own))), len(own))]
    n = len(T[3])
    i = r.get(n.bit_length())
    if i == n:
        return r.get(32)
    return T[3][_index(i, n)]


def _bits2(car, t, use_base):
    T = _v2(t)
    mh = int(car['model'], 16)
    m = g.MODELS[mh]
    w = sc2.Writer()
    sc2.put_set(w, t)
    sc2.put_ref(w, 'models', t, mh)
    preset = int(car['preset'], 16)
    w.put(1 if preset else 0, 1)
    if preset:
        sc2.put_ref(w, 'presets', t, preset)
    n1, n2 = (int(x, 16) for x in car['name'])
    w.put(1 if (n1 or n2) else 0, 1)
    if n1 or n2:
        w.put(vn.INDEX[n1] if n1 else 0, 7)
        w.put(vn.INDEX[n2] if n2 else 0, 7)
    plate = car['plate']
    if plate in PLACEHOLDERS:
        w.put(PLACEHOLDERS.index(plate), 2)
    else:
        w.put(2, 2)
        for c in plate:
            w.put(PLATE_ALPHABET.index(c), 6)
    words = [int(x, 16) for x in car['words']]
    best = (_gamma_bits(len(words) - 1) + sum(_word2_bits(x, T) for x in words), None)
    if use_base:
        for kind, key, base in bases(mh):
            ops = _diff(base, words)
            bits = 2 + (sc2.ref_bits('presets', t, key) if kind == BASE_BUILD else 0) + 16 + \
                sum(_gamma_bits(c) + _gamma_bits(d) + _gamma_bits(len(i)) + sum(_word2_bits(x, T) for x in i) for c, d, i in ops)
            if bits < best[0]:
                best = (bits, (kind, key, base, ops))
    if best[1] is None:
        w.put(BASE_NONE, 2)
        w.gamma(len(words) - 1)
        for x in words:
            _put_word2(w, x, T)
    else:
        kind, key, base, ops = best[1]
        w.put(kind, 2)
        if kind == BASE_BUILD:
            sc2.put_ref(w, 'presets', t, key)
        w.put(_fingerprint(base), 16)
        for c, d, ins in ops:
            w.gamma(c)
            w.gamma(d)
            w.gamma(len(ins))
            for x in ins:
                _put_word2(w, x, T)
    sfx = {J('slotid_vmod_%s_base_%s' % (m['name'], s)) & M32: i for i, s in enumerate(T[4])} if m['name'] else {}
    sw = _width(len(T[4]))
    w.gamma(len(car['rows']))
    for item, slot, eq, qty in car['rows']:
        item, slot = int(item, 16), int(slot, 16)
        if slot in sfx:
            w.put(0, 1)
            w.put(sfx[slot], sw)
        elif slot == g.S_TRUNK:
            w.put(0b10, 2)
        elif slot == g.S_REGISTRATION:
            w.put(0b110, 3)
        else:
            w.put(0b111, 3)
            w.put(slot, 32)
        cands, own = _row_choices(words, slot, m['name'], T)
        _put_item2(w, item, cands, own, t, T)
        w.put(1 if eq else 0, 1)
        w.put(1 if qty != 1 else 0, 1)
        if qty != 1:
            w.gamma(qty - 2)
    return w.bits()


def encode2(car, use_base=True):
    """A car dict -> its SGV2 code, with the table set that gives the shortest code (ties: the oldest)."""
    car = check_car(car)
    if int(car['model'], 16) not in g.MODELS:
        raise _err('share_unknown_model')
    best = None
    for t in range(1, sc2.SETS + 1):
        v, n = _bits2(car, t, use_base)
        if best is None or n < best[1]:
            best = (v, n)
    return '%s-%s' % (PREFIX2, sc2.to_base62(PREFIX2, *best))


def _decode2(data):
    """The base62 data of an SGV2 code -> (car dict, how its words are written: BASE_NONE...)."""
    v, n = sc2.from_base62(PREFIX2, data)
    try:
        r = sc2.Reader(v, n)
        t = sc2.get_set(r)
        T = _v2(t)
        mh = sc2.get_ref(r, 'models', t)
        preset = sc2.get_ref(r, 'presets', t) if r.get(1) else 0
        n1 = n2 = 0
        if r.get(1):
            i1, i2 = r.get(7), r.get(7)
            if i1 > len(vn.NAMES) or i2 > len(vn.NAMES) or not (i1 or i2):
                raise ValueError('name')
            n1 = vn.NAMES[i1 - 1][1] if i1 else 0
            n2 = vn.NAMES[i2 - 1][1] if i2 else 0
        pk = r.get(2)
        if pk == 3:
            raise ValueError('plate')
        plate = PLACEHOLDERS[pk] if pk < 2 else ''.join(PLATE_ALPHABET[_index(r.get(6), len(PLATE_ALPHABET))] for _ in range(8))
        m = g.MODELS.get(mh)
        if m is None:
            raise _err('share_unknown_model')
        kind = r.get(2)
        if kind == BASE_NONE:
            nw = r.gamma() + 1
            if nw > MAX_WORDS:
                raise ValueError('words')
            words = [_get_word2(r, T) for _ in range(nw)]
        else:
            key = sc2.get_ref(r, 'presets', t) if kind == BASE_BUILD else 0
            fp = r.get(16)
            base = _base(mh, kind, key)
            if base is None or _fingerprint(base) != fp:
                raise _err('share_base_changed')
            words, at = [], 0
            while True:
                c, d, k = r.gamma(), r.gamma(), r.gamma()
                if at + c + d > len(base) or len(words) + c + k > MAX_WORDS:
                    raise ValueError('words')
                words += base[at:at + c]
                at += c + d
                words += [_get_word2(r, T) for _ in range(k)]
                if at == len(base):
                    break
        sw = _width(len(T[4]))
        nrows = r.gamma()
        if nrows > MAX_ROWS:
            raise ValueError('rows')
        rows = []
        for _ in range(nrows):
            if r.get(1) == 0:
                if not m['name']:
                    raise ValueError('slot')
                slot = J('slotid_vmod_%s_base_%s' % (m['name'], T[4][_index(r.get(sw), len(T[4]))])) & M32
            elif r.get(1) == 0:
                slot = g.S_TRUNK
            elif r.get(1) == 0:
                slot = g.S_REGISTRATION
            else:
                slot = r.get(32)
            cands, own = _row_choices(words, slot, m['name'], T)
            item = _get_item2(r, cands, own, T)
            eq = bool(r.get(1))
            qty = r.gamma() + 2 if r.get(1) else 1
            rows.append([_h(item), _h(slot), eq, qty])
        # A car on its model's police spec ends in one more 1 bit. It goes in on the base spec here, with the same parts.
        if r.left() and (r.get(1) != 1 or r.left()):
            raise ValueError('bits left over')
    except ValueError as e:
        raise _err('share_bad_code', str(e)) from e
    car = {'model': _h(mh), 'preset': _h(preset), 'name': [_h(n1), _h(n2)], 'plate': plate,
           'words': [_h(w) for w in words], 'rows': rows}
    return check_car(car), kind


def build_file(cars):
    out = []
    for c in cars:
        x = check_car({k: c[k] for k in CAR_KEYS if k in c}, 'share_bad_file')
        for k in ('label', 'note'):
            if c.get(k):
                x[k] = c[k]
        out.append(x)
    text = json.dumps({'format': FILE_FORMAT, 'version': FILE_VERSION, 'vehicles': out}, indent=1, ensure_ascii=False)
    parse_file(text)
    return text


def parse_file(text):
    if isinstance(text, (bytes, bytearray)):
        if len(text) > MAX_FILE:
            raise _err('share_too_big')
        try:
            text = bytes(text).decode('utf-8-sig')
        except UnicodeDecodeError as e:
            raise _err('share_bad_file', 'not UTF-8') from e
    if not isinstance(text, str):
        raise _err('share_bad_file')
    if len(text.encode('utf-8')) > MAX_FILE:
        raise _err('share_too_big')
    text = text.lstrip('﻿')
    try:
        obj = json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except (ValueError, RecursionError) as e:
        raise _err('share_bad_file', 'not JSON') from e
    if not isinstance(obj, dict) or obj.get('format') != FILE_FORMAT:
        raise _err('share_bad_file', 'format')
    if obj.get('version') != FILE_VERSION:
        raise _err('share_version', str(obj.get('version')))
    if set(obj) - {'format', 'version', 'vehicles'}:
        raise _err('share_bad_file', 'fields')
    cars = obj.get('vehicles')
    if not isinstance(cars, list) or not cars:
        raise _err('share_bad_file', 'vehicles')
    if len(cars) > MAX_CARS:
        raise _err('share_too_big')
    out = []
    for i, c in enumerate(cars):
        where = 'vehicle %d' % (i + 1)
        if not isinstance(c, dict) or set(c) - FILE_CAR_KEYS:
            raise _err('share_bad_file', where + ': fields')
        try:
            x = check_car({k: c[k] for k in CAR_KEYS if k in c}, 'share_bad_file')
        except fl.FeatureError as e:
            raise _err('share_bad_file', '%s: %s' % (where, getattr(e, 'detail', '') or 'fields')) from e
        for k in ('label', 'note'):
            v = c.get(k)
            if v is None:
                continue
            if not isinstance(v, str) or len(v) > MAX_NAME or CTRL.search(v):
                raise _err('share_bad_file', '%s: %s' % (where, k))
            x[k] = v
        out.append(x)
    return out


def read(body):
    if not isinstance(body, dict):
        raise _err('share_empty')
    if isinstance(body.get('code'), str):
        return [decode(body['code'])]
    if isinstance(body.get('file'), str):
        return parse_file(body['file'])
    raise _err('share_empty')


def export(b, key, parking=False):
    k = g._hexid(key, 'bad_request')
    if not k:
        raise _err('bad_request')
    s = fl.Save(b)
    v = g._view(s.text(g.SEC_INV))
    try:
        recs = fl.payload(s.text(g.SEC_VEH), g.SEC_VEH)[g.K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except (KeyError, ValueError, TypeError, g.money.SaveError):
        raise _err('garage_layout')
    rows = [r for r in v['vehicles'] if (r['cols'][g.V_KEY] & M32) == k]
    if not rows:
        raise _err('stale_item')
    if len(rows) > 1:
        raise _err('record_shared')
    row = rows[0]
    main_garage = {(x['pid'], x['ambient']) for x in g._garages(v)}
    where, spot = g._locate_vehicle(v, row, main_garage)
    if (where != 'garage' or spot is None) and not g.ANY_CAR:
        raise _err('share_not_parked', where)
    if spot is not None and spot[1] and not parking and not g.ANY_CAR:
        raise _err('read_only', 'parking')
    try:
        tracked = g._tracked_serials(json.loads(s.text(g.SEC_TRACK)))
    except g.money.SaveError:
        tracked = set()
    except (ValueError, TypeError):
        raise _err('read_only')
    if (row['cols'][g.V_SERIAL] & M32) in tracked and not g.ANY_CAR:
        raise _err('vehicle_active')
    hits = [rec for rec in recs if isinstance(rec, dict) and isinstance(rec.get(g.K_REC_ID), int) and rec[g.K_REC_ID] & M32 == k]
    if len(hits) > 1:
        raise _err('record_shared')
    raw = g._record_raw(hits[0]) if hits else None
    if raw is None:
        raise _err('share_no_record')
    mh = g._record_model(raw)
    m = g.MODELS.get(mh)
    if m is None or m['item'] != row['item']:
        raise _err('read_only', 'model')
    if mh in g.HELD_BACK:
        raise _err('model_held_back')
    if mh in g.EDITIONS and not g.ANY_CAR:
        raise _err('share_edition_car')
    words, plate = g.record_words(raw), g.record_plate(raw)
    if words is None or plate is None:
        raise _err('share_unsupported', 'record')
    p8 = plate[2].decode('latin-1')
    if p8 not in PLACEHOLDERS:
        p8 = p8.rstrip('\x00').ljust(8)
        if not _plate_ok(p8):
            raise _err('share_unsupported', 'plate')
    held = p8 not in PLACEHOLDERS
    dropped = {'trackerWords': 0, 'marker': 0, 'plateWords': 0, 'trackerRows': 0, 'cargoRows': 0}
    keep = []
    for w in words:
        if w in g.TRACKER_WORDS:
            dropped['trackerWords'] += 1
        elif w == MARKER:
            dropped['marker'] += 1
        elif held and w in g.gpl.PLATE_TEXT_WORDS:
            dropped['plateWords'] += 1
        else:
            keep.append(w)
    tslot = J('slotid_vmod_%s_base_tracker' % m['name']) & M32 if m['name'] else None
    out_rows = []
    for c in sorted(v['kids'].get(row['guid'], ()), key=lambda x: x['guid']):
        if c['list'] != 1:
            raise _err('read_only' if c['list'] == 2 else 'share_unsupported', 'rows')
        below = g._subtree(v, c['guid'])[1:]
        if c['item'] in g.TRACKER_ITEMS or c['slot'] == tslot:
            dropped['trackerRows'] += 1
            if below:
                raise _err('share_unsupported', 'rows')
            continue
        if below:
            if c['slot'] != g.S_TRUNK:
                raise _err('share_unsupported', 'rows')
            dropped['cargoRows'] += len(below)
        out_rows.append([_h(c['item']), _h(c['slot']), bool(c['eq']), int(c['qty'])])
    cols = row['cols']
    car = {'model': _h(mh), 'preset': _h(cols[g.V_PRESET]), 'name': [_h(cols[g.V_B3]), _h(cols[g.V_A5])],
           'plate': p8, 'words': [_h(w) for w in keep], 'rows': out_rows}
    if any(x != '00000000' and int(x, 16) not in vn.BY_HASH for x in car['name']):
        car['name'] = ['00000000', '00000000']
    car = check_car(car, 'share_unsupported')
    if g.ANY_CAR:
        catalogue_check(car)
    code = encode(car)
    plain = encode(car, use_base=False)
    return {'car': car, 'code': code, 'key': _h(k), 'model': _h(mh), 'label': g.model_label(mh),
            'plate': g.plate_text(plate[2]), 'appName': vn.text(cols[g.V_B3], cols[g.V_A5]), 'length': len(code),
            'tablesLength': len(plain), 'plainLength': plain_length(car), 'base': _code_base(code), 'dropped': dropped,
            'spot': g._spot_id(*spot) if spot is not None else None}


def _code_base(code):
    if code.startswith(PREFIX2 + '-'):
        return {BASE_NONE: None, BASE_STOCK: 'stock', BASE_DONOR: 'donor', BASE_BUILD: 'build'}[_decode2(code.split('-', 1)[1])[1]]
    raw = base64.urlsafe_b64decode(code.split('-', 1)[1] + '=' * (-len(code.split('-', 1)[1]) % 4))
    r = _Reader(raw[:-4])
    r.get(32)
    if r.get(1):
        r.get(32)
    if r.get(1):
        r.get(14)
    if r.get(2) == 2:
        r.get(48)
    return {BASE_NONE: None, BASE_STOCK: 'stock', BASE_DONOR: 'donor', BASE_BUILD: 'build'}[r.get(2)]


_BODY_OWNERS = None


def _body_owners():
    return _body_index()[0]


def _body_index():
    """({word: {model}}, {word: {slot}}) of the parts of every model's own body slots."""
    global _BODY_OWNERS
    if _BODY_OWNERS is None:
        own, where = {}, {}
        for mh, slots in gm.MODS.items():
            for slot, (opts, stock, _) in slots.items():
                if slot in SHARED_SLOTS:
                    continue
                for w in gm.words(opts) + gm.words(stock):
                    own.setdefault(w, set()).add(mh)
                    where.setdefault(w, set()).add(slot)
        _BODY_OWNERS = (own, where)
    return _BODY_OWNERS


def left_out(car):
    """The body parts of other models a shared car carries in slots its own model does not have: they are not written
    (as Save Garage since 1.60). One in a slot the model has goes in as shared."""
    mh = int(car['model'], 16)
    owners, where = _body_index()
    mine, own, out = gm.MODS.get(mh) or {}, None, []
    for x in car['words']:
        w = int(x, 16)
        if w not in owners or mh in owners[w]:
            continue
        own = own if own is not None else _own_words(mh)
        if w not in own and not any(sl in mine for sl in where[w]):
            out.append(w)
    return out


def _own_words(mh):
    ws = set()
    for slot in gm.slots(mh).values():
        ws.update(slot['options'])
        ws.update(slot['stock'])
    for _, _, b in bases(mh):
        ws.update(b)
    return ws


def _vmod_owner():
    import invrepair
    return invrepair._vmod_slots()


TRUNK_ITEMS = frozenset(J('vehicle_trunk_storage_%d' % n) & M32 for n in range(1, 17))
_FOREIGN = None


def _foreign():
    global _FOREIGN
    if _FOREIGN is None:
        import garagepolice as gp
        import itemcatalog as ic
        items = {int(x['id'], 16) for x in ic.ITEMS} | {x['item'] & M32 for x in g.MODELS.values()} | \
            {x & M32 for x in gp.POLICE_ITEMS}
        slots = {int(x['s'], 16) for x in ic.ITEMS if x.get('s')}
        _FOREIGN = (frozenset(items), frozenset(slots))
    return _FOREIGN


def _rows_check(rows):
    items, slots = _foreign()
    for it, sl, eq, qty in rows:
        if qty != 1 or it in items or sl in slots \
                or (sl == g.S_TRUNK and (it not in TRUNK_ITEMS or eq)) \
                or (sl == g.S_REGISTRATION and (it != g.REGISTRATION_ITEM or not eq)) \
                or (it in TRUNK_ITEMS and sl != g.S_TRUNK) or (it == g.REGISTRATION_ITEM and sl != g.S_REGISTRATION):
            raise _err('share_foreign_row', '%s at %s' % (_h(it), _h(sl)))


def has_edition(v, edition):
    for mh, e in g.EDITIONS.items():
        if e['edition'] != edition:
            continue
        if e['garage'] in v['owned'] or any(r['item'] == g.MODELS[mh]['item'] for r in v['vehicles']):
            return True
    return False


def catalogue_check(car):
    mh = int(car['model'], 16)
    m = g.MODELS.get(mh)
    if m is None:
        raise _err('share_unknown_model')
    if mh in g.HELD_BACK:
        raise _err('model_held_back', g.HELD_BACK[mh])
    if mh in g.EDITIONS and not g.ANY_CAR:
        raise _err('share_edition_car')
    words = [int(x, 16) for x in car['words']]
    bad = [w for w in words if w in g.TRACKER_WORDS or w == MARKER]
    tslot = J('slotid_vmod_%s_base_tracker' % m['name']) & M32 if m['name'] else None
    rows = [(int(a, 16), int(b, 16), eq, q) for a, b, eq, q in car['rows']]
    if bad or any(it in g.TRACKER_ITEMS or sl == tslot for it, sl, _, _ in rows):
        raise _err('share_tracker')
    skipped = left_out(car)
    vmod = _vmod_owner()
    for it, sl, _, _ in rows:
        if sl in vmod and vmod[sl] != m['item']:
            raise _err('share_wrong_part', _h(sl))
    _rows_check(rows)
    preset = int(car['preset'], 16)
    so = sd.RECIPES.get((mh, preset)) or gl.LOOKS.get((mh, preset))
    return {'model': car['model'], 'label': g.model_label(mh), 'class': m['class'], 'tag': m['tag'],
            'variant': so['name'] if so else None, 'edition': m['edition'] or None, 'leftOut': len(skipped)}


def summary(car):
    mh = int(car['model'], 16)
    m = g.MODELS.get(mh) or {}
    words = [int(x, 16) for x in car['words']]
    slots = g._slot_words(mh, words) if m else {}
    parts = [gm.LABELS.get(s, s) for s, ws in slots.items() if ws]
    kids = [{'slot': int(sl, 16)} for _, sl, _, _ in car['rows']]
    installed = g._installed_parts(m.get('name'), kids)
    ups = [u['label'] for k, u in g.UPGRADES.items() if u['word'] in words]
    trunk = next((n for n, it in g.TRUNK_ITEM.items() if any(int(r[0], 16) == it for r in car['rows'])), None)
    plate = car['plate']
    return {'plate': None if plate in PLACEHOLDERS else plate.rstrip(' ') or None,
            'plateLayout': plate, 'placeholder': plate in PLACEHOLDERS,
            'appName': vn.text(int(car['name'][0], 16), int(car['name'][1], 16)), 'name': car['name'],
            'words': len(words), 'rows': len(car['rows']), 'parts': parts,
            'installed': [x for x in installed if x not in parts], 'upgrades': ups, 'trunk': trunk}


def preview(b, car, target=None, plate=None, name=None):
    if isinstance(car, dict) and set(car) - FILE_CAR_KEYS:
        raise _err('share_bad_code', 'fields')
    sent = {k: car[k] for k in ('label', 'note') if isinstance(car, dict) and car.get(k)}
    car = check_car({k: car[k] for k in CAR_KEYS if k in car} if isinstance(car, dict) else car)
    out = {'car': car, 'summary': summary(car), 'check': None, 'refused': None, 'detail': None, 'trial': None,
           'sent': sent, 'code': encode(car) if int(car['model'], 16) in g.MODELS else None,
           'experimental': True, 'tested': TESTED}
    try:
        out['check'] = catalogue_check(car)
        mh = int(car['model'], 16)
        m = g.MODELS[mh]
        if m['tag'] == 'edition':
            s = fl.Save(b)
            v = g._view(s.text(g.SEC_INV))
            if not has_edition(v, m['edition']):
                raise _err('share_edition_missing', m['edition'])
    except fl.FeatureError as e:
        out['refused'], out['detail'] = str(e), getattr(e, 'detail', None)
        return out
    if target is not None:
        entry = dict(target, car=car)
        if plate is not None:
            entry['plate'] = plate
        if name is not None:
            entry['name'] = name
        try:
            _, log = g.apply(b, {'shared': [entry], 'experimental': True})
            out['trial'] = {'log': log}
        except fl.FeatureError as e:
            out['trial'] = {'refused': str(e), 'detail': getattr(e, 'detail', None)}
    return out


def prepare(entry):
    if not isinstance(entry, dict) or set(entry) - {'code', 'car', 'spot', 'replace', 'plate', 'name'} \
            or ('code' in entry) == ('car' in entry) or ('spot' in entry and 'replace' in entry):
        raise _err('bad_request')
    car = decode(entry['code']) if 'code' in entry else check_car(entry['car'])
    if entry.get('name') is not None:
        car = check_car(dict(car, name=entry['name']))
    catalogue_check(car)
    mh = int(car['model'], 16)
    m = g.MODELS[mh]
    skip = set(left_out(car))
    words = tuple(w for w in (int(x, 16) for x in car['words']) if w not in skip)
    if entry.get('plate') is not None:
        p8 = g.plate_bytes(entry['plate'])
        keep = False
    else:
        p8 = car['plate'].encode('latin-1')
        keep = car['plate'] in PLACEHOLDERS
    if not keep and set(words) & g.gpl.PLATE_TEXT_WORDS:
        words = tuple(w for w in words if w not in g.gpl.PLATE_TEXT_WORDS)
    build = {'kind': 'stock', 'model': mh, 'spec': J(m['name'] + '_base_spec') & M32 if m['name'] else 0,
             'config': 0, 'preset': int(car['preset'], 16), 'parts': words, 'source': 'shared',
             'words': len(words), 'bytes': 42 + 4 * len(words) + 12 + 8 + 12, 'upgrades': [],
             'note': 'shared car', 'keep_plate_words': keep}
    if not build['spec']:
        raise _err('share_unknown_model')
    if 'replace' in entry:
        target = ('replace', entry['replace'])
    elif entry.get('spot') is not None:
        if not isinstance(entry['spot'], str):
            raise _err('bad_spot')
        target = ('spot', entry['spot'])
    else:
        target = ('auto', None)
    return {'car': car, 'model': mh, 'build': build, 'plate': p8, 'keep_plate_words': keep,
            'rows': [(int(a, 16), int(s, 16), eq, q) for a, s, eq, q in car['rows']],
            'n1': int(car['name'][0], 16), 'n2': int(car['name'][1], 16), 'target': target}
