# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json

import checklist
import featurelib as fl

FEATURE = 'tasks'
SEC_COMPLETION = 0x5299e475
SEC_DISCOVERY = 0x940e954d
SEC_AMBIENT = 0x86572177
SCRIPT = '$0x24d043f2'
SCRIPT_INNER = '$0x45a134ec'
K_RECORDS, K_ID, K_TYPE = '$0x7ed0c5af', '$0xea0ddfb4', fl.key('CompletionType')
K_FLAGSTATE, K_NAME, K_STATEFLAGS = fl.key('FlagState'), fl.key('Name'), fl.key('StateFlags')
K_AO, K_AO_ID, K_AO_FLAGS, K_AO_STATE = fl.key('AmbientObjectiveSaveData'), fl.key('Id'), fl.key('Flags'), fl.key('State')
COUNTER = ('sidetaskscompleted', 0)
PCT = ('totalprogressmade', 'optionaltasks')
FOR_100 = 100
TYPES = {1: 'story', 2: 'optional', 3: 'story and optional'}
PROFILE_OWNERS = {fl.joaat(x) for x in ('story000', 'charlucia', 'charjason', 'withpartner', 'withpartnerfreeroam')}
B_MEDAL = fl.joaat('highestmedal')
PER_TASK = 0.99


def percent_for(n):
    return min(100.0, fl.f32(fl.f32(fl.f32(n / 100.0) * fl.f32(PER_TASK)) * 100.0))


THRESHOLD = next(n for n in range(FOR_100, 2 * FOR_100) if percent_for(n) >= 100.0)

SIDE_MISSIONS = {
    0x11609837: ('Spin on This', 'com_dlr_cook', 'Tyrone'),
    0xe8e69f02: ('Mansion Thrax', 'com_show_ferry', 'Randy'),
    0x69804b7d: ('Delivery Day', 'com_show_trailer', 'Randy'),
    0x42c1fe07: ('Dodo, Rise!', 'csc_eco_finale', 'Dodos Rising'),
    0x143ade4f: ('Twin Flames', 'csc_eco_frack', 'Dodos Rising'),
    0xc14e510a: ('Bring Out the Chimp', 'csc_eco_monk', 'Dodos Rising'),
    0xdfdfe85f: ('Sisters of the Sea', 'csc_eco_whale', 'Dodos Rising'),
    0x5f4ae7b9: ('Climbing the Cellerichain (part 1)', 'csc_mlm_dlvr1', 'Andy (Cellerica)'),
    0x4d084334: ('Climbing the Cellerichain (part 2)', 'csc_mlm_dlvr2', 'Andy (Cellerica)'),
    0x0018a952: ('Climbing the Cellerichain (part 3)', 'csc_mlm_dlvr3', 'Andy (Cellerica)'),
    0x1ad63200: ('See You Again', 'csc_srs_meet', 'Yago'),
    0x45a85dea: ('The AudaCity', 'csc_stu_party', 'Papa Audacity'),
    0x612225c1: ('Catching a Whale', 'csc_stu_plane', 'Papa Audacity'),
    0x512baeb5: ('Quit Your Job, Sell Your House', 'csc_stu_stadm', 'Papa Audacity'),
    0x8acced29: ('Maritime Disputes', 'csc_trh_plane', 'Kenton (treasure hunting)'),
    0x8286bde8: ('Treasure Hunter - Rivals', 'csc_trh_rival', 'Kenton (treasure hunting)'),
    0x82c3e446: ('Aerial Application', 'css_farmcd', 'Kyle'),
    0x8037df2a: ('Hazardous Materials', 'css_farmcw', 'Kyle'),
    0xd1d619dd: ('Buddy...?', 'css_farmtr', 'Kyle'),
    0xcb69e1a3: ('Advanced Skunk Apeonomics', 'css_mmghh', 'Kirk'),
    0xcc35fe30: ('Skunk Apeology 101', 'css_mmgmp', 'Kirk'),
    0xd4f31cf4: ('The Final Flush', 'css_skymr', 'Dr. Merle (No Flushers)'),
}
WEAK_IDS = frozenset((0x5f4ae7b9, 0x4d084334, 0x0018a952))
STORY_MISSION_OWNERS = {fl.joaat(n) for n in ('cti_mech_stfc', 'cti_show_hath', 'cti_pil_rd_sh', 'com_kbos_plndate', 'air_cater',
                                              'air_final', 'air_trstp')}

KNOWN_OPTIONAL = {
    0x822e57a2: (None, None), 0x83598d66: (None, None), 0x845ad609: ('Mall Rats', 'csc_drt_mall'),
    0x8729196d: (None, None), 0x873335fd: (None, None), 0x8913a1db: (None, None), 0x897e7590: (None, None),
    0x8b8f432d: (None, None), 0x8bc5133b: (None, None), 0x8c9379f4: ('Collect your Venturas BLVD Elegy', None),
    0x8cfa0575: ('Explore Capri Together', None), 0x8d14cfe4: ('The Last Mile: Stormy Weather', None),
    0x8d988d0c: (None, None), 0x8da04fdf: (None, None), 0x900bf652: (None, None),
    0x94e786df: ('Twist Wrist, Smash, Grab', 'csc_drt_cnvy'), 0x9d73bcef: ('Save for the Future', None),
    0x9f66e473: (None, None), 0xa3bc7019: ('Veteran Hunted', 'collehunttut'), 0xabd9a24f: (None, None),
    0xad8c8a22: (None, None), 0xb16a68e5: ('Puff Puff Pass', 'csc_mlm_wrhs'), 0xb2ad7e36: ('Recover Stashed Cocaine', None),
    0xb9c704b2: (None, None), 0xc1805a52: (None, None), 0xc313872d: (None, None), 0xc655f1b7: (None, None),
    0xc6a4785b: (None, None), 0xc7a4a8c4: (None, None), 0xcc55096c: (None, None), 0xcd211559: (None, None),
    0xcef46b49: ('Read the Label', None), 0xd06a1205: ('PEACH!', 'csc_mlm_initi'), 0xd6b633ab: (None, None),
    0xda9123e7: (None, None), 0xdd3cb651: ('Go Home and Sleep', None), 0xdfa27b73: (None, None),
    0xe3d0f7e5: ('¡Dale Mamba!', None), 0xe77dd015: ('If the Clothes Fit', None), 0xe9ced5a4: ('Save for the Future', None),
    0xee5fe964: ('The Last Mile: Hostile Takeover', None), 0xf10c61e4: (None, None), 0xf51ef13e: ('Flowers For a Lady', None),
    0xf618ee38: ('Save for the Future', None), 0xf7806a93: (None, None), 0xfe519aab: (None, None),
    0xff9d7107: ("It's a Date!", None), 0x028f9e1c: ('Brother to Brother', 'csc_srs_bybst'),
    0x03cdad54: ('Thrillbillies', 'mtl_mud'), 0x05e84bf3: (None, None), 0x07d1d866: (None, None),
    0x0aabbf63: ('Bad Driver!', None), 0x0d1f3bb2: (None, None), 0x0ff67528: (None, None), 0x174e9b2c: (None, None),
    0x1a132d06: (None, None), 0x1a82f38d: (None, None), 0x1bb53970: ('Save for the Future', None), 0x1e92251a: (None, None),
    0x2007429b: ("Collect your '55 Vapid Stanier", None), 0x21069d86: (None, None),
    0x2590efe8: ('Collect your Dominator Buggy', None), 0x30d513e9: ('Pick Up Groceries', None), 0x33049e46: (None, None),
    0x381a4ecf: (None, None), 0x3ab5a176: (None, None), 0x3d8b5d44: ('Bumper to Bumper', 'csc_srs_ropes'),
    0x408331e8: ('The Impaler', None), 0x449725be: (None, None), 0x47dc640a: ('Join a Street Race', None),
    0x480b310b: (None, None), 0x4a4d3b03: (None, None), 0x4ac3eb03: ('The Last Mile: Passing the Torch', 'com_smglr_rp'),
    0x4d41c9ff: ("Collect Felipe's Gift", None), 0x50c7efbc: (None, None), 0x55224cae: ('Get the Chop', None),
    0x56fa677a: ("That's Where The Money Is...", None), 0x57079dae: (None, None), 0x57b4d816: (None, None),
    0x5dcd3cd3: ("Dre'Quan's Gift", None), 0x5e11feed: (None, None), 0x5e14f15d: (None, None),
    0x5efd1f79: ('Hometown Heroes', 'csc_drt_final'), 0x63fbdba0: (None, None), 0x64957eea: ('Keepsake', None),
    0x65531245: (None, None), 0x666760c3: (None, None), 0x6c1c74f9: (None, None), 0x6f54bf34: (None, None),
    0x72acea45: (None, None), 0x74ed2fe5: ('The Last Mile: Over and Out', None), 0x779dd79b: (None, None),
    0x78bbbfa1: (None, None), 0x795a52f3: (None, None), 0x79e44764: ('Find the Lost Drugs', None),
}
SEEN_IN = {0xd6b633ab: 'playthrough B (B7as_b, B7b): type-2 record, ambient objective State 3, counted in the counter'}
STORY_TITLES = {
    0xcc9c15c2: 'Behind on Payments', 0x489055b6: 'Blood Sweat and Gear', 0x23bf8778: 'Checking Out',
    0xe5a812fe: 'Coming Home', 0xd30cf4ae: 'Crosstown Traffic', 0x0094c57a: "Donnie's Drop", 0xeab842ac: "Donnie's Drop",
    0x3aa96629: 'Down to Earth', 0x3ad0562c: 'Dubious Provenance', 0xc90e04b5: 'Dubious Provenance',
    0xaf46f8c6: 'Fully Catered', 0x5cb7db5c: 'Gear Up', 0xd244cb70: 'Just a Scratch', 0xe48c934a: 'Just a Scratch',
    0x98c85f2a: 'Prologue', 0x9530ab91: 'The End of the Road', 0x96f9a142: 'The End of the Road',
    0x9fd04b65: 'The End of the Road', 0xbbbbebf6: 'Tourist Trap', 0x360a9f27: 'VCIA Takedown',
}


def _s32(x):
    return x - (1 << 32) if x & 0x80000000 else x


def script_payload(sec_txt, sec_hash):
    return json.loads(sec_txt)[SCRIPT][fl.key(sec_hash)][SCRIPT_INNER]


def _hash(v):
    return int(v['$data'], 16) & fl.M32 if isinstance(v, dict) else v & fl.M32


def records(s):
    return [(_hash(e[K_ID]), e[K_TYPE]) for e in script_payload(s.text(SEC_COMPLETION), SEC_COMPLETION)[K_RECORDS]]


def _flagstates(s):
    return {_hash(e[K_NAME]): e[K_STATEFLAGS] for e in fl.payload(s.text(SEC_DISCOVERY), SEC_DISCOVERY)[K_FLAGSTATE]}


def _objectives(s):
    return {_hash(e[K_AO_ID]): {'state': e[K_AO_STATE], 'flags': e[K_AO_FLAGS]}
            for e in script_payload(s.text(SEC_AMBIENT), SEC_AMBIENT)[K_AO]}


def _titles():
    out = {}
    try:
        import gamelabels
        out.update(gamelabels.OWNER_LABELS)
    except ImportError:
        pass
    out.update(STORY_TITLES)
    out.update({h: t for h, (t, _) in KNOWN_OPTIONAL.items() if t})
    return out


def _owner_names():
    try:
        import statnames
        return {fl.joaat(n): n for n in statnames.OWNER_NAMES}
    except ImportError:
        return {}


def _entry(hh, ctype=None):
    title, mission = KNOWN_OPTIONAL.get(hh, (None, None))
    out = {'id': fl.hexid(hh), 'title': title, 'mission': mission}
    if ctype is not None:
        out['type'] = TYPES.get(ctype, str(ctype))
    return out


def _not_passed(st, recs, titles, names):
    done_titles = {titles.get(h) for h in recs} - {None}
    by_strand = {}
    for h, t in recs.items():
        n = names.get(h)
        if n and n.count('_') >= 2:
            by_strand.setdefault(n.rsplit('_', 1)[0], []).append(TYPES.get(t, str(t)))
    out = []
    for (b, q, o), (g, r) in sorted(st.where.items(), key=lambda kv: names.get(kv[0][2]) or 'zz%08x' % kv[0][2]):
        if b != B_MEDAL or q != 0 or o in PROFILE_OWNERS or o in recs:
            continue
        if st.groups[g]['value'][r]:
            continue
        title = titles.get(o)
        if title and title in done_titles:
            continue
        name = names.get(o)
        strand = name.rsplit('_', 1)[0] if name and name.count('_') >= 2 else None
        side = SIDE_MISSIONS.get(o)
        out.append({'id': fl.hexid(o), 'mission': name, 'title': title or (side[0] if side else None),
                    'strandDone': sorted(by_strand.get(strand, [])) if strand else [],
                    'contact': side[2] if side else None,
                    'countsAs': ('optional task (%s: the guides count every side mission)' % ('weak' if o in WEAK_IDS else 'likely') if side else
                                 'story mission' if o in STORY_MISSION_OWNERS else
                                 'strand: each car or lab in it is its own optional task' if name and name.startswith('ao_') else None)})
    return out


def read(b):
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    recs_list = records(s)
    recs = dict(recs_list)
    counter = st.value(*COUNTER)
    pct = st.value(*PCT)
    optional = [(h, t) for h, t in recs_list if t in (2, 3)]
    flags = _flagstates(s)
    objectives = _objectives(s)
    titles, names = _titles(), _owner_names()

    done = []
    for h, t in sorted(optional, key=lambda x: _s32(x[0])):
        e = _entry(h, t)
        if not e['title']:
            e['title'] = titles.get(h)
        if not e['mission']:
            e['mission'] = names.get(h)
        e['ambientObjective'] = h in objectives
        done.append(e)
    missing = max(0, FOR_100 - (counter or 0))
    known_missing = []
    for h in sorted(KNOWN_OPTIONAL, key=_s32):
        if h in recs and recs[h] in (2, 3):
            continue
        e = _entry(h)
        e['seenIn'] = SEEN_IN.get(h, 'playthrough A of this console')
        e['ambientObjective'] = objectives.get(h)
        e['mapFlags'] = None if h not in flags else '0x%x' % flags[h]
        e['recordedAs'] = TYPES.get(recs[h]) if h in recs else None
        known_missing.append(e)
    expected = percent_for(counter or 0)
    by_type = {name: sum(1 for t in recs.values() if t == k) for k, name in TYPES.items()}
    side = []
    for h, (title, mission, contact) in SIDE_MISSIONS.items():
        t = recs.get(h)
        medal = st.value(B_MEDAL, 0, h)
        state = 'done (%s)' % TYPES.get(t, str(t)) if t is not None else (
            'passed (medal %d), no record under this id' % medal if medal else 'not done')
        side.append({'id': fl.hexid(h), 'title': title, 'mission': mission, 'contact': contact,
                     'grade': 'weak' if h in WEAK_IDS else 'likely', 'state': state, 'medal': medal,
                     'mapFlags': None if h not in flags else '0x%x' % flags[h]})
    return {'feature': FEATURE,
            'checklist': {'label': 'OPTIONAL TASKS COMPLETED', 'value': counter, 'of': FOR_100, 'shown': min(counter or 0, FOR_100),
                          'percent': pct, 'percentExpected': expected,
                          'percentConsistent': pct is not None and abs(pct - expected) <= max(2e-6, abs(pct) * 2e-7),
                          'weight': checklist.WEIGHTS['optionaltasks']},
            'counter': {'row': 'sidetaskscompleted/story000', 'value': counter, 'records': len(optional),
                        'consistent': counter == len(optional)},
            'records': by_type,
            'done': done,
            'missing': missing,
            'threshold': {'shownOf': FOR_100, 'fullPercent': THRESHOLD, 'perTask': PER_TASK,
                          'percentAt': {str(n): percent_for(n) for n in (FOR_100, FOR_100 + 1, THRESHOLD)},
                          'formula': 'min(100, f32(f32(f32(n / 100) * 0.99) * 100))',
                          'note': '100 tasks show 100 / 100 but give 99%%; %d give the full 6 points of the 100%% figure.' % THRESHOLD},
            'left': max(0, THRESHOLD - (counter or 0)),
            'leftToShow100': missing,
            'pool': 'a few hundred optional tasks (guides: 200-300); any of them count, so the tasks still needed are not specific ones',
            'knownMissing': known_missing,
            'unidentified': max(0, missing - len(known_missing)),
            'sideMissions': side,
            'notPassed': _not_passed(st, recs, titles, names),
            'editable': False,
            'risk': 'not offered',
            'why': ['Unplayed tasks have no record, and most of their ids are not in the save: tasks are recorded only once done.',
                    'Recording a task that was not played leaves its own state behind (the ambient objective is still offered, '
                    'mission flow and rewards are not given).',
                    'The game resets sidetaskscompleted to the number of records when the next task completes, so a counter-only '
                    'edit would not last.'],
            'notes': ['The screen reads sidetaskscompleted; the percentage (0.99 per task, capped at 100) is rebuilt from it when '
                      'the game saves.',
                      'left: tasks still needed for the full 6 points (%d in all); leftToShow100 (= missing): for the line to '
                      'read 100 / 100. Any optional tasks count.' % THRESHOLD,
                      'knownMissing: tasks recorded as optional in another save of this console but not done here.',
                      'sideMissions: side missions whose content id is known before they are played (likely).',
                      'notPassed: missions with stats rows that were never passed; countsAs says what the guides make of them. '
                      'strandDone gives the types of the missions already done in the same strand.']}


def apply(b, choice=None):
    choice = choice or {}
    if choice.get('counter_only') is not True:
        raise fl.FeatureError('counter_only_required')
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    cur = st.value(*COUNTER)
    if cur is None or st.value(*PCT) is None:
        raise fl.FeatureError('layout_changed')
    if cur < THRESHOLD:
        st.set(COUNTER[0], COUNTER[1], THRESHOLD, 'Optional tasks completed (counter only)')
    st.set(PCT[0], PCT[1], percent_for(max(cur, THRESHOLD)), 'Optional tasks, part of 100% completion')
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, log = st.apply()
    if not log:
        return b, []
    s.set_text(fl.STATS, txt)
    return s.build(), log + [{'what': 'counter_only', 'note': 'no task record written; the game resets the counter to the number '
                                                              'of records when the next task completes'}]
