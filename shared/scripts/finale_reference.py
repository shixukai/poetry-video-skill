"""Check a requested master against its decoded hold and the candidate's channel typography."""
import hashlib
import json
import math
import re
import subprocess

from episode_standards import MASTER_SIZE, hash_file, plan_card
from finale_template import column_metrics, finale_ink
from screen_typography import column_title_px, sizes, title_parts


# Antialiasing and video compression can change edge pixels. Check each column
# separately so that the many verse strokes cannot conceal a missing title.
MIN_STROKE_F1 = 0.88


def type_profile(card):
    count = len(card["columns"])
    px = sizes(card["title"], count, card.get("title_size"))
    col_gap, char_gap = column_metrics(count)
    return {"title_px": px["title"], "verse_px": px["verse"], "column_gap_px": col_gap,
            "character_gap_px": char_gap,
            "secondary_title_px": [column_title_px("secondary_title", part) for part in title_parts(card["title"])[1:]]}


def reference_card(reference):
    if not isinstance(reference, dict) or not isinstance(reference.get("file"), str) or not reference["file"].strip():
        raise ValueError("finale_reference requires the file of the named encoded master")
    if not re.fullmatch("[0-9a-f]{64}", str(reference.get("sha256", ""))):
        raise ValueError("finale_reference requires the master's lowercase SHA-256")
    ts = reference.get("at_s")
    if type(ts) not in (int, float) or not math.isfinite(ts) or ts < 0:
        raise ValueError("finale_reference.at_s must identify the fully visible hold in seconds")
    layout = reference.get("card")
    if not isinstance(layout, dict) or not isinstance(layout.get("columns"), list) or not all(
            isinstance(line, str) for line in layout["columns"]):
        raise ValueError("finale_reference.card requires the reference master's on-screen title, author and verse columns")
    # A master reference describes the displayed text and has no recitation timeline.
    displayed = {key: value for key, value in layout.items() if key != "display_from_beat"}
    return plan_card([{"role": "poem", "text": "".join(layout["columns"])}], displayed, {})


def assess_typography(card, reference=None):
    """Planning can reject incompatible sizes. Only an inspected master can establish a match."""
    profile = type_profile(card)
    if reference is None:
        return {"status": "template_only", "typography": profile}
    ref_card = reference_card(reference)
    expected = type_profile(ref_card)
    differences = [f"{key} {actual} vs {expected[key]}" for key, actual in profile.items() if actual != expected[key]]
    if differences:
        raise ValueError(f"Finale typography differs from {ref_card['title']} (episode vs reference, px): "
                         + ", ".join(differences))
    return {"status": "reference_pending", "typography": profile, "reference": reference}


def decode_hold(reference, base):
    from PIL import Image

    master = (base / reference["file"]).resolve()
    if not master.is_file():
        raise ValueError(f"Named master not found: {master}")
    original = master.stat()
    if hash_file(master) != reference["sha256"]:
        raise ValueError(f"Named master missing or SHA-256 changed: {master}")
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "format=format_name,duration:stream=width,height", "-of", "json", str(master)],
                           capture_output=True)
    if probe.returncode:
        raise ValueError(f"Cannot read the named master: {master}")
    media = json.loads(probe.stdout)
    video = next(iter(media.get("streams", [])), {})
    fmt = media.get("format", {})
    if ("mp4" not in fmt.get("format_name", "").split(",")
            or (video.get("width"), video.get("height")) != MASTER_SIZE
            or not reference["at_s"] < float(fmt.get("duration", 0))):
        raise ValueError(f"Expected a native {MASTER_SIZE} MP4 with a frame at {reference['at_s']} s: {master}")
    decoded = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(reference["at_s"]), "-i", str(master),
                              "-map", "0:v:0", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"],
                             capture_output=True)
    if decoded.returncode or len(decoded.stdout) != MASTER_SIZE[0] * MASTER_SIZE[1] * 3:
        raise ValueError(f"Cannot decode the named master's hold at {reference['at_s']} s: {master}")
    current = master.stat()
    if (original.st_ino, original.st_size, original.st_mtime_ns) != (current.st_ino, current.st_size, current.st_mtime_ns):
        raise ValueError(f"The named master changed during decoding: {master}")
    return Image.frombytes("RGB", MASTER_SIZE, decoded.stdout)


def inspect_ink(frame, mask, card):
    """Compare the silhouettes of rendered title/verse strokes with actual native image pixels."""
    import numpy as np
    from PIL import ImageColor

    if frame.size != MASTER_SIZE or mask.size != MASTER_SIZE:
        raise ValueError(f"Inspect finale typography on the native {MASTER_SIZE} pixel grid")
    rgba = np.asarray(mask.convert("RGBA"))
    ink = ImageColor.getrgb(finale_ink(card.get("dark_theme")))
    rgb = np.asarray(frame.convert("RGB"), dtype=np.int16)
    # Sample high-coverage strokes. The RGB tolerance includes compressed ink edges.
    visible = np.abs(rgb - ink).max(axis=2) < 54
    scores = {}
    for role, channel in (("title", 0), ("verse", 1)):
        strokes = (rgba[:, :, channel] == 255) & (rgba[:, :, 3] >= 220)
        xs = np.flatnonzero(strokes.any(axis=0))
        if not len(xs):
            raise ValueError(f"No {role} glyphs in the rendered reference mask")
        overlaps = []
        for band in np.split(xs, np.flatnonzero(np.diff(xs) > 8) + 1):
            left, right = int(band[0]), int(band[-1]) + 1
            ys = np.flatnonzero(strokes[:, left:right].any(axis=1))
            rows = slice(max(0, int(ys[0]) - 2), int(ys[-1]) + 3)
            cols = slice(max(0, left - 2), right + 2)
            expected, observed = strokes[rows, cols], visible[rows, cols]
            overlap = 2 * (expected & observed).sum() / (expected.sum() + observed.sum())
            if overlap < MIN_STROKE_F1:
                raise ValueError(f"Decoded frame differs from the {role} lettering of {card['title']} at x={left}: "
                                 f"stroke overlap {overlap:.3f}, minimum {MIN_STROKE_F1}")
            overlaps.append(float(overlap))
        scores[role] = round(min(overlaps), 4)
    return scores


def inspect_reference(reference, base, fonts, *, save_frame=None):
    from finale_raster import lettering

    card = reference_card(reference)
    frame = decode_hold(reference, base)
    mask = lettering(MASTER_SIZE, card, fonts, ink_mask=True)
    evidence = {"frame_sha256": hashlib.sha256(frame.tobytes()).hexdigest(),
                "stroke_f1": inspect_ink(frame, mask, card)}
    if save_frame is not None:
        frame.save(save_frame, format="PNG")
    return evidence


def inspect_candidate_frames(card, paths, fonts):
    from PIL import Image
    from finale_raster import lettering

    mask = lettering(MASTER_SIZE, card, fonts, ink_mask=True)
    results = {}
    for name, path in paths.items():
        with Image.open(path) as frame:
            results[name] = inspect_ink(frame, mask, card)
    return results


def valid_scores(scores):
    return (isinstance(scores, dict) and set(scores) == {"title", "verse"}
            and all(type(v) in (int, float) and MIN_STROKE_F1 <= v <= 1 for v in scores.values()))


def valid_evidence(evidence):
    return (isinstance(evidence, dict) and re.fullmatch("[0-9a-f]{64}", str(evidence.get("frame_sha256", "")))
            and valid_scores(evidence.get("stroke_f1")))


def checked_record(card, record):
    """Validate the portable result saved with the exact preview, also for a production import."""
    if record is None:  # Receipts written before named-master comparisons existed.
        return assess_typography(card)
    if not isinstance(record, dict):
        raise ValueError("Invalid finale typography receipt")
    assessment = assess_typography(card, record.get("reference"))
    if assessment["status"] == "template_only":
        if record != assessment:
            raise ValueError("A template-only receipt cannot certify a reference master")
        return assessment
    valid = (record.get("status") == "reference_verified" and record.get("typography") == assessment["typography"]
             and valid_evidence(record.get("evidence")) and isinstance(record.get("endpoints"), dict) and record["endpoints"]
             and all(valid_scores(pair) for pair in record["endpoints"].values()))
    if not valid:
        raise ValueError("Named finale reference needs verified decoded title and verse evidence")
    return record


def require_master(assessment, requested_title):
    if requested_title is None:
        return
    reference = assessment.get("reference")
    if not isinstance(reference, dict) or (requested_title and reference_card(reference)["title"] != requested_title):
        target = repr(requested_title) if requested_title else "for this comparison"
        raise ValueError(f"The requested master {target} is missing from finale_reference. "
                         "An episode-template check cannot certify a named master.")
