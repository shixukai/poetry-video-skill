#!/usr/bin/env python3
"""Environment-variable driven episode delivery & approval manager for poetry-video-production.

NEVER hardcodes local or NAS paths. Configure destinations via environment variables:
  - POETRY_VIDEO_REVIEW_DIR   : Directory for rendered episodes awaiting review (creates <slug>/ subfolder)
  - POETRY_VIDEO_PUBLISH_DIR  : Directory for user-approved episodes ready to publish
  - POETRY_VIDEO_ARCHIVE_DIR  : Directory for published episodes & 已发布诗词索引.md (fallback: sibling 已发布)
  - POETRY_VIDEO_DELIVERY_ROOT: Optional fallback root (auto-resolves to <root>/待评审, <root>/待发布, <root>/已发布)

Subcommands:
  stage           Copy rendered master MP4, QA contact sheets, script, SRT, audio, keyframes, and clips into
                  <POETRY_VIDEO_REVIEW_DIR>/<slug>/
  approve         Move an approved episode subfolder from <POETRY_VIDEO_REVIEW_DIR>/<slug>/ to
                  <POETRY_VIDEO_PUBLISH_DIR>/<slug>/ (SMB-safe copy + file/size + master sha256 verify + remove).
                  Refuses to overwrite an existing publish folder unless --force is given.
  status          Show currently configured environment variables, published index status, and episode folders
  check-duplicate Check 已发布诗词索引.md and 已发布/待发布/待评审 folders before creating new content
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
from channel_storage import episode_transfer_paths, resolve_storage, status_paths
from episode_standards import check_cover_copy, confirmed_cover_hashes, cover_images, hash_file as sha256_file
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


def copy_tree_clean(src: Path, dst: Path, exts: set[str] | None = None) -> int:
    if not src.is_dir():
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in sorted(src.iterdir()):
        if not item.is_file():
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
    dest_sub = rev_dir / args.slug
    kit = Path(args.publish_kit_dir) if args.publish_kit_dir else dest_sub / "publish_kit"
    cover_hashes = {}
    try:
        reference, expected_hashes = stage_typography(masters, review_dirs, getattr(args, "match_finale", None))
        if args.publish_kit_dir or args.preprocess_handoff or kit.is_dir():
            previous = dest_sub / "delivery_receipt.json"
            if not args.publish_kit_dir and not args.preprocess_handoff and previous.is_file():
                cover_hashes = json.loads(previous.read_text(encoding="utf-8")).get("cover_sha256")
            if not cover_hashes:
                cover_hashes = confirmed_cover_hashes(args.preprocess_handoff, args.slug)
            check_cover_copy(kit, cover_hashes)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2
    dest_sub.mkdir(parents=True, exist_ok=True)

    # 1. Master video(s) at top of episode subfolder (Appreciation + Recitation editions)
    dst_master = dest_sub / master.name
    if expected_hashes:
        # Rendering or replacing a source during the copy must not promote uninspected bytes.
        with TemporaryDirectory(prefix=".finale-masters-", dir=dest_sub) as tmp:
            for source in masters:
                copy = Path(tmp) / source.name
                shutil.copy2(source, copy)
                if sha256_file(copy) != expected_hashes[source]:
                    print(json.dumps({"status": "error", "message": f"Master changed during staging: {source}"}))
                    return 2
            for source in masters:
                (Path(tmp) / source.name).replace(dest_sub / source.name)
    else:
        shutil.copy2(master, dst_master)

    extra_records: list[dict[str, object]] = []
    for extra_raw in (args.extra_masters or []):
        em = Path(extra_raw)
        if not em.is_file():
            print(json.dumps({"status": "error", "message": f"Extra master MP4 not found: {em}"}, ensure_ascii=False))
            return 2
        dst_em = dest_sub / em.name
        if not expected_hashes:
            shutil.copy2(em, dst_em)
        extra_records.append({
            "file": dst_em.name,
            "bytes": dst_em.stat().st_size,
            "sha256": sha256_file(dst_em),
        })

    materials = dest_sub / "materials"
    materials.mkdir(parents=True, exist_ok=True)
    copied = {"master": str(dst_master), "extra_masters": [r["file"] for r in extra_records], "counts": {}}

    # 2. Optional assets: QA images, scripts, SRT, voice, BGM, keyframes, clips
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
            n_qa += 1
        copied["counts"]["qa_images"] = n_qa

    if review_dirs:
        qa_dst = dest_sub / "qa"
        qa_dst.mkdir(parents=True, exist_ok=True)
        n_files = 0
        for edition in [master, *(Path(p) for p in (args.extra_masters or []))]:
            for source in review_dirs:
                index = source / f"{edition.stem}_cuts.json"
                if index.is_file():
                    movie = index.with_suffix(".mp4")
                    for p in (index, movie):
                        if p.is_file():
                            shutil.copy2(p, qa_dst / p.name)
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
        copied["counts"]["keyframes"] = copy_tree_clean(Path(args.keyframes_dir), materials / "keyframes", {".jpg", ".jpeg", ".png"})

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
    (dest_sub / "delivery_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "staged", **receipt}, ensure_ascii=False, indent=2))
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
    if pk_covers or not args.allow_no_publish_kit:
        try:
            staged = json.loads(stage_receipt.read_text(encoding="utf-8")) if stage_receipt.is_file() else {}
            check_cover_copy(pk_dir, staged.get("cover_sha256"))
        except (ValueError, OSError) as exc:
            print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
            return 2
    pub_dir.mkdir(parents=True, exist_ok=True)
    if dst_sub.exists():
        if not args.force:
            print(json.dumps({
                "status": "error",
                "message": f"Publish folder already exists: {dst_sub}. Re-run with --force only if replacing it is intended.",
            }, ensure_ascii=False))
            return 2
        shutil.rmtree(dst_sub)

    # SMB-safe move: copytree -> verify file list/sizes + master sha256 -> only then remove source
    shutil.copytree(src_sub, dst_sub)

    def _tree(d: Path) -> dict[str, int]:
        return {p.relative_to(d).as_posix(): p.stat().st_size for p in d.rglob("*") if p.is_file()}

    problems: list[str] = []
    if _tree(src_sub) != _tree(dst_sub):
        problems.append("file list or sizes differ after copy")
    rec_p = dst_sub / "delivery_receipt.json"
    if rec_p.is_file():
        rec_chk = json.loads(rec_p.read_text(encoding="utf-8"))
        if rec_chk.get("cover_sha256"):
            try:
                check_cover_copy(dst_sub / "publish_kit", rec_chk["cover_sha256"])
            except (ValueError, OSError) as exc:
                problems.append(str(exc))
        m_name, m_sha = rec_chk.get("master_file"), rec_chk.get("master_sha256")
        if m_name and m_sha:
            m_path = dst_sub / m_name
            if not m_path.is_file() or sha256_file(m_path) != m_sha:
                problems.append(f"master sha256 mismatch for {m_name}")
        for em in (rec_chk.get("extra_masters") or []):
            en, es = em.get("file"), em.get("sha256")
            if en and es:
                ep = dst_sub / en
                if not ep.is_file() or sha256_file(ep) != es:
                    problems.append(f"extra master sha256 mismatch for {en}")
    if problems:
        shutil.rmtree(dst_sub, ignore_errors=True)
        print(json.dumps({
            "status": "error",
            "message": "Copy verification failed; source left untouched in review dir",
            "problems": problems,
        }, ensure_ascii=False, indent=2))
        return 3

    if rec_p.is_file():
        rec = json.loads(rec_p.read_text(encoding="utf-8"))
        rec["stage"] = "ready_to_publish"
        rec["approved_at_utc"] = datetime.now(timezone.utc).isoformat()
        rec["destination_dir"] = str(dst_sub)
        rec_p.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

    shutil.rmtree(src_sub)
    print(json.dumps({
        "status": "approved_moved",
        "slug": args.slug,
        "from": str(src_sub),
        "to": str(dst_sub),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    storage = resolve_storage()
    rev_dir, pub_dir, arc_dir = (storage[key] for key in ("review_dir", "publish_dir", "archive_dir"))
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = _read_published_index(idx_path)

    def _list(d: Path | None) -> list[str]:
        if d is None or not d.is_dir():
            return []
        return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith("."))

    print(json.dumps({
        **status_paths(storage),
        "review_dir_accessible": bool(rev_dir and rev_dir.is_dir()),
        "publish_dir_accessible": bool(pub_dir and pub_dir.is_dir()),
        "archive_dir_accessible": bool(arc_dir and arc_dir.is_dir()),
        "published_index_path": str(idx_path) if idx_path else None,
        "published_index_exists": bool(idx_path and idx_path.is_file()),
        "published_index_count": len(idx_rows),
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
    p_st.set_defaults(func=cmd_stage)

    p_ap = sub.add_parser("approve", help="Move approved <slug>/ from $POETRY_VIDEO_REVIEW_DIR to $POETRY_VIDEO_PUBLISH_DIR")
    p_ap.add_argument("--slug", required=True)
    p_ap.add_argument("--force", action="store_true", help="Replace an existing publish folder with the same slug")
    p_ap.add_argument("--allow-no-publish-kit", action="store_true", help="Bypass mandatory publish_kit check (explicit user override only)")
    p_ap.set_defaults(func=cmd_approve)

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
