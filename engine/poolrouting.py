# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
import garlic


class Member:

    def __init__(self, service, allow=None):
        self.service = service
        self.allow = allow

    def ok(self):
        s = self.service
        if s is None:
            return False
        avail = getattr(s, 'available', None)
        try:
            if avail is not None and not avail():
                return False
            return self.allow is None or bool(self.allow())
        except Exception:
            return False


class _Chain:

    def __init__(self, members, default_service):
        self.members = list(members)
        self._default = default_service
        self._active = None

    def any_allowed(self):
        return any(m.ok() for m in self.members)

    @property
    def SERVICE(self):
        if self._active:
            return self._active
        for m in self.members:
            if m.ok():
                return getattr(m.service, 'SERVICE', self._default)
        return self._default

    def available(self):
        return any(m.service is not None for m in self.members)

    def reachable(self):
        for m in self.members:
            if not m.ok():
                continue
            fn = getattr(m.service, 'reachable', None)
            try:
                if fn is None or fn():
                    return True
            except Exception:
                continue
        return False


class KeyChain(_Chain):

    PASS_ON = (garlic.NotSignedIn, garlic.NetworkError, garlic.Unavailable, garlic.RateLimited, garlic.KeyDisabled)

    def __init__(self, members, default_service='the Save Garage pool'):
        super().__init__(members, default_service)

    def derive(self, client_hex, server_hex, timeout=None, on_request=None, on_status=None, wanted=None):
        last = None
        for m in self.members:
            if not m.ok():
                continue
            self._active = getattr(m.service, 'SERVICE', self._default)
            try:
                return m.service.derive(client_hex, server_hex, timeout=timeout, on_request=on_request,
                                        on_status=on_status, wanted=wanted)
            except garlic.ClockRefused:
                raise
            except self.PASS_ON as e:
                last = e
                continue
        if last is not None:
            raise last
        raise garlic.NotSignedIn()


class CryptChain(_Chain):
    NOT_FREE = ('busy', 'queued', 'down', 'off')
    PASS_ON = (garlic.NotSignedIn, garlic.NetworkError, garlic.Unavailable)

    def __init__(self, members, default_service='the Save Garage pool'):
        super().__init__(members, default_service)

    @property
    def STOPPABLE(self):
        got = [getattr(m.service, 'STOPPABLE', False) for m in self.members if m.service is not None]
        return bool(got) and all(got)

    @property
    def BUSY_TRIES(self):
        for m in self.members:
            v = getattr(m.service, 'BUSY_TRIES', None)
            if v:
                return v
        return None

    def status(self):
        seen = []
        for m in self.members:
            if not m.ok():
                continue
            fn = getattr(m.service, 'status', None)
            try:
                v = fn() if fn is not None else 'unknown'
            except Exception:
                v = 'unknown'
            if v == 'idle':
                return 'idle'
            seen.append(v if v in self.NOT_FREE + ('unknown',) else 'unknown')
        if not seen:
            return 'unknown'
        return 'unknown' if 'unknown' in seen else seen[0]

    def _member_kw(self, service, kw):
        out = dict(kw)
        if 'stop' in out and not getattr(service, 'STOPPABLE', False):
            out.pop('stop')
        if 'busy_tries' in out and getattr(service, 'BUSY_TRIES', None) is None:
            out.pop('busy_tries')
        return out

    def _run(self, op, args, kw):
        last = None
        for m in self.members:
            if not m.ok():
                continue
            self._active = getattr(m.service, 'SERVICE', self._default)
            try:
                return getattr(m.service, op)(*args, **self._member_kw(m.service, kw))
            except self.PASS_ON as e:
                last = e
                continue
        if last is not None:
            raise last
        raise garlic.NotSignedIn()

    def decrypt(self, image_path, out_dir, on_status=None, *, busy_tries=None, stop=None):
        return self._run('decrypt', (image_path, out_dir), {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._run('encrypt', (workspace_zip, account_id_hex, out_path),
                         {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})

    def resign(self, image_path, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._run('resign', (image_path, account_id_hex, out_path),
                         {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})
