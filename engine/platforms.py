# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# Parts of this file are adapted from ViceHex by spk-c (https://github.com/spk-c/ViceHex, engine/victory_save.py at
# commit deb0b26, GPL-3.0; ViceHex is a modified version of Save Garage): the checks on every entry of a profile zip
# (names that could leave the folder, device names, duplicates, encrypted or unknown packing, a file where a folder
# is), skipping the game settings containers and what a title-folder backup holds besides saves and storage, and
# replacing one story slot with every other entry kept and checked again. ViceHex's notice for that file reads:
# "Layout reference: Noamb15/gta6-ps5-to-victory (MIT), src/victory.rs, and VIctory xgamesave manifest format. No game
# files or codec are bundled." The slot files ("1", the Save Game Header, and "manifest") follow gta6-ps5-to-victory
# by Noamb15 (MIT, see xboxsave.py), and the folders and the import zip follow how VIctory (Marvisak/VIctory) and
# VIctory-NVIDIA (trustno1-coder/VIctory-NVIDIA), both GPL-3.0, keep and share saves, read as documentation only. The
# rest is Save Garage's own. See CREDITS.md.
import hashlib
import io
import json
import re
import stat
import struct
import time
import uuid
import zipfile
import zlib
from collections import OrderedDict

import xboxsave as X

TITLE_ID = '7952987A'
USER = '0009000000000001'
SCID = '00000000-0000-0000-0000-00007952987a'
SAVES = 'saves/%s/%s/' % (USER, SCID)
PARTS = ('saves', 'storage')
SETTINGS = 'SettingsProfileSettings'
STORY_RE = re.compile(r'SARC[0-9]{4}')
CONTAINER_RE = re.compile(r'(.+)~([0-9a-f]{16})')
VERSION_RE = re.compile(r'v([1-9][0-9]{0,15})')
PLATFORMS = ('ps5', 'xbox', 'victory', 'whiplash')
XBOX_FORMAT = ('victory', 'whiplash', 'xbox')
PCPORT = 'pcport'
MAX_UPLOAD = 64 * 1024 * 1024
MAX_UNPACKED = 96 * 1024 * 1024
MAX_ENTRIES = 4096
MERGE_VERSION = 1000
README = 'README - DB Stance Lab.txt'
DEVICE_RE = re.compile(r'(?i)(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])')


class PlatformError(X.XboxSaveError):
    pass


def fnv1a64(name):
    h = 0xcbf29ce484222325
    for b in name.encode('utf-8'):
        h = ((h ^ b) * 0x100000001b3) & 0xffffffffffffffff
    return h


def file_name(name):
    return ''.join(chr(b) if chr(b).isascii() and (chr(b).isalnum() or chr(b) in '-_') else '%%%02X' % b
                   for b in name.encode('utf-8'))[:100]


def container_folder(name):
    return '%s~%016x' % (file_name(name), fnv1a64(name))


def manifest(name, display, blobs):
    return b''.join(struct.pack('<I', len(s.encode('utf-8'))) + s.encode('utf-8') for s in [name, display] + list(blobs))


def parse_manifest(b):
    out, at = [], 0
    try:
        while at < len(b):
            n = struct.unpack_from('<I', b, at)[0]
            at += 4
            if n > 4096 or at + n > len(b):
                return None
            out.append(b[at:at + n].decode('utf-8'))
            at += n
    except (struct.error, UnicodeDecodeError):
        return None
    return out if len(out) >= 2 else None


def slot_files(asav):
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.XBOX or len(asav) != h.end:
        raise PlatformError('platform_not_xbox', 'a slot folder holds an Xbox container that ends where its header says')
    return {'0': bytes(asav), '1': X.save_game_header(asav), 'manifest': manifest(h.slot, h.slot, [X.BLOB_DATA, X.BLOB_HEADER])}


def read_version(files, folder_name=None):
    names = parse_manifest(files.get('manifest') or b'')
    if not names:
        raise PlatformError('platform_bad_manifest', 'the manifest does not read')
    blobs = names[2:]
    if X.BLOB_DATA not in blobs:
        raise PlatformError('platform_bad_manifest', 'no Save Game Data blob')
    data = files.get(str(blobs.index(X.BLOB_DATA)))
    if data is None:
        raise PlatformError('platform_missing_blob', 'the Save Game Data file is missing')
    h = X.parse_header(data)
    X.check_story_header(h, len(data))
    if h.slot != names[0]:
        raise PlatformError('platform_slot_mismatch', 'the manifest names %r, the save %r' % (names[0], h.slot))
    if folder_name is not None and folder_name != container_folder(h.slot):
        raise PlatformError('platform_slot_mismatch', 'the folder %r is not the one of %s' % (folder_name, h.slot))
    if X.BLOB_HEADER in blobs:
        sgh = files.get(str(blobs.index(X.BLOB_HEADER)))
        if h.version == X.XBOX and len(data) == h.end and sgh != X.save_game_header(data):
            raise PlatformError('platform_header_mismatch', 'the Save Game Header does not go with the Save Game Data')
    return data, h


def _bad_part(part):
    return (not part or part in ('.', '..') or part.endswith((' ', '.')) or DEVICE_RE.fullmatch(part.split('.')[0])
            or any(ord(c) < 32 or c in '\\:<>"|?*' for c in part))


def _bad_unicode_path(info):
    extra = info.extra
    while len(extra) >= 4:
        tag, size = struct.unpack_from('<HH', extra)
        field, extra = extra[4:4 + size], extra[4 + size:]
        if tag == 0x7075 and len(field) > 5 and field[0] == 1:
            name = field[5:]
            if b'\\' in name or b'\0' in name:
                encoding = 'utf-8' if info.flag_bits & 0x800 else 'cp437'
                crc, = struct.unpack_from('<I', field, 1)
                if crc == zlib.crc32(info.orig_filename.encode(encoding)):
                    return True
    return False


def zip_members(data):
    if not 0 < len(data) <= MAX_UPLOAD:
        raise PlatformError('platform_too_big', '%d bytes' % len(data))
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError) as e:
        raise PlatformError('platform_bad_zip', str(e)[:120])
    if len(infos) > MAX_ENTRIES:
        raise PlatformError('platform_bad_zip', '%d entries' % len(infos))
    out, seen, files = [], set(), set()
    for info in infos:
        name = info.filename
        parts = name.rstrip('/').split('/')
        if ('\0' in info.orig_filename or '\\' in info.orig_filename or _bad_unicode_path(info)
                or name.startswith('/') or any(_bad_part(p) for p in parts)
                or stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1
                or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise PlatformError('platform_bad_zip', 'an entry Stance Lab does not open: %r' % name[:120])
        key = '/'.join(parts).casefold()
        if key in seen:
            raise PlatformError('platform_bad_zip', 'an entry twice: %r' % name[:120])
        seen.add(key)
        if not info.is_dir():
            files.add(key)
        out.append((parts, info))
    for parts, info in out:
        for i in range(1, len(parts)):
            if '/'.join(parts[:i]).casefold() in files:
                raise PlatformError('platform_bad_zip', 'a file where a folder is: %r' % info.filename[:120])
    return z, out


class _Reader:

    def __init__(self, z):
        self.z, self.total = z, 0

    def read(self, info):
        if info.is_dir():
            return b''
        self.total += info.file_size
        if self.total > MAX_UNPACKED or info.file_size > X.MAX_FILE + X.PS5_AUTOSAVE_SIZE:
            raise PlatformError('platform_too_big', 'the zip unpacks to more than %d bytes' % MAX_UNPACKED)
        try:
            return self.z.read(info)
        except (zipfile.BadZipFile, OSError, ValueError, EOFError, NotImplementedError, RuntimeError) as e:
            raise PlatformError('platform_bad_zip', str(e)[:120])


def _is_container_part(p):
    m = CONTAINER_RE.fullmatch(p)
    return bool(m) and m.group(2) == '%016x' % fnv1a64(_unescape(m.group(1)) or '')


def _unescape(s):
    try:
        return re.sub(r'%([0-9A-F]{2})', lambda m: chr(int(m.group(1), 16)), s)
    except ValueError:
        return None


def _profile_place(parts):
    low = [p.lower() for p in parts]
    for i, p in enumerate(low[:4]):
        if p in PARTS:
            return parts[:i], [p] + list(parts[i + 1:])
    for i, p in enumerate(parts[:4]):
        if p.upper() == USER:
            return parts[:i], ['saves', USER] + list(parts[i + 1:])
        if p.lower() == SCID:
            return parts[:i], ['saves', USER, SCID] + list(parts[i + 1:])
        if _is_container_part(p):
            return parts[:i], ['saves', USER, SCID] + list(parts[i:])
    return None


def read_profile(z, members, reader=None):
    reader = reader or _Reader(z)
    entries, wrapper, skipped = OrderedDict(), None, 0
    placed_members, seen, files = [], set(), set()
    for parts, info in members:
        placed = _profile_place(parts)
        if placed is None:
            skipped += 1
            continue
        wrap, path = placed
        w = '/'.join(wrap) + '/' if wrap else ''
        if wrapper is None:
            wrapper = w
        elif w.casefold() != wrapper.casefold():
            raise PlatformError('platform_bad_zip', 'saves in two places in one zip')
        key = '/'.join(path)
        is_dir = info.is_dir()
        if key in PARTS and not is_dir:
            raise PlatformError('platform_bad_zip', 'a file named %s' % key)
        folded = key.casefold()
        if folded in seen:
            raise PlatformError('platform_bad_zip', 'two entries for one path: %r' % key[:120])
        seen.add(folded)
        if not is_dir:
            files.add(folded)
        placed_members.append((path, key + ('/' if is_dir else ''), info))
    for path, key, info in placed_members:
        for i in range(1, len(path)):
            if '/'.join(path[:i]).casefold() in files:
                raise PlatformError('platform_bad_zip', 'a file where a folder is: %r' % key[:120])
        entries[key] = reader.read(info)
    if not any(k.startswith(SAVES) for k in entries):
        raise PlatformError('platform_no_saves', 'no saves/ folder of GTA VI in the zip')
    return {'entries': entries, 'wrapper': wrapper or '', 'skipped': skipped}


def profile_containers(entries):
    out = {}
    for path, data in entries.items():
        if not path.startswith(SAVES) or path.endswith('/'):
            continue
        rest = path[len(SAVES):].split('/')
        if len(rest) != 3:
            continue
        folder, ver, fname = rest
        m, v = CONTAINER_RE.fullmatch(folder), VERSION_RE.fullmatch(ver)
        if not m or not v:
            continue
        c = out.setdefault(folder, {'name': _unescape(m.group(1)), 'versions': {}, 'highest': 0})
        n = int(v.group(1))
        c['versions'].setdefault(n, {})[fname] = data
        c['highest'] = max(c['highest'], n)
    return out


def current_version(c):
    for n in sorted(c['versions'], reverse=True):
        files = c['versions'][n]
        if parse_manifest(files.get('manifest') or b''):
            return n, files
    return None, None


def profile_saves(profile):
    saves = []
    for folder, c in sorted(profile_containers(profile['entries']).items()):
        if not STORY_RE.fullmatch(c['name'] or '') or folder != container_folder(c['name']):
            continue
        n, files = current_version(c)
        item = {'slot': c['name'], 'folder': folder, 'version': n, 'highest': c['highest'], 'header': None, 'asav': None, 'why': None}
        if n is None:
            item['why'] = 'platform_bad_manifest'
        else:
            try:
                item['asav'], item['header'] = read_version(files, folder)
            except X.XboxSaveError as e:
                item['why'] = e.code
        saves.append(item)
    return saves


def profile_summary(profile):
    names = [c['name'] for c in profile_containers(profile['entries']).values()]
    return {'player': 'Player' in names, 'settings': any((n or '').startswith(SETTINGS) for n in names),
            'storage': any(k.startswith('storage/') for k in profile['entries']), 'containers': len(names),
            'wrapper': profile['wrapper'], 'skipped': profile['skipped']}


SLOT_NAME_RE = re.compile(r'(SARC[0-9]{4}|memory\.dat)(?:\.[A-Za-z0-9]{1,8})?')


def _jsav_name(name):
    m = SLOT_NAME_RE.fullmatch((name or '').replace('\\', '/').rsplit('/', 1)[-1])
    return m.group(1) if m else None


def _hint(text):
    t = (text or '').lower()
    for word, platform in (('whiplash', 'whiplash'), ('victory', 'victory'), ('xbox', 'xbox'), ('save game data', 'xbox'),
                           ('ppsa', 'ps5'), ('sdimg_', 'ps5'), ('ps5', 'ps5')):
        if word in t:
            return platform
    return None


def _save_of_header(h, raw_len=None):
    d = X.describe(h, raw_len)
    return {'slot': h.slot, 'name': d['name'], 'title': h.title, 'time': h.time, 'percent': d['percent'],
            'autosave': d['autosave'], 'version': h.version, 'encrypted': d['encrypted'], 'supported': d['supported'],
            'why': d['why']}


def _platform_of_version(version, guess):
    if version == X.PS5:
        return 'ps5'
    return guess if guess in XBOX_FORMAT else 'xbox'


def _xbox_picks(default):
    return [default] + [p for p in XBOX_FORMAT if p != default] + [PCPORT]


def inspect(name, data):
    data = bytes(data)
    out = {'kind': 'unknown', 'platform': None, 'platforms': [], 'saves': [], 'supported': False, 'why': None,
           'experimental': True, 'tested': False, 'size': len(data)}
    try:
        if len(data) > MAX_UPLOAD:
            raise PlatformError('platform_too_big', '%d bytes' % len(data))
        if data[:4] == b'PK\x03\x04' or data[:4] == b'PK\x05\x06':
            out.update(_inspect_zip(name, data))
        else:
            out.update(_inspect_file(name, data))
    except X.XboxSaveError as e:
        out.update(kind=out['kind'] if out['kind'] != 'unknown' else 'unknown', supported=False, why=e.code)
        return out
    for i, s in enumerate(out['saves']):
        s['id'] = i
    usable = [s for s in out['saves'] if s.get('supported')]
    out['supported'] = bool(usable)
    if not out['saves'] and not out['why']:
        out['why'] = 'platform_no_saves'
    elif out['saves'] and not usable and not out['why']:
        out['why'] = out['saves'][0].get('why') or 'platform_no_saves'
    return out


def _inspect_file(name, data):
    guess = _hint(name)
    base = (name or '').replace('\\', '/').rsplit('/', 1)[-1]
    if data[:4] == b'JSAV':
        n = _jsav_name(name)
        save = {'slot': X.AUTOSAVE_SLOT if n == 'memory.dat' else n, 'name': n, 'title': None, 'time': None, 'percent': None,
                'autosave': n == 'memory.dat', 'version': None, 'encrypted': False, 'supported': n is not None,
                'why': None if n else 'platform_jsav_name'}
        return {'kind': 'jsav', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': [save]}
    if data[:4] == b'ASAV':
        h = X.parse_header(data)
        if base == X.BLOB_DATA:
            guess = 'xbox'
        elif base == '0' and guess not in XBOX_FORMAT:
            guess = 'victory'
        platform = _platform_of_version(h.version, guess)
        return {'kind': 'asav', 'platform': platform, 'platforms': ['ps5'] if platform == 'ps5' else _xbox_picks(platform),
                'saves': [_save_of_header(h, len(data))]}
    if data.startswith(b'SLAYER1\0'):
        inner = X.unwrap_slayer(data)
        if inner is None:
            raise PlatformError('xbox_not_a_save', 'a chives.dat without a save in it')
        h = X.parse_header(inner)
        return {'kind': 'slayer', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': [_save_of_header(h, len(inner))]}
    if len(data) == X.SGH_SIZE and struct.unpack_from('<I', data, 0)[0] == X.SGH_VERSION:
        raise PlatformError('xbox_header_blob_only', 'the Save Game Header, not the save')
    if data[:1] == b'{' or data[:3] == b'\xef\xbb\xbf':
        raise PlatformError('platform_json_only', 'save data as text, without the JSAV around it')
    raise PlatformError('xbox_not_a_save', 'not a GTA VI save Stance Lab knows')


def _inspect_zip(name, data):
    z, members = zip_members(data)
    names = [p for p, _ in members]
    hint = _hint(name) or next((_hint('/'.join(p)) for p in names if _hint('/'.join(p))), None)
    if any(p[-1] == X.BLOB_DATA or p[-1].lower() == 'containers.index' for p, i in members if not i.is_dir()):
        got = _inspect_xbox_zip(z, members)
        if got['saves']:
            return got
    if any(_profile_place(p) for p, i in members if not i.is_dir()) and any(
            any(_is_container_part(x) for x in p) for p, i in members):
        profile = read_profile(z, members)
        backup = TITLE_ID.lower() in profile['wrapper'].lower()
        platform = hint if hint in ('victory', 'whiplash') else ('whiplash' if backup else 'victory')
        saves = []
        for s in profile_saves(profile):
            if s['header'] is not None:
                item = _save_of_header(s['header'], len(s['asav']))
                if s['header'].version != X.XBOX:
                    item.update(supported=False, why='platform_not_xbox')
            else:
                item = {'slot': s['slot'], 'name': X.name_for(s['slot']), 'title': None, 'time': None, 'percent': None,
                        'autosave': s['slot'] == X.AUTOSAVE_SLOT, 'version': None, 'encrypted': True, 'supported': False,
                        'why': s['why']}
            item['folder'] = s['folder']
            saves.append(item)
        return {'kind': 'backup' if backup else 'profile', 'platform': platform,
                'platforms': _xbox_picks(platform), 'saves': saves,
                'profile': profile_summary(profile)}
    if any(any(x.startswith('sdimg_') for x in p) for p in names):
        return _inspect_ps5_zip(z, members)
    return _inspect_files_zip(z, members, hint)


def _u16str(b, at):
    n = struct.unpack_from('<I', b, at)[0]
    if n > 4096 or at + 4 + 2 * n > len(b):
        raise ValueError('a string runs past the end')
    return b[at + 4:at + 4 + 2 * n].decode('utf-16-le', 'replace'), at + 4 + 2 * n


def parse_wgs_index(b):
    version, count = struct.unpack_from('<II', b, 0)
    if count > MAX_ENTRIES:
        raise ValueError('%d containers' % count)
    _, at = _u16str(b, 8)
    _, at = _u16str(b, at)
    at += 12
    _, at = _u16str(b, at)
    at += 8
    out = []
    for _ in range(count):
        name, at = _u16str(b, at)
        _, at = _u16str(b, at)
        _, at = _u16str(b, at)
        number = b[at]
        guid = uuid.UUID(bytes_le=bytes(b[at + 5:at + 21]))
        at += 21 + 24
        if at > len(b):
            raise ValueError('the index ends early')
        out.append((name, number, guid.hex.upper()))
    return out


def parse_wgs_container(b):
    version, count = struct.unpack_from('<II', b, 0)
    if count > 256 or 8 + count * 160 > len(b):
        raise ValueError('%d blobs' % count)
    out = []
    for i in range(count):
        at = 8 + 160 * i
        name = b[at:at + 128].decode('utf-16-le', 'replace').split('\0', 1)[0]
        g1 = uuid.UUID(bytes_le=bytes(b[at + 128:at + 144])).hex.upper()
        g2 = uuid.UUID(bytes_le=bytes(b[at + 144:at + 160])).hex.upper()
        out.append((name, [g1] + ([g2] if g2 != g1 else [])))
    return out


def _inspect_xbox_zip(z, members):
    reader, saves, seen = _Reader(z), [], set()

    def add(path, raw):
        try:
            h = X.parse_header(raw)
            item = _save_of_header(h, len(raw))
        except X.XboxSaveError as e:
            item = {'slot': None, 'name': None, 'title': None, 'supported': False, 'why': e.code}
        key = (item.get('slot'), hashlib.sha256(raw).hexdigest())
        if key in seen:
            return
        seen.add(key)
        item['path'] = path
        saves.append(item)

    for parts, info in members:
        if not info.is_dir() and parts[-1] == X.BLOB_DATA:
            add('/'.join(parts), reader.read(info))
    if not saves:
        files = {'/'.join(p).casefold(): (p, i) for p, i in members if not i.is_dir()}
        for parts, info in members:
            if info.is_dir() or parts[-1].lower() != 'containers.index':
                continue
            base = parts[:-1]
            try:
                containers = parse_wgs_index(reader.read(info))
            except (ValueError, struct.error, IndexError):
                continue
            for name, number, folder in containers:
                cname = name[:-len(',savedgame')] if name.lower().endswith(',savedgame') else name
                if not STORY_RE.fullmatch(cname):
                    continue
                cfile = files.get('/'.join(base + [folder, 'container.%d' % number]).casefold())
                if cfile is None:
                    continue
                try:
                    blobs = parse_wgs_container(reader.read(cfile[1]))
                except (ValueError, struct.error, IndexError):
                    continue
                for bname, guids in blobs:
                    if bname != X.BLOB_DATA:
                        continue
                    got = next((files[k] for k in ('/'.join(base + [folder, g]).casefold() for g in guids) if k in files), None)
                    if got is not None:
                        add('/'.join(got[0]), reader.read(got[1]))
    return {'kind': 'xbox-zip', 'platform': 'xbox', 'platforms': _xbox_picks('xbox'), 'saves': saves}


def _ps5_slots(z, members):
    found = {}
    for parts, info in members:
        if info.is_dir() or len(parts) < 2:
            continue
        folder = next((p for p in reversed(parts[:-1]) if p.startswith('sdimg_')), None)
        if folder is None:
            continue
        fname = parts[-1]
        backup = folder.startswith('sdimg_sce_bu')
        if fname == 'memory.dat' or (STORY_RE.fullmatch(fname) and folder.endswith(fname)):
            key = 'memory.dat' if fname == 'memory.dat' else fname
        elif fname in ('chives.dat', 'param.sfo'):
            key = None
        else:
            continue
        if key:
            slot = found.setdefault((key, backup), {'name': key, 'backup': backup, 'dir': parts[:-1]})
            slot['file'] = info
    for parts, info in members:
        if info.is_dir() or parts[-1] not in ('chives.dat', 'param.sfo'):
            continue
        d = parts[:-2] if parts[-1] == 'param.sfo' and len(parts) > 2 and parts[-2] == 'sce_sys' else parts[:-1]
        for s in found.values():
            if s['dir'] == d:
                s['chives' if parts[-1] == 'chives.dat' else 'sfo'] = info
    out = {}
    for (key, backup), s in sorted(found.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if key not in out or (out[key]['backup'] and not backup):
            out[key] = s
    return out


def _sfo_subtitle(b):
    try:
        if b[:4] != b'\0PSF':
            return None
        keys, values, count = struct.unpack_from('<III', b, 8)
        for i in range(min(count, 64)):
            ko, fmt, length, _, vo = struct.unpack_from('<HHIII', b, 20 + 16 * i)
            end = b.index(b'\0', keys + ko)
            if b[keys + ko:end] == b'SUBTITLE':
                return b[values + vo:values + vo + length].split(b'\0', 1)[0].decode('utf-8', 'replace')
    except (struct.error, ValueError, IndexError):
        return None
    return None


def _inspect_ps5_zip(z, members):
    reader, saves = _Reader(z), []
    for key, s in _ps5_slots(z, members).items():
        raw = reader.read(s['file'])
        item = {'slot': X.AUTOSAVE_SLOT if key == 'memory.dat' else key, 'name': key, 'title': None, 'time': None,
                'percent': None, 'autosave': key == 'memory.dat', 'version': None, 'encrypted': False, 'supported': True,
                'why': None, 'path': s['file'].filename}
        if s.get('sfo'):
            item['title'] = _sfo_subtitle(reader.read(s['sfo']))
        if raw[:4] == b'ASAV':
            h = X.parse_header(raw)
            d = _save_of_header(h, len(raw))
            item.update({k: d[k] for k in ('time', 'percent', 'version', 'encrypted', 'supported', 'why')})
            item['title'] = item['title'] or h.title
            if h.version != X.PS5:
                item.update(supported=False, why='platform_not_ps5')
        elif raw[:4] != b'JSAV':
            item.update(supported=False, why='xbox_not_a_save')
        saves.append(item)
    return {'kind': 'ps5-zip', 'platform': 'ps5', 'platforms': ['ps5'], 'saves': saves}


def _inspect_files_zip(z, members, hint):
    reader, saves = _Reader(z), []
    for parts, info in members:
        if info.is_dir() or info.file_size < 16 or info.file_size > X.MAX_FILE + X.PS5_AUTOSAVE_SIZE:
            continue
        raw = reader.read(info)
        if raw[:4] not in (b'ASAV', b'JSAV', b'SLAY'):
            continue
        try:
            got = _inspect_file('/'.join(parts), raw)
        except X.XboxSaveError:
            continue
        for s in got['saves']:
            s['path'] = '/'.join(parts)
            s['kindInZip'] = got['kind']
            saves.append(s)
    platform = None
    if saves:
        versions = {s.get('version') for s in saves}
        platform = 'ps5' if versions <= {None, X.PS5} else (hint if hint in XBOX_FORMAT else 'xbox')
    return {'kind': 'files', 'platform': platform, 'platforms': ['ps5'] if platform == 'ps5' else _xbox_picks(platform), 'saves': saves}


def extract(name, data, save_id, keys):
    info = inspect(name, data)
    saves = info['saves']
    if not isinstance(save_id, int) or not 0 <= save_id < len(saves):
        raise PlatformError('platform_no_such_save', 'save %r' % (save_id,))
    s = saves[save_id]
    if not s.get('supported'):
        raise PlatformError(s.get('why') or 'xbox_not_a_save', 'that save can\'t be opened')
    kind = info['kind']
    out = {'platform': info['platform'], 'platforms': info['platforms'], 'kind': kind, 'slot': s['slot'],
           'name': s['name'], 'title': s.get('title'), 'container': None, 'profile': None}
    if kind == 'jsav':
        raw = data
    elif kind in ('asav', 'slayer'):
        raw = X.unwrap_slayer(data) if kind == 'slayer' else data
    else:
        z, members = zip_members(data)
        reader = _Reader(z)
        if kind in ('profile', 'backup'):
            profile = read_profile(z, members, reader)
            found = next((p for p in profile_saves(profile) if p['folder'] == s.get('folder')), None)
            if found is None or found['asav'] is None:
                raise PlatformError('platform_no_such_save', 'the save is not in the zip any more')
            raw, out['profile'] = found['asav'], profile
        elif kind == 'ps5-zip':
            slot = _ps5_slots(z, members)[s['name']]
            raw = reader.read(slot['file'])
            if raw[:4] == b'JSAV' and slot.get('chives'):
                out['container'] = X.unwrap_slayer(reader.read(slot['chives']))
        else:
            info_by_path = {'/'.join(p): i for p, i in members}
            raw = reader.read(info_by_path[s['path']])
            if raw.startswith(b'SLAYER1\0'):
                raw = X.unwrap_slayer(raw)
    if raw[:4] == b'JSAV':
        X.check_jsav(raw)
        out['jsav'] = bytes(raw)
        return out
    jsav, h = X.decode(raw, keys)
    out['jsav'] = jsav
    out['container'] = bytes(raw[:h.end])
    out['title'] = out['title'] or h.title
    return out


def retarget(head, slot):
    if not STORY_RE.fullmatch(slot or ''):
        raise PlatformError('platform_bad_slot', 'slot %r' % (slot,))
    h = bytearray(head[:X.HDR])
    h[X.OFF_SLOT:X.OFF_AUTOSAVE] = slot.encode('ascii').ljust(X.OFF_AUTOSAVE - X.OFF_SLOT, b'\0')
    struct.pack_into('<I', h, X.OFF_AUTOSAVE, 0x10000 if slot == X.AUTOSAVE_SLOT else 0)
    struct.pack_into('<I', h, X.OFF_INDEX, int(slot[4:]))
    struct.pack_into('<I', h, X.OFF_CHECKSUM, X.header_checksum(h))
    return bytes(h)


def make_header(slot, title, when=None, percent=0.0, list_param=0, version=X.XBOX):
    h = bytearray(X.HDR)
    h[:4] = b'ASAV'
    struct.pack_into('<7I', h, 4, version, X.STORY_KIND, X.STORY_MODE, X.STORY_FLAGS, X.HDR, 0, 0)
    struct.pack_into('<Q', h, X.OFF_TIME, int(time.time() if when is None else when))
    t = (title or slot).encode('utf-16-le')[:254]
    h[X.OFF_TITLE:X.OFF_TITLE + len(t)] = t
    struct.pack_into('<I', h, X.OFF_LIST, list_param & 0xffffffff)
    struct.pack_into('<f', h, X.OFF_PERCENT, float(percent or 0.0))
    return retarget(bytes(h), slot)


def make_asav(jsav, keys, slot, version=X.XBOX, container=None, original=None, template=None, title=None, percent=None):
    if container is not None:
        h = X.parse_header(container)
        X.check_story_header(h, len(container))
        if h.slot == slot and original is not None and bytes(jsav) == bytes(original):
            if h.version == version:
                return bytes(container[:h.end])
            head = bytearray(container[:X.HDR])
            struct.pack_into('<I', head, 4, version)
            return X._seal(head, container[X.HDR:h.end - X.TAG], X._need(keys))
        head = container[:X.HDR] if h.slot == slot else retarget(container, slot)
    elif template is not None:
        head = retarget(template, slot)
    else:
        head = make_header(slot, title, percent=percent, version=version)
    return X.encode(bytes(jsav), head, keys, version)


def newest(asav, jsav, keys, now=None):
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.XBOX or len(asav) != h.end:
        raise PlatformError('platform_not_xbox', 'version %d' % h.version)
    when = max(int(time.time() if now is None else now), h.time + 1)
    head = bytearray(asav[:X.HDR])
    struct.pack_into('<Q', head, X.OFF_TIME, when)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], X._need(keys))
    back, bh = X.decode(out, keys)
    if back != bytes(jsav) or (bh.version, bh.slot, bh.time, bh.title) != (X.XBOX, h.slot, when, h.title):
        raise PlatformError('xbox_verify_failed', 'the dated container does not give the save back')
    return out


def ps5_container(asav, jsav, keys, now=None):
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    if h.version != X.PS5:
        raise PlatformError('platform_not_ps5', 'version %d' % h.version)
    when = max(int(time.time() if now is None else now), h.time + 1)
    head = bytearray(asav[:X.HDR])
    struct.pack_into('<Q', head, X.OFF_TIME, when)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], X._need(keys))
    if h.slot == X.AUTOSAVE_SLOT:
        out = X.to_ps5_autosave_file(out)
    back, bh = X.decode(out, keys)
    if back != bytes(jsav) or (bh.version, bh.slot, bh.time) != (X.PS5, h.slot, when):
        raise PlatformError('xbox_verify_failed', 'the PS5 container does not give the save back')
    return out, {'how': 'container', 'time': when}


def _dirs_for(paths):
    out = set()
    for p in paths:
        parts = p.rstrip('/').split('/')
        for i in range(1, len(parts) + (1 if p.endswith('/') else 0)):
            out.add('/'.join(parts[:i]) + '/')
    return out


def write_zip(entries, readme=None):
    paths = list(entries)
    names = sorted(_dirs_for(paths) | set(paths), key=lambda p: (p.rstrip('/').split('/'), not p.endswith('/')))
    when = time.localtime()[:6]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n in names:
            zi = zipfile.ZipInfo(n, date_time=max(when, (1980, 1, 1, 0, 0, 0)))
            if n.endswith('/'):
                zi.external_attr = (0o40755 << 16) | 0x10
                z.writestr(zi, b'')
            else:
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o100644 << 16
                z.writestr(zi, entries[n])
        if readme:
            zi = zipfile.ZipInfo(README, date_time=max(when, (1980, 1, 1, 0, 0, 0)))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, readme.replace('\n', '\r\n').encode('utf-8'))
    return buf.getvalue()


def _replace_slot(entries, asav, slot):
    out = OrderedDict(entries)
    folder = container_folder(slot)
    c = profile_containers(entries).get(folder)
    files = slot_files(asav)
    n, current = current_version(c) if c else (None, None)
    if n is None:
        base = SAVES + folder + '/v1/'
        for k, v in files.items():
            out[base + k] = v
        return out, 'added', 1
    names = parse_manifest(current['manifest'])
    base = SAVES + folder + '/v%d/' % n
    for i, blob in enumerate(names[2:]):
        if blob == X.BLOB_DATA:
            out[base + str(i)] = files['0']
        elif blob == X.BLOB_HEADER:
            out[base + str(i)] = files['1']
    if X.BLOB_HEADER not in names[2:]:
        raise PlatformError('platform_bad_manifest', 'the slot has no Save Game Header blob')
    return out, 'replaced', n


def _check_written(zbytes, slot, jsav, keys, expect=None, dropped=()):
    z, members = zip_members(zbytes)
    profile = read_profile(z, members)
    found = [s for s in profile_saves(profile) if s['slot'] == slot]
    if len(found) != 1 or found[0]['asav'] is None:
        raise PlatformError('xbox_verify_failed', 'the zip does not hold the slot')
    back, _ = X.decode(found[0]['asav'], keys)
    if back != bytes(jsav):
        raise PlatformError('xbox_verify_failed', 'the slot in the zip does not give the save back')
    if expect is not None:
        got = {k: v for k, v in profile['entries'].items() if not k.endswith('/')}
        want = {k: v for k, v in expect.items() if not k.endswith('/')}
        changed = {k for k in want if want[k] != got.get(k)} - set(dropped)
        allowed = {k for k in got if k.startswith(SAVES + container_folder(slot) + '/')}
        if changed - allowed or (set(got) - set(want)) - allowed:
            raise PlatformError('xbox_verify_failed', 'the zip changed what it should keep')
    return profile


def _settings_path(path):
    return any(p.startswith(SETTINGS) for p in path.split('/'))


def victory_import(asav, slot, jsav, keys, profile=None, readme=None):
    if profile is not None:
        kept = OrderedDict((k, v) for k, v in profile['entries'].items() if k.startswith('saves/') and not _settings_path(k))
    else:
        kept = OrderedDict()
    entries, how, version = _replace_slot(kept, asav, slot)
    z = write_zip(entries, readme)
    _check_written(z, slot, jsav, keys, kept if profile is not None else None)
    others = sorted({s['slot'] for s in profile_saves({'entries': kept, 'wrapper': '', 'skipped': 0})} - {slot}) if profile else []
    return z, {'how': how, 'version': version, 'others': others,
               'player': any(k.startswith(SAVES + container_folder('Player') + '/') for k in entries),
               'withProfile': profile is not None}


def whiplash_backup(asav, slot, jsav, keys, profile, readme=None):
    kept = OrderedDict(profile['entries'])
    wrapper = profile['wrapper'] if TITLE_ID.lower() in profile['wrapper'].lower() else TITLE_ID + '/'
    entries, how, version = _replace_slot(kept, asav, slot)
    z = write_zip(OrderedDict((wrapper + k, v) for k, v in entries.items()), readme)
    _check_written(z, slot, jsav, keys, kept)
    others = sorted({s['slot'] for s in profile_saves(profile)} - {slot})
    return z, {'how': how, 'version': version, 'others': others, 'wrapper': wrapper, 'whole': True,
               'storage': any(k.startswith('storage/') for k in kept)}


def folder_version(profile, slot):
    c = profile_containers(profile['entries']).get(container_folder(slot)) if profile is not None else None
    return c['highest'] + 1 if c else MERGE_VERSION


def slot_folder_zip(asav, slot, jsav, keys, profile=None, readme=None):
    folder = container_folder(slot)
    version = folder_version(profile, slot)
    entries = OrderedDict((TITLE_ID + '/' + SAVES + folder + '/v%d/' % version + k, v) for k, v in slot_files(asav).items())
    z = write_zip(entries, readme)
    _check_written(z, slot, jsav, keys)
    return z, {'how': 'folder', 'version': version, 'folder': TITLE_ID + '/' + SAVES + folder}


def xbox_zip(asav, slot, jsav, keys, readme=None):
    files = slot_files(asav)
    z = write_zip(OrderedDict([('%s/%s' % (slot, X.BLOB_DATA), files['0']), ('%s/%s' % (slot, X.BLOB_HEADER), files['1'])]), readme)
    zz, members = zip_members(z)
    reader = _Reader(zz)
    got = {'/'.join(p): reader.read(i) for p, i in members if not i.is_dir()}
    data = got.get('%s/%s' % (slot, X.BLOB_DATA))
    if data is None or X.decode(data, keys)[0] != bytes(jsav) or got.get('%s/%s' % (slot, X.BLOB_HEADER)) != X.save_game_header(data):
        raise PlatformError('xbox_verify_failed', 'the zip does not give the save back')
    return z, {'how': 'blobs'}


def fit_slot(asav, keys, slot, expect=None):
    h = X.parse_header(asav)
    X.check_story_header(h, len(asav))
    keys = X._need(keys)
    before, _ = X.decode(asav, keys)
    if expect is not None and before != bytes(expect):
        raise PlatformError('xbox_container_mismatch', 'the container does not hold this save')
    head = bytearray(retarget(asav[:X.HDR], slot))
    struct.pack_into('<I', head, 4, X.XBOX)
    out = X._seal(head, asav[X.HDR:h.end - X.TAG], keys)
    after, ah = X.decode(out, keys)
    if after != before or (ah.slot, ah.version, ah.index) != (slot, X.XBOX, int(slot[4:])) or \
            (ah.autosave != 0) != (slot == X.AUTOSAVE_SLOT) or out[X.HDR:-X.TAG] != asav[X.HDR:h.end - X.TAG]:
        raise PlatformError('xbox_verify_failed', 'the container moved to %s does not give the same save' % slot)
    return out
