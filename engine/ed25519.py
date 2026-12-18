# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import hashlib

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
SQRT_M1 = pow(2, (P - 1) // 4, P)
ZERO = (0, 1, 1, 0)


def _add(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    pa = (y1 - x1) * (y2 - x2) % P
    pb = (y1 + x1) * (y2 + x2) % P
    pc = 2 * t1 * t2 * D % P
    pd = 2 * z1 * z2 % P
    e, f, g, h = pb - pa, pd - pc, pd + pc, pb + pa
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _mul(s, pt):
    q = ZERO
    while s > 0:
        if s & 1:
            q = _add(q, pt)
        pt = _add(pt, pt)
        s >>= 1
    return q


def _same(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


def _x_from_y(y, sign):
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P:
        x = x * SQRT_M1 % P
    if (x * x - x2) % P:
        return None
    if x & 1 != sign:
        x = P - x
    return x


def _decode(b):
    if not isinstance(b, (bytes, bytearray)) or len(b) != 32:
        return None
    y = int.from_bytes(b, 'little')
    sign, y = y >> 255, y & ((1 << 255) - 1)
    x = _x_from_y(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % P)


def _encode(pt):
    zi = pow(pt[2], P - 2, P)
    x, y = pt[0] * zi % P, pt[1] * zi % P
    return (y | (x & 1) << 255).to_bytes(32, 'little')


_GY = 4 * pow(5, P - 2, P) % P
_GX = _x_from_y(_GY, 0)
B = (_GX, _GY, 1, _GX * _GY % P)


def _hint(b):
    return int.from_bytes(hashlib.sha512(b).digest(), 'little')


def _expand(seed):
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        raise ValueError('an Ed25519 private key is 32 bytes')
    h = hashlib.sha512(bytes(seed)).digest()
    a = int.from_bytes(h[:32], 'little') & ((1 << 254) - 8) | (1 << 254)
    return a, h[32:]


def public_key(seed):
    a, _ = _expand(seed)
    return _encode(_mul(a, B))


def sign(seed, msg):
    a, prefix = _expand(seed)
    pub = _encode(_mul(a, B))
    r = _hint(prefix + bytes(msg)) % L
    rb = _encode(_mul(r, B))
    s = (r + _hint(rb + pub + bytes(msg)) % L * a) % L
    return rb + s.to_bytes(32, 'little')


def verify(pub, msg, sig):
    try:
        pub, msg, sig = bytes(pub), bytes(msg), bytes(sig)
    except TypeError:
        return False
    if len(pub) != 32 or len(sig) != 64:
        return False
    a = _decode(pub)
    if a is None or _same(_mul(8, a), ZERO):
        return False
    r = _decode(sig[:32])
    if r is None:
        return False
    s = int.from_bytes(sig[32:], 'little')
    if s >= L:
        return False
    k = _hint(sig[:32] + pub + msg) % L
    return _same(_mul(s, B), _add(r, _mul(k, a)))
