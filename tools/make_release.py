"""Build the release zips in dist/:

  DB-Stance-Lab-V<ver>-Windows.zip     the app: Start DB Stance Lab.bat, README.txt, app/ (engine, ui, vendor, the official
                                       embeddable Python 3.12 with the libraries it needs)
  DB-Stance-Lab-V<ver>-DevTools.zip    devtools/: model compression, pack check and rebuild, OBJ rims, a test copy
                                       (unzip into the same folder as the app)
  models.zip is shipped on its own.

usage: make_release.py [--version X.Y.Z] [embeddable-python.zip]   (default tools/cache/python-3.12.10-embed-amd64.zip)

Without --version it asks for the version (Enter keeps the current one). A new version is written into the source
first: engine/app.py VERSION, the terminal title in ui/index.html and the version badge and zip names in README.md.
ENGINE_VERSION is not touched.
"""
import os, re, shutil, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_PY = ROOT / 'engine' / 'app.py'
VER_RE = re.compile(r"^VERSION = '([^']+)'", re.M)
VERSION = VER_RE.search(APP_PY.read_text('utf-8')).group(1)
NAME = 'DB-Stance-Lab-V%s' % VERSION
PYZIP = ROOT / 'tools' / 'cache' / 'python-3.12.10-embed-amd64.zip'
SITE = ROOT / '.venv' / 'Lib' / 'site-packages'
PKGS = ('cryptography', 'cffi', 'pycparser', 'psutil', '_cffi_backend')
SKIP = {'__pycache__', 'node_modules', '.git'}

START = r'''@echo off
title DB Stance Lab
cd /d "%~dp0"
if not exist "%~dp0app\python\python.exe" (
  echo Stance Lab's app folder is not here. This happens when it is started from inside the zip.
  echo.
  echo 1. Close this window.
  echo 2. Right-click the zip you downloaded and choose Extract All.
  echo 3. Open the extracted folder and start DB Stance Lab from there.
  echo.
  pause
  exit /b 1
)
set "STANCELAB_DATA=%~dp0Saves"
set "STANCELAB_MODELS=%~dp0models.zip"
if not exist "%~dp0models.zip" echo First start: Stance Lab downloads the car models by itself, about 1 GB, once.
echo Starting DB Stance Lab. Keep this window open while you use it; close it to quit.
"%~dp0app\python\python.exe" "%~dp0app\engine\main.py" --open
if errorlevel 1 pause
'''

README = '''DB Stance Lab V{v}
====================

1. Extract the whole zip first (right-click it, Extract All). Do not start the app from inside the zip.
2. Double-click "Start DB Stance Lab.bat". The app opens in your browser at http://127.0.0.1:7300.
   Keep the black window open while you use it; close it to quit.
3. The first time, the app downloads the car models by itself (about 1 GB, once) and puts them in this folder as
   models.zip. You can pause it, and it goes on where it stopped.

Updating from an older version: extract the new version to a new folder and copy your old Saves folder into it.
Leave the old models.zip behind: this version needs the new one.

Your files (sign-in, paired PS5, downloaded saves, opened files, calibration photos) are kept in the Saves folder,
made on the first start. Copy that folder to keep them.

Nothing to install: Python is included (app\\python, the official build signed by the Python Software Foundation).
Windows may ask to allow DB Stance Lab on your network: the PS5 pairing and download need it.

Problems: use "Report a problem" in the app's top bar.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
DB Stance Lab is a modified version, not the official Save Garage, and is not made, checked or supported by NotHGM.
GNU GPL v3 with the additional terms in app\\NOTICE (see app\\LICENSE).
'''


def add_tree(z, src, arc):
    for r, ds, fs in os.walk(src):
        ds[:] = [d for d in ds if d not in SKIP]
        for f in fs:
            p = Path(r) / f
            z.write(p, arc + '/' + p.relative_to(src).as_posix())


def app_zip(out):
    if not PYZIP.is_file():
        raise SystemExit('The embeddable Python zip is missing: %s' % PYZIP)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        base = NAME
        z.writestr(base + '/Start DB Stance Lab.bat', START.replace('\n', '\r\n'))
        z.writestr(base + '/README.txt', README.format(v=VERSION).replace('\n', '\r\n'))
        for d in ('engine', 'ui', 'vendor'):
            add_tree(z, ROOT / d, base + '/app/' + d)
        for f in ('LICENSE', 'NOTICE', 'ENGINE-CREDITS.md', 'ABOUT.md', 'project.json', 'announcements.json', 'requirements.txt'):
            if (ROOT / f).is_file():
                z.write(ROOT / f, base + '/app/' + f)
        py = zipfile.ZipFile(PYZIP)
        for i in py.infolist():
            data = py.read(i)
            if i.filename.endswith('._pth'):
                data = b'python312.zip\r\n.\r\nLib\\site-packages\r\n'
            z.writestr(base + '/app/python/' + i.filename, data)
        for p in SITE.iterdir():
            if p.name.split('-')[0].split('.')[0] in PKGS:
                if p.is_dir():
                    add_tree(z, p, base + '/app/python/Lib/site-packages/' + p.name)
                else:
                    z.write(p, base + '/app/python/Lib/site-packages/' + p.name)


def dev_zip(out):
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        base = NAME + '/devtools'
        for p in (ROOT / 'devtools').iterdir():
            if '(repo only)' not in p.name and not p.name.startswith('Rebuild'):     # the app no longer takes a pack made from mm-hq.zip alone
                z.write(p, base + '/' + p.name)
        for f in ('slimpack.py', 'obj2rim.py', 'rimzones.py', 'rimzones.mjs'):
            z.write(ROOT / 'tools' / f, base + '/tools/' + f)
        z.write(ROOT / 'ui/vendor/meshoptimizer/meshopt_decoder_reference.js', base + '/tools/meshopt_decoder_reference.js')
        add_tree(z, ROOT / 'tools' / 'node_modules' / 'gltfpack', base + '/tools/node_modules/gltfpack')
        z.writestr(base + '/README.txt', DEV_README.replace('\n', '\r\n'))


DEV_README = '''DB Stance Lab Dev Tools
=======================

Unzip into the same folder as the app (next to "Start DB Stance Lab.bat"). The devtools folder also adds Developer
mode (Calibrate) and Experimental hashes to the app's Settings. The model tools need Node.js
(the LTS version from https://nodejs.org); everything else uses the app's own Python.

  Compress models (drop .glb files on me)            compress models in place (originals kept in an originals folder):
                                                     for your own models in Saves\\mm-hq-extra
  Add models to the pack (drop files or folders on me)  new or changed models, lists and pictures into models.zip,
                                                     compressed and listed (a backup models.zip.backup is made first)
  Check the model pack                               every model reads and every texture it names is there
  Convert OBJ rims (drop .obj files on me)           rim exports into rim models in Saves\\mm-hq-extra
  Start a test copy (port 7301)                      a second copy of the app with its own Saves-test folder

Models keep exact positions and UVs, the game's paint-zone colours, every part and material; normals are kept at
12 bits. The 3D view shows them the same as the originals.
'''


def _edit(path, old, new, count_min=1):
    t = path.read_text('utf-8')
    n = t.count(old)
    if n < count_min:
        raise SystemExit('%s: "%s" not found, nothing changed there' % (path.relative_to(ROOT), old))
    path.write_bytes(t.replace(old, new).encode('utf-8'))
    return n


def set_version(new):
    """Write the new version into the source. Checks every file first, so a miss changes nothing."""
    old = VERSION
    app = APP_PY.read_text('utf-8')
    html = (ROOT / 'ui' / 'index.html').read_text('utf-8')
    if 'DB TERMINAL V%s' % old not in html:
        raise SystemExit('ui/index.html: "DB TERMINAL V%s" not found, nothing changed' % old)
    APP_PY.write_bytes(VER_RE.sub("VERSION = '%s'" % new, app, count=1).encode('utf-8'))
    _edit(ROOT / 'ui' / 'index.html', 'DB TERMINAL V%s' % old, 'DB TERMINAL V%s' % new)
    n = sum(_edit(ROOT / 'README.md', a % old, a % new, 0) for a in ('`V%s`', 'DB-Stance-Lab-V%s-'))      # not "Coming from V1.0.3"
    print('Version %s -> %s (engine/app.py, ui/index.html, README.md x%d)' % (old, new, n))


def check_link():
    """Does the link in project.json have the pack this version needs? Reads only the end of the file."""
    sys.path.insert(0, str(ROOT / 'engine'))
    import modelpack, project
    url = project.info(ROOT, VERSION)['modelsUrl']
    try:
        src = modelpack.source(url, 'DB-Stance-Lab')
        src.look()
        modelpack._peek(src)
        print('Model link: has the new pack (%.0f MB)' % (src.size / 1e6))
    except Exception as e:
        why = {'models_old_pack': 'it still has the OLD model pack', 'models_link_gone': 'the file is not there'}.get(str(e), str(e))
        print('\n*** DO NOT PUBLISH YET: nobody could use this release. The model link in project.json: %s.\n'
              '*** Upload dist\\models.zip, put its link in project.json as models_url, and build again.\n' % why)


def ask_version(given):
    v = given
    if v is None:
        if not sys.stdin.isatty():
            return VERSION
        v = input('Version to build (now %s, Enter keeps it): ' % VERSION).strip()
    v = v.lstrip('vV') or VERSION
    if not re.fullmatch(r'\d+\.\d+\.\d+', v):
        raise SystemExit('Use a version like 1.1.0, not "%s"' % v)
    return v


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--version')
    ap.add_argument('pyzip', nargs='?')
    a = ap.parse_args()
    if a.pyzip:
        PYZIP = Path(a.pyzip)
    v = ask_version(a.version)
    if v != VERSION:
        set_version(v)
        VERSION, NAME = v, 'DB-Stance-Lab-V%s' % v
    print('Building V%s' % VERSION)
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    a, d = dist / (NAME + '-Windows.zip'), dist / (NAME + '-DevTools.zip')
    app_zip(a)
    dev_zip(d)
    for p in (a, d):
        print('%s  %.1f MB' % (p, p.stat().st_size / 1e6))
    if (dist / 'models.zip').is_file():
        print('%s  %.0f MB (ship it on its own)' % (dist / 'models.zip', (dist / 'models.zip').stat().st_size / 1e6))
    else:
        print('dist/models.zip is not there: "Update the model pack" in devtools makes it')
    check_link()
