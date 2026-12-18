import json
import os
import re
import tempfile
from pathlib import Path

MAX = 16 * 1024 * 1024
NAME = re.compile(r'^[a-z0-9][a-z0-9_-]{0,63}\.(?:jpg|png|webp)$')
GUID = re.compile(r'^[0-9a-f]{16}$')


def _dir(root):
    return Path(root) / 'calib'


def _kind(data):
    if data[:3] == b'\xff\xd8\xff':
        return '.jpg'
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    return None


def refs(root):
    d = _dir(root)
    try:
        items = json.loads((d / 'refs.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        items = []
    return [x for x in items if isinstance(x, dict) and NAME.fullmatch(str(x.get('file', ''))) and (d / x['file']).is_file()]


def _write(root, items):
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.tmp-refs-', dir=str(d))
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(items, f, indent=1)
    os.replace(tmp, d / 'refs.json')


def read(root, name):
    if not NAME.fullmatch(name or ''):
        return None
    f = _dir(root) / name
    if not f.is_file():
        return None
    ext = f.suffix.lower()
    return f.read_bytes(), {'.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}[ext]


def add(root, guid, label, data):
    if not GUID.fullmatch(guid or '') or not data or len(data) > MAX:
        raise ValueError('bad_request')
    ext = _kind(data)
    if not ext:
        raise ValueError('bad_image')
    items = refs(root)
    n = 1 + max([int(m.group(1)) for x in items for m in [re.match(r'^ref(\d+)', x['file'])] if m] or [0])
    name = f'ref{n:03d}{ext}'
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)
    items.append({'file': name, 'guid': guid, 'label': str(label or '')[:40]})
    _write(root, items)
    return items


def update(root, name, guid=None, label=None):
    items = refs(root)
    for x in items:
        if x['file'] == name:
            if guid is not None:
                if not GUID.fullmatch(guid):
                    raise ValueError('bad_request')
                x['guid'] = guid
            if label is not None:
                x['label'] = str(label)[:40]
    _write(root, items)
    return items


def remove(root, name):
    if not NAME.fullmatch(name or ''):
        raise ValueError('bad_request')
    items = [x for x in refs(root) if x['file'] != name]
    _write(root, items)
    (_dir(root) / name).unlink(missing_ok=True)
    return items
