"""Request helpers shared by the accounts and the games routes: errors, client IP, sessions."""

import os
import sqlite3

from fastapi import Request, Response

import db
import security
from errors import ApiError

SECURE = os.environ.get("COOKIE_SECURE", "1") != "0"
COOKIE = "__Host-session" if SECURE else "session"
SESSION_DAYS = 30


def too_many(seconds: int) -> ApiError:
    minutes = max(1, -(-seconds // 60))
    unit = "Minute" if minutes == 1 else "Minuten"
    return ApiError(429, f"Zu viele Versuche. Bitte warte {minutes} {unit}.", retryAfter=seconds)


def client_ip(request: Request) -> str:
    """Visitor IP as nginx passes it on (Cloudflare's CF-Connecting-IP); only used for limits."""
    return request.headers.get("x-client-ip") or (request.client.host if request.client else "unknown")


def start_session(response: Response, user_id: int) -> None:
    token = security.new_token()
    db.create_session(security.hash_secret(token), user_id, db.in_days(SESSION_DAYS))
    response.set_cookie(
        COOKIE, token, max_age=SESSION_DAYS * 24 * 3600, path="/", secure=SECURE, httponly=True, samesite="lax"
    )


def end_session(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/", secure=SECURE, httponly=True, samesite="lax")


def current_session(request: Request) -> sqlite3.Row | None:
    """The session of the request with its user, or None. Used sessions stay valid (sliding)."""
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    token_hash = security.hash_secret(token)
    session = db.get_session(token_hash)
    if not session:
        return None
    if session["expires_at"] <= db.now():
        db.delete_session(token_hash)
        return None
    if session["expires_at"] < db.in_days(SESSION_DAYS / 2):
        db.extend_session(token_hash, db.in_days(SESSION_DAYS))
    return session


def require_session(request: Request) -> sqlite3.Row:
    session = current_session(request)
    if not session:
        raise ApiError(401, "Bitte melde dich an.")
    return session
