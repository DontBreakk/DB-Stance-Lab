# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from zlib import error as zlib_error

import ed25519

if os.name == 'nt':
    import msvcrt
else:
    import fcntl

REPO = 'NotHGM/save-garage'
PUBLIC_KEY = bytes.fromhex('6f0bfbc6f95630242a67f5559cdc2254de0cc75f52b385075b21d56e9e8b3f51')
USER_AGENT = 'SaveGarage-update-check (+https://github.com/NotHGM/save-garage)'
NOTES = 'https://github.com/NotHGM/save-garage/releases/tag/v%s'
CHECK_EVERY = 6 * 3600
FIRST_CHECK = 1
NOTES_LIMIT, TITLE_LIMIT = 20000, 120
MANUAL_GAP = 10
SUMS, SIG = 'SHA256SUMS.txt', 'SHA256SUMS.txt.sig'
API_LIMIT, SUMS_LIMIT, SIG_LIMIT = 1 << 20, 64 << 10, 1024
ASSET_LIMIT = 100 << 20
MAX_FILES, MAX_FILE, MAX_TOTAL = 20000, 150 << 20, 400 << 20
ASSETS = {'windows': 'SaveGarage-{v}-windows-x64.zip', 'macos': 'SaveGarage-{v}-macos.zip',
          'linux': 'SaveGarage-{v}-linux-x64.tar.gz'}
LAUNCHERS = {'windows': 'Start Save Garage.bat', 'macos': 'Start Save Garage.command'}
SHELLS = {'windows': 'Save Garage.exe'}
TOP = 'SaveGarage'
TRIAL_ENV = 'STANCELAB_UPDATE_TRIAL'
CHOSEN_ENV = 'STANCELAB_UPDATE_CHOSEN'
FIRST_RUN = {'version': None}
NOWIN = 0x08000000 if os.name == 'nt' else 0
PLATFORM = ('windows' if os.name == 'nt' else 'macos' if sys.platform == 'darwin'
            else 'linux' if sys.platform.startswith('linux') else 'other')
EXECUTABLE = sys.executable
FROZEN = bool(getattr(sys, 'frozen', False))

_V = r'(?:0|[1-9][0-9]{0,5})'
VERSION_RE = re.compile(r'(%s)\.(%s)\.(%s)' % (_V, _V, _V))
SUMS_LINE = re.compile(r'([0-9a-f]{64}) [ *](SaveGarage-(%s\.%s\.%s)-[A-Za-z0-9][A-Za-z0-9._-]{0,80})' % (_V, _V, _V))
NAME_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._ -]{0,63}')
BUNDLE_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9._ -]{0,63}')
WIN_RESERVED = re.compile(r'(con|prn|aux|nul|clock\$|conin\$|conout\$|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3]) *', re.I)
LINUX_TOP = ('SaveGarage', '_internal', 'build.json')


class UpdateError(Exception):

    def __init__(self, code, detail=''):
        super().__init__('%s: %s' % (code, detail) if detail else code)
        self.code, self.detail = code, str(detail)[:300]


def parse_version(s):
    m = VERSION_RE.fullmatch(s) if isinstance(s, str) else None
    return tuple(int(x) for x in m.groups()) if m else None


def newer(a, b):
    pa, pb = parse_version(a), parse_version(b)
    return pa is not None and pb is not None and pa > pb


def data_dir(root, desktop, platform=None):
    platform = platform or PLATFORM
    if not desktop:
        return Path(root) / 'data'
    if platform == 'macos':
        return Path.home() / 'Library' / 'Application Support' / 'SaveGarage'
    if platform == 'windows':
        return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'SaveGarage'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'SaveGarage'


def in_git(path):
    for d in [path, *path.parents]:
        if os.path.lexists(d / '.git'):
            return True
    return False


def read_json(path):
    try:
        v = json.loads(Path(path).read_text('utf-8'))
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def _win_retry(fn, *args, tries=8, step=0.05):
    for i in range(tries):
        try:
            return fn(*args)
        except PermissionError:
            if os.name != 'nt' or i == tries - 1:
                raise
            time.sleep(step * (i + 1))


def write_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + '.%s.tmp' % secrets.token_hex(4))
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(obj, indent=1))
            f.flush()
            os.fsync(f.fileno())
        _win_retry(os.replace, tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    if os.name != 'nt':
        try:
            fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


def curl_path():
    if os.name == 'nt':
        return os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'curl.exe')
    return shutil.which('curl') or 'curl'


def log(update_dir, msg):
    try:
        p = Path(update_dir) / 'update.log'
        if p.is_file() and p.stat().st_size > 256 << 10:
            p.write_bytes(p.read_bytes()[-(64 << 10):])
        with open(p, 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))
    except OSError:
        pass


def app_version(root):
    try:
        m = re.search(r"^VERSION = '([^']+)'", (Path(root) / 'engine' / 'app.py').read_text('utf-8'), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def _same(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def shell_install(layout):
    shell = SHELLS.get(layout.flavour)
    return bool(shell and layout.install and (Path(layout.install) / shell).is_file()
                and not (Path(layout.install) / LAUNCHERS[layout.flavour]).is_file())


def shell_version():
    v = os.environ.get('STANCELAB_SHELL', '').partition('/')[2]
    return v if parse_version(v) else None


def shell_ok(build):
    need = build.get('shellMin')
    if need is None:
        return True
    have = shell_version()
    return bool(parse_version(need) and have and not newer(need, have))


def _names(v):
    return isinstance(v, list) and all(isinstance(n, str) and NAME_RE.fullmatch(n) and n.lower() not in ('python', 'build.json', 'data')
                                       and n.rstrip(' .') == n for n in v) and len(set(n.lower() for n in v)) == len(v)


def _bundle_names(v):
    return (isinstance(v, list) and all(isinstance(n, str) and BUNDLE_RE.fullmatch(n) and n.rstrip(' .') == n for n in v)
            and len(set(v)) == len(v) and all(n in v for n in LINUX_TOP))


def _can_write(d):
    try:
        fd, p = tempfile.mkstemp(prefix='.sg-write-test-', dir=str(d))
        os.close(fd)
        os.unlink(p)
        return True
    except OSError:
        return False


def _writable(d):
    return _can_write(d) if os.name == 'nt' else os.access(d, os.W_OK)


class Layout:

    def __init__(self, root, mode='notify', why='unknown', flavour=None, install=None, build=None, desktop=False):
        self.root, self.mode, self.why, self.flavour, self.install = root, mode, why, flavour, install
        self.build, self.desktop = build or {}, desktop

    @property
    def version(self):
        return self.build.get('version')

    @property
    def data(self):
        return data_dir(self.root, self.desktop)

    def __repr__(self):
        return '<Layout %s %s %s>' % (self.flavour, self.mode, self.why)


def detect(root, version, desktop, platform=None, executable=None, frozen=None, strict=True):
    platform = platform or PLATFORM
    frozen = FROZEN if frozen is None else frozen
    exe = Path(executable or EXECUTABLE)
    root = Path(root).resolve()
    out = Layout(root, desktop=desktop)
    if in_git(root):
        out.why = 'checkout'
        return out
    install = exe.resolve().parent if frozen else root.parent
    if in_git(install):
        out.why = 'checkout'
        return out
    build = read_json((install if frozen else root) / 'build.json')
    if not build or build.get('flavour') not in ASSETS or not parse_version(build.get('version')):
        return out
    if strict and build.get('version') != version:
        return out
    flavour = build['flavour']
    out.flavour, out.build, out.install = flavour, build, install
    if flavour != platform:
        return out
    if flavour == 'linux':
        if not (frozen and _same(exe, install / 'SaveGarage') and _same(root, install / '_internal')):
            return out
        try:
            names = set(os.listdir(install))
        except OSError:
            return out
        if not _bundle_names(build.get('files')) or not names <= set(build['files']):
            return out
        writable = [install.parent, install]
    else:
        launcher = (install / LAUNCHERS[flavour]).is_file() or (flavour in SHELLS and (install / SHELLS[flavour]).is_file())
        if frozen or root.name != 'app' or not launcher:
            return out
        if not (_names(build.get('files')) and _names(build.get('top')) and LAUNCHERS[flavour] in build['top']
                and isinstance(build.get('runtime'), str)):
            return out
        if flavour == 'windows' and not _same(exe, root / 'python' / 'python.exe'):
            return out
        writable = [install, root]
    if not desktop:
        out.why = 'not_desktop'
        return out
    if not all(_writable(d) for d in writable):
        out.why = 'read_only'
        return out
    out.mode, out.why = 'install', None
    return out


class LockUnsupported(OSError):
    pass


HELD = {errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES, errno.EDEADLK, getattr(errno, 'EDEADLOCK', errno.EDEADLK)}


class FileLock:

    def __init__(self, path):
        self.path, self.f = Path(path), None

    def acquire(self, wait=0.0):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.path, 'a+b')
        end = time.monotonic() + wait
        while True:
            try:
                if os.name == 'nt':
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.f = f
                return True
            except OSError as e:
                if e.errno not in HELD:
                    f.close()
                    raise LockUnsupported(e.errno, 'files can\'t be locked here: %s' % e)
                if time.monotonic() >= end:
                    f.close()
                    return False
                time.sleep(0.2)

    def release(self):
        f, self.f = self.f, None
        if f:
            try:
                if os.name == 'nt':
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            f.close()


RUN_LOCK = {'lock': None}


def hold_run_lock(update_dir):
    if RUN_LOCK['lock'] is None:
        lk = FileLock(Path(update_dir) / 'run' / ('%d.lock' % os.getpid()))
        try:
            if lk.acquire():
                RUN_LOCK['lock'] = lk
        except OSError:
            pass


def release_run_lock():
    lk, RUN_LOCK['lock'] = RUN_LOCK['lock'], None
    if lk:
        lk.release()


def others_running(update_dir):
    me = '%d.lock' % os.getpid()
    for f in sorted((Path(update_dir) / 'run').glob('*.lock')):
        if f.name == me and RUN_LOCK['lock'] is not None:
            continue
        lk = FileLock(f)
        try:
            if not lk.acquire():
                return True
        except OSError:
            return True
        lk.release()
        try:
            f.unlink()
        except OSError:
            pass
    return False


def check_url(url):
    if not (url.startswith('https://') or re.match(r'http://127\.0\.0\.1:[0-9]{2,5}/', url)):
        raise UpdateError('internal', 'refused URL')


class Fetcher:

    def __init__(self, proxy='', curl=None, user_agent=None):
        self.proxy = proxy or ''
        self.curl = curl or curl_path()
        self.user_agent = user_agent or USER_AGENT

    def get(self, url, limit, timeout, accept='*/*', sink=None, progress=None, stop=None):
        check_url(url)
        proto = '=https' if url.startswith('https://') else '=http'
        cmd = [self.curl, '-q', '-sS', '-f', '-L', '--max-redirs', '5', '--proto', proto, '--proto-redir', proto,
               '--connect-timeout', '10', '-m', str(int(timeout)), '--speed-limit', '1000', '--speed-time', '60',
               '--max-filesize', str(limit), '-A', self.user_agent, '-H', 'Accept: ' + accept]
        if self.proxy:
            cmd += ['-x', self.proxy]
        cmd.append(url)
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
        except OSError as e:
            raise UpdateError('network', 'curl: %s' % e)
        watchdog = threading.Timer(timeout + 15, p.kill)
        watchdog.daemon = True
        watchdog.start()
        got, chunks = 0, []
        try:
            while True:
                b = p.stdout.read(1 << 16)
                if not b:
                    break
                got += len(b)
                if got > limit:
                    raise UpdateError('too_large', 'over %d bytes' % limit)
                if stop and stop():
                    raise UpdateError('cancelled')
                if sink is not None:
                    sink(b)
                else:
                    chunks.append(b)
                if progress:
                    progress(got)
            err = p.stderr.read()
            rc = p.wait(timeout=30)
        finally:
            watchdog.cancel()
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()
            p.stderr.close()
        if rc == 63:
            raise UpdateError('too_large', 'over %d bytes' % limit)
        if rc != 0:
            raise UpdateError('network', 'curl exit %d: %s' % (rc, err.decode('utf-8', 'replace').strip()[:160]))
        return b''.join(chunks)


class Source:

    def __init__(self, server=None):
        base_api, base = 'https://api.github.com', 'https://github.com'
        if server:
            base_api = base = server
        self.api = '%s/repos/%s/releases/latest' % (base_api, REPO)
        self.files = '%s/%s/releases/download/' % (base, REPO)
        self.local = bool(server)

    @classmethod
    def from_env(cls):
        s = os.environ.get('STANCELAB_UPDATE_SERVER', '')
        return cls(s if re.fullmatch(r'http://127\.0\.0\.1:[0-9]{2,5}', s) else None)

    def file(self, version, name):
        return '%sv%s/%s' % (self.files, version, name)


UNSAFE_TEXT = re.compile('[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]')


def clean_text(v, limit, one_line=False):
    if not isinstance(v, str):
        return '', False
    t = UNSAFE_TEXT.sub('', v.replace('\r\n', '\n').replace('\r', '\n'))
    if one_line:
        t = ' '.join(t.split())
    t = t.strip()
    if len(t) <= limit:
        return t, False
    cut = t.rfind('\n', 0, limit)
    return t[:cut if cut > limit // 2 else limit].rstrip(), True


def latest_release(fetch, source):
    try:
        raw = fetch.get(source.api, API_LIMIT, 20, accept='application/vnd.github+json')
        rel = json.loads(raw.decode('utf-8'))
    except UpdateError as e:
        raise UpdateError('check_failed', e.detail or e.code)
    except ValueError:
        raise UpdateError('check_failed', 'not JSON')
    if not isinstance(rel, dict):
        raise UpdateError('check_failed', 'not a release')
    if rel.get('draft') is not False or rel.get('prerelease') is not False:
        return None
    tag = rel.get('tag_name')
    if not isinstance(tag, str) or not tag.startswith('v') or not parse_version(tag[1:]):
        return None
    assets = {}
    for a in rel.get('assets') or []:
        if isinstance(a, dict) and isinstance(a.get('name'), str) and a.get('state', 'uploaded') == 'uploaded':
            assets[a['name']] = a.get('size') if isinstance(a.get('size'), int) else 0
    title, _ = clean_text(rel.get('name'), TITLE_LIMIT, one_line=True)
    notes, cut = clean_text(rel.get('body'), NOTES_LIMIT)
    return {'version': tag[1:], 'assets': assets, 'title': title, 'notes': notes, 'cut': cut}


def parse_sums(data):
    try:
        text = data.decode('ascii')
    except UnicodeDecodeError:
        raise UpdateError('bad_version', 'SHA256SUMS.txt is not plain text')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    out, versions = {}, set()
    for line in lines:
        m = SUMS_LINE.fullmatch(line)
        if not m or m.group(2) in out:
            raise UpdateError('bad_version', 'a line of SHA256SUMS.txt is not a SaveGarage file')
        out[m.group(2)] = m.group(1)
        versions.add(m.group(3))
    if len(versions) != 1:
        raise UpdateError('bad_version', 'SHA256SUMS.txt names %d versions' % len(versions))
    return versions.pop(), out


def verified_sums(sums, sig, version, key=None):
    if len(sig) != 64 or not ed25519.verify(PUBLIC_KEY if key is None else key, sums, sig):
        raise UpdateError('bad_signature')
    v, listed = parse_sums(sums)
    if v != version:
        raise UpdateError('bad_version', 'the signed list is for %s' % v)
    return listed


def safe_parts(name):
    if not name or len(name) > 400 or name.startswith('/') or re.search(r'[\x00-\x1f\\:*?"<>|]', name):
        raise UpdateError('bad_archive', 'unsafe name')
    parts = name[:-1].split('/') if name.endswith('/') else name.split('/')
    if parts[0] != TOP or len(parts) > 40:
        raise UpdateError('bad_archive', 'outside the SaveGarage folder')
    for p in parts:
        if p in ('', '.', '..') or p.rstrip(' .') != p or WIN_RESERVED.fullmatch(p.split('.')[0]):
            raise UpdateError('bad_archive', 'unsafe name')
    return parts


class _Unpacker:

    def __init__(self, dest, skip=None):
        self.dest, self.skip = Path(dest), skip or (lambda rel: False)
        self.files, self.skipped, self.seen, self.total = {}, {}, set(), 0

    def _target(self, parts, is_dir):
        rel = '/'.join(parts)
        low = rel.lower()
        if low in self.seen and not is_dir:
            raise UpdateError('bad_archive', 'a file is in the archive twice')
        self.seen.add(low)
        if len(self.seen) > MAX_FILES:
            raise UpdateError('too_large', 'too many files')
        target = self.dest.joinpath(*parts)
        base = os.path.realpath(self.dest)
        if os.path.commonpath([base, os.path.realpath(target)]) != base:
            raise UpdateError('bad_archive', 'outside the folder')
        return rel, target

    def dir(self, parts):
        if self.skip('/'.join(parts) + '/'):
            return
        _, target = self._target(parts, True)
        target.mkdir(parents=True, exist_ok=True)

    def file(self, parts, src, executable):
        rel, target = self._target(parts, False)
        h, n = hashlib.sha256(), 0
        skip = self.skip(rel)
        out = None
        if not skip:
            target.parent.mkdir(parents=True, exist_ok=True)
            out = open(target, 'xb')
        try:
            while True:
                b = src.read(1 << 16)
                if not b:
                    break
                n += len(b)
                self.total += len(b)
                if n > MAX_FILE or self.total > MAX_TOTAL:
                    raise UpdateError('too_large', 'unpacks too large')
                h.update(b)
                if out:
                    out.write(b)
        finally:
            if out:
                out.close()
        (self.skipped if skip else self.files)[rel] = h.hexdigest()
        if out and os.name != 'nt':
            os.chmod(target, 0o755 if executable else 0o644)


def unpack(archive, dest, kind, skip=None):
    u = _Unpacker(dest, skip)
    try:
        if kind == 'zip':
            with zipfile.ZipFile(archive) as z:
                infos = z.infolist()
                if len(infos) > MAX_FILES:
                    raise UpdateError('too_large', 'too many files')
                for i in infos:
                    parts = safe_parts(i.filename)
                    mode = i.external_attr >> 16
                    if (i.create_system == 3 and stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)) or i.flag_bits & 0x1 \
                            or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                        raise UpdateError('bad_archive', 'a link, device or encrypted member')
                    if i.is_dir():
                        u.dir(parts)
                        continue
                    if i.file_size > MAX_FILE:
                        raise UpdateError('too_large', 'unpacks too large')
                    with z.open(i) as src:
                        u.file(parts, src, bool(mode & 0o111))
        elif kind == 'tar':
            with tarfile.open(archive, 'r|gz') as t:
                for m in t:
                    parts = safe_parts(m.name + ('/' if m.isdir() else ''))
                    if m.isdir():
                        u.dir(parts)
                        continue
                    if not m.isreg() or m.issparse():
                        raise UpdateError('bad_archive', 'a link, device or special member')
                    if m.size > MAX_FILE:
                        raise UpdateError('too_large', 'unpacks too large')
                    u.file(parts, t.extractfile(m), bool(m.mode & 0o111))
        else:
            raise UpdateError('internal', 'unknown archive kind')
    except (FileExistsError, NotADirectoryError, IsADirectoryError):
        raise UpdateError('bad_archive', 'members that clash')
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, ValueError, zlib_error) as e:
        raise UpdateError('bad_archive', repr(e)[:120])
    except OSError as e:
        raise UpdateError('disk', repr(e)[:120])
    return u.files, u.skipped


def runtime_id(digests):
    lines = ''.join('%s  %s\n' % (d, p) for p, d in sorted(digests.items()))
    return hashlib.sha256(lines.encode('utf-8')).hexdigest()


def check_package(top, flavour, version, files, skipped):
    if flavour == 'linux':
        build = read_json(top / 'build.json')
        ok = (build and build.get('flavour') == 'linux' and build.get('version') == version and (top / 'SaveGarage').is_file()
              and (top / '_internal').is_dir() and _bundle_names(build.get('files')) and set(os.listdir(top)) <= set(build['files']))
        if not ok:
            raise UpdateError('bad_package', 'not the Linux build of %s' % version)
        return build
    app = top / 'app'
    build = read_json(app / 'build.json')
    if not (build and build.get('flavour') == flavour and build.get('version') == version and _names(build.get('files'))
            and _names(build.get('top')) and LAUNCHERS[flavour] in build['top'] and isinstance(build.get('runtime'), str)):
        raise UpdateError('bad_package', 'not the %s build of %s' % (flavour, version))
    missing = [n for n in build['files'] if not (app / n).exists()] + [n for n in build['top'] if not (top / n).is_file()]
    if missing or not (app / 'engine' / 'main.py').is_file():
        raise UpdateError('bad_package', 'files missing')
    if flavour == 'windows':
        prefix = '%s/app/python/' % TOP
        rt = {p[len(prefix):]: d for p, d in skipped.items() if p.startswith(prefix)}
        if not rt or runtime_id(rt) != build['runtime']:
            raise UpdateError('bad_package', 'the Python runtime does not match build.json')
    else:
        req = files.get('%s/app/requirements.txt' % TOP)
        if not req or req != build['runtime']:
            raise UpdateError('bad_package', 'requirements.txt does not match build.json')
    return build


def staged_info(update_dir, layout):
    st = read_json(Path(update_dir) / 'staged' / 'staged.json')
    if not st or st.get('flavour') != layout.flavour or not newer(st.get('version'), layout.version):
        return None
    if layout.flavour != 'linux' and (st.get('build') or {}).get('runtime') != layout.build.get('runtime'):
        return None
    if shell_install(layout) and not shell_ok(st.get('build') or {}):
        return None
    files = st.get('files')
    return st if isinstance(files, dict) and files else None


def hash_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def stage(fetch, source, layout, rel, update_dir, progress=None, key=None, stop=None, phase=None):
    v, flavour = rel['version'], layout.flavour
    name = ASSETS[flavour].format(v=v)
    assets = rel['assets']
    if SUMS not in assets or SIG not in assets:
        raise UpdateError('unsigned')
    if name not in assets:
        raise UpdateError('no_asset', name)
    if assets[name] > ASSET_LIMIT:
        raise UpdateError('too_large', 'the release says %d bytes' % assets[name])
    sums = fetch.get(source.file(v, SUMS), SUMS_LIMIT, 30)
    sig = fetch.get(source.file(v, SIG), SIG_LIMIT, 30)
    listed = verified_sums(sums, sig, v, key)
    if name not in listed:
        raise UpdateError('no_asset', name)
    upd = Path(update_dir)
    upd.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(upd).free
    if free < 4 * max(assets[name], 1 << 20) + (64 << 20):
        raise UpdateError('disk', 'not enough free space')
    work = upd / ('incoming-' + secrets.token_hex(4))
    work.mkdir()
    try:
        archive = work / name
        h = hashlib.sha256()
        with open(archive, 'xb') as f:
            def sink(b):
                h.update(b)
                f.write(b)
            fetch.get(source.file(v, name), ASSET_LIMIT, 900, sink=sink, progress=progress, stop=stop)
        if phase:
            phase('verify')
        if h.hexdigest() != listed[name]:
            raise UpdateError('bad_checksum')
        tree = work / 'tree'
        tree.mkdir()
        skip = (lambda rel_: rel_.startswith('%s/app/python/' % TOP)) if flavour == 'windows' else None
        files, skipped = unpack(archive, tree, 'tar' if name.endswith('.tar.gz') else 'zip', skip)
        build = check_package(tree / TOP, flavour, v, files, skipped)
        archive.unlink()
        if flavour != 'linux' and build['runtime'] != layout.build.get('runtime'):
            return 'manual'
        if shell_install(layout) and not shell_ok(build):
            return 'manual'
        write_json(tree / 'staged.json', {'version': v, 'flavour': flavour, 'asset': name, 'sha256': listed[name],
                                          'build': build, 'files': files, 'staged': int(time.time()), 'attempts': 0})
        old = upd / 'staged'
        prev = None
        if old.exists():
            prev = work / 'old-staged'
            _win_retry(os.rename, old, prev, tries=12, step=0.25)
        try:
            _win_retry(os.rename, tree, old, tries=12, step=0.25)
        except Exception:
            if prev and prev.exists() and not old.exists():
                try:
                    _win_retry(os.rename, prev, old, tries=12, step=0.25)
                except OSError:
                    pass
            raise
        return 'ready'
    finally:
        shutil.rmtree(work, ignore_errors=True)


FINAL = ('runtime',)


def restart_command():
    if FROZEN:
        return [sys.executable] + sys.argv[1:]
    orig = getattr(sys, 'orig_argv', None)
    return [sys.executable] + (orig[1:] if orig else sys.argv)


def restart_process(chosen=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.flush()
        except Exception:
            pass
    release_run_lock()
    env = dict(os.environ, STANCELAB_NO_BROWSER='1')
    env.pop(CHOSEN_ENV, None)
    if parse_version(chosen):
        env[CHOSEN_ENV] = chosen
    cmd = restart_command()
    if os.name == 'nt':
        subprocess.Popen(cmd, env=env)
        os._exit(0)
    os.execve(cmd[0], cmd, env)
