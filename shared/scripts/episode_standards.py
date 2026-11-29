"""Episode identity, master canvas, narration screening and handoff contract shared by both stages."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path


BRAND = json.loads((Path(__file__).resolve().parents[1] / "config/brand-tokens.json").read_text(encoding="utf-8"))
MASTER_SIZE = (BRAND["video"]["width"], BRAND["video"]["height"])
EDITIONS = tuple(BRAND["editions"]["required_editions"])
EDITION_LABELS = {edition: BRAND["editions"][edition]["label_zh"] for edition in EDITIONS}
_HANDOFF = BRAND["preprocessing_handoff"]
HANDOFF_FORMAT = _HANDOFF["format"]
HANDOFF_RECEIPT = _HANDOFF["receipt"]
STORYBOARD_NAME = _HANDOFF["storyboard"]
OVERVIEW_NAME = _HANDOFF["overview"]
STORYBOARD_EDITIONS = tuple(_HANDOFF["storyboard_edition_order"])
EDIT_FILES = {edition: f"cuts/{edition}.json" for edition in EDITIONS}
FRAME_SIDES = tuple(_HANDOFF["frame_sides"])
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
    return fingerprint(*inputs)


def package_files(keys):
    """Every path in a standard handoff for these shot keys: 2N frames plus four files."""
    return {*(frame_file(key, side) for key in keys for side in FRAME_SIDES),
            STORYBOARD_NAME, *EDIT_FILES.values(), HANDOFF_RECEIPT}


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

    lines = [s["text"].strip() for s in segments if s["role"] == "poem"]
    if layout is None:
        columns = [part for line in lines for part in re.split(r"[，。？！；、：,.!?;:\s]+", line) if part]
        layout = {"columns": columns}
    if not isinstance(layout, dict):
        raise ValueError("full_poem_finale must be an object")
    if "finale_reference" in layout:
        raise ValueError("Declare finale_reference at the top level of preprocess.json or the production manifest")
    columns = layout.get("columns")
    if not isinstance(columns, list) or not columns or not all(isinstance(c, str) and verse_characters(c) for c in columns):
        raise ValueError("full_poem_finale.columns must contain every verse line in reading order")
    if verse_characters("".join(columns)) != verse_characters("".join(lines)):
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
    if layout.get("title_size") is not None:
        card["title_size"] = layout["title_size"]
    check_type_overrides({**layout, **card})
    return card
