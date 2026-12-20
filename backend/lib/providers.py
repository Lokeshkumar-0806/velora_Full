"""External AI providers (Groq, Cloudflare Workers AI) with daily request limits.

Rules: keys live only in backend env; every call is gated by configured keys, the customer's
AI-processing consent, and daily request caps; every call is recorded in
provider_calls so the UI/admin can report exactly which provider produced a result."""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass, field

import httpx

from lib.dates import today_iso
from lib.db import db

log = logging.getLogger("velora.providers")

GROQ_URL = "https://api.groq.com/openai/v1"
CF_URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/{}"
FLUX_SCHNELL = "@cf/black-forest-labs/flux-1-schnell"
FLUX2_KLEIN = "@cf/black-forest-labs/flux-2-klein-4b"
VISION_CANDIDATES = ["qwen/qwen3.8-27b", "meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]
TEXT_CANDIDATES = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b", "llama-3.1-8b-instant"]
# Only these providers are allowed. Billing depends on the account plan.
ALLOWED_PROVIDERS = {"groq", "cloudflare"}


def daily_limit(provider: str) -> int:
    defaults = {"groq": 300, "cloudflare": 60}
    return int(os.environ.get(f"{provider.upper()}_DAILY_LIMIT", defaults[provider]))


@dataclass
class Outcome:
    provider: str
    model: str = ""
    ok: bool = False
    skipped: str | None = None  # not_configured | no_consent | free_limit_reached | quota_exhausted
    error: str | None = None
    ms: int = 0
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"provider": self.provider, "model": self.model, "ok": self.ok, "skipped": self.skipped, "error": self.error, "ms": self.ms}


_exhausted: dict[str, str] = {}  # provider -> date when provider reported quota exhaustion
_model_cache: dict[str, str] = {}


def configured(provider: str) -> bool:
    if provider == "groq":
        return bool(os.environ.get("GROQ_API_KEY"))
    if provider == "cloudflare":
        return bool(os.environ.get("CLOUDFLARE_API_TOKEN") and os.environ.get("CLOUDFLARE_ACCOUNT_ID"))
    return False


async def limits() -> dict:
    saved = await db.settings.find_one({"_id": "ai_limits"})
    if saved:
        return saved["limits"]
    return {p: {"shared": daily_limit(p), "member": n} for p, n in (("groq", 30), ("cloudflare", 10))}


def _member_key(uid: str) -> str:
    return hashlib.sha256(uid.encode()).hexdigest()


async def _ensure_day(provider: str, day: str) -> str:
    key = f"{provider}:{day}"
    if not await db.ai_usage.find_one({"_id": key}, {"_id": 1}):
        # Carry over calls logged before this feature was installed.
        rows = db.provider_calls.aggregate([
            {"$match": {"provider": provider, "date": day, "skipped": None}},
            {"$group": {"_id": "$user_id", "count": {"$sum": 1}}},
        ])
        counts = {_member_key(row["_id"] or ""): row["count"] async for row in rows}
        await db.ai_usage.update_one({"_id": key}, {"$setOnInsert": {
            "total": sum(counts.values()), "members": counts,
        }}, upsert=True)
    return key


async def _reserve(provider: str, user_id: str, day: str, cap: dict) -> str | None:
    key = await _ensure_day(provider, day)
    account = await db.users.find_one({"user_id": user_id}, {"role": 1})
    field = "members." + _member_key(user_id)
    query = {"_id": key, "total": {"$lt": cap["shared"]}}
    if not account or account.get("role") != "admin":
        query["$expr"] = {"$lt": [{"$ifNull": ["$" + field, 0]}, cap["member"]]}
    # A single conditional update prevents races across workers and concurrent jobs.
    res = await db.ai_usage.update_one(query, {"$inc": {"total": 1, field: 1}})
    if res.modified_count:
        return None
    current = await db.ai_usage.find_one({"_id": key}, {"total": 1})
    return "free_limit_reached" if current["total"] >= cap["shared"] else "member_limit_reached"


async def _gate(provider: str, consent: bool, user_id: str | None = None, day: str | None = None) -> str | None:
    if provider not in ALLOWED_PROVIDERS:
        return "provider_disabled"
    if not configured(provider):
        return "not_configured"
    if not consent:
        return "no_consent"
    day = day or today_iso()
    if _exhausted.get(provider) == day:
        return "quota_exhausted"
    cap = (await limits())[provider]
    if cap["shared"] <= 0:
        return "free_limit_reached"
    if not user_id:
        return "missing_user"
    return await _reserve(provider, user_id, day, cap)


async def _record(o: Outcome, user_id: str | None, purpose: str, day: str):
    await db.provider_calls.insert_one({**o.as_dict(), "user_id": user_id, "purpose": purpose, "date": day, "at": time.time()})


def _err(r: httpx.Response) -> str:
    try:
        body = r.json()
    except Exception:
        return f"http_{r.status_code}"
    codes = [str(e.get("code")) for e in (body.get("errors") or []) if isinstance(e, dict)]
    gcode = (body.get("error") or {}).get("code") if isinstance(body.get("error"), dict) else None
    return f"http_{r.status_code}" + (f"_cf{codes[0]}" if codes else "") + (f"_{gcode}" if gcode else "")


async def _groq_models() -> set[str]:
    if "_list" in _model_cache:
        return set(_model_cache["_list"].split("|"))
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{GROQ_URL}/models", headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
        ids = {m["id"] for m in r.json().get("data", [])} if r.status_code == 200 else set()
    except Exception:
        ids = set()
    if ids:
        _model_cache["_list"] = "|".join(ids)
    return ids


async def _pick(kind: str) -> str:
    env = os.environ.get("GROQ_VISION_MODEL" if kind == "vision" else "GROQ_TEXT_MODEL")
    if env:
        return env
    cands = VISION_CANDIDATES if kind == "vision" else TEXT_CANDIDATES
    avail = await _groq_models()
    for c in cands:
        if c in avail:
            return c
    return cands[0]


async def groq_chat(messages: list, *, kind: str, user_id: str | None, consent: bool, purpose: str, max_tokens: int = 900) -> tuple[dict | None, Outcome]:
    o = Outcome("groq")
    day = today_iso()
    o.skipped = await _gate("groq", consent, user_id, day)
    if o.skipped:
        return None, o
    o.model = await _pick(kind)
    t = time.time()
    payload = {"model": o.model, "messages": messages, "temperature": 0.6, "max_completion_tokens": max_tokens, "response_format": {"type": "json_object"}}
    try:
        async with httpx.AsyncClient(timeout=45) as c:
            r = await c.post(f"{GROQ_URL}/chat/completions", headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, json=payload)
            if r.status_code == 400 and "json_validate_failed" in r.text:
                # The failed inference and its retry each consume a request.
                o.error = "json_validate_failed"
                o.ms = int((time.time() - t) * 1000)
                await _record(o, user_id, purpose, day)
                day = today_iso()
                o = Outcome("groq", model=o.model)
                o.skipped = await _gate("groq", consent, user_id, day)
                if o.skipped:
                    return None, o
                t = time.time()
                payload = {**payload, "temperature": 0.2, "messages": payload["messages"] + [{"role": "system", "content": "Return valid minified JSON only. Escape quotes and newlines inside strings."}]}
                r = await c.post(f"{GROQ_URL}/chat/completions", headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, json=payload)
        if r.status_code == 429 and "per day" in r.text.lower():
            _exhausted["groq"] = today_iso()
        if r.status_code >= 400:
            o.error = _err(r)
            data = None
        else:
            content = r.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
            o.ok = True
    except (httpx.TimeoutException,):
        o.error, data = "timeout", None
    except Exception as e:  # noqa: BLE001
        o.error, data = f"error:{type(e).__name__}", None
    o.ms = int((time.time() - t) * 1000)
    await _record(o, user_id, purpose, day)
    if o.error:
        log.warning("groq %s failed: %s", purpose, o.error)
    return data, o


async def groq_vision(image_jpeg: bytes, prompt: str, *, user_id, consent) -> tuple[dict | None, Outcome]:
    b64 = base64.b64encode(image_jpeg).decode()
    msgs = [
        {"role": "system", "content": "You are a product photography analyst. Reply only with JSON."},
        {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]},
    ]
    return await groq_chat(msgs, kind="vision", user_id=user_id, consent=consent, purpose="product_analysis", max_tokens=700)


async def _cf(model: str, *, json_body=None, data=None, files=None, user_id, consent, purpose) -> tuple[bytes | None, Outcome]:
    o = Outcome("cloudflare", model=model)
    day = today_iso()
    o.skipped = await _gate("cloudflare", consent, user_id, day)
    if o.skipped:
        return None, o
    t = time.time()
    img = None
    try:
        url = CF_URL.format(os.environ["CLOUDFLARE_ACCOUNT_ID"], model)
        async with httpx.AsyncClient(timeout=90) as c:
            r = await c.post(url, headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"}, json=json_body, data=data, files=files)
        if r.status_code >= 400:
            o.error = _err(r)
            if "cf3036" in o.error:
                _exhausted["cloudflare"] = today_iso()
        else:
            body = r.json()
            b64 = (body.get("result") or {}).get("image")
            if not b64:
                o.error = "empty_result"
            else:
                img = base64.b64decode(b64)
                o.ok = True
    except httpx.TimeoutException:
        o.error = "timeout"
    except Exception as e:  # noqa: BLE001
        o.error = f"error:{type(e).__name__}"
    o.ms = int((time.time() - t) * 1000)
    await _record(o, user_id, purpose, day)
    if o.error:
        log.warning("cloudflare %s failed: %s", purpose, o.error)
    return img, o


NEGATIVE = "clean empty surface in the centre, plain uncluttered backdrop, minimalist composition, nothing in the foreground"


async def flux_background(prompt: str, seed: int, *, user_id, consent) -> tuple[bytes | None, Outcome]:
    full = f"Wide view of an entirely vacant photography studio set. {prompt}. Photorealistic, high detail, soft studio lighting, {NEGATIVE}."
    return await _cf(FLUX_SCHNELL, json_body={"prompt": full[:2000], "steps": 6}, user_id=user_id, consent=consent, purpose="background")


async def flux_edit(prompt: str, reference_png: bytes, width: int, height: int, *, user_id, consent) -> tuple[bytes | None, Outcome]:
    full = (f"Restyle the empty backdrop in this reference. {prompt}. Preserve the empty space, "
            "enhance directional light and architectural shadows, leave the floor completely clear. "
            "Only the environment, with no objects, lettering or watermark.")
    files = {"input_image_0": ("reference.png", reference_png, "image/png")}
    data = {"prompt": full[:2000], "width": str(width), "height": str(height)}
    return await _cf(FLUX2_KLEIN, data=data, files=files, user_id=user_id, consent=consent, purpose="edit")


async def status() -> dict:
    day = today_iso()
    caps = await limits()
    out = {}
    for p in ("groq", "cloudflare"):
        key = await _ensure_day(p, day)
        usage = await db.ai_usage.find_one({"_id": key}, {"total": 1})
        out[p] = {"configured": configured(p), "used_today": usage["total"],
                  "daily_limit": caps[p]["shared"], "member_limit": caps[p]["member"],
                  "exhausted": _exhausted.get(p) == day}
    out["billing_status"] = "unverified"
    return out
