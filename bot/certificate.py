"""
bot/certificate.py

Generates crisp landscape PNG and printable PDF Completion Certificates
for EdTech Hub ("AI for Teachers").
Uses bundled SIL OFL serif (Merriweather) and sans-serif (Open Sans) TrueType
fonts inside bot/fonts/ so typography renders identically across Windows dev
and Vercel Linux serverless environments.
"""

from __future__ import annotations

import hashlib
import io
import os
from datetime import datetime, timezone
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

# Canvas size: A4 Landscape proportions (1600 x 1131)
CERT_WIDTH = 1600
CERT_HEIGHT = 1131

_NAVY = (15, 23, 42)        # #0F172A
_ROYAL = (29, 78, 216)      # #1D4ED8
_DEEP_BLUE = (30, 58, 138)  # #1E3A8A
_GOLD = (212, 140, 12)      # Rich diploma gold
_GOLD_DARK = (161, 98, 7)
_SLATE = (71, 85, 105)      # #475569
_MUTED = (100, 116, 139)    # #64748B
_RULE = (203, 213, 225)     # #CBD5E1
_CREAM = (253, 252, 248)    # #FDFCF8
_WHITE = (255, 255, 255)

_FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _load_ttf(filename: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = os.path.join(_FONTS_DIR, filename)
    if os.path.exists(path):
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _serif_bold(size: int):
    return _load_ttf("Merriweather-Bold.ttf", size)


def _serif(size: int):
    return _load_ttf("Merriweather-Regular.ttf", size)


def _sans_bold(size: int):
    return _load_ttf("OpenSans-Semibold.ttf", size)


def _sans(size: int):
    return _load_ttf("OpenSans-Regular.ttf", size)


def _find_logo_path() -> Optional[str]:
    here = os.path.dirname(os.path.abspath(__file__))
    base = os.path.dirname(here)
    for candidate in (
        os.path.join(here, "logo.png"),
        os.path.join(base, "public", "media", "logo.png"),
        os.path.join(base, "media", "logo.png"),
        os.path.join(base, "public", "logo.png"),
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def make_certificate_id(wa_id: str, completion_iso: Optional[str] = None) -> str:
    seed = f"{wa_id}:{completion_iso or ''}:edtech-portal".encode("utf-8")
    digest = hashlib.sha256(seed).hexdigest()[:8].upper()
    return f"ETH-{digest[:4]}-{digest[4:]}"


def format_certificate_date(iso_str: Optional[str] = None) -> str:
    if iso_str:
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            return dt.strftime("%B %d, %Y")
        except Exception:
            pass
    return datetime.now(timezone.utc).strftime("%B %d, %Y")


def _fit_font(draw: ImageDraw.ImageDraw, text: str, font_fn, start_size: int, min_size: int, max_width: int):
    size = start_size
    while size >= min_size:
        f = font_fn(size)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_width:
            return f
        size -= 2
    return font_fn(min_size)


def _draw_centered(draw: ImageDraw.ImageDraw, y: int, text: str, font, fill):
    draw.text((CERT_WIDTH // 2, y), text, font=font, fill=fill, anchor="mm")


def _paste_circular_verified_logo(img: Image.Image, draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    """Render the Verified Seal centered at (cx, cy) featuring the circular company logo."""
    radius = 66
    # Outer metallic gold ring & crisp white circular medallion
    draw.ellipse([cx - radius - 8, cy - radius - 8, cx + radius + 8, cy + radius + 8], fill=_GOLD, outline=_NAVY, width=3)
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=_WHITE, outline=_GOLD_DARK, width=2)

    logo_path = _find_logo_path()
    if logo_path:
        try:
            logo = Image.open(logo_path).convert("RGBA")
            # Crop tightly to non-white circular content so non-square margins stay dead-center
            rgb = logo.convert("RGB")
            non_white = rgb.point(lambda p: 255 if p < 240 else 0).convert("L")
            bbox = non_white.getbbox()
            if bbox:
                bw = bbox[2] - bbox[0]
                bh = bbox[3] - bbox[1]
                side = min(bw, bh)
                cx_l = (bbox[0] + bbox[2]) // 2
                cy_l = (bbox[1] + bbox[3]) // 2
                # Inset by ~5% to remove the outer thin hairline ring cleanly inside our gold medallion
                half = max(10, int(side * 0.450))
                logo = logo.crop((cx_l - half, cy_l - half, cx_l + half, cy_l + half))
            dia = (radius - 5) * 2
            logo_resized = logo.resize((dia, dia), Image.Resampling.LANCZOS)
            mask = Image.new("L", (dia, dia), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, dia, dia], fill=255)
            img.paste(logo_resized, (cx - (dia // 2), cy - (dia // 2)), mask)
        except Exception:
            draw.text((cx, cy - 6), "EDTECH HUB", font=_sans_bold(15), fill=_NAVY, anchor="mm")
    else:
        draw.text((cx, cy - 6), "EDTECH HUB", font=_sans_bold(15), fill=_NAVY, anchor="mm")

    # Gold "VERIFIED" ribbon badge neatly anchored at the base of the logo seal
    pill_w, pill_h = 114, 28
    px0, py0 = cx - pill_w // 2, cy + radius - 14
    px1, py1 = cx + pill_w // 2, py0 + pill_h
    draw.rounded_rectangle([px0, py0, px1, py1], radius=14, fill=_NAVY, outline=_GOLD, width=2)
    draw.text((cx, (py0 + py1) // 2), "VERIFIED", font=_sans_bold(14), fill=_WHITE, anchor="mm")


def render_certificate_image(
    teacher_name: str,
    school: str = "",
    subject: str = "",
    completion_date: Optional[str] = None,
    cert_id: Optional[str] = None,
    wa_id: str = "",
) -> Image.Image:
    """Create the EdTech Hub Certificate of Completion PIL Image."""
    img = Image.new("RGB", (CERT_WIDTH, CERT_HEIGHT), _CREAM)
    draw = ImageDraw.Draw(img)

    # Outer & inner decorative borders
    draw.rectangle([34, 34, CERT_WIDTH - 34, CERT_HEIGHT - 34], outline=_NAVY, width=10)
    draw.rectangle([56, 56, CERT_WIDTH - 56, CERT_HEIGHT - 56], outline=_GOLD, width=3)
    draw.rectangle([68, 68, CERT_WIDTH - 68, CERT_HEIGHT - 68], outline=_RULE, width=1)

    # Subtle corner accents
    c_len = 38
    for cx, cy, sx, sy in (
        (56, 56, 1, 1),
        (CERT_WIDTH - 56, 56, -1, 1),
        (56, CERT_HEIGHT - 56, 1, -1),
        (CERT_WIDTH - 56, CERT_HEIGHT - 56, -1, -1),
    ):
        draw.line([(cx, cy + sy * c_len), (cx + sx * c_len, cy)], fill=_GOLD, width=3)

    # Company header centered at top (clean tracked serif/sans wordmark)
    _draw_centered(draw, 148, "E D T E C H   H U B", _sans_bold(24), _ROYAL)
    _draw_centered(draw, 222, "CERTIFICATE OF COMPLETION", _serif_bold(52), _NAVY)

    # Gold divider line under main heading
    div_y = 280
    draw.line([(CERT_WIDTH // 2 - 210, div_y), (CERT_WIDTH // 2 + 210, div_y)], fill=_GOLD, width=4)

    _draw_centered(draw, 350, "THIS CERTIFICATE IS PROUDLY PRESENTED TO", _sans_bold(19), _SLATE)

    # Recipient's actual name (classic serif display face)
    display_name = (teacher_name or "").strip() or "Valued Educator"
    if len(display_name) > 48:
        display_name = display_name[:45] + "..."
    name_font = _fit_font(draw, display_name, _serif_bold, start_size=60, min_size=34, max_width=1180)
    name_y = 434
    _draw_centered(draw, name_y, display_name, name_font, _NAVY)

    # Name underline
    draw.line([(CERT_WIDTH // 2 - 360, 496), (CERT_WIDTH // 2 + 360, 496)], fill=_RULE, width=2)

    # Subject & School line (omitted cleanly if blank; no cohort text)
    meta_parts = [p.strip() for p in (subject, school) if p and p.strip()]
    if meta_parts:
        meta_line = "  |  ".join(meta_parts)
        if len(meta_line) > 82:
            meta_line = meta_line[:79] + "..."
        meta_font = _fit_font(draw, meta_line, _sans, start_size=24, min_size=17, max_width=1200)
        _draw_centered(draw, 540, meta_line, meta_font, _SLATE)

    # Course citation
    _draw_centered(draw, 616, "For successfully completing all modules and hands-on prompt practice in", _sans(22), _MUTED)
    _draw_centered(draw, 682, "AI for Teachers", _serif_bold(42), _DEEP_BLUE)
    _draw_centered(
        draw,
        740,
        "AI Foundations  |  Classroom Integration  |  Prompt Practice Sandbox  |  Assessment",
        _sans(19),
        _MUTED,
    )

    # Footer row: Date (left), Verified Company Logo Seal (center), Cert ID (right)
    footer_y = 936
    left_cx = 310
    right_cx = CERT_WIDTH - 310
    center_cx = CERT_WIDTH // 2

    date_str = format_certificate_date(completion_date)
    cid = cert_id or make_certificate_id(wa_id or display_name, completion_date)

    # Left date block
    draw.text((left_cx, footer_y - 6), date_str, font=_sans_bold(22), fill=_NAVY, anchor="mm")
    draw.line([(left_cx - 140, footer_y + 24), (left_cx + 140, footer_y + 24)], fill=_SLATE, width=2)
    draw.text((left_cx, footer_y + 48), "DATE ISSUED", font=_sans_bold(14), fill=_MUTED, anchor="mm")

    # Center verified seal with official company logo
    _paste_circular_verified_logo(img, draw, center_cx, footer_y + 12)

    # Right certificate ID block
    draw.text((right_cx, footer_y - 6), cid, font=_sans_bold(22), fill=_NAVY, anchor="mm")
    draw.line([(right_cx - 140, footer_y + 24), (right_cx + 140, footer_y + 24)], fill=_SLATE, width=2)
    draw.text((right_cx, footer_y + 48), "CERTIFICATE ID", font=_sans_bold(14), fill=_MUTED, anchor="mm")

    return img


def generate_certificate_png(
    teacher_name: str,
    school: str = "",
    subject: str = "",
    completion_date: Optional[str] = None,
    cert_id: Optional[str] = None,
    wa_id: str = "",
) -> bytes:
    img = render_certificate_image(
        teacher_name=teacher_name,
        school=school,
        subject=subject,
        completion_date=completion_date,
        cert_id=cert_id,
        wa_id=wa_id,
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def generate_certificate_pdf(
    teacher_name: str,
    school: str = "",
    subject: str = "",
    completion_date: Optional[str] = None,
    cert_id: Optional[str] = None,
    wa_id: str = "",
) -> bytes:
    img = render_certificate_image(
        teacher_name=teacher_name,
        school=school,
        subject=subject,
        completion_date=completion_date,
        cert_id=cert_id,
        wa_id=wa_id,
    )
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=150.0, title=f"EdTech Hub Certificate - {teacher_name}")
    return buf.getvalue()
