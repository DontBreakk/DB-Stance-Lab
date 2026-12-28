# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Save Garage's short share codes (its engine/sharecode2.py, 1.60): bits, append-only tables, checksum and base62 of the
vehicle codes SGV2-. The outfit and preset codes are left out. vehicleshare.py holds the car itself."""
import zlib

import featurelib as fl
import sharecode2_data as D

M32 = 0xffffffff
CHECK_BITS = 24
BASE62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
_B62_IN = {c: i for i, c in enumerate(BASE62)}
SETS = len(D.VERSIONS)


def _err(code, detail=None):
    e = fl.FeatureError(code)
    if detail:
        e.detail = detail
    return e


# ---------------------------------------------------------------- bits
class Writer:
    def __init__(self):
        self.v, self.n = 0, 0

    def put(self, x, k):
        if k:
            self.v = (self.v << k) | (x & ((1 << k) - 1))
            self.n += k

    def gamma(self, n):
        """Elias gamma code of n + 1 (n >= 0): as many 0 bits as it has bits less one, then its bits."""
        x = n + 1
        L = x.bit_length()
        self.put(0, L - 1)
        self.put(x, L)

    def bits(self):
        return self.v, self.n


class Reader:
    def __init__(self, v, n):
        self.v, self.n, self.at = v, n, 0

    def get(self, k):
        if self.at + k > self.n:
            raise ValueError('bits missing')
        x = (self.v >> (self.n - self.at - k)) & ((1 << k) - 1) if k else 0
        self.at += k
        return x

    def gamma(self):
        z = 0
        while self.get(1) == 0:
            z += 1
            if z > 24:
                raise ValueError('number too large')
        return ((1 << z) | self.get(z)) - 1

    def left(self):
        return self.n - self.at


def gamma_bits(n):
    return 2 * (n + 1).bit_length() - 1


# ---------------------------------------------------------------- tables
_IDX = {}


def table(name, t):
    """Table `name` as set t has it (a tuple)."""
    return D.TABLES[name][:D.VERSIONS[t - 1][name]]


def index(name, t):
    k = (name, t)
    if k not in _IDX:
        _IDX[k] = {v: i for i, v in enumerate(table(name, t))}
    return _IDX[k]


def ref_width(name, t):
    return D.VERSIONS[t - 1][name].bit_length()


def put_ref(w, name, t, value):
    n, k = D.VERSIONS[t - 1][name], ref_width(name, t)
    i = index(name, t).get(value)
    if i is None:
        w.put(n, k)
        w.put(value, 32)
    else:
        w.put(i, k)


def ref_bits(name, t, value):
    return ref_width(name, t) + (0 if value in index(name, t) else 32)


def get_ref(r, name, t):
    n = D.VERSIONS[t - 1][name]
    i = r.get(ref_width(name, t))
    if i == n:
        return r.get(32)
    if i > n:
        raise ValueError('%s index' % name)
    return D.TABLES[name][i]


def put_set(w, t):
    w.gamma(t - 1)


def get_set(r):
    t = r.gamma() + 1
    if t > SETS:
        raise _err('share_version', 'table set %d' % t)
    return t


# ---------------------------------------------------------------- the text
def _pack(v, n):
    pad = -n % 8
    return (v << pad).to_bytes((n + pad) // 8, 'big') + n.to_bytes(2, 'big')


def check(head, v, n):
    return zlib.crc32(head.encode('ascii') + _pack(v, n)) & ((1 << CHECK_BITS) - 1)



def to_base62(head, v, n):
    allv = (1 << (CHECK_BITS + n)) | (check(head, v, n) << n) | v      # a 1 bit in front keeps the length
    out = []
    while allv:
        allv, d = divmod(allv, 62)
        out.append(BASE62[d])
    return ''.join(reversed(out))


def from_base62(head, data):
    if not data or any(c not in _B62_IN for c in data) or data[0] == '0':
        raise _err('share_checksum')
    allv = 0
    for c in data:
        allv = allv * 62 + _B62_IN[c]
    alln = allv.bit_length() - 1
    if alln <= CHECK_BITS:
        raise _err('share_checksum')
    allv ^= 1 << alln
    n = alln - CHECK_BITS
    v, crc = allv & ((1 << n) - 1), allv >> n
    if check(head, v, n) != crc:
        raise _err('share_checksum')
    return v, n
