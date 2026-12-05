"""Still-frame inspection sheets and content-bound visual review decisions."""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat
import continuity
from build_publish_covers import checked_cover_reviews, cover_decision, cover_review_rows
from character_style import character_anchor_for, is_female_character, pending_reading, require_endpoints
from wardrobe import require_observations, shot_readings
from episode_standards import fingerprint, hash_file as file_hash

from finale_card import cached_layer, plate_path
from finale_template import template_digest
from preprocess import read_json, require, write_json
from storyboard import STORYBOARD_NAME


def _endpoint_mad(first_path, last_path, *, sample_size=(160, 90)):
    """Lightweight grayscale MAD (0-255) between first and last endpoints to catch static pairs."""
    with Image.open(first_path) as a, Image.open(last_path) as b:
        ga = a.convert("L").resize(sample_size, Image.Resampling.BILINEAR)
        gb = b.convert("L").resize(sample_size, Image.Resampling.BILINEAR)
        diff = ImageChops.difference(ga, gb)
        return float(ImageStat.Stat(diff).mean[0])


def check_image(path, size):
    with Image.open(path) as img:
        require(img.format == "PNG" and img.size == size, f"Expected {size[0]}x{size[1]} PNG: {path}")
        require(getattr(img, "n_frames", 1) == 1, f"Expected a single still: {path}")
        img.load()
        if "A" in img.getbands() or "transparency" in img.info:
            require(img.convert("RGBA").getchannel("A").getextrema() == (255, 255),
                    f"Visible transparency in a full-bleed frame: {path}")
        return hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()


def board_font(root):
    path = root.parent / "shared" / "assets" / "fonts" / "LXGWWenKai-Regular.ttf"
    if path.is_file():
        return ImageFont.truetype(str(path), 19)
    try:
        return ImageFont.truetype("msyh.ttc", 18)
    except OSError:
        return ImageFont.load_default()


def make_boards(group, rows, qa, root, anchor=None, *, width=448, anchor_label="Channel style reference"):
    height, heading, rows_per_page = width * 9 // 16, 32, 4
    pages = []
    font = board_font(root)
    has_row_anchor = any("anchor" in row for row in rows)
    has_third = any("third" in row for row in rows)
    columns = 3 if (anchor or has_row_anchor or has_third) else 2
    for start in range(0, len(rows), rows_per_page):
        batch = rows[start:start + rows_per_page]
        page = Image.new("RGB", (columns * width, (height + heading) * len(batch)), "#20252a")
        draw = ImageDraw.Draw(page)
        for pos, row in enumerate(batch):
            top = pos * (height + heading)
            images = [row["left"], row["right"]]
            if "anchor" in row:
                images.insert(0, row["anchor"])
            elif anchor:
                images.insert(0, (anchor_label, anchor))
            elif "third" in row:
                images.append(row["third"])
            for side, (label, path) in enumerate(images):
                left = side * width
                draw.text((left + 8, top + 4), label, font=font, fill="#f6f3ea")
                with Image.open(path) as im:
                    tile = ImageOps.contain(im.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
                    page.paste(tile, (left + (width - tile.width) // 2, top + heading + (height - tile.height) // 2))
        name = f"{group}-{start // rows_per_page + 1:02d}.jpg"
        page.save(qa / name, quality=90)
        pages.append(name)
    return pages


def make_overview(target, project, shots, orders, root):
    """The standard creator preview: both editions in playback order, opening | closing frame per shot."""
    from storyboard import EDITION_NAMES

    thumb_w, thumb_h, label_h, gap, per_row, margin, heading = 320, 180, 34, 16, 3, 32, 64
    cell_w = 2 * thumb_w + 4
    font = board_font(root)
    sections = [(label, orders[edition]) for edition, label in EDITION_NAMES.items()]
    rows_needed = [-(-len(order) // per_row) for _, order in sections]
    width = 2 * margin + per_row * cell_w + (per_row - 1) * gap
    height = margin + heading + sum(heading + n * (thumb_h + label_h + gap) for n in rows_needed) + margin
    page = Image.new("RGB", (width, height), "#1d2226")
    draw = ImageDraw.Draw(page)
    draw.text((margin, margin), f"《{project['title']}》 {project['author']}  分镜总览", font=font, fill="#f6f3ea")
    top = margin + heading
    for (label, order), count in zip(sections, rows_needed):
        draw.text((margin, top + 18), f"{label}  ·  {len(order)} 镜", font=font, fill="#e9d8a6")
        top += heading
        for index, row in enumerate(order):
            column, line = index % per_row, index // per_row
            left = margin + column * (cell_w + gap)
            cell_top = top + line * (thumb_h + label_h + gap)
            title = shots[row["key"]].get("storyboard", {}).get("title") or ""
            caption = f"{index + 1:02d}  {row['key']}" + (f"  {title}" if title else "")
            draw.text((left, cell_top + 4), caption, font=font, fill="#f6f3ea")
            for offset, side in enumerate(("first", "last")):
                with Image.open(target.parent / "frames" / row["key"] / f"{side}.png") as im:
                    thumb = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                page.paste(thumb, (left + offset * (thumb_w + 4), cell_top + label_h))
        top += count * (thumb_h + label_h + gap)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".overview-", dir=target.parent) as directory:
        temporary = Path(directory) / target.name
        page.save(temporary, quality=90)
        temporary.replace(target)
    return target.name


def review_frames(command, episode, qa, root, shots, orders, size, bible, refs, *, storyboard_name=STORYBOARD_NAME,
                  character_lock):
    reference_signature = fingerprint(bible, sorted(file_hash(path) for path in refs))
    project = read_json(episode / "preprocess.json")
    spec_path = episode / project["keyframes_spec"]
    spec = read_json(spec_path)
    anchor = spec_path.parent / spec["style_anchor"]
    recipes = {}
    finale_plate_sources = {}
    finale_plate_hashes = {}
    lettering_pixels = set()
    usage = defaultdict(list)
    cards = {order[-1]["key"]: order[-1]["finale_card"] for order in orders.values()}
    for edition, order in orders.items():
        for row in order:
            usage[row["key"]].append((edition, row["beat"], row["script"]))
    groups = {"pairs": []}
    frame_files, frame_hashes, shot_signatures = {}, {}, {}
    for key, shot in shots.items():
        files, pixels = {}, {}
        for side in ("first", "last"):
            path = episode / "frames" / key / f"{side}.png"
            pixels[side] = check_image(path, size)
            files[side] = path
            frame_hashes[path.relative_to(episode).as_posix()] = file_hash(path)
        hold_reason = shot.get("hold_reason")
        require(pixels["first"] != pixels["last"] or (isinstance(hold_reason, str) and hold_reason.strip()),
                f"{key}: identical endpoint pixels; provide the intended motion or document a deliberate hold")
        frame_files[key] = files
        shot_signatures[key] = fingerprint(shot, usage[key], reference_signature)
        cast = continuity.shot_characters(shot, bible)
        if cast:
            shot_signatures[key] = fingerprint(shot_signatures[key], character_lock["signature"])
        card_context = {}
        if key in cards:
            recipe = template_digest(cards[key], size, root.parent / "shared/assets/fonts")
            recipes[key] = recipe
            layer = cached_layer(episode, key, size, recipe)
            if layer is not None:
                lettering_pixels.add(hashlib.sha256(layer.tobytes()).digest())
            plate_hashes = {}
            finale_plate_sources[key] = {}
            finale_plate_hashes[key] = {}
            off_style = []
            episode_resolved = episode.resolve()
            for side in files:
                plate = plate_path(episode, shot, side)
                require(plate.is_file(), f"{key}/{side}: missing clean closing-card plate: {plate}")
                resolved_plate = plate.resolve()
                require(resolved_plate.is_relative_to(episode_resolved),
                        f"{key}/{side}: keep clean closing-card plates inside the local episode workspace: {plate}")
                finale_plate_sources[key][side] = resolved_plate.relative_to(episode_resolved).as_posix()
                finale_plate_hashes[key][side] = file_hash(resolved_plate)
                with Image.open(plate) as im:
                    require(im.size == size, f"{key}/{side}: clean plate and finale frame need the same dimensions")
                    plate_hashes[side] = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
                    if layer is not None:
                        expected = Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")
                        if hashlib.sha256(expected.tobytes()).hexdigest() != pixels[side]:
                            off_style.append(side)
            blank = [side for side in files if plate_hashes[side] == pixels[side]]
            if command == "verify":
                require(not blank, f"{key}: closing frame matches the clean plate; full poem missing from {', '.join(blank)}")
                require(layer is not None and not off_style,
                        f"{key}: channel finale style mismatch ({', '.join(off_style) or 'template or layer changed'}). "
                        "Run compose-finale, review both endpoints, then verify.")
            shot_signatures[key] = fingerprint(shot_signatures[key], cards[key], plate_hashes, recipe)
            card_context = {"finale_card": cards[key], "matches_clean_plate": blank,
                            "off_template": off_style if layer is not None else list(files)}
            if project.get("finale_reference") is not None:
                card_context["finale_reference"] = project["finale_reference"]
                shot_signatures[key] = fingerprint(shot_signatures[key], project["finale_reference"])
        elif shot.get("storyboard", {}).get("text_cue"):
            notes = shot["storyboard"]
            card_context = {"text_cue": notes["text_cue"], "visual_evidence": notes["visual_evidence"]}
        if cues := shot_readings(bible, key):
            card_context["wardrobe_readings"] = [{"quote": cue["quote"], "character": cue["character"],
                                                  "expected": cue["shots"][key]} for cue in cues]
        ep_mad = _endpoint_mad(files["first"], files["last"])
        is_hold = bool(
            (isinstance(hold_reason, str) and hold_reason.strip())
            or str(shot.get("endpoint_delta_type") or "").strip().lower() == "deliberate_hold"
            or key in cards
        )
        low_motion_warn = (not is_hold) and (ep_mad < 6.0)
        ep_delta = {"mad": round(ep_mad, 2), "low_motion_warning": low_motion_warn}
        if low_motion_warn:
            ep_delta["note"] = (
                "First/last endpoint delta is very subtle (MAD < 6.0); widen pose, gaze or framing progression "
                "on last.png (or declare deliberate_hold/hold_reason) so I2V does not collapse into a breathing still."
            )
        groups["pairs"].append({
            "id": f"shot/{key}", "sig": fingerprint(shot_signatures[key], pixels),
            "left": (f"{key}  FIRST", files["first"]), "right": (f"{key}  LAST", files["last"]),
            "context": {"scene": shot["scene"], "action": shot.get("action"), "entry": shot.get("entry_state", {}),
                        "exit": shot.get("exit_state", {}), "script": usage[key],
                        "endpoint_delta": ep_delta,
                        **({"camera_move": shot["camera_move"]} if shot.get("camera_move") else {}),
                        **({"endpoint_delta_type": shot["endpoint_delta_type"]} if shot.get("endpoint_delta_type") else {}),
                        **({"characters": cast} if cast else {}), **card_context},
        })
    if command == "verify":
        require(len(lettering_pixels) == 1, "Both editions must share the same rendered finale lettering")
    for edition, order in orders.items():
        rows = []
        for outgoing, incoming in zip(order, order[1:]):
            a, b = outgoing["key"], incoming["key"]
            left, right = frame_files[a]["last"], frame_files[b]["first"]
            hashes = [frame_hashes[p.relative_to(episode).as_posix()] for p in (left, right)]
            signature_inputs = [shot_signatures[a], shot_signatures[b], hashes]
            reason = incoming.get("cut_reason")
            if reason:
                signature_inputs.append(reason)
            rows.append({
                "id": f"{edition}/{a}/{b}", "sig": fingerprint(*signature_inputs),
                "left": (f"{a}  LAST", left), "right": (f"{b}  FIRST", right),
                "context": {"from_scene": shots[a]["scene"], "to_scene": shots[b]["scene"],
                            "transition": shots[b].get("continuity_break"), "cut_reason": reason, "from_script": outgoing["script"],
                            "to_script": incoming["script"],
                            **({"to_finale_card": cards[b]} if b in cards else {})},
            })
        groups[f"cuts-{edition}"] = rows

    groups["covers"] = cover_review_rows(episode)
    decisions_path = qa / "review.json"
    old_rows = read_json(decisions_path)["rows"] if decisions_path.is_file() else []
    old = {row["id"]: row for row in old_rows}
    require(len(old) == len(old_rows), "Duplicate row ID in the review record")
    expected = [row for group in groups.values() for row in group]
    expected_ids = {row["id"] for row in expected}
    if command == "review":
        decisions, pages = [], {}
        occupied = [row for row in groups["pairs"] if row["context"].get("characters")]
        if occupied:
            default_char_anchor = spec_path.parent / spec["char_style_anchor"]
            bible_path = continuity.resolve_path(spec_path.parent, spec.get("continuity_bible"))
            occupied_rows = []
            for row in occupied:
                cast = row["context"]["characters"]
                row_anchor = (
                    character_anchor_for(cast[0], spec_path, spec, bible, bible_path, default_char_anchor)
                    if len(cast) == 1 or all(is_female_character(c, bible) for c in cast)
                    else default_char_anchor
                )
                ref_label = "频道女性人物母版" if row_anchor.resolve() != default_char_anchor.resolve() else "频道人物母图"
                occupied_rows.append({**row, "anchor": (ref_label, row_anchor)})
            pages["character-frames"] = make_boards("character-frames", occupied_rows, qa, root, width=640)
        for group, rows in groups.items():
            pages[group] = make_boards(group, rows, qa, root, anchor if group == "pairs" else None)
            for row in rows:
                if group == "covers":
                    decisions.append(cover_decision(row, old))
                    continue
                prior = old.get(row["id"], {})
                if prior.get("signature") != row["sig"]:
                    prior = {}
                decisions.append({"id": row["id"], "signature": row["sig"], "context": row["context"],
                                  "result": prior.get("result", "pending"), "observation": prior.get("observation", "")})
                if group == "pairs":
                    decisions[-1]["style_observation"] = prior.get("style_observation", "")
                    if cues := row["context"].get("wardrobe_readings"):
                        decisions[-1]["wardrobe_observations"] = prior.get("wardrobe_observations") or {c["quote"]: "" for c in cues}
                if cast := row["context"].get("characters"):
                    decisions[-1]["character_style"] = prior.get("character_style") or {
                        side: {cid: pending_reading() for cid in cast} for side in ("first", "last")}
                if "finale_card" in row["context"]:
                    decisions[-1]["full_text_readable"] = prior.get("full_text_readable", {"first": "pending", "last": "pending"})
                elif group == "pairs":
                    decisions[-1]["text_image_observation"] = prior.get("text_image_observation", "")
        write_json(decisions_path, {"boards": pages, "rows": decisions})
        return {"status": "awaiting_visual_review", "record": str(decisions_path), "boards": pages}

    require(set(old) == expected_ids, "Missing or outdated review rows. Run review before verify.")
    failed = []
    covers = checked_cover_reviews(groups["covers"], old)
    for row in expected:
        if row["id"].startswith("cover/"):
            continue
        decision = old[row["id"]]
        observation = decision.get("observation")
        if cast := row["context"].get("characters"):
            require_endpoints(decision.get("character_style"), cast, row["id"])
        if row["id"].startswith("shot/"):
            require_observations(decision, row["context"].get("wardrobe_readings", []), row["id"])
            style = decision.get("style_observation")
            require(isinstance(style, str) and style.strip(),
                    f"{row['id']}: compare both frames with the channel reference and record a visible match in style_observation")
        if "finale_card" in row["context"]:
            require(decision.get("full_text_readable") == {"first": "pass", "last": "pass"},
                    f"{row['id']}: read the complete closing card in both PNGs and record full_text_readable for first and last")
        elif row["id"].startswith("shot/"):
            evidence = decision.get("text_image_observation")
            require(isinstance(evidence, str) and evidence.strip(),
                    f"{row['id']}: record how the actual frame pair conveys its script in text_image_observation")
        if (decision.get("signature") != row["sig"] or decision.get("result") != "pass"
                or not isinstance(observation, str) or not observation.strip()):
            failed.append(row["id"])
    require(not failed, "Pending, rejected or changed rows: " + ", ".join(failed))
    receipt = {"status": "verified", "verified_at": datetime.now(timezone.utc).isoformat(),
               "author": project["author"], "title": project["title"], "keyframes_spec": project["keyframes_spec"],
               "edit_lists": {e: project["editions"][e]["manifest"] for e in orders}, "storyboard": storyboard_name,
               "visual_record": "qa/preprocess/review.json",
               "finale_plate_sources": finale_plate_sources,
               "technical": {"unique_shots": len(shots), "image_count": len(frame_hashes), "size": list(size)},
               "visual": {"covers": covers, "pair_reviews": len(shots), "cut_reviews": {e: len(o) - 1 for e, o in orders.items()},
                          "finale_template_sha256": recipes, "finale_cards": cards,
                          "finale_plates": finale_plate_hashes,
                          "finale_text": {key: {side: frame_hashes[f"frames/{key}/{side}.png"] for side in ("first", "last")}
                                          for key in cards}},
               "orders": {e: [r["key"] for r in order] for e, order in orders.items()}, "sha256": frame_hashes}
    if character_lock["status"] == "passed":
        receipt["visual"]["character_style"] = character_lock
    return receipt
