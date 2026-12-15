#!/usr/bin/env python3
"""Render and review the four local JPEGs for the preprocessing 'covers' command.

Generates the four mandatory episode covers from an episode JSON spec
(see ../assets/publish-covers-template.json) using 100% bundled SIL OFL fonts:
  1. cover_16x9_A_*.jpg (1920x1080) — Poetic vertical calligraphy + cinnabar seal
  2. cover_16x9_B_*.jpg (1920x1080) — High-CTR emotional portrait + bold hook
  3. cover_4x3_xiaohongshu.jpg (1440x1080) — 4:3 landscape cover for Xiaohongshu
  4. cover_3x4_vertical.jpg (1080x1440) — 3:4 vertical cover for Douyin / Toutiao mobile feeds

Hard pre-flight guards built in:
  - Rejects non-Hanzi characters (spaces, middots, digits, Latin) in any string
    rendered with SourceHanSerifSC-Heavy.ttf, preventing subset tofu boxes (□).
  - Rejects third-party animation studio / benchmark names on public covers.
"""
from __future__ import annotations

import re
import struct
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from episode_standards import (BRAND, COVER_HANDOFF_FORMAT, COVER_LAYOUTS, cover_filename, cover_preview_id,
                               fingerprint, hash_file)
from poem_index import episode_slug
from preprocess import QA_DIR, REVIEW_RECORD, read_json, require, write_json

SKILL_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = SKILL_ROOT.parent / "shared" / "assets" / "fonts"
F_BRUSH = str(FONTS_DIR / "MaShanZheng-Regular.ttf")
F_SERIF = str(FONTS_DIR / "SourceHanSerifSC-Heavy.ttf")
F_WENKAI = str(FONTS_DIR / "LXGWWenKai-Medium.ttf")


@lru_cache(maxsize=16)
def _ttf_cmap(font_path: str) -> frozenset[int]:
    """Return Unicode codepoints supported by a TTF/OTF font via its cmap table."""
    data = Path(font_path).read_bytes()
    num_tables = struct.unpack(">H", data[4:6])[0]
    cmap_off = None
    for i in range(num_tables):
        tag, _, off, _ = struct.unpack(">4sIII", data[12 + i * 16 : 28 + i * 16])
        if tag == b"cmap":
            cmap_off = off
            break
    if cmap_off is None:
        return frozenset()
    n_sub = struct.unpack(">H", data[cmap_off + 2 : cmap_off + 4])[0]
    chars: set[int] = set()
    for i in range(n_sub):
        _, _, sub_off = struct.unpack(">HHI", data[cmap_off + 4 + i * 8 : cmap_off + 12 + i * 8])
        off = cmap_off + sub_off
        fmt = struct.unpack(">H", data[off : off + 2])[0]
        if fmt == 4:
            seg_cnt = struct.unpack(">H", data[off + 6 : off + 8])[0] // 2
            end_base = off + 14
            start_base = end_base + seg_cnt * 2 + 2
            for s in range(seg_cnt):
                ec = struct.unpack(">H", data[end_base + s * 2 : end_base + s * 2 + 2])[0]
                sc = struct.unpack(">H", data[start_base + s * 2 : start_base + s * 2 + 2])[0]
                if sc == 0xFFFF:
                    continue
                chars.update(range(sc, ec + 1))
        elif fmt == 12:
            n_grp = struct.unpack(">I", data[off + 12 : off + 16])[0]
            for g in range(n_grp):
                sc, ec, _ = struct.unpack(">III", data[off + 16 + g * 12 : off + 28 + g * 12])
                chars.update(range(sc, ec + 1))
    return frozenset(chars)


def _char_font(font_path: str, font_size: int, ch: str, primary: ImageFont.FreeTypeFont,
               fallback_cache: dict[int, ImageFont.FreeTypeFont]) -> ImageFont.FreeTypeFont:
    if ord(ch) in _ttf_cmap(font_path) or font_path == F_WENKAI:
        return primary
    fb_size = max(12, int(round(font_size * 0.88))) if font_path == F_BRUSH else font_size
    if fb_size not in fallback_cache:
        fallback_cache[fb_size] = ImageFont.truetype(F_WENKAI, fb_size)
    return fallback_cache[fb_size]


def _measure_h_text(text: str, font_path: str, font_size: int) -> tuple[int, int, int, int]:
    primary = ImageFont.truetype(font_path, font_size)
    if all(ord(ch) in _ttf_cmap(font_path) for ch in text) or font_path == F_WENKAI:
        return primary.getbbox(text)
    fb_cache: dict[int, ImageFont.FreeTypeFont] = {}
    ref_bb = primary.getbbox("国")
    ref_cy = (ref_bb[1] + ref_bb[3]) / 2.0
    x = 0.0
    min_y, max_y = ref_bb[1], ref_bb[3]
    for ch in text:
        f = _char_font(font_path, font_size, ch, primary, fb_cache)
        bb = f.getbbox(ch)
        if f is not primary:
            cy = (bb[1] + bb[3]) / 2.0
            dy = ref_cy - cy
            min_y = min(min_y, int(round(bb[1] + dy)))
            max_y = max(max_y, int(round(bb[3] + dy)))
        else:
            min_y = min(min_y, bb[1])
            max_y = max(max_y, bb[3])
        x += f.getlength(ch)
    return (0, min_y, int(round(x)), max_y)


def _draw_h_text(
    td: ImageDraw.ImageDraw,
    sd: ImageDraw.ImageDraw | None,
    pos: tuple[int, int],
    text: str,
    font_path: str,
    font_size: int,
    fill: tuple[int, int, int, int],
    shadow_fill: tuple[int, int, int, int] | None = None,
    shadow_offset: tuple[int, int] = (0, 0),
) -> int:
    primary = ImageFont.truetype(font_path, font_size)
    x0, y0 = pos
    if all(ord(ch) in _ttf_cmap(font_path) for ch in text) or font_path == F_WENKAI:
        if sd is not None and shadow_fill is not None:
            sd.text((x0 + shadow_offset[0], y0 + shadow_offset[1]), text, font=primary, fill=shadow_fill)
        td.text((x0, y0), text, font=primary, fill=fill)
        bb = primary.getbbox(text)
        return bb[2] - bb[0]
    fb_cache: dict[int, ImageFont.FreeTypeFont] = {}
    ref_bb = primary.getbbox("国")
    ref_cy = (ref_bb[1] + ref_bb[3]) / 2.0
    cur_x = float(x0)
    for ch in text:
        f = _char_font(font_path, font_size, ch, primary, fb_cache)
        bb = f.getbbox(ch)
        dy = 0 if f is primary else int(round(ref_cy - (bb[1] + bb[3]) / 2.0))
        if sd is not None and shadow_fill is not None:
            sd.text((int(round(cur_x)) + shadow_offset[0], y0 + dy + shadow_offset[1]), ch, font=f, fill=shadow_fill)
        td.text((int(round(cur_x)), y0 + dy), ch, font=f, fill=fill)
        cur_x += f.getlength(ch)
    return int(round(cur_x - x0))

BANNED_PUBLIC_BRANDS = tuple(
    str(name).lower()
    for name in (BRAND.get("publish_kit") or {}).get(
        "banned_public_studio_names",
        ("追光", "light chaser", "lightchaser", "皮克斯", "pixar", "吉卜力", "ghibli", "迪士尼", "disney"),
    )
)

CJK_ONLY_RE = re.compile(r"^[\u4e00-\u9fff]+$")


def _assert_public_brand_safe(texts: list[tuple[str, str]]) -> None:
    issues: list[str] = []
    for field, value in texts:
        low = value.lower()
        for banned in BANNED_PUBLIC_BRANDS:
            if banned in low:
                issues.append(f"{field}: forbidden public studio/brand reference '{banned}' in {value!r}")
    if issues:
        raise ValueError("PUBLIC BRAND-SAFETY CHECK FAILED:\n  - " + "\n  - ".join(issues))


def _assert_pure_hanzi_for_heavy_serif(field: str, text: str) -> None:
    if not text or not CJK_ONLY_RE.match(text):
        bad = sorted({ch for ch in text if not ("\u4e00" <= ch <= "\u9fff")})
        raise ValueError(
            f"{field}: SourceHanSerifSC-Heavy.ttf is a CJK subset and must receive pure Hanzi only "
            f"(found non-Hanzi chars {bad} in {text!r}). Remove spaces/punctuation or move mixed text to LXGWWenKai."
        )


def _resolve_path(raw: str, base_dir: Path) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (base_dir / p)


def fit_cover(im: Image.Image, tw: int, th: int, cx: float = 0.5, cy: float = 0.5) -> Image.Image:
    sw, sh = im.size
    scale = max(tw / sw, th / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    rs = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = max(0, min(nw - tw, int(round((nw - tw) * cx))))
    y0 = max(0, min(nh - th, int(round((nh - th) * cy))))
    return rs.crop((x0, y0, x0 + tw, y0 + th))


def add_radial_glow(
    canvas: Image.Image,
    center: tuple[int, int],
    radii: tuple[int, int],
    color: tuple[int, int, int],
    max_alpha: int,
) -> Image.Image:
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    rx, ry = radii
    steps = 36
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(max_alpha * ((1.0 - t) ** 1.65))
        if a <= 0:
            continue
        crx, cry = int(rx * t), int(ry * t)
        d.ellipse([cx - crx, cy - cry, cx + crx, cy + cry], fill=(*color, a))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=38))
    return Image.alpha_composite(canvas.convert("RGBA"), layer)


def draw_vertical_text(
    canvas: Image.Image,
    text: str,
    font_path: str,
    font_size: int,
    x_center: int,
    y_top: int,
    gap: int,
    fill: tuple[int, int, int, int],
    shadow_fill: tuple[int, int, int, int] | None = None,
    shadow_blur: int = 16,
    shadow_offset: tuple[int, int] = (0, 4),
    accent_indices: set[int] | None = None,
    accent_fill: tuple[int, int, int, int] | None = None,
) -> tuple[int, Image.Image]:
    font = ImageFont.truetype(font_path, font_size)
    fb_cache: dict[int, ImageFont.FreeTypeFont] = {}
    w, h = canvas.size
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)

    cur_y = y_top
    for idx, ch in enumerate(text):
        ch_font = _char_font(font_path, font_size, ch, font, fb_cache)
        bbox = ch_font.getbbox(ch)
        cw = bbox[2] - bbox[0]
        ch_h = bbox[3] - bbox[1]
        tx = x_center - cw // 2 - bbox[0]
        ty = cur_y - bbox[1]
        col = accent_fill if (accent_indices and accent_fill and idx in accent_indices) else fill
        if shadow_fill:
            sd.text((tx + shadow_offset[0], ty + shadow_offset[1]), ch, font=ch_font, fill=shadow_fill)
        td.text((tx, ty), ch, font=ch_font, fill=col)
        cur_y += ch_h + gap

    out = canvas.convert("RGBA")
    if shadow_fill:
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        out = Image.alpha_composite(out, shadow_layer)
    out = Image.alpha_composite(out, text_layer)
    return cur_y, out


def draw_seal(canvas: Image.Image, text: str, cx: int, cy: int, size: int = 86) -> Image.Image:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    half = size // 2
    d.rounded_rectangle([cx - half + 2, cy - half + 4, cx + half + 2, cy + half + 4], radius=6, fill=(20, 10, 10, 95))
    d.rounded_rectangle([cx - half, cy - half, cx + half, cy + half], radius=6, fill=(162, 40, 42, 242), outline=(136, 30, 32, 255), width=3)
    d.rounded_rectangle([cx - half + 5, cy - half + 5, cx + half - 5, cy + half - 5], radius=3, outline=(246, 236, 218, 125), width=1)
    f = ImageFont.truetype(F_BRUSH, int(size * 0.44))
    y_starts = [cy - int(size * 0.38), cy + int(size * 0.02)] if len(text) == 2 else [cy - int(size * 0.22)]
    for ch, ys in zip(text, y_starts):
        bb = f.getbbox(ch)
        cw = bb[2] - bb[0]
        d.text((cx - cw // 2 - bb[0], ys - bb[1]), ch, font=f, fill=(248, 242, 230, 250))
    return Image.alpha_composite(canvas.convert("RGBA"), layer)


def draw_badge(canvas: Image.Image, text: str, x: int, y: int, align: str = "left") -> Image.Image:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = ImageFont.truetype(F_WENKAI, 34)
    bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 26, 14
    bw = tw + px * 2
    if align == "right":
        x = x - bw
    box = [x, y, x + bw, y + th + py * 2]
    d.rounded_rectangle(box, radius=8, fill=(18, 26, 28, 178), outline=(235, 224, 198, 115), width=2)
    d.rectangle([x + 12, y + 12, x + 17, y + th + py * 2 - 12], fill=(176, 48, 48, 240))
    d.text((x + px + 6 - bb[0], y + py - bb[1]), text, font=f, fill=(248, 243, 232, 245))
    return Image.alpha_composite(canvas.convert("RGBA"), layer)


def build_cover_a(spec: dict[str, Any], cfg: dict[str, Any], base_dir: Path, out_dir: Path) -> Path:
    """16:9 Cover A — Poetic vertical calligraphy + cinnabar seal."""
    W, H = 1920, 1080
    img_path = _resolve_path(cfg["keyframe"], base_dir)
    cx, cy = float(cfg.get("crop_cx", 0.35)), float(cfg.get("crop_cy", 0.50))
    side = cfg.get("side", "right")
    dark = bool(cfg.get("dark_theme", False))

    title = spec["title"]
    author = spec["author"]
    seal = spec["seal"]
    badge = cfg["badge"]
    col1 = cfg["verse_col_1"]
    col2 = cfg["verse_col_2"]
    _assert_pure_hanzi_for_heavy_serif("cover_a.verse_col_1", col1)
    _assert_pure_hanzi_for_heavy_serif("cover_a.verse_col_2", col2)

    base = fit_cover(Image.open(img_path).convert("RGB"), W, H, cx=cx, cy=cy)
    glow_center = (1430, 500) if side == "right" else (490, 500)
    glow_rgb = (14, 20, 28) if dark else (252, 247, 236)
    canvas = add_radial_glow(base.convert("RGBA"), glow_center, (620, 560), glow_rgb, 155 if dark else 145)

    badge_x = 64 if side == "right" else 1480
    canvas = draw_badge(canvas, badge, badge_x, 58)

    ink_title = (248, 243, 230, 255) if dark else (22, 30, 34, 255)
    ink_author = (224, 218, 204, 248) if dark else (46, 58, 56, 248)
    ink_verse = (246, 240, 228, 252) if dark else (24, 34, 38, 252)
    halo = (10, 14, 20, 235) if dark else (255, 250, 238, 235)
    accent_col = (232, 168, 92, 255) if dark else (158, 42, 43, 255)

    title_parts = [p for p in title.split("\n") if p]
    multi_title = len(title_parts) > 1
    main_title = title_parts[0]
    sub_title = title_parts[1] if multi_title else ""

    title_size = int(cfg.get("title_size", (174 if multi_title else (205 if len(main_title) <= 3 else 168))))
    title_x = (1690 if side == "right" else 230) if multi_title else (1640 if side == "right" else 280)
    y_after, canvas = draw_vertical_text(
        canvas, main_title, F_BRUSH, title_size, title_x, 110 if multi_title else 116, 16,
        fill=ink_title, shadow_fill=halo, shadow_blur=24, shadow_offset=(0, 0),
    )
    y_auth, canvas = draw_vertical_text(
        canvas, author, F_WENKAI, 44, title_x, y_after + 22, 10,
        fill=ink_author, shadow_fill=halo, shadow_blur=14, shadow_offset=(0, 0),
    )
    canvas = draw_seal(canvas, seal, title_x, y_auth + 50, size=76)

    if multi_title:
        sub_x = title_x - 122 if side == "right" else title_x + 122
        sub_sz = int(cfg.get("subtitle_title_size", min(84, max(58, int(620 / max(1, len(sub_title)))))))
        _, canvas = draw_vertical_text(
            canvas, sub_title, F_BRUSH, sub_sz, sub_x, 168, 12,
            fill=ink_title, shadow_fill=halo, shadow_blur=20, shadow_offset=(0, 0),
        )

    shift_x = 128 if multi_title else 0
    rule_x = (1490 - shift_x) if side == "right" else (430 + shift_x)
    line_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(line_layer).rectangle([rule_x, 154, rule_x + 3, 910], fill=(158, 42, 43, 155))
    canvas = Image.alpha_composite(canvas, line_layer)

    c1_x, c2_x = (1385 - shift_x, 1260 - shift_x) if side == "right" else (535 + shift_x, 660 + shift_x)
    v_size = int(cfg.get("verse_size", 74 if max(len(col1), len(col2)) <= 7 else 64))
    acc1 = set(cfg.get("accent_indices_1", []))
    acc2 = set(cfg.get("accent_indices_2", []))

    _, canvas = draw_vertical_text(
        canvas, col1, F_SERIF, v_size, c1_x, 174, 20,
        fill=ink_verse, shadow_fill=halo, shadow_blur=18, shadow_offset=(0, 0),
        accent_indices=acc1, accent_fill=accent_col,
    )
    _, canvas = draw_vertical_text(
        canvas, col2, F_SERIF, v_size, c2_x, 232, 20,
        fill=ink_verse, shadow_fill=halo, shadow_blur=18, shadow_offset=(0, 0),
        accent_indices=acc2, accent_fill=accent_col,
    )

    out_p = out_dir / cfg["output_name"]
    canvas.convert("RGB").save(out_p, quality=96, subsampling=0)
    return out_p


def build_cover_b(spec: dict[str, Any], cfg: dict[str, Any], base_dir: Path, out_dir: Path) -> Path:
    """16:9 Cover B — High-CTR emotional portrait + bold two-line hook."""
    W, H = 1920, 1080
    img_path = _resolve_path(cfg["keyframe"], base_dir)
    cx, cy = float(cfg.get("crop_cx", 0.60)), float(cfg.get("crop_cy", 0.45))
    text_side = cfg.get("text_side", "left")

    title = spec["title"]
    seal = spec["seal"]
    badge = cfg["badge"]
    meta_line = cfg["meta_line"]
    hook_1 = cfg["hook_line_1"]
    hook_2 = cfg["hook_line_2"]
    tagline = cfg.get("tagline", "")
    _assert_pure_hanzi_for_heavy_serif("cover_b.hook_line_1", hook_1)
    _assert_pure_hanzi_for_heavy_serif("cover_b.hook_line_2", hook_2)

    base = fit_cover(Image.open(img_path).convert("RGB"), W, H, cx=cx, cy=cy)
    canvas = base.convert("RGBA")

    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    span_w = 1080
    if text_side == "left":
        for x in range(span_w):
            t = 1.0 - (x / float(span_w))
            gd.line([(x, 0), (x, H)], fill=(20, 16, 14, int(176 * (t ** 1.45))))
    else:
        for dx in range(span_w):
            x = W - 1 - dx
            t = 1.0 - (dx / float(span_w))
            gd.line([(x, 0), (x, H)], fill=(20, 16, 14, int(176 * (t ** 1.45))))
    canvas = Image.alpha_composite(canvas, grad)

    x0 = 72 if text_side == "left" else 1020
    canvas = draw_badge(canvas, badge, x0, 62)

    tl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td, sd = ImageDraw.Draw(tl), ImageDraw.Draw(sl)

    title_parts = [p for p in title.split("\n") if p]
    multi_title = len(title_parts) > 1
    main_title = title_parts[0]
    sub_title = title_parts[1] if multi_title else ""

    title_size = int(cfg.get("title_size", (176 if multi_title else (240 if len(main_title) <= 3 else 190))))
    t_y = 158 if multi_title else 198
    t_w = _draw_h_text(td, sd, (x0, t_y), main_title, F_BRUSH, title_size,
                       fill=(252, 246, 232, 255), shadow_fill=(14, 10, 8, 220), shadow_offset=(4, 8))
    if multi_title:
        sub_sz = int(cfg.get("subtitle_title_size", 94))
        _draw_h_text(td, sd, (x0 + 2, 348), sub_title, F_BRUSH, sub_sz,
                     fill=(248, 238, 214, 252), shadow_fill=(14, 10, 8, 220), shadow_offset=(4, 6))

    meta_y = 472 if multi_title else 460
    f_sub = ImageFont.truetype(F_WENKAI, 46)
    sd.text((x0 + 10, meta_y + 4), meta_line, font=f_sub, fill=(14, 10, 8, 210))
    td.text((x0 + 8, meta_y), meta_line, font=f_sub, fill=(242, 212, 152, 250))

    td.rectangle([x0 + 8, 542, x0 + 688, 546], fill=(228, 176, 98, 215))

    hook_size = int(cfg.get("hook_size", 78 if max(len(hook_1), len(hook_2)) <= 8 else 68))
    f_hook = ImageFont.truetype(F_SERIF, hook_size)
    sd.text((x0 + 8, 594), hook_1, font=f_hook, fill=(14, 10, 8, 230))
    td.text((x0 + 4, 588), hook_1, font=f_hook, fill=(255, 250, 238, 255))
    sd.text((x0 + 8, 706), hook_2, font=f_hook, fill=(14, 10, 8, 230))
    td.text((x0 + 4, 700), hook_2, font=f_hook, fill=(248, 200, 118, 255))

    f_tag = ImageFont.truetype(F_WENKAI, 36)
    sd.text((x0 + 10, 856), tagline, font=f_tag, fill=(12, 10, 8, 210))
    td.text((x0 + 8, 852), tagline, font=f_tag, fill=(238, 232, 220, 235))

    sl = sl.filter(ImageFilter.GaussianBlur(radius=16))
    canvas = Image.alpha_composite(canvas, sl)
    canvas = Image.alpha_composite(canvas, tl)
    canvas = draw_seal(canvas, seal, x0 + t_w + 68, 250 if multi_title else 336, size=88)

    out_p = out_dir / cfg["output_name"]
    canvas.convert("RGB").save(out_p, quality=96, subsampling=0)
    return out_p


def build_cover_4x3(spec: dict[str, Any], cfg: dict[str, Any], base_dir: Path, out_dir: Path) -> Path:
    """4:3 Landscape Cover (1440x1080) — Xiaohongshu cover (supports 'emotional' and 'poetic' styles)."""
    W, H = 1440, 1080
    img_path = _resolve_path(cfg["keyframe"], base_dir)
    style = cfg.get("style", "emotional")
    title = spec["title"]
    author = spec["author"]
    seal = spec["seal"]

    if style == "poetic":
        cx, cy = float(cfg.get("crop_cx", 0.35)), float(cfg.get("crop_cy", 0.50))
        side = cfg.get("side", "right")
        dark = bool(cfg.get("dark_theme", False))
        badge = cfg["badge"]
        col1 = cfg["verse_col_1"]
        col2 = cfg["verse_col_2"]
        _assert_pure_hanzi_for_heavy_serif("cover_4x3.verse_col_1", col1)
        _assert_pure_hanzi_for_heavy_serif("cover_4x3.verse_col_2", col2)

        base = fit_cover(Image.open(img_path).convert("RGB"), W, H, cx=cx, cy=cy)
        glow_center = (1060, 500) if side == "right" else (380, 500)
        glow_rgb = (14, 20, 28) if dark else (252, 247, 236)
        canvas = add_radial_glow(base.convert("RGBA"), glow_center, (490, 540), glow_rgb, 155 if dark else 145)

        if side == "right":
            canvas = draw_badge(canvas, badge, 52, 52, align="left")
        else:
            canvas = draw_badge(canvas, badge, W - 52, 52, align="right")

        ink_title = (248, 243, 230, 255) if dark else (22, 30, 34, 255)
        ink_author = (224, 218, 204, 248) if dark else (46, 58, 56, 248)
        ink_verse = (246, 240, 228, 252) if dark else (24, 34, 38, 252)
        halo = (10, 14, 20, 235) if dark else (255, 250, 238, 235)
        accent_col = (232, 168, 92, 255) if dark else (158, 42, 43, 255)

        title_parts = [p for p in title.split("\n") if p]
        multi_title = len(title_parts) > 1
        main_title = title_parts[0]
        sub_title = title_parts[1] if multi_title else ""

        title_size = int(cfg.get("title_size", (152 if multi_title else (184 if len(main_title) <= 3 else 150))))
        title_x = (1266 if side == "right" else 174) if multi_title else (1230 if side == "right" else 210)
        y_after, canvas = draw_vertical_text(
            canvas, main_title, F_BRUSH, title_size, title_x, 102 if multi_title else 108, 14,
            fill=ink_title, shadow_fill=halo, shadow_blur=22, shadow_offset=(0, 0),
        )
        y_auth, canvas = draw_vertical_text(
            canvas, author, F_WENKAI, 40, title_x, y_after + 20, 9,
            fill=ink_author, shadow_fill=halo, shadow_blur=14, shadow_offset=(0, 0),
        )
        canvas = draw_seal(canvas, seal, title_x, y_auth + 46, size=70)

        if multi_title:
            sub_x = title_x - 104 if side == "right" else title_x + 104
            sub_sz = int(cfg.get("subtitle_title_size", min(74, max(50, int(540 / max(1, len(sub_title)))))))
            _, canvas = draw_vertical_text(
                canvas, sub_title, F_BRUSH, sub_sz, sub_x, 156, 10,
                fill=ink_title, shadow_fill=halo, shadow_blur=18, shadow_offset=(0, 0),
            )

        shift_x = 108 if multi_title else 0
        rule_x = (1104 - shift_x) if side == "right" else (336 + shift_x)
        line_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(line_layer).rectangle([rule_x, 148, rule_x + 3, 910], fill=(158, 42, 43, 155))
        canvas = Image.alpha_composite(canvas, line_layer)

        c1_x, c2_x = (1012 - shift_x, 902 - shift_x) if side == "right" else (428 + shift_x, 538 + shift_x)
        v_size = int(cfg.get("verse_size", 68 if max(len(col1), len(col2)) <= 7 else 58))
        acc1 = set(cfg.get("accent_indices_1", []))
        acc2 = set(cfg.get("accent_indices_2", []))

        _, canvas = draw_vertical_text(
            canvas, col1, F_SERIF, v_size, c1_x, 172, 18,
            fill=ink_verse, shadow_fill=halo, shadow_blur=18, shadow_offset=(0, 0),
            accent_indices=acc1, accent_fill=accent_col,
        )
        _, canvas = draw_vertical_text(
            canvas, col2, F_SERIF, v_size, c2_x, 228, 18,
            fill=ink_verse, shadow_fill=halo, shadow_blur=18, shadow_offset=(0, 0),
            accent_indices=acc2, accent_fill=accent_col,
        )
    else:
        cx, cy = float(cfg.get("crop_cx", 0.58)), float(cfg.get("crop_cy", 0.45))
        text_side = cfg.get("text_side", "left")
        badge = cfg["badge"]
        meta_line = cfg["meta_line"]
        hook_1 = cfg["hook_line_1"]
        hook_2 = cfg["hook_line_2"]
        tagline = cfg.get("tagline", "")
        _assert_pure_hanzi_for_heavy_serif("cover_4x3.hook_line_1", hook_1)
        _assert_pure_hanzi_for_heavy_serif("cover_4x3.hook_line_2", hook_2)

        base = fit_cover(Image.open(img_path).convert("RGB"), W, H, cx=cx, cy=cy)
        canvas = base.convert("RGBA")

        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        span_w = 880
        if text_side == "left":
            for x in range(span_w):
                t = 1.0 - (x / float(span_w))
                gd.line([(x, 0), (x, H)], fill=(20, 16, 14, int(180 * (t ** 1.45))))
        else:
            for dx in range(span_w):
                x = W - 1 - dx
                t = 1.0 - (dx / float(span_w))
                gd.line([(x, 0), (x, H)], fill=(20, 16, 14, int(180 * (t ** 1.45))))
        canvas = Image.alpha_composite(canvas, grad)

        x0 = 60 if text_side == "left" else 620
        canvas = draw_badge(canvas, badge, x0, 58)

        tl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        td, sd = ImageDraw.Draw(tl), ImageDraw.Draw(sl)

        title_parts = [p for p in title.split("\n") if p]
        multi_title = len(title_parts) > 1
        main_title = title_parts[0]
        sub_title = title_parts[1] if multi_title else ""

        title_size = int(cfg.get("title_size", (156 if multi_title else (210 if len(main_title) <= 3 else 168))))
        t_y = 154 if multi_title else 186
        t_w = _draw_h_text(td, sd, (x0, t_y), main_title, F_BRUSH, title_size,
                           fill=(252, 246, 232, 255), shadow_fill=(14, 10, 8, 220), shadow_offset=(4, 8))
        if multi_title:
            sub_sz = int(cfg.get("subtitle_title_size", 82))
            _draw_h_text(td, sd, (x0 + 2, 328), sub_title, F_BRUSH, sub_sz,
                         fill=(248, 238, 214, 252), shadow_fill=(14, 10, 8, 220), shadow_offset=(4, 6))

        meta_y = 442 if multi_title else 434
        f_sub = ImageFont.truetype(F_WENKAI, 42)
        sd.text((x0 + 8, meta_y + 4), meta_line, font=f_sub, fill=(14, 10, 8, 210))
        td.text((x0 + 6, meta_y), meta_line, font=f_sub, fill=(242, 212, 152, 250))

        td.rectangle([x0 + 6, 510, x0 + 610, 514], fill=(228, 176, 98, 215))

        hook_size = int(cfg.get("hook_size", 70 if max(len(hook_1), len(hook_2)) <= 8 else 60))
        f_hook = ImageFont.truetype(F_SERIF, hook_size)
        sd.text((x0 + 8, 562), hook_1, font=f_hook, fill=(14, 10, 8, 230))
        td.text((x0 + 4, 556), hook_1, font=f_hook, fill=(255, 250, 238, 255))
        sd.text((x0 + 8, 662), hook_2, font=f_hook, fill=(14, 10, 8, 230))
        td.text((x0 + 4, 656), hook_2, font=f_hook, fill=(248, 200, 118, 255))

        if tagline:
            f_tag = ImageFont.truetype(F_WENKAI, 34)
            sd.text((x0 + 8, 808), tagline, font=f_tag, fill=(12, 10, 8, 210))
            td.text((x0 + 6, 804), tagline, font=f_tag, fill=(238, 232, 220, 235))

        sl = sl.filter(ImageFilter.GaussianBlur(radius=16))
        canvas = Image.alpha_composite(canvas, sl)
        canvas = Image.alpha_composite(canvas, tl)
        canvas = draw_seal(canvas, seal, min(W - 60, x0 + t_w + 56), 232 if multi_title else 306, size=82)

    out_p = out_dir / cfg["output_name"]
    canvas.convert("RGB").save(out_p, quality=96, subsampling=0)
    return out_p


def build_cover_vertical(spec: dict[str, Any], cfg: dict[str, Any], base_dir: Path, out_dir: Path) -> Path:
    """3:4 Vertical Cover (1080x1440) — Douyin / Toutiao / mobile feed poster."""
    W, H = 1080, 1440
    img_path = _resolve_path(cfg["keyframe"], base_dir)
    cx, cy = float(cfg.get("crop_cx", 0.50)), float(cfg.get("crop_cy", 0.52))
    top_dark = bool(cfg.get("top_dark", False))

    title = spec["title"]
    author = spec["author"]
    seal = spec["seal"]
    subtitle = cfg["subtitle"]
    line1 = cfg["bottom_line_1"]
    line2 = cfg["bottom_line_2"]
    quote = cfg["bottom_quote"]
    _assert_pure_hanzi_for_heavy_serif("cover_vertical.bottom_line_1", line1)
    _assert_pure_hanzi_for_heavy_serif("cover_vertical.bottom_line_2", line2)

    base = fit_cover(Image.open(img_path).convert("RGB"), W, H, cx=cx, cy=cy)
    canvas = base.convert("RGBA")

    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    top_rgb = (12, 18, 26) if top_dark else (248, 246, 238)
    for y in range(470):
        t = 1.0 - (y / 470.0)
        vd.line([(0, y), (W, y)], fill=(*top_rgb, int(192 * (t ** 1.35))))
    for y in range(H - 340, H):
        t = (y - (H - 340)) / 340.0
        vd.line([(0, y), (W, y)], fill=(12, 20, 22, int(212 * (t ** 1.25))))
    canvas = Image.alpha_composite(canvas, veil)

    tl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td, sd = ImageDraw.Draw(tl), ImageDraw.Draw(sl)

    title_parts = [p for p in title.split("\n") if p]
    multi_title = len(title_parts) > 1
    main_title = title_parts[0]
    sub_title = title_parts[1] if multi_title else ""

    t_size = int(cfg.get("title_size", (166 if multi_title else (200 if len(main_title) <= 3 else 164))))
    bb = _measure_h_text(main_title, F_BRUSH, t_size)
    tw = bb[2] - bb[0]
    tx = (W - tw) // 2 - 42
    t_fill = (250, 244, 232, 255) if top_dark else (20, 28, 32, 255)
    t_halo = (8, 12, 18, 235) if top_dark else (255, 252, 244, 240)
    t_y = 52 if multi_title else 76
    _draw_h_text(td, sd, (tx, t_y), main_title, F_BRUSH, t_size, fill=t_fill, shadow_fill=t_halo)

    if multi_title:
        sub_sz = int(cfg.get("subtitle_title_size", 82))
        bb_sub = _measure_h_text(sub_title, F_BRUSH, sub_sz)
        tx_sub = (W - (bb_sub[2] - bb_sub[0])) // 2
        _draw_h_text(td, sd, (tx_sub, 232), sub_title, F_BRUSH, sub_sz, fill=t_fill, shadow_fill=t_halo)

    f_sub = ImageFont.truetype(F_WENKAI, 40)
    bb2 = f_sub.getbbox(subtitle)
    tx2 = (W - (bb2[2] - bb2[0])) // 2
    sub_fill = (232, 224, 206, 248) if top_dark else (40, 52, 50, 250)
    sub_y = 334 if multi_title else 294
    sd.text((tx2, sub_y), subtitle, font=f_sub, fill=t_halo)
    td.text((tx2, sub_y), subtitle, font=f_sub, fill=sub_fill)

    b_size = int(cfg.get("bottom_size", 74 if max(len(line1), len(line2)) <= 7 else 66))
    f_b = ImageFont.truetype(F_SERIF, b_size)
    b1 = f_b.getbbox(line1)
    b2 = f_b.getbbox(line2)
    x1 = (W - (b1[2] - b1[0])) // 2 - b1[0]
    x2 = (W - (b2[2] - b2[0])) // 2 - b2[0]
    sd.text((x1, H - 270), line1, font=f_b, fill=(8, 12, 14, 235))
    td.text((x1, H - 274), line1, font=f_b, fill=(248, 243, 230, 255))
    sd.text((x2, H - 172), line2, font=f_b, fill=(8, 12, 14, 235))
    td.text((x2, H - 176), line2, font=f_b, fill=(246, 204, 128, 255))

    f_b3 = ImageFont.truetype(F_WENKAI, 34)
    b3 = f_b3.getbbox(quote)
    x3 = (W - (b3[2] - b3[0])) // 2 - b3[0]
    td.text((x3, H - 78), quote, font=f_b3, fill=(228, 224, 212, 235))

    sl = sl.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, sl)
    canvas = Image.alpha_composite(canvas, tl)
    canvas = draw_seal(canvas, seal, tx + tw + 60, 140 if multi_title else 186, size=76)

    out_p = out_dir / cfg["output_name"]
    canvas.convert("RGB").save(out_p, quality=96, subsampling=0)
    return out_p


RENDER_RECORD = QA_DIR / "cover_render.json"
COVER_RECEIPT = QA_DIR / "cover_handoff.json"
RENDERERS = {"cover_a": build_cover_a, "cover_b": build_cover_b,
             "cover_4x3": build_cover_4x3, "cover_vertical": build_cover_vertical}


def cover_inputs(episode):
    """Bind each layout to its artwork and the person who should survive the crop."""
    import continuity

    spec_path = episode / "publish_covers.json"
    require(spec_path.is_file(), f"Prepare {spec_path} from the preprocessing cover template, then run covers")
    spec = read_json(spec_path)
    out_dir = episode / "covers"
    require(out_dir.resolve() == out_dir and _resolve_path(spec.get("output_dir", "covers"), episode).resolve() == out_dir,
            "Set output_dir to covers in the local preprocessing workspace")
    common = {k: v for k, v in spec.items() if k not in COVER_LAYOUTS and not k.startswith("_")}
    label = str(spec.get("episode_label") or "").strip()
    badge = f"古诗词 · {label}" if label else "古诗词"
    rows = {}
    shot_cast = None
    for variant, (default, _) in COVER_LAYOUTS.items():
        cfg = spec.get(variant)
        require(isinstance(cfg, dict), f"Missing required cover block {variant}")
        # Bind the actual shared copy to the recipe before review, including implicit defaults.
        if variant == "cover_vertical":
            cfg.setdefault("subtitle", f"{spec['author']}  |  {badge}")
        else:
            cfg.setdefault("badge", f"国风动画 · {badge}" if variant == "cover_b" else badge)
        person = cfg.get("character")
        require(isinstance(person, str) and person.strip() and "<" not in person and
                person.strip().lower() not in {"none", "无人", "无", "待补"},
                f"{variant}: name the visible person in character")
        name = cover_filename(variant, cfg.get("output_name", default))
        source = _resolve_path(cfg["keyframe"], episode).resolve(strict=True)
        require(source.is_file(), f"{variant}: missing source artwork {source}")
        if source.is_relative_to(episode / "frames"):
            if shot_cast is None:
                project = read_json(episode / "preprocess.json")
                shots, bible, _ = continuity.load_checked_spec(episode / project["keyframes_spec"], episode=episode)
                shot_cast = {shot["key"]: continuity.shot_characters(shot, bible) for shot in shots["shots"]}
            parts = source.relative_to(episode / "frames").parts
            require(len(parts) == 2 and person in shot_cast.get(parts[0], ()),
                    f"{variant}: {person!r} is not in the declared cast of {source.name} in {source.parent.name}")
        rows[variant] = {"file": name, "character": person, "source": source,
                         "recipe": fingerprint(common, cfg, hash_file(source))}
    return spec, rows


def render_covers(episode):
    spec, rows = cover_inputs(episode)
    all_texts: list[tuple[str, str]] = [
        ("title", str(spec.get("title", ""))),
        ("author", str(spec.get("author", ""))),
        ("seal", str(spec.get("seal", ""))),
    ]
    for sec in COVER_LAYOUTS:
        for k, v in spec.get(sec, {}).items():
            if isinstance(v, str) and k not in ("keyframe", "character", "output_name", "side", "text_side", "style"):
                all_texts.append((f"{sec}.{k}", v))
    _assert_public_brand_safe(all_texts)
    out_dir = episode / "covers"
    record_path = episode / RENDER_RECORD
    require(record_path.resolve() == record_path, f"Expected a local render record: {record_path}")
    previous = read_json(record_path) if record_path.is_file() else {}
    record = {}
    retired = []
    for variant, old in previous.items():
        if variant in rows and old.get("file") and old["file"] != rows[variant]["file"]:
            old_path = out_dir / cover_filename(variant, old["file"])
            if old_path.exists():
                require(old_path.resolve() == old_path and hash_file(old_path) == old["sha256"],
                        f"An older cover was edited locally. Move it aside before renaming this variant: {old_path}")
                retired.append(old_path)
    with TemporaryDirectory(prefix=".covers-", dir=episode) as temp:
        for variant, row in rows.items():
            layout = {**spec[variant], "output_name": row["file"]}
            path = RENDERERS[variant](spec, layout, episode, Path(temp))
            record[variant] = {"file": row["file"], "recipe": row["recipe"], "sha256": hash_file(path)}
        out_dir.mkdir(exist_ok=True)
        for row in rows.values():
            (Path(temp) / row["file"]).replace(out_dir / row["file"])
        for old_path in retired:
            old_path.unlink()
        write_json(record_path, record)
    review_path = episode / REVIEW_RECORD
    review = read_json(review_path) if review_path.is_file() else {"rows": [], "boards": {}}
    old_rows = {r["id"]: r for r in review["rows"]}
    cover_rows = [cover_decision(row, old_rows) for row in cover_review_rows(episode)]
    review["rows"] = [r for r in review["rows"] if not r["id"].startswith("cover/")] + cover_rows
    if previous != record:
        review.get("boards", {}).pop("covers", None)
        if (episode / COVER_RECEIPT).is_file():
            write_json(episode / COVER_RECEIPT, {"status": "requires_verification"})
    write_json(review_path, review)
    return {"status": "composed", "record": str(review_path),
            "covers": {v: "covers/" + row["file"] for v, row in rows.items()}}


def cover_review_rows(episode):
    _, rows = cover_inputs(episode)
    record_path = episode / RENDER_RECORD
    require(record_path.is_file(), "Run preprocess.py covers before reviewing the four cover JPEGs")
    rendered = read_json(record_path)
    result = []
    for variant, row in rows.items():
        path = episode / "covers" / row["file"]
        require(path.resolve() == path and path.is_file(), f"Missing local {variant} JPEG: {path}")
        checksum = hash_file(path)
        require(rendered.get(variant) == {"file": row["file"], "recipe": row["recipe"], "sha256": checksum},
                f"{variant}: source, layout or JPEG changed. Run covers and review the new crop.")
        with Image.open(path) as image:
            require(image.format == "JPEG" and image.size == tuple(COVER_LAYOUTS[variant][1]),
                    f"{variant}: wrong JPEG format or dimensions")
            image.load()
        result.append({"id": f"cover/{variant}", "sig": fingerprint(row["recipe"], checksum),
                       "left": ("Source / " + row["character"], row["source"]), "right": (variant, path),
                       "context": {"file": row["file"], "character": row["character"], "sha256": checksum}})
    return result


def cover_decision(row, old_rows):
    prior = old_rows.get(row["id"], {})
    if prior.get("signature") != row["sig"]:
        prior = {}
    return {"id": row["id"], "context": row["context"], "signature": row["sig"],
            "result": prior.get("result", "pending"), "person_visible": prior.get("person_visible"),
            "observation": prior.get("observation", "")}


def checked_cover_reviews(rows, decisions):
    reviews = {}
    for row in rows:
        decision = decisions.get(row["id"], {})
        observation = decision.get("observation")
        require(decision.get("signature") == row["sig"] and decision.get("result") == "pass"
                and decision.get("person_visible") is True and isinstance(observation, str) and observation.strip(),
                f"{row['id']}: review the exported crop, confirm person_visible and describe the visible person")
        variant = row["id"].split("/", 1)[1]
        reviews[variant] = {**row["context"], "person_visible": True, "observation": observation}
    return reviews


def check_cover_preview(episode, project, approved_preview):
    """A cover-only commission stays local. Full storyboard deliveries keep their single package receipt."""
    rows = read_json(episode / REVIEW_RECORD)["rows"]
    decisions = {row["id"]: row for row in rows}
    require(len(decisions) == len(rows), "Duplicate row ID in the review record")
    reviews = checked_cover_reviews(cover_review_rows(episode), decisions)
    record = {"format": COVER_HANDOFF_FORMAT, "author": project["author"], "title": project["title"],
              "standard_name": episode_slug(project["author"], project["title"]), "visual": {"covers": reviews}}
    record["preview_id"] = cover_preview_id(record)
    path = episode / COVER_RECEIPT
    saved = read_json(path) if path.is_file() else {}
    if approved_preview is not None:
        require(approved_preview == record["preview_id"] == saved.get("preview_id"),
                "Run covers --check, show all four JPEGs and confirm that preview before approving")
        record["status"] = "confirmed"
    else:
        record["status"] = ("confirmed" if saved.get("preview_id") == record["preview_id"]
                            and saved.get("status") == "confirmed" else "verified_local")
    write_json(path, record)
    return {**record, "receipt": str(path), "covers": {v: "covers/" + r["file"] for v, r in reviews.items()}}
