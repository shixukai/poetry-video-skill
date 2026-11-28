#!/usr/bin/env python3
"""Environment-variable driven episode delivery & approval manager for poetry-video-production.

NEVER hardcodes local or NAS paths. Configure destinations via environment variables:
  - POETRY_VIDEO_REVIEW_DIR   : Directory for rendered episodes awaiting review (creates <slug>/ subfolder)
  - POETRY_VIDEO_PUBLISH_DIR  : Directory for user-approved episodes ready to publish
  - POETRY_VIDEO_DELIVERY_ROOT: Optional fallback root (auto-resolves to <root>/待评审 and <root>/待发布)

Subcommands:
  stage    Copy rendered master MP4, QA contact sheets, script, SRT, audio, keyframes, and clips into
           <POETRY_VIDEO_REVIEW_DIR>/<slug>/
  approve  Move an approved episode subfolder from <POETRY_VIDEO_REVIEW_DIR>/<slug>/ to
           <POETRY_VIDEO_PUBLISH_DIR>/<slug>/ (SMB-safe copy + file/size + master sha256 verify + remove).
           Refuses to overwrite an existing publish folder unless --force is given.
  status   Show currently configured environment variables and staged/approved episode folders
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


def resolve_dirs() -> tuple[Path | None, Path | None]:
    root_env = (os.environ.get("POETRY_VIDEO_DELIVERY_ROOT") or "").strip()
    rev_env = (os.environ.get("POETRY_VIDEO_REVIEW_DIR") or "").strip()
    pub_env = (os.environ.get("POETRY_VIDEO_PUBLISH_DIR") or "").strip()

    rev = Path(rev_env) if rev_env else (Path(root_env) / "待评审" if root_env else None)
    pub = Path(pub_env) if pub_env else (Path(root_env) / "待发布" if root_env else None)
    return rev, pub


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
        if len(pk_covers) < 3 or not pk_copy.is_file():
            print(json.dumps({
                "status": "error",
                "message": (
                    f"Mandatory publish_kit incomplete in {src_sub}: expected >=3 cover images and publish_copy.md "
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
    def _list(d: Path | None) -> list[str]:
        if d is None or not d.is_dir():
            return []
        return sorted(p.name for p in d.iterdir() if p.is_dir())

    print(json.dumps({
        "POETRY_VIDEO_REVIEW_DIR": str(rev_dir) if rev_dir else None,
        "POETRY_VIDEO_PUBLISH_DIR": str(pub_dir) if pub_dir else None,
        "review_dir_accessible": bool(rev_dir and rev_dir.is_dir()),
        "publish_dir_accessible": bool(pub_dir and pub_dir.is_dir()),
        "pending_review": _list(rev_dir),
        "ready_to_publish": _list(pub_dir),
    }, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("stage", help="Stage rendered master + materials into $POETRY_VIDEO_REVIEW_DIR/<slug>/")
    p_st.add_argument("--slug", required=True)
    p_st.add_argument("--master", required=True, help="Primary master MP4 (e.g. <slug>_赏析版_master.mp4)")
    p_st.add_argument("--extra-masters", nargs="*", default=[], help="Additional edition masters (e.g. <slug>_朗诵版_master.mp4)")
    p_st.add_argument("--qa-dir", default=None)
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

    p_stat = sub.add_parser("status", help="Show env-configured delivery directories and episode queues")
    p_stat.set_defaults(func=cmd_status)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
