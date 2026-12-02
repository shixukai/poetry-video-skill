"""Prepare style-locked image generation jobs (for hosted image_gen, Qwen, or manual runs).

Guarantees three invariants that ad-hoc scripts frequently break:
  1. Never uses a blacklisted legacy anchor, low-res thumbnail, or the review-only reject board.
  2. Always puts char_style_anchor first on character sheets and keeps it attached (directly or
     inside a labeled cast board) on every occupied opening and closing frame.
  3. Hard-blocks batch occupied frames until character-style --check passes with creator pilot
     confirmation.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

import continuity
from character_reference import read_identity_reference
from character_style import character_anchor_for, check_anchor_hygiene, character_style, is_female_character, resolve_reject_board
from episode_standards import hash_file
from frame_review import board_font
from preprocess import now, read_json, require, write_json, write_text


def _labeled_cast_board(entries: list[tuple[Path, str]], out: Path, root: Path) -> Path:
    """Tile char_style_anchor + cast sheet(s) into one clearly labeled 16:9-friendly board."""
    font = board_font(root)
    tile_h, label_h, gap = 720, 38, 18
    tiles = []
    for path, title in entries:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            tile_w = max(1, round(rgb.width * tile_h / rgb.height))
            tiles.append((rgb.resize((tile_w, tile_h), Image.Resampling.LANCZOS), title))
    total_w = sum(im.width for im, _ in tiles) + gap * (len(tiles) + 1)
    board = Image.new("RGB", (total_w, tile_h + label_h + gap * 2), (240, 236, 228))
    draw = ImageDraw.Draw(board)
    x = gap
    for im, title in tiles:
        draw.text((x + 6, 8), title, font=font, fill=(28, 34, 38))
        board.paste(im, (x, label_h + gap))
        x += im.width + gap
    board.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    board.save(out, format="PNG", compress_level=6)
    return out


def _scene_master_file(episode: Path, spec_path: Path, spec: dict, bible: dict, bible_path: Path, scene_id: str) -> Path | None:
    scene = (bible.get("scenes") or {}).get(scene_id) or {}
    if scene.get("master_image"):
        p = continuity.bible_file(bible, bible_path, scene["master_image"])
        return p if p and p.is_file() else None
    master_key = scene.get("master")
    if not master_key:
        return None
    candidates = [
        episode / "frames" / master_key / "first.png",
        episode / "refs" / f"{master_key}.png",
        episode / "refs" / f"{master_key}.jpg",
        spec_path.parent / spec.get("out_dir", "keyframes") / f"{master_key}.png",
        spec_path.parent / spec.get("out_dir", "keyframes") / f"{master_key}.jpg",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _resolve_prev_frame(episode: Path, prev_token: str) -> Path:
    parts = prev_token.strip().split("/")
    require(len(parts) == 2 and parts[1] in ("first", "last"),
            f"Invalid --prev value {prev_token!r}; expected '<shot_key>/<first|last>'")
    path = episode / "frames" / parts[0] / f"{parts[1]}.png"
    require(path.is_file(), f"Previous approved frame not found: {path}")
    return path


def _check_extra_refs(episode: Path, raw_refs: list[str], reject_hash: str | None) -> list[Path]:
    out = []
    for raw in raw_refs or ():
        p = Path(raw)
        resolved = p if p.is_absolute() else (episode / p)
        check_anchor_hygiene(resolved, f"extra_ref({raw})", require_min_width=False, reject_board_hash=reject_hash)
        out.append(resolved.resolve())
    return out


def prepare_image_job(
    episode: Path,
    root: Path,
    *,
    kind: str,
    prompt_text: str,
    shot_key: str | None = None,
    side: str = "first",
    character: str | None = None,
    char_state: str = "default",
    prev_token: str | None = None,
    extra_refs: list[str] | None = None,
    name: str | None = None,
    target: str | None = None,
    max_refs: int = 4,
    include_scenic_light: bool = False,
    auto_prefix: bool = True,
) -> dict:
    require(kind in ("sheet", "scene-master", "pilot", "frame"),
            f"Unsupported image-job kind {kind!r}; expected sheet, scene-master, pilot or frame")
    require(isinstance(prompt_text, str) and prompt_text.strip(), "Positive prompt text is required")

    project = read_json(episode / "preprocess.json")
    spec_path = episode / project["keyframes_spec"]
    spec, bible, bible_path = continuity.load_spec_and_bible(spec_path)
    require(bible is not None, "continuity_bible.json is required before preparing image jobs")

    reject_board = resolve_reject_board(spec_path, spec)
    reject_hash = hash_file(reject_board) if reject_board else None
    scenic = continuity.resolve_path(spec_path.parent, spec.get("style_anchor"))
    check_anchor_hygiene(scenic, "style_anchor", require_min_width=False, reject_board_hash=reject_hash)
    char_anchor = continuity.resolve_path(spec_path.parent, spec.get("char_style_anchor"))
    extras = _check_extra_refs(episode, extra_refs or [], reject_hash)

    refs: list[tuple[Path, str]] = []
    is_character_job = False
    char_anchor_included = False
    cast_states: list[tuple[str, str]] = []
    identity = None
    resolved_target: Path

    if kind == "sheet":
        require(character and character in (bible.get("characters") or {}),
                f"--character must name a character declared in continuity_bible.json (got {character!r})")
        selected_anchor = character_anchor_for(character, spec_path, spec, bible, bible_path, char_anchor)
        style_hash, _ = check_anchor_hygiene(selected_anchor, "char_style_anchor", require_min_width=True, reject_board_hash=reject_hash)
        is_character_job = True
        char_anchor_included = True
        cast_states.append((character, char_state))
        identity = read_identity_reference(character, bible["characters"][character], bible_path, reject_board_hash=reject_hash)
        female_note = "female " if is_female_character(character, bible) else ""
        if identity:
            same_person = (f"the creator-named earlier portrayal of this SAME PERSON in {identity.source_episode} "
                           f"({', '.join(identity.source_shots)}). PRIMARY FACIAL IDENTITY: preserve recognizable facial "
                           "landmarks. Apply the current episode's age, expression, coiffure and clothing.")
            images = identity.images
            if len(images) > 1 and len(images) + 1 + len(extras) + int(include_scenic_light) > max(2, max_refs):
                board = episode / "refs" / "_cast_boards" / f"{name or character}_identity.png"
                _labeled_cast_board([(p, f"{identity.source_episode} · {i}") for i, p in enumerate(images, 1)], board, root)
                images = (board.resolve(),)
            refs.append((images[0], same_person))
            shader = "the channel's 3D rendering reference for sculpted lids, grouped hair and warm matte materials"
            if len(images) == len(identity.images) and identity.hashes[0] == style_hash:
                refs[0] = (images[0], same_person + " This image also supplies the channel rendering reference.")
            else:
                refs.append((selected_anchor.resolve(), shader))
            refs.extend((p, "another view of the same earlier facial identity") for p in images[1:]
                        if p != selected_anchor.resolve())
        else:
            refs.append((
                selected_anchor.resolve(),
                f"the channel's official 3D Guofeng animation {female_note}character sculpting benchmark - "
                "3D RENDERING SHADER & PROPORTION STYLE ONLY (UNRELATED PERSON - NEVER COPY THIS PERSON'S FACE, JAW, "
                "EYES, BROWS, NOSE, MOUTH, BEARD, EXPRESSION, AGE OR CLOTHES): match ONLY its 5.5-6.4 head stylized "
                "animated craft, simplified smooth 3D facial planes, noticeably enlarged expressive eyes with sculpted "
                "eyelids, smooth solid grouped hair locks and warm matte porcelain-clay shading; sculpt a COMPLETELY "
                "DIFFERENT, UNRELATED INDIVIDUAL's face, bone structure, age, build, hairstyle, headwear, dynasty "
                "garments, gender-appropriate footwear and ornaments strictly from the character brief",
            ))
        if include_scenic_light:
            refs.append((scenic.resolve(), "soft ambient channel lighting harmony only (never override character sculpting)"))
        for p in extras:
            if not identity or p not in identity.images:
                refs.append((p, "supplementary visual detail as specified in the brief, with the outfit and headwear from the selected character state"))
        fallback = continuity.resolve_path(spec_path.parent, spec.get("char_sheet"))
        sheet_target = Path(target) if target else continuity.character_sheet_for(
            character, bible, bible_path, fallback, char_state,
        )
        require(sheet_target is not None, f"{character}/{char_state}: declare a sheet path in continuity_bible.json or pass --target")
        resolved_target = sheet_target if sheet_target.is_absolute() else (episode / sheet_target)
        job_name = name or (f"sheet_{character}" if char_state == "default" else f"sheet_{character}_{char_state}")
    else:
        shots = {s["key"]: s for s in spec["shots"]}
        require(shot_key and shot_key in shots, f"Unknown --shot key {shot_key!r}")
        shot = shots[shot_key]
        characters = continuity.shot_characters(shot, bible)

        if kind == "scene-master":
            require(not characters, f"{shot_key}: scene-master must be unoccupied (use_char=false)")
            refs.append((scenic.resolve(), "the channel's character-free 3D Guofeng animation scenic style and lighting reference"))
            for item_sheet in continuity.item_sheets_for(shot, bible, bible_path):
                if item_sheet.is_file():
                    refs.append((item_sheet.resolve(), "the approved recurring object sheet"))
            for p in extras:
                refs.append((p, "supplementary approved set reference"))
            scene_cfg = (bible.get("scenes") or {}).get(shot.get("scene")) or {}
            default_master = (continuity.bible_file(bible, bible_path, scene_cfg["master_image"])
                              if scene_cfg.get("master_image") else (episode / "refs" / f"{shot_key}.png"))
            resolved_target = Path(target) if target else default_master
            if not resolved_target.is_absolute():
                resolved_target = episode / resolved_target
            job_name = name or f"master_{shot_key}"
        else:
            require(side in ("first", "last"), f"Invalid --side {side!r}; expected first or last")
            if kind == "pilot":
                require(bool(characters), f"{shot_key}: pilot shot must depict at least one character")
                require(shot_key == spec.get("character_style_sample") and side == "first",
                        f"pilot job must match character_style_sample ({spec.get('character_style_sample')!r}) with --side first")
            elif characters:
                # Hard batch gate: NO non-pilot occupied frame may be prepared before the pilot is confirmed.
                try:
                    lock = character_style(episode, spec_path, root, prepare=False)
                except ValueError as exc:
                    raise ValueError(
                        f"Occupied batch frame blocked before character-style --confirm-pilot: {exc}"
                    ) from exc
                require(
                    lock["status"] == "passed",
                    f"Occupied batch frame blocked before character-style --confirm-pilot: "
                    f"{lock.get('detail') or lock['status']}",
                )

            is_character_job = bool(characters)
            is_finale = not shot.get("reference_only") and (
                bool(shot.get("background_plates")) or any(
                    read_json(episode / cfg["manifest"])["shots"][-1]["keyframe"] == shot_key
                    for cfg in project["editions"].values()
                )
            )
            if side == "last":
                first_path = (episode / "refs" / "plates" / shot_key / "first.png"
                              if is_finale else episode / "frames" / shot_key / "first.png")
                require(first_path.is_file(), f"Generate and inspect {first_path} before preparing the last frame")
                refs.append((first_path.resolve(), "the approved opening frame of this exact shot - keep the same set, lighting, characters, costumes and props while advancing only the described motion"))
            if prev_token:
                prev_path = _resolve_prev_frame(episode, prev_token)
                refs.append((prev_path.resolve(), f"the preceding approved frame ({prev_token}) - continue pose, props and screen direction"))

            master_file = _scene_master_file(episode, spec_path, spec, bible, bible_path, shot["scene"])
            if master_file and all(master_file.resolve() != p for p, _ in refs):
                refs.append((master_file.resolve(), "the approved scene master - preserve set geography, architecture, landmarks and light direction"))

            if is_character_job:
                check_anchor_hygiene(char_anchor, "char_style_anchor", require_min_width=True, reject_board_hash=reject_hash)
                char_anchor_included = True
                fallback = continuity.resolve_path(spec_path.parent, spec.get("char_sheet"))
                # Select the appropriate character style benchmark(s) for this shot's cast (male/female/mixed).
                # On occupied scene frames (pilot & frame), place the episode's own cast sheet(s) FIRST so the
                # protagonist's unique facial identity dominates, and place the channel benchmark AFTER strictly
                # as a 3D shader-style safeguard (never copying the benchmark character's face).
                style_benchmarks: list[tuple[Path, str]] = []
                seen_bench: set[Path] = set()
                for cid in characters:
                    bench = character_anchor_for(cid, spec_path, spec, bible, bible_path, char_anchor).resolve()
                    if bench not in seen_bench:
                        check_anchor_hygiene(bench, f"{cid} char_style_anchor", require_min_width=True, reject_board_hash=reject_hash)
                        seen_bench.add(bench)
                        title = (
                            "FEMALE 3D SHADER STYLE ONLY (DO NOT COPY FACE)"
                            if is_female_character(cid, bible) and bench != char_anchor.resolve()
                            else "3D SHADER STYLE ONLY (DO NOT COPY FACE)"
                        )
                        style_benchmarks.append((bench, title))
                sheet_entries: list[tuple[Path, str]] = []
                for cid in characters:
                    state = continuity.char_state_id(shot, cid)
                    cast_states.append((cid, state))
                    sheet = continuity.character_sheet_for(cid, bible, bible_path, fallback, state)
                    require(sheet and sheet.is_file(), f"{shot_key}: missing approved character sheet for {cid}/{state}")
                    label = (bible["characters"].get(cid) or {}).get("label", cid)
                    sheet_entries.append((sheet.resolve(), f"EXACT FACE & COSTUME: {cid} ({label})"))
                cast_entries: list[tuple[Path, str]] = [*sheet_entries, *style_benchmarks]
                scene_slots = len(refs)

                item_refs = [
                    (p.resolve(), "the approved recurring object sheet")
                    for p in continuity.item_sheets_for(shot, bible, bible_path)
                    if p.is_file()
                ]
                extra_pairs = [(p, "supplementary approved visual reference") for p in extras]
                scenic_pair = (scenic.resolve(), "the channel's 3D Guofeng animation lighting and color harmony reference")

                # Always keep every depicted cast sheet FIRST, followed by char_style_anchor(s) as shader-only guard.
                # If total slots would exceed max_refs, tile cast sheets (left) + shader benchmark (right) into one board.
                needed_unpacked = len(refs) + len(cast_entries) + 1 + len(item_refs) + len(extra_pairs)
                if needed_unpacked <= max(2, max_refs):
                    for sheet_path, title in sheet_entries:
                        refs.append((
                            sheet_path,
                            f"{title} - PRIMARY IDENTITY REFERENCE: match 100% of this person's exact face, bone "
                            "structure, eyes, brows, nose, jaw, age, hairstyle, headwear, footwear, costume cut and colors",
                        ))
                    for bench_path, bench_title in style_benchmarks:
                        refs.append((
                            bench_path,
                            f"{bench_title} - 3D RENDERING SHADER & PROPORTION STYLE ONLY (UNRELATED CHARACTER, "
                            "NEVER COPY THIS PERSON'S FACE, JAW, EYES, BROWS, NOSE OR BEARD): preserve ONLY its "
                            "stylized 3D animated shader, grouped hair sculpting and clean matte porcelain-clay skin "
                            "finish under this scene's lighting",
                        ))
                    refs.append(scenic_pair)
                    refs.extend(item_refs)
                    refs.extend(extra_pairs)
                else:
                    board_name = name or f"{shot_key}_{side}"
                    board_path = _labeled_cast_board(
                        cast_entries,
                        episode / "refs" / "_cast_boards" / f"{board_name}_cast_style.png",
                        root,
                    )
                    refs.append((
                        board_path.resolve(),
                        "a labeled character reference board combining left-to-right: "
                        "FIRST on the left, each depicted character's EXACT identity and costume sheet (PRIMARY IDENTITY - "
                        "match 100% of their unique face, bone structure, age, hairstyle, headwear and costume); "
                        "followed on the right by the channel's 3D shader-style benchmark (RENDERING SHADER ONLY - "
                        "UNRELATED PERSON, NEVER COPY THIS BENCHMARK'S FACE, JAW, EYES OR BEARD; match only its stylized "
                        "3D animation shading, grouped hair sculpting and matte porcelain-clay skin finish)",
                    ))
                    for candidate in [*item_refs, *extra_pairs, scenic_pair]:
                        if len(refs) < max(2, max_refs):
                            refs.append(candidate)
                if scene_slots and any(bible["characters"][cid].get("identity_reference") for cid in characters):
                    # The current cast sheet carries age and costume into the scene.
                    # Keep the opening plate and set references for pose and composition.
                    n_cast = len(sheet_entries) if needed_unpacked <= max(2, max_refs) else 1
                    refs = refs[scene_slots:scene_slots + n_cast] + refs[:scene_slots] + refs[scene_slots + n_cast:]
            else:
                refs.append((scenic.resolve(), "the channel's character-free 3D Guofeng animation scenic style and lighting reference"))
                for item_sheet in continuity.item_sheets_for(shot, bible, bible_path):
                    if item_sheet.is_file():
                        refs.append((item_sheet.resolve(), "the approved recurring object sheet"))
                for p in extras:
                    refs.append((p, "supplementary approved scenic reference"))

            default_dest = (episode / "refs" / "plates" / shot_key / f"{side}.png"
                            if is_finale else episode / "frames" / shot_key / f"{side}.png")
            resolved_target = Path(target) if target else default_dest
            if not resolved_target.is_absolute():
                resolved_target = episode / resolved_target
            job_name = name or f"{shot_key}_{side}"

    body = prompt_text.strip()
    wardrobe = []
    for cid, state in cast_states:
        ch = (bible.get("characters") or {}).get(cid) or {}
        label = ch.get("label") or cid
        details = []
        if kind == "sheet":
            role = str(ch.get("role") or "").strip()
            if role and role not in body:
                details.append(f"social role/era: {role}")
            face_lock = str(ch.get("lock") or "").strip()
            if face_lock and face_lock not in body:
                details.append(face_lock)
            if identity:
                details.extend(text for text in (identity.carry_over, identity.shift) if text and text not in body)
        outfit = continuity.costume_for_state(bible, cid, state)
        if outfit and outfit not in body:
            details.append(outfit)
        if details:
            wardrobe.append(f"{label} ({cid}): {'; '.join(details)}")
    if wardrobe:
        if kind == "sheet":
            female_sheet = bool(character and is_female_character(character, bible))
            extra_cue = (
                "For feminine continuous-sole silk/embroidered footwear and head ornaments, follow the role and active outfit, including the specified count, material and wearer's side. "
                if female_sheet
                else "Include gender- and role-appropriate continuous-sole period footwear and headwear. "
            )
            lead = ("Retain the facial identity in the named earlier portrayal. Use the active episode brief for age, "
                    "performance, garment layers and ornament placement. " + extra_cue) if identity else (
                "Sculpt a COMPLETELY NEW, UNRELATED INDIVIDUAL's face, bone structure, age and expression "
                "(strictly distinct from the benchmark reference's face - never a same-face costume swap), "
                "paired with dynasty garments, textiles, footwear, hairstyle, headwear and ornaments from these specifications "
                "(never default to generic peasant clothes or copy the benchmark's robe). " + extra_cue
            )
        else:
            lead = "Follow these wardrobe details wherever visible in the requested framing. "
        body = body.rstrip(". ") + ". " + lead + " ".join(wardrobe)
    if is_character_job and auto_prefix:
        body = continuity.animated_character_prompt(body)
    final_prompt = f"{body.rstrip('. ')}. {continuity.roles_sentence([role for _, role in refs])}"

    issues = continuity.footwear_issues(job_name, final_prompt) + continuity.character_style_issues(
        job_name, final_prompt, character=is_character_job,
    )
    require(not issues, " | ".join(issues))

    prompt_file = episode / "prompts" / f"{job_name}.txt"
    job_file = episode / "prompts" / f"{job_name}.json"
    write_text(prompt_file, final_prompt + "\n")
    ref_paths = [str(p) for p, _ in refs]
    payload = {
        "status": "ready",
        "name": job_name,
        "kind": kind,
        "shot": shot_key,
        "side": side if kind in ("pilot", "frame") else None,
        "character": character if kind == "sheet" else None,
        "char_state": char_state if kind == "sheet" else None,
        "is_character_job": is_character_job,
        "char_style_anchor_included": char_anchor_included,
        "refs": ref_paths,
        "refs_sha256": {str(p): hash_file(p) for p, _ in refs},
        "prompt_file": str(prompt_file),
        "job_file": str(job_file),
        "target": str(resolved_target),
        "prompt": final_prompt,
        "prepared_at": now(),
    }
    if identity:
        payload["identity_reference"] = identity.evidence()
    write_json(job_file, payload)
    return payload
