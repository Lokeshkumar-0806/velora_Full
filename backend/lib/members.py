"""Members, roles, credits, rate limiting and duplicate-request protection."""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from firebase_auth import require_user
from lib.db import db

ROLES = ["admin", "member"]
DEFAULT_ROLE = "member"
RETIRED_ROLES: dict[str, str] = {}
RANK = {r: len(ROLES) - i for i, r in enumerate(ROLES)}
START_CREDITS = 30
ENV = "live" if os.getenv("APP_ENV") == "live" else "preview"
IN_ENV = {"env": {"$in": [ENV, None]}}


def effective_role(role) -> str:
    role = RETIRED_ROLES.get(role, role)
    return role if role in ROLES else DEFAULT_ROLE


def _admin_set() -> set:
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if e.strip()}


async def current_member(user: dict = Depends(require_user)) -> dict:
    uid = user["user_id"]
    member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    if member is None or not member.get("role"):
        email, name = user["email"], user["name"]
        role = DEFAULT_ROLE
        await db.users.update_one({"user_id": uid, "role": {"$in": [None, ""]}}, {"$set": {"role": role}})
        try:
            created = await db.users.update_one(
                {"user_id": uid},
                {"$setOnInsert": {"user_id": uid, "role": role, "email": email, "name": name, "credits": START_CREDITS,
                                  "ai_consent": False, "created_at": datetime.now(timezone.utc)}},
                upsert=True)
            member = await db.users.find_one({"user_id": uid}, {"_id": 0})
            if created.upserted_id is not None:
                await db.credit_transactions.insert_one({"user_id": uid, "delta": START_CREDITS, "reason": "Free beta credits", "at": datetime.now(timezone.utc)})
        except DuplicateKeyError:
            member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    updates = {"last_active": datetime.now(timezone.utc), "email": user["email"], "name": user["name"]}
    if user["email"] in _admin_set():
        updates.update(role="admin", email_admin=True)
    elif member.get("email_admin"):
        updates.update(role=DEFAULT_ROLE, email_admin=False)
    member.update(updates)
    if member.get("env") != ENV:
        updates["env"] = ENV
    await db.users.update_one({"user_id": uid}, {"$set": updates})
    return {**member, "env": ENV, "role": effective_role(member["role"])}


def require_role(*roles: str):
    async def check(member: dict = Depends(current_member)) -> dict:
        if member["role"] not in roles:
            raise HTTPException(status_code=403, detail="Not allowed")
        return member
    return check


async def charge(user_id: str, amount: int, reason: str, ref: str | None = None):
    if amount <= 0:
        return
    res = await db.users.find_one_and_update({"user_id": user_id, "credits": {"$gte": amount}}, {"$inc": {"credits": -amount}})
    if not res:
        raise HTTPException(status_code=402, detail=f"Not enough credits ({amount} needed)")
    await db.credit_transactions.insert_one({"user_id": user_id, "delta": -amount, "reason": reason, "ref": ref, "at": datetime.now(timezone.utc)})


async def refund(user_id: str, amount: int, reason: str, ref: str | None = None):
    if amount <= 0:
        return
    await db.users.update_one({"user_id": user_id}, {"$inc": {"credits": amount}})
    await db.credit_transactions.insert_one({"user_id": user_id, "delta": amount, "reason": reason, "ref": ref, "at": datetime.now(timezone.utc)})


# ---- rate limiting + duplicate generation protection (per process)
_hits: dict[str, list[float]] = {}
_inflight: set[str] = set()
RATE_PER_MIN = int(os.environ.get("GENERATION_RATE_PER_MIN", "20"))


def rate_limit(user_id: str, bucket: str = "gen", per_min: int = RATE_PER_MIN):
    now = time.time()
    key = f"{bucket}:{user_id}"
    hits = [t for t in _hits.get(key, []) if now - t < 60]
    if len(hits) >= per_min:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")
    hits.append(now)
    _hits[key] = hits


class single_flight:
    """Rejects an identical generation request while the first is still running."""

    def __init__(self, key: str):
        self.key = key

    async def __aenter__(self):
        if self.key in _inflight:
            raise HTTPException(status_code=409, detail="This generation is already in progress")
        _inflight.add(self.key)

    async def __aexit__(self, *exc):
        _inflight.discard(self.key)
