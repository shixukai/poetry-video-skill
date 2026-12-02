"""Promote a creator-confirmed local preview into the preprocessing folder and audit that folder.

The preprocessing folder only ever receives one complete standard package per poem. The package is
assembled and verified in a short-lived ``.preprocess-transfer-*`` sibling, then exposed with a single
rename. Nothing else is written there: no reservations, locks, working files or partial copies.
"""
import os
import shutil
import stat
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

from episode_standards import (ACCEPTED_HANDOFF_FORMATS, COVER_LAYOUTS, EDIT_FILES, EDITIONS, FRAME_SIDES, HANDOFF_FORMAT,
                               HANDOFF_RECEIPT, LEGACY_HANDOFF_FORMAT, MASTER_SIZE, PREVIOUS_HANDOFF_FORMAT,
                               STORYBOARD_NAME, TRANSFER_PREFIX, frame_file, is_os_metadata, package_files, plate_file,
                               preview_id, reviewed_cover_files)
from PIL import Image
from frame_review import check_image, file_hash
from finale_template import template_digest
from finale_reference import checked_record
from poem_index import episode_slug
from preprocess import (DELIVERY_RECORD, LOCAL_RECEIPT, check_folder_name, in_preprocess_root, preprocess_root,
                        preprocessing_matches, process_project, read_json, require, write_json)


FONTS = Path(__file__).resolve().parents[2] / "shared" / "assets" / "fonts"
RECEIPT_FIELDS = ("author", "title", "standard_name", "technical", "visual", "orders", "sha256", "preview_id")


def check_standard_frame(path):
    with path.open("rb") as stream:
        header = stream.read(26)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and header[24:26] == bytes((8, 2)),
            f"Standard frames must be opaque 8-bit RGB PNGs: {path}")
    check_image(path, MASTER_SIZE)


def folder_files(folder, *, ignore_os_metadata=False, metadata_out=None):
    """Relative path -> absolute path for every regular file; links and other entries are rejected."""
    files = {}

    def visit(directory):
        for path in directory.iterdir():
            if ignore_os_metadata and is_os_metadata(path):
                if metadata_out is not None:
                    metadata_out.append(path.relative_to(folder).as_posix())
                continue
            info = path.lstat()
            redirected = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            require(not stat.S_ISLNK(info.st_mode) and not redirected, f"Linked entry in episode package: {path}")
            if stat.S_ISDIR(info.st_mode):
                visit(path)
            else:
                require(stat.S_ISREG(info.st_mode), f"Expected a regular episode file: {path}")
                files[path.relative_to(folder).as_posix()] = path

    visit(folder)
    return files


def episode_file(folder, name):
    relative = Path(name)
    require(not relative.anchor and ".." not in relative.parts, f"Invalid episode file: {name}")
    path = folder / relative
    require(path.resolve(strict=True) == path and path.is_file(), f"Expected a regular episode file: {path}")
    return path


def package_sources(report):
    """Delivery name -> name in the local workspace."""
    sources = {name: name for name in report["sha256"]}
    for key, sides in (report.get("finale_plate_sources") or {}).items():
        for side, original in sides.items():
            sources[plate_file(key, side)] = original
    sources.update({name: name for name in reviewed_cover_files(report["visual"]["covers"])})
    sources[STORYBOARD_NAME] = report["storyboard"]
    sources.update({name: report["edit_lists"][edition] for edition, name in EDIT_FILES.items()})
    return sources


def preview_files(episode, report):
    """SHA-256 of every package file the creator reviews, under its standard delivery name."""
    files = {name: file_hash(episode_file(episode, original)) for name, original in package_sources(report).items()}
    for name, checksum in reviewed_cover_files(report["visual"]["covers"]).items():
        require(files[name] == checksum, f"The cover changed after visual review: {name}")
    for key, sides in (report.get("visual", {}).get("finale_plates") or {}).items():
        for side, checksum in sides.items():
            name = plate_file(key, side)
            require(files.get(name) == checksum, f"Clean closing plate changed after visual review: {name}")
    return files


def check_package(folder, *, strict=False):
    """Read-only verification of one standard package. Returns its receipt; raises on any deviation."""
    receipt_path = folder / HANDOFF_RECEIPT
    require(receipt_path.is_file(), f"Not a standard preprocessing package (no {HANDOFF_RECEIPT}): {folder}")
    report = read_json(receipt_path)
    version = report.get("format")
    require(version in ACCEPTED_HANDOFF_FORMATS and report.get("contents") == "deliverables",
            f"Unknown preprocessing package format: {folder}")
    require((report.get("status"), report.get("delivery_status")) == ("verified", "delivered"),
            f"The package receipt is not a confirmed delivery: {receipt_path}")
    expected_name = episode_slug(report["author"], report["title"])
    require(folder.name == expected_name and report.get("standard_name") == expected_name,
            f"Standard package folder name must be {expected_name!r}, got {folder.name!r}")
    orders = report["orders"]
    keys = {key for edition in EDITIONS for key in orders[edition]}
    require(keys and all(orders[edition] for edition in EDITIONS), "The receipt needs both edit orders")
    finales = {orders[edition][-1] for edition in EDITIONS}
    reviews = report["visual"].get("covers")
    if version == LEGACY_HANDOFF_FORMAT:
        require(reviews is None, "Unexpected covers in a v1 storyboard package")
    covers = reviewed_cover_files(reviews) if version in (PREVIOUS_HANDOFF_FORMAT, HANDOFF_FORMAT) else {}
    plates_map = report["visual"].get("finale_plates")
    if version in (LEGACY_HANDOFF_FORMAT, PREVIOUS_HANDOFF_FORMAT):
        require(plates_map is None, f"Unexpected clean closing plates in a {version} storyboard package")
        plates = set()
    else:
        plates = {plate_file(key, side) for key in finales for side in FRAME_SIDES}
    expected = package_files(keys, covers, plates)
    os_metadata = []
    actual = folder_files(folder, ignore_os_metadata=not strict, metadata_out=os_metadata)
    extra, missing = sorted(set(actual) - expected), sorted(expected - set(actual))
    require(not extra, f"Unexpected file in standard delivery: {', '.join(extra)}")
    require(not missing, f"Missing file in standard delivery: {', '.join(missing)}")
    files = report["files_sha256"]
    require(set(files) == expected - {HANDOFF_RECEIPT}, "The receipt must list every package file")
    frames = {frame_file(key, side) for key in keys for side in FRAME_SIDES}
    require(report["sha256"] == {name: files[name] for name in frames}, "Frame hashes differ inside the receipt")
    for name, checksum in covers.items():
        require(files[name] == checksum, f"Reviewed cover hash differs inside the receipt: {name}")
    for name, checksum in files.items():
        require(file_hash(actual[name]) == checksum, f"Delivered file failed SHA-256 verification: {actual[name]}")
        if name in frames or name in plates:
            check_standard_frame(actual[name])
    for variant, row in (reviews or {}).items():
        with Image.open(actual["covers/" + row["file"]]) as image:
            require(image.format == "JPEG" and image.size == tuple(COVER_LAYOUTS[variant][1]),
                    f"{variant}: wrong delivered cover format or dimensions")
            image.load()
    require(preview_id(report, files) == report.get("preview_id"), "The package differs from the confirmed preview")
    require(tuple(report["technical"]["size"]) == MASTER_SIZE and report["technical"]["image_count"] == len(frames),
            "Incorrect standard dimensions or image count")
    visual = report["visual"]
    require(visual.get("finale_text") == {key: {side: files[frame_file(key, side)] for side in FRAME_SIDES}
                                          for key in finales},
            "Missing the readable full-poem finale review for these frames")
    if version == HANDOFF_FORMAT:
        require(visual.get("finale_plates") == {key: {side: files[plate_file(key, side)] for side in FRAME_SIDES}
                                                for key in finales},
                "Missing the verified clean closing-card plates for these finale shots")
        for key in finales:
            for side in FRAME_SIDES:
                require(files[plate_file(key, side)] != files[frame_file(key, side)],
                        f"{key}/{side}: clean closing plate matches the lettered finale frame")
    require(set(visual.get("finale_cards", {})) == finales == set(visual.get("finale_template_sha256", {})),
            "Missing the approved finale specification")
    for key, card in visual["finale_cards"].items():
        require(template_digest(card, MASTER_SIZE, FONTS) == visual["finale_template_sha256"][key],
                f"The shared finale template or fonts changed after {key} was approved. Re-export from the workspace.")
        assessment = checked_record(card, visual.get("finale_typography"))
    if assessment["status"] == "reference_verified":
        require(set(assessment["endpoints"]) == {frame_file(key, side) for key in finales for side in FRAME_SIDES},
                "Named-master typography evidence must cover every approved finale endpoint")
    visual.setdefault("finale_typography", assessment)
    for edition, name in EDIT_FILES.items():
        shots = read_json(actual[name])["shots"]
        require([row["keyframe"] for row in shots] == orders[edition] and shots[-1].get("span") == "finale",
                f"Edit order or final shot differs in {name}")
    if os_metadata:
        report = {**report, "os_metadata": sorted(os_metadata)}
    return report


@contextmanager
def transfer_folder(root, report):
    """A temporary sibling in the preprocessing root; always removed, even after a failed transfer."""
    temporary = Path(mkdtemp(prefix=TRANSFER_PREFIX, dir=root))
    try:
        yield temporary
    finally:
        for attempt in range(3):
            shutil.rmtree(temporary, ignore_errors=True)
            if not temporary.exists():
                break
            time.sleep(0.5 * (attempt + 1))
        if temporary.exists():
            report["cleanup_pending"] = str(temporary)


def deliver(source, production, *, approved_preview, replace=False, requested_master=None):
    """Copy the confirmed local preview, as a standard package, to ``<preprocessing>/<作者>_<诗题>/``."""
    require(source.is_dir(), f"Local workspace not found: {source}")
    require(not in_preprocess_root(source), "Deliver from a local workspace outside the preprocessing folder")
    local = source / LOCAL_RECEIPT
    receipt = read_json(local) if local.is_file() else {}
    require(receipt.get("status") == "verified_local" and receipt.get("preview_id"),
            "Run verify on the local workspace and show that preview to the creator first")
    require(receipt["preview_id"] == approved_preview,
            "This is not the preview the creator confirmed. Show the current local preview and obtain confirmation.")
    # Re-run every check without writing, so nothing changed since the creator looked at it.
    verified = process_project("verify", source, production, read_only=True, requested_master=requested_master)
    files = preview_files(source, verified)
    require(verified["preview_id"] == approved_preview == preview_id(verified, files),
            "The local preview changed after confirmation. Verify, show the new version and confirm again.")
    require(tuple(verified["technical"]["size"]) == MASTER_SIZE,
            f"Standard delivery requires {MASTER_SIZE[0]}x{MASTER_SIZE[1]} frames")
    for name in verified["sha256"]:
        check_standard_frame(episode_file(source, name))
    for sides in (verified.get("finale_plate_sources") or {}).values():
        for original in sides.values():
            check_standard_frame(episode_file(source, original))

    root = preprocess_root()
    name = check_folder_name(episode_slug(verified["author"], verified["title"]))
    destination = root / name
    require(destination.resolve() == destination, f"Episode folder redirects outside {root}: {destination}")
    others = [m for m in preprocessing_matches(verified["author"], verified["title"], [("preprocessing", root)],
                                               exclude=[destination])
              if m["match_type"] in ("exact", "likely")]
    require(not others, "The same poem already exists in the preprocessing folder as "
            + ", ".join(m["project"] for m in others) + ". Resolve it with the creator; nothing was written.")

    package = {field: verified[field] for field in RECEIPT_FIELDS if field in verified}
    package.update(format=HANDOFF_FORMAT, contents="deliverables", standard_name=name, storyboard=STORYBOARD_NAME,
                   edit_lists=dict(EDIT_FILES), files_sha256=files, status="verified", delivery_status="delivered",
                   delivered_at=datetime.now(timezone.utc).isoformat())
    package.pop("overview", None)
    replaced = False
    if destination.exists():
        try:
            existing = check_package(destination, strict=False)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"{destination} exists but is not a valid standard package ({exc}). "
                             "It was left untouched; ask the creator how to clear it.") from exc
        if existing["preview_id"] == approved_preview:
            record_delivery(source, destination, existing)
            return {**existing, "status": "already_delivered", "episode_dir": str(destination)}
        require(replace, f"{destination} holds an earlier confirmed version. Rerun with --replace only after the "
                "creator confirmed replacing it with this preview.")
        replaced = True

    # Apply current authoring requirements only when actually writing a package.
    missing_fields = verified.get("missing_storyboard_fields") or []
    require(not missing_fields,
            "Complete the storyboard before delivery (remove 待补 placeholders): " + ", ".join(missing_fields))

    report = {}
    with transfer_folder(root, report) as temporary:
        staging = temporary / name
        for target_name, original in package_sources(verified).items():
            target = staging / target_name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(episode_file(source, original), target)
        write_json(staging / HANDOFF_RECEIPT, package)
        check_package(staging, strict=True)
        if replaced:
            retired = temporary / ".replaced"
            os.replace(destination, retired)
            try:
                os.replace(staging, destination)
            except OSError:
                os.replace(retired, destination)
                raise
        else:
            require(not destination.exists(), f"{destination} appeared during the transfer; nothing was replaced")
            os.replace(staging, destination)
    keys = {key for edition in EDITIONS for key in verified["orders"][edition]}
    plates = {plate_file(key, side) for key in verified["visual"]["finale_plates"] for side in FRAME_SIDES}
    expected = package_files(keys, reviewed_cover_files(verified["visual"]["covers"]), plates)
    require(set(folder_files(destination, ignore_os_metadata=True)) == expected,
            f"Unexpected content after the transfer into {destination}")
    record_delivery(source, destination, package)
    status = "delivered_cleanup_pending" if report.get("cleanup_pending") else "delivered"
    return {**package, **report, "status": status, "replaced": replaced, "episode_dir": str(destination)}


def record_delivery(source, destination, package):
    write_json(source / DELIVERY_RECORD, {"destination": str(destination), "preview_id": package["preview_id"],
                                          "delivered_at": package.get("delivered_at"),
                                          "files_sha256": package["files_sha256"]})


def receipt_format(folder):
    try:
        return read_json(folder / HANDOFF_RECEIPT).get("format")
    except (OSError, ValueError, AttributeError):
        return None


def audit(root):
    """Read-only inventory of the preprocessing folder against the standard package contract."""
    standard, invalid, nonstandard, stray, interrupted, os_metadata = [], [], [], [], [], []
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if is_os_metadata(entry):
            os_metadata.append(entry.name)
        elif entry.is_dir() and entry.name.startswith(TRANSFER_PREFIX):
            interrupted.append(entry.name)
        elif not entry.is_dir():
            stray.append(entry.name)
        elif receipt_format(entry) in ACCEPTED_HANDOFF_FORMATS:
            try:
                check_package(entry, strict=False)
                standard.append(entry.name)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                invalid.append({"name": entry.name, "reason": str(exc)})
        else:
            try:
                count = sum(1 for p in entry.rglob("*") if p.is_file() and not is_os_metadata(p))
            except OSError:
                count = None
            nonstandard.append({"name": entry.name, "files": count,
                                "top_level": sorted(p.name for p in entry.iterdir() if not is_os_metadata(p))})
    clean = not (invalid or nonstandard or stray or interrupted)
    return {"status": "clean" if clean else "needs_attention", "preprocess_dir": str(root),
            "standard_packages": standard, "invalid_packages": invalid, "nonstandard_folders": nonstandard,
            "stray_files": stray, "interrupted_transfers": interrupted, "os_metadata": os_metadata}
