"""Generation orchestration: the three paths (local / AI background / reference edit), honest
provider reporting, asset persistence and job tracking."""
from __future__ import annotations

import asyncio
import io
import random
import time
import uuid
from datetime import datetime, timezone

from PIL import Image

from lib import engine, files, providers
from lib.db import db

IMAGE_KINDS = {"photo", "ad", "banner", "social"}


def now():
    return datetime.now(timezone.utc)


async def load_image(file_id: str) -> Image.Image | None:
    got = await files.load(file_id)
    if not got:
        return None
    return Image.open(io.BytesIO(got[0])).copy()


def bg_prompt(params: dict) -> str:
    s = engine.STYLES.get(params.get("style"), engine.STYLES["white-studio"])
    parts = [s["prompt"]]
    interp = params.get("interpreted") or {}
    if params.get("prompt"):
        parts.insert(0, params["prompt"])
    if interp.get("requested_colors") or params.get("background_color"):
        parts.append(f"dominant background colour {params.get('background_color')}")
    if params.get("props") == []:
        parts.append("no props, no decorative objects")
    return ", ".join(parts)


async def render_image(user: dict, product: dict, *, kind: str, fmt: str, size: tuple[int, int], params: dict, texts: dict,
                       mode: str, out_format: str = "png", bg_file_id: str | None = None, seed: int | None = None) -> dict:
    """Render one image. Returns fields for the asset document (file ids, provider report)."""
    cutout = await load_image(product["cutout_file_id"])
    if cutout is None:
        raise ValueError("Product cutout missing")
    consent = bool(user.get("ai_consent"))
    uid = user["user_id"]
    seed = seed if seed is not None else random.randint(1, 2**31 - 1)
    report = {"mode": mode, "requested": mode, "provider": "local", "model": "velora-local-engine", "ai_used": False, "notes": [], "calls": []}
    bg_img = None
    if bg_file_id:
        bg_img = await load_image(bg_file_id)
        if bg_img is not None:
            report.update(provider="cloudflare (reused background)", model=providers.FLUX_SCHNELL, ai_used=True)
            report["notes"].append("Reused previously generated AI background (no new AI request).")
    elif mode in ("ai_background", "ai_edit") and kind in IMAGE_KINDS:
        if mode == "ai_background":
            raw, o = await providers.flux_background(bg_prompt(params), seed, user_id=uid, consent=consent)
            report["calls"].append(o.as_dict())
            if raw:
                bg_img = Image.open(io.BytesIO(raw)).convert("RGB")
                bg_file_id = await files.save(uid, raw, "image/jpeg", "background")
                report.update(provider="cloudflare + local compositing", model=providers.FLUX_SCHNELL, ai_used=True)
            else:
                report["notes"].append(f"AI background unavailable ({o.skipped or o.error}); used local engine fallback.")
                report["fallback"] = True

    is_ad = kind in ("ad", "banner", "social")
    logo = await load_image(texts["logo_file_id"]) if texts.get("logo_file_id") else None

    def _render():
        t = dict(texts)
        if logo is not None:
            t["logo_image"] = logo
        if is_ad:
            return engine.render_ad(cutout, params, size, t, bg_img), None
        return engine.compose_scene(cutout, params, size, bg_img)

    img, placed = await asyncio.to_thread(_render)
    if mode == "ai_edit" and kind == "photo" and not bg_file_id:
        small = img.copy()
        small.thumbnail((508, 508))
        ref = engine.encode(small, "png")[0]
        w2, h2 = (size[0] // 16 * 16 if size[0] <= 1024 else 1024), (size[1] // 16 * 16 if size[1] <= 1024 else 1024)
        if size[0] > 1024 or size[1] > 1024:
            r = 1024 / max(size)
            w2, h2 = int(size[0] * r) // 16 * 16, int(size[1] * r) // 16 * 16
        prompt = params.get("prompt") or engine.STYLES.get(params["style"], {}).get("prompt", "studio")
        raw, o = await providers.flux_edit(f"Professional product photograph, {prompt}", ref, w2, h2, user_id=uid, consent=consent)
        report["calls"].append(o.as_dict())
        if raw:
            edited = Image.open(io.BytesIO(raw)).convert("RGB")
            score = await asyncio.to_thread(engine.identity_score, cutout, edited, placed, size)
            report["identity_score"] = round(score, 3)
            if score >= 0.62:
                report["original_composite_file_id"] = await files.save(uid, engine.encode(img, "jpeg")[0], "image/jpeg", "composite")
                img = edited.resize(size, Image.LANCZOS)
                report.update(provider="cloudflare", model=providers.FLUX2_KLEIN, ai_used=True)
            else:
                report["notes"].append(f"AI edit changed the product (identity score {score:.2f}); kept original-product compositing.")
                report["fallback"] = True
        else:
            report["notes"].append(f"AI edit unavailable ({o.skipped or o.error}); used local engine fallback.")
            report["fallback"] = True
    data, mime = engine.encode(img, out_format)
    fid = await files.save(uid, data, mime, kind)
    return {"file_id": fid, "mime": mime, "width": size[0], "height": size[1], "bg_file_id": bg_file_id, "seed": seed, "provider": report}


async def create_asset(user: dict, product: dict | None, *, kind: str, fmt: str, size, params: dict, texts: dict, mode: str,
                       out_format: str, campaign_id: str | None, title: str, bg_file_id: str | None = None, job_id: str | None = None) -> dict:
    r = await render_image(user, product, kind=kind, fmt=fmt, size=size, params=params, texts=texts, mode=mode, out_format=out_format, bg_file_id=bg_file_id)
    doc = {"id": str(uuid.uuid4()), "user_id": user["user_id"], "campaign_id": campaign_id, "product_id": product["id"] if product else None,
           "kind": kind, "format": fmt, "title": title, "params": params, "texts": {k: v for k, v in texts.items() if k != "logo_image"},
           "mode": mode, "out_format": out_format, "favourite": False, "text": None, "job_id": job_id, "created_at": now(), "downloads": 0, **r}
    await db.assets.insert_one(doc)
    doc.pop("_id", None)
    return doc


async def create_copy_asset(user: dict, *, campaign_id, product_id, copy_type: str, lines: list[str], provider: dict, title: str, job_id=None, meta=None) -> dict:
    doc = {"id": str(uuid.uuid4()), "user_id": user["user_id"], "campaign_id": campaign_id, "product_id": product_id, "kind": "copy",
           "format": copy_type, "title": title, "text": "\n\n".join(lines), "lines": lines, "favourite": False, "file_id": None,
           "provider": {"provider": provider.get("provider"), "model": provider.get("model"), "ai_used": provider.get("provider", "").startswith("groq"), "notes": [], "calls": [provider.get("outcome")]},
           "params": meta or {}, "job_id": job_id, "created_at": now(), "downloads": 0}
    await db.assets.insert_one(doc)
    doc.pop("_id", None)
    return doc


async def start_job(user_id: str, tool: str, campaign_id=None, meta=None) -> dict:
    job = {"id": str(uuid.uuid4()), "user_id": user_id, "tool": tool, "campaign_id": campaign_id, "status": "running", "started": time.time(), "created_at": now(), "meta": meta or {}}
    await db.generation_jobs.insert_one(job)
    return job


async def finish_job(job: dict, assets: list[dict], error: str | None = None):
    providers_used = sorted({(a.get("provider") or {}).get("provider", "local") for a in assets})
    fallbacks = sum(1 for a in assets if (a.get("provider") or {}).get("fallback"))
    await db.generation_jobs.update_one({"id": job["id"]}, {"$set": {
        "status": "failed" if error and not assets else ("partial" if error else "completed"), "error": error,
        "ms": int((time.time() - job["started"]) * 1000), "asset_count": len(assets), "providers": providers_used, "fallbacks": fallbacks,
        "kinds": sorted({a["kind"] for a in assets})}})
