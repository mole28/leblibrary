# -*- coding: utf-8 -*-
"""
Static Open Graph (1200x630) card generator for leblibrary.co.il articles.

- Pre-generated static PNGs under MEDIA_ROOT/og/ (zero Pillow load per HTTP request).
- Versioned filenames: article_<id>_<hash8>.png for automatic social-cache invalidation.
- Atomic writes (tmp + os.replace) and automatic cleanup of stale/unpublished files.
- Full Hebrew/BiDi shaping via Pillow + libraqm (with fallback when raqm is absent).
"""

import hashlib
import logging
import math
import os
import re
import struct
import tempfile
from pathlib import Path
from typing import Any, List, Optional, Set, Tuple

from PIL import Image, ImageDraw, ImageFont, features

logger = logging.getLogger(__name__)

OG_WIDTH = 1200
OG_HEIGHT = 630
DESIGN_VERSION = "v3"

NAVY_LEFT = (11, 29, 54)
NAVY_RIGHT = (19, 47, 85)
GOLD = (212, 175, 55)
GOLD_LIGHT = (234, 212, 146)
GOLD_DIM = (152, 128, 56)
WHITE = (248, 250, 252)
SLATE_LIGHT = (198, 210, 226)
PILL_BG = (24, 55, 96)

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_FONTS_DIR = _STATIC_DIR / "fonts"
_IMAGES_DIR = _STATIC_DIR / "images"

_LTR_RUN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/+-]*")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

_PARASHA_EXCLUDE = {"", "general", "כללי", "ללא", "none"}


def has_raqm() -> bool:
    return bool(features.check("raqm"))


def get_ttf_codepoints(ttf_path: Path) -> Set[int]:
    """Pure-Python TrueType/OpenType cmap parser (formats 4 & 12)."""
    data = ttf_path.read_bytes()
    if len(data) < 20 or data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return set()
    num_tables = struct.unpack(">H", data[4:6])[0]
    cmap_offset = None
    for i in range(num_tables):
        rec = 12 + i * 16
        if data[rec:rec + 4] == b"cmap":
            cmap_offset = struct.unpack(">I", data[rec + 8:rec + 12])[0]
            break
    if cmap_offset is None:
        return set()

    num_subtables = struct.unpack(">H", data[cmap_offset + 2:cmap_offset + 4])[0]
    codepoints: Set[int] = set()
    for i in range(num_subtables):
        sub_rec = cmap_offset + 4 + i * 8
        platform_id, _, rel_off = struct.unpack(">HHI", data[sub_rec:sub_rec + 8])
        if platform_id not in (0, 3):
            continue
        sub_off = cmap_offset + rel_off
        fmt = struct.unpack(">H", data[sub_off:sub_off + 2])[0]
        if fmt == 4:
            seg_count = struct.unpack(">H", data[sub_off + 6:sub_off + 8])[0] // 2
            end_codes = struct.unpack(f">{seg_count}H", data[sub_off + 14:sub_off + 14 + 2 * seg_count])
            start_off = sub_off + 14 + 2 * seg_count + 2
            start_codes = struct.unpack(f">{seg_count}H", data[start_off:start_off + 2 * seg_count])
            for s, e in zip(start_codes, end_codes):
                if s == 0xFFFF and e == 0xFFFF:
                    continue
                for cp in range(s, e + 1):
                    codepoints.add(cp)
        elif fmt == 12:
            num_groups = struct.unpack(">I", data[sub_off + 12:sub_off + 16])[0]
            for g in range(num_groups):
                g_off = sub_off + 16 + g * 12
                s, e, _ = struct.unpack(">III", data[g_off:g_off + 12])
                for cp in range(s, min(e + 1, 0x20000)):
                    codepoints.add(cp)
    return codepoints


def font_supports_hebrew_and_latin(ttf_path: Path) -> bool:
    if not ttf_path.exists() or ttf_path.stat().st_size < 15_000:
        return False
    cps = get_ttf_codepoints(ttf_path)
    return (
        all(cp in cps for cp in range(0x05D0, 0x05EB))
        and all(cp in cps for cp in range(ord("A"), ord("Z") + 1))
        and all(cp in cps for cp in range(ord("0"), ord("9") + 1))
    )


def clean_text(raw: str) -> str:
    text = _HTML_TAG_RE.sub(" ", str(raw or ""))
    return _WS_RE.sub(" ", text).strip()


def extract_primary_parasha(parasha_field: str) -> str:
    if not parasha_field:
        return ""
    for part in str(parasha_field).split(","):
        cleaned = part.strip()
        if cleaned and cleaned.lower() not in _PARASHA_EXCLUDE:
            return cleaned
    return ""


def build_subtitle(parasha_field: str = "") -> str:
    parasha = extract_primary_parasha(parasha_field)
    if parasha:
        return f"ספריית לייבוביץ  \u2022  פרשת {parasha}"
    return "ספריית לייבוביץ  \u2022  מאמר תורני"


def compute_og_hash(title: str, subtitle: str) -> str:
    payload = f"{DESIGN_VERSION}|{clean_text(title)}|{clean_text(subtitle)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]


def expected_og_filename(article_id: int, title: str, parasha_field: str = "") -> str:
    effective_title = clean_text(title) or "ספריית לייבוביץ"
    subtitle = build_subtitle(parasha_field)
    digest = compute_og_hash(effective_title, subtitle)
    return f"article_{int(article_id)}_{digest}.png"


def _resolve_font_path(bold: bool = True) -> Optional[Path]:
    if bold:
        candidates = [
            _FONTS_DIR / "FrankRuhlLibre-Bold.ttf",
            _FONTS_DIR / "FrankRuhlLibre-Variable.ttf",
            _FONTS_DIR / "FrankRuhlLibre[wght].ttf",
            _FONTS_DIR / "FrankRuhlLibre-Medium.ttf",
        ]
    else:
        candidates = [
            _FONTS_DIR / "FrankRuhlLibre-Medium.ttf",
            _FONTS_DIR / "FrankRuhlLibre-Regular.ttf",
            _FONTS_DIR / "FrankRuhlLibre-Variable.ttf",
            _FONTS_DIR / "FrankRuhlLibre[wght].ttf",
            _FONTS_DIR / "FrankRuhlLibre-Bold.ttf",
        ]
    for path in candidates:
        if path.exists() and path.stat().st_size > 15_000:
            return path
    return None


def load_font(size: int, bold: bool = True) -> Any:
    font_path = _resolve_font_path(bold=bold)
    if font_path is None:
        return ImageFont.load_default()
    font = ImageFont.truetype(str(font_path), size=size)
    if "Variable" in font_path.name or "[wght]" in font_path.name:
        try:
            font.set_variation_by_axes([700 if bold else 500])
        except Exception as exc:
            logger.debug('Variation axis not supported on %s: %s', font_path.name, exc)
    return font


def _visual_fallback_rtl(text: str) -> str:
    try:
        from bidi.algorithm import get_display  # type: ignore
        return get_display(text)
    except ImportError:
        logger.debug('python-bidi unavailable; using built-in RTL fallback')
    mirror = str.maketrans("()[]{}<>", ")(][}{><")
    rev = text.translate(mirror)[::-1]
    return _LTR_RUN_RE.sub(lambda m: m.group(0)[::-1], rev)


def _measure_text(draw: ImageDraw.ImageDraw, text: str, font: Any, rtl: bool = True) -> Tuple[int, int]:
    if not text:
        return 0, 0
    if rtl:
        if has_raqm():
            bbox = draw.textbbox((0, 0), text, font=font, direction="rtl")
        else:
            bbox = draw.textbbox((0, 0), _visual_fallback_rtl(text), font=font)
    else:
        bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])


def _draw_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[int, int],
    text: str,
    font: Any,
    fill: Tuple[int, int, int],
    anchor: str = "rt",
    rtl: bool = True,
) -> None:
    if not text:
        return
    if rtl:
        if has_raqm():
            draw.text(xy, text, font=font, fill=fill, anchor=anchor, direction="rtl")
        else:
            draw.text(xy, _visual_fallback_rtl(text), font=font, fill=fill, anchor=anchor)
    else:
        draw.text(xy, text, font=font, fill=fill, anchor=anchor)


def _wrap_rtl_lines(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> List[str]:
    words = text.split()
    if not words:
        return []

    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        w, _ = _measure_text(draw, candidate, font, rtl=True)
        if w <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)

    if len(lines) >= 2:
        last_words = lines[-1].split()
        prev_words = lines[-2].split()
        if len(last_words) == 1 and len(prev_words) >= 3:
            new_prev = " ".join(prev_words[:-1])
            new_last = f"{prev_words[-1]} {lines[-1]}"
            if _measure_text(draw, new_last, font, rtl=True)[0] <= max_width:
                lines[-2] = new_prev
                lines[-1] = new_last

    return lines


def _fit_title(
    draw: ImageDraw.ImageDraw,
    title: str,
    max_width: int,
    max_height: int,
    max_lines: int = 3,
    start_size: int = 64,
    min_size: int = 38,
) -> Tuple[Any, List[str], int]:
    strip_chars = " .,:-/\u2013\u2014"
    ellipsis = "\u2026"
    for size in range(start_size, min_size - 1, -2):
        font = load_font(size, bold=True)
        lines = _wrap_rtl_lines(draw, title, font, max_width)
        line_step = int(size * 1.28)
        total_h = len(lines) * line_step
        widest = max((_measure_text(draw, ln, font, rtl=True)[0] for ln in lines), default=0)
        if len(lines) <= max_lines and total_h <= max_height and widest <= max_width:
            return font, lines, line_step

    font = load_font(min_size, bold=True)
    line_step = int(min_size * 1.26)
    lines = _wrap_rtl_lines(draw, title, font, max_width)
    allowed_lines = max(1, min(4, max_height // line_step))
    if len(lines) > allowed_lines:
        kept = lines[:allowed_lines]
        last = kept[-1].rstrip(strip_chars)
        while last:
            cand = f"{last}{ellipsis}"
            if _measure_text(draw, cand, font, rtl=True)[0] <= max_width:
                kept[-1] = cand
                break
            parts = last.split()
            last = " ".join(parts[:-1]).rstrip(strip_chars) if len(parts) > 1 else last[:-1]
        lines = kept

    safe_lines: List[str] = []
    for ln in lines:
        if _measure_text(draw, ln, font, rtl=True)[0] <= max_width:
            safe_lines.append(ln)
            continue
        trimmed = ln.rstrip(strip_chars)
        while trimmed and _measure_text(draw, f"{trimmed}{ellipsis}", font, rtl=True)[0] > max_width:
            trimmed = trimmed[:-1]
        safe_lines.append(f"{trimmed}{ellipsis}" if trimmed else ellipsis)
    return font, safe_lines, line_step


def _create_navy_gradient(w: int, h: int) -> Image.Image:
    strip = Image.new("RGB", (w, 1))
    px = strip.load()
    for x in range(w):
        t = x / max(1, w - 1)
        r = int(NAVY_LEFT[0] + (NAVY_RIGHT[0] - NAVY_LEFT[0]) * t)
        g = int(NAVY_LEFT[1] + (NAVY_RIGHT[1] - NAVY_LEFT[1]) * t)
        b = int(NAVY_LEFT[2] + (NAVY_RIGHT[2] - NAVY_LEFT[2]) * t)
        px[x, 0] = (r, g, b)
    return strip.resize((w, h), Image.Resampling.BILINEAR)


def _paste_circular_logo(canvas: Image.Image, center: Tuple[int, int], diameter: int = 224) -> None:
    logo_path = None
    for name in ("icon-512x512.png", "icon-512.png", "icon-192x192.png"):
        cand = _IMAGES_DIR / name
        if cand.exists():
            logo_path = cand
            break

    cx, cy = center
    r = diameter // 2
    draw = ImageDraw.Draw(canvas)
    draw.ellipse([cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12], outline=GOLD_DIM, width=2)
    draw.ellipse([cx - r - 5, cy - r - 5, cx + r + 5, cy + r + 5], outline=GOLD, width=4)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))

    if logo_path is None:
        return

    with Image.open(logo_path) as raw_logo:
        rgba = raw_logo.convert("RGBA")

    w, h = rgba.size
    px = rgba.load()
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            cr, cg, cb, ca = px[x, y]
            if ca > 20 and not (cr > 245 and cg > 245 and cb > 245):
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y

    if max_x >= min_x and max_y >= min_y:
        cropped = rgba.crop((min_x, min_y, max_x + 1, max_y + 1))
        cw, ch = cropped.size
        ccx, ccy = cw / 2.0, ch / 2.0
        cpx = cropped.load()
        max_dist = 1.0
        step = max(1, min(cw, ch) // 128)
        for y in range(0, ch, step):
            for x in range(0, cw, step):
                cr, cg, cb, ca = cpx[x, y]
                if ca > 20 and not (cr > 245 and cg > 245 and cb > 245):
                    d = math.hypot(x - ccx, y - ccy)
                    if d > max_dist:
                        max_dist = d
        target_r = r - 12
        scale = target_r / max_dist
        nw = max(1, int(round(cw * scale)))
        nh = max(1, int(round(ch * scale)))
        fitted = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
        layer = Image.new("RGBA", (diameter, diameter), (255, 255, 255, 255))
        layer.paste(fitted, ((diameter - nw) // 2, (diameter - nh) // 2), fitted)
    else:
        layer = rgba.resize((diameter, diameter), Image.Resampling.LANCZOS)

    ss = 4
    mask = Image.new("L", (diameter * ss, diameter * ss), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, diameter * ss - 1, diameter * ss - 1], fill=255)
    mask = mask.resize((diameter, diameter), Image.Resampling.LANCZOS)
    canvas.paste(layer.convert("RGB"), (cx - r, cy - r), mask)


def render_article_og_image(
    title: str,
    parasha_field: str = "",
    author_line: str = "מאת משה לייבוביץ",
) -> Image.Image:
    effective_title = clean_text(title) or "ספריית לייבוביץ"
    subtitle = build_subtitle(parasha_field)

    img = _create_navy_gradient(OG_WIDTH, OG_HEIGHT)
    draw = ImageDraw.Draw(img)

    draw.rectangle([24, 24, OG_WIDTH - 25, OG_HEIGHT - 25], outline=GOLD_DIM, width=2)
    draw.rectangle([34, 34, OG_WIDTH - 35, OG_HEIGHT - 35], outline=GOLD, width=1)

    divider_x = 355
    draw.line([(divider_x, 82), (divider_x, OG_HEIGHT - 82)], fill=GOLD, width=2)

    left_cx = 195
    _paste_circular_logo(img, center=(left_cx, 276), diameter=224)

    domain_font = load_font(26, bold=True)
    _draw_text(draw, (left_cx, 436), "leblibrary.co.il", domain_font, GOLD_LIGHT, anchor="mm", rtl=False)

    sub_en_font = load_font(19, bold=False)
    _draw_text(draw, (left_cx, 472), "LEB LIBRARY", sub_en_font, SLATE_LIGHT, anchor="mm", rtl=False)

    right_x = 1126
    max_text_w = right_x - (divider_x + 42)

    pill_font = load_font(25, bold=False)
    pill_tw, pill_th = _measure_text(draw, subtitle, pill_font, rtl=True)
    pill_pad_x, pill_pad_y = 22, 11
    pill_box = [
        max(divider_x + 40, right_x - pill_tw - pill_pad_x * 2),
        84,
        right_x,
        84 + pill_th + pill_pad_y * 2,
    ]
    draw.rounded_rectangle(pill_box, radius=24, fill=PILL_BG, outline=GOLD_DIM, width=2)
    pill_cy = (pill_box[1] + pill_box[3]) // 2
    _draw_text(draw, (right_x - pill_pad_x, pill_cy), subtitle, pill_font, GOLD_LIGHT, anchor="rm", rtl=True)

    title_top, title_bottom = 172, 460
    title_font, lines, line_step = _fit_title(
        draw,
        effective_title,
        max_width=max_text_w,
        max_height=title_bottom - title_top,
        max_lines=3,
        start_size=64,
        min_size=38,
    )
    block_h = len(lines) * line_step
    cur_y = title_top + max(0, (title_bottom - title_top - block_h) // 2)
    for line in lines:
        _draw_text(draw, (right_x, cur_y), line, title_font, WHITE, anchor="rt", rtl=True)
        cur_y += line_step

    draw.rounded_rectangle([right_x - 135, 486, right_x, 491], radius=3, fill=GOLD)

    author_font = load_font(29, bold=False)
    _draw_text(draw, (right_x, 514), author_line, author_font, GOLD_LIGHT, anchor="rt", rtl=True)

    return img


def save_png_atomic(img: Image.Image, target_path: Path) -> Path:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".og_tmp_", suffix=".png", dir=str(target_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        img.save(tmp_path, format="PNG", optimize=True)
        os.replace(tmp_path, target_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return target_path


def cleanup_article_og_files(og_dir: Path, article_id: int, keep_filename: Optional[str] = None) -> int:
    if not og_dir.exists():
        return 0
    removed = 0
    prefix = f"article_{int(article_id)}_"
    for path in og_dir.glob(f"{prefix}*.png"):
        if keep_filename and path.name == keep_filename:
            continue
        path.unlink(missing_ok=True)
        removed += 1
    return removed


def ensure_article_og_image(
    og_dir: Path,
    article_id: int,
    title: str,
    parasha_field: str = "",
    is_published: bool = True,
    force: bool = False,
) -> Optional[Path]:
    if not is_published:
        cleanup_article_og_files(og_dir, article_id, keep_filename=None)
        return None

    filename = expected_og_filename(article_id, title, parasha_field)
    target_path = og_dir / filename

    if not force and target_path.exists() and target_path.stat().st_size > 0:
        cleanup_article_og_files(og_dir, article_id, keep_filename=filename)
        return target_path

    img = render_article_og_image(title=title, parasha_field=parasha_field)
    save_png_atomic(img, target_path)
    cleanup_article_og_files(og_dir, article_id, keep_filename=filename)
    return target_path
