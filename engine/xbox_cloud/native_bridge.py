# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

from .common import ToolError, read_json, require_gta6, target_metadata
from .errors import CodedError, broker_detail, broker_init

CREATE_NO_WINDOW = 0x08000000


MACHINES = {0xAA64: 'ARM64', 0x8664: 'AMD64', 0x014C: 'x86'}


def native_machine_info():
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.GetCurrentProcess.argtypes = []
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.IsWow64Process2.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.USHORT), ctypes.POINTER(wintypes.USHORT)]
        k.IsWow64Process2.restype = wintypes.BOOL
        proc, machine = wintypes.USHORT(), wintypes.USHORT()
        if k.IsWow64Process2(k.GetCurrentProcess(), ctypes.byref(proc), ctypes.byref(machine)) and machine.value in MACHINES:
            return MACHINES[machine.value], 'IsWow64Process2'
    except Exception:
        pass
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment', 0,
                             winreg.KEY_READ | getattr(winreg, 'KEY_WOW64_64KEY', 0))
        try:
            value = str(winreg.QueryValueEx(key, 'PROCESSOR_ARCHITECTURE')[0]).strip().upper()
        finally:
            winreg.CloseKey(key)
        if value in ('ARM64', 'AMD64', 'X86'):
            return ('x86' if value == 'X86' else value), 'registry'
    except (ImportError, OSError, ValueError, AttributeError):
        pass
    env = os.environ
    return str(env.get('PROCESSOR_ARCHITEW6432') or env.get('PROCESSOR_ARCHITECTURE') or '').upper(), 'environment'


def native_machine():
    return native_machine_info()[0]

def powershell():
    root = Path(os.environ.get('SystemRoot') or r'C:\Windows')
    tail = Path('WindowsPowerShell') / 'v1.0' / 'powershell.exe'
    exe = root / 'System32' / tail
    if sys.maxsize <= 2 ** 32 and (root / 'Sysnative' / tail).is_file():
        exe = root / 'Sysnative' / tail
    if not exe.is_file():
        raise ToolError('xbox_windows_required')
    return str(exe)


def broker_command(script, metadata, ready, pipe_name):
    if not re.fullmatch(r'XboxSaveTransfer-[0-9a-f]{32}', pipe_name):
        raise ToolError('Invalid broker pipe name')
    for p in (script, metadata, ready):
        if any(c in str(p) for c in '"\r\n\x00'):
            raise ToolError('The data folder path holds a character the Xbox broker cannot use')
    return [powershell(), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(script),
            '-Metadata', str(metadata), '-Output', str(ready), '-PipeName', pipe_name]


STARTUP_SECONDS = 90
STALE_SESSION_SECONDS = 3600
SESSION_RE = re.compile(r'[0-9a-f]{32}')
RETRY_START = ('xbox_broker_failed', 'xbox_profile_check_failed', 'xbox_network')
RETRY_PAUSE = 3


def clear_stale_sessions(root, now=None):
    now = time.time() if now is None else now
    try:
        entries = list(Path(root).iterdir())
    except OSError:
        return 0
    removed = 0
    for p in entries:
        try:
            if not SESSION_RE.fullmatch(p.name) or p.is_symlink() or not p.is_dir():
                continue
            if now - p.stat().st_mtime < STALE_SESSION_SECONDS:
                continue
        except OSError:
            continue
        shutil.rmtree(p, ignore_errors=True)
        removed += 1
    return removed


def start(target=None, *, data_dir, scripts_dir, log=None):
    try:
        return NativeBroker(target, data_dir=data_dir, scripts_dir=scripts_dir)
    except CodedError as e:
        if e.code not in RETRY_START:
            raise
        if log:
            log('Xbox app sign-in failed (%s: %s); trying once more' % (e.code, e.detail))
    time.sleep(RETRY_PAUSE)
    return NativeBroker(target, data_dir=data_dir, scripts_dir=scripts_dir)


IMAGE_FILE_MACHINE_ARM64 = 0xAA64
PROC_THREAD_ATTRIBUTE_MACHINE_TYPE = 0x00020019
EXTENDED_STARTUPINFO_PRESENT = 0x00080000
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x102


class LauncherStarted(Exception):
    pass


def run_as_arm64(command, timeout):
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)

    class STARTUPINFOW(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR), ('lpDesktop', wintypes.LPWSTR),
                    ('lpTitle', wintypes.LPWSTR), ('dwX', wintypes.DWORD), ('dwY', wintypes.DWORD),
                    ('dwXSize', wintypes.DWORD), ('dwYSize', wintypes.DWORD), ('dwXCountChars', wintypes.DWORD),
                    ('dwYCountChars', wintypes.DWORD), ('dwFillAttribute', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                    ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD), ('lpReserved2', ctypes.c_void_p),
                    ('hStdInput', ctypes.c_void_p), ('hStdOutput', ctypes.c_void_p), ('hStdError', ctypes.c_void_p)]

    class STARTUPINFOEXW(ctypes.Structure):
        _fields_ = [('StartupInfo', STARTUPINFOW), ('lpAttributeList', ctypes.c_void_p)]

    class PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [('hProcess', ctypes.c_void_p), ('hThread', ctypes.c_void_p),
                    ('dwProcessId', wintypes.DWORD), ('dwThreadId', wintypes.DWORD)]

    k.InitializeProcThreadAttributeList.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.c_size_t)]
    k.InitializeProcThreadAttributeList.restype = wintypes.BOOL
    k.UpdateProcThreadAttribute.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p,
                                            ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p]
    k.UpdateProcThreadAttribute.restype = wintypes.BOOL
    k.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]
    k.DeleteProcThreadAttributeList.restype = None
    k.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                 wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p]
    k.CreateProcessW.restype = wintypes.BOOL
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    k.GetExitCodeProcess.restype = wintypes.BOOL
    k.TerminateProcess.argtypes = [ctypes.c_void_p, wintypes.UINT]
    k.TerminateProcess.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.CloseHandle.restype = wintypes.BOOL

    size = ctypes.c_size_t(0)
    k.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))
    if not size.value:
        raise ctypes.WinError(ctypes.get_last_error())
    storage = ctypes.create_string_buffer(size.value)
    attributes = ctypes.cast(storage, ctypes.c_void_p)
    if not k.InitializeProcThreadAttributeList(attributes, 1, 0, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    info = PROCESS_INFORMATION()
    try:
        machine = wintypes.WORD(IMAGE_FILE_MACHINE_ARM64)
        if not k.UpdateProcThreadAttribute(attributes, 0, PROC_THREAD_ATTRIBUTE_MACHINE_TYPE, ctypes.byref(machine),
                                           ctypes.sizeof(machine), None, None):
            raise ctypes.WinError(ctypes.get_last_error())
        startup = STARTUPINFOEXW()
        startup.StartupInfo.cb = ctypes.sizeof(startup)
        startup.lpAttributeList = attributes
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(c) for c in command]))
        if not k.CreateProcessW(str(command[0]), line, None, None, False, CREATE_NO_WINDOW | EXTENDED_STARTUPINFO_PRESENT,
                                None, None, ctypes.byref(startup), ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            waited = k.WaitForSingleObject(info.hProcess, int(timeout * 1000))
            if waited != WAIT_OBJECT_0:
                k.TerminateProcess(info.hProcess, 1)
                if waited == WAIT_TIMEOUT:
                    raise subprocess.TimeoutExpired(command, timeout)
                raise LauncherStarted('wait failed (%d)' % ctypes.get_last_error())
            code = wintypes.DWORD(1)
            if not k.GetExitCodeProcess(info.hProcess, ctypes.byref(code)):
                code.value = 1
            return subprocess.CompletedProcess(command, code.value)
        finally:
            k.CloseHandle(info.hProcess)
            k.CloseHandle(info.hThread)
    finally:
        k.DeleteProcThreadAttributeList(attributes)


def run_launcher(command, timeout, notes=None):
    notes = [] if notes is None else notes
    machine, how = native_machine_info()
    notes.append('PC %s via %s' % (machine or 'unknown', how))
    if machine == 'ARM64':
        try:
            result = run_as_arm64(command, timeout)
            notes.append('launcher started as ARM64')
            return result
        except subprocess.TimeoutExpired:
            notes.append('ARM64 launcher timed out')
            raise
        except LauncherStarted:
            raise
        except Exception as e:
            notes.append('ARM64 start refused (%s), plain start' % re.sub(r'[^A-Za-z0-9 .:_()-]', '', str(e))[:80])
    else:
        notes.append('plain start')
    return subprocess.run(command, capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)


ARM_SUSPECT = ('xbox_app_missing', 'xbox_gaming_services', 'xbox_broker_failed', 'xbox_broker_timeout')


class NativeBroker:
    def __init__(self, target=None, *, data_dir, scripts_dir):
        from .common import write_json
        if target:
            self.target = require_gta6(target_metadata(target))
            if not self.target['xuid']:
                raise ToolError('Native broker requires a confirmed account XUID')
        else:
            self.target = {'xuid': '', 'scid': '00000000-0000-0000-0000-000000000000', 'pfn': ''}
        script = Path(scripts_dir) / 'launch_xbox_app_broker.ps1'
        if os.name != 'nt' or not script.is_file():
            raise ToolError('xbox_windows_required')
        self.stream = None
        self.state = {}
        self.launch_notes = []
        clear_stale_sessions(Path(data_dir) / 'broker')
        self.job = Path(data_dir) / 'broker' / uuid.uuid4().hex
        self.job.mkdir(parents=True)
        try:
            metadata, ready = self.job / 'target.json', self.job / 'state.json'
            write_json(metadata, self.target)
            self.pipe_name = 'XboxSaveTransfer-' + uuid.uuid4().hex
            command = broker_command(script, metadata, ready, self.pipe_name)
            try:
                launched = run_launcher(command, 30, self.launch_notes)
            except subprocess.TimeoutExpired:
                raise CodedError('xbox_broker_timeout', 'The Xbox app broker launcher did not finish in 30 s') from None
            except LauncherStarted as e:
                raise CodedError('xbox_broker_failed', 'The ARM64 Xbox app broker launcher started, then ' + str(e)) from None
            if launched.returncode:
                raise CodedError('xbox_app_missing', 'Could not start the native Xbox package-context broker (exit '
                                 + str(launched.returncode) + ')')
            self._connect(ready)
        except CodedError as e:
            self.close()
            machine = native_machine()
            if self.launch_notes:
                e.detail = (e.detail + ' / ' + '; '.join(self.launch_notes))[:1500]
            if machine == 'ARM64' and e.code in ARM_SUSPECT:
                raise CodedError('xbox_windows_arm', e.detail + ' (' + e.code + ', Windows on ARM)') from None
            raise
        except BaseException:
            self.close()
            raise

    def _connect(self, ready):
        deadline = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < deadline:
            try:
                state = read_json(ready)
            except (FileNotFoundError, PermissionError, ValueError):
                time.sleep(0.1)
                continue
            if state.get('errorType'):
                raise CodedError(broker_init(state), broker_detail(state))
            if state.get('ready'):
                raw = open('\\\\.\\pipe\\' + self.pipe_name, 'r+b', buffering=0)
                self.stream = io.BufferedRWPair(raw, raw, 65536)
                if ((self.target['xuid'] and state.get('xuid') != self.target['xuid']) or not state.get('server_profile_verified')
                        or not re.fullmatch(r'\d{1,20}', str(state.get('xuid', '')))):
                    raise CodedError('xbox_account_changed', 'Native broker account/profile mismatch')
                self.target['xuid'] = state['xuid']
                self.state = state
                return
            time.sleep(0.1)
        raise CodedError('xbox_broker_timeout', 'Native broker startup timed out; no app login state inferred')

    def exchange(self, payload):
        if self.stream is None:
            raise ToolError('Native broker connection is closed')
        raw = json.dumps(payload, ensure_ascii=True, separators=(',', ':')).encode() + b'\n'
        self.stream.write(raw)
        self.stream.flush()
        line = self.stream.readline()
        if not line:
            raise ToolError('Native broker disconnected; inspect the upload journal before retrying')
        result = json.loads(line)
        if result.get('native_error'):
            raise ToolError('Native request failed: ' + str(result.get('hresult')) + ' / ' +
                            str(result.get('stage')) + ' / ' + str(result.get('native_error')) + ' / ' +
                            str(result.get('diagnostic', '')))
        return result

    def close(self):
        if self.stream:
            try:
                self.exchange({'command': 'close'})
            except (OSError, ValueError, ToolError):
                pass
            try:
                self.stream.close()
            except OSError:
                pass
            self.stream = None
        if getattr(self, 'job', None) is not None:
            shutil.rmtree(self.job, ignore_errors=True)


class NativeIdentity:
    strategy = 'native'
    signer = None
    native_signing = True
    sandbox = 'RETAIL'
    relying_party = 'http://xboxlive.com'
    device_present = None

    def __init__(self, broker):
        self.broker = broker
        self.xuid = broker.target['xuid']
        self.token = self

    def validate(self):
        if self.broker.stream is None or not self.broker.state.get('server_profile_verified'):
            raise ToolError('Native broker session is not authenticated')

    def authorization_header(self):
        return 'NativeBroker-PerRequest-Credentials'

    def summary(self):
        self.validate()
        return {'xuid': self.xuid, 'gamertag': self.broker.state.get('gamertag'), 'strategy': 'native',
                'server_profile_verified': True, 'signature': True, 'sandbox': self.sandbox,
                'device_present': None, 'credential_source': 'current Windows Xbox app native broker'}
