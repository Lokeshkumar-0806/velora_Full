"""Pydantic v2 request/response models (mirrored by frontend/src/lib/types.ts)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_float = float

Mode = Literal["quick", "ai_background", "ai_edit"]
OutFormat = Literal["png", "jpeg", "webp"]


class Loose(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Me(Loose):
    user_id: str
    email: str = ""
    name: str = ""
    role: str
    credits: int = 0
    ai_consent: bool = False


class MeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=80)
    ai_consent: Optional[bool] = None


class ProviderReport(Loose):
    provider: str = "local"
    model: str = ""
    ai_used: bool = False
    mode: Optional[str] = None
    notes: list[str] = []
    fallback: bool = False
    identity_score: Optional[float] = None
    copy_provider: Optional[str] = None
    calls: list[Optional[dict]] = []


class Product(Loose):
    id: str
    name: str = ""
    category: str = "other"
    brand: str = ""
    colors: list[str] = []
    hex_colors: list[str] = []
    packaging: str = ""
    material: str = ""
    original_price: Optional[float] = None
    selling_price: Optional[float] = None
    benefits: list[str] = []
    suggested_styles: list[str] = []
    original_url: str = ""
    cutout_url: str = ""
    cutout_box: Optional[list[int]] = None
    analysis_provider: str = "local"
    created_at: datetime


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=40)
    brand: Optional[str] = Field(default=None, max_length=80)
    colors: Optional[list[str]] = None
    packaging: Optional[str] = Field(default=None, max_length=120)
    material: Optional[str] = Field(default=None, max_length=120)
    original_price: Optional[float] = Field(default=None, ge=0)
    selling_price: Optional[float] = Field(default=None, ge=0)
    benefits: Optional[list[str]] = None


class Asset(Loose):
    id: str
    campaign_id: Optional[str] = None
    product_id: Optional[str] = None
    kind: str
    format: str
    title: str = ""
    url: Optional[str] = None
    original_url: Optional[str] = None
    compare_url: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    text: Optional[str] = None
    favourite: bool = False
    mode: Optional[str] = None
    out_format: Optional[str] = None
    params: dict[str, Any] = {}
    texts: dict[str, Any] = {}
    provider: ProviderReport = ProviderReport()
    created_at: datetime


class Campaign(Loose):
    id: str
    title: str
    type: str = "full"
    status: str = "draft"
    product_id: Optional[str] = None
    product_name: str = ""
    cover_url: Optional[str] = None
    objective: str = ""
    style: str = "white-studio"
    mode: str = "quick"
    theme: dict[str, Any] = {}
    brief: dict[str, Any] = {}
    quantities: dict[str, int] = {}
    texts: dict[str, Any] = {}
    progress: dict[str, int] = {}
    step: int = 1
    error: Optional[str] = None
    asset_count: int = 0
    created_at: datetime
    updated_at: datetime


class CampaignDetail(Campaign):
    assets: list[Asset] = []


class AdTexts(BaseModel):
    brand: Optional[str] = Field(default=None, max_length=60)
    headline: Optional[str] = Field(default=None, max_length=120)
    tagline: Optional[str] = Field(default=None, max_length=160)
    benefits: list[str] = Field(default=[], max_length=5)
    original_price: Optional[float] = Field(default=None, ge=0)
    selling_price: Optional[float] = Field(default=None, ge=0)
    discount: Optional[float] = Field(default=None, ge=0, le=95)
    currency: str = Field(default="₹", max_length=3)
    cta: Optional[str] = Field(default=None, max_length=40)
    website: Optional[str] = Field(default=None, max_length=80)
    badge: Optional[str] = Field(default=None, max_length=30)
    logo_file_id: Optional[str] = None
    font: Optional[Literal["jakarta", "inter", "playfair"]] = None
    accent_color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    text_color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class SceneParams(BaseModel):
    background_color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    light_direction: Optional[Literal["front", "left", "right", "top", "back"]] = None
    light_intensity: Optional[_float] = Field(default=None, ge=0.5, le=1.5)
    product_size: Optional[_float] = Field(default=None, ge=20, le=95)
    position: Optional[Literal["left", "center", "right"]] = None
    offset_x: Optional[_float] = Field(default=None, ge=-30, le=30)
    offset_y: Optional[_float] = Field(default=None, ge=-30, le=30)
    shadow: Optional[_float] = Field(default=None, ge=0, le=1)
    reflection: Optional[bool] = None
    blur: Optional[_float] = Field(default=None, ge=0, le=20)
    props: Optional[list[str]] = None
    float: Optional[bool] = None


class PhotoshootRequest(BaseModel):
    product_id: str
    style: str = "white-studio"
    mode: Mode = "quick"
    prompt: Optional[str] = Field(default=None, max_length=500)
    params: SceneParams = SceneParams()
    formats: list[str] = Field(default=["square"], min_length=1, max_length=5)
    custom_size: Optional[tuple[int, int]] = None
    quantity: int = Field(default=1, ge=1, le=4)
    out_format: OutFormat = "png"
    request_id: Optional[str] = None


class AdRequest(BaseModel):
    product_id: str
    kind: Literal["ad", "banner"] = "ad"
    ad_type: str = "product-launch"
    objective: Optional[str] = Field(default=None, max_length=120)
    language: Literal["en", "hi", "hinglish"] = "en"
    style: str = "white-studio"
    mode: Mode = "quick"
    prompt: Optional[str] = Field(default=None, max_length=500)
    params: SceneParams = SceneParams()
    texts: AdTexts = AdTexts()
    auto_copy: bool = True
    formats: list[str] = Field(default=["portrait"], min_length=1, max_length=8)
    custom_size: Optional[tuple[int, int]] = None
    out_format: OutFormat = "png"
    request_id: Optional[str] = None


class CopyRequest(BaseModel):
    product_id: Optional[str] = None
    facts: dict[str, Any] = {}
    types: list[str] = Field(default=["headlines"], min_length=1)
    language: Literal["en", "hi", "hinglish"] = "en"
    tone: str = "professional"
    instructions: Optional[str] = Field(default=None, max_length=500)
    campaign_id: Optional[str] = None


class CopyResult(BaseModel):
    campaign_id: str
    provider: str
    model: str
    results: dict[str, list[str]]
    asset_ids: dict[str, str]


class CampaignCreate(BaseModel):
    title: str = Field(default="Untitled campaign", max_length=120)
    type: Literal["full", "custom"] = "full"
    product_id: Optional[str] = None


class CampaignUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=120)
    product_id: Optional[str] = None
    objective: Optional[str] = Field(default=None, max_length=60)
    style: Optional[str] = None
    mode: Optional[Mode] = None
    theme: Optional[dict[str, Any]] = None
    brief: Optional[dict[str, Any]] = None
    quantities: Optional[dict[str, int]] = None
    texts: Optional[AdTexts] = None
    step: Optional[int] = Field(default=None, ge=1, le=9)


class AssetUpdate(BaseModel):
    favourite: Optional[bool] = None
    title: Optional[str] = Field(default=None, max_length=120)
    text: Optional[str] = Field(default=None, max_length=8000)


class AssetRerender(BaseModel):
    params: SceneParams = SceneParams()
    texts: Optional[AdTexts] = None
    format: Optional[str] = None
    style: Optional[str] = None
    replace_background: bool = False
    out_format: Optional[OutFormat] = None


class FeedbackCreate(BaseModel):
    campaign_id: Optional[str] = None
    asset_id: Optional[str] = None
    rating: int = Field(ge=1, le=5)
    problems: list[Literal["product_accuracy", "background_quality", "product_placement", "lighting", "shadows", "ad_design", "marketing_copy", "speed"]] = []
    comment: Optional[str] = Field(default=None, max_length=1000)


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    message: str = Field(min_length=5, max_length=2000)


class Ok(BaseModel):
    ok: bool = True
    id: Optional[str] = None


class RoleUpdate(BaseModel):
    role: str


class CreditGrant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: int = Field(strict=True, ge=1, le=1_000_000)
    request_id: str = Field(pattern=r"^[a-zA-Z0-9.-]{8,80}$")


class ProviderCap(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shared: int = Field(strict=True, ge=0, le=1000000)
    member: int = Field(strict=True, ge=0, le=1000000)


class DailyLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    groq: ProviderCap
    cloudflare: ProviderCap
