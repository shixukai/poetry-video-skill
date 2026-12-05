"""Channel screen type at native 1920 × 1080, shared by stills and both video edits."""
import json
import re
from html import escape, unescape
from math import ceil, floor, isfinite
from pathlib import Path


from episode_standards import BRAND

ROLES = BRAND["screen_typography_1080p"]
FACES = {
    "brush_title": ("SongBrushTitle", "400"), "display_heavy": ("SongTitleHeavy", "900"),
    "verse_serif": ("SongPoetrySerif", "200 900"), "annotation_regular": ("SongWenKai", "400"),
    "caption_medium": ("SongWenKaiMed", "500"),
}
FONT_FACES = tuple((family, BRAND["fonts_commercial_safe_ofl"][key], weight) for key, (family, weight) in FACES.items())
SELECTORS = {"title": ".fp-title", "secondary_title": ".fp-title-sub", "verse": ".fp-col", "seal": ".fp-seal",
             "opening_title": ".brush-title", "opening_secondary": ".brush-title-sub", "opening_verse": ".verse-col",
             "opening_seal": ".seal", "attribution": ".author-txt, .fp-meta",
             "pinned_verse": ".pinned-col", "caption": ".cap-cue"}
TRANSLATION_SELECTORS = {
    "verse_translation": ".trans-p",
    "verse_translation_vertical": ".trans-v-body",
    "verse_translation_tag": ".trans-tag",
    "verse_translation_tag_vertical": ".trans-v-tag",
}
TRANSLATION_LAYOUTS = ("side_horizontal", "side_vertical")
POLYPHONE_TAG_RE = re.compile(r"<[^|<>]+\|[A-Za-z0-9]+>")
WRAPPER_QUOTE_PAIRS = (("「", "」"), ("『", "』"), ("“", "”"), ('"', '"'), ("‘", "’"))


def caption_spec():
    c = ROLES["caption"]
    return {
        "color": str(c.get("color", "#F6F1E6")),
        "line_height": str(c.get("line_height", 1.35)),
        "letter_spacing_px": str(c.get("letter_spacing_px", 2.5)),
        "text_shadow": str(c.get("text_shadow", "0 2px 12px rgba(10, 14, 16, 0.80)")),
        "bottom_px": int(c.get("bottom_px", 48)),
        "side_margin_px": int(c.get("side_margin_px", 160)),
        "scrim_height_px": int(c.get("scrim_height_px", 174)),
        "max_chars_per_cue": int(c.get("max_chars_per_cue", 22)),
        "hard_max_chars_per_cue": int(c.get("hard_max_chars_per_cue", 32)),
        "quote_wrappers_allowed": bool(c.get("quote_wrappers_allowed", False)),
        "strip_trailing_punctuation": str(c.get("strip_trailing_punctuation", "，。；、——")),
    }


def caption_style_css():
    c = caption_spec()
    return (
        f".cap-scrim {{\n"
        f"      position: absolute; left: 0; right: 0; bottom: 0; height: {c['scrim_height_px']}px; opacity: 0;\n"
        f"      background: linear-gradient(to top, rgba(12, 16, 18, 0.76) 0%, rgba(12, 16, 18, 0.36) 56%, rgba(12, 16, 18, 0) 100%);\n"
        f"    }}\n"
        f"    .cap-cue {{\n"
        f"      position: absolute; left: {c['side_margin_px']}px; right: {c['side_margin_px']}px; bottom: {c['bottom_px']}px; text-align: center;\n"
        f"      line-height: {c['line_height']}; letter-spacing: {c['letter_spacing_px']}px; color: {c['color']};\n"
        f"      text-shadow: {c['text_shadow']}; opacity: 0;\n"
        f"    }}"
    )


def translation_spec():
    t = ROLES.get("verse_translation", {})
    tag = ROLES.get("verse_translation_tag", {})
    return {
        "face": str(t.get("face", "caption_medium")),
        "weight": int(t.get("weight", 500)),
        "px": int(t.get("px", 32)),
        "vertical_px": int(t.get("vertical_px", 28)),
        "default_layout": str(t.get("default_layout", "side_horizontal")),
        "supported_layouts": tuple(t.get("supported_layouts", TRANSLATION_LAYOUTS)),
        "horizontal_width_px": int(t.get("horizontal_width_px", 408)),
        "line_height": str(t.get("line_height", 1.48)),
        "letter_spacing_px": str(t.get("letter_spacing_px", 0.8)),
        "vertical_line_height": str(t.get("vertical_line_height", 1.56)),
        "vertical_letter_spacing_px": str(t.get("vertical_letter_spacing_px", 1.2)),
        "clause_gap_px": int(t.get("clause_gap_px", 16)),
        "max_visible_clauses": int(t.get("max_visible_clauses", 2)),
        "rolling_window_char_threshold": int(t.get("rolling_window_char_threshold", 60)),
        "bottom_safe_y_px": int(t.get("bottom_safe_y_px", 820)),
        "active_opacity": float(t.get("active_opacity", 0.98)),
        "spoken_opacity": float(t.get("spoken_opacity", 0.78)),
        "color_light": str(t.get("color_light", "#1E282B")),
        "color_dark": str(t.get("color_dark", "#ECE4D2")),
        "text_shadow_light": str(t.get("text_shadow_light", "0 0 16px rgba(252, 246, 230, 0.98), 0 1px 4px rgba(255, 250, 238, 0.92)")),
        "text_shadow_dark": str(t.get("text_shadow_dark", "0 2px 16px rgba(6, 5, 4, 0.98), 0 0 10px rgba(6, 5, 4, 0.84)")),
        "tag_face": str(tag.get("face", "caption_medium")),
        "tag_weight": int(tag.get("weight", 500)),
        "tag_px": int(tag.get("px", 22)),
        "tag_vertical_px": int(tag.get("vertical_px", 20)),
        "label_horizontal": str(tag.get("label_horizontal", "译文")),
        "label_vertical": str(tag.get("label_vertical", "〔译〕")),
        "tag_color_light": str(tag.get("color_light", "#9E2A2B")),
        "tag_color_dark": str(tag.get("color_dark", "#E2B378")),
    }


def translation_type_css():
    """Emit locked channel font-family/weight/size rules for long-text recitation translation."""
    s = translation_spec()
    body_family = FACES[s["face"]][0]
    tag_family = FACES[s["tag_face"]][0]
    return "\n".join([
        f'.trans-p {{ font-family: "{body_family}", serif; font-weight: {s["weight"]}; font-size: {s["px"]:g}px; }}',
        f'.trans-v-body {{ font-family: "{body_family}", serif; font-weight: {s["weight"]}; font-size: {s["vertical_px"]:g}px; }}',
        f'.trans-tag {{ font-family: "{tag_family}", serif; font-weight: {s["tag_weight"]}; font-size: {s["tag_px"]:g}px; }}',
        f'.trans-v-tag {{ font-family: "{tag_family}", serif; font-weight: {s["tag_weight"]}; font-size: {s["tag_vertical_px"]:g}px; }}',
    ])


def translation_style_css():
    """Emit layout, color, shadow and hairline styles for recitation side-translation."""
    s = translation_spec()
    return f"""    .trans-rule {{
      width: 1.5px; height: 280px; margin-top: 16px; opacity: 0;
      background: linear-gradient(to bottom, rgba(158, 42, 43, 0.06), rgba(158, 42, 43, 0.48) 20%, rgba(74, 107, 98, 0.34) 80%, rgba(74, 107, 98, 0.04));
      transform-origin: top center;
    }}
    .callig-panel.dark-theme .trans-rule {{
      background: linear-gradient(to bottom, rgba(226, 179, 120, 0.06), rgba(226, 179, 120, 0.54) 20%, rgba(226, 179, 120, 0.24) 80%, rgba(226, 179, 120, 0.04));
    }}
    .trans-h-block {{
      width: {s['horizontal_width_px']}px; margin-top: 12px;
      display: flex; flex-direction: column; gap: 12px;
    }}
    .trans-tag-row {{ display: flex; align-items: center; gap: 10px; opacity: 0; }}
    .trans-tag {{
      letter-spacing: 3px; color: {s['tag_color_light']};
      text-shadow: 0 0 12px rgba(252, 246, 230, 0.96);
    }}
    .callig-panel.dark-theme .trans-tag {{
      color: {s['tag_color_dark']};
      text-shadow: 0 2px 10px rgba(6, 5, 4, 0.92);
    }}
    .trans-tag-line {{
      flex: 1; height: 1px;
      background: linear-gradient(to right, rgba(158, 42, 43, 0.38), rgba(158, 42, 43, 0));
    }}
    .callig-panel.dark-theme .trans-tag-line {{
      background: linear-gradient(to right, rgba(226, 179, 120, 0.46), rgba(226, 179, 120, 0));
    }}
    .trans-clauses {{ position: relative; display: flex; flex-direction: column; gap: {s['clause_gap_px']}px; }}
    .trans-page {{ display: flex; flex-direction: column; gap: {s['clause_gap_px']}px; }}
    .trans-page.trans-page-overlay {{ position: absolute; top: 0; left: 0; right: 0; }}
    .trans-p {{
      line-height: {s['line_height']}; letter-spacing: {s['letter_spacing_px']}px; text-align: left;
      color: {s['color_light']}; text-shadow: {s['text_shadow_light']}; opacity: 0;
    }}
    .callig-panel.dark-theme .trans-p {{
      color: {s['color_dark']}; text-shadow: {s['text_shadow_dark']};
    }}
    .trans-v-wrap {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 10px; margin-top: 14px;
    }}
    .trans-v-tag {{
      writing-mode: vertical-rl; letter-spacing: 3px; color: {s['tag_color_light']};
      margin-top: 2px; opacity: 0;
      text-shadow: 0 0 12px rgba(252, 246, 230, 0.96);
    }}
    .callig-panel.dark-theme .trans-v-tag {{
      color: {s['tag_color_dark']};
      text-shadow: 0 2px 10px rgba(6, 5, 4, 0.92);
    }}
    .trans-v-body {{
      writing-mode: vertical-rl; text-orientation: mixed;
      line-height: {s['vertical_line_height']}; letter-spacing: {s['vertical_letter_spacing_px']}px;
      color: {s['color_light']}; text-shadow: {s['text_shadow_light']};
    }}
    .callig-panel.dark-theme .trans-v-body {{
      color: {s['color_dark']}; text-shadow: {s['text_shadow_dark']};
    }}
    .trans-v-clause {{ opacity: 0; }}"""


def normalize_translation_clauses(raw):
    """Normalize manifest overlay `translation` field into a list of {'text', 'seg_index'} clauses."""
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [part.strip() for part in raw.splitlines() if part.strip()]
        if not items:
            return []
        clauses = [{"text": item, "seg_index": None} for item in items]
    elif isinstance(raw, list):
        clauses = []
        for idx, entry in enumerate(raw):
            if isinstance(entry, str):
                text = entry.strip()
                seg_index = None
            elif isinstance(entry, dict):
                raw_text = entry.get("text")
                if not isinstance(raw_text, str) or not raw_text.strip():
                    raise ValueError(f"verse_overlays translation[{idx}] requires a non-empty text string.")
                text = raw_text.strip()
                seg_index = entry.get("seg_index")
                if seg_index is not None:
                    if isinstance(seg_index, bool) or not isinstance(seg_index, int) or seg_index < 0:
                        raise ValueError(f"verse_overlays translation[{idx}].seg_index must be a non-negative integer.")
            else:
                raise ValueError(f"verse_overlays translation[{idx}] must be a string or {{text, seg_index}} object.")
            if text:
                clauses.append({"text": text, "seg_index": seg_index})
    else:
        raise ValueError("verse_overlays translation must be a string or a list of clauses.")
    for idx, cl in enumerate(clauses):
        if POLYPHONE_TAG_RE.search(cl["text"]):
            raise ValueError(f"verse_overlays translation[{idx}] contains a leaked polyphone tag: {cl['text']!r}")
    return clauses


def font_css(base):
    return "\n".join(f'@font-face {{ font-family: "{family}"; src: url("{base}/{name}") format("truetype"); font-weight: {w}; }}'
                     for family, name, w in FONT_FACES)


def title_parts(title):
    return [line for line in title.splitlines() if line.strip()]


def column_title_px(role, text):
    token = ROLES[role]
    length = len(text.encode('utf-16-le')) // 2
    threshold = 6 if role in ("secondary_title", "opening_secondary") else 5
    if length <= threshold:
        return token["px"]
    # Match the production renderer's JavaScript Math.round, including positive .5 ties.
    return max(token["min_px"], floor(token["long_measure"] / length + 0.5))


def sizes(title, count, title_size=None):
    result = {role: token["px"] for role, token in ROLES.items()}
    parts = title_parts(title)
    for role in ("title", "opening_title"):
        result[role] = ROLES[role]["multicolumn_px"] if len(parts) > 1 else column_title_px(role, title)
    if title_size is not None:
        if type(title_size) not in (int, float) or not isfinite(title_size) or title_size <= 0:
            raise ValueError("Channel typography requires a positive, finite production title_size")
        if len(parts) > 1 or len(title.encode('utf-16-le')) > 10:
            result["title"] = title_size
    if count > 8:
        result["verse"] = ROLES["verse"]["nine_plus_columns_px"]
    elif count > 5:
        result["verse"] = ROLES["verse"]["six_to_eight_columns_px"]
    return result


def type_css(title, count, *, captions=False, title_size=None):
    px = sizes(title, count, title_size)
    result = []
    for role, selector in SELECTORS.items():
        if (role == "caption") != captions:
            continue
        token = ROLES[role]
        family = FACES[token["face"]][0]
        fallback = {"brush_title": ', "SongTitleHeavy"', "annotation_regular": ', "SongPoetrySerif"'}.get(token["face"], '')
        size = f'{px[role]:g}px'
        if role in ("secondary_title", "opening_secondary"):
            size = f'var(--secondary-title-size, {size})'
        result.append(f'{selector} {{ font-family: "{family}"{fallback}, serif; font-weight: {token["weight"]}; font-size: {size}; }}')
    return "\n".join(result)


def seal_layout(author, inscription, *, opening=False):
    text = inscription or author.rsplit("·", 1)[-1].strip()
    if len(text) <= 2:
        return text, ""
    rows = ceil(len(text) ** .5)
    px = min(ROLES["opening_seal" if opening else "seal"]["px"], max(1, 36 // rows))
    return text, (f'display:grid;grid-auto-flow:column;grid-template-rows:repeat({rows},1fr);'
                  f'direction:rtl;align-items:center;justify-items:center;font-size:{px}px')


def check_type_overrides(card, overlays=()):
    """Allow legacy values when identical to the channel role and identify conflicting inputs."""
    px = sizes(card["title"], len(card["columns"]), card.get("title_size"))
    supported_layouts = translation_spec()["supported_layouts"]
    for i, row in enumerate((card, *overlays)):
        role_pair = (("font_size", "opening_verse"), ("title_size", "opening_title")) if i else (("font_size", "verse"), ("title_size", "title"))
        for key, role in role_pair:
            if row.get(key) is not None and row[key] != px[role]:
                raise ValueError(f"Channel typography requires {role} at {px[role]} px. Remove the {key} override.")
        for key in ("font", "font_family", "font_weight", "fontFamily", "fontSize", "css",
                    "translation_font", "translation_font_family", "translation_font_size",
                    "translation_font_weight", "translation_color"):
            if key in row:
                raise ValueError(f"Channel typography is set by text role. Remove the {key} override.")
        if i:
            layout = row.get("translation_layout")
            if layout is not None and layout not in supported_layouts:
                raise ValueError(
                    f"Unsupported translation_layout {layout!r}; expected one of {supported_layouts}."
                )
            clauses = normalize_translation_clauses(row.get("translation"))
            if clauses and row.get("pin_only"):
                raise ValueError(
                    "Recitation side-translation belongs to non-pin_only recitation overlays; "
                    "remove translation on pin_only appreciation overlays."
                )


def glyph(ch):
    return '<span class="fp-dot">·</span>' if ch == "·" else f'<span>{escape(ch)}</span>'


def exported_type_issues(project):
    """Check the emitted overlay and caption styles against the visible poem's role scale."""
    folder = project / "compositions"
    panels, captions = folder / "poetry-overlays.html", folder / "captions.html"
    if not panels.exists() and not captions.exists():
        return []
    if not panels.is_file() or not captions.is_file():
        return [{"type": "missing_channel_composition", "path": str(folder)}]
    markup = panels.read_text(encoding="utf-8")
    title = "\n".join(unescape(re.sub(r"<[^>]+>", "", col)) for col in
                      re.findall(r'<div class="fp-title-col(?: fp-title-sub)?"[^>]*>(.*?)</div>', markup, re.S))
    override = re.search(r'<div id="full-poem-finale" data-title-size="([0-9.eE+\-]+)"', markup)
    count = markup.count('<div class="fp-col">')
    issues = []
    if not title or not count:
        issues.append({"type": "missing_populated_finale", "path": str(panels)})
    for path in (panels, captions):
        source = markup if path == panels else path.read_text(encoding="utf-8")
        style = "\n".join(re.findall(r'<style[^>]*>(.*?)</style>', source, re.S))
        expected = type_css(title, count, captions=path == captions, title_size=float(override[1]) if override else None)
        for line in expected.splitlines():
            if line not in style:
                issues.append({"type": "channel_type_role", "path": str(path), "role": line.split(" {")[0]})
            style = style.replace(line, "")
        roles = {sel.strip() for group in SELECTORS.values() for sel in group.split(",")}
        has_trans_css = any(sel in style for sel in TRANSLATION_SELECTORS.values())
        has_trans_payload = bool(re.search(r'"translation_clauses"\s*:\s*\[\s*\{', source))
        if path == panels and (has_trans_css or has_trans_payload):
            for line in translation_type_css().splitlines():
                if line not in style:
                    issues.append({"type": "channel_type_role", "path": str(path), "role": line.split(" {")[0]})
                style = style.replace(line, "")
            roles |= set(TRANSLATION_SELECTORS.values())
        for selectors, body in re.findall(r'([^{}]+)\{([^{}]*)\}', style):
            found = set(re.findall(r'\.[\w-]+', selectors))
            if path == captions and ".cap-verse" in found:
                issues.append({"type": "divergent_caption_style_class", "path": str(path), "role": selectors.strip()})
            if roles.intersection(found) and re.search(r'\bfont(?:-family|-size|-weight)?\s*:', body):
                issues.append({"type": "overridden_channel_type_role", "path": str(path), "role": selectors.strip()})
        if re.search(r'\.style\.(?:fontSize|fontFamily|fontWeight)\s*=', source):
            issues.append({"type": "per_shot_type_override", "path": str(path)})
    return issues


def _parse_css_decls(body):
    decls = {}
    for item in body.split(";"):
        if ":" not in item:
            continue
        k, v = item.split(":", 1)
        decls[k.strip().lower()] = re.sub(r"\s+", " ", v.strip())
    return decls


def exported_caption_issues(project):
    """Enforce one unified bottom-subtitle style and uniform text formatting across all cues."""
    captions = project / "compositions" / "captions.html"
    if not captions.is_file():
        return [{"type": "missing_captions_composition", "path": str(captions)}]

    source = captions.read_text(encoding="utf-8")
    spec = caption_spec()
    issues = []

    # 1. CSS uniformity check: one single .cap-cue style driven by brand-tokens.json, zero .cap-verse fork
    style = "\n".join(re.findall(r'<style[^>]*>(.*?)</style>', source, re.S))
    expected_type = type_css("", 1, captions=True)
    if expected_type not in style:
        issues.append({"type": "caption_type_role_mismatch", "path": str(captions), "expected": expected_type})
    style_rest = style.replace(expected_type, "")

    cap_decls = {}
    for selectors, body in re.findall(r'([^{}]+)\{([^{}]*)\}', style_rest):
        classes = set(re.findall(r'\.[\w-]+', selectors))
        extra_cap = [cls for cls in sorted(classes) if cls.startswith(".cap-") and cls not in (".cap-cue", ".cap-scrim")]
        if extra_cap:
            issues.append({"type": "divergent_caption_style_class", "path": str(captions), "classes": extra_cap})
        if ".cap-cue" in classes:
            decls = _parse_css_decls(body)
            for forbidden in ("font", "font-family", "font-size", "font-weight"):
                if forbidden in decls:
                    issues.append({"type": "overridden_caption_font_prop", "path": str(captions), "property": forbidden})
            cap_decls.update(decls)

    expected_props = {
        "color": spec["color"].lower(),
        "letter-spacing": f"{spec['letter_spacing_px']}px".lower(),
        "line-height": str(spec["line_height"]).lower(),
        "bottom": f"{spec['bottom_px']}px".lower(),
        "left": f"{spec['side_margin_px']}px".lower(),
        "right": f"{spec['side_margin_px']}px".lower(),
        "text-align": "center",
        "text-shadow": re.sub(r"\s+", " ", spec["text_shadow"]).lower(),
    }
    for prop, want in expected_props.items():
        got = cap_decls.get(prop, "").lower()
        if got != want:
            issues.append({"type": "caption_style_token_mismatch", "path": str(captions),
                           "property": prop, "expected": want, "actual": got or None})

    # 2. Script uniformity check: no conditional class switching or per-cue inline style mutation
    script = "\n".join(re.findall(r'<script[^>]*>(.*?)</script>', source, re.S))
    if "cap-verse" in script:
        issues.append({"type": "divergent_caption_script_class", "path": str(captions), "match": "cap-verse"})
    if re.search(r'\.className\s*=\s*[^;\n]*\?', script):
        issues.append({"type": "conditional_caption_class", "path": str(captions)})
    if re.search(r'\.style\.(?:fontSize|fontFamily|fontWeight|color|letterSpacing|lineHeight|bottom|left|right|textShadow)\s*=', script):
        issues.append({"type": "per_cue_inline_style_override", "path": str(captions)})

    # 3. Cue text & timing uniformity check
    m = re.search(r'const\s+cues\s*=\s*(\[.*?\]);', script, re.S)
    if not m:
        issues.append({"type": "missing_cues_payload", "path": str(captions)})
        return issues
    try:
        cues = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        issues.append({"type": "invalid_cues_json", "path": str(captions), "detail": str(exc)})
        return issues

    strip_chars = set(spec["strip_trailing_punctuation"])
    hard_max = spec["hard_max_chars_per_cue"]
    for idx, cue in enumerate(cues):
        txt = str(cue.get("text", ""))
        st, en = cue.get("start"), cue.get("end")
        if not txt.strip():
            issues.append({"type": "empty_caption_cue", "index": idx})
            continue
        if not isinstance(st, (int, float)) or not isinstance(en, (int, float)) or en <= st:
            issues.append({"type": "invalid_caption_timing", "index": idx, "start": st, "end": en})
        if re.search(r"<[^|<>]+\|[A-Za-z0-9]+>", txt):
            issues.append({"type": "leaked_polyphone_tag", "index": idx, "text": txt})
        if not spec["quote_wrappers_allowed"]:
            for lo, hi in WRAPPER_QUOTE_PAIRS:
                if txt.startswith(lo) and txt.endswith(hi) and len(txt) >= 2:
                    issues.append({"type": "disallowed_caption_quote_wrapper", "index": idx, "text": txt})
                    break
        if strip_chars and txt[-1] in strip_chars:
            issues.append({"type": "trailing_caption_punctuation", "index": idx, "text": txt, "char": txt[-1]})
        if len(txt) > hard_max:
            issues.append({"type": "caption_exceeds_single_line_cap", "index": idx, "length": len(txt),
                           "limit": hard_max, "text": txt})
    return issues
