"""Where the owner's game files are: gta-ref-source beside this repo (or the folder in STANCELAB_REF).

  refs.py gather            moves every model the pack's lists name out of "* - Models", "* - Moving Models" and "requested" into
                            gta-ref-source/models, and writes what went where into models-moved.csv
  refs.py undo              puts them back
"""
import csv, json, os, re, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
REF = os.environ.get('STANCELAB_REF') or os.path.join(os.path.dirname(REPO), 'gta-ref-source')
MODELS = os.path.join(REF, 'models')            # the game export's folders, one per model
FULL = os.path.join(REF, 'mm-hq.zip')           # the original library, never changed
BASE = os.path.join(REF, 'models-full.zip')     # the pack new models are added to, never changed
DIST = os.path.join(REPO, 'dist', 'models.zip')     # what the pack tools write
LOG = os.path.join(REF, 'models-moved.csv')
stem = lambda n: re.sub(r'_(hi|mid)$', '', n)


def exports():
    return [os.path.join(REF, d) for d in sorted(os.listdir(REF)) if re.search(r' - (Moving )?Models$|^requested$', d) and os.path.isdir(os.path.join(REF, d))]


def needed(names):
    """{export folder name: what it is} for every model the pack's lists name, in all its detail levels."""
    from fromexport import name_id
    from sortpack import joaat
    ids, rims, cars = set(), set(), set()
    with zipfile.ZipFile(FULL) as z:
        for i in z.infolist():
            f = i.filename.rsplit('/', 1)[-1]
            if f.endswith('.json'):
                t = z.read(i).decode('utf-8', 'replace')
                ids |= set(re.findall(r'"(?:part|plate|tyre)_([0-9a-f]{16})', t))
            m = re.match(r'(?:part|plate|tyre)_([0-9a-f]{16})', f)
            if m:
                ids.add(m[1])
            elif re.fullmatch(r'rim_\d+[.]glb', f):
                rims.add(int(f[4:-4]))
            elif f.endswith('.glb'):
                cars.add(f[:-4])
    num = lambda s: joaat(s) if isinstance(joaat(s), int) else int(joaat(s), 16)
    kind = {}
    for b in {stem(n) for n in names}:
        k = 'part' if name_id(b) in ids else 'car' if b.lower() in cars else 'rim' if b.startswith('rim_') and (num(b) in rims or re.fullmatch(r'rim_[a-z]+(_\d\d)?(_[a-z]+)?_\d{3}', b)) else None
        if not k and any(name_id(b[c:]) in ids and b[c:] not in names for c in range(1, 4)):       # stray characters before the name
            k = 'part'
        if k:
            kind[b] = k
    return {n: kind[stem(n)] for n in names if stem(n) in kind}


def gather():
    where = {}
    for d in exports():
        for n in os.listdir(d):
            where.setdefault(n, d)
    need = needed(where)
    os.makedirs(MODELS, exist_ok=True)
    new, moved = not os.path.exists(LOG), {}
    with open(LOG, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['Model', 'Kind', 'Moved from'])
        for n, k in sorted(need.items()):
            to = os.path.join(MODELS, n)
            if os.path.exists(to) or not os.path.isfile(os.path.join(where[n], n, 'model.glb')):
                moved['left where it was'] = moved.get('left where it was', 0) + 1
                continue
            os.rename(os.path.join(where[n], n), to)
            w.writerow([n, k, os.path.basename(where[n])])
            moved[k] = moved.get(k, 0) + 1
    print('moved', json.dumps(moved), 'into', MODELS)


def undo():
    with open(LOG, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        a, b = os.path.join(MODELS, r['Model']), os.path.join(REF, r['Moved from'], r['Model'])
        if os.path.isdir(a) and not os.path.exists(b):
            os.rename(a, b)
    os.remove(LOG)
    print('put back', len(rows))


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    if sys.argv[1:] == ['gather']:
        gather()
    elif sys.argv[1:] == ['undo']:
        undo()
    else:
        raise SystemExit(__doc__)
