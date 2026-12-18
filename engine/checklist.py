# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import featurelib as fl

FEATURE = 'checklist'
TP = 'totalprogressmade'
ST = 'story000'
OVERALL = (TP, 0)

S_STORY, S_EXPLORE, S_DISCOVERY = 'STORY & TASKS', 'EXPLORATION & ACTIVITIES', 'DISCOVERY'


def _l(key, qual, label, section, of, weight, counter=None, grade='c', module=None, unit='count'):
    return {'key': key, 'qual': qual, 'label': label, 'section': section, 'of': of, 'weight': weight,
            'counter': counter, 'grade': grade, 'module': module, 'unit': unit}


LINES = (
    _l('story', 'story', 'STORY COMPLETION', S_STORY, None, 50, unit='percent'),
    _l('optionaltasks', 'optionaltasks', 'OPTIONAL TASKS COMPLETED', S_STORY, 100, 6, ('sidetaskscompleted', 0, ST)),
    _l('gangs', 'allgangs', 'GANG OPERATIONS CLEARED', S_STORY, 39, 3, ('ganglocationscleared', 'allgangs', ST), 'b'),
    _l('bankjobs', 'bankrobbery', 'BANK JOBS FULLY COMPLETED', S_STORY, 22, 2, (0x85209c63, 'bankrobbery', ST), 'a', 'robberies'),
    _l('paydayloans', 'paydayloanrobbery', 'PAYDAY LOAN JOBS FULLY COMPLETED', S_STORY, 7, 2, (0x85209c63, 'paydayloanrobbery', ST), 'a', 'robberies'),
    _l('smashngrabs', 'smashngrabsrobbery', "SMASH 'N' GRABS FULLY COMPLETED", S_STORY, 34, 2, (0x85209c63, 'smashngrabsrobbery', ST), 'a', 'robberies'),
    _l('stickups', 'holdupsrobbery', 'STICK UPS FULLY COMPLETED', S_STORY, 50, 2, (0x85209c63, 'holdupsrobbery', ST), 'a', 'robberies'),
    _l('narcotics', 'solddrugs', 'NARCOTICS FENCED', S_STORY, 100000, 2, ('lifetimemoneyearned', 'solddrugs', ST), 'a', 'fencing', unit='dollars'),
    _l('jewelry', 'soldjewelry', 'JEWELRY FENCED', S_STORY, 100000, 2, ('lifetimemoneyearned', 'soldjewelry', ST), 'a', 'fencing', unit='dollars'),
    _l('markedbills', 'soldcash', 'MARKED BILLS FENCED', S_STORY, 250000, 2, ('lifetimemoneyearned', 'soldcash', ST), 'a', 'fencing', unit='dollars'),
    _l('vaults', 'bankvaultrobbed', 'VAULTS HIT', S_STORY, 8, 2, ('robbedvaultsunique', 0, ST), 'a', 'robberies'),
    _l('vehiclesfenced', 'soldvehicles', 'VEHICLES FENCED', S_STORY, 200000, 2, ('lifetimemoneyearned', 'soldvehicles', ST), 'a', 'fencing', unit='dollars'),
    _l('kenton', 'soldkentontreasures', 'KENTON SETS COMPLETED', S_EXPLORE, 5, 1, ('numcollected', 'collectiblesetscompleted', ST),
       'c', 'collectibles2'),
    _l('cardsets', 'soldsportscards', 'COLLECTIBLE CARD SETS FOUND', S_EXPLORE, 15, 1, None, 'a', 'collectibles2'),
    _l('waink', 'wainklocations', 'WAiNK LOCATIONS SCANNED', S_EXPLORE, 100, 1),
    _l('underwater', 0x3c1ff692, 'UNDERWATER DISCOVERIES FOUND', S_EXPLORE, 33, 1),
    _l('magazines', 'booksandmagazines', 'MAGAZINES, BOOKS & COMICS FOUND', S_EXPLORE, 30, 1, None, 'partial', 'collectibles2'),
    _l('meditation', 'uniquemeditations', 'MEDITATION SPOTS COMPLETED', S_EXPLORE, 15, 1, ('uniquemeditations', 0, ST), 'a', 'activities'),
    _l('flamingos_or_playlists_1', 0x66d7b9dd, 'COCAINE FLAMINGOS DESTROYED or UNIQUE PLAYLISTS COMPLETED', S_EXPLORE, None, 1),
    _l('flamingos_or_playlists_2', 0x69ed6abb, 'COCAINE FLAMINGOS DESTROYED or UNIQUE PLAYLISTS COMPLETED', S_EXPLORE, None, 1),
    _l('styles', 'styles', 'DISCOVERED STYLES', S_EXPLORE, 70, 1, None, 'partial', 'collectibles2'),
    _l('races', 'uniqueraceswon', 'UNIQUE RACES WON', S_EXPLORE, 30, 1, ('uniqueraceswon', 0, ST), 'a', 'activities2'),
    _l('racechallenges', 'racechallenges', 'RACE CHALLENGE GOLD MEDALS', S_EXPLORE, 10, 1, ('numgoldmedals', 'racechallenges', ST), 'a', 'activities2'),
    _l('shootingranges', 'shootingrangegoldmedals', 'SHOOTING RANGE GOLD MEDALS', S_EXPLORE, 42, 1, ('shootingrangegoldmedals', 0, ST), 'a', 'activities2'),
    _l('videogames', 'arcadegameany', 'VIDEO GAMES PLAYED', S_EXPLORE, 4, 1, (0x40af8eca, 0, 'arcadegameany'), 'a', 'activities2'),
    _l('pool', 'pool', 'POOL OPPONENTS DEFEATED', S_EXPLORE, 5, 1, ('opponentsdefeated', 'pool', ST), 'a', 'activities2'),
    _l('minigolf', 'golfcoursescompleted', 'MINI GOLF LOCATIONS PLAYED', S_EXPLORE, 2, 1, ('golfcoursescompleted', 0, ST), 'a', 'activities2'),
    _l('hoops', 'basketballhoopalllocations', 'BASKETBALL HOOPS', S_EXPLORE, 90, 1, ('hoopscored', 'basketballhoopalllocations', ST), 'a', 'hoops'),
    _l('drones', 'droneracesroutescompleted', 'DRONE TIME TRIALS COMPLETED', S_EXPLORE, 42, 1, ('droneracesroutescompleted', 0, ST), 'a', 'activities2'),
    _l('stunts', 'totalstunts', 'STUNTS COMPLETED', S_EXPLORE, 300, 1, ('uniquestuntscompleted', 'totalstunts', ST), 'done', 'savedit.stunt_edits'),
    _l('challenges', 'challengescompleted', 'CHALLENGES COMPLETED', S_EXPLORE, 70, 1, ('challengescompleted', 0, ST), 'done', 'challenges'),
    _l('bret', 0xa49f352b, "BRET'S TARGET DECKS", S_EXPLORE, 15, 1, (0xa49f352b, 'cs_bret_vogel', ST), 'a', 'activities2'),
    _l('vehicles', 'vehiclesdiscovered', 'BASE MODEL VEHICLES', S_DISCOVERY, 200, 1, ('studied', 0x2b12592f, ST), 'a', 'vehicles_compendium'),
    _l('weapons', 'weaponsdiscovered', 'STANDARD ISSUE WEAPONS', S_DISCOVERY, 50, 1, ('studied', 0x8dc8c123, ST), 'done', 'compendium'),
    _l('animals', 'animalsdiscovered', 'ANIMALS', S_DISCOVERY, 100, 1, ('studied', 'animals', ST), 'done', 'compendium'),
)
BY_KEY = {ln['key']: ln for ln in LINES}
WEIGHTS = {ln['key']: ln['weight'] for ln in LINES}


def percent_for(key, count):
    ln = BY_KEY[key]
    if key == 'optionaltasks':
        import tasks
        return tasks.percent_for(count)
    return fl.pct32(count, ln['of'])


def overall_of(pcts):
    acc = 0.0
    for ln in LINES:
        acc = fl.f32(acc + fl.f32(fl.f32(ln['weight'] / 100.0) * fl.f32(pcts.get(ln['key']) or 0.0)))
    return acc


def percents(st):
    return {ln['key']: st.value(TP, ln['qual'], default=0.0) for ln in LINES}


def overall(st):
    return overall_of(percents(st))


def refresh_overall(st, label='100% completion (overall figure)'):
    old = st.value(*OVERALL)
    if old is None:
        return None
    new = overall(st)
    st.set(OVERALL[0], OVERALL[1], new, label)
    return old, new


def _counter(st, ln):
    if not ln['counter']:
        return None
    base, qual, owner = ln['counter']
    return st.value(base, qual, owner)


def _part_readers():
    import activities, activities2, challenges, collectibles2, compendium, fencing, gangs, hoops, robberies, savedit, tasks
    import vehicles_compendium
    return {'tasks': tasks.read, 'gangs': gangs.read, 'robberies': robberies.read, 'fencing': fencing.read,
            'collectibles': collectibles2.read, 'activities': activities.read, 'activities2': activities2.read,
            'hoops': hoops.read, 'challenges': challenges.read, 'vehicles': vehicles_compendium.read,
            'compendium': compendium.read, 'stunts': lambda b: savedit.stunts(fl.Save(b).text(fl.STATS))}


def _story(n, ln):
    import tasks
    exp = tasks.percent_for(n)
    pct = ln['percent']
    return None if pct is None else abs(exp - pct) <= 2e-6, {'storyRecords': n, 'percentFromRecords': exp}


def _optional(p, ln):
    c = p['counter']
    return None if c['value'] is None else c['value'] <= c['records'], {'counter': c['value'], 'records': c['records']}


def _gangs(p, ln):
    match = p['allGangs']['countersMatchLocations'] and all(g['countersMatchLocations'] for g in p['gangs'])
    return p['sectionsInSync'] and match, {'locationsInStep': p['sectionsInSync'], 'countersMatchLocations': match,
                                           'outOfStep': sum(1 for x in p['locations'] if not x['inSync'])}


def _robbery(key):
    def check(p, ln):
        x = next(y for y in p['lines'] if y['key'] == key)
        return x['itemsAgree'], {'counter': x['value'], 'typesMin': x['typesMin'], 'typesMax': x['typesMax'],
                                 'locationsConsistent': x['locationsConsistent']}
    return check


def _fencing(key):
    def check(p, ln):
        x = next(y for y in p['lines'] if y['key'] == key)
        return x['charactersConsistent'] and x['fencesConsistent'], {'byCharacter': x['charactersConsistent'],
                                                                      'byFence': x['fencesConsistent'],
                                                                      'notByFence': x.get('notByFence')}
    return check


def _cat(p, key):
    return next(c for c in p['categories'] if c['key'] == key)


def _kenton(p, ln):
    k = _cat(p, 'kenton')
    backed = (1 if k['doubloonPickupsOcio']['doubloons'] >= 10 else 0) + k['treasures']['found'] // 6
    n = k['counter']
    return None if n is None else n <= backed, {'counter': n, 'setsBackedByItems': backed}


def _found_bound(line_key):
    def check(p, ln):
        found, v = p['lines'][line_key]['identifiedFound'], ln['value']
        top = found + p['tables']['unidentifiedFound']
        return None if v is None else min(found, ln['of']) <= v <= top, {'value': v, 'identifiedFound': found, 'atMost': top}
    return check


def _underwater(p, ln):
    fam, v = _cat(p, 'underwater')['family146Found'], ln['value']
    return None if v is None else v <= fam, {'value': v, 'scanFamilyFound': fam}


def _meditation(p, ln):
    c = p['meditation']['counters']
    return c['consistent'], {'counter': c['unique'], 'spots': p['meditation']['done']}


def _act(key):
    def check(p, ln):
        x = next(y for y in p['lines'] if y['key'] == key)
        return x['consistent'], {'counter': x['counter'], 'items': x['done']}
    return check


def _bret(p, ln):
    x = next(y for y in p['lines'] if y['key'] == 'bret')
    decks, sold = x['done'], x['animalsSold']
    return (None if decks is None or sold is None else decks * 3 <= sold), {'decks': decks, 'animalsSoldToBret': sold}


def _hoops(p, ln):
    c = p['counters']['scored']
    return c['consistent'], {'counter': c['all'], 'scored': p['scored']}


def _stunts(p, ln):
    done = sum(g['done'] for g in p['groups'])
    return p['uniqueTotal'] == done, {'counter': p['uniqueTotal'], 'completed': done}


def _challenges(p, ln):
    return (p['counter']['consistent'] and all(c['consistent'] for c in p['categories']),
            {'counter': p['counter']['value'], 'records': p['done']})


def _vehicles(p, ln):
    return p['pagesConsistent'], {'pagesOutOfStep': [x['category'] for x in p['pages'] if not x['consistent']]}


def _compendium(group, name):
    def check(p, ln):
        c = p['counters'][group]
        return c['consistent'], {'counter': c[name], 'listedCounting': c['listedCounting'], 'listed': c['listed']}
    return check


ITEM_CHECKS = {
    'story': ('story', _story), 'optionaltasks': ('tasks', _optional), 'gangs': ('gangs', _gangs),
    'bankjobs': ('robberies', _robbery('bankjobs')), 'paydayloans': ('robberies', _robbery('paydayloans')),
    'smashngrabs': ('robberies', _robbery('smashngrabs')), 'stickups': ('robberies', _robbery('stickups')),
    'vaults': ('robberies', _robbery('vaults')),
    'narcotics': ('fencing', _fencing('narcotics')), 'jewelry': ('fencing', _fencing('jewelry')),
    'markedbills': ('fencing', _fencing('markedbills')), 'vehiclesfenced': ('fencing', _fencing('vehicles')),
    'kenton': ('collectibles', _kenton), 'underwater': ('collectibles', _underwater),
    'magazines': ('collectibles', _found_bound('magazines')), 'styles': ('collectibles', _found_bound('styles')),
    'meditation': ('activities', _meditation),
    'races': ('activities2', _act('races')), 'racechallenges': ('activities2', _act('racechallenges')),
    'shootingranges': ('activities2', _act('shootingranges')), 'videogames': ('activities2', _act('videogames')),
    'pool': ('activities2', _act('pool')), 'minigolf': ('activities2', _act('minigolf')),
    'drones': ('activities2', _act('drones')), 'bret': ('activities2', _bret),
    'hoops': ('hoops', _hoops), 'stunts': ('stunts', _stunts), 'challenges': ('challenges', _challenges),
    'vehicles': ('vehicles', _vehicles), 'weapons': ('compendium', _compendium('weapons', 'standard')),
    'animals': ('compendium', _compendium('animals', 'studied')),
}


def _items_agree(b, s, lines, parts):
    import tasks
    cache = dict(parts or {})
    readers = None
    for ln in lines:
        spec = ITEM_CHECKS.get(ln['key'])
        ln['itemsAgree'] = ln['itemsSource'] = ln['itemsDetail'] = None
        if not spec:
            continue
        part, fn = spec
        if part not in cache:
            try:
                if part == 'story':
                    cache[part] = sum(1 for _, t in tasks.records(s) if t in (1, 3))
                else:
                    readers = readers or _part_readers()
                    cache[part] = readers[part](b)
            except Exception:
                cache[part] = None
        if cache[part] is None:
            continue
        try:
            agree, detail = fn(cache[part], ln)
        except (KeyError, TypeError, IndexError, StopIteration):
            continue
        ln['itemsAgree'] = None if agree is None else bool(agree)
        ln['itemsSource'] = 'tasks' if part == 'story' else part
        ln['itemsDetail'] = detail
    return {'agree': sum(1 for x in lines if x['itemsAgree'] is True),
            'disagree': [x['key'] for x in lines if x['itemsAgree'] is False],
            'unknown': [x['key'] for x in lines if x['itemsAgree'] is None]}


def read(b, parts=None, items=True):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    lines = []
    for ln in LINES:
        pct = st.value(TP, ln['qual'])
        cnt = _counter(st, ln)
        if cnt is not None and not isinstance(cnt, bool):
            value, source = cnt, 'counter'
        elif pct is not None and ln['of']:
            value, source = int(round(pct * ln['of'] / 100.0)), 'percent'
        else:
            value, source = pct, 'percent'
        consistent = None
        if source == 'counter' and pct is not None and ln['of']:
            exp = percent_for(ln['key'], cnt)
            consistent = abs(exp - pct) <= max(2e-6, abs(pct) * 2e-7)
        base, qual, owner = ln['counter'] or (None, None, None)
        shown = min(value, ln['of']) if source == 'counter' and ln['of'] else value
        lines.append({'key': ln['key'], 'label': ln['label'], 'section': ln['section'], 'value': value, 'shown': shown, 'of': ln['of'],
                      'unit': ln['unit'], 'percent': pct, 'weight': ln['weight'], 'source': source,
                      'percentRow': 'totalprogressmade.%s/story000' % (ln['qual'] if isinstance(ln['qual'], str) else fl.hexid(ln['qual'])),
                      'counterRow': None if base is None else '%s.%s/%s' % (base if isinstance(base, str) else fl.hexid(base),
                                                                              (qual if isinstance(qual, str) else fl.hexid(qual)) if qual else '-', owner),
                      'counterMatchesPercent': consistent, 'grade': ln['grade'], 'module': ln['module'],
                      'done': bool(pct is not None and pct >= 100.0)})
    stored = st.value(*OVERALL)
    computed = overall(st)
    out = {'feature': FEATURE, 'lines': lines,
           'overall': {'label': '100% COMPLETION', 'stored': stored, 'computed': computed,
                       'consistent': stored is not None and abs(stored - computed) <= 2e-6},
           'complete': sum(1 for x in lines if x['done']), 'of': len(lines),
           'possible': [x['key'] for x in lines if x['grade'] == 'a' and not x['done']],
           'risk': 'low',
           'notes': ['The overall figure is a weighted sum of the cached line percentages (story 50%, optional tasks 6%, gangs 3%, '
                     'robberies, fencing and vaults 2% each, the rest 1% each); the game recomputes it when it saves.',
                     'Grades: a = a module completes it, b = possible but risky, c = not possible from the save, done = existing module.',
                     'Two percentages (66d7b9dd, 69ed6abb) belong to COCAINE FLAMINGOS and UNIQUE PLAYLISTS; which is which is unknown.',
                     'itemsAgree: whether the item data behind a line (records, map flags, per-item rows, lists) supports its '
                     'counter or percentage; false means the line was set without them, null that no reader can tell.']}
    if items:
        out['items'] = _items_agree(b, s, lines, parts)
    return out


def apply(b, choice=None):
    choice = choice or {'overall': 'recompute'}
    if choice.get('overall', 'recompute') != 'recompute':
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    if refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, log = st.apply()
    if not log:
        return b, []
    s.set_text(fl.STATS, txt)
    return s.build(), log
