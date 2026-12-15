#!/usr/bin/env python3
"""Validate that the recitation portion stays synchronized across 朗诵版 and 赏析版."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from verse_timing import resolve_ref as _resolve_ref, verify_clause_track  # noqa: E402
from appreciation import beat_number, check_opening, edition_segments, opening_selection  # noqa: E402
from episode_standards import EDIT_FILES, RECITATION_ROLES, find_preprocess_handoff, hash_file, voice_offset_s  # noqa: E402


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _split_appreciation_segments(segments: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return the full reciter track and commentary, rejecting out-of-order roles."""
    poem_segs: list[dict[str, Any]] = []
    narr_segs: list[dict[str, Any]] = []
    seen_narration = False
    for idx, seg in enumerate(segments, 1):
        role = seg.get("role")
        if role in RECITATION_ROLES:
            if seen_narration:
                raise ValueError(f"Appreciation voice plan has role={role!r} after narration at segment {idx}")
            poem_segs.append(seg)
        elif role == "narration":
            seen_narration = True
            narr_segs.append(seg)
        else:
            raise ValueError(f"Appreciation voice plan has unexpected role {role!r} at segment {idx}")
    if not poem_segs:
        raise ValueError("Appreciation voice plan has no Act I role='poem' segments")
    if not narr_segs:
        raise ValueError("Appreciation voice plan has no Act II role='narration' segments")
    return poem_segs, narr_segs


def _norm_overlay(ov: dict[str, Any]) -> dict[str, Any]:
    return {
        "beat": int(ov["beat"]) if ov.get("beat") is not None else None,
        "side": ov.get("side", "right"),
        "title": ov.get("title", ""),
        "author": ov.get("author", ""),
        "seal": ov.get("seal", ""),
        "dark_theme": bool(ov.get("dark_theme", False)),
        "columns": [str(c) for c in (ov.get("columns") or [])],
        "accents": [str(a) for a in (ov.get("accents") or [])],
        "translation": ov.get("translation"),
        "translation_layout": ov.get("translation_layout"),
    }


def _norm_finale_card(card: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(card, dict):
        return None
    return {
        "title": card.get("title"),
        "author": card.get("author"),
        "seal": card.get("seal"),
        "columns": card.get("columns"),
        "dark_theme": bool(card.get("dark_theme", False)),
        "stanza_break": card.get("stanza_break"),
        "title_size": card.get("title_size"),
        "secondary_title_sizes": card.get("secondary_title_sizes"),
    }


def _handoff_shot_keys(handoff_path: Path | None, edition: str) -> list[str] | None:
    if handoff_path is None or not handoff_path.is_file():
        return None
    record = _load_json(handoff_path)
    pkg_dir = handoff_path.parents[2]
    edit_rel = (record.get("edit_lists") or {}).get(edition, EDIT_FILES[edition])
    edit_path = pkg_dir / edit_rel
    if not edit_path.is_file():
        return None
    edit_data = _load_json(edit_path)
    return [sh["keyframe"] for sh in edit_data.get("shots", []) if sh.get("span") != "finale" and sh.get("keyframe")]


def check_dual_recitation(recitation_manifest_path: Path, appreciation_manifest_path: Path) -> dict[str, Any]:
    """Verify that recitation voice, overlays, shared shots, and timing settings match across both editions."""
    rec_path = Path(recitation_manifest_path)
    app_path = Path(appreciation_manifest_path)
    for label, p in (("recitation", rec_path), ("appreciation", app_path)):
        if not p.is_file():
            raise FileNotFoundError(f"{label} manifest not found: {p}")

    rec_dir = rec_path.resolve().parent
    app_dir = app_path.resolve().parent
    rec_m = _load_json(rec_path)
    app_m = _load_json(app_path)

    issues: list[str] = []
    warnings: list[str] = []

    if rec_m.get("delivery_slug") and app_m.get("delivery_slug") and rec_m["delivery_slug"] != app_m["delivery_slug"]:
        issues.append(f"delivery_slug mismatch: recitation={rec_m['delivery_slug']!r} vs appreciation={app_m['delivery_slug']!r}")

    rec_fps = int(rec_m.get("fps", 30))
    app_fps = int(app_m.get("fps", 30))
    if rec_fps != app_fps:
        issues.append(f"fps mismatch: recitation={rec_fps} vs appreciation={app_fps}")

    for key, rv, av in (("voice_offset_s", voice_offset_s(rec_m), voice_offset_s(app_m)),
                        ("finale_hold_s", float(rec_m.get("finale_hold_s", 6.80)), float(app_m.get("finale_hold_s", 6.80)))):
        if abs(rv - av) > 1e-3:
            issues.append(f"{key} mismatch: recitation={rv} vs appreciation={av}")

    if "opening_veil_opacity" in rec_m or "opening_veil_opacity" in app_m:
        ro = float(rec_m.get("opening_veil_opacity", 0.65))
        ao = float(app_m.get("opening_veil_opacity", 0.65))
        if abs(ro - ao) > 1e-3:
            issues.append(f"opening_veil_opacity mismatch: recitation={ro} vs appreciation={ao}")

    rec_card = _norm_finale_card(rec_m.get("full_poem_finale"))
    app_card = _norm_finale_card(app_m.get("full_poem_finale"))
    if rec_card is not None and app_card is not None and rec_card != app_card:
        issues.append("full_poem_finale card settings differ between recitation and appreciation manifests")

    rec_plan_p = _resolve_ref(rec_m.get("voice_plan_json"), rec_dir, Path.cwd())
    app_plan_p = _resolve_ref(app_m.get("voice_plan_json"), app_dir, Path.cwd())
    if rec_plan_p is None or not rec_plan_p.is_file():
        issues.append(f"recitation voice_plan_json missing or not found: {rec_m.get('voice_plan_json')!r}")
    if app_plan_p is None or not app_plan_p.is_file():
        issues.append(f"appreciation voice_plan_json missing or not found: {app_m.get('voice_plan_json')!r}")

    rec_poem_segs: list[dict[str, Any]] = []
    app_poem_segs: list[dict[str, Any]] = []
    rec_plan_segs: list[dict[str, Any]] = []
    app_plan_segs: list[dict[str, Any]] = []

    if rec_plan_p and rec_plan_p.is_file() and app_plan_p and app_plan_p.is_file():
        rec_plan = _load_json(rec_plan_p)
        app_plan = _load_json(app_plan_p)
        rec_plan_segs = edition_segments(rec_plan)
        app_plan_segs = edition_segments(app_plan)

        if opening_selection(rec_m) != opening_selection(app_m):
            issues.append("Work form or spoken opening differs between recitation and appreciation")
        for label, segments, manifest in (("recitation", rec_plan_segs, rec_m), ("appreciation", app_plan_segs, app_m)):
            try:
                check_opening(segments, manifest)
            except ValueError as exc:
                issues.append(f"{label}: {exc}")
        non_poem = [i for i, s in enumerate(rec_plan_segs, 1) if s.get("role") not in RECITATION_ROLES]
        if non_poem:
            issues.append(f"recitation voice_plan_json contains non-poem segment(s) at index {non_poem}")
        if not rec_plan_segs:
            issues.append("recitation voice_plan_json has no segments")
        rec_poem_segs = [s for s in rec_plan_segs if s.get("role") in RECITATION_ROLES]

        try:
            app_poem_segs, _ = _split_appreciation_segments(app_plan_segs)
        except ValueError as exc:
            issues.append(str(exc))

        if rec_poem_segs and app_poem_segs:
            if len(rec_poem_segs) != len(app_poem_segs):
                issues.append(
                    f"poem segment count mismatch: recitation={len(rec_poem_segs)} vs appreciation Act I={len(app_poem_segs)}"
                )
            else:
                rec_plan_dir = rec_plan_p.resolve().parent
                app_plan_dir = app_plan_p.resolve().parent
                for idx, (rs, asg) in enumerate(zip(rec_poem_segs, app_poem_segs), 1):
                    if rs["role"] != asg["role"]:
                        issues.append(f"recitation segment {idx} role mismatch")
                    r_beat = beat_number(rs["beat"])
                    a_beat = beat_number(asg["beat"])
                    if r_beat != a_beat:
                        issues.append(f"poem segment {idx} beat mismatch: recitation={r_beat} vs appreciation={a_beat}")
                    r_txt = str(rs.get("text", "")).strip()
                    a_txt = str(asg.get("text", "")).strip()
                    if r_txt != a_txt:
                        issues.append(f"poem segment {idx} (beat {r_beat}) text mismatch: {r_txt!r} vs {a_txt!r}")
                    r_tts = str(rs.get("tts_text", r_txt)).strip()
                    a_tts = str(asg.get("tts_text", a_txt)).strip()
                    if r_tts != a_tts:
                        issues.append(f"poem segment {idx} (beat {r_beat}) tts_text mismatch: {r_tts!r} vs {a_tts!r}")
                    if bool(rs.get("split_clauses", True)) != bool(asg.get("split_clauses", True)):
                        issues.append(f"poem segment {idx} (beat {r_beat}) split_clauses mismatch")
                    if rs.get("clause_pauses") != asg.get("clause_pauses"):
                        issues.append(
                            f"poem segment {idx} (beat {r_beat}) clause_pauses mismatch: "
                            f"{rs.get('clause_pauses')!r} vs {asg.get('clause_pauses')!r}"
                        )
                    if rs.get("manual_clause_spans_s") != asg.get("manual_clause_spans_s"):
                        issues.append(f"poem segment {idx} (beat {r_beat}) manual_clause_spans_s mismatch")
                    r_patch = rs.get("patch_wav")
                    a_patch = asg.get("patch_wav")
                    if bool(r_patch) != bool(a_patch):
                        issues.append(
                            f"poem segment {idx} (beat {r_beat}) patch_wav mismatch: "
                            f"recitation={r_patch!r} vs appreciation={a_patch!r}"
                        )
                    elif r_patch and a_patch:
                        rp = _resolve_ref(str(r_patch), rec_plan_dir, rec_dir, Path.cwd())
                        ap = _resolve_ref(str(a_patch), app_plan_dir, app_dir, Path.cwd())
                        if rp and ap and rp.is_file() and ap.is_file():
                            if hash_file(rp) != hash_file(ap):
                                issues.append(
                                    f"poem segment {idx} (beat {r_beat}) patch_wav content mismatch: {rp} vs {ap}"
                                )
                        elif Path(str(r_patch)).name != Path(str(a_patch)).name:
                            issues.append(
                                f"poem segment {idx} (beat {r_beat}) patch_wav mismatch: {r_patch!r} vs {a_patch!r}"
                            )
                    if idx < len(rec_poem_segs):
                        r_gap = float(rs.get("gap_after", 0.55))
                        a_gap = float(asg.get("gap_after", 0.55))
                        if abs(r_gap - a_gap) > 0.05:
                            target = issues if rs["role"] == "credit" else warnings
                            target.append(
                                f"poem segment {idx} (beat {r_beat}) inter-beat gap_after differs: "
                                f"recitation={r_gap:.2f}s vs appreciation={a_gap:.2f}s"
                            )

    # Voice summaries (when present) must stay in sync with their own plans and match across poem segments.
    rec_sum_p = _resolve_ref(rec_m.get("voice_summary_json"), rec_dir, Path.cwd())
    app_sum_p = _resolve_ref(app_m.get("voice_summary_json"), app_dir, Path.cwd())
    rec_sum_exists = bool(rec_sum_p and rec_sum_p.is_file())
    app_sum_exists = bool(app_sum_p and app_sum_p.is_file())
    if rec_sum_exists != app_sum_exists:
        issues.append(
            f"voice_summary_json presence mismatch: recitation_exists={rec_sum_exists} vs appreciation_exists={app_sum_exists}"
        )
    summaries = []
    for label, manifest_dir, summary_p, exists, plan_p, plan_segs in (
        ("recitation", rec_dir, rec_sum_p, rec_sum_exists, rec_plan_p, rec_plan_segs),
        ("appreciation", app_dir, app_sum_p, app_sum_exists, app_plan_p, app_plan_segs),
    ):
        if not exists:
            if any("manual_clause_spans_s" in seg for seg in plan_segs):
                issues.append(f"{label} manual clause timing requires its synthesized voice summary")
            continue
        if plan_segs:
            try:
                record = _load_json(summary_p)[0]
                verify_clause_track(record, plan_segs, summary_p.parent, manifest_dir, plan_p.parent)
                summaries.append(record["segments"])
            except (OSError, IndexError, KeyError, TypeError, ValueError) as exc:
                issues.append(f"{label} voice_summary_json: {exc}")

    if len(summaries) == 2:
        rec_sum_segs, app_sum_segs = summaries
        if [(s.get("role"), str(s.get("text", "")).strip()) for s in rec_sum_segs] != [
            (s.get("role"), str(s.get("text", "")).strip()) for s in rec_plan_segs
        ]:
            issues.append("recitation voice_summary_json is stale or differs from recitation voice_plan_json")
        if [(s.get("role"), str(s.get("text", "")).strip()) for s in app_sum_segs] != [
            (s.get("role"), str(s.get("text", "")).strip()) for s in app_plan_segs
        ]:
            issues.append("appreciation voice_summary_json is stale or differs from appreciation voice_plan_json")
        app_sum_poem = [s for s in app_sum_segs if s.get("role") in RECITATION_ROLES]
        if len(rec_sum_segs) == len(app_sum_poem):
            for idx, (rs, asg) in enumerate(zip(rec_sum_segs, app_sum_poem), 1):
                if str(rs.get("text", "")).strip() != str(asg.get("text", "")).strip():
                    issues.append(f"voice_summary poem segment {idx} text mismatch")
                if any(rs.get(key) != asg.get(key) for key in ("clause_source", "clause_spans_s")):
                    issues.append(f"voice_summary poem segment {idx} clause timing mismatch")
                if "speech_dur_s" in rs and "speech_dur_s" in asg:
                    diff = abs(float(rs["speech_dur_s"]) - float(asg["speech_dur_s"]))
                    if diff > 0.35:
                        warnings.append(
                            f"voice_summary poem segment {idx} speech_dur_s differs by {diff:.2f}s "
                            f"(recitation={rs['speech_dur_s']}s vs appreciation={asg['speech_dur_s']}s)"
                        )

    max_poem_beat = max((beat_number(s["beat"]) for s in rec_poem_segs), default=0)

    # Recitation verse_overlays (non-pin_only calligraphy + verse_translation) must stay synced across editions.
    rec_overlays = [_norm_overlay(ov) for ov in rec_m.get("verse_overlays", []) if not ov.get("pin_only", False)]
    app_overlays = [
        _norm_overlay(ov)
        for ov in app_m.get("verse_overlays", [])
        if not ov.get("pin_only", False)
        and (max_poem_beat == 0 or (ov.get("beat") is not None and int(ov["beat"]) <= max_poem_beat))
    ]
    if rec_overlays != app_overlays:
        issues.append("recitation verse_overlays (calligraphy/accents/translation) differ between recitation and appreciation manifests")

    # Recitation shots: shared beats/keyframes must use identical clips; differing orders warn unless handoff confirms them.
    rec_shots = [sh for sh in rec_m.get("shots", []) if sh.get("span") != "finale"]
    app_non_finale = [sh for sh in app_m.get("shots", []) if sh.get("span") != "finale"]
    if max_poem_beat == 0:
        app_shots = app_non_finale
    elif any("beat" in sh for sh in app_non_finale):
        app_shots = [sh for sh in app_non_finale if sh.get("beat") is not None and int(sh["beat"]) <= max_poem_beat]
    else:
        app_shots = app_non_finale[: len(rec_shots)]
    rec_seq = [(sh.get("beat"), sh.get("keyframe")) for sh in rec_shots]
    app_seq = [(sh.get("beat"), sh.get("keyframe")) for sh in app_shots]
    if rec_seq == app_seq:
        for idx, (rs, asg) in enumerate(zip(rec_shots, app_shots), 1):
            for field in ("file", "trim_end", "stabilize"):
                if rs.get(field) != asg.get(field):
                    issues.append(
                        f"recitation shot {idx} (beat={rs.get('beat')}, keyframe={rs.get('keyframe')}) "
                        f"{field} mismatch: recitation={rs.get(field)!r} vs appreciation={asg.get(field)!r}"
                    )
    else:
        handoff = find_preprocess_handoff(rec_m, rec_dir) or find_preprocess_handoff(app_m, app_dir)
        rec_handoff_keys = _handoff_shot_keys(handoff, "recitation")
        app_handoff_keys = _handoff_shot_keys(handoff, "appreciation")
        rec_keys = [sh.get("keyframe") for sh in rec_shots if sh.get("keyframe")]
        app_keys = [sh.get("keyframe") for sh in app_shots if sh.get("keyframe")]
        if not (rec_handoff_keys and app_handoff_keys and rec_keys == rec_handoff_keys and app_keys == app_handoff_keys):
            warnings.append(
                f"recitation shot sequence differs between editions without distinct confirmed handoff edit lists: "
                f"recitation={rec_seq} vs appreciation={app_seq}"
            )
        app_by_kf = {sh.get("keyframe"): sh for sh in app_shots if sh.get("keyframe")}
        for rs in rec_shots:
            kf = rs.get("keyframe")
            if kf and kf in app_by_kf and rs.get("file") != app_by_kf[kf].get("file"):
                issues.append(
                    f"shared recitation keyframe {kf!r} uses different clip files: "
                    f"recitation={rs.get('file')!r} vs appreciation={app_by_kf[kf].get('file')!r}"
                )

    return {
        "status": "passed" if not issues else "failed",
        "recitation_manifest": str(rec_path),
        "appreciation_manifest": str(app_path),
        "poem_segment_count": sum(s["role"] == "poem" for s in rec_poem_segs),
        "poem_beats": [beat_number(s["beat"]) for s in rec_poem_segs if s["role"] == "poem"],
        "issue_count": len(issues),
        "issues": issues,
        "warnings": warnings,
    }
