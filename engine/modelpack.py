import os
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

import hqpack

LIMIT = 4 << 30
_JOB = {'state': 'idle', 'done': 0, 'total': 0, 'error': ''}
_LOCK = threading.Lock()


def target(root):
    env = os.environ.get('STANCELAB_MODELS')
    if env:
        return Path(env)
    root = Path(root)
    return (root.parent if root.name.lower() == 'app' else root) / 'models.zip'


def status(root, url):
    with _LOCK:
        job = dict(_JOB)
    return dict(hqpack.info(root), url=url, target=str(target(root)), download=job)


def start(root, url, user_agent):
    if not isinstance(url, str) or not url.startswith('https://') or len(url) > 2000:
        raise ValueError('models_bad_url')
    with _LOCK:
        if _JOB['state'] == 'running':
            return
        _JOB.update(state='running', done=0, total=0, error='', at=time.time())
    threading.Thread(target=_run, args=(root, url, user_agent), daemon=True).start()


def _run(root, url, user_agent):
    dest = target(root)
    part = dest.with_name(dest.name + '.part')
    try:
        req = urllib.request.Request(url, headers={'User-Agent': user_agent, 'Accept': 'application/octet-stream'})
        with urllib.request.urlopen(req, timeout=60) as r:
            total = int(r.headers.get('Content-Length') or 0)
            if total > LIMIT:
                raise ValueError('models_too_large')
            with _LOCK:
                _JOB['total'] = total
            got = 0
            with open(part, 'wb') as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    got += len(b)
                    if got > LIMIT:
                        raise ValueError('models_too_large')
                    f.write(b)
                    with _LOCK:
                        _JOB['done'] = got
        with zipfile.ZipFile(part) as z:
            if not any(n.rsplit('/', 1)[-1] == 'index.json' for n in z.namelist()):
                raise ValueError('models_not_a_pack')
        hqpack.reset()
        os.replace(part, dest)
        hqpack.reset()
        with _LOCK:
            _JOB.update(state='done')
    except Exception as e:
        try:
            part.unlink()
        except OSError:
            pass
        code = str(e) if isinstance(e, ValueError) and str(e).startswith('models_') else 'models_download_failed'
        detail = '' if code != 'models_download_failed' else (getattr(e, 'reason', None) or e.__class__.__name__ + ': ' + str(e))
        if isinstance(e, zipfile.BadZipFile):
            code, detail = 'models_not_a_pack', ''
        with _LOCK:
            _JOB.update(state='error', error=code, detail=str(detail)[:200])
