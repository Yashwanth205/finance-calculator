from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from .. import config
from ..auth import (
    ROLE_LABELS,
    create_user_session,
    format_actor,
    get_current_user,
    hash_password,
    require_roles,
    serialize_user,
    verify_password,
)
from ..database import record_audit_event, sqlite_cursor
from ..models import (
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    UserLoginRequest,
    UserRegisterRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest):
    now = datetime.now(timezone.utc).isoformat()
    user_id = f"usr_{uuid.uuid4().hex[:10]}"

    with sqlite_cursor(config.DB_PATH) as conn:
        existing = conn.execute(
            "SELECT user_id FROM users WHERE email = ?", (payload.email,)
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        # Public self-registration always assigns 'analyst' role; Admins promote/change roles separately.
        conn.execute(
            """
            INSERT INTO users (user_id, email, full_name, password_hash, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'analyst', 1, ?, ?)
            """,
            (user_id, payload.email, payload.full_name, hash_password(payload.password), now, now),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        user = serialize_user(row)
        token, expires_at = create_user_session(conn, user_id)

        record_audit_event(
            conn,
            event_type="user_registered",
            summary=f"Registered new user '{user['full_name']}' ({user['email']}) as Analyst",
            details={"user_id": user_id, "email": payload.email, "role": "analyst"},
            actor=format_actor(user),
        )

    return {"access_token": token, "token_type": "bearer", "expires_at": expires_at, "user": user}


@router.post("/login")
def login(payload: UserLoginRequest):
    with sqlite_cursor(config.DB_PATH) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (payload.email,)
        ).fetchone()
        if row is None or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not row["is_active"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated. Contact an administrator.",
            )

        user = serialize_user(row)
        token, expires_at = create_user_session(conn, user["user_id"])
        record_audit_event(
            conn,
            event_type="user_login",
            summary=f"Signed in {user['full_name']} ({user['email']})",
            details={"user_id": user["user_id"], "role": user["role"]},
            actor=format_actor(user),
        )

    return {"access_token": token, "token_type": "bearer", "expires_at": expires_at, "user": user}


@router.post("/logout")
def logout(current_user: dict = Depends(get_current_user)):
    with sqlite_cursor(config.DB_PATH) as conn:
        conn.execute(
            "UPDATE user_sessions SET revoked = 1 WHERE session_id = ?",
            (current_user["session_id"],),
        )
        record_audit_event(
            conn,
            event_type="user_logout",
            summary=f"Signed out {current_user['full_name']} ({current_user['email']})",
            details={"user_id": current_user["user_id"]},
            actor=format_actor(current_user),
        )
    return {"status": "logged_out"}


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {
        "user": {
            k: current_user[k]
            for k in ("user_id", "email", "full_name", "role", "role_label", "is_active", "created_at", "updated_at")
        }
    }


@router.get("/users")
def list_users(current_user: dict = Depends(require_roles("admin"))):
    with sqlite_cursor(config.DB_PATH) as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY created_at ASC").fetchall()
    return {"users": [serialize_user(r) for r in rows]}


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: AdminUserRoleUpdate,
    current_user: dict = Depends(require_roles("admin")),
):
    now = datetime.now(timezone.utc).isoformat()
    with sqlite_cursor(config.DB_PATH) as conn:
        target = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if target is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if target["user_id"] == current_user["user_id"] and payload.role != "admin":
            raise HTTPException(
                status_code=400,
                detail="Admins cannot demote their own active account.",
            )

        conn.execute(
            "UPDATE users SET role = ?, updated_at = ? WHERE user_id = ?",
            (payload.role, now, user_id),
        )
        updated = serialize_user(
            conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        )
        record_audit_event(
            conn,
            event_type="user_role_updated",
            summary=f"Updated role for {updated['email']} from {ROLE_LABELS.get(target['role'], target['role'])} to {updated['role_label']}",
            details={"target_user_id": user_id, "previous_role": target["role"], "new_role": payload.role},
            actor=format_actor(current_user),
        )
    return {"user": updated}


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: str,
    payload: AdminUserStatusUpdate,
    current_user: dict = Depends(require_roles("admin")),
):
    now = datetime.now(timezone.utc).isoformat()
    with sqlite_cursor(config.DB_PATH) as conn:
        target = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if target is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if target["user_id"] == current_user["user_id"] and not payload.is_active:
            raise HTTPException(
                status_code=400,
                detail="Admins cannot deactivate their own active account.",
            )

        conn.execute(
            "UPDATE users SET is_active = ?, updated_at = ? WHERE user_id = ?",
            (1 if payload.is_active else 0, now, user_id),
        )
        if not payload.is_active:
            conn.execute("UPDATE user_sessions SET revoked = 1 WHERE user_id = ?", (user_id,))
        updated = serialize_user(
            conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        )
        record_audit_event(
            conn,
            event_type="user_status_updated",
            summary=f"{'Activated' if payload.is_active else 'Deactivated'} user {updated['email']}",
            details={"target_user_id": user_id, "is_active": payload.is_active},
            actor=format_actor(current_user),
        )
    return {"user": updated}
