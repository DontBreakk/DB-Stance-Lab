# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import challenges
import checklist
import compendium
import featurelib as fl

FEATURE = 'vehicles_compendium'
SEC = compendium.SEC
T_VEHICLES = compendium.T_VEHICLES
STUDIED = 'studied'
C_VEHICLES, C_BASE = 'vehicles', 0x2b12592f
FOR_100 = 200
PCT = ('totalprogressmade', 'vehiclesdiscovered')
FLAG = 1

GAME_NAMES = {'airgator': 'airboat', 'bombora': 's23', 'willard': 'transient', 'digger': 'excavator',
              'mobilityscooter': 'mobility', 'lurepredator': 'l35p', 'seashark': 'hydroblast', 'seaenchantress': 'seaenchantr',
              'dominatorbuggy': 'dominatorbu', 'supervolito': 'svolito'}


def key_of(model):
    return fl.joaat(GAME_NAMES.get(model, model))


PAGES = (
    ('Coupes', 0xee17db65, ('akane', 'arcturus', 'blista2', 'cypher', 'drafter', 'elegy', 'fr36', 'futo', 'hustler', 'lasso',
                            'paragon', 'penumbra', 'penumbraff', 'ruiner', 'schutzen', 'vectre', 'windsor2', 'zion2')),
    ('SUVs', 0x97f2e8d3, ('aleutian', 'allander', 'astron', 'baller2', 'baller8', 'cavalcade3', 'crawler', 'dorado', 'dubsta',
                          'granger', 'granger3600lx', 'gresleyxt', 'hellion', 'jubilee', 'kamacho', 'landstalker2', 'mesa',
                          'montagne', 'montagnexl', 'reblagts', 'riataclassic', 'toros', 'xls')),
    ('Pickups', 0xc82e2dbe, ('bison', 'bison1800', 'bison3800', 'bison900', 'bobcatxl', 'caracara4x4', 'contender', 'montagnepu',
                             'rancher', 'rebel', 'reclaimer', 'reclaimerclassic', 'riata', 'sandking_4dr', 'sandkingxt', 'walton',
                             'yosemite1500')),
    ('Sports', 0x9ef3195e, ('banshee', 'carbonizzare', 'comet7', 'cometretro', 'coquette', 'coquette4', 'growler', 'mambagt',
                            'neon', 'schafter3', 'sentinelclassic2', 'sultan', 'wymankitcar')),
    ('Supercars', 0x37a38f02, ('cheetah2', 'emerus', 'furia', 'infernus2', 'italirsx', 'tempesta', 'thrax', 'vitello', 'zorrusso')),
    ('Vans', 0x5f3ef66d, ('boxville', 'burrito', 'journey', 'minivan', 'moocher', 'rumpo', 'shifter', 'shuttle', 'speedo',
                          'spritz', 'trotter', 'vivanite', 'youga2', 'yougaxl')),
    ('Utility', 0x7fe14bbb, ('airtug', 'caddy', 'caddy2', 'forklift', 'golfcarthotrod', 'ripley', 'taco', 'telehandler',
                             'towtruck')),
    ('Muscle Cars', 0x797cf81e, ('buccaneer', 'chino', 'coquette2', 'declasse500', 'devanity', 'deviant', 'dominator', 'dominator7',
                                 'dominator9', 'dominatorclassic', 'ganado', 'gauntlet4', 'gauntlet5', 'hermes', 'manana', 'phoenix',
                                 'picador', 'slamvan', 'stallion', 'stanier55', 'transgressor', 'tulip', 'tulip2', 'vamos',
                                 'vigero3', 'yosemite')),
    ('Sedans', 0xb34a29b2, ('animus', 'asterope2', 'bogan', 'buffalo', 'buffalo6', 'chavosxs', 'emperor', 'feroci', 'greta',
                            'grouse', 'impaler5', 'impaler6', 'intruder', 'jugular', 'lowline', 'meritlx', 'parkland', 'pmp700',
                            'primo', 'raiden', 'schafters', 'stanier', 'stanierg2', 'sugoi', 'sungrazer', 'tailgater2', 'vstr',
                            'willard', 'woodland')),
    ('Bikes', 0x8e0937f5, ('alvinov1', 'aphid', 'avarus', 'blazer4', 'bmx', 'carbonrs', 'cliffhanger', 'cruiser', 'crusher',
                           'double', 'eboost', 'enduro', 'erode', 'esskey', 'fcr', 'lectro', 'lombike', 'manchez',
                           'mobilityscooter', 'nightblade2', 'nimbe', 'ragno', 'sanchez', 'scorcher', 'sfb1000', 'sovereign107',
                           'tribike', 'verus', 'zombieb')),
    ('Watercraft', 0x1022c6ab, ('airgator', 'azure', 'blade500', 'bombora', 'calder', 'clarion', 'cretacean', 'dibnah', 'dinghy',
                                'flatdeck', 'fortune', 'hemming', 'kayak', 'lurepredator', 'marquis', 'nepa', 'pontoon', 'rhode',
                                'seaenchantress', 'seashark', 'sedna', 'shasa', 'skivvy', 'speeder700gt', 'squalo', 'tao', 'torlan',
                                'yakuruna')),
    ('Aircraft', 0x436bbda1, ('216cstreamer', 'crake', 'dodo', 'duster', 'duster2', 'jet', 'jet2', 'mallard', 'mammatus',
                              'maverick', 'nimbus', 'seasparrow', 'shamal', 'supervolito', 'swift', 'volatus')),
)
NOT_OFFERED = dict(
    [(m, 'key weak: no name key for the model, or several game-text keys carry its display name')
     for m in ('216cstreamer', 'calder', 'swift')] +
    [(m, 'Ultimate Edition vehicle') for m in ('deviant', 'riataclassic', 'transgressor', 'wymankitcar')] +
    [('stanier55', 'pack vehicle (Vintage Vice City)')])
LIKELY = frozenset(('aleutian', 'azure', 'esskey', 'shamal', 'taco', 'woodland'))
VEHICLE_DATA = frozenset((
    'aphid', 'arcturus', 'blazer4', 'bobcatxl', 'buccaneer', 'caddy2', 'carbonrs', 'chino', 'cliffhanger', 'cometretro',
    'coquette2', 'crake', 'cretacean', 'crusher', 'declasse500', 'devanity', 'dibnah', 'dominator7', 'double', 'drafter',
    'duster', 'emerus', 'fcr', 'flatdeck', 'forklift', 'fortune', 'fr36', 'gauntlet5', 'golfcarthotrod', 'gresleyxt',
    'growler', 'hermes', 'journey', 'kamacho', 'lectro', 'mallard', 'marquis', 'mesa', 'montagnepu', 'moocher', 'nimbus',
    'penumbraff', 'pmp700', 'pontoon', 'primo', 'reclaimerclassic', 'ripley', 'sandkingxt', 'sedna', 'shuttle', 'skivvy',
    'slamvan', 'spritz', 'sungrazer', 'tao', 'telehandler', 'torlan', 'tribike', 'trotter', 'tulip2', 'verus', 'vigero3',
    'volatus', 'walton', 'windsor2', 'yosemite', 'youga2', 'yougaxl', 'zombieb'))
OTHER_PAGES = {'Emergency': (0x32f90aa2,), 'Military': (0x0085e736,), 'Trucks': (0xadeae663, 0xea384fd4),
               'Transport Vehicles': (0x8b30431d, 0x704b9a5f), 'Industrial': (0xbd646822, 0x8bd2aa53),
               'Off-Road Vehicles': (0xacc5c529, 0x7ac90154),
               'base model 865b7f60 (name unknown) and one more entry': (0x127d7901,)}
EXTRA_PAGES = (
    ('Emergency', 0x32f90aa2, 7, ('ambulance', 'ambulance2', 'brigade', 'coastguard', 'firetruk2', 'riot', 'stockade')),
    ('Military', 0x0085e736, 8, ('apc', 'buzzard', 'cargobob', 'lazer', 'patriot3', 'rhino', 'ridgway', 'valkyrie')),
    ('Trucks', 0xadeae663, 11, ('benson', 'biff', 'guardiantx2', 'hauler', 'iota', 'mb210', 'mule', 'packer', 'phantom3',
                                'rubble', 'tiptruck')),
    ('Industrial', 0xbd646822, 6, ('bulldozer', 'crane', 'digger', 'dump', 'furrowtc2350', 'tractor2')),
    ('Off-Road Vehicles', 0xacc5c529, 7, ('bandito', 'bfinjection4', 'blast', 'dominatorbuggy', 'marshall', 'outlaw', 'swamp',
                                          'wastelander')),
)
UNCOUNTED_PAGES = {'Transport Vehicles': ('airbus', 'bus2', 'coach', 'rentalbus', 'seacab')}
UNCOUNTED_KEYS = (0x7fc98542,)
CAPS = {0xee17db65: 18, 0x97f2e8d3: 23, 0xc82e2dbe: 17, 0x9ef3195e: 13, 0x37a38f02: 9, 0x5f3ef66d: 14, 0x7fe14bbb: 9,
        0x797cf81e: 25, 0xb34a29b2: 29, 0x8e0937f5: 29, 0x1022c6ab: 27, 0x436bbda1: 15}
CAPS.update({q: cap for _, q, cap, _ in EXTRA_PAGES})
PAGE_OF = {m: (cat, q) for cat, q, models in PAGES for m in models}
PAGE_OF.update({m: (cat, q) for cat, q, _, models in EXTRA_PAGES for m in models})
EXTRA_MODELS = [m for _, _, _, models in EXTRA_PAGES for m in models]
ORDER = [m for _, _, models in PAGES for m in models if m not in NOT_OFFERED] + EXTRA_MODELS
HELD_ORDER = [m for _, _, models in PAGES for m in models if m in NOT_OFFERED]
FLAGS = (1, 3)


def grade(model):
    if model in NOT_OFFERED:
        return 'held back'
    return 'likely' if model in LIKELY else 'confirmed'


def _listed(t):
    return {h for h, _ in compendium._lists(t).get(T_VEHICLES, [])}


def _studied_pages(st):
    tot = {fl.joaat('vehicles'), fl.joaat('animals'), fl.joaat('weapons'), 0x2b12592f, 0x8dc8c123, 0x4fa68fa3}
    out = {}
    for (b, q, o), (g, r) in st.where.items():
        if b == fl.joaat(STUDIED) and o == fl.joaat('story000') and q not in tot:
            out[q] = st.value(b, q)
    return out


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    listed = _listed(s.text(SEC))
    base = st.value(STUDIED, C_BASE)
    pool = [m for m in ORDER if key_of(m) not in listed]
    need = max(0, FOR_100 - (base or 0))
    take = pool[:need]
    pages = []
    for cat, q, models in PAGES:
        have = [m for m in models if key_of(m) in listed]
        missing = [m for m in models if key_of(m) not in listed and m not in NOT_OFFERED]
        pages.append({'category': cat, 'counter': fl.hexid(q), 'value': st.value(STUDIED, q), 'models': len(models),
                      'listed': len(have), 'consistent': st.value(STUDIED, q) == len(have), 'missing': missing,
                      'candidates': [{'model': m, 'key': fl.hexid(key_of(m)), 'grade': grade(m)} for m in missing],
                      'heldBack': [{'model': m, 'why': NOT_OFFERED[m]} for m in models if key_of(m) not in listed and m in NOT_OFFERED],
                      'minAdds': sum(1 for m in take if PAGE_OF[m][0] == cat)})
    extra = []
    for cat, q, cap, models in EXTRA_PAGES:
        val = st.value(STUDIED, q)
        extra.append({'category': cat, 'counter': fl.hexid(q), 'value': val, 'cap': cap, 'models': len(models),
                      'listed': sum(1 for m in models if key_of(m) in listed),
                      'missing': [m for m in models if key_of(m) not in listed]})
    held_pool = [m for m in HELD_ORDER if key_of(m) not in listed]
    allpages = _studied_pages(st)
    tools = len(compendium._lists(s.text(SEC)).get(compendium.T_EQUIPMENT, []))
    return {'feature': FEATURE, 'checklist': {'label': 'BASE MODEL VEHICLES', 'value': base, 'of': FOR_100},
            'percent': st.value(*PCT), 'studiedVehicles': st.value(STUDIED, C_VEHICLES), 'listed': len(listed),
            'pages': pages, 'extraPages': extra, 'candidates': len(pool), 'needed': need,
            'all': {'adds': len(pool) + sum(1 for k in UNCOUNTED_KEYS if k not in listed), 'held': held_pool,
                    'uncountedPages': {c: [m for m in ms if key_of(m) not in listed] for c, ms in UNCOUNTED_PAGES.items()},
                    'flag': FLAG, 'flags': list(FLAGS)},
            'min': {'adds': len(take), 'reaches': (base or 0) + len(take), 'short': need - len(take),
                    'likelyKeys': sum(1 for m in take if m in LIKELY),
                    'byPage': {p['category']: p['minAdds'] for p in pages if p['minAdds']}},
            'pageSum': {'pages': sum(allpages.values()), 'vehicles': st.value(STUDIED, C_VEHICLES), 'tools': tools,
                        'excess': sum(allpages.values()) - (st.value(STUDIED, C_VEHICLES) or 0) - tools},
            'pagesConsistent': all(p['consistent'] for p in pages),
            'possible': pool, 'risk': 'medium',
            'notes': ['Adds base models from twelve pages whose page counters match the saves exactly, with their page counters, so '
                      "'COUPES 13 / 18' and the other pages stay right. Boats, aircraft, bikes and sedans are included since round 16. "
                      'With count all it also adds the Emergency, Military, Trucks, Industrial and Off-Road pages, which the all-cars-discovered '
                      'reference saves settled, and no counter is raised past that reference value.',
                      'Keys are joaat(gameName): seen in a save (confirmed) or inferred from the game text (likely). Transport Vehicles '
                      '(two possible counters) is left out, and so are the weak-key and Ultimate Edition / pack vehicles unless held is set.',
                      'The models show as discovered but never driven. The game lists the standout vehicles (unique presets) too: 60 of them are in the reference save and are not added.']}


def apply(b, choice=None):
    choice = choice or {}
    count = choice.get('count', 'min')
    want = choice.get('models')
    held = choice.get('held', False)
    flag = choice.get('flag', FLAG)
    if not isinstance(held, bool) or flag not in FLAGS or isinstance(flag, bool):
        raise fl.FeatureError('bad_request')
    if want is not None:
        if isinstance(want, (str, bytes)) or any(m not in PAGE_OF for m in want):
            raise fl.FeatureError('unknown_model')
        if any(m in NOT_OFFERED for m in want) and not held:
            raise fl.FeatureError('not_offered')
    if not (count in ('min', 'all') or (isinstance(count, int) and not isinstance(count, bool) and count >= 0)):
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    t = s.text(SEC)
    listed = _listed(t)
    st = fl.Stats(s.text(fl.STATS))
    base = st.value(STUDIED, C_BASE)
    if base is None:
        raise fl.FeatureError('layout_changed')
    order = ORDER + (HELD_ORDER if held else [])
    pool = [m for m in order if key_of(m) not in listed and (want is None or m in want)]
    n = len(pool) if count == 'all' else (max(0, FOR_100 - base) if count == 'min' else count)
    add = pool[:n]
    keys = [key_of(m) for m in add]
    if count == 'all' and want is None:
        keys += [k for k in UNCOUNTED_KEYS if k not in listed]
    log = []
    if count == 'min' and len(add) < FOR_100 - base:
        log.append({'what': 'short_of_target', 'base': base, 'added': len(add), 'needed': FOR_100 - base})
    if not keys:
        return b, log
    t = compendium._append(t, T_VEHICLES, keys, flag)
    s.set_text(SEC, t)
    moved = {}

    def bump(q, k, label):
        old = st.value(STUDIED, q)
        if old is None:
            raise fl.FeatureError('layout_changed')
        if k:
            st.set(STUDIED, q, old + k, label)
            moved[(fl.joaat(STUDIED), fl.h(q), fl.joaat('story000'))] = (old, old + k)
        return old

    per = {}
    for m in add:
        cat, q = PAGE_OF[m]
        per[(cat, q)] = per.get((cat, q), 0) + 1
    counted = {}
    for (cat, q), k in per.items():
        old = st.value(STUDIED, q)
        if old is None:
            raise fl.FeatureError('layout_changed')
        counted[(cat, q)] = max(0, min(k, CAPS.get(q, old + k) - old))
    total = sum(counted.values())
    bump(C_VEHICLES, total, 'Vehicles discovered')
    bump(C_BASE, total, 'Base model vehicles discovered')
    for (cat, q), k in counted.items():
        bump(q, k, 'Vehicle compendium page: ' + cat)
    st.set(PCT[0], PCT[1], fl.pct32(base + total, FOR_100), 'Vehicles, part of 100% completion')
    checklist.refresh_overall(st)
    log.append({'what': 'compendium_vehicles', 'added': len(keys), 'flag': flag, 'models': add, 'counted': total,
                'uncounted': len(keys) - total, 'likelyKeys': [m for m in add if m in LIKELY],
                'pages': {cat: k for (cat, _), k in counted.items()}})
    import activities2
    ct = s.text(challenges.SEC)
    ct2, tlog = activities2.mirror_trackers(ct, moved)
    if ct2 != ct:
        s.set_text(challenges.SEC, ct2)
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), log + tlog + slog
