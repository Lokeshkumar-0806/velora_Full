"""Piqpromo engine and API tests."""
import asyncio
import io
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import engine, copywriter, providers  # noqa: E402

FIX = Path(__file__).resolve().parents[2] / "tests/fixtures/products"
PRODUCTS = ["perfume", "skincare", "shoe", "headphones", "watch", "bottle"]


def _raw(name):
    return (FIX / f"{name}.jpg").read_bytes()


@pytest.fixture(scope="module")
def cutouts():
    return {n: engine.remove_background(engine.validate_image(_raw(n))) for n in PRODUCTS}


# ---------------- uploads / validation
def test_rejects_non_image():
    with pytest.raises(engine.ImageValidationError):
        engine.validate_image(b"not an image at all")


def test_rejects_oversize_file():
    with pytest.raises(engine.ImageValidationError):
        engine.validate_image(b"0" * (engine.MAX_UPLOAD_BYTES + 1))


def test_rejects_tiny_dimensions():
    buf = io.BytesIO()
    Image.new("RGB", (20, 20)).save(buf, "PNG")
    with pytest.raises(engine.ImageValidationError):
        engine.validate_image(buf.getvalue())


def test_rejects_unsupported_format():
    buf = io.BytesIO()
    Image.new("RGB", (200, 200)).save(buf, "GIF")
    with pytest.raises(engine.ImageValidationError):
        engine.validate_image(buf.getvalue())


def test_transparent_png_keeps_alpha():
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    im.paste((200, 30, 30, 255), (100, 80, 200, 260))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    cut = engine.remove_background(engine.validate_image(buf.getvalue()))
    assert cut.size == (100, 180)


# ---------------- background removal / preservation
@pytest.mark.parametrize("name", PRODUCTS)
def test_background_removal_real_products(cutouts, name):
    c = cutouts[name]
    a = np.array(c.getchannel("A"))
    assert c.mode == "RGBA" and (a > 128).mean() > 0.2, "product should fill a good part of the cropped cutout"


@pytest.mark.parametrize("name", PRODUCTS)
def test_product_pixels_preserved(cutouts, name):
    """The placed product must be the original pixels (identity score ~1 against itself)."""
    c = cutouts[name]
    img, box = engine.compose_scene(c, engine.build_params("white-studio", {"shadow": 0, "reflection": False}), (800, 800))
    assert engine.identity_score(c, img, box, (800, 800)) > 0.85


# ---------------- prompt interpretation
def test_prompt_lilac_no_props_overrides_template():
    p = engine.build_params("natural-botanicals", {}, "Minimal soft lilac studio, no props")
    assert p["props"] == []
    r, g, b = engine.hex_to_rgb(p["background_color"])
    assert b > g and r > g, "lilac tone expected, not the botanical green"


def test_prompt_parses_lighting_reflection_shadow():
    p = engine.interpret_prompt("light from the left, glossy reflection, no shadows, product on the right")
    assert p["light_direction"] == "left" and p["reflection"] is True and p["shadow"] == 0.0 and p["position"] == "right"


def test_prompt_negation_excludes_colour():
    p = engine.interpret_prompt("white background, no green leaves")
    assert p["background_color"] == "#FFFFFF" and "#86C49B" not in p["requested_colors"]


# ---------------- placement / shadows
def test_product_placement_positions(cutouts):
    c = cutouts["perfume"]
    xs = {}
    for pos in ("left", "center", "right"):
        _, box = engine.compose_scene(c, engine.build_params("white-studio", {"position": pos}), (1000, 1000))
        xs[pos] = (box[0] + box[2]) / 2
    assert xs["left"] < xs["center"] < xs["right"]


def test_contact_shadow_under_product(cutouts):
    c = cutouts["bottle"]
    with_s, box = engine.compose_scene(c, engine.build_params("white-studio", {"shadow": 1.0}), (800, 800))
    no_s, _ = engine.compose_scene(c, engine.build_params("white-studio", {"shadow": 0.0}), (800, 800))
    y = min(799, box[3] + 4)
    region = (box[0], y - 2, box[2], min(800, y + 6))
    a = np.array(with_s.crop(region)).mean()
    b = np.array(no_s.crop(region)).mean()
    assert a < b - 3, "shadow should darken the floor just below the product base"


def test_directional_shadow_shifts_with_light(cutouts):
    c = cutouts["bottle"]
    left, box = engine.compose_scene(c, engine.build_params("white-studio", {"light_direction": "left", "shadow": 1}), (800, 800))
    right, _ = engine.compose_scene(c, engine.build_params("white-studio", {"light_direction": "right", "shadow": 1}), (800, 800))
    band = (0, box[3], 800, min(800, box[3] + 60))
    lw = np.array(left.convert("L").crop(band)).astype(float)
    rw = np.array(right.convert("L").crop(band)).astype(float)
    cx = int((box[0] + box[2]) / 2)
    assert lw[:, cx:].mean() < lw[:, :cx].mean() or rw[:, :cx].mean() < rw[:, cx:].mean()


# ---------------- ads: prices are exactly what the customer gave
def test_ad_renders_with_exact_prices(cutouts):
    img = engine.render_ad(cutouts["perfume"], engine.build_params("pastel-aesthetic"), (1080, 1350),
                           {"brand": "Aurora", "headline": "A very long headline that must wrap onto multiple lines nicely", "selling_price": 1499, "original_price": 1999, "discount": 25, "cta": "Shop now"})
    assert img.size == (1080, 1350)
    assert engine.money(1499) == "₹1,499" and engine.money(19.5, "$") == "$19.50"


def test_fit_text_shrinks_to_box():
    from PIL import ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f, lines, lh = engine.fit_text(d, "An extremely long headline " * 4, "jakarta", 800, 400, 200, 80)
    assert len(lines) <= 3 and lh * len(lines) <= 200 + lh and f.size < 80


def test_contrast_ratio():
    assert engine.contrast_ratio((0, 0, 0), (255, 255, 255)) > 20
    assert engine.contrast_ratio((120, 120, 120), (130, 130, 130)) < 1.5


# ---------------- marketing content never invents prices
def test_copy_guard_drops_invented_prices():
    out = copywriter._guard(["Now only ₹499!", "Feel fresh every day", "Get 50% off today"], {"product_name": "Serum"})
    assert out == ["Feel fresh every day"]


def test_copy_guard_keeps_given_prices():
    out = copywriter._guard(["Now ₹1,499", "Save 25% off"], {"selling_price": 1499, "discount": 25})
    assert len(out) == 2


def test_local_copy_languages():
    f = {"product_name": "Rose Serum", "brand": "Dew Lab"}
    for lang in ("en", "hi", "hinglish"):
        lines = copywriter.local_copy("headlines", f, lang, "friendly")
        assert lines and all("₹" not in l for l in lines)


# ---------------- free provider limits / local fallback
def test_provider_gate_without_consent_or_keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "x")
    assert asyncio.run(providers._gate("groq", consent=False)) == "no_consent"
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    assert asyncio.run(providers._gate("cloudflare", consent=True)) == "not_configured"
    assert asyncio.run(providers._gate("fal", consent=True)) == "provider_disabled"


def test_free_limit_blocks(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("GROQ_DAILY_LIMIT", "0")
    assert asyncio.run(providers._gate("groq", consent=True)) == "free_limit_reached"


def test_copy_falls_back_to_local_without_consent():
    res, meta = asyncio.run(copywriter.generate({"product_name": "Serum"}, ["headlines"], "en", "premium", user_id=None, consent=False))
    assert meta["provider"] == "local" and res["headlines"]


# ---------------- API (auth, isolation, persistence, campaign, zip)
@pytest.fixture(scope="module")
def tokens():
    pair = (os.getenv("TEST_FIREBASE_TOKEN_A"), os.getenv("TEST_FIREBASE_TOKEN_B"))
    if not all(pair) or pair[0] == pair[1]:
        pytest.skip("Two distinct Firebase test ID tokens required")
    return pair


def test_api_requires_auth(client):
    assert client.get("/me").status_code == 401
    assert client.get("/campaigns").status_code == 401


def test_api_end_to_end_and_isolation(client, tokens):
    ha, hb = {"Authorization": f"Bearer {tokens[0]}"}, {"Authorization": f"Bearer {tokens[1]}"}
    r = client.post("/products", headers=ha, files=[("images", ("watch.jpg", _raw("watch"), "image/jpeg"))], timeout=120)
    assert r.status_code == 200, r.text
    pid = r.json()[0]["id"]
    r = client.post("/studio/ad", headers=ha, json={"product_id": pid, "texts": {"brand": "Hour", "selling_price": 2499, "original_price": 2999}, "formats": ["portrait", "square"]}, timeout=120)
    assert r.status_code == 200, r.text
    camp = r.json()
    assert camp["status"] == "ready" and len(camp["assets"]) == 2
    assert all(a["texts"]["selling_price"] == 2499 and a["texts"]["discount"] == 17 for a in camp["assets"])
    assert all(a["provider"]["provider"] for a in camp["assets"])
    # persisted
    assert client.get(f"/campaigns/{camp['id']}", headers=ha).json()["asset_count"] == 2
    # other customer cannot see it
    assert client.get(f"/campaigns/{camp['id']}", headers=hb).status_code == 404
    assert client.get(f"/products/{pid}", headers=hb).status_code == 404
    assert client.delete(f"/assets/{camp['assets'][0]['id']}", headers=hb).status_code == 404
    # zip
    z = client.get(f"/campaigns/{camp['id']}/download?format=webp", headers=ha, timeout=60)
    assert z.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
    assert len(names) == 2 and all(n.endswith(".webp") for n in names)
    # admin route forbidden for members
    assert client.get("/admin/analytics", headers=ha).status_code == 403


def test_transparency_is_bson_serializable():
    from bson import BSON
    for opacity in (0, 255):
        flag = engine.has_real_alpha(Image.new("RGBA", (64, 64), (1, 2, 3, opacity)))
        assert flag is (opacity == 0)
        BSON.encode({"transparent_upload": flag})


@pytest.mark.parametrize("style", list(engine.STYLES))
def test_studio_uses_preview_scene(style):
    cutout = Image.new("RGBA", (80, 200), "green")
    params = engine.build_params(style, {"reflection": False, "shadow": 0})
    result, box = engine.compose_scene(cutout, params, (315, 315))
    with Image.open(engine.ROOT / "scenes" / f"{style}.jpg") as scene:
        assert result.getpixel((10, 10)) == scene.getpixel((10, 10))


@pytest.mark.parametrize("direction", ["left", "right", "front"])
def test_studio_protects_nearly_opaque_label(direction):
    package = Image.new("RGBA", (120, 120), (10, 60, 20, 253))
    package.paste((225, 175, 35, 252), (20, 40, 100, 80))
    params = engine.build_params("clean-minimal", {"light_direction": direction, "light_intensity": 1.5})
    for color in ("white", "black"):
        photo, box = engine.compose_scene(package, params, (300, 300), Image.new("RGB", (300, 300), color))
        actual = photo.crop(box)
        assert actual.tobytes() == package.resize(actual.size, Image.LANCZOS).convert("RGB").tobytes()
