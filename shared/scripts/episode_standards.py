"""Episode identity, master canvas, narration screening and handoff contract shared by both stages."""
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

from channel_storage import BUILTIN_REJECTED_LEGACY_ANCHORS, resolve_storage
from poem_index import episode_slug


BRAND = json.loads((Path(__file__).resolve().parents[1] / "config/brand-tokens.json").read_text(encoding="utf-8"))
MASTER_SIZE = (BRAND["video"]["width"], BRAND["video"]["height"])
EDITIONS = tuple(BRAND["editions"]["required_editions"])
EDITION_LABELS = {edition: BRAND["editions"][edition]["label_zh"] for edition in EDITIONS}
RECITATION_ROLES = tuple(BRAND["editions"]["recitation"]["voice_roles"])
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
    if "camera_moves" in visual:
        inputs += (visual["camera_moves"],)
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


def resolve_cover_handoff(receipt, slug=None):
    if receipt is None:
        storage = resolve_storage()
        for key in ("preprocess_dir", "preprocess_archive_dir"):
            root = storage.get(key)
            if root and slug:
                candidate = root / slug / HANDOFF_RECEIPT
                if candidate.is_file():
                    receipt = candidate
                    break
    return receipt


def confirmed_cover_hashes(receipt, slug=None):
    receipt = resolve_cover_handoff(receipt, slug)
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
    for field in ("keyframes_dir", "preprocess_frames_dir"):
        if manifest.get(field):
            p = manifest_dir / manifest[field]
            candidates.extend([p, p.parent])
    return next((base / HANDOFF_RECEIPT for base in candidates if (base / HANDOFF_RECEIPT).is_file()), None)


def is_os_metadata(path):
    """True for OS or NAS sidecar entries (Explorer/Finder/Synology), never for skill files."""
    name = path.name.lower()
    return name in OS_METADATA_FILES or name in OS_METADATA_DIRS or name.startswith("._")


MIN_SCRATCH_FRAME_SIZE = (1376, 768)
_THUMB_SEGMENT_RE = re.compile(
    r"(?:^|[_\-.])(?:thumb|thumbs|thumbnail|thumbnails|synophoto_thumb|preview_thumb|contact_sheet)(?:[_\-.]|$|\d)",
    re.IGNORECASE,
)
_PREPROCESS_BOARD_RE = re.compile(
    r"^(?:pairs|character-frames|character-style)-\d+\.(?:jpg|jpeg|png)$"
    r"|(?:_qa_grid|_finale_card|all_keyframes_qa|character_face_qa|continuity_qa|continuity_cuts_qa|reject_cg_examples)\.(?:jpg|jpeg|png)$",
    re.IGNORECASE,
)
_COVER_FILE_RE = re.compile(r"^cover_(?:16x9|4x3|3x4)_.*\.(?:jpg|jpeg|png)$", re.IGNORECASE)


def find_package_handoff_for_image(image_path):
    """If image_path lives inside a preprocessing package/workspace, return its qa/preprocess/handoff.json."""
    cur = Path(image_path)
    parents = list(cur.parents)[:6]
    for base in parents:
        receipt = base / HANDOFF_RECEIPT
        if receipt.is_file():
            return receipt
    return None


def _infer_package_frame_slot(image_path, package_root):
    try:
        rel = Path(image_path).resolve().relative_to(Path(package_root).resolve()).as_posix()
    except (OSError, ValueError):
        return None, None, False
    m_frame = re.fullmatch(r"frames/([^/]+)/(first|last)\.png", rel)
    if m_frame:
        return m_frame.group(1), m_frame.group(2), False
    m_plate = re.fullmatch(re.escape(FINALE_PLATES_DIR) + r"/([^/]+)/(first|last)\.png", rel)
    if m_plate:
        return m_plate.group(1), m_plate.group(2), True
    return None, None, False


def load_verified_handoff(receipt):
    """Load and verify a preprocessing storyboard handoff receipt."""
    receipt_path = Path(receipt)
    if not receipt_path.is_file():
        raise ValueError(f"Preprocessing handoff receipt not found: {receipt_path}")
    record = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    if record.get("format") not in ACCEPTED_HANDOFF_FORMATS:
        raise ValueError(f"Unsupported preprocessing handoff format {record.get('format')!r}: {receipt_path}")
    if record.get("status") not in ("verified", "verified_local"):
        raise ValueError(f"Preprocessing handoff is not verified (status={record.get('status')!r}): {receipt_path}")
    if tuple(record.get("technical", {}).get("size", [])) != MASTER_SIZE:
        raise ValueError(f"Preprocessing handoff canvas differs from {MASTER_SIZE}: {receipt_path}")
    if "files_sha256" in record and preview_id(record, record["files_sha256"]) != record.get("preview_id"):
        raise ValueError(f"Preprocessing handoff differs from its confirmed preview_id: {receipt_path}")
    return record


def production_frame_hashes(record):
    """Return authorized full-res production frame hashes, lettered finale hashes, and cover hashes."""
    files = dict(record.get("files_sha256") or {})
    orders = record.get("orders") or {}
    finale_keys = {order[-1] for order in orders.values() if isinstance(order, list) and order}
    all_keys = {key for order in orders.values() if isinstance(order, list) for key in order}
    plates_meta = (record.get("visual") or {}).get("finale_plates") or {}

    authorized = {}
    lettered_finales = {}
    for key in sorted(all_keys):
        is_fin = key in finale_keys
        has_clean_plate = is_fin and (
            key in plates_meta
            or any(plate_file(key, side) in files for side in FRAME_SIDES)
        )
        for side in FRAME_SIDES:
            f_rel = frame_file(key, side)
            p_rel = plate_file(key, side)
            if has_clean_plate:
                p_sha = files.get(p_rel) or (plates_meta.get(key) or {}).get(side)
                if p_sha:
                    authorized[p_rel] = p_sha
                if f_rel in files:
                    lettered_finales[f_rel] = files[f_rel]
            elif f_rel in files:
                authorized[f_rel] = files[f_rel]

    covers = {rel: sha for rel, sha in files.items() if rel.startswith("covers/")}
    return {
        "authorized": authorized,
        "lettered_finales": lettered_finales,
        "covers": covers,
        "finale_keys": finale_keys,
        "all_keys": all_keys,
    }


def resolve_preprocess_shot_sources(handoff, shot_key, *, is_finale=False):
    """Return verified native 1920x1080 PNG paths and SHA-256 hashes for a shot in a preprocessing package."""
    receipt_path = Path(handoff)
    record = load_verified_handoff(receipt_path)
    pkg_root = receipt_path.parent.parent.parent
    info = production_frame_hashes(record)
    use_plate = bool(is_finale or shot_key in info["finale_keys"]) and any(
        plate_file(shot_key, s) in info["authorized"] for s in FRAME_SIDES
    )
    resolved = {}
    for side in FRAME_SIDES:
        rel = plate_file(shot_key, side) if use_plate else frame_file(shot_key, side)
        expected_sha = info["authorized"].get(rel)
        if not expected_sha:
            raise ValueError(f"Shot {shot_key!r} ({side}) is absent from preprocessing handoff {receipt_path}")
        full_path = pkg_root / rel
        if full_path.is_file():
            validate_production_frame(full_path, handoff=receipt_path, shot_key=shot_key, side=side, is_finale=is_finale)
        resolved[side] = {
            "rel": rel,
            "path": str(full_path),
            "exists": full_path.is_file(),
            "sha256": expected_sha,
        }
    return resolved


def validate_production_frame(
    path,
    *,
    handoff=None,
    shot_key=None,
    side=None,
    is_finale=False,
    min_size=MIN_SCRATCH_FRAME_SIZE,
):
    """Hard-block preprocessing thumbnails, NAS @eaDir sidecars, review boards, covers, and resized/re-encoded copies."""
    from PIL import Image

    img_path = Path(path)
    if not img_path.is_file():
        raise ValueError(f"Production frame not found: {img_path}")

    parts_low = [p.lower() for p in img_path.parts]
    name_low = img_path.name.lower()

    if (
        is_os_metadata(img_path)
        or any(p in OS_METADATA_DIRS or p.startswith("._") for p in parts_low)
        or "synophoto_thumb" in name_low
    ):
        raise ValueError(
            f"严禁使用预处理产物的缩略图去生产视频: blocked OS/NAS thumbnail or sidecar file '{img_path}'. "
            f"Use the native {MASTER_SIZE[0]}x{MASTER_SIZE[1]} PNG in frames/<key>/{{first,last}}.png (or refs/plates/<finale>/)."
        )

    has_qa_preprocess_dir = any(
        parts_low[i] == "qa" and i + 1 < len(parts_low) and parts_low[i + 1] == "preprocess"
        for i in range(len(parts_low))
    )
    in_covers_dir = len(parts_low) >= 2 and parts_low[-2] == "covers"
    in_thumb_dir = any(p in ("thumb", "thumbs", "thumbnail", "thumbnails", "缩略图") for p in parts_low[:-1])
    if (
        img_path.name == OVERVIEW_NAME
        or "分镜总览" in img_path.name
        or "缩略" in str(img_path)
        or in_thumb_dir
        or has_qa_preprocess_dir
        or _THUMB_SEGMENT_RE.search(img_path.stem)
        or _PREPROCESS_BOARD_RE.search(img_path.name)
    ):
        raise ValueError(
            f"严禁使用预处理产物的缩略图或总览/评审拼图去生产视频: blocked thumbnail/review board '{img_path}'. "
            f"Only native {MASTER_SIZE[0]}x{MASTER_SIZE[1]} PNGs from frames/<key>/{{first,last}}.png or refs/plates/<finale>/ are allowed."
        )

    if in_covers_dir or _COVER_FILE_RE.search(img_path.name):
        raise ValueError(
            f"严禁使用封面图去生产视频: '{img_path}' is a publishing cover (covers/*.jpg belongs only in publish_kit/). "
            f"Animate native {MASTER_SIZE[0]}x{MASTER_SIZE[1]} PNGs from frames/<key>/ or refs/plates/<finale>/."
        )

    actual_sha = hash_file(img_path)
    if actual_sha in BUILTIN_REJECTED_LEGACY_ANCHORS:
        meta = BUILTIN_REJECTED_LEGACY_ANCHORS[actual_sha]
        raise ValueError(f"Blocked blacklisted low-res/legacy reference '{img_path}' ({meta['name']}): {meta['reason']}")

    eff_handoff = Path(handoff) if handoff is not None else find_package_handoff_for_image(img_path)
    if eff_handoff is not None and shot_key is None:
        pkg_root = eff_handoff.parent.parent.parent
        inferred_key, inferred_side, inferred_plate = _infer_package_frame_slot(img_path, pkg_root)
        if inferred_key:
            shot_key = inferred_key
            side = side or inferred_side
            is_finale = bool(is_finale or inferred_plate)

    with Image.open(img_path) as im:
        fmt = (im.format or "").upper()
        w, h = im.size
        n_frames = getattr(im, "n_frames", 1)

    if n_frames != 1:
        raise ValueError(f"Expected a single still image for production frame, got {n_frames} frames: {img_path}")

    aspect = w / float(h) if h else 0.0
    if abs(aspect - (16.0 / 9.0)) > 0.025:
        raise ValueError(
            f"严禁使用缩略拼图或非 16:9 素材生产视频: '{img_path}' is {w}x{h} (aspect {aspect:.3f}, expected 16:9). "
            f"Never feed overview grids, contact sheets, or 4:3/3:4 crops into I2V."
        )

    if eff_handoff is not None:
        if (w, h) != MASTER_SIZE or fmt != "PNG":
            raise ValueError(
                f"严禁使用预处理产物的缩略图、降采样或重编码副本去生产视频: '{img_path}' is {w}x{h} {fmt or 'UNKNOWN'}, "
                f"expected byte-identical {MASTER_SIZE[0]}x{MASTER_SIZE[1]} PNG from confirmed preprocessing package ({eff_handoff})."
            )
        record = load_verified_handoff(eff_handoff)
        info = production_frame_hashes(record)
        if actual_sha in info["covers"].values():
            raise ValueError(
                f"严禁使用封面图去生产视频: '{img_path}' matches a preprocessing cover JPEG in {eff_handoff}."
            )
        eff_finale = bool(is_finale or (shot_key and shot_key in info["finale_keys"]))
        if actual_sha in info["lettered_finales"].values():
            raise ValueError(
                f"Finale clean-plate violation on '{img_path}': this file is the lettered target still frames/<finale>/*.png. "
                f"Animate the clean unlettered plate {FINALE_PLATES_DIR}/<finale>/{{first,last}}.png from {eff_handoff} instead."
            )
        if shot_key:
            use_plate = eff_finale and any(plate_file(shot_key, s) in info["authorized"] for s in FRAME_SIDES)
            candidates = (
                [plate_file(shot_key, side) if use_plate else frame_file(shot_key, side)]
                if side in FRAME_SIDES
                else [plate_file(shot_key, s) if use_plate else frame_file(shot_key, s) for s in FRAME_SIDES]
            )
            expected_hashes = {rel: info["authorized"][rel] for rel in candidates if rel in info["authorized"]}
            if not expected_hashes:
                raise ValueError(f"Shot {shot_key!r} is not an approved shot in preprocessing handoff {eff_handoff}")
            if actual_sha not in expected_hashes.values():
                raise ValueError(
                    f"严禁使用预处理产物的缩略图或篡改/重缩放图像去生产视频: '{img_path}' (sha256={actual_sha[:12]}...) "
                    f"does not match confirmed {MASTER_SIZE[0]}x{MASTER_SIZE[1]} PNG {list(expected_hashes.keys())} in {eff_handoff}."
                )
            matched_rel = next(rel for rel, sha in expected_hashes.items() if sha == actual_sha)
        else:
            if actual_sha not in info["authorized"].values():
                raise ValueError(
                    f"严禁使用预处理产物的缩略图或未授权图像去生产视频: '{img_path}' (sha256={actual_sha[:12]}...) "
                    f"does not match any authorized {MASTER_SIZE[0]}x{MASTER_SIZE[1]} frame/plate in {eff_handoff}."
                )
            matched_rel = next(rel for rel, sha in info["authorized"].items() if sha == actual_sha)
        return {
            "path": str(img_path),
            "width": w,
            "height": h,
            "format": fmt,
            "sha256": actual_sha,
            "handoff": str(eff_handoff),
            "matched_handoff_file": matched_rel,
        }

    if w < int(min_size[0]) or h < int(min_size[1]):
        raise ValueError(
            f"严禁使用低分辨率缩略图去生产视频: '{img_path}' is {w}x{h}, below minimum production frame size "
            f"{min_size[0]}x{min_size[1]} (native {MASTER_SIZE[0]}x{MASTER_SIZE[1]} required for preprocessing frames)."
        )
    return {
        "path": str(img_path),
        "width": w,
        "height": h,
        "format": fmt,
        "sha256": actual_sha,
        "handoff": None,
        "matched_handoff_file": None,
    }


def verify_preprocess_frames(inputs, handoff, *, required_keys=None, finale_keys=()):
    """Audit staged local directories or frame files against a confirmed preprocessing handoff."""
    receipt_path = Path(handoff)
    record = load_verified_handoff(receipt_path)
    info = production_frame_hashes(record)
    pkg_root = receipt_path.parent.parent.parent

    collected = []
    issues = []
    for raw in inputs:
        target = Path(raw)
        if not target.exists():
            issues.append(f"Input path does not exist: {target}")
            continue
        if target.is_file():
            collected.append(target)
            continue
        # If someone points at the package root itself, check only frames/ and refs/plates/ rather than covers/
        scan_roots = (
            [d for d in (target / "frames", target / FINALE_PLATES_DIR) if d.is_dir()]
            if (target / HANDOFF_RECEIPT).is_file() and target.resolve() == pkg_root.resolve()
            else [target]
        )
        for sroot in scan_roots:
            try:
                inside_pkg = sroot.resolve().is_relative_to(pkg_root.resolve())
            except (OSError, ValueError):
                inside_pkg = False
            for dirpath, dirnames, filenames in os.walk(sroot):
                if inside_pkg:
                    dirnames[:] = [d for d in sorted(dirnames) if d.lower() not in OS_METADATA_DIRS]
                else:
                    dirnames.sort()
                for fn in sorted(filenames):
                    fp = Path(dirpath) / fn
                    if inside_pkg and is_os_metadata(fp):
                        continue
                    if inside_pkg:
                        try:
                            rel_pkg = fp.resolve().relative_to(pkg_root.resolve()).as_posix()
                            if rel_pkg in info["lettered_finales"]:
                                continue
                        except (OSError, ValueError):
                            pass
                    if fp.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"} or "synophoto_thumb" in fn.lower():
                        collected.append(fp)

    if not collected and not issues:
        issues.append("No frame images found in supplied inputs")

    verified = []
    seen_rels = set()
    eff_finales = set(finale_keys or ()) | set(info["finale_keys"])
    for fp in collected:
        try:
            res = validate_production_frame(fp, handoff=receipt_path)
            verified.append(res)
            if res.get("matched_handoff_file"):
                seen_rels.add(res["matched_handoff_file"])
        except (ValueError, OSError) as exc:
            issues.append(str(exc))

    missing_required = []
    for key in required_keys or ():
        is_fin = key in eff_finales
        use_plate = is_fin and any(plate_file(key, s) in info["authorized"] for s in FRAME_SIDES)
        first_rel = plate_file(key, "first") if use_plate else frame_file(key, "first")
        if first_rel not in seen_rels:
            missing_required.append(first_rel)
    if missing_required:
        issues.append(
            f"Missing verified {MASTER_SIZE[0]}x{MASTER_SIZE[1]} preprocessing start frame(s) for manifest shots: {missing_required}"
        )

    return {
        "status": "passed" if not issues else "failed",
        "handoff": str(receipt_path),
        "checked_count": len(collected),
        "verified_count": len(verified),
        "matched_files": sorted(seen_rels),
        "issues": issues,
    }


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


def voice_offset_s(manifest):
    """Keep the historical default for existing edits without a spoken title."""
    default = BRAND["composition_laws"]["opening_breathing_lead_in_s"] if "opening_quote" in manifest else 3.50
    return float(manifest.get("voice_offset_s", default))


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

    The credit and poem use the same recitation register.
    Appreciation narration (`role == 'narration'`) uses the standard [3.15, 3.50] (ideal 3.30) window
    for concise scripts and automatically steps up cleanly for longer commentary via
    `narration_dsp.long_narration_tiers`, or honors explicit job/segment overrides capped at `max_explicit_cps`.
    """
    tokens = brand if isinstance(brand, dict) else BRAND
    audio = tokens.get("audio_cctv1_locked") or {}
    if role in RECITATION_ROLES:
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
