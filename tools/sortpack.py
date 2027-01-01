"""Sorts a model pack into folders that say what each file is, and writes its name and hashes into every model.

  sortpack.py <pack.zip> <new pack.zip>           a sorted copy (the same file twice: in place)
  sortpack.py catalog <export folder> <pack.zip> <out.csv>     a list of the game export: name, hash, car, kind, in the pack or not

In the pack (the app finds a file by its own name, whatever folder it is in):
  mm-hq/                                          car bodies and the lists
  mm-hq/parts/<car>/<slot>/<game name>/part_<hash>.glb         car "shared": fits several cars and is named after none
  mm-hq/cargo/<slot>/<game name>/part_<hash>_<..>.glb
  mm-hq/rims|plates|tyres/..., mm-hq/pictures/{textures,surfaces,prints,decals}/, mm-hq/lists/wheels/
  mm-hq/catalog.csv                               every model on one line

In each model, asset.extras: name, hash (MurmurHash3 x64_128, first 64 bits, of the name: the game's model id), joaat (of
the name), cars, and used: [slot hash, slot name, option hash, option name] as the game's own lists have them.
"""
import collections, csv, io, json, os, re, struct, sys, time, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slimpack  # noqa: E402
from fromexport import name_id  # noqa: E402


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) * 1025 & 0xFFFFFFFF
        h ^= h >> 6
    h = h * 9 & 0xFFFFFFFF
    h ^= h >> 11
    return '%08x' % (h * 32769 & 0xFFFFFFFF)


def slug(s):
    return re.sub('[^a-z0-9]+', '_', (s or '').lower().replace("'", '')).strip('_')[:48] or 'other'


base = lambda f: f.rsplit('/', 1)[-1]


def lists(z):
    """{model: [(car, slot id, slot name, option id, option name)]}, the car names, {option id: name}."""
    use, cars, labels = collections.defaultdict(dict), {}, {}
    names = {base(i.filename): i for i in z.infolist() if not i.is_dir()}
    for car in json.loads(z.read(names['index.json']))['cars'].values():
        cars[car] = car
        o = json.loads(z.read(names[car + '.opts.json'])) if car + '.opts.json' in names else {}
        cars[car] = o.get('name') or car
        if car + '_parts.opts.json' in names:
            p = json.loads(z.read(names[car + '_parts.opts.json']))
            lab = p.get('labels') or {}
            labels.update(lab)
            for slot, options in (p.get('partGeometry') or {}).items():
                sn = (p.get('categoryNames') or {}).get(slot, '')
                for opt, g in options.items():
                    ln = lab.get(opt, '')
                    for k in ('pieces', 'inspectionPieces'):
                        for piece in g.get(k) or []:
                            use[piece['asset']].setdefault((car, slot, sn, opt, ln))
        if car + '_tuning.opts.json' in names:
            t = json.loads(z.read(names[car + '_tuning.opts.json']))
            for opt, groups in (t.get('cargoVariations') or {}).items():
                for g in groups:
                    for v in g.get('variants') or []:
                        for piece in v.get('pieces') or []:
                            if piece['asset'] not in use:
                                use[piece['asset']].setdefault((car, '', 'Cargo', opt, v.get('label') or ''))
    return {k: list(v) for k, v in use.items()}, cars, labels


def owner(name, uses, cars):
    """The car a part is named after, else the only one that has it, else 'shared'."""
    w = name.split('_')
    for n in range(len(w), 0, -1):
        if '_'.join(w[:n]) in cars:
            return '_'.join(w[:n])
    have = {u[0] for u in uses}
    return have.pop() if len(have) == 1 else 'shared'


def place(file, name, uses, cars):
    """The file's path in the pack."""
    b, ext = os.path.splitext(file)
    kind = b.split('_')[0]
    slot = slug(collections.Counter(u[2] for u in uses).most_common(1)[0][0]) if uses else 'other'
    if ext == '.glb' and kind == 'part':
        if b.count('_') == 2:
            return 'mm-hq/cargo/%s/%s/%s' % (slot, slug(name), file)
        return 'mm-hq/parts/%s/%s/%s/%s' % (owner(name, uses, cars), slot, slug(name), file)
    if ext == '.glb' and kind in ('rim', 'plate', 'tyre'):
        return 'mm-hq/%ss/%s/%s' % (kind, slug(name), file) if name else 'mm-hq/%ss/%s' % (kind, file)
    if ext == '.json' and kind == 'wheel':
        return 'mm-hq/lists/wheels/' + file
    pics = {'tex': 'textures', 'surface': 'surfaces', 'print': 'prints', 'decal': 'decals', 'shop': 'shop'}
    if ext in ('.png', '.jpg', '.webp') and kind in pics:
        return 'mm-hq/pictures/%s/%s' % (pics[kind], file)
    return 'mm-hq/' + file


def game_name(x):
    n = x.get('drawable') or next(iter(x.get('drawables') or []), '').split('.#')[0]
    return re.sub('_(hi|mid)$', '', n)


HEAD = ['File', 'Name', 'Hash', 'Joaat', 'Car', 'Slot', 'Options', 'Fits', 'Path']


def run(src, out):
    t0, z = time.time(), zipfile.ZipFile(src)
    use, cars, labels = lists(z)
    rows, wrong, seen, n = [], [], set(), 0
    with zipfile.ZipFile(out + '.part', 'w') as zo:
        for i in z.infolist():
            f = base(i.filename)
            if i.is_dir() or f == 'catalog.csv':
                continue
            data, to = z.read(i), place(f, '', [], cars)
            if f.endswith('.glb'):
                b = f[:-4]
                j, binc = slimpack.glb_read(data)
                x = j['asset'].setdefault('extras', {})
                name, uses = game_name(x), use.get(b, [])
                opt = b.split('_')[1] if b.startswith('rim_') else ''
                if not name and not b.startswith(('tyre', 'rim')):
                    name = b
                to = place(f, name, uses, cars)
                if name:
                    x.update(name=name, hash=name_id(name), joaat=joaat(name))
                if b.startswith('part_') and x['hash'] != b[5:21]:
                    wrong.append((b, name))
                fits = sorted({u[0] for u in uses})
                if fits:
                    x['cars'] = fits
                h8 = lambda v: '%08x' % int(v) if str(v).isdigit() else ''
                used = sorted({(h8(u[1]), u[2], h8(u[3]), u[4]) for u in uses})
                if opt.isdigit():
                    used = [('', 'Rims', h8(opt), labels.get(opt, ''))]
                if used:
                    x['used'] = [list(u) for u in used]
                rows.append([f, name, x.get('hash', ''), x.get('joaat', ''), to.split('/')[2] if to.startswith('mm-hq/parts/') else '',
                             ' | '.join(sorted({u[1] for u in used})), ' | '.join(sorted({u[3] or u[2] for u in used})[:12]), ' '.join(fits), to])
                data = slimpack.glb_write(j, binc)
                n += 1
            if to in seen:
                raise SystemExit('two files want ' + to)
            seen.add(to)
            zo.writestr(zipfile.ZipInfo(to, (2026, 1, 1, 0, 0, 0)), data, i.compress_type, 6 if i.compress_type else None)
        s = io.StringIO()
        w = csv.writer(s)
        w.writerow(HEAD)
        w.writerows(sorted(rows, key=lambda r: r[-1]))
        text = s.getvalue().encode('utf-8-sig')
        zo.writestr(zipfile.ZipInfo('mm-hq/catalog.csv', (2026, 1, 1, 0, 0, 0)), text, zipfile.ZIP_DEFLATED, 6)
    z.close()
    os.replace(out + '.part', out)
    with open(os.path.splitext(out)[0] + '.catalog.csv', 'wb') as fh:
        fh.write(text)
    print('%d files, %d models named, %d without a game name, %d whose hash is not their name\'s, %.0f MB, %.0f s'
          % (len(seen), n, sum(not r[1] for r in rows), len(wrong), os.path.getsize(out) / 1e6, time.time() - t0))
    for x in wrong[:10]:
        print('  ', *x)


KINDS = {'prop': 'prop', 'veh': 'vehicle, common', 'cmn': 'vehicle, common', 'veg': 'plants', 'w': 'weapon'}


def catalog(folder, pack, out):
    """The export's folders are only read by name."""
    z = zipfile.ZipFile(pack)
    use, cars, _ = lists(z)
    have = {f[5:21]: f[:-4] for f in map(base, z.namelist()) if f.startswith('part_') and f.endswith('.glb')}
    by, rows, count = collections.defaultdict(dict), [], collections.Counter()
    for h in os.listdir(folder):
        m = re.fullmatch(r'(.*?)(_hi|_mid)?', h)
        by[m[1]][m[2] or ''] = h
    for name in sorted(by):
        a = have.get(name_id(name))
        u = use.get(a, [])
        car = owner(name, u, cars)
        w = name.split('_')
        kind = 'car part' if car in cars else KINDS.get(w[0], '')
        slots = ' | '.join(sorted({x[2] for x in u if x[2]}))
        rows.append([name, name_id(name), joaat(name), kind, cars.get(car, '') if car in cars else '', w[0] if not kind else '', slots,
                     ' '.join(q[1:] or 'base' for q in ('', '_hi', '_mid') if q in by[name]), a or ''])
        count[kind or 'other'] += 1
    with open(out, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        w.writerow(['Name', 'Hash', 'Joaat', 'Kind', 'Car', 'Name group', 'Slot', 'Versions', 'File in the pack'])
        w.writerows(rows)
    print(len(rows), 'models from', sum(map(len, by.values())), 'folders:', dict(count.most_common()), '->', out)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == 'catalog':
        catalog(*a[1:])
    elif len(a) == 2:
        run(*a)
    else:
        raise SystemExit(__doc__)
