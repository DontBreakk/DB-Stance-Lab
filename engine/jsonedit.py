# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import re

_WS = re.compile(rb'[ \t\r\n]*')
_STR = re.compile(rb'"(?:[^"\\]|\\.)*"')
_NUM = re.compile(rb'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')
_LIT = re.compile(rb'true|false|null')


class PathError(Exception):
    pass


def _ws(txt, i):
    return _WS.match(txt, i).end()


def skip(txt, i):
    i = _ws(txt, i)
    c = txt[i:i + 1]
    if c == b'"':
        return _STR.match(txt, i).end()
    if c in (b'{', b'['):
        close = b'}' if c == b'{' else b']'
        i = _ws(txt, i + 1)
        if txt[i:i + 1] == close:
            return i + 1
        while True:
            if c == b'{':
                i = _STR.match(txt, _ws(txt, i)).end()
                i = _ws(txt, i)
                if txt[i:i + 1] != b':':
                    raise PathError('bad_json')
                i += 1
            i = _ws(txt, skip(txt, i))
            ch = txt[i:i + 1]
            if ch == b',':
                i += 1
                continue
            if ch == close:
                return i + 1
            raise PathError('bad_json')
    m = _NUM.match(txt, i) or _LIT.match(txt, i)
    if not m:
        raise PathError('bad_json')
    return m.end()


def _children(txt, i):
    i = _ws(txt, i)
    c = txt[i:i + 1]
    if c not in (b'{', b'['):
        raise PathError('not_a_container')
    close = b'}' if c == b'{' else b']'
    i = _ws(txt, i + 1)
    n = 0
    if txt[i:i + 1] == close:
        return
    while True:
        if c == b'{':
            m = _STR.match(txt, _ws(txt, i))
            key = m.group(0)[1:-1].decode('utf-8')
            i = _ws(txt, m.end()) + 1
        else:
            key = n
        start = _ws(txt, i)
        end = skip(txt, start)
        yield key, start, end
        n += 1
        i = _ws(txt, end)
        ch = txt[i:i + 1]
        if ch == b',':
            i += 1
            continue
        if ch == close:
            return
        raise PathError('bad_json')


def find(txt, path):
    start, end = _ws(txt, 0), skip(txt, 0)
    for step in path:
        for key, s, e in _children(txt, start):
            if key == step:
                start, end = s, e
                break
        else:
            raise PathError('missing:%s' % (step,))
    return start, end


def get(txt, path):
    s, e = find(txt, path)
    return txt[s:e]


def put(txt, path, token):
    s, e = find(txt, path)
    return txt[:s] + token + txt[e:]


def members(txt, path=()):
    s, _ = find(txt, path)
    return [(k, txt[a:b]) for k, a, b in _children(txt, s)]


def fmt_float(v):
    return b'%.6f' % v

