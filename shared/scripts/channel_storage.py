"""Resolve the channel's storage areas for all three skills."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from typing import Any


ROOT = "POETRY_VIDEO_DELIVERY_ROOT"
ANCHOR_DIR = "POETRY_VIDEO_ANCHOR_DIR"
PREPROCESS_DIR = "POETRY_VIDEO_PREPROCESS_DIR"
PREPROCESS_ARCHIVE_DIR = "POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR"
# Local preprocessing workspaces. Never inside the shared preprocessing folder.
PREPROCESS_WORK_DIR = "POETRY_VIDEO_PREPROCESS_WORK_DIR"
AREAS = {
    "anchor_dir": (ANCHOR_DIR, "_channel_anchors"),
    "preprocess_dir": (PREPROCESS_DIR, "预处理"),
    "preprocess_archive_dir": (PREPROCESS_ARCHIVE_DIR, "预处理归档"),
    "review_dir": ("POETRY_VIDEO_REVIEW_DIR", "待评审"),
    "publish_dir": ("POETRY_VIDEO_PUBLISH_DIR", "待发布"),
    "archive_dir": ("POETRY_VIDEO_ARCHIVE_DIR", "已发布"),
    "export_dir": ("POETRY_VIDEO_EXPORT_DIR", "exports"),
}
DELIVERY_DIRS = (ROOT, *(AREAS[key][0] for key in ("review_dir", "publish_dir", "archive_dir")))
# Known poisoned legacy anchors (low-res EP05 semi-realistic CG thumbnail, EP05 1080p CG sheet,
# and near-photorealistic macro rainy bamboo) that caused repeated CG style drift.
BUILTIN_REJECTED_LEGACY_ANCHORS = {
    "b69c297cdbc2366e5ce98613b0694bb6007bdfe931e3be9bf19b71232a9d6e90": {
        "name": "legacy_ep05_libai_472px_thumbnail",
        "reason": "Retired 472x265 EP05 semi-realistic CG thumbnail with a 7.5-head figure. Exclude it from character references.",
    },
    "b8d6da895cc9abc3896aa4b0a92740c6dcd4a0f3d26a306905232bff3214cb0a": {
        "name": "legacy_ep05_libai_1080p_sheet",
        "reason": "Retired EP05 xianxia CG turnaround with a semi-realistic 7.5-head figure. Exclude it from channel character references.",
    },
    "a5f5eedb0390188cfb8fb46956e83fd1214348034e2c3058e95e99b97d0d181b": {
        "name": "legacy_macro_bamboo_style_anchor",
        "reason": "The photorealistic rain-on-bamboo close-up biases character materials toward realistic UE5 rendering. Use the approved unoccupied scenery reference.",
    },
}


def _saved_windows_paths(names):
    import winreg

    values = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            for name in names:
                try:
                    value, kind = winreg.QueryValueEx(key, name)
                except FileNotFoundError:
                    continue
                if kind == winreg.REG_EXPAND_SZ:
                    value = winreg.ExpandEnvironmentStrings(value)
                values[name] = str(value).strip()
    except FileNotFoundError:
        pass
    return values


def user_environment_value(name: str) -> str:
    """Read a single process override or the current user's saved Windows setting."""
    if name in os.environ or os.name != "nt":
        return os.environ.get(name, "").strip()
    return _saved_windows_paths((name,)).get(name, "")


def resolve_storage(publish_hint: Path | None = None) -> dict[str, Any]:
    names = [ROOT, *(name for name, _ in AREAS.values())]
    settings = {name: os.environ[name].strip() for name in names if name in os.environ}
    if os.name == "nt" and len(settings) < len(names):
        saved = _saved_windows_paths(names)
        # An older desktop process can have some previously inherited settings.
        # A redirected run must still keep all of its queues off the saved NAS.
        redirected = any(name in settings and os.path.normcase(settings[name]) != os.path.normcase(saved.get(name, ""))
                         for name in DELIVERY_DIRS)
        if not redirected:
            settings = saved | settings
    root = Path(settings[ROOT]) if settings.get(ROOT) else None
    paths = {"delivery_root": root}
    for key, (name, default_folder) in AREAS.items():
        paths[key] = Path(settings[name]) if settings.get(name) else (root / default_folder if root else None)
    archive_name = AREAS["archive_dir"][0]
    source = ROOT if root else "unset"
    if settings.get(archive_name):
        source = archive_name
    publish = publish_hint or paths["publish_dir"]
    if paths["archive_dir"] is None and publish and publish.name == "待发布":
        paths["archive_dir"] = publish.parent / "已发布"
        source = "inferred_sibling_of_publish_dir"
    preprocess = paths["preprocess_dir"]
    if paths["preprocess_archive_dir"] is None and preprocess and preprocess.name == "预处理":
        paths["preprocess_archive_dir"] = preprocess.parent / "预处理归档"
    return {**paths, "archive_dir_source": source}


def status_paths(storage):
    names = {"delivery_root": ROOT, **{key: name for key, (name, _) in AREAS.items()}}
    return {name: str(storage[key]) if storage[key] is not None else None for key, name in names.items()}


def resolve_channel_anchors(storage: dict[str, Any] | None = None) -> dict[str, Any]:
    """Locate the shared channel anchor pack (_channel_anchors/anchors.json) if accessible."""
    rejected = dict(BUILTIN_REJECTED_LEGACY_ANCHORS)
    anchor_dir = (storage or resolve_storage()).get("anchor_dir")
    result: dict[str, Any] = {
        "anchor_dir": anchor_dir,
        "manifest_path": None,
        "manifest": None,
        "char_style_anchor": None,
        "char_style_source": None,
        "char_style_anchor_female": None,
        "char_style_source_female": None,
        "style_anchor": None,
        "review_reject_board": None,
        "rejected_legacy_hashes": rejected,
    }
    if not anchor_dir or not anchor_dir.is_dir():
        return result
    manifest_path = anchor_dir / "anchors.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            manifest = None
        if isinstance(manifest, dict):
            result["manifest_path"] = manifest_path
            result["manifest"] = manifest
            for item in manifest.get("rejected_legacy_anchors") or []:
                digest = item.get("sha256") if isinstance(item, dict) else None
                if isinstance(digest, str) and digest.strip():
                    rejected[digest.strip().lower()] = {
                        "name": str(item.get("name") or "legacy_anchor"),
                        "reason": str(item.get("reason") or "Retired channel reference"),
                    }
            for key, default_name in (
                ("char_style_anchor", "char_style_anchor.jpg"),
                ("char_style_anchor_female", "char_style_anchor_female.jpg"),
                ("style_anchor", "style_anchor.jpg"),
                ("review_reject_board", "reject_cg_examples.jpg"),
            ):
                entry = manifest.get(key)
                filename = entry.get("file") if isinstance(entry, dict) else default_name
                if isinstance(filename, str) and filename.strip():
                    candidate = anchor_dir / filename
                    if candidate.is_file():
                        result[key] = candidate
            char_entry = manifest.get("char_style_anchor")
            if isinstance(char_entry, dict) and isinstance(char_entry.get("source"), str):
                result["char_style_source"] = char_entry["source"].strip()
            female_entry = manifest.get("char_style_anchor_female")
            if isinstance(female_entry, dict) and isinstance(female_entry.get("source"), str):
                result["char_style_source_female"] = female_entry["source"].strip()
    for key, default_name in (
        ("char_style_anchor", "char_style_anchor.jpg"),
        ("char_style_anchor_female", "char_style_anchor_female.jpg"),
        ("style_anchor", "style_anchor.jpg"),
        ("review_reject_board", "reject_cg_examples.jpg"),
    ):
        if result[key] is None:
            candidate = anchor_dir / default_name
            if candidate.is_file():
                result[key] = candidate
    return result


def episode_transfer_paths(source: Path, destination: Path, slug: str) -> tuple[Path, Path]:
    invalid_chars = any(c in slug for c in '/\\:*?"<>|')
    if not slug or Path(slug).name != slug or slug in (".", "..") or invalid_chars or slug.endswith((" ", ".")):
        raise ValueError(f"Expected one episode folder name: {slug!r}")
    source, destination = source.resolve(), destination.resolve()
    if source.is_relative_to(destination) or destination.is_relative_to(source):
        raise ValueError(f"Queue directories overlap: {source} and {destination}")
    paths = (source / slug, destination / slug)
    if any(path.resolve() != path for path in paths):
        raise ValueError(f"Episode folder redirects outside its configured location: {slug}")
    return paths


@contextmanager
def exclusive_file_lock(path: Path):
    """Release the advisory lock on process exit, including on interrupted SMB jobs."""
    with path.open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)
