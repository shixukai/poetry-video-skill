#!/usr/bin/env python3
"""Environment-variable driven episode delivery & approval manager for poetry-video-production.

NEVER hardcodes local or NAS paths. Configure destinations via environment variables:
  - POETRY_VIDEO_PREPROCESS_DIR        : Directory for active confirmed preprocessing packages (<slug>/)
  - POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR: Directory for archived preprocessing packages already produced (<slug>/; fallback: sibling 预处理归档)
  - POETRY_VIDEO_REVIEW_DIR            : Directory for rendered episodes awaiting review (creates <slug>/ subfolder)
  - POETRY_VIDEO_PUBLISH_DIR           : Directory for user-approved episodes ready to publish
  - POETRY_VIDEO_ARCHIVE_DIR           : Directory for published episodes & 已发布诗词索引.md (fallback: sibling 已发布)
  - POETRY_VIDEO_DELIVERY_ROOT         : Optional fallback root (<root>/预处理, <root>/预处理归档, <root>/待评审, <root>/待发布, <root>/已发布)

Subcommands:
  stage            Copy rendered master MP4, QA contact sheets, script, SRT, audio, keyframes, and clips into
                   <POETRY_VIDEO_REVIEW_DIR>/<slug>/
  approve          Move an approved episode subfolder from <POETRY_VIDEO_REVIEW_DIR>/<slug>/ to
                   <POETRY_VIDEO_PUBLISH_DIR>/<slug>/ (SMB-safe copy + file/size + master sha256 verify + remove).
                   Refuses to overwrite an existing publish folder unless --force is given.
  archive-preprocess
                   After explicit interactive user confirmation, move an already-produced preprocessing package
                   from <POETRY_VIDEO_PREPROCESS_DIR>/<slug>/ to <POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR>/<slug>/
                   (SMB-safe copy + full SHA-256 read-back verify + remove, preserving the package byte-identically).
  audit            Read-only NAS channel-folder hygiene audit across 预处理/预处理归档/待评审/待发布/已发布 & 已发布诗词索引.md
  status           Show currently configured environment variables, published index status, and episode folders
  check-duplicate  Check 已发布诗词索引.md and 已发布/待发布/待评审 folders before creating new content
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
from camera_review import require_master_view
from channel_storage import episode_transfer_paths, resolve_storage, status_paths
from episode_standards import (
    HANDOFF_RECEIPT, check_cover_copy, confirmed_cover_hashes, cover_images, resolve_cover_handoff,
    hash_file as sha256_file, is_os_metadata, validate_production_frame,
)
from finale_reference import reference_card, require_master, type_profile, valid_evidence
from poem_index import (
    PUBLISHED_INDEX_FILENAME, STRIP_WRAPPERS as _STRIP_WRAP_RE,
    match_poem as _match_poem, norm_author as _norm_author, parse_slug_author_title as _parse_slug_author_title,
    read_published_index as _read_published_index, split_poem_title as _split_poem_title,
)


def resolve_dirs() -> tuple[Path | None, Path | None]:
    storage = resolve_storage()
    return storage["review_dir"], storage["publish_dir"]


def resolve_archive_dir(pub: Path | None = None) -> Path | None:
    return resolve_storage(pub)["archive_dir"]


def _preprocess_archive_hint(slug: str) -> dict[str, object]:
    storage = resolve_storage()
    pre_dir = storage.get("preprocess_dir")
    pre_arc = storage.get("preprocess_archive_dir")
    if not pre_dir or not pre_dir.is_dir():
        return {"preprocess_package_pending": False}
    try:
        src = pre_dir / slug
        if not src.is_dir() or src.resolve().parent != pre_dir.resolve():
            return {"preprocess_package_pending": False}
    except OSError:
        return {"preprocess_package_pending": False}
    target = str(pre_arc / slug) if pre_arc else None
    return {
        "preprocess_package_pending": True,
        "preprocess_package_dir": str(src),
        "preprocess_archive_dir": target,
        "archive_command": f"python poetry-video-production/scripts/deliver_episode.py archive-preprocess --slug {slug} --yes",
        "prompt_user": (
            f"Preprocessing package still sits in active queue ({src}). "
            f"Ask the user interactively whether to archive it to {target or '<POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR>/' + slug}, "
            "then run archive-preprocess --yes only after explicit confirmation."
        ),
    }


def _produced_episode_locations(storage: dict[str, object], slug: str) -> list[str]:
    locations: list[str] = []
    for key in ("review_dir", "publish_dir", "archive_dir"):
        root = storage.get(key)
        if not isinstance(root, Path) or not root.is_dir():
            continue
        ep_dir = root / slug
        if not ep_dir.is_dir():
            continue
        try:
            has_artifact = any(
                p.is_file() and (p.suffix.lower() == ".mp4" or p.name in ("delivery_receipt.json", "archive_receipt.json"))
                for p in ep_dir.iterdir()
            )
        except OSError:
            continue
        if has_artifact:
            locations.append(key)
    arc_dir = storage.get("archive_dir")
    if isinstance(arc_dir, Path):
        idx_path = arc_dir / PUBLISHED_INDEX_FILENAME
        if any(row.get("slug") == slug for row in _read_published_index(idx_path)):
            locations.append("published_index")
    return locations


def copy_tree_clean(src: Path, dst: Path, exts: set[str] | None = None) -> int:
    if not src.is_dir():
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in sorted(src.iterdir()):
        if not item.is_file() or is_os_metadata(item):
            continue
        if exts and item.suffix.lower() not in exts:
            continue
        # Skip heavy intermediate *_raw.mp4 files to keep review folder clean
        if item.name.endswith("_raw.mp4"):
            continue
        shutil.copy2(item, dst / item.name)
        count += 1
    return count


def stage_publish_kit(source, target, cover_hashes):
    """Replace the reviewed cover set together, retaining other existing release materials."""
    extensions = {".jpg", ".jpeg", ".png", ".md", ".txt", ".json"}
    if source.resolve() == target.resolve():
        check_cover_copy(target, cover_hashes)
        return sum(p.is_file() and p.suffix.lower() in extensions for p in target.iterdir())
    with TemporaryDirectory(prefix=".publish-kit-", dir=target.parent) as tmp:
        incoming, previous = Path(tmp) / "incoming", Path(tmp) / "previous"
        if target.is_dir():
            old_images = cover_images(target)
            shutil.copytree(target, incoming, ignore=lambda path, names: old_images if Path(path) == target else set())
        count = copy_tree_clean(source, incoming, extensions)
        check_cover_copy(incoming, cover_hashes)
        if target.exists():
            target.rename(previous)
        try:
            incoming.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
    return count


def stage_typography(masters, review_dirs, requested):
    records = {}
    for master in masters:
        for directory in review_dirs:
            index = directory / f"{master.stem}_cuts.json"
            if index.is_file():
                record = json.loads(index.read_text(encoding="utf-8-sig")).get("finale_typography", {})
                if not isinstance(record, dict):
                    raise ValueError(f"Invalid finale typography record: {index}")
                records[master] = record
                break
    if requested is None and not any(item.get("reference") is not None for item in records.values()):
        return None, {}
    if len({master.name.casefold() for master in masters}) != len(masters):
        raise ValueError("Each reference-checked edition needs a distinct master filename")
    common = None
    for master in masters:
        record = records.get(master, {})
        require_master(record, requested)
        reference = record.get("reference")
        if (not reference or record.get("status") != "reference_verified"
                or record.get("typography") != type_profile(reference_card(reference))
                or not valid_evidence(record.get("evidence"))
                or not valid_evidence(record.get("encoded_hold"))
                or record.get("encoded_master_sha256") != sha256_file(master)):
            raise ValueError(f"Missing or stale named-master typography verification for {master.name}")
        if common is not None and common != reference:
            raise ValueError("Both editions must match the same named master and hold")
        common = reference
    return common, {master: record["encoded_master_sha256"] for master, record in records.items()}


def stage_camera(masters, review_dirs, handoff, staged_dir, prior_hashes):
    """Only unchanged, already staged media may retain an existing review."""
    if len({master.name.casefold() for master in masters}) != len(masters):
        raise ValueError("Each reviewed edition needs a distinct master filename")
    record = json.loads(Path(handoff).read_text(encoding="utf-8-sig")) if handoff else {}
    approved = record.get("visual", {}).get("camera_moves", {})
    hashes = {}
    for master in masters:
        name = f"{master.stem}_cuts.json"
        index = next((d / name for d in review_dirs if (d / name).is_file()), None)
        staged = staged_dir / master.name
        prior = prior_hashes.get(master.name)
        if (not index and prior and staged.is_file()
                and sha256_file(master) == prior == sha256_file(staged)):
            index = staged_dir / "qa" / name
        if not index or not index.is_file():
            raise ValueError(f"{master.name}: missing {name}; supply encoded camera_review via --qa-dir")
        report = json.loads(index.read_text(encoding="utf-8-sig"))
        orders = record.get("orders")
        if orders:
            for suffix, edition in (("朗诵版", "recitation"), ("赏析版", "appreciation")):
                if suffix in master.name and edition in orders:
                    orders = {edition: orders[edition]}
                    break
        hashes[master] = require_master_view(master, report, approved=approved, orders=orders)
    return hashes


def cmd_stage(args: argparse.Namespace) -> int:
    rev_dir, _ = resolve_dirs()
    if rev_dir is None:
        print(json.dumps({
            "status": "skipped",
            "reason": "POETRY_VIDEO_REVIEW_DIR (or POETRY_VIDEO_DELIVERY_ROOT) environment variable is not set",
        }, ensure_ascii=False))
        return 0

    master = Path(args.master)
    if not master.is_file():
        print(json.dumps({"status": "error", "message": f"Master MP4 not found: {master}"}, ensure_ascii=False))
        return 2

    review_dirs = ([Path(args.qa_dir)] if args.qa_dir else []) + [Path(d) for d in args.cut_review_dir]
    masters = [master, *(Path(p) for p in (args.extra_masters or []))]
    for em in masters[1:]:
        if not em.is_file():
            print(json.dumps({"status": "error", "message": f"Extra master MP4 not found: {em}"}, ensure_ascii=False))
            return 2
    dest_sub = rev_dir / args.slug
    previous = dest_sub / "delivery_receipt.json"
    prev_rec = json.loads(previous.read_text(encoding="utf-8-sig")) if previous.is_file() else {}
    dropped: list[str] = []
    if prev_rec:
        prev_masters = {
            name for name in (prev_rec.get("master_file"), *(e.get("file") for e in (prev_rec.get("extra_masters") or [])))
            if isinstance(name, str) and name.strip()
        }
        incoming_names = {m.name for m in masters}
        dropped = sorted(prev_masters - incoming_names)
        if dropped and not getattr(args, "replace_masters", False):
            print(json.dumps({
                "status": "error",
                "message": (
                    f"Refusing to drop already-staged edition master(s) {dropped} from {previous}. "
                    "Stage all editions together with --master <appreciation_master.mp4> --extra-masters <recitation_master.mp4> "
                    "(or pass --replace-masters only when intentionally removing an edition)."
                ),
            }, ensure_ascii=False))
            return 2

    rec_man = getattr(args, "recitation_manifest", None)
    app_man = getattr(args, "appreciation_manifest", None)
    if bool(rec_man) != bool(app_man):
        print(json.dumps({
            "status": "error",
            "message": "Pass both --recitation-manifest and --appreciation-manifest together when checking dual-edition recitation sync.",
        }, ensure_ascii=False))
        return 2
    if rec_man and app_man:
        _scripts_dir = str(Path(__file__).resolve().parent)
        if _scripts_dir not in sys.path:
            sys.path.insert(0, _scripts_dir)
        from dual_edition import check_dual_recitation

        try:
            sync_rep = check_dual_recitation(rec_man, app_man)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
            return 2
        if sync_rep["status"] != "passed":
            print(json.dumps({
                "status": "error",
                "message": "Dual-edition recitation sync check failed; update and rebuild both editions together.",
                "issues": sync_rep["issues"],
            }, ensure_ascii=False))
            return 2

    revision_notice: str | None = None
    prev_hashes: dict[str, str] = {}
    if prev_rec:
        if prev_rec.get("master_file") and prev_rec.get("master_sha256"):
            prev_hashes[prev_rec["master_file"]] = prev_rec["master_sha256"]
        for entry in (prev_rec.get("extra_masters") or []):
            if entry.get("file") and entry.get("sha256"):
                prev_hashes[entry["file"]] = entry["sha256"]
        incoming_hashes = {m.name: sha256_file(m) for m in masters}
        rec_names = [n for n in prev_hashes if "朗诵版" in n and n in incoming_hashes]
        app_names = [n for n in prev_hashes if "赏析版" in n and n in incoming_hashes]
        if rec_names and app_names:
            rec_changed = any(incoming_hashes[n] != prev_hashes[n] for n in rec_names)
            app_changed = any(incoming_hashes[n] != prev_hashes[n] for n in app_names)
            if rec_changed and not app_changed and not getattr(args, "allow_recitation_only_revision", False):
                print(json.dumps({
                    "status": "error",
                    "message": (
                        f"Recitation master {rec_names} changed since last stage while sister appreciation master {app_names} is unchanged. "
                        "Any revision affecting the recitation portion must update, rebuild, and re-stage both editions together "
                        "(or pass --allow-recitation-only-revision only for a strictly recitation-exclusive visual fix)."
                    ),
                }, ensure_ascii=False))
                return 2
            if app_changed and not rec_changed:
                revision_notice = "Only 赏析版 changed since last stage; valid only if edits are confined to Act II narration."

    kit = Path(args.publish_kit_dir) if args.publish_kit_dir else dest_sub / "publish_kit"
    cover_hashes = {}
    try:
        reference, expected_hashes = stage_typography(masters, review_dirs, getattr(args, "match_finale", None))
        if args.publish_kit_dir or args.preprocess_handoff or kit.is_dir():
            if not args.publish_kit_dir and not args.preprocess_handoff and prev_rec:
                cover_hashes = prev_rec.get("cover_sha256")
            if not cover_hashes:
                cover_hashes = confirmed_cover_hashes(args.preprocess_handoff, args.slug)
            check_cover_copy(kit, cover_hashes)
        prior = (prev_hashes if prev_rec.get("stage") == "pending_review"
                 and prev_rec.get("slug") == args.slug else {})
        handoff = resolve_cover_handoff(args.preprocess_handoff, args.slug)
        reviewed = stage_camera(masters, review_dirs, handoff, dest_sub, prior)
        if expected_hashes and expected_hashes != reviewed:
            raise ValueError("Camera and typography reviews refer to different masters")
        expected_hashes = reviewed
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2
    dest_sub.mkdir(parents=True, exist_ok=True)

    # 1. Master video(s) at top of episode subfolder (Appreciation + Recitation editions)
    dst_master = dest_sub / master.name
    # Recheck staged bytes before replacing any prior review copy.
    with TemporaryDirectory(prefix=".reviewed-masters-", dir=dest_sub) as tmp:
        for source in masters:
            copy = Path(tmp) / source.name
            shutil.copy2(source, copy)
            if sha256_file(copy) != expected_hashes[source]:
                print(json.dumps({"status": "error", "message": f"Master changed during staging: {source}"}))
                return 2
        for source in masters:
            (Path(tmp) / source.name).replace(dest_sub / source.name)

    extra_records: list[dict[str, object]] = []
    for extra_raw in (args.extra_masters or []):
        em = Path(extra_raw)
        if not em.is_file():
            print(json.dumps({"status": "error", "message": f"Extra master MP4 not found: {em}"}, ensure_ascii=False))
            return 2
        dst_em = dest_sub / em.name
        extra_records.append({
            "file": dst_em.name,
            "bytes": dst_em.stat().st_size,
            "sha256": sha256_file(dst_em),
        })

    materials = dest_sub / "materials"
    materials.mkdir(parents=True, exist_ok=True)
    copied = {"master": str(dst_master), "extra_masters": [r["file"] for r in extra_records], "counts": {}}

    # 2. Optional assets: QA images, scripts, SRT, voice, BGM, keyframes, clips
    copied_qa_names: set[str] = set()
    if args.qa_dir:
        qa_src = Path(args.qa_dir)
        qa_dst = dest_sub / "qa"
        qa_dst.mkdir(parents=True, exist_ok=True)
        n_qa = 0
        # Copy every QA sheet (master grid, finale card, face/style QA) but skip intermediate tiles/rows
        for p in sorted(qa_src.iterdir()) if qa_src.is_dir() else []:
            if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
                continue
            if p.name.startswith(("tile_", "qa_row_")):
                continue
            shutil.copy2(p, qa_dst / p.name)
            copied_qa_names.add(p.name)
            n_qa += 1
        copied["counts"]["qa_images"] = n_qa

    if review_dirs:
        qa_dst = dest_sub / "qa"
        qa_dst.mkdir(parents=True, exist_ok=True)
        n_files = 0
        for edition in masters:
            for name in (
                f"{edition.stem}_cuts.json",
                f"{edition.stem}_cuts.mp4",
                f"{edition.stem}_qa_grid.png",
                f"{edition.stem}_finale_card.png",
            ):
                if name in copied_qa_names:
                    continue
                for source in review_dirs:
                    p = source / name
                    if p.is_file():
                        shutil.copy2(p, qa_dst / p.name)
                        copied_qa_names.add(p.name)
                        n_files += 1
                        break
        copied["counts"]["cut_review_files"] = n_files

    if args.script_dir:
        copied["counts"]["scripts"] = copy_tree_clean(Path(args.script_dir), materials / "script", {".txt", ".json"})

    if args.audio_dir:
        aud_src = Path(args.audio_dir)
        aud_dst = materials / "audio"
        aud_dst.mkdir(parents=True, exist_ok=True)
        n_aud = 0
        for item in sorted(aud_src.iterdir()) if aud_src.is_dir() else []:
            if item.is_file() and item.suffix.lower() in {".wav", ".srt", ".json"}:
                shutil.copy2(item, aud_dst / item.name)
                n_aud += 1
        copied["counts"]["audio_and_srt"] = n_aud

    if args.keyframes_dir:
        kf_src = Path(args.keyframes_dir)
        if kf_src.is_dir():
            for item in sorted(kf_src.iterdir()):
                if not item.is_file() or is_os_metadata(item):
                    continue
                if item.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                    try:
                        validate_production_frame(item, handoff=args.preprocess_handoff)
                    except (ValueError, OSError) as exc:
                        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
                        return 2
        copied["counts"]["keyframes"] = copy_tree_clean(kf_src, materials / "keyframes", {".jpg", ".jpeg", ".png"})

    if args.clips_dir:
        copied["counts"]["clips"] = copy_tree_clean(Path(args.clips_dir), materials / "clips", {".mp4"})

    if args.publish_kit_dir:
        try:
            copied["counts"]["publish_kit"] = stage_publish_kit(kit, dest_sub / "publish_kit", cover_hashes)
        except (ValueError, OSError) as exc:
            print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
            return 2

    receipt = {
        "schema_version": 2,
        "slug": args.slug,
        "stage": "pending_review",
        "staged_at_utc": datetime.now(timezone.utc).isoformat(),
        "master_file": dst_master.name,
        "master_bytes": dst_master.stat().st_size,
        "master_sha256": sha256_file(dst_master),
        "extra_masters": extra_records,
        "destination_dir": str(dest_sub),
        "counts": copied["counts"],
    }
    if reference is not None:
        receipt["finale_reference"] = {"title": reference["card"]["title"], "sha256": reference["sha256"],
                                      "at_s": reference["at_s"]}
    if cover_hashes:
        receipt["cover_sha256"] = cover_hashes
    if dropped and getattr(args, "replace_masters", False):
        for old_name in dropped:
            stale = dest_sub / old_name
            if stale.is_file():
                stale.unlink()
    (dest_sub / "delivery_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    staged_payload = {
        "status": "staged",
        **receipt,
        "preprocess_archive_hint": _preprocess_archive_hint(args.slug),
    }
    if revision_notice:
        staged_payload["revision_notice"] = revision_notice
    print(json.dumps(staged_payload, ensure_ascii=False, indent=2))
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    rev_dir, pub_dir = resolve_dirs()
    if rev_dir is None or pub_dir is None:
        print(json.dumps({
            "status": "error",
            "message": "Both POETRY_VIDEO_REVIEW_DIR and POETRY_VIDEO_PUBLISH_DIR (or POETRY_VIDEO_DELIVERY_ROOT) must be set",
        }, ensure_ascii=False))
        return 2

    try:
        src_sub, dst_sub = episode_transfer_paths(rev_dir, pub_dir, args.slug)
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2
    if not src_sub.is_dir():
        print(json.dumps({"status": "error", "message": f"Review folder not found: {src_sub}"}, ensure_ascii=False))
        return 2

    pk_dir = src_sub / "publish_kit"
    pk_covers = cover_images(pk_dir)
    if not args.allow_no_publish_kit:
        pk_copy = pk_dir / "publish_copy.md"
        if len(pk_covers) < 4 or not pk_copy.is_file():
            print(json.dumps({
                "status": "error",
                "message": (
                    f"Mandatory publish_kit incomplete in {src_sub}: expected >=4 cover images (16:9 A/B, 4:3 Xiaohongshu, 3:4 vertical) and publish_copy.md "
                    f"(found {len(pk_covers)} covers, publish_copy.md={pk_copy.is_file()}). "
                    "Stage publish_kit first (deliver_episode.py stage --publish-kit-dir ...) or pass --allow-no-publish-kit only with explicit user approval."
                ),
            }, ensure_ascii=False))
            return 2

    stage_receipt = src_sub / "delivery_receipt.json"
    staged = json.loads(stage_receipt.read_text(encoding="utf-8-sig")) if stage_receipt.is_file() else {}
    if staged:
        tracked_masters = {
            name for name in (staged.get("master_file"), *(e.get("file") for e in (staged.get("extra_masters") or [])))
            if isinstance(name, str) and name.strip()
        }
        present_masters = {p.name for p in src_sub.iterdir() if p.is_file() and p.suffix.lower() == ".mp4"}
        untracked = sorted(present_masters - tracked_masters)
        if untracked:
            print(json.dumps({
                "status": "error",
                "message": (
                    f"Review folder contains master MP4(s) not tracked in delivery_receipt.json: {untracked}. "
                    "Re-stage all editions together with deliver_episode.py stage --master ... --extra-masters ... before approving."
                ),
            }, ensure_ascii=False))
            return 2
    if pk_covers or not args.allow_no_publish_kit:
        try:
            check_cover_copy(pk_dir, staged.get("cover_sha256"))
        except (ValueError, OSError) as exc:
            print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
            return 2
    pub_dir.mkdir(parents=True, exist_ok=True)
    if dst_sub.exists() and not args.force:
        print(json.dumps({
            "status": "error",
            "message": f"Publish folder already exists: {dst_sub}. Re-run with --force only if replacing it is intended.",
        }, ensure_ascii=False))
        return 2

    def _tree(d: Path) -> dict[str, int]:
        out: dict[str, int] = {}
        for p in d.rglob("*"):
            if not p.is_file():
                continue
            if any(is_os_metadata(part) for part in (p, *p.relative_to(d).parents[:-1])):
                continue
            out[p.relative_to(d).as_posix()] = p.stat().st_size
        return out

    src_tree = _tree(src_sub)
    # SMB-safe move: copytree into temp sibling -> verify file list/sizes + covers + master sha256 -> atomic expose -> remove source
    with TemporaryDirectory(prefix=".approve-transfer-", dir=pub_dir) as tmp:
        staged_dst = Path(tmp) / args.slug
        shutil.copytree(src_sub, staged_dst)

        problems: list[str] = []
        if src_tree != _tree(staged_dst):
            problems.append("file list or sizes differ after copy")
        rec_p = staged_dst / "delivery_receipt.json"
        if rec_p.is_file():
            rec_chk = json.loads(rec_p.read_text(encoding="utf-8-sig"))
            if rec_chk.get("cover_sha256"):
                try:
                    check_cover_copy(staged_dst / "publish_kit", rec_chk["cover_sha256"])
                except (ValueError, OSError) as exc:
                    problems.append(str(exc))
            m_name, m_sha = rec_chk.get("master_file"), rec_chk.get("master_sha256")
            if m_name and m_sha:
                m_path = staged_dst / m_name
                if not m_path.is_file() or sha256_file(m_path) != m_sha:
                    problems.append(f"master sha256 mismatch for {m_name}")
            for em in (rec_chk.get("extra_masters") or []):
                en, es = em.get("file"), em.get("sha256")
                if en and es:
                    ep = staged_dst / en
                    if not ep.is_file() or sha256_file(ep) != es:
                        problems.append(f"extra master sha256 mismatch for {en}")
        if problems:
            print(json.dumps({
                "status": "error",
                "message": "Copy verification failed; source left untouched in review dir",
                "problems": problems,
            }, ensure_ascii=False, indent=2))
            return 3

        if rec_p.is_file():
            rec = json.loads(rec_p.read_text(encoding="utf-8-sig"))
            rec["stage"] = "ready_to_publish"
            rec["approved_at_utc"] = datetime.now(timezone.utc).isoformat()
            rec["destination_dir"] = str(dst_sub)
            rec_p.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

        if dst_sub.exists():
            retired = Path(tmp) / ".replaced"
            os.replace(dst_sub, retired)
            try:
                os.replace(staged_dst, dst_sub)
            except OSError:
                os.replace(retired, dst_sub)
                raise
        else:
            os.replace(staged_dst, dst_sub)

    cleanup_warning: str | None = None
    try:
        shutil.rmtree(src_sub)
    except OSError as exc:
        cleanup_warning = f"Verified copy succeeded in {dst_sub}, but could not remove source {src_sub}: {exc}"

    payload: dict[str, object] = {
        "status": "approved_moved",
        "slug": args.slug,
        "from": str(src_sub),
        "to": str(dst_sub),
        "preprocess_archive_hint": _preprocess_archive_hint(args.slug),
    }
    if cleanup_warning:
        payload["source_cleanup_warning"] = cleanup_warning
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_archive_preprocess(args: argparse.Namespace) -> int:
    storage = resolve_storage()
    pre_dir = storage.get("preprocess_dir")
    pre_arc = storage.get("preprocess_archive_dir")
    if pre_dir is None or pre_arc is None:
        print(json.dumps({
            "status": "error",
            "message": (
                "Both POETRY_VIDEO_PREPROCESS_DIR and POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR "
                "(or POETRY_VIDEO_DELIVERY_ROOT) must be set"
            ),
        }, ensure_ascii=False))
        return 2

    try:
        src_sub, dst_sub = episode_transfer_paths(pre_dir, pre_arc, args.slug)
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2

    if not src_sub.is_dir():
        if dst_sub.is_dir():
            print(json.dumps({
                "status": "already_archived",
                "slug": args.slug,
                "to": str(dst_sub),
            }, ensure_ascii=False, indent=2))
            return 0
        print(json.dumps({"status": "error", "message": f"Preprocessing folder not found: {src_sub}"}, ensure_ascii=False))
        return 2

    produced = _produced_episode_locations(storage, args.slug)
    if not produced and not args.allow_unproduced:
        print(json.dumps({
            "status": "error",
            "message": (
                f"Refusing to archive preprocessing package {args.slug!r}: no produced episode found in "
                "待评审, 待发布, or 已发布. Stage or approve the finished video first "
                "(or pass --allow-unproduced only with explicit user confirmation)."
            ),
        }, ensure_ascii=False))
        return 2

    if dst_sub.exists() and not args.force:
        print(json.dumps({
            "status": "error",
            "message": f"Archived preprocessing folder already exists: {dst_sub}. Re-run with --force only if replacing it is intended.",
        }, ensure_ascii=False))
        return 2

    def _collect_hashes(root: Path) -> dict[str, tuple[int, str]]:
        out: dict[str, tuple[int, str]] = {}
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            if any(is_os_metadata(part) for part in (p, *p.relative_to(root).parents[:-1])):
                continue
            rel = p.relative_to(root).as_posix()
            out[rel] = (p.stat().st_size, sha256_file(p))
        return out

    src_hashes = _collect_hashes(src_sub)
    handoff_verified = False
    handoff_path = src_sub / HANDOFF_RECEIPT
    if handoff_path.is_file():
        try:
            handoff = json.loads(handoff_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "error", "message": f"Unreadable handoff receipt {handoff_path}: {exc}"}, ensure_ascii=False))
            return 3
        listed = handoff.get("files_sha256")
        if isinstance(listed, dict) and listed:
            bad = []
            for rel, expected_sha in listed.items():
                got = src_hashes.get(rel)
                if got is None:
                    bad.append(f"missing {rel}")
                elif got[1] != expected_sha:
                    bad.append(f"sha256 mismatch for {rel}")
            if bad:
                print(json.dumps({
                    "status": "error",
                    "message": "Source preprocessing package failed handoff SHA-256 pre-check; source left untouched",
                    "problems": bad,
                }, ensure_ascii=False, indent=2))
                return 3
            handoff_verified = True

    if args.dry_run:
        print(json.dumps({
            "status": "dry_run",
            "slug": args.slug,
            "from": str(src_sub),
            "to": str(dst_sub),
            "file_count": len(src_hashes),
            "handoff_verified": handoff_verified,
            "produced_locations": produced,
        }, ensure_ascii=False, indent=2))
        return 0

    if not args.yes:
        if sys.stdin.isatty():
            print(
                f"Episode '{args.slug}' is already produced ({', '.join(produced) or 'override'}).\n"
                f"  From: {src_sub}\n"
                f"  To  : {dst_sub}\n"
                f"  Files: {len(src_hashes)}",
                file=sys.stderr,
            )
            try:
                answer = input("Archive this preprocessing package out of 预处理? [y/N]: ").strip().lower()
            except EOFError:
                answer = ""
            if answer not in {"y", "yes", "是", "确认"}:
                print(json.dumps({
                    "status": "cancelled",
                    "slug": args.slug,
                    "from": str(src_sub),
                    "to": str(dst_sub),
                    "reason": "User declined archiving preprocessing materials",
                }, ensure_ascii=False, indent=2))
                return 0
        else:
            print(json.dumps({
                "status": "confirmation_required",
                "slug": args.slug,
                "from": str(src_sub),
                "to": str(dst_sub),
                "file_count": len(src_hashes),
                "handoff_verified": handoff_verified,
                "produced_locations": produced,
                "message": (
                    "Interactive user confirmation is required before moving preprocessing materials out of 预处理. "
                    "Ask the user interactively first, then rerun with --yes."
                ),
            }, ensure_ascii=False, indent=2))
            return 2

    # SMB-safe move: copy into temp sibling -> full size + SHA-256 read-back verify -> atomic expose -> remove source
    pre_arc.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".preprocess-archive-", dir=pre_arc) as tmp:
        staged = Path(tmp) / args.slug
        shutil.copytree(src_sub, staged)
        dst_hashes = _collect_hashes(staged)
        problems: list[str] = []
        if set(dst_hashes) != set(src_hashes):
            missing = sorted(set(src_hashes) - set(dst_hashes))
            extra = sorted(set(dst_hashes) - set(src_hashes))
            if missing:
                problems.append(f"missing after copy: {missing}")
            if extra:
                problems.append(f"unexpected after copy: {extra}")
        for rel, (s_size, s_sha) in src_hashes.items():
            got = dst_hashes.get(rel)
            if got is not None and got != (s_size, s_sha):
                problems.append(f"copy verification mismatch for {rel}")
        if problems:
            print(json.dumps({
                "status": "error",
                "message": "Copy verification failed; source left untouched in preprocessing dir",
                "problems": problems,
            }, ensure_ascii=False, indent=2))
            return 3
        if dst_sub.exists():
            retired = Path(tmp) / ".replaced"
            os.replace(dst_sub, retired)
            try:
                os.replace(staged, dst_sub)
            except OSError:
                os.replace(retired, dst_sub)
                raise
        else:
            os.replace(staged, dst_sub)

    shutil.rmtree(src_sub)
    print(json.dumps({
        "status": "archived_preprocess",
        "slug": args.slug,
        "from": str(src_sub),
        "to": str(dst_sub),
        "file_count": len(src_hashes),
        "handoff_verified": handoff_verified,
        "produced_locations": produced,
        "archived_at_utc": datetime.now(timezone.utc).isoformat(),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_audit(_args: argparse.Namespace) -> int:
    """Read-only NAS channel-folder hygiene audit across all five episode queues and 已发布诗词索引.md."""
    storage = resolve_storage()
    pre_dir, pre_arc, rev_dir, pub_dir, arc_dir = (
        storage[key] for key in ("preprocess_dir", "preprocess_archive_dir", "review_dir", "publish_dir", "archive_dir")
    )
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = _read_published_index(idx_path) if idx_path is not None else []
    indexed_slugs = {row.get("slug", "") for row in idx_rows if row.get("slug")}

    def _inspect_queue(root: Path | None, label: str) -> tuple[list[str], list[dict[str, str]], list[dict[str, str]], list[str]]:
        slugs: list[str] = []
        bad_dirs: list[dict[str, str]] = []
        empty_indexed: list[dict[str, str]] = []
        no_archive_rec: list[str] = []
        if root is None or not root.is_dir():
            return slugs, bad_dirs, empty_indexed, no_archive_rec
        for sub in sorted(root.iterdir()):
            if not sub.is_dir() or sub.name.startswith(".") or is_os_metadata(sub):
                continue
            slugs.append(sub.name)
            try:
                entries = [p for p in sub.iterdir() if not is_os_metadata(p)]
            except OSError as exc:
                bad_dirs.append({"queue": label, "slug": sub.name, "path": str(sub), "reason": f"unreadable: {exc}"})
                continue
            if not entries:
                if label == "archive_dir" and sub.name in indexed_slugs:
                    empty_indexed.append({"queue": label, "slug": sub.name, "path": str(sub), "reason": "empty_indexed_placeholder"})
                else:
                    bad_dirs.append({"queue": label, "slug": sub.name, "path": str(sub), "reason": "empty_directory"})
                continue
            if label == "archive_dir":
                has_mp4 = any(p.is_file() and p.suffix.lower() == ".mp4" for p in entries)
                if has_mp4 and not (sub / "archive_receipt.json").is_file():
                    no_archive_rec.append(sub.name)
        return slugs, bad_dirs, empty_indexed, no_archive_rec

    pre_slugs = sorted(
        p.name for p in pre_dir.iterdir() if p.is_dir() and not p.name.startswith(".") and not is_os_metadata(p)
    ) if (pre_dir and pre_dir.is_dir()) else []
    rev_slugs, rev_bad, _, _ = _inspect_queue(rev_dir, "review_dir")
    pub_slugs, pub_bad, _, _ = _inspect_queue(pub_dir, "publish_dir")
    arc_slugs, arc_bad, empty_archived_placeholders, missing_archive_receipt = _inspect_queue(arc_dir, "archive_dir")

    unreadable_or_empty_dirs = rev_bad + pub_bad + arc_bad

    # Cross-queue duplicate episodes across video delivery queues
    queue_map: dict[str, list[str]] = {}
    for label, names in (("review_dir", rev_slugs), ("publish_dir", pub_slugs), ("archive_dir", arc_slugs)):
        for s in names:
            queue_map.setdefault(s, []).append(label)
    cross_queue_duplicates = [
        {"slug": s, "queues": qs} for s, qs in sorted(queue_map.items()) if len(qs) > 1
    ]

    # Preprocessing packages still sitting in 预处理/ for published vs in-review episodes
    arc_set = set(arc_slugs) | indexed_slugs
    active_video_set = set(rev_slugs) | set(pub_slugs)
    unarchived_preprocess_published = [s for s in pre_slugs if s in arc_set]
    unarchived_preprocess_in_review = [s for s in pre_slugs if s not in arc_set and s in active_video_set]

    # Published folders missing from 已发布诗词索引.md
    missing_from_published_index: list[str] = []
    for s in arc_slugs:
        if s in indexed_slugs:
            continue
        a, t = _parse_slug_author_title(s)
        matched = any(_match_poem(a, t, r.get("author", ""), r.get("poem_title", "")) in ("exact", "likely") for r in idx_rows)
        if not matched:
            missing_from_published_index.append(s)

    needs_attention = bool(
        unreadable_or_empty_dirs
        or cross_queue_duplicates
        or unarchived_preprocess_published
        or missing_from_published_index
    )
    report = {
        "status": "needs_attention" if needs_attention else "clean",
        **status_paths(storage),
        "counts": {
            "preprocess_pending": len(pre_slugs),
            "pending_review": len(rev_slugs),
            "ready_to_publish": len(pub_slugs),
            "archived_published": len(arc_slugs),
            "published_index_rows": len(idx_rows),
        },
        "unreadable_or_empty_dirs": unreadable_or_empty_dirs,
        "cross_queue_duplicates": cross_queue_duplicates,
        "unarchived_preprocess_published": unarchived_preprocess_published,
        "missing_from_published_index": missing_from_published_index,
        "informational": {
            "unarchived_preprocess_in_review": unarchived_preprocess_in_review,
            "empty_archived_placeholders": empty_archived_placeholders,
            "missing_archive_receipt": missing_archive_receipt,
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if needs_attention else 0


def cmd_status(_args: argparse.Namespace) -> int:
    storage = resolve_storage()
    pre_dir, pre_arc, rev_dir, pub_dir, arc_dir = (
        storage[key] for key in ("preprocess_dir", "preprocess_archive_dir", "review_dir", "publish_dir", "archive_dir")
    )
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = _read_published_index(idx_path)

    def _list(d: Path | None) -> list[str]:
        if d is None or not d.is_dir():
            return []
        return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith("."))

    print(json.dumps({
        **status_paths(storage),
        "preprocess_dir_accessible": bool(pre_dir and pre_dir.is_dir()),
        "preprocess_archive_dir_accessible": bool(pre_arc and pre_arc.is_dir()),
        "review_dir_accessible": bool(rev_dir and rev_dir.is_dir()),
        "publish_dir_accessible": bool(pub_dir and pub_dir.is_dir()),
        "archive_dir_accessible": bool(arc_dir and arc_dir.is_dir()),
        "published_index_path": str(idx_path) if idx_path else None,
        "published_index_exists": bool(idx_path and idx_path.is_file()),
        "published_index_count": len(idx_rows),
        "preprocess_pending": _list(pre_dir),
        "preprocess_archived": _list(pre_arc),
        "pending_review": _list(rev_dir),
        "ready_to_publish": _list(pub_dir),
        "archived_published": _list(arc_dir),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_check_duplicate(args: argparse.Namespace) -> int:
    rev_dir, pub_dir = resolve_dirs()
    arc_dir = resolve_archive_dir(pub_dir)
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = _read_published_index(idx_path)

    def _scan_dir(d: Path | None, label: str) -> list[dict[str, str]]:
        if d is None or not d.is_dir():
            return []
        found: list[dict[str, str]] = []
        for sub in sorted(d.iterdir()):
            if not sub.is_dir() or sub.name.startswith("."):
                continue
            a, t = _parse_slug_author_title(sub.name)
            found.append({"source": label, "slug": sub.name, "author": a, "poem_title": t})
        return found

    queue_entries = (
        _scan_dir(arc_dir, "archive_dir")
        + _scan_dir(pub_dir, "publish_dir")
        + _scan_dir(rev_dir, "review_dir")
    )

    if args.list_all:
        print(json.dumps({
            "status": "ok",
            "published_index_path": str(idx_path) if idx_path else None,
            "published_index_exists": bool(idx_path and idx_path.is_file()),
            "published_poems": idx_rows,
            "folder_queues": queue_entries,
        }, ensure_ascii=False, indent=2))
        return 0

    cand_author = (args.author or "").strip()
    cand_title = (args.poem_title or "").strip()
    query = (args.query or "").strip()
    if not cand_title and not query:
        print(json.dumps({"status": "error", "message": "Pass --poem-title (with optional --author), --query, or --list"}, ensure_ascii=False))
        return 2

    matches: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def _check(entry: dict[str, str], source: str) -> None:
        if query:
            q = _STRIP_WRAP_RE.sub("", query).lower()
            blob = _STRIP_WRAP_RE.sub("", f"{entry.get('author', '')}{entry.get('poem_title', '')}{entry.get('slug', '')}").lower()
            if q and q in blob:
                matches.append({"source": source, "match_type": "query", **entry})
            return
        m = _match_poem(cand_author, cand_title, entry.get("author", ""), entry.get("poem_title", ""))
        if m in ("exact", "likely"):
            matches.append({"source": source, "match_type": m, **entry})
        elif m == "same_cipai_warning":
            warnings.append({"source": source, "match_type": m, **entry})

    for row in idx_rows:
        _check(row, "published_index")
    for qrow in queue_entries:
        _check(qrow, qrow["source"])

    is_dup = len(matches) > 0
    print(json.dumps({
        "status": "duplicate" if is_dup else "clear",
        "duplicate": is_dup,
        "candidate": {"author": cand_author, "poem_title": cand_title, "query": query},
        "published_index_path": str(idx_path) if idx_path else None,
        "published_index_exists": bool(idx_path and idx_path.is_file()),
        "matches": matches,
        "warnings": warnings,
    }, ensure_ascii=False, indent=2))
    return 1 if is_dup else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("stage", help="Stage rendered master + materials into $POETRY_VIDEO_REVIEW_DIR/<slug>/")
    p_st.add_argument("--slug", required=True)
    p_st.add_argument("--master", required=True, help="Primary master MP4 (e.g. <slug>_赏析版_master.mp4)")
    p_st.add_argument("--extra-masters", nargs="*", default=[], help="Additional edition masters (e.g. <slug>_朗诵版_master.mp4)")
    p_st.add_argument("--qa-dir", default=None)
    p_st.add_argument("--match-finale", nargs="?", const="", metavar="TITLE", help="Require a decoded typography check for every staged master")
    p_st.add_argument("--cut-review-dir", action="append", default=[],
                      help="Additional QA directory for an edition's named cut reel and frame index; repeat as needed")
    p_st.add_argument("--script-dir", default=None)
    p_st.add_argument("--audio-dir", default=None)
    p_st.add_argument("--keyframes-dir", default=None)
    p_st.add_argument("--clips-dir", default=None)
    p_st.add_argument("--publish-kit-dir", default=None, help="Directory containing commercial-safe covers + publish_copy.md")
    p_st.add_argument("--preprocess-handoff", type=Path, help="Confirmed handoff (defaults to this slug's preprocessing package when available)")
    p_st.add_argument("--replace-masters", action="store_true",
                      help="Allow replacing the staged master set even if an earlier edition master is omitted (intentional removal only)")
    p_st.add_argument("--recitation-manifest", type=Path, default=None,
                      help="Optional recitation manifest; paired with --appreciation-manifest to verify dual-recitation sync")
    p_st.add_argument("--appreciation-manifest", type=Path, default=None,
                      help="Optional appreciation manifest; paired with --recitation-manifest to verify dual-recitation sync")
    p_st.add_argument("--allow-recitation-only-revision", action="store_true",
                      help="Allow re-staging a modified 朗诵版 master while 赏析版 is unchanged (strictly non-shared visual fix only)")
    p_st.set_defaults(func=cmd_stage)

    p_ap = sub.add_parser("approve", help="Move approved <slug>/ from $POETRY_VIDEO_REVIEW_DIR to $POETRY_VIDEO_PUBLISH_DIR")
    p_ap.add_argument("--slug", required=True)
    p_ap.add_argument("--force", action="store_true", help="Replace an existing publish folder with the same slug")
    p_ap.add_argument("--allow-no-publish-kit", action="store_true", help="Bypass mandatory publish_kit check (explicit user override only)")
    p_ap.set_defaults(func=cmd_approve)

    p_pa = sub.add_parser(
        "archive-preprocess",
        help="After interactive user confirmation, move produced <slug>/ from $POETRY_VIDEO_PREPROCESS_DIR to $POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR",
    )
    p_pa.add_argument("--slug", required=True)
    p_pa.add_argument("--yes", "--confirm", dest="yes", action="store_true",
                      help="Explicit confirmation that the user approved archiving this preprocessing package (required in non-interactive shells)")
    p_pa.add_argument("--dry-run", action="store_true", help="Verify paths, produced status, and SHA-256 hashes without moving files")
    p_pa.add_argument("--force", action="store_true", help="Replace an existing archived preprocessing folder with the same slug")
    p_pa.add_argument("--allow-unproduced", action="store_true",
                      help="Allow archiving even when <slug> is not yet present in 待评审/待发布/已发布 (explicit override only)")
    p_pa.set_defaults(func=cmd_archive_preprocess)

    p_aud = sub.add_parser("audit", help="Read-only NAS channel-folder hygiene audit across all queues and 已发布诗词索引.md")
    p_aud.set_defaults(func=cmd_audit)

    p_stat = sub.add_parser("status", help="Show env-configured delivery directories, index status, and episode queues")
    p_stat.set_defaults(func=cmd_status)

    p_dup = sub.add_parser("check-duplicate", help="Check 已发布诗词索引.md and 已发布/待发布/待评审 folders before creating new content")
    p_dup.add_argument("--author", default="", help="Candidate poet name (e.g. 苏轼)")
    p_dup.add_argument("--poem-title", default="", help="Candidate poem title (e.g. 定风波)")
    p_dup.add_argument("--query", default="", help="Optional free-text search keyword")
    p_dup.add_argument("--list", dest="list_all", action="store_true", help="List all indexed published poems and queued folders")
    p_dup.set_defaults(func=cmd_check_duplicate)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
