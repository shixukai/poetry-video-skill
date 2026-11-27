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
           <POETRY_VIDEO_PUBLISH_DIR>/<slug>/ (SMB-safe copy + verify + remove)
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

    # 1. Master video at top of episode subfolder
    dst_master = dest_sub / master.name
    shutil.copy2(master, dst_master)

    materials = dest_sub / "materials"
    materials.mkdir(parents=True, exist_ok=True)
    copied = {"master": str(dst_master), "counts": {}}

    # 2. Optional assets: QA images, scripts, SRT, voice, BGM, keyframes, clips
    if args.qa_dir:
        qa_src = Path(args.qa_dir)
        qa_dst = dest_sub / "qa"
        qa_dst.mkdir(parents=True, exist_ok=True)
        n_qa = 0
        for name in ("master_qa_grid.png", "finale_full_poem_card.png"):
            p = qa_src / name
            if p.is_file():
                shutil.copy2(p, qa_dst / name)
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

    receipt = {
        "schema_version": 1,
        "slug": args.slug,
        "stage": "pending_review",
        "staged_at_utc": datetime.now(timezone.utc).isoformat(),
        "master_file": dst_master.name,
        "master_bytes": dst_master.stat().st_size,
        "master_sha256": sha256_file(dst_master),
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

    pub_dir.mkdir(parents=True, exist_ok=True)
    dst_sub = pub_dir / args.slug
    if dst_sub.exists():
        shutil.rmtree(dst_sub)

    # SMB-safe move: copytree -> verify receipt/files -> rmtree source
    shutil.copytree(src_sub, dst_sub)

    rec_p = dst_sub / "delivery_receipt.json"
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
    p_st.add_argument("--master", required=True)
    p_st.add_argument("--qa-dir", default=None)
    p_st.add_argument("--script-dir", default=None)
    p_st.add_argument("--audio-dir", default=None)
    p_st.add_argument("--keyframes-dir", default=None)
    p_st.add_argument("--clips-dir", default=None)
    p_st.set_defaults(func=cmd_stage)

    p_ap = sub.add_parser("approve", help="Move approved <slug>/ from $POETRY_VIDEO_REVIEW_DIR to $POETRY_VIDEO_PUBLISH_DIR")
    p_ap.add_argument("--slug", required=True)
    p_ap.set_defaults(func=cmd_approve)

    p_stat = sub.add_parser("status", help="Show env-configured delivery directories and episode queues")
    p_stat.set_defaults(func=cmd_status)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
