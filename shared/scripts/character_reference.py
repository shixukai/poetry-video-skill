"""Image validation and provenance for a creator-specified returning character."""
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from channel_storage import resolve_channel_anchors
from episode_standards import BRAND, hash_file


MIN_CHAR_ANCHOR_WIDTH = int((BRAND.get("character_consistency") or {}).get("min_char_anchor_width_px", 1024))


def check_anchor_hygiene(path, label, *, require_min_width=False, reject_board_hash=None):
    if not path or not path.is_file():
        raise ValueError(f"Missing {label}: {path}")
    digest = hash_file(path)
    anchors = resolve_channel_anchors()
    legacy = anchors["rejected_legacy_hashes"].get(digest)
    if legacy:
        raise ValueError(f"{label} uses the retired reference '{legacy['name']}'. {legacy['reason']}")
    rejected = anchors.get("review_reject_board")
    if digest == reject_board_hash or (rejected and rejected.is_file() and digest == hash_file(rejected)):
        raise ValueError(f"{label} uses the review-only rejection board as a generation reference.")
    try:
        with Image.open(path) as im:
            width, height = im.size
            im.verify()
    except (OSError, SyntaxError, ValueError) as exc:
        raise ValueError(f"Unreadable {label} image at {path}: {exc}") from exc
    if require_min_width and width < MIN_CHAR_ANCHOR_WIDTH:
        raise ValueError(f"{label} is too small ({width}x{height}). The minimum width is {MIN_CHAR_ANCHOR_WIDTH} px. "
                         "Use the original channel character benchmark.")
    return digest, (width, height)


@dataclass(frozen=True)
class IdentityReference:
    source_episode: str
    source_shots: tuple[str, ...]
    images: tuple[Path, ...]
    hashes: tuple[str, ...]
    carry_over: str
    shift: str

    def evidence(self):
        return {"source_episode": self.source_episode, "source_shots": list(self.source_shots),
                "image_sha256": list(self.hashes), "carry_over": self.carry_over, "shift": self.shift}


def read_identity_reference(character, entry, bible_path, *, check_files=True, reject_board_hash=None):
    raw = entry.get("identity_reference")
    if raw is None:
        return None
    label = f"{character}.identity_reference"
    if not isinstance(raw, dict):
        raise ValueError(f"{label} must be an object with source_episode, source_shots and images.")

    def words(field, *, required=False):
        value = raw.get(field, "")
        if not isinstance(value, str) or (required and not value.strip()):
            raise ValueError(f"{label}.{field} must contain readable text.")
        return value.strip()

    def entries(field):
        values = raw.get(field)
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list) or not values or any(not isinstance(s, str) or not s.strip() for s in values):
            raise ValueError(f"{label}.{field} needs a source shot, timecode or local image path as appropriate.")
        return tuple(s.strip() for s in values)

    title = words("source_episode", required=True)
    shots = entries("source_shots")
    base = bible_path.parent if bible_path else Path(".")
    paths = tuple(dict.fromkeys((base / filename).resolve() for filename in entries("images")))
    hashes = tuple(check_anchor_hygiene(p, label, reject_board_hash=reject_board_hash)[0]
                   for p in paths) if check_files else ()
    return IdentityReference(title, shots, paths, hashes, words("carry_over"), words("shift"))
