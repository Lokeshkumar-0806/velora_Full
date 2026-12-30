"""Independent creation tools + full/custom campaigns + asset actions."""
from __future__ import annotations

import asyncio
import io
import logging
import random
import uuid
import zipfile
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from lib import copywriter, engine, files, studio
from lib.db import db
from lib.members import charge, current_member, rate_limit, refund, single_flight
from lib.serialize import asset_out, campaign_out
from models.schemas import (AdRequest, Asset, AssetRerender, AssetUpdate, Campaign, CampaignCreate, CampaignDetail, CampaignUpdate,
                            CopyRequest, CopyResult, Ok, PhotoshootRequest)

router = APIRouter()
log = logging.getLogger("velora.studio")

AD_TYPES = {
    "product-launch": ("New launch", "Introducing {name}", "Shop now"), "discount-sale": ("Sale", "{name} — on sale now", "Grab the deal"),
    "festival-promotion": ("Festive special", "Celebrate with {name}", "Shop the festive edit"), "new-arrival": ("New arrival", "Just in: {name}", "Discover now"),
    "limited-time-offer": ("Limited time", "{name} — limited-time offer", "Buy before it ends"), "product-features": ("Features", "Why you'll love {name}", "Learn more"),
    "premium-collection": ("Premium", "The {name} collection", "Explore the collection"), "brand-awareness": ("", "{brand}", "Discover {brand}"),
    "clearance-sale": ("Clearance", "{name} — clearance sale", "Shop clearance"),
}
QTY_SPECS = {  # quantity key -> (kind, format, label)
    "photos": ("photo", "square", "Product photo"), "posters": ("ad", "portrait", "Advertisement poster"),
    "banners": ("banner", "hero-banner", "Website banner"), "instagram_posts": ("social", "instagram-post", "Instagram post"),
    "instagram_stories": ("social", "instagram-story", "Instagram story"), "whatsapp": ("social", "whatsapp-status", "WhatsApp creative"),
}
COPY_QTY = {"captions": "instagram_captions", "descriptions": "product_descriptions", "hashtags": "hashtags"}
PACKAGES = {
    "starter": {"photos": 2, "posters": 1, "instagram_posts": 1, "captions": 2, "hashtags": 1},
    "growth": {"photos": 3, "posters": 2, "banners": 1, "instagram_posts": 2, "instagram_stories": 1, "captions": 3, "descriptions": 1, "hashtags": 1},
    "launch": {"photos": 4, "posters": 2, "banners": 2, "instagram_posts": 3, "instagram_stories": 2, "whatsapp": 1, "captions": 3, "descriptions": 1, "hashtags": 1},
}


def now():
    return datetime.now(timezone.utc)


def size_for(fmt: str, custom=None) -> tuple[int, int]:
    if fmt == "custom" and custom:
        w, h = int(custom[0]), int(custom[1])
        if not (256 <= w <= 2400 and 256 <= h <= 2400):
            raise HTTPException(status_code=422, detail="Custom size must be between 256 and 2400 px")
        return w, h
    if fmt not in engine.FORMATS:
        raise HTTPException(status_code=422, detail=f"Unknown format {fmt}")
    return engine.FORMATS[fmt]


async def own_product(pid: str | None, uid: str) -> dict:
    p = await db.products.find_one({"id": pid, "user_id": uid}, {"_id": 0}) if pid else None
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return p


async def own_campaign(cid: str, uid: str) -> dict:
    c = await db.campaigns.find_one({"id": cid, "user_id": uid}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return c


async def new_campaign(uid: str, title: str, ctype: str, product: dict | None, **extra) -> dict:
    doc = {"id": str(uuid.uuid4()), "user_id": uid, "title": title, "type": ctype, "status": "draft", "product_id": product["id"] if product else None,
           "product_name": product["name"] if product else "", "objective": "", "style": "white-studio", "mode": "quick", "theme": {}, "brief": {},
           "quantities": {}, "texts": {}, "progress": {}, "step": 1, "created_at": now(), "updated_at": now(), **extra}
    await db.campaigns.insert_one(doc)
    doc.pop("_id", None)
    return doc


def facts_of(product: dict | None, texts: dict | None = None, extra: dict | None = None) -> dict:
    f = {}
    if product:
        f = {"product_name": product.get("name"), "brand": product.get("brand"), "category": product.get("category"), "colors": product.get("colors"),
             "material": product.get("material"), "packaging": product.get("packaging"), "benefits": product.get("benefits"),
             "original_price": product.get("original_price"), "selling_price": product.get("selling_price")}
    for k, v in (texts or {}).items():
        if v not in (None, "", []) and k in ("brand", "original_price", "selling_price", "discount", "cta", "website", "benefits"):
            f[k] = v
    f.update({k: v for k, v in (extra or {}).items() if v not in (None, "", [])})
    return f


async def auto_ad_texts(member, product, texts: dict, ad_type: str, language: str, objective: str | None) -> tuple[dict, str]:
    """Fill headline/tagline/cta when the customer left them empty (Groq when available, local otherwise)."""
    t = dict(texts)
    badge, head_tpl, cta_tpl = AD_TYPES.get(ad_type, AD_TYPES["product-launch"])
    name, brand = product.get("name") or "your product", t.get("brand") or product.get("brand") or ""
    provider = "customer"
    if not t.get("headline") or not t.get("tagline"):
        res, meta = await copywriter.generate(facts_of(product, t, {"objective": objective or ad_type.replace("-", " ")}), ["headlines", "taglines"], language, "persuasive",
                                              user_id=member["user_id"], consent=bool(member.get("ai_consent")))
        provider = meta["provider"]
        if not t.get("headline"):
            t["headline"] = (res.get("headlines") or [head_tpl.format(name=name, brand=brand or name)])[0][:120] if provider.startswith("groq") else head_tpl.format(name=name, brand=brand or name)
        if not t.get("tagline") and res.get("taglines"):
            t["tagline"] = res["taglines"][0][:160]
    t.setdefault("badge", badge) if t.get("badge") is None else None
    if not t.get("cta"):
        t["cta"] = cta_tpl.format(brand=brand or name)
    if not t.get("brand"):
        t["brand"] = brand
    if t.get("selling_price") is None and product.get("selling_price") is not None:
        t["selling_price"] = product["selling_price"]
    if t.get("original_price") is None and product.get("original_price") is not None:
        t["original_price"] = product["original_price"]
    if t.get("discount") is None and t.get("original_price") and t.get("selling_price") and t["original_price"] > t["selling_price"]:
        t["discount"] = round((1 - t["selling_price"] / t["original_price"]) * 100)
    return t, provider


async def _assets_out(docs: list[dict], uid: str) -> list[dict]:
    pids = {a["product_id"] for a in docs if a.get("product_id")}
    prods = {p["id"]: p async for p in db.products.find({"id": {"$in": list(pids)}, "user_id": uid}, {"_id": 0})}
    return [asset_out(a, prods.get(a.get("product_id"))) for a in docs]


# ------------------------------------------------------------------ photoshoot
@router.post("/studio/photoshoot", response_model=CampaignDetail)
async def photoshoot(body: PhotoshootRequest, member: dict = Depends(current_member)):
    uid = member["user_id"]
    rate_limit(uid)
    product = await own_product(body.product_id, uid)
    sizes = [(f, size_for(f, body.custom_size)) for f in body.formats]
    total = len(sizes) * body.quantity
    async with single_flight(body.request_id or f"photo:{uid}:{body.model_dump_json()}"):
        await charge(uid, total, "AI Product Photoshoot")
        camp = await new_campaign(uid, f"{product['name']} — Photoshoot", "photoshoot", product, style=body.style, mode=body.mode, status="generating")
        job = await studio.start_job(uid, "photoshoot", camp["id"], {"style": body.style, "mode": body.mode})
        assets, err, bg = [], None, None
        for i in range(body.quantity):
            for fmt, size in sizes:
                params = engine.build_params(body.style, body.params.model_dump(exclude_none=True), body.prompt)
                if i > 0 and body.params.position is None:
                    params["position"] = ["center", "left", "right"][i % 3]
                try:
                    a = await studio.create_asset(member, product, kind="photo", fmt=fmt, size=size, params=params, texts={}, mode=body.mode,
                                                  out_format=body.out_format, campaign_id=camp["id"], title=f"{engine.STYLES.get(body.style, {}).get('name', 'Studio')} · {fmt}", bg_file_id=bg if body.mode == "ai_background" and fmt != sizes[0][0] else None, job_id=job["id"])
                    if body.mode == "ai_background" and a.get("bg_file_id"):
                        bg = a["bg_file_id"]
                    assets.append(a)
                except Exception as ex:  # noqa: BLE001
                    log.exception("photoshoot render failed")
                    err = str(ex)[:200]
        await refund(uid, total - len(assets), "Refund for failed renders", camp["id"])
        await studio.finish_job(job, assets, err)
        await db.campaigns.update_one({"id": camp["id"]}, {"$set": {"status": "ready" if assets else "failed", "error": err, "updated_at": now()}})
    return await campaign_detail(camp["id"], member)


# ------------------------------------------------------------------ ads & banners
@router.post("/studio/ad", response_model=CampaignDetail)
async def ad_studio(body: AdRequest, member: dict = Depends(current_member)):
    uid = member["user_id"]
    rate_limit(uid)
    product = await own_product(body.product_id, uid)
    sizes = [(f, size_for(f, body.custom_size)) for f in body.formats]
    async with single_flight(body.request_id or f"ad:{uid}:{body.model_dump_json()}"):
        await charge(uid, len(sizes), "AI Advertisement Studio" if body.kind == "ad" else "AI Banner Generator")
        texts = body.texts.model_dump(exclude_none=True)
        copy_provider = "customer"
        if body.auto_copy:
            texts, copy_provider = await auto_ad_texts(member, product, texts, body.ad_type, body.language, body.objective)
        label = "Advertisement" if body.kind == "ad" else "Banners"
        camp = await new_campaign(uid, f"{product['name']} — {label}", body.kind, product, style=body.style, mode=body.mode, status="generating", texts=texts, objective=body.ad_type)
        job = await studio.start_job(uid, body.kind, camp["id"], {"ad_type": body.ad_type, "copy_provider": copy_provider})
        assets, err, bg = [], None, None
        for fmt, size in sizes:
            params = engine.build_params(body.style, body.params.model_dump(exclude_none=True), body.prompt)
            kind = body.kind if body.kind == "ad" else ("banner" if fmt in ("hero-banner", "promo-banner", "custom") else "social")
            try:
                a = await studio.create_asset(member, product, kind=kind, fmt=fmt, size=size, params=params, texts=texts, mode=body.mode if body.mode != "ai_edit" else "ai_background",
                                              out_format=body.out_format, campaign_id=camp["id"], title=f"{body.ad_type.replace('-', ' ').title()} · {fmt}", bg_file_id=bg, job_id=job["id"])
                a["provider"]["copy_provider"] = copy_provider
                await db.assets.update_one({"id": a["id"]}, {"$set": {"provider.copy_provider": copy_provider}})
                bg = bg or a.get("bg_file_id")
                assets.append(a)
            except Exception as ex:  # noqa: BLE001
                log.exception("ad render failed")
                err = str(ex)[:200]
        await refund(uid, len(sizes) - len(assets), "Refund for failed renders", camp["id"])
        await studio.finish_job(job, assets, err)
        await db.campaigns.update_one({"id": camp["id"]}, {"$set": {"status": "ready" if assets else "failed", "error": err, "updated_at": now()}})
    return await campaign_detail(camp["id"], member)


# ------------------------------------------------------------------ copywriter
@router.post("/studio/copy", response_model=CopyResult)
async def copy_studio(body: CopyRequest, member: dict = Depends(current_member)):
    uid = member["user_id"]
    rate_limit(uid)
    product = await own_product(body.product_id, uid) if body.product_id else None
    facts = facts_of(product, None, body.facts)
    if not facts.get("product_name") and not facts.get("description"):
        raise HTTPException(status_code=422, detail="Add a product name or description")
    res, meta = await copywriter.generate(facts, body.types, body.language, body.tone, user_id=uid, consent=bool(member.get("ai_consent")), extra=body.instructions or "")
    if body.campaign_id:
        camp = await own_campaign(body.campaign_id, uid)
    else:
        camp = await new_campaign(uid, f"{facts.get('product_name') or 'Product'} — Marketing copy", "copy", product, status="ready", texts={"facts": facts})
    job = await studio.start_job(uid, "copy", camp["id"], {"types": body.types, "language": body.language})
    ids, assets = {}, []
    for t, lines in res.items():
        a = await studio.create_copy_asset(member, campaign_id=camp["id"], product_id=product["id"] if product else None, copy_type=t, lines=lines, provider=meta,
                                           title=f"{t.replace('_', ' ').title()} · {body.language} · {body.tone}", job_id=job["id"], meta={"language": body.language, "tone": body.tone, "facts": facts})
        ids[t] = a["id"]
        assets.append(a)
    await studio.finish_job(job, assets)
    await db.campaigns.update_one({"id": camp["id"]}, {"$set": {"updated_at": now()}})
    return CopyResult(campaign_id=camp["id"], provider=meta["provider"], model=meta["model"], results=res, asset_ids=ids)


# ------------------------------------------------------------------ campaigns
@router.get("/campaigns", response_model=list[Campaign])
async def list_campaigns(status: str | None = None, member: dict = Depends(current_member)):
    q = {"user_id": member["user_id"]}
    if status:
        q["status"] = status
    docs = await db.campaigns.find(q, {"_id": 0}).sort("updated_at", -1).to_list(200)
    out = []
    for c in docs:
        first = await db.assets.find_one({"campaign_id": c["id"], "file_id": {"$ne": None}}, {"file_id": 1}, sort=[("created_at", 1)])
        cnt = await db.assets.count_documents({"campaign_id": c["id"]})
        cover = first["file_id"] if first else None
        if not cover and c.get("product_id"):
            p = await db.products.find_one({"id": c["product_id"]}, {"cutout_file_id": 1})
            cover = p.get("cutout_file_id") if p else None
        out.append(campaign_out(c, cover, cnt))
    return out


@router.post("/campaigns", response_model=Campaign)
async def create_campaign(body: CampaignCreate, member: dict = Depends(current_member)):
    product = await own_product(body.product_id, member["user_id"]) if body.product_id else None
    c = await new_campaign(member["user_id"], body.title, body.type, product)
    return campaign_out(c)


@router.get("/campaigns/{cid}", response_model=CampaignDetail)
async def campaign_detail(cid: str, member: dict = Depends(current_member)):
    c = await own_campaign(cid, member["user_id"])
    docs = await db.assets.find({"campaign_id": cid, "user_id": member["user_id"]}, {"_id": 0}).sort("created_at", 1).to_list(500)
    assets = await _assets_out(docs, member["user_id"])
    cover = next((a["file_id"] for a in docs if a.get("file_id")), None)
    return {**campaign_out(c, cover, len(docs)), "assets": assets}


@router.patch("/campaigns/{cid}", response_model=Campaign)
async def update_campaign(cid: str, body: CampaignUpdate, member: dict = Depends(current_member)):
    await own_campaign(cid, member["user_id"])
    upd = body.model_dump(exclude_unset=True)
    if "product_id" in upd and upd["product_id"]:
        upd["product_name"] = (await own_product(upd["product_id"], member["user_id"]))["name"]
    if "quantities" in upd:
        upd["quantities"] = {k: max(0, min(10, int(v))) for k, v in upd["quantities"].items() if k in QTY_SPECS or k in COPY_QTY}
    if upd.get("style") and upd["style"] not in engine.STYLES:
        raise HTTPException(status_code=422, detail="Unknown style")
    upd["updated_at"] = now()
    await db.campaigns.update_one({"id": cid}, {"$set": upd})
    return campaign_out(await own_campaign(cid, member["user_id"]))


@router.post("/campaigns/{cid}/duplicate", response_model=Campaign)
async def duplicate_campaign(cid: str, member: dict = Depends(current_member)):
    c = await own_campaign(cid, member["user_id"])
    c.update(id=str(uuid.uuid4()), title=c["title"] + " (copy)", status="draft", created_at=now(), updated_at=now(), progress={})
    await db.campaigns.insert_one(dict(c))
    return campaign_out(c)


@router.delete("/campaigns/{cid}", response_model=Ok)
async def delete_campaign(cid: str, member: dict = Depends(current_member)):
    await own_campaign(cid, member["user_id"])
    docs = await db.assets.find({"campaign_id": cid, "user_id": member["user_id"]}, {"file_id": 1}).to_list(1000)
    await files.delete([d.get("file_id") for d in docs])
    await db.assets.delete_many({"campaign_id": cid, "user_id": member["user_id"]})
    await db.campaigns.delete_one({"id": cid, "user_id": member["user_id"]})
    return Ok(id=cid)


@router.get("/campaign-packages", response_model=dict)
async def packages():
    return {"packages": PACKAGES, "image_keys": list(QTY_SPECS), "copy_keys": list(COPY_QTY), "credits_per_image": 1, "credits_per_copy": 0}


@router.post("/campaigns/{cid}/brief", response_model=Campaign)
async def campaign_brief(cid: str, member: dict = Depends(current_member)):
    c = await own_campaign(cid, member["user_id"])
    product = await own_product(c.get("product_id"), member["user_id"])
    theme = c.get("theme") or {}
    facts = facts_of(product, c.get("texts"), {"objective": c.get("objective"), "audience": theme.get("audience")})
    res, meta = await copywriter.generate(facts, ["headlines", "taglines", "ad_copy"], theme.get("language", "en"), theme.get("tone", "premium"),
                                          user_id=member["user_id"], consent=bool(member.get("ai_consent")))
    style = engine.STYLES.get(c.get("style"), engine.STYLES["white-studio"])
    brief = {
        "objective": c.get("objective") or "product launch", "audience": theme.get("audience") or "online shoppers",
        "visual_direction": f"{style['name']} — {style['prompt']}", "colour_palette": theme.get("colors") or product.get("hex_colors", [])[:3],
        "tone": theme.get("tone", "premium"), "language": theme.get("language", "en"),
        "key_message": (res.get("headlines") or [""])[0], "tagline": (res.get("taglines") or [""])[0], "summary": (res.get("ad_copy") or [""])[0],
        "headline_options": res.get("headlines", []), "provider": meta["provider"],
    }
    await db.campaigns.update_one({"id": cid}, {"$set": {"brief": brief, "updated_at": now()}})
    return campaign_out({**c, "brief": brief})


async def _run_campaign(member: dict, cid: str):
    c = await db.campaigns.find_one({"id": cid}, {"_id": 0})
    uid = member["user_id"]
    product = await db.products.find_one({"id": c["product_id"], "user_id": uid}, {"_id": 0})
    q = c.get("quantities") or {}
    brief, theme = c.get("brief") or {}, c.get("theme") or {}
    texts = {k: v for k, v in (c.get("texts") or {}).items() if v not in (None, "")}
    texts.setdefault("headline", brief.get("key_message") or None)
    texts.setdefault("tagline", brief.get("tagline") or None)
    if theme.get("accent_color"):
        texts.setdefault("accent_color", theme["accent_color"])
    if theme.get("font"):
        texts.setdefault("font", theme["font"])
    texts, _ = await auto_ad_texts(member, product, texts, c.get("objective") or "product-launch", theme.get("language", "en"), c.get("objective"))
    job = await studio.start_job(uid, c.get("type", "full") + "_campaign", cid, {"quantities": q})
    plan = [(k, *QTY_SPECS[k]) for k in QTY_SPECS for _ in range(int(q.get(k, 0)))]
    copy_types = [COPY_QTY[k] for k in COPY_QTY if int(q.get(k, 0)) > 0]
    total = len(plan) + len(copy_types)
    assets, err, bg = [], None, None
    params_base = engine.build_params(c.get("style", "white-studio"), {"background_color": theme.get("background_color")} if theme.get("background_color") else {}, theme.get("prompt"))
    done = 0
    variants = {}
    for key, kind, fmt, label in plan:
        params = dict(params_base)
        # Stories and WhatsApp share a canvas. Vary their framing together.
        group = (kind, engine.FORMATS[fmt])
        variant = variants.get(group, 0)
        variants[group] = variant + 1
        if variant:
            side = (-1, 1, 0)[(variant - 1) % 3]
            if kind == "photo":
                params["position"] = {-1: "left", 1: "right", 0: "center"}[side]
            else:
                params["offset_x"] = side * (4 if kind == "banner" else 6)
            if variant >= 3:
                params["offset_y"] = -min(12, 6 * (variant // 3))
        try:
            # visual consistency: one AI background, reused across every format
            a = await studio.create_asset(member, product, kind=kind, fmt=fmt, size=engine.FORMATS[fmt], params=params, texts={} if kind == "photo" else texts,
                                          mode=c.get("mode", "quick") if (kind == "photo" or c.get("mode") != "ai_edit") else "ai_background",
                                          out_format="png", campaign_id=cid, title=label, bg_file_id=bg, job_id=job["id"])
            if a.get("bg_file_id") and c.get("mode") == "ai_background":
                bg = a["bg_file_id"]
            assets.append(a)
        except Exception as ex:  # noqa: BLE001
            log.exception("campaign render failed")
            err = str(ex)[:200]
        done += 1
        await db.campaigns.update_one({"id": cid}, {"$set": {"progress": {"done": done, "total": total}}})
    if copy_types:
        facts = facts_of(product, texts, {"objective": c.get("objective"), "audience": theme.get("audience")})
        res, meta = await copywriter.generate(facts, copy_types, theme.get("language", "en"), theme.get("tone", "premium"), user_id=uid, consent=bool(member.get("ai_consent")))
        for t, lines in res.items():
            n = max(1, int(q.get(next(k for k, v in COPY_QTY.items() if v == t), 1)))
            assets.append(await studio.create_copy_asset(member, campaign_id=cid, product_id=product["id"], copy_type=t, lines=lines[:n] if t != "hashtags" else lines,
                                                         provider=meta, title=t.replace("_", " ").title(), job_id=job["id"]))
            done += 1
    images_ok = sum(1 for a in assets if a["kind"] != "copy")
    await refund(uid, len(plan) - images_ok, "Refund for failed renders", cid)
    await studio.finish_job(job, assets, err)
    await db.campaigns.update_one({"id": cid}, {"$set": {"status": "ready" if assets else "failed", "error": err, "step": 9, "progress": {"done": total, "total": total}, "updated_at": now()}})


_tasks: set = set()


@router.post("/campaigns/{cid}/generate", response_model=Campaign)
async def generate_campaign(cid: str, member: dict = Depends(current_member)):
    uid = member["user_id"]
    rate_limit(uid)
    c = await own_campaign(cid, uid)
    if c["status"] == "generating":
        raise HTTPException(status_code=409, detail="This campaign is already generating")
    await own_product(c.get("product_id"), uid)
    q = c.get("quantities") or {}
    images = sum(int(q.get(k, 0)) for k in QTY_SPECS)
    if images + sum(int(q.get(k, 0)) for k in COPY_QTY) == 0:
        raise HTTPException(status_code=422, detail="Select at least one deliverable")
    if images > 30:
        raise HTTPException(status_code=422, detail="At most 30 images per campaign")
    res = await db.campaigns.update_one({"id": cid, "status": {"$ne": "generating"}}, {"$set": {"status": "generating", "progress": {"done": 0, "total": images}, "updated_at": now()}})
    if not res.modified_count:
        raise HTTPException(status_code=409, detail="This campaign is already generating")
    try:
        await charge(uid, images, "Campaign generation", cid)
    except HTTPException:
        await db.campaigns.update_one({"id": cid}, {"$set": {"status": "draft"}})
        raise
    t = asyncio.create_task(_run_campaign(member, cid))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return campaign_out({**c, "status": "generating"})


@router.get("/campaigns/{cid}/download")
async def download_zip(cid: str, format: str = Query("png", pattern="^(png|jpeg|webp)$"), member: dict = Depends(current_member)):
    c = await own_campaign(cid, member["user_id"])
    docs = await db.assets.find({"campaign_id": cid, "user_id": member["user_id"]}, {"_id": 0}).sort("created_at", 1).to_list(500)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        copy_lines = []
        for i, a in enumerate(docs, 1):
            if a["kind"] == "copy":
                copy_lines.append(f"## {a['title']}\n\n{a.get('text') or ''}\n")
                continue
            got = await files.load(a["file_id"], member["user_id"])
            if not got:
                continue
            data = got[0]
            if not got[1].endswith(format):
                from PIL import Image
                data = engine.encode(Image.open(io.BytesIO(data)).convert("RGB" if format == "jpeg" else "RGBA"), format)[0]
            safe = "".join(ch if ch.isalnum() else "-" for ch in a["title"]).strip("-")[:50]
            z.writestr(f"{a['kind']}/{i:02d}-{safe}.{'jpg' if format == 'jpeg' else format}", data)
        if copy_lines:
            z.writestr("marketing-copy.md", "\n".join(copy_lines))
    await db.assets.update_many({"campaign_id": cid, "user_id": member["user_id"]}, {"$inc": {"downloads": 1}})
    await db.analytics_events.insert_one({"type": "download_zip", "user_id": member["user_id"], "campaign_id": cid, "at": now()})
    name = "".join(ch if ch.isalnum() else "-" for ch in c["title"])[:60]
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})


# ------------------------------------------------------------------ assets
async def own_asset(aid: str, uid: str) -> dict:
    a = await db.assets.find_one({"id": aid, "user_id": uid}, {"_id": 0})
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found")
    return a


async def _one(a: dict, uid: str) -> dict:
    return (await _assets_out([a], uid))[0]


@router.get("/assets", response_model=list[Asset])
async def list_assets(kind: str | None = None, favourite: bool | None = None, limit: int = 60, member: dict = Depends(current_member)):
    q = {"user_id": member["user_id"]}
    if kind:
        q["kind"] = kind
    if favourite is not None:
        q["favourite"] = favourite
    docs = await db.assets.find(q, {"_id": 0}).sort("created_at", -1).to_list(min(limit, 200))
    return await _assets_out(docs, member["user_id"])


@router.patch("/assets/{aid}", response_model=Asset)
async def update_asset(aid: str, body: AssetUpdate, member: dict = Depends(current_member)):
    a = await own_asset(aid, member["user_id"])
    upd = body.model_dump(exclude_none=True)
    if "text" in upd:
        upd["lines"] = [x for x in upd["text"].split("\n\n") if x.strip()]
    await db.assets.update_one({"id": aid}, {"$set": upd})
    return await _one({**a, **upd}, member["user_id"])


async def _rerender(member, a: dict, *, params: dict, texts: dict, fmt: str, mode: str, out_format: str, bg_file_id, seed=None) -> dict:
    product = await own_product(a["product_id"], member["user_id"])
    r = await studio.render_image(member, product, kind=a["kind"], fmt=fmt, size=size_for(fmt, (a.get("width"), a.get("height")) if fmt == "custom" else None),
                                  params=params, texts=texts, mode=mode, out_format=out_format, bg_file_id=bg_file_id, seed=seed)
    return r


@router.post("/assets/{aid}/rerender", response_model=Asset)
async def rerender_asset(aid: str, body: AssetRerender, member: dict = Depends(current_member)):
    """Manual customization: reuses the stored cutout and AI background, so no new AI request is made
    unless replace_background is requested."""
    uid = member["user_id"]
    rate_limit(uid, "edit", 60)
    a = await own_asset(aid, uid)
    if a["kind"] == "copy":
        raise HTTPException(status_code=422, detail="Edit copy text directly")
    style = body.style or a["params"].get("style", "white-studio")
    base = {k: v for k, v in a["params"].items() if k not in ("interpreted",)}
    over = body.params.model_dump(exclude_none=True)
    if body.style:
        for key in ("props", "float", "background_color", "use_scene"):
            base.pop(key, None)
    elif base.get("use_scene", True) and not base.get("props"):
        # Empty default prop lists are not an explicit request for a plain background.
        base.pop("props", None)
    params = engine.build_params(style, {**{k: v for k, v in base.items() if k != "style"}, **over})
    params["prompt"] = base.get("prompt", "")
    texts = {**(a.get("texts") or {}), **(body.texts.model_dump(exclude_none=True) if body.texts else {})}
    if body.texts and body.texts.discount is None and "discount" in body.texts.model_fields_set:
        texts.pop("discount", None)
    elif body.texts and "discount" not in body.texts.model_fields_set and {"selling_price", "original_price"} & body.texts.model_fields_set:
        op, sp_ = texts.get("original_price"), texts.get("selling_price")
        texts["discount"] = round((1 - sp_ / op) * 100) if op and sp_ and op > sp_ else None
    fmt = body.format or a["format"]
    bg = None if (body.replace_background or body.style) else a.get("bg_file_id")
    mode = "ai_background" if (body.replace_background and a.get("mode") in ("ai_background", "ai_edit")) else ("quick" if not bg else a.get("mode", "quick"))
    if body.replace_background:
        await charge(uid, 1, "Background replacement", aid)
    r = await _rerender(member, a, params=params, texts=texts, fmt=fmt, mode=mode, out_format=body.out_format or a.get("out_format", "png"), bg_file_id=bg)
    old_file = a.get("file_id")
    upd = {**r, "params": params, "texts": texts, "format": fmt, "out_format": body.out_format or a.get("out_format", "png"), "updated_at": studio.now()}
    await db.assets.update_one({"id": aid}, {"$set": upd})
    await files.delete([old_file])
    await db.analytics_events.insert_one({"type": "customize", "user_id": uid, "asset_id": aid, "at": studio.now()})
    return await _one({**a, **upd}, uid)


@router.post("/assets/{aid}/regenerate", response_model=Asset)
async def regenerate_asset(aid: str, member: dict = Depends(current_member)):
    uid = member["user_id"]
    rate_limit(uid)
    a = await own_asset(aid, uid)
    async with single_flight(f"regen:{aid}"):
        if a["kind"] == "copy":
            meta = a.get("params") or {}
            facts = meta.get("facts") or facts_of(await db.products.find_one({"id": a.get("product_id"), "user_id": uid}, {"_id": 0}))
            res, prov = await copywriter.generate(facts, [a["format"]], meta.get("language", "en"), meta.get("tone", "professional"), user_id=uid, consent=bool(member.get("ai_consent")))
            lines = res.get(a["format"], [])
            upd = {"lines": lines, "text": "\n\n".join(lines), "provider": {"provider": prov["provider"], "model": prov["model"], "ai_used": prov["provider"].startswith("groq"), "calls": [prov["outcome"]], "notes": []}}
        else:
            await charge(uid, 1, "Regenerate asset", aid)
            params = dict(a["params"])
            params["offset_x"] = random.choice([-6, -3, 0, 3, 6])
            try:
                upd = await _rerender(member, a, params=params, texts=a.get("texts") or {}, fmt=a["format"], mode=a.get("mode", "quick"), out_format=a.get("out_format", "png"), bg_file_id=None)
            except Exception:
                await refund(uid, 1, "Refund for failed regenerate", aid)
                raise
            await files.delete([a.get("file_id")])
            upd["params"] = params
        upd["regenerations"] = int(a.get("regenerations", 0)) + 1
        await db.assets.update_one({"id": aid}, {"$set": upd})
        await db.analytics_events.insert_one({"type": "regenerate", "user_id": uid, "asset_id": aid, "kind": a["kind"], "at": studio.now()})
    return await _one({**a, **upd}, uid)


@router.post("/assets/{aid}/duplicate", response_model=Asset)
async def duplicate_asset(aid: str, member: dict = Depends(current_member)):
    a = await own_asset(aid, member["user_id"])
    new = dict(a)
    new.update(id=str(uuid.uuid4()), title=a["title"] + " (copy)", created_at=studio.now(), favourite=False)
    if a.get("file_id"):
        got = await files.load(a["file_id"], member["user_id"])
        new["file_id"] = await files.save(member["user_id"], got[0], got[1], a["kind"])
    await db.assets.insert_one(dict(new))
    return await _one(new, member["user_id"])


@router.delete("/assets/{aid}", response_model=Ok)
async def delete_asset(aid: str, member: dict = Depends(current_member)):
    a = await own_asset(aid, member["user_id"])
    await db.assets.delete_one({"id": aid, "user_id": member["user_id"]})
    await files.delete([a.get("file_id")])
    return Ok(id=aid)


@router.get("/assets/{aid}/download")
async def download_asset(aid: str, format: str = Query("png", pattern="^(png|jpeg|webp|txt)$"), member: dict = Depends(current_member)):
    a = await own_asset(aid, member["user_id"])
    await db.assets.update_one({"id": aid}, {"$inc": {"downloads": 1}})
    await db.analytics_events.insert_one({"type": "download", "user_id": member["user_id"], "asset_id": aid, "at": studio.now()})
    if a["kind"] == "copy":
        return Response((a.get("text") or "").encode(), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{a["format"]}.txt"'})
    got = await files.load(a["file_id"], member["user_id"])
    from PIL import Image
    data, mime = engine.encode(Image.open(io.BytesIO(got[0])).convert("RGB" if format == "jpeg" else "RGBA"), format)
    ext = "jpg" if format == "jpeg" else format
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="piqpromo-{a["kind"]}-{aid[:8]}.{ext}"'})
