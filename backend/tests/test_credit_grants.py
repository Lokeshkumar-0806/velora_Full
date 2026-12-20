"""Run with a disposable MongoDB replica set on localhost."""
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_admin_grants():
    if not (os.getenv("MONGO_URL", "").startswith("mongodb://127.0.0.1:27029/")
            and os.getenv("DB_NAME") == "velora_grant_test"):
        pytest.skip("Requires isolated local grant test replica set")
    from server import app
    from lib.members import current_member
    from lib.db import db
    from lib.members import ENV
    from pymongo import MongoClient

    uid = "firebase:test:" + uuid.uuid4().hex
    member = {"user_id": uid, "role": "member", "credits": 30, "env": ENV}
    with MongoClient(os.environ["MONGO_URL"]) as conn:
        assert db.name == "velora_grant_test"
        store = conn[db.name]
        store.users.insert_one(member.copy())
        url = f"/api/users/{uid}/credits"
        body = {"request_id": str(uuid.uuid4()), "amount": 15}
        with TestClient(app) as client:
            try:
                assert client.post(url, json=body).status_code == 401
                app.dependency_overrides[current_member] = lambda: member
                assert client.post(url, json=body).status_code == 403
                app.dependency_overrides[current_member] = lambda: {"user_id": "qa-admin", "role": "admin"}
                for bad in [0, -1, 1.5, True, "20", 1000001]:
                    assert client.post(url, json={**body, "amount": bad}).status_code == 422
                assert client.post("/api/users/unknown/credits", json=body).status_code == 404
                with ThreadPoolExecutor(4) as pool:
                    results = list(pool.map(lambda _: client.post(url, json=body), range(4)))
                assert all(r.status_code == 200 and r.json()["credits"] == 45 for r in results)
                assert sum(not r.json()["replayed"] for r in results) == 1
                assert client.post(url, json={**body, "amount": 20}).status_code == 409
                assert store.users.find_one({"user_id": uid})["credits"] == 45
                assert store.credit_transactions.count_documents({"user_id": uid}) == 1
                app.dependency_overrides[current_member] = lambda: member
                entry = client.get("/api/credits/history").json()[0]
                assert entry["delta"] == 15 and "granted_by" not in entry
            finally:
                app.dependency_overrides.pop(current_member, None)
