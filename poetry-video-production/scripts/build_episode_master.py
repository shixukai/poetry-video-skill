#!/usr/bin/env python3
"""Unified Golden Master Episode Builder for poetry-video-production.

Reads an episode manifest JSON (`episode_manifest.json`) + synthesized CCTV-1 dual-register
voice summary (`voice_summary.json`), then automatically:
  1. Conforms all living I2V clips to exact voice-driven beat spans with 0.80s xfade dissolves:
     native master-fps pass-through (30 fps default, or 24 fps when manifest sets `"fps": 24`;
     no frame-rate conversion, no slow-down, stabilization opt-in per shot), then runs the
     `check_consistency.py motion` gate on every conformed shot.
     `--plan-clips` prints each shot's required duration and `ltx_length` / `gflow_duration_s` BEFORE animation.
  2. Builds an optional ambience bed (`ambience`: rain | midnight_river | frontier_wind), optionally
     fading out at a story beat (`ambience_fade_out_beat`, legacy alias `rain_stop_beat`).
Manifest and voice-plan templates are in shared/assets at the repository root.
  3. Generates the complete HyperFrames project (`index.html`, `scroll-atmosphere.html`,
     `poetry-overlays.html` INCLUDING the mandatory 5.5-7.5 s Full-Poem Closing Showcase Card,
     and `captions.html` strictly synced to actual voice segment timestamps).
  4. Runs `check_consistency.py fonts`, `check_consistency.py captions`, `hyperframes lint --json`,
     `hyperframes render`, broadcast loudness mastering (`-15.5 LUFS`, `TP <= -1.8 dBTP`),
     `check_consistency.py video`, and extracts a decoded multi-beat QA contact sheet
     (including the Full-Poem Finale frame!).
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_ROOT.parent / "shared" / "scripts"))
from appreciation import (check_approved_opening, check_opening, check_production_appreciation,
                          edition_segments, script_by_beat)
from camera_review import bind_approved_moves, needs_review, pending_master, require_interior, require_view, view_direction
from episode_standards import (
    BRAND,
    MASTER_SIZE,
    RECITATION_ROLES,
    find_preprocess_handoff,
    hash_file,
    plan_card,
    resolve_preprocess_shot_sources,
    verify_preprocess_frames,
    verse_characters,
    voice_offset_s,
)
from finale_reference import inspect_reference, require_master
from finale_template import check_handoff_finale, finale_css, finale_markup
from screen_typography import (  # noqa: E402
    WRAPPER_QUOTE_PAIRS,
    caption_spec,
    caption_style_css,
    check_type_overrides,
    column_title_px,
    font_css,
    normalize_translation_clauses,
    seal_layout,
    title_parts,
    translation_spec,
    translation_style_css,
    translation_type_css,
    type_css,
)
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
from music_ducking import render_ducked_music  # noqa: E402
from verse_timing import (character_starts, clause_review, resolve_ref, translation_anchors,  # noqa: E402
                          verify_clause_track, verse_events)
from stabilize_and_conform import stabilize_and_conform, probe_dur, probe_fps, ltx_frames_for  # noqa: E402

HYPERFRAMES_CMD = os.environ.get("HYPERFRAMES_CMD") or shutil.which("hyperframes") or "hyperframes"
GSAP_SRC = (
    Path(os.environ["POETRY_GSAP_JS"])
    if os.environ.get("POETRY_GSAP_JS")
    else (SKILL_ROOT / "assets" / "vendor" / "gsap.min.js")
)
FONTS_SRC = SKILL_ROOT.parent / "shared" / "assets" / "fonts"
CHECK_SCRIPT = SKILL_ROOT / "scripts" / "check_consistency.py"
AMBIENCE_KINDS = ("rain", "midnight_river", "frontier_wind")


def _clean_caption_text(text: str, strip_chars: str) -> str:
    """Normalize any caption cue (poem or narration) to one unified broadcast subtitle form."""
    s = re.sub(r"<([^|<>]+)\|[A-Za-z0-9]+>", r"\1", text).strip()
    trail_re = re.compile(rf"[{re.escape(strip_chars)}]+$") if strip_chars else None
    changed = True
    while changed and s:
        changed = False
        for lo, hi in WRAPPER_QUOTE_PAIRS:
            if s.startswith(lo) and s.endswith(hi) and len(s) >= 2:
                s = s[len(lo) : len(s) - len(hi)].strip()
                changed = True
        if trail_re:
            ns = trail_re.sub("", s).strip()
            if ns != s:
                s = ns
                changed = True
    return s


def split_clean_captions(text: str, start: float, end: float, is_poem: bool, max_chars: int | None = None) -> list[dict]:
    """Split spoken verse or commentary into uniform, single-line broadcast subtitles (identical style & punctuation rules)."""
    spec = caption_spec()
    limit = int(max_chars if max_chars is not None else spec["max_chars_per_cue"])
    strip_chars = spec["strip_trailing_punctuation"]
    role = "poem" if is_poem else "narration"

    clean_disp = _clean_caption_text(text, strip_chars)
    if not clean_disp:
        return []
    if len(clean_disp) <= limit:
        return [{"text": clean_disp, "start": round(start, 3), "end": round(end, 3), "role": role}]

    raw_clauses = [c.strip() for c in re.split(r"(?<=[，。；！？——])", clean_disp) if c.strip()]
    # Merge adjacent short clauses up to `limit` so no orphan 2-4 char subtitle flashes
    parts: list[str] = []
    for c in raw_clauses:
        c_clean = _clean_caption_text(c, strip_chars)
        if not c_clean:
            continue
        if parts:
            joiner = "" if parts[-1][-1] in "？！" else "，"
            if len(parts[-1]) + len(joiner) + len(c_clean) <= limit:
                parts[-1] = parts[-1] + joiner + c_clean
                continue
        parts.append(c_clean)
    if not parts:
        parts = [clean_disp]

    total_w = sum(max(1, len(p)) for p in parts)
    dur = max(0.4, end - start)
    cues = []
    cur = start
    for idx, p in enumerate(parts):
        frac = max(1, len(p)) / total_w
        seg_d = dur * frac if idx < len(parts) - 1 else max(0.25, end - cur)
        nxt = min(end, cur + seg_d)
        cues.append({"text": p, "start": round(cur, 3), "end": round(max(cur + 0.25, nxt - 0.03), 3), "role": role})
        cur = nxt
    return cues


def build_ambience_wav(out_wav: Path, kind: str, dur_s: float, fade_zero_at: float | None = None, sr: int = 48000) -> None:
    """Synthesize subtle commercial-safe natural ambience bed (rain, midnight_river, or frontier_wind)."""
    import numpy as np
    import soundfile as sf

    if kind not in AMBIENCE_KINDS:
        raise ValueError(f"Unknown ambience '{kind}'; expected one of {AMBIENCE_KINDS}")
    n = int(dur_s * sr)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    t = np.arange(n, dtype=np.float32) / sr

    if kind == "rain":
        mag = (1.0 / np.maximum(freqs, 25.0) ** 0.58) * np.clip((freqs - 120.0) / 180.0, 0.0, 1.0) * np.exp(-np.maximum(0.0, freqs - 3600.0) / 1400.0)
        gain = 0.14
    elif kind == "midnight_river":
        # Ultra-gentle low river lap + cool night air
        mag = (1.0 / np.maximum(freqs, 30.0) ** 0.85) * np.clip((freqs - 90.0) / 140.0, 0.0, 1.0) * np.exp(-np.maximum(0.0, freqs - 1400.0) / 700.0)
        gain = 0.09
    else:  # frontier_wind
        # Vast soft desert air breeze (zero whistling harshness)
        mag = (1.0 / np.maximum(freqs, 35.0) ** 0.90) * np.clip((freqs - 80.0) / 150.0, 0.0, 1.0) * np.exp(-np.maximum(0.0, freqs - 1100.0) / 550.0)
        gain = 0.095

    def make_ch(seed: int) -> np.ndarray:
        r = np.random.default_rng(seed)
        spec = mag * np.exp(1j * r.uniform(0, 2 * np.pi, size=len(freqs)))
        sig = np.fft.irfft(spec, n=n).astype(np.float32)
        gust = 1.0 + 0.14 * np.sin(2 * np.pi * 0.11 * t + seed) + 0.08 * np.sin(2 * np.pi * 0.23 * t)
        sig *= gust
        sig /= (np.sqrt(np.mean(sig * sig)) + 1e-8)
        return sig * gain

    L, R = make_ch(4001), make_ch(4002)
    if fade_zero_at:
        # Any ambience kind can fade out at a story beat (monotonic breakpoints even for very early fades)
        f = float(min(max(fade_zero_at, 1.0), dur_s))
        fi = min(2.0, f * 0.3)
        fo = max(fi + 0.01, f - 4.0)
        env = np.interp(t, [0.0, fi, fo, f, max(f + 0.01, dur_s)], [0.0, 1.0, 1.0, 0.0, 0.0]).astype(np.float32)
    else:
        env = np.interp(t, [0.0, 2.0, max(3.0, dur_s - 3.5), dur_s], [0.0, 1.0, 1.0, 0.0]).astype(np.float32)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), np.stack([L * env, R * env], axis=-1), sr, subtype="PCM_16")


def shot_target_durs(manifest: dict, shot_spans: list[tuple[float, float]]) -> list[float]:
    """On-screen seconds each clip must cover (span + half-dissolve pads on inner edges)."""
    xfade_d = float(manifest.get("xfade_d", 0.80))
    n = len(shot_spans)
    out = []
    for idx, (st_t, en_t) in enumerate(shot_spans):
        left_pad = xfade_d * 0.5 if idx > 0 else 0.0
        right_pad = xfade_d * 0.5 if idx < n - 1 else 0.0
        out.append((en_t - st_t) + left_pad + right_pad)
    return out


def plan_finale_timing(card: dict, start_s: float, hold_s: float, fps: int) -> dict:
    """Budget the complete card inside the existing tail, on the emitted millisecond clock."""
    lo, hi = BRAND["composition_laws"]["full_poem_closing_hold_s"]
    if not lo <= hold_s <= hi:
        raise ValueError(f"Keep finale_hold_s within {lo}–{hi} s, including reveal and fade")
    start_ms, span_ms = round(start_s * 1000), round(hold_s * 1000)
    end_ms = start_ms + span_ms
    # Keep four seconds of WHOLE master frames even when the reveal ends between frames.
    budget_ms = span_ms - 4000 - (1000 + fps - 1) // fps
    target_ms = 1000 + min(800, 180 * (len(card["columns"]) - 1))
    reveal_ms = min(target_ms, budget_ms - 500)  # retain at least a half-second ink fade
    fade_ms = min(1500, budget_ms - reveal_ms)
    full_ms, fade_at_ms = start_ms + reveal_ms, end_ms - fade_ms
    first, stop = (full_ms * fps + 999) // 1000, fade_at_ms * fps // 1000
    return {
        "start_s": start_ms / 1000, "end_s": end_ms / 1000,
        "entry_scale": round(reveal_ms / target_ms, 3), "reveal_s": reveal_ms / 1000,
        "fully_visible_s": full_ms / 1000, "fade_start_s": fade_at_ms / 1000, "fade_s": fade_ms / 1000,
        "readable_frame_range": [first, stop], "readable_s": round((stop - first) / fps, 3),
    }


def _resolve_master_fps(manifest: dict) -> int:
    tokens = json.loads((SKILL_ROOT.parent / "shared" / "config" / "brand-tokens.json").read_text(encoding="utf-8"))
    vt = tokens.get("video") or {}
    default_fps = int(vt.get("fps", 30))
    supported = [int(x) for x in (vt.get("supported_fps") or [default_fps])]
    fps = int(manifest.get("fps", default_fps))
    if fps not in supported:
        raise ValueError(f"Unsupported manifest fps={fps}; expected one of {supported}")
    return fps


def _frame_count(path: Path) -> int:
    """Fragmented MP4s may omit the frame count. Count actual frames instead of guessing from duration."""
    probe = ["ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "csv=p=0"]
    count = subprocess.check_output(probe + ["-show_entries", "stream=nb_frames", str(path)]).strip()
    if not count.isdigit():
        count = subprocess.check_output(probe + ["-count_frames", "-show_entries", "stream=nb_read_frames", str(path)])
    return int(count)


def build_base_video(manifest: dict, shot_spans: list[tuple[float, float]], total_dur: float, out_mp4: Path, tmp_dir: Path) -> list[float]:
    """Native-fps conform every unique clip (ZERO LOOPS, no fps conversion), judder-gate it, then chain via xfade."""
    xfade_d = float(manifest.get("xfade_d", 0.80))
    clips_dir = Path(manifest["clips_dir"])
    shots = manifest["shots"]
    assert len(shots) == len(shot_spans)
    if any(sh.get("span") == "finale" for sh in shots[:-1]):
        raise ValueError("Only the last shot may be the closing card")
    master_fps = _resolve_master_fps(manifest)
    allow_fps_conv = bool(manifest.get("allow_fps_conversion", False))
    default_stretch = float(manifest.get("max_stretch", 1.0))
    targets = shot_target_durs(manifest, shot_spans)

    # Hard pre-flight gate: ZERO duplicate clip files, ZERO loop violations, native fps before encoding!
    seen_files: set[str] = set()
    budget_errors: list[str] = []
    for idx, (shot, (st_t, en_t)) in enumerate(zip(shots, shot_spans)):
        fname = shot["file"]
        if fname in seen_files:
            budget_errors.append(f"Shot {idx+1:02d}: duplicate clip reuse forbidden ({fname})")
        seen_files.add(fname)
        src = clips_dir / fname
        if not src.is_file():
            budget_errors.append(f"Shot {idx+1:02d}: missing animated clip ({src})")
            continue
        if needs_review(shot):
            require_view(shot.get("camera_move"), shot.get("camera_review"), fname, clip=src)
            require_interior(shot["camera_review"], fname, end=_frame_count(src))
        target_dur = targets[idx]
        raw_d = probe_dur(src)
        src_d = min(raw_d, float(shot["trim_end"])) if shot.get("trim_end") else raw_d
        max_st = max(1.0, float(shot.get("max_stretch", default_stretch)))
        if target_dur > src_d * max_st + 0.05:
            budget_errors.append(
                f"Shot {idx+1:02d} ({fname}, span {st_t:.2f}-{en_t:.2f}s): needs {target_dur:.2f}s > "
                f"max non-repeating {src_d * max_st:.2f}s ({src_d:.2f}s * {max_st:.2f}x) -> regenerate with "
                f"--fps {master_fps} --length {ltx_frames_for(target_dur, master_fps)}"
            )
        src_fps = probe_fps(src)
        if abs(src_fps - master_fps) > 0.01 and not allow_fps_conv:
            budget_errors.append(
                f"Shot {idx+1:02d} ({fname}): clip is {src_fps:g} fps, master is {master_fps} fps -> regenerate with "
                f"--fps {master_fps} (or set manifest allow_fps_conversion=true for legacy clips; causes judder)"
            )
    if budget_errors:
        raise RuntimeError("ZERO-LOOP / NATIVE-FPS PREFLIGHT FAILED:\n  - " + "\n  - ".join(budget_errors))

    conformed: list[Path] = []
    clip_durs: list[float] = []
    for idx, shot in enumerate(shots):
        src = clips_dir / shot["file"]
        dst = tmp_dir / f"s{idx+1:02d}_conformed.mp4"
        info = stabilize_and_conform(
            src,
            dst,
            targets[idx],
            trim_end=shot.get("trim_end"),
            stabilize=str(shot.get("stabilize", "off")),
            smoothing=int(shot.get("smoothing", 30)),
            zoom=float(shot.get("zoom", 3.0)),
            max_stretch=float(shot.get("max_stretch", default_stretch)),
            fps=master_fps,
            allow_fps_conversion=allow_fps_conv,
        )
        if needs_review(shot) and hash_file(src) != shot["camera_review"]["sha256"]:
            raise RuntimeError(f"Source changed during conform: {src}")
        conformed.append(dst)
        clip_durs.append(info["actual_dur_s"])
        print(
            f"  [Shot {idx+1:02d}/{len(shots)}] {shot['file']:32s} -> {info['actual_dur_s']:.2f}s "
            f"(src {info['src_fps']:g}fps, stretch={info['stretch_ratio']:.2f}x, blend={info['temporal_blend']}, "
            f"stabilize={info['stabilize']}, loops=1)",
            flush=True,
        )

    # Per-shot temporal QA gate (judder, duplicate frames, twos bursts, velocity hitches,
    # severe global camera shake, and scene-wide background boiling all hard-fail unless
    # an intentional tracking shot explicitly sets "allow_camera_shake": true)
    motion_name = (
        f"{Path(manifest['out_master_mp4']).stem}_motion_qa.json"
        if manifest.get("out_master_mp4")
        else "motion_qa.json"
    )
    motion_json = Path(manifest.get("qa_dir") or tmp_dir) / motion_name
    motion_json.parent.mkdir(parents=True, exist_ok=True)
    allow_shake_names = [
        conformed[idx].name for idx, sh in enumerate(shots) if bool(sh.get("allow_camera_shake", False))
    ]
    motion_cmd = [sys.executable, str(CHECK_SCRIPT), "motion", *[str(p) for p in conformed], "--fps", str(master_fps)]
    if allow_shake_names:
        motion_cmd += ["--allow-shake-files", *allow_shake_names]
    proc = subprocess.run(motion_cmd, capture_output=True, text=True, encoding="utf-8")
    motion_json.write_text(proc.stdout, encoding="utf-8")
    try:
        m_rep = json.loads(proc.stdout)
    except Exception:
        raise RuntimeError(f"motion gate crashed:\n{proc.stderr}") from None
    for c in m_rep.get("clips", []):
        for w in c.get("warnings", []):
            print(f"  [motion warn] {Path(c['file']).name}: {w}", flush=True)
    if proc.returncode != 0:
        bad = [f"{Path(c['file']).name}: {'; '.join(c['issues'])}" for c in m_rep.get("clips", []) if c.get("issues")]
        msg = "MOTION GATE FAILED (see " + str(motion_json) + "):\n  - " + "\n  - ".join(bad)
        # Conversion is a source-fps exception, not a waiver for a failed conformed clip.
        raise RuntimeError(msg)

    cut_centers = []
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for p in conformed:
        cmd += ["-i", str(p)]
    if len(conformed) == 1:
        cmd += ["-map", "0:v"]
    else:
        fparts = []
        cum = clip_durs[0]
        cur = "[0:v]"
        for i in range(1, len(conformed)):
            offset = cum - xfade_d
            out_lbl = f"[v{i}]" if i < len(conformed) - 1 else "[vout]"
            fparts.append(f"{cur}[{i}:v]xfade=transition=fade:duration={xfade_d:.2f}:offset={offset:.4f}{out_lbl}")
            cut_centers.append(float(f"{offset:.4f}") + float(f"{xfade_d:.2f}") * 0.5)
            cum = offset + clip_durs[i]
            cur = out_lbl
        cmd += ["-filter_complex", ";".join(fparts), "-map", "[vout]"]

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd += [
        "-t", f"{total_dur:.3f}",
        "-r", str(master_fps), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    mode = "LEGACY fps-converted (judder expected)" if allow_fps_conv else f"native-{master_fps}fps"
    print(f"Built ZERO-LOOP {mode} base video: {out_mp4} ({probe_dur(out_mp4):.3f}s)", flush=True)
    return cut_centers


def write_cut_review(master: Path, qa_dir: Path, shots: list[dict], centers: list[float], *, fps: int = 30,
                     finale_typography=None, finale_timing=None) -> Path | None:
    """Make one silent, normal-speed reel per edition from the encoded master, including its dissolves."""
    if len(centers) != len(shots) - 1:
        raise ValueError("Cut centers must correspond to the adjacent shots in this edition")
    qa_dir.mkdir(parents=True, exist_ok=True)
    reel = qa_dir / f"{master.stem}_cuts.mp4"
    index = qa_dir / f"{master.stem}_cuts.json"
    total = _frame_count(master)
    fps = int(fps)  # Matches the master's verified native fps (30 or 24).
    if finale_timing and finale_timing["readable_frame_range"][1] > total:
        raise ValueError(f"{master.name} ends before the planned full-poem hold is complete")
    windows = []
    reel_frame = 0
    for i, seconds in enumerate(centers):
        center = round(seconds * fps)
        if not 0 < center < total:
            raise ValueError(f"Cut {i + 1} at frame {center} falls outside {master.name}")
        first, end = max(0, center - fps), min(total, center + fps)
        review_cut = reel_frame + center - first
        windows.append({"from": shots[i]["file"], "to": shots[i + 1]["file"],
                        "master_cut_s": round(center / fps, 3), "reel_cut_s": round(review_cut / fps, 3),
                        "master_cut_frame": center, "master_range": [first, end],
                        "reel_cut_frame": review_cut, "reel_range": [reel_frame, reel_frame + end - first]})
        reel_frame += end - first
    with tempfile.TemporaryDirectory(prefix="cut-review-", dir=qa_dir) as temp:
        scratch = Path(temp)
        if windows:
            movie = scratch / "review.mp4"
            segments = []
            for i, window in enumerate(windows):
                first, end = window["master_range"]
                seek, skip = divmod(first, fps)
                vf = f"trim=start_frame={skip}:end_frame={skip + end - first},setpts=PTS-STARTPTS,scale=960:540"
                part = scratch / f"cut_{i:03d}.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-ss", str(seek), "-i", str(master),
                                "-map", "0:v:0", "-vf", vf, "-fps_mode", "passthrough", "-an",
                                "-c:v", "libx264", "-preset", "fast", "-crf", "17", str(part)], check=True)
                segments.extend([f"file {part.name}", f"duration {(end - first) / fps:.9f}"])
            playlist = scratch / "cuts.ffconcat"
            playlist.write_text("\n".join(segments) + "\n", encoding="ascii")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "concat", "-i", str(playlist),
                            "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", str(movie)], check=True)
            if _frame_count(movie) != reel_frame:
                raise RuntimeError(f"Incomplete cut review for {master.name}")
            movie.replace(reel)
        else:
            reel.unlink(missing_ok=True)
        report = {"master": master.name, "reel": reel.name if windows else None, "fps": fps,
                  "frame_ranges": "zero-based, end exclusive", "cuts": windows}
        if any("camera_move" in shot for shot in shots):
            report["master_frame_count"] = total
            report["camera_files"] = [shot["file"] for shot in shots if needs_review(shot)]
            report["camera_review"] = pending_master(master, shots)
            if not needs_review(shots[-1]):
                report["finale_file"] = shots[-1]["file"]
        if finale_typography is not None:
            report["finale_typography"] = finale_typography
        if finale_timing is not None:
            report["finale_timing"] = finale_timing
        payload = scratch / "index.json"
        payload.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        payload.replace(index)
    return reel if windows else None


def _plan_translation_clauses(
    raw_clauses: list[dict],
    p_segs: list[dict],
    voice_offset: float,
    v_st: float,
    v_en: float,
    p_out: float,
) -> list[dict]:
    """Anchor each side-translation clause to its recited poem segment (or proportional char timing)."""
    if not raw_clauses:
        return []
    if any("clause_spans_s" in s for s in p_segs):
        anchors = translation_anchors(raw_clauses, [verse_events(s) for s in p_segs])
        timed = []
        for clause, anchor in zip(raw_clauses, anchors):
            start = round(voice_offset + anchor + 0.18, 3)
            if start + 0.40 > p_out:
                raise ValueError("Too little time to reveal the translation; revise it instead of advancing it")
            timed.append({"text": clause["text"], "start": start})
        return timed

    m = len(raw_clauses)
    k = len(p_segs)
    base_start = v_st + 0.18
    max_start = max(base_start, p_out - 0.55)
    total_chars = sum(max(1, len(c["text"])) for c in raw_clauses)
    span = max(0.8, v_en - base_start)

    timed: list[dict] = []
    cum_chars = 0
    for idx, cl in enumerate(raw_clauses):
        seg_idx = cl.get("seg_index")
        if seg_idx is not None:
            if not p_segs or seg_idx >= k:
                raise ValueError(
                    f"verse_overlays translation[{idx}].seg_index={seg_idx} out of range for {k} poem segments."
                )
            t = voice_offset + float(p_segs[seg_idx]["start"]) + 0.18
        elif k >= m:
            seg = p_segs[(idx * k) // m]
            t = voice_offset + float(seg["start"]) + 0.18
        else:
            t = base_start + span * (cum_chars / total_chars)
        t = min(max_start, max(base_start, t))
        if timed:
            t = min(max_start, max(t, timed[-1]["start"] + 0.45))
        timed.append({"text": cl["text"], "start": round(t, 3)})
        cum_chars += max(1, len(cl["text"]))
    return timed


def write_hyperframes_project(
    manifest: dict,
    voice_segs: list[dict],
    beat_ranges: list[tuple[float, float]],
    shot_cuts: list[float],
    total_dur: float,
    finale_start: float,
    proj_dir: Path,
    *,
    finale_timing: dict | None = None,
) -> None:
    """Emit index.html, scroll-atmosphere.html, poetry-overlays.html (with Full-Poem Finale!), and captions.html."""
    (proj_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (proj_dir / "assets" / "vendor").mkdir(parents=True, exist_ok=True)
    (proj_dir / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    (proj_dir / "assets" / "video").mkdir(parents=True, exist_ok=True)
    (proj_dir / "compositions").mkdir(parents=True, exist_ok=True)

    for f in FONTS_SRC.iterdir():
        if f.is_file():
            shutil.copy2(f, proj_dir / "assets" / "fonts" / f.name)
    shutil.copy2(GSAP_SRC, proj_dir / "assets" / "vendor" / "gsap.min.js")

    voice_offset = voice_offset_s(manifest)
    voice_dur = float(manifest["voice_dur_s"])
    opening_veil_opacity = float(manifest.get("opening_veil_opacity", 0.65))
    if not 0.0 <= opening_veil_opacity <= 1.0:
        raise ValueError("opening_veil_opacity must be between 0 and 1")
    has_amb = bool(manifest.get("ambience"))
    amb_dur = float(manifest.get("ambience_dur_s", total_dur))
    amb_vol = float(manifest.get("ambience_volume", 0.20))

    # --- 1. index.html ---
    amb_tag = ""
    if has_amb:
        amb_tag = f"""
      <audio
        id="audio-ambience"
        class="clip"
        src="assets/audio/ambience.wav"
        data-start="0"
        data-duration="{amb_dur:.3f}"
        data-track-index="7"
        data-volume="{amb_vol:.2f}"
      ></audio>"""

    master_fps = _resolve_master_fps(manifest)
    timing = finale_timing or plan_finale_timing(
        manifest["full_poem_finale"], finale_start, round(total_dur - finale_start, 3), master_fps)
    base_video_rel = f"assets/video/base_{master_fps}fps.mp4"
    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <title>{html.escape(manifest['title'])}</title>
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      {font_css("assets/fonts")}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body, #root {{ width: {MASTER_SIZE[0]}px; height: {MASTER_SIZE[1]}px; overflow: hidden; background: #121719; position: relative; }}
      #cinema-base {{ position: absolute; inset: 0; width: {MASTER_SIZE[0]}px; height: {MASTER_SIZE[1]}px; object-fit: cover; z-index: 1; }}
      #scroll-vignette {{
        position: absolute; inset: 0; z-index: 24; pointer-events: none;
        background: radial-gradient(ellipse at 50% 48%, rgba(14, 18, 20, 0) 64%, rgba(10, 14, 16, 0.26) 100%);
      }}
      #end-ink-veil {{ position: absolute; inset: 0; z-index: 28; pointer-events: none; background: #121719; opacity: 0; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}">
      <video
        id="cinema-base"
        class="clip"
        src="{base_video_rel}"
        data-start="0"
        data-duration="{total_dur:.3f}"
        data-track-index="1"
        data-width="1920"
        data-height="1080"
        muted
        playsinline
        data-layout-ignore
      ></video>
      <div id="scroll-atmosphere" class="clip" data-composition-id="scroll-atmosphere" data-composition-src="compositions/scroll-atmosphere.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="2" data-track-kind="graphics" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}" style="z-index: 10"></div>
      <div id="poetry-overlays" class="clip" data-composition-id="poetry-overlays" data-composition-src="compositions/poetry-overlays.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="3" data-track-kind="graphics" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}" style="z-index: 14"></div>
      <div id="captions-layer" class="clip" data-composition-id="captions-layer" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="4" data-track-kind="captions" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}" style="z-index: 18"></div>
      <div id="scroll-vignette" data-layout-ignore></div>
      <div id="end-ink-veil" data-layout-ignore></div>

      <audio id="audio-narration" class="clip" src="assets/audio/voice_stereo.wav" data-start="{voice_offset:.3f}" data-duration="{voice_dur:.3f}" data-track-index="5" data-volume="1.0"></audio>
      <audio id="audio-bgm" class="clip" src="assets/audio/bgm_ducked.wav" data-start="0" data-duration="{total_dur:.3f}" data-track-index="6" data-volume="1.0" data-fade-in="1.2" data-fade-out="3.4"></audio>{amb_tag}
    </div>
    <script>
      const rootTl = gsap.timeline({{ paused: true }});
      rootTl.to({{}}, {{ duration: {total_dur:.3f} }}, 0);
      rootTl.fromTo("#end-ink-veil", {{ opacity: {opening_veil_opacity:g} }}, {{ opacity: 0, duration: 0.90, ease: "power2.out" }}, 0);
      rootTl.to("#end-ink-veil", {{ opacity: 1, duration: {timing["fade_s"]:.3f}, ease: "sine.inOut" }}, {timing["fade_start_s"]:.3f});
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = rootTl;
    </script>
  </body>
</html>
"""
    (proj_dir / "index.html").write_text(index_html, encoding="utf-8")

    # --- 2. compositions/scroll-atmosphere.html ---
    seam_objs = []
    for i, c_t in enumerate(shot_cuts[:-1]):
        rgb = manifest["shots"][i].get("seam_rgb", [224, 228, 224])
        seam_objs.append({"center": round(c_t, 3), "half": 0.72, "peak": 0.30, "rgb": rgb})

    atmos_html = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; overflow: hidden; }}
    #atmos-canvas {{ position: absolute; inset: 0; width: {MASTER_SIZE[0]}px; height: {MASTER_SIZE[1]}px; pointer-events: none; }}
  </style>
  <div id="root" data-composition-id="scroll-atmosphere" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}">
    <canvas id="atmos-canvas" width="1920" height="1080" data-layout-ignore></canvas>
  </div>
  <script>
    (function () {{
      const canvas = document.getElementById("atmos-canvas");
      const ctx = canvas.getContext("2d");
      const seams = {json.dumps(seam_objs)};

      function drawSoftMistLobe(cx, cy, rx, ry, r, g, b, alpha) {{
        if (alpha <= 0.004) return;
        ctx.save();
        ctx.translate(cx, cy);
        ctx.scale(1, ry / rx);
        const grad = ctx.createRadialGradient(0, 0, 12, 0, 0, rx);
        grad.addColorStop(0, "rgba(" + r + "," + g + "," + b + "," + alpha.toFixed(3) + ")");
        grad.addColorStop(0.50, "rgba(" + r + "," + g + "," + b + "," + (alpha * 0.50).toFixed(3) + ")");
        grad.addColorStop(1, "rgba(" + r + "," + g + "," + b + ",0)");
        ctx.fillStyle = grad;
        ctx.beginPath(); ctx.arc(0, 0, rx, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }}

      function render(t) {{
        ctx.clearRect(0, 0, 1920, 1080);
        for (let i = 0; i < seams.length; i++) {{
          const sm = seams[i];
          const dt = t - sm.center;
          if (Math.abs(dt) > sm.half) continue;
          const u = (dt + sm.half) / (2 * sm.half);
          const env = Math.sin(u * Math.PI);
          const a = sm.peak * env * env;
          const drift = (0.5 - u) * 740;
          const r = sm.rgb[0], g = sm.rgb[1], b = sm.rgb[2];
          drawSoftMistLobe(960 + drift, 540, 1180, 420, r, g, b, a * 0.76);
          drawSoftMistLobe(560 + drift * 1.18, 340, 780, 260, r, g, b, a * 0.64);
          drawSoftMistLobe(1340 + drift * 0.88, 720, 860, 280, r, g, b, a * 0.68);
        }}
      }}

      const state = {{ t: 0 }};
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo(state, {{ t: 0 }}, {{ t: {total_dur:.3f}, duration: {total_dur:.3f}, ease: "none", onUpdate: function () {{ render(state.t); }} }}, 0);
      render(0);
      window.__timelines = window.__timelines || {{}};
      window.__timelines["scroll-atmosphere"] = tl;
    }})();
  </script>
</template>
"""
    (proj_dir / "compositions" / "scroll-atmosphere.html").write_text(atmos_html, encoding="utf-8")

    # --- 3. compositions/poetry-overlays.html (Per-beat Calligraphy + Pinned Verse Anchor During Appreciation + MANDATORY Full-Poem Finale!) ---
    overlays_cfg, full_poem = _verse_panels(manifest, voice_segs, beat_ranges, finale_start)
    _write_verse_layers(proj_dir, voice_segs, voice_offset, finale_start, timing, overlays_cfg, full_poem)


def _verse_panels(manifest: dict, voice_segs: list[dict], beat_ranges: list, finale_start: float):
    voice_offset = voice_offset_s(manifest)
    timed = any("clause_spans_s" in s for s in voice_segs)
    overlays_cfg = []
    t_spec = translation_spec()
    full_poem = manifest["full_poem_finale"]
    if any(seg.get("role") == "poem" for seg in voice_segs):
        full_poem = plan_card(voice_segs, full_poem, manifest)
    raw_overlays = manifest.get("verse_overlays", [])
    check_type_overrides(full_poem, raw_overlays)
    for idx_ov, ov in enumerate(raw_overlays):
        b_idx = int(ov["beat"]) - 1
        b_st, b_en = beat_ranges[b_idx]
        pin_only = bool(ov.get("pin_only", False))
        # Credit and the first full-text line share a beat, with separate reveal times.
        spoken = [s for s in voice_segs if int(s["beat"]) == int(ov["beat"])]
        p_segs = [s for s in spoken if s["role"] == "poem"]
        if "character_starts" in ov:
            raise ValueError("character_starts is derived from the voice track, not an overlay input")
        if timed and pin_only:
            if p_segs or not any(s["role"] == "narration" for s in spoken):
                raise ValueError("Pin the discussed original only on an appreciation narration beat")
            original = verse_characters("".join(s["text"] for s in voice_segs if s["role"] == "poem"))
            lines = [verse_characters(c) for c in ov.get("columns") or []]
            if not lines or any(not line or line not in original for line in lines):
                raise ValueError("Pin only non-empty passages from the original")
        if any("clause_spans_s" in s for s in p_segs) and not pin_only and ov.get("columns"):
            events = [e for seg in p_segs for e in verse_events(seg)]
            ov = dict(ov, character_starts=character_starts(ov["columns"], events, voice_offset))
        credit = next((s for s in spoken if s["role"] == "credit"), None)
        credit_start = voice_offset + credit["start"] if credit else None
        v_st = (voice_offset + p_segs[0]["start"]) if p_segs else (b_st + 0.35)
        v_en = (voice_offset + p_segs[-1]["end"]) if p_segs else (b_en - 0.55)
        is_last_beat = (b_idx == len(beat_ranges) - 1)
        max_out = finale_start - 0.70
        if is_last_beat and p_segs:
            p_out = min(max_out, v_en + 1.00)
        else:
            p_out = min(max_out, max(v_en + 0.10, b_en - 0.55))

        # Persistent Pinned Verse Anchor during appreciation narration:
        #   - Normal recitation overlay: pins after recitation finishes until next overlay starts (if pin_during_appreciation=true).
        #   - `pin_only: true` (v1.6 Full-Poem-First -> Appreciation): skips large center/side calligraphy panel and directly
        #     pins the verse in the upper-right safe rail from this appreciation beat's start until the next overlay or finale!
        pin_enabled = True if pin_only else ov.get("pin_during_appreciation", False)
        pin_start = None
        pin_end = None
        if pin_enabled:
            pin_start = round(b_st + 0.25, 3) if pin_only else round(p_out + 0.15, 3)
            if timed and pin_only:
                pin_start = max(pin_start, round(voice_offset + spoken[0]["start"], 3))
            if ov.get("pin_until_beat") is not None:
                end_b = int(ov["pin_until_beat"])
                pin_end = round(max(pin_start + 0.80, beat_ranges[end_b - 1][1] - 0.45), 3)
            elif idx_ov + 1 < len(raw_overlays):
                nxt_ov = raw_overlays[idx_ov + 1]
                nxt_b = int(nxt_ov["beat"])
                nxt_p = [s for s in voice_segs if int(s["beat"]) == nxt_b and s["role"] == "poem"]
                nxt_t = (voice_offset + nxt_p[0]["start"]) if (nxt_p and not nxt_ov.get("pin_only")) else beat_ranges[nxt_b - 1][0]
                pin_end = round(max(pin_start + 0.80, nxt_t - 0.45), 3)
            else:
                pin_end = round(max(pin_start + 0.80, finale_start - 0.45), 3)

        trans_raw = [] if pin_only else normalize_translation_clauses(ov.get("translation"))
        trans_timed = _plan_translation_clauses(trans_raw, p_segs, voice_offset, v_st, v_en, p_out) if trans_raw else []
        trans_layout = ov.get("translation_layout") or t_spec["default_layout"]
        total_trans_chars = sum(len(c["text"]) for c in trans_timed)
        max_vis = max(1, int(t_spec["max_visible_clauses"]))
        rolling_window = bool(
            trans_timed
            and trans_layout == "side_horizontal"
            and len(trans_timed) > max_vis
            and total_trans_chars > int(t_spec["rolling_window_char_threshold"])
        )
        max_orig_chars = max((len(col) for col in (ov.get("columns") or [])), default=7)
        orig_col_h = max_orig_chars * 46 + max(0, max_orig_chars - 1) * 10
        trans_v_max_h = min(540, max(320, orig_col_h + 6))
        trans_rule_h = (
            min(410, max(220, orig_col_h - 40))
            if trans_layout == "side_horizontal"
            else trans_v_max_h
        )

        seal, seal_style = seal_layout(ov.get("author") or full_poem["author"], ov.get("seal") or full_poem.get("seal"), opening=True)
        parts = title_parts(ov.get("title", ""))
        overlays_cfg.append({
            **ov, "title_columns": parts, "secondary_sizes": [column_title_px("opening_secondary", part) for part in parts], "seal": seal, "seal_style": seal_style,
            "pin_only": pin_only,
            "credit_start": credit_start,
            "panel_in": round(max(0.0, b_st + (0.0 if b_idx == 0 else 0.15)), 3),
            "panel_out": round(p_out, 3),
            "voice_start": round(v_st, 3),
            "voice_end": round(v_en, 3),
            "pin_start": pin_start,
            "pin_end": pin_end,
            "pin_side": ov.get("pin_side", "right"),
            "translation_clauses": trans_timed,
            "translation_layout": trans_layout,
            "translation_rolling_window": rolling_window,
            "translation_max_visible": max_vis,
            "translation_rule_h": trans_rule_h,
            "translation_v_max_h": trans_v_max_h,
            "translation_active_opacity": t_spec["active_opacity"],
            "translation_spoken_opacity": t_spec["spoken_opacity"],
            "translation_label_h": t_spec["label_horizontal"],
            "translation_label_v": t_spec["label_vertical"],
        })

    return overlays_cfg, full_poem


def _write_verse_layers(proj_dir, voice_segs, voice_offset, finale_start, timing, overlays_cfg, full_poem):
    glyph_time = "ov.voice_start + k * step"
    if any("character_starts" in ov for ov in overlays_cfg):
        glyph_time = "ov.character_starts ? ov.character_starts[k] : " + glyph_time
    has_any_translation = any(ov["translation_clauses"] for ov in overlays_cfg)
    trans_css_block = (
        f"\n    {translation_type_css()}\n{translation_style_css()}\n"
        if has_any_translation
        else ""
    )

    overlays_html = f"""<template>
  <style>
    {font_css("assets/fonts")}
    #root {{ position: absolute; inset: 0; pointer-events: none; overflow: hidden; }}

    .callig-panel {{
      position: absolute; display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 24px;
      padding: 12px 16px; opacity: 0;
    }}
    .callig-panel.side-left {{ flex-direction: row; }}
    .callig-panel::before {{
      content: ""; position: absolute; inset: -60px -68px -60px -68px; pointer-events: none; z-index: 0;
      background: radial-gradient(ellipse at 50% 48%, rgba(252, 246, 230, 0.64) 0%, rgba(252, 246, 230, 0.34) 44%, rgba(252, 246, 230, 0) 74%);
    }}
    .callig-panel.dark-theme::before {{
      background: radial-gradient(ellipse at 50% 48%, rgba(10, 13, 18, 0.56) 0%, rgba(10, 13, 18, 0.28) 46%, rgba(10, 13, 18, 0) 74%);
    }}
    .callig-panel > * {{ position: relative; z-index: 1; }}
    .orig-group {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 22px;
    }}
    .callig-panel.side-left .orig-group {{ flex-direction: row; }}
    .callig-panel.dark-theme .brush-title {{
      color: #f4eee1;
      text-shadow: 0 2px 18px rgba(6, 5, 4, 0.90), 0 0 6px rgba(244, 238, 225, 0.16);
    }}
    .callig-panel.dark-theme .author-txt {{
      color: #dfd4be;
      text-shadow: 0 2px 12px rgba(6, 5, 4, 0.88);
    }}
    .callig-panel.dark-theme .verse-col {{
      color: #f4eee1;
      text-shadow: 0 2px 18px rgba(6, 5, 4, 0.92), 0 0 6px rgba(244, 238, 225, 0.14);
    }}
    .callig-panel.dark-theme .v-rule {{
      background: linear-gradient(to bottom, rgba(196, 152, 92, 0.12), rgba(196, 152, 92, 0.62), rgba(196, 152, 92, 0.10));
    }}
    .title-col {{ display: flex; flex-direction: column; align-items: center; gap: 10px; }}
    .brush-title {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 10px;
      line-height: 1.02; color: #192024;
      text-shadow: 0 0 18px rgba(252, 246, 230, 0.90), 0 1px 4px rgba(255, 250, 238, 0.72);
    }}
    .brush-title-col {{ display: flex; flex-direction: column; align-items: center; gap: 4px; }}
    .brush-title-sub {{ margin-top: 26px; gap: 5px; opacity: 0.96; }}
    .ch {{ display: block; opacity: 0; }}
    .author-row {{ display: flex; flex-direction: column; align-items: center; gap: 14px; margin-top: 16px; }}
    .author-txt {{
      writing-mode: vertical-rl; letter-spacing: 6px; color: #2b3538; opacity: 0;
      text-shadow: 0 0 14px rgba(252, 246, 230, 0.88);
    }}
    .seal {{
      width: 38px; height: 38px; background: rgba(158, 42, 43, 0.92); border: 2px solid #9e2a2b;
      color: #f4eee1;
      line-height: 1.02; display: flex; flex-direction: column;
      align-items: center; justify-content: center; border-radius: 2px; opacity: 0;
    }}
    .v-rule {{
      width: 1.5px; height: 420px; margin-top: 16px;
      background: linear-gradient(to bottom, rgba(74, 107, 98, 0.12), rgba(74, 107, 98, 0.65), rgba(74, 107, 98, 0.10));
      transform-origin: top center;
    }}
    .verse-wrap {{ display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 20px; margin-top: 14px; }}
    .verse-col {{
      display: flex; flex-direction: column; align-items: center; gap: 10px;
      line-height: 1.08;
      color: #192024;
      text-shadow: 0 0 18px rgba(252, 246, 230, 0.92), 0 1px 4px rgba(255, 250, 238, 0.74);
    }}

    /* === PERSISTENT PINNED VERSE ANCHOR DURING APPRECIATION NARRATION === */
    .pinned-verse {{
      position: absolute; top: 44px; display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 14px;
      padding: 18px 22px 20px 20px; border-radius: 4px; opacity: 0;
      background: linear-gradient(180deg, rgba(16, 22, 26, 0.64) 0%, rgba(16, 22, 26, 0.50) 100%);
      border-right: 3px solid rgba(188, 62, 58, 0.92);
      box-shadow: 0 8px 26px rgba(8, 12, 16, 0.34);
    }}
    .pinned-col {{
      display: flex; flex-direction: column; align-items: center; gap: 5px;
      line-height: 1.08;
      color: #f4efe2; text-shadow: 0 1px 6px rgba(6, 10, 14, 0.85);
    }}
    .pinned-accent {{ color: #f2b578; }}
{trans_css_block}
    {finale_css(full_poem)}
  </style>

  <div id="root" data-composition-id="poetry-overlays" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}">
    <div id="verse-panels-host"></div>
    {finale_markup(full_poem)}
  </div>

  <script>
    (function () {{
      const overlays = {json.dumps(overlays_cfg, ensure_ascii=False)};
      const finaleStart = {timing["start_s"]:.3f};
      const host = document.getElementById("verse-panels-host");
      const tl = gsap.timeline({{ paused: true }});

      overlays.forEach(function (ov, idx) {{
        const accentWords = ov.accents || [];
        if (!ov.pin_only) {{
        const hasTrans = Array.isArray(ov.translation_clauses) && ov.translation_clauses.length > 0;
        const p = document.createElement("div");
        p.id = "ov-" + idx;
        p.className = "callig-panel" + (ov.dark_theme ? " dark-theme" : "") + (ov.side === "left" ? " side-left" : "");
        if (ov.side === "left") {{ p.style.left = (ov.offset_x || 76) + "px"; }}
        else {{ p.style.right = (ov.offset_x || 68) + "px"; }}
        p.style.top = (ov.offset_y || (hasTrans ? 76 : 82)) + "px";

        const origGroup = document.createElement("div");
        origGroup.className = "orig-group";

        const titleChs = [];
        if (ov.title) {{
          const tcol = document.createElement("div");
          tcol.className = "title-col";
          const bt = document.createElement("div");
          bt.className = "brush-title";
          const tParts = ov.title_columns;
          tParts.forEach(function (part, pIdx) {{
            const col = document.createElement("div");
            col.className = pIdx === 0 ? "brush-title-col" : "brush-title-col brush-title-sub";
            if (pIdx) col.style.setProperty("--secondary-title-size", ov.secondary_sizes[pIdx] + "px");
            for (let k = 0; k < part.length; k++) {{
              const s = document.createElement("span");
              s.className = part[k] === "·" ? "ch fp-dot" : "ch"; s.textContent = part[k];
              col.appendChild(s); titleChs.push(s);
            }}
            bt.appendChild(col);
          }});
          tcol.appendChild(bt);
          const arow = document.createElement("div");
          arow.className = "author-row";
          const au = document.createElement("div");
          au.className = "author-txt"; au.textContent = ov.author || "";
          const se = document.createElement("div");
          se.className = "seal"; se.setAttribute("data-layout-ignore", "");
          se.style.cssText = ov.seal_style;
          const stxt = ov.seal;
          for (let k = 0; k < stxt.length; k++) {{
            const sp = document.createElement("span"); sp.textContent = stxt[k]; se.appendChild(sp);
          }}
          arow.appendChild(au); arow.appendChild(se);
          tcol.appendChild(arow);
          origGroup.appendChild(tcol);
          p._authorEl = au; p._sealEl = se;
        }}

        let rule = null;
        if (ov.title || !hasTrans) {{
          rule = document.createElement("div");
          rule.className = "v-rule"; rule.setAttribute("data-layout-ignore", "");
          origGroup.appendChild(rule);
        }}

        const vwrap = document.createElement("div");
        vwrap.className = "verse-wrap";
        const allChars = [];
        (ov.columns || []).forEach(function (colText) {{
          const cEl = document.createElement("div");
          cEl.className = "verse-col";
          for (let k = 0; k < colText.length; k++) {{
            const sp = document.createElement("span");
            sp.className = "ch";
            sp.textContent = colText[k];
            let isAcc = false;
            accentWords.forEach(function (aw) {{ if (colText.indexOf(aw) !== -1 && aw.indexOf(colText[k]) !== -1) isAcc = true; }});
            sp._accent = isAcc;
            cEl.appendChild(sp);
            allChars.push(sp);
          }}
          vwrap.appendChild(cEl);
        }});
        origGroup.appendChild(vwrap);
        p.appendChild(origGroup);

        // Animate panel in right as text/rule begins revealing (never flash an empty backdrop on frame 0 or pre-voice)
        const isHeroOpen = (ov.credit_start === null && ov.panel_in <= 0.05 && titleChs.length > 0 && ov.voice_start >= 2.2);
        const tBase = ov.credit_start ?? (isHeroOpen ? 0.90 : (ov.panel_in + 0.16));
        const tStep = isHeroOpen ? 0.24 : 0.16;
        const firstTextT = titleChs.length > 0 ? tBase : ov.voice_start;
        const panelInT = isHeroOpen ? 0.70 : Math.max(ov.panel_in, firstTextT - 0.18);

        if (hasTrans) {{
          const tClauses = ov.translation_clauses;
          const activeOp = ov.translation_active_opacity;
          const spokenOp = ov.translation_spoken_opacity;
          const tFirst = tClauses[0].start;

          const tRule = document.createElement("div");
          tRule.className = "trans-rule";
          tRule.setAttribute("data-layout-ignore", "");
          tRule.style.height = ov.translation_rule_h + "px";
          p.appendChild(tRule);
          tl.fromTo(tRule, {{ scaleY: 0, opacity: 0 }}, {{ scaleY: 1, opacity: 1, duration: 0.42, ease: "power3.out" }}, Math.max(panelInT, tFirst - 0.10));

          if (ov.translation_layout === "side_vertical") {{
            const vWrap = document.createElement("div");
            vWrap.className = "trans-v-wrap";
            const vTag = document.createElement("div");
            vTag.className = "trans-v-tag";
            vTag.textContent = ov.translation_label_v;
            const vBody = document.createElement("div");
            vBody.className = "trans-v-body";
            vBody.style.maxHeight = ov.translation_v_max_h + "px";
            const vEls = [];
            tClauses.forEach(function (cl) {{
              const sp = document.createElement("span");
              sp.className = "trans-v-clause";
              sp.textContent = cl.text;
              vBody.appendChild(sp);
              vEls.push({{ el: sp, start: cl.start }});
            }});
            vWrap.appendChild(vTag);
            vWrap.appendChild(vBody);
            p.appendChild(vWrap);

            tl.fromTo(vTag, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.36, ease: "power2.out" }}, Math.max(panelInT, tFirst - 0.06));
            vEls.forEach(function (item, cIdx) {{
              tl.fromTo(item.el, {{ opacity: 0 }}, {{ opacity: activeOp, duration: 0.40, ease: "power2.out" }}, item.start);
              if (cIdx > 0) {{
                tl.to(vEls[cIdx - 1].el, {{ opacity: spokenOp, duration: 0.35, ease: "sine.inOut" }}, item.start);
              }}
            }});
          }} else {{
            const hBlock = document.createElement("div");
            hBlock.className = "trans-h-block";
            const tagRow = document.createElement("div");
            tagRow.className = "trans-tag-row";
            const tagSpan = document.createElement("span");
            tagSpan.className = "trans-tag";
            tagSpan.textContent = ov.translation_label_h;
            const tagLine = document.createElement("span");
            tagLine.className = "trans-tag-line";
            tagLine.setAttribute("data-layout-ignore", "");
            tagRow.appendChild(tagSpan);
            tagRow.appendChild(tagLine);
            hBlock.appendChild(tagRow);

            const clausesHost = document.createElement("div");
            clausesHost.className = "trans-clauses";
            hBlock.appendChild(clausesHost);
            p.appendChild(hBlock);

            tl.fromTo(
              tagRow,
              {{ opacity: 0, x: ov.side === "left" ? -6 : 6 }},
              {{ opacity: 1, x: 0, duration: 0.38, ease: "power2.out" }},
              Math.max(panelInT, tFirst - 0.06)
            );

            if (ov.translation_rolling_window) {{
              const pageSize = Math.max(1, ov.translation_max_visible || 2);
              const pages = [];
              for (let sIdx = 0; sIdx < tClauses.length; sIdx += pageSize) {{
                pages.push(tClauses.slice(sIdx, sIdx + pageSize));
              }}
              let prevPageEl = null;
              pages.forEach(function (pageClauses, pIdx) {{
                const pageEl = document.createElement("div");
                pageEl.className = pIdx === 0 ? "trans-page" : "trans-page trans-page-overlay";
                if (pIdx > 0) pageEl.setAttribute("data-layout-ignore", "");
                const pEls = [];
                pageClauses.forEach(function (cl) {{
                  const pEl = document.createElement("p");
                  pEl.className = "trans-p";
                  pEl.textContent = cl.text;
                  pageEl.appendChild(pEl);
                  pEls.push({{ el: pEl, start: cl.start }});
                }});
                clausesHost.appendChild(pageEl);
                if (prevPageEl) {{
                  tl.to(prevPageEl, {{ opacity: 0, y: -4, duration: 0.30, ease: "sine.inOut" }}, Math.max(panelInT, pageClauses[0].start - 0.32));
                }}
                pEls.forEach(function (item, j) {{
                  tl.fromTo(item.el, {{ opacity: 0, y: 6 }}, {{ opacity: activeOp, y: 0, duration: 0.40, ease: "power2.out" }}, item.start);
                  if (j > 0) {{
                    tl.to(pEls[j - 1].el, {{ opacity: spokenOp, duration: 0.35, ease: "sine.inOut" }}, item.start);
                  }}
                }});
                prevPageEl = pageEl;
              }});
            }} else {{
              const pEls = [];
              tClauses.forEach(function (cl) {{
                const pEl = document.createElement("p");
                pEl.className = "trans-p";
                pEl.textContent = cl.text;
                clausesHost.appendChild(pEl);
                pEls.push({{ el: pEl, start: cl.start }});
              }});
              pEls.forEach(function (item, cIdx) {{
                tl.fromTo(item.el, {{ opacity: 0, y: 6 }}, {{ opacity: activeOp, y: 0, duration: 0.40, ease: "power2.out" }}, item.start);
                if (cIdx > 0) {{
                  tl.to(pEls[cIdx - 1].el, {{ opacity: spokenOp, duration: 0.35, ease: "sine.inOut" }}, item.start);
                }}
              }});
            }}
          }}
        }}

        host.appendChild(p);

        tl.fromTo(p, {{ opacity: 0 }}, {{ opacity: 1, duration: 0.45, ease: "power2.out" }}, panelInT);
        if (rule) {{
          tl.fromTo(rule, {{ scaleY: 0, opacity: 0 }}, {{ scaleY: 1, opacity: 1, duration: isHeroOpen ? 0.70 : 0.50, ease: "power3.out" }}, isHeroOpen ? 0.80 : Math.max(panelInT, firstTextT - 0.12));
        }}

        titleChs.forEach(function (el, k) {{
          tl.fromTo(el, {{ opacity: 0, filter: "blur(8px)", y: -10 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: isHeroOpen ? 0.50 : 0.36, ease: "power3.out" }}, tBase + k * tStep);
        }});
        if (p._authorEl) tl.fromTo(p._authorEl, {{ opacity: 0 }}, {{ opacity: 0.90, duration: 0.48, ease: "power2.out" }}, isHeroOpen ? 1.95 : (ov.panel_in + 0.65));
        if (p._sealEl) tl.fromTo(p._sealEl, {{ opacity: 0, scale: 1.16 }}, {{ opacity: 0.95, scale: 1.0, duration: 0.38, ease: "power3.out" }}, isHeroOpen ? 2.35 : (ov.panel_in + 0.85));

        const accentColor = ov.dark_theme ? "#f2b578" : "#9E2A2B";
        const span = Math.max(1.2, (ov.voice_end - ov.voice_start) * 0.86);
        const step = allChars.length > 1 ? (span / allChars.length) : 0.25;
        allChars.forEach(function (sp, k) {{
          const t0 = {glyph_time};
          tl.fromTo(sp, {{ opacity: 0, filter: "blur(6px)", y: -7 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: 0.26, ease: "power3.out" }}, t0);
          if (sp._accent) {{
            tl.to(sp, {{ color: accentColor, duration: 0.32, ease: "power2.out" }}, t0 + 0.18);
          }}
        }});

        tl.to(p, {{ opacity: 0, duration: 0.58, ease: "sine.inOut" }}, ov.panel_out);
        }}

        // Persistent Pinned Verse Anchor: stays fixed on screen through entire appreciation until next verse begins!
        if (ov.pin_start !== null && ov.pin_end !== null && ov.pin_end > ov.pin_start + 0.5) {{
          const pv = document.createElement("div");
          pv.id = "pv-" + idx;
          pv.className = "pinned-verse";
          pv.setAttribute("data-layout-ignore", "");
          if (ov.pin_side === "left") {{ pv.style.left = "48px"; }}
          else {{ pv.style.right = "48px"; }}
          (ov.columns || []).forEach(function (colText) {{
            const cEl = document.createElement("div");
            cEl.className = "pinned-col";
            for (let k = 0; k < colText.length; k++) {{
              const sp = document.createElement("span");
              sp.textContent = colText[k];
              let isAcc = false;
              accentWords.forEach(function (aw) {{ if (colText.indexOf(aw) !== -1 && aw.indexOf(colText[k]) !== -1) isAcc = true; }});
              if (isAcc) sp.className = "pinned-accent";
              cEl.appendChild(sp);
            }}
            pv.appendChild(cEl);
          }});
          host.appendChild(pv);
          tl.fromTo(pv, {{ opacity: 0, y: -8 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power2.out" }}, ov.pin_start);
          tl.to(pv, {{ opacity: 0, y: -6, duration: 0.42, ease: "sine.inOut" }}, ov.pin_end);
        }}
      }});

      // === BUILD & ANIMATE FULL-POEM CLOSING SHOWCASE CARD ===
      const fpCols = document.querySelectorAll("#fp-body > *");
      const entry = {timing["entry_scale"]:.3f};
      tl.fromTo("#full-poem-finale", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.95 * entry, ease: "power2.out" }}, finaleStart);
      tl.fromTo("#fp-head", {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.65 * entry, ease: "power3.out" }}, finaleStart + 0.25 * entry);
      tl.fromTo("#fp-rule", {{ scaleY: 0, opacity: 0 }}, {{ scaleY: 1, opacity: 1, duration: 0.65 * entry, ease: "power3.out" }}, finaleStart + 0.35 * entry);
      // Fit every DOM child, including a stanza divider, inside the same reveal window.
      const colStep = ({timing["reveal_s"]:.3f} - entry) / Math.max(1, fpCols.length - 1);
      fpCols.forEach(function (el, idx) {{
        tl.fromTo(el, {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.55 * entry, ease: "power3.out" }}, finaleStart + 0.45 * entry + idx * colStep);
      }});

      window.__timelines = window.__timelines || {{}};
      window.__timelines["poetry-overlays"] = tl;
    }})();
  </script>
</template>
"""
    (proj_dir / "compositions" / "poetry-overlays.html").write_text(overlays_html, encoding="utf-8")

    # --- 4. compositions/captions.html ---
    cues = []
    for seg in voice_segs:
        for part in verse_events(seg):
            cues.extend(split_clean_captions(part["text"], voice_offset + part["start"],
                                             voice_offset + part["end"], seg["role"] in RECITATION_ROLES))

    scrim_end = round(min(finale_start - 0.15, cues[-1]["end"] + 0.25), 3) if cues else finale_start
    captions_html = f"""<template>
  <style>
    {font_css("assets/fonts")}
    {type_css(full_poem["title"], len(full_poem["columns"]), captions=True)}
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    {caption_style_css()}
  </style>
  <div id="root" data-composition-id="captions-layer" data-width="{MASTER_SIZE[0]}" data-height="{MASTER_SIZE[1]}">
    <div id="cap-scrim" class="cap-scrim" data-layout-ignore></div>
    <div id="cap-host"></div>
  </div>
  <script>
    (function () {{
      const cues = {json.dumps(cues, ensure_ascii=False)};
      const host = document.getElementById("cap-host");
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#cap-scrim", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.45, ease: "power2.out" }}, {max(0.1, voice_offset - 0.2):.3f});
      tl.to("#cap-scrim", {{ opacity: 0, duration: 0.65, ease: "power2.inOut" }}, {scrim_end:.3f});

      cues.forEach(function (c, i) {{
        const div = document.createElement("div");
        div.id = "cap-" + i;
        div.className = "cap-cue";
        div.setAttribute("data-layout-allow-caption-zone", "");
        div.textContent = c.text;
        host.appendChild(div);
        const dur = Math.max(0.25, c.end - c.start);
        const fi = Math.min(0.16, dur * 0.18);
        const fo = Math.min(0.14, dur * 0.18);
        tl.fromTo("#" + div.id, {{ opacity: 0, y: 6 }}, {{ opacity: 1, y: 0, duration: fi, ease: "power3.out" }}, c.start);
        tl.to("#" + div.id, {{ opacity: 0, y: -3, duration: fo, ease: "power2.in" }}, Math.max(c.start + fi, c.end - fo));
      }});
      window.__timelines = window.__timelines || {{}};
      window.__timelines["captions-layer"] = tl;
    }})();
  </script>
</template>
"""
    (proj_dir / "compositions" / "captions.html").write_text(captions_html, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--match-finale", nargs="?", const="", metavar="TITLE", help="Require a master typography comparison")
    ap.add_argument("--plan-clips", action="store_true",
                    help="Print per-shot required seconds and ltx_length / gflow_duration_s at the manifest master fps (run after voice, before animation), then exit")
    ap.add_argument("--stage", action="store_true",
                    help="Retired: review the encoded take before running deliver_episode.py stage")
    args = ap.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    manifest_dir = args.manifest.resolve().parent
    summary_path = resolve_ref(manifest.get("voice_summary_json"), manifest_dir, Path.cwd())
    plan_path = resolve_ref(manifest.get("voice_plan_json"), manifest_dir, Path.cwd())
    if summary_path is None or plan_path is None:
        raise ValueError("The manifest must reference voice_summary_json and voice_plan_json.")
    voice_rec = json.loads(summary_path.read_text(encoding="utf-8-sig"))[0]
    voice_segs = voice_rec["segments"]
    voice_plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    plan_segs = edition_segments(voice_plan)
    if "appreciation_review" in manifest or any(seg["role"] == "narration" for seg in plan_segs):
        check_production_appreciation(plan_segs, manifest, manifest_dir)
    else:
        script_by_beat(plan_segs, "recitation")
        check_opening(plan_segs, manifest)
        check_approved_opening(manifest, manifest_dir, "recitation")
    if [(s["role"], s["text"].strip()) for s in voice_segs] != [(s["role"], s["text"].strip()) for s in plan_segs]:
        raise ValueError("The synthesized voice summary differs from the voice plan. Regenerate the audio.")
    timed_voice_path = verify_clause_track(voice_rec, plan_segs, summary_path.parent, manifest_dir, plan_path.parent)
    finale = plan_card(plan_segs, manifest.get("full_poem_finale"), manifest)
    assessment = check_handoff_finale(manifest, manifest_dir, finale, FONTS_SRC)
    handoff_receipt = find_preprocess_handoff(manifest, manifest_dir)
    approved_moves = {}
    if handoff_receipt and handoff_receipt.is_file():
        approved_moves = json.loads(handoff_receipt.read_text(encoding="utf-8-sig")).get("visual", {}).get("camera_moves", {})
        for dir_field in ("preprocess_frames_dir", "keyframes_dir"):
            raw_dir = manifest.get(dir_field)
            if not raw_dir:
                continue
            cand_dir = Path(raw_dir) if Path(raw_dir).is_absolute() else (manifest_dir / raw_dir)
            if not cand_dir.is_dir():
                continue
            has_imgs = any(
                p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
                for p in cand_dir.rglob("*")
            )
            if has_imgs or dir_field == "preprocess_frames_dir":
                req_keys = (
                    [sh["keyframe"] for sh in manifest.get("shots", []) if sh.get("keyframe")]
                    if dir_field == "preprocess_frames_dir"
                    else None
                )
                fin_keys = [sh["keyframe"] for sh in manifest.get("shots", []) if sh.get("span") == "finale" and sh.get("keyframe")]
                pf_report = verify_preprocess_frames([cand_dir], handoff_receipt, required_keys=req_keys, finale_keys=fin_keys)
                if pf_report["status"] != "passed":
                    raise RuntimeError(
                        f"PREPROCESS THUMBNAIL / FRAME INTEGRITY GATE FAILED on {cand_dir}:\n  - "
                        + "\n  - ".join(pf_report["issues"])
                    )
    require_master(assessment, args.match_finale)
    if assessment.get("reference") is not None:
        # An imported reference may be proven, but this edition's encoded hold does not exist yet.
        assessment = {**assessment, "status": "reference_pending"}
    if assessment.get("reference") is not None and "evidence" not in assessment and not args.plan_clips:
        assessment["evidence"] = inspect_reference(assessment["reference"], manifest_dir, FONTS_SRC)
    manifest["full_poem_finale"] = finale
    for vs, ps in zip(voice_segs, plan_segs):
        vs["beat"] = int(ps["beat"])

    voice_offset = voice_offset_s(manifest)
    manifest["voice_dur_s"] = float(voice_rec["duration_s"])
    n_beats = max(int(s["beat"]) for s in voice_segs)
    shots = manifest["shots"]
    bind_approved_moves(shots, approved_moves)

    # Compute exact beat start/end midpoints cleanly inside inter-beat pauses!
    beat_first_st: dict[int, float] = {}
    beat_last_en: dict[int, float] = {}
    for s in voice_segs:
        b = int(s["beat"])
        st = voice_offset + float(s["start"])
        en = voice_offset + float(s["end"])
        beat_first_st[b] = min(beat_first_st.get(b, 1e9), st)
        beat_last_en[b] = max(beat_last_en.get(b, 0.0), en)

    beat_cuts: list[float] = []
    for b in range(1, n_beats):
        end_cur = beat_last_en[b]
        start_nxt = beat_first_st[b + 1]
        beat_cuts.append(round((end_cur + start_nxt) * 0.5, 3))

    last_speech_end = beat_last_en[n_beats]
    finale_hold = float(manifest.get("finale_hold_s", 6.8))
    finale_start = round(last_speech_end + 0.55, 3)
    master_fps = _resolve_master_fps(manifest)
    timing = plan_finale_timing(finale, finale_start, finale_hold, master_fps)
    total_dur = timing["end_s"]

    has_finale_shot = any(sh.get("span") == "finale" for sh in shots)
    beat_cuts.append(finale_start if has_finale_shot else total_dur)

    beat_ranges: list[tuple[float, float]] = []
    prev = 0.0
    for c in beat_cuts:
        beat_ranges.append((prev, c))
        prev = c

    # Compute exact per-shot spans (supports 1-shot-per-beat legacy AND v1.4 multi-shot zero-loop coverage!)
    uses_explicit_beats = any(("beat" in sh or sh.get("span") == "finale") for sh in shots)
    shot_spans: list[tuple[float, float]] = []
    if not uses_explicit_beats:
        assert len(shots) == len(beat_ranges), "Legacy manifest requires len(shots) == n_beats"
        shot_spans = list(beat_ranges)
    else:
        # Group shots in manifest order by beat / finale span
        groups: list[tuple[str | int, list[dict]]] = []
        for sh in shots:
            key: str | int = "finale" if sh.get("span") == "finale" else int(sh["beat"])
            if groups and groups[-1][0] == key:
                groups[-1][1].append(sh)
            else:
                groups.append((key, [sh]))
        for key, grp in groups:
            if key == "finale":
                g_st, g_en = finale_start, total_dur
            else:
                g_st, g_en = beat_ranges[int(key) - 1]
            if len(grp) == 1:
                shot_spans.append((g_st, g_en))
            else:
                has_weights = any("weight" in sh for sh in grp)
                b_segs = [s for s in voice_segs if key != "finale" and int(s["beat"]) == int(key)]
                if (not has_weights) and len(grp) == len(b_segs):
                    cur = g_st
                    for i in range(len(grp) - 1):
                        mid = round((voice_offset + b_segs[i]["end"] + voice_offset + b_segs[i + 1]["start"]) * 0.5, 3)
                        shot_spans.append((cur, mid))
                        cur = mid
                    shot_spans.append((cur, g_en))
                else:
                    ws = [float(sh.get("weight", 1.0)) for sh in grp]
                    wsum = sum(ws)
                    cur = g_st
                    for i, w in enumerate(ws):
                        nxt = g_en if i == len(ws) - 1 else round(cur + (g_en - g_st) * (w / wsum), 3)
                        shot_spans.append((cur, nxt))
                        cur = nxt

    shot_cuts = [en for _, en in shot_spans]

    xfade = float(manifest.get("xfade_d", 0.8))
    review = clause_review(voice_segs, voice_offset, master_fps, shot_cuts[:-1], xfade)
    if review["pending_segments"]:
        print(f"Clause timing pending for voice segments {review['pending_segments']}; "
              "legacy text timing is not evidence of cue order.", file=sys.stderr)
    if timed_voice_path is not None:
        _verse_panels(manifest, voice_segs, beat_ranges, finale_start)
    if args.plan_clips:
        # Pre-animation sizing: every clip is generated natively at master_fps (30 or 24) and long enough to play once.
        targets = shot_target_durs(manifest, shot_spans)
        tokens = json.loads((SKILL_ROOT.parent / "shared" / "config" / "brand-tokens.json").read_text(encoding="utf-8"))
        video_tok = tokens.get("video") or {}
        max_frames = int(video_tok.get("ltx2_max_frames", 321))
        acting_warn_s = float((video_tok.get("camera_and_acting") or {}).get("character_acting_warn_s", 7.5))
        plan = []
        for idx, (sh, (st_t, en_t), need) in enumerate(zip(shots, shot_spans, targets), 1):
            frames = ltx_frames_for(need, master_fps)
            entry = {
                "shot": idx,
                "file": sh["file"],
                "span_s": [round(st_t, 3), round(en_t, 3)],
                "needs_s": round(need, 3),
                "ltx_length": frames,
                "ltx_seconds": round(frames / float(master_fps), 3),
                "too_long": frames > max_frames,
                "acting_beat_long": (sh.get("span") != "finale") and (need > acting_warn_s),
            }
            if "camera_move" in sh:
                entry.update(camera_move=sh["camera_move"], camera_direction=view_direction(sh["camera_move"]))
            elif sh.get("span") != "finale":
                entry["camera_pending"] = "Set camera_move from the approved storyboard before animation"
            if master_fps == 24:
                # Remove binary noise from subtracting cut times and adding both handles.
                # 10.000000000000002 fits a two-ended take; 10.001 needs another second.
                entry["gflow_duration_s"] = max(3, math.ceil(round(need, 9)))
                entry["gflow_end_frame_too_long"] = entry["gflow_duration_s"] > 10
                entry["gflow_needs_extend"] = entry["gflow_duration_s"] > 15
            if handoff_receipt and handoff_receipt.is_file() and sh.get("keyframe"):
                entry["preprocess_sources"] = resolve_preprocess_shot_sources(
                    handoff_receipt,
                    sh["keyframe"],
                    is_finale=(sh.get("span") == "finale"),
                )
            plan.append(entry)
        print(json.dumps({
            "fps": master_fps,
            "finale_typography": assessment,
            "finale_timing": timing,
            "max_frames": max_frames,
            "planned_clause_review": review,
            "total_dur_s": total_dur,
            "note": (
                "gflow video i2v --model omni-1.2 --aspect 16:9 --duration <gflow_duration_s> (<=10s with --end-frame; prefer 4-6s character acting / 6-10s camera glide; review acting_beat_long for dead time; split overlong beats at a change of action or attention)"
                if master_fps == 24
                else f"gen_ltx2_i2v.py --fps {master_fps} --length <ltx_length> [--acting-span auto] [--end-image last.png] [--camera-move]; prefer 4-6s character acting (wide_pose 0.82/0.45, subtle_micro 0.85/0.65) / 6-10s scenic glides; review acting_beat_long for dead time; split overlong beats at a change of action or attention (attach --end-image ONLY on the final part if continuing)"
            ),
            "shots": plan,
        }, ensure_ascii=False, indent=2))
        return 0
    if args.stage:
        ap.error("Build without --stage. Review the encoded camera work, then use deliver_episode.py stage.")
    print(
        f"=== Building {manifest['title']} (total={total_dur:.2f}s, fps={master_fps}, finale_start={finale_start:.2f}s, "
        f"beats={n_beats}, unique_shots={len(shots)}, ZERO-LOOP enforced) ===",
        flush=True,
    )

    proj_dir = Path(manifest["project_dir"])
    tmp_dir = Path(manifest["work_dir"]) / "_conform_stab_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Stage this edition's voice, voice-ducked music and optional ambience.
    aud_dir = proj_dir / "assets" / "audio"
    aud_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(timed_voice_path or voice_rec["out_voice_wav"], aud_dir / "voice_stereo.wav")
    render_ducked_music(
        Path(manifest["bgm_wav"]), aud_dir / "voice_stereo.wav", aud_dir / "bgm_ducked.wav",
        duration_s=total_dur, voice_offset_s=voice_offset, bgm_volume=manifest.get("bgm_volume"),
    )
    if manifest.get("ambience"):
        fade_zero = None
        fade_beat = manifest.get("ambience_fade_out_beat") or manifest.get("rain_stop_beat")
        if fade_beat:
            rb = int(fade_beat)
            fade_zero = beat_ranges[rb - 1][0] + 1.2
            manifest["ambience_dur_s"] = round(fade_zero + 2.0, 2)
        else:
            manifest["ambience_dur_s"] = total_dur
        build_ambience_wav(aud_dir / "ambience.wav", manifest["ambience"], float(manifest["ambience_dur_s"]), fade_zero_at=fade_zero)

    # 2. Build ZERO-LOOP native-fps base video (+ per-shot motion/judder gate)
    cut_centers = build_base_video(manifest, shot_spans, total_dur,
                                   proj_dir / "assets" / "video" / f"base_{master_fps}fps.mp4", tmp_dir)

    # 3. Write complete HyperFrames project (with Full-Poem Closing Showcase!)
    write_hyperframes_project(manifest, voice_segs, beat_ranges, shot_cuts, total_dur, finale_start, proj_dir,
                              finale_timing=timing)

    # 4. Run SIL OFL font gate, unified caption style gate & HyperFrames lint
    subprocess.run([sys.executable, str(CHECK_SCRIPT), "fonts", str(proj_dir)], check=True)
    subprocess.run([sys.executable, str(CHECK_SCRIPT), "captions", str(proj_dir)], check=True)
    subprocess.run([HYPERFRAMES_CMD, "lint", str(proj_dir), "--json"], check=True)

    # 5. Render HyperFrames -> broadcast loudness master (-15.5 LUFS, TP <= -1.8 dBTP)
    out_raw = Path(manifest["out_raw_mp4"])
    out_master = Path(manifest["out_master_mp4"])
    out_raw.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([HYPERFRAMES_CMD, "render", str(proj_dir), "--output", str(out_raw), "--fps", str(master_fps), "--quality", "looks"], check=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(out_raw),
            "-c:v", "copy",
            "-af", "loudnorm=I=-15.5:TP=-1.8:LRA=8.0",
            "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(out_master),
        ],
        check=True,
    )

    # 6. Video consistency gate
    subprocess.run([sys.executable, str(CHECK_SCRIPT), "video", str(out_master), "--fps", str(master_fps)], check=True)

    # 7. Extract decoded QA grid (every unique shot midpoint + Full-Poem Finale Showcase frame!)
    qa_dir = Path(manifest["qa_dir"])
    qa_dir.mkdir(parents=True, exist_ok=True)
    sample_ts = [round((st + en) * 0.5, 2) for st, en in shot_spans]
    sample_ts[-1] = round((timing["fully_visible_s"] + timing["fade_start_s"]) / 2, 2)
    # Also save dedicated edition-named full-resolution finale card screenshot so dual editions never overwrite each other
    finale_png = qa_dir / f"{out_master.stem}_finale_card.png"
    if assessment.get("reference") is not None:
        encoded = {"file": str(out_master.resolve()), "sha256": hash_file(out_master), "at_s": sample_ts[-1], "card": finale}
        hold = inspect_reference(encoded, manifest_dir, FONTS_SRC, save_frame=finale_png)
        assessment = {**assessment, "status": "reference_verified", "encoded_hold": {**hold, "at_s": encoded["at_s"]},
                      "encoded_master_sha256": encoded["sha256"]}
    else:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{sample_ts[-1]:.2f}", "-i", str(out_master), "-frames:v", "1", str(finale_png)],
            check=True,
        )
    cut_review = write_cut_review(out_master, qa_dir, shots, cut_centers, fps=master_fps,
                                  finale_typography=assessment, finale_timing=timing)
    tiles = []
    for idx, ts in enumerate(sample_ts, 1):
        p = qa_dir / f"tile_{out_master.stem}_{idx:02d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(out_master), "-frames:v", "1", "-vf", "scale=480:270", str(p)],
            check=True,
        )
        tiles.append(p)

    cols = 4
    rows = []
    for r in range(0, len(tiles), cols):
        chunk = tiles[r : r + cols]
        while len(chunk) < cols:
            chunk.append(tiles[-1])
        row_p = qa_dir / f"qa_row_{out_master.stem}_{r // cols}.png"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        for c in chunk:
            cmd += ["-i", str(c)]
        cmd += ["-filter_complex", f"hstack=inputs={cols}", str(row_p)]
        subprocess.run(cmd, check=True)
        rows.append(row_p)

    grid_out = qa_dir / f"{out_master.stem}_qa_grid.png"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for rp in rows:
        cmd += ["-i", str(rp)]
    cmd += ["-filter_complex", f"vstack=inputs={len(rows)}", str(grid_out)]
    subprocess.run(cmd, check=True)

    # Leave time for full-episode camera review before staging.
    delivery_info = None
    next_stage_hint = None
    if manifest.get("delivery_slug"):
        next_stage_hint = (
            f"After reviewing both encoded editions in *_cuts.json, stage them together with: "
            f"python poetry-video-production/scripts/deliver_episode.py stage --slug {manifest['delivery_slug']} "
            f"--master <appreciation_master.mp4> --extra-masters <recitation_master.mp4> "
            f"--qa-dir <appreciation_qa> --cut-review-dir <recitation_qa> --publish-kit-dir <publish_kit> "
            f"--preprocess-handoff <confirmed_handoff.json>"
        )

    print(json.dumps({
        "status": "ok",
        "master": str(out_master),
        "qa_grid": str(grid_out),
        "cut_review": str(cut_review) if cut_review else None,
        "finale_card": str(finale_png),
        "finale_typography": assessment,
        "finale_timing": timing,
        "conformed_clause_review": clause_review(voice_segs, voice_offset, master_fps, cut_centers, xfade),
        "delivery": delivery_info,
        "next_stage_hint": next_stage_hint,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
