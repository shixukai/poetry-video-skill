"""Episode identity, master canvas, narration screening and handoff contract shared by both stages."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from channel_storage import resolve_storage
from poem_index import episode_slug


BRAND = json.loads((Path(__file__).resolve().parents[1] / "config/brand-tokens.json").read_text(encoding="utf-8"))
MASTER_SIZE = (BRAND["video"]["width"], BRAND["video"]["height"])
EDITIONS = tuple(BRAND["editions"]["required_editions"])
EDITION_LABELS = {edition: BRAND["editions"][edition]["label_zh"] for edition in EDITIONS}
_HANDOFF = BRAND["preprocessing_handoff"]
HANDOFF_FORMAT = _HANDOFF["format"]
LEGACY_HANDOFF_FORMAT = "poetry-preprocessing/1"
PREVIOUS_HANDOFF_FORMAT = "poetry-preprocessing/2"
ACCEPTED_HANDOFF_FORMATS = (LEGACY_HANDOFF_FORMAT, PREVIOUS_HANDOFF_FORMAT, HANDOFF_FORMAT)
COVER_HANDOFF_FORMAT = "poetry-covers/1"
HANDOFF_RECEIPT = _HANDOFF["receipt"]
STORYBOARD_NAME = _HANDOFF["storyboard"]
OVERVIEW_NAME = _HANDOFF["overview"]
FINALE_PLATES_DIR = _HANDOFF.get("finale_plates_dir", "refs/plates")
STORYBOARD_EDITIONS = tuple(_HANDOFF["storyboard_edition_order"])
EDIT_FILES = {edition: f"cuts/{edition}.json" for edition in EDITIONS}
FRAME_SIDES = tuple(_HANDOFF["frame_sides"])
_SIZES = BRAND["publish_kit"]["mandatory_covers"]
COVER_LAYOUTS = {
    "cover_a": ("cover_16x9_A_poetic.jpg", _SIZES["cover_16x9_poetic_A"]),
    "cover_b": ("cover_16x9_B_emotional.jpg", _SIZES["cover_16x9_emotional_B"]),
    "cover_4x3": ("cover_4x3_xiaohongshu.jpg", _SIZES["cover_4x3_xiaohongshu"]),
    "cover_vertical": ("cover_3x4_vertical.jpg", _SIZES["cover_3x4_vertical"]),
}
# Short-lived sibling used to assemble a package before its atomic rename into the channel folder.
TRANSFER_PREFIX = ".preprocess-transfer-"

# OS / NAS thumbnail and index entries that appear when a user browses a delivered SMB folder.
OS_METADATA_FILES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})
OS_METADATA_DIRS = frozenset({"@eadir", "#recycle"})

POLYPHONE_TAG_RE = re.compile(r"<[^|<>]+\|[A-Za-z0-9]+>")
STRAWMAN_RE = re.compile(r"(?:你以为.{1,18}其实|并非.{1,16}而是|不是.{1,12}而是)")

_NARRATION = BRAND["narration_craft"]
BANNED_SCRIPT_GROUPS = {
    "textbook_lecture": list(_NARRATION["banned_textbook_lecture"]),
    "ai_cliche_sentiment": list(_NARRATION["banned_ai_cliche_sentiment"]),
    "clickbait_or_shouting": list(_NARRATION["banned_clickbait_or_shouting"]),
    "slide_colon": list(_NARRATION["banned_slide_colon"]),
    "exam_style_appreciation": list(_NARRATION["banned_exam_jargon"]),
    "cheap_transition": list(_NARRATION["banned_cheap_transitions"]),
}


def frame_file(key, side):
    return f"frames/{key}/{side}.png"


def plate_file(key, side):
    return f"{FINALE_PLATES_DIR}/{key}/{side}.png"


def fingerprint(*values):
    data = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def hash_file(path):
    with path.open("rb") as source:
        digest = hashlib.sha256()
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def preview_id(report, files):
    inputs = (report["author"], report["title"], report["orders"], files)
    visual = report.get("visual", {})
    assessment = visual.get("finale_typography", {})
    if assessment.get("reference") is not None:
        inputs += (assessment,)
    if "character_style" in visual:
        inputs += (visual["character_style"],)
    if "covers" in visual:
        inputs += (visual["covers"],)
    return fingerprint(*inputs)


def cover_filename(variant, name):
    default, _ = COVER_LAYOUTS[variant]
    if variant in ("cover_a", "cover_b"):
        prefix = default.rsplit("_", 1)[0] + "_"
        if isinstance(name, str) and re.fullmatch(re.escape(prefix) + r'[^<>:"/\\|?*\x00-\x1f]+\.jpg', name):
            return name
    elif name == default:
        return name
    raise ValueError(f"{variant}: invalid publishing filename {name!r} (example: {default})")


def reviewed_cover_files(reviews):
    """Map the four reviewed JPEG delivery paths to the hashes seen by the reviewer."""
    if not isinstance(reviews, dict) or reviews.keys() != COVER_LAYOUTS.keys():
        raise ValueError("The handoff needs a person review for each of the four covers")
    files = {}
    for variant, row in reviews.items():
        if (not isinstance(row, dict) or row.get("person_visible") is not True
                or not all(isinstance(row.get(k), str) and row[k].strip() for k in ("character", "observation"))
                or not re.fullmatch("[0-9a-f]{64}", str(row.get("sha256", "")))):
            raise ValueError(f"{variant}: missing visible person, observation or reviewed JPEG hash")
        files["covers/" + cover_filename(variant, row.get("file"))] = row["sha256"]
    return files


def package_files(keys, covers, plates=()):
    """All files in this handoff. Legacy v1 omits covers & plates; v2 omits plates; v3 includes clean finale plates."""
    return {*(frame_file(key, side) for key in keys for side in FRAME_SIDES),
            STORYBOARD_NAME, *EDIT_FILES.values(), HANDOFF_RECEIPT, *covers, *plates}


def cover_preview_id(record):
    return fingerprint(COVER_HANDOFF_FORMAT, record["author"], record["title"], record["visual"]["covers"])


def confirmed_cover_hashes(receipt, slug=None):
    if receipt is None:
        storage = resolve_storage()
        for key in ("preprocess_dir", "preprocess_archive_dir"):
            root = storage.get(key)
            if root and slug:
                candidate = root / slug / HANDOFF_RECEIPT
                if candidate.is_file():
                    receipt = candidate
                    break
    if receipt is None or not receipt.is_file():
        raise ValueError("Supply --preprocess-handoff with the confirmed storyboard or local cover-only receipt")

    record = json.loads(receipt.read_text(encoding="utf-8-sig"))
    if record.get("standard_name") != episode_slug(record.get("author", ""), record.get("title", "")):
        raise ValueError("The cover handoff has no matching episode identity")
    if slug is not None and slug != record.get("standard_name"):
        raise ValueError(f"The cover handoff belongs to a different episode: {record.get('standard_name')}")
    covers = reviewed_cover_files(record.get("visual", {}).get("covers"))
    if record.get("format") == COVER_HANDOFF_FORMAT:
        if record.get("status") != "confirmed" or cover_preview_id(record) != record.get("preview_id"):
            raise ValueError("Show the four local covers and confirm their current preview in preprocessing first")
        return {Path(name).name: checksum for name, checksum in covers.items()}
    if (record.get("format") not in (PREVIOUS_HANDOFF_FORMAT, HANDOFF_FORMAT)
            or record.get("contents") != "deliverables"
            or (record.get("status"), record.get("delivery_status")) != ("verified", "delivered")):
        raise ValueError("Publishing covers need a confirmed preprocessing handoff with four reviewed JPEGs")
    files = record["files_sha256"]
    if (preview_id(record, files) != record.get("preview_id")
            or any(files.get(path) != checksum for path, checksum in covers.items())):
        raise ValueError("Cover hashes or reviews differ from the confirmed preprocessing preview")
    return {Path(name).name: checksum for name, checksum in covers.items()}


def cover_images(directory):
    if not directory.is_dir():
        return set()
    return {p.name for p in directory.iterdir() if p.is_file() and p.suffix.lower() in (".jpg", ".png", ".jpeg")}


def check_cover_copy(directory, expected):
    if not isinstance(expected, dict) or len(expected) != len(COVER_LAYOUTS):
        raise ValueError("Stage the four covers with their confirmed preprocessing handoff first")
    actual = cover_images(directory)
    if actual != set(expected):
        raise ValueError(f"Publishing cover inventory differs from preprocessing: {sorted(actual ^ set(expected))}")
    for name, checksum in expected.items():
        if hash_file(directory / name) != checksum:
            raise ValueError(f"Publishing cover differs from the reviewed JPEG: {name}")


def find_preprocess_handoff(manifest, manifest_dir):
    if manifest.get("preprocess_handoff"):
        return manifest_dir / manifest["preprocess_handoff"]
    candidates = [manifest_dir, manifest_dir.parent]
    if manifest.get("keyframes_dir"):
        candidates.append((manifest_dir / manifest["keyframes_dir"]).parent)
    return next((base / HANDOFF_RECEIPT for base in candidates if (base / HANDOFF_RECEIPT).is_file()), None)


def is_os_metadata(path):
    """True for OS or NAS sidecar entries (Explorer/Finder/Synology), never for skill files."""
    name = path.name.lower()
    return name in OS_METADATA_FILES or name in OS_METADATA_DIRS or name.startswith("._")


def screen_script_text(text):
    """Check narration prose against the shared channel rules in brand-tokens.json."""
    findings = []
    for category, phrases in BANNED_SCRIPT_GROUPS.items():
        for phrase in phrases:
            if phrase in text:
                findings.append({"severity": "blocking", "category": category, "match": phrase})
    strawman = STRAWMAN_RE.findall(text)
    if len(strawman) >= 2:
        findings.append({
            "severity": "warning",
            "category": "strawman_reversal_density",
            "match": "; ".join(strawman),
        })
    return findings


def verse_characters(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text)
                   if not c.isspace() and not unicodedata.category(c).startswith("P"))


def plan_card(segments, layout, project):
    from screen_typography import check_type_overrides

    poem = [s for s in segments if s["role"] == "poem"]
    lines = [s["text"].strip() for s in poem]
    if layout is None:
        columns = [part for line in lines for part in re.split(r"[，。？！；、：,.!?;:\s]+", line) if part]
        layout = {"columns": columns}
    if not isinstance(layout, dict):
        raise ValueError("full_poem_finale must be an object")
    if "finale_reference" in layout:
        raise ValueError("Declare finale_reference at the top level of preprocess.json or the production manifest")
    display_from_beat = layout.get("display_from_beat")
    if "display_from_beat" in layout:
        if type(display_from_beat) is not int or display_from_beat < 2:
            raise ValueError("full_poem_finale.display_from_beat must name a later recitation beat")
        for index, segment in enumerate(poem):
            beat = str(segment.get("beat")).strip()
            if beat.isdecimal() and int(beat) == display_from_beat:
                if not index:
                    raise ValueError("full_poem_finale.display_from_beat must follow earlier recitation")
                lines = lines[index:]
                break
        else:
            raise ValueError("full_poem_finale.display_from_beat is absent from the recited poem")
    columns = layout.get("columns")
    if not isinstance(columns, list) or not columns or not all(isinstance(c, str) and verse_characters(c) for c in columns):
        raise ValueError("full_poem_finale.columns must contain every verse line in reading order")
    if verse_characters("".join(columns)) != verse_characters("".join(lines)):
        if display_from_beat is not None:
            raise ValueError("full_poem_finale.columns differ from the recitation from display_from_beat to the end")
        raise ValueError("full_poem_finale.columns differ from the complete recited poem in wording or order")
    title, author = (layout.get(field, project.get(field)) for field in ("title", "author"))
    if not all(isinstance(s, str) and s.strip() for s in (title, author)):
        raise ValueError("The closing card needs a title and author")
    split = layout.get("stanza_break_after", -1)
    if type(split) is not int or not -1 <= split < len(columns):
        raise ValueError("stanza_break_after must be -1 or a valid zero-based column index")
    seal = layout.get("seal") or author.rsplit("·", 1)[-1].strip()
    if not isinstance(seal, str) or not seal.strip():
        raise ValueError("The closing card needs a visible seal inscription")
    card = {"title": title, "author": author, "columns": columns, "lines": lines,
            "stanza_break_after": split, "seal": seal, "dark_theme": bool(layout.get("dark_theme"))}
    if display_from_beat is not None:
        card["display_from_beat"] = display_from_beat
    if layout.get("title_size") is not None:
        card["title_size"] = layout["title_size"]
    check_type_overrides({**layout, **card})
    return card


def resolve_cadence(role, *, narration_hanzi=None, job=None, seg=None, brand=None):
    """Resolve (min_cps, max_cps, ideal_cps, tier) for poem or narration from brand-tokens.json.

    Poetic recitation (`role == 'poem'`) always keeps its slow ceremonial cadence.
    Appreciation narration (`role == 'narration'`) uses the standard [3.15, 3.50] (ideal 3.30) window
    for concise scripts and automatically steps up cleanly for longer commentary via
    `narration_dsp.long_narration_tiers`, or honors explicit job/segment overrides capped at `max_explicit_cps`.
    """
    tokens = brand if isinstance(brand, dict) else BRAND
    audio = tokens.get("audio_cctv1_locked") or {}
    if role == "poem":
        dsp = audio.get("poem_dsp") or {}
        lo, hi = dsp.get("target_cps", [1.45, 1.95])
        ideal = float(dsp.get("ideal_cps", (float(lo) + float(hi)) / 2.0))
        return {"min_cps": float(lo), "max_cps": float(hi), "ideal_cps": ideal, "tier": "poem_standard"}

    dsp = audio.get("narration_dsp") or {}
    base_lo, base_hi = dsp.get("target_cps", [3.15, 3.50])
    base_ideal = float(dsp.get("ideal_cps", (float(base_lo) + float(base_hi)) / 2.0))
    max_explicit = float(dsp.get("max_explicit_cps", 4.00))
    tiers = sorted(
        (t for t in (dsp.get("long_narration_tiers") or []) if isinstance(t, dict)),
        key=lambda t: int(t.get("min_hanzi", 0)),
    )

    def _validate_override(raw_range, raw_ideal, label):
        if not isinstance(raw_range, (list, tuple)) or len(raw_range) != 2:
            raise ValueError(f"{label}: expected [min_cps, max_cps]")
        lo, hi = float(raw_range[0]), float(raw_range[1])
        if lo <= 0 or hi <= lo:
            raise ValueError(f"{label}: invalid cadence range [{lo}, {hi}]")
        if hi > max_explicit + 1e-6:
            raise ValueError(f"{label}: max_cps {hi:.2f} exceeds channel clarity ceiling {max_explicit:.2f} Hanzi/s")
        ideal = float(raw_ideal) if raw_ideal is not None else round((lo + hi) / 2.0, 2)
        if not lo <= ideal <= hi:
            raise ValueError(f"{label}: ideal_cps {ideal:.2f} must sit inside [{lo:.2f}, {hi:.2f}]")
        return lo, hi, ideal

    if isinstance(seg, dict) and seg.get("target_cps") is not None:
        lo, hi, ideal = _validate_override(seg["target_cps"], seg.get("ideal_cps"), "segment.target_cps")
        return {"min_cps": lo, "max_cps": hi, "ideal_cps": ideal, "tier": "segment_override"}

    if isinstance(job, dict) and job.get("narration_target_cps") is not None:
        lo, hi, ideal = _validate_override(job["narration_target_cps"], job.get("narration_ideal_cps"), "job.narration_target_cps")
        return {"min_cps": lo, "max_cps": hi, "ideal_cps": ideal, "tier": "job_override"}

    pace = str((job or {}).get("narration_pace") or "auto").strip().casefold()
    by_label = {str(t.get("label") or "").strip().casefold(): t for t in tiers if t.get("label")}
    if pace in {"standard", "default"}:
        return {"min_cps": float(base_lo), "max_cps": float(base_hi), "ideal_cps": base_ideal, "tier": "standard"}
    if pace in {"moderate", "medium_long"} and "medium_long" in by_label:
        t = by_label["medium_long"]
        lo, hi = t["target_cps"]
        return {"min_cps": float(lo), "max_cps": float(hi), "ideal_cps": float(t["ideal_cps"]), "tier": t["label"]}
    if pace in {"long", "brisk"} and "long" in by_label:
        t = by_label["long"]
        lo, hi = t["target_cps"]
        return {"min_cps": float(lo), "max_cps": float(hi), "ideal_cps": float(t["ideal_cps"]), "tier": t["label"]}
    if pace != "auto":
        raise ValueError(f"Unsupported narration_pace {pace!r}; expected auto, standard, medium_long, long or brisk")

    chosen = {"min_cps": float(base_lo), "max_cps": float(base_hi), "ideal_cps": base_ideal, "tier": "standard"}
    if narration_hanzi is not None:
        for t in tiers:
            if int(narration_hanzi) >= int(t.get("min_hanzi", 0)):
                lo, hi = t["target_cps"]
                chosen = {
                    "min_cps": float(lo),
                    "max_cps": float(hi),
                    "ideal_cps": float(t.get("ideal_cps", (float(lo) + float(hi)) / 2.0)),
                    "tier": str(t.get("label") or f"ge_{t.get('min_hanzi')}"),
                }
    return chosen
