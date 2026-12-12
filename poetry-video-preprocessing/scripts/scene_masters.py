"""Visual topology, hydrology, and cross-zone harmony gate for episode scene masters."""
from __future__ import annotations

from pathlib import Path

import continuity
from episode_standards import fingerprint, hash_file
from preprocess import QA_DIR, read_json, require, scene_master_file, write_json

SCENE_PLACEHOLDERS = {
    "",
    "ok",
    "pass",
    "passed",
    "同上",
    "通过",
    "符合",
    "符合要求",
    "一致",
    "统一",
    "场景一致",
    "场景统一",
    "前后一致",
    "无异常",
    "正常",
    "国风动画",
    "待补",
    "待定",
}


def _norm_note(value) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).casefold().strip("。.!！?？")


def require_scene_continuity_observation(value, label: str, *, other_notes: tuple[str, ...] = ()) -> str:
    """Reject empty, placeholder, or copy-pasted scene_continuity_observation entries."""
    norm = _norm_note(value)
    require(
        norm not in SCENE_PLACEHOLDERS,
        f"{label}: inspect this shot beside its scene master on scene-consistency-*.jpg and record concrete "
        "landmark placement/count, continuous waterway/road entry-to-exit geometry, and skyline/lighting match "
        "in scene_continuity_observation (reject dead-ending streams, floating bridges, extra buildings, or terrain jumps)",
    )
    existing = {_norm_note(n) for n in other_notes if _norm_note(n)}
    require(
        norm not in existing,
        f"{label}: describe scene_continuity_observation separately from observation and style_observation",
    )
    return value.strip()


def pending_scene_row(master_path: Path, signature: str, scene_cfg: dict) -> dict:
    return {
        "result": "pending",
        "landmark_topology": "",
        "waterway_continuity": "",
        "cross_zone_harmony": "",
        "master": str(master_path),
        "spatial_map": continuity.spatial_map_text(scene_cfg),
        "signature": signature,
    }


def _require_scene_row(reading: dict | None, label: str, *, check_setting=False) -> None:
    require(
        isinstance(reading, dict) and reading.get("result") == "pass",
        f"{label} needs a scene-master topology and hydrology review. Open qa/preprocess/scene-masters-*.jpg "
        "and confirm fixed landmark placement/counts, continuous unbroken entry-to-exit waterways and grounded "
        "bridges, and cross-zone mountain/lighting harmony before generating batch frames.",
    )
    seen: list[str] = []
    prompts = {
        "landmark_topology": (
            f"{label}: record concrete left/center/right and near/far landmark positions and counts "
            "(trees, bridges, buildings, walls, bluffs, mountain skyline) in landmark_topology"
        ),
        "waterway_continuity": (
            f"{label}: verify every visible river/creek flows unbroken from entry edge to exit edge "
            "(never dead-ending under a tree or vanishing mid-field) and every bridge spans bank-to-bank over water "
            "in waterway_continuity (or record why this zone has no water)"
        ),
        "cross_zone_harmony": (
            f"{label}: compare lighting direction, terrain material, vegetation, and mountain skyline against the "
            "channel style anchor and sibling scene masters in cross_zone_harmony"
        ),
    }
    if check_setting:
        prompts["setting_observation"] = (
            f"{label}: describe what in this image supports the reading and what stays outside the view "
            "in setting_observation. Check the era, building function, sightlines and narrative plane."
        )
    for field, msg in prompts.items():
        norm = _norm_note(reading.get(field))
        require(norm not in SCENE_PLACEHOLDERS, msg)
        require(norm not in seen, f"{label}: describe {field} separately from the other scene-master readings")
        seen.append(norm)


def _active_scene_ids(spec: dict, bible: dict, project: dict, episode: Path) -> list[str]:
    scenes = bible.get("scenes") or {}
    if not scenes:
        return []
    finale_keys: set[str] = set()
    for cfg in (project.get("editions") or {}).values():
        mpath = episode / cfg["manifest"]
        if mpath.is_file():
            mshots = read_json(mpath).get("shots") or []
            if mshots:
                finale_keys.add(mshots[-1]["keyframe"])
    ordered: list[str] = []
    counts: dict[str, int] = {}
    for shot in spec.get("shots") or []:
        if not continuity.uses_continuity(shot, bible):
            continue
        if shot.get("reference_only") or shot.get("background_plates") or shot.get("key") in finale_keys:
            continue
        sid = shot.get("scene")
        if sid and sid in scenes:
            counts[sid] = counts.get(sid, 0) + 1
            if sid not in ordered:
                ordered.append(sid)
    return [
        sid for sid in ordered
        if counts.get(sid, 0) >= 2 or scenes[sid].get("master_image") or scenes[sid].get("master")
    ]


def scene_masters(episode: Path, spec_path: Path, root: Path, *, prepare: bool = False) -> dict:
    """Build or validate the scene-master topology/hydrology review gate."""
    from frame_review import make_boards

    project = read_json(episode / "preprocess.json")
    spec, bible, bible_path = continuity.load_checked_spec(spec_path, episode=episode)
    if not bible:
        return {"status": "not_required"}
    scene_ids = _active_scene_ids(spec, bible, project, episode)
    if not scene_ids:
        return {"status": "not_required"}

    scenes = bible.get("scenes") or {}
    style_anchor = continuity.resolve_path(spec_path.parent, spec.get("style_anchor"))
    require(style_anchor and style_anchor.is_file(), "Missing style_anchor image for scene-masters review")

    entries: list[tuple[str, Path, dict, str]] = []
    context = bible.get("scene_context")
    missing: list[str] = []
    for sid in scene_ids:
        sc = scenes[sid]
        mfile = scene_master_file(episode, spec_path, spec, bible, bible_path, sid)
        if not (mfile and mfile.is_file()):
            missing.append(sid)
            continue
        sig = fingerprint(
            sid,
            str(sc.get("lock") or "").strip(),
            continuity.spatial_map_text(sc),
            str(sc.get("screen_direction") or "").strip(),
            hash_file(mfile),
            *([context] if context else []),
        )
        entries.append((sid, mfile.resolve(), sc, sig))

    require(
        not missing,
        "Missing approved scene master image(s) for scene(s): "
        + ", ".join(missing)
        + ". Generate each scene's master via `image-job --kind scene-master` before running `scene-masters` or batch frames.",
    )

    qa = episode / QA_DIR
    qa.mkdir(parents=True, exist_ok=True)
    record_path = qa / "scene_masters.json"
    prior_doc = read_json(record_path) if record_path.is_file() else {}
    prior_rows = prior_doc.get("rows") or {}

    primary_sid, primary_path, _, _ = entries[0]
    board_rows = []
    for sid, mfile, _, _ in entries:
        row = {
            "left": ("频道画风母图", style_anchor.resolve()),
            "right": (f"场景母图 · {sid}", mfile),
        }
        if len(entries) >= 2 and sid != primary_sid:
            row["third"] = (f"主区母图参照 · {primary_sid}", primary_path)
        board_rows.append(row)

    rows: dict[str, dict] = {}
    for sid, mfile, sc, sig in entries:
        key = f"scene/{sid}"
        prev = prior_rows.get(key) or {}
        if prev.get("signature") == sig:
            rows[key] = {**prev, "master": str(mfile), "spatial_map": continuity.spatial_map_text(sc)}
        else:
            rows[key] = pending_scene_row(mfile, sig, sc)
            if context:
                rows[key]["setting_observation"] = ""

    overall_sig = fingerprint(*[(sid, sig) for sid, _, _, sig in entries])

    if prepare:
        boards = make_boards("scene-masters", board_rows, qa, root, width=640)
        payload = {
            "style_anchor": str(style_anchor.resolve()),
            "signature": overall_sig,
            "boards": boards,
            "rows": rows,
        }
        write_json(record_path, payload)
        return {
            "status": "awaiting_visual_review",
            "record": str(record_path),
            "boards": boards,
            "scenes": [sid for sid, _, _, _ in entries],
        }

    require(
        record_path.is_file(),
        "Run `preprocess.py scene-masters <episode>` to generate qa/preprocess/scene-masters-*.jpg, inspect "
        "every scene master's landmark topology, continuous waterway flow and cross-zone harmony, fill "
        "qa/preprocess/scene_masters.json, and pass `scene-masters --check` before batch frames.",
    )
    saved = read_json(record_path)
    saved_rows = saved.get("rows") or {}
    for sid, _, _, sig in entries:
        key = f"scene/{sid}"
        reading = saved_rows.get(key)
        require(
            isinstance(reading, dict) and reading.get("signature") == sig,
            f"{key}: scene master, context or spatial lock changed after review; rerun `preprocess.py scene-masters <episode>` and reinspect.",
        )
        _require_scene_row(reading, key, check_setting=bool(context))

    return {
        "status": "passed",
        "signature": overall_sig,
        "scenes": {sid: str(mfile) for sid, mfile, _, _ in entries},
        "boards": saved.get("boards") or [],
    }
