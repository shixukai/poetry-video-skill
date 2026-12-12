"""Check a setting brief against the recitation and visual inputs. Sources still need human review."""
from __future__ import annotations

import json
import re
from pathlib import Path

from appreciation import edition_segments
from episode_standards import verse_characters

PLANES = {"present": "眼前", "memory": "回忆", "imagined": "想象", "dream": "梦境",
          "allusion": "用典", "metaphor": "比喻", "narrated": "叙述中的事件"}
FIELDS = {"perspective": "谁在看", "background": "时代与处境", "uncertainty": "存疑之处", "reading": "本片的读法"}


def _field(row, name, where):
    text = row.get(name) if isinstance(row, dict) else None
    if (not isinstance(text, str) or text.strip().casefold() in
            {"", "tbd", "todo", "unknown", "none", "n/a", "-", "...", "待定", "待补", "同上", "不详", "无"}):
        raise ValueError(f"scene_context {where}: explain {name} (state the limits of the evidence if uncertain)")
    return text.strip()


def _norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)


def check_visual_text(bible, sid, label, *parts):
    """Match only the editor's scene-specific exclusions, never the research or a negative prompt."""
    context = bible.get("scene_context")
    if not context or not sid:
        return
    row = context["settings"][sid]
    for text in _strings(list(parts)):
        for term in row.get("avoid", []):
            if _norm(term) in _norm(text):
                raise ValueError(f"scene_context {sid}: {label} conflicts with excluded visual {term!r}. "
                                 "Recheck the setting and revise the positive depiction.")


def validate_context(bible, original, shots=(), *, before_design=False):
    ctx = bible.get("scene_context")
    if not isinstance(ctx, dict):
        raise ValueError("Missing scene_context in continuity_bible.json. Research the work before designing sets.")
    for field in FIELDS:
        _field(ctx, field, "work")
    sources = ctx.get("sources")
    if not isinstance(sources, list):
        raise ValueError("scene_context requires sources with source, locator and scope")
    kinds = set()
    for src in sources:
        for field in ("source", "locator", "scope"):
            _field(src, field, "sources")
        kinds.add(_field(src, "kind", "sources"))
    if not {"text", "context"} <= kinds:
        raise ValueError("scene_context needs both text and context evidence (kind: text / context)")
    rows = ctx.get("settings")
    if not isinstance(rows, dict) or not rows:
        raise ValueError("scene_context.settings needs a reading for each intended scene ID")
    verse = verse_characters(original)
    if not verse:
        raise ValueError("scene_context requires the original poem or prose in the recitation plan")
    scenes = bible.get("scenes") or {}
    if not before_design and set(scenes) != set(rows):
        raise ValueError(f"scene_context.settings and scene IDs differ: {sorted(set(rows) ^ set(scenes))}")
    for sid, row in rows.items():
        quote = verse_characters(_field(row, "quote", sid))
        if not quote or quote not in verse:
            raise ValueError(f"scene_context {sid}: quote must come from the recited original, not commentary")
        if _field(row, "plane", sid) not in PLANES:
            raise ValueError(f"scene_context {sid}: choose a plane from {', '.join(PLANES)}")
        for field in ("place", "view", "exclude"):
            _field(row, field, sid)
        terms = row.get("avoid", [])
        if not isinstance(terms, list) or any(not isinstance(t, str) or not t.strip() for t in terms):
            raise ValueError(f"scene_context {sid}: avoid must be a list of nonempty literal visual phrases")
        if before_design:
            continue
        scene = scenes[sid]
        anchor = _field(row, "anchor", sid)
        if not any(_norm(anchor) in _norm(s) for s in _strings([scene.get("lock"), scene.get("spatial_map")])):
            raise ValueError(f"scene_context {sid}: anchor {anchor!r} is absent from lock and spatial_map")
        check_visual_text(bible, sid, "scene", *(scene.get(k) for k in (
            "lock", "spatial_map", "weather", "light", "time_of_day", "screen_direction", "states")))
    for shot in shots:
        sid = shot.get("scene")
        if sid and sid not in rows:
            raise ValueError(f"scene_context missing for shot {shot.get('key')} in {sid}")
        notes = shot.get("storyboard") or {}
        check_visual_text(bible, sid, shot.get("key"), *(shot.get(k) for k in (
            "prompt", "action", "framing", "entry_state", "exit_state", "motion", "camera")),
            *(notes.get(k) for k in ("first", "last", "action", "blocking", "framing", "camera")))
    return {"status": "passed", "settings": sorted(rows), "sources": len(sources)}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_workspace(folder: Path, spec, bible, *, project=None, before_design=False):
    """Shared by preprocessing, the production spec loader and the pre-design CLI."""
    if project is None:
        config = folder / "preprocess.json"
        project = _read(config) if config.is_file() else {}
    if not (before_design or project.get("scene_context_required") or spec.get("scene_context_required")
            or "scene_context" in (bible or {})):
        return {"status": "not_required"}
    if not isinstance((bible or {}).get("scene_context"), dict):
        raise ValueError("Missing scene_context. Read shared/references/scene-context.md before designing scenes.")
    rec = project.get("editions", {}).get("recitation", {})
    if rec.get("voice_plan"):
        path = folder / rec["voice_plan"]
    elif rec.get("manifest"):
        manifest = folder / rec["manifest"]
        path = manifest.parent / _read(manifest)["voice_plan_json"]
    else:
        path = folder / spec.get("scene_context_voice_plan", "script/recitation.json")
    segments = edition_segments(_read(path))
    original = "".join(s["text"] for s in segments if s.get("role") == "poem")
    return validate_context(bible, original, spec.get("shots", []), before_design=before_design)


def creator_notes(bible):
    """Only editorial previews and the signed manuscript receive this research."""
    ctx = (bible or {}).get("scene_context")
    if not ctx:
        return []
    notes = [f"{label}　{ctx[field]}" for field, label in FIELDS.items()]
    for row in ctx["settings"].values():
        notes.extend([f"「{row['quote']}」〔{PLANES[row['plane']]}〕　{row['place']}",
                      f"画面与视线　{row['view']}", f"画外保留　{row['exclude']}"])
    for src in ctx["sources"]:
        notes.append(f"依据　{src['source']}（{src['locator']}）　{src['scope']}")
    return notes
