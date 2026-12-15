"""Review the setting and geography against the actual inputs of each scene master."""
from __future__ import annotations

import os
from pathlib import Path

import continuity
from acting_plan import edition_shot_keys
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
    "pending",
    "unknown",
    "n/a",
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
        f"{label} needs review. View the unlabeled master at phone size before the comparison board. "
        "Check place, scale, landmarks, waterways and cross-zone harmony before using this image.",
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
            f"{label}: in setting_observation record what the uncaptioned image reads as, a visible cue "
            "distinguishing the nearest wrong interpretation and the space available for the planned action."
        )
    for field, msg in prompts.items():
        norm = _norm_note(reading.get(field))
        require(norm not in SCENE_PLACEHOLDERS, msg)
        require(norm not in seen, f"{label}: describe {field} separately from the other scene-master readings")
        seen.append(norm)
    if check_setting:
        require(reading.get("setting_read") == "supported",
                f"{label}: setting_read must be supported by a phone-size viewing. A mismatch or unclear "
                "required cue blocks use of this image; revise it and look again.")


def _active_scene_ids(spec: dict, bible: dict, project: dict, episode: Path) -> list[str]:
    scenes = bible.get("scenes") or {}
    if not scenes:
        return []
    paths = [episode / cfg["manifest"] for cfg in (project.get("editions") or {}).values()]
    body_keys, finale_keys = edition_shot_keys(read_json(path) for path in paths if path.is_file())
    ordered: list[str] = []
    counts: dict[str, int] = {}
    for shot in spec.get("shots") or []:
        if not continuity.uses_continuity(shot, bible):
            continue
        key = shot.get("key")
        if shot.get("reference_only") or (key not in body_keys and (shot.get("background_plates") or key in finale_keys)):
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


def _comparisons(scene_ids: list[str], scenes: dict) -> dict[str, list[str]]:
    """Use the first played zone by default. A separate setting can have its own primary."""
    comparisons = {}
    visiting = set()

    def visit(sid):
        require(sid not in visiting, f"scene/{sid}: cyclic compare_to; establish a primary without dependencies")
        if sid in comparisons:
            return
        visiting.add(sid)
        default = [scene_ids[0]] if sid in scene_ids[1:] else []
        sources = scenes[sid].get("compare_to", default)
        require(isinstance(sources, list) and all(isinstance(src, str) and src in scenes for src in sources)
                and len(set(sources)) == len(sources),
                f"scene/{sid}: compare_to must list distinct declared scene IDs")
        for src in sources:
            visit(src)
        visiting.remove(sid)
        comparisons[sid] = sources

    for sid in scene_ids:
        visit(sid)
    return comparisons


def job_path(episode: Path, raw: str) -> Path:
    """Normalize recorded relative paths and '..' without opening paths from job logs."""
    return Path(os.path.normpath(episode / raw))


def _check_recorded_sources(episode, files, comparisons, known):
    """A matching job can flag a conflict, not prove how the final image was made."""
    paths = set(known.values())
    for log in (episode / "prompts").glob("*.json"):
        try:
            job = read_json(log)
        except (OSError, ValueError):
            continue  # The frame lock treats unreadable usage records as unscoped.
        if not isinstance(job, dict) or job.get("kind") != "scene-master":
            continue
        target = job.get("target")
        if not isinstance(target, str):
            continue
        target = job_path(episode, target)
        target = known.get(target, target)
        if target not in files.values():
            continue
        refs = job.get("refs")
        require(isinstance(refs, list) and all(isinstance(p, str) for p in refs),
                f"Check the master reference list in {log.name}")
        used = {job_path(episode, p) for p in refs}
        for sid, path in files.items():
            if path != target:
                continue
            approved = {files[src] for src in comparisons[sid]}
            extra = paths.intersection(known.get(p, p) for p in used) - approved - {path}
            require(not extra, f"scene/{sid}: {log.name} refers to a master outside compare_to. "
                    "Check the actual sources; fix the comparison list or archive superseded jobs outside prompts/.")


def scene_masters(episode: Path, spec_path: Path, root: Path, *, prepare: bool = False,
                  sources_for: str | None = None) -> dict:
    """Prepare available masters, check the complete set, or check only a new master's inputs."""
    from frame_review import make_boards

    project = read_json(episode / "preprocess.json")
    spec, bible, bible_path = continuity.load_checked_spec(spec_path, episode=episode)
    if not bible:
        return {"status": "not_required"}
    scenes = bible.get("scenes") or {}
    comparisons = _comparisons(_active_scene_ids(spec, bible, project, episode), scenes)
    if sources_for is not None:
        # Check the full upstream chain, but attach only the direct comparisons to the job.
        direct = comparisons.get(sources_for, [])
        required = set(direct)
        for sid in reversed(comparisons):
            if sid in required:
                required.update(comparisons[sid])
        comparisons = {sid: srcs for sid, srcs in comparisons.items() if sid in required}
    if not comparisons:
        return {"status": "not_required"}
    style = continuity.resolve_path(spec_path.parent, spec.get("style_anchor"))
    require(style and style.is_file(), "Missing style_anchor image for scene-masters review")
    style = style.resolve()
    style_hash = hash_file(style)
    context = bible.get("scene_context") or {}
    shared = {k: v for k, v in context.items() if k != "settings"}
    qa = episode / QA_DIR
    record_path = qa / "scene_masters.json"
    saved = read_json(record_path) if record_path.is_file() else {}
    prior_rows = saved.get("rows") or {}
    rows, files, hashes, signatures = {}, {}, {}, {}
    available = {sid: scene_master_file(episode, spec_path, spec, bible, bible_path, sid) for sid in scenes}
    known = {job_path(episode, str(p)): p.resolve() for p in available.values() if p}
    board_rows = []
    missing = []

    # Dependency order lets us review a primary before drawing its dependents.
    for sid, sources in comparisons.items():
        sc = scenes[sid]
        mfile = available[sid]
        if not mfile or not mfile.is_file() or any(src not in files for src in sources):
            missing.append(sid)
            continue
        files[sid] = mfile.resolve()
        hashes[sid] = hash_file(mfile)
        compared = {src: hashes[src] for src in sources}
        key = f"scene/{sid}"
        setting = context.get("settings", {}).get(sid)
        staging = {}
        if setting:
            for shot in spec["shots"]:
                if shot.get("scene") == sid and not shot.get("reference_only"):
                    notes = shot.get("storyboard") or {}
                    staging[shot["key"]] = (shot.get("action"), notes.get("action"), notes.get("blocking"),
                                             continuity.shot_characters(shot, bible), shot.get("items"))
        sig = fingerprint(sid, sc, hashes[sid], style_hash, compared, shared, setting, staging)
        signatures[sid] = sig
        prev = prior_rows.get(key) or {}
        if prev.get("signature") == sig:
            rows[key] = {**prev, "master": str(files[sid])}
        else:
            rows[key] = pending_scene_row(files[sid], sig, sc)
            if context:
                rows[key].update(setting_read="pending", setting_observation="")
        rows[key]["compared_to"] = compared
        if prepare:
            for src in sources or [None]:
                row = {"left": ("频道画风母图", style), "right": (f"场景母图 · {sid}", files[sid])}
                if src is not None:
                    row["third"] = (f"主区母图参照 · {src}", files[src])
                board_rows.append(row)

    require(not missing or (prepare and rows),
            "Missing scene master image(s) or their comparison sources: " + ", ".join(missing)
            + ". Generate and review the primary first. For an occupied master awaiting its pilot, "
            "use a separate empty master_image or make the pilot itself the establishing frame.")
    _check_recorded_sources(episode, files, comparisons, known)
    overall_sig = fingerprint(signatures)
    if prepare:
        qa.mkdir(parents=True, exist_ok=True)
        boards = make_boards("scene-masters", board_rows, qa, root, width=640)
        write_json(record_path, {"style_anchor": str(style), "signature": overall_sig,
                                 "boards": boards, "rows": rows, "missing": missing})
        return {"status": "awaiting_visual_review", "record": str(record_path), "boards": boards,
                "scenes": list(files), "missing": missing}

    require(record_path.is_file(),
            "Run `preprocess.py scene-masters <episode>`, inspect the images and fill qa/preprocess/scene_masters.json.")
    for sid, sig in signatures.items():
        key = f"scene/{sid}"
        reading = prior_rows.get(key)
        require(isinstance(reading, dict) and reading.get("signature") == sig
                and reading.get("compared_to") == rows[key]["compared_to"],
                f"{key}: scene master, setting, staging or comparison changed; rerun "
                "`preprocess.py scene-masters <episode>` and reinspect.")
        _require_scene_row(reading, key, check_setting=bool(context))

    if sources_for is not None:
        return {"status": "passed", "inputs": [files[sid] for sid in direct]}
    return {
        "status": "passed",
        "signature": overall_sig,
        "signatures": signatures,
        "scenes": {sid: str(mfile) for sid, mfile in files.items()},
        "boards": saved.get("boards") or [],
    }
