"""
bot/certificate.py

Generates crisp landscape PNG and printable PDF Completion Certificates
for educators completing Introduction to AI for Teachers in Ethiopia.
Uses Pillow's bundled FreeType scalable font so typography renders identically
across Windows dev and Vercel Linux serverless environments without external fonts.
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
_GOLD = (217, 119, 6)       # #D97706
_LIGHT_GOLD = (245, 158, 11)
_SLATE = (71, 85, 105)      # #475569
_MUTED = (100, 116, 139)    # #64748B
_RULE = (203, 213, 225)     # #CBD5E1
_CREAM = (253, 252, 248)    # #FDFCF8
_WHITE = (255, 255, 255)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _find_logo_path() -> Optional[str]:
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in (
        os.path.join("public", "media", "logo.png"),
        os.path.join("media", "logo.png"),
        os.path.join("public", "logo.png"),
    ):
        candidate = os.path.join(base, rel)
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


def _fit_font(draw: ImageDraw.ImageDraw, text: str, start_size: int, min_size: int, max_width: int):
    size = start_size
    while size >= min_size:
        f = _font(size)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_width:
            return f
        size -= 3
    return _font(min_size)


def _draw_centered(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font,
    fill,
    stroke_width: int = 0,
):
    draw.text(
        (CERT_WIDTH // 2, y),
        text,
        font=font,
        fill=fill,
        anchor="mm",
        stroke_width=stroke_width,
        stroke_fill=fill,
    )


def render_certificate_image(
    teacher_name: str,
    school: str = "",
    subject: str = "",
    completion_date: Optional[str] = None,
    cert_id: Optional[str] = None,
    wa_id: str = "",
) -> Image.Image:
    """Create the certificate PIL Image."""
    img = Image.new("RGB", (CERT_WIDTH, CERT_HEIGHT), _CREAM)
    draw = ImageDraw.Draw(img)

    # Outer & inner decorative borders
    draw.rectangle([34, 34, CERT_WIDTH - 34, CERT_HEIGHT - 34], outline=_NAVY, width=10)
    draw.rectangle([56, 56, CERT_WIDTH - 56, CERT_HEIGHT - 56], outline=_GOLD, width=3)
    draw.rectangle([68, 68, CERT_WIDTH - 68, CERT_HEIGHT - 68], outline=_RULE, width=1)

    # Corner accents
    c_len = 38
    for cx, cy, sx, sy in (
        (56, 56, 1, 1),
        (CERT_WIDTH - 56, 56, -1, 1),
        (56, CERT_HEIGHT - 56, 1, -1),
        (CERT_WIDTH - 56, CERT_HEIGHT - 56, -1, -1),
    ):
        draw.line([(cx, cy + sy * c_len), (cx + sx * c_len, cy)], fill=_GOLD, width=3)

    # Logo emblem centered at top
    logo_path = _find_logo_path()
    logo_bottom_y = 195
    if logo_path:
        try:
            logo = Image.open(logo_path).convert("RGBA")
            target_h = 115
            ratio = target_h / max(1, logo.height)
            target_w = max(1, int(logo.width * ratio))
            logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)
            lx = (CERT_WIDTH - target_w) // 2
            ly = 86
            img.paste(logo, (lx, ly), logo)
            logo_bottom_y = ly + target_h + 28
        except Exception:
            pass

    # Title headers
    _draw_centered(draw, logo_bottom_y + 10, "EDTECH HUB  |  ETHIOPIAN EDUCATORS EDITION", _font(21), _ROYAL, stroke_width=1)
    _draw_centered(draw, logo_bottom_y + 72, "CERTIFICATE OF COMPLETION", _font(56), _NAVY, stroke_width=2)

    # Divider line under title
    div_y = logo_bottom_y + 124
    draw.line([(CERT_WIDTH // 2 - 190, div_y), (CERT_WIDTH // 2 + 190, div_y)], fill=_GOLD, width=4)

    _draw_centered(draw, div_y + 48, "THIS CERTIFICATE IS PROUDLY PRESENTED TO", _font(21), _SLATE)

    # Recipient name
    display_name = (teacher_name or "Valued Educator").strip()
    if len(display_name) > 48:
        display_name = display_name[:45] + "..."
    name_font = _fit_font(draw, display_name, start_size=64, min_size=36, max_width=1180)
    name_y = div_y + 122
    _draw_centered(draw, name_y, display_name, name_font, _NAVY, stroke_width=1)

    # Name underline
    draw.line([(CERT_WIDTH // 2 - 340, name_y + 52), (CERT_WIDTH // 2 + 340, name_y + 52)], fill=_RULE, width=2)

    # School / Subject line
    meta_parts = [p.strip() for p in (subject, school) if p and p.strip()]
    meta_line = "  |  ".join(meta_parts) if meta_parts else "Educator Cohort - Ethiopia"
    if len(meta_line) > 78:
        meta_line = meta_line[:75] + "..."
    meta_font = _fit_font(draw, meta_line, start_size=25, min_size=18, max_width=1200)
    _draw_centered(draw, name_y + 92, meta_line, meta_font, _SLATE)

    # Course citation
    _draw_centered(draw, name_y + 158, "For successfully completing Module 1 & Prompt Practice in the course", _font(22), _MUTED)
    _draw_centered(
        draw,
        name_y + 206,
        "Introduction to Artificial Intelligence (AI) for Teachers in Ethiopia",
        _font(33),
        _DEEP_BLUE,
        stroke_width=1,
    )
    _draw_centered(
        draw,
        name_y + 252,
        "AI Foundations  |  Classroom Integration  |  Prompt Engineering Sandbox  |  Module Assessment",
        _font(20),
        _MUTED,
    )

    # Footer row: Date (left), Seal (center), Cert ID (right)
    footer_y = 955
    left_cx = 310
    right_cx = CERT_WIDTH - 310
    center_cx = CERT_WIDTH // 2

    date_str = format_certificate_date(completion_date)
    cid = cert_id or make_certificate_id(wa_id or display_name, completion_date)

    # Left date block
    draw.text((left_cx, footer_y - 10), date_str, font=_font(23), fill=_NAVY, anchor="mm")
    draw.line([(left_cx - 140, footer_y + 18), (left_cx + 140, footer_y + 18)], fill=_SLATE, width=2)
    draw.text((left_cx, footer_y + 42), "DATE ISSUED", font=_font(16), fill=_MUTED, anchor="mm")

    # Center verified seal
    draw.ellipse([center_cx - 64, footer_y - 44, center_cx + 64, footer_y + 84], fill=_GOLD, outline=_NAVY, width=3)
    draw.ellipse([center_cx - 52, footer_y - 32, center_cx + 52, footer_y + 72], fill=_NAVY, outline=_LIGHT_GOLD, width=2)
    draw.text((center_cx, footer_y + 8), "VERIFIED", font=_font(16), fill=_LIGHT_GOLD, anchor="mm", stroke_width=1, stroke_fill=_LIGHT_GOLD)
    draw.text((center_cx, footer_y + 32), "EDTECH HUB", font=_font(13), fill=_WHITE, anchor="mm")

    # Right certificate ID block
    draw.text((right_cx, footer_y - 10), cid, font=_font(23), fill=_NAVY, anchor="mm")
    draw.line([(right_cx - 140, footer_y + 18), (right_cx + 140, footer_y + 18)], fill=_SLATE, width=2)
    draw.text((right_cx, footer_y + 42), "CERTIFICATE ID  |  EDTECH PORTAL", font=_font(16), fill=_MUTED, anchor="mm")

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
    img.save(buf, format="PDF", resolution=150.0)
    return buf.getvalue()
