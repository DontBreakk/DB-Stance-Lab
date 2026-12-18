# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import time
from pathlib import Path

TOKEN_RE = re.compile(r'[0-9a-f]{64}\Z')
INSTALL_RE = re.compile(r'[0-9a-f]{32}\Z')
INSTALL_FILE = 'install.json'
TOKEN_FILE = 'install-token.json'
ENROLL_URL = os.environ.get('STANCELAB_POOL_ENROLL_URL')
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def _write_private(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('%s.%s.tmp' % (path.name, secrets.token_hex(4)))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        if os.name != 'nt':
            os.chmod(str(tmp), 0o600)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise


def install_id(data_dir):
    path = Path(data_dir) / INSTALL_FILE
    try:
        got = json.loads(path.read_text('utf-8'))
        if isinstance(got, dict) and isinstance(got.get('id'), str) and INSTALL_RE.match(got['id']):
            return got['id']
    except (OSError, ValueError):
        pass
    new = secrets.token_hex(16)
    try:
        _write_private(path, json.dumps({'id': new}))
    except OSError:
        pass
    return new


class Signer:
    PREFIX = b'sg-install-v1\n'

    def __init__(self, token, install_id=None):
        self.token = token
        self.install_id = install_id if install_id else None

    def available(self):
        return bool(self.token)

    def sign(self, message):
        if self.install_id is not None:
            message = self.PREFIX + self.install_id.encode('ascii') + b'\n' + message
        return hmac.new(bytes.fromhex(self.token), message, hashlib.sha256).hexdigest()

    def headers(self):
        return {'X-SG-Install': self.install_id} if self.install_id is not None else {}


def _read_token(data_dir):
    try:
        got = json.loads((Path(data_dir) / TOKEN_FILE).read_text('utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(got, dict):
        return None
    token, token_for, iid = got.get('token'), got.get('token_for'), got.get('install_id')
    if (isinstance(token, str) and TOKEN_RE.match(token) and isinstance(token_for, str) and TOKEN_RE.match(token_for)
            and isinstance(iid, str) and INSTALL_RE.match(iid)):
        return {'token': token, 'token_for': token_for, 'install_id': iid}
    return None


class TokenProvider:

    def __init__(self, shared, data_dir, enroll_url=None):
        self.shared = shared if shared and TOKEN_RE.match(shared) else None
        self.data_dir = Path(data_dir)
        self.enroll_url = enroll_url if enroll_url is not None else ENROLL_URL

    def available(self):
        return bool(self.shared)

    def install_id(self):
        return install_id(self.data_dir)

    def signer(self):
        if not self.shared:
            return Signer(None)
        got = _read_token(self.data_dir)
        if got is not None and got['token_for'] == self.shared:
            return Signer(got['token'], got['install_id'])
        return Signer(self.shared)

    def enrolled(self):
        got = _read_token(self.data_dir)
        return got is not None and got['token_for'] == self.shared

    def store(self, token):
        if not self.shared or not (isinstance(token, str) and TOKEN_RE.match(token)):
            return False
        try:
            _write_private(self.data_dir / TOKEN_FILE, json.dumps(
                {'token': token, 'token_for': self.shared, 'install_id': self.install_id()}))
            return True
        except OSError:
            return False

    def forget(self):
        try:
            os.remove(str(self.data_dir / TOKEN_FILE))
        except OSError:
            pass

    def ensure(self, version='', curl=None, timeout=15):
        if not self.shared or not self.enroll_url:
            return self.enrolled()
        if self.enrolled():
            return True
        try:
            token = enroll(self.shared, self.install_id(), self.enroll_url, version=version, curl=curl, timeout=timeout)
        except Exception:
            return False
        return bool(token) and self.store(token)


def enroll(shared, iid, url, version='', curl=None, timeout=15):
    if not (shared and TOKEN_RE.match(shared)):
        raise ValueError('enroll: no shared token')
    if not INSTALL_RE.match(iid):
        raise ValueError('enroll: bad install id')
    curl = curl or _curl_path()
    body = json.dumps({'install_id': iid, 'version': str(version or '')[:32]}, sort_keys=True).encode('ascii')
    when = int(time.time())
    auth = hmac.new(bytes.fromhex(shared), body + str(when).encode(), hashlib.sha256).hexdigest()
    cmd = [curl, '-q', '-sS', '-m', str(timeout), '--connect-timeout', str(min(8, timeout)),
           '-X', 'POST', '-H', 'Content-Type: application/json', '-H', 'Accept: application/json',
           '-H', 'X-SG-Time: %d' % when, '-H', 'X-SG-Auth: ' + auth, '-H', 'X-SG-Enroll: ' + iid,
           '--data-binary', '@-', '-o', '-', '-w', r'\n%{http_code}', url.rstrip('/')]
    r = subprocess.run(cmd, input=body, capture_output=True, timeout=timeout + 10, creationflags=NOWIN)
    if r.returncode != 0:
        raise OSError('enroll: curl %d' % r.returncode)
    out, _, code = r.stdout.rpartition(b'\n')
    if code.strip() != b'200':
        raise OSError('enroll: HTTP %s' % code.strip().decode('ascii', 'replace'))
    ans = json.loads(out[:4096])
    token = ans.get('token') if isinstance(ans, dict) else None
    if not (isinstance(token, str) and TOKEN_RE.match(token)):
        raise ValueError('enroll: no token in the answer')
    echoed = ans.get('install_id')
    if isinstance(echoed, str) and echoed != iid:
        raise ValueError('enroll: install id mismatch')
    return token


def _curl_path():
    return (os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
            if os.name == 'nt' else __import__('shutil').which('curl') or 'curl')
