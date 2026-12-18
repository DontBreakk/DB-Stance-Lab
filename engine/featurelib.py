# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import money
import savedit

M32 = 0xffffffff
joaat = money.joaat
CODE = '$0x7a47cb05'
STATS = 0x0635cbd9
INVENTORY = 0xd3f59a5e
STORY = 'story000'


class FeatureError(savedit.SaveError):

    def __init__(self, code='', detail=None):
        super().__init__(code)
        if detail is not None:
            self.detail = detail


def key(name):
    return '$0x%08x' % (joaat(name) if isinstance(name, str) else name & M32)


def h(x):
    if isinstance(x, str):
        if x.startswith('0x'):
            return int(x, 16) & M32
        return joaat(x)
    return x & M32


def hexid(x):
    return '%08x' % (x & M32)


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def pct32(count, total):
    if not total:
        return 0.0
    return f32(f32(min(count, total) / total) * 100.0)


class Save:

    def __init__(self, b):
        self.orig = b
        self.ents, self.secs, self.gaps, self.head, self.tail = money._load(b)

    def index(self, sec_hash):
        return money._sec(self.ents, sec_hash)

    def text(self, sec_hash):
        return self.secs[self.index(sec_hash)]

    def set_text(self, sec_hash, txt):
        self.secs[self.index(sec_hash)] = txt

    def build(self):
        return money._rebuild(self.head, [list(e) for e in self.ents], list(self.secs), self.gaps, self.tail, len(self.orig))


def payload(sec_txt, sec_hash):
    return json.loads(sec_txt)[CODE][key(sec_hash)]


_Q, _BS = 0x22, 0x5c
_OPEN, _CLOSE = b'{[', b'}]'
_STRUCTURAL = re.compile(rb'"[^"\\]*(?:\\.[^"\\]*)*"|"|[{}\[\]]', re.S)


def _string_end(t, i):
    start = i + 1
    j = start
    while True:
        j = t.find(b'"', j)
        if j < 0:
            raise IndexError('unterminated string')
        k = j
        while k > start and t[k - 1] == _BS:
            k -= 1
        if (j - k) % 2 == 0:
            return j + 1
        j += 1


def value_end(t, i):
    c = t[i]
    if c == _Q:
        return _string_end(t, i)
    if c in _OPEN:
        depth = 0
        search = _STRUCTURAL.search
        while True:
            m = search(t, i)
            if m is None:
                raise IndexError('unterminated value')
            i = m.start()
            c = t[i]
            if c == _Q:
                if m.end() - i < 2:
                    raise IndexError('unterminated string')
                i = m.end()
                continue
            if c in _OPEN:
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
    j = i
    while t[j] not in b',}]':
        j += 1
    if j == i:
        raise FeatureError('layout_changed')
    return j


def members(t, i):
    if t[i] != ord('{'):
        raise FeatureError('layout_changed')
    out = []
    i += 1
    if t[i] == ord('}'):
        return out
    while True:
        if t[i] != _Q:
            raise FeatureError('layout_changed')
        ke = _string_end(t, i)
        if t[ke] != ord(':'):
            raise FeatureError('layout_changed')
        vs = ke + 1
        ve = value_end(t, vs)
        out.append((t[i + 1:ke - 1].decode(), vs, ve))
        if t[ve] == ord(','):
            i = ve + 1
        elif t[ve] == ord('}'):
            return out
        else:
            raise FeatureError('layout_changed')


def elements(t, i):
    if t[i] != ord('['):
        raise FeatureError('layout_changed')
    out = []
    i += 1
    if t[i] == ord(']'):
        return out
    while True:
        ve = value_end(t, i)
        out.append((i, ve))
        if t[ve] == ord(','):
            i = ve + 1
        elif t[ve] == ord(']'):
            return out
        else:
            raise FeatureError('layout_changed')


def member(t, i, k):
    for kk, vs, ve in members(t, i):
        if kk == k:
            return vs, ve
    raise FeatureError('layout_changed')


def walk(t, *keys):
    s, e = 0, len(t)
    for k in keys:
        s, e = member(t, s, k)
    return s, e


def splice(t, s, e, new):
    return t[:s] + new + t[e:]


def typed_values(t, obj_start):
    for k, vs, ve in members(t, obj_start):
        if k == '$data':
            if t[vs] != ord('['):
                raise FeatureError('layout_changed')
            inner = t[vs + 1:ve - 1]
            return (vs + 1, ve - 1), (inner.split(b',') if inner else [])
    return None, []


def typed_append(t, obj_start, tokens):
    if not tokens:
        return t
    span, cur = typed_values(t, obj_start)
    if span is None:
        end = value_end(t, obj_start)
        return t[:end - 1] + b',"$data":[' + b','.join(tokens) + b']' + t[end - 1:]
    s, e = span
    return t[:e] + (b',' if cur else b'') + b','.join(tokens) + t[e:]


def typed_set(t, obj_start, idx, old, new):
    span, cur = typed_values(t, obj_start)
    if span is None or not 0 <= idx < len(cur) or cur[idx] != old:
        raise FeatureError('verify_failed')
    cur[idx] = new
    return t[:span[0]] + b','.join(cur) + t[span[1]:]


class Stats:

    def __init__(self, sec_txt):
        self.txt = sec_txt
        self.groups, self.tables = savedit.stat_rows(sec_txt)
        A, Q, O = self.tables['base'], self.tables['qual'], self.tables['owner']
        self.where = {}
        for g, G in self.groups.items():
            for r in range(len(G['value'])):
                self.where[(A[G['base'][r]], Q[G['qual'][r]], O[G['owner'][r]])] = (g, r)
        self.changes = {}

    def row(self, base, qual=0, owner=STORY):
        loc = self.where.get((h(base), h(qual) if qual else 0, h(owner)))
        if not loc:
            return None
        g, r = loc
        G = self.groups[g]
        return {'group': g, 'row': r, 'base': G['base'][r], 'qual': G['qual'][r], 'owner': G['owner'][r], 'type': G['type'],
                'value': self.changes[(g, r)]['newValue'] if (g, r) in self.changes else G['value'][r]}

    def value(self, base, qual=0, owner=STORY, default=None):
        r = self.row(base, qual, owner)
        return default if r is None else r['value']

    def set(self, base, qual, new, label, owner=STORY):
        loc = self.where.get((h(base), h(qual) if qual else 0, h(owner)))
        if not loc:
            return False
        g, r = loc
        G = self.groups[g]
        old = G['value'][r]
        if G['type'] == 'float':
            new = f32(new)
        if savedit._same(G['type'], old, new):
            self.changes.pop((g, r), None)
            return True
        self.changes[(g, r)] = {'group': g, 'row': r, 'base': G['base'][r], 'qual': G['qual'][r], 'owner': G['owner'][r],
                                'value': old, 'newValue': new, 'label': label}
        return True

    def apply(self):
        if not self.changes:
            return self.txt, []
        return savedit._apply_stats(self.txt, list(self.changes.values()))
