"""DB Stance Lab model pack tool (needs Node.js; gltfpack is in tools/node_modules).

  slimpack.py build <mm-hq.zip> <models.zip>      the slim pack from the full one
  slimpack.py add <models.zip> <files/folders>    put new or changed models (.glb) and their lists (.json, .webp,
                                                  .png) into the pack, compressed, and list them in its index.json
  slimpack.py one <model.glb...>                  compress models on their own, textures kept inside (for
                                                  Saves/mm-hq-extra); the originals go to an originals/ folder
  slimpack.py check <models.zip>                  every model reads, every texture it names is there

Positions and UVs stay exact floats, normals 12 bits, every node, material, skin and extras block is kept, and the
game's vertex colours (_COLOR_24/25/26) survive. Shared textures are kept once each as tex_<sha1>.png|jpg.
"""
import hashlib, json, os, struct, subprocess, sys, tempfile, threading, zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
GLTFPACK_JS = os.path.join(HERE, 'node_modules', 'gltfpack', 'cli.js')


def gltfpack_cmd():
    import shutil
    node = shutil.which('node')
    if not node:
        raise SystemExit('Node.js is needed for the model tools: install the LTS version from https://nodejs.org and try again.')
    if not os.path.isfile(GLTFPACK_JS):
        raise SystemExit('gltfpack is missing: run "npm install" in %s' % HERE)
    return [node, GLTFPACK_JS]
PACK_ARGS = ['-cc', '-kn', '-km', '-ke', '-kv', '-vpf', '-vtf', '-vn', '12', '-tr']
REN = {'_COLOR_24': 'COLOR_0', '_COLOR_25': 'COLOR_1', '_COLOR_26': 'COLOR_2'}


def glb_read(b):
    n = struct.unpack_from('<I', b, 12)[0]
    j, o = json.loads(b[20:20 + n]), 20 + n
    return j, (b[o + 8:o + 8 + struct.unpack_from('<I', b, o)[0]] if o < len(b) else b'')


def glb_write(j, binc):
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    binc += b'\0' * (-len(binc) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 20 + len(js) + (8 + len(binc) if binc else 0)) + struct.pack('<II', len(js), 0x4E4F534A) + js
    return out + (struct.pack('<II', len(binc), 0x004E4942) + binc if binc else b'')


def prepare(b, textures):
    j, binc = glb_read(b)
    for m in j.get('meshes', []):
        for p in m['primitives']:
            a = p['attributes']
            if any(k.startswith('COLOR_') for k in a):
                raise ValueError('has COLOR_ attributes already')
            for k, v in REN.items():
                if k in a:
                    a[v] = a.pop(k)
    views, drop = j.get('bufferViews', []), set()
    for im in (j.get('images', []) if textures is not None else []):
        if 'bufferView' not in im:
            continue
        v = views[im['bufferView']]
        d = binc[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        name = 'tex_%s.%s' % (hashlib.sha1(d).hexdigest()[:16], 'jpg' if im.get('mimeType') == 'image/jpeg' else 'png')
        textures.setdefault(name, d)
        drop.add(im.pop('bufferView'))
        im.pop('mimeType', None)
        im['uri'] = name
    remap, nb, nv = {}, bytearray(), []
    for i, v in enumerate(views):
        if i in drop:
            continue
        d = binc[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        nb += b'\0' * (-len(nb) % 4)
        v = dict(v, byteOffset=len(nb))
        nb += d
        remap[i] = len(nv)
        nv.append(v)
    j['bufferViews'] = nv
    for a in j.get('accessors', []):
        if 'bufferView' in a:
            a['bufferView'] = remap[a['bufferView']]
        sp = a.get('sparse')
        if sp:
            for k in ('indices', 'values'):
                sp[k]['bufferView'] = remap[sp[k]['bufferView']]
    j['buffers'] = [{'byteLength': len(nb)}]
    return glb_write(j, bytes(nb))


def finish(b):
    j, binc = glb_read(b)
    back = {v: k for k, v in REN.items()}
    for m in j.get('meshes', []):
        for p in m['primitives']:
            a = p['attributes']
            for k, v in back.items():
                if k in a:
                    a[v] = a.pop(k)
    return glb_write(j, binc)


def slim(b, tmp, textures, inside=False):
    src, dst = os.path.join(tmp, 'in.glb'), os.path.join(tmp, 'out.glb')
    with open(src, 'wb') as f:
        f.write(prepare(b, None if inside else textures))
    args = [a for a in PACK_ARGS if not (inside and a == '-tr')]
    r = subprocess.run(gltfpack_cmd() + ['-i', src, '-o', dst] + args, capture_output=True, text=True)
    if r.returncode or not os.path.isfile(dst):
        raise RuntimeError(r.stderr.strip()[-300:])
    with open(dst, 'rb') as f:
        return finish(f.read())


def build(src, out):
    zin = zipfile.ZipFile(src)
    items = [i for i in zin.infolist() if not i.is_dir()]
    lock, textures, done = threading.Lock(), {}, [0, 0, 0]
    zout = zipfile.ZipFile(out + '.part', 'w')

    def put(name, data, deflate):
        with lock:
            zout.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED, 6 if deflate else None)

    def work(i):
        name = i.filename.rsplit('/', 1)[-1]
        with lock:
            b = zin.read(i)
        if name.endswith('.glb'):
            tex = {}
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    data = slim(b, tmp, tex)
                except Exception as e:
                    print('  kept as is: %s (%s)' % (name, e), flush=True)
                    data, tex = b, {}
            with lock:
                for k, v in tex.items():
                    if k not in textures:
                        textures[k] = len(v)
                        zout.writestr(zipfile.ZipInfo('mm-hq/' + k, (2026, 1, 1, 0, 0, 0)), v, zipfile.ZIP_STORED)
        else:
            data = b
        put('mm-hq/' + name, data, name.endswith(('.json', '.glb')))
        with lock:
            done[0] += 1
            done[1] += len(b)
            done[2] += len(data)
            if done[0] % 50 == 0:
                print('%d/%d  %.0f MB -> %.0f MB' % (done[0], len(items), done[1] / 1e6, done[2] / 1e6), flush=True)

    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) - 1)) as ex:
        list(ex.map(work, items))
    zout.close()
    os.replace(out + '.part', out)
    print('done: %d files, %d textures (%.0f MB), %s is %.0f MB' % (len(items), len(textures), sum(textures.values()) / 1e6,
                                                                    out, os.path.getsize(out) / 1e6))
    import rimzones
    rimzones.fix(src, out)


def _index_add(ix_bytes, names):
    ix = json.loads(ix_bytes)
    have = set(ix.get('files') or [])
    ix['files'] = list(ix.get('files') or []) + sorted(n for n in names if n not in have)
    return json.dumps(ix, separators=(',', ':')).encode()


def add(pack, paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += [os.path.join(r, f) for r, _, fs in os.walk(p) for f in fs]
        else:
            files.append(p)
    files = [f for f in files if f.lower().endswith(('.glb', '.json', '.webp', '.png'))]
    if not files:
        raise SystemExit('No .glb, .json, .webp or .png files given.')
    zin = zipfile.ZipFile(pack)
    have = {i.filename.rsplit('/', 1)[-1]: i for i in zin.infolist() if not i.is_dir()}
    new, textures = {}, {}
    for f in files:
        name = os.path.basename(f).lower()
        b = open(f, 'rb').read()
        if name.endswith('.glb'):
            with tempfile.TemporaryDirectory() as tmp:
                b = slim(b, tmp, textures)
        new[name] = b
        print('%s %s (%.1f MB)' % ('replaced' if name in have else 'added', name, len(b) / 1e6), flush=True)
    for k, v in textures.items():
        if k not in have:
            new[k] = v
    added = [n for n in new if n.endswith('.glb') and n not in have]
    if added and 'index.json' in have:
        new['index.json'] = _index_add(zin.read(have['index.json']), added)
    tmpzip = pack + '.part'
    with zipfile.ZipFile(tmpzip, 'w') as zout:
        for name, info in have.items():
            if name in new:
                continue
            zi = zipfile.ZipInfo(info.filename, info.date_time)
            zi.compress_type = info.compress_type
            with zin.open(info) as src, zout.open(zi, 'w') as dst:
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    dst.write(chunk)
        for name, data in new.items():
            deflate = name.endswith(('.json', '.glb'))
            at = have[name].filename if name in have else 'mm-hq/' + name       # new ones: sortpack.py puts them away
            zout.writestr(zipfile.ZipInfo(at, (2026, 1, 1, 0, 0, 0)), data,
                          zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED, 6 if deflate else None)
    zin.close()
    os.replace(tmpzip, pack)
    print('done: %d files into %s (%.0f MB)' % (len(new), pack, os.path.getsize(pack) / 1e6))


def one(paths):
    for p in paths:
        if not p.lower().endswith('.glb'):
            print('skipped (not a .glb): %s' % p)
            continue
        b = open(p, 'rb').read()
        with tempfile.TemporaryDirectory() as tmp:
            out = slim(b, tmp, {}, inside=True)
        keep = os.path.join(os.path.dirname(os.path.abspath(p)), 'originals')
        os.makedirs(keep, exist_ok=True)
        orig = os.path.join(keep, os.path.basename(p))
        if not os.path.exists(orig):
            os.replace(p, orig)
        with open(p, 'wb') as f:
            f.write(out)
        print('%s: %.1f MB -> %.1f MB (original in originals/)' % (os.path.basename(p), len(b) / 1e6, len(out) / 1e6))


def check(pack):
    z = zipfile.ZipFile(pack)
    names = {i.filename.rsplit('/', 1)[-1] for i in z.infolist() if not i.is_dir()}
    bad, n = [], 0
    for i in z.infolist():
        name = i.filename.rsplit('/', 1)[-1]
        if not name.endswith('.glb'):
            continue
        n += 1
        try:
            j, _ = glb_read(z.read(i))
            for im in j.get('images', []):
                if 'uri' in im and im['uri'] not in names:
                    bad.append('%s: texture %s missing' % (name, im['uri']))
        except Exception as e:
            bad.append('%s: %s' % (name, e))
    ix = json.loads(z.read([i for i in z.infolist() if i.filename.endswith('index.json')][0]))
    missing = [f for f in ix.get('files') or [] if f.endswith('.glb') and f not in names]
    for line in bad[:50]:
        print('BAD ' + line)
    print('%d models checked, %d problems, %d listed in index.json but not in the pack' % (n, len(bad), len(missing)))
    return not bad


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0].endswith('.zip') and a[1].endswith('.zip'):
        build(*a)
    elif len(a) == 3 and a[0] == 'build':
        build(a[1], a[2])
    elif len(a) >= 3 and a[0] == 'add':
        add(a[1], a[2:])
    elif len(a) >= 2 and a[0] == 'one':
        one(a[1:])
    elif len(a) == 2 and a[0] == 'check':
        sys.exit(0 if check(a[1]) else 1)
    else:
        raise SystemExit(__doc__)
