"""Read effective comment-reply preferences without modifying bundled or local profiles."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parent / "shared" / "scripts"))
from channel_storage import user_environment_value


CONFIG_DIR = "POETRY_VIDEO_COMMENTS_CONFIG_DIR"
FALLBACK_CONFIG_DIR = "POETRY_VIDEO_PUBLISHING_CONFIG_DIR"
PROFILE_FILENAME = "comments-profile.local.json"
NOTES_FILENAME = "comments-notes.local.md"
DEFAULTS = SKILL / "config" / "comments-profile.json"


def read_object(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def merge_settings(defaults: dict, preferences: dict) -> dict:
    result = defaults.copy()
    for key, value in preferences.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_settings(result[key], value)
        else:
            result[key] = value
    return result


def resolve_profile(override: Path | str | None = None) -> tuple[dict, Path | None, Path | None]:
    settings = read_object(DEFAULTS)
    if override is None:
        directory = user_environment_value(CONFIG_DIR)
        if directory:
            if not Path(directory).is_absolute():
                raise ValueError(f"{CONFIG_DIR} must point to an absolute directory")
            override = Path(directory) / PROFILE_FILENAME
        else:
            fallback_dir = user_environment_value(FALLBACK_CONFIG_DIR)
            if fallback_dir:
                fallback_path = Path(fallback_dir)
                if fallback_path.is_absolute():
                    candidate = fallback_path / PROFILE_FILENAME
                    if candidate.is_file():
                        override = candidate
            if override is None:
                return settings, None, None

    path = Path(override).resolve(strict=True)
    if path.is_relative_to(SKILL.parent):
        raise ValueError("Keep the private comments profile outside the installed skill tree")
    preferences = read_object(path)
    settings = merge_settings(settings, preferences)
    notes = path.with_name(NOTES_FILENAME)
    return settings, path, notes if notes.is_file() else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, help="Use this private JSON file for the current session")
    parser.add_argument("--effective", action="store_true", help="Include the resolved preference values")
    args = parser.parse_args()
    try:
        settings, path, notes = resolve_profile(args.profile)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    result = {
        "source": "local" if path else "bundled",
        "profile": str(path or DEFAULTS),
        "notes": str(notes) if notes else None,
    }
    if args.effective:
        result["settings"] = settings
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
