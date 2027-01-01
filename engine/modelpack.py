# The car model pack (models.zip): downloaded once, on the first start, into the folder with the start file.
# A link can be a Mega file page (Mega keeps files encrypted; the key is in the link) or any direct https download.
# A dropped connection goes on where it was, also after a restart. Before the long download the end of the file is read: a
# zip lists its files there, so an old pack is refused at once. When it is complete every file in it is checked.
import base64
import http.client
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import hqpack

LIMIT = 4 << 30
TAIL = 4 << 20
TRIES = 8
MEGA = re.compile(r'https://mega(?:\.co)?\.nz/(?:file/([\w-]{8})#([\w-]{43})|#!([\w-]{8})!([\w-]{43}))')
MEGA_API = 'https://g.api.mega.co.nz/cs'
_JOB = {'state': 'idle', 'done': 0, 'total': 0, 'error': ''}
_LOCK = threading.Lock()
_STOP = threading.Event()


class Stopped(Exception):
    pass


def target(root):
    env = os.environ.get('STANCELAB_MODELS')
    if env:
        return Path(env)
    root = Path(root)
    return (root.parent if root.name.lower() == 'app' else root) / 'models.zip'


def _part(root):
    t = target(root)
    return t.with_name(t.name + '.part'), t.with_name(t.name + '.part.json')


def status(root, url):
    with _LOCK:
        job = dict(_JOB)
    if job['state'] in ('idle', 'stopped'):
        part, note = _part(root)
        try:
            job.update(done=part.stat().st_size, total=json.loads(note.read_text('utf-8'))['size'])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return dict(hqpack.info(root), url=url, target=str(target(root)), download=job)


def start(root, url, user_agent):
    if not isinstance(url, str) or not url.startswith('https://') or len(url) > 2000:
        raise ValueError('models_bad_url')
    with _LOCK:
        if _JOB['state'] in ('running', 'checking'):
            return
        _STOP.clear()
        _JOB.update(state='running', done=0, total=0, error='', detail='', waiting=False, at=time.time())
    threading.Thread(target=_run, args=(root, url, user_agent), daemon=True).start()


def stop():
    _STOP.set()


def _set(**kw):
    with _LOCK:
        _JOB.update(kw)


class Web:
    """A direct download. open(a, b) gives the bytes a..b (b not included) and where they really start."""
    def __init__(self, url, agent):
        self.url, self.agent, self.size, self.ranges = url, agent, 0, False

    def _get(self, url, a=None, b=None, data=None):
        h = {'User-Agent': self.agent, 'Accept': '*/*'}
        if a is not None:
            h['Range'] = 'bytes=%d-%s' % (a, '' if b is None else b - 1)
        if data is not None:
            h['Content-Type'] = 'application/json'
        return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=60)

    def look(self):
        with self._get(self.url, 0, 1) as r:
            m = re.fullmatch(r'bytes 0-0/(\d+)', r.headers.get('Content-Range') or '')
            self.ranges = r.status == 206 and bool(m)
            self.size = int(m.group(1)) if self.ranges else int(r.headers.get('Content-Length') or 0)
            if 'text/html' in (r.headers.get('Content-Type') or ''):
                raise ValueError('models_is_a_page')

    def open(self, a, b=None):
        if not self.ranges:
            return self._get(self.url), 0
        r = self._get(self.url, a, b)
        return r, a if r.status == 206 else 0

    def plain(self, data, at):
        return data


class Mega(Web):
    def __init__(self, m, agent):
        super().__init__('', agent)
        self.id, key = m.group(1) or m.group(3), m.group(2) or m.group(4)
        k = base64.urlsafe_b64decode(key + '=')
        self.key, self.iv, self.ranges = bytes(x ^ y for x, y in zip(k[:16], k[16:])), k[16:24], True

    def look(self):
        with self._get(MEGA_API + '?id=%d' % (time.time() * 1000), data=json.dumps([{'a': 'g', 'g': 1, 'ssl': 2, 'p': self.id}]).encode()) as r:
            got = json.loads(r.read(65536))
        got = got[0] if isinstance(got, list) and got else got
        if not isinstance(got, dict) or not isinstance(got.get('g'), str) or not isinstance(got.get('s'), int):
            code = got if isinstance(got, int) else got.get('e') if isinstance(got, dict) else 0
            raise ValueError('models_mega_limit' if code in (-17, -24) else 'models_busy' if code in (-3, -4, -6, -18) else 'models_link_gone')
        if not re.match(r'https://[\w.-]+\.(?:mega\.co\.nz|mega\.nz|mega\.io)/', got['g']):
            raise ValueError('models_link_gone')
        self.url, self.size = got['g'], got['s']

    def open(self, a, b=None):
        return self._get('%s/%d-%d' % (self.url, a, (self.size if b is None else b) - 1)), a

    def cipher(self, at):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(self.key), modes.CTR(self.iv + (at // 16).to_bytes(8, 'big'))).decryptor()
        d.update(b'\0' * (at % 16))
        return d

    def plain(self, data, at):
        return self.cipher(at).update(data)


def source(url, agent):
    m = MEGA.fullmatch(url.strip())
    if m:
        return Mega(m, agent)
    if re.match(r'https://mega(\.co)?\.nz/', url):
        raise ValueError('models_mega_link')
    return Web(url, agent)


def _peek(src):
    """A zip's list of files is at its end: is this the pack this version needs?"""
    a = max(0, src.size - TAIL)
    r, at = src.open(a, src.size)
    with r:
        end = src.plain(r.read(TAIL), at)
    if at != a or len(end) != src.size - a:
        raise OSError('the end of the file did not come')
    if b'PK\5\6' not in end[-70000:] or b'index.json' not in end:
        raise ValueError('models_not_a_pack')
    if not hqpack.fresh(n.decode() for n in re.findall(rb'catalog\.csv|shop_[a-z0-9_]+', end)):
        raise ValueError('models_old_pack')


def _fetch(src, part, note, url):
    src.look()
    if src.size > LIMIT:
        raise ValueError('models_too_large')
    me = {'url': url, 'size': src.size}
    try:
        same = json.loads(note.read_text('utf-8')) == me
    except (OSError, ValueError):
        same = False
    have = part.stat().st_size if same and src.ranges and part.is_file() else 0
    if src.size and have > src.size:
        have = 0
    if src.size and shutil.disk_usage(part.parent).free < src.size - have + (64 << 20):
        raise ValueError('models_no_space')
    if not have and src.ranges and src.size:
        _peek(src)
    note.write_text(json.dumps(me), 'utf-8')
    _set(total=src.size, done=have, waiting=False)
    if src.size and have == src.size:
        return
    r, at = src.open(have)
    have = at
    dec = src.cipher(at).update if isinstance(src, Mega) else None
    with r, open(part, 'r+b' if at else 'wb') as f:
        f.seek(at)
        f.truncate()
        while True:
            if _STOP.is_set():
                raise Stopped
            b = r.read(1 << 20)
            if not b:
                break
            have += len(b)
            if have > LIMIT:
                raise ValueError('models_too_large')
            f.write(dec(b) if dec else b)
            _set(done=have)
    if src.size and have != src.size:
        raise OSError('the connection was cut')


def _check(part):
    _set(state='checking', done=0)
    with zipfile.ZipFile(part) as z:
        infos = z.infolist()
        names = {i.filename.rsplit('/', 1)[-1] for i in infos}
        if 'index.json' not in names:
            raise ValueError('models_not_a_pack')
        if not hqpack.fresh(names):
            raise ValueError('models_old_pack')
        total, done = sum(i.compress_size for i in infos), 0
        _set(total=total)
        for i in infos:
            if _STOP.is_set():
                raise Stopped
            with z.open(i) as f:          # reading to the end compares the checksum
                while f.read(1 << 20):
                    pass
            done += i.compress_size
            _set(done=done)


def _run(root, url, user_agent):
    dest = target(root)
    part, note = _part(root)

    def drop():
        for p in (part, note):
            try:
                p.unlink()
            except OSError:
                pass
    try:
        url = url.strip()
        src, tries, last = source(url, user_agent), 0, -1
        while True:
            try:
                _fetch(src, part, note, url)
                break
            except (OSError, ValueError, http.client.HTTPException) as e:       # urllib's errors are OSErrors
                if isinstance(e, ValueError) and str(e) != 'models_busy':
                    raise
                code = getattr(e, 'code', 0)
                if code == 509:
                    raise ValueError('models_mega_limit')
                if code in (401, 404, 410) and not isinstance(src, Mega):
                    raise ValueError('models_link_gone')
                if isinstance(e, PermissionError) or getattr(e, 'errno', 0) == 28:
                    raise
                with _LOCK:
                    now = _JOB['done']
                tries = 1 if now > last else tries + 1
                last = max(last, now)
                if tries >= TRIES:
                    raise
                _set(waiting=True)
                if _STOP.wait(min(30, 2 ** tries)):
                    raise Stopped
        try:
            _check(part)
        except (zipfile.BadZipFile, ValueError, EOFError) as e:
            drop()
            raise ValueError(str(e) if str(e).startswith('models_') else 'models_damaged')
        hqpack.reset()
        os.replace(part, dest)
        drop()
        hqpack.reset()
        _set(state='done')
    except Stopped:
        _set(state='stopped', waiting=False)
    except Exception as e:
        code = str(e) if isinstance(e, ValueError) and str(e).startswith('models_') else \
            'models_no_access' if isinstance(e, PermissionError) else \
            'models_no_space' if getattr(e, 'errno', 0) == 28 else 'models_download_failed'
        detail = '' if code != 'models_download_failed' else (getattr(e, 'reason', None) or e.__class__.__name__ + ': ' + str(e))
        _set(state='error', error=code, detail=str(detail)[:200], waiting=False)
