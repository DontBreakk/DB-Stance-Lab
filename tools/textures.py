"""The game's pictures as TTPF Studio writes them (needs Pillow and numpy; used by fromexport.py).

  textures.py check                               compares every unpacked file with the pictures the original library has
  textures.py list <report.json of a pack>        which .ttpf files hold the pictures that pack still lacks

TTPF Studio unpacks <name>.ttpf into a folder <name> beside it, tex_<number>_<format>_<size>.png. The number is the picture's
place in the file's own list of ids (64 bits, sorted): 265 of the 272 pictures the original library shares with
ttdb_vehicles.ttpf came out the same that way, the other 7 are transparent or of another size.
"""
import array, io, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refs  # noqa: E402

FOLDER = os.path.join(refs.REF, 'ttdb')
SIDE = 512          # a pack picture's longest side


def ids(path):
    """A .ttpf file's picture ids, in its own order: the longest rising run of numbers near its start. The list starts on a
    16 byte boundary; a run that starts 8 bytes earlier took in the number before it (ttdb_props_0_3 and 3_3)."""
    q = array.array('Q')
    with open(path, 'rb') as f:
        q.frombytes(f.read(1 << 21))
    best, a = (0, 0), 0
    for i in range(1, len(q) + 1):
        if i == len(q) or q[i] <= q[i - 1]:
            if i - a > best[0]:
                best = (i - a, a)
            a = i
    a, end = best[1] + best[1] % 2, best[1] + best[0]
    return ['%016x' % x for x in q[a:end]]


def files():
    return sorted(os.path.join(r, f) for r, _, fs in os.walk(FOLDER) for f in fs if f.endswith('.ttpf'))


def folder(path):
    """Where that file was unpacked: a folder of its name, or ui_files for ttdb_ui.ttpf."""
    d = path[:-5]
    if not os.path.isdir(d):
        d = os.path.join(os.path.dirname(d), re.sub('^ttdb_', '', os.path.basename(d)) + '_files')
    return d


def exported():
    """{picture id: its .png} for everything unpacked so far."""
    out = {}
    for p in files():
        d = folder(p)
        if not os.path.isdir(d):
            continue
        t = ids(p)
        for f in os.listdir(d):
            m = re.fullmatch(r'tex_(\d+)_.*[.]png', f)
            if m and int(m[1]) < len(t):
                out.setdefault(t[int(m[1])], os.path.join(d, f))
    return out


def load(path, use):
    """One picture as the pack keeps it: at most SIDE wide, normal maps with their third channel, .jpg unless it is see-through."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert('RGBA')
    if max(im.size) > SIDE:
        k = SIDE / max(im.size)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    o = io.BytesIO()
    if use == 'n':
        a = np.asarray(im.convert('RGB')).astype(float)
        x, y = a[..., 0] / 127.5 - 1, a[..., 1] / 127.5 - 1
        a[..., 2] = (np.sqrt(np.clip(1 - x * x - y * y, 0, 1)) + 1) * 127.5
        Image.fromarray(a.round().clip(0, 255).astype('uint8')).save(o, 'JPEG', quality=92, subsampling=0)
    elif im.getextrema()[3][0] < 250:
        im.save(o, 'PNG', optimize=True)
    else:
        im.convert('RGB').save(o, 'JPEG', quality=90)
    return o.getvalue()


def shop(got):
    """{shop_rim_<word>.webp / shop_tire_<word>.webp: the picture the game's shop shows}, by shopimages.json: those pictures have
    no names in the game's files, so each was matched to its wheel or tire by its look (31 Dec 2026)."""
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image

    def one(path):
        o = io.BytesIO()
        Image.open(path).convert('RGBA').save(o, 'WEBP', quality=88, method=4)
        return o.getvalue()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shopimages.json')) as f:
        want = [(h, names) for h, names in json.load(f).items() if h in got]
    with ThreadPoolExecutor(8) as pool:
        return {'shop_%s.webp' % n.lower(): d for (_, names), d in zip(want, pool.map(one, [got[h] for h, _ in want])) for n in names}


def match(job):
    import numpy as np
    from PIL import Image
    path, use, data = job
    a, b = (np.asarray(Image.open(x).convert('RGB').resize((32, 32)), float)[..., :2 if use == 'n' else 3] for x in (io.BytesIO(data), path))
    return os.path.dirname(path), abs(a - b).mean() < 8


def check():
    """Each unpacked file against up to 120 pictures the library shares with it; a file that is out of step matches almost none."""
    import collections
    from concurrent.futures import ProcessPoolExecutor
    from fromexport import pictures
    got, by = exported(), collections.defaultdict(list)
    for (h, use), d in sorted(pictures(refs.FULL)[1].items()):
        if h in got and len(by[os.path.dirname(got[h])]) < 120:
            by[os.path.dirname(got[h])].append((got[h], use, d))
    n = collections.Counter()
    with ProcessPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
        for d, ok in ex.map(match, [j for l in by.values() for j in l], chunksize=8):
            n[d] += ok
    bad = 0
    for d, l in sorted(by.items()):
        off = len(l) >= 5 and n[d] < .7 * len(l)
        bad += off
        print('%-28s %3d of %3d the same%s' % (os.path.basename(d), n[d], len(l), '   OUT OF STEP' if off else ''))
    return bad


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        raise SystemExit(check())
    if len(sys.argv) != 3 or sys.argv[1] != 'list':
        raise SystemExit(__doc__)
    want = set(json.load(open(sys.argv[2]))['missing_pictures'])
    print(len(want), 'pictures wanted')
    for p in files():
        n = len(want & set(ids(p)))
        if n:
            print('%5d  %s%s' % (n, os.path.relpath(p, FOLDER), '' if os.path.isdir(folder(p)) else '  (not unpacked yet)'))
