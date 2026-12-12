"""Bind cast sheets and one scene-lit pilot to the channel's approved 3D Guofeng animation benchmark."""
from pathlib import Path

from PIL import Image

import continuity
from channel_storage import resolve_channel_anchors
from character_reference import MIN_CHAR_ANCHOR_WIDTH, check_anchor_hygiene, read_identity_reference
from episode_standards import BRAND, fingerprint, hash_file
from preprocess import QA_DIR, now, read_json, require, write_json
from wardrobe import require_observations, shot_readings, validate_wardrobe, worn_readings


_CHAR_CFG = BRAND.get("character_consistency") or {}
MIN_HEAD_TO_BODY_RATIO = float(_CHAR_CFG.get("min_head_to_body_ratio", 4.8))
MAX_HEAD_TO_BODY_RATIO = float(_CHAR_CFG.get("max_head_to_body_ratio", 6.6))
_TARGET_RATIO = _CHAR_CFG.get("target_head_to_body_ratio", [5.5, 6.4])
TARGET_HEAD_TO_BODY_LABEL = f"{_TARGET_RATIO[0]:g}–{_TARGET_RATIO[1]:g}"
CLOSER_TO_PASS = "channel_animation_anchor"


def pending_reading(*, is_sheet=False, include_closer_to=False):
    row = {"result": "pending", "shape": "", "surface": ""}
    if include_closer_to:
        row["closer_to"] = ""
    if is_sheet:
        row["head_height_px"] = None
        row["body_height_px"] = None
        row["face_distinctiveness"] = ""
        row["wardrobe_fit"] = ""
    return row


def require_reading(reading, label, *, is_sheet=False, require_closer_to=False, pilot_wardrobe=False,
                    returning=False, legacy_sheet=False):
    require(isinstance(reading, dict) and reading.get("result") == "pass",
            f"{label} needs a character style review. Check large open rounded eyes and relaxed brows (reject shifty/narrow eyes), facial shapes, grouped hair and beard, skin lighting, and theatrical costume richness. Rework realistic CG features.")
    notes = []
    for field in ("shape", "surface"):
        value = reading.get(field)
        note = value.strip().casefold().strip("。.!！") if isinstance(value, str) else ""
        require(note not in {"", "ok", "pass", "同上", "通过", "符合", "国风动画", "符合要求", "一致"},
                f"{label}: record a visible character feature in {field}")
        notes.append(note)
    require(notes[0] != notes[1], f"{label}: compare the character's shape and surface separately")
    if require_closer_to:
        closer = reading.get("closer_to")
        require(closer == CLOSER_TO_PASS,
                f"Compare {label} with both references. Set closer_to to '{CLOSER_TO_PASS}' only when the animation reference is the closer match. Rework a CG match.")
    rubber_stamp = {"", "ok", "pass", "同上", "通过", "符合", "国风动画", "符合要求", "一致", "不撞脸", "无撞脸", "不同"}
    if is_sheet:
        head_px = reading.get("head_height_px")
        body_px = reading.get("body_height_px")
        require(type(head_px) is int and head_px > 0 and type(body_px) is int and body_px > 0,
                f"Measure the standing figure in {label}. Enter positive integers for head_height_px (chin to crown, excluding headwear) and body_height_px (crown to soles).")
        ratio = body_px / head_px
        require(ratio <= MAX_HEAD_TO_BODY_RATIO,
                f"{label} has a body-to-head ratio of {ratio:.2f}, above the maximum of {MAX_HEAD_TO_BODY_RATIO}. "
                f"Redraw the cast sheet with a target of {TARGET_HEAD_TO_BODY_LABEL} heads tall. A 7–8-head figure reads as realistic game CG.")
        require(ratio >= MIN_HEAD_TO_BODY_RATIO,
                f"{label} has a body-to-head ratio of {ratio:.2f}, below the minimum of {MIN_HEAD_TO_BODY_RATIO}. The figure reads as chibi. Redraw the cast sheet.")
        if legacy_sheet:
            return
        fd = reading.get("face_distinctiveness")
        fd_note = fd.strip().casefold().strip("。.!！") if isinstance(fd, str) else ""
        require(
            fd_note not in rubber_stamp,
            (f"{label}: in face_distinctiveness, identify the facial landmarks shared with the named earlier portrayal "
             "and any change for this episode, comparing other cast members separately.") if returning else
            f"{label}: compare the cast sheet against the channel style anchor and sibling cast in face_distinctiveness, recording concrete facial differences.",
        )
        require(fd_note not in notes, f"{label}: describe face_distinctiveness separately from shape and surface.")
        notes.append(fd_note)
    if is_sheet or pilot_wardrobe:
        wf = reading.get("wardrobe_fit")
        wf_note = wf.strip().casefold().strip("。.!！") if isinstance(wf, str) else ""
        require(
            wf_note not in rubber_stamp,
            f"{label}: record the visible wardrobe in wardrobe_fit. Check layered collars/linings, woven or embroidered trim, waist hardware/pendants, primary headwear/ornament and wearer-relative side, or footwear according to the framing; reject overly plain monochrome attire on non-labor roles.",
        )
        require(wf_note not in notes, f"{label}: describe wardrobe_fit separately from the facial and surface observations.")


def require_endpoints(readings, cast, shot):
    require(isinstance(readings, dict), f"{shot}: missing character_style readings for both endpoints")
    for side, other in (("first", "last"), ("last", "first")):
        by_character = readings.get(side)
        require(isinstance(by_character, dict), f"{shot}/{side}: missing character_style readings")
        for cid in cast:
            reading = by_character.get(cid)
            label = f"{shot}/{side}/{cid} character_style"
            if isinstance(reading, dict) and reading.get("result") == "out_of_frame":
                note = reading.get("observation")
                require(isinstance(note, str) and note.strip(), f"{label}: describe the visible entrance or exit")
                opposite = readings.get(other)
                require(isinstance(opposite, dict) and isinstance(opposite.get(cid), dict)
                        and opposite[cid].get("result") == "pass", f"{label}: review the visible endpoint")
            else:
                require_reading(reading, label)


def resolve_reject_board(spec_path, spec):
    explicit = continuity.resolve_path(spec_path.parent, spec.get("char_style_reject_board"))
    if explicit and explicit.is_file():
        return explicit
    return resolve_channel_anchors().get("review_reject_board")


def is_female_character(cid, bible):
    entry = (bible.get("characters") or {}).get(cid) or {}
    gender = str(entry.get("gender") or "").strip().casefold()
    return gender in {"female", "woman", "f", "女", "女性"}


def character_anchor_for(cid, spec_path, spec, bible, bible_path, default_anchor):
    """Pick per-character style anchor: explicit character style_anchor > char_style_anchor_female (for female roles) > default."""
    entry = (bible.get("characters") or {}).get(cid) or {}
    custom = continuity.bible_file(bible, bible_path, entry.get("style_anchor"))
    if custom and custom.is_file():
        return custom
    if is_female_character(cid, bible):
        female = continuity.resolve_path(spec_path.parent, spec.get("char_style_anchor_female"))
        if female and female.is_file():
            return female
        seeded = spec_path.parent / "refs" / "char_style_anchor_female.jpg"
        if seeded.is_file():
            return seeded
        shared = resolve_channel_anchors().get("char_style_anchor_female")
        if shared and shared.is_file():
            return shared
    return default_anchor


def character_style(episode, spec_path, root, *, prepare=False, confirm_pilot=False, confirm_note="", wardrobe_project=None):
    spec, bible, bible_path = continuity.load_checked_spec(spec_path, episode=episode)
    if wardrobe_project is not None and bible:
        validate_wardrobe(episode, wardrobe_project, bible, {s["key"]: s for s in spec["shots"]})
    candidates = [shot for shot in spec["shots"] if continuity.uses_continuity(shot, bible) and shot.get("use_char")]
    require(bible or not any(s.get("use_char") for s in spec["shots"]), "Character shots require a continuity bible")
    # A cover-only portrait may be the named scene-lit pilot in a landscape film.
    reviewed_shots = [s for s in candidates if not s.get("reference_only") or s["key"] == spec.get("character_style_sample")]
    cast = {(cid, continuity.char_state_id(shot, cid)) for shot in reviewed_shots
            for cid in continuity.shot_characters(shot, bible)}
    if not cast:
        require(not reviewed_shots, "Name the people depicted in the cast")
        return {"status": "not_required"}

    anchor = continuity.resolve_path(spec_path.parent, spec.get("char_style_anchor"))
    source = spec.get("char_style_source")
    require(anchor and anchor.is_file(), "Set char_style_anchor to the channel character reference approved by the creator.")
    require(isinstance(source, str) and source.strip() and "<" not in source
            and source.strip() not in {"待定", "待补", "已认可", "已批准"},
            "In char_style_source, identify the work, shot or approved sheet that supplied the character reference.")
    reject_board = resolve_reject_board(spec_path, spec)
    reject_hash = hash_file(reject_board) if reject_board else None
    scenic = spec_path.parent / spec["style_anchor"]
    scenic_hash, _ = check_anchor_hygiene(
        scenic, "style_anchor", require_min_width=False, reject_board_hash=reject_hash,
    )
    require(hash_file(anchor) != scenic_hash, "The character reference and the unoccupied scenery reference must be separate images.")
    anchor_hash, anchor_size = check_anchor_hygiene(
        anchor, "char_style_anchor", require_min_width=True, reject_board_hash=reject_hash,
    )
    sample = spec.get("character_style_sample")
    sample_shot = next((shot for shot in candidates if shot["key"] == sample), None)
    require(isinstance(sample, str) and sample_shot
            and Path(sample).name == sample and sample not in {".", ".."},
            "Set character_style_sample to an occupied pilot shot with a clearly visible face in the episode's lighting.")
    sample_path = episode / "frames" / sample / "first.png"
    require(sample_path.is_file(), f"Generate the character pilot before reviewing its style. Expected file: {sample_path}")
    box = spec.get("character_style_face_box")
    with Image.open(sample_path) as frame:
        require(isinstance(box, list) and len(box) == 4 and all(type(i) is int for i in box)
                and 0 <= box[0] < box[2] <= frame.width and 0 <= box[1] < box[3] <= frame.height,
                "Set character_style_face_box to [left, top, right, bottom] in original pixels around the face and hairline.")
        face = frame.crop(box).convert("RGB") if prepare else None

    fallback = continuity.resolve_path(spec_path.parent, spec.get("char_sheet"))
    inputs = {}
    row_anchors = {}
    anchor_hashes = {}
    identities = {}
    for cid, state in sorted(cast):
        sheet = continuity.character_sheet_for(cid, bible, bible_path, fallback, state)
        require(sheet and sheet.is_file(), f"{cid}/{state}: missing cast sheet for character-style review")
        row_key = f"sheet/{cid}/{state}"
        inputs[row_key] = sheet
        identity = read_identity_reference(cid, bible["characters"][cid], bible_path, reject_board_hash=reject_hash)
        if identity:
            identities[row_key] = identity
        row_anchor = character_anchor_for(cid, spec_path, spec, bible, bible_path, anchor)
        row_anchors[row_key] = row_anchor
        if row_anchor not in anchor_hashes:
            if row_anchor.resolve() == anchor.resolve():
                anchor_hashes[row_anchor] = anchor_hash
            else:
                h_val, _ = check_anchor_hygiene(
                    row_anchor, f"{cid} char_style_anchor", require_min_width=True, reject_board_hash=reject_hash,
                )
                require(h_val != scenic_hash, "The character reference and the unoccupied scenery reference must be separate images.")
                anchor_hashes[row_anchor] = h_val
    sample_cast = continuity.shot_characters(sample_shot, bible)
    sample_anchor = (
        character_anchor_for(sample_cast[0], spec_path, spec, bible, bible_path, anchor)
        if sample_cast and (len(sample_cast) == 1 or all(is_female_character(c, bible) for c in sample_cast))
        else anchor
    )
    inputs[f"sample/{sample}"] = sample_path
    row_anchors[f"sample/{sample}"] = sample_anchor
    if sample_anchor not in anchor_hashes:
        h_val, _ = check_anchor_hygiene(
            sample_anchor, "sample char_style_anchor", require_min_width=True, reject_board_hash=reject_hash,
        )
        anchor_hashes[sample_anchor] = h_val
    hashes = {key: hash_file(path) for key, path in inputs.items()}
    require(hashes[f"sample/{sample}"] not in {anchor_hash, scenic_hash, *anchor_hashes.values(),
            *(value for key, value in hashes.items() if key.startswith("sheet/"))},
            "Generate a pilot that shows the character's face under the episode lighting. A cast sheet or a landscape is insufficient.")
    # Changing a sheet or its benchmark also changes what the pilot was compared with.
    signatures = {key: fingerprint(source, anchor_hashes[row_anchors[key]], key, value) for key, value in hashes.items()}
    sample_scene = bible["scenes"][sample_shot["scene"]]
    signatures[f"sample/{sample}"] = fingerprint(
        source, anchor_hashes[sample_anchor], sample_shot, sample_scene, box, hashes,
    )
    for key, identity in identities.items():
        signatures[key] = fingerprint(signatures[key], identity.evidence())
    sample_keys = [f"sheet/{cid}/{continuity.char_state_id(sample_shot, cid)}" for cid in sample_cast]
    sample_sources = {key: identities[key].evidence() for key in sample_keys if key in identities}
    if sample_sources:
        signatures[f"sample/{sample}"] = fingerprint(signatures[f"sample/{sample}"], sample_sources)
    garment_reviews = {f"sample/{sample}": shot_readings(bible, sample)}
    for cid, state in sorted(cast):
        key = f"sheet/{cid}/{state}"
        cues = worn_readings(bible, cid, state)
        garment_reviews[key] = cues
        if cues:
            signatures[key] = fingerprint(signatures[key], continuity.costume_for_state(bible, cid, state), cues)
    wardrobe_signatures = {key: signatures[key] for key in sample_keys if garment_reviews[key]}
    if wardrobe_signatures:
        signatures[f"sample/{sample}"] = fingerprint(signatures[f"sample/{sample}"], wardrobe_signatures)
    pilot_sig = fingerprint(signatures)
    qa = episode / QA_DIR
    record = qa / "character_style.json"
    saved_doc = read_json(record) if record.is_file() else {}
    prior = saved_doc.get("rows", {})
    legacy_confirmed = (not sample_sources and saved_doc.get("creator_confirmed_signature") == pilot_sig
                        and not saved_doc.get("pilot_wardrobe_required")
                        and "wardrobe_fit" not in prior.get(f"sample/{sample}", {}))
    if prepare:
        from frame_review import make_boards

        qa.mkdir(parents=True, exist_ok=True)
        panels = []
        for key, path in inputs.items():
            ref_img = row_anchors[key]
            ref_label = "频道女性人物母版" if ref_img.resolve() != anchor.resolve() else "频道真动画母图"
            panel = {"left": (ref_label, ref_img), "right": (key, path)}
            if reject_board:
                panel["third"] = ("禁止的CG写实反例", reject_board)
            panels.append(panel)
        face_path = qa / "character-style-face.png"
        face.save(face_path)
        face_label = "频道女性人物母版" if sample_anchor.resolve() != anchor.resolve() else "频道真动画母图"
        face_panel = {"left": (face_label, sample_anchor), "right": ("试帧 · 脸部原图裁切", face_path)}
        if reject_board:
            face_panel["third"] = ("禁止的CG写实反例", reject_board)
        panels.append(face_panel)
        for key, identity in identities.items():
            for index, image in enumerate(identity.images, 1):
                panel = {"left": (f"前作同一人物 {index} · {identity.source_episode}", image),
                         "right": (key, inputs[key])}
                if sample_keys == [key]:
                    panel["third"] = ("本集试帧 · 脸部", face_path)
                panels.append(panel)
        pages = make_boards("character-style", panels, qa, root, width=640 if reject_board else 704)
        rows = {}
        for key, path in inputs.items():
            is_sheet = key.startswith("sheet/")
            saved = prior.get(key, {})
            reading = saved if saved.get("signature") == signatures[key] else pending_reading(
                is_sheet=is_sheet, include_closer_to=True,
            )
            if is_sheet:
                reading.setdefault("head_height_px", None)
                reading.setdefault("body_height_px", None)
                if not legacy_confirmed or "face_distinctiveness" in reading or "wardrobe_fit" in reading:
                    reading.setdefault("face_distinctiveness", "")
                    reading.setdefault("wardrobe_fit", "")
            reading.setdefault("closer_to", "")
            if not is_sheet and not legacy_confirmed:
                reading.setdefault("wardrobe_fit", "")
            if garment_reviews[key]:
                reading.setdefault("wardrobe_observations", {cue["quote"]: "" for cue in garment_reviews[key]})
            rows[key] = {**reading, "image": str(path), "signature": signatures[key]}
        confirmed_sig = saved_doc.get("creator_confirmed_signature")
        confirmed_valid = confirmed_sig == pilot_sig
        write_json(record, {
            "anchor": str(anchor),
            "anchor_size": list(anchor_size),
            "anchor_sha256": anchor_hash,
            "source": source,
            "reject_board": str(reject_board) if reject_board else None,
            "face_box": box,
            "pilot_signature": pilot_sig,
            "pilot_wardrobe_required": not legacy_confirmed,
            "identity_references": {key: ref.evidence() for key, ref in identities.items()},
            "creator_confirmed_signature": confirmed_sig if confirmed_valid else None,
            "creator_confirmed_at": saved_doc.get("creator_confirmed_at") if confirmed_valid else None,
            "creator_note": saved_doc.get("creator_note", "") if confirmed_valid else "",
            "boards": pages,
            "rows": rows,
        })
        return {
            "status": "awaiting_visual_review",
            "record": str(record),
            "boards": pages,
            "face_crop": str(face_path),
            "reject_board": str(reject_board) if reject_board else None,
        }

    require(record.is_file(), "Run character-style, inspect the cast sheets and the scene-lit pilot, then run character-style --check.")
    ratios = {}
    for key, signature in signatures.items():
        row = prior.get(key, {})
        require(row.get("signature") == signature, f"The image or reference for {key} changed. Run character-style again and review the new images.")
        is_sheet = key.startswith("sheet/")
        legacy_sheet = legacy_confirmed and is_sheet and "face_distinctiveness" not in row and "wardrobe_fit" not in row
        require_reading(row, key, is_sheet=is_sheet, require_closer_to=True,
                        pilot_wardrobe=not is_sheet and not legacy_confirmed, returning=key in identities,
                        legacy_sheet=legacy_sheet)
        require_observations(row, garment_reviews[key], key)
        if is_sheet:
            ratios[key] = round(row["body_height_px"] / row["head_height_px"], 2)

    if confirm_pilot:
        updated = {
            **saved_doc,
            "pilot_signature": pilot_sig,
            "creator_confirmed_signature": pilot_sig,
            "creator_confirmed_at": now(),
            "creator_note": (confirm_note or "").strip(),
        }
        write_json(record, updated)
        return {
            "status": "passed",
            "creator_confirmed": True,
            "sample": sample,
            "head_to_body_ratios": ratios,
            "signature": pilot_sig,
        }

    if saved_doc.get("creator_confirmed_signature") != pilot_sig:
        return {
            "status": "awaiting_creator_confirmation",
            "creator_confirmed": False,
            "sample": sample,
            "head_to_body_ratios": ratios,
            "signature": pilot_sig,
            "boards": saved_doc.get("boards", []),
            "face_crop": str(qa / "character-style-face.png"),
            "detail": "The visual and proportion checks passed. Show the creator the comparison board and native-resolution face crop. After explicit approval, run character-style <episode> --confirm-pilot to unlock batch character frames.",
        }

    return {
        "status": "passed",
        "creator_confirmed": True,
        "sample": sample,
        "head_to_body_ratios": ratios,
        "signature": pilot_sig,
    }
