"""Marketing copy: Groq when available (and consented), deterministic local writer otherwise.
Never invents prices, discounts or product claims — only customer-supplied facts are used."""
from __future__ import annotations

import re

from lib import providers

COPY_TYPES = {
    "headlines": "3 short marketing headlines (max 8 words each)",
    "ad_copy": "2 advertisement copy paragraphs (2-3 sentences)",
    "taglines": "3 taglines (max 6 words)",
    "instagram_captions": "3 Instagram captions with line breaks and 1-2 emoji",
    "hashtags": "15 relevant hashtags",
    "whatsapp_messages": "2 short WhatsApp promotional messages",
    "product_descriptions": "1 product description (80-120 words)",
    "listing_titles": "3 e-commerce listing titles (max 120 chars)",
    "seo_descriptions": "2 SEO meta descriptions (max 155 chars)",
    "emails": "1 promotional email with 'Subject:' line then body",
}
LANGS = {"en": "English", "hi": "Hindi (Devanagari script)", "hinglish": "Hinglish (Hindi in Latin script mixed with English)"}
TONES = ["professional", "luxury", "friendly", "persuasive", "premium", "informative"]


def _facts(f: dict) -> dict:
    f = {**f, "category": None if (f.get("category") or "").lower() == "other" else f.get("category")}
    keep = ["product_name", "brand", "category", "colors", "material", "packaging", "benefits", "original_price", "selling_price", "discount", "objective", "offer", "audience", "website", "cta", "description"]
    return {k: f[k] for k in keep if f.get(k) not in (None, "", [])}


async def generate(facts: dict, types: list[str], language: str = "en", tone: str = "professional", *, user_id, consent, extra: str = "") -> tuple[dict[str, list[str]], dict]:
    types = [t for t in types if t in COPY_TYPES] or ["headlines"]
    language = language if language in LANGS else "en"
    tone = tone if tone in TONES else "professional"
    f = _facts(facts)
    spec = "\n".join(f'- "{t}": {COPY_TYPES[t]}' for t in types)
    system = ("You are a senior e-commerce copywriter. Use ONLY the facts given. Never invent prices, discounts, "
              "certifications, ingredients, statistics or claims not present in the facts. If a price/discount is not given, do not mention one. "
              "All prices are in Indian Rupees: always write them with the ₹ symbol, never $. "
              "Return a JSON object whose keys are exactly the requested types and whose values are arrays of strings.")
    user = f"Facts: {f}\nLanguage: {LANGS[language]}\nTone: {tone}\n{('Extra instructions: ' + extra) if extra else ''}\nRequested types:\n{spec}"
    data, outcome = await providers.groq_chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                              kind="text", user_id=user_id, consent=consent, purpose="copy")
    result: dict[str, list[str]] = {}
    if data:
        for t in types:
            v = data.get(t)
            if isinstance(v, str):
                v = [v]
            if isinstance(v, list) and v:
                result[t] = [str(x).strip() for x in v if str(x).strip()]
        result = {t: _guard(v, f) for t, v in result.items()}
    missing = [t for t in types if t not in result]
    for t in missing:
        result[t] = local_copy(t, f, language, tone)
    provider = "groq" if data and not missing else ("groq+local" if data else "local")
    return result, {"provider": provider, "model": outcome.model if data else "local-templates", "outcome": outcome.as_dict()}


_PRICE_RE = re.compile(r"(₹|rs\.?|inr|\$|€|£)\s?\d[\d,]*(\.\d+)?|\d+\s?%\s?(off|discount)", re.I)


def _guard(lines: list[str], f: dict) -> list[str]:
    """Drop any line mentioning a price or discount the customer did not provide."""
    allowed = {str(int(float(f[k]))) for k in ("original_price", "selling_price") if f.get(k) not in (None, "")}
    if f.get("discount"):
        allowed.add(str(f["discount"]).rstrip("%"))
    out = []
    lines = [re.sub(r"(?:\$|USD\s?|Rs\.?\s?)(?=\d)", "₹", ln) for ln in lines]
    for line in lines:
        bad = False
        for m in _PRICE_RE.finditer(line):
            nums = re.findall(r"\d[\d,]*", m.group(0))
            if not any(n.replace(",", "") in allowed for n in nums):
                bad = True
        if not bad:
            out.append(line)
    return out or lines[:0]


def _name(f):
    return f.get("product_name") or f.get("category") or "our product"


def local_copy(t: str, f: dict, language: str, tone: str) -> list[str]:
    name, brand = _name(f), f.get("brand") or ""
    full = f"{brand} {name}".strip()
    benefits = [b for b in (f.get("benefits") or []) if b]
    b1 = benefits[0] if benefits else ""
    price = ""
    if f.get("selling_price"):
        price = f"₹{float(f['selling_price']):,.0f}"
    disc = f"{str(f['discount']).rstrip('%')}% off" if f.get("discount") else ""
    adj = {"luxury": "Luxurious", "premium": "Premium", "friendly": "Lovable", "persuasive": "Irresistible", "informative": "Thoughtfully made", "professional": "Beautifully crafted"}[tone]
    cta = f.get("cta") or "Shop now"
    if language == "hi":
        lines = {
            "headlines": [f"पेश है {full}", f"{full} — हर दिन के लिए खास", f"अब अपनाइए {name}"],
            "taglines": [f"{brand or name} के साथ हर पल खास", "आपकी पसंद, आपका अंदाज़", "सादगी में खूबसूरती"],
            "ad_copy": [f"{full} अब उपलब्ध है।" + (f" {b1}।" if b1 else "") + (f" कीमत सिर्फ {price}।" if price else "") + (f" {disc}!" if disc else "") + " आज ही ऑर्डर करें।"],
            "instagram_captions": [f"✨ पेश है {full}\n" + (f"{b1}\n" if b1 else "") + "आज ही ऑर्डर करें 🛍️"],
            "whatsapp_messages": [f"नमस्ते! 🙏 {full} अब उपलब्ध है।" + (f" कीमत: {price}।" if price else "") + (f" {disc}।" if disc else "") + " ऑर्डर के लिए जवाब दें।"],
            "product_descriptions": [f"{full}" + (f" — {', '.join(benefits)}।" if benefits else "।") + (f" सामग्री: {f['material']}।" if f.get("material") else "") + " रोज़मर्रा के उपयोग के लिए बेहतरीन विकल्प।"],
            "listing_titles": [f"{full}" + (f" | {f.get('category')}" if f.get("category") else "")],
            "seo_descriptions": [f"{full} ऑनलाइन खरीदें।" + (f" {b1}।" if b1 else "")],
            "emails": [f"Subject: पेश है {full}\n\nनमस्ते,\n\n{full} अब उपलब्ध है।" + (f" {b1}।" if b1 else "") + (f" कीमत: {price}।" if price else "") + "\n\nधन्यवाद,\n" + (brand or "टीम")],
        }
    elif language == "hinglish":
        lines = {
            "headlines": [f"Naya {full} aa gaya hai!", f"{full} — har din ke liye perfect", f"Apna {name} aaj hi lo"],
            "taglines": [f"{brand or name}, bas aapke liye", "Style bhi, quality bhi", "Simple. Sundar. Aapka."],
            "ad_copy": [f"Introducing {full}." + (f" {b1}." if b1 else "") + (f" Sirf {price} mein." if price else "") + (f" {disc}!" if disc else "") + f" {cta}!"],
            "instagram_captions": [f"✨ Naya {full} aa gaya!\n" + (f"{b1}\n" if b1 else "") + "DM karo ya link in bio 🛍️"],
            "whatsapp_messages": [f"Hi! 👋 {full} ab available hai." + (f" Price: {price}." if price else "") + (f" {disc}." if disc else "") + " Order ke liye reply karein."],
            "product_descriptions": [f"{full}" + (f" — {', '.join(benefits)}." if benefits else ".") + (f" Material: {f['material']}." if f.get("material") else "") + " Daily use ke liye ek perfect choice."],
            "listing_titles": [f"{full}" + (f" | {f.get('category')}" if f.get("category") else "")],
            "seo_descriptions": [f"{full} online kharidein." + (f" {b1}." if b1 else "")],
            "emails": [f"Subject: Naya {full} aa gaya!\n\nHi,\n\n{full} ab available hai." + (f" {b1}." if b1 else "") + (f" Price: {price}." if price else "") + "\n\nThanks,\n" + (brand or "Team")],
        }
    else:
        lines = {
            "headlines": [f"Meet the {full}", f"{adj}. Made for every day.", f"Your new favourite {f.get('category') or name}"],
            "taglines": [f"{adj} by design", "Made to be noticed", f"Everyday {name}, elevated"],
            "ad_copy": [f"Introducing the {full}." + (f" {b1}." if b1 else "") + (f" Now {price}." if price else "") + (f" Enjoy {disc}." if disc else "") + f" {cta}.",
                        f"{adj} and made to stand out — the {full}" + (f" with {', '.join(benefits[:2])}" if benefits else "") + f". {cta}."],
            "instagram_captions": [f"✨ Say hello to the {full}.\n\n" + (f"{b1}.\n\n" if b1 else "") + f"{cta} — link in bio 🛍️",
                                   f"New on the shelf: {full} 💜\n" + (f"Now {price}" + (f" · {disc}" if disc else "") if price else "Tap to discover.")],
            "hashtags": [" ".join("#" + re.sub(r"[^A-Za-z0-9]", "", w) for w in [brand, name, f.get("category") or "", "newarrival", "shoponline", "productphotography", "madeinindia", "instashop", "shopsmall", "trending"] if re.sub(r"[^A-Za-z0-9]", "", w))],
            "whatsapp_messages": [f"Hi! 👋 The {full} is now available." + (f" Price: {price}." if price else "") + (f" {disc}." if disc else "") + " Reply to this message to order."],
            "product_descriptions": [f"The {full}" + (f" in {', '.join(f['colors'][:2])}" if isinstance(f.get("colors"), list) and f.get("colors") else "") + "." + (f" {'. '.join(benefits)}." if benefits else "") + (f" Material: {f['material']}." if f.get("material") else "") + (f" Packaging: {f['packaging']}." if f.get("packaging") else "") + " A thoughtful choice for everyday use."],
            "listing_titles": [f"{full}" + (f" – {f.get('category')}" if f.get("category") else "") + (f" – {f.get('material')}" if f.get("material") else "")],
            "seo_descriptions": [f"Shop the {full} online." + (f" {b1}." if b1 else "") + (f" Now {price}." if price else "")],
            "emails": [f"Subject: Introducing the {full}\n\nHi there,\n\nWe're excited to share the {full}." + (f" {b1}." if b1 else "") + (f" It's available now for {price}." if price else "") + (f" Enjoy {disc}." if disc else "") + f"\n\n{cta}.\n\nWarm regards,\n{brand or 'The team'}"],
        }
    if t == "hashtags" and language != "en":
        return local_copy("hashtags", f, "en", tone)
    return lines.get(t, [full])


async def analyze_product(image_jpeg: bytes, colors: list[str], *, user_id, consent) -> tuple[dict, dict]:
    prompt = ("Analyze this product photo. Return JSON with keys: product_name (short, from visible label if readable, else generic), "
              "category (one of: perfume, skincare, cosmetics, shoes, apparel, electronics, jewellery, bottle, food, home, other), brand (only if clearly visible, else empty), "
              "colors (array of colour names), packaging, material, suggested_styles (array of 3 from: white-studio, modern-luxury, clean-minimal, natural-botanicals, cinematic, water-splash, floating-product, pastel-aesthetic, dark-premium, modern-technology, festive-collection, marble-studio, lifestyle, fashion-editorial). Do not guess unreadable text.")
    data, o = await providers.groq_vision(image_jpeg, prompt, user_id=user_id, consent=consent)
    if data:
        data["hex_colors"] = colors
        return data, {"provider": "groq", "model": o.model, "outcome": o.as_dict()}
    return {"product_name": "", "category": "other", "brand": "", "colors": [], "hex_colors": colors, "packaging": "", "material": "",
            "suggested_styles": ["white-studio", "clean-minimal", "modern-luxury"]}, {"provider": "local", "model": "colour-analysis", "outcome": o.as_dict()}
