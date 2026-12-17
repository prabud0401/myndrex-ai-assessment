from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Any

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.db import DBConnection, get_connection

JWT_SECRET = os.environ.get("JWT_SECRET", "waha-residences-erp-jwt-secret-2026-uae")
JWT_ALGORITHM = "HS256"
JWT_TTL_SECONDS = 60 * 60 * 12  # 12 hours
PASSWORD_SALT = "waha-residences-2026-salt"

security = HTTPBearer(auto_error=False)


def hash_password(plain: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256", plain.encode("utf-8"), PASSWORD_SALT.encode("utf-8"), 60_000
    )
    return dk.hex()


def verify_password(plain: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_password(plain), stored_hash)


def create_access_token(user: dict[str, Any]) -> str:
    now = int(time.time())
    payload = {
        "sub": user["user_id"],
        "email": user["email"],
        "role": user["role"],
        "full_name": user["full_name"],
        "iat": now,
        "exp": now + JWT_TTL_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict[str, Any]:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required (Bearer token missing).")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid or expired session token: {exc}") from exc

    with get_connection() as conn:
        row = conn.execute(
            "SELECT user_id, full_name, email, role, phone FROM users WHERE user_id = ?",
            (payload["sub"],),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User account no longer exists.")
    return dict(row)


def require_owner(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "Owner":
        raise HTTPException(
            status_code=403,
            detail="Forbidden: This action is restricted to the Business Owner role.",
        )
    return user


def get_accessible_building_ids(conn: DBConnection, user: dict[str, Any]) -> list[str]:
    if user["role"] == "Owner":
        rows = conn.execute(
            "SELECT building_id FROM buildings ORDER BY building_id ASC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT building_id FROM buildings WHERE manager_id = ? ORDER BY building_id ASC",
            (user["user_id"],),
        ).fetchall()
    return [r["building_id"] for r in rows]


def assert_building_access(
    conn: DBConnection, user: dict[str, Any], building_id: str
) -> dict[str, Any]:
    """
    Backend-enforced RBAC guard:
    - Verifies the building exists (404 otherwise).
    - Allows Business Owner full visibility across all 9 buildings.
    - Blocks Property Managers with HTTP 403 Forbidden if building.manager_id != user.user_id.
    """
    bld = conn.execute(
        "SELECT * FROM buildings WHERE building_id = ?", (building_id,)
    ).fetchone()
    if not bld:
        raise HTTPException(status_code=404, detail=f"Building '{building_id}' not found.")
    if user["role"] != "Owner" and bld["manager_id"] != user["user_id"]:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Access denied: Property Manager '{user['full_name']}' is not assigned to "
                f"building '{bld['name']}' ({building_id})."
            ),
        )
    return dict(bld)
