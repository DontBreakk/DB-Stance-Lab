# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json

import featurelib as fl

FEATURE = 'gangs'
SEC_ENTERPRISES = 0xdee848ca
SEC_DISCOVERY = 0x940e954d
OF = 39
STORY = 'story000'
K_DATA, K_GANGS, K_ID, K_STATUS = fl.key('Data'), fl.key('GangsData'), fl.key('Id'), fl.key('Status')
K_TASKS, K_TASK_RESOLVED, K_TASK_PROGRESS, K_TIP = fl.key('Tasks'), fl.key('IsResolved'), fl.key('Progress'), fl.key('TipId')
K_KNOWN = fl.key('IsKnown')
K_DISCOVERED, K_CATS, K_NAME, K_BITS = fl.key('Discovered'), '$0x713b0597', fl.key('Name'), fl.key('Discovered')
K_FLAGSTATE, K_STATEFLAGS = fl.key('FlagState'), fl.key('StateFlags')
K_ROBBED, K_RECOVERY = fl.key('RobbedTimestamp'), fl.key('RecoveryTimestamp')

ST_TIP, ST_DISCOVERED, ST_HIT, ST_CLEARED = 0x04, 0x10, 0x80, 0x800
FS_CLEARED, FS_TIP, FS_DISCOVERED = 0x80, 0x100, 0x200

GANGS = (
    ('kingfishers', fl.joaat('kingfishers'), 'Kingfishers', fl.joaat('kingfishers')),
    ('koltandassociates', fl.joaat('koltandassociates'), 'Kolt & Associates', fl.joaat('koltandassociates')),
    ('finalchapter', fl.joaat('finalchapter'), 'Final Chapter', fl.joaat('finalchapter')),
    ('san4san', fl.joaat('san4san'), 'San4San', fl.joaat('san4san')),
    ('guardiabrothers', fl.joaat('guardiabrothers'), 'Guardia Brothers', fl.joaat('guardiabrothers')),
    ('lapolillanegra', fl.joaat('lapolillanegra'), 'La Polilla Negra', fl.joaat('lapolillanegra')),
    ('m7', 0x9386ea4c, 'M7', 0x9386ea4c),
    ('ptty', 0x0f9c45d3, 'PTT Youngin$', 0x0f9c45d3),
    ('criminal', fl.joaat('criminal'), 'Other criminals', fl.joaat('othercriminals')),
)
FRONTS_CATEGORY = fl.joaat('fronts')
ALL = fl.joaat('allgangs')
CATEGORY_SIZES = {fl.joaat('kingfishers'): 3, fl.joaat('koltandassociates'): 5, fl.joaat('finalchapter'): 4,
                  fl.joaat('san4san'): 4, fl.joaat('guardiabrothers'): 3, fl.joaat('lapolillanegra'): 2, 0x9386ea4c: 2,
                  0x0f9c45d3: 3, fl.joaat('othercriminals'): 10, FRONTS_CATEGORY: 5}

LOCATIONS = (
    ('compoundkingfishersbreedingcamp', 'kingfishers', 'compound', 'Breeding Camp', 'lakeside RV park (Sunrise RV Park) on Cottonmouth Lake'),
    ('compoundkingfishersfishingshacks', 'kingfishers', 'compound', 'Fishing Shacks', 'island shacks receiving cocaine by seaplane'),
    ('compoundkingfishersseedymotel', 'kingfishers', 'compound', 'Seedy Motel', 'dilapidated motel on the edge of the wildlife preserve (Pelican Valley)'),
    ('compoundkingfishersstilthouse', 'kingfishers', 'compound', 'Stilt House', None),
    ('compoundkoltabandonedhotel', 'koltandassociates', 'compound', 'Abandoned Hotel', 'derelict hotel in Port Gellhorn'),
    ('compoundkoltandassociatesdocks', 'koltandassociates', 'compound', 'Docks', 'docks in Port Gellhorn'),
    ('compoundkoltbowlingalley', 'koltandassociates', 'compound', 'Bowling Alley', 'abandoned Kingpin Bowling alley'),
    ('compoundkoltstashhouse', 'koltandassociates', 'compound', 'Stash House', 'small house in Port Gellhorn'),
    ('compoundkoltworkvangarage', 'koltandassociates', 'compound', 'Work Van Garage', 'June Warehouse, where the pill vans are kept (Port Gellhorn)'),
    (0xe6902700, None, 'compound', 'Unnamed location', None),
    ('compoundfinalchaptercarwash', 'finalchapter', 'compound', 'Car Wash', "Hog Stars garage behind Big Joe's Car Wash, Ambrosia"),
    ('compoundfinalchapterclubhouse', 'finalchapter', 'compound', 'Clubhouse', 'large compound beyond a vehicle graveyard'),
    ('compoundfinalchaptermethfacility', 'finalchapter', 'compound', 'Meth Facility', 'rural meth facility near Bellville'),
    ('frontfinalchapterbikerbar', 'finalchapter', 'front', 'Biker Bar (front)', 'biker bar near Ambrosia / Lake Leonida'),
    ('compoundsan4sandrughouse', 'san4san', 'compound', 'Drug House', 'house in La Perle'),
    ('compoundsan4sanimportgarage', 'san4san', 'compound', 'Import Garage', 'old auto body shop in La Perle'),
    ('compoundsan4sanrecordingstudio', 'san4san', 'compound', 'Recording Studio', 'run-down recording studio in Stockyard'),
    ('compoundsan4santowerblock', 'san4san', 'compound', 'Tower Block', 'apartment complex in Rockridge'),
    ('frontsan4sanrareshoes', 'san4san', 'front', 'Rare Shoes (front)', None),
    ('compoundguardiabrothersboatyard', 'guardiabrothers', 'compound', 'Boatyard', 'boatyard on Northbrook Drive, Little Cuba'),
    ('compoundguardiabrothersdistributioncenter', 'guardiabrothers', 'compound', 'Distribution Center', 'Saber Shipping yard / industrial facility in Balsero'),
    ('compoundguardiabrothersstagingpoint', 'guardiabrothers', 'compound', 'Staging Point', 'run-down building in Little Cuba'),
    ('compoundlapolillanegrafishwarehouse', 'lapolillanegra', 'compound', 'Fish Warehouse', None),
    ('compoundlapolillanegrasafehouse', 'lapolillanegra', 'compound', 'Safe House', 'secluded, heavily fortified compound'),
    ('compoundm7junkyard', 'm7', 'compound', 'Junkyard', 'Nova Auto junkyard on the edge of Hamlet'),
    ('compoundm7weedgrow', 'm7', 'compound', 'Weed Grow', 'hydroponic tents in the woods outside Millport'),
    ('compoundpttyabandonedcommunitycenter', 'ptty', 'compound', 'Abandoned Community Center', 'Kamar Devon community center, Southside'),
    ('compoundpttyhouselockup', 'ptty', 'compound', 'House Lockup', None),
    ('compoundpttyillegalgoodsstore', 'ptty', 'compound', 'Illegal Goods Store', None),
    ('compoundcriminalcartheftring', 'criminal', 'compound', 'Car Theft Ring', None),
    ('compoundcriminaldrugkingpin', 'criminal', 'compound', 'Drug Kingpin', None),
    ('compoundcriminalecstasygarage', 'criminal', 'compound', 'Ecstasy Garage', 'ecstasy lab behind a garage door in Ocean Beach'),
    ('compoundcriminalgraffitilab', 'criminal', 'compound', 'Graffiti Lab', None),
    ('compoundcriminalindustrialweedgrow', 'criminal', 'compound', 'Industrial Weed Grow', 'factory in North Mariana County'),
    ('compoundcriminalmushroomgrow', 'criminal', 'compound', 'Mushroom Grow', 'remote farm in Frogswater'),
    ('compoundcriminalnarcoboatrunner', 'criminal', 'compound', 'Narco Boat Runner', None),
    ('compoundcriminalvehiclechopshop', 'criminal', 'compound', 'Vehicle Chop Shop', 'chop shop in a towing lot in Salton'),
    ('compoundcriminalweaponsexport', 'criminal', 'compound', 'Weapons Export', 'secure storage compound in Balsero'),
    ('frontcriminalcigarimport', 'criminal', 'front', 'Cigar Import (front)', 'back room of a liquor store in La Perle'),
    ('frontcriminalexoticanimals', 'criminal', 'front', 'Exotic Animals (front)', 'liquor store in Key Lento'),
    ('frontcriminalgasstationmeth', 'criminal', 'front', 'Gas Station Meth (front)', 'gas station in Emerald Springs'),
    (0x7fc09fac, 'criminal', 'front', 'Barbershop Drugs (front)', 'the game text has a "Barbershop Weed Front"'),
    ('bankdruthers', None, 'bank', 'Bank (Druthers)', None),
    ('bankfleecavcia', None, 'bank', 'Bank (Fleeca VCIA)', None),
)
CRACKED = {0x7fc09fac: ('frontcriminalbarbershopdrugs', 'confirmed')}
TOTALS = {'kingfishers': 3, 'koltandassociates': 5, 'm7': 2, 'lapolillanegra': 2, 'finalchapter': 4, 'san4san': 5, 'ptty': 2,
          'guardiabrothers': 3, 'criminal': 13}
MAP_NAMES = {
    'compoundkingfishersfishingshacks': (1, 'Fishing Shacks'), 'compoundkingfishersbreedingcamp': (2, 'Sunrise RV Park'),
    'compoundkingfishersseedymotel': (3, 'Manatee Motel'), 'compoundkoltbowlingalley': (4, 'Kingpin Bowling'),
    'compoundkoltworkvangarage': (5, 'June Warehouse'), 'compoundkoltabandonedhotel': (6, 'La Cascara Motel'),
    'compoundkoltandassociatesdocks': (7, 'Brooks Boatworks'), 'compoundkoltstashhouse': (8, 'Stash House'),
    'compoundm7junkyard': (9, 'M7 Compound'), 'compoundm7weedgrow': (10, 'Weed Grow'),
    'compoundlapolillanegrafishwarehouse': (11, 'Palmer Fishing Warehouse'), 'compoundlapolillanegrasafehouse': (12, 'Watson Bay Safehouse'),
    'compoundfinalchaptermethfacility': (13, 'Farm Fix Meth Lab'), 'frontfinalchapterbikerbar': (14, 'Biker Hideout'),
    'compoundfinalchaptercarwash': (15, 'Hog Stars Garage'), 'compoundfinalchapterclubhouse': (16, 'Irons Building Supply'),
    'compoundsan4sanrecordingstudio': (17, 'Sound4Sound Studio'), 'compoundsan4sandrughouse': (18, 'La Perle Trap House'),
    'frontsan4sanrareshoes': (19, 'Illegal Sneaker Trade'), 'compoundsan4sanimportgarage': (20, "JanJak's Garage"),
    'compoundsan4santowerblock': (21, 'Parlor Apartments'), 'compoundpttyhouselockup': (22, 'Southside Trap House'),
    'compoundpttyabandonedcommunitycenter': (23, 'Kamar Devon Community Center'), 'compoundguardiabrothersboatyard': (24, 'Saber Shipping Yard'),
    'compoundguardiabrothersstagingpoint': (25, 'Casa Guardia'), 'compoundguardiabrothersdistributioncenter': (26, 'Saber Shipping Facility'),
    'frontcriminalexoticanimals': (27, 'Exotic Animals Front'), 'compoundcriminalgraffitilab': (28, 'Mill Station Radar Base'),
    'compoundcriminalindustrialweedgrow': (29, 'Industrial Weed Grow'), 'compoundcriminalvehiclechopshop': (30, 'Slator Towing Inc'),
    'compoundcriminalweaponsexport': (31, 'Leonida Carrier Warehouse'), 'frontcriminalcigarimport': (32, 'Cigar Import Front'),
    'compoundcriminalcartheftring': (33, 'Chatfield Storage & Logistics'), 'compoundcriminalecstasygarage': (34, 'Ocean Beach Lab'),
    'compoundcriminaldrugkingpin': (35, 'Vespucci Mansion'), 'frontcriminalgasstationmeth': (36, 'Gas Station Meth Front'),
    'compoundcriminalmushroomgrow': (37, 'Walker Farm'), 0x7fc09fac: (38, 'Backroom Weed Front'),
    'compoundcriminalnarcoboatrunner': (39, 'Carter Mining Boathouse'),
}
NOT_COUNTED = {
    'compoundkingfishersstilthouse': ('Kingfishers Stilt House', 'Not one of the 39: no description in the game text, probably cut.'),
    0xe6902700: ('Unnamed location', 'Not one of the 39: no name in the game text.'),
    'compoundpttyillegalgoodsstore': ('Illegal Goods Store', 'Not one of the 39: Ultimate Edition bonus, not needed for 100%.'),
    'bankdruthers': ('Bank (Druthers)', 'Not a gang operation.'),
    'bankfleecavcia': ('Bank (Fleeca VCIA)', 'Not a gang operation.'),
}
_MAP = {(k if isinstance(k, int) else fl.joaat(k)): v for k, v in MAP_NAMES.items()}
_NOT = {(k if isinstance(k, int) else fl.joaat(k)): v for k, v in NOT_COUNTED.items()}

SLOTS = (0x1a4b1e08, 0x28c1baf5, 0x76fb5767, 0x8544f3fa)
B_SLOT_TAKEN, B_SLOT_ITEM = 0x0e3a164e, 0x6112a557
ITEM_LABELS = {0x6a3946ae: 'Crowex Watch', 0x0368ccbe: 'Crowex Watch', 0x15c91700: 'Custom weapon', 0x06986915: 'Custom vehicle',
               0xe5b9646b: 'Unique Variant', 0xc8134591: 'Office Safe', 0x3825210a: 'Safe', 0x15475845: 'Safe', 0x4397cd0d: 'Safe',
               0x83e256d7: 'Locked Safe', 0x5a21ff87: 'Closet Safe', 0x128d726e: 'Upstairs Safe',
               0xb0f0574a: 'Crowex Watch', 0x9654ebf3: 'Crowex Watch', 0xcf04c5b9: 'Blanc & Giroux Watch', 0xb92fdddb: 'Novak Watch',
               0x39929752: 'Office Safe', 0x691bceb2: 'Office Safe', 0x81ea3213: 'Office Safe', 0xf01ba75c: 'Office Safe',
               0x14992ded: 'Office Safe', 0x6cec4ead: 'Office Safe', 0xaf92fd7c: 'Dock Warehouse Safe',
               0xa39646d3: 'Lieutenant Room Safe', 0x03e1b604: 'Warehouse Safe', 0xb394172f: 'Garage Safe',
               0x4f219949: 'Locked Safe', 0x216552c8: 'Locked Safe', 0x214f74f7: 'Unique Truck', 0xf9b9ccb4: 'Custom vehicle',
               0x883fe265: 'Unique Variant',
               0x415c4713: 'Blanc & Giroux Watch', 0xee789964: 'Blanc & Giroux Watch', 0xf68c21a0: 'Crowex Watch',
               0x7966aa6a: 'Novak Watch'}
PER_GANG = (('discovered', 'ganglocationsdiscovered'), ('cleared', 'ganglocationscleared'), ('goodsStolen', 'valuestolen'),
            ('encounters', 'uniqueencounters'), ('membersKilled', 'kills'), ('hits', 'successfulhits'),
            ('uniqueHits', 'uniquehits'), ('itemsFound', 'uniqueitemsfound'))


def _owner(x):
    return x if isinstance(x, int) else fl.joaat(x)


def _hash(v):
    return int(v['$data'], 16) & fl.M32 if isinstance(v, dict) else v & fl.M32


def _bits(rec):
    d = rec[K_BITS]
    words = [int(w, 16) for w in d.get('$data') or []]
    v = sum(w << (32 * i) for i, w in enumerate(words))
    return bin(v).count('1'), d['$bits']


def _state(cleared, looted, discovered, tipped, registered):
    if cleared:
        return 'cleared'
    if looted:
        return 'partly looted, valuables left'
    if discovered:
        return 'discovered'
    if tipped:
        return 'tip on the map'
    if registered:
        return 'registered by the game, not discovered'
    return 'not found yet'


def hit_in_step(rec, hits, cleared):
    return (rec['hit'] == bool(hits) or (rec['hit'] and rec['cleared'] and bool(cleared))
            or (bool(hits) and not rec['hit'] and not rec['cleared'] and not cleared and bool(rec.get('recovering'))))


CLEAR_TESTED = ('NexusRisen, PS5, Dec 2026 (pull request #128): the save loads, the three places stay in step, and a '
                'second write changes nothing. Not tested: the map icons, rewards and trophies.')
TS_DISCOVERED, TS_CLEARED = 0x10, 0x800
ST_CLEAR_SET = 0x8ba
ST_TRANSIENT = 0x400
ST_UNSEEN_CLEARED = 0x200
FS_TRANSIENT = 0xc00
K_TASKS_UNLOCKED = fl.key('TasksUnlocked')
WATCH_LABELS = ('Crowex Watch', 'Blanc & Giroux Watch', 'Novak Watch')


def _clear_why(counted, cleared, discovered, rec, e, f, sync, slots):
    if cleared:
        return 'cleared'
    if not counted:
        return 'not_counted'
    if e is None:
        return 'no_record'
    if not (discovered and rec['discovered'] and e.get(K_TASKS_UNLOCKED) is True and f is not None and f & FS_DISCOVERED):
        return 'not_found'
    if not sync:
        return 'out_of_step'
    if any(sl['item'] and not sl['taken'] for sl in slots):
        return 'items_left'
    return None


def _watch_keys_found(b):
    import collectibles2 as c2
    import money
    try:
        tabs = c2._tables(fl.Save(b).text(c2.SEC))
        out = set()
        for owner, w in c2.HIDEOUT_WATCHES:
            ps = tabs['U']['pos'].get(c2.WATCHES[w] & fl.M32)
            if ps and c2._entry(tabs, 'U', ps[0])[1] in (c2.DONE, c2.RETURNED):
                out.add(owner)
        return out
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError):
        return set()


def _watch116(b, locations):
    stuck = [x for x in locations if x['clearWhy'] == 'items_left'
             and all(sl['taken'] or sl['item'] in WATCH_LABELS for sl in x['items'] if sl['item'])]
    if not stuck:
        return {}
    import hideoutwatches as hw
    try:
        owned, _ = hw._owned(b)
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        owned = None
    keys = _watch_keys_found(b)
    out = {}
    for x in stuck:
        left = [sl for sl in x['items'] if sl['item'] and not sl['taken']]
        slots = [sl['slot'] for sl in left]
        if not left:
            continue
        if owned is not None and x['owner'] in hw.LOCATION_GARMENT:
            who, name = hw.LOCATION_GARMENT[x['owner']]
            if hw.J(name) in owned.get(who, ()):
                out[x['owner']] = (slots, 'known')
                continue
        brands = {hw.BRANDS.get(sl['item']) for sl in left}
        if owned is not None and x['owner'] not in hw.LOCATION_GARMENT and None not in brands \
                and all(hw.brand_owned(owned, br) for br in brands):
            out[x['owner']] = (slots, 'brand')
        elif len(left) == 1 and x['owner'] in keys:
            out[x['owner']] = (slots, 'key')
    return out


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    ent = fl.payload(s.text(SEC_ENTERPRISES), SEC_ENTERPRISES)
    data = {e[K_ID] & fl.M32: e for e in ent[K_DATA]}
    known = {e[K_ID] & fl.M32: bool(e[K_KNOWN]) for e in ent[K_GANGS]}
    dis = fl.payload(s.text(SEC_DISCOVERY), SEC_DISCOVERY)
    done_cats = {_hash(x) for x in dis[K_DISCOVERED]}
    cats = {_hash(r[K_NAME]): r for r in dis[K_CATS]}
    flags = {_hash(e[K_NAME]): e[K_STATEFLAGS] for e in dis[K_FLAGSTATE]}

    def stat(base, qual=0, owner=STORY):
        return st.value(base, qual, owner)

    locations, sums, in_sync = [], {}, True
    for name, gang, kind, label, hint in LOCATIONS:
        o = _owner(name)
        own = name if isinstance(name, str) else (CRACKED[o][0] if o in CRACKED else fl.hexid(o))
        counted = o in _MAP
        if counted:
            order, map_name = _MAP[o]
            why = None
        else:
            order = None
            map_name, why = _NOT[o]
            hint = why + (' ' + hint if hint else '')
        discovered, cleared = stat('ganglocationdiscovered', 0, o), stat('ganglocationcleared', 0, o)
        hits, items = stat('successfulhits', 0, o), stat('uniqueitemsfound', 0, o)
        if discovered is None or cleared is None:
            raise fl.FeatureError('layout_changed')
        slots = []
        for q in SLOTS:
            taken, item = stat(B_SLOT_TAKEN, q, o), stat(B_SLOT_ITEM, q, o)
            if taken or item:
                slots.append({'slot': fl.hexid(q), 'item': ITEM_LABELS.get(item & fl.M32, fl.hexid(item)) if item else None,
                              'taken': bool(taken)})
        e = data.get(o)
        f = flags.get(o)
        status = e[K_STATUS] if e else None
        tipped = bool((status or 0) & ST_TIP) or bool((f or 0) & FS_TIP)
        rec = None
        if e:
            tasks = e.get(K_TASKS) or []
            rec = {'status': status, 'discovered': bool(status & ST_DISCOVERED), 'hit': bool(status & ST_HIT),
                   'cleared': bool(status & ST_CLEARED), 'tip': bool(status & ST_TIP),
                   'recovering': bool(e.get(K_ROBBED)) and bool(e.get(K_RECOVERY)),
                   'tasks': {'resolved': sum(1 for t in tasks if t[K_TASK_RESOLVED]), 'of': len(tasks)}}
        sync = (rec is None and not (discovered or cleared or hits)) or (
            rec is not None and rec['discovered'] == bool(discovered) and rec['cleared'] == bool(cleared)
            and hit_in_step(rec, hits, cleared))
        if f is not None:
            sync = sync and bool(f & FS_DISCOVERED) == bool(discovered) and bool(f & FS_CLEARED) == bool(cleared)
        in_sync = in_sync and sync
        why_not = _clear_why(counted, cleared, discovered, rec, e, f, sync, slots)
        locations.append({'id': fl.hexid(o), 'owner': own,
                          'nameConfidence': CRACKED[o][1] if o in CRACKED else ('known' if isinstance(name, str) else 'unknown'),
                          'gang': gang, 'kind': kind, 'label': map_name, 'mapName': map_name if counted else None,
                          'operation': label, 'counted': counted, 'countedWhy': why, 'menuOrder': order, 'hint': hint,
                          'state': _state(cleared, hits or items, discovered, tipped, e is not None),
                          'discovered': bool(discovered), 'cleared': bool(cleared), 'hits': hits, 'itemsFound': items,
                          'items': slots, 'enterprise': rec, 'mapFlags': None if f is None else '0x%x' % f, 'inSync': sync,
                          'canClear': why_not is None, 'clearWhy': why_not})
        if gang:
            g = sums.setdefault(gang, {'discovered': 0, 'cleared': 0, 'hits': 0, 'itemsFound': 0, 'uniqueHits': 0})
            g['discovered'] += bool(discovered)
            g['cleared'] += bool(cleared)
            g['hits'] += hits
            g['itemsFound'] += items
            g['uniqueHits'] += bool(hits)

    for o, (slots_left, basis) in _watch116(b, locations).items():
        x = next(x for x in locations if x['owner'] == o)
        x.update(canClear=True, clearWhy=None, watch116=slots_left, watch116Basis=basis)
    gangs = []
    for key, q, display, cat in GANGS:
        counters = {k: stat(base, q) for k, base in PER_GANG}
        if cat in cats:
            n, size = _bits(cats[cat])
            category = {'known': n, 'size': size, 'complete': False}
        elif cat in done_cats:
            category = {'known': None, 'size': None, 'complete': True}
        else:
            category = {'known': 0, 'size': None, 'complete': False}
        mine = [x for x in locations if x['gang'] == key]
        sm = sums.get(key, {})
        if category['size'] is None:
            category['sizeSeenElsewhere'] = CATEGORY_SIZES.get(cat)
        gangs.append({'key': key, 'name': display, 'qualifier': fl.hexid(q), 'known': known.get(q),
                      'counters': counters, 'mapCategory': category,
                      'page': {'OPERATIONS DISCOVERED': counters['discovered'], 'OPERATIONS CLEARED': counters['cleared'],
                               'of': TOTALS[key], 'ofSource': "the guide's 39 (PowerPyx; Kingfishers 3 seen on screen)",
                               'OPERATION GOODS STOLEN': counters['goodsStolen'],
                               'ENCOUNTERS': counters['encounters'], 'MEMBERS KILLED': counters['membersKilled']},
                      'countersMatchLocations': all(counters[k] == sm.get(k, 0) for k in ('discovered', 'cleared', 'hits', 'itemsFound', 'uniqueHits')),
                      'locations': [x['owner'] for x in mine if x['counted']],
                      'notCounted': [x['owner'] for x in mine if not x['counted']],
                      'left': [{'label': x['label'], 'state': x['state'], 'hint': x['hint']} for x in mine if x['counted'] and not x['cleared']]})
    fronts = {'known': 0, 'size': CATEGORY_SIZES[FRONTS_CATEGORY], 'complete': FRONTS_CATEGORY in done_cats}
    if FRONTS_CATEGORY in cats:
        fronts['known'], fronts['size'] = _bits(cats[FRONTS_CATEGORY])

    total = {k: stat(base, ALL) for k, base in PER_GANG}
    all_sum = {k: sum(g.get(k, 0) for g in sums.values()) for k in ('discovered', 'cleared', 'hits', 'itemsFound', 'uniqueHits')}
    cleared = total['cleared']
    pct = stat('totalprogressmade', 'allgangs')
    expected = fl.pct32(cleared or 0, OF)
    return {'feature': FEATURE,
            'checklist': {'label': 'GANG OPERATIONS CLEARED', 'value': cleared, 'of': OF, 'shown': min(cleared or 0, OF),
                          'percent': pct, 'percentExpected': expected,
                          'percentConsistent': pct is not None and abs(pct - expected) <= max(2e-6, abs(pct) * 2e-7), 'weight': 3},
            'allGangs': dict(total, hitTogether=stat('successfulhits', ALL, 'withpartner'),
                             countersMatchLocations=all(total[k] == all_sum[k] for k in all_sum)),
            'gangs': gangs,
            'frontsCategory': fronts,
            'locations': sorted(locations, key=lambda x: (not x['counted'], x['menuOrder'] or 0)),
            'counted': {'operations': sum(1 for x in locations if x['counted']),
                        'cleared': sum(1 for x in locations if x['counted'] and x['cleared']),
                        'notCounted': [{'id': x['id'], 'label': x['label'], 'why': x['countedWhy'], 'cleared': x['cleared']}
                                       for x in locations if not x['counted']]},
            'sectionsInSync': in_sync,
            'left': OF - min(cleared or 0, OF),
            'editable': False,
            'risk': 'not offered',
            'clearFound': {'risk': 'experimental', 'tested': CLEAR_TESTED,
                           'offered': [x['id'] for x in locations if x['canClear']]},
            'why': ['A clear is written in three places (stats, Enterprises, the map), and they agree in every game-written save.',
                    '23 of 44 locations have no Enterprises record; their tip, tasks and unique items are not in the save.',
                    'The unique items (custom weapons, vehicles, watches, safe cash) would never be given, and a later real '
                    'clear would count the location again.'],
            'notes': ['Each gang page reads its stats counters; the "of" total is the gang\'s number of operations among the 39 '
                      '(PowerPyx: Kingfishers 3, Kolt 5, M7 2, La Polilla Negra 2, Final Chapter 4, San4San 5, PTT 2, Guardia 3, '
                      'Other criminals 13). Kingfishers 3 is on screen at 67.5%.',
                      'Locations are listed in the game\'s menu order under their map names; the five stats owners that are '
                      'not among the 39 come last, with the reason in their hint.',
                      'Hints are from the game\'s own descriptions, matched by place words; check them in game.']}


def _clear_found(b, want):
    import checklist
    r = read(b)
    offered = {x['id']: x for x in r['locations'] if x['canClear']}
    if want == 'all':
        ids = sorted(offered)
    else:
        if not isinstance(want, list) or not all(isinstance(x, str) for x in want):
            raise fl.FeatureError('bad_request')
        ids = list(dict.fromkeys(x.lower().removeprefix('0x') for x in want))
        known = {x['id']: x for x in r['locations']}
        for i in ids:
            if i not in offered:
                x = known.get(i)
                if x is not None and x['cleared']:
                    continue
                raise fl.FeatureError('gang_not_offered', (x['label'] if x else i) + (': ' + x['clearWhy'] if x else ''))
        ids = [i for i in ids if i in offered]
    if not ids:
        return b, []
    todo = {int(i, 16): offered[i] for i in ids}
    s = fl.Save(b)

    et = s.text(SEC_ENTERPRISES)
    exp_ent = json.loads(et)
    arr = fl.walk(et, fl.CODE, fl.key(SEC_ENTERPRISES), K_DATA)[0]
    edits = []
    for (x, _), rec in zip(fl.elements(et, arr), exp_ent[fl.CODE][fl.key(SEC_ENTERPRISES)][K_DATA]):
        o = rec[K_ID] & fl.M32
        if o not in todo:
            continue
        new_st = (rec[K_STATUS] & ~(ST_TRANSIENT | ST_UNSEEN_CLEARED)) | ST_CLEAR_SET
        if new_st != rec[K_STATUS]:
            edits.append((*fl.member(et, x, K_STATUS), b'%d' % new_st))
            rec[K_STATUS] = new_st
        tasks = rec.get(K_TASKS) or []
        if tasks:
            tarr = fl.member(et, x, K_TASKS)[0]
            for (y, _), t in zip(fl.elements(et, tarr), tasks):
                if t[K_TASK_RESOLVED] is not True:
                    edits.append((*fl.member(et, y, K_TASK_RESOLVED), b'true'))
                    t[K_TASK_RESOLVED] = True
                if K_TASK_PROGRESS not in t:
                    raise fl.FeatureError('layout_changed')
                if t[K_TASK_PROGRESS] < 1:
                    edits.append((*fl.member(et, y, K_TASK_PROGRESS), b'1'))
                    t[K_TASK_PROGRESS] = 1
    for a, z, tok in sorted(edits, key=lambda e: -e[0]):
        et = et[:a] + tok + et[z:]

    dt = s.text(SEC_DISCOVERY)
    exp_dis = json.loads(dt)
    arr = fl.walk(dt, fl.CODE, fl.key(SEC_DISCOVERY), K_FLAGSTATE)[0]
    edits = []
    for (x, _), e in zip(fl.elements(dt, arr), exp_dis[fl.CODE][fl.key(SEC_DISCOVERY)][K_FLAGSTATE]):
        if _hash(e[K_NAME]) in todo:
            new_f = (e[K_STATEFLAGS] & ~FS_TRANSIENT) | FS_CLEARED
            if new_f != e[K_STATEFLAGS]:
                edits.append((*fl.member(dt, x, K_STATEFLAGS), b'%d' % new_f))
                e[K_STATEFLAGS] = new_f
    for a, z, tok in sorted(edits, key=lambda e: -e[0]):
        dt = dt[:a] + tok + dt[z:]

    st = fl.Stats(s.text(fl.STATS))
    for o, x in todo.items():
        lab = x['label']
        if not st.set('ganglocationcleared', 0, True, lab + ': cleared', o):
            raise fl.FeatureError('layout_changed')
        if (st.value('successfulhits', 0, o) or 0) < 1:
            st.set('successfulhits', 0, 1, lab + ': successful hits', o)
        for slot in x.get('watch116') or []:
            q = int(slot, 16)
            if not st.set(B_SLOT_TAKEN, q, True, lab + ': watch picked up', o):
                raise fl.FeatureError('layout_changed')
            st.set('uniqueitemsfound', 0, (st.value('uniqueitemsfound', 0, o) or 0) + 1, lab + ': items found', o)
    sums = {}
    for name, gang, *_ in LOCATIONS:
        if gang is None:
            continue
        o = _owner(name)
        g = sums.setdefault(gang, {'ganglocationsdiscovered': 0, 'ganglocationscleared': 0, 'successfulhits': 0,
                                   'uniquehits': 0, 'uniqueitemsfound': 0})
        hits = st.value('successfulhits', 0, o) or 0
        g['ganglocationsdiscovered'] += bool(st.value('ganglocationdiscovered', 0, o))
        g['ganglocationscleared'] += bool(st.value('ganglocationcleared', 0, o))
        g['successfulhits'] += hits
        g['uniquehits'] += bool(hits)
        g['uniqueitemsfound'] += st.value('uniqueitemsfound', 0, o) or 0
    total = {}
    for key, q, display, _ in GANGS:
        for base, n in sums.get(key, {}).items():
            total[base] = total.get(base, 0) + n
            cur = st.value(base, q)
            if cur is not None and cur < n:
                st.set(base, q, n, '%s: %s' % (display, base))
    for base, n in total.items():
        cur = st.value(base, ALL)
        if cur is not None and cur < n:
            st.set(base, ALL, n, 'All gangs: ' + base)
    st.set('totalprogressmade', ALL, fl.pct32(st.value('ganglocationscleared', ALL) or 0, OF),
           'Gang operations, part of 100% completion')
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    stxt, slog = st.apply()

    s.set_text(SEC_ENTERPRISES, et)
    s.set_text(SEC_DISCOVERY, dt)
    s.set_text(fl.STATS, stxt)
    out = s.build()

    s0, s1 = fl.Save(b), fl.Save(out)
    for sec in range(len(s0.secs)):
        if s0.ents[sec][0] not in (SEC_ENTERPRISES, SEC_DISCOVERY, fl.STATS) and s0.secs[sec] != s1.secs[sec]:
            raise fl.FeatureError('verify_failed')
    if json.loads(s1.text(SEC_ENTERPRISES)) != exp_ent or json.loads(s1.text(SEC_DISCOVERY)) != exp_dis:
        raise fl.FeatureError('verify_failed')
    after = {x['id']: x for x in read(out)['locations']}
    for i in ids:
        x = after[i]
        if not (x['cleared'] and x['discovered'] and x['inSync'] and x['enterprise']['cleared']
                and x['enterprise']['tasks']['resolved'] == x['enterprise']['tasks']['of']
                and not any(sl['item'] and not sl['taken'] for sl in x['items'])):
            raise fl.FeatureError('verify_failed')
    log = [{'what': 'gang_clear', 'label': 'Gang operation cleared: ' + todo[int(i, 16)]['label'], 'from': '', 'to': 'cleared',
            'id': i, 'watch116': bool(todo[int(i, 16)].get('watch116')), 'confidence': 'experimental'} for i in ids]
    return out, log + slog


def apply(b, choice=None):
    choice = choice or {}
    if not isinstance(choice, dict) or set(choice) - {'counter_only', 'clear_found', 'experimental'}:
        raise fl.FeatureError('bad_request')
    log = []
    if choice.get('clear_found') is not None:
        if choice.get('experimental') is not True:
            raise fl.FeatureError('gang_experimental_off', 'clearing gang operations is experimental')
        b, log = _clear_found(b, choice['clear_found'])
        if choice.get('counter_only') is not True:
            return b, log
    if choice.get('counter_only') is not True:
        raise fl.FeatureError('counter_only_required')
    import checklist
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    cur = st.value('ganglocationscleared', 'allgangs', STORY)
    if cur is None or st.value('totalprogressmade', 'allgangs') is None:
        raise fl.FeatureError('layout_changed')
    if cur < OF:
        st.set('ganglocationscleared', 'allgangs', OF, 'Gang operations cleared (counter only)')
    st.set('totalprogressmade', 'allgangs', fl.pct32(OF, OF), 'Gang operations, part of 100% completion')
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, clog = st.apply()
    if not clog:
        return b, log
    s.set_text(fl.STATS, txt)
    return s.build(), log + clog + [{'what': 'counter_only', 'note': 'no location was cleared; only the counter and the percentage'}]
