# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import challenges
import checklist
import featurelib as fl

FEATURE = 'fencing'
LME = 'lifetimemoneyearned'
TP = 'totalprogressmade'
ST = 'story000'
CHARACTERS = {'lucia': 'charlucia', 'jason': 'charjason'}
LINES = {
    'narcotics': ('solddrugs', 100000, 'NARCOTICS FENCED'),
    'jewelry': ('soldjewelry', 100000, 'JEWELRY FENCED'),
    'markedbills': ('soldcash', 250000, 'MARKED BILLS FENCED'),
    'vehicles': ('soldvehicles', 200000, 'VEHICLES FENCED'),
}
LINE_ORDER = ('narcotics', 'jewelry', 'markedbills', 'vehicles')
FENCES = {'brian': 'Brian', 'donnie': 'Donnie', 'dunk': 'Dunk', 'moses': 'Moses', 'pilotpete': 'Pilot Pete',
          'randy': 'Randy', 'raul': 'Raul', 'tyrone': 'Tyrone', 'yasmani': 'Yasmani'}
BUYERS = {
    'narcotics': ('tyrone', 'yasmani', 'dunk', 'brian', 'donnie'),
    'jewelry': ('yasmani', 'dunk', 'brian', 'donnie', 'tyrone'),
    'markedbills': ('yasmani', 'tyrone', 'brian', 'donnie'),
    'vehicles': ('randy', 'moses'),
}
UNFENCED = {'vehicles'}
STORY_H = fl.joaat(ST)


def _default_fence(st, key):
    q = LINES[key][0]
    best = None
    for f in BUYERS[key]:
        v = st.value(LME, q, f) or 0
        if best is None or v > best[1]:
            best = (f, v)
    return best[0]


def _trackers(t, sources):
    out = []
    for r in challenges._records(t):
        if r['done']:
            continue
        for a, z, (bb, ii, oo) in challenges._scores(t, *r['param']):
            if oo == STORY_H and (bb, ii) in sources:
                out.append((r, a, z, (bb, ii)))
    return out


def _sources():
    src = {(fl.joaat(LME), fl.joaat(q)): q for q, _, _ in LINES.values()}
    src[(fl.joaat(LME), fl.joaat('soldfence'))] = 'soldfence'
    src[(fl.joaat(LME), 0)] = 'lifetimemoneyearned'
    src[(fl.joaat(LME), fl.joaat('buckme'))] = 'buckme'
    src[(fl.joaat('fenced'), fl.joaat('vehicle'))] = 'fenced.vehicle'
    return src


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    lines = []
    for key in LINE_ORDER:
        q, total, label = LINES[key]
        v = st.value(LME, q)
        chars = {c: st.value(LME, q, o) for c, o in CHARACTERS.items()}
        fences = {f: st.value(LME, q, f) for f in FENCES}
        pct = st.value(TP, q)
        by_fence = None if None in fences.values() or v is None else sum(fences.values())
        if by_fence is None:
            fences_ok = False
        elif key in UNFENCED:
            fences_ok = by_fence <= v
        else:
            fences_ok = by_fence == v
        lines.append({'key': key, 'label': label, 'value': v, 'of': total, 'missing': None if v is None else max(0, total - v),
                      'percent': pct, 'percentConsistent': None if pct is None or v is None else abs(pct - fl.pct32(v, total)) <= 2e-6,
                      'byCharacter': chars, 'byFence': {f: x for f, x in fences.items() if x},
                      'charactersConsistent': None not in chars.values() and v == sum(chars.values()),
                      'fencesConsistent': fences_ok,
                      'notByFence': None if by_fence is None else v - by_fence,
                      'defaultFence': _default_fence(st, key), 'buyers': list(BUYERS[key]),
                      'done': v is not None and v >= total})
    fence_total = st.value(LME, 'soldfence')
    t = s.text(challenges.SEC)
    src = _sources()
    trackers = [{'challenge': fl.hexid(r['id']), 'set': fl.hexid(r['set']), 'row': src[k], 'score': t[a:z].decode()}
                for r, a, z, k in _trackers(t, src)]
    return {'feature': FEATURE, 'lines': lines,
            'soldfence': {'value': fence_total, 'consistent': fence_total == sum(x['value'] or 0 for x in lines)},
            'earned': {'total': st.value(LME, 0), 'lucia': st.value(LME, 0, 'charlucia'), 'jason': st.value(LME, 0, 'charjason'),
                       'buckme': st.value(LME, 'buckme'), 'buckmeLucia': st.value(LME, 'buckme', 'charlucia'),
                       'buckmeJason': st.value(LME, 'buckme', 'charjason')},
            'vehiclesFencedCount': st.value('fenced', 'vehicle'), 'trackers': trackers,
            'overall': st.value(*checklist.OVERALL),
            'possible': [x['key'] for x in lines if not x['done']],
            'risk': 'medium-low',
            'notes': ['Records one fence sale per unfinished line, worth exactly what is missing, with every earnings total that a real '
                      'sale moves (category, Total Earned, Money Earned, BuckMe Earned, the fence and the character).',
                      'No money is added and no goods leave the inventory; use the money editor if you want the proceeds.',
                      'The fence defaults to the contact who already bought most of that category.']}


def apply(b, choice=None):
    choice = choice or {}
    keys = choice.get('lines', 'all')
    if keys == 'all':
        keys = list(LINE_ORDER)
    elif isinstance(keys, (str, bytes)) or not hasattr(keys, '__iter__') or set(keys) - set(LINE_ORDER):
        raise fl.FeatureError('unknown_line')
    char = choice.get('character', 'lucia')
    if char not in CHARACTERS:
        raise fl.FeatureError('bad_request')
    fences = choice.get('fences') or {}
    if not isinstance(fences, dict) or set(fences) - set(LINE_ORDER):
        raise fl.FeatureError('bad_request')
    st = fl.Stats(fl.Save(b).text(fl.STATS))
    sales = []
    for key in LINE_ORDER:
        if key not in keys:
            continue
        q, total, _ = LINES[key]
        cur = st.value(LME, q)
        if cur is None:
            raise fl.FeatureError('layout_changed')
        if cur < total:
            sales.append((key, total - cur, char, fences.get(key) or _default_fence(st, key)))
    return apply_sales(b, sales)


def apply_sales(b, sales):
    if not sales:
        return b, []
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    delta, log = {}, []

    def add(base, qual, own, n):
        delta[(base, qual, own)] = delta.get((base, qual, own), 0) + n

    for key, d, char, fence in sales:
        if key not in LINES or char not in CHARACTERS:
            raise fl.FeatureError('bad_request')
        if fence not in BUYERS[key]:
            raise fl.FeatureError('unknown_fence')
        if isinstance(d, bool) or not isinstance(d, int) or d <= 0:
            raise fl.FeatureError('bad_value')
        q, _, label = LINES[key]
        owner = CHARACTERS[char]
        for own in (ST, owner, fence):
            add(LME, q, own, d)
            add(LME, 'soldfence', own, d)
        for own in (ST, owner):
            add(LME, 0, own, d)
            add(LME, 'buckme', own, d)
        if key == 'vehicles':
            add('fenced', 'vehicle', ST, 1)
            add('fenced', 'vehicle', fence, 1)
        log.append({'what': 'sale', 'line': key, 'label': label, 'amount': d, 'fence': fence, 'character': char})
    olds = {}
    for (base, qual, own), n in delta.items():
        cur = st.value(base, qual, own)
        if cur is None:
            raise fl.FeatureError('layout_changed')
        olds[(base, qual, own)] = cur
        st.set(base, qual, cur + n, '%s.%s/%s' % (base, qual or '-', own), own)
    for key in dict.fromkeys(x[0] for x in sales):
        q, total, label = LINES[key]
        if st.row(TP, q) is None:
            raise fl.FeatureError('layout_changed')
        st.set(TP, q, fl.pct32(st.value(LME, q), total), '%s, part of 100%% completion' % label.capitalize())
    checklist.refresh_overall(st)
    t = s.text(challenges.SEC)
    src = _sources()
    changed = {}
    for (base, qual, own), n in delta.items():
        if own == ST:
            changed[(fl.joaat(base), fl.joaat(qual) if qual else 0)] = (olds[(base, qual, own)], olds[(base, qual, own)] + n)
    edits = []
    for r, a, z, k in _trackers(t, src):
        if k not in changed:
            continue
        old, new = changed[k]
        if t[a:z] != b'%d' % old:
            log.append({'what': 'tracker_kept', 'challenge': fl.hexid(r['id']), 'score': t[a:z].decode(), 'counter': old})
            continue
        edits.append((a, z, b'%d' % new))
        log.append({'what': 'tracker_score', 'challenge': fl.hexid(r['id']), 'set': fl.hexid(r['set']), 'row': src[k], 'from': old, 'to': new})
    if edits:
        for a, z, tok in sorted(edits, key=lambda x: -x[0]):
            t = t[:a] + tok + t[z:]
        s.set_text(challenges.SEC, t)
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), log + slog
