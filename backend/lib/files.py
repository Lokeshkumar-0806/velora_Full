"""Protected image storage in Mongo (survives deploys) + HMAC-signed, expiring URLs for <img> tags."""
from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid

from bson import Binary

from lib.db import db


def _secret() -> bytes:
    base = os.environ["FILE_SIGNING_SECRET"]
    return hashlib.sha256(("velora-files:" + base).encode()).digest()


def sign(file_id: str, ttl: int = 6 * 3600) -> str:
    exp = int(time.time()) + ttl
    exp -= exp % 600  # stable URLs within a 10-minute bucket so browsers can cache
    sig = hmac.new(_secret(), f"{file_id}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    origin = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    return f"{origin}/api/files/{file_id}?e={exp}&s={sig}"


def verify(file_id: str, exp: int, sig: str) -> bool:
    if exp < time.time():
        return False
    good = hmac.new(_secret(), f"{file_id}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    return hmac.compare_digest(good, sig)


async def save(user_id: str, data: bytes, mime: str, kind: str) -> str:
    fid = str(uuid.uuid4())
    await db.files.insert_one({"id": fid, "user_id": user_id, "mime": mime, "kind": kind, "size": len(data), "data": Binary(data), "created_at": time.time()})
    return fid


async def load(file_id: str, user_id: str | None = None) -> tuple[bytes, str] | None:
    q = {"id": file_id}
    if user_id:
        q["user_id"] = user_id
    doc = await db.files.find_one(q)
    if not doc:
        return None
    return bytes(doc["data"]), doc["mime"]


async def delete(file_ids: list[str]):
    ids = [f for f in file_ids if f]
    if ids:
        await db.files.delete_many({"id": {"$in": ids}})
