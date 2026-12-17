from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException

from src.auth import create_access_token, get_current_user, verify_password
from src.db import get_connection
from src.models import LoginRequest
from src.seed import DEMO_USERS

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


@router.get("/demo-accounts")
def list_demo_accounts() -> dict[str, Any]:
    """Lists demo credentials and currently assigned buildings for 1-click interview login."""
    with get_connection() as conn:
        blds = conn.execute(
            "SELECT building_id, name, manager_id FROM buildings ORDER BY building_id ASC"
        ).fetchall()
    by_mgr: dict[str, list[str]] = {}
    for b in blds:
        by_mgr.setdefault(b["manager_id"], []).append(f"{b['building_id']} {b['name']}")

    accounts = []
    for uid, name, email, plain_pwd, role, phone in DEMO_USERS:
        accounts.append(
            {
                "user_id": uid,
                "full_name": name,
                "email": email,
                "password": plain_pwd,
                "role": role,
                "phone": phone,
                "assigned_buildings": (
                    ["All 9 Buildings (Full Portfolio)"]
                    if role == "Owner"
                    else by_mgr.get(uid, [])
                ),
            }
        )
    return {"accounts": accounts}


@router.post("/login")
def login(req: LoginRequest) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT user_id, full_name, email, password_hash, role, phone FROM users WHERE lower(email) = lower(?)",
            (req.email.strip(),),
        ).fetchone()
    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user = {
        "user_id": row["user_id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "phone": row["phone"],
    }
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me")
def get_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        if user["role"] == "Owner":
            rows = conn.execute(
                "SELECT building_id, name FROM buildings ORDER BY building_id ASC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT building_id, name FROM buildings WHERE manager_id = ? ORDER BY building_id ASC",
                (user["user_id"],),
            ).fetchall()
    return {"user": user, "accessible_buildings": [dict(r) for r in rows]}
