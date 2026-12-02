from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from fastapi import Depends, HTTPException, Request, status

from .config import DB_PATH
from .database import record_audit_event, sqlite_cursor


SESSION_TTL_HOURS = 24
ROLE_LABELS = {
    "admin": "Admin",
    "analyst": "Analyst",
    "vp_finance": "VP Finance / Manager",
}

DEFAULT_DEMO_USERS = [
    ("admin@revintel.local", "Alex Morgan", "AdminDemo123!", "admin"),
    ("analyst@revintel.local", "Jordan Lee", "AnalystDemo123!", "analyst"),
    ("vpfinance@revintel.local", "Taylor Chen", "FinanceDemo123!", "vp_finance"),
]


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def serialize_user(row: sqlite3.Row | dict) -> dict:
    d = dict(row)
    return {
        "user_id": d["user_id"],
        "email": d["email"],
        "full_name": d["full_name"],
        "role": d["role"],
        "role_label": ROLE_LABELS.get(d["role"], d["role"]),
        "is_active": bool(d["is_active"]),
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }


def format_actor(user: dict) -> str:
    return f"{user['full_name']} ({user['role_label']})"


def ensure_default_users_seeded(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if count > 0:
        return

    now = datetime.now(timezone.utc).isoformat()
    for email, full_name, password, role in DEFAULT_DEMO_USERS:
        conn.execute(
            """
            INSERT INTO users (user_id, email, full_name, password_hash, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (f"usr_{uuid.uuid4().hex[:10]}", email, full_name, hash_password(password), role, now, now),
        )
    record_audit_event(
        conn,
        event_type="auth_seeded",
        summary="Seeded initial demo accounts (Admin, Analyst, VP Finance)",
        details={"emails": [u[0] for u in DEFAULT_DEMO_USERS]},
        actor="system_seed",
    )


def create_user_session(conn: sqlite3.Connection, user_id: str) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw_token)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    conn.execute(
        """
        INSERT INTO user_sessions (session_id, user_id, token_hash, created_at, expires_at, revoked)
        VALUES (?, ?, ?, ?, ?, 0)
        """,
        (f"ses_{uuid.uuid4().hex[:12]}", user_id, token_hash, now.isoformat(), expires.isoformat()),
    )
    return raw_token, expires.isoformat()


def _extract_bearer_token(request: Request) -> str:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth_header[7:].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is empty.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


def get_current_user(request: Request) -> dict:
    from . import config as app_config

    raw_token = _extract_bearer_token(request)
    token_hash = hash_session_token(raw_token)
    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite_cursor(app_config.DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT u.*, s.session_id, s.expires_at, s.revoked
            FROM user_sessions s
            JOIN users u ON u.user_id = s.user_id
            WHERE s.token_hash = ?
            LIMIT 1
            """,
            (token_hash,),
        ).fetchone()

    if row is None or row["revoked"] or row["expires_at"] <= now_iso:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been deactivated by an administrator.",
        )

    user = serialize_user(row)
    user["session_id"] = row["session_id"]
    user["token_hash"] = token_hash
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            allowed_labels = ", ".join(ROLE_LABELS.get(r, r) for r in allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied for role '{current_user['role_label']}'. Required role: {allowed_labels}.",
            )
        return current_user

    return _dependency
