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


def harmonize_topic_activity_settings(settings, preferences):
    """Synchronize legacy douyin_join_eligible_activities with nested platform settings."""
    explicit_legacy = "douyin_join_eligible_activities" in preferences
    pref_topics = preferences.get("topics_and_activities")
    pref_platforms = pref_topics.get("platforms") if isinstance(pref_topics, dict) else None
    pref_douyin = pref_platforms.get("douyin") if isinstance(pref_platforms, dict) else None
    explicit_nested = isinstance(pref_douyin, dict) and "join_eligible_activities" in pref_douyin

    topics = dict(settings.get("topics_and_activities") or {})
    platforms = dict(topics.get("platforms") or {})
    douyin = dict(platforms.get("douyin") or {})
    platforms["douyin"] = douyin
    topics["platforms"] = platforms
    settings["topics_and_activities"] = topics

    if explicit_legacy and not explicit_nested:
        douyin["join_eligible_activities"] = settings.get("douyin_join_eligible_activities")
    elif explicit_nested and not explicit_legacy:
        settings["douyin_join_eligible_activities"] = douyin.get("join_eligible_activities")
    return settings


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
    preferences = read_object(path)
    settings = harmonize_topic_activity_settings(merge_settings(settings, preferences), preferences)
    excluded = settings.get("excluded_platforms") or ()
    for section_name, field in (("platform_sync", "targets"), ("video_download", "platforms")):
        section = settings.get(section_name)
        if isinstance(section, dict) and isinstance(section.get(field), list):
            section[field] = [platform for platform in section[field] if platform not in excluded]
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
