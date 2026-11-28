#!/usr/bin/env python3
"""Environment-variable driven pre-publish inspection, published-poem index, & verified archive manager.

NEVER hardcodes local or NAS paths. Configure destinations via environment variables:
  - POETRY_VIDEO_PUBLISH_DIR  : Directory for approved episodes awaiting publication (<slug>/)
  - POETRY_VIDEO_ARCHIVE_DIR  : Directory for user-confirmed published episodes (<slug>/) & index
  - POETRY_VIDEO_DELIVERY_ROOT: Optional fallback root (<root>/待发布 and <root>/已发布)
  - POETRY_VIDEO_REVIEW_DIR   : Optional read-only display in `status` & `check-duplicate` (<root>/待评审)

If POETRY_VIDEO_ARCHIVE_DIR and POETRY_VIDEO_DELIVERY_ROOT are unset, and POETRY_VIDEO_PUBLISH_DIR
ends with `待发布`, archive_dir falls back cleanly to its sibling `<parent>/已发布`.

Published index file: `<POETRY_VIDEO_ARCHIVE_DIR>/已发布诗词索引.md`
  Records every published poem's `作者` + `诗词题目` (plus slug, editions, date, platforms).
  Automatically updated on `archive`; also managed via `init-index`, `index-add`, `check-duplicate`.

Subcommands:
  status          Show configured directories, index status, and pending/archived episode queues
  inspect         Inspect an episode's master videos, covers, publish_copy.md, and SHA-256 hashes
  archive         Copy + read-back SHA-256 verify + move confirmed published edition(s) or full episode
                  from `待发布/<slug>/` into `已发布/<slug>/` and update `已发布诗词索引.md`
  verify          Verify files inside `待发布/<slug>/` or `已发布/<slug>/` against recorded receipt hashes
  init-index      Create `<archive_dir>/已发布诗词索引.md` if missing and sync any archived folders
  index-add       Manually add/update an entry (`作者` + `诗词题目`) in `已发布诗词索引.md`
  check-duplicate Check `已发布诗词索引.md` + `已发布`/`待发布`/`待评审` folders to prevent duplicates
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
from typing import Any

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
PUBLISHED_INDEX_FILENAME = "已发布诗词索引.md"
INDEX_HEADERS = ["作者", "诗词题目", "剧集编号", "已发布版本", "发布日期", "平台"]

_STRIP_WRAP_RE = re.compile(r"[\s《》〈〉「」『』“”\"'‘’【】\[\]()（）]+")
_DYNASTY_PREFIX_RE = re.compile(
    r"^(?:先秦|汉|两汉|魏晋|南北朝|晋|隋|唐|初唐|盛唐|中唐|晚唐|五代|宋|北宋|南宋|辽|金|元|明|清|近代)[·•・\s]+"
)
_TITLE_SPLIT_RE = re.compile(r"[·•・:：—\-－]+")
_EP_PREFIX_RE = re.compile(r"^EP\d+[_\-\s]+", re.IGNORECASE)

EDITION_LABELS = {
    "appreciation": "赏析版",
    "recitation": "朗诵版",
}


def resolve_dirs() -> dict[str, Any]:
    root_env = (os.environ.get("POETRY_VIDEO_DELIVERY_ROOT") or "").strip()
    rev_env = (os.environ.get("POETRY_VIDEO_REVIEW_DIR") or "").strip()
    pub_env = (os.environ.get("POETRY_VIDEO_PUBLISH_DIR") or "").strip()
    arc_env = (os.environ.get("POETRY_VIDEO_ARCHIVE_DIR") or "").strip()

    rev = Path(rev_env) if rev_env else (Path(root_env) / "待评审" if root_env else None)
    pub = Path(pub_env) if pub_env else (Path(root_env) / "待发布" if root_env else None)

    arc_source = "unset"
    if arc_env:
        arc = Path(arc_env)
        arc_source = "POETRY_VIDEO_ARCHIVE_DIR"
    elif root_env:
        arc = Path(root_env) / "已发布"
        arc_source = "POETRY_VIDEO_DELIVERY_ROOT"
    elif pub is not None and pub.name == "待发布":
        arc = pub.parent / "已发布"
        arc_source = "inferred_sibling_of_publish_dir"
    else:
        arc = None

    return {
        "review_dir": rev,
        "publish_dir": pub,
        "archive_dir": arc,
        "archive_dir_source": arc_source,
    }


def norm_author(author: str) -> str:
    s = _STRIP_WRAP_RE.sub("", (author or "").strip())
    s = _DYNASTY_PREFIX_RE.sub("", s)
    return s.lower()


def split_poem_title(title: str) -> tuple[str, str, str]:
    """Return (normalized_full, normalized_base, normalized_subtitle)."""
    raw = (title or "").strip()
    parts = [p for p in _TITLE_SPLIT_RE.split(raw) if p.strip()]
    cleaned = [_STRIP_WRAP_RE.sub("", p).lower() for p in parts]
    cleaned = [c for c in cleaned if c]
    if not cleaned:
        return ("", "", "")
    full = "".join(cleaned)
    base = cleaned[0]
    sub = "".join(cleaned[1:]) if len(cleaned) > 1 else ""
    return (full, base, sub)


def parse_slug_author_title(slug: str) -> tuple[str, str]:
    """Parse `<EPXX>_<作者>_<诗词题目...>` into (author, poem_title)."""
    core = _EP_PREFIX_RE.sub("", (slug or "").strip())
    parts = [p.strip() for p in core.split("_") if p.strip()]
    if len(parts) >= 2:
        author = parts[0]
        poem_title = "·".join(parts[1:])
        return (author, poem_title)
    return ("", core)


def match_poem(
    cand_author: str,
    cand_title: str,
    rec_author: str,
    rec_title: str,
) -> str | None:
    """Return 'exact', 'likely', 'same_cipai_warning', or None."""
    ca, ra = norm_author(cand_author), norm_author(rec_author)
    if ca and ra and ca != ra:
        return None
    cf, cb, cs = split_poem_title(cand_title)
    rf, rb, rs = split_poem_title(rec_title)
    if not cf or not rf:
        return None
    if cf == rf:
        return "exact"
    if cb == rb:
        # If both specify distinct subtitles (e.g. 江城子·密州出猎 vs 江城子·记梦), warn instead of hard duplicate
        if cs and rs and cs != rs:
            return "same_cipai_warning"
        return "likely"
    return None


def _escape_cell(value: str) -> str:
    return (value or "").replace("|", "｜").replace("\r", " ").replace("\n", " ").strip()


def read_published_index(index_path: Path) -> list[dict[str, str]]:
    """Parse Markdown table rows from 已发布诗词索引.md (tolerates 2..6 columns)."""
    if not index_path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw_line in index_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        # Skip header and separator rows
        if cells[0] == "作者" and cells[1] in ("诗词题目", "题目", "诗题"):
            continue
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
            continue
        author = cells[0]
        title = cells[1]
        if not author and not title:
            continue
        rows.append({
            "author": author,
            "poem_title": title,
            "slug": cells[2] if len(cells) > 2 else "",
            "editions": cells[3] if len(cells) > 3 else "",
            "published_at": cells[4] if len(cells) > 4 else "",
            "platforms": cells[5] if len(cells) > 5 else "",
        })
    return rows


def write_published_index(index_path: Path, rows: list[dict[str, str]]) -> None:
    """Atomically write 已发布诗词索引.md (SMB-safe temp write + fsync + replace)."""
    index_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 已发布古诗词索引",
        "",
        "> 本文件位于已发布归档目录（`$POETRY_VIDEO_ARCHIVE_DIR`），用于记录已发布的古诗词（作者 + 诗词题目）。",
        "> 每次创作新剧集前须先检索本表（同时核对 `待评审` / `待发布` 目录），避免重复选篇；归档新剧集时由 `archive_episode.py` 自动更新。",
        "",
        "| " + " | ".join(INDEX_HEADERS) + " |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        vals = [
            _escape_cell(r.get("author", "")),
            _escape_cell(r.get("poem_title", "")),
            _escape_cell(r.get("slug", "")),
            _escape_cell(r.get("editions", "")),
            _escape_cell(r.get("published_at", "")),
            _escape_cell(r.get("platforms", "")),
        ]
        lines.append("| " + " | ".join(vals) + " |")
    content = "\n".join(lines) + "\n"

    tmp = index_path.parent / f".{index_path.name}.{os.getpid()}.tmp"
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, index_path)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def _merge_csv(old: str, new_items: list[str], sep: str = "、") -> str:
    seen: list[str] = []
    for part in re.split(r"[、,，/\s]+", old or ""):
        p = part.strip()
        if p and p not in seen:
            seen.append(p)
    for item in new_items:
        p = (item or "").strip()
        if p and p not in seen:
            seen.append(p)
    return sep.join(seen)


def upsert_published_index(
    archive_dir: Path,
    *,
    author: str,
    poem_title: str,
    slug: str = "",
    editions: list[str] | None = None,
    published_at: str = "",
    platforms: list[str] | None = None,
) -> dict[str, Any]:
    index_path = archive_dir / PUBLISHED_INDEX_FILENAME
    rows = read_published_index(index_path)

    ed_labels = [EDITION_LABELS.get(e, e) for e in (editions or []) if e]
    plat_list = [p for p in (platforms or []) if p]
    pub_date = (published_at or "").strip() or datetime.now().strftime("%Y-%m-%d")

    matched_idx: int | None = None
    for idx, row in enumerate(rows):
        if slug and row.get("slug") and row["slug"] == slug:
            matched_idx = idx
            break
        m = match_poem(author, poem_title, row.get("author", ""), row.get("poem_title", ""))
        if m in ("exact", "likely"):
            matched_idx = idx
            break

    if matched_idx is not None:
        cur = rows[matched_idx]
        cur["author"] = author or cur.get("author", "")
        cur["poem_title"] = poem_title or cur.get("poem_title", "")
        if slug:
            cur["slug"] = slug
        cur["editions"] = _merge_csv(cur.get("editions", ""), ed_labels)
        cur["published_at"] = cur.get("published_at") or pub_date
        cur["platforms"] = _merge_csv(cur.get("platforms", ""), plat_list)
        action = "updated"
        entry = cur
    else:
        entry = {
            "author": author,
            "poem_title": poem_title,
            "slug": slug,
            "editions": _merge_csv("", ed_labels),
            "published_at": pub_date,
            "platforms": _merge_csv("", plat_list),
        }
        rows.append(entry)
        action = "added"

    write_published_index(index_path, rows)
    return {
        "index_path": str(index_path),
        "action": action,
        "entry": entry,
        "total_indexed": len(rows),
    }


def file_identity(path: Path) -> tuple[int, int, int, int]:
    st = path.stat()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_edition(filename: str) -> str:
    if "朗诵版" in filename:
        return "recitation"
    if "赏析版" in filename:
        return "appreciation"
    if filename.lower().endswith("_master.mp4"):
        return "appreciation"
    return "other"


def classify_cover(filename: str) -> str:
    low = filename.lower()
    if "4x3" in low or "4_3" in low or "xiaohongshu" in low:
        return "4:3_xiaohongshu"
    if "3x4" in low or "3_4" in low or "vertical" in low:
        return "3:4_douyin_mobile"
    if "16x9" in low or "16_9" in low:
        return "16:9_landscape"
    return "other"


def list_masters(ep_dir: Path) -> list[dict[str, Any]]:
    if not ep_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(ep_dir.iterdir()):
        if p.is_file() and p.suffix.lower() == ".mp4":
            out.append({
                "file": p.name,
                "edition": classify_edition(p.name),
                "bytes": p.stat().st_size,
                "full_path": str(p),
            })
    return out


def verified_copy_file(src: Path, dst: Path, *, force: bool = False) -> dict[str, Any]:
    """Cross-volume & SMB-safe copy via sibling .part file + full read-back SHA-256 verification."""
    if not src.is_file():
        raise FileNotFoundError(f"Source file not found: {src}")
    src_id = file_identity(src)
    src_size = src.stat().st_size
    src_sha = sha256_file(src)

    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        if not dst.is_file():
            raise RuntimeError(f"Destination exists and is not a file: {dst}")
        dst_existing_sha = sha256_file(dst)
        if dst_existing_sha == src_sha and dst.stat().st_size == src_size:
            if file_identity(src) != src_id:
                raise RuntimeError(f"Source changed during verification: {src}")
            return {
                "file": dst.name,
                "bytes": src_size,
                "sha256": src_sha,
                "destination": str(dst),
                "action": "already_identical",
                "src_identity": src_id,
            }
        if not force:
            raise FileExistsError(
                f"Destination already exists with different content: {dst}. "
                "Re-run with --force only if replacing an existing archived file is explicitly intended."
            )

    part = dst.parent / f".{dst.name}.{os.getpid()}.part"
    try:
        with src.open("rb") as fsrc, part.open("wb") as fdst:
            shutil.copyfileobj(fsrc, fdst, length=1 << 20)
            fdst.flush()
            os.fsync(fdst.fileno())
        shutil.copystat(src, part)

        part_size = part.stat().st_size
        part_sha = sha256_file(part)
        if part_size != src_size or part_sha != src_sha:
            raise RuntimeError(
                f"Copy integrity mismatch for {dst.name}: "
                f"expected ({src_size}, {src_sha}), got ({part_size}, {part_sha})"
            )
        if file_identity(src) != src_id:
            raise RuntimeError(f"Source file changed while copying: {src}")

        os.replace(part, dst)
        final_size = dst.stat().st_size
        final_sha = sha256_file(dst)
        if final_size != src_size or final_sha != src_sha:
            raise RuntimeError(f"Post-rename verification failed for {dst}")
    except Exception:
        if part.exists():
            try:
                part.unlink()
            except OSError:
                pass
        raise

    return {
        "file": dst.name,
        "bytes": src_size,
        "sha256": src_sha,
        "destination": str(dst),
        "action": "copied_verified",
        "src_identity": src_id,
    }


def verified_copy_tree(src_dir: Path, dst_dir: Path, *, force: bool = False, hash_exts: set[str] | None = None) -> list[dict[str, Any]]:
    """Copy a directory tree file-by-file using verified_copy_file; never overwrites conflicts unless force."""
    if not src_dir.is_dir():
        return []
    records: list[dict[str, Any]] = []
    for p in sorted(src_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src_dir)
        rec = verified_copy_file(p, dst_dir / rel, force=force)
        entry: dict[str, Any] = {
            "relative_path": rel.as_posix(),
            "bytes": rec["bytes"],
            "action": rec["action"],
        }
        if hash_exts is None or p.suffix.lower() in hash_exts:
            entry["sha256"] = rec["sha256"]
        records.append(entry)
    return records


def load_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def check_receipt_hashes(ep_dir: Path, masters_with_sha: dict[str, str]) -> list[str]:
    issues: list[str] = []
    rec = load_json_if_exists(ep_dir / "delivery_receipt.json")
    if rec:
        m_name, m_sha = rec.get("master_file"), rec.get("master_sha256")
        if m_name and m_sha and m_name in masters_with_sha and masters_with_sha[m_name] != m_sha:
            issues.append(f"delivery_receipt.json sha256 mismatch for {m_name}")
        for em in (rec.get("extra_masters") or []):
            en, es = em.get("file"), em.get("sha256")
            if en and es and en in masters_with_sha and masters_with_sha[en] != es:
                issues.append(f"delivery_receipt.json sha256 mismatch for {en}")
    arc = load_json_if_exists(ep_dir / "archive_receipt.json")
    if arc:
        for item in (arc.get("archived_masters") or []):
            fn, fsha = item.get("file"), item.get("sha256")
            if fn and fsha:
                fp = ep_dir / fn
                if not fp.is_file():
                    issues.append(f"archive_receipt.json missing archived master {fn}")
                elif masters_with_sha.get(fn) != fsha:
                    issues.append(f"archive_receipt.json sha256 mismatch for {fn}")
    return issues


def cmd_status(_args: argparse.Namespace) -> int:
    dirs = resolve_dirs()

    def _queue(d: Path | None) -> list[dict[str, Any]]:
        if d is None or not d.is_dir():
            return []
        items: list[dict[str, Any]] = []
        for sub in sorted(d.iterdir()):
            if not sub.is_dir():
                continue
            masters = list_masters(sub)
            items.append({
                "slug": sub.name,
                "masters": [{"file": m["file"], "edition": m["edition"], "bytes": m["bytes"]} for m in masters],
                "has_publish_kit": (sub / "publish_kit").is_dir(),
            })
        return items

    arc_dir: Path | None = dirs["archive_dir"]
    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = read_published_index(idx_path) if idx_path is not None else []

    out = {
        "POETRY_VIDEO_REVIEW_DIR": str(dirs["review_dir"]) if dirs["review_dir"] else None,
        "POETRY_VIDEO_PUBLISH_DIR": str(dirs["publish_dir"]) if dirs["publish_dir"] else None,
        "POETRY_VIDEO_ARCHIVE_DIR": str(arc_dir) if arc_dir else None,
        "archive_dir_source": dirs["archive_dir_source"],
        "publish_dir_accessible": bool(dirs["publish_dir"] and dirs["publish_dir"].is_dir()),
        "archive_dir_accessible": bool(arc_dir and arc_dir.is_dir()),
        "published_index_path": str(idx_path) if idx_path else None,
        "published_index_exists": bool(idx_path and idx_path.is_file()),
        "published_index_count": len(idx_rows),
        "pending_publish": _queue(dirs["publish_dir"]),
        "archived_published": _queue(arc_dir),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_init_index(_args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    arc_dir: Path | None = dirs["archive_dir"]
    if arc_dir is None:
        print(json.dumps({
            "status": "error",
            "message": "Archive directory not configured (set POETRY_VIDEO_ARCHIVE_DIR, POETRY_VIDEO_DELIVERY_ROOT, or POETRY_VIDEO_PUBLISH_DIR ending in 待发布).",
        }, ensure_ascii=False))
        return 2

    arc_dir.mkdir(parents=True, exist_ok=True)
    index_path = arc_dir / PUBLISHED_INDEX_FILENAME
    existed = index_path.is_file()
    rows = read_published_index(index_path)

    synced: list[str] = []
    for sub in sorted(arc_dir.iterdir()):
        if not sub.is_dir() or sub.name.startswith("."):
            continue
        author, poem_title = parse_slug_author_title(sub.name)
        if not poem_title:
            continue
        already = any(
            (r.get("slug") == sub.name) or (match_poem(author, poem_title, r.get("author", ""), r.get("poem_title", "")) in ("exact", "likely"))
            for r in rows
        )
        if not already:
            masters = list_masters(sub)
            ed_labels = [EDITION_LABELS.get(m["edition"], m["edition"]) for m in masters]
            arc_rec = load_json_if_exists(sub / "archive_receipt.json") or {}
            pub_date = ""
            platforms: list[str] = []
            for am in (arc_rec.get("archived_masters") or []):
                if am.get("published_at") and not pub_date:
                    pub_date = str(am["published_at"])
                platforms.extend(am.get("platforms") or [])
            rows.append({
                "author": author,
                "poem_title": poem_title,
                "slug": sub.name,
                "editions": _merge_csv("", ed_labels),
                "published_at": pub_date,
                "platforms": _merge_csv("", platforms),
            })
            synced.append(sub.name)

    if not existed or synced:
        write_published_index(index_path, rows)

    print(json.dumps({
        "status": "created" if not existed else ("synced" if synced else "exists"),
        "index_path": str(index_path),
        "synced_folders": synced,
        "total_indexed": len(rows),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_index_add(args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    arc_dir: Path | None = dirs["archive_dir"]
    if arc_dir is None:
        print(json.dumps({"status": "error", "message": "Archive directory not configured"}, ensure_ascii=False))
        return 2

    res = upsert_published_index(
        arc_dir,
        author=args.author.strip(),
        poem_title=args.poem_title.strip(),
        slug=(args.slug or "").strip(),
        editions=args.edition or ["赏析版"],
        published_at=(args.published_at or "").strip(),
        platforms=args.platforms or [],
    )
    print(json.dumps({"status": "ok", **res}, ensure_ascii=False, indent=2))
    return 0


def cmd_check_duplicate(args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    arc_dir: Path | None = dirs["archive_dir"]
    pub_dir: Path | None = dirs["publish_dir"]
    rev_dir: Path | None = dirs["review_dir"]

    idx_path = (arc_dir / PUBLISHED_INDEX_FILENAME) if arc_dir is not None else None
    idx_rows = read_published_index(idx_path) if idx_path is not None else []

    def _scan_dir(d: Path | None, label: str) -> list[dict[str, str]]:
        if d is None or not d.is_dir():
            return []
        found: list[dict[str, str]] = []
        for sub in sorted(d.iterdir()):
            if not sub.is_dir() or sub.name.startswith("."):
                continue
            a, t = parse_slug_author_title(sub.name)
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

    matches: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def _check(entry: dict[str, str], source: str) -> None:
        if query:
            q = _STRIP_WRAP_RE.sub("", query).lower()
            blob = _STRIP_WRAP_RE.sub("", f"{entry.get('author', '')}{entry.get('poem_title', '')}{entry.get('slug', '')}").lower()
            if q and q in blob:
                matches.append({"source": source, "match_type": "query", **entry})
            return
        m = match_poem(cand_author, cand_title, entry.get("author", ""), entry.get("poem_title", ""))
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


def cmd_inspect(args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    base = dirs["publish_dir"] if args.source == "publish" else dirs["archive_dir"]
    if base is None:
        print(json.dumps({"status": "error", "message": f"Directory for source='{args.source}' is not configured"}, ensure_ascii=False))
        return 2
    ep_dir = base / args.slug
    if not ep_dir.is_dir():
        print(json.dumps({"status": "error", "message": f"Episode directory not found: {ep_dir}"}, ensure_ascii=False))
        return 2

    masters: list[dict[str, Any]] = []
    masters_sha: dict[str, str] = {}
    for m in list_masters(ep_dir):
        if args.file and m["file"] != args.file:
            continue
        p = Path(m["full_path"])
        sha = sha256_file(p)
        masters_sha[m["file"]] = sha
        masters.append({
            **m,
            "directory": str(ep_dir),
            "sha256": sha,
        })

    pk_dir = ep_dir / "publish_kit"
    covers: list[dict[str, Any]] = []
    if pk_dir.is_dir():
        for p in sorted(pk_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                covers.append({
                    "file": p.name,
                    "role": classify_cover(p.name),
                    "directory": str(pk_dir),
                    "full_path": str(p),
                    "bytes": p.stat().st_size,
                    "sha256": sha256_file(p),
                })

    issues = check_receipt_hashes(ep_dir, masters_sha)
    parsed_author, parsed_title = parse_slug_author_title(args.slug)
    out = {
        "status": "ok" if not issues else "warning",
        "source": args.source,
        "slug": args.slug,
        "parsed_poem": {"author": parsed_author, "poem_title": parsed_title},
        "episode_dir": str(ep_dir),
        "masters": masters,
        "publish_kit_dir": str(pk_dir) if pk_dir.is_dir() else None,
        "publish_copy_present": (pk_dir / "publish_copy.md").is_file(),
        "covers": covers,
        "receipt_issues": issues,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


def _select_target_masters(ep_dir: Path, edition: str, exact_file: str | None) -> list[dict[str, Any]]:
    all_masters = list_masters(ep_dir)
    if not all_masters:
        raise RuntimeError(f"No .mp4 master files found in {ep_dir}")
    if exact_file:
        matched = [m for m in all_masters if m["file"] == exact_file]
        if not matched:
            raise FileNotFoundError(f"Specified file not found in {ep_dir}: {exact_file}")
        return matched
    if edition == "all":
        return all_masters
    matched = [m for m in all_masters if m["edition"] == edition]
    if not matched:
        raise RuntimeError(
            f"No master matching edition='{edition}' in {ep_dir}. "
            f"Available: {[m['file'] for m in all_masters]}"
        )
    if len(matched) > 1:
        raise RuntimeError(
            f"Multiple masters match edition='{edition}' in {ep_dir}: {[m['file'] for m in matched]}. "
            "Pass --file <exact_filename> to choose unambiguously."
        )
    return matched


def _update_archive_receipt(
    dst_ep: Path,
    *,
    slug: str,
    stage: str,
    newly_archived: list[dict[str, Any]],
    pending_files: list[str],
    args: argparse.Namespace,
) -> Path:
    rec_path = dst_ep / "archive_receipt.json"
    existing = load_json_if_exists(rec_path) or {
        "schema_version": 1,
        "slug": slug,
        "archived_masters": [],
        "events": [],
    }
    by_file = {item["file"]: item for item in existing.get("archived_masters", []) if "file" in item}
    now_utc = datetime.now(timezone.utc).isoformat()
    for item in newly_archived:
        by_file[item["file"]] = {
            "file": item["file"],
            "edition": item["edition"],
            "bytes": item["bytes"],
            "sha256": item["sha256"],
            "archived_at_utc": now_utc,
            "platforms": args.platforms or [],
            "work_id": args.work_id,
            "work_url": args.work_url,
            "published_at": args.published_at,
            "note": args.note,
        }
    existing["stage"] = stage
    existing["updated_at_utc"] = now_utc
    existing["destination_dir"] = str(dst_ep)
    existing["archived_masters"] = [by_file[k] for k in sorted(by_file)]
    existing["pending_masters_in_publish_dir"] = pending_files
    existing["events"].append({
        "at_utc": now_utc,
        "edition_arg": args.edition,
        "files": [item["file"] for item in newly_archived],
        "stage": stage,
        "platforms": args.platforms or [],
    })
    rec_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    return rec_path


def cmd_archive(args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    pub_dir: Path | None = dirs["publish_dir"]
    arc_dir: Path | None = dirs["archive_dir"]
    if pub_dir is None or arc_dir is None:
        print(json.dumps({
            "status": "error",
            "message": (
                "Both publish and archive directories must be resolvable via "
                "POETRY_VIDEO_PUBLISH_DIR / POETRY_VIDEO_ARCHIVE_DIR / POETRY_VIDEO_DELIVERY_ROOT."
            ),
        }, ensure_ascii=False))
        return 2

    src_ep = pub_dir / args.slug
    if not src_ep.is_dir():
        print(json.dumps({"status": "error", "message": f"Pending publish folder not found: {src_ep}"}, ensure_ascii=False))
        return 2

    try:
        targets = _select_target_masters(src_ep, args.edition, args.file)
    except Exception as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 2

    all_src_masters = list_masters(src_ep)
    target_names = {t["file"] for t in targets}
    remaining_masters = [m["file"] for m in all_src_masters if m["file"] not in target_names]
    full_move = (args.edition == "all") or (len(remaining_masters) == 0)
    dst_ep = arc_dir / args.slug

    parsed_author, parsed_title = parse_slug_author_title(args.slug)
    idx_author = (args.author or parsed_author).strip()
    idx_title = (args.poem_title or parsed_title).strip()

    if args.dry_run:
        print(json.dumps({
            "status": "dry_run",
            "slug": args.slug,
            "mode": "full_episode_archive" if full_move else "single_edition_archive",
            "from": str(src_ep),
            "to": str(dst_ep),
            "target_masters": [t["file"] for t in targets],
            "remaining_masters_in_publish_dir": remaining_masters,
            "index_entry_preview": {"author": idx_author, "poem_title": idx_title, "index_path": str(arc_dir / PUBLISHED_INDEX_FILENAME)},
        }, ensure_ascii=False, indent=2))
        return 0

    try:
        arc_dir.mkdir(parents=True, exist_ok=True)
        dst_ep.mkdir(parents=True, exist_ok=True)

        # 1. Verified copy of target master MP4(s)
        archived_records: list[dict[str, Any]] = []
        src_identities: dict[Path, tuple[int, int, int, int]] = {}
        for t in targets:
            src_file = Path(t["full_path"])
            rec = verified_copy_file(src_file, dst_ep / src_file.name, force=args.force)
            src_identities[src_file] = rec["src_identity"]
            archived_records.append({
                "file": t["file"],
                "edition": t["edition"],
                "bytes": rec["bytes"],
                "sha256": rec["sha256"],
                "action": rec["action"],
            })

        # 2. Copy companion assets
        companion_summary: dict[str, int] = {}
        if full_move:
            for item in sorted(src_ep.iterdir()):
                if item.is_file():
                    if item.name in target_names:
                        continue
                    verified_copy_file(item, dst_ep / item.name, force=args.force)
                    companion_summary["root_files"] = companion_summary.get("root_files", 0) + 1
                elif item.is_dir():
                    copied = verified_copy_tree(item, dst_ep / item.name, force=args.force, hash_exts=IMAGE_EXTS | {".mp4"})
                    companion_summary[item.name] = len(copied)
        else:
            pk_src = src_ep / "publish_kit"
            if pk_src.is_dir():
                copied = verified_copy_tree(pk_src, dst_ep / "publish_kit", force=args.force, hash_exts=IMAGE_EXTS)
                companion_summary["publish_kit"] = len(copied)
            dr_src = src_ep / "delivery_receipt.json"
            if dr_src.is_file():
                verified_copy_file(dr_src, dst_ep / "delivery_receipt.json", force=args.force)
                companion_summary["delivery_receipt"] = 1

        # 3. Re-verify destination masters & unchanged source identities BEFORE any deletion
        for rec in archived_records:
            dst_m = dst_ep / rec["file"]
            if not dst_m.is_file() or dst_m.stat().st_size != rec["bytes"] or sha256_file(dst_m) != rec["sha256"]:
                raise RuntimeError(f"Final read-back verification failed for archived master: {dst_m}")
            src_m = src_ep / rec["file"]
            if file_identity(src_m) != src_identities[src_m]:
                raise RuntimeError(f"Source file changed before removal; leaving source untouched: {src_m}")

        stage = "archived_published" if full_move else "partially_archived"
        _update_archive_receipt(
            dst_ep,
            slug=args.slug,
            stage=stage,
            newly_archived=archived_records,
            pending_files=[] if full_move else remaining_masters,
            args=args,
        )

        if full_move:
            dr_dst = dst_ep / "delivery_receipt.json"
            if dr_dst.is_file():
                dr = json.loads(dr_dst.read_text(encoding="utf-8"))
                dr["stage"] = "archived_published"
                dr["archived_at_utc"] = datetime.now(timezone.utc).isoformat()
                dr["destination_dir"] = str(dst_ep)
                dr_dst.write_text(json.dumps(dr, ensure_ascii=False, indent=2), encoding="utf-8")
            shutil.rmtree(src_ep)
        else:
            for rec in archived_records:
                (src_ep / rec["file"]).unlink()

        # 4. Update <archive_dir>/已发布诗词索引.md automatically
        index_update = upsert_published_index(
            arc_dir,
            author=idx_author,
            poem_title=idx_title,
            slug=args.slug,
            editions=[r["edition"] for r in archived_records],
            published_at=args.published_at or "",
            platforms=args.platforms or [],
        )

    except Exception as exc:
        print(json.dumps({
            "status": "error",
            "message": f"Archive aborted; source left untouched in {src_ep}: {exc}",
        }, ensure_ascii=False, indent=2))
        return 3

    print(json.dumps({
        "status": stage,
        "slug": args.slug,
        "from": str(src_ep),
        "to": str(dst_ep),
        "archived_masters": archived_records,
        "companion_counts": companion_summary,
        "remaining_masters_in_publish_dir": [] if full_move else remaining_masters,
        "published_index": index_update,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    dirs = resolve_dirs()
    base = dirs["archive_dir"] if args.source == "archive" else dirs["publish_dir"]
    if base is None:
        print(json.dumps({"status": "error", "message": f"Directory for source='{args.source}' is not configured"}, ensure_ascii=False))
        return 2
    ep_dir = base / args.slug
    if not ep_dir.is_dir():
        print(json.dumps({"status": "error", "message": f"Episode folder not found: {ep_dir}"}, ensure_ascii=False))
        return 2

    masters = list_masters(ep_dir)
    masters_sha: dict[str, str] = {}
    verified_masters: list[dict[str, Any]] = []
    for m in masters:
        sha = sha256_file(Path(m["full_path"]))
        masters_sha[m["file"]] = sha
        verified_masters.append({"file": m["file"], "edition": m["edition"], "bytes": m["bytes"], "sha256": sha})

    issues = check_receipt_hashes(ep_dir, masters_sha)
    if args.source == "archive" and not (ep_dir / "archive_receipt.json").is_file():
        issues.append("archive_receipt.json not found in archived episode folder")

    print(json.dumps({
        "status": "passed" if not issues else "failed",
        "source": args.source,
        "slug": args.slug,
        "episode_dir": str(ep_dir),
        "masters": verified_masters,
        "issues": issues,
    }, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_stat = sub.add_parser("status", help="Show env-configured publish/archive dirs, index status, and episode queues")
    p_stat.set_defaults(func=cmd_status)

    p_init = sub.add_parser("init-index", help="Create <archive_dir>/已发布诗词索引.md if missing and sync archived folders")
    p_init.set_defaults(func=cmd_init_index)

    p_add = sub.add_parser("index-add", help="Manually add/update an entry (作者 + 诗词题目) in 已发布诗词索引.md")
    p_add.add_argument("--author", required=True, help="Poet name (e.g. 苏轼)")
    p_add.add_argument("--poem-title", required=True, help="Poem title (e.g. 定风波·莫听穿林打叶声)")
    p_add.add_argument("--slug", default="", help="Optional episode slug (e.g. EPXX_作者_篇名)")
    p_add.add_argument("--edition", nargs="*", default=["赏析版"], help="Published edition label(s)")
    p_add.add_argument("--published-at", default="", help="Publication date (YYYY-MM-DD; defaults to today)")
    p_add.add_argument("--platforms", nargs="*", default=[], help="Published platform names")
    p_add.set_defaults(func=cmd_index_add)

    p_dup = sub.add_parser("check-duplicate", help="Check 已发布诗词索引.md and 已发布/待发布/待评审 folders to prevent duplicates")
    p_dup.add_argument("--author", default="", help="Candidate poet name")
    p_dup.add_argument("--poem-title", default="", help="Candidate poem title")
    p_dup.add_argument("--query", default="", help="Optional free-text search keyword")
    p_dup.add_argument("--list", dest="list_all", action="store_true", help="List all indexed published poems and queued folders")
    p_dup.set_defaults(func=cmd_check_duplicate)

    p_ins = sub.add_parser("inspect", help="Inspect master MP4s, covers, and SHA-256 hashes for an episode")
    p_ins.add_argument("--slug", required=True)
    p_ins.add_argument("--source", choices=["publish", "archive"], default="publish")
    p_ins.add_argument("--file", default=None, help="Optional exact master MP4 filename filter")
    p_ins.set_defaults(func=cmd_inspect)

    p_arc = sub.add_parser("archive", help="Move confirmed published edition(s) or full episode from 待发布 to 已发布")
    p_arc.add_argument("--slug", required=True)
    p_arc.add_argument("--edition", choices=["appreciation", "recitation", "all"], default="appreciation", help="Edition to archive (default: appreciation)")
    p_arc.add_argument("--file", default=None, help="Exact master MP4 filename when multiple versions exist")
    p_arc.add_argument("--author", default=None, help="Override author for 已发布诗词索引.md (default: parsed from slug)")
    p_arc.add_argument("--poem-title", default=None, help="Override poem title for 已发布诗词索引.md (default: parsed from slug)")
    p_arc.add_argument("--platforms", nargs="*", default=[], help="Authorized destinations confirmed published (e.g. douyin xigua toutiao xiaohongshu)")
    p_arc.add_argument("--work-id", default=None, help="User-supplied published work ID (only when user supplies evidence)")
    p_arc.add_argument("--work-url", default=None, help="User-supplied published URL (only when user supplies evidence)")
    p_arc.add_argument("--published-at", default=None, help="User-confirmed local publication date/timestamp")
    p_arc.add_argument("--note", default=None, help="Optional release note")
    p_arc.add_argument("--force", action="store_true", help="Overwrite conflicting files in destination archive folder")
    p_arc.add_argument("--dry-run", action="store_true", help="Preview archive plan without copying or deleting files")
    p_arc.set_defaults(func=cmd_archive)

    p_ver = sub.add_parser("verify", help="Verify stored episode files offline against receipt SHA-256 hashes")
    p_ver.add_argument("--slug", required=True)
    p_ver.add_argument("--source", choices=["archive", "publish"], default="archive")
    p_ver.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
