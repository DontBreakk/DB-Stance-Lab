"""Models exported from the game (one folder per model, with model.glb) -> the pack's own form.

  fromexport.py                         gta-ref-source/models + models-full.zip -> dist/models.zip (see refs.py for the folders)
  fromexport.py <export folder> <mm-hq.zip> <models.zip> <new models.zip> [only.json]
  fromexport.py check [<export folder> <mm-hq.zip>]

Takes every part the pack's lists name and every rim that models.zip does not hold, turns it into the pack's axes and names, checks the
method first on parts both sides have, compresses like slimpack.py and writes a new pack. Nothing existing is changed.
The rims bring their paint zones along (the fourth byte of the export's _COLOR0). A part's id is the MurmurHash3 of its model name; the exporter keeps the game's vertex order, zones and UVs.
"""
import array, base64, collections, json, os, re, struct, sys, tempfile, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import refs  # noqa: E402
import slimpack  # noqa: E402

M64 = (1 << 64) - 1


def name_id(name):
    """MurmurHash3 x64_128, seed 0, the first 64 bits, of the lower-case model name."""
    d = name.lower().encode()
    n, c1, c2, h1, h2 = len(d), 0x87C37B91114253D5, 0x4CF5AD432745937F, 0, 0
    rot = lambda x, r: ((x << r) | (x >> (64 - r))) & M64
    for i in range(0, n - n % 16, 16):
        k1, k2 = struct.unpack_from('<QQ', d, i)
        h1 ^= rot(k1 * c1 & M64, 31) * c2 & M64
        h1 = ((rot(h1, 27) + h2) * 5 + 0x52DCE729) & M64
        h2 ^= rot(k2 * c2 & M64, 33) * c1 & M64
        h2 = ((rot(h2, 31) + h1) * 5 + 0x38495AB5) & M64
    t = d[n - n % 16:]
    k1, k2 = int.from_bytes(t[:8], 'little'), int.from_bytes(t[8:], 'little')
    if k2:
        h2 ^= rot(k2 * c2 & M64, 33) * c1 & M64
    if k1:
        h1 ^= rot(k1 * c1 & M64, 31) * c2 & M64
    h1 ^= n
    h2 ^= n
    h1 = (h1 + h2) & M64
    h2 = (h2 + h1) & M64

    def mix(k):
        k = (k ^ k >> 33) * 0xFF51AFD7ED558CCD & M64
        k = (k ^ k >> 33) * 0xC4CEB9FE1A85EC53 & M64
        return k ^ k >> 33
    return '%016x' % ((mix(h1) + mix(h2)) & M64)


# What a two-layer surface without any texture of its own holds in these five slots: the game paints it (pack: paint_P).
PLAIN = {'cc155f4b': 'eec71c7e36e5f055', '84c69350': 'ad54f974b44dd962', '7d4f12e2': '791610a0630895eb',
         '346394ea': '791610a0630895eb', '4d56d7fe': 'c519947bda597c29'}


def mul(a, b):
    """a * b, both column-major 4x4."""
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def local(n):
    if 'matrix' in n:
        return list(n['matrix'])
    x, y, z, w = n.get('rotation', (0, 0, 0, 1))
    s, t = n.get('scale', (1, 1, 1)), n.get('translation', (0, 0, 0))
    return [(1 - 2 * (y * y + z * z)) * s[0], 2 * (x * y + z * w) * s[0], 2 * (x * z - y * w) * s[0], 0,
            2 * (x * y - z * w) * s[1], (1 - 2 * (x * x + z * z)) * s[1], 2 * (y * z + x * w) * s[1], 0,
            2 * (x * z + y * w) * s[2], 2 * (y * z - x * w) * s[2], (1 - 2 * (x * x + y * y)) * s[2], 0, t[0], t[1], t[2], 1]


def worlds(nodes, tops):
    out = {}
    todo = [(i, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]) for i in tops]
    while todo:
        i, up = todo.pop()
        out[i] = mul(up, local(nodes[i]))
        todo += [(c, out[i]) for c in nodes[i].get('children', [])]
    return out


def inverse(m):
    """Of a turn and a move (no scale)."""
    a, t = m[:12], m[12:15]
    r = [a[0], a[4], a[8], 0, a[1], a[5], a[9], 0, a[2], a[6], a[10], 0]
    return r + [-(r[k] * t[0] + r[4 + k] * t[1] + r[8 + k] * t[2]) for k in range(3)] + [1]


IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
near = lambda a, b, e=2e-3: all(abs(x - y) < e for x, y in zip(a, b))
OPACITY = {}        # picture hash -> png of the grille meshes, from the pack we already have
KNOWN = {}          # (picture hash, 'c' colour or 'n' normal) -> png, from the pack we already have
TTPF = {}           # picture hash -> the .png TTPF Studio wrote (textures.py)
MISSING = set()     # picture hashes found nowhere, for the model at hand


def picture(home, src, use):
    """The bytes of a picture kept beside the export, or the same one from the pack we already have."""
    h = os.path.splitext(os.path.basename(src['uri']))[0].lower()
    if not re.fullmatch('[0-9a-f]{16}', h):
        raise ValueError('unexpected picture name')
    for f in (os.path.join(home, '..', '..', '..', 'textures', 'ttpf', h + '.png'), os.path.join(home, '..', 'textures', 'ttpf', h + '.png'),
              os.path.join(home, '..', '..', 'textures', 'ttpf', h + '.png')):
        if os.path.isfile(f):
            with open(f, 'rb') as fh:
                return fh.read()
    d = KNOWN.get((h, use))
    if d is None and h in TTPF:
        import textures
        try:
            d = KNOWN[h, use] = textures.load(TTPF[h], use)
        except OSError:                 # still being written
            pass
    if d is None:
        MISSING.add(h)
    return d


def material(m, cargo):
    x = m.get('extras') or {}
    c = (x.get('classification') or {}).get('class')
    sh = x.get('shader_name_hash') or ''
    tex = {t.get('param_hash'): t.get('hash64') for t in x.get('textures') or []}
    base = (m.get('pbrMetallicRoughness') or {}).get('baseColorTexture')
    normal = m.get('normalTexture')
    out = {'name': 'cargo_surface' if cargo else 'other', 'doubleSided': True, 'extras': {'shader': sh, 'class': c}}
    p = {'baseColorFactor': [1.0, 1.0, 1.0, 1.0] if base else [0.12, 0.12, 0.12, 1.0], 'metallicFactor': 0.0, 'roughnessFactor': 0.6}
    if cargo:
        p['roughnessFactor'] = 0.72
        if not base:
            p['baseColorFactor'] = [0.5, 0.5, 0.5, 1.0]
    elif sh == '4aa38282' and all(tex.get(k) == v for k, v in PLAIN.items()):
        out['name'] = 'paint_P'
        p.update(baseColorFactor=[1.0, 1.0, 1.0, 1.0] if base else [0.75, 0.75, 0.78, 1.0], metallicFactor=0.3, roughnessFactor=0.35)
    elif c in ('window', 'glass') and sh == 'fa9cc069':
        out['name'] = 'glass'
        p.update(baseColorFactor=[1.0, 1.0, 1.0, 0.35], roughnessFactor=0.05)
        out['alphaMode'] = 'BLEND'
    elif c == 'glass' and base:
        out['name'] = 'lamp_lens'
        p.update(baseColorFactor=[1.0, 1.0, 1.0, 0.6], roughnessFactor=0.14)
        out['alphaMode'] = 'BLEND'
    elif sh == '4d2b05e7' and not base and tex.get('346394ea') in OPACITY:
        out.update(name='grille', alphaMode='MASK')
        p.update(baseColorFactor=[0.035, 0.038, 0.041, 1.0], metallicFactor=0.15, roughnessFactor=0.48)
        out['opacity'] = tex['346394ea']
    if out['name'] not in ('glass', 'lamp_lens', 'grille') and m.get('alphaMode') in ('MASK', 'BLEND') and base:
        out['alphaMode'] = m['alphaMode']
        if m['alphaMode'] == 'MASK':
            out['alphaCutoff'] = m.get('alphaCutoff', 0.5)
    if base:
        p['baseColorTexture'] = base
    if normal and out['name'] != 'paint_P':
        out['normalTexture'] = normal
    out['pbrMetallicRoughness'] = p
    return out


KEEP = {'POSITION': 'POSITION', 'NORMAL': 'NORMAL', 'TEXCOORD_0': 'TEXCOORD_0', 'TEXCOORD_1': 'TEXCOORD_1', 'TEXCOORD_2': 'TEXCOORD_2',
        'TEXCOORD_3': 'TEXCOORD_3', '_COLOR0': '_COLOR_24', '_COLOR1': '_COLOR_25', '_COLOR2': '_COLOR_26'}


def convert(b, name, asset, home):
    """The export's glb(x, y, z) is the pack's (-x, y, -z): half a turn about the upright axis, on every node and vertex."""
    j, binc = slimpack.glb_read(b)
    cargo = asset.count('_') == 2
    buf, views, acc, done = bytearray(), [], [], {}

    def put(d, target=None):
        buf.extend(b'\0' * (-len(buf) % 4))
        views.append({'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(d), **({'target': target} if target else {})})
        buf.extend(d)
        return len(views) - 1

    def raw(v):
        v = j['bufferViews'][v]
        o = v.get('byteOffset', 0)
        return binc[o:o + v['byteLength']], v.get('byteStride')

    def accessor(i, turn):
        if (i, turn) in done:
            return done[i, turn]
        a = dict(j['accessors'][i])
        size = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}[a['componentType']] * {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        d, stride = raw(a['bufferView'])
        if stride not in (None, size) or 'sparse' in a:
            raise ValueError('interleaved or sparse data')
        o = a.pop('byteOffset', 0)
        d = d[o:o + size * a['count']]
        if turn:
            if a['componentType'] != 5126 or a['type'] != 'VEC3':
                raise ValueError('positions or normals are not floats')
            f = array.array('f', d)
            f[0::3] = array.array('f', [-v for v in f[0::3]])
            f[2::3] = array.array('f', [-v for v in f[2::3]])
            d = f.tobytes()
            if 'min' in a:
                lo, hi = a['min'], a['max']
                a['min'], a['max'] = [-hi[0], lo[1], -hi[2]], [-lo[0], hi[1], -lo[2]]
        a['bufferView'] = put(d, 34963 if a['type'] == 'SCALAR' else 34962)
        acc.append(a)
        done[i, turn] = len(acc) - 1
        return done[i, turn]

    kids = {c for n in j['nodes'] for c in n.get('children', [])}
    place = worlds(j['nodes'], [i for i in range(len(j['nodes'])) if i not in kids])

    def read(i):
        a = j['accessors'][i]
        code, size = {5121: ('B', 1), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}[a['componentType']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        d, stride = raw(a['bufferView'])
        if stride not in (None, size * k):
            raise ValueError('interleaved data')
        o = a.get('byteOffset', 0)
        return array.array(code, d[o:o + size * k * a['count']]), k

    def pieces(p, skin):
        """A skinned mesh by the bone each triangle moves with: [(bone node or None, triangles)]. None: it stays with the model."""
        jo, _ = read(p['attributes']['JOINTS_0'])
        we, _ = read(p['attributes']['WEIGHTS_0'])
        n = len(jo) // 4
        own = [jo[i * 4 + max(range(4), key=lambda k: we[i * 4 + k])] for i in range(n)]
        ix = read(p['indices'])[0]
        by = {}
        for t in range(0, len(ix) - 2, 3):
            a, b_, c = own[ix[t]], own[ix[t + 1]], own[ix[t + 2]]
            by.setdefault(a if a in (b_, c) else b_, []).extend(ix[t:t + 3])
        ibm = read(skin['inverseBindMatrices'])[0]
        out = []
        for k, tri in by.items():
            node = skin['joints'][k]
            rest = mul(place[node], ibm[k * 16:k * 16 + 16])
            out.append((node, tri, rest))
        return out

    def part(p, tri, move):
        """Those triangles on their own, their points moved by a matrix (in the export's axes)."""
        order, back = [], {}
        for v in tri:
            if v not in back:
                back[v] = len(order)
                order.append(v)
        q = {'attributes': {}, 'mode': 4}
        for k, i in p['attributes'].items():
            if k not in KEEP:
                continue
            d, w = read(i)
            f = array.array(d.typecode)
            for v in order:
                f.extend(d[v * w:v * w + w])
            a = {x: y for x, y in j['accessors'][i].items() if x in ('componentType', 'type', 'normalized')}
            if k in ('POSITION', 'NORMAL'):
                t = move[12:15] if k == 'POSITION' else (0, 0, 0)
                X, Y, Z = f[0::3], f[1::3], f[2::3]
                f[0::3] = array.array('f', [-(move[0] * x + move[4] * y + move[8] * z + t[0]) for x, y, z in zip(X, Y, Z)])
                f[1::3] = array.array('f', [move[1] * x + move[5] * y + move[9] * z + t[1] for x, y, z in zip(X, Y, Z)])
                f[2::3] = array.array('f', [-(move[2] * x + move[6] * y + move[10] * z + t[2]) for x, y, z in zip(X, Y, Z)])
                if k == 'POSITION':
                    a.update(min=[min(f[c::3]) for c in range(3)], max=[max(f[c::3]) for c in range(3)])
            a.update(count=len(order), bufferView=put(f.tobytes(), 34962))
            acc.append(a)
            q['attributes'][KEEP[k]] = len(acc) - 1
        acc.append({'componentType': 5125, 'type': 'SCALAR', 'count': len(tri), 'bufferView': put(array.array('I', [back[v] for v in tri]).tobytes(), 34963)})
        q['indices'] = len(acc) - 1
        if 'material' in p:
            q['material'] = p['material']
        return q
    skin_of = {n['mesh']: j['skins'][n['skin']] for n in j['nodes'] if 'mesh' in n and 'skin' in n}
    hang = []                       # (bone node, mesh): pieces that move with a bone
    meshes = []
    for n, m in enumerate(j['meshes']):
        ps = []
        for p in m['primitives']:
            if n in skin_of:
                for node, tri, rest in pieces(p, skin_of[n]):
                    hang.append((node, part(p, tri, mul(inverse(place[node]), rest))))
                continue
            q = {'attributes': {KEEP[k]: accessor(v, k in ('POSITION', 'NORMAL')) for k, v in p['attributes'].items() if k in KEEP}, 'mode': p.get('mode', 4)}
            if 'indices' in p:
                q['indices'] = accessor(p['indices'], False)
            if 'material' in p:
                q['material'] = p['material']
            ps.append(q)
        meshes.append({'name': '%s_ft_l0_m0_g%d' % (name, n), 'primitives': ps})
    nodes = []
    for n in j['nodes']:
        if n.get('mesh') in skin_of:
            n = {k: v for k, v in n.items() if k in ('name', 'children')}
        n = {k: v for k, v in n.items() if k in ('name', 'mesh', 'children', 'translation', 'rotation', 'scale', 'matrix')}
        if 'translation' in n:
            x, y, z = n['translation']
            n['translation'] = [-x, y, -z]
        if 'rotation' in n:
            x, y, z, w = n['rotation']
            n['rotation'] = [-x, y, -z, w]
        if 'matrix' in n:
            s = [-1, 1, -1, 1]
            n['matrix'] = [v * s[i // 4] * s[i % 4] for i, v in enumerate(n['matrix'])]
        if 'mesh' in n:
            n['name'] = meshes[n['mesh']]['name']
        if 'matrix' in n and near(n['matrix'], IDENT, 1e-7):
            del n['matrix']
        nodes.append(n)
    renum, left = {}, []
    for i, m in enumerate(meshes):
        if m['primitives']:
            renum[i] = len(left)
            left.append(m)
    for n in nodes:
        if 'mesh' in n:
            n['mesh'] = renum[n['mesh']]
    meshes = left
    for node, q in hang:
        meshes.append({'name': '%s_ft_l0_m0_b%d_%d' % (name, node, len(meshes)), 'primitives': [q]})
        nodes.append({'name': meshes[-1]['name'], 'mesh': len(meshes) - 1})
        nodes[node]['children'] = list(nodes[node].get('children', [])) + [len(nodes) - 1]
    kids = {c for n in nodes for c in n.get('children', [])}
    tops = [i for i in range(len(nodes)) if i not in kids]
    if len(tops) == 1 and 'mesh' not in nodes[tops[0]]:
        nodes[tops[0]]['name'] = name
    else:
        nodes.append({'name': name, 'children': tops})
        tops = [len(nodes) - 1]
    mats = [material(m, cargo) for m in j.get('materials', [])]
    # only the pictures still in use
    images, textures = [], []

    def texture(t, use):
        src = j['images'][j['textures'][t['index']]['source']]
        key = (src.get('bufferView', src.get('uri')), use)
        for i, (k, _) in enumerate(images):
            if k == key:
                return {**t, 'index': i}
        d = raw(src['bufferView'])[0] if 'bufferView' in src else picture(home, src, use)
        if d is None:
            return None
        images.append((key, {'name': src.get('name', ''), 'mimeType': 'image/jpeg' if d[:2] == b'\xff\xd8' else 'image/png', 'bufferView': put(d)}))
        textures.append({'source': len(images) - 1, 'sampler': 0})
        return {**t, 'index': len(images) - 1}
    for m in mats:
        p = m['pbrMetallicRoughness']
        if 'opacity' in m:
            h = m.pop('opacity')
            if h not in [k for k, _ in images]:
                images.append((h, {'name': h, 'mimeType': 'image/png', 'bufferView': put(OPACITY[h])}))
                textures.append({'source': len(images) - 1, 'sampler': 0})
            p['baseColorTexture'] = {'index': [k for k, _ in images].index(h)}
        elif 'baseColorTexture' in p:
            t = texture(p['baseColorTexture'], 'c')
            if t:
                p['baseColorTexture'] = t
            else:                   # the picture is not here: the plain look of that surface
                del p['baseColorTexture']
                m.pop('alphaCutoff', None)
                if m.get('alphaMode') == 'MASK':
                    del m['alphaMode']
                if m['name'] in ('other', 'cargo_surface', 'paint_P'):
                    p['baseColorFactor'] = {'other': [0.12, 0.12, 0.12, 1.0], 'paint_P': [0.75, 0.75, 0.78, 1.0]}.get(m['name'], [0.5, 0.5, 0.5, 1.0])
        if 'normalTexture' in m:
            t = texture(m['normalTexture'], 'n')
            if t:
                m['normalTexture'] = t
            else:
                del m['normalTexture']
    out = {'asset': {'version': '2.0', 'generator': 'DB Stance Lab fromexport.py', 'extras': {'asset': asset, 'drawable': re.sub('_(hi|mid)$', '', name), 'kind': 'cargo' if cargo else 'part'}},
           'scene': 0, 'scenes': [{'nodes': tops}], 'nodes': nodes, 'meshes': meshes, 'materials': mats, 'accessors': acc, 'bufferViews': views,
           'buffers': [{'byteLength': len(buf) + -len(buf) % 4}]}
    if images:
        out.update(images=[i for _, i in images], textures=textures, samplers=[{'wrapS': 10497, 'wrapT': 10497, 'magFilter': 9729, 'minFilter': 9987}])
    buf.extend(b'\0' * (-len(buf) % 4))
    return slimpack.glb_write(out, bytes(buf))


def convert_rim(b, name, asset):
    """A rim stays one mesh: ui/rimbend.gz has what its bones do. Gives the glb and {mesh name: a paint zone per point}."""
    j, binc = slimpack.glb_read(b)
    buf, views, acc, meshes, zones = bytearray(), [], [], [], {}

    def raw(i):
        a = j['accessors'][i]
        v, size = j['bufferViews'][a['bufferView']], {5121: 1, 5123: 2, 5125: 4, 5126: 4}[a['componentType']] * {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        if v.get('byteStride') not in (None, size) or 'sparse' in a:
            raise ValueError('interleaved or sparse data')
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        return a, binc[o:o + size * a['count']]

    def put(a, d, target):
        buf.extend(b'\0' * (-len(buf) % 4))
        views.append({'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(d), 'target': target})
        buf.extend(d)
        acc.append({'componentType': a['componentType'], 'type': a['type'], 'count': a['count'], 'bufferView': len(views) - 1, **{k: a[k] for k in ('min', 'max') if k in a}})
        return len(acc) - 1
    for n, m in enumerate(j['meshes']):
        if len(m['primitives']) != 1:
            raise ValueError('a rim mesh in several pieces')
        p, q = m['primitives'][0], {}
        for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'TEXCOORD_1', 'TEXCOORD_2', 'TEXCOORD_3'):
            if k not in p['attributes']:
                continue
            a, d = raw(p['attributes'][k])
            a = dict(a)
            if k in ('POSITION', 'NORMAL'):
                f = array.array('f', d)
                f[0::3] = array.array('f', [-v for v in f[0::3]])
                f[2::3] = array.array('f', [-v for v in f[2::3]])
                d = f.tobytes()
                if k == 'POSITION':
                    a.update(min=[min(f[c::3]) for c in range(3)], max=[max(f[c::3]) for c in range(3)])
            q[k] = put(a, d, 34962)
        a, d = raw(p['indices'])
        meshes.append({'name': '%s_dr_l0_m0_g%d' % (name, n), 'primitives': [{'attributes': q, 'indices': put(a, d, 34963), 'material': 0, 'mode': 4}]})
        if '_COLOR0' in p['attributes']:
            zones[meshes[-1]['name']] = raw(p['attributes']['_COLOR0'])[1][3::4]
    keep = [i for i, n in enumerate(j['nodes']) if 'mesh' not in n and n.get('name') != 'model0']
    new, nodes = {i: k for k, i in enumerate(keep)}, []
    s = [-1, 1, -1, 1]
    for i in keep:
        n = j['nodes'][i]
        x = {'name': n['name']}
        if n.get('children'):
            x['children'] = [new[c] for c in n['children'] if c in new]
            if not x['children']:
                del x['children']
        if 'matrix' in n:
            x['matrix'] = [v * s[k // 4] * s[k % 4] for k, v in enumerate(n['matrix'])]
            if near(x['matrix'], IDENT, 1e-7):
                del x['matrix']
        nodes.append(x)
    kids = {c for n in nodes for c in n.get('children', [])}
    top = [i for i in range(len(nodes)) if i not in kids]
    if len(top) != 1:
        raise ValueError('a rim with several tops')
    for k, m in enumerate(meshes):
        nodes.append({'name': m['name'], 'mesh': k})
        nodes[top[0]].setdefault('children', []).append(len(nodes) - 1)
    buf.extend(b'\0' * (-len(buf) % 4))
    return slimpack.glb_write({'asset': {'version': '2.0', 'generator': 'DB Stance Lab fromexport.py', 'extras': {'asset': asset, 'drawable': re.sub('_(hi|mid)$', '', name), 'kind': 'rim'}},
                               'scene': 0, 'scenes': [{'nodes': top}], 'nodes': nodes, 'meshes': meshes,
                               'materials': [{'name': 'rim', 'pbrMetallicRoughness': {'baseColorFactor': [0.7, 0.7, 0.72, 1.0], 'metallicFactor': 0.7, 'roughnessFactor': 0.35}}],
                               'accessors': acc, 'bufferViews': views, 'buffers': [{'byteLength': len(buf)}]}, bytes(buf)), zones


def rims(folder, full, have):
    """The rims the pack lacks: {file name: its bytes, compressed} with their zone files, and {mesh name: zone file}."""
    import rimzones
    from sortpack import joaat
    word = lambda s: joaat(s) if isinstance(joaat(s), int) else int(joaat(s), 16)
    want = {}
    for h in sorted(os.listdir(folder)):
        m = re.fullmatch(r'(rim_[a-z]+(?:_\d\d)?(?:_[a-z]+)?_\d{3})_hi', h)
        if m and 'rim_%d.glb' % word(m[1]) not in have:
            want[m[1]] = h
    # which zones each paint slot covers is the same on every rim of the game
    areas, listed = {}, set()
    with zipfile.ZipFile(full) as z:
        for i in z.infolist():
            if i.filename.endswith('.opts.json'):
                t = z.read(i).decode('utf-8', 'replace')
                listed |= {n for n in want if n not in listed and ('%d' % word(n) in t or '%08x' % word(n) in t)}
            if re.search(r'/wheel_[0-9a-f]+_parts[.]opts[.]json$', i.filename):
                for k, v in json.loads(z.read(i))['regions'][0].items():
                    areas.setdefault(k, collections.Counter())[tuple(v)] += 1
    want = {n: h for n, h in want.items() if n in listed}      # only those a car can have
    if not want:
        return {}, {}
    areas = {k: list(c.most_common(1)[0][0]) for k, c in areas.items()}
    out, index = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        a, b = os.path.join(tmp, 'raw.zip'), os.path.join(tmp, 'slim.zip')
        with zipfile.ZipFile(a, 'w') as za, zipfile.ZipFile(b, 'w') as zb:
            for n, h in want.items():
                f, zf = 'rim_%d' % word(n), 'wheel_%s_parts.opts.json' % name_id(n)
                with open(os.path.join(folder, h, 'model.glb'), 'rb') as fh:
                    glb, zones = convert_rim(fh.read(), h, f)
                out[f + '.glb'] = slimpack.slim(glb, tmp, {})
                za.writestr(f + '.glb', glb)
                zb.writestr(f + '.glb', out[f + '.glb'])
                za.writestr(zf, json.dumps({'source': name_id(n), 'regions': [areas], 'meshes': {k: base64.b64encode(v).decode() for k, v in zones.items()}}))
                index.update({k: zf for k in zones})
        out.update(rimzones.make(a, b, 0.035))        # one of the 19, rim_hotrod_019, has 3.4% of its area right on a border
    print('%d rims to add: %s' % (len(want), ', '.join(want)), flush=True)
    return out, index


def index_exports(folder):
    """{id: {'_hi' | '' | '_mid': folder name}}. The exporter puts one to three stray characters before some names
    (1avarus_forks_...), so those are looked up without them too."""
    out, all_ = {}, [(re.fullmatch(r'(.*?)(_hi|_mid)?', h), h) for h in os.listdir(folder)]
    for cut in range(4):
        for m, h in all_:
            if len(m[1]) > cut + 4:
                out.setdefault(name_id(m[1][cut:]), {}).setdefault(m[2] or '', h)
    return out


def pictures(full):
    """The pack's own pictures by the game's picture hash."""
    z, op, known = zipfile.ZipFile(full), {}, {}
    for i in z.infolist():
        if not i.filename.endswith('.glb'):
            continue
        with z.open(i) as f:
            h = f.read(20)
            j = json.loads(f.read(struct.unpack_from('<I', h, 12)[0]))
        todo = []
        for m in j.get('materials', []):
            x = m.get('extras') or {}
            for k, use, ref in (('base_texture', 'c', (m.get('pbrMetallicRoughness') or {}).get('baseColorTexture')), ('normal_texture', 'n', m.get('normalTexture'))):
                t = x.get(k) or {}
                if ref and t.get('mm64'):
                    into, key = (op, t['mm64']) if t.get('role') == 'opacity' else (known, (t['mm64'], use))
                    if key not in into:
                        todo.append((into, key, ref['index']))
        if todo:
            j, binc = slimpack.glb_read(z.read(i))
            for into, key, t in todo:
                im = j['images'][j['textures'][t]['source']]
                if 'bufferView' in im and im.get('mimeType') != 'image/webp':
                    v = j['bufferViews'][im['bufferView']]
                    into.setdefault(key, bytes(binc[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]))
    return op, known


def points(b):
    """Every point where it stands, and every named node's place."""
    j, binc = slimpack.glb_read(b)
    kids = {c for n in j['nodes'] for c in n.get('children', [])}
    w = worlds(j['nodes'], [i for i in range(len(j['nodes'])) if i not in kids])
    out = []
    for i, n in enumerate(j['nodes']):
        if 'mesh' in n and i in w:
            for p in j['meshes'][n['mesh']]['primitives']:
                a = j['accessors'][p['attributes']['POSITION']]
                v = j['bufferViews'][a['bufferView']]
                o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
                f, m = array.array('f', binc[o:o + a['count'] * 12]), w[i]
                out += [tuple(m[r] * f[k] + m[4 + r] * f[k + 1] + m[8 + r] * f[k + 2] + m[12 + r] for r in range(3)) for k in range(0, len(f), 3)]
    return out, {n['name']: w[i] for i, n in enumerate(j['nodes']) if i in w and 'mesh' not in n and n.get('name')}


def selftest(folder, full):
    """Parts both the export and the pack have: the converted one must stand exactly where the pack's does."""
    z, ex, n, wrong = zipfile.ZipFile(full), index_exports(folder), 0, []
    names = {i.filename.rsplit('/', 1)[-1]: i for i in z.infolist()}
    for g, i in names.items():
        e = ex.get(g[5:21]) if re.fullmatch(r'part_[0-9a-f]{16}[.]glb', g) else None
        if not e or '_hi' not in e:
            continue
        b = z.read(i)
        n += 1
        try:
            mine, mb = points(convert(open(os.path.join(folder, e['_hi'], 'model.glb'), 'rb').read(), e['_hi'], g[:-4], os.path.join(folder, e['_hi'])))
        except Exception as x:
            wrong.append((e['_hi'], str(x)))
            continue
        theirs, tb = points(b)
        cell = lambda p: tuple(round(c * 500) for c in p)       # 2 mm
        have = {(x + a, y + b_, zz + c) for x, y, zz in map(cell, mine) for a in (-1, 0, 1) for b_ in (-1, 0, 1) for c in (-1, 0, 1)}
        off = sum(cell(p) not in have for p in theirs)
        bones = [k for k in tb if k in mb and not near(tb[k], mb[k], 5e-3)]
        if off > len(theirs) * 0.005 or bones:
            wrong.append((e['_hi'], '%d of %d points off, bones %s' % (off, len(theirs), bones[:4])))
    print('checked %d parts both have: %d differ' % (n, len(wrong)))
    for w in wrong[:15]:
        print('  ', *w)


def wanted(full, have):
    """Every part a list names and the pack does not hold."""
    z = zipfile.ZipFile(full)
    ids = set()
    for i in z.infolist():
        if i.filename.endswith('.json'):
            ids |= set(re.findall(r'"(part_[0-9a-f]{16}(?:_[0-9a-f]{12})?)"', z.read(i).decode('utf-8', 'replace')))
    return sorted(a for a in ids if a + '.glb' not in have)


def start(op, known, ttpf):
    TTPF.update(ttpf)
    OPACITY.update(op)
    KNOWN.update(known)


def worker(job):
    folder, asset, name = job
    tex = {}
    MISSING.clear()
    try:
        with open(os.path.join(folder, name, 'model.glb'), 'rb') as f:
            b = f.read()
        own = next((name[c:] for c in range(4) if name_id(re.sub('_(hi|mid)$', '', name[c:])) == asset[5:21]), name)      # without stray characters
        c = convert(b, own, asset, os.path.join(folder, name))
        with tempfile.TemporaryDirectory() as tmp:
            return asset, name, slimpack.slim(c, tmp, tex), tex, '', sorted(MISSING)
    except Exception as e:
        return asset, name, None, {}, str(e)[:200], []


def main():
    folder, full, pack, new = sys.argv[1:5] if len(sys.argv) > 4 else (refs.MODELS, refs.FULL, refs.BASE, refs.DIST)
    os.makedirs(os.path.dirname(os.path.abspath(new)), exist_ok=True)
    zin = zipfile.ZipFile(pack)
    infos = [i for i in zin.infolist() if not i.is_dir()]
    have = {i.filename.rsplit('/', 1)[-1] for i in infos}
    ex = index_exports(folder)
    only = set(json.load(open(sys.argv[5]))) if len(sys.argv) > 5 else None
    jobs = []
    for a in wanted(full, have):
        e = ex.get(a[5:21])
        if e and (only is None or a in only):
            jobs.append((folder, a, e.get('_hi') or e.get('') or e['_mid']))
    # models the pack has without a picture that is here by now: made again
    import textures
    ttpf, again, still = textures.exported(), set(), {}
    if only is None and os.path.isfile(pack + '.report.json'):
        with open(pack + '.report.json') as f:
            lost0 = json.load(f)['missing_pictures']
        for h, l in lost0.items():
            if h in ttpf:
                again.update(l)
            else:
                still[h] = l
        new_ones = len(jobs)
        for f in sorted(have):
            m = re.fullmatch(r'(part_([0-9a-f]{16})(?:_[0-9a-f]+)?)[.]glb', f)
            e = m and ex.get(m[2])
            n = e and (e.get('_hi') or e.get('') or e['_mid'])
            if n in again:
                jobs.append((folder, m[1], n))
        print('%d pictures unpacked; %d models get theirs' % (len(ttpf), len(jobs) - new_ones), flush=True)
    redo = {a + '.glb' for _, a, _ in jobs} & have
    print(len(jobs), 'models to add', flush=True)
    wheels, zoned = rims(folder, full, have) if only is None else ({}, {})
    t0, bad, names, size, lost = time.time(), [], [], 0, {}
    with zipfile.ZipFile(new + '.part', 'w') as zout, ProcessPoolExecutor(max(2, (os.cpu_count() or 4) - 4), initializer=start, initargs=(*pictures(full), ttpf)) as pool:
        for n, (a, name, data, tex, err, gone) in enumerate(pool.map(worker, jobs, chunksize=4)):
            if data is None:
                bad.append((a, name, err))
                continue
            for k, v in tex.items():
                if k not in have:
                    have.add(k)
                    size += len(v)
                    zout.writestr(zipfile.ZipInfo('mm-hq/' + k, (2026, 1, 1, 0, 0, 0)), v, zipfile.ZIP_STORED)
            zout.writestr(zipfile.ZipInfo('mm-hq/%s.glb' % a, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 6)
            names.append(a + '.glb')
            for h in gone:
                lost.setdefault(h, []).append(name)
            if n % 500 == 499:
                print('%d of %d, %.0f s, %.0f MB' % (n + 1, len(jobs), time.time() - t0, os.path.getsize(new + '.part') / 1e6), flush=True)
        failed = {a + '.glb' for a, _, _ in bad}
        for f, data in wheels.items():
            zout.writestr(zipfile.ZipInfo('mm-hq/' + f, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 6)
            names.append(f)
        pics = textures.shop(ttpf) if only is None else {}
        for f, data in pics.items():
            zout.writestr(zipfile.ZipInfo('mm-hq/' + f, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_STORED)
            names.append(f)
        for i in infos:
            if i.filename.rsplit('/', 1)[-1] in redo - failed | set(pics):
                continue
            data = zin.read(i)
            if i.filename.endswith('/index.json'):
                ix = json.loads(slimpack._index_add(data, names))
                ix.setdefault('rimZones', {}).update(zoned)
                data = json.dumps(ix, separators=(',', ':')).encode()
            zi = zipfile.ZipInfo(i.filename, i.date_time)
            zout.writestr(zi, data, i.compress_type, 6 if i.compress_type else None)
    os.replace(new + '.part', new)
    for h, l in still.items():
        lost[h] = sorted({*l, *lost.get(h, [])})
    json.dump({'added': names, 'failed': bad, 'missing_pictures': lost}, open(new + '.report.json', 'w'), indent=1)
    print('%d added, %d failed, pictures %.0f MB, %s is %.0f MB, %.0f s' % (len(names), len(bad), size / 1e6, new, os.path.getsize(new) / 1e6, time.time() - t0))
    print('%d pictures not found, used by %d models' % (len(lost), len(set().union(*lost.values())) if lost else 0))
    zin.close()
    import rimzones, sortpack
    rimzones.fix(full, new)
    sortpack.run(new, new)
    for e, c in collections.Counter(x[2] for x in bad).most_common(8):
        print('  ', c, e)


if __name__ == '__main__':
    if sys.argv[1:2] == ['check'] and len(sys.argv) in (2, 4):
        selftest(*(sys.argv[2:] or (refs.MODELS, refs.FULL)))
        sys.exit()
    if 1 < len(sys.argv) < 5:
        raise SystemExit(__doc__)
    main()
