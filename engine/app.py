# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
import atexit, json, os, sys, subprocess, threading, time, shutil, struct, zipfile, sqlite3, mimetypes, re, traceback, ipaddress, math, secrets, hashlib, queue, filecmp, tempfile
from contextlib import closing
from functools import lru_cache
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote, unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import money, garlic, savedit, updater, slotreuse, savetimes, gtatitles, drafts
import poolrouting
import models3d

MAX_RECOVERY = 32 * 1024 * 1024

FROZEN = getattr(sys, 'frozen', False)
DESKTOP = FROZEN or os.environ.get('STANCELAB_DESKTOP') == '1'
ROOT = Path(getattr(sys, '_MEIPASS', None) or Path(__file__).resolve().parent.parent)
VENDOR, UI = ROOT / 'vendor', ROOT / 'ui'
UI_BASE = UI
if os.environ.get('STANCELAB_UI'):
    UI = Path(os.environ['STANCELAB_UI']).resolve()
MAC = sys.platform == 'darwin'
if MAC:
    APP_SUPPORT = Path.home() / 'Library' / 'Application Support'
elif os.name == 'nt':
    APP_SUPPORT = Path(os.environ.get('LOCALAPPDATA', str(Path.home())))
else:
    APP_SUPPORT = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
DATA = APP_SUPPORT / 'DBStanceLab' if DESKTOP else ROOT / 'Saves'
if not DESKTOP and not DATA.exists() and (ROOT / 'data').is_dir():
    try:
        (ROOT / 'data').rename(DATA)
    except OSError as e:
        print('Could not rename data to Saves (%s); using data for now.' % e, flush=True)
        DATA = ROOT / 'data'
if os.environ.get('STANCELAB_DATA'):
    DATA = Path(os.environ['STANCELAB_DATA']).resolve()
if MAC:
    GT_DIR = Path.home() / 'Library' / 'Application Support' / 'garlic-transfer'
elif os.name == 'nt':
    GT_DIR = Path(os.environ.get('APPDATA', '')) / 'garlic-transfer'
else:
    GT_DIR = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'garlic-transfer'
VERSION = '1.0.4'
ENGINE_VERSION = '1.56.0'
PORT = int(os.environ.get('STANCELAB_PORT', '7300'))
BIND = os.environ.get('STANCELAB_HOST', '127.0.0.1')
ALLOW_NETS = [ipaddress.ip_network(n.strip(), strict=False) for n in os.environ.get('STANCELAB_ALLOW', '127.0.0.0/8').split(',') if n.strip()]
OK_HOSTS = ['127.0.0.1', 'localhost'] + ([BIND] if BIND not in ('', '0.0.0.0', '127.0.0.1', 'localhost') else [])
TOKEN = os.environ.get('STANCELAB_TOKEN', '')
if TOKEN and not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', TOKEN):
    raise SystemExit('STANCELAB_TOKEN must be 32 to 128 letters, digits, - or _')
COOKIE = 'sg_session_%d' % PORT
SHELL = os.environ.get('STANCELAB_SHELL', '')
SHELL = SHELL if re.fullmatch(r'[a-z][a-z-]{0,15}/[0-9][0-9.]{0,15}', SHELL) else ''
CLOSED_PAGE = ('<!doctype html><meta charset="utf-8"><meta name="color-scheme" content="dark"><title>DB Stance Lab</title>'
               '<body style="font:16px system-ui,sans-serif;background:#100f27;color:#f8f0e8;margin:3em">'
               '<h1>This DB Stance Lab page has closed</h1><p>Open DB Stance Lab again.</p></body>').encode('utf-8')
STATIC_TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
                '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2',
                '.gz': 'application/octet-stream'}


GTA_TITLES = list(gtatitles.KNOWN)
WORLD_KEYS = ('time', 'health', 'armour', 'lucia', 'jason', 'relationship', 'relationshipForce', 'levels', 'growth',
              'fog', 'radio', 'contacts') + (('teleport',) if savedit.TELEPORT else ())
NOWIN = 0x08000000 if os.name == 'nt' else 0
PY = sys.executable
LAST_SEEN = {'t': time.time()}


def py_cmd(mod, *args):
    head = [PY, '--mod'] if FROZEN else [PY, '-u', str(ROOT / 'engine' / 'main.py'), '--mod']
    return head + [mod, *map(str, args)]
LOCK = threading.RLock()

CFG = {}
try:
    CFG = json.loads((DATA / 'config.json').read_text('utf-8'))
except Exception:
    pass
if not isinstance(CFG, dict):
    CFG = {}

SIGNED_IN = 'garlicSaves'
DEV_KEY = os.environ.get(garlic.DEV_KEY_ENV) if garlic.valid_key(os.environ.get(garlic.DEV_KEY_ENV)) else None


def stored_signin(cfg):
    a = cfg.get(SIGNED_IN) if isinstance(cfg, dict) else None
    if not isinstance(a, dict) or not garlic.valid_key(a.get('workerKey')):
        return None
    inst = a.get('installationId')
    return {'key': a['workerKey'], 'installation': inst if isinstance(inst, str) and garlic.INSTALL_RE.fullmatch(inst) else '',
            'username': garlic.clean_username(a.get('username'))}


ACCOUNT = {'signin': stored_signin(CFG)}
G = garlic.Garlic(CFG.get('serverUrl'), DEV_KEY or (ACCOUNT['signin'] or {}).get('key'), CFG.get('proxy'),
                  install_id=None if DEV_KEY else (ACCOUNT['signin'] or {}).get('installation'))
G.user_agent = garlic.user_agent(ENGINE_VERSION)


def _codec_keys():
    try:
        import xboxsave
        return xboxsave.parse_keys((DATA / 'xbox' / 'keys.json').read_bytes())
    except Exception:
        return None


OWN_STATS = {'keys': 0, 'decrypt': 0, 'encrypt': 0, 'resign': 0}
OWN_CHECK = {'result': None, 'at': None, 'setting': None}


def _own_worker():
    w = CFG.get('worker') if isinstance(CFG, dict) else None
    if isinstance(w, dict) and w.get('host'):
        try:
            import localworker, relayworker
            keys = _codec_keys() if relayworker.load_token() else None
            return (localworker.LocalWorker(w['host'], w.get('keyPort', localworker.KEY_PORT),
                                            w.get('jobPort', localworker.JOB_PORT), keys=keys), localworker.use_of(w))
        except Exception:
            return None, None
    return None, None


def _relay_keys():
    try:
        import relayworker
        r = relayworker.RelayWorker(version=ENGINE_VERSION)
        return r if r.available() else None
    except Exception:
        return None


def _failover_backend(own=None, use=None):
    if own is None and use is None:
        w = CFG.get('worker') if isinstance(CFG, dict) else None
        if isinstance(w, dict) and w.get('host'):
            own, use = _own_worker()
            if own is None:
                return None
    if own is not None and use != 'first':
        return own
    return _relay_keys()


def _backup_service(use=None):
    w = CFG.get('worker') if isinstance(CFG, dict) else None
    if isinstance(w, dict) and w.get('host'):
        import localworker
        if (use or localworker.use_of(w)) != 'first':
            return None
    try:
        import relayworker
        b = relayworker.RelayCrypto(version=ENGINE_VERSION)
        return b if b.available() else None
    except Exception:
        return None


def backup_on():
    return CFG.get(BACKUP_SETTING, True) is not False


BACKUP_SETTING = 'backupService'


def _garlic_side():
    return W.fallback if isinstance(W, garlic.FailoverGarlic) and W.first else W


POOL_SETTING = 'pool'


def _pool_cfg():
    p = CFG.get(POOL_SETTING) if isinstance(CFG, dict) else None
    return p if isinstance(p, dict) else {}


def pool_keys_allowed():
    return _pool_cfg().get('keys') is True


def pool_crypt_allowed():
    return _pool_cfg().get('crypt') is True


def _token_provider():
    try:
        import relayworker, installtoken
        return installtoken.TokenProvider(relayworker.load_token(), DATA)
    except Exception:
        return None


TOKEN_PROVIDER = _token_provider()


def _pool_keys_service():
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.available():
        return None
    try:
        import relayworker
        p = relayworker.PoolWorker(version=ENGINE_VERSION, signer=TOKEN_PROVIDER.signer())
        return p if p.available() else None
    except Exception:
        return None


def _pool_crypt_service():
    if TOKEN_PROVIDER is None or not TOKEN_PROVIDER.available():
        return None
    try:
        import relayworker
        p = relayworker.PoolCrypto(version=ENGINE_VERSION, signer=TOKEN_PROVIDER.signer())
        return p if p.available() else None
    except Exception:
        return None


POOL_KEYS = _pool_keys_service()
POOL_CRYPT = _pool_crypt_service()


def crypto_failover(op, phase, error):
    fallback = getattr(_garlic_side(), 'fallback', None)
    service = getattr(fallback, 'SERVICE', 'the worker')
    refused = error.error if isinstance(error, garlic.ResultRefused) else None
    if phase == 'start' and isinstance(refused, DamagedCopy):
        log('GarlicSaves sent back a damaged copy (%s), so %s is decrypting it' % (refused, service))
    elif phase == 'start' and refused is not None:
        log("GarlicSaves sent back a result that failed DB Stance Lab's check, so %s is doing the %s" % (service, op))
    elif phase == 'start' and isinstance(error, garlic.QueueBusy):
        log("GarlicSaves hasn't finished this %s yet (%s), so %s is trying it too; the first good result is used, and "
            "only that one" % (op, error, service))
    elif phase == 'start':
        if isinstance(error, garlic.JobTimedOut):
            why = str(error)
        elif isinstance(error, garlic.JobFailed):
            why = "its worker couldn't finish the image: %s" % str(error)[:120]
        elif isinstance(error, garlic.BadResult):
            why = "what it sent back isn't a save image"
        elif isinstance(error, garlic.RateLimited):
            why = 'it is limiting requests'
        elif isinstance(error, garlic.Unavailable):
            why = 'it is down or overloaded (HTTP %s)' % error.status
        else:
            why = 'no answer from it'
        log("GarlicSaves couldn't %s this save (%s), so %s is doing it" % (op, why, service))
    elif phase == 'done':
        log('%s: %s finished' % (service, op))
        if offdevice_service(service):
            with LOCK:
                if JOB.get('status') == 'running':
                    if op not in JOB.setdefault('backup', []):
                        JOB['backup'].append(op)
                    JOB['backupBy'] = service
        elif fallback is not None and (fallback is OWN or service == getattr(OWN, 'SERVICE', None)):
            own_did(op)
    elif phase == 'resume':
        log('Waiting for GarlicSaves to %s it instead' % op)
    elif phase == 'superseded':
        log("GarlicSaves finished the %s first, so %s's try was stopped and not used" % (op, service))
    elif isinstance(refused, DamagedCopy):
        log('%s sent back a damaged copy too (%s)' % (service, refused))
    elif refused is not None:
        log("%s's result failed DB Stance Lab's check too" % service)
    else:
        log("%s couldn't %s it either: %s" % (service, op, str(error)[:200]))


def relayworker_pool_service():
    try:
        import relayworker
        return relayworker.POOL_SERVICE
    except Exception:
        return 'a community console in the Save Garage pool'


OFFDEVICE_SERVICES = ("Save Garage's backup service", relayworker_pool_service())


def offdevice_service(name):
    return bool(name) and name in OFFDEVICE_SERVICES


def own_did(what):
    with LOCK:
        OWN_STATS[what] = OWN_STATS.get(what, 0) + 1
        if JOB.get('status') == 'running' and what not in JOB.setdefault('worker', []):
            JOB['worker'].append(what)


def _own_why(error):
    refused = error.error if isinstance(error, garlic.ResultRefused) else None
    if isinstance(refused, DamagedCopy):
        return 'it sent back a damaged copy (%s)' % refused
    if refused is not None:
        return "what it sent back failed DB Stance Lab's check"
    text = str(error)
    if type(error).__module__ == 'localworker' and text:
        return (text[len('network: '):] if text.startswith('network: ') else text)[:200]
    return type(error).__name__


def own_first_notify(op, phase, error):
    if phase == 'own':
        log('Your PS5: %s finished' % op)
        own_did(op)
    elif phase == 'start':
        log("Your PS5 couldn't %s this save (%s), so GarlicSaves is doing it" % (op, _own_why(error)))
    elif phase == 'done':
        log('GarlicSaves: %s finished' % op)
    elif phase == 'failed':
        log("GarlicSaves couldn't %s it either: %s" % (op, str(error)[:200]))


def own_first_now():
    return OWN is not None and (OWN_USE == 'first' or not G.key)


def _key_fallback(local):
    if POOL_KEYS is None:
        return local
    is_relay = getattr(local, 'SERVICE', '') == 'the Save Garage relay'
    ms = []
    if local is not None and not is_relay:
        ms.append(poolrouting.Member(local))
    ms.append(poolrouting.Member(POOL_KEYS, pool_keys_allowed))
    if local is not None and is_relay:
        ms.append(poolrouting.Member(local, backup_on))
    return poolrouting.KeyChain(ms, default_service=ms[0].service.SERVICE)


def _crypt_fallback(fallback, backup):
    if POOL_CRYPT is None:
        return fallback
    own_fb = fallback if (fallback is not None and fallback is not backup) else None
    ms = []
    if own_fb is not None:
        ms.append(poolrouting.Member(own_fb))
    ms.append(poolrouting.Member(POOL_CRYPT, pool_crypt_allowed))
    if backup is not None:
        ms.append(poolrouting.Member(backup, backup_on))
    return poolrouting.CryptChain(ms, default_service=ms[0].service.SERVICE)


def build_backends():
    own, use = _own_worker()
    first = own is not None and use == 'first'
    local = _failover_backend(own, use) if own is not None else _failover_backend()
    crypto = own if getattr(own, 'keys', None) is not None else None
    backup = _backup_service(use) if crypto is None or first else None
    fallback = crypto if crypto is not None and not first else backup
    crypt_fb = _crypt_fallback(fallback, backup)
    if isinstance(crypt_fb, poolrouting.CryptChain):
        wg = garlic.FailoverGarlic(G, crypt_fb, allowed=crypt_fb.any_allowed, notify=crypto_failover)
    elif crypt_fb is not None:
        wg = garlic.FailoverGarlic(G, crypt_fb, allowed=(backup_on if crypt_fb is backup else None),
                                   notify=crypto_failover)
    else:
        wg = G
    w = garlic.FailoverGarlic(crypto, wg, notify=own_first_notify, first=own_first_now) if crypto is not None else wg
    return {'own': own, 'use': use, 'local': local, 'crypto': crypto, 'backup': backup, 'fallback': fallback, 'W': w}


def _use_backends(b):
    global OWN, OWN_USE, LOCAL_WORKER, _CRYPTO_FALLBACK, BACKUP, _FALLBACK, W
    OWN, OWN_USE, LOCAL_WORKER, _CRYPTO_FALLBACK = b['own'], b['use'], b['local'], b['crypto']
    BACKUP, _FALLBACK, W = b['backup'], b['fallback'], b['W']
    r = RELAY.get('r') if 'RELAY' in globals() else None
    if r is not None:
        key_fb = _key_fallback(LOCAL_WORKER)
        r.local = key_fb
        r.local_allowed = key_fb.any_allowed if isinstance(key_fb, poolrouting.KeyChain) else key_backup_allowed
        r.first, r.first_allowed = OWN, own_first_now


def key_fallback_ready():
    if LOCAL_WORKER is not None and LOCAL_WORKER is not OWN and key_backup_allowed():
        return True
    return False


OWN = OWN_USE = LOCAL_WORKER = _CRYPTO_FALLBACK = BACKUP = _FALLBACK = W = None
_use_backends(build_backends())


def backup_state():
    return {'available': BACKUP is not None, 'on': backup_on()}


def pool_state():
    return {'available': (POOL_KEYS is not None or POOL_CRYPT is not None),
            'keys': pool_keys_allowed(), 'crypt': pool_crypt_allowed()}


def backend_reachable():
    if _CRYPTO_FALLBACK is not None and own_first_now():
        return _CRYPTO_FALLBACK.reachable() or G.reachable()
    return G.reachable() or (_CRYPTO_FALLBACK is not None and _CRYPTO_FALLBACK.reachable())


def write_private(path, text):
    path = Path(path)
    tmp = path.with_name('%s.%s.tmp' % (path.name, secrets.token_hex(4)))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(text if isinstance(text, bytes) else text.encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        if os.name != 'nt':
            os.chmod(str(tmp), 0o600)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise
    if os.name != 'nt':
        try:
            d = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        except OSError:
            pass


def save_config(remove=(), **changes):
    path = DATA / 'config.json'
    with LOCK:
        try:
            cur = json.loads(path.read_text('utf-8'))
        except FileNotFoundError:
            cur = {}
        except ValueError:
            raise Fail('internal', 'data/config.json is not valid JSON, so it was left as it is')
        if not isinstance(cur, dict):
            raise Fail('internal', 'data/config.json is not a JSON object, so it was left as it is')
        if not changes and not any(k in cur for k in remove):
            return
        cur.update(changes)
        for k in remove:
            cur.pop(k, None)
        DATA.mkdir(parents=True, exist_ok=True)
        write_private(path, json.dumps(cur, indent=2))
        CFG.update(changes)
        for k in remove:
            CFG.pop(k, None)


def load_signin():
    path = DATA / 'config.json'
    try:
        cfg = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        cfg = {}
    a = stored_signin(cfg)
    if a and os.name != 'nt':
        try:
            if path.stat().st_mode & 0o077:
                os.chmod(str(path), 0o600)
        except OSError:
            pass
    with LOCK:
        ACCOUNT['signin'] = a
        G.set_signin(DEV_KEY or (a or {}).get('key'), None if DEV_KEY else (a or {}).get('installation'))
    return a


RESTART = threading.Event()
SRV = {'s': None}

STATE = {'console': None, 'paired': False, 'pairingStatus': 'unpaired', 'session': None, 'user': None, 'entryId': None, 'title': None, 'fileCount': 0,
         'slots': [], 'skipped': [], 'users': [], 'readyToUpload': False, 'network': None, 'reuseSummary': None,
         'platform': None, 'encrypted': None, 'titleCopy': None}
JOB = {'id': 0, 'kind': None, 'status': 'idle', 'stage': None, 'needPower': False, 'progress': None, 'error': None, 'hint': None, 'accounts': None,
       'wait': None, 'log': [], 'backup': [], 'crypto': {}}
CHOICE = {'event': threading.Event(), 'owner': None, 'title': None}
CANCEL = threading.Event()
G.stop = CANCEL
PROC = {'p': None}
RELAY = {'r': None}


HOME = os.path.expanduser('~')
CONSOLE_DIR_RE = re.compile(r'(consoles[\\/])[0-9A-Fa-f]{12}(?![0-9A-Fa-f])')


def scrub(msg):
    s = str(msg)
    for path, short in ((str(DATA), '<data>'), (HOME, '~')):
        if len(path) > 3:
            s = s.replace(path, short)
    return CONSOLE_DIR_RE.sub(r'\1<console>', s)


def log(msg):
    with LOCK:
        JOB['log'].append({'t': round(time.time(), 1), 'm': scrub(msg)[:300]})
        del JOB['log'][:-200]
    slog('job', msg)


# LOCAL (DB Stance Lab, 19 Dec 2026): a troubleshooting log from the moment the engine starts, so a user can send it.
# Paths and console folders are scrubbed; the last 10 runs are kept in <data>/logs.
SUPPORT = {'path': None, 'lock': threading.Lock()}


def support_open():
    import platform as _pf
    try:
        d = DATA / 'logs'
        d.mkdir(parents=True, exist_ok=True)
        for f in sorted(d.glob('stance-lab-*.log'))[:-9]:
            f.unlink()
        p = d / time.strftime('stance-lab-%Y%m%d-%H%M%S.log')
        p.write_text('DB Stance Lab %s (engine %s) | %s | Python %s | started %s\n' % (
            VERSION, ENGINE_VERSION, _pf.platform(), sys.version.split()[0], time.strftime('%Y-%m-%d %H:%M:%S %z')), 'utf-8')
        SUPPORT['path'] = p
    except OSError:
        SUPPORT['path'] = None


def slog(kind, msg):
    p = SUPPORT['path']
    text = scrub(msg).rstrip()
    if p is None or not text:
        return
    with SUPPORT['lock']:
        try:
            with open(p, 'a', encoding='utf-8') as f:
                f.write('%s [%s] %s\n' % (time.strftime('%H:%M:%S'), kind, text[:4000]))
        except OSError:
            pass


class _Tee:
    def __init__(self, base, kind):
        self.base, self.kind, self.buf = base, kind, ''

    def write(self, s):
        n = self.base.write(s)
        self.buf += s
        while '\n' in self.buf:
            line, self.buf = self.buf.split('\n', 1)
            slog(self.kind, line)
        return n

    def __getattr__(self, name):
        return getattr(self.base, name)


def support_text():
    p = SUPPORT['path']
    head = []
    with LOCK:
        st = {'job': {k: JOB.get(k) for k in ('kind', 'status', 'stage', 'error')}, 'paired': STATE.get('paired'),
              'session': bool(STATE.get('session')), 'localEdit': bool(STATE.get('localEdit'))}
    head.append('state now: %s' % scrub(json.dumps(st, default=str)))
    try:
        body = p.read_text('utf-8', 'replace') if p else '(no log file this run)\n'
    except OSError as e:
        body = '(log unreadable: %s)\n' % e
    return body + '\n'.join(head) + '\n'


def key_line(msg):
    log(msg)
    if msg.startswith('Key service: your PS5 answered'):
        own_did('keys')
        return
    if msg.startswith('Key service:') and not msg.startswith('Key service: answered in'):
        with LOCK:
            if JOB.get('kind') == 'upload' and JOB.get('status') == 'running':
                JOB['keyBusy'] = True


TRACE_PART = 2000


def log_traceback(e):
    parts = [scrub(p) for p in traceback.format_exception(type(e), e, e.__traceback__)]
    text = ''.join(p if len(p) <= TRACE_PART else p[:TRACE_PART] + '…\n' for p in parts).rstrip()
    with LOCK:
        JOB['log'].append({'t': round(time.time(), 1), 'm': text})
        del JOB['log'][:-200]
    slog('crash', text)


LIMITS_FILE = 'garlic-limits.json'


def keep_limits():
    got = G.keep_limits(garlic.LimitStore(DATA / LIMITS_FILE))
    now = time.monotonic()
    words = {'limited': 'GarlicSaves rate limit', 'queueBusy': 'backup first', 'relayPause': 'key relay pause'}
    for k, until in sorted(got.items()):
        log('Kept from before the restart: %s, %d s left' % (words[k], math.ceil(until - now)))
    return got


def key_backup_allowed():
    return getattr(LOCAL_WORKER, 'SERVICE', '') != 'the Save Garage relay' or backup_on()


KEY_BUSY_RECENT = 180


def _own_answers():
    c = OWN_CHECK
    if OWN is None or c['result'] is None or c['setting'] != own_setting_key(OWN) \
            or time.monotonic() - c['at'] > KEY_BUSY_RECENT:
        return None
    return bool(c['result'].get('keys'))


def key_service_state():
    if OWN is not None:
        answers = _own_answers()
        if answers is not False:
            return {'ready': True, 'why': None, 'seconds': None}
        if not G.key:
            return {'ready': False, 'why': 'worker', 'seconds': None}
    if key_fallback_ready():
        return {'ready': True, 'why': None, 'seconds': None}
    if G.limited():
        return {'ready': False, 'why': 'limited', 'seconds': G.limit_left()}
    r = RELAY['r']
    left = r.paused() if r is not None else 0
    if left:
        return {'ready': False, 'why': 'paused', 'seconds': math.ceil(left)}
    keys = G.health.recent('keys')
    if keys and keys['state'] == 'busy' and keys['ago'] <= KEY_BUSY_RECENT:
        return {'ready': False, 'why': 'busy', 'seconds': None}
    return {'ready': True, 'why': None, 'seconds': None}


def key_service_check():
    if OWN is not None:
        if own_check(OWN)['keys']:
            return {'ready': True, 'why': None, 'seconds': None, 'worker': True}
        st = dict(key_service_state(), worker=False)
    else:
        st = key_service_state()
    if st['ready'] and not key_fallback_ready():
        if not G.reachable():
            return dict(st, ready=False, why='unreachable', seconds=None)
        if G.limited():
            return dict(st, ready=False, why='limited', seconds=G.limit_left())
    return st


def relay():
    if RELAY['r'] is None:
        key_fb = _key_fallback(LOCAL_WORKER)
        RELAY['r'] = garlic.OracleRelay(
            G, key_line, wait=KEY_WAIT, local=key_fb,
            local_allowed=(key_fb.any_allowed if isinstance(key_fb, poolrouting.KeyChain) else key_backup_allowed),
            first=OWN, first_allowed=own_first_now)
    return RELAY['r']


def vendor_env(extra=None):
    e = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
    e.pop(garlic.DEV_KEY_ENV, None)
    e.update(extra or {})
    return e


PAIRING_TMP = {'dir': None}
FW_PAIR_RE = re.compile(r'^pairing-([0-9a-fA-F]{8})\.bin$')
GT_PAIR_RE = re.compile(r'^([0-9a-fA-F]{12})-([0-9a-fA-F]{8})$')


def remember_pairing():
    return CFG.get('rememberPairing', True) is not False


def session_pairing_dir():
    if PAIRING_TMP['dir'] is None:
        d = Path(tempfile.mkdtemp(prefix='stancelab-pairing-'))
        if os.name != 'nt':
            os.chmod(str(d), 0o700)
        PAIRING_TMP['dir'] = d
    return PAIRING_TMP['dir']


def cleanup_session_pairings():
    d = PAIRING_TMP.get('dir')
    PAIRING_TMP['dir'] = None
    if d is not None:
        shutil.rmtree(d, ignore_errors=True)


atexit.register(cleanup_session_pairings)


def _valid_prefix(path):
    try:
        return path.exists() and not path.is_symlink() and path.is_file() and path.stat().st_size == 32
    except OSError:
        return False


def console_dir():
    return DATA / 'consoles' / STATE['console']['hostId']


def prefix_path(persistent=None):
    c = STATE['console']
    keep = remember_pairing() if persistent is None else persistent
    if keep:
        return console_dir() / ('pairing-%s.bin' % c['firmware'])
    return session_pairing_dir() / c['hostId'] / ('pairing-%s.bin' % c['firmware'])


def _existing_prefix(c, persistent=None):
    keep = remember_pairing() if persistent is None else persistent
    if keep:
        p = DATA / 'consoles' / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
    else:
        root = PAIRING_TMP.get('dir')
        if root is None:
            return None
        p = root / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
    return p if _valid_prefix(p) else None


def _has_previous_pairing(c):
    fw = c['firmware'].upper()
    host = c['hostId'].upper()
    keep = remember_pairing()
    cdir = (DATA / 'consoles' / c['hostId']) if keep else (PAIRING_TMP['dir'] / c['hostId'] if PAIRING_TMP.get('dir') else None)
    if cdir is not None and cdir.is_dir() and not cdir.is_symlink():
        try:
            for entry in cdir.iterdir():
                m = FW_PAIR_RE.match(entry.name)
                if m and m.group(1).upper() != fw and _valid_prefix(entry):
                    return True
        except OSError:
            pass
    if keep:
        gt_root = GT_DIR / 'pairings'
        if gt_root.is_dir() and not gt_root.is_symlink():
            try:
                for entry in gt_root.iterdir():
                    m = GT_PAIR_RE.match(entry.name)
                    if m and m.group(1).upper() == host and m.group(2).upper() != fw and not entry.is_symlink():
                        if _valid_prefix(entry / 'pairing-prefix.bin'):
                            return True
            except OSError:
                pass
    return False


def account_registry(sess, user_id):
    name = Path('lib', 'Transfer-Metadata', 'user-registry.json')
    others = sorted((console_dir() / 'sessions').glob('*/' + name.as_posix()), reverse=True)
    for path in [Path(sess) / name] + others:
        try:
            if json.loads(path.read_text('utf-8')).get(str(user_id).lower()):
                return path
        except (OSError, ValueError, AttributeError):
            continue
    return None


def refresh_paired():
    c = STATE['console']
    if not c:
        STATE['paired'] = False
        STATE['pairingStatus'] = 'unpaired'
        return
    if remember_pairing():
        p = prefix_path(persistent=True)
        if not _valid_prefix(p):
            old = GT_DIR / 'pairings' / ('%s-%s' % (c['hostId'].upper(), c['firmware'].upper())) / 'pairing-prefix.bin'
            if _valid_prefix(old) and not old.parent.is_symlink():
                p.parent.mkdir(parents=True, exist_ok=True)
                write_private(p, old.read_bytes())
    paired = _existing_prefix(c) is not None
    STATE['paired'] = paired
    STATE['pairingStatus'] = 'paired' if paired else ('previous' if _has_previous_pairing(c) else 'unpaired')


def set_remember_pairing(remember):
    if not isinstance(remember, bool):
        raise ValueError('remember must be true or false')
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
    save_config(rememberPairing=remember)
    with LOCK:
        refresh_paired()


def forget_pairing():
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        c = STATE['console']
        if not c:
            raise Fail('no_console')
        for root in (DATA / 'consoles', PAIRING_TMP.get('dir')):
            if root is None:
                continue
            p = root / c['hostId'] / ('pairing-%s.bin' % c['firmware'])
            try:
                if p.exists() or p.is_symlink():
                    p.unlink()
            except OSError:
                pass
        STATE['paired'] = False
        STATE['pairingStatus'] = 'previous' if _has_previous_pairing(c) else 'unpaired'


class Fail(Exception):
    def __init__(self, code, detail='', part=None, field=None, slot=None):
        super().__init__(code); self.code, self.detail, self.part, self.field, self.slot = code, detail, part, field, slot


GARLIC_REFUSED = {'rate_limited': 'garlic_rate_limited', 'key_disabled': 'garlic_key_disabled'}
JOB_FAILED_CODES = (('populated CoW image', 'enc_cow_failed'),)


def job_failed_code(error):
    text = str(error)
    return next((code for known, code in JOB_FAILED_CODES if known in text), None)


CLOCK_KEEPS = ('cancelled', 'backup_clock', 'busy', 'not_signed_in', 'not_paired', 'no_console', 'no_session', 'no_change',
               'nothing_to_upload', 'no_gta_save', 'no_story_slot', 'no_pending_download')


def start_job(kind, fn):
    with LOCK:
        if JOB['status'] == 'running' or RESTART.is_set():
            raise Fail('busy')
        JOB.update(id=JOB['id'] + 1, kind=kind, status='running', stage='starting', needPower=False, progress=None, error=None, hint=None, accounts=None,
                   wait=None, log=[], slotFile=None, slotIndex=None, slotCount=None, keyBusy=False, backup=[], crypto={},
                   started=time.time(), stageSince=time.time(), timings=[])
        JOB.pop('worker', None)
        CANCEL.clear()
    t0 = time.monotonic()
    slog('job', 'start %s' % kind)

    def clock_first(code, detail):
        keep = code in CLOCK_KEEPS or code.startswith('save_')
        clock = garlic.clock_refused_since(t0) if not keep else None
        if clock is None:
            return code, detail
        log('Ended with %s %s; a refusal for this computer\'s clock came first' % (code, detail))
        return 'backup_clock', '%s; then %s' % (clock, code)

    def failed(code, detail, part=None, field=None, slot=None):
        code, detail = clock_first(code, detail)
        log('FAIL %s %s' % (code, detail))
        error = {'code': code, 'detail': scrub(detail)[:300]}
        if slot:
            error['slot'] = str(slot)[:80]
        if part:
            error['part'] = str(part)[:80]
            if field:
                error['field'] = scrub(field)[:120]
        if code in LIMIT_CODES and G.limited():
            error['until'] = round(time.time() + G.limit_left())
        with LOCK:
            JOB.update(status='error', error=error, needPower=False, accounts=None, wait=None)

    def internal(e):
        log_traceback(e)
        if garlic.clock_refused_since(t0) is not None:
            return failed('internal', repr(e))
        with LOCK:
            JOB.update(status='error', error={'code': 'internal', 'detail': scrub(repr(e))[:300]}, needPower=False, accounts=None)

    def run():
        try:
            fn()
            with LOCK:
                _stage_ended(time.time())
            remember_stage_times()
            with LOCK:
                JOB.update(status='done', needPower=False, accounts=None)
        except Fail as e:
            failed(e.code, e.detail, e.part, e.field, e.slot)
        except garlic.NotSignedIn:
            failed('not_signed_in', '')
        except garlic.Cancelled:
            failed('cancelled', '')
        except garlic.GarlicRefused as e:
            failed(GARLIC_REFUSED.get(e.reason, 'internal'), e)
        except (garlic.Unavailable, garlic.JobTimedOut) as e:
            failed('garlic_unavailable', e)
        except garlic.NetworkError as e:
            failed('garlic_unreachable', e)
        except garlic.JobFailed as e:
            code = job_failed_code(e)
            if code is None:
                internal(e)
            else:
                failed(code, str(e))
        except Exception as e:
            internal(e)
        finally:
            kill_proc()
    threading.Thread(target=run, daemon=True).start()
    return JOB['id']


def stage(s, **kw):
    with LOCK:
        now = time.time()
        if s != JOB.get('stage') or kw.get('slotIndex', JOB.get('slotIndex')) != JOB.get('slotIndex'):
            _stage_ended(now)
            JOB['stageSince'] = now
        JOB.update(stage=s, **kw)
    log('stage: ' + s)


STAGE_TIMES = None
STAGE_TIMES_KEEP = 8
TIMED_STAGES = ('patching', 'encrypting', 'importing')


def _stage_ended(now):
    if JOB.get('kind') == 'patch' and JOB.get('stage') in TIMED_STAGES and (JOB.get('slotCount') or 1) == 1 \
            and JOB.get('stageSince'):
        JOB.setdefault('timings', []).append((JOB['stage'], max(0.0, now - JOB['stageSince'])))


def stage_times():
    global STAGE_TIMES
    if STAGE_TIMES is None:
        try:
            got = json.loads((DATA / 'stage-times.json').read_text('utf-8'))
            STAGE_TIMES = {k: [float(x) for x in got.get(k, [])][-STAGE_TIMES_KEEP:] for k in TIMED_STAGES}
        except (OSError, ValueError, TypeError, AttributeError):
            STAGE_TIMES = {k: [] for k in TIMED_STAGES}
    return STAGE_TIMES


def remember_stage_times():
    with LOCK:
        done = list(JOB.get('timings') or [])
    if {k for k, _ in done} != set(TIMED_STAGES):
        return
    times = stage_times()
    for k, secs in done:
        times[k] = (times[k] + [round(secs, 2)])[-STAGE_TIMES_KEEP:]
    try:
        write_private(DATA / 'stage-times.json', json.dumps(times))
    except OSError:
        pass


def job_estimate(job, now):
    if job.get('kind') != 'patch' or job.get('status') != 'running' or (job.get('slotCount') or 1) != 1:
        return None
    cur = job.get('stage')
    if cur in ('starting', 'patching'):
        return None
    if cur not in TIMED_STAGES:
        return None
    times = stage_times()
    if not all(times[k] for k in TIMED_STAGES):
        return None
    med = {k: sorted(v)[len(v) // 2] for k, v in times.items()}
    spent = max(0.0, now - (job.get('stageSince') or now))
    left = med[cur] - spent
    late = spent > max(2 * med[cur], med[cur] + 15)
    etas = [c.get('eta') for c in (job.get('crypto') or {}).values() if c.get('eta') is not None]
    if cur == 'encrypting' and etas:
        left = max(etas)
        late = False
    rest = TIMED_STAGES[TIMED_STAGES.index(cur) + 1:]
    return {'seconds': int(round(max(1.0, left) + sum(med[k] for k in rest))), 'late': late}


def kill_proc():
    p = PROC['p']; PROC['p'] = None
    if p and p.poll() is None:
        try:
            subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN) if os.name == 'nt' else p.kill()
        except Exception:
            pass


def spawn(args, env=None, stdin_text=None):
    p = subprocess.Popen(py_cmd(*args), cwd=str(DATA), env=vendor_env(env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', creationflags=NOWIN)
    PROC['p'] = p
    if stdin_text is not None:
        p.stdin.write(stdin_text); p.stdin.flush()
    return p


def run_tool(args, timeout=120):
    r = subprocess.run(py_cmd(*args), cwd=str(DATA), env=vendor_env(), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NOWIN)
    if r.returncode != 0:
        raise Fail('tool_failed', (r.stdout + r.stderr)[-300:])
    return r.stdout


SIGNIN = {'run': 0, 'status': 'idle', 'code': None, 'link': None, 'until': None, 'error': None, 'http': None, 'detail': None,
          'stop': None}
NEEDS_SIGNIN = ('/api/pair', '/api/download', '/api/retry-decrypt', '/api/patch', '/api/patch-many', '/api/copy-slot', '/api/upload', '/api/cloud-fix',
                '/api/decrypt-slot')


def signin_start():
    with LOCK:
        if SIGNIN['status'] in ('starting', 'waiting'):
            return
        stop = threading.Event()
        SIGNIN.update(run=SIGNIN['run'] + 1, status='starting', code=None, link=None, until=None, error=None, http=None, detail=None,
                      stop=stop)
        run = SIGNIN['run']
    threading.Thread(target=signin_run, args=(run, stop), daemon=True).start()


def signin_end(run, status, error=None, http=None, detail=None):
    with LOCK:
        if SIGNIN['run'] == run:
            SIGNIN.update(status=status, code=None, link=None, until=None, error=error, http=http,
                          detail=scrub(detail)[:1200] if detail else None)


def signin_run(run, stop):
    def mine():
        return SIGNIN['run'] == run and not stop.is_set()

    def on_code(code, link, seconds):
        with LOCK:
            if mine():
                SIGNIN.update(status='waiting', code=code, link=link, until=time.monotonic() + seconds)
    try:
        got = G.sign_in(on_code, stop)
    except garlic.SignInError as e:
        if e.code == 'cancelled':
            signin_end(run, 'idle')
        else:
            signin_end(run, 'error', e.code, e.status, e.detail)
            if e.detail:
                print('GarlicSaves sign-in: %s\n%s' % (e.code, scrub(e.detail)), file=sys.stderr, flush=True)
        return
    except Exception:
        signin_end(run, 'error', 'internal')
        return
    with LOCK:
        if not mine():
            return
        try:
            keep_signin(got)
        except (Fail, OSError):
            signin_end(run, 'error', 'not_saved')
            return
        SIGNIN.update(status='done', code=None, link=None, until=None, error=None, http=None, detail=None)


def keep_signin(got):
    with LOCK:
        save_config(**{SIGNED_IN: {'workerKey': got['worker_key'], 'installationId': got['installation_id'],
                                   'username': got['username']}})
        ACCOUNT['signin'] = {'key': got['worker_key'], 'installation': got['installation_id'], 'username': got['username']}
        G.set_signin(DEV_KEY or got['worker_key'], None if DEV_KEY else got['installation_id'])


def signin_cancel():
    with LOCK:
        if SIGNIN['status'] in ('starting', 'waiting'):
            SIGNIN['stop'].set()
            SIGNIN.update(run=SIGNIN['run'] + 1, status='idle', code=None, link=None, until=None, error=None, http=None, detail=None)


def sign_out():
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        signin_cancel()
        save_config(remove=(SIGNED_IN,))
        ACCOUNT['signin'] = None
        G.set_signin(DEV_KEY, None)
        SIGNIN.update(status='idle', error=None, http=None, detail=None)


def garlic_state():
    with LOCK:
        a, s = ACCOUNT['signin'], dict(SIGNIN)
    waiting = s['status'] == 'waiting'
    return {'signedIn': bool(G.key), 'username': (a['username'] or None) if a and not DEV_KEY else None, 'stored': bool(a),
            'devKey': bool(DEV_KEY), 'refused': G.refused(),
            'signin': {'status': s['status'], 'code': s['code'] if waiting else None, 'link': s['link'] if waiting else None,
                       'expiresIn': max(0, math.ceil(s['until'] - time.monotonic())) if waiting and s['until'] else None,
                       'error': s['error'], 'http': s['http'], 'detail': s['detail'] if s['status'] == 'error' else None}}


def garlic_health():
    if G.limited():
        return {'state': 'limited', 'minutes': max(1, math.ceil(G.limit_left() / 60))}
    h = G.health.state()
    if not h:
        return None
    return {'state': h['state'], 'kind': h['kind'], 'seconds': h['seconds'], 'minutes': h['ago'] // 60}


def failover_state():
    if OWN is not None:
        r = RELAY['r']
        out = {'worker': True, 'kind': 'worker', 'use': OWN_USE, 'localKeys': OWN_STATS['keys'], 'garlic': garlic_health(),
               'host': OWN.host, 'own': dict(OWN_STATS), 'crypto': _CRYPTO_FALLBACK is not None}
        if OWN_USE == 'first' and LOCAL_WORKER is not None:
            out['relayKeys'] = getattr(r, 'local_keys', 0) if r else 0
        side = _garlic_side()
        if isinstance(side, garlic.FailoverGarlic) and side.fallback is OWN:
            out['saveJobs'] = dict(side.failovers)
        if isinstance(W, garlic.FailoverGarlic) and W.first:
            out['toGarlic'] = dict(W.failovers)
        return out
    if LOCAL_WORKER is None:
        return None
    r = RELAY['r']
    kind = 'relay' if getattr(LOCAL_WORKER, 'SERVICE', '') == 'the Save Garage relay' else 'worker'
    out = {'worker': True, 'kind': kind, 'localKeys': getattr(r, 'local_keys', 0) if r else 0,
           'garlic': garlic_health(), 'host': (CFG.get('worker') or {}).get('host') if kind == 'worker' else None}
    if isinstance(W, garlic.FailoverGarlic):
        out['saveJobs'] = dict(W.failovers)
    return out


WORKER_SETTING, WORKER_LAST = 'worker', 'workerLast'


def own_setting_key(w):
    return (getattr(w, 'host', None), getattr(w, 'key_port', None), getattr(w, 'job_port', None))


def own_check(worker):
    import localworker
    host, kp, jp = own_setting_key(worker)
    names = localworker.lan_names(host, jp)
    if names is False:
        raise Fail('worker_host', 'not_lan')
    if names is None:
        res = {'ok': False, 'jobs': False, 'keys': False, 'jobsWhy': 'not_found', 'keysWhy': 'not_found', 'hello': None,
               'error': "network: no connection to the local worker's job port (address not found)"}
    else:
        res = localworker.diagnose(host, kp, jp)
    if OWN is not None and own_setting_key(OWN) == (host, kp, jp):
        with LOCK:
            OWN_CHECK.update(result=res, at=time.monotonic(), setting=(host, kp, jp))
    return res


def apply_worker_setting():
    b = build_backends()
    with LOCK:
        _use_backends(b)
        OWN_CHECK.update(result=None, at=None, setting=None)


def own_state():
    import localworker
    if OWN is not None:
        cur = CFG.get(WORKER_SETTING) or {}
        out = {'on': True, 'host': OWN.host, 'keyPort': OWN.key_port, 'jobPort': OWN.job_port,
               'use': localworker.use_of(cur), 'crypto': _CRYPTO_FALLBACK is not None,
               'alone': _CRYPTO_FALLBACK is not None}
        c = OWN_CHECK
        out['last'] = None if c['result'] is None or c['setting'] != own_setting_key(OWN) else dict(
            {k: c['result'][k] for k in ('ok', 'jobs', 'keys', 'jobsWhy', 'keysWhy')}, ago=int(time.monotonic() - c['at']))
        return out
    last = CFG.get(WORKER_LAST) if isinstance(CFG.get(WORKER_LAST), dict) else {}
    return {'on': False, 'host': last.get('host') if isinstance(last.get('host'), str) else None,
            'keyPort': last.get('keyPort', localworker.KEY_PORT), 'jobPort': last.get('jobPort', localworker.JOB_PORT),
            'use': localworker.use_of(last) if last else 'first', 'crypto': None, 'alone': False, 'last': None}


def own_alone():
    return OWN is not None and _CRYPTO_FALLBACK is not None


def local_ipv4s():
    if MAC:
        txt = subprocess.run(['/sbin/ifconfig'], capture_output=True, text=True, timeout=5).stdout
        return re.findall(r'inet (\d+\.\d+\.\d+\.\d+) netmask \S+ broadcast (\d+\.\d+\.\d+\.\d+)', txt)
    import socket
    return [(ip, ip.rsplit('.', 1)[0] + '.255') for ip in set(socket.gethostbyname_ex(socket.gethostname())[2])]


def sweep(timeout=2.5):
    import socket, select
    from poc.dt_discovery import SRCH, parse_response
    found, socks = {}, []
    try:
        for ip, _ in local_ipv4s():
            if ip.startswith(('127.', '169.254.', '198.18.')):
                continue
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); socks.append(s)
            s.bind((ip, 0)); s.setblocking(False)
            for n in range(1, 255):
                host = ip.rsplit('.', 1)[0] + '.%d' % n
                if host != ip:
                    try:
                        s.sendto(SRCH, (host, 1006))
                    except OSError:
                        pass
        end = time.time() + timeout
        while socks and time.time() < end:
            for s in select.select(socks, [], [], 0.2)[0]:
                try:
                    d, a = s.recvfrom(4096)
                except OSError:
                    continue
                if d.startswith(b'HTTP/1.1'):
                    found[a[0]] = parse_response(d, a)
    finally:
        for s in socks:
            s.close()
    return list(found.values())


def discover():
    routes = [{'bind': '', 'target': '255.255.255.255'}]
    try:
        for ip, bc in local_ipv4s():
            if not ip.startswith(('127.', '169.254.', '198.18.')):
                routes.append({'bind': ip, 'target': bc})
    except (OSError, subprocess.SubprocessError):
        pass
    out = run_tool(['poc.dt_discovery', '--timeout', '3', '--routes', json.dumps(routes)], timeout=30)
    cons = json.loads(out.strip().splitlines()[-1])['consoles']
    try:
        last = json.loads((DATA / 'last_console.json').read_text('utf-8'))['host']
        if not any(c['host'] == last for c in cons):
            c = probe_host(last)
            if c:
                cons.append(c)
    except Exception:
        pass
    if not cons:
        try:
            cons = sweep()
        except (OSError, subprocess.SubprocessError):
            pass
    return [{'host': c['host'], 'name': c['name'], 'hostId': c['hostId'], 'firmware': c['firmware']} for c in cons
            if c.get('hostId') and not c['hostId'].startswith('0200000000') and not c['host'].startswith('127.')]


def probe_host(host):
    out = run_tool(['poc.dt_discovery', '--broadcast', host, '--timeout', '3'], timeout=30)
    cons = json.loads(out.strip().splitlines()[-1])['consoles']
    return cons[0] if cons else None


def _select_console(c):
    with LOCK:
        STATE['console'] = {'host': c['host'], 'name': c['name'], 'hostId': c['hostId'], 'firmware': c['firmware']}
        STATE.update(session=None, slots=[], skipped=[], users=[], readyToUpload=False, user=None, entryId=None, reuseSummary=None,
                     titleCopy=None)
        refresh_paired()
        try:
            restore_session()
        except Exception as e:
            log('restore skipped: %r' % e)
        if JOB['status'] != 'running':
            sweep_recoveries(console_dir() / 'sessions')
        (DATA / 'last_console.json').write_text(json.dumps({'host': c['host']}), 'utf-8')


def refused_key_request(t0):
    for d in relay().derivations.since(t0):
        why = d.reason()
        if d.answered is False and why in KEY_REFUSED:
            raise Fail(KEY_REFUSED[why], d.summary())


def job_pair():
    c = STATE['console']; prefix_path().parent.mkdir(parents=True, exist_ok=True)
    opts = {'ps5Ip': c['host'], 'hostId': c['hostId'], 'systemVersion': c['firmware'], 'oracleHost': '127.0.0.1', 'oraclePort': relay().port,
            'prefixPath': str(prefix_path()), 'duration': 300}
    t0 = time.monotonic()
    p = spawn(['poc.dt_pair', '-'], stdin_text=json.dumps(opts) + '\n')
    stage('pair_waiting_console')
    ok = False
    for line in p.stdout:
        line = line.strip(); log(line)
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get('type') == 'status' and 'connected' in ev.get('message', ''):
            stage('pair_reading')
        if ev.get('type') == 'paired':
            ok = True
        if ev.get('type') == 'error':
            refused_key_request(t0)
            raise Fail('pair_failed', ev.get('message'))
    p.wait()
    if not ok:
        refused_key_request(t0)
        raise Fail('pair_failed')
    refresh_paired(); stage('paired')


def sfo_fields(path):
    p = Path(path).read_bytes(); out = {}
    magic, ver, kt, dt, n = struct.unpack_from('<4sIIII', p, 0)
    for i in range(n):
        ko, fmt, ln, mx, do = struct.unpack_from('<HHIII', p, 20 + 16 * i)
        k = p[kt + ko:p.index(b'\0', kt + ko)].decode()
        d = p[dt + do:dt + do + ln]
        out[k] = d.rstrip(b'\0').decode('utf-8', 'replace') if fmt == 0x204 else d
    acct = b''
    for off in (0x1b8, 0x15c):
        v = p[off:off + 8]
        if any(v):
            acct = v; break
    out['_account'] = acct.hex()
    return out


DECRYPT_TRIES = 3


class Unreadable(Exception):

    def __init__(self, name, why, detail='', backup=False):
        super().__init__('%s: %s %s' % (name, why, detail))
        self.why, self.backup = why, backup


class DamagedCopy(Exception):

    def __init__(self, problem, path):
        super().__init__(problem)
        self.path = path


def inner_name(name):
    return 'memory.dat' if name == 'sdimg_sce_sdmemory' else name.replace('sdimg_SAVEDATA', '')


EMPTY_HEAD = 0x170


def empty_copy(name, top):
    f = top / inner_name(name)
    if not f.is_file() or not (top / 'sce_sys' / 'param.sfo').is_file():
        return False
    with open(f, 'rb') as fh:
        head = fh.read(EMPTY_HEAD)
    if not head or any(head):
        return False
    chives = top / 'chives.dat'
    if chives.is_file():
        try:
            with open(chives, 'rb') as fh:
                wrapped = fh.read(xboxsave.MAX_FILE + xboxsave.PS5_AUTOSAVE_SIZE + 64)
        except OSError:
            return False
        if xboxsave.unwrap_slayer(wrapped) is not None:
            return False
    return True


def damaged(name, top):
    f = top / inner_name(name)
    if not f.is_file():
        return 'no %s in it' % inner_name(name)
    if not (top / 'sce_sys' / 'param.sfo').is_file():
        return 'no param.sfo in it'
    with open(f, 'rb') as fh:
        head = fh.read(4)
    if head != b'JSAV':
        if empty_copy(name, top):
            return None
        return 'its save file starts with %r, not JSAV' % head
    return None


def load_slot(sess, name, enc_path, backend=None, progress=True):
    dec_root = sess / 'dec'
    via = backend or W
    for n in range(1, DECRYPT_TRIES + 1):
        refused = []

        def check(path, refused=refused):
            problem = damaged(name, Path(path))
            if problem:
                refused.append(problem)
                raise DamagedCopy(problem, path)
        try:
            try:
                top = Path(via.decrypt(str(enc_path), str(dec_root), on_status=lambda s: log('decrypt %s: %s' % (name, s)),
                                       **(crypto_kw(name, 'decrypt', check=check, progress=progress) if via is W else {})))
            finally:
                if progress:
                    crypto_end(name)
        except DamagedCopy as e:
            problem, top = str(e), Path(e.path)
        except garlic.JobFailed as e:
            log('decrypt %s: the decrypt job failed (%s)' % (name, scrub(str(e))[:200]))
            raise Unreadable(name, 'decrypt', scrub(str(e))[:200])
        else:
            problem = damaged(name, top)
            if not problem and empty_copy(name, top):
                log('decrypt %s: the slot is empty, the game hasn\'t saved anything in it' % name)
                raise Unreadable(name, 'empty')
            if not problem:
                try:
                    return read_slot(name, top)
                except Exception as e:
                    raise Unreadable(name, 'layout', repr(e))
        if top.parent == dec_root and top.is_dir():
            shutil.rmtree(top)
        if len(refused) > 1:
            service = getattr(getattr(W, 'fallback', None), 'SERVICE', 'the worker')
            log('decrypt %s: GarlicSaves and %s both sent back a damaged copy (%s)' % (name, service, problem))
            raise Unreadable(name, 'damaged', problem, backup=offdevice_service(service))
        log('decrypt %s: GarlicSaves sent back a damaged copy (%s)%s' % (name, problem, '; asking again' if n < DECRYPT_TRIES else ''))
    raise Unreadable(name, 'damaged')


def skipped_slot(sess, name, why):
    try:
        sfo = sfo_fields(sess / 'dec' / name / 'sce_sys' / 'param.sfo')
    except Exception:
        sfo = {}
    subtitle = sfo.get('SUBTITLE', '')
    return {'file': name, 'subtitle': subtitle if isinstance(subtitle, str) else '', 'why': why,
            'savedAt': savetimes.from_params(sfo.get('PARAMS'))}


def ps5_users(lib):
    try:
        db = sqlite3.connect((Path(lib) / 'Transfer-Metadata' / 'metadata.db').as_uri() + '?mode=ro', uri=True)
        try:
            rows = db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl ORDER BY user_id').fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        return []
    return [{'id': '%08x' % u, 'name': n or l or o or 'user'} for u, n, l, o in rows if isinstance(u, int)]


def sfo_account_of(metadata, user_id):
    db = sqlite3.connect(Path(metadata).as_uri() + '?mode=ro', uri=True)
    try:
        row = db.execute('SELECT account_id FROM user_info_tbl WHERE user_id = ?', (int(user_id, 16),)).fetchone()
    finally:
        db.close()
    if not row or not isinstance(row[0], int) or not row[0]:
        raise Fail('resign_failed', 'no account ID for that user')
    return (row[0] & 0xffffffffffffffff).to_bytes(8, 'big')[::-1].hex()


RESIGN_TRIES = 3


def copy_to_user(sess, lib, entry_id, target):
    users = {u['id']: u for u in ps5_users(lib)}
    if target not in users:
        raise Fail('bad_request')
    meta = Path(lib) / 'Transfer-Metadata' / 'metadata.db'
    account = sfo_account_of(meta, target)
    root_manifest = Path(lib) / 'Transfer-Metadata' / 'manifest.json'
    doc = json.loads(root_manifest.read_text('utf-8'))
    entry = doc[str(entry_id)]
    owner, title = STATE['user']['id'], STATE['title']
    src_dir = Path(lib) / 'Saves' / owner / title
    sources = [src_dir / it['file'] for it in entry['files']]
    if not sources or not all(s.is_file() for s in sources):
        raise Fail('resign_failed', 'a save file of the entry is missing')
    digests = [slotreuse.digest(src) for src in sources]
    work = sess / 'copies' / target
    marker = work / 'copy.json'
    if marker.is_file():
        try:
            m = json.loads(marker.read_text('utf-8'))
            target_entry = doc.get(str(m.get('entry')), {})
            if (m.get('source') == digests and m.get('account') == account
                    and len(target_entry.get('files', [])) == len(sources)
                    and all(slotreuse.digest(lib / 'Saves' / target / title / f['file']) == f['sha256']
                            for f in target_entry['files'])):
                log('copy for %s: using the one made earlier in this session' % users[target]['name'])
                entry_row(meta, int(m['entry']), target, title, int(m.get('size') or 0))
                return int(m['entry']), dict(users[target])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    out = []
    fresh = []
    account_cache = slotreuse.cache_scope(console_dir(), 'resigned-cache', slotreuse.account_key(owner), title,
                                         slotreuse.account_key(target), slotreuse.account_key(account))
    for i, src in enumerate(sources):
        with LOCK:
            JOB['progress'] = {'files': i, 'total': len(sources)}
        stage('resigning')
        dest = work / src.name
        cached = account_cache / digests[i] / src.name
        try:
            if cached.is_file() and slotreuse.digest(cached) == cached.with_suffix('.sha256').read_text('ascii'):
                shutil.copyfile(cached, dest)
                out.append(dest)
                continue
        except (OSError, ValueError):
            pass
        for attempt in range(RESIGN_TRIES + 1):
            try:
                try:
                    W.resign(str(src), account, str(dest), on_status=lambda s, n=src.name: log('resign %s: %s' % (n, s)),
                             **crypto_kw(src.name, 'resign'))
                finally:
                    crypto_end(src.name)
                break
            except garlic.RateLimited as e:
                if attempt == RESIGN_TRIES:
                    raise
                wait = min(e.retry_after or 60, 75)
                log('resign %s: GarlicSaves is limiting requests, trying again in %d s' % (src.name, wait))
                if pause(wait):
                    raise Fail('cancelled')
            except (garlic.GarlicRefused, garlic.Unavailable, garlic.NetworkError, garlic.JobTimedOut):
                raise
            except garlic.GarlicError as e:
                raise Fail('resign_failed', '%s: %s' % (src.name, e))
        if dest.stat().st_size != src.stat().st_size:
            log('Image allocation of %s: unchecked; the re-signed copy is %d bytes, the original %d.'
                % (src.name, dest.stat().st_size, src.stat().st_size))
        fresh.append((dest, cached))
        out.append(dest)
    with LOCK:
        JOB['progress'] = {'files': len(sources), 'total': len(sources)}
    if fresh:
        created = [src for src, _ in fresh]
        probe = min((d for d in created if SLOT_RE.fullmatch(d.name)), key=lambda d: d.stat().st_size, default=created[0])
        stage('resign_check')

        def readable(path):
            problem = damaged(probe.name, Path(path)) if SLOT_RE.fullmatch(probe.name) else None
            if problem:
                raise DamagedCopy(problem, path)
        try:
            try:
                top = Path(W.decrypt(str(probe), str(work / 'check'), on_status=lambda s: log('check %s: %s' % (probe.name, s)),
                                     **crypto_kw(probe.name, 'decrypt', check=readable)))
            finally:
                crypto_end(probe.name)
        except DamagedCopy as e:
            log('check %s: the decrypted copy is damaged (%s)' % (probe.name, e))
            raise Fail('resign_failed', "the copy couldn't be checked: its decrypted copy is damaged")
        got = sfo_fields(top / 'sce_sys' / 'param.sfo').get('_account')
        if got != account:
            raise Fail('resign_failed', 'the copy is still signed for another account')
        resign_allocation_check(top, probe)
    for src, cachefile in fresh:
        try:
            slotreuse.private_dir(cachefile.parent)
            with tempfile.TemporaryDirectory(dir=cachefile.parent) as tmp:
                staged = Path(tmp) / 'image'
                shutil.copyfile(src, staged)
                checksum = Path(tmp) / 'hash'
                checksum.write_text(slotreuse.digest(staged), 'ascii')
                os.replace(staged, cachefile)
                os.replace(checksum, cachefile.with_suffix('.sha256'))
            slotreuse.prune_cache(console_dir() / 'resigned-cache' / 'v2')
        except OSError:
            log('Could not cache a re-signed slot.')
    new_id = register_copy(lib, entry_id, entry, target, title, out)
    marker.write_text(json.dumps({'source': digests, 'account': account, 'entry': new_id, 'size': sum(f.stat().st_size for f in out)}), 'utf-8')
    log('copy for %s: %d files re-signed and checked, entry %d' % (users[target]['name'], len(out), new_id))
    return new_id, dict(users[target])


def register_copy(lib, entry_id, entry, target, title, files):
    lib = Path(lib)
    meta = lib / 'Transfer-Metadata' / 'metadata.db'
    root_manifest = lib / 'Transfer-Metadata' / 'manifest.json'
    doc = json.loads(root_manifest.read_text('utf-8'))
    db = sqlite3.connect(str(meta))
    try:
        used = {int(k) for k in doc if k.isdigit()} | {r[0] for r in db.execute('SELECT id FROM dir_entry_info_tbl')}
        new_id = max(used | {99999}) + 1
        dest = lib / 'Saves' / target / title
        dest.mkdir(parents=True, exist_ok=True)
        items, total = [], 0
        for it, f in zip(entry['files'], files):
            data = f.read_bytes()
            (dest / it['file']).write_bytes(data)
            path = '/user/home/%s/savedata_prospero/%s/%s' % (target, title, it['file'])
            header = bytearray.fromhex(it['header'])
            if len(header) != 1304 or header[276:1300].split(b'\0', 1)[0].decode() != it['path']:
                raise Fail('resign_failed', 'unexpected transfer header for ' + it['file'])
            struct.pack_into('<I', header, 4, new_id)
            header[276:1300] = bytes(1024)
            header[276:276 + len(path)] = path.encode()
            struct.pack_into('<Q', header, 0x20, len(data))
            struct.pack_into('<Q', header, 0xF0, len(data))
            items.append({'path': path, 'file': it['file'], 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                          'header': header.hex()})
            total += len(data)
        final = bytearray.fromhex(entry['final_header'])
        struct.pack_into('<I', final, 4, new_id)
        new_entry = {'files': items, 'final_header': final.hex()}
        doc[str(new_id)] = new_entry
        tmp = root_manifest.with_name(root_manifest.name + '.copy.tmp')
        tmp.write_text(json.dumps(doc, indent=2) + '\n', 'utf-8')
        os.replace(tmp, root_manifest)
        em = lib / 'Transfer-Metadata' / str(new_id)
        em.mkdir(parents=True, exist_ok=True)
        (em / 'manifest.json').write_text(json.dumps({'entry_id': new_id, 'files': items, str(new_id): new_entry}, indent=2) + '\n', 'utf-8')
    finally:
        db.close()
    entry_row(meta, new_id, target, title, total)
    return new_id


def entry_row(meta, new_id, target, title, total):
    path = '/user/home/%s/savedata_prospero/%s/' % (target, title)
    db = sqlite3.connect(str(meta))
    try:
        rows = [r[0] for r in db.execute('SELECT id FROM dir_entry_info_tbl WHERE target_type = 3 AND lower(path) = lower(?)', (path,))]
        console = [r for r in rows if r != new_id]
        if console:
            db.execute('DELETE FROM dir_entry_info_tbl WHERE id = ?', (new_id,))
        elif not rows:
            db.execute('INSERT INTO dir_entry_info_tbl (id, path, partition, target_type, target_subtype, title_id, content_id, actual_size, '
                       'transfer_size, required_size, required_zone_size) VALUES (?, ?, 1, 3, 0, \'\', \'\', ?, ?, ?, 0)',
                       (new_id, path, total, total, total))
        db.commit()
    finally:
        db.close()


SLOT_RE = re.compile(r'sdimg_(SAVEDATASARC\d+|sce_sdmemory)')


def read_slot(name, top, standalone=False):
    inner = inner_name(name)
    f = top / inner
    if not f.is_file():
        raise Fail('unexpected_save_layout', name)
    sfo = {'_account': None, 'SUBTITLE': inner} if standalone else sfo_fields(top / 'sce_sys' / 'param.sfo')
    data = f.read_bytes()
    info = money.scan(data)
    try:
        ammo = savedit.ammo(savedit.section(data, money.SEC_INV))
    except Exception:
        ammo = []
    return {'file': name, 'inner': inner, 'subtitle': sfo.get('SUBTITLE', ''), 'revision': sfo.get('SAVEDATA_REVISION', b'').hex() if isinstance(sfo.get('SAVEDATA_REVISION'), bytes) else '',
            'dir': str(top), 'account': sfo['_account'], 'items': info['items'], 'ledger': info['ledger'], 'ammo': ammo,
            'size': len(data), 'sizeLimit': savedit.AUTOSAVE_MAX if name == savedit.AUTOSAVE_FILE else None,
            'savedAt': savetimes.from_params(sfo.get('PARAMS')), 'modified': False, 'changes': [], 'applied': None,
            'draftKey': drafts.key_for(name, data)}


CACHE = {}


def slot_by_file(name):
    return next((s for s in STATE['slots'] if s['file'] == name and not s.get('decrypt')), None)


def any_slot(name):
    return next((s for s in STATE['slots'] if s['file'] == name), None)


def ready_slots():
    return [s for s in STATE['slots'] if not s.get('decrypt')]


MM_BASE = {}


def slot_bytes(slot):
    return (Path(slot['dir']) / slot['inner']).read_bytes()


CACHE_BUILDING = {}
_MISSING = object()


def cached(key, fn):
    k = (STATE['session'],) + key
    got = CACHE.get(k, _MISSING)
    if got is not _MISSING:
        return got
    with LOCK:
        building = CACHE_BUILDING.setdefault(k, threading.Lock())
    with building:
        try:
            got = CACHE.get(k, _MISSING)
            if got is _MISSING:
                got = CACHE[k] = fn()
        finally:
            with LOCK:
                CACHE_BUILDING.pop(k, None)
    return got


def is_ps5_session():
    if STATE.get('xboxCloudSession'):
        return False
    plat = STATE.get('platform')
    if not isinstance(plat, dict):
        return True
    return str(plat.get('source') or 'ps5').lower() == 'ps5'


def slot_garage(slot):
    def build():
        import garage
        out = garage.read(slot_bytes(slot))
        out['sizeLimit'] = slot.get('sizeLimit')
        return json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return cached(('garage', slot['file']), build)


ITEM_CATALOG = {}


OUTFIT_ART_EXTS = {'.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
OUTFIT_ART_ORDER = {'.webp': 0, '.png': 1, '.jpg': 2, '.jpeg': 3}
OUTFIT_ART_MAX = 16 * 1024 * 1024
_OUTFIT_ART_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,95}\.(?:webp|png|jpe?g)$', re.IGNORECASE)
_OUTFIT_ART_KEY = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')


def _sniff_image_ext(data):
    if not data or len(data) < 12:
        return None
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    return None


def outfit_art_file(name):
    clean = unquote(name or '')
    if not _OUTFIT_ART_NAME.fullmatch(clean):
        return None
    ext = Path(clean).suffix.lower()
    ctype = OUTFIT_ART_EXTS.get(ext)
    if not ctype:
        return None
    folder = (DATA / 'outfit-art').resolve()
    if not folder.is_dir():
        return None
    target = (folder / clean).resolve()
    if folder not in target.parents or not target.is_file():
        return None
    try:
        st = target.stat()
        if st.st_size <= 0 or st.st_size > OUTFIT_ART_MAX:
            return None
        data = target.read_bytes()
    except OSError:
        return None
    if OUTFIT_ART_EXTS.get(_sniff_image_ext(data) or '') != ctype:
        return None
    return data, ctype


def _completion_label(x):
    if x.get('gym'):
        return 'Gym membership added'
    if x.get('title') or x.get('category') and x.get('n'):
        return 'Challenge completed: ' + str(x.get('category', '')).capitalize()
    if 'added' in x and x.get('group'):
        return 'Compendium: %s added' % x['group']
    if x.get('step') == 'compendium_vehicles':
        return 'Vehicle compendium'
    if 'score' in str(x.get('step', '')):
        return 'Challenge progress kept in step'
    return str(x.get('category') or x.get('feature') or 'Change')


def summarize(plog):
    out = []
    overall = None
    for x in plog:
        w = x.get('what')
        if w == 'money':
            out.append({'kind': x.get('kind'), 'from': x.get('from'), 'to': x.get('to')})
        elif w == 'ammo':
            out.append({'kind': 'ammo', 'label': '%s (%s)' % (x.get('label') or x['type'] + ' ammo', 'Lucia' if x['inv'] == 0 else 'Jason'),
                        'from': x['from'], 'to': x['to']})
        elif w in ('world', 'raw', 'completion', 'guns', 'items', 'consumables', 'missing_ammo', 'outfits', 'equip', 'garage', 'storyhair', 'tattoos', 'barber'):
            label = str(x.get('label') or _completion_label(x))
            if w == 'completion' and x.get('step') == 'stat' and label in ('100% completion (overall figure)', '100% completion'):
                if overall is None:
                    overall = {'kind': 'stat', 'label': label, 'from': x['from'], 'to': x['to']}
                    out.append(overall)
                else:
                    overall['to'] = x['to']
                continue
            same = next((c for c in out if c.get('kind') == 'stat' and c['label'] == label), None)
            if same and w == 'completion':
                same['count'] = same.get('count', 1) + 1
            else:
                to = x.get('to', ('%s added' % x['added']) if 'added' in x else 'done')
                out.append({'kind': 'stat', 'label': label, 'from': x.get('from', ''), 'to': to})
        elif w == 'stat':
            label = x.get('label') or 'Stat'
            same = next((c for c in out if c.get('kind') == 'stat' and c['label'] == label), None)
            if same:
                same['count'] = same.get('count', 1) + 1
            else:
                out.append({'kind': 'stat', 'label': label, 'from': x['from'], 'to': x['to']})
    return out


RESTORE_HOURS = float(os.environ.get('STANCELAB_RESTORE_HOURS', 6))


def restorable(made, snapshot):
    return (0 <= time.time() - made <= RESTORE_HOURS * 3600 and not (snapshot / 'uploaded').exists()
            and not (snapshot / 'reused-from.txt').exists())


SAVED_EDITS = ('.edits.json', '.changes.json')
SAVED_EDIT_DATE = '.edited-at.txt'


def saved_edits(sess, name):
    def kept(suffix, kind):
        try:
            v = json.loads((sess / 'mod' / (name + suffix)).read_text('utf-8'))
        except (OSError, ValueError):
            return None
        return v if isinstance(v, kind) else None
    return kept(SAVED_EDITS[0], dict), kept(SAVED_EDITS[1], list) or []


def saved_edit_date(sess, name):
    try:
        return savetimes.checked((sess / 'mod' / (name + SAVED_EDIT_DATE)).read_text('ascii').strip())
    except (OSError, UnicodeError):
        return None


def title_copy(lib, title):
    try:
        with closing(sqlite3.connect((Path(lib) / 'Transfer-Metadata' / 'metadata.db').resolve().as_uri() + '?mode=ro', uri=True)) as db:
            info = gtatitles.read(db)
            found = {t for _, _, t in gtatitles.save_entries(db, info['titles'])}
    except (sqlite3.Error, OSError, ValueError):
        return None
    return {'title': title, 'region': gtatitles.region_of(info['content'].get(title)), 'several': len(found | {title}) > 1}


def _session_download_entry(sess):
    lib = sess / 'lib'
    meta = lib / 'Transfer-Metadata' / 'metadata.db'
    if not meta.is_file():
        return None
    try:
        db = sqlite3.connect(meta.as_uri() + '?mode=ro', uri=True)
        try:
            rows = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
            names = {'%08x' % u: n or l or o for u, n, l, o in db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl')}
            titles = gtatitles.read(db)['titles']
        finally:
            db.close()
    except sqlite3.Error:
        return None
    candidates = []
    for entry_id, path in rows:
        parts = path.strip('/').split('/')
        if len(parts) > 2 and parts[-1] in titles and (lib / 'Saves' / parts[2] / parts[-1]).is_dir():
            candidates.append((entry_id, parts[2], parts[-1]))
    selected = sess / 'download-entry.txt'
    if selected.is_file():
        try:
            picked = selected.read_text('utf-8').strip()
        except OSError:
            return None
        candidates = [c for c in candidates if str(c[0]) == picked]
    elif len(candidates) != 1:
        return None
    if not candidates:
        return None
    entry_id, owner, title = candidates[0]
    return entry_id, owner, title, names.get(owner.lower(), 'user')


def _pending_decrypt():
    with LOCK:
        console = dict(STATE['console']) if STATE.get('console') else None
        active = STATE.get('session')
        local_edit = bool(STATE.get('localEdit'))
    if not console or local_edit:
        return None
    sess_root = DATA / 'consoles' / console['hostId'] / 'sessions'
    if not sess_root.is_dir():
        return None
    active_snap = source_snapshot(Path(active)) if active else None
    sessions = sorted(p for p in sess_root.glob('*') if p.is_dir() and re.fullmatch(r'[0-9]{8}-[0-9]{6}', p.name))
    for sess in reversed(sessions):
        try:
            made = time.mktime(time.strptime(sess.name, '%Y%m%d-%H%M%S'))
        except ValueError:
            continue
        if time.time() - made > RESTORE_HOURS * 3600:
            break
        if time.time() < made:
            continue
        if not (sess / 'orig').is_dir():
            continue
        if (sess / 'uploaded').exists() or (sess / 'reused-from.txt').exists():
            return None
        if active_snap and active_snap == sess:
            return None
        found = _session_download_entry(sess)
        if not found:
            continue
        entry_id, owner, title, uname = found
        save_dir = sess / 'lib' / 'Saves' / owner / title
        imgs = transfer_files(save_dir) if save_dir.is_dir() else []
        slot_imgs = [f for f in imgs if SLOT_RE.fullmatch(f.name)]
        if not slot_imgs:
            continue
        def has_copy(f):
            return (sess / 'dec' / f.name).is_dir() and not damaged(f.name, sess / 'dec' / f.name)
        already_ok = sum(1 for f in slot_imgs if has_copy(f))
        if all(has_copy(f) for f in slot_imgs):
            return None
        return {'session': sess, 'date': sess.name, 'entryId': entry_id, 'owner': owner, 'userName': uname,
                'title': title, 'imgs': imgs, 'slotImgs': slot_imgs, 'decryptedCount': already_ok}
    return None


def page_order(names):
    return sorted(sorted(names, reverse=True), key=lambda n: n != savedit.AUTOSAVE_FILE)


def waiting_slot(name):
    return {'file': name, 'inner': inner_name(name), 'subtitle': '', 'revision': '', 'dir': None, 'account': None,
            'items': [], 'ledger': None, 'ammo': [], 'size': None,
            'sizeLimit': savedit.AUTOSAVE_MAX if name == savedit.AUTOSAVE_FILE else None, 'savedAt': None,
            'modified': False, 'changes': [], 'applied': None, 'draftKey': None, 'decrypt': 'waiting'}


def reuse_slot(sess, f, cache):
    dest = sess / 'dec' / f.name
    if dest.is_dir() and not damaged(f.name, dest) and empty_copy(f.name, dest):
        raise Unreadable(f.name, 'empty')
    if dest.is_dir() and not damaged(f.name, dest):
        try:
            return read_slot(f.name, dest)
        except Exception as exc:
            log('Reading the already-decrypted slot failed; retrying the downloaded image: %r' % exc)
    try:
        if slotreuse.cached_dec(cache, f, dest) and not damaged(f.name, dest):
            return read_slot(f.name, dest)
    except Exception as exc:
        log('Reading the cached slot failed; retrying the downloaded image: %r' % exc)
    return None


def decrypt_now(sess, f, cache, progress=True):
    dest = sess / 'dec' / f.name
    if dest.exists():
        shutil.rmtree(dest)
    slot = load_slot(sess, f.name, f, progress=progress)
    try:
        slotreuse.remember_pair(cache, f, Path(slot['dir']), slot['account'])
    except (OSError, ValueError):
        log('Could not cache the decrypted slot.')
    return slot


def prefetch_choice(slots):
    waiting = [s for s in slots if s.get('decrypt') == 'waiting']
    if not waiting:
        return None
    order = page_order([s['file'] for s in slots])
    first = next(s for s in slots if s['file'] == order[0])
    if first.get('decrypt') == 'waiting':
        return first['file']
    if sum(1 for s in slots if not s.get('decrypt')) > 1:
        return None
    ranked = sorted(waiting, key=lambda s: order.index(s['file']))
    return max(ranked, key=lambda s: s.get('savedAt') or '')['file']


def _left_out(f_name, u):
    if u.why == 'empty':
        log('%s: left out, the game hasn\'t saved anything in it yet' % f_name)
    else:
        log('%s: left out, it can\'t be read (%s)' % (f_name, u))


def _decrypt_download(sess, lib, entry_id, owner, uname, title, imgs, reuse_source=None, local_group=False):
    reused = 0
    stage('decrypting')
    by_name = {f.name: f for f in imgs if SLOT_RE.fullmatch(f.name)}
    order = page_order(by_name)
    ready, skipped = {}, []
    backup_bad = False
    cache_of = {n: slotreuse.scope(console_dir(), owner, title, n) for n in order}
    for n in order:
        try:
            got = reuse_slot(sess, by_name[n], cache_of[n])
        except Unreadable as u:
            _left_out(n, u)
            skipped.append(skipped_slot(sess, n, u.why))
            continue
        if got is not None:
            ready[n] = got
            reused += 1
    left_out = {x['file'] for x in skipped}
    if not ready:
        for n in order:
            if n in left_out:
                continue
            try:
                ready[n] = decrypt_now(sess, by_name[n], cache_of[n])
                break
            except Unreadable as u:
                _left_out(n, u)
                skipped.append(skipped_slot(sess, n, u.why))
                left_out.add(n)
                backup_bad = backup_bad or u.backup
    if not ready:
        if skipped:
            whys = {s['why'] for s in skipped}
            bad = 'decrypt_bad_backup' if backup_bad else 'decrypt_bad'
            raise Fail(bad if 'damaged' in whys else 'decrypt_failed' if 'decrypt' in whys
                       else 'save_layout_changed' if 'layout' in whys else 'story_slots_empty',
                       ', '.join(s['file'] for s in skipped))
        raise Fail('no_story_slot')
    slots = list(ready.values()) + [waiting_slot(n) for n in order if n not in ready and n not in left_out]
    slots.sort(key=lambda s: s['file'])
    try:
        savetimes.fill_from_headers(slots + skipped, lib, entry_id)
    except Exception as exc:
        log('Could not read when the saves were written: %r' % exc)
    waiting = len(slots) - len(ready)
    if waiting:
        log('%d of %d saves decrypted; the others are decrypted when you open them' % (len(ready), len(slots)))
    with LOCK:
        STATE['reuseSummary'] = {'decrypted': reused, 'total': len(slots) + len(skipped),
                                 'sourceDate': reuse_source, 'localGroup': bool(local_group)}
        STATE.update(selectionId=secrets.token_hex(12), session=str(sess), user={'id': owner, 'name': uname}, entryId=entry_id, title=title, slots=slots, skipped=skipped,
                     users=ps5_users(lib), readyToUpload=False, fileCount=len(imgs), titleCopy=title_copy(lib, title))
    remember_recovery(None)
    stage('ready')
    nxt = prefetch_choice(slots)
    if nxt:
        request_decrypt(nxt, prefetch=True)


DECRYPT_AT_ONCE = 2
DECRYPTS = {'queue': [], 'workers': 0}


def decrypt_error(e, t0=None):
    if isinstance(e, Fail):
        code, detail = e.code, e.detail
    elif isinstance(e, garlic.NotSignedIn):
        code, detail = 'not_signed_in', ''
    elif isinstance(e, garlic.Cancelled):
        code, detail = 'cancelled', ''
    elif isinstance(e, garlic.GarlicRefused):
        code, detail = GARLIC_REFUSED.get(e.reason, 'internal'), str(e)
    elif isinstance(e, (garlic.Unavailable, garlic.JobTimedOut)):
        code, detail = 'garlic_unavailable', str(e)
    elif isinstance(e, garlic.NetworkError):
        code, detail = 'garlic_unreachable', str(e)
    elif isinstance(e, garlic.JobFailed):
        code, detail = job_failed_code(e) or 'internal', str(e)
    else:
        code, detail = 'internal', repr(e)
    if t0 is not None and code not in CLOCK_KEEPS and garlic.clock_refused_since(t0) is not None:
        code, detail = 'backup_clock', str(garlic.clock_refused_since(t0))
    out = {'code': code, 'detail': scrub(str(detail))[:300]}
    if code in LIMIT_CODES and G.limited():
        out['until'] = round(time.time() + G.limit_left())
    return out


def request_decrypt(name, prefetch=False):
    with LOCK:
        slot = any_slot(name) if STATE.get('session') and not STATE.get('localEdit') else None
        state = slot.get('decrypt') if slot else None
        if state in ('queued', 'running'):
            if state == 'queued' and not prefetch:
                q = DECRYPTS['queue']
                i = next((k for k, it in enumerate(q) if it['file'] == name and it['session'] == STATE['session']), None)
                if i:
                    q.insert(0, q.pop(i))
            return True
        if state not in ('waiting', 'failed'):
            return False
        user = STATE.get('user') or {}
        item = {'session': STATE['session'], 'file': name, 'owner': user.get('id'), 'title': STATE.get('title'),
                'console': str(console_dir()), 'entry': STATE.get('entryId'), 'prefetch': prefetch}
        slot['decrypt'] = 'queued'
        slot.pop('decryptError', None)
        if prefetch:
            DECRYPTS['queue'].append(item)
        else:
            DECRYPTS['queue'].insert(0, item)
        start = DECRYPTS['workers'] < DECRYPT_AT_ONCE
        if start:
            DECRYPTS['workers'] += 1
    if start:
        threading.Thread(target=_decrypt_worker, daemon=True).start()
    return True


def _decrypt_worker():
    while True:
        with LOCK:
            if not DECRYPTS['queue']:
                DECRYPTS['workers'] -= 1
                return
            item = DECRYPTS['queue'].pop(0)
            slot = any_slot(item['file']) if STATE.get('session') == item['session'] else None
            if not slot or slot.get('decrypt') != 'queued':
                continue
            slot['decrypt'] = 'running'
            if JOB['status'] != 'running':
                CANCEL.clear()
        try:
            _decrypt_item(item)
        except Exception as e:
            with LOCK:
                slot = any_slot(item['file']) if STATE.get('session') == item['session'] else None
                if slot is not None and slot.get('decrypt') == 'running':
                    slot.update(decrypt='failed', decryptError={'code': 'internal', 'detail': scrub(repr(e))[:300]})


def _decrypt_item(item):
    sess, name = Path(item['session']), item['file']
    f = sess / 'lib' / 'Saves' / str(item['owner']) / str(item['title']) / name
    log('Decrypting %s (%s)' % (name, 'likely to be opened next' if item['prefetch'] else 'opened on the page'))
    t0 = time.monotonic()
    got = why = error = None
    try:
        cache = slotreuse.scope(Path(item['console']), item['owner'], item['title'], name)
        got = reuse_slot(sess, f, cache)
        if got is None:
            got = decrypt_now(sess, f, cache, progress=False)
    except Unreadable as u:
        _left_out(name, u)
        why = u.why
    except Exception as e:
        error = decrypt_error(e, t0)
        if error['code'] == 'internal':
            log_traceback(e)
        log('Decrypting %s failed: %s %s' % (name, error['code'], error['detail']))
    with LOCK:
        slot = any_slot(name) if STATE.get('session') == item['session'] else None
        if not slot or slot.get('decrypt') != 'running':
            return
        if got is not None:
            if got.get('savedAt') is None:
                got['savedAt'] = slot.get('savedAt')
            STATE['slots'] = [got if s is slot else s for s in STATE['slots']]
        elif why is not None:
            left = skipped_slot(sess, name, why)
            if left.get('savedAt') is None:
                left['savedAt'] = slot.get('savedAt')
            STATE['slots'] = [s for s in STATE['slots'] if s is not slot]
            STATE['skipped'] = sorted((STATE.get('skipped') or []) + [left], key=lambda x: x['file'])
        else:
            slot.update(decrypt='failed', decryptError=error)
    if got is not None:
        log('%s is decrypted' % name)


def job_retry_decrypt():
    if not backend_reachable():
        raise Fail('garlic_unreachable')
    p = _pending_decrypt()
    if not p:
        raise Fail('no_pending_download')
    sess, lib, imgs = p['session'], p['session'] / 'lib', p['imgs']
    log('Retrying decryption of the downloaded save')
    orig = sess / 'orig'
    orig.mkdir(exist_ok=True)
    for f in imgs:
        dst = orig / f.name
        if not dst.is_file():
            shutil.copyfile(f, dst)
    if not (orig / 'hashes.json').is_file():
        (orig / 'hashes.json').write_text(json.dumps({f.name: backup_digest(orig / f.name) for f in imgs}), 'utf-8')
    if not (orig / 'sizes.json').is_file():
        (orig / 'sizes.json').write_text(json.dumps({f.name: f.stat().st_size for f in imgs}), 'utf-8')
    if not (sess / 'download-entry.txt').is_file():
        (sess / 'download-entry.txt').write_text(str(p['entryId']), 'utf-8')
    _decrypt_download(sess, lib, p['entryId'], p['owner'], p['userName'], p['title'], imgs)


def restore_session(selected_session=None):
    sessions = sorted(p for p in (console_dir() / 'sessions').glob('*') if p.is_dir() and re.fullmatch(r'[0-9]{8}-[0-9]{6}', p.name))
    recovery = None
    automatic = not selected_session
    if selected_session and '/' in selected_session:
        recovery = resolve_recovery(selected_session, snapshot_history())
        if not recovery:
            return
        selected_session = source_snapshot(recovery).name
    elif not selected_session:
        recovery = resolve_recovery(active_recovery(), snapshot_history())
        if recovery and not restorable(recovery_made(recovery), source_snapshot(recovery)):
            recovery = None
        if recovery:
            selected_session = source_snapshot(recovery).name
    if selected_session:
        sessions = [s for s in sessions if s.name == selected_session]
    if not sessions:
        return
    sess = sessions[-1]
    try:
        made = time.mktime(time.strptime(sess.name, '%Y%m%d-%H%M%S'))
    except ValueError:
        return
    if automatic and not recovery and not restorable(made, sess):
        return
    if recovery:
        sess = recovery
    lib = sess / 'lib'
    db = sqlite3.connect((lib / 'Transfer-Metadata' / 'metadata.db').as_uri() + '?mode=ro', uri=True)
    try:
        rows = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
        names = {'%08x' % u: n or l or o for u, n, l, o in db.execute('SELECT user_id, user_name, login_id, online_id FROM user_info_tbl')}
        titles = gtatitles.read(db)['titles']
    finally:
        db.close()
    candidates = []
    for entry_id, path in rows:
        parts = path.strip('/').split('/')
        if len(parts) > 2 and parts[-1] in titles and (lib / 'Saves' / parts[2] / parts[-1]).is_dir():
            candidates.append((entry_id, parts[2], parts[-1]))
    selected = sess / 'download-entry.txt'
    if selected.is_file():
        picked = selected.read_text('utf-8').strip()
        candidates = [c for c in candidates if str(c[0]) == picked]
    elif len(candidates) > 1:
        return
    if not candidates:
        return
    entry_id, owner, title = candidates[0]
    slots, skipped = [], []
    for f in sorted((lib / 'Saves' / owner / title).glob('sdimg_*')):
        top = sess / 'dec' / f.name
        if SLOT_RE.fullmatch(f.name) and not top.is_dir():
            slots.append(waiting_slot(f.name))
            continue
        if SLOT_RE.fullmatch(f.name) and top.is_dir():
            why = 'damaged' if damaged(f.name, top) else 'empty' if empty_copy(f.name, top) else None
            if not why:
                try:
                    s = read_slot(f.name, top)
                except Exception:
                    why = 'layout'
            if why:
                skipped.append(skipped_slot(sess, f.name, why))
                continue
            orig = sess / 'orig' / f.name
            pending = encrypt_pending_path(sess, f.name).is_file()
            s['modified'] = pending or orig.is_file() and orig.read_bytes() != f.read_bytes()
            s['recovered'] = (sess / 'before-recovery' / f.name).is_file()
            s['modified'] |= s['recovered']
            if s['modified']:
                made_from = sess / 'mod' / f.name
                s['cloudRisk'] = False if pending else cloud_risk(f, made_from if made_from.is_dir() else top)
            if s['modified']:
                s['applied'], s['changes'] = saved_edits(sess, f.name)
                s['editedAt'] = saved_edit_date(sess, f.name)
            slots.append(s)
    if not any(not s.get('decrypt') for s in slots):
        return
    try:
        savetimes.fill_from_headers(slots + skipped, lib, entry_id)
    except Exception as exc:
        log('Could not read when the saves were written: %r' % exc)
    with LOCK:
        STATE.update(selectionId=secrets.token_hex(12), session=str(sess), user={'id': owner, 'name': names.get(owner.lower(), 'user')}, entryId=entry_id, title=title,
                     slots=slots, skipped=skipped, users=ps5_users(lib), readyToUpload=any(s['modified'] for s in slots),
                     fileCount=len(list((lib / 'Saves' / owner / title).glob('sdimg_*'))), reuseSummary=None,
                     titleCopy=title_copy(lib, title))
    if selected_session:
        remember_recovery(recovery)
    log('restored session ' + sess.name)
    return True


KEY_WAIT = 30
KEY_RETRY_WAIT = 5
KEY_LIMIT_WAIT, KEY_LIMIT_MAX = garlic.RATE_WINDOW, 75
KEY_REFUSED = {'key_disabled': 'key_disabled', 'rate_limited': 'key_rate_limited'}
LIMIT_CODES = ('key_rate_limited', 'garlic_rate_limited')


def download_try(opts):
    p = spawn(['dl_worker', json.dumps(opts)])
    r = {'entries': [], 'users': [], 'nosave': False, 'err': None, 'files': 0, 'chosen': None, 'stage': None}

    def at(s, **kw):
        r['stage'] = s; stage(s, **kw)
    at('connecting')
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith('[file] saved'):
            r['files'] += 1
            with LOCK:
                JOB['progress'] = {'files': r['files']}
            log('saved file %d' % r['files']); continue
        try:
            ev = json.loads(line)
        except ValueError:
            if line and not line.startswith(('[ddp]', 'host-', 'device-', 'system-', '[file]')):
                log(line)
            continue
        t = ev.get('type')
        if t == 'powerRequired':
            at('need_power', needPower=True)
        elif t == 'status' and ev.get('step') == 3:
            at('reading_list', needPower=False)
        elif t == 'status' and ev.get('step') == 4:
            at('downloading', needPower=False)
        elif t == 'entries':
            r['entries'], r['users'] = ev['entries'], ev.get('users') or []
        elif t == 'accounts':
            CHOICE['owner'] = CHOICE['title'] = None; CHOICE['event'].clear()
            at('choose_account', accounts=ev.get('accounts') or [])
            while not CHOICE['event'].wait(0.5):
                if p.poll() is not None:
                    break
            if p.poll() is not None or not CHOICE['owner']:
                raise Fail('download_failed', 'cancelled while choosing the account')
            p.stdin.write(json.dumps({'owner': CHOICE['owner'], 'title': CHOICE['title']}) + '\n'); p.stdin.flush()
            at('downloading', accounts=None)
        elif t == 'reused':
            r.setdefault('reusedEntries', []).append(ev['entryId'])
            r.setdefault('reuseDates', {})[ev['entryId']] = ev.get('sourceDate')
        elif t == 'owner':
            r['chosen'], r['chosenTitle'] = ev.get('owner'), ev.get('title')
        elif t == 'nosave':
            r['nosave'] = True
        elif t == 'error':
            r['err'] = ev.get('message')
        elif t == 'log':
            msg = ev.get('message') or ''
            log('Encrypted channel: open' if msg.startswith('Encrypted channel:') else msg)
    p.wait()
    return r


def download_error(err, reached, late, refused=None):
    if refused in KEY_REFUSED:
        return KEY_REFUSED[refused]
    m = err.lower()
    if 'rejected' in m:
        return 'console_rejected'
    if reached == 'need_power' and (m.startswith(('eoferror', 'connectionreseterror', 'connectionabortederror', 'brokenpipeerror'))
                                    or 'connection closed' in m):
        return 'power_closed'
    if 'timed out' not in m and 'timeout' not in m:
        return 'download_failed'
    if reached == 'need_power':
        return 'power_timeout'
    return 'key_timeout' if late else 'console_timeout'


def pause(seconds):
    end = time.monotonic() + seconds
    try:
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return False
            with LOCK:
                JOB['wait'] = math.ceil(left)
            if CANCEL.wait(min(1.0, left)):
                return True
    finally:
        with LOCK:
            JOB['wait'] = None


def chosen_entry(entries, owner, title):
    if owner:
        found = [x for x in entries if x['owner'].lower() == owner.lower() and (not title or x['title'] == title)]
    else:
        found = list(entries)
    if len(found) != 1:
        raise Fail('download_failed', 'the chosen save is not in the download')
    return found[0]


def job_download(reuse=False):
    c = STATE['console']
    if not STATE['paired']:
        raise Fail('not_paired')
    if not backend_reachable():
        raise Fail('garlic_unreachable')
    timestamp = time.time()
    while True:
        sess = (console_dir() / 'sessions') / time.strftime('%Y%m%d-%H%M%S', time.localtime(timestamp))
        try:
            sess.mkdir(parents=True)
            break
        except FileExistsError:
            timestamp += 1
    lib = sess / 'lib'
    lib.mkdir()
    keys = relay()
    opts = {'oracleHost': '127.0.0.1', 'oraclePort': keys.port, 'clientHost': c['host'], 'output': str(lib), 'interface': '',
            'hostId': c['hostId'], 'systemVersion': c['firmware'], 'hardware': 0, 'approvalPrefixPath': str(prefix_path()),
            'waitForSelection': True, 'reuseDownloads': reuse, 'titles': GTA_TITLES}
    for first in (True, False):
        t0 = time.monotonic()
        r = download_try(opts)
        if not r['err']:
            break
        tried = keys.derivations.since(t0)
        late = [d for d in tried if d.late(KEY_WAIT)]
        for d in late:
            line = d.report_unanswered()
            if line:
                log(line)
        refused = why = None; detail = r['err']
        for d in tried:
            w = d.reason()
            if w in KEY_REFUSED:
                refused, why, detail = d, w, d.summary()
                break
        code = download_error(r['err'], r['stage'], late, why)
        again = first and r['stage'] == 'connecting' and not (r['files'] or r['entries'])
        if again and code == 'key_timeout':
            log('The key service was slow, trying again')
            stage('key_retry')
            wait = KEY_RETRY_WAIT
        elif again and code == 'key_rate_limited' and (refused.limit_left(KEY_LIMIT_WAIT) or 0) <= KEY_LIMIT_MAX:
            left = refused.limit_left(KEY_LIMIT_WAIT)
            wait = min(KEY_LIMIT_WAIT if left is None else left, KEY_LIMIT_MAX)
            log('GarlicSaves is limiting requests, trying again in %d s' % math.ceil(wait))
            stage('key_rate_wait')
        else:
            raise Fail(code, detail)
        if pause(wait):
            raise Fail(code, detail)
    entries, users, chosen = r['entries'], r['users'], r['chosen']
    if r['nosave'] or not entries:
        raise Fail('no_gta_save')
    e = chosen_entry(entries, chosen, r.get('chosenTitle')); owner = e['owner']
    uname = next((u['name'] for u in users if u['id'].lower() == owner.lower()), 'user')
    save_dir = lib / 'Saves' / owner / e['title']
    imgs = transfer_files(save_dir) if save_dir.is_dir() else []
    if not imgs:
        raise Fail('download_failed', 'no files')
    (sess / 'orig').mkdir()
    for f in imgs:
        shutil.copyfile(f, sess / 'orig' / f.name)
    (sess / 'orig/hashes.json').write_text(json.dumps({f.name: backup_digest(sess / 'orig' / f.name) for f in imgs}), 'utf-8')
    (sess / 'orig' / 'sizes.json').write_text(json.dumps({f.name: f.stat().st_size for f in imgs}), 'utf-8')
    (sess / 'download-entry.txt').write_text(str(e['id']), 'utf-8')
    try:
        if e['id'] not in r.get('reusedEntries', []):
            slotreuse.remember_download(sess, e['id'], owner, e['title'])
        else:
            (sess / 'reused-from.txt').write_text(r['reuseDates'][e['id']], 'ascii')
    except (OSError, ValueError, KeyError, sqlite3.Error):
        log('This download has no reusable metadata snapshot.')
    _decrypt_download(sess, lib, e['id'], owner, uname, e['title'], imgs,
                      reuse_source=r.get('reuseDates', {}).get(e['id']),
                      local_group=e['id'] in r.get('reusedEntries', []))


def choose_account(owner, title=None):
    with LOCK:
        if JOB['status'] != 'running' or JOB['stage'] != 'choose_account':
            raise Fail('bad_request')
        if title is not None and not isinstance(title, str):
            raise Fail('bad_request')
        found = [a for a in JOB['accounts'] or [] if str(a.get('id')).lower() == str(owner or '').lower()
                 and (title is None or a.get('title') == title)]
        if len(found) != 1:
            raise Fail('bad_request')
        CHOICE['owner'], CHOICE['title'] = str(found[0]['id']), found[0].get('title')
    CHOICE['event'].set()


def patch_edits(body):
    if not isinstance(body, dict):
        raise ValueError('edits must be an object')
    if body.get('garage') is not None and not isinstance(body['garage'], dict):
        raise ValueError('garage must be an object')
    return {'garage': body['garage']} if body.get('garage') else {}


ENCRYPT_AT_ONCE = 2


def job_patch_many(items):
    if len(items) == 1:
        return _patch_one_of_many(items)
    done, local, too_big, failure = [], False, None, None

    def where(e, n, slot_file):
        return Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save %d of %d: %s)' % (n, len(items), slot_file),
                    e.part, e.field, slot_file)
    for n, (slot_file, edits) in enumerate(items, 1):
        stage('patching', slotFile=slot_file, slotIndex=n, slotCount=len(items))
        try:
            ready = patch_prepare(slot_file, edits)
            if ready is None:
                local = True
            else:
                patch_finish(ready)
        except Fail as e:
            if e.code == 'no_change':
                continue
            f = where(e, n, slot_file)
            if e.code == 'save_autosave_too_big':
                log('The Autosave would get too big, so its edits were not saved; the other saves go on.')
                too_big = f
                continue
            failure = f
            break
        done.append(slot_file)
    if local:
        xbox_sync()
    if failure is not None:
        raise failure
    if too_big:
        stage('ready_to_upload' if done else 'patching', slotFile=None, slotIndex=None)
        raise too_big
    if not done:
        raise Fail('no_change')
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def _patch_one_of_many(items):
    (slot_file, edits), = items
    stage('patching', slotFile=slot_file, slotIndex=1, slotCount=1)
    try:
        ready = patch_prepare(slot_file, edits)
    except Fail as e:
        if e.code == 'no_change':
            raise Fail('no_change')
        raise Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save 1 of 1: %s)' % slot_file, e.part, e.field, slot_file)
    if ready is None:
        xbox_sync()
    else:
        try:
            patch_finish(ready)
        except Fail as e:
            raise Fail(e.code, (e.detail + ' ' if e.detail else '') + '(save 1 of 1: %s)' % slot_file, e.part, e.field, slot_file)
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def job_patch(slot_file, edits):
    ready = patch_prepare(slot_file, edits)
    if ready is None:
        xbox_sync()
        return
    patch_finish(ready)
    stage('ready_to_upload')


def patch_prepare(slot_file, edits):
    sess = Path(STATE['session'])
    slot = slot_by_file(slot_file)
    if not slot:
        raise Fail('bad_slot')
    if (edits.get('completion') or {}).get('sidemissions') and not is_ps5_session():
        raise Fail('save_ps5_only', 'recording optional tasks is offered on PS5 saves only')
    stage('patching')
    src = Path(slot['dir']) / slot['inner']
    try:
        data, plog = savedit.apply(src.read_bytes(), edits)
    except money.SaveError as e:
        raise Fail('save_' + str(e), str(getattr(e, 'detail', '') or ''),
                   getattr(e, 'part', None), getattr(e, 'field', None))
    for x in plog:
        if x.get('skippedPicks'):
            log('Skipped: %s' % x['label'])
    if not plog:
        raise Fail('no_change')
    if slot['file'] == savedit.AUTOSAVE_FILE and len(data) > savedit.AUTOSAVE_MAX:
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(data), savedit.AUTOSAVE_MAX), slot=slot['file'])
    if STATE.get('localEdit'):
        folder = sess / 'edited'
        folder.mkdir(exist_ok=True)
        tmp = folder / 'pending.tmp'
        data = money.repad(data)
        tmp.write_bytes(data)
        os.replace(tmp, folder / slot['inner'])
        with LOCK:
            slot.update(modified=True, applied=edits, changes=summarize(plog))
            enc_refresh()
        stage('local_saved')
        return None
    mod = sess / 'mod' / Path(slot['dir']).name
    if mod.exists():
        shutil.rmtree(mod)
    shutil.copytree(slot['dir'], mod)
    (mod / slot['inner']).write_bytes(data)
    dated = date_edited(mod, slot['file'])
    if slot['file'] == savedit.AUTOSAVE_FILE:
        log('This is the Autosave: start the game with Continue and load nothing else first, or the game autosaves over '
            'these edits. A manual save keeps them for sure.')
    return {'slot': slot, 'mod': mod, 'edits': edits, 'plog': plog, 'dated': dated}


def date_edited(mod, name):
    path = mod / 'chives.dat'
    try:
        out, when = encsave.newer_chives(path.read_bytes())
    except (OSError, encsave.EncSaveError) as e:
        log('Could not date the edited save %s now (%s); it keeps the time of the save it came from.'
            % (name, getattr(e, 'detail', None) or type(e).__name__))
        return None
    path.write_bytes(out)
    log('Edited save %s dated %s, so the game lists it as the newest save.' % (name, savetimes.iso(when) or when))
    return when


ENCRYPT_PENDING = '.encrypt-pending'


def encrypt_pending_path(sess, name):
    return sess / 'mod' / (name + ENCRYPT_PENDING)


def prepare_encrypt(mod, slot):
    make_room(mod, slot['inner'])
    normalize_allocation(mod, slot['file'])


def mark_encrypt(sess, slot):
    path = encrypt_pending_path(sess, slot['file'])
    path.parent.mkdir(exist_ok=True)
    path.write_text('1', 'ascii')


def job_copy_slot(src_file, dst_file):
    # Copy to another slot (owner, 20 Dec 2026): the save of one slot, with its edits, into another slot of the same PS5
    # download. The copy keeps the target slot's own container (its header names that slot), so it is sent back like an
    # edit of that slot. Experimental: not tested in game.
    if STATE.get('localEdit'):
        raise Fail('bad_request', 'an opened file has one slot')
    src = slot_by_file(src_file)
    if src and src['file'] != savedit.AUTOSAVE_FILE and dst_file == 'new':
        stage('patching', slotFile=None)
        dst_file = make_new_slot(src)
    if not src or not any_slot(dst_file) or src_file == dst_file:
        raise Fail('bad_slot')
    if savedit.AUTOSAVE_FILE in (src['file'], dst_file):
        raise Fail('bad_slot', 'the Autosave is not copied')
    if not slot_by_file(dst_file):          # on the PS5 but not decrypted yet: open it first, it is the copy's container
        stage('decrypting', slotFile=dst_file)
        request_decrypt(dst_file)
        until = time.time() + 600
        while not slot_by_file(dst_file):
            sl = any_slot(dst_file) or {}
            if sl.get('decrypt') == 'failed':
                e = sl.get('decryptError') or {}
                raise Fail(e.get('code') or 'decrypt_failed', e.get('detail') or 'the target slot could not be opened')
            if time.time() > until:
                raise Fail('decrypt_failed', 'the target slot took too long to open')
            time.sleep(1)
    dst = slot_by_file(dst_file)
    stage('patching', slotFile=dst['file'])
    sess = Path(STATE['session'])
    edited = sess / 'mod' / Path(src['dir']).name / src['inner']
    data = edited.read_bytes() if src.get('modified') and edited.is_file() else (Path(src['dir']) / src['inner']).read_bytes()
    mod = sess / 'mod' / Path(dst['dir']).name
    if mod.exists():
        shutil.rmtree(mod)
    shutil.copytree(dst['dir'], mod)
    (mod / dst['inner']).write_bytes(data)
    dated = date_edited(mod, dst['file'])
    label = 'Copied from %s' % ('Slot %d' % (int(src['inner'][4:]) + 1) if src['inner'].startswith('SARC') else src['file'])
    patch_finish({'slot': dst, 'mod': mod, 'edits': {'copiedFrom': src['file']}, 'dated': dated,
                  'plog': [{'what': 'raw', 'label': label}]})
    log('%s copied into %s.' % (src['file'], dst['file']))
    stage('ready_to_upload', slotFile=None, newSlot=dst['file'])


# Copy to a new slot (owner, 20 Dec 2026): the next slot the PS5 has no save in, made from the copied slot's own folder.
# The folder name lives in chives.json, param.sfo (SAVEDATA_DIRECTORY, fixed length) and the container header in
# chives.dat (slot name and index); the transfer list gets the copied file's record with the new path (its size and
# checksum are worked out again before the upload). Added slots have no original backup: added-slots.json lists them.
ADDED_SLOTS = 'added-slots.json'
STORY_SLOTS = 15


def added_slots(sess):
    try:
        return set(json.loads((Path(sess) / ADDED_SLOTS).read_text('utf-8')))
    except (OSError, ValueError, TypeError):
        return set()


def _transfer_entry(lib, entry_id):
    from poc.dt_layout import read_manifest_entry
    _, entry = read_manifest_entry(lib, entry_id)
    return entry


def next_free_slot():
    sess = Path(STATE['session'])
    taken = {s['file'] for s in STATE['slots']}
    try:
        taken |= {r['file'] for r in _transfer_entry(sess / 'lib', STATE['entryId'])['files']}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return next((n for n in ('sdimg_SAVEDATASARC%04d' % i for i in range(STORY_SLOTS)) if n not in taken), None)


def make_new_slot(src):
    sess, lib = Path(STATE['session']), Path(STATE['session']) / 'lib'
    name = next_free_slot()
    if not name:
        raise Fail('no_free_slot', 'all %d story slots on this PS5 hold a save' % STORY_SLOTS)
    old, new = src['inner'], inner_name(name)
    top = sess / 'dec' / name
    if top.exists():
        shutil.rmtree(top)
    shutil.copytree(src['dir'], top)
    (top / old).rename(top / new)
    cj = top / 'chives.json'
    cj.write_text(cj.read_text('utf-8').replace('SAVEDATA' + old, 'SAVEDATA' + new).replace('"' + old + '"', '"' + new + '"')
                  .replace('/' + old + '"', '/' + new + '"'), 'utf-8')
    sfo = top / 'sce_sys' / 'param.sfo'
    raw = sfo.read_bytes()
    if raw.count(('SAVEDATA' + old).encode()) != 1:
        raise Fail('save_layout_changed', 'param.sfo does not name its folder once')
    sfo.write_bytes(raw.replace(('SAVEDATA' + old).encode(), ('SAVEDATA' + new).encode()))
    chives = bytearray((top / 'chives.dat').read_bytes())
    where = encsave._slayer_asav(bytes(chives))
    if where is None:
        raise Fail('save_layout_changed', 'chives.dat holds no save container')
    at = where[0]
    chives[at:at + xboxsave.HDR] = platforms.retarget(bytes(chives[at:at + xboxsave.HDR]), new)
    (top / 'chives.dat').write_bytes(bytes(chives))
    # the transfer list: the copied file's record, renamed; its image is a stand-in until the encrypt replaces it
    from poc.dt_metadata import persist_manifest_entry
    entry = _transfer_entry(lib, STATE['entryId'])
    row = next((r for r in entry['files'] if r['file'] == src['file']), None)
    if row is None:
        raise Fail('save_layout_changed', 'the copied slot is not in the transfer list')
    path = row['path'][:-len(src['file'])] + name
    head = bytearray.fromhex(row['header'])
    if len(path.encode()) >= 1300 - 276:
        raise Fail('save_layout_changed', 'path too long')
    head[276:1300] = path.encode().ljust(1024, b'\0')
    live = lib / 'Saves' / STATE['user']['id'] / STATE['title']
    shutil.copyfile(live / src['file'], live / name)
    entry['files'] = [r for r in entry['files'] if r['file'] != name] + [dict(row, file=name, path=path, header=head.hex())]
    persist_manifest_entry(lib, int(STATE['entryId']), entry)
    added = added_slots(sess) | {name}
    (sess / ADDED_SLOTS).write_text(json.dumps(sorted(added)), 'utf-8')
    slot = read_slot(name, top)
    with LOCK:
        STATE['slots'] = sorted(STATE['slots'] + [slot], key=lambda x: (x['file'] == savedit.AUTOSAVE_FILE, x['file']))
    log('New slot %s made from %s (experimental).' % (name, src['file']))
    return name


def drop_added_slot(sess, name):
    from poc.dt_metadata import persist_manifest_entry
    lib = sess / 'lib'
    entry = _transfer_entry(lib, STATE['entryId'])
    entry['files'] = [r for r in entry['files'] if r['file'] != name]
    persist_manifest_entry(lib, int(STATE['entryId']), entry)
    (lib / 'Saves' / STATE['user']['id'] / STATE['title'] / name).unlink(missing_ok=True)
    for d in (sess / 'dec' / name, sess / 'mod' / name):
        shutil.rmtree(d, ignore_errors=True)
    for suffix in (*SAVED_EDITS, SAVED_EDIT_DATE, ENCRYPT_PENDING, '.zip'):
        (sess / 'mod' / (name + suffix)).unlink(missing_ok=True)
    (sess / ADDED_SLOTS).write_text(json.dumps(sorted(added_slots(sess) - {name})), 'utf-8')
    with LOCK:
        STATE['slots'] = [x for x in STATE['slots'] if x['file'] != name]


def patch_finish(ready):
    sess, slot, edits = Path(STATE['session']), ready['slot'], ready['edits']
    prepare_encrypt(ready['mod'], slot)
    mark_encrypt(sess, slot)
    changes = summarize(ready['plog'])
    for suffix, kept in zip(SAVED_EDITS, (edits, changes)):
        (sess / 'mod' / (slot['file'] + suffix)).write_text(json.dumps(kept), 'utf-8')
    edited_at = savetimes.iso(ready.get('dated'))
    date_path = sess / 'mod' / (slot['file'] + SAVED_EDIT_DATE)
    if edited_at:
        date_path.write_text(edited_at, 'ascii')
    else:
        date_path.unlink(missing_ok=True)
    with LOCK:
        slot['modified'] = True; slot['applied'] = edits; slot['changes'] = changes
        slot['editedAt'] = edited_at
        slot['cloudRisk'] = False
        STATE['readyToUpload'] = True


LOCAL_PREVIOUS = {}
SAVED_AT = 'saved-at.txt'
SESSION_FIELDS = ('session', 'slots', 'user', 'users', 'title', 'fileCount', 'selectionId',
                  'entryId', 'readyToUpload', 'skipped', 'reuseSummary', 'platform', 'encrypted', 'titleCopy')


def open_decrypted(filename, data, subtitle='', platform=None, saved_at=None, encrypted=None, in_job=False):
    if not re.fullmatch(r'SARC[0-9]{4}|memory\.dat', filename):
        raise Fail('invalid_recovery_file')
    validate_recovery(data)
    opened = data
    if len(data) - len(data.rstrip(b'\0')) > 17:
        data = money.repad(data)
    name = 'sdimg_sce_sdmemory' if filename == 'memory.dat' else 'sdimg_SAVEDATA' + filename
    with LOCK:
        if (JOB['status'] == 'running' and not in_job) or STATE.get('localEdit'):
            raise Fail('busy')
        dest = DATA / 'decrypted-edits' / secrets.token_hex(12)
        folder = dest / 'dec' / name
        folder.mkdir(parents=True)
        (folder / filename).write_bytes(data)
        slot = read_slot(name, folder, standalone=True)
        if subtitle:
            slot['subtitle'] = subtitle
        slot['savedAt'] = savetimes.checked(saved_at)
        if slot['savedAt']:
            try:
                (dest / SAVED_AT).write_text(slot['savedAt'], 'ascii')
            except OSError:
                pass
        public = platform_keep(dest, filename, opened, platform) if platform else None
        enc = None
        if encrypted is not None:
            shutil.copytree(encrypted, dest / ENC_DIR, ignore=shutil.ignore_patterns(*ENC_TRANSIENT))
            enc = enc_public(dest)
        LOCAL_PREVIOUS.update({key: STATE.get(key) for key in SESSION_FIELDS})
        STATE.update(localEdit=True, session=str(dest), slots=[slot], user=None, users=[], title=None, fileCount=1,
                     selectionId=secrets.token_hex(12), entryId=None, readyToUpload=False, skipped=[], reuseSummary=None,
                     platform=public, encrypted=enc, titleCopy=None)
        CACHE.clear()


def offline_backups():
    sessions = {}
    for path in (DATA / 'consoles').glob('*/sessions/*'):
        device = path.parent.parent.name
        if (re.fullmatch(r'[0-9a-fA-F]{12}', device) and re.fullmatch(r'\d{8}-\d{6}', path.name)
                and (path / 'dec').is_dir() and (path / 'orig').is_dir()):
            sessions[device + '/' + path.name] = path
    return sessions


def _resolve_offline_recovery(key):
    if not isinstance(key, str) or not re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', key):
        return None
    device, date, rec_id = key.split('/')
    base = offline_backups().get(device + '/' + date)
    return next((p for p in recovery_copies(base) if p.name == rec_id), None) if base else None


def local_edit_files():
    entries = []
    for f in (DATA / 'decrypted-edits').glob('*/edited/*'):
        if re.fullmatch(r'SARC[0-9]{4}|memory\.dat', f.name) and re.fullmatch('[0-9a-f]{24}', f.parents[1].name):
            try:
                source = json.loads((f.parents[1] / 'platform' / 'info.json').read_text('utf-8')).get('source')
            except (OSError, ValueError, AttributeError):
                source = None
            try:
                saved = savetimes.checked((f.parents[1] / SAVED_AT).read_text('ascii').strip())
            except (OSError, ValueError):
                saved = None
            entries.append({'id': f.parents[1].name, 'name': f.name, 'modified': int(f.stat().st_mtime),
                            'platform': source if source in ('ps5', 'xbox', 'victory', 'whiplash', 'pcport') else None, 'savedAt': saved,
                            'encrypted': (f.parents[1] / ENC_DIR / 'info.json').is_file()})
    return sorted(entries, key=lambda e: e['modified'], reverse=True)


def close_decrypted(selection):
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        if not STATE.get('localEdit') or selection != STATE['selectionId']:
            raise Fail('selection_changed')
        if STATE.get('xboxCloudSession'):
            xbox_cloud().leave_editor()
            return
        STATE.update(LOCAL_PREVIOUS, localEdit=False)
        LOCAL_PREVIOUS.clear()
        STATE['selectionId'] = secrets.token_hex(12)
        CACHE.clear()


def _clear_session_fields(target):
    target.update(session=None, slots=[], skipped=[], readyToUpload=False, user=None, entryId=None,
                  title=None, fileCount=0, reuseSummary=None, selectionId=secrets.token_hex(12), titleCopy=None)


def _inside(target, root):
    try:
        rel = target.relative_to(root)
        p = root
        for part in rel.parts:
            p = p / part
            if p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction()):
                return False
        real, top = target.resolve(), root.resolve()
        return real != top and real.is_relative_to(top) and real.is_dir()
    except (OSError, ValueError):
        return False


def delete_local_item(kind, item_id):
    if kind not in ('edited', 'download', 'recovery') or not isinstance(item_id, str):
        raise Fail('bad_slot')
    with LOCK:
        if JOB['status'] == 'running':
            raise Fail('busy')
        device_dir = None
        if kind == 'edited':
            if not re.fullmatch(r'[0-9a-f]{24}', item_id) or not any(e['id'] == item_id for e in local_edit_files()):
                raise Fail('bad_slot')
            root = (DATA / 'decrypted-edits').resolve()
            target = DATA / 'decrypted-edits' / item_id
            if target.is_symlink() or not target.is_dir() or target.resolve().parent != root:
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if STATE.get('localEdit') and STATE.get('session') and Path(STATE['session']).resolve() == target_res:
                STATE.update(LOCAL_PREVIOUS, localEdit=False)
                LOCAL_PREVIOUS.clear()
                STATE['selectionId'] = secrets.token_hex(12)
                CACHE.clear()
        elif kind == 'download':
            target = None
            if STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}', item_id):
                target = snapshot_history().get(item_id)
                device_dir = console_dir()
            elif re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}', item_id):
                target = offline_backups().get(item_id)
                device_dir = target.parent.parent if target else None
            if target is None or target.is_symlink() or target.resolve().parent != (device_dir / 'sessions').resolve():
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if not STATE.get('localEdit') and STATE.get('session') and source_snapshot(Path(STATE['session'])).resolve() == target_res:
                _clear_session_fields(STATE)
                JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                           error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                CACHE.clear()
            elif STATE.get('localEdit') and LOCAL_PREVIOUS.get('session') and source_snapshot(Path(LOCAL_PREVIOUS['session'])).resolve() == target_res:
                _clear_session_fields(LOCAL_PREVIOUS)
            ptr = device_dir / 'active-recovery.txt'
            try:
                if ptr.is_file() and ptr.read_text('ascii').strip().startswith(target.name + '/'):
                    ptr.unlink(missing_ok=True)
            except (OSError, UnicodeError):
                pass
        else:
            target = None
            if STATE.get('console') and re.fullmatch(r'[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', item_id):
                target = resolve_recovery(item_id, snapshot_history())
                device_dir = console_dir()
            elif re.fullmatch(r'[0-9a-fA-F]{12}/[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', item_id):
                target = _resolve_offline_recovery(item_id)
                device_dir = source_snapshot(target).parent.parent if target else None
            if target is None or target.is_symlink() or target.resolve().parent != (source_snapshot(target) / 'recoveries').resolve():
                raise Fail('bad_slot')
            if not _inside(target, DATA / ('decrypted-edits' if kind == 'edited' else 'consoles')):
                raise Fail('bad_slot')
            target_res = target.resolve()
            if not STATE.get('localEdit') and STATE.get('session') and Path(STATE['session']).resolve() == target_res:
                _clear_session_fields(STATE)
                JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                           error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                CACHE.clear()
            elif STATE.get('localEdit') and LOCAL_PREVIOUS.get('session') and Path(LOCAL_PREVIOUS['session']).resolve() == target_res:
                _clear_session_fields(LOCAL_PREVIOUS)
            ptr = device_dir / 'active-recovery.txt'
            try:
                if ptr.is_file() and ptr.read_text('ascii').strip() == recovery_key(target):
                    ptr.unlink(missing_ok=True)
            except (OSError, UnicodeError):
                pass
        try:
            shutil.rmtree(target)
        except OSError as exc:
            raise Fail('delete_failed', str(exc)) from exc


def local_result(slot):
    output = Path(STATE['session']) / 'edited' / slot['inner']
    return output if output.exists() else Path(slot['dir']) / slot['inner']


def make_room(mod, inner):
    path = mod / 'chives.dat'
    try:
        chives, jsav = path.read_bytes(), (mod / inner).read_bytes()
        out, before, after = encsave.roomy_chives(chives, jsav, inner)
    except (OSError, ValueError, struct.error, xboxsave.XboxSaveError):
        return
    if out != chives:
        path.write_bytes(out)
        log('Re-pack room: the save file of %s goes from %d to %d bytes.' % (mod.name, before, after))


def image_size_note(sess, name, out):
    try:
        want, got = (source_snapshot(sess) / 'orig' / name).stat().st_size, out.stat().st_size
    except OSError:
        return
    if got != want:
        log('Encrypted image size: %s is %d bytes, the downloaded image and its param.sfo say %d.' % (name, got, want))


def resign_allocation_check(top, probe):
    try:
        report = encsave.check_allocation(str(top))
    except encsave.EncSaveError as e:
        log('Image allocation of %s: refused (%s).' % (probe.name, e.detail))
        raise Fail(e.code, e.detail)
    log(encsave.allocation_line(probe.name, report))
    if report['status'] in ('ok', 'repair', 'mismatch'):
        declared = (report['savedata'] + report['system']) * encsave.PFS_BLOCK
        if probe.stat().st_size != declared:
            log('Image allocation of %s: the re-signed copy is %d bytes, its param.sfo declares %d; a PS Plus cloud copy '
                'of it may not download back (CE-100028-1).' % (probe.name, probe.stat().st_size, declared))


def normalize_allocation(mod, name):
    try:
        report = encsave.normalize_allocation(str(mod))
    except encsave.EncSaveError as e:
        log('Image allocation of %s: refused (%s).' % (name, e.detail))
        raise Fail(e.code, e.detail)
    except (OSError, ValueError) as e:
        raise Fail('enc_bad_layout', '%s: %s' % (name, type(e).__name__))
    log(encsave.allocation_line(name, report))
    return report


def allocation_warning(path, report, name=None):
    try:
        warning = encsave.check_allocation_result(str(path), report)
    except encsave.EncSaveError as e:
        if name:
            log('Image allocation of %s: the encrypted image is refused (%s).' % (name, e.detail))
        raise Fail(e.code, e.detail)
    if warning and name:
        log('Image allocation of %s: %s; sent as it is, but a PS Plus cloud copy of it may not download back '
            '(CE-100028-1).' % (name, warning))
    return warning


def cloud_risk(image, folder):
    try:
        report = encsave.check_allocation(str(folder))
        return bool(encsave.check_allocation_result(str(image), report)) if report['status'] != 'repair' else False
    except (encsave.EncSaveError, OSError, ValueError):
        return False


def encrypt_and_import(sess, slot, mod):
    return import_slot(sess, slot, encrypt_slot(sess, slot, mod))


def crypto_kw(key, op, check=None, progress=True):
    since = time.time()
    if not progress:
        fn = getattr(getattr(W, op, None), '__func__', None)
        own = isinstance(W, garlic.FailoverGarlic) and fn is getattr(garlic.FailoverGarlic, op)
        return {'check': check} if own and check is not None else {}

    def tell(info):
        service = info.get('service') or 'garlic'
        fb = getattr(_garlic_side(), 'fallback', None)
        if OWN is not None and service in ('backup', 'both') and fb is OWN:
            service = {'backup': 'worker', 'both': 'bothWorker'}[service]
        with LOCK:
            if JOB.get('status') != 'running':
                return
            by = getattr(fb, 'SERVICE', None) if service in ('backup', 'both') else None
            JOB.setdefault('crypto', {})[key] = {
                'op': op, 'service': service, 'by': by, 'status': info.get('status'),
                'position': info.get('position'), 'eta': info.get('eta'), 'since': since}
    kw = {}
    fn = getattr(getattr(W, op, None), '__func__', None)
    if isinstance(W, garlic.FailoverGarlic) and fn is getattr(garlic.FailoverGarlic, op):
        kw['on_progress'] = tell
        if check is not None:
            kw['check'] = check
    elif isinstance(W, garlic.Garlic) and fn is getattr(garlic.Garlic, op):
        kw['on_progress'] = lambda info: tell(dict(info, service='garlic'))
    tell({'service': 'garlic', 'status': 'sending'})
    return kw


def crypto_end(key):
    with LOCK:
        (JOB.get('crypto') or {}).pop(key, None)


def encrypt_slot(sess, slot, mod, announce=True):
    make_room(mod, slot['inner'])

    alloc = normalize_allocation(mod, slot['file'])
    cache = slotreuse.scope(console_dir(), STATE['user']['id'], STATE['title'], slot['file'])
    try:
        saved = slotreuse.cached_image(cache, mod, slot['account'])
    except (OSError, ValueError):
        saved = None
    if saved:
        try:
            stale = allocation_warning(saved, alloc)
        except Fail:
            stale = True
        if stale:
            log('The packaged slot cached for %s is not the size its param.sfo declares; encrypting it again.' % slot['file'])
            saved = None
    if saved:
        slot['cloudRisk'] = False
        return {'path': Path(saved), 'reused': True, 'alloc': alloc, 'cache': cache, 'mod': mod}
    (sess / 'mod').mkdir(exist_ok=True)
    z = sess / 'mod' / (slot['file'] + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, ds, fs in os.walk(mod):
            ds.sort()
            for f in sorted(fs):
                fp = Path(root) / f
                zf.write(fp, fp.relative_to(mod.parent).as_posix())
    if announce:
        stage('encrypting')
    enc = sess / 'enc'; enc.mkdir(exist_ok=True)
    many = (JOB.get('slotCount') or 1) > 1
    try:
        out = W.encrypt(str(z), slot['account'], str(enc / slot['file']),
                        on_status=lambda s: log('encrypt%s: %s' % (' ' + slot['file'] if many else '', s)),
                        **crypto_kw(slot['file'], 'encrypt', check=lambda p: allocation_warning(p, alloc)))
    finally:
        crypto_end(slot['file'])
    image_size_note(sess, slot['file'], Path(out))
    slot['cloudRisk'] = bool(allocation_warning(out, alloc, slot['file']))
    return {'path': Path(out), 'reused': False, 'alloc': alloc, 'cache': cache, 'mod': mod}


def import_slot(sess, slot, enc):
    stage('importing')
    run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(STATE['entryId']), slot['file'], str(enc['path'])])
    if enc['reused']:
        log('Reused packaged slot ' + slot['file'])
        return enc['path']
    try:
        slotreuse.remember_pair(enc['cache'], enc['path'], enc['mod'], slot['account'])
    except (OSError, ValueError):
        log('Could not cache the packaged slot.')
    return enc['path']


def pending_encrypts(sess):
    return [s for s in ready_slots() if encrypt_pending_path(sess, s['file']).is_file()]


def encrypt_pending(sess):
    todo = pending_encrypts(sess)
    if not todo:
        return 0
    results = [None] * len(todo)
    ended = [threading.Event() for _ in todo]
    at, lock = {'next': 0, 'stop': False}, threading.Lock()

    def worker():
        while True:
            with lock:
                if at['stop'] or at['next'] >= len(todo):
                    return
                i = at['next']
                at['next'] += 1
            try:
                slot = todo[i]
                results[i] = ('ok', encrypt_slot(sess, slot, sess / 'mod' / Path(slot['dir']).name, announce=False))
            except BaseException as e:          # noqa: B036 - raised in the job's own thread below
                results[i] = ('err', e)
                with lock:
                    at['stop'] = True
            finally:
                ended[i].set()

    def step(name, i):
        kw = {'slotFile': todo[i]['file']}
        if len(todo) > 1:
            kw.update(slotIndex=i + 1, slotCount=len(todo))
        stage(name, **kw)
    step('encrypting', 0)
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(ENCRYPT_AT_ONCE, len(todo)))]
    for t in threads:
        t.start()
    try:
        for i, slot in enumerate(todo):
            while not ended[i].wait(0.2):
                if not any(t.is_alive() for t in threads):
                    break
            kind, val = results[i] or ('err', None)
            if kind == 'err':
                if isinstance(val, Fail):
                    raise Fail(val.code, (val.detail + ' ' if val.detail else '') + '(%s)' % slot['file'],
                               val.part, val.field, slot['file'])
                raise val if val is not None else Fail('internal', 'the encrypt of %s did not run' % slot['file'])
            step('importing', i)
            if slot.get('recovered'):
                most = max((sess / 'orig' / slot['file']).stat().st_size, MAX_RECOVERY)
                size = Path(val['path']).stat().st_size
                if not 0 < size <= most:
                    log('recovery import rejected: encrypted image size %d out of range (max %d)' % (size, most))
                    raise Fail('recovery_import_failed')
            import_slot(sess, slot, val)
            encrypt_pending_path(sess, slot['file']).unlink(missing_ok=True)
            if i + 1 < len(todo):
                step('encrypting', i + 1)
    finally:
        with lock:
            at['stop'] = True
        for t in threads:
            t.join()
    return len(todo)


REPACK_LABEL = 'Re-packed for PS Plus cloud'


def cloud_check():
    if not STATE.get('session') or STATE.get('localEdit') or not STATE.get('slots'):
        raise Fail('no_slot')
    sess = Path(STATE['session'])
    title = sess / 'lib' / 'Saves' / str((STATE.get('user') or {}).get('id', '')) / str(STATE.get('title') or '')
    slots = [(s['file'], s['dir'], bool(s.get('modified'))) for s in ready_slots()]
    import cloudcheck
    report = cloudcheck.public(cloudcheck.check(slots, str(source_snapshot(sess) / 'orig'), str(title)))
    for row in report['slots']:
        s = slot_by_file(row['file'])
        if row['repacked'] and s and s.get('cloudRisk'):
            row['problems'].append('allocation_mismatch')
            row['unfixable'].append('allocation_mismatch')
            row['flagged'] = True
    report['flagged'] = sum(r['flagged'] for r in report['slots'])
    report['waiting'] = len(STATE['slots']) - len(slots)
    return report


def job_repack(files, selection):
    if selection != STATE.get('selectionId'):
        raise Fail('selection_changed')
    report = cloud_check()
    rows = {r['file']: r for r in report['slots']}
    if not files or any(f not in rows or not rows[f]['fixable'] for f in files):
        raise Fail('cloud_not_fixable')
    sess = Path(STATE['session'])
    for n, name in enumerate(files, 1):
        stage('repacking', slotFile=name, slotIndex=n, slotCount=len(files))
        slot = slot_by_file(name)
        mod = sess / 'mod' / Path(slot['dir']).name
        if mod.exists():
            shutil.rmtree(mod)
        shutil.copytree(slot['dir'], mod)
        log('Re-pack for PS Plus cloud: %s (%s).' % (name, ', '.join(rows[name]['problems'])))
        prepare_encrypt(mod, slot)
        mark_encrypt(sess, slot)
        changes = [{'kind': 'stat', 'label': REPACK_LABEL, 'from': '', 'to': 'done'}]
        for suffix, kept in zip(SAVED_EDITS, ({}, changes)):
            (sess / 'mod' / (slot['file'] + suffix)).write_text(json.dumps(kept), 'utf-8')
        (sess / 'mod' / (slot['file'] + SAVED_EDIT_DATE)).unlink(missing_ok=True)
        with LOCK:
            slot['modified'] = True; slot['applied'] = {}; slot['changes'] = changes
            slot['editedAt'] = None; slot['cloudRisk'] = False
            STATE['readyToUpload'] = True
    stage('ready_to_upload', slotFile=None, slotIndex=None, slotCount=None)


def backup_digest(path):
    with path.open('rb') as stream:
        result = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
        return result.hexdigest()


@lru_cache(maxsize=256)
def _poll_digest(path, signature):
    return backup_digest(path)


def poll_digest(path):
    status = path.stat()
    return _poll_digest(path, (status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns))


def snapshot_history():
    history = {}
    if STATE.get('console') and not STATE.get('localEdit'):
        for root in (console_dir() / 'sessions',):
            for path in root.glob('????????-??????'):
                if re.fullmatch(r'[0-9]{8}-[0-9]{6}', path.name) and (path / 'orig').is_dir() and (path / 'dec').is_dir():
                    history.setdefault(path.name, path)
    return history


def recovery_copies(original):
    root = original / 'recoveries'
    if root.is_symlink() or not root.is_dir():
        return []
    return sorted((p for p in root.iterdir() if re.fullmatch('[0-9a-f]{24}', p.name)
                   and not p.is_symlink() and p.resolve().parent == root.resolve()
                   and (p / 'before-recovery').is_dir() and (p / 'lib').is_dir()),
                  key=recovery_made, reverse=True)


def recovery_made(path):
    try:
        made = json.loads((path / 'recovery-source.json').read_text('utf-8'))['created']
        if isinstance(made, (int, float)) and not isinstance(made, bool) and math.isfinite(made):
            return float(made)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return path.stat().st_mtime


def recovery_key(path):
    return source_snapshot(path).name + '/' + path.name


def active_recovery():
    try:
        return (console_dir() / 'active-recovery.txt').read_text('ascii').strip()
    except (OSError, UnicodeError):
        return ''


def remember_recovery(path):
    pointer = console_dir() / 'active-recovery.txt'
    if path is None:
        pointer.unlink(missing_ok=True)
        return
    pointer.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=pointer.parent, delete=False) as tmp:
        tmp.write(recovery_key(path))
    os.replace(tmp.name, pointer)


def resolve_recovery(key, history):
    if not isinstance(key, str) or not re.fullmatch(r'[0-9]{8}-[0-9]{6}/[0-9a-f]{24}', key):
        return None
    date, name = key.split('/')
    original = history.get(date)
    return next((p for p in recovery_copies(original) if p.name == name), None) if original else None


def source_snapshot(session):
    return session.parent.parent if session.parent.name == 'recoveries' else session


BACKUP_MIGRATION = threading.Lock()


def transfer_file(name):
    return isinstance(name, str) and re.fullmatch(r'(?:sdimg_[A-Za-z0-9_]+|sce_bu_[A-Za-z0-9_.-]+\.bin)', name) is not None


def transfer_files(folder):
    return sorted(p for p in folder.iterdir() if transfer_file(p.name) and p.is_file())


def original_hashes(orig, live, rows, sizes):
    path = orig / 'hashes.json'
    with BACKUP_MIGRATION:
        existing = path.exists()
        hashes = json.loads(path.read_text('utf-8')) if existing else {}
        missing = {row['file'] for row in rows} - hashes.keys()
        if existing and (not missing or any(not name.startswith('sce_bu_') for name in missing)):
            return hashes
        for row in rows:
            name = row['file']
            if name in hashes:
                continue
            source = orig / name
            if not source.exists() and name.startswith('sce_bu_'):
                if backup_digest(live / name) != row['sha256']:
                    raise ValueError('unverified backup sidecar')
                with tempfile.NamedTemporaryFile(dir=orig, delete=False) as tmp:
                    with (live / name).open('rb') as stream:
                        shutil.copyfileobj(stream, tmp)
                os.replace(tmp.name, source)
            if source.stat().st_size <= 0 or (name in sizes and source.stat().st_size != int(sizes[name])):
                raise ValueError('unexpected original image size')
            hashes[name] = backup_digest(source)
            if name.startswith('sce_bu_') and hashes[name] != row['sha256']:
                raise ValueError('unverified backup sidecar')
        with tempfile.NamedTemporaryFile(mode='w', dir=orig, delete=False) as tmp:
            json.dump(hashes, tmp)
        os.replace(tmp.name, path)
        return hashes


def backup_ready(sess, user, title, entry_id, polling=False, originals_only=False):
    try:
        manifest = json.loads((sess / 'lib/Transfer-Metadata/manifest.json').read_text('utf-8'))
        rows = manifest[str(entry_id)]['files']
        names = {r['file'] for r in rows}
        if not rows or len(names) != len(rows) or not all(transfer_file(n) for n in names):
            return False
        added = added_slots(sess)
        live_names, rows_all = names, rows
        rows = [r for r in rows if r['file'] not in added]
        names = names - added
        live, orig = sess / 'lib/Saves' / user / title, sess / 'orig'
        sizes_file = orig / 'sizes.json'
        sizes = json.loads(sizes_file.read_text('utf-8')) if sizes_file.is_file() else {}
        hashes = original_hashes(orig, live, rows, sizes)
        if set(hashes) != names or {p.name for p in transfer_files(orig)} != names:
            return False
        if not originals_only and {p.name for p in transfer_files(live)} != live_names:
            return False
        digest = poll_digest if polling else backup_digest
        for row in rows:
            name = row['file']
            if (orig / name).stat().st_size <= 0 or digest(orig / name) != hashes[name]:
                return False
            if not originals_only and ((live / name).stat().st_size != int(row['size']) or digest(live / name) != row['sha256']):
                return False
        if not originals_only:
            for row in rows_all:
                if row['file'] in added and ((live / row['file']).stat().st_size != int(row['size'])
                                             or digest(live / row['file']) != row['sha256']):
                    return False
        return True
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return False


def validate_recovery(data, template=None):
    try:
        header = template[:8] if template is not None else struct.pack('<4sI', b'JSAV', 3)
        if not 16 <= len(data) <= MAX_RECOVERY or data[:4] != b'JSAV' or data[:8] != header:
            raise ValueError
        count = sum(struct.unpack_from('<II', data, 8))
        end = 16 + count * 20
        if not 0 < count <= 4096 or end > len(data):
            raise ValueError
        ids = set()
        for section, _, _, start, size in struct.iter_unpack('<IIIII', data[16:end]):
            if section in ids or start < end or not size or start + size > len(data):
                raise ValueError
            ids.add(section)
            end = start + size
            json.loads(data[start:end])
        tail = money._load(template)[4] if template is not None else b']\r\n}'
        if not {money.SEC_INV, money.SEC_LEDGER, money.SEC_STAT} <= ids or data[end:end+len(tail)] != tail or any(data[end+len(tail):]):
            raise ValueError
        money.scan(data)
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, money.SaveError) as exc:
        raise Fail('invalid_recovery_file') from exc


def sweep_recoveries(sessions):
    for leftover in sessions.glob('.recovery-*'):
        if leftover.is_dir() and not leftover.is_symlink():
            try:
                shutil.rmtree(leftover)
            except OSError as e:
                log('Could not remove what a recovery cut short left: %s' % e)


def job_recover(name, selection_id, data):
    with LOCK:
        slot = slot_by_file(name)
        if not STATE['session']:
            raise Fail('no_session')
        if selection_id != STATE.get('selectionId'):
            raise Fail('selection_changed')
        if not slot:
            raise Fail('bad_slot')
        sess = Path(STATE['session'])
        owner, title, entry_id = STATE['user']['id'], STATE['title'], STATE['entryId']
    stage('recover_check')
    if len(data) > (sess / 'orig' / name).stat().st_size:
        raise Fail('invalid_recovery_file')
    validate_recovery(data, slot_bytes(slot))
    data = money.repad(data)
    if slot['file'] == savedit.AUTOSAVE_FILE and len(data) > savedit.AUTOSAVE_MAX:
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(data), savedit.AUTOSAVE_MAX), slot=slot['file'])
    if not backup_ready(sess, owner, title, entry_id):
        raise Fail('incomplete_backup')
    if not slot.get('modified') and data == slot_bytes(slot):
        with LOCK:
            STATE['readyToUpload'] = True
        log('The selected slot already contains this file; reusing its local image.')
        stage('ready_to_upload')
        return
    sweep_recoveries(source_snapshot(sess).parent)
    with tempfile.TemporaryDirectory(prefix='.recovery-', dir=source_snapshot(sess).parent) as scratch:
        dest = Path(scratch) / 'session'
        dest.mkdir()
        for folder in ('lib', 'dec', 'orig', 'before-recovery'):
            if (sess / folder).exists():
                shutil.copytree(sess / folder, dest / folder)
        for meta in ('download-entry.txt',):
            if (sess / meta).exists():
                shutil.copyfile(sess / meta, dest / meta)
        (dest / 'mod').mkdir()
        for suffix in (*SAVED_EDITS, SAVED_EDIT_DATE, ENCRYPT_PENDING):
            for meta in (sess / 'mod').glob('*' + suffix):
                if meta.name != name + suffix:
                    shutil.copyfile(meta, dest / 'mod' / meta.name)
                    other = sess / 'mod' / meta.name[:-len(suffix)]
                    if suffix == ENCRYPT_PENDING and other.is_dir():
                        shutil.copytree(other, dest / 'mod' / other.name)
        folder = dest / 'dec' / name
        before = dest / 'before-recovery' / name
        before.parent.mkdir(exist_ok=True)
        if not before.exists():
            shutil.copyfile(folder / slot['inner'], before)
        (folder / slot['inner']).write_bytes(data)
        recovered = read_slot(name, folder)
        mod = dest / 'mod' / name
        shutil.copytree(folder, mod)
        prepare_encrypt(mod, recovered)
        mark_encrypt(dest, recovered)
        if not backup_ready(dest, owner, title, entry_id):
            raise Fail('recovery_import_failed')
        with LOCK:
            if CANCEL.is_set() or selection_id != STATE.get('selectionId'):
                raise Fail('recovery_interrupted')
            recovery_root = source_snapshot(sess) / 'recoveries'
            recovery_root.mkdir(mode=0o700, exist_ok=True)
            final = recovery_root / secrets.token_hex(12)
            slots = [dict(recovered, modified=True, recovered=True, cloudRisk=False) if s['file'] == name else dict(s)
                     for s in STATE['slots']]
            for s in slots:
                if not s.get('decrypt'):
                    s['dir'] = str(final / 'dec' / s['file'])
            (dest / 'recovery-source.json').write_text(json.dumps({
                'from': hashlib.sha256(str(sess).encode()).hexdigest()[:24], 'slot': name, 'created': round(time.time(), 3)}),
                encoding='utf-8')
            dest.rename(final)
            remember_recovery(final)
            CACHE.clear()
            STATE.update(session=str(final), slots=slots, selectionId=secrets.token_hex(12), readyToUpload=True)
        try:
            for old in [p for p in recovery_copies(source_snapshot(final)) if p != final][2:]:
                shutil.rmtree(old)
        except OSError as exc:
            log('Could not remove an older recovery: %s' % exc)
    stage('ready_to_upload')


def job_restore(slot_file=None):
    sess = Path(STATE['session']); stage('importing', slotFile=slot_file)
    owner, title, entry = STATE['user']['id'], STATE['title'], STATE['entryId']
    if not backup_ready(sess, owner, title, entry, originals_only=True):
        raise Fail('incomplete_backup')
    targets = [s for s in STATE['slots'] if slot_file is None or s['file'] == slot_file]
    if not targets:
        raise Fail('bad_slot')
    added = added_slots(sess)
    for s in [t for t in targets if t['file'] in added]:
        drop_added_slot(sess, s['file'])
    targets = [t for t in targets if t['file'] not in added]
    for s in targets:
        if s['modified']:
            run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(STATE['entryId']), s['file'], str(sess / 'orig' / s['file'])])
            for suffix in (*SAVED_EDITS, SAVED_EDIT_DATE, ENCRYPT_PENDING):
                (sess / 'mod' / (s['file'] + suffix)).unlink(missing_ok=True)
            before = sess / 'before-recovery' / s['file']
            if before.is_file():
                shutil.copyfile(before, Path(s['dir']) / s['inner'])
                original = read_slot(s['file'], Path(s['dir']))
                with LOCK:
                    s.update(original, recovered=False)
                    STATE['selectionId'] = secrets.token_hex(12)
                    CACHE.clear()
                before.unlink()
            with LOCK:
                s.update(modified=False, changes=[], applied=None, editedAt=None)
    for original in transfer_files(sess / 'orig'):
        if slot_file is not None and original.name != slot_file:
            continue
        live = sess / 'lib/Saves' / owner / title / original.name
        if not live.is_file() or not filecmp.cmp(live, original, shallow=False):
            run_tool(['poc.dt_local_saves', 'import', str(sess / 'lib'), str(entry), original.name, str(original)])
    if not backup_ready(sess, owner, title, entry):
        raise Fail('incomplete_backup')
    with LOCK:
        STATE['readyToUpload'] = True
    stage('ready_to_upload')


def upload_network_hint(line):
    if not line.startswith('[network] '):
        return None
    try:
        event = json.loads(line[len('[network] '):])
    except ValueError:
        return None
    if not isinstance(event, dict) or event.get('issue') != 'local_ipv6':
        return None
    adapter = event.get('adapter')
    return {'code': 'local_ipv6', 'adapter': adapter if isinstance(adapter, str) else '',
            'platform': sys.platform}


def connection_note(line):
    m = re.search(r"\[(data|tcp)\] connection from \('([^']*)'", line)
    if not m:
        return '[%s] connection from the PS5' % ('data' if '[data]' in line.lower() else 'tcp')
    host = m[2].lower()
    return '[%s] connection from the PS5 over %s' % (m[1], 'IPv6' if ':' in host and not host.startswith('::ffff:') else 'IPv4')


SEARCH_LINE = re.compile(r'\[ddp\] \S+: srch\b')


def transfer_path_note(line):
    low = line.lower()
    if low.startswith('[compat] the ps5 asked for the newer console info'):
        return 'The PS5 asked for the newer kind of answer: its data comes over IPv6.'
    if low.startswith('[compat] ipv4 send-back'):
        return 'The PS5 asked for the newer kind of answer and got the older one (IPv4 send-back): its data comes over IPv4.'
    if low.startswith('[compat] legacy console info'):
        return 'The PS5 got the older kind of answer: its data comes over IPv4.'
    return None


def data_address_note(line):
    low = line.lower()
    m = re.match(r'\[compat\] console info advertises data address (ipv6 link-local|ipv6|ipv4) \S+ port (\d+)$', low)
    if m:
        kind = {'ipv6 link-local': 'link-local IPv6', 'ipv6': 'global IPv6', 'ipv4': 'IPv4'}[m[1]]
        return 'The answer points the PS5 at this computer\'s %s address, port %s.' % (kind, m[2])
    m = re.match(r"\[compat\] advertising the ipv6 data address the ps5's last data connection reached \(([\w-]+)\)", low)
    if m:
        return 'The PS5 gets the same %s IPv6 address its last data connection reached.' % m[1]
    m = re.match(r'\[compat\] advertising a global ipv6 data address \((.*)\)$', low)
    if m:
        why = m[1].replace('the console', 'the PS5')
        if why == 'dt_advertise=global':
            why = 'Send over global IPv6 is on'
        return 'The PS5 gets this computer\'s global IPv6 address (%s).' % why
    if low.startswith('[compat] wanted a global ipv6 data address but found none'):
        return 'This computer has no global IPv6 address, so the PS5 gets its link-local one.'
    m = re.match(r"\[compat\] the data connection reached this pc's ([\w-]+) ipv6 address", low)
    if m:
        return 'The data connection reached this computer\'s %s IPv6 address.' % m[1]
    if low.startswith('[compat] no data connection '):
        return 'No data connection ' + line[len('[compat] no data connection '):].replace(' PC', ' computer') + '.'
    return None


def registry_note(line):
    m = re.match(r'\[data\] (no )?registry value for user=\S+ key=(0x[0-9a-f]+) type=(\d+)', line)
    if not m:
        return None
    return 'The PS5 asked for account registry value %s (type %s): %s' % (
        m[2], m[3], 'the download has none, sent empty' if m[1] else 'sent the one from the download')


UPLOAD_RECEIPT_WAIT = 120
UPLOAD_STALL = 900
UPLOAD_STALL_FILES = 1800
ECHO_LINES = ('[data] echo request:', '[data] echo stopped:', '[data] echo done:')
UNSUPPORTED_REQUEST = ('[compat] unsupported control request ', '[compat] unsupported data request ',
                       '[compat] no registry value ')


def receipt_name(path):
    return re.split(r'[\\/]', str(path).strip())[-1]


def receipt_mismatch(path, got, want):
    if want is None:
        return '%s: %d bytes arrived, not one of the files sent' % (receipt_name(path), got)
    return '%s: %d bytes arrived, %d expected' % (receipt_name(path), got, want)


def receipts_short(files, total, missing):
    names = sorted(receipt_name(p) for p in missing)
    if not names:
        return '%d of %d files arrived; the PS5 didn\'t finish the transfer' % (files, total)
    more = ' and %d more' % (len(names) - 4) if len(names) > 4 else ''
    return '%d of %d files arrived; missing %s%s' % (files, total, ', '.join(names[:4]), more)


def stall_detail(minutes, files, total, echo_done, catalogue):
    after = ('file %d of %d' % (files, total) if files else 'the speed check (echo done)' if echo_done
             else 'the transfer catalogue' if catalogue else 'the data connection opened')
    return 'nothing from the PS5 for %d min after %s; %d of %d files arrived' % (minutes, after, files, total)


def upload_lines(stream, deadline):
    events = queue.SimpleQueue()

    def pump():
        try:
            for line in stream:
                events.put(line)
        finally:
            events.put(None)

    threading.Thread(target=pump, daemon=True).start()
    while True:
        until = deadline()
        timeout = max(0., until - time.monotonic()) if until is not None else None
        try:
            line = events.get(timeout=timeout)
        except queue.Empty:
            return
        if line is None:
            return
        yield line


def b2_request_type(line):
    m = re.match(r'\[data\] body \(\d+ bytes\): ([0-9a-fA-F]{8,})$', line.strip())
    if not m:
        return None
    try:
        return struct.unpack_from('<I', bytes.fromhex(m[1][:8]), 0)[0]
    except (ValueError, struct.error):
        return None


def prepare_overwrite_upload(meta_db, manifest_path, now=None):
    now_ts = int(time.time() if now is None else now)
    meta_db = Path(meta_db)
    manifest_path = Path(manifest_path)
    doc = json.loads(manifest_path.read_text('utf-8'))

    old_times = []
    db = sqlite3.connect(str(meta_db))
    try:
        for (ts,) in db.execute('SELECT last_modified_time FROM users_savedata_tbl'):
            if isinstance(ts, int) and savetimes.EARLIEST <= ts < savetimes.LATEST:
                old_times.append(ts)
    finally:
        db.close()

    for entry in doc.values():
        if not isinstance(entry, dict):
            continue
        for item in entry.get('files') or ():
            hdr_hex = item.get('header')
            if not isinstance(hdr_hex, str):
                continue
            try:
                hdr = bytes.fromhex(hdr_hex)
            except ValueError:
                continue
            if len(hdr) == savetimes.HEADER_SIZE and struct.unpack_from('<I', hdr, 0)[0] == savetimes.HEADER_MAGIC:
                t = struct.unpack_from('<Q', hdr, savetimes.HEADER_MTIME)[0]
                if savetimes.EARLIEST <= t < savetimes.LATEST:
                    old_times.append(t)

    old_max = max(old_times) if old_times else 0
    new_ts = now_ts if now_ts > old_max else old_max + 1
    if new_ts >= savetimes.LATEST:
        new_ts = savetimes.LATEST - 1

    db = sqlite3.connect(str(meta_db))
    try:
        db.execute('PRAGMA journal_mode = DELETE')
        db.execute(
            'UPDATE users_savedata_tbl SET last_modified_time = ?, already_exists = 0, upload_setting = 0',
            (new_ts,),
        )
        db.execute('UPDATE user_info_tbl SET savedata_auto_upload = 0, savedata_auto_sync = 0')
        db.execute('UPDATE device_info_tbl SET device_id = ?', (secrets.token_hex(16),))
        db.commit()
    finally:
        db.close()

    updated_headers = 0
    for entry in doc.values():
        if not isinstance(entry, dict):
            continue
        for item in entry.get('files') or ():
            hdr_hex = item.get('header')
            if not isinstance(hdr_hex, str):
                continue
            try:
                hdr = bytearray.fromhex(hdr_hex)
            except ValueError:
                continue
            if len(hdr) != savetimes.HEADER_SIZE or struct.unpack_from('<I', hdr, 0)[0] != savetimes.HEADER_MAGIC:
                continue
            struct.pack_into('<Q', hdr, savetimes.HEADER_MTIME, new_ts)
            for off in (0xC0, 0xE0):
                t = struct.unpack_from('<Q', hdr, off)[0]
                if savetimes.EARLIEST <= t < savetimes.LATEST:
                    struct.pack_into('<Q', hdr, off, new_ts)
            item['header'] = hdr.hex()
            updated_headers += 1

    tmp = manifest_path.with_name(manifest_path.name + '.overwrite.tmp')
    tmp.write_text(json.dumps(doc, indent=2) + '\n', 'utf-8')
    os.replace(tmp, manifest_path)
    return old_max or None, new_ts, updated_headers


def job_upload(target=None, ipv4=False, global_ipv6=False, overwrite=False):
    c = STATE['console']; sess = Path(STATE['session']); lib = sess / 'lib'; up = sess / 'upload'; up.mkdir(exist_ok=True)
    keys = key_service_state()
    if not keys['ready']:
        raise Fail('key_service_busy', keys['why'] + (' %d s' % keys['seconds'] if keys['seconds'] else ''))
    todo = pending_encrypts(sess)
    stage('encrypting' if todo else 'preparing', encrypts=len(todo))
    if todo:
        if not backup_ready(sess, STATE['user']['id'], STATE['title'], STATE['entryId'], originals_only=True):
            raise Fail('incomplete_backup')
        encrypt_pending(sess)
        stage('preparing', slotFile=None, slotIndex=None, slotCount=None)
    if not backup_ready(sess, STATE['user']['id'], STATE['title'], STATE['entryId']):
        raise Fail('incomplete_backup')
    user, entry_id = STATE['user'], STATE['entryId']
    if target and target.lower() != str(user['id']).lower():
        entry_id, user = copy_to_user(sess, lib, entry_id, target.lower())
    run_tool(['poc.dt_metadata', '--output', str(up / 'generated-metadata.db'), '--user-id', user['id'], '--assets', str(lib),
              '--user-name', user['name'], '--manifest-output', str(up / 'generated-upload-manifest.json'),
              '--source', str(lib / 'Transfer-Metadata' / 'metadata.db'), '--entry-id', str(entry_id)])
    if overwrite:
        old_ts, new_ts, hdr_count = prepare_overwrite_upload(
            up / 'generated-metadata.db', up / 'generated-upload-manifest.json'
        )
        log('Replace without deleting is on (Experimental): stamped current time %s (was %s), cleared auto-sync flags, and updated %d file headers with a fresh source device ID.'
            % (savetimes.iso(new_ts) or str(new_ts), savetimes.iso(old_ts) or 'none', hdr_count))
    manifest = json.loads((up / 'generated-upload-manifest.json').read_text('utf-8'))
    expected = {(str(key), row['path']): int(row['size']) for key, entry in manifest.items() for row in entry['files']}
    total = len(expected)
    completed = set()
    if not total:
        raise Fail('upload_incomplete', 'empty manifest')
    env = {'DT_METADATA': str(up / 'generated-metadata.db'), 'DT_ASSETS': str(lib), 'DT_MANIFEST': str(up / 'generated-upload-manifest.json'),
           'DT_UPLOAD_KIND': 'save', 'DT_LOG': str(up / 'dt-source.log'), 'DT_PAIRING_PREFIX': str(prefix_path()), 'DT_EXPECTED_HOST_ID': c['hostId'],
           'DT_AUTO_POWER': '1', 'DT_PORT': '1004', 'DT_DATA_PORT': '1005', 'DT_DISCOVERY_PORT': '1006', "DT_HOST_NAME": "DB Stance Lab",
           'DT_ORACLE_HOST': '127.0.0.1', 'DT_ORACLE_PORT': str(relay().port), 'DT_SYSTEM_VERSION': c['firmware']}
    if MAC:
        env['DT_CONSOLE_IP'] = c['host']
    registry = account_registry(sess, user['id'])
    if registry:
        env['DT_USER_REGISTRY'] = str(registry)
    if ipv4:
        env['DT_FORCE_LEGACY'] = '1'
        log('IPv4 send-back is on (Experimental): the PS5 gets the older kind of answer, with its data over IPv4.')
    if global_ipv6:
        env['DT_ADVERTISE'] = 'global'
        log('Send over global IPv6 is on (Experimental): the PS5 is pointed at this computer’s global IPv6 address for the save data.')
    t0 = time.monotonic()
    slotreuse.invalidate_group(console_dir() / 'sessions')
    p = spawn(['poc.dt_source'], env=env)
    stage('waiting_console')
    files = 0; finished = False
    closed = False
    drain_until = None
    progress_at = None
    streaming = False
    echo_done = got_catalogue = False
    pending_94 = False

    def stall_at():
        return None if progress_at is None else progress_at + (UPLOAD_STALL_FILES if streaming else UPLOAD_STALL)

    def deadline():
        times = [t for t in (drain_until, stall_at()) if t is not None]
        return min(times) if times else None
    waiting_for_data = False
    data_seen = False
    no_global_ipv6 = False
    unsupported = False
    disconnects = 0
    searched = False
    pending_b2 = False
    catalogue_sent = False
    stat_seen = False
    transfer_logged = False
    for line in upload_lines(p.stdout, deadline):
        line = line.rstrip(); low = line.lower()
        if (low.startswith('[data] ') and not low.startswith(('[data] session ended', '[data] connection ended'))
                or 'gfp5 file complete' in low):
            progress_at = time.monotonic()
            if low.startswith('[data] echo done'):
                echo_done = True
        if low.startswith('[cmd] 0x94 '):
            pending_94 = True
        elif pending_94 and low.startswith('[cmd] body: '):
            pending_94 = False
            log('The PS5 ended the transfer session (0x94, body %s).' % line[len('[cmd] body: '):].strip()[:32])
        elif low.startswith('[cmd] '):
            pending_94 = False
        if low.startswith('[data] cmd='):
            pending_b2 = low.startswith('[data] cmd=0xb2 ')
        elif pending_b2 and low.startswith('[data] body ('):
            pending_b2 = False
            ftype = b2_request_type(line)
            if ftype == 1 and not catalogue_sent:
                catalogue_sent = got_catalogue = True
                log('The PS5 downloaded the transfer catalogue.')
            elif ftype == 3 and not stat_seen:
                stat_seen = True
                log('The PS5 requested save file headers before transferring.')
        if low.startswith(UNSUPPORTED_REQUEST):
            unsupported = True
            log(line)
        hint = upload_network_hint(line)
        if hint:
            stage('waiting_console', hint=hint)
            log('The console connection needs a local IPv6 address. Waiting for reconnection.')
            continue
        if not searched and SEARCH_LINE.match(low):
            searched = True
            log('The PS5 searched for DB Stance Lab.')
        if 'srch' in low or not line:
            continue
        note = transfer_path_note(line) or data_address_note(line)
        if note:
            log(note)
        if not data_seen and low.startswith('[compat] wanted a global ipv6 data address but found none'):
            if not no_global_ipv6:
                no_global_ipv6 = True
                log('The PS5 asked for the save over IPv6, but this computer has no global IPv6 address, only a link-local one the PS5 is not reaching. Turn on Send over IPv4 and send again.')
            stage('waiting_console', hint={'code': 'ipv6_no_global', 'platform': sys.platform})
        if '[data] connection from' in low or '[tcp] connection from' in low:
            log(connection_note(line))
        note = registry_note(line)
        if note:
            log(note)
        if low.startswith(ECHO_LINES):
            log(line[len('[data] '):])
        if 'session ended' in low or 'connection ended' in low or 'traceback' in low or 'error' in low:
            refused_key_request(t0)
        if 'could not read windows network adapters' in low:
            raise Fail('adapter_query_failed', line)
        if 'psutil package is missing' in low:
            raise Fail('tool_failed', line)
        if '[compat] the ps5 asked for the newer console info' in low:
            waiting_for_data = not data_seen
        elif '[data] connection from' in low:
            data_seen = True
            waiting_for_data, disconnects, no_global_ipv6 = False, 0, False
            stage('console_connected', hint=None)
        elif waiting_for_data and not files and '[cmd] session ended: connection closed' in low:
            waiting_for_data = False
            disconnects += 1
            if disconnects >= 2 and not no_global_ipv6:
                stage('waiting_console', hint={'code': 'ipv6_data_unreached', 'platform': sys.platform})
                log('The console reconnected without opening the IPv6 data connection (TCP 1005).')
        if '[tcp] connection from' in low:
            if (files or finished or closed) and not (finished and files == total):
                completed.clear()
                files, finished, closed = 0, False, False
                streaming = False
                with LOCK:
                    JOB['progress'] = {'files': 0, 'total': total}
            pending_b2 = False
            catalogue_sent = False
            stat_seen = False
            transfer_logged = False
            drain_until = None
            if disconnects < 2:
                stage('console_connected', hint=None)
        elif 'gfp5 id=' in low and ' path=' in low and files == 0:
            if ' type=3 ' in low:
                if not stat_seen:
                    stat_seen = True
                    log('The PS5 requested save file headers before transferring.')
            else:
                if overwrite and not transfer_logged:
                    transfer_logged = True
                    log('The PS5 accepted the catalogue and started transferring save files.')
                unsupported = False
                streaming = True
                stage('transferring', hint=None, keyBusy=False)
        elif drain_until is not None and '[data] gfp5 chunk' in low:
            drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
        elif 'gfp5 file complete' in low:
            match = re.search(r'GFP5 file complete id=(\d+) bytes=(\d+) path=(.+)$', line)
            if not match:
                continue
            key = (match[1], match[3])
            if expected.get(key) != int(match[2]):
                raise Fail('upload_incomplete', receipt_mismatch(match[3], int(match[2]), expected.get(key)))
            if key not in completed:
                completed.add(key)
                files = len(completed)
                streaming = True
                if closed and not (finished and files == total):
                    if drain_until is None:
                        stage('waiting_receipts', hint=None)
                    drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
                elif files == 1:
                    stage('transferring', hint=None, keyBusy=False)
            with LOCK:
                JOB['progress'] = {'files': files, 'total': total}
        elif 'response complete cmd=0xb3' in low:
            finished = True
        elif 'response complete cmd=0x94' in low:
            closed = True
            if files and not (finished and files == total):
                stage('waiting_receipts', hint=None)
                drain_until = time.monotonic() + UPLOAD_RECEIPT_WAIT
            elif not files:
                with LOCK:
                    network_hint = isinstance(JOB.get('hint'), dict)
                if not network_hint:
                    if overwrite and not unsupported and (catalogue_sent or stat_seen):
                        hint_code = 'upload_overwrite_rejected'
                        if stat_seen:
                            log('Replace without deleting: the PS5 read the catalogue and save headers, then stopped before transferring files (0 of %d).' % total)
                        else:
                            log('Replace without deleting: the PS5 downloaded the catalogue and stopped without requesting save files (0 of %d).' % total)
                    elif not unsupported and (catalogue_sent or stat_seen):
                        hint_code = 'upload_save_on_ps5'
                        log('The PS5 read the save list%s and stopped before asking for any file (0 of %d): a GTA VI save '
                            'is most likely still on the PS5 (CE-120064-3). Delete it on the PS5, then start Data Transfer again.'
                            % (' and save headers' if stat_seen else '', total))
                    else:
                        hint_code = 'upload_no_files_unsupported' if unsupported else 'upload_no_files_yet'
                        log('Control session ended before the first file completed (0 of %d).' % total)
                    stage('waiting_console', hint=hint_code)
                unsupported = False
                progress_at = None
        elif 'address already in use' in low or 'winerror 10048' in low:
            raise Fail('port_in_use', line)
        elif 'traceback' in low or 'error' in low:
            log(line)
        if closed and finished and files == total:
            break
    if drain_until is None and stall_at() is not None and time.monotonic() >= stall_at() and files != total:
        limit = UPLOAD_STALL_FILES if streaming else UPLOAD_STALL
        detail = stall_detail(limit // 60, files, total, echo_done, got_catalogue)
        log('Stopped waiting: %s.' % detail)
        raise Fail('upload_stalled', detail)
    if files and (files != total or not finished or not closed):
        code = 'upload_unconfirmed' if files == total else 'upload_incomplete'
        raise Fail(code, receipts_short(files, total, [p for k, p in expected if (k, p) not in completed]))
    if not (closed and finished and files == total):
        refused_key_request(t0)
        raise Fail('upload_failed', 'process ended')
    time.sleep(3)
    remember_recovery(None)
    (source_snapshot(sess) / 'uploaded').touch()
    stage('uploaded')
    with LOCK:
        STATE['readyToUpload'] = False


def same_subnet(host):
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as r:
            r.connect((host, 1006)); mine = r.getsockname()[0]
        return mine.rsplit('.', 1)[0] == host.rsplit('.', 1)[0]
    except OSError:
        return None


_XBOX_CLOUD = None
REQUEST = threading.local()


def xbox_cloud():
    global _XBOX_CLOUD
    with LOCK:
        if _XBOX_CLOUD is None:
            from xbox_cloud.controller import Controller
            _XBOX_CLOUD = Controller(sys.modules[__name__])
        return _XBOX_CLOUD


def xbox_sync():
    if not STATE.get('xboxCloudSession'):
        return
    try:
        xbox_cloud().sync()
    except Exception as e:
        log('The edits are saved in the editor, but could not be written into the Xbox download yet (%s). Send to Xbox '
            'tries again.' % (getattr(e, 'code', None) or str(e) or type(e).__name__))


def public_state(polling=False):
    with LOCK:
        s = json.loads(json.dumps({k: v for k, v in STATE.items()}))
        for sl in s['slots']:
            sl.pop('dir', None); sl.pop('account', None)
            for it in sl['items']:
                it.pop('type', None)
        verify = (Path(s['session']), s['user']['id'], s['title'], s['entryId']) if s.get('session') and s.get('user') else None
        if s.get('session'):
            active = Path(s['session'])
            s['draftSession'] = hashlib.sha256(str(active).encode()).hexdigest()[:24]
            if active.parent.name == 'recoveries':
                try:
                    source = json.loads((active / 'recovery-source.json').read_text(encoding='utf-8'))
                    s.update(recoveredFrom=source['from'], recoveredSlot=source['slot'])
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            if not s.get('localEdit'):
                snapshot = source_snapshot(active)
                s['snapshot'] = {'date': snapshot.name, 'sent': (snapshot / 'uploaded').exists(),
                                 'older': snapshot.name < max(snapshot_history(), default=snapshot.name)}
                if active.parent.name == 'recoveries':
                    s['snapshot']['recovery'] = recovery_key(active)
        s.pop('session', None)
        s['hasSession'] = bool(STATE['session'])
        if s['console']:
            s['console']['sameSubnet'] = same_subnet(s['console']['host'])
        s['job'] = json.loads(json.dumps(JOB)); s['job']['log'] = s['job']['log'][-40:]
        now = time.time()
        for c in (s['job'].get('crypto') or {}).values():
            c['elapsed'] = max(0, int(now - c.pop('since', now)))
        job = s['job']
        job['estimate'] = job_estimate(job, now)
        started, since = job.pop('started', None), job.pop('stageSince', None)
        running = job.get('status') == 'running'
        job['elapsed'] = int(max(0, now - started)) if running and started else None
        job['stageElapsed'] = int(max(0, now - since)) if running and since else None
        job.pop('timings', None)
        s['xboxCloud'] = xbox_cloud().public() if getattr(REQUEST, 'loopback', False) else {'supported': False}
        s['titles'] = GTA_TITLES
        s['rememberPairing'] = remember_pairing()
        s['canQuit'] = DESKTOP
        s['shell'] = SHELL or None
        s['version'] = VERSION
        s['garlic'] = garlic_state()
        s['garlicHealth'] = garlic_health()
        s['encryptedCrypto'] = enc_crypto_ready()
        s['backupService'] = backup_state()
        s['ownPs5'] = own_state()
        s['pool'] = pool_state()
        s['keyService'] = key_service_state()
        fo = failover_state()
        if fo is not None:
            s['failover'] = fo
    s['backupReady'] = None if s['job']['status'] == 'running' else bool(verify and backup_ready(*verify, polling=polling))
    return s


import xboxsave

XBOX_KEEP = 20
XBOX_ID_RE = re.compile(r'[0-9a-f]{24}')
XBOX_NOTE = '''GTA VI story save in the Xbox Series format, made by DB Stance Lab {version}.

EXPERIMENTAL: NOT TESTED ON AN XBOX. Keep a copy of anything you replace with it.

{slot}/Save Game Data      the save: the game's ASAV container, version 2 (Xbox), "{title}"
{slot}/Save Game Header    the 296-byte header the game keeps next to it

On an Xbox the game keeps these two blobs in a connected-storage container named {slot}. There is no known way to copy
a save to or from a retail Xbox Series console, so this is for tools that can, now or later.
'''


def xbox_dir():
    return DATA / 'xbox'


def xbox_keys():
    try:
        return xboxsave.parse_keys((xbox_dir() / 'keys.json').read_bytes())
    except (OSError, xboxsave.XboxSaveError):
        return None


def xbox_imports():
    out = []
    for d in (xbox_dir() / 'imports').glob('*'):
        if XBOX_ID_RE.fullmatch(d.name) and (d / 'info.json').is_file():
            try:
                info = json.loads((d / 'info.json').read_text('utf-8'))
            except ValueError:
                continue
            out.append({k: info.get(k) for k in ('id', 'name', 'slot', 'title', 'platform', 'created')})
    return sorted(out, key=lambda i: i.get('created') or 0, reverse=True)


def xbox_status():
    return {'experimental': True, 'tested': False, 'keys': xbox_keys() is not None, 'keysSource': xboxsave.KEYS_SOURCE_URL,
            'keysSourceSha256': xboxsave.KEYS_SOURCE_SHA256, 'maxBytes': xboxsave.MAX_FILE, 'imports': xbox_imports()}


def xbox_install_keys(data):
    keys = xboxsave.parse_keys(data)
    xbox_dir().mkdir(parents=True, exist_ok=True)
    write_private(xbox_dir() / 'keys.json', xboxsave.keys_json(keys))
    own_keys_changed()


def own_keys_changed():
    with LOCK:
        if OWN is None or OWN.keys is not None or JOB['status'] == 'running' or DECRYPTS['workers'] or DECRYPTS['queue']:
            return
        apply_worker_setting()


XBOX_KEYS_TRIES = 3
XBOX_KEYS_BACKOFF = 1.5


def xbox_fetch_keys():
    fetcher = updater.Fetcher(G.proxy, user_agent=garlic.user_agent(ENGINE_VERSION))
    data = None
    for attempt in range(XBOX_KEYS_TRIES):
        try:
            data = fetcher.get(xboxsave.KEYS_SOURCE_URL, xboxsave.MAX_KEY_FILE, 60, accept='text/plain')
            break
        except updater.UpdateError as e:
            if e.code == 'network' and attempt < XBOX_KEYS_TRIES - 1:
                time.sleep(XBOX_KEYS_BACKOFF * (attempt + 1))
                continue
            raise Fail('xbox_keys_download', e.detail or e.code)
    if hashlib.sha256(data).hexdigest() != xboxsave.KEYS_SOURCE_SHA256:
        raise Fail('xbox_keys_unknown', 'the downloaded file is not the one expected')
    xbox_install_keys(data)


def xbox_import(data):
    info = xboxsave.detect(data)
    fmt = info.get('format')
    if fmt == 'jsav':
        raise Fail('xbox_already_decoded')
    if fmt not in ('asav', 'slayer'):
        raise Fail(info.get('why') or 'xbox_not_a_save')
    if fmt == 'slayer':
        data = xboxsave.unwrap_slayer(data)
    jsav, h = xboxsave.decode(data, xbox_keys())
    root = xbox_dir() / 'imports'
    iid = secrets.token_hex(12)
    d = root / iid
    d.mkdir(parents=True)
    (d / 'source.asav').write_bytes(data[:h.end])
    (d / 'save.jsav').write_bytes(jsav)
    menu = xboxsave.ps5_menu_fields(h)
    out = dict(xboxsave.describe(h), id=iid, created=int(time.time()), source=fmt, experimental=True, tested=False,
               ps5={'subtitle': menu['SUBTITLE'], 'listParam': menu['SAVEDATA_LIST_PARAM'].hex()})
    (d / 'info.json').write_text(json.dumps(out), 'utf-8')
    kept = sorted((p for p in root.glob('*') if XBOX_ID_RE.fullmatch(p.name)), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in kept[XBOX_KEEP:]:
        shutil.rmtree(p, ignore_errors=True)
    return out


def xbox_import_dir(iid):
    d = xbox_dir() / 'imports' / str(iid)
    if not isinstance(iid, str) or not XBOX_ID_RE.fullmatch(iid) or not (d / 'info.json').is_file():
        raise Fail('xbox_no_import')
    return d


def xbox_export_import(iid, jsav=None):
    d = xbox_import_dir(iid)
    src = (d / 'source.asav').read_bytes()
    if jsav is None or jsav == (d / 'save.jsav').read_bytes():
        if xboxsave.parse_header(src).version == xboxsave.XBOX:
            return src
        return xboxsave.convert(src, xbox_keys(), xboxsave.XBOX)
    return xboxsave.encode(jsav, src, xbox_keys(), xboxsave.XBOX)


def xbox_export_slot(slot_file):
    slot = slot_by_file(slot_file) if STATE['session'] else None
    if not slot:
        raise Fail('no_slot')
    chives = Path(slot['dir']) / 'chives.dat'
    ps5 = xboxsave.unwrap_slayer(chives.read_bytes()) if chives.is_file() else None
    if ps5 is None:
        raise Fail('xbox_no_container')
    edited = Path(STATE['session']) / 'mod' / Path(slot['dir']).name / slot['inner']
    if slot.get('modified') and edited.is_file():
        return xboxsave.encode(edited.read_bytes(), ps5, xbox_keys(), xboxsave.XBOX)
    return xboxsave.convert(ps5, xbox_keys(), xboxsave.XBOX, expect=slot_bytes(slot))


def xbox_zip(data):
    import io
    h = xboxsave.parse_header(data)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('%s/%s' % (h.slot, xboxsave.BLOB_DATA), data)
        z.writestr('%s/%s' % (h.slot, xboxsave.BLOB_HEADER), xboxsave.save_game_header(data))
        z.writestr('README.txt', XBOX_NOTE.format(version=VERSION, slot=h.slot, title=h.title))
    return buf.getvalue(), '%s-xbox.zip' % h.slot


import platforms

PLATFORM_KEEP = 12
PLATFORM_TARGETS = ('xbox', 'victory', 'whiplash', 'pcport', 'ps5-file', 'ps5-container')
PLATFORM_MODES = {'xbox': ('blobs',), 'victory': ('profile', 'alone', 'folder'), 'whiplash': ('backup', 'folder'),
                  'pcport': ('backup', 'folder'), 'ps5-file': ('file',), 'ps5-container': ('container',)}
PLATFORM_NAMES = {'ps5': 'PS5', 'xbox': 'Xbox Series', 'victory': 'VIctory', 'whiplash': 'Whiplash', 'pcport': 'PC port'}
PLATFORM_README = {
    'victory': '''GTA VI story save for VIctory, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON VICTORY YET. Keep the zip VIctory makes of your saves before an import.

1. Put this zip in the Saves folder beside game_scarlett_master.exe (where F1 > EXPORT SAVE puts its zips).
2. In the game, press F1 > IMPORT SAVE and pick this zip.
3. Close the game and start it again. VIctory puts the import in place at the start, after zipping your old saves into
   the Saves folder ("backup before import ..."). No new "backup before import" zip there means the import didn't run,
   and the game is still on your old saves: import again and restart.
4. Open Load Game and load this save ({what}) before you play. The game rewrites its Autosave as you play, and
   loading another save brings back that save's look. Once it is loaded, save to a manual slot.

DB Stance Lab dates an edited save with the time you made it, so it is the newest save the game lists.

{keeps}
''',
    'victory-folder': '''GTA VI story save, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON VICTORY OR WHIPLASH YET. Keep a copy of your saves folder first.

The zip holds one slot's folder, {folder}, with a newer version (v{n}) than the
one you have. With the game closed, copy the 7952987A folder in this zip into the game's data folder (the one that holds
7952987A), and let it merge with the folders there or replace that slot's folder. The game reads the newest version.
''',
    'whiplash': '''GTA VI story save for Whiplash, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON WHIPLASH YET.

This is your backup of the game's 7952987A folder with that one save changed: {keeps}
1. Close the game.
2. In the game's data folder, rename the 7952987A folder (to 7952987A-before, for example), so you keep it.
3. Put the 7952987A folder from this zip in its place.
4. Start the game and load the save. To go back, delete the new folder and give the old one its name again.

A build with VIctory's F1 > IMPORT SAVE can import this zip instead: put it in the Saves folder beside the game.
''',
    'xbox': '''GTA VI story save in the Xbox Series format, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON AN XBOX.

{slot}/Save Game Data      the save: the game's ASAV container, version 2 (Xbox)
{slot}/Save Game Header    the 296-byte header the game keeps next to it

On an Xbox the game keeps these two blobs in a connected-storage container named {slot}. There is no known way yet to
copy a save to or from a retail Xbox Series console, so this is for tools that can, now or later.
''',
    'pcport': '''GTA VI story save for a PC port of the Xbox build, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON A REAL PORT YET. Keep a copy of your 7952987A folder before you replace it.

This is your 7952987A folder with that one save changed: {keeps}
1. Close the game.
2. In the game's data folder (the one that holds 7952987A), rename the 7952987A folder (to 7952987A-before, for
   example), so you keep it.
3. Put the 7952987A folder from this zip in its place.
4. Start the game and load the save. To go back, delete the new folder and give the old one its name again.

DB Stance Lab dates an edited save with the time you made it, so it is the newest save the game lists.
''',
    'pcport-folder': '''GTA VI story save for a PC port of the Xbox build, made by DB Stance Lab {version}: {what}.

EXPERIMENTAL: NOT TESTED ON A REAL PORT YET. Keep a copy of your saves folder first.

The zip holds one slot's folder, {folder}, with a newer version (v{n}) than the
one you have. With the game closed, copy the 7952987A folder in this zip into the game's data folder (the one that holds
7952987A), and let it merge with the folders there or replace that slot's folder. The game reads the newest version.
'''}


def platform_dir():
    return DATA / 'platform'


def platform_prune(root, keep=PLATFORM_KEEP):
    kept = sorted((p for p in root.glob('*') if XBOX_ID_RE.fullmatch(p.name)), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in kept[keep:]:
        shutil.rmtree(p, ignore_errors=True)


def platform_status():
    return dict(xbox_status(), maxUpload=platforms.MAX_UPLOAD, platforms=list(platforms.PLATFORMS), targets=list(PLATFORM_TARGETS))


def platform_store(name, data):
    name = str(name or '')[-200:]
    info = platforms.inspect(name, data)
    root = platform_dir() / 'uploads'
    uid = secrets.token_hex(12)
    d = root / uid
    d.mkdir(parents=True)
    (d / 'upload.bin').write_bytes(data)
    public = dict(info, id=uid, fileName=name.replace('\\', '/').rsplit('/', 1)[-1], created=int(time.time()))
    (d / 'info.json').write_text(json.dumps(public), 'utf-8')
    platform_prune(root)
    return public


def platform_upload(uid):
    d = platform_dir() / 'uploads' / str(uid)
    if not isinstance(uid, str) or not XBOX_ID_RE.fullmatch(uid) or not (d / 'info.json').is_file():
        raise Fail('platform_no_upload')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    return (d / 'upload.bin').read_bytes(), info


def platform_public(got, info, base=None):
    out = {'source': got['platform'], 'platforms': got['platforms'], 'kind': got['kind'], 'slot': got['slot'],
           'name': got['name'], 'title': got.get('title'), 'container': got.get('container') is not None,
           'fileName': info.get('fileName'), 'experimental': True, 'tested': False, 'base': None}
    if base is not None:
        out['base'] = {'kind': info.get('kind'), 'profile': info.get('profile'),
                       'saves': [{k: s.get(k) for k in ('slot', 'name', 'title', 'percent', 'supported')} for s in info.get('saves', [])]}
    return out


def platform_keep(dest, filename, jsav, platform):
    d = dest / 'platform'
    d.mkdir()
    if platform.get('container'):
        (d / 'container.asav').write_bytes(platform['container'])
    if platform.get('base'):
        (d / 'base.zip').write_bytes(platform['base'])
    sha = platform['containerSha256'] if 'containerSha256' in platform else \
        hashlib.sha256(jsav).hexdigest() if platform.get('container') else None
    info = dict(platform['info'], jsavSha256=sha)
    (d / 'info.json').write_text(json.dumps(info), 'utf-8')
    return {k: v for k, v in info.items() if k != 'jsavSha256'}


def platform_reload(folder):
    d = folder / 'platform'
    try:
        info = json.loads((d / 'info.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict):
        return None
    container = (d / 'container.asav').read_bytes() if (d / 'container.asav').is_file() else None
    base = (d / 'base.zip').read_bytes() if (d / 'base.zip').is_file() else None
    sha = info.pop('jsavSha256', None)
    return {'info': info, 'container': container, 'base': base, 'containerSha256': sha}


def platform_from_backup(folder, name, data, subtitle):
    try:
        container = xboxsave.unwrap_slayer((folder / 'chives.dat').read_bytes())
        if container is None:
            return None
        h = xboxsave.parse_header(container)
    except (OSError, xboxsave.XboxSaveError):
        return None
    got = {'platform': 'ps5', 'platforms': ['ps5'], 'kind': 'download', 'slot': h.slot, 'name': name, 'title': subtitle,
           'container': container}
    return {'info': platform_public(got, {'fileName': name}), 'container': container, 'base': None}


def platform_open(uid, save_id, source=None):
    if JOB['status'] == 'running' or STATE.get('localEdit'):
        raise Fail('busy')
    data, info = platform_upload(uid)
    got = platforms.extract(info.get('fileName') or '', data, save_id, xbox_keys())
    if source is not None:
        if source not in got['platforms']:
            raise Fail('bad_request')
        got['platform'] = source
    base = data if got.get('profile') is not None else None
    public = platform_public(got, info, base)
    open_decrypted(got['name'], got['jsav'], got.get('title') or '', {'info': public, 'container': got.get('container'), 'base': base})


def platform_source(body):
    if STATE.get('localEdit'):
        if body.get('selectionId') != STATE.get('selectionId'):
            raise Fail('selection_changed')
        sl = STATE['slots'][0]
        sess = Path(STATE['session'])
        kept = platform_reload(sess) or {}
        info = kept.get('info') or {}
        jsav = local_result(sl).read_bytes()
        slot = info.get('slot') or (xboxsave.AUTOSAVE_SLOT if sl['inner'] == 'memory.dat' else sl['inner'])
        return {'jsav': jsav, 'slot': slot, 'title': info.get('title') or sl.get('subtitle') or '', 'container': kept.get('container'),
                'containerSha256': kept.get('containerSha256'), 'base': kept.get('base'), 'source': info.get('source') or 'ps5',
                'name': sl['inner']}
    if JOB['status'] == 'running':
        raise Fail('busy')
    sl = slot_by_file(body.get('file') or '') if STATE['session'] else None
    if not sl:
        raise Fail('no_slot')
    original = slot_bytes(sl)
    edited = Path(STATE['session']) / 'mod' / Path(sl['dir']).name / sl['inner']
    jsav = edited.read_bytes() if sl.get('modified') and edited.is_file() else original
    container = None
    try:
        container = xboxsave.unwrap_slayer((Path(sl['dir']) / 'chives.dat').read_bytes())
    except OSError:
        pass
    slot = xboxsave.AUTOSAVE_SLOT if sl['inner'] == 'memory.dat' else sl['inner']
    return {'jsav': jsav, 'slot': slot, 'title': sl.get('subtitle') or '', 'container': container,
            'containerSha256': hashlib.sha256(original).hexdigest() if container else None, 'base': None, 'source': 'ps5',
            'name': sl['inner']}


def platform_base(body, src):
    b = body.get('base', 'source')
    if b == 'none':
        return None, None
    if b == 'source' or b is None:
        data = src.get('base')
        if data is None:
            return None, None
    else:
        data, info = platform_upload(b)
        if info.get('kind') not in ('profile', 'backup'):
            raise Fail('platform_not_a_profile')
    z, members = platforms.zip_members(data)
    return platforms.read_profile(z, members), data


def platform_percent(jsav):
    try:
        import checklist
        o = checklist.read(jsav, items=False)['overall']
        v = o.get('stored') if o.get('stored') is not None else o.get('computed')
        return float(v) if v is not None else 0.0
    except Exception:
        return 0.0


def platform_export(body):
    target = body.get('target')
    if target not in PLATFORM_TARGETS:
        raise Fail('bad_request')
    mode = body.get('mode') or None
    if mode is not None and mode not in PLATFORM_MODES[target]:
        raise Fail('bad_request')
    src = platform_source(body)
    dest = body.get('slot') or src['slot']
    if not isinstance(dest, str) or not platforms.STORY_RE.fullmatch(dest):
        raise Fail('platform_bad_slot')
    jsav = src['jsav']
    if target == 'ps5-file':
        data, name = money.repad(jsav), xboxsave.name_for(dest)
        summary = {'how': 'file'}
    else:
        if target == 'ps5-container' and dest == xboxsave.AUTOSAVE_SLOT and len(jsav) > savedit.AUTOSAVE_MAX:
            raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(jsav), savedit.AUTOSAVE_MAX))
        keys = xbox_keys()
        if keys is None:
            raise Fail('xbox_keys_missing')
        profile, _ = platform_base(body, src) if target in ('victory', 'whiplash', 'pcport') else (None, None)
        if mode is None:
            mode = {'xbox': 'blobs', 'ps5-container': 'container', 'victory': 'profile' if profile is not None else None,
                    'whiplash': 'backup' if profile is not None else 'folder',
                    'pcport': 'backup' if profile is not None else 'folder'}[target]
            if mode is None:
                raise Fail('platform_need_profile')
        if mode in ('profile', 'backup') and profile is None:
            raise Fail('platform_need_profile')
        container = src.get('container')
        unchanged = container is not None and src.get('containerSha256') == hashlib.sha256(jsav).hexdigest()
        template = None
        if container is None and profile is not None:
            found = next((s for s in platforms.profile_saves(profile) if s['slot'] == dest and s['asav']), None)
            template = found['asav'] if found else None
        version = xboxsave.PS5 if target == 'ps5-container' else xboxsave.XBOX
        asav = platforms.make_asav(jsav, keys, dest, version, container=container, original=jsav if unchanged else None,
                                   template=template, title=src['title'],
                                   percent=platform_percent(jsav) if container is None and template is None else None)
        fresh = target in ('victory', 'whiplash', 'pcport') and not (unchanged and dest == src['slot'])
        if fresh:
            asav = platforms.newest(asav, jsav, keys)
        h = xboxsave.parse_header(asav)
        what = '%s, "%s"' % (dest, h.title)
        if target == 'xbox':
            data, summary = platforms.xbox_zip(asav, dest, jsav, keys, PLATFORM_README['xbox'].format(version=VERSION, what=what, slot=dest))
            name = '%s-xbox.zip' % dest
        elif target == 'ps5-container':
            data, summary = platforms.ps5_container(asav, jsav, keys)
            name = xboxsave.name_for(dest)
        elif mode == 'folder':
            folder = platforms.TITLE_ID + '/' + platforms.SAVES + platforms.container_folder(dest)
            readme = PLATFORM_README['pcport-folder' if target == 'pcport' else 'victory-folder'].format(
                version=VERSION, what=what, folder=folder, n=platforms.folder_version(profile, dest))
            data, summary = platforms.slot_folder_zip(asav, dest, jsav, keys, profile, readme)
            name = 'DB Stance Lab - %s folder.zip' % dest
        elif target == 'pcport':
            readme = PLATFORM_README['pcport'].format(version=VERSION, what=what,
                                                      keeps='every other save, your profile and storage stay as they were in it.')
            data, summary = platforms.whiplash_backup(asav, dest, jsav, keys, profile, readme)
            name = 'DB Stance Lab - %s PC port.zip' % dest
        elif target == 'victory':
            keeps = ('It keeps your other saves and your VIctory profile as they were in the zip you gave DB Stance Lab.'
                     if mode == 'profile' else
                     'It holds only this save: VIctory replaces all your saves with it, and makes a new profile.')
            readme = PLATFORM_README['victory'].format(version=VERSION, what=what, keeps=keeps)
            data, summary = platforms.victory_import(asav, dest, jsav, keys, profile if mode == 'profile' else None, readme)
            name = 'DB Stance Lab - %s for VIctory.zip' % dest
        else:
            readme = PLATFORM_README['whiplash'].format(version=VERSION, what=what,
                                                         keeps='every other save, your profile and storage stay as they were in it.')
            data, summary = platforms.whiplash_backup(asav, dest, jsav, keys, profile, readme)
            name = 'DB Stance Lab - %s for Whiplash.zip' % dest
        summary.update(title=h.title, header='container' if container is not None else 'template' if template is not None else 'made',
                       unchanged=unchanged and dest == src['slot'], time=h.time, dated=fresh)
    root = platform_dir() / 'exports'
    eid = secrets.token_hex(12)
    d = root / eid
    d.mkdir(parents=True)
    (d / 'file').write_bytes(data)
    out = {'id': eid, 'name': name, 'size': len(data), 'target': target, 'mode': mode, 'slot': dest, 'from': src['slot'],
           'source': src['source'], 'summary': summary, 'experimental': True, 'tested': False, 'created': int(time.time())}
    (d / 'info.json').write_text(json.dumps(out), 'utf-8')
    platform_prune(root)
    return out


def platform_download(eid):
    d = platform_dir() / 'exports' / str(eid)
    if not isinstance(eid, str) or not XBOX_ID_RE.fullmatch(eid) or not (d / 'info.json').is_file():
        raise Fail('platform_no_export')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    return (d / 'file').read_bytes(), info


import encsave

ENC_DIR = 'encrypted'
ENC_TRANSIENT = ('work', 'export')
ENC_KEEP = 6


def enc_root():
    return DATA / 'encrypted'


def enc_crypto_ready():
    return bool(G.key) or _CRYPTO_FALLBACK is not None


def enc_backend():
    if G.key:
        return W
    if _CRYPTO_FALLBACK is not None:
        return _CRYPTO_FALLBACK
    raise Fail('not_signed_in')


def enc_store(name, data):
    try:
        saves = encsave.read_upload(name, data)
    except encsave.EncSaveError as e:
        raise Fail(e.code, e.detail)
    root = enc_root() / 'uploads'
    uid = secrets.token_hex(12)
    d = root / uid
    d.mkdir(parents=True)
    for n, b in saves.items():
        (d / n).write_bytes(b)
    public = {'id': uid, 'fileName': encsave.base_name(name), 'created': int(time.time()),
              'saves': [{'name': n, 'inner': encsave.inner_name(n), 'size': len(b), 'autosave': n == encsave.AUTOSAVE_IMAGE}
                        for n, b in saves.items()]}
    (d / 'info.json').write_text(json.dumps(public), 'utf-8')
    platform_prune(root, ENC_KEEP)
    return public


def enc_upload(uid, name):
    d = enc_root() / 'uploads' / str(uid)
    if not isinstance(uid, str) or not XBOX_ID_RE.fullmatch(uid) or not (d / 'info.json').is_file():
        raise Fail('enc_no_upload')
    info = json.loads((d / 'info.json').read_text('utf-8'))
    if not isinstance(name, str) or name not in [s['name'] for s in info.get('saves', [])] or not (d / name).is_file():
        raise Fail('bad_slot')
    return d / name, info


def enc_keep(keep, image, top, info):
    name = info['name']
    (keep / 'image').mkdir(parents=True)
    shutil.copyfile(image, keep / 'image' / name)
    shutil.copytree(top, keep / 'source' / name)
    (keep / 'info.json').write_text(json.dumps(info), 'utf-8')


def enc_info(enc):
    try:
        info = json.loads((Path(enc) / 'info.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    return info if isinstance(info, dict) and encsave.IMAGE_RE.fullmatch(str(info.get('name'))) else None


def enc_title(enc):
    return (enc_info(enc) or {}).get('subtitle') or None


def enc_export_info(enc):
    try:
        meta = json.loads((Path(enc) / 'export' / 'export.json').read_text('utf-8'))
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) and (Path(enc) / 'export' / str(meta.get('name'))).is_file() else None


def enc_public(dest):
    dest = Path(dest)
    enc = dest / ENC_DIR
    info = enc_info(enc)
    if info is None:
        return None
    out = {k: info.get(k) for k in ('name', 'inner', 'size', 'account', 'titleId', 'fileName')}
    out.update(experimental=True, tested=False, export=None)
    meta = enc_export_info(enc)
    if meta:
        edited = dest / 'edited' / info['inner']
        current = edited if edited.is_file() else dest / 'dec' / info['name'] / info['inner']
        try:
            now = hashlib.sha256(current.read_bytes()).hexdigest()
        except OSError:
            now = None
        out['export'] = {k: meta.get(k) for k in ('name', 'size', 'account', 'accountChanged', 'time', 'created')}
        out['export']['cloudRisk'] = meta.get('cloudRisk') is True
        out['export']['upToDate'] = now is not None and now == meta.get('jsavSha256')
    return out


def enc_refresh():
    if STATE.get('localEdit') and STATE.get('encrypted') and STATE.get('session'):
        STATE['encrypted'] = enc_public(STATE['session'])


def enc_open_start(uid, name):
    with LOCK:
        if JOB['status'] == 'running' or STATE.get('localEdit'):
            raise Fail('busy')
    image, info = enc_upload(uid, name)
    backend = enc_backend()
    return start_job('enc-open', lambda: job_enc_open(image, name, info, backend))


def job_enc_open(image, name, upload, backend):
    stage('enc_decrypting')
    work = enc_root() / 'work' / secrets.token_hex(12)
    work.mkdir(parents=True)
    try:
        try:
            slot = load_slot(work, name, image, backend)
        except Unreadable as u:
            raise Fail({'damaged': 'enc_decrypt_bad_backup' if u.backup else 'enc_decrypt_bad',
                        'decrypt': 'enc_decrypt_failed', 'empty': 'enc_save_empty'}.get(u.why, 'save_layout_changed'), name)
        stage('enc_checking')
        top = Path(slot['dir'])
        problem = encsave.sce_sys_problem(str(top))
        if problem:
            raise Fail(problem, 'the decrypted copy of %s' % name)
        sfo_raw = (top / 'sce_sys' / 'param.sfo').read_bytes()
        try:
            account = encsave.account_of(sfo_raw)
            encsave.newer_chives((top / 'chives.dat').read_bytes())
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        size = image.stat().st_size
        said = encsave.image_size_of(str(top))
        if said is not None and said != size:
            log('chives.json says the image had %d bytes; the file has %d' % (said, size))
        try:
            log(encsave.allocation_line(name, encsave.check_allocation(str(top))))
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        sfo = sfo_fields(top / 'sce_sys' / 'param.sfo')
        subtitle = sfo.get('SUBTITLE') if isinstance(sfo.get('SUBTITLE'), str) else ''
        title_id = sfo.get('TITLE_ID') if isinstance(sfo.get('TITLE_ID'), str) else ''
        inner = slot['inner']
        info = {'name': name, 'inner': inner, 'size': size, 'account': account, 'titleId': title_id[:16], 'subtitle': subtitle,
                'fileName': upload.get('fileName'), 'sha256': backup_digest(image), 'created': int(time.time())}
        log('Encrypted save %s: %d bytes, %s, %s' % (name, size, title_id or 'no title ID',
                                                     'an account never activated for PSN' if account == '0' * 16 else 'an activated account'))
        keep = work / 'keep'
        enc_keep(keep, image, top, info)
        data = (top / inner).read_bytes()
        open_decrypted(inner, data, subtitle, platform_from_backup(top, inner, data, subtitle),
                       saved_at=savetimes.from_params(sfo.get('PARAMS')), encrypted=keep, in_job=True)
        stage('enc_opened')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def enc_export_start(body):
    with LOCK:
        if not STATE.get('localEdit') or body.get('selectionId') != STATE.get('selectionId'):
            raise Fail('selection_changed')
        if not STATE.get('encrypted'):
            raise Fail('enc_not_open')
        if JOB['status'] == 'running':
            raise Fail('busy')
        selection, info = STATE['selectionId'], enc_info(Path(STATE['session']) / ENC_DIR)
    if info is None:
        raise Fail('enc_not_open')
    given = body.get('account')
    try:
        account = info['account'] if given in (None, '') else encsave.checked_account(given)
    except encsave.EncSaveError as e:
        raise Fail(e.code, e.detail)
    backend = enc_backend()
    return start_job('enc-export', lambda: job_enc_export(selection, account, backend))


def job_enc_export(selection, account, backend):
    with LOCK:
        if not STATE.get('localEdit') or STATE.get('selectionId') != selection:
            raise Fail('selection_changed')
        sess, slot = Path(STATE['session']), STATE['slots'][0]
    enc = sess / ENC_DIR
    info = enc_info(enc)
    if info is None:
        raise Fail('enc_not_open')
    name = info['name']
    stage('enc_preparing')
    jsav = local_result(slot).read_bytes()
    if name == savedit.AUTOSAVE_FILE and len(jsav) > savedit.AUTOSAVE_MAX:
        raise Fail('save_autosave_too_big', '%d bytes, at most %d' % (len(jsav), savedit.AUTOSAVE_MAX))
    work = enc / 'work'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        try:
            z, made = encsave.build_workspace(str(enc / 'source' / name), name, jsav, account, str(work))
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        log('Export: header time %d, %s account%s' % (made['time'], 'zero' if made['account'] == '0' * 16 else 'the',
                                                      ' (changed from the save\'s own)' if made['accountChanged'] else ''))
        log(encsave.allocation_line(name, made['allocation']))
        stage('encrypting')
        out = work / ('out-' + name)
        backend.encrypt(z, made['account'], str(out), on_status=lambda s: log('encrypt: ' + s))
        stage('enc_checking')
        try:
            encsave.check_result(str(out), info['size'])
        except encsave.EncSaveError as e:
            raise Fail(e.code, e.detail)
        risk = bool(allocation_warning(out, made['allocation'], name))
        exp = enc / 'export'
        shutil.rmtree(exp, ignore_errors=True)
        exp.mkdir()
        os.replace(out, exp / name)
        meta = {'name': name, 'size': info['size'], 'account': made['account'], 'accountChanged': made['accountChanged'],
                'time': made['time'], 'created': int(time.time()), 'jsavSha256': hashlib.sha256(jsav).hexdigest(),
                'cloudRisk': risk}
        (exp / 'export.json').write_text(json.dumps(meta), 'utf-8')
        with LOCK:
            if STATE.get('session') == str(sess):
                STATE['encrypted'] = enc_public(sess)
        stage('enc_exported')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def enc_download(selection):
    with LOCK:
        if not STATE.get('localEdit') or selection != STATE.get('selectionId') or not STATE.get('encrypted'):
            raise Fail('selection_changed')
        enc = Path(STATE['session']) / ENC_DIR
    meta = enc_export_info(enc)
    if meta is None:
        raise Fail('enc_no_export')
    return (enc / 'export' / meta['name']).read_bytes(), meta['name']


def content_disposition(name):
    from urllib.parse import quote
    plain = re.sub(r'[^A-Za-z0-9 ._()-]', '_', name) or 'save'
    return 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (plain, quote(name))


class H(BaseHTTPRequestHandler):
    server_version = "DBStanceLab"

    def log_message(self, *a):
        pass

    def _send(self, code, obj=None, raw=None, ctype='application/json; charset=utf-8', headers=None):
        body = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        if 'Cache-Control' not in (headers or {}):
            self.send_header('Cache-Control', 'no-store')
        self.end_headers(); self.wfile.write(body)

    def _octets(self, n, limit=xboxsave.MAX_FILE, empty=False):
        if self.headers.get_content_type() != 'application/octet-stream' or not (0 if empty else 1) <= n <= limit:
            raise Fail('xbox_bad_upload', 'application/octet-stream, 1 to %d bytes' % limit)
        data = self.rfile.read(n) if n else b''
        if len(data) != n:
            raise Fail('xbox_bad_upload', 'the upload ended early')
        return data

    def _json_body(self, n):
        if not 0 < n <= 65536:
            raise Fail('bad_request')
        body = json.loads(self.rfile.read(n) or b'{}')
        if not isinstance(body, dict):
            raise Fail('bad_request')
        return body

    def _xbox(self, method, url, n=0):
        path, q = url.path, parse_qs(url.query)
        try:
            try:
                local = ipaddress.ip_address(self.client_address[0]).is_loopback
            except ValueError:
                local = False
            if not local:
                return self._send(403, {'error': 'forbidden'})
            if method == 'GET' and path == '/api/xbox/status':
                return self._send(200, xbox_status())
            if method == 'GET' and path == '/api/xbox/jsav':
                d = xbox_import_dir((q.get('id') or [''])[0])
                name = json.loads((d / 'info.json').read_text('utf-8'))['name']
                return self._send(200, raw=(d / 'save.jsav').read_bytes(), ctype='application/octet-stream',
                                  headers={'Content-Disposition': 'attachment; filename="%s"' % name})
            if method == 'POST' and path == '/api/xbox/inspect':
                return self._send(200, xboxsave.detect(self._octets(n)))
            if method == 'POST' and path == '/api/xbox/import':
                return self._send(200, xbox_import(self._octets(n)))
            if method == 'POST' and path == '/api/xbox/export':
                if q.get('slot'):
                    if JOB['status'] == 'running':
                        raise Fail('busy')
                    data = xbox_export_slot(q['slot'][0])
                elif q.get('id'):
                    data = xbox_export_import(q['id'][0], self._octets(n, empty=True) if n else None)
                else:
                    raise Fail('bad_request')
                z, name = xbox_zip(data)
                return self._send(200, raw=z, ctype='application/zip',
                                  headers={'Content-Disposition': 'attachment; filename="%s"' % name})
            if method == 'GET' and path == '/api/platform/status':
                return self._send(200, platform_status())
            if method == 'POST' and path == '/api/platform/inspect':
                return self._send(200, platform_store((q.get('name') or [''])[0], self._octets(n, limit=platforms.MAX_UPLOAD)))
            if method == 'POST' and path == '/api/platform/open':
                body = self._json_body(n)
                platform_open(body.get('id'), body.get('save'), body.get('platform'))
                return self._send(200, public_state())
            if method == 'POST' and path == '/api/platform/export':
                return self._send(200, platform_export(self._json_body(n)))
            if method == 'GET' and path == '/api/platform/download':
                data, info = platform_download((q.get('id') or [''])[0])
                return self._send(200, raw=data, ctype='application/zip' if info['name'].endswith('.zip') else 'application/octet-stream',
                                  headers={'Content-Disposition': content_disposition(info['name'])})
            if method == 'POST' and path == '/api/xbox/keys':
                if self.headers.get_content_type() == 'application/octet-stream':
                    if n > xboxsave.MAX_KEY_FILE:
                        raise Fail('xbox_keys_unknown', 'file too big for the key file')
                    xbox_install_keys(self._octets(n, limit=xboxsave.MAX_KEY_FILE))
                else:
                    body = json.loads(self.rfile.read(n) or b'{}') if 0 < n <= 4096 else {}
                    if not isinstance(body, dict):
                        raise Fail('bad_request')
                    if body.get('forget') is True:
                        (xbox_dir() / 'keys.json').unlink(missing_ok=True)
                    elif body.get('fetch') is True:
                        xbox_fetch_keys()
                    else:
                        raise Fail('bad_request')
                return self._send(200, xbox_status())
            return self._send(404, {'error': 'not_found'})
        except xboxsave.XboxSaveError as e:
            return self._send(409, {'error': e.code, 'detail': e.detail})
        except Fail as e:
            return self._send(409, {'error': e.code, 'detail': str(e.detail)})
        except (KeyError, ValueError) as e:
            return self._send(400, {'error': 'bad_request', 'detail': repr(e)[:300]})
        except Exception as e:
            return self._send(500, {'error': 'internal', 'detail': scrub(repr(e))[:300]})

    def _enc(self, method, url, n=0):
        path, q = url.path, parse_qs(url.query)
        try:
            if method == 'POST' and path == '/api/local-enc/inspect':
                return self._send(200, enc_store((q.get('name') or [''])[0], self._octets(n, limit=encsave.MAX_UPLOAD)))
            if method == 'POST' and path == '/api/local-enc/open':
                body = self._json_body(n)
                return self._send(200, {'job': enc_open_start(body.get('id'), body.get('name'))})
            if method == 'POST' and path == '/api/local-enc/export':
                return self._send(200, {'job': enc_export_start(self._json_body(n))})
            if method == 'GET' and path == '/api/local-enc/download':
                data, name = enc_download((q.get('selectionId') or [''])[0])
                return self._send(200, raw=data, ctype='application/octet-stream',
                                  headers={'Content-Disposition': content_disposition(name)})
            return self._send(404, {'error': 'not_found'})
        except xboxsave.XboxSaveError as e:
            return self._send(409, {'error': e.code, 'detail': e.detail})
        except Fail as e:
            return self._send(409, {'error': e.code, 'detail': str(e.detail)})
        except (KeyError, ValueError) as e:
            return self._send(400, {'error': 'bad_request', 'detail': repr(e)[:300]})
        except Exception as e:
            return self._send(500, {'error': 'internal', 'detail': scrub(repr(e))[:300]})

    def _local_only(self, token=True):
        REQUEST.loopback = False
        try:
            client = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        REQUEST.loopback = client.is_loopback
        path = urlsplit(self.path).path
        if not client.is_loopback and (path.startswith(('/api/local-', '/api/xbox-cloud/', '/api/worker/')) or path in
                ('/api/open-history', '/api/recover-slot', '/api/offline-backups', '/api/open-backup-slot')
                or (getattr(self, 'command', '') == 'POST' and path.startswith(('/api/outfit-art', '/api/calib/')))
                or (STATE.get('localEdit') and path.startswith('/api/'))):
            return False
        if not any(client in net for net in ALLOW_NETS):
            return False
        host = (self.headers.get('Host') or '').split(':')[0]
        if host not in OK_HOSTS:
            return False
        o = self.headers.get('Origin')
        if o and re.fullmatch(r'https?://(%s)(:\d+)?' % '|'.join(re.escape(h) for h in OK_HOSTS), o) is None:
            return False
        return not (token and TOKEN) or self._has_token()

    def _has_token(self):
        if not TOKEN:
            return True
        got = self.headers.get('X-StanceLab-Token')
        if got is None:
            for part in (self.headers.get('Cookie') or '').split(';'):
                name, _, value = part.strip().partition('=')
                if name == COOKIE:
                    got = value
                    break
        return got is not None and secrets.compare_digest(got.encode('utf-8', 'replace'), TOKEN.encode('ascii'))

    def _start_session(self, given):
        if not self._local_only(token=False) or not secrets.compare_digest(given.encode('utf-8', 'replace'), TOKEN.encode('ascii')):
            return self._send(403, {'error': 'forbidden'})
        self.send_response(303)
        self.send_header('Location', '/')
        self.send_header('Set-Cookie', '%s=%s; Path=/; HttpOnly; SameSite=Strict' % (COOKIE, TOKEN))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if TOKEN and path == '/' and 'sg_token' in parse_qs(url.query):
            return self._start_session(parse_qs(url.query)['sg_token'][0])
        if not self._local_only():
            if TOKEN and not path.startswith('/api/') and self._local_only(token=False):
                return self._send(403, raw=CLOSED_PAGE, ctype='text/html; charset=utf-8')
            return self._send(403, {'error': 'forbidden'})
        if path.startswith(('/api/xbox/', '/api/platform/')):
            return self._xbox('GET', url)
        if path.startswith('/api/local-enc/'):
            return self._enc('GET', url)
        if path == '/api/local-support-log':
            return self._send(200, raw=support_text().encode('utf-8'), ctype='text/plain; charset=utf-8',
                              headers={'Content-Disposition': content_disposition(time.strftime('stance-lab-log-%Y%m%d-%H%M.txt'))})
        if path == '/api/local-history':
            with LOCK:
                history = snapshot_history()
                recoveries = [{'id': recovery_key(copy), 'date': date, 'created': int(recovery_made(copy))}
                                  for date in sorted(history, reverse=True) for copy in recovery_copies(history[date])]
                return self._send(200, {'sessions': sorted(history, reverse=True), 'recoveries': recoveries,
                                            'sent': [k for k, p in history.items() if (p / 'uploaded').exists()]})
        if path == '/api/state':
            LAST_SEEN['t'] = time.time()
            return self._send(200, public_state(polling=parse_qs(url.query).get('verifyBackup') != ['1']))
        if path == '/api/models3d':
            return self._send(200, models3d.index(CFG))
        if path.startswith('/api/outfit-art/'):
            got = outfit_art_file(path[len('/api/outfit-art/'):])
            if not got:
                return self._send(404, {'error': 'not_found'})
            return self._send(200, raw=got[0], ctype=got[1], headers={'X-Content-Type-Options': 'nosniff'})
        if path == '/api/garage/mods':
            try:
                import garage
                models = [x for v in parse_qs(url.query).get('model') or [] for x in v.split(',') if x][:400]
                return self._send(200, garage.mod_catalogue(models))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garage/stock':
            try:
                import garage
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                return self._send(200, {'mods': garage.stock_build(q.get('model', ''), bool(q.get('police')), q.get('variant'),
                                                                   bool(q.get('policeSpec')), q.get('standout'))})
            except Exception as e:
                return self._send(400 if type(e).__name__ == 'FeatureError' else 500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path == '/api/garage/partswap':
            try:
                import garage
                q = parse_qs(url.query)
                model, donor = (q.get('model') or [''])[0], (q.get('donor') or [None])[0]
                return self._send(200, garage.partswap_catalogue(model, donor))
            except Exception as e:
                code = str(e) if type(e).__name__ == 'FeatureError' else 'internal'
                return self._send(400 if code != 'internal' else 500, {'error': code, 'detail': repr(e)[:300]})
        if path == '/api/garage':
            slot = slot_by_file((parse_qs(url.query).get('file') or [''])[0]) if STATE['session'] else None
            if not slot:
                return self._send(404, {'error': 'no_slot'})
            try:
                return self._send(200, raw=slot_garage(slot))
            except Exception as e:
                return self._send(500, {'error': 'internal', 'detail': repr(e)[:300]})
        if path.startswith('/mm-hq/'):
            import hqpack
            got = hqpack.read(ROOT, path[len('/mm-hq/'):], DATA)
            if got is None:
                return self._send(404, {'error': 'not_found'})
            return self._send(200, raw=got[0], ctype=got[1], headers={'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'max-age=86400'})
        if path == '/api/calib':
            import calibrefs
            return self._send(200, {'refs': calibrefs.refs(DATA)}, headers={'Cache-Control': 'no-store'})
        if path.startswith('/calib/'):
            import calibrefs
            got = calibrefs.read(DATA, path[len('/calib/'):])
            if got is None:
                return self._send(404, {'error': 'not_found'})
            return self._send(200, raw=got[0], ctype=got[1], headers={'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'max-age=3600'})
        if path in ('/api/project', '/api/announce', '/api/about'):
            import project
            if path == '/api/project':
                return self._send(200, project.info(ROOT, VERSION))
            if path == '/api/about':
                return self._send(200, {'text': project.about(ROOT)}, headers={'Cache-Control': 'no-store'})
            return self._send(200, project.announcements(ROOT, VERSION, updater.Fetcher(G.proxy, user_agent=garlic.user_agent(ENGINE_VERSION))))
        if path == '/api/hq':
            import hqpack
            return self._send(200, hqpack.info(ROOT))
        if path == '/api/models':
            import modelpack, project
            return self._send(200, modelpack.status(ROOT, project.info(ROOT, VERSION)['modelsUrl']), headers={'Cache-Control': 'no-store'})
        base, rel = UI, path.lstrip('/')
        f = (base / (rel or 'index.html')).resolve()
        if UI != UI_BASE and (base.resolve() not in f.parents or not f.is_file()):
            base = UI_BASE
            f = (base / (rel or 'index.html')).resolve()
        if base.resolve() not in f.parents or not f.is_file():
            return self._send(404, {'error': 'not_found'})
        data = f.read_bytes()
        if f.name == 'index.html':
            data = re.sub(rb'(src|href)="([^"?]+\.(?:js|css))"',
                          rb'\1="\2?v=' + VERSION.encode() + rb'"', data)
        elif f.suffix == '.js':
            data = re.sub(rb'''((?:\bfrom|\bimport)\s*\(?\s*['"])(\./[^'"?]+\.js)(['"])''',
                          rb'\1\2?v=' + VERSION.encode() + rb'\3', data)
        headers = {'X-Content-Type-Options': 'nosniff'}
        if f.suffix == '.html':
            headers.update({'Content-Security-Policy': models3d.page_csp(data, CFG), 'Referrer-Policy': 'no-referrer'})
        ctype = STATIC_TYPES.get(f.suffix.lower()) or mimetypes.guess_type(str(f))[0] or 'application/octet-stream'
        self._send(200, raw=data, ctype=ctype + ('; charset=utf-8' if f.suffix in ('.html', '.js', '.mjs', '.css') else ''), headers=headers)

    def do_POST(self):
        if not self._local_only():
            return self._send(403, {'error': 'forbidden'})
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if urlsplit(self.path).path.startswith('/api/xbox-cloud/'):
                if urlsplit(self.path).path == '/api/xbox-cloud/prepared':
                    raw = self._octets(n, limit=xboxsave.MAX_FILE)
                    container = parse_qs(urlsplit(self.path).query).get('container', [''])[0]
                    return self._send(200, xbox_cloud().dispatch('prepared', {'container': container, 'data': raw}))
                if not 0 <= n <= 131072:
                    raise Fail('bad_request')
                action = urlsplit(self.path).path[len('/api/xbox-cloud/'):]
                if not re.fullmatch(r'[a-z]{2,12}', action):
                    raise Fail('bad_request')
                return self._send(200, xbox_cloud().dispatch(action, self._json_body(n)))
            if urlsplit(self.path).path.startswith(('/api/xbox/', '/api/platform/')):
                return self._xbox('POST', urlsplit(self.path), n)
            if urlsplit(self.path).path.startswith('/api/local-enc/'):
                return self._enc('POST', urlsplit(self.path), n)
            if urlsplit(self.path).path == '/api/models/recheck':
                import hqpack
                if n:
                    self.rfile.read(min(n, 4096))
                hqpack.reset()
                return self._send(200, hqpack.info(ROOT))
            if urlsplit(self.path).path == '/api/models/stop':
                import modelpack
                if n:
                    self.rfile.read(min(n, 4096))
                modelpack.stop()
                return self._send(200, {'stopped': True})
            if urlsplit(self.path).path == '/api/models/download':
                import modelpack
                if not getattr(REQUEST, 'loopback', False) or not 0 < n <= 4096:
                    raise Fail('bad_request')
                try:
                    modelpack.start(ROOT, self._json_body(n).get('url'), garlic.user_agent(ENGINE_VERSION))
                except ValueError as e:
                    raise Fail(str(e))
                return self._send(200, {'started': True})
            if urlsplit(self.path).path.startswith('/api/calib/'):
                import calibrefs
                q = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
                act = urlsplit(self.path).path[len('/api/calib/'):]
                try:
                    if act == 'add':
                        if self.headers.get_content_type() != 'application/octet-stream' or not 0 < n <= calibrefs.MAX:
                            raise Fail('bad_request')
                        data = self.rfile.read(n)
                        return self._send(200, {'refs': calibrefs.add(DATA, q.get('guid'), q.get('label'), data)})
                    if n:
                        self.rfile.read(n)
                    if act == 'update':
                        return self._send(200, {'refs': calibrefs.update(DATA, q.get('file'), q.get('guid'), q.get('label'))})
                    if act == 'remove':
                        return self._send(200, {'refs': calibrefs.remove(DATA, q.get('file'))})
                except ValueError as e:
                    raise Fail(str(e))
                raise Fail('bad_request')
            if urlsplit(self.path).path == '/api/local-open':
                if self.headers.get_content_type() != 'application/octet-stream' or not 0 < n <= MAX_RECOVERY:
                    raise Fail('invalid_recovery_file')
                data = self.rfile.read(n)
                if len(data) != n:
                    raise Fail('invalid_recovery_file')
                open_decrypted(parse_qs(urlsplit(self.path).query).get('name', [''])[0], data)
                return self._send(200, public_state())
            body = json.loads(self.rfile.read(n) or b'{}') if n else {}
            path = self.path.split('?')[0]
            if path == '/api/local-reopen':
                entry = next((e for e in local_edit_files() if e['id'] == body.get('id')), None)
                if not entry:
                    raise Fail('bad_slot')
                saved = DATA / 'decrypted-edits' / entry['id'] / 'edited' / entry['name']
                if not 0 < saved.stat().st_size <= MAX_RECOVERY:
                    raise Fail('invalid_recovery_file')
                kept = platform_reload(DATA / 'decrypted-edits' / entry['id'])
                enc = DATA / 'decrypted-edits' / entry['id'] / ENC_DIR
                open_decrypted(entry['name'], saved.read_bytes(), (kept or {}).get('info', {}).get('title') or enc_title(enc) or '',
                               kept, saved_at=entry['savedAt'], encrypted=enc if entry['encrypted'] else None)
                return self._send(200, public_state())
            if path == '/api/open-history':
                name = body.get('session')
                with LOCK:
                    if JOB['status'] == 'running' or STATE.get('localEdit'):
                        raise Fail('busy')
                    if not STATE.get('console'):
                        raise Fail('no_console')
                    if not isinstance(name, str) or not re.fullmatch(r'[0-9]{8}-[0-9]{6}(?:/[0-9a-f]{24})?', name):
                        raise Fail('bad_slot')
                    if not restore_session(selected_session=name):
                        raise Fail('incomplete_backup')
                    JOB.update(id=JOB['id'] + 1, kind=None, stage=None, status='idle', progress=None,
                               error=None, hint=None, log=[], needPower=False, accounts=None, wait=None)
                    CACHE.clear()
                return self._send(200, public_state())
            if path == '/api/local-close':
                close_decrypted(body.get('selectionId'))
                return self._send(200, public_state())
            if path == '/api/local-delete':
                delete_local_item(body.get('kind'), body.get('id'))
                return self._send(200, {'ok': True, 'state': public_state()})
            if STATE.get('localEdit'):
                if path not in ('/api/patch', '/api/cancel', '/api/quit', '/api/network', '/api/restore', '/api/garage/share',
                                '/api/garage/import'):
                    raise Fail('selection_changed')
                if path in ('/api/patch', '/api/restore') and body.get('selectionId') != STATE['selectionId']:
                    raise Fail('selection_changed')
                if path == '/api/restore':
                    with LOCK:
                        if JOB['status'] == 'running':
                            raise Fail('busy')
                        sl = slot_by_file(body.get('slot')) if STATE.get('xboxCloudSession') else STATE['slots'][0]
                        if sl is None:
                            raise Fail('bad_slot')
                        (Path(STATE['session']) / 'edited' / sl['inner']).unlink(missing_ok=True)
                        sl.update(modified=False, applied=None, changes=[])
                        enc_refresh()
                    xbox_sync()
                    return self._send(200, public_state())
            elif path in ('/api/patch', '/api/restore') and body.get('selectionId') and body['selectionId'] != STATE.get('selectionId'):
                raise Fail('selection_changed')
            if path == '/api/discover':
                cons = discover()
                return self._send(200, {'consoles': cons})
            if path == '/api/console':
                c = probe_host(body['host'])
                if not c:
                    raise Fail('console_not_found')
                _select_console(c)
                return self._send(200, public_state())
            if path == '/api/console/last':
                try:
                    host = json.loads((DATA / 'last_console.json').read_text('utf-8')).get('host')
                except (OSError, ValueError, AttributeError):
                    host = None
                c = probe_host(host) if isinstance(host, str) and host else None
                if not c:
                    return self._send(200, {'found': False})
                _select_console(c)
                return self._send(200, {'found': True, 'state': public_state()})
            if path == '/api/network':
                ok = G.reachable()
                with LOCK:
                    STATE['network'] = {'ok': ok, 'proxy': bool(G.proxy)}
                return self._send(200, STATE['network'])
            if path == '/api/cancel':
                CANCEL.set(); kill_proc()
                return self._send(200, {'ok': True})
            if path == '/api/quit':
                if JOB['status'] == 'running' and JOB['stage'] in ('console_connected', 'transferring', 'waiting_receipts'):
                    raise Fail('busy')
                self._send(200, {'ok': True})
                threading.Thread(target=lambda: (time.sleep(0.3), kill_proc(), cleanup_session_pairings(), os._exit(0)), daemon=True).start()
                return
            if path == '/api/pair/settings':
                set_remember_pairing(body.get('remember'))
                return self._send(200, public_state())
            if path.startswith('/api/update/'):
                raise Fail('not_found')
            if path == '/api/signin':
                signin_start()
                return self._send(200, garlic_state())
            if path == '/api/signin/cancel':
                signin_cancel()
                return self._send(200, garlic_state())
            if path == '/api/signout':
                sign_out()
                return self._send(200, garlic_state())
            if not STATE.get('localEdit') and not STATE['console']:
                raise Fail('no_console')
            if path == '/api/pair/forget':
                forget_pairing()
                return self._send(200, public_state())
            if not STATE.get('localEdit') and path in NEEDS_SIGNIN and not G.key and not own_alone():
                raise Fail('not_signed_in')
            if path == '/api/pair':
                return self._send(200, {'job': start_job('pair', job_pair)})
            if path == '/api/download':
                return self._send(200, {'job': start_job('download', lambda: job_download(body.get('reuse') is True))})
            if path == '/api/retry-decrypt':
                return self._send(200, {'job': start_job('download', job_retry_decrypt)})
            if path == '/api/choose-account':
                choose_account(body.get('owner'), body.get('title'))
                return self._send(200, {'ok': True})
            if not STATE['session']:
                raise Fail('no_session')
            if path == '/api/decrypt-slot':
                if body.get('selectionId') != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                name = body.get('file')
                if not isinstance(name, str) or not any_slot(name):
                    raise Fail('bad_slot')
                request_decrypt(name)
                return self._send(200, public_state())
            if path in ('/api/garage/share', '/api/garage/import'):
                import vehicleshare
                import featurelib as _fl
                slot = slot_by_file(body.get('file') or '') if STATE['session'] else None
                if not slot:
                    raise Fail('bad_slot')
                b = slot_bytes(slot)
                try:
                    if path == '/api/garage/share':
                        keys = body.get('keys') if 'keys' in body else [body.get('key')]
                        if not isinstance(keys, list) or not 1 <= len(keys) <= vehicleshare.MAX_CARS:
                            raise _fl.FeatureError('bad_request')
                        cars = [vehicleshare.export(b, k) for k in keys]
                        out = {'cars': cars, 'experimental': True, 'tested': vehicleshare.TESTED,
                               'file': vehicleshare.build_file([dict(c['car'], label=c['label']) for c in cars]),
                               'fileExt': vehicleshare.FILE_EXT}
                        return self._send(200, out)
                    if isinstance(body.get('car'), dict):
                        cars = [body['car']]
                    else:
                        cars = vehicleshare.read({'code': body['code']} if 'code' in body else {'file': body['text']} if 'text' in body else {})
                    target = body.get('target')
                    if target is not None and (not isinstance(target, dict) or len(cars) != 1):
                        raise _fl.FeatureError('bad_request')
                    return self._send(200, {'cars': [vehicleshare.preview(b, c, target, body.get('plate'), body.get('name'))
                                                     for c in cars], 'experimental': True, 'tested': vehicleshare.TESTED})
                except _fl.FeatureError as e:
                    return self._send(200, {'refused': str(e), 'detail': getattr(e, 'detail', None)})
            if path == '/api/copy-slot':
                if body.get('selectionId') != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                src, dst = body.get('from'), body.get('to')
                return self._send(200, {'job': start_job('patch', lambda: job_copy_slot(src, dst))})
            if path == '/api/patch':
                slot = body['slot']
                if not isinstance(slot, str) or not slot_by_file(slot):
                    raise Fail('bad_slot')
                edits = patch_edits(body)
                return self._send(200, {'job': start_job('patch', lambda: job_patch(slot, edits))})
            if path == '/api/restore':
                slot_file = body.get('slot')
                if slot_file is not None and not (isinstance(slot_file, str) and slot_by_file(slot_file)):
                    raise Fail('bad_slot')
                return self._send(200, {'job': start_job('restore', lambda: job_restore(slot_file))})
            if path == '/api/upload':
                to = body.get('to') if isinstance(body, dict) else None
                if to is not None:
                    if not isinstance(to, str) or not re.fullmatch(r'[0-9a-fA-F]{8}', to) or \
                            to.lower() not in [u['id'] for u in STATE.get('users') or []]:
                        raise Fail('bad_request')
                    if not STATE['session'] or to.lower() == str((STATE['user'] or {}).get('id', '')).lower():
                        to = None
                if not to and not STATE['readyToUpload']:
                    raise Fail('nothing_to_upload')
                ipv4 = isinstance(body, dict) and body.get('ipv4') is True
                global_ipv6 = isinstance(body, dict) and body.get('globalIpv6') is True
                overwrite = isinstance(body, dict) and body.get('overwrite') is True
                return self._send(200, {'job': start_job('upload', lambda: job_upload(to, ipv4, global_ipv6, overwrite))})
            self._send(404, {'error': 'not_found'})
        except Fail as e:
            slog('api', 'POST %s -> %s %s' % (urlsplit(self.path).path, e.code, e.detail))
            self._send(409, {'error': e.code, 'detail': str(e.detail)})
        except (KeyError, ValueError) as e:
            slog('api', 'POST %s -> bad_request %r' % (urlsplit(self.path).path, e))
            self._send(400, {'error': 'bad_request', 'detail': repr(e)})
        except Exception as e:
            slog('api', 'POST %s -> internal\n%s' % (urlsplit(self.path).path, traceback.format_exc()))
            self._send(500, {'error': 'internal', 'detail': repr(e)})


def already_running():
    import urllib.request
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request('http://127.0.0.1:%d/api/state' % PORT, headers={'X-StanceLab-Token': TOKEN} if TOKEN else {})
        with op.open(req, timeout=2) as r:
            return 'titles' in json.loads(r.read().decode('utf-8'))
    except Exception:
        return False


def lifeline_watch():
    try:
        while os.read(0, 4096):
            pass
    except OSError:
        pass
    kill_proc()
    cleanup_session_pairings()
    os._exit(0)


def idle_watch():
    while True:
        time.sleep(30)
        if JOB['status'] != 'running' and time.time() - LAST_SEEN['t'] > 600:
            kill_proc(); cleanup_session_pairings(); os._exit(0)


def open_browser(url):
    import webbrowser
    if not (sys.platform.startswith('linux') and getattr(sys, 'frozen', False)):
        return webbrowser.open(url)
    with BROWSER_ENV:
        before = os.environ.get('LD_LIBRARY_PATH')
        orig = os.environ.get('LD_LIBRARY_PATH_ORIG')
        if orig:
            os.environ['LD_LIBRARY_PATH'] = orig
        else:
            os.environ.pop('LD_LIBRARY_PATH', None)
        try:
            return webbrowser.open(url)
        finally:
            if before is None:
                os.environ.pop('LD_LIBRARY_PATH', None)
            else:
                os.environ['LD_LIBRARY_PATH'] = before


BROWSER_ENV = threading.Lock()


def main():
    url = 'http://%s:%d' % (BIND if BIND not in ('', '0.0.0.0') else '127.0.0.1', PORT)
    open_ui = (DESKTOP or '--open' in sys.argv) and not os.environ.get('STANCELAB_NO_BROWSER')
    if already_running():
        if open_ui:
            open_browser(url)
        return
    DATA.mkdir(parents=True, exist_ok=True)
    support_open()
    sys.stdout, sys.stderr = _Tee(sys.stdout, 'out'), _Tee(sys.stderr, 'err')
    load_signin()
    keep_limits()
    srv = ThreadingHTTPServer((BIND, PORT), H)
    SRV['s'] = srv
    print('DB Stance Lab V%s running: %s' % (VERSION, url), flush=True)
    if DEV_KEY:
        print('Using the worker key in %s (development and tests only).' % garlic.DEV_KEY_ENV, flush=True)
    if os.environ.get('STANCELAB_LIFELINE') == 'stdin':
        threading.Thread(target=lifeline_watch, daemon=True).start()
    elif DESKTOP and (MAC or os.name == 'nt'):
        threading.Thread(target=idle_watch, daemon=True).start()
    if open_ui:
        open_browser(url)
    srv.serve_forever()


if __name__ == '__main__':
    main()
