"""Dashboard, catalogue (styles/templates), feedback, contact, provider status and admin analytics."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from lib import engine, providers
from lib.db import client, db
from lib.members import IN_ENV, RANK, ROLES, current_member, require_role
from models.schemas import ContactCreate, CreditGrant, DailyLimits, FeedbackCreate, Ok, RoleUpdate

router = APIRouter()


@router.get("/catalog", response_model=dict)
async def catalog():
    return {"styles": [{"key": k, "name": v["name"], "colors": v["bg"], "props": v["props"]} for k, v in engine.STYLES.items()],
            "formats": [{"key": k, "width": w, "height": h} for k, (w, h) in engine.FORMATS.items()]}


@router.get("/providers/status", response_model=dict)
async def provider_status():
    s = await providers.status()
    return {p: {"available": v["configured"] and not v["exhausted"] and v["used_today"] < v["daily_limit"], "configured": v["configured"]} if isinstance(v, dict) else v for p, v in s.items()}


@router.get("/dashboard", response_model=dict)
async def dashboard(member: dict = Depends(current_member)):
    uid = member["user_id"]
    return {"credits": member.get("credits", 0), "total_projects": await db.campaigns.count_documents({"user_id": uid}),
            "images_generated": await db.assets.count_documents({"user_id": uid, "kind": {"$ne": "copy"}}),
            "products": await db.products.count_documents({"user_id": uid}),
            "drafts": await db.campaigns.count_documents({"user_id": uid, "status": "draft"})}


@router.post("/feedback", response_model=Ok)
async def feedback(body: FeedbackCreate, member: dict = Depends(current_member)):
    if body.campaign_id and not await db.campaigns.find_one({"id": body.campaign_id, "user_id": member["user_id"]}):
        raise HTTPException(status_code=404, detail="Campaign not found")
    await db.feedback.insert_one({**body.model_dump(), "user_id": member["user_id"], "at": datetime.now(timezone.utc)})
    return Ok()


@router.post("/contact", response_model=Ok)
async def contact(body: ContactCreate):
    await db.contact_messages.insert_one({**body.model_dump(), "at": datetime.now(timezone.utc)})
    return Ok()


@router.get("/credits/history", response_model=list[dict])
async def credit_history(member: dict = Depends(current_member)):
    return await db.credit_transactions.find({"user_id": member["user_id"]}, {"_id": 0, "user_id": 0, "granted_by": 0}).sort("at", -1).to_list(100)


# ---------------------------------------------------------------- admin
async def _count(coll, q):
    return await db[coll].count_documents(q)


@router.get("/admin/analytics", response_model=dict)
async def analytics(admin: dict = Depends(require_role("admin"))):
    since = datetime.now(timezone.utc) - timedelta(days=30)
    jobs = await db.generation_jobs.find({}, {"_id": 0, "status": 1, "ms": 1, "fallbacks": 1, "error": 1, "tool": 1}).to_list(20000)
    done = [j for j in jobs if j.get("status") in ("completed", "partial", "failed")]
    ok = [j for j in done if j["status"] != "failed"]
    times = sorted(j["ms"] for j in done if j.get("ms") is not None)
    calls = await db.provider_calls.aggregate([{"$group": {"_id": {"p": "$provider", "ok": "$ok", "skipped": "$skipped"}, "n": {"$sum": 1}}}]).to_list(100)
    pc: dict = {}
    for c in calls:
        p = pc.setdefault(c["_id"]["p"], {"success": 0, "failed": 0, "skipped": 0})
        p["skipped" if c["_id"]["skipped"] else ("success" if c["_id"]["ok"] else "failed")] += c["n"]
    reasons = await db.provider_calls.aggregate([{"$match": {"error": {"$ne": None}}}, {"$group": {"_id": {"p": "$provider", "e": "$error"}, "n": {"$sum": 1}}}, {"$sort": {"n": -1}}, {"$limit": 10}]).to_list(10)
    job_errors = [{"reason": j["error"], "tool": j.get("tool")} for j in done if j.get("error")][-10:]
    styles = await db.assets.aggregate([{"$match": {"kind": {"$ne": "copy"}}}, {"$group": {"_id": "$params.style", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}, {"$limit": 6}]).to_list(6)
    local = await _count("assets", {"kind": {"$ne": "copy"}, "provider.ai_used": False})
    fallback = await _count("assets", {"provider.fallback": True})
    fb = await db.feedback.aggregate([{"$group": {"_id": None, "avg": {"$avg": "$rating"}, "n": {"$sum": 1}}}]).to_list(1)
    problems = await db.feedback.aggregate([{"$unwind": "$problems"}, {"$group": {"_id": "$problems", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]).to_list(10)
    image_assets = await _count("assets", {"kind": {"$ne": "copy"}})
    regen = await db.assets.aggregate([{"$group": {"_id": None, "r": {"$sum": {"$ifNull": ["$regenerations", 0]}}}}]).to_list(1)
    downloads = await db.assets.aggregate([{"$group": {"_id": None, "d": {"$sum": {"$ifNull": ["$downloads", 0]}}}}]).to_list(1)
    return {
        "registered_users": await _count("users", IN_ENV), "active_users_30d": await _count("users", {**IN_ENV, "last_active": {"$gte": since}}),
        "product_uploads": await _count("products", {}), "generated_photos": await _count("assets", {"kind": "photo"}),
        "generated_ads": await _count("assets", {"kind": {"$in": ["ad", "banner", "social"]}}), "copy_items": await _count("assets", {"kind": "copy"}),
        "completed_campaigns": await _count("campaigns", {"status": "ready", "type": {"$in": ["full", "custom"]}}),
        "downloads": (downloads[0]["d"] if downloads else 0), "regeneration_rate": round((regen[0]["r"] if regen else 0) / image_assets, 3) if image_assets else 0,
        "satisfaction": {"average": round(fb[0]["avg"], 2) if fb else None, "responses": fb[0]["n"] if fb else 0, "problems": [{"problem": p["_id"], "count": p["n"]} for p in problems]},
        "jobs": {"total": len(done), "success_rate": round(len(ok) / len(done), 3) if done else None, "avg_ms": int(sum(times) / len(times)) if times else None,
                 "p90_ms": times[int(len(times) * 0.9)] if times else None},
        "provider_calls": pc, "local_generations": local, "fallback_count": fallback,
        "failed_reasons": [{"provider": r["_id"]["p"], "reason": r["_id"]["e"], "count": r["n"]} for r in reasons], "job_errors": job_errors,
        "popular_templates": [{"style": s["_id"], "name": engine.STYLES.get(s["_id"] or "", {}).get("name", s["_id"]), "count": s["n"]} for s in styles],
        "free_usage_protection": {**(await providers.status()), "rule": f"Resets at midnight ({os.getenv('APP_TZ', 'UTC')}). Admins only count toward shared limits. Check provider billing for actual costs."},
    }


@router.get("/users", response_model=dict)
async def list_users(admin: dict = Depends(require_role("admin"))):
    users = await db.users.find(IN_ENV, {"_id": 0, "user_id": 1, "email": 1, "name": 1, "role": 1, "credits": 1, "created_at": 1}).sort("created_at", -1).to_list(500)
    return {"users": users, "roles": [r for r in ROLES if RANK[r] <= RANK[admin["role"]]]}


@router.patch("/users/{user_id}/role", response_model=Ok)
async def set_role(user_id: str, body: RoleUpdate, admin: dict = Depends(require_role("admin"))):
    if body.role not in ROLES or RANK[body.role] > RANK[admin["role"]]:
        raise HTTPException(status_code=422, detail="Invalid role")
    target = await db.users.find_one({"user_id": user_id, **IN_ENV})
    if not target:
        raise HTTPException(status_code=404, detail="Not found")
    if target.get("role") == "admin" and body.role != "admin" and await db.users.count_documents({"role": "admin", **IN_ENV}) <= 1:
        raise HTTPException(status_code=422, detail="At least one admin is required")
    await db.users.update_one({"user_id": user_id}, {"$set": {"role": body.role}})
    return Ok(id=user_id)


@router.post("/users/{user_id}/credits")
async def grant_credits(user_id: str, body: CreditGrant, admin: dict = Depends(require_role("admin"))):
    """Apply the balance change and its audit entry together, once per submission."""
    key = f"grant:{admin['user_id']}:{body.request_id}"
    target = {"user_id": user_id, **IN_ENV}

    async def apply(session):
        previous = await db.credit_transactions.find_one({"_id": key}, session=session)
        if previous:
            if previous["user_id"] != user_id or previous["delta"] != body.amount:
                raise HTTPException(409, "This credit request was already used.")
            member = await db.users.find_one(target, {"credits": 1}, session=session)
            if not member:
                raise HTTPException(404, "User not found")
            return {"credits": member["credits"], "replayed": True}

        member = await db.users.find_one_and_update(
            target, {"$inc": {"credits": body.amount}}, projection={"credits": 1},
            return_document=True, session=session,
        )
        if not member:
            raise HTTPException(404, "User not found")
        await db.credit_transactions.insert_one({
            "_id": key, "user_id": user_id, "delta": body.amount,
            "reason": "Admin credit grant", "granted_by": admin["user_id"],
            "at": datetime.now(timezone.utc),
        }, session=session)
        return {"credits": member["credits"], "replayed": False}

    async with await client.start_session() as session:
        return await session.with_transaction(apply)


@router.patch("/admin/ai-limits")
async def save_limits(body: DailyLimits, admin: dict = Depends(require_role("admin"))):
    await db.settings.update_one({"_id": "ai_limits"}, {"$set": {
        "limits": body.model_dump(), "updated_by": admin["user_id"],
        "updated_at": datetime.now(timezone.utc),
    }}, upsert=True)
    return body
