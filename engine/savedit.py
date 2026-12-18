# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import json, math, re
from collections import namedtuple

import itemnames
import money
import statnames

M32 = 0xffffffff
joaat = money.joaat
AUTOSAVE_FILE, AUTOSAVE_MAX = 'sdimg_sce_sdmemory', 2080000


class SaveError(money.SaveError):
    pass


STAT_PATH = ('$0x7a47cb05', '$0x0635cbd9')
K_BASE, K_QUAL, K_OWNER, K_VAL = '$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78', '$0x450ce2f0'
T_BASE, T_QUAL, T_OWNER = '$0x50983a95', '$0x592f1d24', '$0xe93457ea'
GROUP_TYPES = {
    '$0x085ee24c': 'int32', '$0x0d49085d': 'float', '$0x77096582': 'bool', '$0x21b27639': 'bool',
    '$0x456ae73c': 'u8', '$0xa17a2c2b': 'int16', '$0x40ee3695': 'u32', '$0x97232209': 'int64', '$0x35e4daa8': 'int64',
}
TYPE_RANGE = {'int32': (0, 2**31 - 1), 'u32': (0, 2**32 - 1), 'int64': (0, 2**63 - 1), 'int16': (0, 2**15 - 1),
              'u8': (0, 127), 'float': (0.0, 1e12)}
MONEY_GROUP = '$0x97232209'
TELEPORT = True
MONEY_BASES = (money.STAT_CHECKING, money.STAT_CASH_PLUS_CHECKING, money.STAT_SAVINGS, money.STAT_CASH, money.STAT_STASH)
VAL_RE = re.compile(rb'"\$0x450ce2f0":(?:\{"\$content":"[a-z0-9_]+","\$data":)?\[')

_BASE_NAMES = {joaat(n): n for n in statnames.BASE_NAMES}
_QUAL_NAMES = {joaat(n): n for n in statnames.QUALIFIER_NAMES}
_OWNER_NAMES = {joaat(n): n for n in statnames.OWNER_NAMES}


def _arr(x):
    if isinstance(x, dict):
        return x.get('$data') or []
    return x or []


def stat_rows(sec_txt):
    root = json.loads(sec_txt)[STAT_PATH[0]][STAT_PATH[1]]
    groups = {}
    for g, t in GROUP_TYPES.items():
        v = root.get(g)
        if not isinstance(v, dict):
            continue
        cols = [_arr(v.get(k)) for k in (K_BASE, K_QUAL, K_OWNER, K_VAL)]
        if any(len(c) != len(cols[0]) for c in cols):
            raise SaveError('layout_changed')
        groups[g] = {'type': t, 'base': cols[0], 'qual': cols[1], 'owner': cols[2], 'value': cols[3]}
    tables = {k: [h & M32 for h in _arr(root.get(key))] for k, key in (('base', T_BASE), ('qual', T_QUAL), ('owner', T_OWNER))}
    return groups, tables


def money_bases(names=None):
    if names is None:
        return MONEY_BASES
    sb = money.stash_base(names)
    return tuple(i for i in (*money.money_bases(names).values(), sb) if i is not None)


def is_protected(group, base_index, bases=MONEY_BASES):
    return group == MONEY_GROUP and base_index in bases


def _fmt(t, v):
    if t == 'bool':
        return b'true' if v else b'false'
    if t == 'float':
        return b'%.6f' % v
    return b'%d' % v


def _parse_tok(t, tok):
    tok = tok.strip()
    if t == 'bool':
        if tok in (b'true', b'false'):
            return tok == b'true'
        raise SaveError('verify_failed')
    return float(tok) if t == 'float' else int(tok)


def _same(t, a, b):
    if t == 'bool':
        return bool(a) == bool(b)
    if t == 'float':
        return abs(float(a) - float(b)) <= max(1e-6, abs(float(b)) * 1e-6)
    return int(a) == int(b)


def coerce(t, v):
    if t == 'bool':
        if isinstance(v, bool):
            return v
        if v in (0, 1):
            return bool(v)
        raise SaveError('bad_value')
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SaveError('bad_value')
    lo, hi = TYPE_RANGE[t]
    if t == 'float':
        f = float(v)
        if not math.isfinite(f) or not lo <= f <= hi:
            raise SaveError('out_of_range')
        return f
    if isinstance(v, float) and not v.is_integer():
        raise SaveError('bad_value')
    i = int(v)
    if not lo <= i <= hi:
        raise SaveError('out_of_range')
    return i


def _val_span(txt, group, count):
    key = b'"%s":' % group.encode()
    g = txt.find(key)
    if g < 0 or txt.find(key, g + 1) >= 0:
        raise SaveError('layout_changed')
    k = txt.find(b'"$0x450ce2f0":', g)
    m = VAL_RE.match(txt, k) if k >= 0 else None
    if not m:
        raise SaveError('layout_changed')
    s = m.end()
    e = txt.index(b']', s)
    if (txt[s:e].count(b',') + 1 if e > s else 0) != count:
        raise SaveError('layout_changed')
    return s, e


LIFETIME_EARNED = 0xd5188146
EARN_SOURCES = {joaat(q) for q in ('tasks', 'robberies', 'safe', 'till', 'pickups')}


def _apply_stats(txt, changes):
    groups, tables = stat_rows(txt)
    prot = money_bases(tables['base'])
    final, explicit_total, log = {}, set(), []
    for ch in changes:
        g = ch.get('group')
        G = groups.get(g)
        r = int(ch['row'])
        if not G or not 0 <= r < len(G['value']):
            raise SaveError('stale_item')
        if (G['base'][r], G['qual'][r], G['owner'][r]) != (int(ch['base']), int(ch['qual']), int(ch['owner'])):
            raise SaveError('stale_item')
        if not _same(G['type'], G['value'][r], ch['value']):
            raise SaveError('stale_item')
        if is_protected(g, G['base'][r], prot):
            raise SaveError('protected_stat')
        nv = coerce(G['type'], ch['newValue'])
        if _same(G['type'], nv, G['value'][r]):
            continue
        final[(g, r)] = nv
        if G['owner'][r] == 0:
            explicit_total.add((g, r))
        log.append({'what': 'stat', 'group': g, 'row': r, 'label': ch.get('label') or '', 'from': G['value'][r], 'to': nv})

    where = {}
    for g, G in groups.items():
        for r in range(len(G['value'])):
            where[(g, G['base'][r], G['qual'][r], G['owner'][r])] = r
    for (g, r) in list(final):
        G = groups[g]
        if G['type'] == 'bool' or G['owner'][r] not in (1, 2):
            continue
        k = (g, G['base'][r], G['qual'][r])
        r0, r1, r2 = (where.get(k + (o,)) for o in (0, 1, 2))
        if None in (r0, r1, r2) or (g, r0) in explicit_total:
            continue
        v0, v1, v2 = (G['value'][x] for x in (r0, r1, r2))
        if not _same(G['type'], v0, v1 + v2):
            continue
        total = coerce(G['type'], final.get((g, r1), v1) + final.get((g, r2), v2))
        if not _same(G['type'], total, v0):
            final[(g, r0)] = total
            log.append({'what': 'stat_total', 'group': g, 'row': r0, 'from': v0, 'to': total})

    A, Q = tables['base'], tables['qual']
    delta = {1: 0, 2: 0}
    for (g, r), nv in list(final.items()):
        G = groups[g]
        if A[G['base'][r]] == LIFETIME_EARNED and G['qual'][r] and Q[G['qual'][r]] in EARN_SOURCES and G['owner'][r] in (1, 2):
            delta[G['owner'][r]] += nv - G['value'][r]
    if delta[1] or delta[2]:
        for g, G in groups.items():
            for r in range(len(G['value'])):
                if A[G['base'][r]] != LIFETIME_EARNED or G['qual'][r] != 0 or (g, r) in final:
                    continue
                o = G['owner'][r]
                add = delta[1] + delta[2] if o == 0 else delta.get(o, 0)
                if add:
                    nv = coerce(G['type'], max(0, G['value'][r] + add))
                    final[(g, r)] = nv
                    log.append({'what': 'stat_total', 'group': g, 'row': r, 'from': G['value'][r], 'to': nv})

    for g in sorted({g for g, _ in final}):
        G = groups[g]
        s, e = _val_span(txt, g, len(G['value']))
        toks = txt[s:e].split(b',')
        for (gg, r), nv in final.items():
            if gg != g:
                continue
            if not _same(G['type'], _parse_tok(G['type'], toks[r]), G['value'][r]):
                raise SaveError('verify_failed')
            toks[r] = _fmt(G['type'], nv)
        txt = txt[:s] + b','.join(toks) + txt[e:]
    return txt, log


AMMO_TYPES = ('pistol', 'revolver', 'smg', 'rifle', 'shotgun', 'sniper', 'marksman', 'mg', 'minigun', 'sporting',
              'thrown_grenade', 'thrown_bomb', 'launched_rpg',
              'launched_grenade', 'special_flare', 'special_stun', 'molotov', 'thrown_flashbang')
AMMO_ITEMS = {joaat('ammo_' + t): t for t in AMMO_TYPES}
AMMO_ITEMS[0x785b097b] = 'speargun'
AMMO_HASH = {t: h for h, t in AMMO_ITEMS.items()}
_AMMO_TEXT = {'launched_grenade': 'Grenade launcher ammo', 'special_flare': 'Flare gun ammo', 'special_stun': 'Coil Shocker charge',
              'molotov': 'Molotov', 'thrown_flashbang': 'Flash grenade'}


def _sentence(text):
    words = text.split(' ')
    return ' '.join(words[:1] + [w.lower() if w[:1].isupper() and w[1:].islower() else w for w in words[1:]])


AMMO_LABELS = {t: _AMMO_TEXT.get(t) or _sentence(itemnames.ITEM_LABELS.get(h, t.capitalize() + ' ammo')) for h, t in AMMO_ITEMS.items()}
SLOT_AMMO = joaat('slotid_ammo')
AMMO_FULL = {'pistol': 100, 'shotgun': 100, 'marksman': 120, 'rifle': 300, 'sniper': 80,
             'revolver': 100, 'smg': 300, 'mg': 200, 'minigun': 300, 'sporting': 200}
AMMO_MAX = 9999


def ammo(sec_txt):
    root = json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
    out = []
    for n in range(min(2, len(root))):
        v = money._inventory(sec_txt, n)
        for r, item in enumerate(v['item']):
            if item & M32 in AMMO_ITEMS and v['slot'][r] & M32 == SLOT_AMMO:
                t = AMMO_ITEMS[item & M32]
                out.append({'inv': n, 'idx': r, 'type': t, 'label': AMMO_LABELS[t], 'value': v['qty'][r],
                            'full': AMMO_FULL.get(t), 'max': AMMO_FULL.get(t) or AMMO_MAX})
    return out


def _apply_ammo(txt, changes):
    current = {(a['inv'], a['idx']): a for a in ammo(txt)}
    log = []
    for ch in changes:
        a = current.get((int(ch['inv']), int(ch['idx'])))
        if not a or a['value'] != ch['value']:
            raise SaveError('stale_item')
        nv = ch['newValue']
        if isinstance(nv, bool) or not isinstance(nv, (int, float)) or (isinstance(nv, float) and not nv.is_integer()):
            raise SaveError('bad_value')
        nv = int(nv)
        if not 1 <= nv <= a['max']:
            raise SaveError('out_of_range')
        if nv == a['value']:
            continue
        txt = money._set(txt, money._qty_span(txt, a['inv']), a['idx'], a['value'], nv)
        log.append({'what': 'ammo', 'inv': a['inv'], 'type': a['type'], 'label': a['label'], 'from': a['value'], 'to': nv})
    return txt, log


BAD = 'bad_request'


def _where(e):
    import traceback
    while e.__cause__ is not None and e.__traceback__ is None:
        e = e.__cause__
    tb = traceback.extract_tb(e.__traceback__) if e.__traceback__ is not None else []
    return '%s line %d' % (tb[-1].filename.replace('\\', '/').rsplit('/', 1)[-1], tb[-1].lineno) if tb else ''


def _what(e):
    d = getattr(e, 'detail', None)
    if d:
        return str(d)
    if isinstance(e, (KeyError, ValueError, TypeError, IndexError)):
        m = str(e).strip()
        return '%s%s' % (type(e).__name__, (': ' + m[:120]) if m else '')
    return ''


def named(e, part, cause=None):
    if str(e) != BAD or getattr(e, 'part', None):
        return e
    src = cause if cause is not None else e
    what, at = _what(src), _where(src)
    e.part = part
    e.field = (what or at)[:120]
    e.detail = '%s: %s%s' % (part, what or 'refused', ' (%s)' % at if at else '')
    return e


def _bad(part, cause):
    return named(SaveError(BAD), part, cause)


def _step(part, fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except money.SaveError as e:
        raise named(e, part)
    except (KeyError, ValueError, TypeError, IndexError) as e:
        raise _bad(part, e) from e


def apply(b, edits):
    log = []
    if edits.get('garage'):
        import garage
        b, log = _step('garage', garage.apply, b, edits['garage'])
    return b, log


def item_note(before, after):
    out = []
    for nth, (who, name) in enumerate((('lucia', 'Lucia'), ('jason', 'Jason'))):
        n0, n1 = before.get(nth), after.get(nth)
        if n0 is not None and n1 is not None and n1 > max(n0, money.ITEM_MAX):
            out.append({'what': 'items', 'step': 'item_headroom', 'character': who, 'from': n0, 'to': n1, 'experimental': True,
                        'label': 'Inventory slots (%s), past the %s a PS5 save is known to have loaded (experimental)'
                                 % (name, format(max(n0, money.ITEM_MAX), ','))})
    return out


def _apply_core(b, edits):
    alog, mlog, slog = [], [], []
    if edits.get('ammo'):
        b, alog = _apply_section(b, money.SEC_INV, _apply_ammo, edits['ammo'], 'ammo')
    if edits.get('money'):
        try:
            b, mlog = money.patch(b, edits['money'])
        except money.SaveError as e:
            if str(e) == BAD:
                raise named(SaveError(BAD), 'money', e) from e
            raise SaveError(str(e))
        except (KeyError, ValueError, TypeError, IndexError) as e:
            raise _bad('money', e) from e
        mlog = [dict(x, what='money' if x.get('what') == 'inventory' else x.get('what')) for x in mlog]
    if edits.get('stats'):
        b, slog = _apply_section(b, money.SEC_STAT, _apply_stats, edits['stats'], 'stats')
    return b, mlog + alog + slog


def _apply_section(b, sec_hash, fn, changes, part='section'):
    ents, secs, gaps, head, tail = money._load(b)
    try:
        i = money._sec(ents, sec_hash)
        secs[i], log = fn(secs[i], changes)
        return money._rebuild(head, ents, secs, gaps, tail, len(b)), log
    except (KeyError, ValueError, IndexError, TypeError) as e:
        raise _bad(part, e) from e


def section(b, sec_hash):
    ents, secs, _, _, _ = money._load(b)
    return secs[money._sec(ents, sec_hash)]


Spec = namedtuple('Spec', 'id category label help risk unit base qual owners')
LUCIA_JASON = (0, 1, 2)
STARS = lambda n: '%d star%s' % (n, '' if n == 1 else 's')
TROPHY_NOTE = ''
OVERPOWERS, BUFFS = 0xdef0d42f, 0x53f5b035
FEATURED = [
    Spec('overall_pct', 'progress', '100% completion', 'Overall completion, shown in the game as 100% COMPLETION. Changing it does not unlock anything.', 'caution', 'percent', 'totalprogressmade', 0, (0,)),
    Spec('story_pct', 'progress', 'Story completion', 'The story part of 100% completion. Changing it does not unlock or skip missions.', 'caution', 'percent', 'totalprogressmade', 'story', (0,)),
    Spec('styles_pct', 'progress', 'Styles completion', 'The styles part of 100% completion.', 'caution', 'percent', 'totalprogressmade', 'styles', (0,)),
    Spec('side_tasks', 'progress', 'Side tasks completed', 'Side tasks finished.', 'caution', 'count', 'sidetaskscompleted', 0, LUCIA_JASON),
    Spec('overpowers_health', 'skills', 'Health overpowers', 'Shown in the game as HEALTH OVERPOWERS. Tested on PS5: the game keeps an edited value.', 'tested', 'count', OVERPOWERS, 'health', LUCIA_JASON),
    Spec('overpowers_stamina', 'skills', 'Stamina overpowers', 'Shown in the game as STAMINA OVERPOWERS. Tested on PS5: the game keeps an edited value.', 'tested', 'count', OVERPOWERS, 'stamina', LUCIA_JASON),
    Spec('overpowers_focus', 'skills', 'Focus overpowers', 'Shown in the game as FOCUS OVERPOWERS.', 'caution', 'count', OVERPOWERS, 'focus', LUCIA_JASON),
    Spec('buffs_health', 'skills', 'Health buffs', 'Shown in the game as HEALTH BUFFS. Tested on PS5: the game keeps an edited value.', 'tested', 'count', BUFFS, 'health', LUCIA_JASON),
    Spec('buffs_stamina', 'skills', 'Stamina buffs', 'Shown in the game as STAMINA BUFFS. Tested on PS5: the game keeps an edited value.', 'tested', 'count', BUFFS, 'stamina', LUCIA_JASON),
    Spec('buffs_focus', 'skills', 'Focus buffs', 'Shown in the game as FOCUS BUFFS.', 'caution', 'count', BUFFS, 'focus', LUCIA_JASON),
    Spec('workouts', 'skills', 'Workouts completed', 'Gym workouts finished. Tested on PS5: the game keeps an edited value and counts on from it.', 'tested', 'count', 'numworkoutscompleted', 0, LUCIA_JASON),
    Spec('meditations', 'skills', 'Meditations', 'Meditation sessions. Tested on PS5: the game keeps an edited value.', 'tested', 'count', 'totalmeditations', 0, LUCIA_JASON),
    Spec('time_played', 'time', 'Time played', 'Shown in the game as TIME PLAYED. The total is Lucia plus Jason.', 'caution', 'ms', 'totalplayingtimems', 0, LUCIA_JASON),
    Spec('time_onfoot', 'time', 'Time on foot', 'Time spent out of vehicles.', 'caution', 'ms', 'time', 'travelledfoot', LUCIA_JASON),
    Spec('time_invehicle', 'time', 'Time in vehicles', 'Time spent in any vehicle.', 'caution', 'ms', 'time', 'invehicle', LUCIA_JASON),
    Spec('dist_total', 'time', 'Distance travelled', 'All distance, on foot and in vehicles. The game-wide figure includes vehicles; the per-character ones are on foot.', 'caution', 'distance', 'dist', 'travelled', LUCIA_JASON),
    Spec('dist_onfoot', 'time', 'Distance on foot', 'Distance covered out of vehicles.', 'caution', 'distance', 'dist', 'travelledfoot', LUCIA_JASON),
    Spec('dist_invehicle', 'time', 'Distance in vehicles', 'Distance covered in any vehicle.', 'caution', 'distance', 'dist', 'invehicle', LUCIA_JASON),
] + [Spec('time_' + q, 'time', 'Time spent ' + label, 'Recorded time for this activity.', 'caution', 'ms', 'time', q, LUCIA_JASON)
     for q, label in (('walking', 'walking'), ('jogging', 'jogging'), ('running', 'running'), ('sprinting', 'sprinting'),
                      ('swimming', 'swimming'), ('underwater', 'underwater'), ('aircraft', 'flying'), ('watercraft', 'on boats'),
                      ('stealth', 'in stealth'), ('cover', 'in cover'), ('parachute', 'parachuting'), ('dancing', 'dancing'))] + [
    Spec('earned_' + q, 'earnings', label, 'A record of money earned. It does not add money: use the Money tab for that.', 'tested', 'money', 0xd5188146, q, LUCIA_JASON)
    for q, label in (('buckme', 'Earned through BuckMe'), ('tasks', 'Earned from tasks'), ('robberies', 'Earned from robberies'),
                     ('safe', 'Taken from safes'), ('till', 'Taken from tills'), ('pickups', 'Picked up'))] + [
    Spec('times_wanted', 'wanted', 'Times wanted', 'Shown in the game as TIMES WANTED.', 'caution', 'count', 'reachedwantedlevel', 'level1', LUCIA_JASON),
    Spec('stars_gained', 'wanted', 'Wanted stars gained', 'Shown in the game as TOTAL WANTED STARS GAINED.', 'caution', 'count', 'reachedwantedlevel', 'any', LUCIA_JASON),
    Spec('stars_lost', 'wanted', 'Wanted stars lost', 'Shown in the game as WANTED STARS LOST.', 'caution', 'count', 'evadedwantedlevel', 'any', LUCIA_JASON),
] + [Spec('evaded_l%d' % n, 'wanted', '%d-star wanted levels evaded' % n, 'How often you got away at this wanted level.', 'caution', 'count', 'evadedwantedlevel', 'level%d' % n, LUCIA_JASON) for n in range(1, 7)] + [
    Spec('wanted_time_any', 'wanted', 'Time wanted', 'Total time with a wanted level.', 'caution', 'ms', 'timeinwantedlevel', 'any', LUCIA_JASON),
] + [Spec('wanted_time_l%d' % n, 'wanted', 'Time at ' + STARS(n), 'Total time spent at this wanted level.', 'caution', 'ms', 'timeinwantedlevel', 'level%d' % n, LUCIA_JASON) for n in range(1, 7)] + [
    Spec('weapon_kills', 'records', 'Weapon kills', 'Shown in the game as WEAPON KILLS.', 'caution', 'count', 'kills', 'armed', LUCIA_JASON),
    Spec('runover_kills', 'records', 'Hit and run kills', 'Shown in the game as HIT & RUN KILLS.', 'caution', 'count', 'kills', 'runover', LUCIA_JASON),
    Spec('driveby_kills', 'records', 'Drive-by kills', 'Shown in the game as DRIVE-BY KILLS.', 'caution', 'count', 'kills', 'driveby', LUCIA_JASON),
    Spec('vehicleweapon_kills', 'records', 'Weaponized vehicle kills', 'Shown in the game as WEAPONIZED VEHICLE KILLS.', 'caution', 'count', 'kills', 'vehicleweapon', LUCIA_JASON),
    Spec('kills', 'records', 'Kills, all kinds', 'Every kill together.', 'caution', 'count', 'kills', 0, LUCIA_JASON),
    Spec('headshots', 'records', 'Headshots', 'Combat record.', 'caution', 'count', 'headshots', 0, LUCIA_JASON),
    Spec('shots', 'records', 'Shots fired', 'Shown in the game as SHOTS FIRED.', 'caution', 'count', 'numused', 'ammo', LUCIA_JASON),
    Spec('deaths', 'records', 'Deaths', 'Shown in the game as TOTAL DEATHS.', 'caution', 'count', 'deaths', 0, LUCIA_JASON),
    Spec('busted', 'records', 'Times busted', 'How often you were arrested.', 'caution', 'count', 'busted', 0, LUCIA_JASON),
    Spec('stolen', 'records', 'Vehicles stolen', 'Shown in the game as VEHICLES STOLEN.', 'caution', 'count', 'stolen', 'vehicle', LUCIA_JASON),
    Spec('stolen_slimjim', 'records', 'Vehicles stolen with a slim jim', 'Shown in the game as VEHICLES STOLEN WITH SLIM JIM.', 'caution', 'count', 'stolenvehiclesbymethod', 'slimjim', LUCIA_JASON),
    Spec('stolen_window', 'records', 'Vehicles stolen by breaking in', 'Shown in the game as VEHICLES STOLEN BY BREAKING IN.', 'caution', 'count', 'stolenvehiclesbymethod', 'smashedwindow', LUCIA_JASON),
    Spec('carjackings', 'records', 'Carjackings', 'Vehicle record.', 'caution', 'count', 'carjackings', 0, LUCIA_JASON),
    Spec('holdups', 'records', 'Holdups', 'Store holdups.', 'caution', 'count', 'holdups', 0, LUCIA_JASON),
    Spec('fish', 'records', 'Fish caught', 'Shown in the game as FISH CAUGHT.', 'caution', 'count', 'totalcaught', 'fish', LUCIA_JASON),
    Spec('photo_animal', 'records', 'Animals photographed', 'Wildlife photos taken.', 'caution', 'count', 'photographed', 'animal', LUCIA_JASON),
    Spec('rentals', 'records', 'Vehicles rented', 'Shown in the game as VEHICLES RENTED.', 'caution', 'count', 'numpurchased', 'rentals', LUCIA_JASON),
    Spec('taxis', 'records', 'Taxi rides', 'Taxis paid for.', 'caution', 'count', 'numpurchased', 'taxis', LUCIA_JASON),
    Spec('masks', 'records', 'Masks equipped', 'Shown in the game as MASKS EQUIPPED.', 'caution', 'count', 'numtimesused', 'masks', LUCIA_JASON),
    Spec('armor', 'records', 'Armor equipped', 'Shown in the game as ARMOR EQUIPPED.', 'caution', 'count', 'numtimesused', 'armor', LUCIA_JASON),
    Spec('fenced_packages', 'records', 'Packages fenced', 'Items sold to fences.', 'caution', 'count', 'fenced', 'packages', LUCIA_JASON),
    Spec('fenced_doubloons', 'records', 'Doubloons fenced', 'Items sold to fences.', 'caution', 'count', 'fenced', 'doubloons', LUCIA_JASON),
    Spec('fenced_meteorites', 'records', 'Meteorites fenced', 'Items sold to fences.', 'caution', 'count', 'fenced', 'meteorites', LUCIA_JASON),
    Spec('stunts_total', 'trophies', 'Stunt completions, repeats included', 'Counts a stunt again each time you redo it. The game shows unique stunts, from the completion percentage.', 'danger', 'count', 'stuntscompleted', 'totalstunts', (0,)),
    Spec('stunt_jumps', 'trophies', 'Stunt jumps', 'Stunt jumps completed.', 'danger', 'count', 'stuntscompleted', 'stuntjumps', (0,)),
    Spec('base_jumps', 'trophies', 'Base jumps', 'Base jumps completed.', 'danger', 'count', 'stuntscompleted', 'basejumps', (0,)),
    Spec('knife_flights', 'trophies', 'Knife flights', 'Knife flights completed.', 'danger', 'count', 'stuntscompleted', 'knifeflights', (0,)),
    Spec('under_bridges', 'trophies', 'Under the bridge', 'Under-the-bridge flights completed.', 'danger', 'count', 'stuntscompleted', 'underthebridge', (0,)),
    Spec('challenges', 'trophies', 'Challenges completed', 'All challenges together.', 'danger', 'count', 'challengescompleted', 0, (0,)),
    Spec('discoverables', 'trophies', 'Discoverables found', 'Places and things discovered.', 'danger', 'count', 'discoverablesfound', 0, (0,)),
    Spec('collectibles', 'trophies', 'Collectibles collected', 'The collectibles counter.', 'danger', 'count', 'numcollected', 'collectibles', (0,)),
    Spec('collectible_cards', 'trophies', 'Collectible cards', 'Cards collected.', 'danger', 'count', 'numcollected', 'collectiblecards', (0,)),
    Spec('collectible_sets', 'trophies', 'Complete collectible sets', 'Finished collectible sets.', 'danger', 'count', 'numcollected', 'allsets', (0,)),
    Spec('vaults', 'trophies', 'Vaults robbed', 'Shown in the game as VAULTS ROBBED.', 'danger', 'count', 'robbedvaults', 0, (0,)),
] + [Spec('gadget_' + q, 'gadgets', label, 'Marks the gadget as obtained. It may not put the gadget in your inventory.', 'tested' if q in ('headphones', 'metaldetector', 'masks') else 'caution', 'flag', 'acquired', q, (0, 1, 2))
     for q, label in (('metaldetector', 'Metal detector'), ('binoculars', 'Binoculars'), ('flashlight', 'Flashlight'),
                      ('masks', 'Masks'), ('headphones', 'Headphones'))]


_ITEMS = {joaat(n): n for n in itemnames.ITEM_NAMES}
_WEAPON_GROUP = {'pistol': 'pistol', 'revolver': 'revolver', 'smg': 'SMG', 'autorifle': 'rifle', 'tacrifle': 'tactical rifle', 'shotgun': 'shotgun',
                 'sniper': 'sniper rifle', 'launched': 'launcher'}
_WEAPON_WORD = {'fiftycal': '.50', 'combatpdw': 'combat PDW', 'combatmg': 'combat MG', 'pumpaction': 'pump-action', 'sbs': 'short-barrel', 'gpmg': 'GPMG',
                'hunter': 'hunting', 'unarmed': 'fists', 'rpg': 'RPG', 'flashbang': 'flash grenade'}


def weapon_label(name):
    parts = name.split('_')
    if len(parts) < 3 or parts[0] != 'weaponspec':
        return name
    group, word = parts[1], parts[2] if len(parts) > 3 or parts[1] != 'unarmed' else 'unarmed'
    variant = parts[3] if len(parts) > 3 else 'default'
    text = ' '.join(x for x in (_WEAPON_WORD.get(word, word), _WEAPON_GROUP.get(group, '')) if x)
    if variant not in ('default', group) and variant not in text:
        text += ' (%s)' % variant
    return text[:1].upper() + text[1:]


def weapons(sec_txt):
    root = json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
    out = []
    for n in range(min(2, len(root))):
        seen = set()
        for it in _arr((root[n].get('$0xc500ddf4') or {}).get('$0xbe8e255c')):
            h = it & M32
            if h in seen:
                continue
            seen.add(h)
            name = _ITEMS.get(h)
            if name == 'weaponspec_unarmed_default':
                continue
            kind = weapon_label(name) if name else ''
            label = itemnames.ITEM_LABELS.get(h)
            if not label:
                label, kind = kind, ''
            elif kind.split(' ')[0].lower() in label.lower().replace(' ', ''):
                kind = ''
            out.append({'inv': n, 'id': '%08x' % h, 'name': name, 'label': label, 'kind': kind})
    return out


def _h(x):
    return joaat(x) if isinstance(x, str) else x


TESTED_ON_PS5 = {
    'overall_pct', 'side_tasks', 'overpowers_health', 'overpowers_stamina', 'overpowers_focus', 'buffs_health', 'buffs_stamina',
    'buffs_focus', 'workouts', 'meditations', 'time_played', 'earned_buckme', 'earned_pickups', 'earned_robberies', 'earned_safe',
    'earned_till', 'times_wanted', 'stars_gained', 'stars_lost', 'evaded_l1', 'evaded_l2', 'evaded_l3', 'evaded_l4', 'evaded_l5',
    'evaded_l6', 'weapon_kills', 'runover_kills', 'driveby_kills', 'vehicleweapon_kills', 'kills', 'headshots', 'shots', 'deaths',
    'busted', 'stolen', 'stolen_slimjim', 'stolen_window', 'carjackings', 'holdups', 'fish', 'photo_animal', 'rentals', 'taxis',
    'masks', 'armor', 'fenced_packages', 'fenced_doubloons', 'fenced_meteorites', 'stunts_total', 'stunt_jumps', 'base_jumps',
    'knife_flights', 'under_bridges', 'challenges', 'discoverables', 'collectibles', 'collectible_cards', 'collectible_sets', 'vaults',
    'gadget_metaldetector', 'gadget_masks', 'gadget_headphones',
    'buffs_focus', 'overpowers_focus', 'earned_tasks', 'wanted_time_l6'}
EXTRA_HELP = {
    'overall_pct': 'The game shows the value you set; it is not counted again on load.',
    'challenges': 'It also changes CHALLENGES COMPLETED on the 100% checklist.',
    'stunts_total': 'The 100% checklist reads a separate count of unique stunts, so this does not change it.',
    'stunt_jumps': 'The 100% checklist reads a separate count of unique stunts, so this does not change it.',
}
FEATURED = [s if s.id not in TESTED_ON_PS5 else s._replace(
                risk='tested', help=' '.join(x for x in (s.help if 'Tested on PS5' in s.help else s.help + ' Tested on PS5: the game keeps an edited value.',
                                                         EXTRA_HELP.get(s.id, '')) if x))
            for s in FEATURED]


HOUR, KM = 3600000, 1000
DEFAULT_MAX = {'percent': 100, 'ms': 596 * HOUR, 'distance': 99999 * KM, 'money': 99999999, 'count': 99999}
SPEC_MAX = {
    'side_tasks': (100, 'the number of optional tasks in the game'),
    'overpowers_health': (999, ''), 'overpowers_stamina': (999, ''), 'overpowers_focus': (999, ''),
    'buffs_health': (9999, ''), 'buffs_stamina': (9999, ''), 'buffs_focus': (9999, ''),
    'workouts': (9999, ''), 'meditations': (999, ''),
    'shots': (9999999, ''), 'deaths': (9999, ''), 'busted': (9999, ''),
    'carjackings': (9999, ''), 'holdups': (9999, ''), 'fish': (9999, ''), 'photo_animal': (9999, ''), 'rentals': (9999, ''),
    'taxis': (9999, ''), 'masks': (9999, ''), 'armor': (9999, ''),
    'fenced_packages': (999, ''), 'fenced_doubloons': (999, ''), 'fenced_meteorites': (999, ''),
    'stunts_total': (397, 'the number of stunts in the game'),
    'stunt_jumps': (130, 'the number of stunt jumps in the game'),
    'base_jumps': (25, 'the number of base jumps in the game'),
    'knife_flights': (40, 'the number of knife flights in the game'),
    'under_bridges': (202, 'the number of under-the-bridge flights in the game'),
    'challenges': (80, 'the number of challenges in the game'),
    'discoverables': (999, ''), 'collectibles': (999, ''),
    'collectible_cards': (480, 'the number of cards in the game'),
    'collectible_sets': (18, 'the number of card sets in the game'),
    'vaults': (8, 'the number of bank vaults in the game'),
}


def featured(sec_txt):
    groups, tables = stat_rows(sec_txt)
    prot = money_bases(tables['base'])
    bidx = {h: i for i, h in enumerate(tables['base'])}
    qidx = {h: i for i, h in enumerate(tables['qual'])}
    where = {}
    for g, G in groups.items():
        for r in range(len(G['value'])):
            where[(G['base'][r], G['qual'][r], G['owner'][r])] = (g, r)
    out = []
    for spec in FEATURED:
        b, q = bidx.get(_h(spec.base)), qidx.get(_h(spec.qual))
        if b is None or q is None:
            continue
        entries = []
        for o in spec.owners:
            loc = where.get((b, q, o))
            if not loc:
                continue
            g, r = loc
            G = groups[g]
            if is_protected(g, b, prot):
                continue
            entries.append({'owner': o, 'group': g, 'row': r, 'base': b, 'qual': q, 'type': G['type'], 'value': G['value'][r]})
        if not entries:
            continue
        vals = {e['owner']: e['value'] for e in entries}
        auto = (entries[0]['type'] != 'bool' and {0, 1, 2} <= set(vals) and _same(entries[0]['type'], vals[0], vals[1] + vals[2]))
        cap, why = SPEC_MAX.get(spec.id, (DEFAULT_MAX.get(spec.unit), ''))
        out.append({'id': spec.id, 'category': spec.category, 'label': spec.label, 'help': spec.help, 'risk': spec.risk,
                    'unit': spec.unit, 'autoTotal': bool(auto), 'entries': entries, 'max': cap, 'maxWhy': why})
    return out


import completiondata

STUNT_GROUPS = (
    ('jumps', 'Stunt jumps', completiondata.STUNT_JUMPS, (('stuntjumps', 130),), 130),
    ('base', 'Base jumps', completiondata.BASE_JUMPS, (('basejumps', 25),), 25),
    ('bridges', 'Under the bridge and knife flights', completiondata.BRIDGES_AND_KNIFE_FLIGHTS, (('underthebridge', 202), ('knifeflights', 40)), 242),
)
STUNTS_FOR_100 = 300
COMPLETION_PARTS = ('compendium', 'discovery', 'challenges', 'gyms', 'activities', 'robberies', 'fencing', 'activities2', 'hoops', 'vehicles', 'collectibles',
                    'tasks', 'gangs', 'sidemissions')
COMPLETION_KEYS = COMPLETION_PARTS + ('stuntDiscovery', 'cheats', 'missedEvents', 'awards', 'storyFixes', 'hideoutWatches', 'heistPrep')
STUNT_DISCOVERY = {'jumps': 0x07b59c95, 'base': 0xec841e35, 'bridges': 0x0f25b442, 'knife': 0xc8c1866f}
STUNT_DISCOVERY_IDS = {'jumps': ('jumps',), 'base': ('base',), 'bridges': ('bridges', 'knife')}

STUNT_COUNTIES = {
    'stuntjumps': ('stuntjump', {'vicedale': 55, 'mariana': 17, 'leonard': 13, 'lummox': 16, 'kelly': 29}),
    'underthebridge': ('underthebridge', {'vicedale': 67, 'mariana': 35, 'leonard': 32, 'lummox': 17, 'kelly': 51}),
}
STUNT_OPTIONS = ('challenges', 'basePar')
STUNT_EXTRA_OPTION = {'jumps': 'challenges', 'base': 'basePar'}


def _stunt_index(sec_txt):
    groups, tables = stat_rows(sec_txt)
    A, Q, O = tables['base'], tables['qual'], tables['owner']
    where = {}
    for g, G in groups.items():
        for r in range(len(G['value'])):
            where[(A[G['base'][r]], Q[G['qual'][r]], O[G['owner'][r]])] = {
                'group': g, 'row': r, 'base': G['base'][r], 'qual': G['qual'][r], 'owner': G['owner'][r], 'type': G['type'], 'value': G['value'][r]}
    o0 = O[0]
    return lambda base, qual: where.get((_h(base), _h(qual), o0))


def stunts(sec_txt):
    ref = _stunt_index(sec_txt)
    out = []
    for gid, label, hashes, _, game_total in STUNT_GROUPS:
        rows = [(h, ref('completionstate', h)) for h in hashes]
        states = [s for _, s in rows if s]
        out.append({'id': gid, 'label': label, 'count': len(states), 'gameTotal': game_total,
                    'done': sum(1 for s in states if s['value']),
                    'doneExtra': sum(1 for s in states if s['value'] & 2),
                    'doneKeys': ['%08x' % h for h, s in rows if s and s['value']]})
    pct = ref('totalprogressmade', 'totalstunts')
    unique = ref('uniquestuntscompleted', 'totalstunts')
    return {'groups': out, 'uniqueTotal': unique['value'] if unique else None, 'pct': pct['value'] if pct else None,
            'for100': STUNTS_FOR_100}


def _split(n, totals):
    if len(totals) == 1:
        return [n]
    whole = sum(totals)
    if n == whole:
        return list(totals)
    parts = [n * t // whole for t in totals]
    parts[0] += n - sum(parts)
    return parts


def stunt_edits(sec_txt, ids, options=None):
    opts = {} if options is None else options
    if not isinstance(opts, dict) or set(opts) - set(STUNT_OPTIONS) or any(type(v) is not bool for v in opts.values()):
        raise SaveError('bad_request')
    ref = _stunt_index(sec_txt)
    edits = {}

    def put(r, nv, label):
        if r and not _same(r['type'], r['value'], nv):
            edits[(r['group'], r['row'])] = dict({k: r[k] for k in ('group', 'row', 'base', 'qual', 'owner')}, value=r['value'], newValue=nv, label=label)

    def now(r):
        e = edits.get((r['group'], r['row'])) if r else None
        return e['newValue'] if e else r['value'] if r else None

    unique_now = {}
    for gid, label, hashes, counters, _ in STUNT_GROUPS:
        rows = [(h, ref('found', h), ref('completionstate', h), ref('numtimescompleted', h)) for h in hashes]
        rows = [x for x in rows if x[2]]
        if gid in ids:
            extra = opts.get(STUNT_EXTRA_OPTION.get(gid)) is True
            for h, found, state, times in rows:
                put(found, True, label + ': found')
                if extra:
                    put(state, state['value'] | 3,
                        label + (': completed with its challenge' if gid == 'jumps' else ': completed under par time'))
                    if gid == 'base':
                        put(ref('partimecompleted', h), True, label + ': par time beaten')
                elif not state['value']:
                    put(state, 1, label + ': completed')
                if times and not times['value']:
                    put(times, 1, label + ': times completed')
            share = _split(len(rows), [t for _, t in counters])
            for (q, _), n in zip(counters, share):
                unique_now[q] = n
            if gid == 'jumps' and extra:
                done = sum(1 for _, _, state, _ in rows if now(state) & 2)
                put(ref('stuntjumpchallengescompleted', 'stuntjumps'), done, 'Stunt jump challenges completed')
                if done == counters[0][1]:
                    kind, totals = STUNT_COUNTIES['stuntjumps']
                    for c, n in totals.items():
                        put(ref('stuntjumpchallengescompleted', '%s%scountylocations' % (kind, c)), n,
                            'Stunt jump challenges completed: %s county' % c)
            if gid == 'base' and extra:
                par = sum(1 for h, *_ in rows if now(ref('partimecompleted', h)) is True)
                put(ref('partimescompleted', 'basejumps'), par, 'Base jumps under par time')
        else:
            for q, _ in counters:
                r = ref('uniquestuntscompleted', q)
                unique_now[q] = r['value'] if r else 0
    for gid, label, hashes, counters, _ in STUNT_GROUPS:
        if gid in ids:
            for q, total in counters:
                put(ref('uniquestuntscompleted', q), unique_now[q], 'Unique stunts completed: ' + q)
                put(ref('numfound', q), unique_now[q], 'Stunts discovered: ' + q)
                r = ref('stuntscompleted', q)
                if r:
                    put(r, max(r['value'], unique_now[q]), 'Stunts completed, repeats included: ' + q)
                if q in STUNT_COUNTIES and unique_now[q] == total:
                    kind, totals = STUNT_COUNTIES[q]
                    for c, n in totals.items():
                        put(ref('uniquestuntscompleted', '%s%scountylocations' % (kind, c)), n,
                            'Unique stunts completed: %s, %s county' % (q, c))
    total_unique = sum(unique_now.values())
    put(ref('uniquestuntscompleted', 'totalstunts'), total_unique, 'Unique stunts completed')
    r = ref('stuntscompleted', 'totalstunts')
    if r:
        put(r, max(r['value'], total_unique), 'Stunts completed, repeats included')
    pct = ref('totalprogressmade', 'totalstunts')
    if pct:
        put(pct, round(min(100.0, total_unique * 100.0 / STUNTS_FOR_100), 6), 'Stunts, part of 100% completion')
    return list(edits.values())
