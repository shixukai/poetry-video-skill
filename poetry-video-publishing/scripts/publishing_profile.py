"""Read the effective publishing preferences without modifying either profile."""
import argparse
import json
from pathlib import Path
import sys


SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parent / "shared" / "scripts"))
from channel_storage import user_environment_value


CONFIG_DIR = "POETRY_VIDEO_PUBLISHING_CONFIG_DIR"
DEFAULTS = SKILL / "config" / "publishing-profile.json"


def read_object(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def merge_settings(defaults, preferences):
    result = defaults.copy()
    for key, value in preferences.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_settings(result[key], value)
        else:
            result[key] = value
    return result


def resolve_profile(override=None):
    settings = read_object(DEFAULTS)
    if override is None:
        directory = user_environment_value(CONFIG_DIR)
        if not directory:
            return settings, None, None
        if not Path(directory).is_absolute():
            raise ValueError(f"{CONFIG_DIR} must point to an absolute directory")
        override = Path(directory) / "publishing-profile.local.json"
    path = Path(override).resolve(strict=True)
    if path.is_relative_to(SKILL.parent):
        raise ValueError("Keep the private publishing profile outside the installed skill tree")
    settings = merge_settings(settings, read_object(path))
    notes = path.with_name("publishing-notes.local.md")
    return settings, path, notes if notes.is_file() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, help="Use this private JSON file for the current release")
    parser.add_argument("--effective", action="store_true", help="Include the resolved preference values")
    args = parser.parse_args()
    try:
        settings, path, notes = resolve_profile(args.profile)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    result = {"source": "local" if path else "bundled", "profile": str(path or DEFAULTS),
              "notes": str(notes) if notes else None}
    if args.effective:
        result["settings"] = settings
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
