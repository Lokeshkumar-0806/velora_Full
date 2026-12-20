"""Exercise both quota dimensions on isolated local collections, without provider calls."""
import asyncio
import os
from pathlib import Path
import sys
import uuid

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.mark.asyncio
async def test_daily_limits(monkeypatch):
    if os.getenv("MONGO_URL") != "mongodb://127.0.0.1:27027":
        pytest.skip("Requires local test MongoDB")
    from lib import providers
    from routers import core
    from lib.members import current_member
    from fastapi import FastAPI
    from httpx import AsyncClient, ASGITransport

    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = client["test_daily_" + uuid.uuid4().hex]
    monkeypatch.setattr(providers, "db", db)
    monkeypatch.setattr(core, "db", db)
    monkeypatch.setattr(providers, "configured", lambda p: True)
    monkeypatch.setattr(providers, "today_iso", lambda: "2026-12-20")
    await db.users.insert_one({"user_id": "owner", "role": "admin"})
    await db.provider_calls.insert_one({"user_id": "a", "provider": "groq", "date": "2026-12-20"})
    assert (await providers.limits())["cloudflare"]["member"] == 10
    app = FastAPI()
    app.include_router(core.router)
    body = {"groq": {"shared": 5, "member": 2}, "cloudflare": {"shared": 2, "member": 0}}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        app.dependency_overrides[current_member] = lambda: {"role": "member"}
        assert (await http.patch("/admin/ai-limits", json=body)).status_code == 403
        app.dependency_overrides[current_member] = lambda: {"role": "admin", "user_id": "owner"}
        assert (await http.patch("/admin/ai-limits", json=body)).status_code == 200
        body["groq"]["member"] = -1
        assert (await http.patch("/admin/ai-limits", json=body)).status_code == 422

    gate = providers._gate
    results = await asyncio.gather(*(gate("groq", True, "a") for _ in range(8)))
    assert results.count(None) == 1 and results.count("member_limit_reached") == 7
    assert await gate("groq", True, "b") is None
    assert await gate("cloudflare", True, "a") == "member_limit_reached"
    assert await gate("cloudflare", True, "owner") is None
    results = await asyncio.gather(*(gate("groq", True, "owner") for _ in range(6)))
    assert results.count(None) == 2 and results.count("free_limit_reached") == 4
    assert (await providers.status())["groq"]["used_today"] == 5
    assert await gate("groq", True, "a", "2026-12-21") is None
    client.close()
