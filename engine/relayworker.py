# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import hashlib
import hmac
import os
import subprocess
import time
import uuid
from pathlib import Path

import garlic

RELAY_URL = os.environ.get('STANCELAB_RELAY_URL') or 'https://savegarage.dev/relay/keys'
RELAY_TOKEN_ENV = 'STANCELAB_RELAY_TOKEN'
TOKEN_RE = __import__('re').compile(r'[0-9a-f]{64}\Z')
TIME_WINDOW = 90
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def load_token(path=None):
    env = os.environ.get(RELAY_TOKEN_ENV)
    if env and TOKEN_RE.match(env.strip()):
        return env.strip()
    for p in ([Path(path)] if path else [Path(__file__).resolve().parent.parent / 'relay.token']):
        try:
            t = p.read_text('ascii').strip()
            if TOKEN_RE.match(t):
                return t
        except (OSError, ValueError):
            pass
    return None


def sign(token, body, when):
    return hmac.new(bytes.fromhex(token), body + str(when).encode(), hashlib.sha256).hexdigest()


def _signer(token, signer):
    if signer is not None:
        return signer
    if not token:
        return None
    import installtoken
    return installtoken.Signer(token)


class RelayWorker:
    SERVICE = 'the Save Garage relay'
    CONNECT_TIMEOUT = 8
    KEY_TIMEOUT = 20

    def __init__(self, url=None, token=None, version='', signer=None):
        self.url = (url or RELAY_URL).rstrip('/')
        self.token = token if token is not None else load_token()
        self.version = version
        self.signer = _signer(self.token, signer)
        self.curl = (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
                     if os.name == 'nt' else __import__('shutil').which('curl') or 'curl')

    def available(self):
        return bool(self.signer and self.signer.available())

    def _post(self, body, timeout):
        if not self.available():
            raise garlic.NotSignedIn()
        when = int(time.time())
        auth = self.signer.sign(body + str(when).encode())
        inst = ['-H', 'X-SG-Install: ' + self.signer.headers()['X-SG-Install']] if self.signer.headers() else []
        cmd = [self.curl, '-q', '-sS', '-m', str(timeout), '--connect-timeout', str(self.CONNECT_TIMEOUT),
               '-X', 'POST', '-H', 'Content-Type: application/octet-stream',
               '-H', 'X-SG-Time: %d' % when, '-H', 'X-SG-Auth: ' + auth,
               '-H', 'X-SG-Ver: ' + (self.version or '')[:16]] + inst + ['--data-binary', '@-',
               '-D', '-', '-o', '-', '-w', r'\n%{http_code}', self.url]
        try:
            r = subprocess.run(cmd, input=body, capture_output=True, timeout=timeout + 10, creationflags=NOWIN)
        except (subprocess.SubprocessError, OSError) as e:
            raise garlic.NetworkError('relay: ' + type(e).__name__)
        if r.returncode != 0:
            raise garlic.NetworkError('relay: curl %d' % r.returncode)
        out, _, code = r.stdout.rpartition(b'\n')
        headers, out = _headers(out)
        status = int(code) if code.strip().isdigit() else 0
        if status == 429:
            raise garlic.RateLimited(429, None)
        if status == 401:
            raise clock_error(headers.get('date'), 'key request')
        if status == 403:
            raise garlic.KeyDisabled(status)
        if 500 <= status <= 599:
            raise garlic.Unavailable(status)
        if status != 200:
            raise garlic.GarlicError('relay: HTTP %d' % status)
        return out

    def derive(self, client_hex, server_hex, timeout=None, on_request=None, on_status=None, wanted=None):
        body = bytes.fromhex(client_hex) + bytes.fromhex(server_hex)
        if len(body) != 32:
            raise garlic.GarlicError('relay: a request is 32 bytes')
        if on_request:
            on_request()
        key = self._post(body, self.KEY_TIMEOUT if timeout is None else max(5, int(timeout)))
        if len(key) != 40:
            raise garlic.GarlicError('relay: the key is the wrong length')
        return key

    def check(self):
        try:
            self.derive('00' * 16, '11' * 16, timeout=self.CONNECT_TIMEOUT)
            return {'ok': True, 'error': None}
        except garlic.NotSignedIn:
            return {'ok': False, 'error': 'no_token'}
        except Exception as e:
            return {'ok': False, 'error': type(e).__name__}


CRYPT_URL = os.environ.get('STANCELAB_RELAY_CRYPT_URL') or 'https://savegarage.dev/relay/crypt'
STATUS_URL = os.environ.get('STANCELAB_RELAY_STATUS_URL')
STATES = ('idle', 'queued', 'busy', 'down', 'off')
NAME_RE = __import__('re').compile(r'[A-Za-z0-9_][A-Za-z0-9_-]{0,63}\Z')
ACCOUNT_RE = __import__('re').compile(r'[0-9A-Fa-f]{16}\Z')
CODE_RE = __import__('re').compile(rb'[a-z_]{1,32}\Z')


def crypt_message(op, name, account, when, digest):
    return ('sg-crypt-v1\n%s\n%s\n%s\n%s\n%s' % (op, name, account, when, digest)).encode('ascii')


class BackupError(garlic.GarlicError):
    pass


class BackupJobFailed(BackupError, garlic.JobFailed):
    pass


class BackupRefused(BackupError):
    pass


class BackupClockError(BackupError, garlic.ClockRefused):

    def __init__(self, status=401, skew=None, what='request'):
        self.status, self.skew = status, skew
        off = describe_skew(skew)
        garlic.GarlicError.__init__(self, "backup service: this computer's date and time look wrong, so it refused the "
                                    '%s (HTTP %d%s)' % (what, status, ', the clock is about ' + off if off else ''))


def clock_error(date, what='request'):
    return garlic.note_clock(BackupClockError(401, clock_skew(date), what))


def clock_skew(date, now=None):
    if not date:
        return None
    import datetime
    import email.utils
    try:
        when = email.utils.parsedate_to_datetime(date)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return when.timestamp() - (time.time() if now is None else now)


def describe_skew(skew):
    if skew is None or abs(skew) <= TIME_WINDOW:
        return None
    a, way = abs(skew), 'behind' if skew > 0 else 'ahead'
    minutes = max(2, int(a / 60 + .5))
    if minutes < 120:
        return '%d minutes %s' % (minutes, way)
    hours = int(a / 3600 + .5)
    if hours < 48:
        return '%d hours %s' % (hours, way)
    return '%d days %s' % (int(a / 86400 + .5), way)


class BackupUnavailable(BackupError, garlic.Unavailable):

    def __init__(self, status, why='unavailable'):
        garlic.GarlicError.__init__(self, "Save Garage's backup service is %s (HTTP %d)" % (why, status))
        self.status = status


class BackupNetworkError(BackupError, garlic.NetworkError):
    pass


class RelayCrypto:
    SERVICE = "Save Garage's backup service"
    STOPPABLE = True
    STATUS_TIMEOUT = 5
    CONNECT_TIMEOUT = 10
    TIMEOUT = 300
    BUSY_TRIES = 4
    BUSY_WAIT = 60

    def __init__(self, url=None, token=None, version='', sleep=time.sleep, signer=None):
        self.url = (url or CRYPT_URL).rstrip('/')
        self.token = token if token is not None else load_token()
        self.version = version
        self.sleep = sleep
        self.signer = _signer(self.token, signer)
        self.curl = (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
                     if os.name == 'nt' else __import__('shutil').which('curl') or 'curl')

    def available(self):
        return bool(self.signer and self.signer.available())

    def reachable(self):
        return self.available()

    def status_url(self):
        if STATUS_URL:
            return STATUS_URL
        base = self.url[:-len('/crypt')] if self.url.endswith('/crypt') else self.url.rsplit('/', 1)[0]
        return base + '/status'

    def status(self):
        if not self.token:
            return 'unknown'
        cmd = [self.curl, '-q', '-sS', '-m', str(self.STATUS_TIMEOUT), '--connect-timeout', str(self.STATUS_TIMEOUT),
               '-H', 'Accept: application/json', '-o', '-', '-w', r'\n%{http_code}', self.status_url()]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=self.STATUS_TIMEOUT + 5, creationflags=NOWIN)
        except (subprocess.SubprocessError, OSError):
            return 'unknown'
        out, _, code = r.stdout.rpartition(b'\n')
        if r.returncode != 0 or code.strip() != b'200':
            return 'unknown'
        try:
            v = __import__('json').loads(out[:4096]).get('crypt')
        except (ValueError, AttributeError):
            return 'unknown'
        return v if v in STATES else 'unknown'

    def decrypt(self, image_path, out_dir, on_status=None, *, busy_tries=None, stop=None):
        import localworker
        name = self._name(image_path)
        os.makedirs(out_dir, exist_ok=True)
        base = os.path.join(out_dir, '.%s.backup-%s' % (name, uuid.uuid4().hex))
        result, staged = base + '.zip', base + '.d'
        try:
            self._call('decrypt', image_path, 'application/octet-stream', name, '', result, on_status, busy_tries, stop)
            try:
                return localworker._extract(result, out_dir, staged)
            except localworker.LocalWorkerError as e:
                raise BackupError(str(e).replace('local worker', 'backup service')) from None
        finally:
            localworker._remove(result, staged)

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._image('encrypt', workspace_zip, 'application/zip', '', account_id_hex, out_path, on_status, busy_tries,
                           stop)

    def resign(self, image_path, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._image('resign', image_path, 'application/octet-stream', self._name(image_path), account_id_hex,
                           out_path, on_status, busy_tries, stop)

    @staticmethod
    def _name(path):
        name = os.path.basename(path)
        if not NAME_RE.match(name):
            raise BackupError("backup service: the save's file name isn't one it takes")
        return name

    def _image(self, op, src, ctype, name, account, out_path, on_status, busy_tries=None, stop=None):
        if not isinstance(account, str) or not ACCOUNT_RE.match(account):
            raise BackupError('backup service: the account ID must be 16 hex digits')
        folder = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, '.%s.backup-%s' % (os.path.basename(out_path), uuid.uuid4().hex))
        result = base + '.bin'
        try:
            self._call(op, src, ctype, name, account, result, on_status, busy_tries, stop)
            with open(result, 'rb') as f:
                head = f.read(2)
            if os.path.getsize(result) < 0x1000 or head == b'PK':
                raise BackupError('backup service: the %s result is not a save image' % op)
            os.replace(result, out_path)
            return out_path
        finally:
            try:
                os.remove(result)
            except OSError:
                pass

    def _call(self, op, src, ctype, name, account, dest, on_status, busy_tries=None, stop=None):
        tries = max(1, busy_tries or self.BUSY_TRIES)
        if not self.available():
            raise garlic.NotSignedIn()
        h = hashlib.sha256()
        with open(src, 'rb') as f:
            for part in iter(lambda: f.read(1024 * 1024), b''):
                h.update(part)
        digest = h.hexdigest()
        for attempt in range(1, tries + 1):
            if on_status:
                on_status("sent to Save Garage's backup service")
            if stop is not None and stop.is_set():
                raise garlic.Cancelled()
            status, headers, body = self._post(op, src, ctype, name, account, digest, dest, stop)
            if status == 200:
                if on_status:
                    on_status("done by Save Garage's backup service")
                return
            try:
                os.remove(dest)
            except OSError:
                pass
            code = body.strip() if CODE_RE.match(body.strip()) else b''
            wait = retry_after(headers.get('retry-after'))
            if status in (429, 503) and code in (b'busy', b'rate_limited') and wait is not None \
                    and wait <= self.BUSY_WAIT and attempt < tries:
                if on_status:
                    on_status("Save Garage's backup service is busy, trying again in %d s" % wait)
                if stop is None or self.sleep is not time.sleep:
                    self.sleep(wait)
                elif stop.wait(wait):
                    raise garlic.Cancelled()
                if stop is not None and stop.is_set():
                    raise garlic.Cancelled()
                continue
            raise self._error(status, code.decode('ascii'), headers.get('date'))

    @staticmethod
    def _error(status, code, date=None):
        if status == 429:
            return BackupUnavailable(status, 'busy (too many requests from this computer)')
        if status == 503:
            return BackupUnavailable(status, 'busy' if code == 'busy' else 'switched off' if code == 'off' else 'unavailable')
        if status in (502, 504):
            return BackupUnavailable(status, "unavailable (its worker didn't finish the job)")
        if status == 422:
            return BackupJobFailed('backup service: the job failed (%s)' % (code or 'HTTP 422'))
        if status == 401:
            return clock_error(date)
        if status == 403:
            return BackupRefused("backup service: it doesn't take requests from this copy of Save Garage, which isn't an "
                                 'official release or is too old (HTTP 403)')
        return BackupError('backup service: refused the request (HTTP %d%s)' % (status, ', ' + code if code else ''))

    def _post(self, op, src, ctype, name, account, digest, dest, stop=None):
        when = int(time.time())
        auth = self.signer.sign(crypt_message(op, name, account, when, digest))
        conf = ['header = "Content-Type: %s"' % ctype, 'header = "Expect:"', 'header = "X-SG-Op: %s"' % op,
                'header = "X-SG-Time: %d"' % when, 'header = "X-SG-Auth: %s"' % auth,
                'header = "X-SG-Ver: %s"' % ''.join(c for c in (self.version or '')[:16] if c.isalnum() or c in '.-')]
        iid = self.signer.headers().get('X-SG-Install')
        if iid:
            conf.append('header = "X-SG-Install: %s"' % iid)
        if name:
            conf.append('header = "X-SG-Name: %s"' % name)
        if account:
            conf.append('header = "X-SG-Account: %s"' % account)
        cmd = [self.curl, '-q', '-sS', '-m', str(self.TIMEOUT), '--connect-timeout', str(self.CONNECT_TIMEOUT),
               '-X', 'POST', '--data-binary', '@' + str(src), '-D', '-', '-o', str(dest), '-w', r'\n%{http_code}',
               '-K', '-', self.url]
        try:
            out, err, returncode = run_stoppable(cmd, ''.join(c + '\n' for c in conf).encode('ascii'), self.TIMEOUT + 15, stop)
        except (subprocess.SubprocessError, OSError) as e:
            raise BackupNetworkError('network: backup service: ' + type(e).__name__) from None
        if returncode != 0:
            raise BackupNetworkError('network: backup service: curl %d' % returncode)
        out, _, code = out.rpartition(b'\n')
        headers, out = _headers(out)
        status = int(code) if code.strip().isdigit() else 0
        body = b''
        if status != 200:
            try:
                with open(dest, 'rb') as f:
                    body = f.read(64)
            except OSError:
                pass
        return status, headers, body


def _headers(out):
    headers, m = {}, garlic.Garlic.HEAD.match(out)
    while m:
        headers = {}
        for line in m.group(0).splitlines()[1:]:
            k, colon, v = line.partition(b':')
            if colon:
                headers[k.strip().lower().decode('latin-1')] = v.strip().decode('latin-1')
        out = out[m.end():]; m = garlic.Garlic.HEAD.match(out)
    return headers, out


def retry_after(value):
    return garlic.retry_after(value)


def run_stoppable(cmd, stdin, timeout, stop=None):
    if stop is None:
        r = subprocess.run(cmd, input=stdin, capture_output=True, timeout=timeout, creationflags=NOWIN)
        return r.stdout, r.stderr, r.returncode
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    box = {}

    def talk():
        try:
            box['out'] = p.communicate(stdin)
        except Exception as e:
            box['error'] = e
    t = __import__('threading').Thread(target=talk, daemon=True)
    t.start()
    end = time.monotonic() + timeout
    while t.is_alive():
        if stop.wait(0.1):
            p.kill(); t.join(5)
            raise garlic.Cancelled()
        if time.monotonic() > end:
            p.kill(); t.join(5)
            raise subprocess.TimeoutExpired(cmd, timeout)
    if 'out' not in box:
        raise subprocess.SubprocessError('curl ended without its output')
    return box['out'][0], box['out'][1], p.returncode


POOL_BASE = (os.environ.get('STANCELAB_POOL_URL') or 'https://pool.savegarage.dev').rstrip('/')
POOL_KEYS_URL = os.environ.get('STANCELAB_POOL_KEYS_URL') or POOL_BASE + '/relay/keys'
POOL_CRYPT_URL = os.environ.get('STANCELAB_POOL_CRYPT_URL') or POOL_BASE + '/relay/crypt'
POOL_STATUS_URL = os.environ.get('STANCELAB_POOL_STATUS_URL')
POOL_SERVICE = 'a community console in the Save Garage pool'


class PoolWorker(RelayWorker):
    SERVICE = POOL_SERVICE

    def __init__(self, url=None, token=None, version='', signer=None):
        super().__init__(url=url or POOL_KEYS_URL, token=token, version=version, signer=signer)


class PoolCrypto(RelayCrypto):
    SERVICE = POOL_SERVICE

    def __init__(self, url=None, token=None, version='', sleep=time.sleep, signer=None):
        super().__init__(url=url or POOL_CRYPT_URL, token=token, version=version, sleep=sleep, signer=signer)

    def status_url(self):
        if POOL_STATUS_URL:
            return POOL_STATUS_URL
        return super().status_url()
