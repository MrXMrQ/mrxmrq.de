"""Passwords, recovery codes and session tokens.

Nothing in the database can be used to log in: passwords are hashed with Argon2id (the first
choice of OWASP), recovery codes and session tokens with an HMAC. All of them are mixed with a
secret pepper (ACCOUNTS_PEPPER) that lives outside the database, so a leaked database file alone
is not enough to test password guesses.
"""

import hashlib
import hmac
import os
import secrets
import threading
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

PASSWORD_MIN = 10
PASSWORD_MAX = 128

try:
    _pepper = bytes.fromhex(os.environ.get("ACCOUNTS_PEPPER", ""))
except ValueError:
    _pepper = b""
if len(_pepper) < 32:
    raise SystemExit("ACCOUNTS_PEPPER fehlt oder ist zu kurz (mindestens 64 Hex-Zeichen, z. B. `openssl rand -hex 32`).")

# Argon2id with the RFC 9106 low-memory profile: 64 MiB, 3 passes, 4 lanes
_hasher = PasswordHasher()
# at most two hashes at the same time, each needs 64 MiB
_slots = threading.BoundedSemaphore(2)


def pepper() -> bytes:
    """The secret itself, for keys derived from it (daily puzzles in daily.py)."""
    return _pepper


def _peppered(password: str) -> str:
    return hmac.new(_pepper, unicodedata.normalize("NFC", password).encode(), hashlib.sha256).hexdigest()


def hash_password(password: str) -> str:
    with _slots:
        return _hasher.hash(_peppered(password))


def verify_password(password: str, stored: str) -> bool:
    with _slots:
        try:
            return _hasher.verify(stored, _peppered(password))
        except (VerificationError, InvalidHashError):
            return False


def needs_rehash(stored: str) -> bool:
    """True when the hash was made with weaker settings than today's."""
    return _hasher.check_needs_rehash(stored)


_dummy: str | None = None


def verify_dummy(password: str) -> bool:
    """Checks against a throwaway hash, so failed logins take as long for unknown names."""
    global _dummy
    if _dummy is None:
        _dummy = hash_password(secrets.token_hex(16))
    verify_password(password, _dummy)
    return False


def hash_secret(secret: str) -> str:
    """Keyed hash for high-entropy secrets (session tokens, recovery codes)."""
    return hmac.new(_pepper, secret.encode(), hashlib.sha256).hexdigest()


def same_secret(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def new_token() -> str:
    return secrets.token_urlsafe(32)


# Recovery code: 20 characters of Crockford base32 (100 bits, no I, L, O, U), in groups of 4
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_recovery_code() -> str:
    chars = "".join(_ALPHABET[b & 31] for b in secrets.token_bytes(20))
    return "-".join(chars[i : i + 4] for i in range(0, 20, 4))


def normalise_recovery_code(code: str) -> str:
    """Uppercase without separators; look-alikes typed by mistake count as what they look like."""
    plain = "".join(c for c in str(code).upper() if c.isascii() and c.isalnum())
    return plain.replace("O", "0").replace("I", "1").replace("L", "1")


# The most common passwords that still meet the length rule
_COMMON = {
    "1234567890", "12345678910", "0123456789", "1111111111", "0000000000", "qwertzuiop", "qwertyuiop",
    "asdfghjkl1", "password12", "password123", "passwort12", "passwort123", "hallo12345", "hallo123456",
    "iloveyou12", "minecraft1", "minecraft12", "minecraft123", "minecraft1234", "starwars12", "football12",
    "abcdefghij", "abc1234567", "qwerty1234", "qwertz1234", "letmein123", "welcome123", "willkommen",
    "willkommen1", "geheim1234", "sommer2026", "winter2026", "fussball12", "dragon1234", "monkey1234",
    "1q2w3e4r5t", "q1w2e3r4t5", "zaq12wsxcde", "passwortpasswort", "passwordpassword",
}


def password_problem(password: str, name: str = "") -> str | None:
    """German error message when a password is not acceptable, otherwise None."""
    if len(password) < PASSWORD_MIN:
        return f"Das Passwort braucht mindestens {PASSWORD_MIN} Zeichen."
    if len(password) > PASSWORD_MAX:
        return f"Das Passwort darf höchstens {PASSWORD_MAX} Zeichen haben."
    lower = password.lower()
    if lower in _COMMON or len(set(password)) == 1:
        return "Dieses Passwort ist zu leicht zu erraten."
    if name and name.lower() in lower:
        return "Das Passwort darf den Benutzernamen nicht enthalten."
    return None
