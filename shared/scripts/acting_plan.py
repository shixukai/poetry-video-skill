"""Shot-local design checks before new drawing, not a judgment of the resulting performance."""

from episode_standards import BRAND


_RULES = BRAND["video"]["camera_and_acting"]
ALLOWED_CAMERA_MOVES = tuple(_RULES["allowed_camera_moves"])
ALLOWED_ENDPOINT_DELTA_TYPES = tuple(_RULES["endpoint_delta_types"])
ALLOWED_ACTING_SPANS = tuple(_RULES["allowed_acting_spans"])


def _label(value):
    return value.strip().lower() if isinstance(value, str) else ""


def shot_acting_span(shot):
    notes = shot.get("storyboard")
    nested = notes.get("acting_span") if isinstance(notes, dict) else None
    return _label(shot.get("acting_span")) or _label(nested) or None


_POSE_DIRECTIONS = {
    "wide_pose": "Show the specified load through a clear body silhouette, keeping the planted feet fixed.",
    "locomotion": "Show the current phase of travel, supporting contact and screen direction.",
    "subtle_micro": "Make the specified small cue readable against a stable supporting pose.",
    "deliberate_hold": "Keep the deliberately held pose, gaze and contacts unchanged.",
}


def direct_still_pose(prompt, shot, side):
    """Stage one instant, not the whole arc. Call only for occupied narrative stills."""
    notes = shot.get("storyboard") or {}
    direction = _POSE_DIRECTIONS.get(shot_acting_span(shot))
    if direction:
        prompt += f" Use cast sheets for identity and costume only. {direction}"
    for field, label in (("blocking", "Staging and blocking geometry"),
                         (side, f"Depict only this {side} endpoint of the action")):
        note = notes.get(field)
        if isinstance(note, str) and note.strip() and note.strip() not in prompt:
            prompt += f" {label}: {note.strip()}."
    return prompt


def edition_shot_keys(manifests):
    """Keep body use and closing use separate for shots used in both roles."""
    body, closing = set(), set()
    for manifest in manifests:
        for row in manifest["shots"]:
            keys = closing if row.get("span") == "finale" else body
            keys.add(row["keyframe"])
    return body, closing


def _written(value):
    return _label(value) not in {"", "ok", "pass", "none", "n/a", "tbd", "todo", "待补", "待定", "同上"}


def camera_design_issues(shot):
    """A still actor is not necessarily a still camera. Check even unoccupied views."""
    move = _label(shot.get("camera_move"))
    delta = _label(shot.get("endpoint_delta_type"))
    if move not in ALLOWED_CAMERA_MOVES:
        return [f"shot/{shot['key']}: missing or invalid camera_move"]
    allowed = ("same_frame_acting", "deliberate_hold") if move == "locked_still" else ("camera_progression",)
    if delta not in allowed:
        return [f"shot/{shot['key']}: {move} requires endpoint_delta_type={' or '.join(allowed)}"]
    return []


def acting_design_issues(shot):
    """Check a selected non-finale shot. Never infer motion quality from wording."""
    if shot.get("reference_only") or (shot.get("continuity") is False and shot.get("use_char_style_anchor")
                                      and not shot.get("use_char") and not shot.get("scene")):
        return []
    if shot.get("continuity") is False or not (shot.get("use_char") or shot.get("characters") or shot.get("character")):
        return camera_design_issues(shot)
    key = shot["key"]
    notes = shot.get("storyboard", {})
    if not isinstance(notes, dict):
        return [f"shot/{key}: storyboard must be an object"]
    span = shot_acting_span(shot)
    cam = _label(shot.get("camera_move"))
    delta = _label(shot.get("endpoint_delta_type"))
    reason = _label(shot.get("hold_reason"))
    issues = []
    if span is None:
        issues.append("missing acting_span")
    elif span not in ALLOWED_ACTING_SPANS:
        issues.append(f"unknown acting_span {span!r} (expected one of {', '.join(ALLOWED_ACTING_SPANS)})")
    elif _label(notes.get("acting_span")) not in ("", span):
        issues.append("conflicting acting_span and storyboard.acting_span")

    if span == "wide_pose":
        if cam != "locked_still" or delta != "same_frame_acting" or reason:
            issues.append("wide_pose requires locked_still + same_frame_acting and no hold_reason "
                          "(Lock-the-World / Free-the-Body)")
    elif span in ("locomotion", "subtle_micro") and (delta == "deliberate_hold" or reason):
        issues.append(f"{span} conflicts with deliberate_hold/hold_reason")

    if span == "deliberate_hold":
        if delta != "deliberate_hold" and not _written(reason):
            issues.append("deliberate_hold needs hold_reason or endpoint_delta_type=deliberate_hold")
    else:
        if span != "wide_pose" and cam not in ALLOWED_CAMERA_MOVES:
            issues.append("missing or invalid camera_move")
        if span != "wide_pose" and delta not in ALLOWED_ENDPOINT_DELTA_TYPES:
            issues.append("missing or invalid endpoint_delta_type")
        for field in ("blocking", "acting_arc"):
            if not _written(notes.get(field)):
                issues.append(f"missing storyboard.{field}")
    return [f"shot/{key}: {issue}" for issue in issues] + camera_design_issues(shot)
