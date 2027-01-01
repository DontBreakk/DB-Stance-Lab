# DB Stance Lab: the high-quality car model pack (the Garage Development Build's mm-hq, from expcodes/save-garage, GPL-3.0;
# the models keep their owners' rights). Served read-only to this computer's page at /mm-hq/<file>, straight out of the
# pack's zip (no unpacking, no second copy). Since V1.0.4 only Stance Lab's own pack of that version or later is taken: the
# community pack (mm-hq) and the packs of V1.0.0 to V1.0.3 lack most parts and the shop pictures.
import os
import re
import threading
import zipfile
from pathlib import Path

NAME = re.compile(r'[a-z0-9_]+(\.opts)?\.(glb|json|webp|png|jpg)')
TYPES = {'.glb': 'model/gltf-binary', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg'}
_LOCK = threading.Lock()
_STATE = {'src': None, 'zip': None, 'names': None, 'old': None}


def _candidates(root):
    env = os.environ.get('STANCELAB_MODELS')
    if env:
        yield Path(env)
    yield Path(root) / 'models.zip'
    yield Path(root).parent / 'models.zip'


def fresh(names):
    """Is this the pack V1.0.4 needs? names: the file names in it, without folders."""
    names = set(names)
    return 'catalog.csv' in names and any(n.startswith('shop_') for n in names)


def _open(root):
    with _LOCK:
        if _STATE['src'] is not None:
            return _STATE
        _STATE['old'] = None
        for p in _candidates(root):
            try:
                if p.is_file() and p.suffix.lower() == '.zip':
                    z = zipfile.ZipFile(p)
                    names = {i.filename.rsplit('/', 1)[-1]: i for i in z.infolist() if not i.is_dir()}
                    if 'index.json' in names and fresh(names):
                        _STATE.update(src=str(p), zip=z, names=names)
                        return _STATE
                    z.close()
                    if 'index.json' in names:
                        _STATE['old'] = _STATE['old'] or str(p)
            except (OSError, zipfile.BadZipFile):
                continue
        _STATE['src'] = ''
        return _STATE


def reset():
    with _LOCK:
        z = _STATE.get('zip')
        _STATE.update(src=None, zip=None, names=None, old=None)
    if z is not None:
        try:
            z.close()
        except OSError:
            pass


def info(root):
    s = _open(root)
    return {'available': bool(s['src']), 'source': s['src'] or None, 'old': s['old']}


def read(root, name, data=None):
    if not NAME.fullmatch(name or ''):
        return None
    s = _open(root)
    if not s['src']:
        return None
    ctype = TYPES.get(os.path.splitext(name)[1].lower(), 'application/octet-stream')
    extra = Path(data or Path(root) / 'Saves') / 'mm-hq-extra'
    if name != 'index.json' and (extra / name).is_file():
        return (extra / name).read_bytes(), ctype
    if name == 'index.json' and extra.is_dir():
        got = _raw(s, name)
        if got is None:
            return None
        import json
        ix = json.loads(got)
        have = set(ix.get('files') or [])
        ix['files'] = list(ix.get('files') or []) + sorted(f.name for f in extra.iterdir() if NAME.fullmatch(f.name) and f.name not in have)
        return json.dumps(ix, separators=(',', ':')).encode(), ctype
    got = _raw(s, name)
    if got is not None and name.endswith('.glb'):
        got = _embed(s, got)
    return (got, ctype) if got is not None else None


def _raw(s, name):
    with _LOCK:
        m = s['names'].get(name) if s['zip'] is not None else None
        return s['zip'].read(m) if m is not None else None


_TEX, _TEX_MAX = {}, 96 << 20
TEX_NAME = re.compile(r'tex_[0-9a-f]{16}\.(png|jpg)')


def _tex(s, name):
    with _LOCK:
        got = _TEX.get(name)
        if got is not None:
            _TEX[name] = _TEX.pop(name)
            return got
    got = _raw(s, name) if TEX_NAME.fullmatch(name) else None
    if got is not None:
        with _LOCK:
            _TEX[name] = got
            while sum(map(len, _TEX.values())) > _TEX_MAX and len(_TEX) > 1:
                _TEX.pop(next(iter(_TEX)))
    return got


def _embed(s, b):
    import json, struct
    if len(b) < 20 or b[:4] != b'glTF':
        return b
    n = struct.unpack_from('<I', b, 12)[0]
    j = json.loads(b[20:20 + n])
    ims = [im for im in j.get('images') or [] if 'uri' in im]
    if not ims:
        return b
    o = 20 + n
    binc = bytearray(b[o + 8:o + 8 + struct.unpack_from('<I', b, o)[0]] if o < len(b) else b'')
    views = j.setdefault('bufferViews', [])
    for im in ims:
        data = _tex(s, im['uri'])
        if data is None:
            j['images'][j['images'].index(im)] = im = {'name': im.get('name', ''), 'bufferView': len(views), 'mimeType': 'image/png'}
            data = _BLANK
        else:
            im['mimeType'] = 'image/jpeg' if im.pop('uri').endswith('.jpg') else 'image/png'
            im['bufferView'] = len(views)
        binc += b'\0' * (-len(binc) % 4)
        views.append({'buffer': 0, 'byteOffset': len(binc), 'byteLength': len(data)})
        binc += data
    binc += b'\0' * (-len(binc) % 4)
    j['buffers'][0]['byteLength'] = len(binc)
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    return (struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(binc)) + struct.pack('<II', len(js), 0x4E4F534A) + js
            + struct.pack('<II', len(binc), 0x004E4942) + bytes(binc))


def _png1():
    import struct, zlib
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\x00\x80')) + chunk(b'IEND', b''))


_BLANK = _png1()
