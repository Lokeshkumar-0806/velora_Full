from __future__ import annotations

import asyncio
import uuid
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from lib import copywriter, engine, files
from lib.db import db
from lib.members import current_member, rate_limit
from lib.serialize import product_out
from models.schemas import Me, MeUpdate, Ok, Product, ProductUpdate

router = APIRouter()
MAX_FILES = 6
_ingest_slot = asyncio.Semaphore(1) if os.getenv("VELORA_LOW_MEMORY") == "1" else None


@router.get("/me", response_model=Me)
async def me(member: dict = Depends(current_member)):
    return member


@router.patch("/me", response_model=Me)
async def update_me(body: MeUpdate, member: dict = Depends(current_member)):
    upd = body.model_dump(exclude_none=True)
    if upd:
        await db.users.update_one({"user_id": member["user_id"]}, {"$set": upd})
    return {**member, **upd}


@router.get("/files/{file_id}")
async def get_file(file_id: str, e: int = Query(...), s: str = Query(...)):
    if not files.verify(file_id, e, s):
        raise HTTPException(status_code=403, detail="Link expired")
    got = await files.load(file_id)
    if not got:
        raise HTTPException(status_code=404, detail="Not found")
    return Response(content=got[0], media_type=got[1], headers={"Cache-Control": "private, max-age=3600"})


async def _ingest(member: dict, raw: bytes, filename: str) -> dict:
    try:
        img = await asyncio.to_thread(engine.validate_image, raw)
    except engine.ImageValidationError as ex:
        raise HTTPException(status_code=422, detail=f"{filename}: {ex}")
    try:
        cutout = await asyncio.to_thread(engine.remove_background, img)
    except engine.ImageValidationError as ex:
        raise HTTPException(status_code=422, detail=f"{filename}: {ex}")
    colors = await asyncio.to_thread(engine.dominant_colors, cutout)
    uid = member["user_id"]
    orig = img.convert("RGBA") if engine.has_real_alpha(img) else img.convert("RGB")
    orig.thumbnail((2400, 2400))
    o_bytes, o_mime = engine.encode(orig, "png" if orig.mode == "RGBA" else "jpeg")
    c_bytes, _ = engine.encode(cutout, "png")
    original_id = await files.save(uid, o_bytes, o_mime, "original")
    cutout_id = await files.save(uid, c_bytes, "image/png", "cutout")
    analysis, meta = await copywriter.analyze_product(engine.thumb_for_ai(img), colors, user_id=uid, consent=bool(member.get("ai_consent")))
    stem = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").strip()[:60]
    doc = {"id": str(uuid.uuid4()), "user_id": uid, "name": analysis.get("product_name") or stem or "New product",
           "category": analysis.get("category") or "other", "brand": analysis.get("brand") or "",
           "colors": analysis.get("colors") or [], "hex_colors": colors, "packaging": analysis.get("packaging") or "",
           "material": analysis.get("material") or "", "suggested_styles": [s for s in analysis.get("suggested_styles", []) if s in engine.STYLES][:3] or ["white-studio", "clean-minimal", "modern-luxury"],
           "original_price": None, "selling_price": None, "benefits": [], "original_file_id": original_id, "cutout_file_id": cutout_id,
           "cutout_box": cutout.info.get("cutout_box") if orig.size == img.size else None,
           "analysis_provider": meta["provider"], "analysis_meta": meta, "transparent_upload": engine.has_real_alpha(img),
           "width": img.width, "height": img.height, "created_at": datetime.now(timezone.utc)}
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.post("/products", response_model=list[Product])
async def upload_products(images: list[UploadFile] = File(...), member: dict = Depends(current_member)):
    rate_limit(member["user_id"], "upload", 30)
    if len(images) > MAX_FILES:
        raise HTTPException(status_code=422, detail=f"Upload at most {MAX_FILES} images at once")
    out = []
    async def ingest_one(f: UploadFile):
        raw = await f.read(engine.MAX_UPLOAD_BYTES + 1)
        return product_out(await _ingest(member, raw, f.filename or "image"))

    for f in images:
        if _ingest_slot is None:
            out.append(await ingest_one(f))
        else:
            async with _ingest_slot:
                out.append(await ingest_one(f))
    await db.analytics_events.insert_one({"type": "product_upload", "user_id": member["user_id"], "count": len(out), "at": datetime.now(timezone.utc)})
    return out


@router.get("/products", response_model=list[Product])
async def list_products(member: dict = Depends(current_member)):
    docs = await db.products.find({"user_id": member["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return [product_out(p) for p in docs]


@router.get("/products/{pid}", response_model=Product)
async def get_product(pid: str, member: dict = Depends(current_member)):
    p = await db.products.find_one({"id": pid, "user_id": member["user_id"]}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    return product_out(p)


@router.patch("/products/{pid}", response_model=Product)
async def update_product(pid: str, body: ProductUpdate, member: dict = Depends(current_member)):
    upd = body.model_dump(exclude_unset=True)
    p = await db.products.find_one_and_update({"id": pid, "user_id": member["user_id"]}, {"$set": upd}, projection={"_id": 0}, return_document=True)
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    return product_out(p)


@router.post("/products/{pid}/analyze", response_model=Product)
async def reanalyze(pid: str, member: dict = Depends(current_member)):
    p = await db.products.find_one({"id": pid, "user_id": member["user_id"]}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    got = await files.load(p["original_file_id"])
    import io
    from PIL import Image
    img = Image.open(io.BytesIO(got[0]))
    analysis, meta = await copywriter.analyze_product(engine.thumb_for_ai(img), p.get("hex_colors", []), user_id=member["user_id"], consent=bool(member.get("ai_consent")))
    upd = {"analysis_provider": meta["provider"], "analysis_meta": meta}
    if meta["provider"] == "groq":
        upd.update({k: analysis.get(src) for k, src in [("name", "product_name"), ("category", "category"), ("brand", "brand"), ("colors", "colors"), ("packaging", "packaging"), ("material", "material")] if analysis.get(src)})
        upd["suggested_styles"] = [s for s in analysis.get("suggested_styles", []) if s in engine.STYLES][:3] or p["suggested_styles"]
    await db.products.update_one({"id": pid}, {"$set": upd})
    return product_out({**p, **upd})


@router.delete("/products/{pid}", response_model=Ok)
async def delete_product(pid: str, member: dict = Depends(current_member)):
    p = await db.products.find_one({"id": pid, "user_id": member["user_id"]})
    if not p:
        raise HTTPException(status_code=404, detail="Not found")
    await db.products.delete_one({"id": pid, "user_id": member["user_id"]})
    in_use = await db.assets.count_documents({"product_id": pid})
    if not in_use:  # keep files that generated assets still compare against
        await files.delete([p.get("original_file_id"), p.get("cutout_file_id")])
    return Ok(id=pid)


@router.post("/logos", response_model=dict)
async def upload_logo(image: UploadFile = File(...), member: dict = Depends(current_member)):
    raw = await image.read(engine.MAX_UPLOAD_BYTES + 1)
    try:
        img = await asyncio.to_thread(engine.validate_image, raw)
    except engine.ImageValidationError as ex:
        raise HTTPException(status_code=422, detail=str(ex))
    img.thumbnail((800, 800))
    data, mime = engine.encode(img.convert("RGBA"), "png")
    fid = await files.save(member["user_id"], data, mime, "logo")
    await db.brands.update_one({"user_id": member["user_id"]}, {"$set": {"logo_file_id": fid, "user_id": member["user_id"]}}, upsert=True)
    return {"file_id": fid, "url": files.sign(fid)}
