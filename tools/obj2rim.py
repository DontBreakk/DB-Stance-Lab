import json, re, struct, sys, os

def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11; h = (h + (h << 15)) & 0xffffffff
    return h

MOUNTS = {'wheel_lf': [-0.0, 0.0, 0.0, 1.0], 'wheel_rf': [-1.0, 0.0, 0.0, 0.0],
          'wheel_lr': [-0.0, 0.0, 0.0, 1.0], 'wheel_rr': [-1.0, 0.0, 0.0, 0.0]}

def convert(path, out):
    v, vt, vn, tris = [], [], [], []
    for line in open(path, encoding='utf8', errors='replace'):
        if line.startswith('v '): x, y, z = map(float, line.split()[1:4]); v.append((-x, z, y))
        elif line.startswith('vt '): a, b = map(float, line.split()[1:3]); vt.append((a, 1.0 - b))
        elif line.startswith('vn '): x, y, z = map(float, line.split()[1:4]); vn.append((-x, z, y))
        elif line.startswith('f '):
            idx = [tuple(int(p) if p else 0 for p in c.split('/')) + (0, 0) for c in line.split()[1:]]
            for i in range(1, len(idx) - 1): tris.append((idx[0], idx[i], idx[i + 1]))
    base = re.sub(r'_hi.*$', '', os.path.basename(path))
    key = {}; P = []; N = []; T = []; I = []
    for tri in tris:
        for c in tri:
            k = c[:3]
            if k not in key:
                key[k] = len(P)
                P.append(v[c[0] - 1]); T.append(vt[c[1] - 1] if c[1] else (0.0, 0.0)); N.append(vn[c[2] - 1] if c[2] else (1.0, 0.0, 0.0))
            I.append(key[k])
    def pack(fmt, rows): return b''.join(struct.pack(fmt, *r) for r in rows)
    bp, bn, bt = pack('<3f', P), pack('<3f', N), pack('<2f', T)
    bi = struct.pack('<%dI' % len(I), *I)
    bufs, views, off = [bp, bn, bt, bi], [], 0
    blob = b''
    for i, b in enumerate(bufs):
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(b), **({'target': 34963} if i == 3 else {'target': 34962})})
        blob += b + b'\x00' * (-len(b) % 4)
    mn = [min(p[i] for p in P) for i in range(3)]; mx = [max(p[i] for p in P) for i in range(3)]
    g = {'asset': {'version': '2.0', 'generator': 'DB Stance Lab obj2rim (from the owner\'s RAGE9 OBJ export)',
                   'extras': {'drawables': [base + '_hi.#dr'], 'axes': '(x,y,z) gta Z-up -> (-x,z,y) glTF Y-up', 'kind': 'rim', 'asset': 'rim_%d' % joaat(base)}},
         'scene': 0, 'scenes': [{'nodes': [0], 'extras': {'rim_mounts': MOUNTS}}],
         'nodes': [{'name': base + '_hi', 'children': [1, 2]},
                   {'name': 'wheel_lf_link', 'extras': {'bone_index': 0, 'tag': 0, 'hash': '92d5b7f1'}},
                   {'name': base + '_hi_dr_l0_m0_g0', 'mesh': 0}],
         'meshes': [{'name': base + '_hi_dr_l0_m0_g0', 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
         'materials': [{'name': 'rim', 'pbrMetallicRoughness': {'baseColorFactor': [0.72, 0.72, 0.74, 1], 'metallicFactor': 0.85, 'roughnessFactor': 0.3}}],
         'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': mn, 'max': mx},
                       {'bufferView': 1, 'componentType': 5126, 'count': len(N), 'type': 'VEC3'},
                       {'bufferView': 2, 'componentType': 5126, 'count': len(T), 'type': 'VEC2'},
                       {'bufferView': 3, 'componentType': 5125, 'count': len(I), 'type': 'SCALAR'}],
         'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]}
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    glb = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(blob), 0x004E4942) + blob
    name = 'rim_%d.glb' % joaat(base)
    open(os.path.join(out, name), 'wb').write(glb)
    return base, name, len(P), len(I) // 3

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for p in sys.argv[2:]: print(*convert(p, out))
