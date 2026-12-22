"""Demo staff login. Sessions live on the server; the browser only holds an opaque random cookie.

The role is NEVER taken from the request: every endpoint calls current_user(), which maps the
session cookie -> account -> roles from data/users.json. Accounts and passwords are DUMMY.
Production would replace this module with CAVT single sign-on (SSO) and keep the same interface.
"""
import hashlib, hmac, secrets, time

COOKIE = "cavt_session"
TTL = 8 * 3600
ITER = 120_000


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITER).hex()}"


def check_password(password: str, stored: str) -> bool:
    salt_hex, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)), stored)


class Sessions:
    def __init__(self):
        self._s = {}

    def create(self, account: str) -> str:
        tok = secrets.token_urlsafe(32)
        self._s[tok] = (account, time.time() + TTL)
        return tok

    def account(self, tok: str | None):
        v = self._s.get(tok or "")
        if not v: return None
        if v[1] < time.time():
            self._s.pop(tok, None); return None
        return v[0]

    def end(self, tok: str | None):
        self._s.pop(tok or "", None)


_DUMMY = hash_password("not-a-real-password")


def authenticate(users: dict, staff_id: str, password: str):
    """Returns the account key or None. Same work and same answer for 'no such ID' and 'wrong password'."""
    acct = next((k for k, v in users.items() if v.get("staff_id", "").lower() == staff_id.strip().lower()), None)
    ok = check_password(password, users[acct]["password_hash"] if acct else _DUMMY)
    return acct if acct and ok else None
