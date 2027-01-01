"""Piqpromo local rendering engine (Path A): validation, cutout, scene composition, ad typography."""
from __future__ import annotations

import io
import threading
import math
import os
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("U2NET_HOME", str(ROOT / "models_onnx"))
FONT_DIR = ROOT / "fonts"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 8000
MIN_SIDE = 64
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class ImageValidationError(ValueError):
    pass


def validate_image(data: bytes) -> Image.Image:
    """Validate real image content (not just extension) and safe dimensions."""
    if not data:
        raise ImageValidationError("Empty file")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageValidationError("File exceeds 10 MB limit")
    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format
        probe.verify()
    except Image.DecompressionBombError:
        raise ImageValidationError("Image pixel dimensions are too large")
    except Exception:
        raise ImageValidationError("File is not a valid image")
    if fmt not in ALLOWED_FORMATS:
        raise ImageValidationError("Only JPG, PNG and WebP images are supported")
    img = Image.open(io.BytesIO(data))
    w, h = img.size
    if w < MIN_SIDE or h < MIN_SIDE:
        raise ImageValidationError("Image is too small (minimum 64px)")
    if w > MAX_SIDE or h > MAX_SIDE or w * h > MAX_PIXELS:
        raise ImageValidationError("Image pixel dimensions are too large")
    try:
        if os.getenv("VELORA_LOW_MEMORY") == "1":
            img.draft("RGB", (1600, 1600))
            img.thumbnail((1600, 1600))
        img = ImageOps.exif_transpose(img)
        img.load()
    except (OSError, ValueError, SyntaxError) as exc:
        raise ImageValidationError("Cannot decode image. Export a fresh JPG, PNG or WebP.") from exc
    return img


# ---------------------------------------------------------------- background removal
_session = None


def _rembg_session():
    global _session
    if _session is None:
        from rembg import new_session

        _session = new_session(os.environ.get("REMBG_MODEL", "silueta"))
    return _session


_mask_lock = threading.Lock()


def _mask_input(img: Image.Image) -> Image.Image:
    """Expand compressed dark tones for segmentation only, never for the output RGB."""
    rgb = img.convert("RGB")
    sample = np.asarray(rgb.convert("L").resize((128, 128)))
    low, high = np.percentile(sample, [1, 99])
    if sample.mean() < 65 and 25 <= high - low < 120:
        return ImageOps.autocontrast(rgb, cutoff=1)
    return rgb


def _compact_mask(img: Image.Image) -> Image.Image:
    """Run the bundled Silueta network without importing the full matting stack."""
    import onnxruntime as ort
    global _session
    with _mask_lock:
        if _session is None:
            options = ort.SessionOptions()
            options.intra_op_num_threads = 1
            options.inter_op_num_threads = 1
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
            path = ROOT / "models_onnx" / "models" / "silueta" / "silueta.onnx"
            # Prepare once outside the worker heap, then release the converter.
            import subprocess
            import sys
            import tempfile
            cv2.setNumThreads(1)
            with tempfile.TemporaryDirectory() as tmp:
                model = Path(tmp) / "silueta.onnx"
                subprocess.run([sys.executable, str(ROOT / "lib" / "compact_model.py"),
                                str(path), str(model)], check=True, timeout=60)
                _session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
        x = np.asarray(_mask_input(img).resize((224, 224), Image.LANCZOS), dtype=np.float32)
        x /= max(float(x.max()), 1)
        x -= (0.485, 0.456, 0.406)
        x /= (0.229, 0.224, 0.225)
        tensor = x.transpose(2, 0, 1)[None]
        pred = _session.run([_session.get_outputs()[0].name], {_session.get_inputs()[0].name: tensor})[0][0, 0]
        mask = (pred - pred.min()) * (255 / max(float(np.ptp(pred)), 1e-8))
        return Image.fromarray(mask.clip(0, 255).astype(np.uint8)).resize(img.size, Image.LANCZOS)


def has_real_alpha(img: Image.Image) -> bool:
    if img.mode not in ("RGBA", "LA", "P"):
        return False
    a = np.array(img.convert("RGBA"))[:, :, 3]
    return bool((a < 250).mean() > 0.02)


def refine_mask(alpha: np.ndarray) -> np.ndarray:
    """Foreground mask refinement: denoise, keep the main components, fill holes, feather edges."""
    _, binm = cv2.threshold(alpha, 100, 255, cv2.THRESH_BINARY)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    binm = cv2.morphologyEx(binm, cv2.MORPH_OPEN, k)
    # strip thin protrusions (drips, table reflections) relative to the image size
    ks = max(5, int(min(alpha.shape) * 0.006)) | 1
    binm = cv2.morphologyEx(binm, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks, ks)))
    binm = cv2.morphologyEx(binm, cv2.MORPH_CLOSE, k, iterations=2)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binm)
    if n > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        keep = np.zeros_like(binm)
        biggest = areas.max()
        for i, a in enumerate(areas, start=1):
            if a >= biggest * 0.04:
                keep[labels == i] = 255
        binm = keep
    # fill only small interior holes (labels, glass highlights) — real openings like headphone bands stay open
    contours, hier = cv2.findContours(binm, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    filled = binm.copy()
    total = float((binm > 0).sum()) or 1.0
    if hier is not None:
        for i, c in enumerate(contours):
            if hier[0][i][3] != -1 and cv2.contourArea(c) < total * 0.015:
                cv2.drawContours(filled, [c], -1, 255, thickness=cv2.FILLED)
    soft = np.where(filled > 0, np.maximum(alpha, 200), 0).astype(np.uint8)
    edge = cv2.erode(filled, k) == 0  # keep the soft matte only on the boundary ring
    soft = np.where(edge & (filled > 0), alpha, soft).astype(np.uint8)
    return cv2.GaussianBlur(soft, (3, 3), 0)


def _restore_details(gray, alpha, background, rgb=None):
    """Recover connected high-contrast details on plain light studio backdrops."""
    bright = cv2.threshold(gray, background + 7, 255, cv2.THRESH_BINARY)[1]
    dark = cv2.threshold(gray, background - 55, 255, cv2.THRESH_BINARY_INV)[1]
    detail = cv2.bitwise_or(bright, dark)
    if rgb is not None and background >= 240:
        # Thin coloured frames may be nearly as bright as a white backdrop.
        saturation = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[:, :, 1]
        detail[saturation > 24] = 255
    # On light grey backdrops a pale strap can have two clear edges but
    # very little interior contrast. Include compact, fully enclosed regions.
    if background < 240:
        edges = cv2.Canny(gray, 16, 32)
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE,
                                 cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        enclosed = np.zeros_like(gray)
        for contour in contours:
            if 0.01 * gray.size < cv2.contourArea(contour) < 0.15 * gray.size:
                cv2.drawContours(enclosed, [contour], -1, 255, -1)
        solid = cv2.morphologyEx(enclosed, cv2.MORPH_OPEN,
                                 cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        detail = cv2.bitwise_or(detail, solid)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    joined = cv2.morphologyEx(cv2.bitwise_or(detail, cv2.threshold(alpha, 180, 255, cv2.THRESH_BINARY)[1]), cv2.MORPH_CLOSE, kernel)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(joined)
    overlap = np.bincount(labels[alpha > 180], minlength=n)
    keep = overlap > stats[:, cv2.CC_STAT_AREA] * 0.15
    keep[0] = False
    joined[~keep[labels]] = 0
    if cv2.countNonZero(joined) > 1.5 * cv2.countNonZero(alpha):
        return alpha
    restored = cv2.max(alpha, cv2.GaussianBlur(joined, (3, 3), 0))
    if background < 240 and rgb is not None:
        # Cast shadows on grey sweeps can be joined to a pale product.
        # Only trim uncertain neutral tones reachable from outside its edges.
        shadow = cv2.inRange(gray, background - 124, background - 12)
        shadow[(alpha >= 215) | (np.ptp(rgb[:, :, :3], axis=2) >= 13)] = 0
        boundary = cv2.morphologyEx(cv2.Canny(gray, 22, 65), cv2.MORPH_CLOSE,
                                    cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        shadow[restored < 10] = 255
        shadow[boundary > 0] = 0
        exterior = cv2.copyMakeBorder(shadow, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
        cv2.floodFill(exterior, None, (0, 0), 128)
        keep = cv2.compare(exterior[1:-1, 1:-1], 128, cv2.CMP_NE)
        # If an edge was broken, avoid removing a large part of the product.
        trimmed = cv2.min(restored, cv2.GaussianBlur(keep, (3, 3), 0))
        if cv2.countNonZero(trimmed) >= .85 * cv2.countNonZero(restored):
            return trimmed
    return restored


def _refine_openings(img, alpha):
    """Find enclosed backdrop islands; never let a colour split sever a handle."""
    scale = min(1., 448 / max(img.size))
    size = tuple(max(1, round(s * scale)) for s in img.size)
    small = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)
    if min(size) < 32 or np.count_nonzero(small < 10) < 100 or np.count_nonzero(small > 170) < 100:
        return alpha
    rgb = np.asarray(img.resize(size, Image.BILINEAR).convert("RGB"))
    labels = np.where(small < 10, 0, np.where(small < 150, 2, 3)).astype(np.uint8)
    try:
        cv2.grabCut(rgb, labels, None, None, None, 2, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return alpha
    fg = (labels & 1) * 255
    # Close only tiny breaks for detecting enclosed regions.
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    closed = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k)
    n, parts, stats, _ = cv2.connectedComponentsWithStats(255 - closed)
    remove = np.zeros(n, dtype=bool)
    area = cv2.countNonZero(fg)
    for i, (x, y, w, h, count) in enumerate(stats[1:], 1):
        if x and y and x + w < size[0] and y + h < size[1] and .018 * area < count < .65 * area:
            remove[i] = True
    holes = remove[parts].astype(np.uint8) * 255
    # Skip enclosed graphics with no colour in common with the outer backdrop.
    if cv2.countNonZero(holes):
        quant = (rgb.astype(np.int32) // 24) @ np.array([121, 11, 1], dtype=np.int32)
        hist = np.bincount(quant[small < 10], minlength=1331)
        matched = (hist[quant] >= 5) & (holes > 0)
        support = np.bincount(parts[matched], minlength=n)
        remove &= support >= stats[:, cv2.CC_STAT_AREA] * .5
        holes = remove[parts].astype(np.uint8) * 255
    clean = cv2.min(alpha, 255 - cv2.resize(holes, img.size))
    if cv2.countNonZero(clean) < .65 * cv2.countNonZero(alpha):
        return alpha
    # Reinstate confident thin details lost in morphological opening.
    detail = cv2.bitwise_and(fg, cv2.threshold(small, 70, 255, cv2.THRESH_BINARY)[1])
    return cv2.max(clean, cv2.resize(detail, img.size))


def remove_background(img: Image.Image) -> Image.Image:
    """Return a tightly-cropped RGBA cutout. Transparent PNG uploads keep their own alpha."""
    rgba = img.convert("RGBA")
    if has_real_alpha(img):
        alpha = np.array(rgba)[:, :, 3]
    else:
        work = rgba
        scale = 1.0
        if max(rgba.size) > 1600:
            scale = 1600 / max(rgba.size)
            work = rgba.resize((int(rgba.width * scale), int(rgba.height * scale)), Image.LANCZOS)
        if os.getenv("VELORA_LOW_MEMORY") == "1":
            mask = _compact_mask(work)
        else:
            from rembg import remove
            mask = remove(work.convert("RGB"), session=_rembg_session(), only_mask=True)
        mask = mask.resize(rgba.size, Image.LANCZOS) if scale != 1.0 else mask
        raw_alpha = np.array(mask.convert("L"))
        # uniform studio backdrops: drop low-confidence pixels that match the backdrop colour
        rgb = np.asarray(rgba.convert("RGB"))
        border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
        if border.std(axis=0).max() < 14:
            bgc = np.median(border, axis=0)
            # Tinted light can show through glass. Keep confident parts of
            # the silhouette even when their colour matches the backdrop.
            cutoff = 180 if bgc.min() >= 128 and np.ptp(bgc) > 22 else 235
            # Bound temporary float arrays even on large studio photos.
            for y in range(0, len(rgb), 64):
                dist = np.abs(rgb[y:y+64] - bgc).max(axis=2)
                rows = raw_alpha[y:y+64]
                rows[(dist < 22) & (rows < cutoff)] = 0
        del rgb
        alpha = _refine_openings(rgba, refine_mask(raw_alpha))
        lo, mid, hi = np.percentile(border, [10, 50, 90], axis=0)
        if alpha.size <= 4000000 and mid.min() >= 195 and np.ptp(mid) <= 6 and (hi - lo).max() <= 14:
            alpha = _restore_details(np.asarray(rgba.convert("L")), alpha, int(mid.mean()), np.asarray(rgba))
    if alpha.max() < 30:
        raise ImageValidationError("Could not detect a product in this image")
    out = rgba.copy()
    out.putalpha(Image.fromarray(alpha))
    bbox = Image.fromarray(alpha).point(lambda v: 255 if v > 20 else 0).getbbox()
    if bbox:
        out = out.crop(bbox)
        out.info["cutout_box"] = bbox
    return out


def dominant_colors(cutout: Image.Image, k: int = 3) -> list[str]:
    arr = np.array(cutout.convert("RGBA").resize((96, 96)))
    px = arr[arr[:, :, 3] > 128][:, :3].astype(np.float32)
    if len(px) < k:
        return []
    _, labels, centers = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=k)
    order = np.argsort(-counts)
    return ["#%02X%02X%02X" % tuple(int(c) for c in centers[i]) for i in order]


def product_base(cutout: Image.Image) -> tuple[int, int, int]:
    """Product base detection: (left, right, bottom_y) of the lowest solid row band."""
    a = np.array(cutout.getchannel("A"))
    rows = np.where((a > 128).sum(axis=1) > 0)[0]
    if len(rows) == 0:
        return 0, cutout.width, cutout.height
    bottom = rows[-1]
    band = a[max(0, bottom - max(3, cutout.height // 25)): bottom + 1]
    cols = np.where((band > 128).any(axis=0))[0]
    return int(cols[0]), int(cols[-1]), int(bottom)


# ---------------------------------------------------------------- styles
STYLES: dict[str, dict] = {
    "white-studio": {"name": "White Studio", "bg": ["#FFFFFF", "#ECEDF1"], "floor": "#E4E5EA", "shadow": 0.55, "reflection": False, "props": [], "prompt": "seamless pure white photography studio sweep, soft diffused light, empty"},
    "modern-luxury": {"name": "Modern Luxury", "bg": ["#EDE6DD", "#C9B8A6"], "floor": "#BFAE9C", "shadow": 0.6, "reflection": True, "props": ["pedestal"], "prompt": "elegant beige travertine pedestal in a warm luxury studio, soft window light, empty"},
    "clean-minimal": {"name": "Clean Minimal", "bg": ["#F5F5F2", "#E6E6E1"], "floor": "#DCDCD6", "shadow": 0.45, "reflection": False, "props": [], "prompt": "minimal light grey studio background with soft gradient, empty"},
    "natural-botanicals": {"name": "Natural Botanicals", "bg": ["#EEF3E8", "#CFDDC4"], "floor": "#BFD0B2", "shadow": 0.5, "reflection": False, "props": ["leaves"], "prompt": "fresh green botanical leaves and natural stone surface, soft daylight, empty center"},
    "cinematic": {"name": "Cinematic", "bg": ["#2B2F45", "#0F1222"], "floor": "#1B1F33", "shadow": 0.75, "reflection": True, "props": ["spotlight"], "prompt": "cinematic moody studio with a dramatic spotlight beam and haze, deep blue tones, empty stage"},
    "water-splash": {"name": "Water Splash", "bg": ["#E3F4FF", "#9DD3F2"], "floor": "#8CC5E6", "shadow": 0.4, "reflection": True, "props": ["bubbles"], "prompt": "fresh clear water splash and droplets on a light blue background, empty center"},
    "floating-product": {"name": "Floating Product", "bg": ["#F4F0FF", "#DCD2FA"], "floor": None, "shadow": 0.35, "reflection": False, "props": [], "float": True, "prompt": "soft lavender gradient studio void, airy, empty"},
    "pastel-aesthetic": {"name": "Pastel Aesthetic", "bg": ["#FFE9EF", "#E9E3FF"], "floor": "#F2D9E4", "shadow": 0.4, "reflection": False, "props": ["circles"], "prompt": "pastel pink and lilac aesthetic set with soft geometric shapes, empty center"},
    "dark-premium": {"name": "Dark Premium", "bg": ["#2A2A33", "#111116"], "floor": "#1E1E25", "shadow": 0.8, "reflection": True, "props": ["rimlight"], "prompt": "dark charcoal premium studio with subtle rim light, glossy floor, empty"},
    "modern-technology": {"name": "Modern Technology", "bg": ["#E8EEFF", "#B9C7F5"], "floor": "#AEBBE8", "shadow": 0.5, "reflection": True, "props": ["grid"], "prompt": "modern tech studio with cool blue light and clean geometric surfaces, empty"},
    "festive-collection": {"name": "Festive Collection", "bg": ["#FFF1E0", "#F6C98F"], "floor": "#EDBB7E", "shadow": 0.5, "reflection": False, "props": ["bokeh"], "prompt": "warm festive background with soft golden bokeh lights and marigold tones, empty center"},
    "marble-studio": {"name": "Marble Studio", "bg": ["#F7F7F7", "#E2E2E2"], "floor": "#D8D8D8", "shadow": 0.5, "reflection": True, "props": ["marble"], "prompt": "white carrara marble surface and soft grey studio wall, empty"},
    "lifestyle": {"name": "Lifestyle", "bg": ["#F3ECE3", "#D9C9B5"], "floor": "#CDB89F", "shadow": 0.55, "reflection": False, "props": ["window"], "prompt": "cozy lifestyle interior table near a sunny window with soft shadows, empty tabletop"},
    "fashion-editorial": {"name": "Fashion Editorial", "bg": ["#F2E4E1", "#D7B4AE"], "floor": "#C9A39C", "shadow": 0.6, "reflection": False, "props": ["arch"], "prompt": "fashion editorial set with a terracotta arch and bold soft shadows, empty"},
    "custom": {"name": "Custom Background", "bg": ["#F7F5FF", "#E4DCFB"], "floor": "#D8CEF5", "shadow": 0.5, "reflection": False, "props": [], "prompt": "clean studio background, empty"},
}

FORMATS = {
    "square": (1080, 1080), "portrait": (1080, 1350), "story": (1080, 1920), "landscape": (1600, 900),
    "hero-banner": (1920, 640), "promo-banner": (1200, 628), "instagram-post": (1080, 1080),
    "instagram-story": (1080, 1920), "facebook": (1200, 630), "whatsapp-status": (1080, 1920),
    "youtube-thumbnail": (1280, 720),
}

COLOR_WORDS = {
    "white": "#FFFFFF", "black": "#151515", "lilac": "#D9C7F2", "lavender": "#E2D7FA", "violet": "#8B5CF6", "purple": "#7C3AED",
    "pink": "#F9C9D9", "rose": "#F4B6C2", "blush": "#F6D5D8", "peach": "#FAD2B9", "orange": "#F59E0B", "coral": "#F88379",
    "red": "#DC2626", "beige": "#E9DCC9", "cream": "#F6EFE1", "ivory": "#FBF8EF", "brown": "#8B5E3C", "gold": "#D4AF37",
    "yellow": "#FCE38A", "mint": "#CDEFE0", "green": "#86C49B", "sage": "#B7C9A8", "olive": "#8A9A5B", "teal": "#2BB3B1",
    "blue": "#93C5FD", "navy": "#1E3A8A", "sky": "#BAE6FD", "grey": "#D4D4D8", "gray": "#D4D4D8", "silver": "#E5E7EB",
    "charcoal": "#2E2E35", "terracotta": "#D9825B", "sand": "#E8D6B5", "aqua": "#A5F3FC",
}


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def shade(h: str, f: float) -> str:
    r, g, b = hex_to_rgb(h)
    if f < 1:
        r, g, b = int(r * f), int(g * f), int(b * f)
    else:
        t = f - 1
        r, g, b = int(r + (255 - r) * t), int(g + (255 - g) * t), int(b + (255 - b) * t)
    return "#%02X%02X%02X" % (r, g, b)


# ---------------------------------------------------------------- prompt interpretation
def interpret_prompt(text: str | None) -> dict:
    """Deterministic rules turning customer instructions into structured parameters.
    Explicit instructions override template defaults later in build_params."""
    out: dict = {}
    if not text:
        return out
    t = text.lower()
    hexes = re.findall(r"#[0-9a-f]{6}\b", t)
    colors = [c for c in hexes]
    no_ctx = set(re.findall(r"(?:no|without)\s+(\w+)", t))
    for word, hx in COLOR_WORDS.items():
        if re.search(rf"\b{word}\b", t) and word not in no_ctx:
            colors.append(hx)
    if colors:
        tone = 1.0
        if re.search(r"\b(soft|pastel|light|pale)\b", t):
            tone = 1.25
        if re.search(r"\b(dark|deep|moody)\b", t):
            tone = 0.6
        base = shade(colors[0], tone) if tone != 1.0 else colors[0]
        out["background_color"] = base
        out["requested_colors"] = colors
    if re.search(r"\b(no|without)\s+(props|decor|decorations|objects|leaves|flowers)\b", t) or "minimal" in t:
        out["props"] = []
    if re.search(r"\b(no|without)\s+reflection", t):
        out["reflection"] = False
    elif re.search(r"\breflect", t) or "glossy" in t or "mirror" in t:
        out["reflection"] = True
    if re.search(r"\b(no|without)\s+shadows?\b", t):
        out["shadow"] = 0.0
    elif re.search(r"\b(strong|hard|deep)\s+shadows?\b", t):
        out["shadow"] = 0.85
    elif re.search(r"\bsoft\s+shadows?\b", t):
        out["shadow"] = 0.35
    for d in ("left", "right", "top", "back", "front"):
        if re.search(rf"\b(light|lighting|lit)\s+(from\s+)?(the\s+)?{d}\b", t) or re.search(rf"\b{d}\s+light", t):
            out["light_direction"] = d
    if re.search(r"\b(bright|airy|high[- ]key)\b", t):
        out["light_intensity"] = 1.15
    if re.search(r"\b(moody|dim|low[- ]key|dramatic)\b", t):
        out["light_intensity"] = 0.85
    for pos in ("left", "right", "center"):
        if re.search(rf"\b(product|place|placed|position)\w*\s+(on\s+|to\s+|at\s+)?(the\s+)?{pos}\b", t):
            out["position"] = pos
    if re.search(r"\b(?:no|without|avoid)\s+(?:any\s+)?(?:background\s+)?(?:blur|blurring|bokeh|depth of field)\b", t):
        out["blur"] = 0
    elif re.search(r"\b(blur|bokeh|depth of field)\b", t):
        out["blur"] = 6
    if re.search(r"\b(close[- ]?up|large|big|hero)\b", t):
        out["product_size"] = 72
    if re.search(r"\b(small|far|wide shot)\b", t):
        out["product_size"] = 45
    if "float" in t or "levitat" in t:
        out["float"] = True
    for key in STYLES:
        if key.replace("-", " ") in t:
            out["style_hint"] = key
    out["exclusions"] = sorted(no_ctx)
    return out


def build_params(style: str, overrides: dict | None = None, prompt: str | None = None) -> dict:
    s = STYLES.get(style, STYLES["white-studio"])
    p = {
        "style": style if style in STYLES else "white-studio",
        "background_color": None, "light_direction": "front", "light_intensity": 1.0,
        "product_size": 62, "position": "center", "offset_x": 0, "offset_y": 0,
        "shadow": s["shadow"], "reflection": s["reflection"], "blur": 0, "props": list(s["props"]),
        "float": bool(s.get("float")), "prompt": prompt or "",
    }
    for k, v in (overrides or {}).items():  # explicit UI controls
        if v is not None and k in p:
            p[k] = v
    parsed = interpret_prompt(prompt)  # explicit text instructions win over template defaults
    for k, v in parsed.items():
        if k in p:
            p[k] = v
    p["use_scene"] = (overrides or {}).get("props") != [] and parsed.get("props") != []
    p["interpreted"] = parsed
    return p


# ---------------------------------------------------------------- composition
def _gradient(size, c1, c2, vertical=True) -> Image.Image:
    w, h = size
    a, b = np.array(hex_to_rgb(c1), np.float32), np.array(hex_to_rgb(c2), np.float32)
    t = np.linspace(0, 1, h if vertical else w, dtype=np.float32)[:, None]
    line = (a * (1 - t) + b * t).astype(np.uint8)
    arr = np.repeat(line[:, None, :], w, axis=1) if vertical else np.repeat(line[None, :, :], h, axis=0).reshape(h, w, 3)
    return Image.fromarray(arr, "RGB")


def _cover(img: Image.Image, size) -> Image.Image:
    return ImageOps.fit(img.convert("RGB"), size, Image.LANCZOS)


def _draw_props(canvas: Image.Image, props: list[str], floor_y: int, colors: list[str]):
    w, h = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    base = colors[1]
    if "pedestal" in props or "marble" in props:
        pw = int(w * 0.36)
        d.rounded_rectangle([w // 2 - pw // 2, floor_y - int(h * 0.02), w // 2 + pw // 2, h + 10], radius=12, fill=hex_to_rgb(shade(base, 0.92)) + (255,))
        d.ellipse([w // 2 - pw // 2, floor_y - int(h * 0.05), w // 2 + pw // 2, floor_y + int(h * 0.01)], fill=hex_to_rgb(shade(base, 1.08)) + (255,))
    if "leaves" in props:
        for i, (x, y, r, ang) in enumerate([(0.08, 0.25, 0.22, 35), (0.92, 0.18, 0.2, -30), (0.12, 0.7, 0.18, 70), (0.9, 0.62, 0.17, -65)]):
            leaf = Image.new("RGBA", (int(w * r), int(w * r * 0.45)), (0, 0, 0, 0))
            ImageDraw.Draw(leaf).ellipse([0, 0, leaf.width, leaf.height], fill=(92 + i * 12, 140 + i * 6, 88, 235))
            leaf = leaf.rotate(ang, expand=True, resample=Image.BICUBIC)
            layer.alpha_composite(leaf, (int(w * x - leaf.width / 2), int(h * y - leaf.height / 2)))
    if "circles" in props:
        for x, y, r, c in [(0.15, 0.2, 0.12, "#F9C9D9"), (0.85, 0.3, 0.09, "#D9C7F2"), (0.8, 0.8, 0.14, "#FFE3C2")]:
            d.ellipse([w * x - w * r, h * y - w * r, w * x + w * r, h * y + w * r], fill=hex_to_rgb(c) + (200,))
    if "bubbles" in props:
        rng = np.random.default_rng(7)
        for _ in range(26):
            x, y, r = rng.uniform(0, w), rng.uniform(0, h * 0.8), rng.uniform(4, w * 0.025)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 190), width=2, fill=(255, 255, 255, 50))
    if "bokeh" in props:
        rng = np.random.default_rng(3)
        for _ in range(22):
            x, y, r = rng.uniform(0, w), rng.uniform(0, h * 0.6), rng.uniform(w * 0.01, w * 0.05)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 140, 90))
        layer = layer.filter(ImageFilter.GaussianBlur(w * 0.006))
    if "spotlight" in props or "rimlight" in props:
        spot = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(spot).ellipse([w * 0.18, h * 0.05, w * 0.82, h * 0.85], fill=90 if "spotlight" in props else 55)
        spot = spot.filter(ImageFilter.GaussianBlur(w * 0.08))
        layer.alpha_composite(Image.merge("RGBA", (Image.new("L", canvas.size, 255),) * 3 + (spot,)))
    if "grid" in props:
        for gx in range(0, w, max(40, w // 14)):
            d.line([gx, 0, gx, floor_y], fill=(255, 255, 255, 60), width=1)
    if "window" in props:
        win = Image.new("L", canvas.size, 0)
        wd = ImageDraw.Draw(win)
        for i in range(4):
            wd.polygon([(w * (0.55 + i * 0.1), 0), (w * (0.62 + i * 0.1), 0), (w * (0.42 + i * 0.1), floor_y), (w * (0.35 + i * 0.1), floor_y)], fill=70)
        win = win.filter(ImageFilter.GaussianBlur(w * 0.01))
        layer.alpha_composite(Image.merge("RGBA", (Image.new("L", canvas.size, 255),) * 3 + (win,)))
    if "arch" in props:
        aw = int(w * 0.5)
        d.rounded_rectangle([w // 2 - aw // 2, int(h * 0.12), w // 2 + aw // 2, floor_y], radius=aw // 2, fill=hex_to_rgb("#D9825B") + (170,))
    canvas.alpha_composite(layer)


def studio_backdrop(image: Image.Image, params: dict) -> Image.Image:
    """For seamless sets, retain broad light and colour without discrete generated props."""
    if params.get("style") not in ("clean-minimal", "white-studio") and (params.get("interpreted") or {}).get("props") != []:
        return image
    # Median tiles discard small objects. Smooth interpolation removes hard outlines.
    samples = np.asarray(image.resize((240, 240), Image.LANCZOS))
    tiles = samples.reshape(12, 20, 12, 20, 3)
    light = np.median(tiles, axis=(1, 3)).astype(np.uint8)
    backdrop = Image.fromarray(light).resize(image.size, Image.BICUBIC)
    if params.get("background_color"):
        tint = Image.new("RGB", image.size, params["background_color"])
        backdrop = Image.blend(backdrop, tint, 0.38)
    return backdrop


def compose_scene(cutout: Image.Image, params: dict, size: tuple[int, int], bg_image: Image.Image | None = None,
                  product_box: tuple[float, float, float, float] | None = None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Path A renderer. Returns the RGB image and the product's placed bbox.
    product_box (fractions x0,y0,x1,y1) restricts placement to a text-safe region."""
    w, h = size
    s = STYLES.get(params.get("style"), STYLES["white-studio"])
    colors = list(s["bg"])
    if params.get("background_color"):
        bc = params["background_color"]
        colors = [shade(bc, 1.06), shade(bc, 0.9)]
    floor_ratio = 0.78
    if product_box:
        floor_ratio = min(0.9, product_box[1] + (product_box[3] - product_box[1]) * 0.92 - 0.015)
    floor_y = int(h * floor_ratio)
    # Studio thumbnails and final renders use the same unbranded backdrop.
    style = params.get("style")
    if (bg_image is None and style in STYLES and not params.get("background_color")
            and params.get("use_scene", True)):
        with Image.open(ROOT / "scenes" / f"{style}.jpg") as scene:
            bg_image = scene.convert("RGB")
    if bg_image is not None:
        canvas = _cover(bg_image, size).convert("RGBA")
    else:
        canvas = _gradient(size, colors[0], colors[1]).convert("RGBA")
        floor_col = shade(colors[1], 0.95) if params.get("background_color") else s.get("floor")
        if floor_col and not params.get("float"):
            fl = _gradient((w, h - floor_y), shade(floor_col, 1.05), floor_col).convert("RGBA")
            canvas.alpha_composite(fl, (0, floor_y))
        _draw_props(canvas, params.get("props") or [], floor_y, colors)
    if params.get("blur"):
        canvas = canvas.filter(ImageFilter.GaussianBlur(float(params["blur"])))

    # region for the product
    bx0, by0, bx1, by1 = product_box or (0.0, 0.0, 1.0, 1.0)
    rw, rh = (bx1 - bx0) * w, (by1 - by0) * h
    size_pct = max(20, min(95, float(params.get("product_size", 62)))) / 100
    target_h = rh * size_pct
    scale = min(target_h / cutout.height, rw * 0.86 / cutout.width)
    pw, ph = max(1, int(cutout.width * scale)), max(1, int(cutout.height * scale))
    prod = cutout.resize((pw, ph), Image.LANCZOS)
    # Some PNG exports encode solid labels at 98–99% opacity. Preserve genuine
    # translucency and antialiased edges, but keep solid ink independent of the set.
    prod.putalpha(prod.getchannel("A").point(lambda a: 255 if a >= 250 else a))

    # Light the surroundings, never recolour the uploaded packaging or text.
    ld = params.get("light_direction", "front")
    li = float(params.get("light_intensity", 1.0))
    if li != 1:
        canvas = ImageEnhance.Brightness(canvas).enhance(1 + .2 * (li - 1))
    if ld in ("left", "right"):
        grad = _gradient((w, h), "#FFFFFF", "#000000", vertical=False).convert("L")
        if ld == "right":
            grad = ImageOps.mirror(grad)
        canvas = Image.composite(ImageEnhance.Brightness(canvas).enhance(1.09), canvas, grad)

    pos = params.get("position", "center")
    cx = bx0 * w + rw * {"left": 0.3, "right": 0.7}.get(pos, 0.5) + float(params.get("offset_x", 0)) / 100 * w
    if product_box:
        base_y = by0 * h + rh * 0.92
    else:
        base_y = floor_y + h * 0.03 if not params.get("float") else h * 0.72
    base_y += float(params.get("offset_y", 0)) / 100 * h
    if params.get("float"):
        base_y -= h * 0.04
    x, y = int(cx - pw / 2), int(base_y - ph)
    # Keep the entire product inside its allocated area even at extreme offsets.
    margin = min(int(min(w, h) * 0.02), int(rw - pw) // 2, int(rh - ph) // 2)
    x = max(int(bx0 * w) + margin, min(int(bx1 * w) - margin - pw, x))
    y = max(int(by0 * h) + margin, min(int(by1 * h) - margin - ph, y))
    bl, br, _ = product_base(prod)

    shadow_k = float(params.get("shadow", 0.5))
    if shadow_k > 0:
        dark = s["bg"][1] in ("#0F1222", "#111116")
        sh = Image.new("L", (w, h), 0)
        sd = ImageDraw.Draw(sh)
        base_w = max(10, br - bl)
        gap = int(h * 0.05) if params.get("float") else 0
        ey = y + ph + gap
        ew = base_w * (0.75 if params.get("float") else 1.05)
        sd.ellipse([x + (bl + br) / 2 - ew / 2, ey - ph * 0.025, x + (bl + br) / 2 + ew / 2, ey + ph * 0.025], fill=int(255 * min(1, shadow_k * 1.1)))
        sh = sh.filter(ImageFilter.GaussianBlur(max(2, ph * 0.02)))
        if ld in ("left", "right") and not params.get("float"):
            # Anchor the cast shadow to the contact patch and taper it away from the light.
            direction = 1 if ld == "left" else -1
            cast = Image.new("L", (w, h))
            cx_shadow = x + (bl + br) / 2 + direction * min(ph * .11, base_w * .3)
            radius = min(pw * .53, base_w * .65)
            ImageDraw.Draw(cast).ellipse(
                (cx_shadow - radius, ey - ph * .025, cx_shadow + radius, ey + ph * .085),
                fill=int(255 * shadow_k * .55))
            sh = ImageChops.lighter(sh, cast.filter(ImageFilter.GaussianBlur(max(3, ph * .04))))
        shadow_col = (0, 0, 0) if not dark else (0, 0, 0)
        canvas.alpha_composite(Image.merge("RGBA", [Image.new("L", (w, h), c) for c in shadow_col] + [sh]))

    if params.get("reflection") and not params.get("float"):
        refl = ImageOps.flip(prod)
        fade = _gradient((pw, ph), "#000000", "#000000").convert("L")
        fade = Image.fromarray((np.linspace(0.32, 0, ph)[:, None] * 255 * np.ones((1, pw))).astype(np.uint8))
        ra = ImageChops.multiply(refl.getchannel("A"), fade)
        refl.putalpha(ra)
        refl = refl.filter(ImageFilter.GaussianBlur(1.5))
        canvas.alpha_composite(refl, (x, y + ph - 2)) if y + ph < h else None

    canvas.alpha_composite(prod, (x, y))
    return canvas.convert("RGB"), (x, y, x + pw, y + ph)


# ---------------------------------------------------------------- typography
FONTS = {
    "jakarta": FONT_DIR / "jakarta.woff2", "inter": FONT_DIR / "inter.woff2", "playfair": FONT_DIR / "playfair.woff2",
    "devanagari": FONT_DIR / "FreeSans.ttf", "devanagari-bold": FONT_DIR / "FreeSansBold.ttf",
}


def get_font(family: str, size: int, weight: int = 700, text: str = "") -> ImageFont.FreeTypeFont:
    if re.search(r"[\u0900-\u097F]", text or ""):
        return ImageFont.truetype(str(FONTS["devanagari-bold" if weight >= 600 else "devanagari"]), size)
    path = FONTS.get(family, FONTS["jakarta"])
    try:
        f = ImageFont.truetype(str(path), size)
        try:
            axes = f.get_variation_axes()
            lo, hi = axes[0]["minimum"], axes[0]["maximum"]
            f.set_variation_by_axes([max(lo, min(hi, weight))])
        except Exception:
            pass
        return f
    except Exception:
        return ImageFont.truetype(str(FONT_DIR / "DejaVuSans-Bold.ttf"), size)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_w: float) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text: str, family: str, weight: int, max_w: float, max_h: float, max_size: int, min_size: int = 14, max_lines: int = 3):
    """Intelligent wrapping + font resizing: largest size whose wrapped block fits the box."""
    size = max_size
    while size >= min_size:
        font = get_font(family, size, weight, text)
        lines = wrap_text(draw, text, font, max_w)
        lh = int(size * 1.18)
        if len(lines) <= max_lines and lh * len(lines) <= max_h and all(draw.textlength(l, font=font) <= max_w for l in lines):
            return font, lines, lh
        size -= 2
    font = get_font(family, min_size, weight, text)
    lines = wrap_text(draw, text, font, max_w)[:max_lines]
    return font, lines, int(min_size * 1.18)


def luminance(rgb) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(a, b) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def region_color(img: Image.Image, box) -> tuple[int, int, int]:
    crop = img.crop(tuple(int(v) for v in box)).convert("RGB").resize((16, 16))
    return tuple(int(v) for v in np.array(crop).reshape(-1, 3).mean(axis=0))  # type: ignore[return-value]


def money(v: float | None, currency: str = "₹") -> str:
    if v is None:
        return ""
    return f"{currency}{v:,.0f}" if float(v).is_integer() else f"{currency}{v:,.2f}"


AD_SAFE_PROPS = {"pedestal", "marble", "spotlight", "rimlight", "window", "grid", "bokeh"}


def _price_parts(draw, x, y, value, cur, font, fill):
    """Currency symbols missing from the Latin subset are drawn with a font that has them."""
    sym_font = ImageFont.truetype(str(FONT_DIR / "DejaVuSans-Bold.ttf"), int(font.size * 0.92))
    if draw is not None:
        draw.text((x, y + font.size * 0.08), cur, font=sym_font, fill=fill)
    sw = (draw or ImageDraw.Draw(Image.new("RGB", (1, 1)))).textlength(cur, font=sym_font) + font.size * 0.04
    num = money(value, "")
    if draw is not None:
        draw.text((x + sw, y), num, font=font, fill=fill)
    return sw + (draw or ImageDraw.Draw(Image.new("RGB", (1, 1)))).textlength(num, font=font)


def _layout_text(draw, texts: dict, box, w, h, landscape, colors, logo, do_draw: bool) -> float:
    """Draws (or only measures) the text block; returns the bottom y."""
    accent, text_col, muted, brand_col = colors
    family = texts.get("font") or "jakarta"
    x0, y = box[0], box[1]
    tw, th = box[2] - box[0], box[3] - box[1]
    m = min(w, h)
    d = draw if do_draw else None
    brand = (texts.get("brand") or "").strip()
    if logo is not None:
        lh_ = int(h * (0.08 if landscape else 0.05))
        if do_draw:
            lg = logo.convert("RGBA")
            lg = lg.resize((max(1, int(lg.width * lh_ / lg.height)), lh_), Image.LANCZOS)
            draw._image.alpha_composite(lg, (int(x0), int(y)))
        y += lh_ + m * 0.025
    elif brand:
        f = get_font(family, int(m * 0.034), 700, brand)
        if d: d.text((x0, y), brand.upper(), font=f, fill=brand_col)
        y += f.size * 1.6
    badge = (texts.get("badge") or "").strip()
    if badge:
        f = get_font("inter", int(m * 0.026), 700, badge)
        bw = draw.textlength(badge.upper(), font=f) + f.size * 1.4
        if d:
            d.rounded_rectangle([x0, y, x0 + bw, y + f.size * 1.9], radius=int(f.size), fill=accent)
            d.text((x0 + f.size * 0.7, y + f.size * 0.42), badge.upper(), font=f, fill=(255, 255, 255))
        y += f.size * 2.5
    headline = (texts.get("headline") or "").strip()
    if headline:
        f, lines, lh = fit_text(draw, headline, family, 800, tw, th * 0.45, int(m * (0.095 if landscape else 0.078)), max_lines=3)
        for line in lines:
            if d: d.text((x0, y), line, font=f, fill=text_col)
            y += lh
        y += lh * 0.12
    tagline = (texts.get("tagline") or "").strip()
    if tagline:
        f, lines, lh = fit_text(draw, tagline, "inter", 500, tw, th * 0.18, int(m * 0.036), max_lines=2)
        for line in lines:
            if d: d.text((x0, y), line, font=f, fill=muted)
            y += lh
        y += lh * 0.3
    benefits = [b for b in (texts.get("benefits") or []) if b][:3]
    if benefits:
        f = get_font("inter", int(m * 0.028), 500)
        for b in benefits:
            if d:
                d.ellipse([x0, y + f.size * 0.35, x0 + f.size * 0.45, y + f.size * 0.8], fill=accent)
                d.text((x0 + f.size * 0.9, y), wrap_text(draw, b, f, tw - f.size)[0], font=f, fill=text_col)
            y += f.size * 1.45
        y += f.size * 0.3
    sp, op = texts.get("selling_price"), texts.get("original_price")
    cur = texts.get("currency") or "\u20b9"
    if sp is not None:
        f = get_font(family, int(m * 0.068), 800)
        pw_ = _price_parts(d, x0, y, sp, cur, f, accent)
        if op is not None and float(op) > float(sp):
            f2 = get_font("inter", int(f.size * 0.5), 500)
            xx, oy = x0 + pw_ + f.size * 0.35, y + f.size * 0.4
            ow = _price_parts(d, xx, oy, op, cur, f2, muted)
            if d: d.line([xx, oy + f2.size * 0.62, xx + ow, oy + f2.size * 0.62], fill=muted, width=max(2, f2.size // 10))
        y += f.size * 1.4
    cta = (texts.get("cta") or "").strip()
    if cta:
        f = get_font("inter", int(m * 0.032), 700, cta)
        bw = draw.textlength(cta, font=f) + f.size * 2.2
        if d:
            d.rounded_rectangle([x0, y, x0 + bw, y + f.size * 2.3], radius=int(f.size * 1.15), fill=accent)
            d.text((x0 + f.size * 1.1, y + f.size * 0.6), cta, font=f, fill=(255, 255, 255))
        y += f.size * 2.3
    return y


def render_ad(cutout: Image.Image, params: dict, size: tuple[int, int], texts: dict, bg_image: Image.Image | None = None) -> Image.Image:
    """Advertisement / banner renderer. Two passes: measure the text block, then place the product
    in the remaining safe area so text never covers it; contrast is validated against the real
    pixels behind the text. Only customer-supplied prices/discounts are rendered."""
    w, h = size
    landscape = w / h > 1.25
    pad = int(min(w, h) * 0.07)
    logo: Image.Image | None = texts.get("logo_image")
    disc = texts.get("discount")
    m = min(w, h)
    r_disc = int(m * 0.1)
    if landscape:
        text_box = (pad, pad, w * 0.5, h - pad)
    else:
        right_gap = (2 * r_disc + pad * 0.3) if disc else 0
        text_box = (pad, pad, w - pad - right_gap * 0.0, h * 0.5)
    probe = ImageDraw.Draw(Image.new("RGBA", (w, h)))
    dummy_cols = ((0, 0, 0),) * 4
    end_y = _layout_text(probe, texts, text_box, w, h, landscape, dummy_cols, logo, False)
    if landscape:
        product_box = (0.52, 0.06, 0.97, 0.98)
        # vertically centre the text block
        shift = max(0, (h - pad - end_y) / 2 - pad * 0.2)
        text_box = (text_box[0], text_box[1] + shift, text_box[2], text_box[3])
    else:
        top = min(0.62, end_y / h + 0.02)
        product_box = (0.1, top, 0.9, 0.97)
    p = dict(params)
    p["props"] = [x for x in (p.get("props") or []) if x in AD_SAFE_PROPS]
    p["product_size"] = max(85, float(p.get("product_size") or 88))
    img, pbox = compose_scene(cutout, p, size, bg_image, product_box=product_box)
    img = img.convert("RGBA")
    area = (text_box[0], text_box[1], text_box[2], min(h, max(text_box[1] + 10, end_y)))
    bg = region_color(img, area)
    accent = hex_to_rgb(texts.get("accent_color") or "#7024D6")
    text_col = hex_to_rgb(texts["text_color"]) if texts.get("text_color") else ((17, 17, 38) if luminance(bg) > 0.4 else (255, 255, 255))
    if contrast_ratio(text_col, bg) < 4.5:  # contrast validation: add a readable panel
        panel = Image.new("RGBA", img.size, (0, 0, 0, 0))
        pc = (255, 255, 255, 215) if luminance(text_col) < 0.4 else (17, 17, 38, 180)
        ImageDraw.Draw(panel).rounded_rectangle([area[0] - pad * 0.4, area[1] - pad * 0.4, area[2] + pad * 0.3, area[3] + pad * 0.4], radius=int(pad * 0.5), fill=pc)
        img.alpha_composite(panel)
        bg = (255, 255, 255) if luminance(text_col) < 0.4 else (17, 17, 38)
    if contrast_ratio(accent, bg) < 2.5:
        accent = (168, 85, 247) if luminance(bg) < 0.2 else (112, 36, 214)
    dark_text = luminance(text_col) < 0.4
    muted = tuple(int(c * 0.7 + (100 if dark_text else 255) * 0.3) for c in text_col)
    brand_col = accent if contrast_ratio(accent, bg) >= 3 else text_col
    draw = ImageDraw.Draw(img)
    _layout_text(draw, texts, text_box, w, h, landscape, (accent, text_col, muted, brand_col), logo, True)
    if disc:
        f = get_font(texts.get("font") or "jakarta", int(m * 0.042), 800)
        label = f"{int(disc) if float(disc).is_integer() else disc}% OFF" if isinstance(disc, (int, float)) else str(disc)
        if landscape:
            cx_, cy_ = int(min(w - pad - r_disc, pbox[0] - r_disc * 0.2)), pad + r_disc
        else:
            cx_, cy_ = w - pad - r_disc, int(product_box[1] * h + r_disc * 1.1)
        draw.ellipse([cx_ - r_disc, cy_ - r_disc, cx_ + r_disc, cy_ + r_disc], fill=accent)
        parts = label.split(" ", 1)
        for i, ln in enumerate(parts):
            lw = draw.textlength(ln, font=f)
            draw.text((cx_ - lw / 2, cy_ - f.size * (1.12 if len(parts) > 1 else 0.6) + i * f.size * 1.15), ln, font=f, fill=(255, 255, 255))
    site = (texts.get("website") or "").strip()
    if site:
        f = get_font("inter", int(m * 0.024), 600)
        sx, sy = pad, h - pad * 0.55 - f.size
        if not landscape:
            sw = draw.textlength(site, font=f)
            draw.rounded_rectangle([sx - f.size * 0.6, sy - f.size * 0.35, sx + sw + f.size * 0.6, sy + f.size * 1.35], radius=f.size, fill=(255, 255, 255, 200))
            draw.text((sx, sy), site, font=f, fill=(40, 40, 60))
        else:
            draw.text((text_box[0], h - pad * 0.6 - f.size), site, font=f, fill=muted)
    return img.convert("RGB")


# ---------------------------------------------------------------- product identity check (Path C)
def identity_score(original_cutout: Image.Image, edited: Image.Image, placed_box: tuple[int, int, int, int], canvas_size) -> float:
    """Compare the product region of an AI-edited image to the original cutout (0..1, higher = closer)."""
    ed = edited.convert("RGB").resize(canvas_size)
    x0, y0, x1, y1 = placed_box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(canvas_size[0], x1), min(canvas_size[1], y1)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return 0.0
    ref = original_cutout.resize((placed_box[2] - placed_box[0], placed_box[3] - placed_box[1]))
    ref = ref.crop((x0 - placed_box[0], y0 - placed_box[1], x1 - placed_box[0], y1 - placed_box[1]))
    mask = np.array(ref.getchannel("A")) > 128
    a = np.array(ref.convert("RGB"), np.float32)[mask]
    b = np.array(ed.crop((x0, y0, x1, y1)), np.float32)[mask]
    if len(a) < 50:
        return 0.0
    mad = np.abs(a - b).mean() / 255
    ha = cv2.calcHist([a.astype(np.uint8).reshape(-1, 1, 3)], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    hb = cv2.calcHist([b.astype(np.uint8).reshape(-1, 1, 3)], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
    corr = cv2.compareHist(cv2.normalize(ha, ha), cv2.normalize(hb, hb), cv2.HISTCMP_CORREL)
    colour = 0.5 * (1 - mad * 2.5) + 0.5 * max(0, corr)
    # structure: labels/logos/edges must line up (catches redrawn or garbled text)
    def _grad(arr):
        g = cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    ga = _grad(np.array(ref.convert("RGB"), np.float32))[mask]
    gb = _grad(np.array(ed.crop((x0, y0, x1, y1)), np.float32))[mask]
    structure = float(np.corrcoef(ga, gb)[0, 1]) if ga.std() > 1e-3 and gb.std() > 1e-3 else 0.0
    return float(max(0.0, min(1.0, colour, (structure + 0.25) if structure > 0 else 0.0)))


def encode(img: Image.Image, fmt: str = "png", quality: int = 92) -> tuple[bytes, str]:
    fmt = fmt.lower()
    buf = io.BytesIO()
    if fmt in ("jpg", "jpeg"):
        img.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
        return buf.getvalue(), "image/jpeg"
    if fmt == "webp":
        img.save(buf, "WEBP", quality=quality)
        return buf.getvalue(), "image/webp"
    img.save(buf, "PNG", optimize=False)
    return buf.getvalue(), "image/png"


def thumb_for_ai(img: Image.Image, max_side: int = 1024, fmt="JPEG") -> bytes:
    im = img.convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, fmt, quality=88)
    return buf.getvalue()
