# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json
import re
import struct
from urllib.parse import urlsplit

FEATURE = 'models3d'
SETTING = 'models3d'
DEFAULT_ASSETS = 'https://savegarage.dev/assets3d/'
ASSETS_BASE = re.compile(r'^(?:https://[a-z0-9.-]{1,253}(?::[0-9]{1,5})?|http://(?:127\.0\.0\.1|localhost):[0-9]{2,5})'
                         r'/(?:[A-Za-z0-9._~-]+/){0,8}$')

OK_EXTENSIONS = frozenset({
    'EXT_texture_webp', 'KHR_mesh_quantization', 'KHR_texture_transform', 'KHR_materials_emissive_strength',
    'KHR_materials_specular', 'KHR_materials_ior', 'KHR_materials_unlit', 'KHR_materials_clearcoat',
    'KHR_materials_sheen', 'KHR_materials_transmission', 'KHR_materials_volume', 'KHR_materials_iridescence',
    'KHR_materials_anisotropy', 'KHR_materials_dispersion', 'KHR_materials_diffuse_transmission',
    'KHR_materials_variants'})
NEEDS_DECODER = frozenset({'KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_meshopt_compression',
                           'KHR_texture_basisu', 'EXT_texture_avif'})
DECODED = frozenset({'EXT_meshopt_compression'})


class Bad(ValueError):
    pass


def settings(cfg):
    m = cfg.get(SETTING) if isinstance(cfg, dict) else None
    m = m if isinstance(m, dict) else {}
    base = m.get('assetsBase', DEFAULT_ASSETS)
    return {'assetsBase': base if isinstance(base, str) and ASSETS_BASE.match(base) else ''}


def origin_of(base):
    if not base or not ASSETS_BASE.match(base):
        return ''
    u = urlsplit(base)
    return '%s://%s' % (u.scheme, u.netloc)


def index(cfg):
    return {'feature': FEATURE, 'assets': {'base': settings(cfg)['assetsBase'], 'default': DEFAULT_ASSETS},
            'source': 'Save Garage 3D models, exported from the game files, hosted at savegarage.dev'}


def check_glb(data, meshopt=True):
    def bad(why):
        raise Bad(why)
    if len(data) < 28 or data[:4] != b'glTF':
        bad('not a glTF binary')
    version, length = struct.unpack_from('<II', data, 4)
    if version != 2 or length != len(data):
        bad('glTF version or length')
    clen, ctype = struct.unpack_from('<II', data, 12)
    if ctype != 0x4E4F534A or 20 + clen > len(data):
        bad('no JSON chunk')
    try:
        j = json.loads(data[20:20 + clen].decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        bad('JSON chunk')
    if not isinstance(j, dict) or not str((j.get('asset') or {}).get('version', '')).startswith('2.'):
        bad('asset version')
    ok = DECODED if meshopt else frozenset()
    used = set(j.get('extensionsUsed') or []) | set(j.get('extensionsRequired') or [])
    if (used & NEEDS_DECODER) - ok:
        bad('needs a decoder: %s' % ', '.join(sorted((used & NEEDS_DECODER) - ok)))
    if set(j.get('extensionsRequired') or []) - OK_EXTENSIONS - ok:
        bad('required extension')
    for kind in ('buffers', 'images'):
        for x in j.get(kind) or []:
            if not isinstance(x, dict) or 'uri' in x:
                bad('%s with a URI' % kind)
    for x in j.get('images') or []:
        if 'bufferView' not in x:
            bad('image outside the file')
    return True


IMPORTMAP = re.compile(rb'<script type="importmap">(.*?)</script>', re.S)


def page_csp(html, cfg):
    import base64
    import hashlib
    hashes = ["'sha256-%s'" % base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode()
              for m in IMPORTMAP.finditer(html)]
    connect, img = ["'self'", 'blob:', 'https://discord.com'], ["'self'", 'data:', 'blob:']
    o = origin_of(settings(cfg)['assetsBase'])
    if o:
        connect.append(o)
        img.append(o)
    return '; '.join([
        "default-src 'self'", 'script-src ' + ' '.join(["'self'"] + hashes),
        "style-src 'self' 'unsafe-inline'", 'img-src ' + ' '.join(img), "font-src 'self'",
        'connect-src ' + ' '.join(connect), "media-src 'self'", "worker-src 'none'", "object-src 'none'", "base-uri 'none'",
        "form-action 'self'", "frame-ancestors 'none'"])
