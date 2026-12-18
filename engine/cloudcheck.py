# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import os
import struct

import encsave
import xboxsave

BLOCK = encsave.PFS_BLOCK
NORMAL_BLOCKS = {'manual': 128, 'autosave': 320}
FULL_SET_BYTES = (NORMAL_BLOCKS['autosave'] + 15 * NORMAL_BLOCKS['manual']) * BLOCK
UNPACKED_RATIO = 0.9
ROOM_FACTOR = 2


def kind_of(image):
    return 'autosave' if image == encsave.AUTOSAVE_IMAGE else 'manual'


def _container(top, inner):
    try:
        with open(os.path.join(top, 'chives.dat'), 'rb') as f:
            chives = f.read()
    except OSError:
        return None
    where = encsave._slayer_asav(chives)
    if where is None:
        return None
    start, size = where
    try:
        h = xboxsave.parse_header(chives[start:start + size])
    except (xboxsave.XboxSaveError, struct.error):
        return None
    if not h.decoded or not xboxsave.HDR < h.end <= size:
        return None
    packed = h.clear < h.decoded * UNPACKED_RATIO
    want = None
    if packed and inner != 'memory.dat':
        want = h.end + max(encsave.SLOT_SLACK, h.end // encsave.SLOT_MARGIN)
        want += -want % 16
    return {'file': size, 'end': h.end, 'stored': h.clear, 'decoded': h.decoded, 'packed': packed, 'want': want}


def _image_bytes(top, image_path):
    if image_path:
        try:
            return os.path.getsize(image_path)
        except OSError:
            pass
    return encsave.image_size_of(top)


def check_slot(image, top, image_path=None):
    kind = kind_of(image)
    inner = encsave.inner_name(image)
    out = {'file': image, 'kind': kind, 'imageBytes': _image_bytes(top, image_path),
           'normalBytes': NORMAL_BLOCKS[kind] * BLOCK, 'declaredBytes': None, 'allocation': None, 'container': None,
           'problems': []}
    try:
        alloc = encsave.check_allocation(top)
    except encsave.EncSaveError as e:
        alloc = {'status': 'mismatch', 'why': e.detail}
    out['allocation'] = alloc['status']
    if 'savedata' in alloc:
        out['declaredBytes'] = (alloc['savedata'] + alloc['system']) * BLOCK
    problems = []
    c = _container(top, inner)
    out['container'] = c
    if c is not None:
        if not c['packed']:
            problems.append({'code': 'unpacked', 'fixable': True})
        elif c['want'] is not None and c['file'] > ROOM_FACTOR * c['want']:
            problems.append({'code': 'room', 'fixable': True})
    if alloc['status'] == 'repair':
        problems.append({'code': 'allocation_repair', 'fixable': True})
    elif alloc['status'] == 'mismatch':
        problems.append({'code': 'allocation_mismatch', 'fixable': False})
    img = out['imageBytes']
    if img is not None and img > out['normalBytes']:
        problems.append({'code': 'oversized', 'fixable': alloc['status'] == 'repair'})
    out['problems'] = problems
    out['flagged'] = bool(problems)
    out['fixable'] = bool(problems) and all(p['fixable'] for p in problems)
    return out


def check(slots, orig_dir, lib_dir=None):
    rows = []
    for image, top, modified in slots:
        if modified:
            kind = kind_of(image)
            normal = NORMAL_BLOCKS[kind] * BLOCK
            size = None
            if lib_dir:
                try:
                    size = os.path.getsize(os.path.join(lib_dir, image))
                except OSError:
                    pass
            oversized = size is not None and size > normal
            problems = [{'code': 'oversized', 'fixable': False}] if oversized else []
            rows.append({'file': image, 'kind': kind, 'imageBytes': size, 'normalBytes': normal,
                         'repacked': True, 'problems': problems, 'flagged': oversized, 'fixable': False})
            continue
        row = check_slot(image, top, os.path.join(orig_dir, image) if orig_dir else None)
        row['repacked'] = False
        rows.append(row)
    total = None
    if lib_dir and os.path.isdir(lib_dir):
        total = sum(os.path.getsize(os.path.join(lib_dir, f)) for f in os.listdir(lib_dir)
                    if f.startswith('sdimg_') and os.path.isfile(os.path.join(lib_dir, f)))
    return {'slots': rows, 'flagged': sum(r['flagged'] for r in rows), 'fixable': sum(r['fixable'] for r in rows),
            'totalBytes': total, 'fullSetBytes': FULL_SET_BYTES}


def public(report):
    keep = ('file', 'kind', 'imageBytes', 'normalBytes', 'declaredBytes', 'allocation', 'repacked', 'flagged', 'fixable')
    slots = []
    for r in report['slots']:
        x = {k: r.get(k) for k in keep}
        x['problems'] = [p['code'] for p in r['problems']]
        x['unfixable'] = [p['code'] for p in r['problems'] if not p['fixable']]
        c = r.get('container')
        x['saveFileBytes'] = c['file'] if c else None
        x['packedBytes'] = c['want'] if c else None
        slots.append(x)
    return dict(report, slots=slots)
