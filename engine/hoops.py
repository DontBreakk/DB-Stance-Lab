# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import challenges
import checklist
import discovery
import featurelib as fl

FEATURE = 'hoops'
SEC_TABLES = 0xe4fcc5fa
N_HOOPS = 100
FOR_100 = 90
ALL = 'basketballhoopalllocations'
COUNTIES = (('basketballhoopsmarianacounty', 'Mariana'), ('basketballhoopsvicedalecounty', 'Vice-Dale'),
            ('basketballhoopslummoxcounty', 'Lummox'), ('basketballhoopskellycounty', 'Kelly'),
            ('basketballhoopsleonardcounty', 'Leonard'))
LABEL = dict(COUNTIES)
_BY_COUNTY = {
    'basketballhoopsvicedalecounty': (0, 3, 8, 10, 14, 15, 16, 17, 18, 19, 20, 23, 25, 26, 27, 28, 29, 32, 34, 36, 42, 52, 54,
                                      55, 57, 58, 59, 62, 63, 64, 67, 69, 71, 72, 73, 74, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88,
                                      89, 94, 98),
    'basketballhoopsmarianacounty': (1, 5, 6, 9, 11, 13, 33, 35, 37, 40, 41, 43, 44, 47, 48, 60, 95, 96),
    'basketballhoopskellycounty': (4, 7, 22, 31, 45, 50, 53, 68, 75, 77, 90, 91, 92, 93),
    'basketballhoopsleonardcounty': (12, 21, 30, 38, 46, 49, 51, 56, 61, 66, 70, 76, 78, 99),
    'basketballhoopslummoxcounty': (2, 24, 39, 65, 97),
}
COUNTY_OF = {n: q for q, ns in _BY_COUNTY.items() for n in ns}
MAP_CATEGORY = {q: fl.joaat('basketball_%s' % q[len('basketballhoops'):]) for q in _BY_COUNTY}
COUNTY_TOTALS = {q: len(ns) for q, ns in _BY_COUNTY.items()}
GAME_WRITTEN_COUNTY = {42: 'basketballhoopsvicedalecounty', 59: 'basketballhoopsvicedalecounty'}
KNOWN_COUNTY = COUNTY_OF
SCORED_ENTRY = (1, 5)
SHOTS, JUMP_SHOTS = ('timesscored', 'basketball'), ('timesscored', 'basketballshot')
LAYUPS = ('timesscored', 'basketballlayup')
STREAK = ('streakbest', 'basketballscore')
ERIS = ('challengescompleted', 'basketball')
K_UNIQUE, K_KEYS, K_TIME, K_FLAGS = fl.key('UniqueCollectibles'), fl.key('keys'), fl.key('timestampsSec'), fl.key('stateFlags')


def hoop_name(n):
    return 'basketballhoop%d' % n


def _table(t):
    s, _ = fl.walk(t, fl.CODE, fl.key(SEC_TABLES), K_UNIQUE)
    cols = {}
    for k, vs, ve in fl.members(t, s):
        if k in (K_KEYS, K_TIME, K_FLAGS):
            cols[k] = (vs, fl.typed_values(t, vs)[1])
    if len(cols) != 3 or len({len(v[1]) for v in cols.values()}) != 1:
        raise fl.FeatureError('layout_changed')
    return cols


def _hoop_index(cols):
    keys = [int(x) & fl.M32 for x in cols[K_KEYS][1]]
    pos = {k: i for i, k in enumerate(keys)}
    return {n: pos.get(fl.joaat(hoop_name(n))) for n in range(N_HOOPS)}


def _map(s):
    if not any(e[0] == discovery.SEC for e in s.ents):
        return None
    names, recs = discovery._state(s.text(discovery.SEC))
    done = set(names)
    return {q: 'complete' if h in done else (recs[h]['found'], recs[h]['bits']) if h in recs else 'not_started'
            for q, h in MAP_CATEGORY.items()}


def _map_to_complete(state, scored):
    if state is None:
        return []
    return [MAP_CATEGORY[q] for q, ns in _BY_COUNTY.items()
            if discovery.writable_collectible(state[q], MAP_CATEGORY[q]) and all(n in scored for n in ns)]


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    t = s.text(SEC_TABLES)
    cols = _table(t)
    idx = _hoop_index(cols)
    hoops = []
    for n in range(N_HOOPS):
        i = idx[n]
        entry = None if i is None else [int(cols[K_TIME][1][i]), int(cols[K_FLAGS][1][i])]
        hoops.append({'n': n, 'name': hoop_name(n), 'found': bool(st.value('hoopfound', hoop_name(n), default=False)),
                      'scored': bool(st.value('hoopscored', hoop_name(n), default=False)), 'table': entry,
                      'county': LABEL[COUNTY_OF[n]]})
    counters = {}
    for kind in ('hoopfound', 'hoopscored'):
        flag = 'found' if kind == 'hoopfound' else 'scored'
        c = {'all': st.value(kind, ALL)}
        per = {}
        for q, label in COUNTIES:
            c[label] = st.value(kind, q)
            per[label] = sum(1 for x in hoops if x[flag] and COUNTY_OF[x['n']] == q)
        n_true = sum(1 for x in hoops if x[flag])
        c['consistent'] = c['all'] == n_true and c['all'] == sum(c[label] or 0 for _, label in COUNTIES)
        c['countiesMatchMap'] = all(c[label] == per[label] for _, label in COUNTIES)
        counters[flag] = c
    scored = counters['scored']['all']
    mp = _map(s)
    todo = _map_to_complete(mp, {x['n'] for x in hoops if x['scored']})
    return {'feature': FEATURE, 'hoops': hoops,
            'found': sum(1 for x in hoops if x['found']), 'scored': sum(1 for x in hoops if x['scored']), 'total': N_HOOPS,
            'possible': [x['n'] for x in hoops if not (x['found'] and x['scored'])],
            'counters': counters, 'countyTotals': {LABEL[q]: n for q, n in COUNTY_TOTALS.items()},
            'checklist': {'label': 'BASKETBALL HOOPS', 'value': scored, 'of': FOR_100},
            'percent': st.value('totalprogressmade', ALL),
            'countyKnown': sorted(COUNTY_OF), 'countySource': 'public hoop maps (likely); 42 and 59 checked against the save',
            'map': None if mp is None else {
                LABEL[q]: {'category': fl.hexid(MAP_CATEGORY[q]), 'state': v if isinstance(v, str) else 'partial',
                           'bits': None if isinstance(v, str) else list(v),
                           'confirmed': MAP_CATEGORY[q] not in discovery.UNCONFIRMED or not isinstance(v, str)}
                for q, v in mp.items()},
            'mapToComplete': len(todo),
            'shots': {'shots': st.value(*SHOTS), 'jumpShots': st.value(*JUMP_SHOTS), 'layups': st.value(*LAYUPS),
                      'streak': st.value(*STREAK), 'floor': sum(1 for x in hoops if x['scored'])},
            'eris': st.value(*ERIS),
            'risk': 'medium',
            'notes': ['Scoring every hoop gives the 100% checklist row (90 needed), the all-hoops total and every county total.',
                      "Each hoop's county comes from public hoop maps (they agree with each other and with the two hoops the "
                      'game recorded); the county totals 49/18/14/14/5 are confirmed by an independent guide.',
                      'A county whose hoops are all scored gets its map category completed (the hoop markers '
                      'stayed on the map without it). Kelly, Leonard and Lummox only once the game has made theirs.']}


def apply(b, choice):
    choice = choice or {}
    want = choice.get('hoops', 'all')
    if want != 'all' and (isinstance(want, (str, bytes)) or not hasattr(want, '__iter__')):
        raise fl.FeatureError('bad_request')
    nums = list(range(N_HOOPS)) if want == 'all' else sorted({int(x) for x in want})
    if any(not 0 <= n < N_HOOPS for n in nums):
        raise fl.FeatureError('unknown_hoop')
    mode = choice.get('county_counters', 'update')
    if mode not in ('update', 'skip'):
        raise fl.FeatureError('bad_request')
    map_mode = choice.get('map', 'complete')
    if map_mode not in ('complete', 'skip'):
        raise fl.FeatureError('bad_request')
    do_score = choice.get('scored', True)
    shots_mode = choice.get('shots', 'floor')
    eris = choice.get('eris', True)
    if shots_mode not in ('floor', 'skip') or not isinstance(eris, bool):
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    new_found = [n for n in nums if not st.value('hoopfound', hoop_name(n), default=False)]
    new_scored = [n for n in nums if do_score and not st.value('hoopscored', hoop_name(n), default=False)]
    scored = {n for n in range(N_HOOPS) if st.value('hoopscored', hoop_name(n), default=False)} | set(new_scored)
    extras = _scoring_plan(st, len(scored), shots_mode, eris)
    if not new_found and not new_scored and not extras:
        return _complete_map(b, scored, map_mode, [])
    log, moved = [], {}

    def put(kind, q, new, label):
        old = st.value(kind, q)
        st.set(kind, q, new, label)
        moved[(fl.joaat(kind), fl.joaat(q), fl.joaat('story000'))] = (old, new)

    for kind, new in (('hoopfound', new_found), ('hoopscored', new_scored)):
        for n in new:
            if not st.set(kind, hoop_name(n), True, '%s %d' % (kind, n)):
                raise fl.FeatureError('layout_changed')
        if not new:
            continue
        put(kind, ALL, st.value(kind, ALL) + len(new), kind + ': all locations')
        if mode == 'skip':
            log.append({'what': 'county_counters_skipped', 'kind': kind, 'hoops': len(new)})
            continue
        by_county = {}
        for n in new:
            by_county[COUNTY_OF[n]] = by_county.get(COUNTY_OF[n], 0) + 1
        for q, add in sorted(by_county.items()):
            put(kind, q, st.value(kind, q) + add, '%s: %s hoops' % (kind, LABEL[q]))
    if new_scored:
        st.set('totalprogressmade', ALL, fl.pct32(st.value('hoopscored', ALL), FOR_100), 'Basketball hoops, part of 100% completion')
    for (base, q), new, label, exp in extras:
        old = st.value(base, q)
        if not st.set(base, q, new, label):
            raise fl.FeatureError('layout_changed')
        moved[(fl.joaat(base), fl.joaat(q), fl.joaat('story000'))] = (old, new)
        if exp:
            log.append({'what': 'hoops_experimental', 'stat': '%s.%s' % (base, q), 'from': old, 'to': new,
                        'experimental': True})
    checklist.refresh_overall(st)
    import activities2
    ct = s.text(challenges.SEC)
    ct2, tlog = activities2.mirror_trackers(ct, moved)
    if ct2 != ct:
        s.set_text(challenges.SEC, ct2)
    log += tlog
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    log += slog
    t = s.text(SEC_TABLES)
    cols = _table(t)
    idx = _hoop_index(cols)
    times, flags = list(cols[K_TIME][1]), list(cols[K_FLAGS][1])
    changed = False
    for n in new_scored:
        i = idx[n]
        if i is None:
            log.append({'what': 'table_entry_missing', 'hoop': n})
            continue
        cur = (int(times[i]), int(flags[i]))
        if cur == SCORED_ENTRY:
            continue
        if cur != (0, 0):
            log.append({'what': 'table_entry_kept', 'hoop': n, 'value': list(cur)})
            continue
        times[i], flags[i] = b'%d' % SCORED_ENTRY[0], b'%d' % SCORED_ENTRY[1]
        changed = True
        log.append({'what': 'table_entry', 'hoop': n, 'to': list(SCORED_ENTRY)})
    if changed:
        spans = []
        for k, toks in ((K_TIME, times), (K_FLAGS, flags)):
            span, old = fl.typed_values(t, cols[k][0])
            if len(old) != len(toks):
                raise fl.FeatureError('verify_failed')
            spans.append((span, toks))
        for (a, e), toks in sorted(spans, key=lambda x: -x[0][0]):
            t = t[:a] + b','.join(toks) + t[e:]
        s.set_text(SEC_TABLES, t)
    return _complete_map(s.build(), scored, map_mode, log)


def _scoring_plan(st, n_scored, shots_mode, eris):
    out = []
    shots, jump, streak = st.value(*SHOTS), st.value(*JUMP_SHOTS), st.value(*STREAK)
    if shots_mode == 'floor' and n_scored and isinstance(shots, int) and isinstance(jump, int) and shots < n_scored:
        add = n_scored - shots
        out.append((SHOTS, shots + add, 'Basketball: shots', False))
        out.append((JUMP_SHOTS, jump + add, 'Basketball: jump shots', False))
    if shots_mode == 'floor' and n_scored and isinstance(streak, int) and streak < 1:
        out.append((STREAK, 1, 'Basketball: best streak', False))
    if eris and n_scored >= N_HOOPS and st.value(*ERIS) is False:
        out.append((ERIS, True, 'Basketball: Eris challenge complete', False))
    return out


def _complete_map(b, scored, mode, log):
    if mode == 'skip':
        return b, log
    todo = _map_to_complete(_map(fl.Save(b)), scored)
    if not todo:
        return b, log
    out, dlog = discovery.complete_collectible(b, todo)
    return out, log + dlog
