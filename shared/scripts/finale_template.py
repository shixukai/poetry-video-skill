"""The channel's full-poem card, shared by the still compositor and the film overlay."""
from __future__ import annotations

import hashlib
import json
from html import escape

from episode_standards import MASTER_SIZE, find_preprocess_handoff, preview_id
from screen_typography import FONT_FACES, column_title_px, font_css, glyph, seal_layout, title_parts, type_css


def column_metrics(count):
    if count <= 5:
        return 40, 12
    if count <= 8:
        return 28, 9
    return 20, 7


def finale_ink(dark_theme):
    return "#f4efe2" if dark_theme else "#182024"


def finale_css(full_poem):
    fp_dark = bool(full_poem.get("dark_theme", False))
    fp_ink = finale_ink(fp_dark)
    fp_sub = "#d4d9dc" if fp_dark else "#3b4644"
    fp_shadow = "0 2px 18px rgba(8, 12, 18, 0.85)" if fp_dark else "0 0 22px rgba(252, 246, 232, 0.92), 0 1px 4px rgba(255, 250, 238, 0.72)"
    fp_veil_bg = (
        "radial-gradient(ellipse at 50% 48%, rgba(12, 18, 28, 0.80) 0%, rgba(12, 18, 28, 0.62) 62%, rgba(10, 14, 22, 0.42) 100%)"
        if fp_dark else
        "radial-gradient(ellipse at 50% 48%, rgba(250, 244, 230, 0.84) 0%, rgba(250, 244, 230, 0.68) 58%, rgba(246, 238, 220, 0.36) 100%)"
    )
    fp_gap_px, fp_char_gap = column_metrics(len(full_poem["columns"]))

    return f"""
/* === MANDATORY FULL-POEM CLOSING SHOWCASE SCROLL === */
#full-poem-finale, #full-poem-finale * {{ box-sizing: border-box; }}
#full-poem-finale {{
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  background: {fp_veil_bg}; opacity: 0;
}}
.fp-frame {{
  display: flex; flex-direction: row-reverse; align-items: flex-start; gap: {fp_gap_px + 12}px;
  padding: 46px 72px;
  border-top: 1.5px solid rgba(158, 42, 43, 0.32);
  border-bottom: 1.5px solid rgba(158, 42, 43, 0.32);
}}
.fp-head {{ display: flex; flex-direction: column; align-items: center; gap: 18px; padding-left: 16px; }}
.fp-title {{
  display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 10px;
  line-height: 1.02; color: {fp_ink}; text-shadow: {fp_shadow};
}}
.fp-title-col {{ display: flex; flex-direction: column; align-items: center; gap: 6px; }}
.fp-title-sub {{ margin-top: 24px; gap: 5px; opacity: 0.96; }}
.fp-meta {{
  writing-mode: vertical-rl;
  letter-spacing: 7px; color: {fp_sub}; text-shadow: {fp_shadow};
}}
.fp-seal {{
  width: 42px; height: 42px; background: rgba(158, 42, 43, 0.94); border: 2px solid #9e2a2b;
  color: #f6f0e2;
  line-height: 1.02; display: flex; flex-direction: column;
  align-items: center; justify-content: center; border-radius: 2px;
}}
.fp-rule {{
  width: 1.5px; height: 520px; align-self: center;
  background: linear-gradient(to bottom, rgba(158, 42, 43, 0.08), rgba(158, 42, 43, 0.52), rgba(158, 42, 43, 0.08));
  transform-origin: top center;
}}
.fp-body {{ display: flex; flex-direction: row-reverse; align-items: flex-start; gap: {fp_gap_px}px; margin-top: 8px; }}
.fp-col {{
  display: flex; flex-direction: column; align-items: center; gap: {fp_char_gap}px;
  line-height: 1.08;
  color: {fp_ink}; text-shadow: {fp_shadow}; opacity: 0;
}}
.fp-stanza-gap {{
  width: 1px; height: 420px; margin: 18px 8px 0 8px;
  background: linear-gradient(to bottom, rgba(74, 107, 98, 0.06), rgba(74, 107, 98, 0.45), rgba(74, 107, 98, 0.06));
  opacity: 0;
}}
.fp-accent {{ color: #a82b2c; }}
{type_css(full_poem["title"], len(full_poem["columns"]), title_size=full_poem.get("title_size"))}
.fp-dot {{ font-family: "SongWenKai", "SongPoetrySerif", serif; }}
"""


def finale_markup(card):
    """Use the same populated DOM for the fully revealed still and animated film."""
    parts = title_parts(card["title"])
    if not parts:
        raise ValueError("The closing card needs a visible title")
    title = []
    for i, part in enumerate(parts):
        cls = "fp-title-col fp-title-sub" if i else "fp-title-col"
        style = f' style="--secondary-title-size:{column_title_px("secondary_title", part)}px"' if i else ''
        title.append(f'<div class="{cls}"{style}>{"".join(map(glyph, part))}</div>')
    author = card["author"]
    seal, seal_style = seal_layout(author, card.get("seal"))
    columns = card["columns"]
    body = []
    split = card.get("stanza_break_after", -1)
    for i, column in enumerate(columns):
        body.append(f'<div class="fp-col">{"".join(map(glyph, column))}</div>')
        if i == split and i < len(columns) - 1:
            body.append('<div class="fp-stanza-gap" data-layout-ignore></div>')
    override = '' if card.get('title_size') is None else f' data-title-size="{float(card["title_size"]):g}"'
    return f'''<div id="full-poem-finale"{override}>
      <div class="fp-frame">
        <div class="fp-head" id="fp-head" style="opacity:0">
          <div class="fp-title" id="fp-title">{''.join(title)}</div>
          <div class="fp-meta" id="fp-meta">{escape(author)}</div>
          <div class="fp-seal" id="fp-seal" data-layout-ignore style="{seal_style}">{"".join(map(glyph, seal))}</div>
        </div>
        <div class="fp-rule" id="fp-rule" data-layout-ignore></div>
        <div class="fp-body" id="fp-body">{''.join(body)}</div>
      </div>
    </div>'''


def still_document(card, font_base):
    return f"""<!doctype html><meta charset="utf-8"><style>
{font_css(font_base)}
html, body {{ width:{MASTER_SIZE[0]}px; height:{MASTER_SIZE[1]}px; margin:0; position:relative; overflow:hidden; background:transparent; }}
{finale_css(card)}
#full-poem-finale, #fp-head, .fp-col, .fp-stanza-gap {{ opacity:1 !important; }}
</style><body style="visibility:hidden">{finale_markup(card)}<script>
document.fonts.ready.then(() => {{
    if (Array.from(document.fonts).every(face => face.status !== "error")) document.body.style.visibility = "visible";
}});
</script></body>"""


def template_digest(card, size, fonts):
    digest = hashlib.sha256(still_document(card, "fonts").encode("utf-8"))
    digest.update(str(tuple(size)).encode("ascii"))
    for _, filename, _ in FONT_FACES:
        with (fonts / filename).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def check_handoff_finale(manifest, manifest_dir, card, fonts):
    """When importing a storyboard, compare the actual production recipe to its approved one."""
    from finale_reference import assess_typography, checked_record

    assessment = assess_typography(card, manifest.get("finale_reference"))
    receipt = find_preprocess_handoff(manifest, manifest_dir)
    if receipt is None:
        return assessment
    record = json.loads(receipt.read_text(encoding="utf-8-sig"))
    if record.get("status") not in ("verified", "verified_local"):
        raise ValueError(f"The preprocessing handoff requires verification: {receipt}")
    if tuple(record.get("technical", {}).get("size", [])) != MASTER_SIZE:
        raise ValueError(f"The preprocessing handoff uses a different master canvas: {receipt}")
    if "files_sha256" in record and preview_id(record, record["files_sha256"]) != record.get("preview_id"):
        raise ValueError(f"The preprocessing handoff differs from its confirmed preview: {receipt}")
    keys = [shot.get("keyframe") for shot in manifest["shots"]]
    if not keys or keys not in record.get("orders", {}).values():
        raise ValueError(f"Production shot order differs from the approved preprocessing edit lists: {receipt}")
    expected = record.get("visual", {}).get("finale_template_sha256", {}).get(keys[-1])
    if expected != template_digest(card, MASTER_SIZE, fonts):
        raise ValueError(f"The production finale differs from the approved storyboard template, fonts or text: {receipt}")
    stored = checked_record(card, record.get("visual", {}).get("finale_typography"))
    if stored["status"] == "reference_verified":
        if "files_sha256" not in record:
            raise ValueError(f"The named-master evidence is missing its preview fingerprint: {receipt}")
        if "finale_reference" in manifest and manifest["finale_reference"] != stored["reference"]:
            raise ValueError(f"Production changed the named master from the approved typography comparison: {receipt}")
        for side in ("first", "last"):
            if f"frames/{keys[-1]}/{side}.png" not in stored["endpoints"]:
                raise ValueError(f"The approved typography comparison is missing the {side} endpoint: {receipt}")
        return stored
    return assessment
