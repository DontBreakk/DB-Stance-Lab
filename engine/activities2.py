# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json

import challenges
import checklist
import featurelib as fl
import money

FEATURE = 'activities2'
ST = 'story000'
TP = 'totalprogressmade'
MEDALS = ('none', 'passed', 'bronze', 'silver', 'gold')
BRONZE, SILVER, GOLD = 2, 3, 4


def H(x):
    return fl.h(x)


ARCADE = (('arcadegamesurvivor', 'Street Trash III Dezombifier (survivor)'), ('arcadegametenebrae', 'Tenebrae Lux'),
          ('arcadegamebangforyourbuck', 'Bang for Your Buck'), ('arcadegametimejackersrewind', 'Time Jackers Rewind'))
ARCADE_ANY = 'arcadegameany'
B_GAMES_PLAYED = 0x40af8eca

RACES = (0x063f3aef, 0x138ed13e, 0x1545ad16, 0x1759b54c, 0x1cd960c4, 0x2c40df1a, 0x2df90ee6, 0x35dfe3cc, 0x3998e6ec,
         0x39ef7a77, 0x3a97b294, 0x3bc1fa0e, 0x3cb1207f, 0x40500734, 0x45ed32eb, 0x4849131c, 0x520f3da1, 0x62fc6d09,
         0x7a88f79b, 0x8a528867, 0x933828f9, 0x959544ac, 0x968b33a9, 0xa9710164, 0xaad55c3d, 0xb9dffa52, 0xba1e9b50,
         0xbc6ebba5, 0xbf54853b, 0xc84cb7ac, 0xc85c8052, 0xcd8a21a6, 0xd88ca927, 0xdc4de70d, 0xe2b74c00, 0xe9bf7da0,
         0xecd5c9f9, 0xf2f6f630, 0xf600aec8, 0xfc237a04, 0xff7f818a)
KNOWN_RACE_GROUP = {0xc85c8052: 'vcgroup',
                    0xba1e9b50: 'vcgroup',
                    0xff7f818a: 'thrillbillymudclubgroup'}
RACE_GROUPS = (('vcgroup', "Hit 'n' Run VC", 9, 'stats screen'), ('thrillbillymudclubgroup', 'Thrillbilly Mud Club', 8, 'guides'),
               ('gellhornracewaygroup', 'Gellhorn Raceway', 11, 'guides'), ('hamletboonespeedwaygroup', 'Boone Speedway', 2, 'guides'),
               ('ambrosiagroup', 'Ambrosia Raceway', 2, 'guides'), ('lcgroup', 'Animal Crackers (by elimination)', 8, 'guides'))
VC_RACES = (0x3cb1207f, 0xba1e9b50, 0xc85c8052, 0x62fc6d09, 0xc84cb7ac, 0x45ed32eb, 0xd88ca927, 0x1cd960c4, 0x35dfe3cc)
POOLS, SCRIPT_PERSISTENT = 0xba7a26ca, 0xc5c89169
K_POOL_STATES, K_CONTENT_UNLOCKS, K_CONTENT_ID, K_UNLOCK = 0x86ed7191, 0xee18971a, 0x7ba4461c, 0x98bab591
FINISHED, FIRST, SECOND, THIRD = 0x5bf7f75e, 0x6d65fff1, 0x7437b693, 0xafe8c284
PLACES = (FINISHED, FIRST, SECOND, THIRD)
VC_POOL_ID, OFFROAD_POOL_ID, DRONE_POOL_ID = 0x84f50707, 0x9ec1083f, 0x49400941
POOL_NAME = {VC_POOL_ID: 'streetracingvicecity', OFFROAD_POOL_ID: 'offroadracing', 0x5817eb3f: 'ambrosiaracing',
             0x1db1d389: 'hamletracing', DRONE_POOL_ID: 'droneracing'}
VC_CONTENT = (6334385001094751131, 521774534752102351, 3380810845478347079, 373054022393986083, 3450806930772571095,
              2413104552787650522, 5902656830207047447)
VC_SEEN = (566092368577751366, 5011198388505251623, 6317117338289436623)
VC_BEST = (0x7a5097fc, 0x46c130e2, 0xa798728b, 0x6ad2f905, 0x6fcc02f7, 0xb4c441aa, 0x13977f4f)
MUD_CONTENT = (2039622518256011525, 15059952780815541214, 17599838790851741887)
LC_POOL_ID, GELLHORN_POOL_ID = 0xbaa70621, 0xbfaffcf7
POOL_NAME.update({LC_POOL_ID: '0xbaa70621', GELLHORN_POOL_ID: '0xbfaffcf7'})
LC_CONTENT = (1094681648421568734, 4803756959253002185, 6334154882373750684, 8723286411736757189, 12844785222174220682,
              14923257305148517583, 16619870802636057607, 17826950485965497026)
GELLHORN_CONTENT = (7660754032274180637, 9957873496586276405, 17261886506930777255, 18147016645745410066)
DRONE_CONTENT = (1163508459210147995, 1716754331425774035, 2422034266142862033, 2502203678297271664, 2987341891635613877,
                 3245623245424073210, 3277325402823977906, 3595074788698139672, 4009222630886985300, 4580398722567370551,
                 4737840142326228820, 5617325072772617240, 6122829808795586478, 6658194552187445583, 7316080123798719659,
                 7649157942506458373, 7706702708421295624, 7736622654800261119, 7845405586914559530, 8895265507416000122,
                 9931926537469542900, 10083380418110073978, 10263767394970594092, 10345034225041862317, 10431818572169476472,
                 11886166755551617415, 12594597915876782517, 13012666592099674708, 13946561086815070901, 14537737927332708980,
                 14538752662784227524, 14565366614580968110, 15479714731465648072, 15819034633334701199, 16096841646190469877,
                 16356955947128518407, 16414351112416071311, 16924352811930129004, 17046565026509348994, 17568704474716786733,
                 17804061271434865126, 17844829280311175416)
PASSED_BRONZE = 0x9d6d8fb4
DRONE_PLACES = (FINISHED, PASSED_BRONZE)
RACE_CONTENT = ((VC_POOL_ID, POOL_NAME[VC_POOL_ID], "Hit 'n' Run VC", VC_CONTENT + VC_SEEN),
                (OFFROAD_POOL_ID, POOL_NAME[OFFROAD_POOL_ID], 'Thrillbilly Mud Club', MUD_CONTENT),
                (LC_POOL_ID, POOL_NAME[LC_POOL_ID], 'Animal Crackers', LC_CONTENT),
                (GELLHORN_POOL_ID, POOL_NAME[GELLHORN_POOL_ID], 'Gellhorn Raceway', GELLHORN_CONTENT))
RACE_POOL = {x[0]: x for x in RACE_CONTENT}
DRONE_RECORDS = (DRONE_POOL_ID, POOL_NAME[DRONE_POOL_ID], 'Top Fun Drones', DRONE_CONTENT)
POOL_PLACES = {DRONE_POOL_ID: DRONE_PLACES}
PASSED_SILVER, PASSED_GOLD = 0xc9640383, 0x8e75a817
RANGE_PLACES = (FINISHED, PASSED_BRONZE, PASSED_SILVER, PASSED_GOLD)
RANGE_CONTENT = {
    0x04568609: (1266998497607000677, 6342875203752408810, 7112492926169769459, 17755525892020059654),
    0x221f58b9: (2908334972579631325, 4286371680943094641, 16522880508720091561),
    0x29599ac6: (6850977082086619714, 9192273206800276847, 13058373672855897417, 18234754049824416322),
    0x497a0275: (383217073626607894, 4093830732807198962, 9592705838641115843, 12518284252023920304),
    0x63acff42: (10557320226159751714, 16150325733209210039, 16602979514217345571, 16888870782849082784),
    0x757835cd: (1269590257762147020, 2399550262736985747, 10345690698236803592),
    0x7dd2739b: (3955991114221052024, 10223261383821064265, 14598885440337317649),
    0xb3583c6e: (3909298865207905063, 9245209368774687383, 10900087899059952685, 12599801405407404151),
    0xb4f50292: (1541248851683874159, 4988272920934956961, 5947786715749315982),
    0xd18158f7: (8229224806223751813, 10443663353677035379, 12798492895183194883),
    0xe4621753: (12372877472561642149, 12717927685298038575, 15480239481353023918),
    0xeafc3832: (2885215567372060597, 3255546525470252280, 8243069277582074320, 11545445617655797326),
}
POOL_NAME.update({p: '0x%08x' % p for p in RANGE_CONTENT})
POOL_PLACES.update({p: RANGE_PLACES for p in RANGE_CONTENT})
RANGE_RECORDS = tuple((p, POOL_NAME[p], 'Shooting range', c) for p, c in sorted(RANGE_CONTENT.items()))


def _places(pool):
    return POOL_PLACES.get(pool, PLACES)

RACE_CHALLENGES = ((0x5f1c728d, None), (0x751cc590, None), (0x83bc934e, None), (0x9caae678, None), ('gellhornracewayambienttimetrial', 'Gellhorn Raceway time trial'),
                   ('gellhornracewaydragstrip', 'Gellhorn Raceway drag strip'), ('mountkalagadownhillmtb', 'Mount Kalaga downhill MTB'),
                   ('hamletbackyardbmx', 'Hamlet backyard BMX'), (0x5d16f293, None),
                   ('mudclubairtime', 'Mud Club air time'), ('mudclubhillclimb', 'Mud Club hill climb'),
                   ('mudclubswamprun', 'Mud Club swamp run'), ('mudclubdragstrip', 'Mud Club drag strip'))

RACE_MEDAL_INT = {0x5f1c728d: 0xe833ba3a, 0x9caae678: 0xe12a0d32, 'gellhornracewayambienttimetrial': 0x7cb93563,
                  'gellhornracewaydragstrip': 0xc346c9d9, 'mudclubairtime': 0xc36ba446, 'mudclubhillclimb': 0xb0084465,
                  'mudclubswamprun': 0x1374efb3, 'mudclubdragstrip': 0x6b2c8da5}
MEDAL_INT_GOLD = 3

RANGE_TIERS = ('beginner', 'intermediate', 'advanced', 'master')
RANGES = (('griffin', '3point', ('beginner', 'intermediate', 'advanced')), ('griffin', 'hook', ('beginner', 'intermediate', 'advanced')),
          ('griffin', 'loop', ('beginner', 'intermediate', 'advanced')), ('griffin', 'compound', ('intermediate', 'advanced', 'master')),
          ('griffin', 'maze', ('intermediate', 'advanced', 'master')), ('griffin', 'villa', ('intermediate', 'advanced', 'master')),
          ('rodgers', 'alien', RANGE_TIERS), ('rodgers', 'copsandrobbers', RANGE_TIERS), ('rodgers', 'hunting', RANGE_TIERS),
          ('rodgers', 'market', RANGE_TIERS), ('rodgers', 'saloon', RANGE_TIERS), ('rodgers', 'undead', RANGE_TIERS))
VENUES = (('griffin', 'Griffin Shooting Range'), ('rodgers', 'Rodgers Ranch & Shooting Range'))
RANGE_LABELS = {'3point': '3-Point Range', 'hook': 'Hook Range', 'loop': 'Loop Range', 'compound': 'Compound Range', 'maze': 'Maze Range',
                'villa': 'Villa Range', 'alien': 'Alien Range', 'copsandrobbers': 'Cops & Robbers Range', 'hunting': 'Hunting Range',
                'market': 'Market Range', 'saloon': 'Saloon Range', 'undead': 'Zombie Range'}
MEDAL_BASES = (('shootingrangebronzemedals', BRONZE), ('shootingrangesilvermedals', SILVER), ('shootingrangegoldmedals', GOLD))
TOTAL_MEDALS = 'shootingrangetotalmedals'

POOL_VENUES = ('pooldelights', 'poolkowaachobee', 'poolrustyanchor', 'poolskeetersbar', 'poolthethirstywolf', 'poolzoticos', 0x02ee1e5a)
B_POOL_FLAG = 0x68ea5b9f

MINIGOLF = (('frontieradventuregolf', 'Frontier Adventure Golf'), ('kinggatoradventuregolf', 'King Gator Adventure Golf'))
HOLES18 = 'holes18'

DRONE_VENUES = ('ambrosia', 'balsero', 'buckskinswamp', 'capri', 'daltonisland', 'downtown', 'draperisland', 'hamlet',
                'millport', 'moreausawmill', 'portgellhorn', 'vicebeach', 'waningsands', 'watsonbay')
DRONE_ROUTES = ('routea', 'routeb', 'routec')
DRONE_DONE = 3
DRONE_FLOWN = 1

B_DECKS = 0xa49f352b
BRET = 'cs_bret_vogel'

UNLOCKED = 2
ARCADE_UNLOCKS = ('bang_for_your_buck', 'survivor', 'tenebrae', 'time_jackers_rewind')
RACE_SERIES = ('boone_speedway', 'gellhorn_raceyway', 'illegal_offroad_racing', 'illegal_street_racing',
               'thrillbilly')
RACE_CHALLENGE_UNLOCKS = ('gir_drag_strip', 'gir_time_trial', 'kalaga_cycling_trial', 'tmc_air_time', 'tmc_drag_strip',
                          'tmc_hillclimb_trial', 'tmc_mx_time_trials', 'tmc_oval_trials',
                          'tmc_swamp_run')
DRONE_FEES = ('ambrosia', 'balsero', 'buckskin_swamp', 'capri', 'dalton_island', 'downtown', 'draper_island', 'hamlet',
              'millport', 'moreau', 'port_gellhorn', 'vice_beach', 'waning_sands', 'watson_bay')
UNLOCKS = tuple([('unlock_arcade_%s_unlocked' % x, 'videogames') for x in ARCADE_UNLOCKS]
                + [('unlock_racing_%s' % x, 'races') for x in RACE_SERIES]
                + [('unlock_race_challenge_%s' % x, 'racechallenges') for x in RACE_CHALLENGE_UNLOCKS]
                + [('unlock_story000_drone_racing_payment_%s_paid' % x, 'drones') for x in DRONE_FEES])
UNLOCK_NAME = {fl.h(n): n for n, _ in UNLOCKS}

EXTRAS = (
    ('unlocks', 'Activity menus unlocked', None, 'verified'),
)
EXTRA = {x[0]: x for x in EXTRAS}

LINES = (
    ('videogames', 'VIDEO GAMES PLAYED', (B_GAMES_PLAYED, 0, ARCADE_ANY), ARCADE_ANY, 4, 'verified'),
    ('races', 'UNIQUE RACES WON', ('uniqueraceswon', 0, ST), 'uniqueraceswon', 30, 'tested'),
    ('racechallenges', 'RACE CHALLENGE GOLD MEDALS', ('numgoldmedals', 'racechallenges', ST), 'racechallenges', 10, 'inferred'),
    ('shootingranges', 'SHOOTING RANGE GOLD MEDALS', ('shootingrangegoldmedals', 0, ST), 'shootingrangegoldmedals', 42, 'verified'),
    ('pool', 'POOL OPPONENTS DEFEATED', ('opponentsdefeated', 'pool', ST), 'pool', 5, 'inferred'),
    ('minigolf', 'MINI GOLF LOCATIONS PLAYED', ('golfcoursescompleted', 0, ST), 'golfcoursescompleted', 2, 'inferred'),
    ('drones', 'DRONE TIME TRIALS COMPLETED', ('droneracesroutescompleted', 0, ST), 'droneracesroutescompleted', 42, 'tested'),
    ('bret', "BRET'S TARGET DECKS", (B_DECKS, BRET, ST), B_DECKS, 15, 'counter_only'),
)
LINE = {x[0]: x for x in LINES}
LEVELS = ('full', 'counter')
FULL_NEEDS_OK = ('inferred', 'experimental')


def _name(x):
    return x if isinstance(x, str) else fl.hexid(x)


class Edit:

    def __init__(self, st):
        self.st = st
        self.moved = {}

    def get(self, base, qual=0, owner=ST):
        v = self.st.value(base, qual, owner)
        if v is None:
            raise fl.FeatureError('layout_changed')
        return v

    def put(self, base, qual, owner, new, label):
        old = self.get(base, qual, owner)
        if old == new and type(old) is type(new):
            return False
        self.st.set(base, qual, new, label, owner)
        key = (H(base), H(qual) if qual else 0, H(owner))
        first = self.moved.get(key, (old, None))[0]
        self.moved[key] = (first, self.st.value(base, qual, owner))
        return True

    def add(self, base, qual, owner, n, label):
        if n:
            self.put(base, qual, owner, self.get(base, qual, owner) + n, label)


def _percent(ed, key, count):
    _, label, _, q, total, _ = LINE[key]
    ed.put(TP, q, ST, fl.pct32(count, total), label.capitalize() + ', part of 100% completion')


def _counter(ed, key, n_new, label=None):
    _, lab, (b, q, o), _, _, _ = LINE[key]
    ed.add(b, q, o, n_new, label or lab.capitalize())
    new = ed.get(b, q, o)
    _percent(ed, key, new)
    return new


def _read_videogames(st):
    games = [{'id': g, 'label': lab, 'started': bool(st.value('started', 0, g)), 'completed': bool(st.value('completed', 0, g))}
             for g, lab in ARCADE]
    n = sum(1 for g in games if g['started'])
    return {'items': games, 'done': n, 'itemsTotal': len(games), 'consistent': n == st.value(B_GAMES_PLAYED, 0, ARCADE_ANY)}


def _read_races(st):
    races = [{'id': fl.hexid(r), 'group': KNOWN_RACE_GROUP.get(r), 'won': st.value('raceswon', r), 'played': st.value('racesplayed', r)}
             for r in RACES]
    groups = [{'id': g, 'label': lab, 'size': n, 'sizeSource': src,
               'uniqueWon': st.value('uniqueraceswon', g), 'uniquePlayed': st.value('uniqueracesplayed', g),
               'won': st.value('raceswon', g), 'played': st.value('racesplayed', g), 'completed': st.value('racescompleted', g),
               'lost': st.value('raceslost', g), 'cash': st.value('cashwon', g)} for g, lab, n, src in RACE_GROUPS]
    won = sum(1 for r in races if r['won'])
    gap = {'uniqueWon': won - sum(g['uniqueWon'] or 0 for g in groups),
           'won': sum(r['won'] or 0 for r in races) - sum(g['won'] or 0 for g in groups),
           'played': sum(r['played'] or 0 for r in races) - sum(g['played'] or 0 for g in groups)}
    return {'items': races, 'groups': groups, 'done': won, 'itemsTotal': len(races),
            'consistent': won == st.value('uniqueraceswon'),
            'groupGap': gap,
            'groupsConsistent': not any(gap.values())}


def _medal_name(m):
    return MEDALS[m] if isinstance(m, int) and not isinstance(m, bool) and 0 <= m < len(MEDALS) else None


def _medal_summary(medals):
    names = {}
    for m in medals:
        k = _medal_name(m or 0) or 'other'
        names[k] = names.get(k, 0) + 1
    return {'medals': names, 'belowGold': sum(1 for m in medals if (m or 0) < GOLD)}


def _read_racechallenges(st):
    items = [{'id': _name(c), 'label': lab, 'medal': st.value('highestmedal', c), 'medalName': _medal_name(st.value('highestmedal', c) or 0),
              'gold': (st.value('highestmedal', c) or 0) >= GOLD} for c, lab in RACE_CHALLENGES]
    n = sum(1 for x in items if x['gold'])
    return dict(_medal_summary([x['medal'] for x in items]), items=items, done=n, itemsTotal=len(items),
                consistent=n == st.value('numgoldmedals', 'racechallenges'))


def _courses():
    for venue, rng, tiers in RANGES:
        for tier in tiers:
            yield venue, '%s%srange' % (venue, rng), tier


def _medals_won(m):
    return max(0, min(m, GOLD) - 1)


def _medal_counts(medals):
    out = {}

    def bump(k, v):
        out[k] = out.get(k, 0) + v
    for venue, rng, tier in _courses():
        m = medals[(rng, tier)]
        for base, need in MEDAL_BASES:
            hit = 1 if m >= need else 0
            for k in ((base, 0, rng), (base, tier, venue), (base, 0, venue), (base, 0, ST)):
                bump(k, hit)
        for k in ((TOTAL_MEDALS, 0, rng), (TOTAL_MEDALS, tier, venue), (TOTAL_MEDALS, 0, venue), (TOTAL_MEDALS, 0, ST)):
            bump(k, _medals_won(m))
    return out


def course_id(rng, tier):
    return '%s/%s' % (rng, tier)


def _read_shootingranges(st):
    courses = [{'id': course_id(r, t), 'venue': v, 'range': r, 'rangeLabel': RANGE_LABELS.get(r[len(v):-len('range')]), 'tier': t,
                'medal': st.value('highestmedal', t, r),
                'medalName': _medal_name(st.value('highestmedal', t, r) or 0), 'unlocked': st.value('unlocked', t, r),
                'bestScore': st.value('bestscore', t, r)} for v, r, t in _courses()]
    medals = {(c['range'], c['tier']): c['medal'] or 0 for c in courses}
    rec = _medal_counts(medals)
    mism = sorted('%s.%s/%s' % k for k, v in rec.items() if st.value(*k) != v)
    gold = sum(1 for c in courses if (c['medal'] or 0) >= GOLD)
    return dict(_medal_summary([c['medal'] for c in courses]), items=courses, done=gold, itemsTotal=len(courses),
                consistent=not mism, counterMismatches=mism[:20],
                venues=[{'id': v, 'label': lab, 'medals': st.value(TOTAL_MEDALS, 0, v), 'rangesUnlocked': st.value('shootingrangecoursesunlocked', 0, v)}
                        for v, lab in VENUES])


def _read_pool(st):
    items = [{'id': _name(v), 'flag': st.value(B_POOL_FLAG, v), 'gamesWon': st.value('gameswon', v)} for v in POOL_VENUES]
    n = sum(1 for x in items if x['flag'])
    return {'items': items, 'done': n, 'itemsTotal': len(items), 'consistent': n == st.value('opponentsdefeated', 'pool'),
            'gamesStarted': st.value('gamesstarted', 'pool'), 'gamesWon': st.value('gameswon', 'pool')}


def _read_minigolf(st):
    items = [{'id': o, 'label': lab, 'completed': st.value('coursecompleted', 0, o), 'games18': st.value('gamescompleted', HOLES18, o),
              'games9': st.value('gamescompleted', 'holes09', o)} for o, lab in MINIGOLF]
    n = sum(1 for x in items if x['completed'])
    return {'items': items, 'done': n, 'itemsTotal': len(items), 'consistent': n == st.value('golfcoursescompleted')}


def _read_drones(st):
    venues = []
    for v in DRONE_VENUES:
        routes = [{'route': r, 'state': st.value('completionstate', r, v), 'attempts': st.value('attempts', r, v)} for r in DRONE_ROUTES]
        venues.append({'id': v, 'found': st.value('found', 0, v), 'routesCompleted': st.value('routescompleted', 0, v), 'routes': routes,
                       'consistent': st.value('routescompleted', 0, v) == sum(1 for r in routes if r['state'])})
    done = sum(1 for x in venues for r in x['routes'] if r['state'])
    found = sum(1 for x in venues if x['found'])
    return {'items': venues, 'done': done, 'itemsTotal': len(venues) * len(DRONE_ROUTES), 'found': found,
            'consistent': done == st.value('droneracesroutescompleted') and found == st.value('droneracesfound')
            and all(x['consistent'] for x in venues)}


def _read_bret(st):
    return {'items': [], 'done': st.value(B_DECKS, BRET), 'itemsTotal': 15, 'storyWide': st.value(B_DECKS),
            'consistent': st.value(B_DECKS, BRET) == st.value(B_DECKS),
            'speciesSold': st.value('uniquehuntinganimalssold'), 'animalsSold': st.value('huntinganimalssold', BRET)}


READERS = {'videogames': _read_videogames, 'races': _read_races, 'racechallenges': _read_racechallenges,
           'shootingranges': _read_shootingranges, 'pool': _read_pool, 'minigolf': _read_minigolf, 'drones': _read_drones,
           'bret': _read_bret}


def _unlock_states(s):
    import weaponunlocks
    try:
        found, _ = weaponunlocks._lists(s)
    except fl.FeatureError as e:
        return {}, str(e)
    return {u: found[u][2] for u in UNLOCK_NAME if u in found}, None


def _read_unlocks(states, line=None):
    ids = [fl.h(n) for n, ln in UNLOCKS if line is None or ln == line]
    listed = [u for u in ids if u in states]
    locked = [UNLOCK_NAME[u] for u in listed if not states[u] & UNLOCKED]
    return {'done': len(listed) - len(locked), 'of': len(listed), 'locked': locked,
            'unlisted': [UNLOCK_NAME[u] for u in ids if u not in states]}


def _read_extras(states, problem):
    return [dict(_read_unlocks(states), key=key, label=label, line=line, confidence=conf, problem=problem)
            for key, label, line, conf in EXTRAS]


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    states, problem = _unlock_states(s)
    lines = []
    for key, label, (cb, cq, co), q, total, conf in LINES:
        cnt = st.value(cb, cq, co)
        pct = st.value(TP, q)
        r = READERS[key](st)
        if key == 'races':
            r['records'] = _read_records(s)
        if key == 'drones':
            r['records'] = _read_records(s, (DRONE_RECORDS,))
        if key == 'shootingranges':
            r['records'] = _read_records(s, RANGE_RECORDS)
        if any(ln == key for _, ln in UNLOCKS):
            r['unlocks'] = _read_unlocks(states, key)
        lines.append(dict(r, key=key, label=label, counter=cnt, of=total, shown=None if cnt is None else min(cnt, total),
                          percent=pct, percentConsistent=None if cnt is None or pct is None else abs(fl.pct32(cnt, total) - pct) <= 2e-6,
                          confidence=conf, levels=['counter'] if key == 'bret' else list(LEVELS),
                          done_line=bool(pct is not None and pct >= 100.0)))
    return {'feature': FEATURE, 'lines': lines, 'vc': _read_vc(s, st), 'overall': st.value(*checklist.OVERALL),
            'possible': [x['key'] for x in lines if not x['done_line']], 'risk': 'medium',
            'notes': ['Video games: the started flags and the games-played counter (verified in every save).',
                      'Shooting ranges: highestmedal 0 none, 1 passed, 2 bronze, 3 silver, 4 gold, and the medal and unlock '
                      "counters, as a genuinely completed save holds them; 'full' writes gold, the unlocks and the counters, "
                      'not the scores. Courses at 3 (what 1.36 wrote as gold) read as silver and can be raised to gold.',
                      'Race challenges, pool and mini golf were never played in these saves: the counters are what '
                      "the 100% screen reads; 'full' also writes the per-item rows with inferred values (gold = 4 as on "
                      "the shooting ranges) and needs unverified_ok.",
                      "Races and drones (tested on a PS5, 4 Dec 2026: both trophies came): 'full' writes each race won "
                      "and each drone route flown the way game-written saves hold them, with the game's own race results "
                      "(ContentPools) for the races whose ids are known; best times are not written.",
                      "Bret's target decks: only the counters; the deck progress is not in any save.",
                      "Unlocks: the activity entries of the unlock lists (2 = unlocked or paid, as the game writes "
                      "them); 'full' on a line raises that line's entries, the extra 'unlocks' all of them. Entries "
                      "the story may set are left alone: the flow entries (unlock_flow_story000_*), the Ambrosia and "
                      "'others' race series and the Hamlet BMX and Waning Sands race challenges.",
                      "Extras: 'unlocks' raises all 32 of those entries, whatever lines are picked."],
            'extras': _read_extras(states, problem)}


def _apply_videogames(ed, level):
    new = 0
    for g, lab in ARCADE:
        if not ed.get('started', 0, g):
            new += 1
            if level == 'full':
                ed.put('started', 0, g, True, 'Video game started: ' + lab)
    if level == 'full' and new:
        ed.put('started', 0, ARCADE_ANY, True, 'Video games: any started')
    if level == 'counter':
        _, _, (b, q, o), _, total, _ = LINE['videogames']
        new = max(0, total - ed.get(b, q, o))
    return _counter(ed, 'videogames', new), new


def _apply_races(ed, level):
    if level == 'counter':
        new = max(0, LINE['races'][4] - ed.get('uniqueraceswon'))
        return _counter(ed, 'races', new), new
    new_rows = 0
    for r in RACES:
        if not ed.get('raceswon', r):
            new_rows += 1
            ed.put('raceswon', r, ST, 1, 'Race %s won' % fl.hexid(r))
            ed.add('racesplayed', r, ST, 1, 'Race %s played' % fl.hexid(r))
    for g, lab, size, _ in RACE_GROUPS:
        k = size - ed.get('uniqueraceswon', g)
        if k <= 0:
            continue
        ed.put('uniqueraceswon', g, ST, size, lab + ': unique races won')
        if ed.get('uniqueracesplayed', g) < size:
            ed.put('uniqueracesplayed', g, ST, size, lab + ': unique races entered')
        for base, what in (('raceswon', 'races won'), ('racesplayed', 'races entered'), ('racescompleted', 'races completed'),
                           ('firstplacereached', 'first places')):
            ed.add(base, g, ST, k, '%s: %s' % (lab, what))
    return _recount(ed, 'races', sum(1 for r in RACES if ed.get('raceswon', r))), new_rows


def _recount(ed, key, n):
    _, lab, (b, q, o), _, _, _ = LINE[key]
    _raise_to(ed, b, q, o, n, lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, key, cnt)
    return cnt


def _apply_vc(ed):
    new = 0
    for r in VC_RACES:
        if not ed.get('raceswon', r):
            new += 1
            ed.put('raceswon', r, ST, 1, 'Race %s won' % fl.hexid(r))
            ed.add('racesplayed', r, ST, 1, 'Race %s played' % fl.hexid(r))
    lab = "Hit 'n' Run VC"
    total = len(VC_RACES)
    group_new = max(0, total - ed.get('uniqueraceswon', 'vcgroup'))
    _raise_to(ed, 'uniqueracesplayed', 'vcgroup', ST, total, lab + ': unique races entered')
    for base, what in (('uniqueraceswon', 'unique races won'), ('raceswon', 'races won'), ('racesplayed', 'races entered'),
                       ('racescompleted', 'races completed'), ('firstplacereached', 'first places')):
        ed.add(base, 'vcgroup', ST, group_new, '%s: %s' % (lab, what))
    if new:
        _counter(ed, 'races', new)
    return new


def _append(t, arr, items):
    rows = fl.elements(t, arr)
    end = rows[-1][1] if rows else arr + 1
    return t[:end] + (b',' if rows else b'') + b','.join(items) + t[end:]


def _pool_states(t):
    states = fl.walk(t, fl.CODE, fl.key(POOLS), fl.key(K_POOL_STATES))[0]
    out = {}
    for a, _ in fl.elements(t, states):
        out[int(json.loads(t[slice(*fl.member(t, a, '$key'))]), 16)] = a
    return out


def _pool_pairs(t, a):
    arr = fl.member(t, a, fl.key(K_CONTENT_UNLOCKS))[0]
    pairs = []
    for x, _ in fl.elements(t, arr):
        content = int(t[slice(*fl.member(t, x, fl.key(K_CONTENT_ID)))])
        unlock = json.loads(t[slice(*fl.member(t, x, fl.key(K_UNLOCK)))])['$data']
        pairs.append((content, int(unlock, 16)))
    return pairs, arr


def _pair_json(c, u):
    return b'{"$0x7ba4461c":%d,"$0x98bab591":{"$data":"0x%08x"}}' % (c, u)


def _race_content(t, pools, strict):
    have = _pool_states(t)
    added, missing = {}, []
    for pool, _, _, contents in pools:
        try:
            pairs, arr = _pool_pairs(t, have[pool])
        except (KeyError, fl.FeatureError):
            if pool in strict:
                raise fl.FeatureError('layout_changed')
            missing.append(pool)
            continue
        held = set(pairs)
        new = [(c, u) for c in contents for u in _places(pool) if (c, u) not in held]
        if new:
            t = _append(t, arr, [_pair_json(c, u) for c, u in new])
            added[pool] = new
            have = _pool_states(t)
    return t, added, missing


def _vc_best(t):
    arr = fl.walk(t, fl.key(0x24d043f2), fl.key(SCRIPT_PERSISTENT), fl.key(0x45a134ec), fl.key(0x0924889d))[0]
    found, lower = set(), []
    for x, _ in fl.elements(t, arr):
        key = int(json.loads(t[slice(*fl.member(t, x, fl.key(0x6098a50e)))])['$data'], 16)
        if key in VC_BEST:
            found.add(key)
            vs, ve = fl.member(t, x, fl.key(0xf4e53011))
            if int(t[vs:ve]) & fl.M32 in (FINISHED, SECOND, THIRD):
                lower.append((vs, ve))
    new = [b'{"$0x6098a50e":{"$data":"0x%08x"},"$0xf4e53011":%d}' % (k, FIRST) for k in VC_BEST if k not in found]
    if new:
        t = _append(t, arr, new)
    for vs, ve in reversed(lower):
        t = t[:vs] + b'%d' % FIRST + t[ve:]
    return t


def _medal_ints(t):
    arr = fl.walk(t, fl.key(0x24d043f2), fl.key(SCRIPT_PERSISTENT), fl.key(0x45a134ec), fl.key(0x0924889d))[0]
    keys, lower = set(RACE_MEDAL_INT.values()), []
    for x, _ in fl.elements(t, arr):
        key = int(json.loads(t[slice(*fl.member(t, x, fl.key(0x6098a50e)))])['$data'], 16)
        if key in keys:
            vs, ve = fl.member(t, x, fl.key(0xf4e53011))
            if 0 <= int(t[vs:ve]) < MEDAL_INT_GOLD:
                lower.append((vs, ve))
    for vs, ve in reversed(lower):
        t = t[:vs] + b'%d' % MEDAL_INT_GOLD + t[ve:]
    return t, len(lower)


def _expect_pools(t, added):
    doc = json.loads(t)
    for state in doc[fl.CODE][fl.key(POOLS)][fl.key(K_POOL_STATES)]:
        for c, u in added.get(int(state['$key'], 16), ()):
            state[fl.key(K_CONTENT_UNLOCKS)].append({fl.key(K_CONTENT_ID): c, fl.key(K_UNLOCK): {'$data': '0x%08x' % u}})
    return doc


def _expect_best(t):
    doc = json.loads(t)
    rows = doc['$0x24d043f2'][fl.key(SCRIPT_PERSISTENT)]['$0x45a134ec']['$0x0924889d']
    seen = set()
    for r in rows:
        k = int(r['$0x6098a50e']['$data'], 16)
        if k in VC_BEST:
            seen.add(k)
            if r['$0xf4e53011'] & fl.M32 in (FINISHED, SECOND, THIRD):
                r['$0xf4e53011'] = FIRST
    rows += [{'$0x6098a50e': {'$data': '0x%08x' % k}, '$0xf4e53011': FIRST} for k in VC_BEST if k not in seen]
    return doc


def _race_records(s, pools, strict):
    changed, expect = {}, {}
    try:
        t = s.text(POOLS)
        new, added, missing = _race_content(t, pools, strict)
    except (money.SaveError, KeyError, TypeError, ValueError) as e:
        if strict:
            raise fl.FeatureError('layout_changed') from e
        return {}, {}, {'added': {}, 'ints': 0, 'skipped': [POOL_NAME[p[0]] for p in pools]}
    if new != t:
        changed[POOLS], expect[POOLS] = new, _expect_pools(t, added)
    ints = 0
    if any(p[0] == VC_POOL_ID for p in pools) and VC_POOL_ID not in missing:
        try:
            t = s.text(SCRIPT_PERSISTENT)
            new = _vc_best(t)
        except (money.SaveError, KeyError, TypeError, ValueError) as e:
            if VC_POOL_ID in strict:
                raise fl.FeatureError('layout_changed') from e
            t = new = None
        if new != t:
            changed[SCRIPT_PERSISTENT], expect[SCRIPT_PERSISTENT] = new, _expect_best(t)
            rows = (lambda d: d['$0x24d043f2'][fl.key(SCRIPT_PERSISTENT)]['$0x45a134ec']['$0x0924889d'])
            old = rows(json.loads(t))
            ints = sum(1 for i, r in enumerate(rows(expect[SCRIPT_PERSISTENT])) if i >= len(old) or r != old[i])
    return changed, expect, {'added': {POOL_NAME[p]: len(v) for p, v in added.items()}, 'ints': ints,
                             'skipped': [POOL_NAME[p] for p in missing]}


def _verify_records(out, expect, pools):
    s = fl.Save(out)
    for sec, doc in expect.items():
        if json.loads(s.text(sec)) != doc:
            raise fl.FeatureError('verify_failed')
    t = s.text(POOLS)
    have = _pool_states(t)
    for pool, _, _, contents in pools:
        if pool in have:
            pairs = set(_pool_pairs(t, have[pool])[0])
            if any((c, u) not in pairs for c in contents for u in _places(pool)):
                raise fl.FeatureError('verify_failed')


def _vc_records(s):
    return _race_records(s, (RACE_POOL[VC_POOL_ID],), {VC_POOL_ID})[0]


def _read_records(s, rows=RACE_CONTENT):
    try:
        t = s.text(POOLS)
        have = _pool_states(t)
        out = []
        for pool, name, label, contents in rows:
            pairs = set(_pool_pairs(t, have[pool])[0]) if pool in have else set()
            out.append({'pool': name, 'label': label, 'present': pool in have, 'known': len(contents),
                        'won': sum(1 for c in contents if all((c, u) in pairs for u in _places(pool))),
                        'contents': len({c for c, _ in pairs})})
        return out
    except (money.SaveError, KeyError, TypeError, ValueError):
        return None


def _read_vc(s, st):
    won = sum(1 for r in VC_RACES if st.value('raceswon', r))
    total = len(VC_RACES)
    try:
        records = _vc_records(s)
    except money.SaveError:
        records = None
    group_ready = all((st.value(base, 'vcgroup') or 0) >= total for base in ('uniqueraceswon', 'uniqueracesplayed'))
    return {'label': "Hit 'n' Run VC", 'reward': 'Front & Rear Underglow', 'counter': won, 'of': total,
            'available': records is not None, 'done_line': records == {} and won == total and group_ready}


def _raise_to(ed, base, qual, owner, target, label):
    cur = ed.get(base, qual, owner)
    if target > cur:
        ed.put(base, qual, owner, target, label)
        return target - cur
    return 0


def _apply_racechallenges(ed, level):
    if level == 'counter':
        new = max(0, LINE['racechallenges'][4] - ed.get('numgoldmedals', 'racechallenges'))
        return _counter(ed, 'racechallenges', new), new
    new = 0
    for c, lab in RACE_CHALLENGES:
        if ed.get('highestmedal', c) < GOLD:
            new += 1
            ed.put('highestmedal', c, ST, GOLD, 'Race challenge %s: gold medal' % (lab or _name(c)))
    if not new:
        return ed.get('numgoldmedals', 'racechallenges'), 0
    _, lab, (b, q, o), _, _, _ = LINE['racechallenges']
    _raise_to(ed, b, q, o, len(RACE_CHALLENGES), lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, 'racechallenges', cnt)
    return cnt, new


def _apply_shootingranges(ed, level, only=None):
    if level == 'counter':
        new = max(0, LINE['shootingranges'][4] - ed.get('shootingrangegoldmedals'))
        return _counter(ed, 'shootingranges', new), new
    before = {(r, t): ed.get('highestmedal', t, r) for _, r, t in _courses()}
    after = dict(before)
    for venue, rng, tier in _courses():
        if only is not None and course_id(rng, tier) not in only:
            continue
        after[(rng, tier)] = max(before[(rng, tier)], GOLD)
        if before[(rng, tier)] < GOLD:
            ed.put('highestmedal', tier, rng, GOLD, '%s %s: gold medal' % (rng, tier))
        if not ed.get('unlocked', tier, rng):
            ed.put('unlocked', tier, rng, True, '%s %s: unlocked' % (rng, tier))
        if ed.get('timescompleted', tier, rng) < 1:
            ed.put('timescompleted', tier, rng, 1, '%s %s: times completed' % (rng, tier))
    r0, r1 = _medal_counts(before), _medal_counts(after)
    gold_new = r1[('shootingrangegoldmedals', 0, ST)] - r0[('shootingrangegoldmedals', 0, ST)]
    for k in sorted(r1, key=str):
        if k == ('shootingrangegoldmedals', 0, ST):
            continue
        _raise_to(ed, k[0], k[1], k[2], r1[k], '%s %s' % (k[0], k[2] if not k[1] else '%s/%s' % (k[1], k[2])))
    unl, done = {}, {}
    for venue, rng, tier in _courses():
        u, c = bool(ed.get('unlocked', tier, rng)), ed.get('timescompleted', tier, rng) >= 1
        for owner in (rng, venue):
            unl[owner] = unl.get(owner, 0) + u
            done[owner] = done.get(owner, 0) + c
    for owner in unl:
        if unl[owner] and not ed.get('unlocked', 0, owner):
            ed.put('unlocked', 0, owner, True, owner + ': unlocked')
        _raise_to(ed, 'challengesunlocked', 0, owner, unl[owner], '%s: challengesunlocked' % owner)
        _raise_to(ed, 'uniquechallengescompleted', 0, owner, done[owner], '%s: uniquechallengescompleted' % owner)
    ranges = {venue: sum(1 for v, r, _ in RANGES if v == venue and ed.get('unlocked', 0, '%s%srange' % (v, r))) for venue, _ in VENUES}
    for venue, n in ranges.items():
        _raise_to(ed, 'shootingrangecoursesunlocked', 0, venue, n, venue + ': ranges unlocked')
    for base, n in (('shootingrangelocationsunlocked', sum(1 for v, _ in VENUES if ed.get('unlocked', 0, v))),
                    ('shootingrangecoursesunlocked', sum(ranges.values())),
                    ('shootingrangechallengesunlocked', sum(unl[v] for v, _ in VENUES))):
        _raise_to(ed, base, 0, ST, n, 'Shooting ranges: ' + base)
    _, lab, (b, q, o), _, _, _ = LINE['shootingranges']
    _raise_to(ed, b, q, o, r1[(b, q, o)], lab.capitalize())
    cnt = ed.get(b, q, o)
    _percent(ed, 'shootingranges', cnt)
    return cnt, gold_new


def _apply_pool(ed, level):
    if level == 'counter':
        new = max(0, LINE['pool'][4] - ed.get('opponentsdefeated', 'pool'))
        return _counter(ed, 'pool', new), new
    new = 0
    for v in POOL_VENUES:
        if not ed.get(B_POOL_FLAG, v):
            new += 1
            ed.put(B_POOL_FLAG, v, ST, True, 'Pool opponent defeated: %s' % _name(v))
            ed.add('gameswon', v, ST, 1, 'Pool games won: %s' % _name(v))
    ed.add('gameswon', 'pool', ST, new, 'Pool games won')
    ed.add('gamesstarted', 'pool', ST, new, 'Pool games started')
    return _counter(ed, 'pool', new), new


def _apply_minigolf(ed, level):
    if level == 'counter':
        new = max(0, LINE['minigolf'][4] - ed.get('golfcoursescompleted'))
        return _counter(ed, 'minigolf', new), new
    new = 0
    for o, lab in MINIGOLF:
        if not ed.get('coursecompleted', 0, o):
            new += 1
            ed.put('coursecompleted', 0, o, True, lab + ': course completed')
            ed.add('gamescompleted', HOLES18, o, 1, lab + ': 18-hole games completed')
    ed.add('gamescompleted', HOLES18, ST, new, 'Mini golf: 18-hole games completed')
    ed.add('gamesstarted', HOLES18, ST, new, 'Mini golf: 18-hole games started')
    return _counter(ed, 'minigolf', new), new


def _apply_drones(ed, level):
    if level == 'counter':
        new = max(0, LINE['drones'][4] - ed.get('droneracesroutescompleted'))
        return _counter(ed, 'drones', new), new
    new_routes = 0
    for v in DRONE_VENUES:
        if not ed.get('found', 0, v):
            ed.put('found', 0, v, True, 'Top Fun Drones %s: unlocked' % v)
        for r in DRONE_ROUTES:
            cur = ed.get('completionstate', r, v)
            if not cur:
                new_routes += 1
            if cur | DRONE_DONE != cur:
                ed.put('completionstate', r, v, cur | DRONE_DONE, 'Drone time trial %s %s: completed' % (v, r))
            if ed.get('attempts', r, v) < 1:
                ed.put('attempts', r, v, 1, 'Drone time trial %s %s: attempts' % (v, r))
        _raise_to(ed, 'routescompleted', 0, v, sum(1 for r in DRONE_ROUTES if ed.get('completionstate', r, v)),
                  'Top Fun Drones %s: routes completed' % v)
    _raise_to(ed, 'droneracesfound', 0, ST, sum(1 for v in DRONE_VENUES if ed.get('found', 0, v)), 'Top Fun Drones unlocked')
    done = sum(1 for v in DRONE_VENUES for r in DRONE_ROUTES if ed.get('completionstate', r, v))
    return _recount(ed, 'drones', done), new_routes


def _apply_bret(ed, level):
    cur = ed.get(B_DECKS, BRET)
    story = ed.get(B_DECKS)
    new = max(0, LINE['bret'][4] - cur)
    _counter(ed, 'bret', new, "Bret's target decks completed")
    if story == cur:
        ed.add(B_DECKS, 0, ST, new, "Target decks completed (all contacts)")
    return ed.get(B_DECKS, BRET), new


COURSE_IDS = {course_id(r, t) for _, r, t in _courses()}
WRITERS = {'videogames': _apply_videogames, 'races': _apply_races, 'racechallenges': _apply_racechallenges,
           'shootingranges': _apply_shootingranges, 'pool': _apply_pool, 'minigolf': _apply_minigolf, 'drones': _apply_drones,
           'bret': _apply_bret}


def _raise_unlocks(b, ids):
    import weaponunlocks
    s = fl.Save(b)
    found, lists = weaponunlocks._lists(s)
    todo = {u: found[u] for u in ids if u in found and not found[u][2] & UNLOCKED}
    if not todo:
        return b, []
    per = {}
    for u, (n, pos, old) in todo.items():
        per.setdefault(n, []).append((pos, old))
    expect = {}
    for n, edits in per.items():
        txt = s.secs[n]
        span, toks = lists[n]
        if span is None:
            raise fl.FeatureError('verify_failed')
        toks = list(toks)
        doc = json.loads(txt)
        data = doc[fl.CODE][fl.key(s.ents[n][0])][weaponunlocks.K_STATES]['$data']
        for pos, old in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise fl.FeatureError('verify_failed')
            toks[pos], data[pos] = b'%d' % (old | UNLOCKED), old | UNLOCKED
        s.secs[n] = txt[:span[0]] + b','.join(toks) + txt[span[1]:]
        expect[n] = doc
    out = s.build()
    challenges._verify(b, out, expect)
    found2, _ = weaponunlocks._lists(fl.Save(out))
    if any(found2[u][2] != old | UNLOCKED for u, (_, _, old) in todo.items()):
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'unlocks', 'label': 'Activity menus unlocked', 'from': '', 'to': len(todo),
                  'ids': {fl.hexid(u): UNLOCK_NAME[u] for u in todo},
                  'states': {fl.hexid(u): [old, old | UNLOCKED] for u, (_, _, old) in todo.items()},
                  'unlisted': [UNLOCK_NAME[u] for u in ids if u not in found]}]


def mirror_trackers(t, moved):
    edits, log = [], []
    for r in challenges._records(t):
        if r['done']:
            continue
        for a, z, key in challenges._scores(t, *r['param']):
            if key not in moved:
                continue
            old, new = moved[key]
            tok = t[a:z].lstrip(b'-')
            if isinstance(old, (bool, float)) or not tok.isdigit():
                continue
            if t[a:z] != b'%d' % old:
                log.append({'what': 'tracker_kept', 'challenge': fl.hexid(r['id']), 'score': t[a:z].decode(), 'counter': old})
                continue
            edits.append((a, z, b'%d' % new))
            log.append({'what': 'tracker_score', 'challenge': fl.hexid(r['id']), 'set': fl.hexid(r['set']), 'from': old, 'to': new})
    for a, z, tok in sorted(edits, key=lambda x: -x[0]):
        t = t[:a] + tok + t[z:]
    return t, log


def finish(s, st, moved, log, keep=False):
    checklist.refresh_overall(st)
    t = s.text(challenges.SEC)
    t2, tlog = mirror_trackers(t, moved)
    if t2 != t:
        s.set_text(challenges.SEC, t2)
    txt, slog = st.apply()
    if not slog and t2 == t and not keep:
        return s.orig, log + tlog
    if slog:
        s.set_text(fl.STATS, txt)
    return s.build(), log + tlog + slog


def apply(b, choice=None):
    choice = choice or {}
    extras = choice.get('extras', [])
    if not isinstance(extras, list) or any(not isinstance(x, str) or x not in EXTRA for x in extras):
        raise fl.FeatureError('bad_request')
    extras = list(dict.fromkeys(extras))
    want = choice.get('lines', [] if extras else 'all')
    keys = [x[0] for x in LINES] if want == 'all' else want
    if isinstance(keys, (str, bytes)) or not hasattr(keys, '__iter__'):
        raise fl.FeatureError('bad_request')
    keys = list(dict.fromkeys(keys))
    if any(k not in LINE and k != 'vc' for k in keys):
        raise fl.FeatureError('unknown_line')
    lv = choice.get('level', 'full')
    levels = {k: (lv.get(k, 'full') if isinstance(lv, dict) else lv) for k in keys}
    if any(v not in LEVELS for v in levels.values()) or levels.get('vc', 'full') != 'full':
        raise fl.FeatureError('bad_request')
    vc = 'vc' in levels
    if vc:
        keys.remove('vc')
    levels['bret'] = 'counter' if 'bret' in levels else None
    only = choice.get('courses')
    if only is not None:
        if not isinstance(only, list) or not all(isinstance(c, str) for c in only) or not set(only) <= COURSE_IDS \
                or 'shootingranges' not in keys or levels['shootingranges'] != 'full':
            raise fl.FeatureError('bad_request')
        only = set(only)
    unverified = bool(choice.get('unverified_ok'))
    blocked = [k for k in keys if (LINE[k][5] in FULL_NEEDS_OK and levels[k] == 'full') or LINE[k][5] == 'counter_only']
    if (blocked or vc) and not unverified:
        raise fl.FeatureError('unverified')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    ed = Edit(st)
    log = []
    pools = list(RACE_CONTENT) if levels.get('races') == 'full' else [RACE_POOL[VC_POOL_ID]] if vc else []
    if levels.get('drones') == 'full':
        pools.append(DRONE_RECORDS)
    ranges = levels.get('shootingranges') == 'full' and (only is None or only >= COURSE_IDS)
    if ranges:
        pools += list(RANGE_RECORDS)
    records, expect, rinfo = _race_records(s, pools, {VC_POOL_ID} if vc else set()) if pools else ({}, {}, None)
    if vc:
        new = _apply_vc(ed)
        if ed.moved:
            log.append({'what': 'line', 'line': 'vc', 'level': 'full', 'added': new, 'counter': len(VC_RACES),
                        'of': len(VC_RACES), 'confidence': 'experimental'})
    for sec, text in records.items():
        s.set_text(sec, text)
    if records:
        log.append(dict(rinfo, what='race_records', confidence='tested' if levels.get('races') == 'full' else 'experimental'))
        if POOL_NAME[DRONE_POOL_ID] in rinfo['added']:
            log[-1]['drones'] = 'tested by sauronshotdogs'
        if any(POOL_NAME[p] in rinfo['added'] for p in RANGE_CONTENT):
            log[-1]['ranges'] = 'tested by NexusRisen'
    medals = 0
    if levels.get('racechallenges') == 'full' and SCRIPT_PERSISTENT not in records:
        try:
            t = s.text(SCRIPT_PERSISTENT)
            new_t, medals = _medal_ints(t)
        except (money.SaveError, KeyError, TypeError, ValueError, fl.FeatureError):
            medals = 0
        if medals:
            s.set_text(SCRIPT_PERSISTENT, new_t)
            log.append({'what': 'race_medals', 'ints': medals, 'confidence': 'experimental'})
    elif levels.get('racechallenges') == 'full':
        new_t, medals = _medal_ints(records[SCRIPT_PERSISTENT])
        if medals:
            records[SCRIPT_PERSISTENT] = new_t
            s.set_text(SCRIPT_PERSISTENT, new_t)
            expect[SCRIPT_PERSISTENT] = json.loads(new_t)
            log.append({'what': 'race_medals', 'ints': medals, 'confidence': 'experimental'})
    for k in keys:
        value, new = _apply_shootingranges(ed, levels[k], only) if k == 'shootingranges' else WRITERS[k](ed, levels[k])
        if new:
            log.append({'what': 'line', 'line': k, 'level': levels[k], 'added': new, 'counter': value, 'of': LINE[k][4],
                        'confidence': LINE[k][5]})
    out = b
    if log or ed.moved:
        out, log = finish(s, st, ed.moved, log, keep=bool(records) or bool(medals))
    if records:
        _verify_records(out, expect, pools)
    ids = [fl.h(n) for n, line in UNLOCKS if 'unlocks' in extras or (line in keys and levels.get(line) == 'full')]
    if ids:
        try:
            out, ulog = _raise_unlocks(out, ids)
        except fl.FeatureError as e:
            if str(e) != 'unlock_layout' or 'unlocks' in extras:
                raise
            ulog = []
        log += ulog
    return (out, log) if log else (b, [])
