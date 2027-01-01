"""Does every option the app offers match the engine and the game's own tables? Read only; no save, no network.

    .venv/Scripts/python.exe -B tools/check_options.py      (from the project folder, needs node)

For every car: each part the editor can offer goes through the check the writer uses (_check_mods), each stance number shown is
compared with the value the game stores for that word (ui/fitwords.json), and every height and lift the sliders and 3D handles can
stop at is solved into words and put through the same check. Exit code 1 on any mismatch.
"""
import collections, json, multiprocessing, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT)]
import garage as g          # noqa: E402
gm, hexid = g.gmods, g.fl.hexid
RIDE = ('ride_height', 'ride_height_front', 'ride_height_rear')


def check(mh, pairs, what, bad, count):
    count[what] += 1
    try:
        g._check_mods(mh, pairs)
    except Exception as e:                                   # noqa: BLE001 - any refusal is the finding
        bad.append((what, g.MODELS[mh]['label'], pairs, getattr(e, 'code', None) or repr(e)))


def parts(mh):
    """One car: every part offered, and back to stock."""
    bad, count, names = [], collections.Counter(), {}
    cat = {c['slot']: c for c in g._mod_catalogue(mh)}
    for sl, c in cat.items():
        if sl not in gm.slots(mh):
            count['drive catalogue slots (checked by their own writer)'] += 1
            continue
        for w in c['options']:
            check(mh, [(sl, int(w, 16))], 'parts offered', bad, count)
            if int(w, 16) in gm.NAME:
                names[w] = gm.NAME[int(w, 16)]
        if c['nullable'] or c['stock']:
            check(mh, [(sl, None)], 'back to stock', bad, count)
    return hexid(mh), {sl: c['options'] for sl, c in cat.items()}, names, bad, count


def rides(job):
    car, words = job
    bad, count = [], collections.Counter()
    for ws in words:
        check(int(car, 16), [(sl, tuple(int(x, 16) for x in w) if isinstance(w, list) else w and int(w, 16)) for sl, w in zip(RIDE, ws)], 'ride word sets', bad, count)
    return bad, count


def main():
    bad, count, cars, names = [], collections.Counter(), {}, {}
    with multiprocessing.Pool(min(6, max(1, (multiprocessing.cpu_count() or 2) // 2))) as pool:
        for car, slots, nm, b, c in pool.imap_unordered(parts, [m for m in g.MODELS if m not in g.HELD_BACK and gm.slots(m)], 8):
            cars[car] = slots; names.update(nm); bad += b; count.update(c)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'cat.json'
            p.write_text(json.dumps({'cars': cars, 'names': names}), encoding='utf-8')
            r = subprocess.run(['node', str(ROOT / 'tools' / 'check_options.mjs'), str(p)], capture_output=True, text=True, encoding='utf-8')
        if r.returncode:
            sys.exit(r.stderr)
        out = json.loads(r.stdout)
        for what, items in out['bad'].items():
            bad += [(what, *x) for x in items]
        count.update(out['count'])
        for b, c in pool.imap_unordered(rides, [(car, grp['words']) for grp in out['ride'] for car in grp['cars']], 4):
            bad += b; count.update(c)
    print(len(cars), 'cars')
    for k, n in sorted(count.items()):
        print(f'{n:>9,}  {k}')
    for k, l in out['note'].items():
        print(f'note: {len(l)} {k}')
    for k, n in collections.Counter(x[0] for x in bad).items():
        print(f'MISMATCH {k}: {n}')
        for x in [x for x in bad if x[0] == k][:12]:
            print('   ', *x[1:])
    print('all match' if not bad else f'{len(bad)} mismatches')
    return bool(bad)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
