# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import collections

import featurelib as fl
import carddata
import checklist
import discovery
import gangs

FEATURE = 'collectibles'
SEC = 0xe4fcc5fa
SPAWN, SCRIPT_BLOCK = 0xec2a7ce9, '$0x24d043f2'
SPAWN_PATH = (SCRIPT_BLOCK, '$0xec2a7ce9', '$0x45a134ec', '$0xdee94c27', '$0xebeb1c7f')
K_U, K_I = fl.key('UniqueCollectibles'), fl.key('InfiniteCollectibles')
K_KEYS, K_TIME, K_FLAGS, K_COUNT, K_TURNED = (fl.key('keys'), fl.key('timestampsSec'), fl.key('stateFlags'),
                                              fl.key('foundCounts'), fl.key('turnedInCounts'))
COLS = {'U': (K_KEYS, K_TIME, K_FLAGS), 'I': (K_KEYS, K_TIME, K_FLAGS, K_COUNT, K_TURNED)}
N_ENTRIES = {'U': 722, 'I': 887}
DONE = 5
RETURNED = 7
TP = 'totalprogressmade'
NC = 'numcollected'
M32 = 0xffffffff


def _step(h, c):
    h = (h + c) & M32
    h = (h + (h << 10)) & M32
    return h ^ (h >> 6)


def _fin(h):
    h = (h + (h << 3)) & M32
    h ^= h >> 11
    return (h + (h << 15)) & M32


def _from_state(state, suffix):
    h = state
    for c in suffix.encode():
        h = _step(h, c)
    return _fin(h)


def _family(state, fmt, numbers):
    return [_from_state(state, fmt % n) for n in numbers]


HOOPS = [fl.joaat('basketballhoop%d' % n) for n in range(100)]
AHOL = [fl.joaat('streetartaholtrashloc%03d' % n) for n in range(1, 113)]
FLAMINGO_SUFFIXES = (
    '001a 001b 001c 001d 002a 003a 004a 004b 004c 005a 006a 006b 007a 008a 009a 010a 011a 012a 013a 014a 015a 016a '
    '017a 018a 019a 020a 020b 021a 021b 022a 022b 022c 022d 023a 024a 025a 026a 026b 027a 027b 028a 028b 029a 030a '
    '031a 032a 033a 034a 035a 036a 037a 038a 039a 039b 040a 041a 041b 042a 043a 044a 045a 046a 047a 048a 049a 050a '
    '050b 051a 052a 052b 053a 054a 055a 056a 057a 058a 059a 060a 061a 062a 063a 064a 065a 066a 067a 068a 069a 070a '
    '071a 072a 073a 074a 075a 076a 077a 078a 079a 080a 081a 082a 083a 084a 085a 086a 087a 088a 089a 090a 091a 092a '
    '093a 094a 095a 096a 097a 098a 099a 100a 101a 102a 103a 104a 105a 106a 107a').split()
FLAMINGOS = {s: fl.joaat('pinkflamingoslocation' + s) for s in FLAMINGO_SUFFIXES}
MAGAZINE_TOPICS = ('cars', 'conspiracy', 'fishing', 'fitness', 'guns', 'prepper', 'superrich', 'wealth',
                   'maleporno', 'femaleporno', 'spanishgossip')
MAGAZINES = {t: fl.joaat('collectiblemagazine' + t) for t in MAGAZINE_TOPICS}
MAGAZINE_UNNAMED = {'bddb04f2': 0xbddb04f2}
MAGAZINE_PROBABLE = ()
BOOKSWAPS = {'%03d' % n: fl.joaat('collectiblelibrarybook%03d' % n) for n in range(1, 8)}
WATCH_BRANDS = (('blancgiroux', 12), ('crowex', 13), ('novak', 9))
WATCHES = {'%s%03d' % (b, n): fl.joaat('watch%s%03d' % (b, n)) for b, k in WATCH_BRANDS for n in range(1, k + 1)}
MAGSTYLE_GROUPS = (('tattoo', 17, 'Magazine Tattoos'), ('makeup', 8, "Lucia's Magazine Styles"),
                   ('hairstylefemale', 7, "Lucia's Magazine Styles"), ('hairstylemale', 7, "Jason's Magazine Styles"))
MAGSTYLES = {'%s%03d' % (g, n): fl.joaat('uniquelook%s%03d' % (g, n)) for g, k, _ in MAGSTYLE_GROUPS for n in range(1, k + 1)}
WYMAN = {c: fl.joaat('wyman%svehicle' % c) for c in ('kitcar', 'mamba', 'riata', 'transgressor', 'deviant')}
WYMAN_SHELLS = {'transgressor': (0x459290fb, 0x53c7ad65, 0xb02ce62e), 'mamba': (0xd2637ee8, 0x50c8c888)}
WYMAN_SHELLS_ALL = (0x19bdda73, 0x572e80f9, 0x0860b7b9, 0x6c6cab75, 0xe821aa64, 0x459290fb, 0xf6181328, 0xd2637ee8,
                    0xa0159a4d, 0x50c8c888, 0x33c441b0, 0xcefaf090, 0x53c7ad65, 0xb02ce62e, 0xabd9fea9)
SWEEP_MIN = 20
HIDEOUT_WATCHES = (('compoundkoltbowlingalley', 'crowex013'), ('compoundlapolillanegrafishwarehouse', 'crowex009'),
                   ('compoundcriminalweaponsexport', 'crowex011'), ('compoundguardiabrothersdistributioncenter', 'blancgiroux011'),
                   ('compoundguardiabrothersstagingpoint', 'crowex005'), ('compoundpttyabandonedcommunitycenter', 'novak006'),
                   ('compoundpttyhouselockup', 'blancgiroux010'), ('compoundlapolillanegrasafehouse', 'blancgiroux012'))
SCAN146 = _family(0x73eb3813, '%03d', range(1, 147))
UNDERWATER_KNOWN = (0xe1551980,)
DOUBLOONS_OCIO = _family(0xf69a5e42, '%d', range(0, 4))
GOLD_DOUBLOONS = [fl.joaat('golddoubloonlocation%03d' % n) for n in range(1, 100)]
INF303 = _family(0xd693c97f, '%03d', range(1, 304))
METEORITES = INF303
AHOL_MAP = 0x570bff9c
KENTON_TREASURES = (0x82c98b2b, 0x6582624d, 0xee45df9f, 0xd6057100, 0xdf7ca845, 0x97b48f8b, 0x691fe532, 0xc138c2c1,
                    0x68e510ef, 0xad2576d1, 0xab4a4eeb, 0xa2f04a0d, 0x28b6d5cb, 0x52b83662, 0xcb19ec97, 0x74265e93,
                    0x5e98f6be, 0x2b67b3f1, 0x52ca3266, 0x653a219b, 0x521b7e54, 0x0f8ac5dd, 0x6c8870a3, 0x2b02365a,
                    0x4254a188, 0xa539f30a, 0x2708959b, 0x2e399177, 0x6dab17f2, 0xeed658e3)
KENTON_SETS = ('numcollected', 'collectiblesetscompleted')
CARD_SETS_DONE = ('numcollected', 'sportcardsetscompleted')
CARD_SETS_TURNED_IN = CARD_SETS_DONE
ALL_SETS = ('numcollected', 'allsets')
CARDS = [int(x, 16) for x in ''.join((
    '00f01fa2 02d39699 0343c784 048d7be0 049e23a3 050c218c 06c445b2 077e70f7 08c8f7c2 08fb3d65 092176f0 0a211716 ',
    '0ae56874 0b5e4e80 0c8425d7 0d803ab7 0da43565 0db76332 0de8779b 0ec8cc84 0f292365 0f489d54 1012f014 10154655 ',
    '106d0e1a 109d60e4 10f2c7c7 133604f0 137b77d0 13947c0a 1400ef20 1448d99e 14bd4f01 14ce6f2d 1510a096 153b7d71 ',
    '154ab3df 15b41cd5 15dd4bcb 165485f2 16d5af68 176224ac 189e765a 18c5df20 1901834a 192e1dd8 19d57817 1a078da5 ',
    '1b8aba5c 1be6ce57 1d4206b7 1d782bea 1db04e77 1ef84be7 1f241309 1f9efe8f 20440a6a 20736295 21224c7f 220e9418 ',
    '22364108 232a8d5d 23be296f 24d59d1c 24de9824 263f5855 2643e352 2703387e 2a1f8754 2a4de7b5 2a7ad729 2b088cfb ',
    '2b282f5d 2bf4af29 2d2fae79 2df1f57b 2e054e23 2e092ba0 2e58cad9 2e5df19d 2e76183b 2ea8a406 2ea8be21 2f888f16 ',
    '2f98ba8e 2fa55a7c 2fdd616b 2feda9f6 2ff95c91 2ffc0d8f 303b5db5 30545cfb 305ea4a2 30996ab4 30c0b846 31934269 ',
    '3271ab33 32e13752 32f3cd36 331a3317 33e24a63 340f43ae 341ce88d 34ddead6 351ae1d5 352aec78 36e3667a 36e8d5b3 ',
    '376eba26 3828bd3a 386388c3 386b274a 398583c2 39e106d7 39fb6a26 3b6d2154 3cb89cae 3dacd128 3df219a7 3f354d82 ',
    '3ff90023 3ffcccce 4050b116 407d7114 40dcd84c 41af7863 41d0bdf5 42343ab7 42eddfca 431072a0 435704f8 43b480e2 ',
    '43f750a4 4405a8d8 4459b221 445f338f 44dae8b3 453d6953 455a340e 45c614ed 46288c46 4657c20f 46a57460 46c45c76 ',
    '470093f0 4850c2f2 48941959 48f7bcd2 4ac7f0df 4af76a4f 4bccff6b 4c36ff68 4cb81f91 4ce552cf 4d01e51d 4d3f38a3 ',
    '4de89038 4e613e05 4ee46f64 4f1062af 4f602f8c 500f931f 50679dce 508153b4 50cdf5cf 50f1e1ad 5140ad28 514a3436 ',
    '514c6370 51f0c6dd 5300b78e 5419be28 55600f1e 56932e79 571f0c03 579de0e2 57bfd80f 57d4bf08 58309dfa 587acc34 ',
    '59c57d17 5b41c467 5bb7ec56 5bc358b9 5be3221a 5bfc8b0a 5c5ff1a6 5c8e41ce 5d52749e 5db33c04 5e5bc632 5eab2610 ',
    '5ecd5d10 5f09452e 5fa2c633 5fc2e954 603cd250 6107c6d0 61928faa 6203180e 620d0c57 627feb34 62a4557c 62afce89 ',
    '62c191a7 64ef2d07 6594783f 6659d2bf 66f11953 673ef516 6789b250 67dc8559 6940ca38 69818e68 6a66b4b9 6a80ceaf ',
    '6b661eaf 6b6f10f7 6b9ec648 6ba59690 6c608f07 6c6e29d4 6d5f84e8 6e1772d4 6f06a3da 6f1cd701 6fc07d27 7020e158 ',
    '708daff3 70aea6d9 71eaf1c2 721099cd 72ee9d8f 7324880e 7329b6ad 7341ab52 73d11232 74314490 7578d8bb 75e96e06 ',
    '763592f8 776dea32 77e5e66a 77f0b5cc 7818f724 78922e61 799ee75e 79a860b4 79c3abc4 7a2ad505 7bff2e99 7c92a41b ',
    '7d4b1705 7e7c2259 7f0a9519 7fb140e2 800d7c8a 814bde98 81c6da2c 8233cd45 828862ba 82e1fe79 830f3ee3 83c356b6 ',
    '841cceb8 855fa773 85ea4553 86b8fb8b 87046b41 87b4e7f1 88b7b6d9 89826a64 8997d8ce 8a0d4170 8a56e7a3 8b433016 ',
    '8c307541 8c87e1d5 8cffb5bf 8d7539a8 8dfec2d8 8e68a5d2 905b2dc8 90e341ef 912ad862 91de8e2a 9243f182 93b99652 ',
    '94169672 9780fc9d 97a50bc8 97c73a3b 9878a8d4 995a0d10 9a0d66b5 9a2458bb 9ac312b5 9b7e440b 9bbd9a9c 9c302718 ',
    '9c327f87 9d541504 9d8a7381 9da2089c 9e5de013 9e8c5f38 9ecc9b92 9f0d8320 9fea54ae a059e3de a12d802f a1397659 ',
    'a18a53f9 a267245f a31a4dd7 a36d8c59 a37bf492 a6eea6bc a7eefdc2 a8870043 a88eb28c a8f8a6b2 a90e42dc a9660de6 ',
    'a9f8ab84 aab63b7d aaf44d24 abdc90aa ac419293 ac7088f0 ad78c423 adcf3fc2 af16bad8 af4edfa8 afa41321 afa50449 ',
    'afc55da3 afd5868d b02cc92c b071fa32 b0eaa998 b1a147ee b20e375c b3760039 b3d1bde1 b4a5d204 b51c2cef b5484e80 ',
    'b59983a5 b60960ed b6e7969f b70f8a81 b7e92849 b95194d0 b994ccef ba057c5c badd9b00 baf7745a bb862ca0 bc824dfc ',
    'bd3486bd bdb9f6d0 bf3ea6e9 bfb94f95 bfd206fb bfdb61e1 c0172b83 c0216890 c12ca6ff c15610e6 c15aa621 c1b9a927 ',
    'c2116bb5 c30be253 c3f6e7a3 c4c45597 c4dde9b0 c573f8fd c6181e1e c6d35567 c6d47706 c6f36a5e c7e45d2f c8d653ae ',
    'c8ea9878 c9053093 c9564945 c95e17b4 c9d2ce29 ca34b660 ca690080 cbbb99ae cca8c342 cce23291 cd135d16 ce29e394 ',
    'ce5e68e1 cf7537e3 cfdb45fa d042a161 d0a624a5 d1c83399 d274f429 d2a4f27f d3a2f817 d41f1c72 d477ad69 d4fbc37a ',
    'd54d51bd d5b89747 d5badc22 d9558bac d98cf3c8 da4ef492 da632e8f dacfae14 db26cc1d dc287a59 dd120c4f dd3d61eb ',
    'dd6228aa ddb0cb10 ddb90a80 df3c54c5 dfdfbb20 e02065d5 e08f15a2 e1b971f4 e1d7e82f e1e95d20 e23e1294 e24d3dec ',
    'e2e8ad2e e31bef60 e33a6d7a e3f4df6e e49629b7 e5ee1416 e7937d92 e7e860ff e8031239 ea22b147 ea68dcf2 eabd9406 ',
    'ebd4f621 ec773775 ed13c814 eea3bcf7 eeb227a7 ef22a845 ef358d87 ef711b98 ef91f4b2 f0531458 f0a0ce00 f0c56036 ',
    'f10cc09c f114c845 f1d4484b f2cc2369 f4b78cdd f4d87bb4 f50a7b2f f55317af f6895f6b f694607c f69a5487 f86da63b ',
    'f8860e6b f9675d91 f96fde74 f9facab0 fa9daf56 fabee403 fb848249 fd33c453 fd41e095 ff358ccb ff938ecf fff7d795 ',
)).split()]
CARD_ITEM = {k: i for k, i, _, _, _ in carddata.CARDS}
CARD_TEAM = {k: t for k, _, t, _, _ in carddata.CARDS}
CARD_PLAYER = {k: p for k, _, _, p, _ in carddata.CARDS}
CARD_LABEL = {k: lb for k, _, _, _, lb in carddata.CARDS}
CARD_TEAMS = tuple(dict.fromkeys(t for _, _, t, _, _ in carddata.CARDS))
CARD_CHARACTERS = ('lucia', 'jason')

CATEGORIES = (
    ('magazines', 'magazines', 'proven', None),
    ('bookswaps', 'magazines', 'experimental', 'unproven_format'),
    ('cards', 'cardsets', 'proven', None),
    ('watches', 'styles', 'proven', None),
    ('magazinestyles', 'styles', 'experimental', 'unproven_format'),
    ('flamingos', None, 'experimental', 'unproven_format'),
    ('scantargets', 'waink', 'experimental', 'unproven_format'),
    ('unidentified', None, 'experimental', 'unproven_format'),
    ('kenton', 'kenton', 'experimental', 'unproven_format'),
    ('extras', None, 'experimental', 'unproven_format'),
    ('underwater', 'underwater', 'alias', None),
    ('waink', 'waink', 'alias', None),
    ('playlists', None, 'alias', None),
)
BY_CAT = {c[0]: c for c in CATEGORIES}
WRITABLE = ('magazines', 'cards', 'watches')
EXPERIMENTAL = ('bookswaps', 'magazinestyles', 'flamingos', 'scantargets', 'unidentified', 'kenton', 'extras')
ALIASES = {'styles': ('watches', 'magazinestyles'), 'underwater': ('scantargets',), 'waink': ('scantargets',),
           'playlists': ('unidentified',), 'flamingoplaylists': ('flamingos', 'unidentified'),
           'everything': WRITABLE + EXPERIMENTAL}
REASONS = {
    'bookswaps': 'The 7 keys are cracked (collectiblelibrarybook001-007), but no book swap was ever read in these saves: '
                 'the (1, 5) shape is taken from the magazines. Experimental opt-in only.',
    'magazinestyles': 'The 39 keys are cracked (uniquelook<tattoo|makeup|hairstylefemale|hairstylemale>001-0NN), but no '
                      'magazine style was ever scanned in these saves: the (time, 5) shape is taken from the watches, and '
                      'whether the store unlock the game promises is kept anywhere else is unknown. Experimental opt-in only.',
    'flamingos': 'The 125 keys are cracked, but no flamingo was ever destroyed in these saves: the timestamp convention '
                 '(1 or real time) and the percentage row (66d7b9dd or 69ed6abb) are unknown. Experimental opt-in only.',
    'scantargets': 'The 146 keys of the numbered family (prefix state 73eb3813) hold the 33 underwater discoveries and the '
                   'WAiNK locations; nothing in a save says which numbers are which, so every one of them is marked found '
                   '(the 100% saves have all 146) and both lines are set to 100. In two 100% saves all 146 were written '
                   'by a bulk edit and the game kept them; no 146-key scan was ever played in the saves here. Their '
                   'map category is probably 0xa452f0bf (discovery.py, unknown), which is left alone. The family also '
                   'holds scans missions wait for (the wrecks of Wyman\'s Classic Car Collection), so it is only '
                   'written once the story is complete and all five Wyman cars are collected. Experimental.',
    'unidentified': 'The 97 unique keys no group names (the 5 playlist posters, 6 of Jason\'s styles and some magazines, '
                    'books and comics are among them). Every one is found in both 100% saves. The 15 shells of Wyman\'s '
                    'Classic Car Collection are never marked (WYMAN\'S SHELLS). Experimental.',
    'kenton': 'The 30 treasures of the five other wrecks (stateFlags 7 once returned, as the game writes it) and the four '
              'N.S. del Ocio doubloon pickups (3 + 3 + 3 + 1 = 10), numcollected.collectiblesetscompleted = 6 and the line '
              'at 100. Kenton\'s payment (lifetimemoneyearned.soldkentontreasures) is not written: no money is made up. '
              'The sets show as completed; whether the game also wants them handed over is not known. Experimental.',
    'extras': 'Collectibles with no checklist line: the 112 Ahol street-art spots, the 99 gold doubloon pickups and the 303 '
              'meteorites (the second listing of bb37d528 stays empty, as in the 100% saves), written as the game '
              'writes a pickup, with numcollected.collectibles and the Ahol map category (see PICKUPS); they are not '
              'put in the pockets. The five Ultimate Edition Wyman cars and the hoops (hoops.py) are left alone. '
              'Experimental.',
}
LINE_SETS = {'magazines': ('magazines', 'bookswaps'), 'styles': ('watches', 'magazinestyles')}
LINE_LABELS = {'magazines': 'Magazines, books & comics, part of 100% completion',
               'styles': 'Discovered styles, part of 100% completion'}


def _tables(t):
    root, _ = fl.walk(t, fl.CODE, fl.key(SEC))
    mem = {k: vs for k, vs, ve in fl.members(t, root)}
    out = {}
    for name, tk in (('U', K_U), ('I', K_I)):
        if tk not in mem:
            raise fl.FeatureError('layout_changed')
        cols = {}
        for k, cs, ce in fl.members(t, mem[tk]):
            if k in COLS[name]:
                cols[k] = (cs, fl.typed_values(t, cs)[1])
        if set(cols) != set(COLS[name]) or {len(v[1]) for v in cols.values()} != {N_ENTRIES[name]}:
            raise fl.FeatureError('layout_changed')
        pos = {}
        for i, x in enumerate(cols[K_KEYS][1]):
            pos.setdefault(int(x) & M32, []).append(i)
        out[name] = {'cols': cols, 'pos': pos}
    return out


def _entry(tabs, name, i):
    return tuple(int(tabs[name]['cols'][c][1][i]) for c in COLS[name][1:])


def _found(tabs, name, keys):
    f = o = m = 0
    for k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            m += 1
            continue
        e = _entry(tabs, name, ps[0])
        if e[1] in (DONE, RETURNED):
            f += 1
        elif any(e):
            o += 1
    return f, o, m


def _save_time(s):
    t = s.text(SPAWN)
    a, e = fl.walk(t, *SPAWN_PATH)
    return int(t[a:e])


def _line(st, key):
    ln = checklist.BY_KEY[key]
    pct = st.value(TP, ln['qual'])
    return {'label': ln['label'], 'percent': pct, 'value': None if pct is None else int(round(pct * ln['of'] / 100.0)),
            'of': ln['of'], 'percentRow': 'totalprogressmade.%s' % (ln['qual'] if isinstance(ln['qual'], str) else fl.hexid(ln['qual']))}


GATED = ('scantargets', 'unidentified')


def scan_gate(tabs, st):
    cars = {}
    for c, k in WYMAN.items():
        ps = tabs['U']['pos'].get(k & M32)
        cars[c] = bool(ps) and _entry(tabs, 'U', ps[0])[1] in (DONE, RETURNED)
    story = st.value(TP, 'story')
    waiting = ([] if story is not None and story >= 99.999 else ['story']) + ([] if all(cars.values()) else ['wyman'])
    return {'open': not waiting, 'waitingFor': waiting, 'storyPercent': story, 'wymanCars': cars}


def _stamps(tabs):
    n = collections.Counter()
    for name in ('U', 'I'):
        for v in tabs[name]['cols'][K_TIME][1]:
            if int(v):
                n[int(v)] += 1
    return n


def _swept(tabs, name, k, stamps):
    ps = tabs[name]['pos'].get(k & M32)
    if not ps:
        return False
    e = _entry(tabs, name, ps[0])
    return e[1] in (DONE, RETURNED) and stamps.get(e[0], 0) >= SWEEP_MIN


def _shells(tabs, stamps):
    car = {k: c for c, ks in WYMAN_SHELLS.items() for k in ks}
    out = []
    for k in WYMAN_SHELLS_ALL:
        ps = tabs['U']['pos'].get(k & M32)
        e = _entry(tabs, 'U', ps[0]) if ps else None
        out.append({'key': fl.hexid(k), 'car': car.get(k), 'entry': list(e) if e else None,
                    'found': bool(e) and e[1] in (DONE, RETURNED), 'swept': _swept(tabs, 'U', k, stamps)})
    return out


def _hideout_watch_taken(st, owner):
    o = fl.joaat(owner)
    for q in gangs.SLOTS:
        item = st.value(gangs.B_SLOT_ITEM, q, o)
        if item and gangs.ITEM_LABELS.get(item & M32) in gangs.WATCH_LABELS and st.value(gangs.B_SLOT_TAKEN, q, o):
            return True
    return False


def _hideout_watches(tabs, st, stamps):
    out = []
    for owner, w in HIDEOUT_WATCHES:
        k = WATCHES[w]
        ps = tabs['U']['pos'].get(k & M32)
        e = _entry(tabs, 'U', ps[0]) if ps else (0, 0)
        out.append({'owner': owner, 'name': gangs.MAP_NAMES[owner][1], 'watch': w, 'key': fl.hexid(k),
                    'taken': _hideout_watch_taken(st, owner), 'found': e[1] in (DONE, RETURNED),
                    'swept': _swept(tabs, 'U', k, stamps)})
    return out


def _held_out_watches(tabs, st):
    return {h['watch'] for h in _hideout_watches(tabs, st, {}) if not h['taken']}


def _card_flags(tabs, edits=None):
    q = (edits or {}).get(('I', K_FLAGS), {})
    out = {}
    for k in CARDS:
        i = tabs['I']['pos'][k][0]
        out[k] = int(q[i]) if i in q else _entry(tabs, 'I', i)[1]
    return out


def _sets_plan(tabs):
    plan = []
    for team in CARD_TEAMS:
        players = collections.OrderedDict()
        for k in CARDS:
            if CARD_TEAM[k] == team:
                players.setdefault(CARD_PLAYER[k], []).append(k)
        free = [p for p, ks in players.items()
                if all(not any(_entry(tabs, 'I', i)) for k in ks for i in tabs['I']['pos'][k][:1])]
        if not free:
            plan.append({'team': team, 'name': carddata.TEAM_NAMES[team], 'player': None, 'leftOut': [], 'mark': []})
            continue
        p = min(free, key=lambda x: len(players[x]))
        plan.append({'team': team, 'name': carddata.TEAM_NAMES[team], 'player': p, 'leftOut': players[p],
                     'mark': [k for q, ks in players.items() if q != p for k in ks]})
    return plan


def _card_kind(e, stamps):
    if not any(e):
        return 'zero'
    if e[1] == DONE and e[3] == 0 and e[2] == 1 and stamps.get(e[0], 0) >= SWEEP_MIN:
        return 'bulk'
    if e[1] == DONE and e[3] == 0 and e[2] >= 2:
        return 'again'
    return 'own'


def _back_plan(tabs, stamps, rows):
    out = []
    for team in CARD_TEAMS:
        players = collections.OrderedDict()
        for k in CARDS:
            if CARD_TEAM[k] == team:
                players.setdefault(CARD_PLAYER[k], []).append(k)
        kind = {k: _card_kind(_entry(tabs, 'I', tabs['I']['pos'][k][0]), stamps) for ks in players.values() for k in ks}
        d = {'team': team, 'name': carddata.TEAM_NAMES[team], 'status': None, 'player': None, 'keys': [], 'pockets': {}}
        zero = [p for p, ks in players.items() if all(kind[k] == 'zero' for k in ks)]
        if zero:
            p = min(zero, key=lambda x: len(players[x]))
            d.update(status='open', player=p, keys=list(players[p]))
            out.append(d)
            continue
        if all(any(kind[k] == 'own' for k in ks) for ks in players.values()):
            d['status'] = 'counted'
            out.append(d)
            continue
        cands = []
        for p, ks in players.items():
            if any(kind[k] == 'own' for k in ks):
                continue
            back = [k for k in ks if kind[k] in ('bulk', 'again')]
            held = [x for k in back for x in rows.get(CARD_ITEM[k], [])]
            if back and all(ok for _, ok in held):
                cands.append((len(back), len(ks), p, back, held))
        if not cands:
            d['status'] = 'stuck'
            out.append(d)
            continue
        n, _, p, back, held = min(cands, key=lambda c: c[:2])
        pockets = collections.Counter(who for who, _ in held)
        d.update(status='ready', player=p, keys=back, pockets=dict(pockets))
        out.append(d)
    return out


def _back_rows(b):
    import items
    import money
    try:
        return items.pocket_rows(b, CARD_ITEM.values())
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return None


def _card_items(b, tabs):
    import items
    import money
    try:
        held = items.held_items(b, CARD_ITEM.values())
    except (fl.FeatureError, money.SaveError, ValueError, KeyError, TypeError, AttributeError):
        return None
    flags = _card_flags(tabs)
    found = [k for k in CARDS if flags[k] == DONE]
    miss = [k for k in found if CARD_ITEM[k] not in held]
    return {'held': len(found) - len(miss), 'missing': len(miss), 'sold': sum(1 for k in CARDS if flags[k] == RETURNED)}


def _unnamed_pct(st):
    return {'66d7b9dd': st.value(TP, 0x66d7b9dd), '69ed6abb': st.value(TP, 0x69ed6abb)}


def _ahol_map(s):
    if not any(e[0] == discovery.SEC for e in s.ents):
        return None
    names, recs = discovery._state(s.text(discovery.SEC))
    if AHOL_MAP in names:
        return 'complete'
    return [recs[AHOL_MAP]['found'], recs[AHOL_MAP]['bits']] if AHOL_MAP in recs else 'not_started'


def _unnamed_unique(tabs):
    known = _known_sets()[0]
    return [k for k in tabs['U']['pos'] if k not in known]


def _flamingo_items(tabs):
    items = []
    for suffix, k in FLAMINGOS.items():
        records = []
        for i in tabs['U']['pos'].get(k & M32, []):
            timestamp, flags = _entry(tabs, 'U', i)
            records.append({'index': i, 'timestamp': timestamp, 'flags': flags})
        if not records:
            state = 'missing'
        elif len(records) > 1:
            state = 'duplicate'
        elif records[0]['flags'] in (DONE, RETURNED):
            state = 'recorded_found'
        elif records[0]['timestamp'] == 0 and records[0]['flags'] == 0:
            state = 'zero'
        else:
            state = 'unknown'
        items.append({'suffix': suffix, 'name': 'pinkflamingoslocation' + suffix, 'hash': fl.hexid(k),
                      'state': state, 'records': records})
    return items


def _universe(cat, tabs=None):
    if cat == 'scantargets':
        return {'%03d' % n: k for n, k in enumerate(SCAN146, 1)}
    if cat == 'unidentified':
        if tabs is None:
            raise fl.FeatureError('layout_changed')
        return {fl.hexid(k): k for k in _unnamed_unique(tabs)}
    if cat == 'magazines':
        return dict(MAGAZINES, **MAGAZINE_UNNAMED)
    if cat == 'bookswaps':
        return dict(BOOKSWAPS)
    if cat == 'cards':
        return {fl.hexid(k): k for k in CARDS}
    if cat == 'watches':
        return dict(WATCHES)
    if cat == 'magazinestyles':
        return dict(MAGSTYLES)
    if cat == 'flamingos':
        return dict(FLAMINGOS)
    raise fl.FeatureError('unknown_category')


def _known_sets():
    u = (set(HOOPS) | set(AHOL) | set(FLAMINGOS.values()) | set(MAGAZINES.values()) | set(MAGAZINE_UNNAMED.values()) |
         set(MAGAZINE_PROBABLE) | set(BOOKSWAPS.values()) | set(WATCHES.values()) | set(MAGSTYLES.values()) |
         set(WYMAN.values()) | set(SCAN146) | set(KENTON_TREASURES) | set(WYMAN_SHELLS_ALL))
    i = set(CARDS) | set(DOUBLOONS_OCIO) | set(GOLD_DOUBLOONS) | set(INF303)
    return u, i


def read(b):
    s = fl.Save(b)
    tabs = _tables(s.text(SEC))
    st = fl.Stats(s.text(fl.STATS))
    U, I = 'U', 'I'
    cats = []

    def cat(key, label, entries, found, line, extra=None):
        state = BY_CAT[key][2]
        d = {'key': key, 'label': label, 'entries': entries, 'found': found[0], 'otherState': found[1], 'missing': found[2],
             'line': line, 'state': state, 'reason': REASONS.get(key) if state != 'proven' else None}
        d.update(extra or {})
        cats.append(d)

    mags = list(MAGAZINES.values()) + list(MAGAZINE_UNNAMED.values())
    fm = _found(tabs, U, mags)
    fb = _found(tabs, U, BOOKSWAPS.values())
    cat('magazines', 'MAGAZINES, BOOKS & COMICS FOUND', len(mags), fm, _line(st, 'magazines'),
        {'named': {n: fl.hexid(k) for n, k in MAGAZINES.items()}, 'unnamed': sorted(MAGAZINE_UNNAMED),
         'probable': [fl.hexid(k) for k in MAGAZINE_PROBABLE], 'probableFound': _found(tabs, U, MAGAZINE_PROBABLE)[0],
         'gameTotal': 34, 'needed': 30, 'identified': len(mags) + len(BOOKSWAPS)})
    cat('bookswaps', 'MAGAZINES, BOOKS & COMICS FOUND (book swaps)', len(BOOKSWAPS), fb, _line(st, 'magazines'),
        {'names': 'collectiblelibrarybook001..007', 'gameTotal': 7})
    stamps = _stamps(tabs)
    cf = _found(tabs, I, CARDS)
    card_e = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in CARDS if k in tabs[I]['pos']]
    card_items = _card_items(b, tabs)
    plan = _sets_plan(tabs)
    back_rows = _back_rows(b)
    back = None if back_rows is None else _back_plan(tabs, stamps, back_rows)
    back_read = None if back is None else {
        'teams': [{'team': x['team'], 'name': x['name'], 'status': x['status'], 'player': x['player'],
                   'cards': [CARD_LABEL[k] for k in x['keys']], 'keys': [fl.hexid(k) for k in x['keys']],
                   'pockets': x['pockets']} for x in back],
        'ready': [x['team'] for x in back if x['status'] == 'ready'],
        'open': [x['team'] for x in back if x['status'] == 'open'],
        'counted': [x['team'] for x in back if x['status'] == 'counted']}
    try:
        import guns
        active = guns._active_character(b)
    except Exception:                                  # noqa: BLE001  a save without a player section: no default
        active = None
    cat('cards', 'COLLECTIBLE CARD SETS FOUND', len(CARDS), cf, _line(st, 'cardsets'),
        {'foundCountSum': sum(e[2] for e in card_e), 'counter': st.value(NC, 'collectiblecards'),
         'counterMatches': st.value(NC, 'collectiblecards') == cf[0], 'sets': 18, 'needed': 15,
         'turnedIn': sum(1 for e in card_e if e[3]), 'turnedInSum': sum(e[3] for e in card_e),
         'setsTurnedIn': st.value(*CARD_SETS_TURNED_IN),
         'soldDollars': st.value('lifetimemoneyearned', 'soldsportscards'),
         'needs': "choice['card_items'] = 'skip' or 'give' (with card_character: one pocket row per card found)",
         'items': card_items, 'activeCharacter': active,
         'setsButOne': {'teams': [{'team': p['team'], 'name': p['name'], 'player': p['player'],
                                   'leftOut': [CARD_LABEL[k] for k in p['leftOut']],
                                   'toMark': sum(1 for k in p['mark'] if not any(_entry(tabs, I, tabs[I]['pos'][k][0])))}
                                  for p in plan],
                        'open': sum(1 for p in plan if p['player']),
                        'toMark': sum(1 for p in plan for k in p['mark'] if not any(_entry(tabs, I, tabs[I]['pos'][k][0])))},
         'setsCompleted': st.value(*CARD_SETS_DONE), 'allSets': st.value(*ALL_SETS),
         'setsBack': back_read})
    fw = _found(tabs, U, WATCHES.values())
    hideouts = _hideout_watches(tabs, st, stamps)
    cat('watches', 'DISCOVERED STYLES (luxury watches)', len(WATCHES), fw, _line(st, 'styles'),
        {'brands': {br: _found(tabs, U, [v for n, v in WATCHES.items() if n[:-3] == br])[0] for br, _ in WATCH_BRANDS},
         'gameTotal': 34, 'needs': "choice['watch_items'] = 'skip' (watch garments are not added to the wardrobe)",
         'hideouts': hideouts, 'hideoutHeld': sum(1 for h in hideouts if not h['taken'] and not h['found'])})
    fs = _found(tabs, U, MAGSTYLES.values())
    cat('magazinestyles', 'DISCOVERED STYLES (magazine styles)', len(MAGSTYLES), fs, _line(st, 'styles'),
        {'groups': {g: _found(tabs, U, [v for n, v in MAGSTYLES.items() if n[:-3] == g])[0] for g, _, _ in MAGSTYLE_GROUPS},
         'gameTotal': 45, 'unidentified': 6, 'stylesLineNeeded': 70, 'stylesIdentified': len(WATCHES) + len(MAGSTYLES)})
    cat('flamingos', 'COCAINE FLAMINGOS DESTROYED', len(FLAMINGOS), _found(tabs, U, FLAMINGOS.values()),
        {'label': 'COCAINE FLAMINGOS DESTROYED', 'of': 100, 'percentRowCandidates': _unnamed_pct(st)},
        {'names': 'pinkflamingoslocation<NNN><a-d>', 'needed': 100, 'items': _flamingo_items(tabs)})
    gate = scan_gate(tabs, st)
    held = {'scanGate': gate, 'blocked': None if gate['open'] else 'mission_scans'}
    cat('scantargets', 'UNDERWATER DISCOVERIES + WAiNK LOCATIONS (the 146-key family)', len(SCAN146), _found(tabs, U, SCAN146), _line(st, 'waink'),
        dict(held, underwaterLine=_line(st, 'underwater'), needs='both lines are set to 100 when all 146 are found'))
    unk_keys = [k for k in tabs[U]['pos'] if k not in _known_sets()[0]]
    cat('unidentified', 'UNIDENTIFIED COLLECTIBLES (97 unnamed unique keys, the playlist posters among them)', len(unk_keys),
        _found(tabs, U, unk_keys), {'label': 'UNIQUE PLAYLISTS COMPLETED', 'of': 2, 'percentRowCandidates': _unnamed_pct(st)},
        dict(held, wymanShells={c: _found(tabs, U, ks)[0] for c, ks in WYMAN_SHELLS.items()},
             wymanShellsLeftOut=len(WYMAN_SHELLS_ALL)))
    ex_u, ex_i = list(AHOL), list(GOLD_DOUBLOONS) + list(INF303)
    fx_u, fx_i = _found(tabs, U, ex_u), _found(tabs, I, ex_i)
    cat('extras', 'EXTRA COLLECTIBLES (Ahol street art, gold doubloons, meteorites)', len(ex_u) + len(set(ex_i)),
        (fx_u[0] + fx_i[0], fx_u[1] + fx_i[1], fx_u[2] + fx_i[2]), None,
        {'ahol': fx_u[0], 'goldDoubloons': _found(tabs, I, GOLD_DOUBLOONS)[0],
         'meteorites': _found(tabs, I, list(dict.fromkeys(METEORITES)))[0], 'aholMap': _ahol_map(s)})
    cat('underwater', 'UNDERWATER DISCOVERIES FOUND', 33, _found(tabs, U, UNDERWATER_KNOWN), _line(st, 'underwater'),
        dict(held, identified=len(UNDERWATER_KNOWN), family146Found=_found(tabs, U, SCAN146)[0]))
    cat('waink', 'WAiNK LOCATIONS SCANNED', 108, (0, 0, 0), _line(st, 'waink'), dict(held, identified=0, needed=100))
    cat('playlists', 'UNIQUE PLAYLISTS COMPLETED', 5, (0, 0, 0),
        {'label': 'UNIQUE PLAYLISTS COMPLETED', 'of': 2, 'percentRowCandidates': _unnamed_pct(st)},
        dict(held, identified=0, posters={'The Sniper of La Perle': 4, 'The Vault Radio': 1}))
    dbl = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in DOUBLOONS_OCIO]
    tre = [_entry(tabs, U, tabs[U]['pos'][k][0]) for k in KENTON_TREASURES if k in tabs[U]['pos']]
    kl, sets = _line(st, 'kenton'), st.value(*KENTON_SETS)
    t_found = sum(1 for e in tre if e[1] in (DONE, RETURNED)) + sum(1 for e in dbl if e[1] == DONE)
    t_other = sum(1 for e in tre if e[1] not in (0, DONE, RETURNED)) + sum(1 for e in dbl if e[1] not in (0, DONE))
    cat('kenton', 'KENTON SETS COMPLETED', len(KENTON_TREASURES) + len(DOUBLOONS_OCIO),
        (t_found, t_other, len(KENTON_TREASURES) - len(tre)), kl,
        {'counter': sets, 'counterRow': 'numcollected.collectiblesetscompleted',
         'counterMatches': None if sets is None or kl['percent'] is None
         else abs(fl.pct32(sets, kl['of']) - kl['percent']) <= 2e-6,
         'treasures': {'entries': len(KENTON_TREASURES), 'found': sum(1 for e in tre if e[1] in (DONE, RETURNED)),
                       'returned': sum(1 for e in tre if e[1] == RETURNED)},
         'doubloonPickupsOcio': {'entries': 4, 'found': sum(1 for e in dbl if e[1] == DONE),
                                 'doubloons': sum(e[2] for e in dbl), 'of': 10},
         'soldDollars': st.value('lifetimemoneyearned', 'soldkentontreasures'), 'sets': 6, 'needed': 5})
    gd = [_entry(tabs, I, tabs[I]['pos'][k][0]) for k in GOLD_DOUBLOONS]
    other = {
        'hoops': {'entries': 100, 'found': _found(tabs, U, HOOPS)[0], 'module': 'hoops'},
        'aholStreetArt': {'entries': 112, 'found': _found(tabs, U, AHOL)[0], 'checklistLine': None},
        'wymanCars': {'entries': 5, 'found': _found(tabs, U, WYMAN.values())[0], 'checklistLine': None},
        'scanFamily146': {'entries': 146, 'found': _found(tabs, U, SCAN146)[0],
                          'foundNumbers': [n for n, k in enumerate(SCAN146, 1) if _entry(tabs, U, tabs[U]['pos'][k][0])[1] == DONE]},
        'goldDoubloons': {'entries': 99, 'found': sum(1 for e in gd if e[1] == DONE), 'doubloons': sum(e[2] for e in gd),
                          'foundNumbers': [n for n, e in enumerate(gd, 1) if e[1] == DONE]},
        'infinite303': {'entries': 303, 'found': _found(tabs, I, INF303)[0], 'listedTwice': 'bb37d528',
                        'what': 'meteorites'},
        'wymanShells': {'entries': len(WYMAN_SHELLS_ALL), 'shells': _shells(tabs, stamps)},
    }
    shells = other['wymanShells']['shells']
    other['wymanShells'].update(found=sum(1 for x in shells if x['found']), swept=sum(1 for x in shells if x['swept']))
    repairs = {'cardItems': None if card_items is None else {'missing': card_items['missing'], 'held': card_items['held']},
               'cardsBack': None if back_read is None else {'ready': back_read['ready'], 'experimental': True},
               'wymanShells': {'swept': [x['key'] for x in shells if x['swept']], 'experimental': True},
               'hideoutWatches': {'stuck': [{'owner': h['owner'], 'name': h['name'], 'watch': h['watch']}
                                            for h in hideouts if h['swept'] and not h['taken']], 'experimental': True}}
    known_u, known_i = _known_sets()
    unk_u = [k for k in tabs[U]['pos'] if k not in known_u]
    unk_i = [k for k in tabs[I]['pos'] if k not in known_i]
    found_unk_keys = [fl.hexid(k) for k in unk_u if _entry(tabs, U, tabs[U]['pos'][k][0]) != (0, 0)] + \
        [fl.hexid(k) for k in unk_i if any(_entry(tabs, I, tabs[I]['pos'][k][0]))]
    found_unk = len(found_unk_keys)
    styles_found = fw[0] + fs[0]
    return {'feature': FEATURE, 'saveTime': _save_time(s), 'categories': cats, 'other': other, 'repairs': repairs,
            'lines': {'magazines': {'identifiedFound': fm[0] + fb[0], 'line': _line(st, 'magazines')},
                      'styles': {'identifiedFound': styles_found, 'line': _line(st, 'styles')}},
            'tables': {'unique': N_ENTRIES['U'], 'infinite': N_ENTRIES['I'], 'infiniteKeys': len(tabs[I]['pos']),
                       'unidentifiedUnique': len(unk_u), 'unidentifiedInfinite': len(unk_i), 'unidentifiedFound': found_unk,
                       'unidentifiedFoundKeys': found_unk_keys,
                       'turnedIn': sum(1 for i in range(N_ENTRIES['I']) if _entry(tabs, I, i)[3])},
            'possible': [c['key'] for c in cats if c['state'] == 'proven' and c['found'] < c['entries']],
            'risk': 'medium',
            'notes': ['Proven: magazines (9 of 34), cards (480), luxury watches (34; garments not added). Experimental: '
                      'book swaps (7), magazine styles (39), flamingos (125). Refused: underwater, WAiNK, playlists, Kenton.',
                      'Kenton is read only: its counter (collectible sets completed), the 30 treasures and the doubloons.',
                      'Cards a player turned in (turnedIn) are reported; the card-set percentage may follow sets '
                      'turned in rather than cards found, which no save settles.',
                      'DISCOVERED STYLES reaches 70 / 70 only with the watches and the experimental magazine styles (73 keys).',
                      'Extras (experimental) write gold doubloons and meteorites the way the game writes a pickup '
                      '(with numcollected.collectibles, not in the pockets) and complete the Ahol map category.',
                      'Marking pickups found may stop them spawning in the world; keep the backup.']}


def _select(sel, universe, code):
    if sel == 'all':
        return list(universe.items())
    if isinstance(sel, str) or not isinstance(sel, (list, tuple)):
        raise fl.FeatureError('bad_request')
    by_hex = {fl.hexid(k): (n, k) for n, k in universe.items()}
    out = []
    for x in sel:
        x = str(x).lower()
        if x in universe:
            out.append((x, universe[x]))
        elif x.replace('0x', '') in by_hex:
            out.append(by_hex[x.replace('0x', '')])
        else:
            raise fl.FeatureError(code)
    return list(dict.fromkeys(out))


def _mark(tabs, name, keys, new, edits, log, what):
    n = 0
    for label, k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            raise fl.FeatureError('layout_changed')
        for i in ps[:1]:
            cur = _entry(tabs, name, i)
            if cur[1] in (DONE, RETURNED):
                continue
            if any(cur):
                log.append({'what': 'entry_kept', 'category': what, 'key': fl.hexid(k), 'value': list(cur)})
                continue
            if i in edits.get((name, K_FLAGS), {}):
                continue
            for col, v in new.items():
                edits.setdefault((name, col), {})[i] = b'%d' % v
            n += 1
    return n


def _newly(tabs, edits, name, keys):
    queued = edits.get((name, K_FLAGS), {})
    return sum(1 for k in dict.fromkeys(keys) if (tabs[name]['pos'].get(k & M32) or [None])[0] in queued)


def _write(t, tabs, edits):
    spans = []
    for (name, col), changes in edits.items():
        span, cur = fl.typed_values(t, tabs[name]['cols'][col][0])
        if span is None or len(cur) != N_ENTRIES[name]:
            raise fl.FeatureError('verify_failed')
        toks = list(cur)
        for i, tok in changes.items():
            toks[i] = tok
        spans.append((span, toks))
    for (a, e), toks in sorted(spans, key=lambda x: -x[0][0]):
        t = t[:a] + b','.join(toks) + t[e:]
    return t


def _categories(choice):
    cats = choice.get('categories', 'all')
    if cats == 'all':
        cats = list(WRITABLE)
    if isinstance(cats, str) or not isinstance(cats, (list, tuple)):
        raise fl.FeatureError('bad_request')
    out = []
    for c in cats:
        out.extend(ALIASES.get(c, (c,)))
    return list(dict.fromkeys(out))


NO_SELECT = ('kenton', 'extras')
SEL_CODES = {'magazines': 'unknown_magazine', 'bookswaps': 'unknown_bookswap', 'cards': 'unknown_card',
             'watches': 'unknown_watch', 'magazinestyles': 'unknown_style', 'flamingos': 'unknown_flamingo',
             'scantargets': 'unknown_scan', 'unidentified': 'unknown_collectible', 'kenton': 'unknown_kenton',
             'extras': 'unknown_extra'}
SHAPES = {'magazines': ('U', 'one'), 'bookswaps': ('U', 'one'), 'cards': ('I', 'card'), 'watches': ('U', 'now'),
          'magazinestyles': ('U', 'now'), 'flamingos': ('U', 'now'), 'scantargets': ('U', 'now'), 'unidentified': ('U', 'now')}
OCIO_COUNTS = (3, 3, 3, 1)
EXTRA_INFINITE = list(dict.fromkeys(GOLD_DOUBLOONS + INF303))


def _jobs(c, sel, tabs, now):
    if c == 'kenton':
        treasures = [('%02d' % n, k) for n, k in enumerate(KENTON_TREASURES, 1)]
        return [('U', treasures, {K_TIME: now, K_FLAGS: RETURNED})] + [
            ('I', [(fl.hexid(k), k)], {K_TIME: now, K_FLAGS: DONE, K_COUNT: n}) for k, n in zip(DOUBLOONS_OCIO, OCIO_COUNTS)]
    if c == 'extras':
        return [('U', [(fl.hexid(k), k) for k in AHOL], {K_TIME: now, K_FLAGS: DONE}),
                ('I', [(fl.hexid(k), k) for k in EXTRA_INFINITE], {K_TIME: now, K_FLAGS: DONE, K_COUNT: 1})]
    table, shape = SHAPES[c]
    if shape == 'one':
        new = {K_TIME: 1, K_FLAGS: DONE}
    elif shape == 'now':
        new = {K_TIME: now, K_FLAGS: DONE}
    else:
        new = {K_TIME: now, K_FLAGS: DONE, K_COUNT: 1}
    return [(table, sel, new)]


def _all_found(tabs, edits, name, keys):
    for k in keys:
        ps = tabs[name]['pos'].get(k & M32)
        if not ps:
            return False
        i = ps[0]
        flag = edits.get((name, K_FLAGS), {}).get(i)
        flag = int(flag) if flag is not None else _entry(tabs, name, i)[1]
        if flag not in (DONE, RETURNED):
            return False
    return True


REPAIRS = ('card_items', 'wyman_shells', 'hideout_watches', 'cards_back')
REPAIR_EXP = {'wyman_shells': 'wymanshells', 'hideout_watches': 'hideoutwatches',
              'cards_back': 'cardsback'}


def _reset(tabs, name, i, edits):
    for col in COLS[name][1:]:
        edits.setdefault((name, col), {})[i] = b'0'


def _give_cards(b, tabs, edits, who):
    import items
    flags = _card_flags(tabs, edits)
    found = [k for k in CARDS if flags[k] == DONE]
    held = items.held_items(b, CARD_ITEM.values())
    give = [k for k in found if CARD_ITEM[k] not in held]
    if not give:
        return b, []
    out, n = items.add_pocket_rows(b, who, [CARD_ITEM[k] for k in give])
    after = items.held_items(out, CARD_ITEM.values())
    if n != len(give) or any(CARD_ITEM[k] not in after for k in found) or after - held != {CARD_ITEM[k] for k in give}:
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'card_items', 'label': 'Collectible card items given (%s)' % who.capitalize(), 'from': len(found) - len(give),
                  'to': len(found), 'character': who, 'items': n, 'cards': [fl.hexid(k) for k in give]}]


def apply(b, choice=None):
    choice = choice or {}
    cats = _categories(choice)
    raw = choice.get('categories', 'all')
    exp = set(choice.get('experimental') or ())
    for name in list(exp) + [x for x in (raw if isinstance(raw, (list, tuple)) else ()) if x == 'everything']:
        exp |= set(ALIASES.get(name, ()))
    for c in cats:
        if c not in BY_CAT:
            raise fl.FeatureError('unknown_category')
        if BY_CAT[c][2] == 'refused':
            raise fl.FeatureError(BY_CAT[c][3])
        if BY_CAT[c][2] == 'experimental' and c not in exp:
            raise fl.FeatureError('unproven_format')
    repairs = choice.get('repair') or []
    if isinstance(repairs, str) or not isinstance(repairs, (list, tuple)) or any(r not in REPAIRS for r in repairs):
        raise fl.FeatureError('bad_request')
    for r in repairs:
        if r in REPAIR_EXP and REPAIR_EXP[r] not in exp:
            raise fl.FeatureError('unproven_format')
    card_items = choice.get('card_items')
    if 'cards' in cats and card_items not in ('skip', 'give'):
        raise fl.FeatureError('card_items_unknown')
    if 'watches' in cats and choice.get('watch_items') != 'skip':
        raise fl.FeatureError('watch_items_unknown')
    give = ('cards' in cats and card_items == 'give') or 'card_items' in repairs
    who = choice.get('card_character')
    if give and who not in CARD_CHARACTERS:
        raise fl.FeatureError('bad_request')
    sets_pick = 'cards' in cats and choice.get('cards') == 'sets_but_one'
    if sets_pick and ('cardsets' not in exp or card_items != 'give'):
        raise fl.FeatureError('unproven_format' if 'cardsets' not in exp else 'bad_request')
    back_sets = None
    if 'cards_back' in repairs:
        if 'cards' in cats:
            raise fl.FeatureError('bad_request')
        back_sets = choice.get('card_sets')
        if back_sets != 'all':
            if isinstance(back_sets, str) or not isinstance(back_sets, (list, tuple)) or not back_sets:
                raise fl.FeatureError('bad_request')
            if any(x not in CARD_TEAMS for x in back_sets):
                raise fl.FeatureError('unknown_card_set')
            back_sets = list(dict.fromkeys(back_sets))

    s = fl.Save(b)
    t = s.text(SEC)
    tabs = _tables(t)
    now = _save_time(s)
    st = fl.Stats(s.text(fl.STATS))
    stamps = _stamps(tabs)
    gate_log = []
    names = [x for x in (raw if isinstance(raw, (list, tuple)) else ()) if x != 'everything']
    for held_cat in GATED:
        if held_cat not in cats:
            continue
        gate = scan_gate(tabs, st)
        if gate['open']:
            continue
        if any(held_cat in ALIASES.get(x, (x,)) for x in names):
            raise fl.FeatureError('mission_scans')
        cats.remove(held_cat)
        gate_log.append({'what': held_cat + '_left_out', 'code': 'mission_scans', 'waitingFor': gate['waitingFor']})
    sels, plan = {}, None
    for c in cats:
        if c in NO_SELECT:
            sels[c] = None
        elif c == 'cards' and sets_pick:
            plan = _sets_plan(tabs)
            sels[c] = [(fl.hexid(k), k) for p in plan for k in p['mark']]
        else:
            sels[c] = _select(choice.get(c, 'all'), _universe(c, tabs), SEL_CODES[c])
    if 'watches' in sels:
        held_out = _held_out_watches(tabs, st)
        left = [n for n, _ in sels['watches'] if n in held_out]
        sels['watches'] = [x for x in sels['watches'] if x[0] not in held_out]
        if left:
            gate_log.append({'what': 'hideout_watches_left_out', 'watches': sorted(left)})
    edits, log, marked = {}, list(gate_log), {}
    for c in cats:
        marked[c] = 0
        for table, keys, new in _jobs(c, sels[c], tabs, now):
            marked[c] += _mark(tabs, table, keys, new, edits, log, c)
        item = {'what': c, 'marked': marked[c]}
        if BY_CAT[c][2] == 'experimental':
            item['experimental'] = True
        if c not in NO_SELECT:
            table, shape = SHAPES[c]
            item['entry'] = [1 if shape == 'one' else now, DONE] + ([1, 0] if table == 'I' else [])
        log.append(item)
    if plan is not None:
        log.append({'what': 'card_sets_left_open', 'experimental': True,
                    'teams': [{'team': p['team'], 'name': p['name'], 'player': p['player'],
                               'leftOut': [CARD_LABEL[k] for k in p['leftOut']]} for p in plan]})

    unmarked = {'styles': 0, 'collectibles': 0}
    if 'wyman_shells' in repairs:
        reset = [k for k in WYMAN_SHELLS_ALL if _swept(tabs, 'U', k, stamps)]
        for k in reset:
            _reset(tabs, 'U', tabs['U']['pos'][k][0], edits)
        log.append({'what': 'wyman_shells_reset', 'experimental': True, 'reset': [fl.hexid(k) for k in reset],
                    'kept': [fl.hexid(k) for k in WYMAN_SHELLS_ALL if k not in reset and _found(tabs, 'U', [k])[0]]})
    if 'hideout_watches' in repairs:
        fixed = [h for h in _hideout_watches(tabs, st, stamps) if h['swept'] and not h['taken']]
        for h in fixed:
            _reset(tabs, 'U', tabs['U']['pos'][WATCHES[h['watch']]][0], edits)
        unmarked['styles'] = unmarked['collectibles'] = len(fixed)
        log.append({'what': 'hideout_watches_reset', 'experimental': True,
                    'hideouts': [{'owner': h['owner'], 'name': h['name'], 'watch': h['watch']} for h in fixed]})

    back_log, back_items, back_cards = None, [], 0
    if back_sets is not None:
        rows = _back_rows(b)
        if rows is None:
            raise fl.FeatureError('items_layout')
        bplan = {x['team']: x for x in _back_plan(tabs, stamps, rows)}
        want = [x for x in CARD_TEAMS if bplan[x]['status'] == 'ready'] if back_sets == 'all' else back_sets
        for team in want:
            if bplan[team]['status'] in ('counted', 'stuck'):
                raise fl.FeatureError('card_set_not_offered', '%s: %s' % (bplan[team]['name'], bplan[team]['status']))
        done = [bplan[x] for x in want if bplan[x]['status'] == 'ready']
        reset = [k for x in done for k in x['keys']]
        if reset:
            gone = sum(_entry(tabs, 'I', tabs['I']['pos'][k][0])[2] for k in reset)
            for k in reset:
                _reset(tabs, 'I', tabs['I']['pos'][k][0], edits)
            kept = sum(e[2] for k in CARDS for e in [_entry(tabs, 'I', tabs['I']['pos'][k][0])]
                       if k not in reset and _card_kind(e, stamps) != 'bulk')
            cur = st.value(NC, 'collectiblecards')
            if cur is None or st.value(NC, 'collectibles') is None:
                raise fl.FeatureError('layout_changed')
            new = min(cur, max(kept, cur - gone))
            back_cards = cur - new
            if back_cards:
                st.set(NC, 'collectiblecards', new, 'numcollected.collectiblecards')
                st.set(NC, 'collectibles', max(0, st.value(NC, 'collectibles') - back_cards), 'numcollected.collectibles')
            back_items = [CARD_ITEM[k] for k in reset if CARD_ITEM[k] in rows]
            back_log = {'what': 'card_sets_back', 'experimental': True, 'label': 'Collectible cards put back on the map',
                        'from': len(reset), 'to': 0, 'reset': len(reset),
                        'sets': [{'team': x['team'], 'name': x['name'], 'player': x['player'],
                                  'cards': [CARD_LABEL[k] for k in x['keys']], 'pockets': x['pockets']} for x in done],
                        'counterLowered': back_cards, 'setsCompleted': st.value(*CARD_SETS_DONE),
                        'cardSetPercent': st.value(TP, 'soldsportscards')}
            log.append(back_log)

    for line, members in LINE_SETS.items():
        n = sum(marked.get(c, 0) for c in members) - unmarked.get(line, 0)
        if n:
            ln = _line(st, line)
            if ln['percent'] is None:
                raise fl.FeatureError('layout_changed')
            st.set(TP, checklist.BY_KEY[line]['qual'], fl.pct32(max(0, ln['value'] + n), ln['of']), LINE_LABELS[line])
    picked = {}
    if 'extras' in cats:
        picked = {'doubloons': _newly(tabs, edits, 'I', GOLD_DOUBLOONS), 'meteorites': _newly(tabs, edits, 'I', METEORITES)}
        next(x for x in log if x.get('what') == 'extras').update(ahol=_newly(tabs, edits, 'U', AHOL), **picked)
    n_coll = marked.get('cards', 0) + marked.get('watches', 0) + marked.get('magazinestyles', 0) + sum(picked.values()) \
        - unmarked['collectibles']
    if n_coll:
        cur = st.value(NC, 'collectibles')
        if cur is None:
            raise fl.FeatureError('layout_changed')
        st.set(NC, 'collectibles', max(0, cur + n_coll), 'numcollected.collectibles')
    if marked.get('cards'):
        cur = st.value(NC, 'collectiblecards')
        if cur is None:
            raise fl.FeatureError('layout_changed')
        st.set(NC, 'collectiblecards', cur + marked['cards'], 'numcollected.collectiblecards')
        left = [k for k in CARDS for i in tabs['I']['pos'][k]
                if _entry(tabs, 'I', i)[1] not in (DONE, RETURNED) and i not in edits.get(('I', K_FLAGS), {})]
        if not left:
            st.set(TP, 'soldsportscards', fl.pct32(15, 15), 'Collectible card sets, part of 100% completion')
        else:
            log.append({'what': 'card_set_percent_unchanged', 'cardsStillUnfound': len(left)})
        if not give:
            log.append({'what': 'card_items_not_added', 'cards': marked['cards']})
    if 'cards' in cats and not marked.get('cards') and _all_found(tabs, edits, 'I', CARDS):
        st.set(TP, 'soldsportscards', fl.pct32(15, 15), 'Collectible card sets, part of 100% completion')
    if marked.get('watches'):
        log.append({'what': 'watch_items_not_added', 'watches': marked['watches']})
    if marked.get('magazinestyles'):
        log.append({'what': 'store_unlocks_not_verified', 'styles': marked['magazinestyles']})
    if marked.get('flamingos') is not None:
        log.append({'what': 'flamingo_percent_not_written', 'note': 'percentage rows 66d7b9dd/69ed6abb not identified'})

    def put(base, qual, v, label):
        if not st.set(base, qual, v, label):
            raise fl.FeatureError('layout_changed')
    if 'scantargets' in cats and _all_found(tabs, edits, 'U', SCAN146):
        for line in ('waink', 'underwater'):
            put(TP, checklist.BY_KEY[line]['qual'], 100.0, 'WAiNK and underwater, part of 100% completion')
    unnamed = _unnamed_unique(tabs)
    if 'unidentified' in cats and _all_found(tabs, edits, 'U', unnamed):
        if _all_found(tabs, edits, 'U', list(MAGAZINES.values()) + list(MAGAZINE_UNNAMED.values()) + list(BOOKSWAPS.values())):
            put(TP, 'booksandmagazines', 100.0, LINE_LABELS['magazines'])
        if _all_found(tabs, edits, 'U', list(WATCHES.values()) + list(MAGSTYLES.values())):
            put(TP, 'styles', 100.0, LINE_LABELS['styles'])
    if ('flamingos' in cats or 'unidentified' in cats) and _all_found(tabs, edits, 'U', list(FLAMINGOS.values())) \
            and _all_found(tabs, edits, 'U', unnamed):
        for row in (0x66d7b9dd, 0x69ed6abb):
            put(TP, row, 100.0, 'Cocaine flamingos / unique playlists, part of 100% completion')
        log[:] = [x for x in log if x.get('what') != 'flamingo_percent_not_written']
    if 'kenton' in cats and _all_found(tabs, edits, 'U', KENTON_TREASURES) and _all_found(tabs, edits, 'I', DOUBLOONS_OCIO):
        if (st.value(*KENTON_SETS) or 0) < 6:
            put(KENTON_SETS[0], KENTON_SETS[1], 6, 'Kenton sets completed')
        put(TP, 'soldkentontreasures', 100.0, 'Kenton sets, part of 100% completion')
        log.append({'what': 'kenton_payment_not_written', 'note': 'lifetimemoneyearned.soldkentontreasures stays as it is'})

    if edits:
        s.set_text(SEC, _write(t, tabs, edits))
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError('layout_changed')
    txt, slog = st.apply()
    if edits or slog:
        s.set_text(fl.STATS, txt)
        out, log = s.build(), log + slog
    else:
        out, log = b, []
    if 'extras' in cats and _all_found(tabs, edits, 'U', AHOL) \
            and discovery.writable_collectible(discovery.collectible_state(out, AHOL_MAP), AHOL_MAP):
        out, mlog = discovery.complete_collectible(out, [AHOL_MAP])
        log += mlog
    if back_items:
        import items
        out, gone_rows = items.drop_pocket_rows(out, back_items)
        if items.held_items(out, back_items):
            raise fl.FeatureError('verify_failed')
        back_log['itemsTakenOut'] = {w: len(v) for w, v in gone_rows.items()}
    if give:
        out, glog = _give_cards(out, tabs, edits, who)
        log += glog
    return out, log
