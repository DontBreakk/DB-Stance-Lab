"""The rims' paint zones, in the point order of the compressed rims (needs Node.js; see rimzones.mjs).

  rimzones.py fix <mm-hq.zip> <models.zip>       puts the right zone files into a pack, marked "slim"
"""
import json, os, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
base = lambda f: f.rsplit('/', 1)[-1]
is_rim = lambda f: f.startswith('rim_') and f.endswith('.glb')
is_zone = lambda f: f.startswith('wheel_') and f.endswith('.json')


def make(raw, pack, limit=0.02):
    """{zone file name: its bytes, for this pack's rims}. limit: how far a zone's area may be off"""
    zr, zp = zipfile.ZipFile(raw), zipfile.ZipFile(pack)
    files = {base(i.filename): json.loads(zr.read(i)) for i in zr.infolist() if is_zone(base(i.filename))}
    have = {base(i.filename): i for i in zp.infolist()}
    with tempfile.TemporaryDirectory() as tmp:
        for d in ('raw', 'slim'):
            os.mkdir(os.path.join(tmp, d))
        for i in zr.infolist():
            f = base(i.filename)
            if is_rim(f) and f in have:
                for d, data in (('raw', zr.read(i)), ('slim', zp.read(have[f]))):
                    with open(os.path.join(tmp, d, f), 'wb') as fh:
                        fh.write(data)
        with open(os.path.join(tmp, 'zones.json'), 'w') as fh:
            json.dump({k: v for d in files.values() for k, v in d.get('meshes', {}).items()}, fh)
        subprocess.run(['node', os.path.join(HERE, 'rimzones.mjs'), tmp, str(limit)], check=True)
        with open(os.path.join(tmp, 'out.json')) as fh:
            new = json.load(fh)
    for d in files.values():
        d['meshes'] = {k: new[k] for k in d.get('meshes', {}) if k in new}
        d['slim'] = True
    zr.close()
    zp.close()
    return {f: json.dumps(d, separators=(',', ':')).encode() for f, d in files.items()}


def fix(raw, pack):
    new = make(raw, pack)
    with zipfile.ZipFile(pack) as z, zipfile.ZipFile(pack + '.part', 'w') as zo:
        for i in z.infolist():
            if i.is_dir():
                continue
            zo.writestr(zipfile.ZipInfo(i.filename, i.date_time), new.get(base(i.filename)) or z.read(i), i.compress_type, 6 if i.compress_type else None)
    os.replace(pack + '.part', pack)
    print('%d zone files put right in %s' % (len(new), pack))


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 3 or a[0] != 'fix':
        raise SystemExit(__doc__)
    fix(a[1], a[2])
