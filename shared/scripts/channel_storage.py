"""Resolve the channel's storage areas for all three skills."""
from contextlib import contextmanager
import os
from pathlib import Path
from typing import Any


ROOT = "POETRY_VIDEO_DELIVERY_ROOT"
PREPROCESS_DIR = "POETRY_VIDEO_PREPROCESS_DIR"
# Local preprocessing workspaces. Never inside the shared preprocessing folder.
PREPROCESS_WORK_DIR = "POETRY_VIDEO_PREPROCESS_WORK_DIR"
AREAS = {
    "preprocess_dir": (PREPROCESS_DIR, "预处理"),
    "review_dir": ("POETRY_VIDEO_REVIEW_DIR", "待评审"),
    "publish_dir": ("POETRY_VIDEO_PUBLISH_DIR", "待发布"),
    "archive_dir": ("POETRY_VIDEO_ARCHIVE_DIR", "已发布"),
    "export_dir": ("POETRY_VIDEO_EXPORT_DIR", "exports"),
}
DELIVERY_DIRS = (ROOT, *(AREAS[key][0] for key in ("review_dir", "publish_dir", "archive_dir")))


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
    return {**paths, "archive_dir_source": source}


def status_paths(storage):
    names = {"delivery_root": ROOT, **{key: name for key, (name, _) in AREAS.items()}}
    return {name: str(storage[key]) if storage[key] is not None else None for key, name in names.items()}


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
