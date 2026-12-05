"""Signed login tokens and a failed-login limiter. Standard library only."""
import base64, hashlib, hmac, time


def _sign(secret, payload):
    return base64.urlsafe_b64encode(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()).decode()


def make_token(secret, hours=12, now=None):
    expiry = str(int((time.time() if now is None else now) + hours * 3600))
    return f"{expiry}.{_sign(secret, expiry)}"


def check_token(secret, token, now=None):
    expiry, _, signature = (token or "").partition(".")
    if not secret or not expiry.isdigit() or not hmac.compare_digest(signature.encode(), _sign(secret, expiry).encode()):
        return False
    return int(expiry) > (time.time() if now is None else now)


def same(a, b):
    return bool(b) and hmac.compare_digest((a or "").encode(), b.encode())


class Limiter:
    def __init__(self, limit=5, window=300):
        self.limit, self.window, self.fails = limit, window, {}

    def blocked(self, who, now=None):
        now = time.time() if now is None else now
        self.fails[who] = [t for t in self.fails.get(who, []) if now - t < self.window]
        return len(self.fails[who]) >= self.limit

    def fail(self, who, now=None):
        self.fails.setdefault(who, []).append(time.time() if now is None else now)
