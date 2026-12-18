# Save Garage - Copyright (C) 2026 CoreyLyu76 (gta6-save-editor) and NotHGM - GNU GPL v3; NotHGM's parts also carry
# the additional terms in NOTICE. See LICENSE.
import json, math, select, subprocess, sys, time, urllib.request, urllib.parse, shutil, os, re, socket, threading, unicodedata, uuid, zipfile
from pathlib import Path

DEFAULT_SERVER = 'https://garlicsaves.com'
DEV_KEY_ENV = 'STANCELAB_DEV_WORKER_KEY'
PROJECT_URL = 'https://github.com/NotHGM/save-garage'
USER_AGENT = 'SaveGarage (+%s)' % PROJECT_URL
NOWIN = 0x08000000 if os.name == 'nt' else 0
RATE_WINDOW = 60
INSTALL_HEADER = 'X-Installation-Id'

DEVICE_NAME = 'DB Stance Lab'
SIGNIN_LIMIT = 600
SIGNIN_EVERY = 3
SIGNIN_SLOWER = 5
SIGNIN_MISSES = 3
TOKEN_RE = re.compile(r'[!#-\[\]-~]{16,512}')
DEVICE_CODE_RE = re.compile(r'[!#-\[\]-~]{1,512}')
USER_CODE_RE = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9 -]{0,30}[A-Za-z0-9])?')
INSTALL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}')
PENDING = {'authorization_pending', 'pending'}
SLOW_DOWN = {'slow_down'}
EXPIRED = {'expired_token', 'expired', 'token_expired', 'code_expired', 'expired_code'}
DENIED = {'access_denied', 'denied', 'authorization_denied', 'rejected', 'declined'}


def valid_key(v):
    return isinstance(v, str) and TOKEN_RE.fullmatch(v) is not None


def user_agent(version):
    v = str(version or '')
    return 'SaveGarage/%s (+%s)' % (v, PROJECT_URL) if re.fullmatch(r'[0-9A-Za-z.+-]{1,32}', v) else USER_AGENT


def curl_env():
    if not (sys.platform.startswith('linux') and getattr(sys, 'frozen', False)):
        return None
    e = dict(os.environ)
    orig = e.get('LD_LIBRARY_PATH_ORIG')
    if orig:
        e['LD_LIBRARY_PATH'] = orig
    else:
        e.pop('LD_LIBRARY_PATH', None)
    return e


_IPV4 = re.compile(r'(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![\w.])')
_IPV6 = re.compile(r'(?<![\w:])(?=[0-9A-Fa-f:]*[0-9A-Fa-f])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?:%[\w.-]+)?(?![\w:])')
_HOST = re.compile(r'(?<![\w./-])((?:[A-Za-z0-9-]+\.)+[A-Za-z][A-Za-z0-9-]*[A-Za-z])(?![\w-])')
_USERINFO = re.compile(r'(://)[^/\s@]*@')


def scrub_net(text, secrets=()):
    s = str(text)
    for t in secrets:
        if t:
            s = s.replace(t, '<token>')
    s = _USERINFO.sub(r'\1<user>@', s)
    home = os.path.expanduser('~')
    if len(home) > 3:
        s = s.replace(home, '~')
    s = _IPV4.sub('<address>', s)
    s = _IPV6.sub('<address>', s)
    s = _HOST.sub(lambda m: m.group(1) if re.fullmatch(r'(?:[\w-]+\.)*garlicsaves\.com', m.group(1), re.I) else '<host>', s)
    return s


def clean_username(v):
    if not isinstance(v, str):
        return ''
    return ''.join(c for c in v if c == ' ' or unicodedata.category(c)[0] not in 'CZ').strip()[:64]


def web_link(v):
    if not isinstance(v, str) or not 0 < len(v) <= 2048 or any(not 0x21 <= ord(c) <= 0x7e for c in v) or '\\' in v:
        return False
    try:
        u = urllib.parse.urlsplit(v)
        host = u.hostname
    except ValueError:
        return False
    return u.scheme.lower() in ('http', 'https') and bool(host) and '@' not in u.netloc


class GarlicError(Exception):
    pass


class ClockRefused(GarlicError):
    pass


_CLOCK = {'at': None, 'error': None}
_CLOCK_LOCK = threading.Lock()


def note_clock(error):
    with _CLOCK_LOCK:
        _CLOCK['at'], _CLOCK['error'] = time.monotonic(), error
    return error


def clock_refused_since(t0):
    with _CLOCK_LOCK:
        return _CLOCK['error'] if _CLOCK['at'] is not None and _CLOCK['at'] >= t0 else None


class NotSignedIn(GarlicError):

    def __init__(self):
        super().__init__('not signed in to GarlicSaves')


class SignInError(GarlicError):

    def __init__(self, code, status=None, detail=None):
        self.code, self.status, self.detail = code, status, detail
        super().__init__('GarlicSaves sign-in: %s%s' % (code, ' (HTTP %d)' % status if status is not None else ''))


class GarlicRefused(GarlicError):
    reason = what = None

    def __init__(self, status, retry_after=None):
        self.status, self.retry_after = status, retry_after
        wait = ', retry after %d s' % retry_after if retry_after is not None else ''
        super().__init__('GarlicSaves %s (HTTP %d%s)' % (self.what, status, wait))


class RateLimited(GarlicRefused):
    reason, what = 'rate_limited', 'is limiting requests'


class KeyDisabled(GarlicRefused):
    reason, what = 'key_disabled', 'turned the request down for this worker key'


class BadRequest(GarlicRefused):
    reason, what = 'bad_request', 'called the request invalid'


class Unavailable(GarlicError):

    def __init__(self, status):
        self.status = status
        super().__init__('GarlicSaves is unavailable (HTTP %d)' % status)


class JobFailed(GarlicError):
    pass


class JobTimedOut(GarlicError):
    pass


class BadResult(GarlicError):
    pass


class ResultRefused(BadResult):

    def __init__(self, service, error):
        super().__init__('%s: its result was refused (%s)' % (service, type(error).__name__))
        self.service, self.error = service, error


class QueueBusy(GarlicError):
    pass


class Cancelled(Exception):
    pass


class NetworkError(GarlicError):

    def __init__(self, text, exit=None, stderr=''):
        super().__init__(text)
        self.exit, self.stderr = exit, stderr


DOWN_TRIES = 4


def retry_after(value):
    v = (value or '').strip()
    return int(v) if re.fullmatch(r'[0-9]{1,7}', v) else None


def _json_object(body):
    try:
        return isinstance(json.loads(body), dict)
    except ValueError:
        return False


def _word(ans):
    for k in ('error', 'status'):
        v = ans.get(k) if isinstance(ans, dict) else None
        if isinstance(v, str) and v.strip():
            return v.strip().lower()[:64]
    return ''


def _seconds(ans, key, low, high, default):
    v = ans.get(key)
    if v is None:
        return float(default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not low <= v <= high:
        return None
    return float(v)


def _credentials(ans, status):
    key, inst = ans.get('worker_key'), ans.get('installation_id')
    if isinstance(inst, int) and not isinstance(inst, bool) and inst >= 0:
        inst = str(inst)
    if not valid_key(key) or not isinstance(inst, str) or not INSTALL_RE.fullmatch(inst):
        raise SignInError('bad_answer', status)
    return {'worker_key': key, 'installation_id': inst, 'username': clean_username(ans.get('username'))}


class Derivation:

    def __init__(self):
        self._lock = threading.Lock()
        self.started = time.monotonic()
        self.requests = 0
        self.statuses = {}
        self.retry_after = None
        self.held_for = None
        self.by_local = False
        self.by_first = False
        self.local_name = None
        self.limited_at = None
        self.answered = None
        self.seconds = None
        self.reported = False

    def sent(self):
        with self._lock:
            self.requests += 1

    def saw(self, n, status, retry_after=None):
        with self._lock:
            self.statuses[n] = status
            if status == 'rate_limited':
                self.retry_after, self.limited_at = retry_after, time.monotonic()
            elif status == 'held':
                self.held_for = retry_after
            elif status in ('local', 'first'):
                self.by_local = True
                self.by_first = self.by_first or status == 'first'
                if isinstance(retry_after, str):
                    self.local_name = retry_after

    WHY = (('key_disabled', 'key_disabled'), ('rate_limited', 'rate_limited'), ('bad_request', 'bad_request'),
           ('running', 'worker_slow'), ('failed', 'worker_failed'), ('queued', 'no_worker'), ('network', 'network'),
           ('held', 'held'))

    def reason(self, wait=None):
        with self._lock:
            return self._reason(wait)

    def _reason(self, wait=None):
        if self.answered:
            return 'late' if wait is not None and self.seconds >= wait else None
        seen = set(self.statuses.values())
        return next((why for status, why in self.WHY if status in seen), None)

    def limit_left(self, default):
        with self._lock:
            if self.limited_at is None:
                return None
            wait = self.retry_after if self.retry_after is not None else default
            return max(0.0, self.limited_at + wait - time.monotonic())

    def end(self, answered):
        with self._lock:
            if self.answered is None:
                self.answered, self.seconds = bool(answered), time.monotonic() - self.started
            return not self.reported

    def late(self, wait):
        with self._lock:
            return self.answered is not True or self.seconds >= wait

    def report_unanswered(self):
        with self._lock:
            if self.answered is not None or self.reported:
                return None
            self.reported = True
            return self._summary()

    def summary(self, wait=None):
        with self._lock:
            return self._summary(wait)

    def _summary(self, wait=None):
        def count(k):
            return '%d request%s' % (k, '' if k == 1 else 's')
        n = count(self.requests)
        secs = self.seconds if self.seconds is not None else time.monotonic() - self.started
        if self.by_local and self.answered:
            if self.by_first:
                return 'Key service: your PS5 answered in %.1f s (asked first)' % secs
            if self.local_name == 'the Save Garage relay':
                return 'Key service: Save Garage\'s backup key service answered in %.1f s (GarlicSaves was busy or unreachable)' % secs
            if self.local_name and 'pool' in self.local_name:
                return 'Key service: a community console in the Save Garage pool answered in %.1f s (GarlicSaves was busy or unreachable)' % secs
            return 'Key service: your PS5 answered in %.1f s (GarlicSaves was busy)' % secs
        why = self._reason(wait)
        if self.answered:
            return 'Key service: %s %.1f s (%s)' % ('answered too late, after' if why == 'late' else 'answered in', secs, n)
        if why == 'rate_limited':
            return 'Key service: rate limited by GarlicSaves (%s)' % (
                'retry after %d s' % self.retry_after if self.retry_after is not None else 'no retry time given')
        if why == 'key_disabled':
            return 'Key service: refused (key requests turned off for this key)'
        if why == 'bad_request':
            return 'Key service: refused (GarlicSaves called the request invalid)'
        if why == 'no_worker':
            q = sum(1 for s in self.statuses.values() if s == 'queued')
            return 'Key service: no worker free after %d s (%s queued)' % (round(secs), count(q) if q == self.requests else '%d of %s' % (q, n))
        if why == 'worker_slow':
            return 'Key service: worker took too long (running after %d s, %s)' % (round(secs), n)
        if why == 'worker_failed':
            return 'Key service: worker failed (no keys after %d s, %s)' % (round(secs), n)
        if why == 'network':
            return 'Key service: could not reach GarlicSaves (no keys after %d s, %s)' % (round(secs), n)
        if why == 'held':
            return ('Key service: not asked, GarlicSaves was too busy for the last tries (Stance Lab pauses its key '
                    'requests for %d s)' % (self.held_for or 0))
        return 'Key service: no answer after %d s (%s)' % (round(secs), n)


class Derivations:

    def __init__(self, keep=50):
        self._lock = threading.Lock(); self._items = []; self.keep = keep

    def start(self):
        d = Derivation()
        with self._lock:
            self._items.append(d)
            del self._items[:-self.keep]
        return d

    def since(self, t):
        with self._lock:
            return [d for d in self._items if d.started >= t]


class Health:
    WINDOW = 900
    KEYS_SLOW = 10
    JOB_SLOW, JOB_BUSY = 60, 180
    ORDER = ('ok', 'slow', 'busy')

    def __init__(self, clock=time.monotonic):
        self._lock = threading.Lock(); self._clock = clock; self._newest = {}

    def _note(self, kind, state, seconds):
        with self._lock:
            self._newest[kind] = (self._clock(), state, float(seconds))

    def keys(self, seconds, in_time):
        self._note('keys', 'busy' if not in_time else 'slow' if seconds >= self.KEYS_SLOW else 'ok', seconds)

    def job(self, queued, left_queue=True):
        state = 'busy' if not left_queue or queued >= self.JOB_BUSY else 'slow' if queued >= self.JOB_SLOW else 'ok'
        self._note('job', state, queued)

    def recent(self, kind):
        now = self._clock()
        with self._lock:
            got = self._newest.get(kind)
        if not got or now - got[0] > self.WINDOW:
            return None
        return {'state': got[1], 'seconds': int(round(got[2])), 'ago': int(now - got[0])}

    def state(self):
        now = self._clock()
        with self._lock:
            seen = [(self.ORDER.index(st), k, s, now - t) for k, (t, st, s) in self._newest.items() if now - t <= self.WINDOW]
        if not seen:
            return None
        rank, kind, secs, ago = max(seen)
        return {'state': self.ORDER[rank], 'kind': kind, 'seconds': int(round(secs)), 'ago': int(ago)}


class LimitStore:
    MAX = {'limited': 3600, 'queueBusy': 600, 'relayPause': 30}

    def __init__(self, path, wall=time.time, mono=time.monotonic):
        self.path = Path(path)
        self.wall, self.mono = wall, mono
        self._lock = threading.Lock()

    def _read(self):
        try:
            got = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(got, dict):
            return {}
        return {k: float(v) for k, v in got.items() if k in self.MAX and not isinstance(v, bool)
                and isinstance(v, (int, float)) and math.isfinite(v)}

    def load(self):
        with self._lock:
            kept = self._read()
        now_w, now_m, out = self.wall(), self.mono(), {}
        for k, end in kept.items():
            left = min(end - now_w, self.MAX[k])
            if left > 0:
                out[k] = now_m + left
        return out

    def put(self, name, until):
        if name not in self.MAX:
            raise KeyError(name)
        with self._lock:
            kept = self._read()
            now_w = self.wall()
            kept = {k: v for k, v in kept.items() if v > now_w}
            left = until - self.mono()
            if left > 0:
                kept[name] = round(now_w + min(left, self.MAX[name]), 1)
            else:
                kept.pop(name, None)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + '.tmp')
                fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as fh:
                    fh.write(json.dumps(kept, sort_keys=True))
                os.replace(tmp, self.path)
                return True
            except OSError:
                return False


class Garlic:
    SAVE_JOB_TIMEOUT = 20 * 60
    QUEUE_BACKOFF = 120
    OUTAGE_BACKOFF = 600

    def __init__(self, server=None, key=None, proxy=None, install_id=None):
        self.server = (server or DEFAULT_SERVER).rstrip('/')
        self.key = key or None
        self.install_id = install_id if (install_id and INSTALL_RE.fullmatch(install_id)) else None
        self.proxy_from = 'config.json' if proxy else None
        if proxy is None:
            proxy, self.proxy_from = self.detect_proxy(self.server, with_source=True)
        self.proxy = proxy
        self.user_agent = USER_AGENT
        self._curl_version = None
        self.curl = (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe') if os.name == 'nt'
                     else shutil.which('curl') or 'curl')
        self.limited_until = 0.0
        self.queue_busy_until = 0.0
        self._queue_lock = threading.Lock()
        self.stop = None
        self.refused_key = None
        self.health = Health()
        self.limits = None

    def keep_limits(self, store):
        self.limits = store
        got = store.load()
        self.limited_until = max(self.limited_until, got.get('limited', 0.0))
        with self._queue_lock:
            self.queue_busy_until = max(self.queue_busy_until, got.get('queueBusy', 0.0))
        return got

    def _keep(self, name, until):
        store = self.limits
        if store is not None:
            try:
                store.put(name, until)
            except Exception:
                pass

    def set_signin(self, key, install_id=None):
        self.key = key or None
        self.install_id = install_id if (self.key and install_id and INSTALL_RE.fullmatch(install_id)) else None

    def _note_limit(self, wait):
        self.limited_until = time.monotonic() + (RATE_WINDOW if wait is None else wait)
        self._keep('limited', self.limited_until)

    @staticmethod
    def detect_proxy(server=DEFAULT_SERVER, with_source=False):
        scheme = 'http' if str(server).lower().startswith('http://') else 'https'
        v = urllib.request.getproxies().get(scheme) or ''
        if v and '://' not in v:
            v = 'http://' + v
        src = next((n for n in (scheme + '_proxy', scheme.upper() + '_PROXY') if os.environ.get(n)), scheme + '_proxy') if v else None
        return (v, src) if with_source else v

    HEAD = re.compile(rb'HTTP/[^\r\n]*\r?\n(?:[^\r\n]+\r?\n)*\r?\n')

    def _curl(self, args, timeout=320, key=True, data=None, stall=None):
        conf, k = [], None
        if key:
            k = self.key
            if not valid_key(k):
                raise NotSignedIn()
            conf.append('header = "X-Worker-Key: %s"' % k)
            if self.install_id:
                conf.append('header = "%s: %s"' % (INSTALL_HEADER, self.install_id))
        if data is not None:
            conf.append('data-raw = "%s"' % data.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n'))
        cmd = [self.curl, '-q', '-sS', '-m', str(timeout if stall else timeout - 10), '-D', '-', '-w', r'\n%{http_code}', '-K', '-',
               '-A', self.user_agent]
        if stall:
            cmd += ['--connect-timeout', str(min(self.CONNECT_TIMEOUT, timeout)), '--speed-limit', '1', '--speed-time', str(int(stall))]
        if self.proxy:
            cmd += ['-x', self.proxy]
        cmd += args
        try:
            r = subprocess.run(cmd, input=''.join(c + '\n' for c in conf).encode('utf-8'), capture_output=True,
                               timeout=timeout + 5, env=curl_env(), creationflags=NOWIN)
        except subprocess.TimeoutExpired:
            raise NetworkError('network: no answer in %g s' % timeout, stderr='no answer in %g s' % timeout) from None
        if r.returncode != 0:
            err = r.stderr.decode('utf-8', 'replace').strip()
            err = (err.replace(k, '<worker key>') if k else err)[:400]
            raise NetworkError('network: ' + err[:200], r.returncode, err)
        out, _, code = r.stdout.rpartition(b'\n')
        headers, out = self._parse_headers(out)
        return (int(code) if code.strip().isdigit() else 0), headers, out

    @classmethod
    def _parse_headers(cls, out):
        headers, m = {}, cls.HEAD.match(out)
        while m:
            headers = {}
            for line in m.group(0).splitlines()[1:]:
                name, colon, value = line.partition(b':')
                if colon:
                    headers[name.strip().lower().decode('latin-1')] = value.strip().decode('latin-1')
            out = out[m.end():]; m = cls.HEAD.match(out)
        return headers, out

    def _refusal(self, status, headers, body):
        if status == 429:
            wait = retry_after(headers.get('retry-after'))
            self._note_limit(wait)
            raise RateLimited(status, wait)
        if status == 401 or status == 403 and _json_object(body):
            self.refused_key = self.key
            raise KeyDisabled(status)
        if status == 400:
            raise BadRequest(status)
        if 200 <= status < 300:
            self.refused_key = None

    def limited(self):
        return time.monotonic() < self.limited_until

    def limit_left(self):
        left = self.limited_until - time.monotonic()
        return max(1, int(left + 0.999)) if left > 0 else 0

    def refused(self):
        return self.key is not None and self.refused_key == self.key

    def _json(self, args, **kw):
        status, headers, body = self._curl(args, **kw)
        self._refusal(status, headers, body)
        if 500 <= status <= 599:
            raise Unavailable(status)
        try:
            return json.loads(body)
        except ValueError:
            raise GarlicError('bad response: HTTP %d, %s' % (status, headers.get('content-type', 'no content type')[:40]))

    def reachable(self):
        try:
            cmd = [self.curl, '-q', '-sS', '-m', '10', '-o', os.devnull, '-D', '-', '-w', r'\n%{http_code}', '-A', self.user_agent]
            if self.proxy:
                cmd += ['-x', self.proxy]
            r = subprocess.run(cmd + [self.server + '/'], capture_output=True, timeout=15, env=curl_env(), creationflags=NOWIN)
        except Exception:
            return False
        if r.returncode != 0:
            return False
        out, _, code = r.stdout.rpartition(b'\n')
        status = int(code.strip()) if code.strip().isdigit() else 0
        if status == 429:
            headers, _body = self._parse_headers(out)
            self._note_limit(retry_after(headers.get('retry-after')))
            return True
        return status in (200, 403)

    CHECK_EVERY = ((30, 1.5), (120, 3.0), (None, 5.0))
    RUNNING_EVERY = 1.5
    CONNECT_TIMEOUT = 10
    POLL_TIMEOUT = 10
    SEND_TIMEOUT = 320
    STALL_TIME = 15
    DOWN_WAITS = (3, 6, 9)

    def check_every(self, waited, running=False):
        if running:
            return self.RUNNING_EVERY
        return next(every for until, every in self.CHECK_EVERY if until is None or waited < until)

    def queue_busy(self):
        with self._queue_lock:
            until = self.queue_busy_until
        return valid_key(self.key) and not self.refused() and time.monotonic() < until

    def set_queue_busy(self, busy, seconds=None):
        with self._queue_lock:
            self.queue_busy_until = time.monotonic() + (self.QUEUE_BACKOFF if seconds is None else seconds) if busy else 0.0
            until = self.queue_busy_until
        self._keep('queueBusy', until)

    def _stopped(self, stop=None):
        for ev in (self.stop, stop):
            if ev is not None and ev.is_set():
                raise Cancelled()

    def _pause(self, seconds, stop=None):
        if stop is None:
            if self.stop is None:
                time.sleep(seconds)
            elif self.stop.wait(seconds):
                raise Cancelled()
            return
        end = time.monotonic() + seconds
        while True:
            self._stopped(stop)
            left = end - time.monotonic()
            if left <= 0:
                return
            stop.wait(min(left, 0.25))

    @staticmethod
    def _queue_info(j):
        def num(*keys, high):
            for k in keys:
                v = j.get(k)
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not 0 <= v <= high:
                    continue
                return int(v)
            return None
        return (num('queue_position', 'position', 'queuePosition', high=100000),
                num('eta_seconds', 'eta', 'etaSeconds', 'estimated_wait', high=86400))

    def _wait(self, job_id, timeout=None, on_status=None, stop=None, on_progress=None, on_trouble=None):
        timeout = self.SAVE_JOB_TIMEOUT if timeout is None else timeout
        t0 = time.monotonic()
        deadline = t0 + timeout
        last, down, queued, ran = None, 0, True, None

        def given_up():
            if queued:
                self.health.job(time.monotonic() - t0, left_queue=False)

        while (remaining := deadline - time.monotonic()) > 0:
            self._stopped(stop)
            try:
                j = self._json([self.server + '/api/v1/jobs/' + job_id], timeout=min(self.POLL_TIMEOUT, max(1, remaining)),
                               stall=self.STALL_TIME)
                other = j.get('job_id') if isinstance(j, dict) else None
                if not isinstance(j, dict) or isinstance(other, str) and other and other != job_id:
                    raise NetworkError('network: an answer about another job')
            except (Unavailable, NetworkError) as e:
                down += 1
                if down == DOWN_TRIES:
                    given_up()
                    raise
                if on_trouble:
                    on_trouble(e)
                if on_status and isinstance(e, NetworkError):
                    on_status('no answer from GarlicSaves, asking again')
                self._pause(min(self.DOWN_WAITS[min(down, len(self.DOWN_WAITS)) - 1], max(0, deadline - time.monotonic())), stop)
                continue
            down = 0
            if j.get('status') != last and on_status:
                on_status(j.get('status'))
            last = j.get('status')
            now = time.monotonic()
            waited = now - t0
            if queued and last not in (None, 'queued', 'pending'):
                queued = False
                ran = now
                self.set_queue_busy(False)
                self.health.job(waited)
            if on_progress:
                pos, eta = self._queue_info(j) if queued else (None, None)
                on_progress({'job': job_id, 'status': last, 'waited': waited, 'running': None if ran is None else now - ran,
                             'position': pos, 'eta': eta})
            if last == 'done':
                return j
            if last == 'failed':
                raise JobFailed(j.get('error') or 'job failed')
            self._pause(min(self.check_every(waited, not queued), max(0, deadline - time.monotonic())), stop)
        given_up()
        raise JobTimedOut('the save job timed out after %g s' % timeout)

    def _submit(self, fields, file_path, filename, stop=None, on_trouble=None):
        if self.limited():
            raise RateLimited(429, self.limit_left())
        args = ['-X', 'POST', self.server + '/api/v1/jobs']
        for k, v in fields.items():
            args += ['--form-string', '%s=%s' % (k, v)]
        args += ['-F', 'files=@%s;filename=%s;type=application/octet-stream' % (Path(file_path).as_posix(), filename)]
        last = None
        for attempt in range(DOWN_TRIES):
            self._stopped(stop)
            try:
                j = self._json(args, timeout=self.SEND_TIMEOUT, stall=self.STALL_TIME)
                if j.get('job_id'):
                    return j['job_id']
                last = GarlicError(j.get('error') or 'no job id')
            except GarlicRefused:
                raise
            except GarlicError as e:
                last = e
            if attempt == DOWN_TRIES - 1:
                break
            if on_trouble and isinstance(last, (Unavailable, NetworkError)):
                on_trouble(last)
            self._pause(self.DOWN_WAITS[min(attempt, len(self.DOWN_WAITS) - 1)], stop)
        raise last

    def _result(self, job_id, path, stop=None):
        for attempt in range(1, DOWN_TRIES + 1):
            self._stopped(stop)
            try:
                return self._fetch_result(job_id, path)
            except (Unavailable, NetworkError):
                if attempt == DOWN_TRIES:
                    raise
                self._pause(self.DOWN_WAITS[min(attempt, len(self.DOWN_WAITS)) - 1], stop)

    def _fetch_result(self, job_id, path):
        try:
            status, headers, _ = self._curl([self.server + '/api/v1/jobs/%s/result' % job_id, '-o', path],
                                            timeout=self.SEND_TIMEOUT, stall=self.STALL_TIME)
        except NetworkError:
            try:
                os.remove(path)
            except OSError:
                pass
            raise
        if 200 <= status < 300:
            self.refused_key = None
            return
        body = b''
        try:
            with open(path, 'rb') as f:
                body = f.read(4096)
            os.remove(path)
        except OSError:
            pass
        self._refusal(status, headers, body)
        if 500 <= status <= 599:
            raise Unavailable(status)
        raise GarlicError('result: HTTP %d' % status)

    def _job(self, fields, src, filename, on_status, stop, on_progress, on_trouble):
        if on_progress:
            on_progress({'job': None, 'status': 'sending', 'waited': 0.0, 'running': None, 'position': None, 'eta': None})
        jid = self._submit(fields, src, filename, stop=stop, on_trouble=on_trouble)
        self._wait(jid, on_status=on_status, stop=stop, on_progress=on_progress, on_trouble=on_trouble)
        self._stopped(stop)
        return jid

    def decrypt(self, image_path, out_dir, on_status=None, *, stop=None, on_progress=None, on_trouble=None):
        jid = self._job({'operation': 'decrypt', 'include_sce_sys': 'true', 'platform': 'ps5'}, image_path,
                        os.path.basename(image_path), on_status, stop, on_progress, on_trouble)
        z = os.path.join(out_dir, os.path.basename(image_path) + '.zip')
        os.makedirs(out_dir, exist_ok=True)
        self._result(jid, z, stop)
        try:
            with zipfile.ZipFile(z) as zf:
                infos = zf.infolist()
                if not infos:
                    raise BadResult('decrypt result is empty')
                for i in infos:
                    n = i.filename.replace('\\', '/')
                    if n.startswith('/') or '..' in n.split('/') or ':' in n:
                        raise GarlicError('unsafe archive')
                zf.extractall(out_dir)
                top = infos[0].filename.split('/')[0]
        except zipfile.BadZipFile:
            raise BadResult('decrypt result is not a ZIP') from None
        finally:
            try:
                os.remove(z)
            except OSError:
                pass
        return os.path.join(out_dir, top)

    def _image_result(self, op, z, out_path):
        try:
            with zipfile.ZipFile(z) as zf:
                files = [i for i in zf.infolist() if not i.is_dir()]
                if len(files) != 1:
                    raise BadResult('unexpected %s result' % op)
                data = zf.read(files[0])
        except zipfile.BadZipFile:
            raise BadResult('%s result is not a ZIP' % op) from None
        finally:
            try:
                os.remove(z)
            except OSError:
                pass
        if len(data) < 0x1000 or data[:2] == b'PK':
            raise BadResult('%s result is not a save image' % op)
        with open(out_path, 'wb') as f:
            f.write(data)
        return out_path

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, *, stop=None, on_progress=None,
                on_trouble=None):
        jid = self._job({'operation': 'encrypt', 'account_id': account_id_hex, 'platform': 'ps5'}, workspace_zip,
                        'workspace.zip', on_status, stop, on_progress, on_trouble)
        z = out_path + '.zip'
        self._result(jid, z, stop)
        return self._image_result('encrypt', z, out_path)

    def resign(self, image_path, account_id_hex, out_path, on_status=None, *, stop=None, on_progress=None, on_trouble=None):
        jid = self._job({'operation': 'resign', 'account_id': account_id_hex, 'platform': 'ps5'}, image_path,
                        os.path.basename(image_path), on_status, stop, on_progress, on_trouble)
        z = out_path + '.zip'
        self._result(jid, z, stop)
        return self._image_result('resign', z, out_path)

    def curl_version(self):
        if self._curl_version is None:
            try:
                r = subprocess.run([self.curl, '--version'], capture_output=True, timeout=10, env=curl_env(), creationflags=NOWIN)
                line = r.stdout.decode('utf-8', 'replace').strip().splitlines()[0] if r.stdout.strip() else ''
                self._curl_version = line if len(line) <= 240 else line[:240].rsplit(' ', 1)[0] + ' ...'
            except (subprocess.SubprocessError, OSError, IndexError):
                self._curl_version = ''
        return self._curl_version

    def diagnose(self, e, secrets=()):
        if isinstance(e, NetworkError) and e.exit is not None:
            said = 'curl exit code: %d' % e.exit
        elif isinstance(e, NetworkError):
            said = 'curl exit code: none (curl did not finish)'
        elif isinstance(e, OSError):
            said = 'curl exit code: none (curl could not be started: %s)' % (e.strerror or type(e).__name__)
        elif isinstance(e, subprocess.TimeoutExpired):
            said = 'curl exit code: none (curl did not finish in time)'
        elif e is None:
            said = 'curl exit code: 0, but no HTTP status in what it printed'
        else:
            said = 'curl exit code: none (%s)' % type(e).__name__
        lines = [said]
        err = (getattr(e, 'stderr', '') or '').strip()
        if err:
            lines.append('curl said: ' + ' / '.join(x.strip() for x in err.splitlines() if x.strip()))
        ver = self.curl_version()
        lines.append('curl: %s (%s)' % (self.curl, ver or 'curl --version gave nothing'))
        said = scrub_net('\n'.join(x[:300] for x in lines), (self.key,) + tuple(secrets))
        if self.proxy:
            scheme = self.proxy.split('://', 1)[0].lower() if '://' in self.proxy else 'http'
            how = 'yes, %s, from %s' % (re.sub(r'[^a-z0-9]', '', scheme)[:10] or '?', self.proxy_from or 'the environment')
        else:
            how = 'none' + (', ALL_PROXY is set (curl uses it)' if os.environ.get('ALL_PROXY') or os.environ.get('all_proxy') else '')
        return said + '\nproxy: ' + how

    def _device(self, path, obj):
        secrets = [v for v in obj.values() if isinstance(v, str) and v != DEVICE_NAME]
        try:
            status, headers, body = self._curl(['-X', 'POST', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
                                                self.server + path], timeout=40, key=False, data=json.dumps(obj))
        except (GarlicError, subprocess.SubprocessError, OSError) as e:
            raise SignInError('unreachable', detail=self.diagnose(e, secrets)) from None
        if not 100 <= status <= 599:
            raise SignInError('unreachable', detail=self.diagnose(None, secrets))
        try:
            ans = json.loads(body)
        except ValueError:
            ans = None
        return status, headers, ans if isinstance(ans, dict) else None

    def sign_in(self, on_code, stop, name=DEVICE_NAME, limit=None, clock=time.monotonic):
        limit = SIGNIN_LIMIT if limit is None else limit
        start = clock()
        status, headers, ans = self._device('/api/v1/device/code', {'name': str(name)[:64]})
        if not 200 <= status < 300:
            raise SignInError('rate_limited' if status == 429 else 'unavailable' if status >= 500 else 'bad_answer', status)
        a = ans or {}
        dc, uc, link = a.get('device_code'), a.get('user_code'), a.get('verification_uri')
        expires, interval = _seconds(a, 'expires_in', 1, 86400, SIGNIN_LIMIT), _seconds(a, 'interval', 0, 3600, SIGNIN_EVERY)
        if (ans is None or not isinstance(dc, str) or not DEVICE_CODE_RE.fullmatch(dc) or not isinstance(uc, str)
                or not USER_CODE_RE.fullmatch(uc) or not isinstance(link, str) or not link or expires is None or interval is None):
            raise SignInError('bad_answer', status)
        if not web_link(link):
            raise SignInError('bad_link', status)
        deadline = min(start + limit, clock() + expires)
        on_code(uc, link, max(0.0, deadline - clock()))
        interval, misses = max(SIGNIN_EVERY, interval), 0
        while True:
            if stop.wait(max(0.0, min(interval, deadline - clock()))):
                raise SignInError('cancelled')
            if clock() >= deadline:
                raise SignInError('expired')
            try:
                status, headers, ans = self._device('/api/v1/device/token', {'device_code': dc})
            except SignInError:
                misses += 1
                if misses >= SIGNIN_MISSES:
                    raise
                continue
            if stop.is_set():
                raise SignInError('cancelled')
            word = _word(ans)
            if status == 429 or word in SLOW_DOWN:
                interval, misses = max(interval + SIGNIN_SLOWER, retry_after(headers.get('retry-after')) or 0), 0
                continue
            if status >= 500:
                misses += 1
                if misses >= SIGNIN_MISSES:
                    raise SignInError('unavailable', status)
                continue
            misses = 0
            if word in PENDING:
                continue
            if 200 <= status < 300 and word == 'authorized':
                return _credentials(ans, status)
            if word in EXPIRED or status == 410:
                raise SignInError('expired', status)
            if word in DENIED or status == 403 and ans is not None:
                raise SignInError('refused', status)
            raise SignInError('bad_answer', status)

    HEDGES, HEDGE_AFTER, HEDGE_LAST, RETRY_AFTER = 2, 7, 20, 3
    ANSWER, RESEND_AFTER, SILENT = 5, 0.5, 2
    POLL = 1.0
    TICK = 0.25
    DERIVE_LIMIT = 42
    STATUSES = ('queued', 'running', 'done', 'failed')

    def derive(self, client_hex, server_hex, timeout=None, on_request=None, on_status=None, wanted=None, hedges=None):
        if not self.key:
            raise NotSignedIn()
        hedges = self.HEDGES if hedges is None else max(1, int(hedges))
        if self.limited():
            left = self.limit_left()
            if on_status:
                on_status(0, 'rate_limited', left)
            raise RateLimited(429, left)
        start = time.monotonic()
        deadline = start + (self.DERIVE_LIMIT if timeout is None else timeout)
        result = {}; done = threading.Event(); stop = threading.Event(); lock = threading.Lock()
        reqs = []

        def tell(n, status, retry_after=None):
            with lock:
                r, now = reqs[n], time.monotonic()
                if status != r['status']:
                    r['status'], r['since'] = status, now
                if status == 'running' and r['running'] is None:
                    r['running'] = now
                elif status == 'queued':
                    r['running'] = None
            if on_status:
                on_status(n, status, retry_after)

        def check(args):
            return self._json(args, timeout=min(self.ANSWER + 10, max(11, deadline - time.monotonic() + 10)))

        def one(n):
            try:
                answered = False
                try:
                    j = self._json(['-X', 'POST', self.server + '/api/v1/jobs', '-F', 'operation=ppr_derive',
                                    '-F', 'client_value=' + client_hex, '-F', 'server_value=' + server_hex],
                                   timeout=min(40, max(11, deadline - time.monotonic() + 10)))
                    answered = True
                except NetworkError:
                    raise
                except Exception:
                    answered = True
                    raise
                finally:
                    with lock:
                        reqs[n]['answered'] = answered
                if stop.is_set():
                    return
                jid = j['job_id']
                tell(n, j.get('status') if j.get('status') in self.STATUSES else 'queued')
                while not stop.wait(self.POLL):
                    try:
                        s = check([self.server + '/api/v1/jobs/' + jid]).get('status')
                        if s == 'done':
                            tell(n, s)
                            if stop.is_set():
                                return
                            r = check([self.server + '/api/v1/jobs/%s/result' % jid])
                            out = bytes.fromhex(r['key1'] + r['key2'] + r['nonce1'] + r['nonce2'])
                            if len(out) != 40:
                                raise GarlicError('derive: keys of the wrong length')
                            with lock:
                                result.setdefault('v', out)
                            done.set()
                            return
                    except (Unavailable, NetworkError):
                        tell(n, 'network')
                        continue
                    if s in self.STATUSES:
                        tell(n, s)
                    if s == 'failed':
                        return
            except GarlicRefused as e:
                with lock:
                    result.setdefault('refused', e)
                tell(n, e.reason, e.retry_after)
            except Exception as e:
                with lock:
                    result.setdefault('err', repr(e))
                tell(n, 'network')
            finally:
                with lock:
                    reqs[n]['over'] = time.monotonic()
                    if 'refused' in result and all(r['over'] for r in reqs):
                        done.set()

        def send():
            with lock:
                n = len(reqs)
                now = time.monotonic()
                reqs.append({'sent': now, 'status': None, 'since': now, 'running': None, 'over': None, 'answered': None})
            if on_request:
                on_request()
            threading.Thread(target=one, args=(n,), daemon=True).start()

        def silent_since(r):
            if r['answered']:
                return None
            since = r['sent'] + self.ANSWER
            return min(since, r['over']) if r['over'] else since

        def another(now):
            with lock:
                heard = any(r['answered'] for r in reqs)
                quiet = [] if heard else [s for s in map(silent_since, reqs) if s is not None and s <= now]
                if (len(reqs) - min(len(quiet), self.SILENT) >= hedges or now - start > self.HEDGE_LAST
                        or 'refused' in result or 'v' in result or self.limited()):
                    return None
                last = reqs[-1]
                since = silent_since(last) if not heard else None
                if since is not None and since <= now:
                    if deadline - now < self.ANSWER:
                        return None
                    return 'now' if now - since >= self.RESEND_AFTER else 'later'
                if last['over']:
                    return 'now' if now - last['over'] >= self.RETRY_AFTER else 'later'
                return 'now' if last['running'] is not None and now - last['running'] >= self.HEDGE_AFTER else 'later'
        send()
        try:
            while not done.is_set():
                now = time.monotonic()
                if now >= deadline or (wanted is not None and not wanted()):
                    break
                more = another(now)
                if more == 'now':
                    send()
                else:
                    with lock:
                        over = all(r['over'] for r in reqs)
                    if over and more is None:
                        break
                done.wait(min(self.TICK, max(0.01, deadline - now)))
        finally:
            stop.set()
        with lock:
            keys, refused, err = result.get('v'), result.get('refused'), result.get('err')
        if keys:
            return keys
        if refused:
            raise refused
        raise GarlicError('derive failed: ' + (err or 'timeout'))


def _first_why(e):
    text = str(e)
    if type(e).__module__ == 'localworker' and text:
        return text[len('network: '):] if text.startswith('network: ') else text
    return type(e).__name__


def still_waiting(c):
    try:
        ready, _, _ = select.select([c], [], [], 0)
        return not ready or c.recv(1, socket.MSG_PEEK) != b''
    except (OSError, ValueError):
        return False


NOT_CAPACITY = ('rate_limited', 'key_disabled', 'bad_request')


class OracleRelay:
    BUSY_IN_A_ROW, PAUSE = 2, 30
    FAILOVER_PRIMARY_WAIT = 12
    KEY_HEDGE_AFTER = 4
    HEDGES_WITH_FALLBACK = 1
    TICK = 0.05

    def __init__(self, garlic, log=lambda m: None, wait=None, local=None, local_allowed=None, first=None,
                 first_allowed=None):
        self.g = garlic; self.log = log; self.wait = wait
        self.local = local
        self.local_allowed = local_allowed
        self.first, self.first_allowed = first, first_allowed
        self.first_keys = 0
        self.derivations = Derivations()
        self._lock = threading.Lock(); self._busy = 0; self._paused_until = 0.0
        self.local_keys = 0
        self.limits = getattr(garlic, 'limits', None)
        if self.limits is not None:
            try:
                self._paused_until = self.limits.load().get('relayPause', 0.0)
            except Exception:
                pass
        self.sock = socket.socket(); self.sock.bind(('127.0.0.1', 0)); self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            c, _ = self.sock.accept()
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    def paused(self):
        with self._lock:
            return max(0.0, self._paused_until - time.monotonic())

    def _hold(self, c, rec):
        left = self.paused()
        if not left:
            return True
        rec.saw(0, 'held', math.ceil(left))
        while self.paused():
            if not still_waiting(c):
                return False
            time.sleep(Garlic.TICK)
        return still_waiting(c)

    def _handle(self, c):
        try:
            d = b''
            while len(d) < 32:
                x = c.recv(32 - len(d))
                if not x:
                    return
                d += x
            rec = self.derivations.start()
            try:
                key = self._keys(c, d, rec)
            except Exception:
                if rec.end(False):
                    self.log(rec.summary())
                self._after(rec, False)
                return
            if rec.end(True):
                self.log(rec.summary(self.wait))
            self._after(rec, True)
            c.sendall(key)
        except Exception as e:
            self.log('key relay: %s' % type(e).__name__)
        finally:
            c.close()

    def _degraded(self):
        g = self.g
        if g.limited():
            return True
        health = getattr(g, 'health', None)
        state = health.state() if health is not None else None
        return bool(state and state['state'] == 'busy')

    def _local_ok(self):
        if self.local is None:
            return False
        try:
            return self.local_allowed is None or bool(self.local_allowed())
        except Exception:
            return False

    def _keep_pause(self, until):
        if self.limits is not None:
            try:
                self.limits.put('relayPause', until)
            except Exception:
                pass

    def _served_by_local(self, rec):
        rec.saw(0, 'local', getattr(self.local, 'SERVICE', None))
        with self._lock:
            self.local_keys += 1
            was = self._paused_until
            self._busy = 0; self._paused_until = 0.0
        if was:
            self._keep_pause(0.0)

    def _derive_local(self, c, d, rec, wanted=None):
        key = self.local.derive(d[:16].hex(), d[16:].hex(), wanted=wanted or (lambda: still_waiting(c)))
        self._served_by_local(rec)
        return key

    def _mark_busy(self, start):
        health = getattr(self.g, 'health', None)
        if health is not None:
            health.keys(max(Health.KEYS_SLOW, time.monotonic() - start), in_time=False)

    def _first_ok(self):
        if self.first is None:
            return False
        try:
            return self.first_allowed is None or bool(self.first_allowed())
        except Exception:
            return False

    def _derive_first(self, c, d, rec):
        key = self.first.derive(d[:16].hex(), d[16:].hex(), wanted=lambda: still_waiting(c))
        rec.saw(0, 'first', getattr(self.first, 'SERVICE', None))
        with self._lock:
            self.first_keys += 1
        return key

    def _keys(self, c, d, rec):
        if self._first_ok():
            try:
                return self._derive_first(c, d, rec)
            except Exception as e:
                self.log('Your PS5 gave no keys (%s), so %s' % (
                    _first_why(e), 'GarlicSaves is asked' if still_waiting(c) else 'the request ends'))
                if not still_waiting(c):
                    raise
                if self.local is self.first:
                    if not self._hold(c, rec):
                        raise GarlicError('held while GarlicSaves was busy')
                    return self.g.derive(d[:16].hex(), d[16:].hex(), on_request=rec.sent, on_status=rec.saw,
                                         wanted=lambda: still_waiting(c))
        if not self._local_ok():
            if not self._hold(c, rec):
                raise GarlicError('held while GarlicSaves was busy')
            return self.g.derive(d[:16].hex(), d[16:].hex(), on_request=rec.sent, on_status=rec.saw,
                                 wanted=lambda: still_waiting(c))
        if self.paused() or self._degraded():
            try:
                return self._derive_local(c, d, rec)
            except Exception as e:
                self._local_failed(e)
                if not still_waiting(c):
                    raise
        return self._race(c, d, rec)

    def _local_failed(self, error):
        if isinstance(error, ClockRefused):
            self.log('Key service: %s' % error)

    def _race(self, c, d, rec):
        start = time.monotonic()
        lock = threading.Lock()
        box = {}
        hedge = threading.Event()

        def wanted():
            with lock:
                return 'key' not in box and still_waiting(c)

        def saw(n, status, retry_after=None):
            rec.saw(n, status, retry_after)
            if status in ('network', 'failed') + NOT_CAPACITY:
                hedge.set()

        def run(which, fn):
            try:
                k = fn()
                with lock:
                    if 'key' not in box:
                        box['key'], box['by'] = k, which
            except BaseException as e:          # noqa: B036 - kept to raise later
                with lock:
                    box[which[0] + 'err'] = e
            finally:
                with lock:
                    box[which[0] + 'done'] = True

        threading.Thread(target=run, daemon=True, args=('garlic', lambda: self.g.derive(
            d[:16].hex(), d[16:].hex(), timeout=self.FAILOVER_PRIMARY_WAIT, on_request=rec.sent, on_status=saw,
            wanted=wanted, hedges=self.HEDGES_WITH_FALLBACK))).start()
        local_started = False
        while True:
            with lock:
                got, gdone, ldone = 'key' in box, box.get('gdone'), box.get('ldone')
            if got or (gdone and (ldone or not local_started and not self._local_ok())) or (local_started and gdone and ldone):
                break
            if not still_waiting(c):
                break
            if (not local_started and (gdone or hedge.is_set() or time.monotonic() - start >= self.KEY_HEDGE_AFTER)
                    and self._local_ok()):
                local_started = True
                why = ('GarlicSaves gave no keys' if gdone else "GarlicSaves' request failed" if hedge.is_set()
                       else 'no keys from GarlicSaves after %d s' % self.KEY_HEDGE_AFTER)
                self.log('Key service: %s, so %s is asked too' % (why, getattr(self.local, 'SERVICE', 'the fallback')))
                threading.Thread(target=run, daemon=True, args=('local', lambda: self.local.derive(
                    d[:16].hex(), d[16:].hex(), wanted=wanted))).start()
            time.sleep(self.TICK)
        with lock:
            key, by, gerr, lerr = box.get('key'), box.get('by'), box.get('gerr'), box.get('lerr')
        if lerr is not None:
            self._local_failed(lerr)
        if key is not None and by == 'garlic':
            return key
        self._mark_busy(start)
        if key is not None:
            self._served_by_local(rec)
            return key
        raise gerr or lerr or GarlicError('derive: no keys before the asker gave up')

    def _after(self, rec, answered):
        if rec.by_local:
            return
        in_time = answered and (self.wait is None or rec.seconds < self.wait)
        busy = not in_time and (answered or rec.reason() not in NOT_CAPACITY + ('held',)) and rec.seconds >= Health.KEYS_SLOW
        health = getattr(self.g, 'health', None)
        if health is not None and (in_time or busy):
            health.keys(rec.seconds, in_time)
        paused = None
        with self._lock:
            if in_time:
                self._busy = 0
            elif busy:
                self._busy += 1
                if self._busy >= self.BUSY_IN_A_ROW:
                    self._busy, self._paused_until = 0, time.monotonic() + self.PAUSE
                    paused = self._paused_until
        if paused is not None:
            self._keep_pause(paused)
            self.log('Key service: GarlicSaves was too busy for %d tries in a row, so Stance Lab asks it nothing '
                     'for %d s' % (self.BUSY_IN_A_ROW, self.PAUSE))


class _Runner:

    def __init__(self, name, private, reason=None, early=False):
        self.name, self.private, self.reason, self.early = name, private, reason, early
        self.stop = threading.Event()
        self.started = time.monotonic()
        self.outcome = None
        self.checked = None
        self.handled = False


def _discard(path):
    if not path:
        return
    for p in (path, path + '.zip'):
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.remove(p)
        except OSError:
            pass


class FailoverGarlic:
    RETRYABLE = (RateLimited, Unavailable, NetworkError, JobTimedOut, BadResult)
    WORKER_FAILED = ('populated CoW image',)
    EARLY_HOLD = 300
    HEDGE_AFTER = 15
    SEND_HEDGE = 30
    EARLY_AFTER = 60
    LONG_QUEUE = 3
    LONG_ETA = 45
    RUN_HEDGE = 120
    PRIMARY_DELAY = 30
    STATUS_EVERY = 10
    TICK = 0.1
    BACKUP_TRIES = 2
    NOT_FREE = ('busy', 'queued', 'down', 'off')

    def __init__(self, primary, fallback, allowed=None, notify=None, first=None):
        self.primary, self.fallback = primary, fallback
        self.allowed, self.notify = allowed, notify
        self.first = first
        self.failovers = {'decrypt': 0, 'encrypt': 0, 'resign': 0}
        self.early_hold_until = 0.0
        self._lock = threading.Lock()
        self._gate = threading.Semaphore(1)
        self._status = {'value': None, 'at': None, 'busy': False}

    def _tell(self, op, phase, error):
        if self.notify is not None:
            try:
                self.notify(op, phase, error)
            except Exception:
                pass

    def _can_failover(self):
        return self.fallback is not None and (self.allowed is None or self.allowed())

    def _early_ok(self):
        with self._lock:
            held = time.monotonic() < self.early_hold_until
        return not held and self._can_failover()

    def _hold_early(self):
        with self._lock:
            self.early_hold_until = time.monotonic() + self.EARLY_HOLD

    def backup_state(self):
        fn = getattr(self.fallback, 'status', None)
        if fn is None:
            return 'unknown'
        now = time.monotonic()
        with self._lock:
            st = self._status
            fresh = st['at'] is not None and now - st['at'] < self.STATUS_EVERY
            if fresh or st['busy']:
                return st['value']
            st['busy'] = True

        def ask():
            try:
                v = fn()
            except Exception:
                v = 'unknown'
            with self._lock:
                self._status.update(value=v if v in self.NOT_FREE + ('idle', 'unknown') else 'unknown',
                                    at=time.monotonic(), busy=False)
        threading.Thread(target=ask, daemon=True).start()
        return st['value']

    def _prefer_backup(self, outage):
        seconds = getattr(self.primary, 'OUTAGE_BACKOFF', None) if outage else None
        if seconds is not None:
            try:
                return self.primary.set_queue_busy(True, seconds)
            except TypeError:
                pass
        self.primary.set_queue_busy(True)

    def _failover_error(self, e):
        return isinstance(e, self.RETRYABLE) or (isinstance(e, JobFailed) and any(t in str(e) for t in self.WORKER_FAILED))

    def _run_simple(self, op, args, kw):
        try:
            return getattr(self.primary, op)(*args, **kw)
        except self.RETRYABLE as e:
            if not self._can_failover():
                raise
            return self._run_fallback(op, args, kw, e)
        except JobFailed as e:
            if not self._can_failover() or not any(t in str(e) for t in self.WORKER_FAILED):
                raise
            try:
                return self._run_fallback(op, args, kw, e)
            except Cancelled:
                raise
            except Exception:
                raise e from None

    def _run_fallback(self, op, args, kw, reason):
        with self._lock:
            self.failovers[op] += 1
        self._tell(op, 'start', reason)
        try:
            out = getattr(self.fallback, op)(*args, **kw)
        except Exception as e:
            self._tell(op, 'failed', e)
            raise
        self._tell(op, 'done', None)
        return out

    def _run(self, op, args, kw):
        kw = dict(kw)
        check = kw.pop('check', None)
        progress = kw.pop('on_progress', None)
        if self.first:
            return self._run_first(op, list(args), kw, check, progress)
        if not isinstance(self.primary, Garlic):
            return self._run_simple(op, args, kw)
        if not self._can_failover():
            if progress is not None:
                kw['on_progress'] = lambda info: self._report(progress, 'garlic', info)
            out = getattr(self.primary, op)(*args, **kw)
            if check is not None:
                check(out)
            return out
        return self._race(op, list(args), kw, check, progress)

    def _first_now(self):
        if self.first is True:
            return True
        try:
            return callable(self.first) and bool(self.first())
        except Exception:
            return False

    def _to_fallback(self, op, args, kw, check, progress):
        kw = dict(kw)
        fb = self.fallback
        if isinstance(fb, FailoverGarlic):
            if check is not None:
                kw['check'] = check
            if progress is not None:
                kw['on_progress'] = progress
            return getattr(fb, op)(*args, **kw)
        if isinstance(fb, Garlic) and progress is not None:
            kw['on_progress'] = lambda info: self._report(progress, 'garlic', info)
        out = getattr(fb, op)(*args, **kw)
        if check is not None:
            check(out)
        return out

    def _run_first(self, op, args, kw, check, progress):
        at = 1 if op == 'decrypt' else 2
        name = 'out_dir' if op == 'decrypt' else 'out_path'
        if len(args) <= at:
            args += [None] * (at + 1 - len(args))
            args[at] = kw.pop(name)
        if not self._first_now():
            return self._to_fallback(op, args, kw, check, progress)
        final = str(args[at])
        tag = uuid.uuid4().hex[:12]
        if op == 'decrypt':
            private = os.path.join(final, '.sg-own-%s' % tag)
        else:
            folder, base = os.path.split(final)
            private = os.path.join(folder, '.%s.sg-own-%s' % (base, tag))
        a = list(args); a[at] = private
        own_kw = {k: v for k, v in kw.items() if k == 'on_status'}
        if progress is not None:
            self._report(progress, 'worker', {'status': 'running'})
        box, lock, done = {'gone': False}, threading.Lock(), threading.Event()

        def run():
            try:
                box['val'] = getattr(self.primary, op)(*a, **own_kw)
            except BaseException as e:          # noqa: B036 - raised or handed to the fallback below
                box['err'] = e
            finally:
                with lock:
                    done.set()
                    gone = box['gone']
                if gone:
                    _discard(private)
        threading.Thread(target=run, daemon=True).start()
        stop = getattr(self.fallback, 'stop', None)
        while not done.wait(self.TICK):
            if isinstance(stop, threading.Event) and stop.is_set():
                with lock:
                    box['gone'] = True
                    finished = done.is_set()
                if finished:
                    _discard(private)
                raise Cancelled()
        error, checked = box.get('err'), None
        if error is None:
            val = box['val']
            try:
                if check is not None:
                    check(val)
            except Cancelled:
                _discard(private)
                raise
            except BaseException as e:          # noqa: B036 - the worker's result was turned down: GarlicSaves may do better
                checked, error = e, ResultRefused('worker', e)
            else:
                try:
                    val = self._place(op, val, final)
                finally:
                    _discard(private)
                self._tell(op, 'own', None)
                return val
        _discard(private)
        if not isinstance(error, Exception) or isinstance(error, Cancelled):
            raise error
        if not self._can_failover():
            raise checked if checked is not None else error
        with self._lock:
            self.failovers[op] += 1
        self._tell(op, 'start', error)
        try:
            out = self._to_fallback(op, args, kw, check, progress)
        except Exception as e:
            self._tell(op, 'failed', e)
            raise
        self._tell(op, 'done', None)
        return out

    @staticmethod
    def _place(op, val, final):
        if op == 'decrypt':
            top = os.path.basename(os.path.normpath(val))
            dest = os.path.join(final, top)
            if os.path.isdir(dest):
                shutil.copytree(val, dest, dirs_exist_ok=True)
            else:
                os.replace(val, dest)
            return dest
        os.replace(val, final)
        return final

    @staticmethod
    def _report(progress, service, info, backup=False):
        try:
            progress({'service': service, 'status': (info or {}).get('status'), 'position': (info or {}).get('position'),
                      'eta': (info or {}).get('eta'), 'waited': (info or {}).get('waited'), 'backup': backup})
        except Exception:
            pass

    def _race(self, op, args, kw, check, progress):
        at = 1 if op == 'decrypt' else 2
        name = 'out_dir' if op == 'decrypt' else 'out_path'
        if len(args) <= at:
            args += [None] * (at + 1 - len(args))
            args[at] = kw.pop(name)
        final = str(args[at])
        tag = uuid.uuid4().hex[:12]

        def private(who):
            if op == 'decrypt':
                return os.path.join(final, '.sg-%s-%s' % (who, tag))
            folder, base = os.path.split(final)
            return os.path.join(folder, '.%s.sg-%s-%s' % (base, who, tag))

        lock, changed = threading.Lock(), threading.Event()
        race = {'closed': False, 'winner': None, 'progress': {}, 'trouble': None, 'order': [], 'tries': 0, 'all': []}
        runners = {}
        user_stop = getattr(self.primary, 'stop', None)
        backup_kw = {k: v for k, v in kw.items() if k == 'on_status'}
        stoppable = getattr(self.fallback, 'STOPPABLE', False)

        def finish(r, outcome):
            with lock:
                r.outcome = outcome
                race['order'].append(r)
                closed = race['closed']
            if closed:
                _discard(r.private)
            changed.set()

        def run(r, call):
            try:
                val = call()
            except BaseException as e:
                return finish(r, ('err', e))
            if check is not None:
                try:
                    check(val)
                except Cancelled:
                    return finish(r, ('err', Cancelled()))
                except BaseException as e:
                    r.checked = e
                    return finish(r, ('err', ResultRefused(r.name, e)))
            finish(r, ('ok', val))

        def start_primary():
            r = runners['primary'] = _Runner('garlic', private('garlic'))
            race['all'].append(r)
            a = list(args); a[at] = r.private

            def prog(info):
                with lock:
                    race['progress'] = dict(info)
                changed.set()

            def trouble(e):
                with lock:
                    race['trouble'] = e
                changed.set()
            pkw = dict(kw, stop=r.stop, on_progress=prog, on_trouble=trouble)
            threading.Thread(target=run, args=(r, lambda: getattr(self.primary, op)(*a, **pkw)), daemon=True).start()

        def start_backup(reason, early):
            race['tries'] += 1
            r = runners['backup'] = _Runner('backup', private('backup') + '-%d' % race['tries'], reason, early)
            race['all'].append(r)
            with self._lock:
                self.failovers[op] += 1
            self._tell(op, 'start', reason)
            a = list(args); a[at] = r.private
            bkw = dict(backup_kw)
            if early and getattr(self.fallback, 'BUSY_TRIES', None):
                bkw['busy_tries'] = 1
            if stoppable:
                bkw['stop'] = r.stop

            def call():
                try:
                    return getattr(self.fallback, op)(*a, **bkw)
                finally:
                    self._gate.release()
            threading.Thread(target=run, args=(r, call), daemon=True).start()

        def gate(blocking):
            if not blocking:
                return self._gate.acquire(blocking=False)
            while not self._gate.acquire(timeout=self.TICK):
                if user_stop is not None and user_stop.is_set():
                    raise Cancelled()
            return True

        def win(r):
            with lock:
                race['closed'], race['winner'] = True, r
                done = [x for x in runners.values() if x is not r and x.outcome is not None]
                still = [x for x in runners.values() if x is not r and x.outcome is None]
            for x in runners.values():
                if x is not r:
                    x.stop.set()
            for x in done:
                _discard(x.private)
            val = r.outcome[1]
            try:
                val = self._place(op, val, final)
            finally:
                _discard(r.private)
            if r.name == 'backup':
                self._tell(op, 'done', None)
                primary = runners.get('primary')
                down = race['trouble'] is not None or (primary is not None and primary.outcome is not None and
                                                        isinstance(primary.outcome[1], (Unavailable, NetworkError)))
                if r.early and primary is not None and race['progress'].get('status') in ('queued', 'pending', 'sending', None):
                    self._prefer_backup(down or race['progress'].get('status') in ('sending', None))
                elif not r.early and down:
                    self._prefer_backup(True)
            elif any(x.name == 'backup' for x in still):
                self._tell(op, 'superseded', None)
            return val

        def hedge_reason(now, t0):
            with lock:
                prog, trouble = dict(race['progress']), race['trouble']
            st, waited = prog.get('status'), prog.get('waited') or 0
            found = []
            if trouble is not None:
                why = ('GarlicSaves answered HTTP %d' % trouble.status if isinstance(trouble, Unavailable)
                       else 'no answer from GarlicSaves')
                found.append((QueueBusy(why + ', asking it again meanwhile'), 'free'))
            if st in (None, 'sending'):
                sending = now - t0
                if sending >= self.SEND_HEDGE:
                    found.append((QueueBusy('no job ID from GarlicSaves after %d s' % round(sending)),
                                  'free' if sending >= self.EARLY_AFTER else 'idle'))
            elif st in ('queued', 'pending'):
                pos, eta = prog.get('position'), prog.get('eta')
                if pos is not None and pos >= self.LONG_QUEUE:
                    found.append((QueueBusy('number %d in its queue' % pos), 'free'))
                elif eta is not None and eta >= self.LONG_ETA:
                    found.append((QueueBusy('about %d s before it starts' % eta), 'free'))
                if waited >= self.HEDGE_AFTER:
                    found.append((QueueBusy('still queued after %d s' % round(waited)),
                                  'free' if waited >= self.EARLY_AFTER else 'idle'))
            elif st == 'running' and (prog.get('running') or 0) >= self.RUN_HEDGE:
                found.append((QueueBusy('still on its worker after %d s' % round(prog['running'])), 'idle'))
            if not found:
                return None
            state = self.backup_state()
            return next((why for why, need in found if state == 'idle' or (need == 'free' and state == 'unknown')), None)

        def failure(r):
            e = r.outcome[1]
            return r.checked if r.checked is not None else e

        t0 = time.monotonic()
        last_emit = (None, 0.0)
        if self.primary.queue_busy() and self._early_ok() and self.backup_state() not in self.NOT_FREE and gate(False):
            start_backup(QueueBusy('its queue was backed up a moment ago'), early=True)
        else:
            start_primary()
        try:
            while True:
                if user_stop is not None and user_stop.is_set():
                    raise Cancelled()
                with lock:
                    ended = sorted((r for r in race['order'] if not r.handled), key=lambda r: r.name != 'backup')
                for r in ended:
                    r.handled = True
                    kind, e = r.outcome
                    if kind == 'ok':
                        return win(r)
                    backup, primary = runners.get('backup'), runners.get('primary')
                    if isinstance(e, Cancelled) and (user_stop is not None and user_stop.is_set()):
                        raise Cancelled()
                    if r is primary:
                        if not self._failover_error(e):
                            raise failure(r)
                        if backup is not None:
                            outcome = backup.outcome
                            if outcome is None:
                                continue
                            if outcome[0] == 'ok':
                                return win(backup)
                        if (backup is None or (isinstance(outcome[1], self.RETRYABLE) and backup.checked is None
                                                and race['tries'] < self.BACKUP_TRIES)) \
                                and self._can_failover():
                            gate(True)
                            start_backup(e, early=False)
                            continue
                        raise failure(r)
                    self._tell(op, 'failed', e)
                    if r is not backup:
                        continue
                    if r.early and isinstance(e, self.RETRYABLE) and r.checked is None:
                        self._hold_early()
                    if primary is None:
                        self._tell(op, 'resume', None)
                        start_primary()
                        continue
                    outcome = primary.outcome
                    if outcome is None:
                        self._tell(op, 'resume', None)
                    elif outcome[0] == 'ok':
                        return win(primary)
                    else:
                        pe = failure(primary)
                        if r.early and isinstance(e, self.RETRYABLE) and r.checked is None \
                                and self._failover_error(primary.outcome[1]) and race['tries'] < self.BACKUP_TRIES and self._can_failover():
                            gate(True)
                            start_backup(primary.outcome[1], early=False)
                            continue
                        if isinstance(primary.outcome[1], JobFailed) or r.early or \
                                (primary.checked is not None and r.checked is None):
                            raise pe
                        raise failure(r)
                now = time.monotonic()
                backup, primary = runners.get('backup'), runners.get('primary')
                if primary is None and now - t0 >= self.PRIMARY_DELAY:
                    start_primary()
                elif backup is None and primary is not None and primary.outcome is None and self._early_ok():
                    reason = hedge_reason(now, t0)
                    if reason is not None and gate(False):
                        start_backup(reason, early=True)
                if progress is not None:
                    b_on = backup is not None and backup.outcome is None
                    p_on = primary is not None and primary.outcome is None
                    service = 'both' if b_on and p_on else 'backup' if b_on else 'garlic'
                    with lock:
                        info = dict(race['progress'])
                    key = (service, info.get('status'), info.get('position'), info.get('eta'))
                    if key != last_emit[0] or now - last_emit[1] >= 1:
                        last_emit = (key, now)
                        self._report(progress, service, info, b_on)
                changed.wait(self.TICK)
                changed.clear()
        finally:
            with lock:
                race['closed'] = True
                left = [r for r in race['all'] if r.outcome is not None and r is not race['winner']]
            for r in race['all']:
                r.stop.set()
            for r in left:
                _discard(r.private)

    def decrypt(self, *a, **k):
        return self._run('decrypt', a, k)

    def encrypt(self, *a, **k):
        return self._run('encrypt', a, k)

    def resign(self, *a, **k):
        return self._run('resign', a, k)

    def __getattr__(self, name):
        if name in ('primary', 'fallback', 'first'):
            raise AttributeError(name)
        return getattr(self.fallback if self.first else self.primary, name)
