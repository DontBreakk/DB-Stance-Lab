"""Build the release zips in dist/:

  DB-Stance-Lab-V<ver>-Windows.zip     the app: Start DB Stance Lab.bat, README.txt, app/ (engine, ui, vendor, the official
                                       embeddable Python 3.12 with the libraries it needs)
  DB-Stance-Lab-V<ver>-DevTools.zip    devtools/: model compression, pack check and rebuild, OBJ rims, a test copy
                                       (unzip into the same folder as the app)
  models.zip is shipped on its own.

usage: make_release.py [embeddable-python.zip]   (default tools/cache/python-3.12.10-embed-amd64.zip)
"""
import os, re, shutil, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r"^VERSION = '([^']+)'", (ROOT / 'engine' / 'app.py').read_text('utf-8'), re.M).group(1)
NAME = 'DB-Stance-Lab-V%s' % VERSION
PYZIP = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'tools' / 'cache' / 'python-3.12.10-embed-amd64.zip'
SITE = ROOT / '.venv' / 'Lib' / 'site-packages'
PKGS = ('cryptography', 'cffi', 'pycparser', 'psutil', '_cffi_backend')
SKIP = {'__pycache__', 'node_modules', '.git'}

START = r'''@echo off
title DB Stance Lab
cd /d "%~dp0"
set "STANCELAB_DATA=%~dp0Saves"
if exist "%~dp0models.zip" set "STANCELAB_MODELS=%~dp0models.zip"
if not exist "%~dp0models.zip" echo models.zip is not here yet: the app asks for it on its first screen.
echo Starting DB Stance Lab. Keep this window open while you use it; close it to quit.
"%~dp0app\python\python.exe" "%~dp0app\engine\main.py" --open
if errorlevel 1 pause
'''

README = '''DB Stance Lab V{v}
====================

1. Double-click "Start DB Stance Lab.bat". The app opens in your browser at http://127.0.0.1:7300.
   Keep the black window open while you use it; close it to quit.
2. The first time, the app asks for the car models (models.zip, about 0.7 GB, required). Choose Download,
   or put a copy in this folder and choose Check again.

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
            if p.name != 'Build the release (repo only).bat':
                z.write(p, base + '/' + p.name)
        for f in ('slimpack.py', 'obj2rim.py'):
            z.write(ROOT / 'tools' / f, base + '/tools/' + f)
        add_tree(z, ROOT / 'tools' / 'node_modules' / 'gltfpack', base + '/tools/node_modules/gltfpack')
        z.writestr(base + '/README.txt', DEV_README.replace('\n', '\r\n'))


DEV_README = '''DB Stance Lab Dev Tools
=======================

Unzip into the same folder as the app (next to "Start DB Stance Lab.bat"). The devtools folder also shows the app's
Settings button (Developer mode, Calibrate). The model tools need Node.js
(the LTS version from https://nodejs.org); everything else uses the app's own Python.

  Compress models (drop .glb files on me)            compress models in place (originals kept in an originals folder):
                                                     for your own models in Saves\\mm-hq-extra
  Add models to the pack (drop files or folders on me)  new or changed models, lists and pictures into models.zip,
                                                     compressed and listed (a backup models.zip.backup is made first)
  Check the model pack                               every model reads and every texture it names is there
  Rebuild the pack from mm-hq.zip                    the whole slim pack again from the full mm-hq.zip
  Convert OBJ rims (drop .obj files on me)           rim exports into rim models in Saves\\mm-hq-extra
  Start a test copy (port 7301)                      a second copy of the app with its own Saves-test folder

Models keep exact positions and UVs, the game's paint-zone colours, every part and material; normals are kept at
12 bits. The 3D view shows them the same as the originals.
'''


if __name__ == '__main__':
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    a, d = dist / (NAME + '-Windows.zip'), dist / (NAME + '-DevTools.zip')
    app_zip(a)
    dev_zip(d)
    for p in (a, d):
        print('%s  %.1f MB' % (p, p.stat().st_size / 1e6))
    if (ROOT / 'models.zip').is_file():
        print('models.zip  %.0f MB (ship it on its own)' % ((ROOT / 'models.zip').stat().st_size / 1e6))
