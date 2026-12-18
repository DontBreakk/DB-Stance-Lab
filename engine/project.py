import json
import re
import threading
import time
from pathlib import Path

REPO = re.compile(r'https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100})/?')
TTL = 6 * 3600
_CACHE = {'at': 0, 'data': None}
_LOCK = threading.Lock()


def info(root, version):
    try:
        j = json.loads((Path(root) / 'project.json').read_text('utf-8'))
    except (OSError, ValueError):
        j = {}
    m = REPO.fullmatch(str(j.get('repo') or '').strip())
    repo = 'https://github.com/%s/%s' % m.groups() if m else ''
    models = str(j.get('models_url') or '').strip()
    if not models.startswith('https://'):
        models = repo + '/releases/latest/download/models.zip' if repo else ''
    return {'name': j.get('name') or 'DB Stance Lab', 'version': version, 'repo': repo,
            'issues': repo + '/issues/new' if repo else '', 'releases': repo + '/releases' if repo else '',
            'modelsUrl': models, 'devtools': devtools(root)}


def devtools(root):
    root = Path(root)
    return any(p.is_dir() for p in (root / 'devtools', root.parent / 'devtools', Path.cwd() / 'devtools'))


def about(root):
    try:
        return (Path(root) / 'ABOUT.md').read_text('utf-8')[:100000]
    except OSError:
        return ''


def _ver(v):
    m = re.search(r'(\d+)\.(\d+)\.(\d+)', str(v or ''))
    return tuple(map(int, m.groups())) if m else None


def announcements(root, version, fetcher):
    p = info(root, version)
    if not p['repo']:
        return {'update': None, 'messages': []}
    with _LOCK:
        if _CACHE['data'] is not None and time.time() - _CACHE['at'] < TTL and _CACHE.get('repo') == p['repo']:
            return _CACHE['data']
    owner, name = REPO.fullmatch(p['repo'] + '/').groups()
    out = {'update': None, 'messages': []}
    try:
        rel = json.loads(fetcher.get('https://api.github.com/repos/%s/%s/releases/latest' % (owner, name), 262144, 20,
                                     accept='application/vnd.github+json'))
        if _ver(rel.get('tag_name')) and _ver(version) and _ver(rel['tag_name']) > _ver(version):
            out['update'] = {'version': str(rel['tag_name']).lstrip('vV'), 'url': rel.get('html_url') or p['releases']}
    except Exception:
        pass
    try:
        got = json.loads(fetcher.get('https://raw.githubusercontent.com/%s/%s/HEAD/announcements.json' % (owner, name), 65536, 20,
                                     accept='application/json'))
        for x in got if isinstance(got, list) else []:
            if isinstance(x, dict) and isinstance(x.get('text'), str) and x.get('id') is not None:
                link = x.get('link') if isinstance(x.get('link'), str) and x['link'].startswith('https://') else None
                out['messages'].append({'id': str(x['id'])[:64], 'text': x['text'][:400], 'link': link})
    except Exception:
        pass
    with _LOCK:
        _CACHE.update(at=time.time(), data=out, repo=p['repo'])
    return out
