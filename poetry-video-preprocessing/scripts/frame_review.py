"""Still-frame inspection sheets and content-bound visual review decisions."""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat
import continuity
from acting_plan import camera_design_issues
from camera_review import pending_view, require_view
from build_publish_covers import checked_cover_reviews, cover_decision, cover_review_rows
from character_style import character_anchor_for, is_female_character, pending_reading, require_endpoints
from wardrobe import require_observations, shot_readings
from episode_standards import fingerprint, hash_file as file_hash

from finale_card import cached_layer, plate_path
from finale_template import template_digest
from preprocess import read_json, require, scene_master_file, write_json
from scene_masters import job_path, require_scene_continuity_observation
from storyboard import OPENING_HOOK_PLACEHOLDERS, STORYBOARD_NAME, opening_hook_type, shot_acting_arc, shot_acting_span


def _band_mean_rgb(img: Image.Image, y0_frac: float, y1_frac: float) -> tuple[float, float, float]:
    w, h = img.size
    y0 = max(0, min(h - 1, int(round(h * y0_frac))))
    y1 = max(y0 + 1, min(h, int(round(h * y1_frac))))
    crop = img.crop((0, y0, w, y1))
    mean = ImageStat.Stat(crop).mean[:3]
    return (float(mean[0]), float(mean[1]), float(mean[2]))


def _rgb_dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def _scene_palette_metrics(master_path: Path, first_path: Path, last_path: Path, *, scene_state: str, episode: Path) -> dict:
    """Compare sky (top 35%) and terrain (bottom 45%) RGB harmony against the approved scene master."""
    sz = (160, 90)
    with Image.open(master_path) as im_m, Image.open(first_path) as im_f, Image.open(last_path) as im_l:
        m = im_m.convert("RGB").resize(sz, Image.Resampling.BILINEAR)
        f = im_f.convert("RGB").resize(sz, Image.Resampling.BILINEAR)
        l = im_l.convert("RGB").resize(sz, Image.Resampling.BILINEAR)
        m_sky, m_gnd = _band_mean_rgb(m, 0.0, 0.35), _band_mean_rgb(m, 0.55, 1.0)
        f_sky, f_gnd = _band_mean_rgb(f, 0.0, 0.35), _band_mean_rgb(f, 0.55, 1.0)
        l_sky, l_gnd = _band_mean_rgb(l, 0.0, 0.35), _band_mean_rgb(l, 0.55, 1.0)
    f_sky_d = _rgb_dist(f_sky, m_sky)
    l_sky_d = _rgb_dist(l_sky, m_sky)
    f_gnd_d = _rgb_dist(f_gnd, m_gnd)
    l_gnd_d = _rgb_dist(l_gnd, m_gnd)
    ep_sky_d = _rgb_dist(f_sky, l_sky)
    ep_gnd_d = _rgb_dist(f_gnd, l_gnd)
    same_state = not scene_state or scene_state == "default"
    drift_warn = bool(
        same_state and (max(f_sky_d, l_sky_d, f_gnd_d, l_gnd_d) >= 52.0 or max(ep_sky_d, ep_gnd_d) >= 45.0)
    )
    rel_master = (
        master_path.resolve().relative_to(episode.resolve()).as_posix()
        if master_path.resolve().is_relative_to(episode.resolve())
        else str(master_path)
    )
    out = {
        "master_file": rel_master,
        "scene_state": scene_state or "default",
        "first_sky_delta": round(f_sky_d, 1),
        "last_sky_delta": round(l_sky_d, 1),
        "first_ground_delta": round(f_gnd_d, 1),
        "last_ground_delta": round(l_gnd_d, 1),
        "endpoint_sky_delta": round(ep_sky_d, 1),
        "endpoint_ground_delta": round(ep_gnd_d, 1),
        "palette_drift_warning": drift_warn,
    }
    if drift_warn:
        out["note"] = (
            "Large sky or terrain palette shift relative to this scene's approved master without a scene_state "
            "change; inspect scene-consistency-*.jpg for terrain mutation, missing landmarks, or unintended lighting jump."
        )
    return out


def _endpoint_delta_regions(first_path, last_path, *, sample_size=(160, 90)):
    """Compute full-frame, central 60% acting zone, and outer border grayscale MAD (0-255)."""
    w, h = sample_size
    with Image.open(first_path) as a, Image.open(last_path) as b:
        ga = a.convert("L").resize(sample_size, Image.Resampling.BILINEAR)
        gb = b.convert("L").resize(sample_size, Image.Resampling.BILINEAR)
        diff = ImageChops.difference(ga, gb)
        full_mad = float(ImageStat.Stat(diff).mean[0])
        x0, x1 = int(round(w * 0.2)), int(round(w * 0.8))
        y0, y1 = int(round(h * 0.2)), int(round(h * 0.8))
        center_crop = diff.crop((x0, y0, x1, y1))
        center_mad = float(ImageStat.Stat(center_crop).mean[0])
        total_px = float(w * h)
        center_px = float((x1 - x0) * (y1 - y0))
        border_px = max(1.0, total_px - center_px)
        border_mad = max(0.0, (full_mad * total_px - center_mad * center_px) / border_px)
        return {"mad": full_mad, "center_mad": center_mad, "border_mad": border_mad}


def _endpoint_mad(first_path, last_path, *, sample_size=(160, 90)):
    """Lightweight grayscale MAD (0-255) between first and last endpoints to catch static pairs."""
    return _endpoint_delta_regions(first_path, last_path, sample_size=sample_size)["mad"]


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


OVERVIEW_MAX_IMAGES_PER_ROW = 2
OVERVIEW_MAX_HEIGHT = 64000


def make_overview(target, project, shots, orders, root, *, max_images_per_row=OVERVIEW_MAX_IMAGES_PER_ROW):
    """The standard creator preview: both editions in playback order, opening | closing frame per shot (<= 2 images/row)."""
    from storyboard import EDITION_NAMES

    require(
        isinstance(max_images_per_row, int) and 2 <= max_images_per_row <= OVERVIEW_MAX_IMAGES_PER_ROW,
        f"Overview layout allows at most {OVERVIEW_MAX_IMAGES_PER_ROW} images per row",
    )
    per_row = max(1, max_images_per_row // 2)
    thumb_w, thumb_h, label_h, pair_gap, gap, margin, heading = 640, 360, 38, 12, 20, 32, 64
    font = board_font(root)
    sections = [(label, orders[edition]) for edition, label in EDITION_NAMES.items()]
    rows_needed = [-(-len(order) // per_row) for _, order in sections]
    total_rows = sum(rows_needed)
    fixed_h = 2 * margin + heading + len(sections) * heading
    if total_rows > 0:
        max_thumb_h = (OVERVIEW_MAX_HEIGHT - fixed_h - total_rows * (label_h + gap)) // total_rows
        if max_thumb_h < thumb_h:
            thumb_h = max(90, max_thumb_h)
            thumb_w = max(160, (thumb_h * 16) // 9)
    cell_w = 2 * thumb_w + pair_gap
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
            draw.text((left, cell_top + 6), caption, font=font, fill="#f6f3ea")
            for offset, side in enumerate(("first", "last")):
                with Image.open(target.parent / "frames" / row["key"] / f"{side}.png") as im:
                    thumb = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                page.paste(thumb, (left + offset * (thumb_w + pair_gap), cell_top + label_h))
        top += count * (thumb_h + label_h + gap)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".overview-", dir=target.parent) as directory:
        temporary = Path(directory) / target.name
        page.save(temporary, quality=90)
        temporary.replace(target)
    return target.name


def _scene_dependencies(episode, shots, refs, scene_lock):
    """Scope known master files only; keep unclassified or dual-purpose assets global."""
    common, scene_refs = refs
    common = set(common)
    consumers = {key: {shot["scene"]} for key, shot in shots.items()}
    endpoints = defaultdict(set)
    masters = defaultdict(set)
    for sid, path in scene_refs.items():
        if (scene_lock or {}).get("scenes", {}).get(sid) == str(path.resolve()):
            masters[path.resolve()].add(sid)
        else:
            common.add(path)
    if not masters:
        return common, consumers, endpoints

    frames = {(episode / "frames" / key / f"{side}.png").resolve(): (key, side)
              for key in shots for side in ("first", "last")}
    for key, shot in shots.items():
        for token in shot.get("ref_shots", []):
            source, _, side = str(token).strip().partition("/")
            if source in shots and (side or "first") in ("first", "last"):
                endpoints[key].add((source, side or "first"))

    # A prepared job isn't proof of a render. Include possible consumers even for
    # earlier takes; never open arbitrary paths from a job record.
    for log in (episode / "prompts").glob("*.json"):
        try:
            job = read_json(log)
        except (OSError, ValueError):
            common.update(masters)
            break
        if not isinstance(job, dict) or ("refs" not in job and job.get("kind") not in ("frame", "pilot")):
            continue
        paths = job.get("refs")
        if not isinstance(paths, list) or not all(isinstance(x, str) for x in paths):
            common.update(masters)
            break
        key = job.get("shot")
        for raw in paths:
            path = job_path(episode, raw)
            if job.get("kind") in ("frame", "pilot") and isinstance(key, str) and key in shots:
                if path in frames:
                    endpoints[key].add(frames[path])
                consumers[key].update(masters.get(path, ()))
            elif job.get("kind") != "scene-master" and path in masters:
                common.add(path)
    return common, consumers, endpoints


def review_frames(command, episode, qa, root, shots, orders, size, bible, refs, *, storyboard_name=STORYBOARD_NAME,
                  character_lock, scene_lock=None):
    # Local scene decisions travel with their shot (and thus both adjoining cuts).
    refs, dependencies, endpoints = _scene_dependencies(episode, shots, refs, scene_lock)
    scene_signatures = (scene_lock or {}).get("signatures", {})
    shared = dict(bible)
    if scene_signatures:
        shared["scenes"] = {sid: sc for sid, sc in bible["scenes"].items() if sid not in scene_signatures}
        context = bible.get("scene_context")
        if context:
            other = {sid: setting for sid, setting in context["settings"].items() if sid not in scene_signatures}
            shared["scene_context"] = {**context, "settings": other}
    reference_signature = fingerprint(shared, sorted(file_hash(path) for path in refs))
    project = read_json(episode / "preprocess.json")
    spec_path = episode / project["keyframes_spec"]
    spec = read_json(spec_path)
    bible_path = continuity.resolve_path(spec_path.parent, spec.get("continuity_bible"))
    anchor = spec_path.parent / spec["style_anchor"]
    scene_continuity_required = project.get("scene_continuity_required") is True
    recipes = {}
    finale_plate_sources = {}
    finale_plate_hashes = {}
    lettering_pixels = set()
    usage = defaultdict(list)
    cards = {order[-1]["key"]: order[-1]["finale_card"] for order in orders.values()}
    opening_keys = {order[0]["key"] for order in orders.values() if order}
    for edition, order in orders.items():
        for row in order:
            usage[row["key"]].append((edition, row["beat"], row["script"]))
    camera_moves = {}
    played = {item["key"] for order in orders.values() for item in order[:-1]}
    for key, shot in shots.items():
        if key not in played or shot.get("reference_only"):
            continue
        issues = camera_design_issues(shot)
        if issues:
            raise ValueError(issues[0])
        if "camera_move" in shot:
            camera_moves[key] = shot["camera_move"].strip().lower()
    groups = {"pairs": []}
    frame_files, frame_hashes, shot_signatures = {}, {}, {}
    scene_master_map: dict[str, Path] = {}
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
        scoped = {sid: scene_signatures[sid] for sid in dependencies[key] if sid in scene_signatures}
        if scoped or endpoints.get(key):
            inputs = [(other, side, file_hash(episode / "frames" / other / f"{side}.png"))
                      for other, side in sorted(endpoints[key])]
            shot_signatures[key] = fingerprint(shot_signatures[key], scoped, inputs)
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
        ep_regions = _endpoint_delta_regions(files["first"], files["last"])
        ep_mad = ep_regions["mad"]
        center_mad = ep_regions["center_mad"]
        border_mad = ep_regions["border_mad"]
        is_opening = key in opening_keys
        hook_type = opening_hook_type(shot) if is_opening else None
        raw_hook = str((shot.get("storyboard") or {}).get("opening_hook") or shot.get("opening_hook") or "").strip() if is_opening else ""
        opening_review_required = is_opening and (project.get("opening_hook_required") is True or bool(hook_type) or bool(raw_hook))
        span = shot_acting_span(shot)
        is_hold = bool(
            (isinstance(hold_reason, str) and hold_reason.strip())
            or str(shot.get("endpoint_delta_type") or "").strip().lower() == "deliberate_hold"
            or span == "deliberate_hold"
            or key in cards
        )
        low_motion_warn = (not is_hold) and (ep_mad < 6.0)
        camera_only_fake_motion = bool(
            cast
            and (not is_hold)
            and (border_mad >= 10.0)
            and (center_mad < 5.0 or (center_mad / max(border_mad, 1.0) < 0.45 and center_mad < 9.0))
        )
        ep_delta = {
            "mad": round(ep_mad, 2),
            "center_mad": round(center_mad, 2),
            "border_mad": round(border_mad, 2),
            "low_motion_warning": low_motion_warn,
            "camera_only_fake_motion": camera_only_fake_motion,
        }
        notes_list = []
        if low_motion_warn and cast:
            notes_list.append(
                "Small endpoint difference (MAD < 6.0). Check the actor against the support or eyeline at phone "
                "width; restage an unreadable cue rather than adding a zoom or converting the shot to a hold."
            )
        elif low_motion_warn:
            notes_list.append(
                "Opening shot endpoint delta is very subtle (MAD < 6.0); widen the 0-2 s visual awe or "
                "suspense pose/gaze/framing delta on last.png so viewers do not swipe away."
                if is_opening
                else (
                    "First/last endpoint delta is very subtle (MAD < 6.0); widen pose, gaze or framing progression "
                    "on last.png (or declare deliberate_hold/hold_reason) so I2V does not collapse into a breathing still."
                )
            )
        if camera_only_fake_motion:
            notes_list.append(
                f"Outer border shifted strongly (border_mad={border_mad:.1f}) while the central character region "
                f"barely changed (center_mad={center_mad:.1f}); verify this is not camera-only zoom hiding a frozen pose."
            )
        if notes_list:
            ep_delta["note"] = " ".join(notes_list)
        opening_ctx = {}
        if is_opening:
            opening_ctx["is_opening"] = True
            if hook_type:
                opening_ctx["opening_hook_type"] = hook_type
            if raw_hook:
                opening_ctx["opening_hook"] = raw_hook
            if opening_review_required:
                opening_ctx["opening_hook_review_required"] = True
        acting_ctx = {}
        if span:
            acting_ctx["acting_span"] = span
        blocking_txt = str((shot.get("storyboard") or {}).get("blocking") or "").strip()
        if blocking_txt:
            acting_ctx["blocking"] = blocking_txt
        arc_txt = shot_acting_arc(shot)
        if arc_txt:
            acting_ctx["acting_arc"] = arc_txt
        scene_ctx = {}
        if key not in cards:
            sid = shot["scene"]
            mfile = scene_master_file(episode, spec_path, spec, bible, bible_path, sid)
            if mfile and mfile.is_file():
                scene_master_map[key] = mfile.resolve()
                scene_ctx["scene_consistency"] = _scene_palette_metrics(
                    mfile.resolve(), files["first"], files["last"],
                    scene_state=str(shot.get("scene_state") or "default"), episode=episode,
                )
            if scene_continuity_required or (mfile and mfile.is_file()):
                scene_ctx["scene_continuity_review_required"] = scene_continuity_required
            smap = continuity.spatial_map_text((bible.get("scenes") or {}).get(sid) or {})
            if smap:
                scene_ctx["spatial_map"] = smap
        groups["pairs"].append({
            "id": f"shot/{key}", "sig": fingerprint(shot_signatures[key], pixels),
            "left": (f"{key}  FIRST", files["first"]), "right": (f"{key}  LAST", files["last"]),
            "context": {"scene": shot["scene"], "action": shot.get("action"), "entry": shot.get("entry_state", {}),
                        "exit": shot.get("exit_state", {}), "script": usage[key],
                        "endpoint_delta": ep_delta,
                        **opening_ctx,
                        **acting_ctx,
                        **scene_ctx,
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
                            "same_scene": shots[a]["scene"] == shots[b]["scene"],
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
        scene_rows_by_id: dict[str, list[dict]] = defaultdict(list)
        for row in groups["pairs"]:
            key = row["id"].split("/", 1)[1]
            if key in scene_master_map:
                sid = row["context"]["scene"]
                scene_rows_by_id[sid].append({**row, "anchor": (f"场景母图 · {sid}", scene_master_map[key])})
        scene_board_rows = [
            r for sid in list((bible.get("scenes") or {}).keys()) + [s for s in scene_rows_by_id if s not in (bible.get("scenes") or {})]
            for r in scene_rows_by_id.get(sid, ())
        ]
        if scene_board_rows:
            pages["scene-consistency"] = make_boards("scene-consistency", scene_board_rows, qa, root, width=640)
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
                    if row["id"].split("/", 1)[1] in camera_moves:
                        decisions[-1]["camera_review"] = prior.get("camera_review") or pending_view()
                    if "scene_continuity_review_required" in row["context"]:
                        decisions[-1]["scene_continuity_observation"] = prior.get("scene_continuity_observation", "")
                    if row["context"].get("opening_hook_review_required"):
                        decisions[-1]["opening_hook_observation"] = prior.get("opening_hook_observation", "")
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
            key = row["id"].split("/", 1)[1]
            if key in camera_moves:
                require_view(camera_moves[key], decision.get("camera_review"), row["id"])
            if row["context"].get("scene_continuity_review_required"):
                require_scene_continuity_observation(
                    decision.get("scene_continuity_observation"),
                    row["id"],
                    other_notes=(observation or "", style or ""),
                )
            if row["context"].get("opening_hook_review_required"):
                hook_obs = decision.get("opening_hook_observation")
                copied = {
                    s.strip().casefold()
                    for s in (
                        *OPENING_HOOK_PLACEHOLDERS,
                        row["context"].get("opening_hook") or "",
                        observation or "",
                        style or "",
                    )
                    if isinstance(s, str) and s.strip()
                }
                require(
                    isinstance(hook_obs, str) and bool(hook_obs.strip()) and hook_obs.strip().casefold() not in copied,
                    f"{row['id']}: inspect the opening shot at phone-feed width and record distinct, concrete visual "
                    f"awe or suspense proof in opening_hook_observation",
                )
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
    if scene_lock and scene_lock.get("status") == "passed":
        receipt["visual"]["scene_masters"] = scene_lock
    if camera_moves:
        receipt["visual"]["camera_moves"] = camera_moves
    return receipt
