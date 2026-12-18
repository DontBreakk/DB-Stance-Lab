# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import io
import json
import os
import re
import shutil
import struct
import time
import zipfile

import xboxsave

IMAGE_RE = re.compile(r'sdimg_(SAVEDATASARC[0-9]{4}|sce_sdmemory)')
AUTOSAVE_IMAGE = 'sdimg_sce_sdmemory'
PFS_MAGIC = struct.pack('<I', 20130315)
PFS_BLOCK = 0x10000
MAX_IMAGE = 32 * 1024 * 1024
MAX_UPLOAD = 192 * 1024 * 1024
MAX_ZIP_ENTRIES = 4096
KEYSTONE_SIZE = 96
ACCOUNT_RE = re.compile(r'[0-9A-Fa-f]{16}')
SFO_UTF8 = 0x204


class EncSaveError(Exception):

    def __init__(self, code, detail=''):
        super().__init__('%s %s' % (code, detail))
        self.code, self.detail = code, detail


def inner_name(image):
    return 'memory.dat' if image == AUTOSAVE_IMAGE else image.replace('sdimg_SAVEDATA', '')


def is_image(data):
    return (PFS_BLOCK <= len(data) <= MAX_IMAGE and len(data) % PFS_BLOCK == 0
            and bytes(data[8:12]) == PFS_MAGIC)


def _refuse_decrypted(name, data):
    if bytes(data[:4]) in (b'JSAV', b'ASAV') or bytes(data[:7]) == b'SLAYER1':
        raise EncSaveError('enc_decrypted', name)


def base_name(name):
    return str(name or '').replace('\\', '/').rstrip('/').rsplit('/', 1)[-1][:200]


def read_upload(name, data):
    if not 0 < len(data) <= MAX_UPLOAD:
        raise EncSaveError('enc_too_big', '%d bytes' % len(data))
    name = base_name(name)
    if bytes(data[:2]) == b'PK':
        return _read_zip(data)
    _refuse_decrypted(name, data)
    if not is_image(data):
        raise EncSaveError('enc_not_image', name)
    if not IMAGE_RE.fullmatch(name):
        raise EncSaveError('enc_bad_name', name)
    return {name: bytes(data)}


def _read_zip(data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError, NotImplementedError):
        raise EncSaveError('enc_not_image', 'not a usable zip') from None
    if len(infos) > MAX_ZIP_ENTRIES:
        raise EncSaveError('enc_not_image', 'too many entries')
    found, decrypted = {}, False
    for i in infos:
        if i.is_dir():
            continue
        n = base_name(i.filename)
        if n in ('memory.dat',) or re.fullmatch(r'SARC[0-9]{4}', n):
            decrypted = True
        if not IMAGE_RE.fullmatch(n):
            continue
        if n in found:
            raise EncSaveError('enc_two_copies', n)
        if not 0 < i.file_size <= MAX_IMAGE:
            raise EncSaveError('enc_not_image', n)
        try:
            with z.open(i) as f:
                b = f.read(MAX_IMAGE + 1)
        except (zipfile.BadZipFile, ValueError, EOFError, NotImplementedError, RuntimeError, OSError):
            raise EncSaveError('enc_not_image', n) from None
        if not is_image(b):
            raise EncSaveError('enc_not_image', n)
        found[n] = b
    if not found:
        raise EncSaveError('enc_decrypted' if decrypted else 'enc_none', 'no story save image in the zip')
    return dict(sorted(found.items(), key=lambda kv: (kv[0] == AUTOSAVE_IMAGE, kv[0])))


def _sfo_entries(sfo):
    try:
        magic, _ver, kt, dt, n = struct.unpack_from('<4sIIII', sfo, 0)
        if magic != b'\0PSF' or n > 1024:
            raise ValueError
        out = []
        for i in range(n):
            ko, fmt, ln, _mx, do = struct.unpack_from('<HHIII', sfo, 20 + 16 * i)
            end = sfo.index(b'\0', kt + ko)
            out.append((sfo[kt + ko:end].decode('ascii'), fmt, ln, dt + do))
        return out
    except (struct.error, ValueError, UnicodeDecodeError):
        raise EncSaveError('enc_bad_sfo', 'param.sfo can not be read') from None


def account_of(sfo):
    for key, fmt, ln, at in _sfo_entries(sfo):
        if key == 'ACCOUNT_ID':
            if fmt == SFO_UTF8 or ln != 8 or at + 8 > len(sfo):
                raise EncSaveError('enc_no_account', 'ACCOUNT_ID is not 8 bytes')
            return bytes(sfo[at:at + 8]).hex()
    raise EncSaveError('enc_no_account', 'param.sfo has no ACCOUNT_ID')


def with_account(sfo, account):
    account = checked_account(account)
    for key, fmt, ln, at in _sfo_entries(sfo):
        if key == 'ACCOUNT_ID' and fmt != SFO_UTF8 and ln == 8:
            out = bytearray(sfo)
            out[at:at + 8] = bytes.fromhex(account)
            return bytes(out)
    raise EncSaveError('enc_no_account', 'param.sfo has no ACCOUNT_ID')


def checked_account(account):
    if not isinstance(account, str) or not ACCOUNT_RE.fullmatch(account.strip()):
        raise EncSaveError('enc_bad_account', 'an account ID is 16 hex digits')
    return account.strip().lower()


def newer_header(asav, now=None):
    try:
        h = xboxsave.parse_header(asav)
    except xboxsave.XboxSaveError as e:
        raise EncSaveError('enc_bad_template', e.detail) from None
    if not h.checksum_ok:
        raise EncSaveError('enc_bad_checksum', 'the header checksum of the save does not match')
    when = max(int(time.time() if now is None else now), h.time + 1)
    b = bytearray(asav)
    struct.pack_into('<Q', b, xboxsave.OFF_TIME, when)
    struct.pack_into('<I', b, xboxsave.OFF_CHECKSUM, xboxsave.header_checksum(bytes(b)))
    back = xboxsave.parse_header(bytes(b))
    if not back.checksum_ok or back.time != when or bytes(b[:xboxsave.OFF_TIME]) != bytes(asav[:xboxsave.OFF_TIME]):
        raise EncSaveError('enc_bad_checksum', 'the new header does not check out')
    return bytes(b), when


def _slayer_asav(chives):
    if not chives.startswith(b'SLAYER1\0'):
        return None
    at = 12
    while at + 4 <= len(chives):
        nlen = struct.unpack_from('<I', chives, at)[0]
        at += 4 + nlen
        if at + 8 > len(chives):
            return None
        size = struct.unpack_from('<Q', chives, at)[0]
        at += 8
        if at + size > len(chives):
            return None
        if chives[at:at + 4] == b'ASAV':
            return at, size
        at += size
    return None


def newer_chives(chives, now=None):
    where = _slayer_asav(chives)
    if where is None or where[1] < xboxsave.HDR:
        raise EncSaveError('enc_no_template', 'chives.dat holds no save container')
    start, size = where
    head, when = newer_header(chives[start:start + xboxsave.HDR], now)
    out = bytearray(chives)
    out[start:start + xboxsave.HDR] = head
    return bytes(out), when


SLOT_SLACK = 0x10000
SLOT_MARGIN = 16


_PACKED = []
_PACKED_KEEP = 4


def packed_size(jsav):
    jsav = bytes(jsav)
    for seen, size in list(_PACKED):
        if seen == jsav:
            return size
    comp = len(xboxsave.lz4_compress(jsav))
    size = xboxsave.HDR + comp + 16 - comp % 16 + xboxsave.TAG
    _PACKED.append((jsav, size))
    del _PACKED[:-_PACKED_KEEP]
    return size


def slot_for(jsav):
    need = packed_size(jsav)
    want = need + max(SLOT_SLACK, need // SLOT_MARGIN)
    return want + (-want % 16)


def roomy_chives(chives, jsav, inner):
    where = _slayer_asav(chives)
    if inner == 'memory.dat' or where is None:
        return chives, None, None
    start, size = where
    try:
        h = xboxsave.parse_header(chives[start:start + size])
    except xboxsave.XboxSaveError:
        return chives, size, size
    if h.autosave or not xboxsave.HDR < h.end <= size:
        return chives, size, size
    new = max(h.end, slot_for(jsav))
    if new == size:
        return chives, size, size
    asav = chives[start:start + min(size, new)] + bytes(max(0, new - size))
    return chives[:start - 8] + struct.pack('<Q', new) + asav + chives[start + size:], size, new


def sce_sys_problem(top):
    sys_dir = os.path.join(top, 'sce_sys')
    if not os.path.isfile(os.path.join(sys_dir, 'param.sfo')):
        return 'enc_no_sfo'
    k = os.path.join(sys_dir, 'keystone')
    if not os.path.isfile(k) or os.path.getsize(k) != KEYSTONE_SIZE:
        return 'enc_no_keystone'
    if not os.path.isfile(os.path.join(top, 'chives.dat')):
        return 'enc_no_template'
    if not os.path.isfile(os.path.join(top, 'chives.json')):
        return 'enc_no_layout'
    return None


def image_size_of(top):
    try:
        with open(os.path.join(top, 'chives.json'), encoding='utf-8') as f:
            v = json.load(f).get('original_image_size_bytes')
        return v if isinstance(v, int) and v > 0 else None
    except (OSError, ValueError, AttributeError):
        return None


SFO_BLOCKS_KEYS = ('SAVEDATA_BLOCKS', 'SYSTEM_BLOCKS')
SFO_BINARY = 0x004
PS5_PFS_VERSION = 2
PS5_PFS_MODE = 13
PFS_HDR_BLOCKS = 0x38


def sfo_blocks(sfo):
    found = {}
    for key, fmt, ln, at in _sfo_entries(sfo):
        if key in SFO_BLOCKS_KEYS:
            if fmt != SFO_BINARY or ln != 8 or at + 8 > len(sfo):
                return None
            found[key] = struct.unpack_from('<Q', sfo, at)[0]
    if len(found) != 2:
        return None
    return found['SAVEDATA_BLOCKS'], found['SYSTEM_BLOCKS']


def with_savedata_blocks(sfo, blocks):
    for key, fmt, ln, at in _sfo_entries(sfo):
        if key == 'SAVEDATA_BLOCKS' and fmt == SFO_BINARY and ln == 8 and at + 8 <= len(sfo):
            out = bytearray(sfo)
            struct.pack_into('<Q', out, at, blocks)
            return bytes(out)
    raise EncSaveError('enc_bad_sfo', 'param.sfo has no SAVEDATA_BLOCKS')


def _read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            v = json.load(f)
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def _count(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None


def image_geometry(layout):
    if not isinstance(layout, dict) or str(layout.get('platform', 'PS5')).upper() != 'PS5':
        return None
    pfs = layout.get('pfs')
    if not isinstance(pfs, dict):
        return None
    blocks, bs = _count(pfs.get('block_count')), _count(pfs.get('block_size_bytes'))
    if blocks is None or bs is None:
        return None
    size = layout.get('original_image_size_bytes')
    if size is not None and size != blocks * bs:
        raise EncSaveError('enc_bad_layout', 'chives.json: %r blocks of %r bytes, but %r bytes' % (blocks, bs, size))
    copy = layout.get('sfo')
    sfo_copy = None
    if isinstance(copy, dict) and ('savedata_blocks' in copy or 'system_blocks' in copy):
        sfo_copy = (copy.get('savedata_blocks'), copy.get('system_blocks'))
    return {'blocks': blocks, 'blockSize': bs, 'bytes': blocks * bs, 'version': pfs.get('version'),
            'mode': pfs.get('mode_raw'), 'fsExt': pfs.get('fs_ext'), 'sfo': sfo_copy}


COW_BLOCK = 0x10000
COW_MAX_BLOCKS = 0xFFFFFFFF


def cow_geometry(top):
    path = os.path.join(top, 'chives.json')
    if os.path.isfile(path):
        layout = _read_json(path)
        pfs = layout.get('pfs') if layout else None
        if not isinstance(pfs, dict):
            return None
        g = {k: pfs.get(f) for k, f in (('version', 'version'), ('blockSize', 'block_size_bytes'),
                                         ('blocks', 'block_count'), ('fsExt', 'fs_ext'))}
        g['backups'] = pfs.get('backup_header_count', 0)
        g['bytes'] = layout.get('original_image_size_bytes')
        g['source'] = 'chives.json'
        return g
    try:
        with open(os.path.join(top, 'sce_sys', 'param.sfo'), 'rb') as f:
            counts = sfo_blocks(f.read())
    except (OSError, EncSaveError):
        return None
    if not counts or not counts[0]:
        return None
    blocks = counts[0] + counts[1]
    return {'source': 'param.sfo', 'version': PS5_PFS_VERSION, 'blockSize': COW_BLOCK, 'blocks': blocks,
            'fsExt': counts[1], 'backups': 1, 'bytes': blocks * COW_BLOCK}


def cow_problem(geo):
    if not geo or not _count(geo.get('fsExt')):
        return None
    blocks, system, backups = geo.get('blocks'), geo['fsExt'], geo.get('backups')
    where = '%s: ' % geo.get('source', 'chives.json')
    if geo.get('version') != PS5_PFS_VERSION:
        return where + 'PFS version %r, not %d' % (geo.get('version'), PS5_PFS_VERSION)
    if geo.get('blockSize') != COW_BLOCK:
        return where + 'blocks of %r bytes, not %d' % (geo.get('blockSize'), COW_BLOCK)
    if not _count(blocks) or blocks > COW_MAX_BLOCKS:
        return where + 'block count %r' % (blocks,)
    if system >= blocks:
        return where + 'system region %d of %d blocks' % (system, blocks)
    if blocks - system < 2:
        return where + '%d data blocks (%d - %d), at least 2 needed' % (blocks - system, blocks, system)
    if backups != 1:
        return where + 'backup_header_count %r, not 1' % (backups,)
    if geo.get('bytes') != blocks * COW_BLOCK:
        return where + '%r bytes for %d blocks' % (geo.get('bytes'), blocks)
    return None


def check_cow(top):
    problem = cow_problem(cow_geometry(top))
    if problem:
        raise EncSaveError('enc_cow_layout', problem)


def check_allocation(top):
    try:
        with open(os.path.join(top, 'sce_sys', 'param.sfo'), 'rb') as f:
            sfo = f.read()
    except OSError:
        return {'status': 'unchecked', 'why': 'no param.sfo'}
    counts = sfo_blocks(sfo)
    if counts is None or not all(counts):
        return {'status': 'unchecked', 'why': 'param.sfo gives no block counts'}
    geo = image_geometry(_read_json(os.path.join(top, 'chives.json')))
    if geo is None:
        return {'status': 'unchecked', 'why': 'chives.json gives no PS5 image geometry'}
    savedata, system = counts
    out = {'imageBlocks': geo['blocks'], 'imageBytes': geo['bytes'], 'savedata': savedata, 'system': system,
           'newSavedata': savedata}
    detail = 'image %d blocks, param.sfo %d savedata + %d system' % (geo['blocks'], savedata, system)
    if geo['blockSize'] != PFS_BLOCK:
        raise EncSaveError('enc_bad_layout', detail + ', blocks of %d bytes' % geo['blockSize'])
    if geo['sfo'] is not None and geo['sfo'] != (savedata, system):
        return dict(out, status='mismatch', why=detail + ', chives.json says %r + %r' % geo['sfo'])
    if geo['blocks'] == savedata + system:
        return dict(out, status='ok')
    if geo['blocks'] == savedata + 2 * system:
        trusted = (geo['version'] == PS5_PFS_VERSION and geo['mode'] == PS5_PFS_MODE and geo['fsExt'] == system)
        if not trusted:
            return dict(out, status='mismatch', why=detail + ', a PFS geometry not known well enough to repair')
        cow = cow_problem(cow_geometry(top))
        if cow:
            return dict(out, status='mismatch', why=detail + ', not repaired: the encrypt worker would refuse it (%s)' % cow)
        return dict(out, status='repair', newSavedata=geo['blocks'] - system)
    return dict(out, status='mismatch', why=detail)


def _replace(path, data):
    tmp = path + '.alloc.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def normalize_allocation(top):
    report = check_allocation(top)
    check_cow(top)
    if report['status'] != 'repair':
        return report
    sfo_path, layout_path = os.path.join(top, 'sce_sys', 'param.sfo'), os.path.join(top, 'chives.json')
    with open(sfo_path, 'rb') as f:
        old_sfo = f.read()
    new_sfo = with_savedata_blocks(old_sfo, report['newSavedata'])
    with open(layout_path, 'rb') as f:
        old_layout = f.read()
    layout = json.loads(old_layout.decode('utf-8'))
    new_layout = None
    if isinstance(layout.get('sfo'), dict) and 'savedata_blocks' in layout['sfo']:
        layout['sfo']['savedata_blocks'] = report['newSavedata']
        new_layout = (json.dumps(layout, indent=2) + '\n').encode('utf-8')
    _replace(sfo_path, new_sfo)
    try:
        if new_layout is not None:
            _replace(layout_path, new_layout)
        back = check_allocation(top)
        if back['status'] != 'ok' or back['savedata'] != report['newSavedata']:
            raise EncSaveError('enc_bad_layout', 'the repaired counts do not read back')
        check_cow(top)
    except BaseException:
        _replace(sfo_path, old_sfo)
        _replace(layout_path, old_layout)
        raise
    return dict(report, status='repaired')


def allocation_line(name, report):
    if report['status'] == 'unchecked':
        return 'Image allocation of %s: unchecked (%s).' % (name, report.get('why', ''))
    line = 'Image allocation of %s: %d blocks, param.sfo %d savedata + %d system' % (
        name, report['imageBlocks'], report['savedata'], report['system'])
    if report['status'] == 'repaired':
        return line + '; SAVEDATA_BLOCKS %d -> %d.' % (report['savedata'], report['newSavedata'])
    if report['status'] == 'repair':
        return line + '; SAVEDATA_BLOCKS goes to %d when it is encrypted.' % report['newSavedata']
    if report['status'] == 'mismatch':
        return line + '; not the declared size and not a known pattern, so left as it is (a PS Plus cloud copy may not ' \
            'download back, CE-100028-1).'
    return line + ', as declared.'


def check_allocation_result(path, report):
    with open(path, 'rb') as f:
        head = f.read(PFS_HDR_BLOCKS + 8)
    got = os.path.getsize(path)
    blocks = struct.unpack_from('<Q', head, PFS_HDR_BLOCKS)[0] if len(head) == PFS_HDR_BLOCKS + 8 else None
    if report.get('status') not in ('ok', 'repaired', 'mismatch'):
        return None
    if head[8:12] != PFS_MAGIC or got % PFS_BLOCK or blocks != got // PFS_BLOCK:
        raise EncSaveError('enc_bad_result', '%d bytes back, header %r blocks' % (got, blocks))
    declared = report['newSavedata'] + report['system']
    if got == declared * PFS_BLOCK:
        return None
    return 'the encrypted image is %d blocks, its param.sfo declares %d + %d = %d' % (
        got // PFS_BLOCK, report['newSavedata'], report['system'], declared)


def build_workspace(source, image, jsav, account, work, now=None):
    problem = sce_sys_problem(source)
    if problem:
        raise EncSaveError(problem, 'in the decrypted copy')
    account = checked_account(account)
    ws_root = os.path.join(work, 'ws')
    if os.path.exists(ws_root):
        shutil.rmtree(ws_root)
    ws = os.path.join(ws_root, image)
    shutil.copytree(source, ws)
    with open(os.path.join(ws, inner_name(image)), 'wb') as f:
        f.write(jsav)
    with open(os.path.join(ws, 'chives.dat'), 'rb') as f:
        chives, when = newer_chives(f.read(), now)
    chives = roomy_chives(chives, jsav, inner_name(image))[0]
    with open(os.path.join(ws, 'chives.dat'), 'wb') as f:
        f.write(chives)
    alloc = normalize_allocation(ws)
    sfo_path = os.path.join(ws, 'sce_sys', 'param.sfo')
    with open(sfo_path, 'rb') as f:
        sfo = f.read()
    changed = account_of(sfo) != account
    if changed:
        with open(sfo_path, 'wb') as f:
            f.write(with_account(sfo, account))
    z = os.path.join(work, image + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, ds, fs in os.walk(ws):
            ds.sort()
            for f in sorted(fs):
                fp = os.path.join(root, f)
                zf.write(fp, os.path.relpath(fp, ws_root).replace(os.sep, '/'))
    return z, {'time': when, 'account': account, 'accountChanged': changed, 'allocation': alloc}


def check_result(path, size):
    with open(path, 'rb') as f:
        head = f.read(16)
    got = os.path.getsize(path)
    if got != size or head[8:12] != PFS_MAGIC:
        raise EncSaveError('enc_size_changed', '%d bytes back, %d expected' % (got, size))
