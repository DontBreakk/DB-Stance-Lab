# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import calendar
import datetime
import json
import re
import struct
from pathlib import Path

PARAMS_MTIME = 0x68
HEADER_SIZE, HEADER_MAGIC, HEADER_MTIME = 1304, 0x35504647, 0xD0
EARLIEST, LATEST = 1577836800, 4102444800
ISO = '%Y-%m-%dT%H:%M:%SZ'
ISO_RE = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z')


def iso(t):
    if isinstance(t, bool) or not isinstance(t, int) or not EARLIEST <= t < LATEST:
        return None
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(ISO)


def checked(value):
    if not isinstance(value, str) or not ISO_RE.fullmatch(value):
        return None
    try:
        t = calendar.timegm(datetime.datetime.strptime(value, ISO).timetuple())
    except ValueError:
        return None
    return value if iso(t) == value else None


def from_params(params):
    if not isinstance(params, (bytes, bytearray)) or len(params) < PARAMS_MTIME + 8:
        return None
    return iso(struct.unpack_from('<Q', params, PARAMS_MTIME)[0])


def from_header(header):
    try:
        h = bytes.fromhex(header)
    except (TypeError, ValueError):
        return None
    if len(h) != HEADER_SIZE or struct.unpack_from('<I', h)[0] != HEADER_MAGIC:
        return None
    return iso(struct.unpack_from('<Q', h, HEADER_MTIME)[0])


def header_times(lib, entry_id):
    entry_id = str(entry_id)
    if not re.fullmatch(r'[0-9]{1,10}', entry_id):
        return {}
    meta = Path(lib) / 'Transfer-Metadata'
    for path in (meta / entry_id / 'manifest.json', meta / 'manifest.json'):
        try:
            rows = json.loads(path.read_text('utf-8'))[entry_id]['files']
            return {r['file']: from_header(r.get('header')) for r in rows if isinstance(r, dict) and isinstance(r.get('file'), str)}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return {}


def fill_from_headers(slots, lib, entry_id):
    if not any(s.get('savedAt') is None for s in slots):
        return
    times = header_times(lib, entry_id)
    for s in slots:
        if s.get('savedAt') is None:
            s['savedAt'] = times.get(s['file'])
