"""Prepare local storyboards, frames and publishing covers, then review, verify and deliver them.

Every command except ``deliver`` writes only to the local episode workspace. The configured
preprocessing folder is read-only until a creator-confirmed ``deliver`` promotes one complete,
verified standard package into it with a single rename.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
from appreciation import (appreciation_timing, beat_number, check_appreciation, check_opening,
                          edition_segments, script_by_beat)
from channel_storage import (PREPROCESS_DIR, PREPROCESS_WORK_DIR, exclusive_file_lock, resolve_channel_anchors,
                             resolve_storage, user_environment_value)
from episode_standards import EDIT_FILES, EDITIONS, MASTER_SIZE, OVERVIEW_NAME, TRANSFER_PREFIX, plan_card, verse_characters
from poem_index import episode_slug, match_poem, parse_slug_author_title


QA_DIR = Path("qa") / "preprocess"
DEDUP_RECEIPT = QA_DIR / "dedup.json"
REVIEW_RECORD = QA_DIR / "review.json"
LOCAL_RECEIPT = QA_DIR / "handoff.json"
DELIVERY_RECORD = QA_DIR / "delivery.json"
# Standard names for the inputs of a new episode. Older projects may keep other names in preprocess.json.
STANDARD_INPUTS = {
    "keyframes_spec": "keyframes_spec.json",
    "editions": {edition: {"manifest": EDIT_FILES[edition], "voice_plan": f"script/{edition}.json"}
                 for edition in EDITIONS},
}
STANDARD_DIRS = ("script", "cuts", "refs/plates", "prompts", "originals", "frames", "covers", "qa/preprocess")
OK_STATUSES = ("clear", "cover_revision", "initialized", "planned", "preview_ready", "ready", "not_required", "passed", "composed", "confirmed",
               "awaiting_visual_review", "verified", "verified_local", "delivered", "already_delivered", "clean")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(content)
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


# --- Locations --------------------------------------------------------------------------------

def check_folder_name(name):
    require(name not in ("", ".", "..") and not any(c in name for c in '\\/:*?"<>|')
            and not name.endswith((" ", ".")) and not name.startswith("."),
            f"Invalid episode folder name: {name!r}")
    return name


def preprocess_root(*, required=True):
    """The shared preprocessing folder, or None when it is not configured."""
    root = resolve_storage()["preprocess_dir"]
    if root is None:
        require(not required, f"Set {PREPROCESS_DIR} or POETRY_VIDEO_DELIVERY_ROOT for the preprocessing folder")
        return None
    require(root.is_absolute(), f"{PREPROCESS_DIR} must be an absolute directory: {root}")
    if required:
        require(root.is_dir(), f"{PREPROCESS_DIR} is not an accessible directory: {root}")
        return root.resolve(strict=True)
    return root.resolve()


def work_root():
    configured = user_environment_value(PREPROCESS_WORK_DIR)
    if configured:
        root = Path(configured)
        require(root.is_absolute(), f"{PREPROCESS_WORK_DIR} must be an absolute local directory: {root}")
        return root.resolve()
    return (Path.cwd() / "work" / "poetry-previews").resolve()


def in_preprocess_root(path):
    root = preprocess_root(required=False)
    return bool(root and path.resolve().is_relative_to(root))


def episode_directory(requested, *, delivered=False):
    """A bare name opens ``<work root>/<name>``, or the delivered package with ``delivered``; a path opens itself."""
    if requested.is_absolute() or len(requested.parts) != 1:
        require(not delivered, "Give --delivered the episode folder name, not a path")
        return requested.resolve()
    name = check_folder_name(requested.name)
    if delivered:
        return preprocess_root() / name
    return work_root() / name


def production_root(override):
    here = Path(__file__).resolve().parents[1]
    candidates = [Path(override)] if override else [here.parent, here.parent / "poetry-video-production"]
    for path in candidates:
        if (path / "scripts" / "deliver_episode.py").is_file() and (path / "scripts" / "continuity.py").is_file():
            return path.resolve()
    raise ValueError("Set --production to the poetry-video-production directory.")


def production_query(root, *arguments):
    command = [sys.executable, "-B", "-X", "utf8", str(root / "scripts" / "deliver_episode.py"), *arguments]
    proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode not in (0, 1) or not proc.stdout.strip():
        raise ValueError(proc.stderr.strip() or f"Production query failed ({proc.returncode})")
    result = json.loads(proc.stdout)
    require(proc.returncode == 0 or result.get("duplicate") is True, "Production query did not complete")
    return result


# --- Duplicate check --------------------------------------------------------------------------

def episode_identity(folder, *, fallback_slug=False):
    """Author and title of an earlier preprocessing episode, or None. Reads only."""
    qa = folder / QA_DIR
    for name, accepted in (("handoff.json", lambda r: r.get("status") in ("verified", "verified_local")),
                           ("dedup.json", lambda r: r.get("status") == "clear")):
        path = qa / name
        if path.is_file():
            try:
                record = read_json(path)
            except (OSError, ValueError):
                continue
            if accepted(record) and record.get("author") and record.get("title"):
                return record["author"], record["title"]
    if fallback_slug:
        config_path = folder / "preprocess.json"
        if config_path.is_file():
            try:
                record = read_json(config_path)
            except (OSError, ValueError):
                record = {}
            if record.get("author") and record.get("title"):
                return record["author"], record["title"]
        author, title = parse_slug_author_title(folder.name)
        if author and title:
            return author, title
    return None


def preprocessing_matches(author, title, locations, *, exclude=()):
    """Same-poem episodes among local workspaces and the shared preprocessing folder."""
    found = []
    excluded = {Path(p).resolve() for p in exclude}
    for label, location in locations:
        for folder in sorted(location.iterdir()):
            if not folder.is_dir() or folder.name.startswith(".") or folder.resolve() in excluded:
                continue
            identity = episode_identity(folder, fallback_slug=(label in ("preprocessing", "preprocessing_archive")))
            level = identity and match_poem(author, title, *identity)
            if level:
                found.append({"source": label, "project": folder.name, "path": str(folder), "author": identity[0],
                              "poem_title": identity[1], "match_type": level})
    return found


def deduplicate(args, episode, root):
    author, title = args.author.strip(), args.title.strip()
    require(author and title, "Author and full poem title are required")
    slug = episode_slug(author, title)
    receipt = {"status": "checking", "author": author, "title": title, "standard_name": slug,
               "checked_at": now()}
    path = episode / DEDUP_RECEIPT
    write_json(path, receipt)
    try:
        sources = production_query(root, "status")
        fields = ("review_dir_accessible", "publish_dir_accessible", "archive_dir_accessible", "published_index_exists")
        receipt["sources"] = {key: bool(sources.get(key)) for key in fields}
        missing = [key for key in fields if not receipt["sources"][key]]
        require(not missing, f"Unavailable production sources: {', '.join(missing)}")
        result = production_query(root, "check-duplicate", "--author", author, "--poem-title", title)
        require(result.get("status") in ("clear", "duplicate") and result.get("published_index_exists"),
                "Production index could not be confirmed")
        raw_matches, warnings = list(result["matches"]), list(result["warnings"])
        matches = []
        review_revision = None
        for row in raw_matches:
            if args.revise and row.get("source") == "review_dir" and row.get("slug") == slug:
                # Revising an unapproved review-stage episode in tandem with its preprocessing package.
                review_revision = row
            else:
                matches.append(row)
        locations = [("local", episode.parent)]
        shared = preprocess_root(required=False)
        if shared and shared != episode.parent.resolve():
            require(shared.is_dir(), f"Unavailable shared duplicate-check source: {shared}")
            locations.append(("preprocessing", shared))
        pre_archive = resolve_storage().get("preprocess_archive_dir")
        if pre_archive and pre_archive.is_dir() and pre_archive.resolve() not in {p.resolve() for _, p in locations}:
            locations.append(("preprocessing_archive", pre_archive.resolve()))
        revision_of = None
        for entry in preprocessing_matches(author, title, locations, exclude=[episode]):
            if entry["match_type"] == "same_cipai_warning":
                warnings.append(entry)
            elif args.revise and entry["source"] == "preprocessing" and entry["project"] == slug:
                # Revising the delivered package of this very poem, which a confirmed --replace updates in place.
                revision_of = entry
            else:
                matches.append(entry)
        receipt.update(published_index=result["published_index_path"],
                       preprocessing_sources=[str(location) for _, location in locations],
                       matches=matches, warnings=warnings)
        if revision_of:
            receipt["revision_of"] = revision_of
        elif review_revision:
            receipt["revision_of"] = review_revision
        if review_revision:
            receipt["review_revision"] = review_revision
        if args.revise_covers:
            channels = {"preprocessing", "preprocessing_archive", "published_index", "archive_dir", "publish_dir", "review_dir"}
            existing = next((row for row in matches if row["match_type"] == "exact"
                             and row.get("author") and row["source"] in channels), None)
            if existing:
                receipt.update(status="cover_revision", revision_of=existing)
            else:
                receipt.update(status="no_matching_episode",
                               reason="A cover revision needs an exact existing episode. Use ordinary dedup for a new poem.")
        elif matches:
            receipt["status"] = "duplicate"
        elif warnings and not (args.distinction or "").strip():
            receipt["status"] = "needs_comparison"
        else:
            receipt["status"] = "clear"
            if warnings:
                receipt["distinction"] = args.distinction.strip()
    except (OSError, KeyError, ValueError) as exc:
        receipt.update(status="unverified", reason=str(exc))
    write_json(path, receipt)
    return receipt


def require_clear_dedup(episode, config=None, *, allow_cover_revision=False):
    receipt = read_json(episode / DEDUP_RECEIPT) if (episode / DEDUP_RECEIPT).is_file() else {}
    cover_revision = allow_cover_revision and receipt.get("status") == "cover_revision" and receipt.get("revision_of")
    require(receipt.get("status") == "clear" or cover_revision, "Run dedup with a clear result for this episode first")
    if config is not None:
        require((receipt.get("author"), receipt.get("title")) == (config["author"], config["title"]),
                "Run dedup for this exact episode before planning or generating frames")
    return receipt


def initialize(episode):
    receipt = require_clear_dedup(episode, allow_cover_revision=True)
    for folder in STANDARD_DIRS:
        (episode / folder).mkdir(parents=True, exist_ok=True)
    config_path = episode / "preprocess.json"
    created = not config_path.exists()
    if created:
        write_json(config_path, {"author": receipt["author"], "title": receipt["title"], "size": list(MASTER_SIZE),
                                 "recitation_arc": "", "wardrobe_from_verse": receipt["status"] == "clear",
                                 "appreciation_focus_required": receipt["status"] == "clear",
                                 "opening_hook_required": receipt["status"] == "clear",
                                 "opening_selection_required": receipt["status"] == "clear",
                                 "scene_context_required": receipt["status"] == "clear",
                                 "scene_continuity_required": receipt["status"] == "clear", **STANDARD_INPUTS})
    config = read_json(config_path)
    anchors = resolve_channel_anchors()
    seeded_anchors = {}
    for key, rel_dest in (
        ("style_anchor", "refs/style_anchor.jpg"),
        ("char_style_anchor", "refs/char_style_anchor.jpg"),
        ("char_style_anchor_female", "refs/char_style_anchor_female.jpg"),
    ):
        src = anchors.get(key)
        dst = episode / rel_dest
        if src and src.is_file():
            if not dst.exists():
                shutil.copy2(src, dst)
            seeded_anchors[key] = rel_dest
    if anchors.get("char_style_source"):
        seeded_anchors["char_style_source"] = anchors["char_style_source"]
    if anchors.get("char_style_source_female"):
        seeded_anchors["char_style_source_female"] = anchors["char_style_source_female"]
    if anchors.get("review_reject_board"):
        seeded_anchors["review_reject_board"] = str(anchors["review_reject_board"])
    templates = Path(__file__).resolve().parents[2] / "shared" / "assets"
    return {"status": "initialized", "created": created, "standard_name": receipt.get("standard_name"),
            "config": config_path.name, "nonstandard_inputs": nonstandard_inputs(config),
            "seeded_anchors": seeded_anchors,
            "author_next": {
                "publish_covers.json": str(Path(__file__).resolve().parents[1] / "assets/publish-covers-template.json"),
                config["keyframes_spec"]: str(templates / "keyframes-spec-template.json"),
                "continuity_bible.json": str(templates / "continuity-bible-template.json"),
                **{config["editions"][e]["voice_plan"]: str(templates / "voice-plan-template.json") for e in EDITIONS},
                **{config["editions"][e]["manifest"]: str(templates / "episode-template.json") for e in EDITIONS}}}


def nonstandard_inputs(config):
    issues = []
    if config.get("keyframes_spec") != STANDARD_INPUTS["keyframes_spec"]:
        issues.append(f"keyframes_spec={config.get('keyframes_spec')}")
    for edition, names in STANDARD_INPUTS["editions"].items():
        for field, standard in names.items():
            actual = config.get("editions", {}).get(edition, {}).get(field)
            if actual != standard:
                issues.append(f"editions.{edition}.{field}={actual}")
    if list(config.get("size", MASTER_SIZE)) != list(MASTER_SIZE):
        issues.append(f"size={config.get('size')}")
    return issues


# --- Plan -------------------------------------------------------------------------------------

def scene_master_file(episode, spec_path, spec, bible, bible_path, scene_id):
    """Resolve the same scene artwork for image jobs and the creator's preview."""
    import continuity

    scene = (bible.get("scenes") or {}).get(scene_id) or {}
    if scene.get("master_image"):
        path = continuity.bible_file(bible, bible_path, scene["master_image"])
        return path if path and path.is_file() else None
    key = scene.get("master")
    if not key:
        return None
    originals = spec_path.parent / spec.get("out_dir", "keyframes")
    candidates = [episode / "frames" / key / "first.png", episode / "refs" / f"{key}.png",
                  episode / "refs" / f"{key}.jpg", originals / f"{key}.png", originals / f"{key}.jpg"]
    return next((path for path in candidates if path.is_file()), None)


def edition_plan(edition, config, episode, shots, project):
    manifest_path = episode / config["manifest"]
    manifest = read_json(manifest_path)
    if "finale_reference" in manifest:
        require(manifest["finale_reference"] == project.get("finale_reference"),
                f"{edition}: declare the same named finale_reference in the episode's preprocess.json")
    voice_path = (episode / config["voice_plan"] if config.get("voice_plan")
                  else manifest_path.parent / manifest["voice_plan_json"])
    plan = read_json(voice_path)
    segments = edition_segments(plan)
    by_beat = script_by_beat(segments, edition)
    opening = check_opening(segments, manifest, project)
    discussed, focus = {}, None
    if edition == "appreciation":
        review = manifest.get("appreciation_review")
        discussed = check_appreciation(by_beat, review, require_focus=project.get("appreciation_focus_required"))
        focus = review.get("focus")
    rows = manifest["shots"]
    require(isinstance(rows, list) and rows, f"{edition}: empty shot list")
    require(rows[-1].get("span") == "finale" and sum(r.get("span") == "finale" for r in rows) == 1,
            f"{edition}: expected one dedicated closing shot at the end")
    card = plan_card(segments, manifest.get("full_poem_finale"), project)
    from screen_typography import check_type_overrides
    check_type_overrides(card, manifest.get("verse_overlays", []))
    order, beats = [], []
    for row in rows:
        key = row.get("keyframe")
        require(key in shots, f"{edition}: unknown shot key {key!r}")
        ref = shots[key]
        require(ref.get("continuity", True) and not ref.get("reference_only"), f"{edition}: reference {key} is not a shot")
        require(not row.get("scene") or row["scene"] == ref.get("scene"), f"{edition}: scene mismatch for {key}")
        beat = "finale" if row.get("span") == "finale" else beat_number(row.get("beat"))
        if beat != "finale":
            require(beat in by_beat, f"{edition}: {key} uses unknown beat {beat}")
            beats.append(beat)
            notes = ref.get("storyboard", {})
            if "text_cue" in notes or "visual_evidence" in notes:
                cue, evidence = notes.get("text_cue"), notes.get("visual_evidence")
                require(isinstance(cue, str) and cue.strip() and any(cue in words for _, words in by_beat[beat]),
                        f"{edition}/{key}: text_cue must quote its actual script beat")
                require(isinstance(evidence, str) and evidence.strip(), f"{edition}/{key}: describe the visible evidence")
        planned = {"key": key, "beat": beat, "script": by_beat.get(beat, [])}
        if beat in discussed:
            planned["discussed_verse"] = discussed[beat]
        if beat == "finale":
            planned["finale_card"] = card
        if row.get("cut_reason"):
            require(isinstance(row["cut_reason"], str), f"{edition}/{key}: cut_reason must be text")
            planned["cut_reason"] = row["cut_reason"].strip()
        order.append(planned)
    require(set(beats) == set(by_beat) and beats == sorted(beats),
            f"{edition}: uncovered or out-of-order script beats; missing {sorted(set(by_beat) - set(beats))}")
    require(len({r["key"] for r in order}) == len(order), f"{edition}: repeated shot; use a distinct key for distinct action")
    if focus:
        # Bind the key image only after scripting, so a script-only check needs no shot list.
        key = focus.get("keyframe")
        focal = next((row for row in order if row["key"] == key), None)
        phrase = verse_characters(focus["phrase"])
        require(focal and any(phrase in verse_characters(v) for v in focal.get("discussed_verse", [])),
                "appreciation_review.focus.keyframe must name a shot in the commentary discussing focus.phrase")
        notes = shots[key].get("storyboard", {})
        cue = notes.get("text_cue")
        require(cue and any(role == "narration" and cue in text for role, text in focal["script"]),
                f"{key}: give the focal shot a verbatim narration text_cue and visual_evidence")
        focal["focus"] = focus
        focal["appreciation_timing"] = appreciation_timing(plan["jobs"][0], manifest, focus)
    recited_text = verse_characters("".join(segment["text"] for segment in segments if segment["role"] == "poem"))
    return order, recited_text, opening


def load_plan(episode, check_files, *, config=None, legacy_clues=True):
    import continuity
    from wardrobe import validate_wardrobe

    if config is None:
        config = read_json(episode / "preprocess.json")
    require_clear_dedup(episode, config)
    spec_path = episode / config["keyframes_spec"]
    spec, bible, bible_path = continuity.load_checked_spec(spec_path, episode=episode)
    require(bible and spec.get("style_anchor"), "The continuity bible and channel style reference are required")
    for field in ("style_anchor", "char_style_anchor", "char_style_anchor_female", "char_sheet"):
        if spec.get(field):
            spec[field] = str((spec_path.parent / spec[field]).resolve())
    shots = {}
    for shot in spec["shots"]:
        key = shot["key"]
        require(isinstance(key, str) and bool(key.strip()) and key not in (".", "..") and
                not any(c in key for c in '\\/:*?"<>|') and key not in shots, f"Invalid or duplicate shot key: {key!r}")
        shots[key] = shot
    orders = {}
    recitations = set()
    openings = set()
    for edition in EDITIONS:
        orders[edition], recited_text, opening = edition_plan(edition, config["editions"][edition], episode, shots, config)
        recitations.add(recited_text)
        openings.add(opening)
    require(len(recitations) == 1, "The two editions contain different recited verse")
    require(len(openings) == 1, "Both editions must use the same work form and spoken opening")
    closing = [orders[ed][-1] for ed in EDITIONS]
    cards = [row["finale_card"] for row in closing]
    layouts = [{k: v for k, v in card.items() if k != "lines"} for card in cards]
    require(layouts[0] == layouts[1],
            "Both editions must use the same full_poem_finale lettering, theme, stanza breaks and seal")
    used = {r["key"] for order in orders.values() for r in order}
    expected = {key for key, s in shots.items() if s.get("continuity", True) and not s.get("reference_only")}
    require(used == expected, f"Shots absent from both edit lists: {sorted(expected - used)}")
    validate_wardrobe(episode, config, bible, {key: shots[key] for key in used}, legacy_clues=legacy_clues)

    # Keep masters and references available to the production linter, but never
    # interpret an unused reference as part of the edition's action timeline.
    facts = sorted({fact for shot in shots.values() for side in ("entry_state", "exit_state")
                    if isinstance(shot.get(side), dict) for fact in shot[side]})
    continuity_warnings = []
    for edition, order in orders.items():
        keys = [r["key"] for r in order]
        context = [shots[k] for k in keys]
        for key, shot in shots.items():
            if key not in keys:
                context.append({**shot, "continuity_break": "Reference outside this edit", "reset_facts": facts})
        report = continuity.lint({**spec, "shots": context}, bible, bible_path=bible_path, spec_path=spec_path, check_files=check_files)
        require(not report["issues"], f"{edition}: " + " | ".join(report["issues"]))
        for w in report.get("warnings") or []:
            if w not in continuity_warnings:
                continuity_warnings.append(w)
    from storyboard import acting_choreography_warnings, camera_diversity_warnings, opening_hook_warnings
    used_shots = {k: shots[k] for k in used}
    acting_warns = acting_choreography_warnings(used_shots, orders, bible=bible)
    schema_acting_warns = [w for w in acting_warns if "unknown acting_span" in w or "combines acting_span='wide_pose'" in w]
    for w in [*camera_diversity_warnings(used_shots, orders), *opening_hook_warnings(config, used_shots, orders), *schema_acting_warns]:
        if w not in continuity_warnings:
            continuity_warnings.append(w)
    width, height = config.get("size", MASTER_SIZE)
    require(all(type(n) is int and n > 0 for n in (width, height)) and width * 9 == height * 16,
            "Use a positive 16:9 delivery size")
    refs = {Path(spec[field]) for field in ("style_anchor", "char_sheet") if spec.get(field)}
    for key in used:
        shot = shots[key]
        for cid in continuity.shot_characters(shot, bible):
            sheet = continuity.character_sheet_for(cid, bible, bible_path, None, continuity.char_state_id(shot, cid))
            if sheet:
                refs.add(sheet)
    for entity in [*bible.get("characters", {}).values(), *bible.get("items", {}).values()]:
        if entity.get("sheet"):
            refs.add(bible_path.parent / entity["sheet"])
    if bible.get("item_sheet"):
        refs.add(bible_path.parent / bible["item_sheet"])
    for scene in bible.get("scenes", {}).values():
        master = scene.get("master")
        if scene.get("master_image"):
            refs.add(bible_path.parent / scene["master_image"])
        elif master in used:
            refs.add(episode / "frames" / master / "first.png")
        elif master:
            candidates = [
                episode / "refs" / f"{master}.png",
                episode / "refs" / f"{master}.jpg",
                spec_path.parent / spec.get("out_dir", "keyframes") / f"{master}.png",
                spec_path.parent / spec.get("out_dir", "keyframes") / f"{master}.jpg",
            ]
            refs.add(next((p for p in candidates if p.is_file()), candidates[0]))
    return {k: shot for k, shot in shots.items() if k in used}, orders, (width, height), bible, refs, continuity_warnings


def process_project(command, episode, root, *, read_only=False, requested_master=None):
    """Plan, preview, compose, review or verify a local workspace (verify may be read-only)."""
    from storyboard import missing_storyboard_fields, render_storyboard, storyboard_path
    from storyboard_preview import write_cover_preview, write_storyboard_preview
    from finale_reference import assess_typography, inspect_candidate_frames, inspect_reference, require_master

    qa = episode / QA_DIR
    receipt = episode / LOCAL_RECEIPT
    if not read_only and command != "preview" and receipt.exists():
        # Any later stage makes the earlier local preview stale until verify runs again.
        write_json(receipt, {"status": "requires_verification"})
    project = read_json(episode / "preprocess.json")
    if command == "preview" and require_clear_dedup(episode, project, allow_cover_revision=True)["status"] == "cover_revision":
        return {"status": "preview_ready", "preview_html": write_cover_preview(episode, project)}
    shots, orders, size, bible, refs, continuity_warnings = load_plan(
        episode, command not in ("plan", "preview", "compose-finale"), config=project, legacy_clues=not read_only,
    )
    reference = project.get("finale_reference")
    card = next(iter(orders.values()))[-1]["finale_card"]
    try:
        assessment = assess_typography(card, reference)
        require_master(assessment, requested_master)
    except ValueError as exc:
        if not read_only and command == "verify":
            write_json(receipt, {"status": "requires_verification",
                                 "finale_typography": {"status": "blocked", "reason": str(exc)}})
        raise
    fonts = root.parent / "shared" / "assets" / "fonts"
    if command == "compose-finale":
        from finale_card import compose

        frames = compose(episode, shots, orders, size, fonts)
        return {"status": "composed", "frames": frames, "finale_typography": assessment}
    storyboard = storyboard_path(episode)
    rendered = render_storyboard(episode, project, shots, orders, bible=bible)
    missing_fields = missing_storyboard_fields(project, shots, orders)
    if not read_only and (command != "preview" or not storyboard.is_file() or storyboard.read_text(encoding="utf-8-sig") != rendered):
        write_text(storyboard, rendered)
    if command in ("plan", "preview"):
        overview = None
        if command == "preview" and all((episode / "frames" / key / f"{side}.png").is_file()
                                        for key in shots for side in ("first", "last")):
            from frame_review import make_overview

            overview = episode / OVERVIEW_NAME
            make_overview(overview, project, shots, orders, root)
        from storyboard import acting_choreography_warnings
        page = write_storyboard_preview(episode, project, shots, orders, bible, storyboard, overview=overview)
        timing = next((r["appreciation_timing"] for r in orders["appreciation"] if "focus" in r), None)
        return {"status": "planned" if command == "plan" else "preview_ready", "preview_html": page,
                **({"appreciation_timing": timing} if timing else {}),
                "unique_shots": len(shots), "required_images": 2 * len(shots),
                "orders": {e: [{"key": r["key"], "beat": r["beat"]} for r in rows] for e, rows in orders.items()},
                "storyboard": storyboard.name, "nonstandard_inputs": nonstandard_inputs(project),
                "finale_typography": assessment,
                "continuity_warnings": continuity_warnings,
                "acting_warnings": acting_choreography_warnings(shots, orders, bible=bible),
                "missing_storyboard_fields": missing_fields}
    from frame_review import make_overview, review_frames

    from character_style import character_style
    from scene_masters import scene_masters
    character_lock = character_style(episode, episode / project["keyframes_spec"], root)
    require(character_lock["status"] in ("passed", "not_required"),
            character_lock.get("detail") or "Character style pilot requires creator confirmation before review or verify.")
    scene_lock = None
    if project.get("scene_continuity_required") is True:
        scene_lock = scene_masters(episode, episode / project["keyframes_spec"], root, prepare=False)
        require(scene_lock["status"] in ("passed", "not_required"),
                scene_lock.get("detail") or "Scene masters require topology and hydrology check (`scene-masters --check`) before review or verify.")
    if read_only:
        saved = storyboard.read_text(encoding="utf-8-sig")
        if saved != rendered:
            # An unchanged delivered preview may show an opening action using the old field precedence.
            prior = render_storyboard(episode, project, shots, orders, bible=bible, legacy_opening=True)
            require(saved == prior, "Run review to refresh the storyboard")
            missing_fields.append(f"{storyboard.name}: run review to refresh the opening action")
    report = review_frames(command, episode, qa, root, shots, orders, size, bible, refs,
                           storyboard_name=storyboard.name, character_lock=character_lock, scene_lock=scene_lock)
    report["storyboard"] = storyboard.name
    if command == "review":
        report["finale_typography"] = assessment
    if command == "verify":
        from episode_delivery import preview_files, preview_id

        if reference is not None:
            require(tuple(size) == MASTER_SIZE, "Named-master typography requires native 1920 x 1080 endpoints")
            evidence = inspect_reference(reference, episode, fonts)
            paths = {f"frames/{key}/{side}.png": episode / "frames" / key / f"{side}.png"
                     for key, pair in report["visual"]["finale_text"].items() for side in pair}
            endpoints = inspect_candidate_frames(card, paths, fonts)
            assessment = {**assessment, "status": "reference_verified", "evidence": evidence, "endpoints": endpoints}
        report["visual"]["finale_typography"] = assessment
        files = preview_files(episode, report)
        report["preview_id"] = preview_id(report, files)
        report["files_sha256"] = files
        report["status"] = "verified_local"
        report["delivery_status"] = "pending"
        report["standard_name"] = episode_slug(project["author"], project["title"])
        report["storyboard_complete"] = not missing_fields
        report["missing_storyboard_fields"] = missing_fields
        if not read_only:
            make_overview(episode / OVERVIEW_NAME, project, shots, orders, root)
            report["overview"] = OVERVIEW_NAME
    if not read_only:
        overview = episode / OVERVIEW_NAME if command == "verify" else None
        report["preview_html"] = write_storyboard_preview(episode, project, shots, orders, bible, storyboard, overview=overview)
        if command == "verify":
            write_json(receipt, report)
    return report


# --- CLI --------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("dedup", "init", "context", "plan", "preview", "image-job", "scene-masters", "character-style", "compose-finale", "covers", "review", "verify", "deliver", "audit"):
        p = sub.add_parser(name)
        if name != "audit":
            p.add_argument("episode", type=Path,
                           help="Local episode name under the work root, or a local workspace path")
        p.add_argument("--production", type=Path, help="Optional explicit path to the production skill")
        if name == "image-job":
            p.add_argument("--kind", required=True, choices=("sheet", "scene-master", "pilot", "frame"),
                           help="Generation job type: sheet, scene-master, pilot or frame")
            prompt_group = p.add_mutually_exclusive_group(required=True)
            prompt_group.add_argument("--prompt", help="Positive visual prompt text")
            prompt_group.add_argument("--prompt-file", type=Path, help="UTF-8 text file containing the positive visual prompt")
            p.add_argument("--shot", help="Shot key (required for scene-master, pilot and frame)")
            p.add_argument("--side", default="first", choices=("first", "last"), help="Frame endpoint (default: first)")
            p.add_argument("--character", help="Character ID in continuity_bible.json (required for sheet)")
            p.add_argument("--char-state", default="default", help="Character costume/age state (default: default)")
            p.add_argument("--prev", help="Optional preceding approved frame '<shot_key>/<first|last>'")
            p.add_argument("--extra-ref", action="append", default=[], help="Optional extra approved reference image path")
            p.add_argument("--name", help="Optional custom prompt log name")
            p.add_argument("--target", help="Optional destination image path relative to the episode workspace")
            p.add_argument("--max-refs", type=int, default=4,
                           help="Maximum reference slots (default: 4); tiles char_style_anchor + cast sheets when exceeded")
            p.add_argument("--include-scenic-light", action="store_true",
                           help="On sheet jobs, optionally append style_anchor as a secondary ambient light reference")
            p.add_argument("--no-auto-prefix", action="store_true",
                           help="Do not auto-prepend CHAR_STYLE_PREFIX on character jobs")
        if name == "scene-masters":
            p.add_argument("--check", action="store_true",
                           help="Require visual topology, continuous waterway hydrology, and cross-zone harmony pass on every scene master")
        if name == "character-style":
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--check", action="store_true",
                              help="Require visual pass, full-body height ratio within 4.8-6.6 heads and creator pilot confirmation")
            mode.add_argument("--confirm-pilot", action="store_true",
                              help="Record the creator's explicit confirmation of the current character sheets and scene-lit pilot")
            p.add_argument("--note", default="", help="Optional creator confirmation note for --confirm-pilot")
        if name == "covers":
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--check", action="store_true", help="Verify the four cover reviews for a cover-only preview")
            mode.add_argument("--approved-preview", help="Confirm a cover-only preview after the creator accepts all four JPEGs")
        if name in ("verify", "deliver"):
            p.add_argument("--match-finale", nargs="?", const="", metavar="TITLE",
                           help="Require the named master's fully revealed title and verse typography")
        if name == "verify":
            p.add_argument("--delivered", action="store_true",
                           help="Check the delivered package of this name in the preprocessing folder, read-only")
        if name == "deliver":
            p.add_argument("--approved-preview", required=True,
                           help="preview_id of the local preview, supplied only after the creator confirms it")
            p.add_argument("--replace", action="store_true",
                           help="Replace this poem's earlier standard package after the creator confirmed the revision")
        if name == "dedup":
            p.add_argument("--author", required=True)
            p.add_argument("--title", required=True)
            p.add_argument("--distinction", help="First-line or textual evidence distinguishing a same-cipai warning")
            revision = p.add_mutually_exclusive_group()
            revision.add_argument("--revise", action="store_true",
                           help="Revise this poem's own delivered package instead of reporting it as a duplicate")
            revision.add_argument("--revise-covers", action="store_true",
                                  help="Prepare only cover artwork for an exact existing episode")
    args = parser.parse_args()
    try:
        root = production_root(args.production)
        sys.path.insert(0, str(root / "scripts"))
        if args.command == "audit":
            from episode_delivery import audit

            report = audit(preprocess_root())
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["status"] in OK_STATUSES else 1
        episode = episode_directory(args.episode, delivered=getattr(args, "delivered", False))
        shared = in_preprocess_root(episode)
        if shared and args.command != "verify":
            raise ValueError("The preprocessing folder is read-only for this command. Work in a local workspace "
                             f"(set {PREPROCESS_WORK_DIR}); only a confirmed deliver writes there.")
        if args.command == "dedup":
            episode.parent.mkdir(parents=True, exist_ok=True)
            # The lock serializes selections in the local work root and never touches the shared folder.
            with exclusive_file_lock(episode.parent / ".poetry-preprocessing.lock"):
                report = deduplicate(args, episode, root)
        elif args.command == "init":
            report = initialize(episode)
        elif args.command == "context":
            from scene_context import check_workspace

            project = read_json(episode / "preprocess.json")
            require_clear_dedup(episode, project, allow_cover_revision=True)
            bible = read_json(episode / "continuity_bible.json")
            report = check_workspace(episode, {}, bible, project=project, before_design=True)
        elif args.command == "covers":
            from build_publish_covers import check_cover_preview, render_covers

            project = read_json(episode / "preprocess.json")
            require_clear_dedup(episode, project, allow_cover_revision=True)
            lock = episode / QA_DIR / ".covers.lock"
            require(lock.resolve() == lock, f"Expected a local cover workspace: {lock}")
            with exclusive_file_lock(lock):
                if args.check or args.approved_preview is not None:
                    report = check_cover_preview(episode, project, args.approved_preview)
                else:
                    report = render_covers(episode)
                    if (episode / LOCAL_RECEIPT).is_file():
                        write_json(episode / LOCAL_RECEIPT, {"status": "requires_verification"})
                if args.approved_preview is None:
                    from storyboard_preview import write_cover_preview

                    report["preview_html"] = write_cover_preview(episode, project)
        elif args.command == "image-job":
            from image_job import prepare_image_job

            project = read_json(episode / "preprocess.json")
            checked = require_clear_dedup(episode, project, allow_cover_revision=True)
            if checked["status"] == "cover_revision" and args.kind != "sheet":
                shots = read_json(episode / project["keyframes_spec"])["shots"]
                require(any(s["key"] == args.shot and s.get("reference_only") for s in shots),
                        "Use a reference_only shot for new artwork in a cover-only revision")
            prompt_text = (args.prompt_file.read_text(encoding="utf-8-sig")
                           if args.prompt_file else args.prompt)
            report = prepare_image_job(
                episode,
                root,
                kind=args.kind,
                prompt_text=prompt_text,
                shot_key=args.shot,
                side=args.side,
                character=args.character,
                char_state=args.char_state,
                prev_token=args.prev,
                extra_refs=args.extra_ref,
                name=args.name,
                target=args.target,
                max_refs=args.max_refs,
                include_scenic_light=args.include_scenic_light,
                auto_prefix=not args.no_auto_prefix,
                cover_only=checked["status"] == "cover_revision",
            )
        elif args.command == "scene-masters":
            from scene_masters import scene_masters

            project = read_json(episode / "preprocess.json")
            require_clear_dedup(episode, project, allow_cover_revision=True)
            report = scene_masters(
                episode,
                episode / project["keyframes_spec"],
                root,
                prepare=not args.check,
            )
        elif args.command == "character-style":
            from character_style import character_style

            project = read_json(episode / "preprocess.json")
            checked = require_clear_dedup(episode, project, allow_cover_revision=True)
            report = character_style(
                episode,
                episode / project["keyframes_spec"],
                root,
                prepare=not (args.check or args.confirm_pilot),
                confirm_pilot=args.confirm_pilot,
                confirm_note=args.note,
                wardrobe_project=project if checked["status"] == "clear" else None,
            )
        elif args.command == "deliver":
            from episode_delivery import deliver

            report = deliver(episode, root, approved_preview=args.approved_preview, replace=args.replace,
                             requested_master=args.match_finale)
        elif args.command == "verify" and shared:
            from episode_delivery import check_package
            from finale_reference import require_master

            report = check_package(episode)
            require_master(report["visual"].get("finale_typography", {}), args.match_finale)
        else:
            report = process_project(args.command, episode, root, requested_master=getattr(args, "match_finale", None))
        print(json.dumps({"episode_dir": str(episode), **report}, ensure_ascii=False, indent=2))
        return 0 if report["status"] in OK_STATUSES else 1
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
