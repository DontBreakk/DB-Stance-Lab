import hashlib
import json
import os
import re
import time
from pathlib import Path

KEY = re.compile(r'[0-9a-f]{32}')
MAX_DRAFT = 1 << 20
MAX_FILES = 40
MAX_TOTAL = 16 << 20
MAX_AGE = 30 * 86400
SECRETISH = re.compile(r'token|password|passwd|secret|cookie|auth|credential|apikey', re.I)


class DraftError(ValueError):
    pass


def key_for(name, data):
    return hashlib.sha256(name.encode('utf-8') + b'\0' + data).hexdigest()[:32]


def _clean(v, depth=0):
    if depth > 24:
        raise DraftError('draft too deep')
    if isinstance(v, dict):
        return {str(k): _clean(x, depth + 1) for k, x in v.items() if not SECRETISH.search(str(k))}
    if isinstance(v, list):
        return [_clean(x, depth + 1) for x in v]
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    raise DraftError('not JSON data')


class Store:
    def __init__(self, folder):
        self.dir = Path(folder)

    def _path(self, key):
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise DraftError('bad key')
        return self.dir / (key + '.json')

    def get(self, keys):
        out = {}
        for key in keys:
            try:
                rec = json.loads(self._path(key).read_text('utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(rec, dict) and rec.get('key') == key and isinstance(rec.get('draft'), dict):
                out[key] = rec
        return out

    def put(self, key, file, draft, count=0, stunts=None, now=None):
        path = self._path(key)
        if not isinstance(draft, dict):
            raise DraftError('draft must be an object')
        rec = {'v': 1, 'key': key, 'file': str(file or '')[:80], 'at': int(now if now is not None else time.time()),
               'count': int(count) if isinstance(count, int) and 0 <= count < 10 ** 7 else 0,
               'stunts': [str(s)[:80] for s in (stunts or [])[:2000]] if isinstance(stunts, list) else [],
               'draft': _clean(draft)}
        text = json.dumps(rec, ensure_ascii=False, separators=(',', ':'))
        if len(text.encode('utf-8')) > MAX_DRAFT:
            raise DraftError('draft too big')
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_text(text, 'utf-8')
        os.replace(tmp, path)
        self.prune(now, keep=key)
        return rec

    def drop(self, key):
        self._path(key).unlink(missing_ok=True)

    def prune(self, now=None, keep=None):
        now = now if now is not None else time.time()
        try:
            files = [(p, p.stat()) for p in self.dir.glob('*.json')]
        except OSError:
            return
        for p in self.dir.glob('*.json.tmp'):
            try:
                if now - p.stat().st_mtime > 3600:
                    p.unlink()
            except OSError:
                pass
        alive = []
        for p, st in files:
            at = st.st_mtime
            try:
                at = json.loads(p.read_text('utf-8')).get('at', at)
            except (OSError, ValueError, AttributeError):
                pass
            if now - at > MAX_AGE and p.stem != keep:
                p.unlink(missing_ok=True)
            else:
                alive.append((at, st.st_size, p))
        alive.sort(key=lambda x: (x[2].stem == keep, x[0]), reverse=True)
        total = 0
        for n, (_, size, p) in enumerate(alive):
            total += size
            if n and (n >= MAX_FILES or total > MAX_TOTAL):
                p.unlink(missing_ok=True)
