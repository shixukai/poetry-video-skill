"""Review the depicted view separately from body motion and technical stability."""

from episode_standards import hash_file


# A positive direction for each family; retain the shot's own route and fixed landmarks.
DIRECTIONS = {
    "slow_dolly_in": "The viewpoint advances; nearer fixed edges spread faster than distant features.",
    "pull_back_reveal": "The viewpoint retreats; nearer edges recede and reveal the same surrounding set.",
    "lateral_track": "The viewpoint travels sideways; nearby fixed edges cross the distant set in depth order.",
    "follow_track": "The viewpoint travels with the subject; ground and fixed landmarks pass in depth order.",
    "arc_orbit": "The viewpoint arcs around the subject; the visible sides and overlaps of fixed forms change together.",
    "crane_rise": "The viewpoint rises; nearby edges uncover surfaces behind them.",
    "crane_descend": "The viewpoint descends; the ground angle and overlap of fixed edges change together.",
    "pan_sweep": "The view sweeps horizontally across the set; fixed landmarks enter and leave in order.",
    "tilt_follow": "The view turns vertically; fixed landmarks sweep together toward the landing composition.",
    "rack_focus": "The framing holds as sharpness transfers between the two planned depth planes.",
    "locked_still": "The viewpoint holds; fixed landmarks keep their framing and scale.",
}


ALLOWED_CAMERA_MOVES = tuple(DIRECTIONS)


def camera_design_issues(shot):
    """A still actor is not necessarily a still camera. Check even unoccupied views."""
    def label(value):
        return value.strip().lower() if isinstance(value, str) else ""
    move = label(shot.get("camera_move"))
    delta = label(shot.get("endpoint_delta_type"))
    if move not in ALLOWED_CAMERA_MOVES:
        return [f"shot/{shot['key']}: missing or invalid camera_move"]
    notes = shot.get("storyboard")
    span = label(shot.get("acting_span") or (notes.get("acting_span") if isinstance(notes, dict) else None))
    if span == "wide_pose" and (move != "locked_still" or delta != "same_frame_acting"):
        return [f"shot/{shot['key']}: wide_pose requires locked_still and same_frame_acting"]
    allowed = ("same_frame_acting", "deliberate_hold") if move == "locked_still" else ("camera_progression",)
    if delta not in allowed:
        return [f"shot/{shot['key']}: {move} requires endpoint_delta_type={' or '.join(allowed)}"]
    return []


def view_direction(move):
    return DIRECTIONS[move] + " Each landmark stays rooted in the set; only the specified action moves within it."


def pending_view(clip=None):
    """Offer a blank form, never a pre-selected verdict."""
    row = {"observed_move": "", "set_behavior": "", "landmark_a": "", "landmark_b": "",
           "subject": "", "subject_grounded": False}
    if clip is not None:
        row.update(sha256=hash_file(clip), watched_1x=False, continuous=False, interior_frame=None)
    return row


def _normalize(note):
    return "".join(char for char in note.casefold() if char.isalnum()) if isinstance(note, str) else ""


def _reject_conflict(row, label):
    if any(key in row and row[key] not in ("pass", "passed") for key in ("result", "status")):
        raise ValueError(f"{label}: camera_review contains a conflicting decision")


def require_view(move, row, label, *, clip=None):
    """Check the review contract, not the truth of a visual observation."""
    if move not in ALLOWED_CAMERA_MOVES:
        raise ValueError(f"{label}: supply camera_move from the approved storyboard before building")
    if not isinstance(row, dict) or row.get("observed_move") != move:
        raise ValueError(f"{label}: camera_review must show {move}; reject object-only or uncertain substitutes")
    _reject_conflict(row, label)
    expected = {"locked_still": ("fixed",), "rack_focus": ("focus_transfer",),
                "pan_sweep": ("sweep",), "tilt_follow": ("sweep",)}.get(
                    move, ("parallax", "perspective", "occlusion"))
    if row.get("set_behavior") not in expected:
        raise ValueError(f"{label}: {move} requires visible set_behavior: {' or '.join(expected)}")
    if row.get("subject_grounded") is not True:
        raise ValueError(f"{label}: camera_review requires a grounded subject or physically justified independent motion")
    notes = {_normalize(note) for note in (
        "ok", "pass", "passed", "fail", "failed", "true", "false", "none", "n/a", "unknown", "pending",
        "tbd", "todo", "uncertain", "not reviewed", "not verified", "待补", "待定", "同上", "通过", "不确定",
        "未知", "不清楚", "未通过", "未核实", "待核", "无法判断", "默认模板", "未审核", "不适用", "待复核",
        "未观察", "未观看", "未确认",
        "landmark_a", "landmark_b", "subject", *ALLOWED_CAMERA_MOVES, *expected)}
    for key in ("landmark_a", "landmark_b", "subject"):
        value = _normalize(row.get(key))
        if len(value) < 3 or value in notes or value.isdigit():
            raise ValueError(f"{label}: camera_review.{key} needs a distinct visible observation")
        notes.add(value)
    if clip is not None:
        if row.get("watched_1x") is not True or row.get("continuous") is not True:
            raise ValueError(f"{label}: camera_review requires uninterrupted motion verified at 1x")
        require_interior(row, label)
        if row.get("sha256") != hash_file(clip):
            raise ValueError(f"{label}: stale camera_review; review the actual clip again")


def require_interior(row, label, start=0, end=None):
    frame = row.get("interior_frame")
    if type(frame) is not int or frame <= start or (end is not None and frame >= end - 1):
        raise ValueError(f"{label}: record a zero-based interior_frame inspected during playback")


def bind_approved_moves(shots, moves):
    """Recover the confirmed plan without needing the author's private keyframes spec."""
    for shot in shots:
        key = shot.get("keyframe")
        if key in moves:
            if "camera_move" in shot and shot["camera_move"] != moves[key]:
                raise ValueError(f"{key}: camera_move differs from the approved storyboard")
            shot["camera_move"] = moves[key]
        if "camera_move" in shot and shot["camera_move"] not in ALLOWED_CAMERA_MOVES:
            raise ValueError(f"{key}: invalid camera_move")


def pending_master(master, shots):
    """Raw clip review cannot vouch for trims, stabilization or overlays in an edition."""
    return {"sha256": hash_file(master), "watched_1x": False,
            "shots": [{"file": shot["file"], "keyframe": shot.get("keyframe"),
                       "planned": shot.get("camera_move"), "continuous": False, "interior_frame": None,
                       **pending_view()} for shot in shots if needs_review(shot)]}


def needs_review(shot):
    return shot.get("span") != "finale" or "camera_move" in shot


def require_master_view(master, report, *, approved=None, orders=None):
    """Verify that staged bytes and each shot still match the encoded review."""
    if not isinstance(report, dict) or report.get("master") != master.name:
        raise ValueError(f"{master.name}: supply the matching <master_stem>_cuts.json with encoded camera_review")
    review = report.get("camera_review")
    if not isinstance(review, dict) or review.get("sha256") != hash_file(master):
        raise ValueError(f"{master.name}: missing or stale encoded camera_review")
    _reject_conflict(review, master.name)
    if review.get("watched_1x") is not True:
        raise ValueError(f"{master.name}: watch the full encoded edition at 1x before staging")
    rows = review.get("shots")
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"{master.name}: missing encoded shot reviews")
    files = [row.get("file") for row in rows]
    cuts = report.get("cuts")
    finale = report.get("finale_file")
    sequence = files + ([finale] if finale else [])
    if (any(not isinstance(f, str) or not f.strip() for f in files) or len(set(files)) != len(files)
            or files != report.get("camera_files") or not isinstance(cuts, list)
            or len(sequence) != len(cuts) + 1 or (finale and (not isinstance(finale, str) or finale in files))
            or any(not isinstance(cut, dict) or cut.get("from") != files[i]
                   or cut.get("to") != sequence[i + 1] for i, cut in enumerate(cuts))):
        raise ValueError(f"{master.name}: incomplete encoded camera_review")
    keys = [row.get("keyframe") for row in rows]
    if orders and not any(keys == (order[:-1] if finale else order)
                          and not (finale and order[-1] in (approved or {}))
                          for order in orders.values() if order):
        raise ValueError(f"{master.name}: incomplete encoded camera_review")
    boundaries = [0, *(cut.get("master_cut_frame") for cut in cuts), report.get("master_frame_count")]
    if any(type(frame) is not int for frame in boundaries) or any(
            first >= end for first, end in zip(boundaries, boundaries[1:])):
        raise ValueError(f"{master.name}: missing or invalid master frame boundaries")
    for i, row in enumerate(rows):
        label = f"{master.name}/{row['file']}"
        move = row.get("planned")
        if approved and approved.get(row.get("keyframe"), move) != move:
            raise ValueError(f"{label}: recorded view differs from the approved storyboard")
        if row.get("continuous") is not True:
            raise ValueError(f"{label}: inspect the full shot and transitions; repair any discontinuity")
        require_interior(row, label, boundaries[i], boundaries[i + 1])
        require_view(move, row, label)
    return review["sha256"]
