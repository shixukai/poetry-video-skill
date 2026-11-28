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
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

PUBLISHED_INDEX_FILENAME = "已发布诗词索引.md"
_STRIP_WRAP_RE = re.compile(r"[\s《》〈〉「」『』“”\"'‘’【】\[\]()（）]+")
_DYNASTY_PREFIX_RE = re.compile(
    r"^(?:先秦|汉|两汉|魏晋|南北朝|晋|隋|唐|初唐|盛唐|中唐|晚唐|五代|宋|北宋|南宋|辽|金|元|明|清|近代)[·•・\s]+"
)
_TITLE_SPLIT_RE = re.compile(r"[·•・:：—\-－]+")
_EP_PREFIX_RE = re.compile(r"^EP\d+[_\-\s]+", re.IGNORECASE)


def resolve_dirs() -> tuple[Path | None, Path | None]:
    root_env = (os.environ.get("POETRY_VIDEO_DELIVERY_ROOT") or "").strip()
    rev_env = (os.environ.get("POETRY_VIDEO_REVIEW_DIR") or "").strip()
    pub_env = (os.environ.get("POETRY_VIDEO_PUBLISH_DIR") or "").strip()

    rev = Path(rev_env) if rev_env else (Path(root_env) / "待评审" if root_env else None)
    pub = Path(pub_env) if pub_env else (Path(root_env) / "待发布" if root_env else None)
    return rev, pub


def resolve_archive_dir(pub: Path | None = None) -> Path | None:
    arc_env = (os.environ.get("POETRY_VIDEO_ARCHIVE_DIR") or "").strip()
    root_env = (os.environ.get("POETRY_VIDEO_DELIVERY_ROOT") or "").strip()
    if arc_env:
        return Path(arc_env)
    if root_env:
        return Path(root_env) / "已发布"
    if pub is None:
        _, pub = resolve_dirs()
    if pub is not None and pub.name == "待发布":
        return pub.parent / "已发布"
    return None


def _norm_author(author: str) -> str:
    s = _STRIP_WRAP_RE.sub("", (author or "").strip())
    return _DYNASTY_PREFIX_RE.sub("", s).lower()


def _split_poem_title(title: str) -> tuple[str, str, str]:
    parts = [p for p in _TITLE_SPLIT_RE.split((title or "").strip()) if p.strip()]
    cleaned = [_STRIP_WRAP_RE.sub("", p).lower() for p in parts]
    cleaned = [c for c in cleaned if c]
    if not cleaned:
        return ("", "", "")
    return ("".join(cleaned), cleaned[0], "".join(cleaned[1:]) if len(cleaned) > 1 else "")


def _parse_slug_author_title(slug: str) -> tuple[str, str]:
    core = _EP_PREFIX_RE.sub("", (slug or "").strip())
    parts = [p.strip() for p in core.split("_") if p.strip()]
    if len(parts) >= 2:
        return (parts[0], "·".join(parts[1:]))
    return ("", core)


def _match_poem(cand_author: str, cand_title: str, rec_author: str, rec_title: str) -> str | None:
    ca, ra = _norm_author(cand_author), _norm_author(rec_author)
    if ca and ra and ca != ra:
        return None
    cf, cb, cs = _split_poem_title(cand_title)
    rf, rb, rs = _split_poem_title(rec_title)
    if not cf or not rf:
        return None
    if cf == rf:
        return "exact"
    if cb == rb:
        if cs and rs and cs != rs:
            return "same_cipai_warning"
        return "likely"
    return None


def _read_published_index(index_path: Path | None) -> list[dict[str, str]]:
    if index_path is None or not index_path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw_line in index_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if cells[0] == "作者" and cells[1] in ("诗词题目", "题目", "诗题"):
            continue
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
            continue
        if not cells[0] and not cells[1]:
            continue
        rows.append({
            "author": cells[0],
            "poem_title": cells[1],
            "slug": cells[2] if len(cells) > 2 else "",
            "editions": cells[3] if len(cells) > 3 else "",
            "published_at": cells[4] if len(cells) > 4 else "",
            "platforms": cells[5] if len(cells) > 5 else "",
        })
    return rows


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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

    dest_sub = rev_dir / args.slug
    dest_sub.mkdir(parents=True, exist_ok=True)

    # 1. Master video(s) at top of episode subfolder (Appreciation + Recitation editions)
    dst_master = dest_sub / master.name
    shutil.copy2(master, dst_master)

    extra_records: list[dict[str, object]] = []
    for extra_raw in (args.extra_masters or []):
        em = Path(extra_raw)
        if not em.is_file():
            print(json.dumps({"status": "error", "message": f"Extra master MP4 not found: {em}"}, ensure_ascii=False))
            return 2
        dst_em = dest_sub / em.name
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

    review_dirs = ([Path(args.qa_dir)] if args.qa_dir else []) + [Path(d) for d in args.cut_review_dir]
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
        copied["counts"]["publish_kit"] = copy_tree_clean(
            Path(args.publish_kit_dir),
            dest_sub / "publish_kit",
            {".jpg", ".jpeg", ".png", ".md", ".txt", ".json"},
        )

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

    src_sub = rev_dir / args.slug
    if not src_sub.is_dir():
        print(json.dumps({"status": "error", "message": f"Review folder not found: {src_sub}"}, ensure_ascii=False))
        return 2

    if not args.allow_no_publish_kit:
        pk_dir = src_sub / "publish_kit"
        pk_covers = [p for p in pk_dir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}] if pk_dir.is_dir() else []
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

    pub_dir.mkdir(parents=True, exist_ok=True)
    dst_sub = pub_dir / args.slug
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
    rev_dir, pub_dir = resolve_dirs()
    arc_dir = resolve_archive_dir(pub_dir)
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = _read_published_index(idx_path)

    def _list(d: Path | None) -> list[str]:
        if d is None or not d.is_dir():
            return []
        return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith("."))

    print(json.dumps({
        "POETRY_VIDEO_REVIEW_DIR": str(rev_dir) if rev_dir else None,
        "POETRY_VIDEO_PUBLISH_DIR": str(pub_dir) if pub_dir else None,
        "POETRY_VIDEO_ARCHIVE_DIR": str(arc_dir) if arc_dir else None,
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
    p_st.add_argument("--cut-review-dir", action="append", default=[],
                      help="Additional QA directory for an edition's named cut reel and frame index; repeat as needed")
    p_st.add_argument("--script-dir", default=None)
    p_st.add_argument("--audio-dir", default=None)
    p_st.add_argument("--keyframes-dir", default=None)
    p_st.add_argument("--clips-dir", default=None)
    p_st.add_argument("--publish-kit-dir", default=None, help="Directory containing commercial-safe covers + publish_copy.md")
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
