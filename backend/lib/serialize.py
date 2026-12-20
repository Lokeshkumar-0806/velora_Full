"""Shared serializers: attach signed file URLs, strip internals."""
from __future__ import annotations

from datetime import timezone

from lib import files


def _tz(d):
    return d.replace(tzinfo=timezone.utc) if d is not None and getattr(d, "tzinfo", 1) is None else d


def product_out(p: dict) -> dict:
    return {**p, "original_url": files.sign(p["original_file_id"]) if p.get("original_file_id") else "",
            "cutout_url": files.sign(p["cutout_file_id"]) if p.get("cutout_file_id") else "", "created_at": _tz(p.get("created_at"))}


def asset_out(a: dict, product: dict | None = None) -> dict:
    prov = a.get("provider") or {}
    out = {**a, "url": files.sign(a["file_id"]) if a.get("file_id") else None, "created_at": _tz(a.get("created_at"))}
    if prov.get("original_composite_file_id"):
        out["compare_url"] = files.sign(prov["original_composite_file_id"])
    if product and product.get("original_file_id"):
        out["original_url"] = files.sign(product["original_file_id"])
    return out


def campaign_out(c: dict, cover_file: str | None = None, count: int = 0) -> dict:
    return {**c, "cover_url": files.sign(cover_file) if cover_file else None, "asset_count": count,
            "created_at": _tz(c.get("created_at")), "updated_at": _tz(c.get("updated_at"))}
