# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import re
import sqlite3
from contextlib import closing
from pathlib import Path

KNOWN = ('PPSA01547', 'PPSA38500', 'PPSA29660')
REGIONS = {'U': 'americas', 'E': 'europe', 'J': 'japan', 'H': 'asia', 'K': 'korea'}
SEEN = {'PPSA01547': 'EP1004-PPSA01547_00-GRANDTHEFTAUTO00'}

TITLE_RE = re.compile(r'PPSA[0-9]{5}')
CONTENT_RE = re.compile(r'(?<![A-Z0-9])([A-Z]{2}[0-9]{4})-(PPSA[0-9]{5})_[0-9]{2}-[A-Z0-9]{16}(?![A-Z0-9])')
SAVE_RE = re.compile(r'^/user/home/([0-9a-fA-F]{8})/savedata_prospero/(PPSA[0-9]{5})/?$')
NAME_RE = re.compile(r'^grand theft auto vi(?![a-z])')


def is_gta_name(name):
    if not isinstance(name, str):
        return False
    return bool(NAME_RE.match(re.sub(r'\s+', ' ', re.sub(r'[™®©]', '', name)).strip().lower()))


def region_of(content_id):
    return REGIONS.get(content_id[:1]) if isinstance(content_id, str) and CONTENT_RE.fullmatch(content_id) else None


def _rows(db, sql, args=()):
    try:
        return db.execute(sql, args).fetchall()
    except sqlite3.Error:
        return []


def read(db):
    titles = list(KNOWN)
    for title, name in _rows(db, 'SELECT title_id, title_name FROM app_info_tbl'):
        if isinstance(title, str) and TITLE_RE.fullmatch(title) and is_gta_name(name) and title not in titles:
            titles.append(title)
    content = {}
    for path, cid in _rows(db, 'SELECT path, content_id FROM dir_entry_info_tbl'):
        for text, rank in ((path, 0 if str(path).startswith('/user/playgo/app/') else 1), (cid, 1)):
            m = CONTENT_RE.search(text) if isinstance(text, str) else None
            if m and m.group(2) in titles and (m.group(2) not in content or rank == 0):
                content[m.group(2)] = m.group(0)
    for title, cid in SEEN.items():
        content.setdefault(title, cid)
    saved = {}
    for user, title, folder, when in _rows(db, 'SELECT user_id, title_id, path_to_title_id, last_modified_time FROM users_savedata_tbl'):
        name = folder if isinstance(folder, str) and TITLE_RE.fullmatch(folder) else title
        if isinstance(user, int) and name in titles and isinstance(when, int):
            saved[('%08x' % (user & 0xffffffff), name)] = when
    return {'titles': titles, 'content': content, 'saved': saved}


def read_file(meta):
    try:
        with closing(sqlite3.connect(Path(meta).resolve().as_uri() + '?mode=ro', uri=True)) as db:
            return read(db)
    except (sqlite3.Error, OSError, ValueError):
        return {'titles': list(KNOWN), 'content': {}, 'saved': {}}


def copies(info, owners_titles):
    out = {}
    for owner, title in owners_titles:
        cid = info['content'].get(title)
        out[(owner, title)] = {'title': title, 'region': region_of(cid), 'contentId': cid,
                               'savedAt': info['saved'].get((owner.lower(), title))}
    return out


def save_entries(db, titles):
    out = []
    for entry_id, path in _rows(db, 'SELECT id, path FROM dir_entry_info_tbl ORDER BY id'):
        m = SAVE_RE.match(path) if isinstance(path, str) else None
        if m and m.group(2) in titles:
            out.append((entry_id, m.group(1), m.group(2)))
    return out
