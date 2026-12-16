#!/usr/bin/env python3
"""Consistency validator for poetry-video-production.

Subcommands:
  script            Screen narration text for textbook clichés, exam-style jargon, AI tone, and banned phrases.
  appreciation      Check the finished voice plan against its close-reading notes and any approved storyboard.
  dual-recitation   Verify recitation voice, overlays, shared clips, and timing match across 朗诵版 and 赏析版.
  polyphone         Audit & apply IndexTTS-2.5 <字|PINYIN> polyphone annotations from config/polyphone-glossary.json.
  style-prompt      Screen positive visual prompts for banned CG/2D/eerie/shifty-eye/blank-paper triggers.
  footwear          Screen positive visual prompts for prohibited wooden clogs/geta/teeth soles.
  preprocess-frames Verify staged production frames against qa/preprocess/handoff.json and reject thumbnails.
  fonts             Audit HyperFrames project for commercial-safe SIL OFL fonts only and verify local font files exist.
  captions          Audit HyperFrames captions.html for one unified subtitle style, zero .cap-verse fork, clean punctuation, and single-line cap.
  video             Verify resolution, fps, codec, pix_fmt, sample rate, channels, LUFS and true peak against brand tokens.
  motion            Per-shot temporal QA: periodic judder (fps conversion/blending), duplicate frames, shake, wobble.
  contact-sheet     Build a multi-episode visual consistency comparison grid from rendered videos.
  keyframe-sheet    Build character_face_qa.png / all_keyframes_qa.png grids from keyframe images.
  publish-kit       Audit the four preprocessing covers and multi-platform publish_copy.md before delivery.
  continuity-lint   Lint the keyframe spec + continuity bible (scenes, costume states, props, vehicles, masters).
  continuity-sheet  Build continuity_qa.png: keyframes grouped per scene / recurring object / character.
  continuity-clips  Cut-continuity QA on clips: same-scene cut pairs + in-clip first/last drift sheet.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
SHARED_ROOT = SKILL_ROOT.parent / "shared"
TOKENS_PATH = SHARED_ROOT / "config" / "brand-tokens.json"

sys.path.insert(0, str(SHARED_ROOT / "scripts"))
from acting_plan import ALLOWED_CAMERA_MOVES
from camera_review import pending_view, require_view
from appreciation import appreciation_timing, checked_production_script, edition_segments
from episode_standards import (BANNED_SCRIPT_GROUPS as BANNED_GROUPS, check_cover_copy, confirmed_cover_hashes,
                               is_os_metadata, screen_script_text, validate_production_frame,
                               verify_preprocess_frames)


def load_tokens() -> dict[str, Any]:
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def cmd_script(args: argparse.Namespace) -> int:
    path = Path(args.script)
    if not path.is_file():
        print(json.dumps({"status": "error", "message": f"File not found: {path}"}, ensure_ascii=False))
        return 2
    text = path.read_text(encoding="utf-8")
    findings = screen_script_text(text)

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    blocking = [f for f in findings if f["severity"] == "blocking"]
    report = {
        "status": "passed" if not blocking else "failed",
        "file": str(path),
        "char_count": len(re.sub(r"\s+", "", text)),
        "paragraph_count": len(paragraphs),
        "blocking_count": len(blocking),
        "findings": findings,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not blocking else 1


def cmd_appreciation(args: argparse.Namespace) -> int:
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        plan = json.loads(args.voice_plan.read_text(encoding="utf-8-sig"))
        discussed, review = checked_production_script(edition_segments(plan), manifest, args.manifest.resolve().parent,
                                                      require_focus=args.require_focus)
        report = {"matched_passages": sum(map(len, discussed.values()))}
        if "focus" in review:
            report["appreciation_timing"] = appreciation_timing(plan["jobs"][0], manifest, review["focus"])
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "failed", "detail": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"status": "passed", **report}, ensure_ascii=False))
    return 0


def cmd_dual_recitation(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    from dual_edition import check_dual_recitation

    try:
        report = check_dual_recitation(args.recitation, args.appreciation)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "failed", "detail": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


def _run_json(cmd: list[str]) -> dict[str, Any]:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr}")
    return json.loads(proc.stdout)


def _measure_lufs(video_path: Path) -> dict[str, float | None]:
    cmd = [
        "ffmpeg", "-hide_banner", "-i", str(video_path),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{\s*\"input_i\"\s*:\s*.*?\}", proc.stderr, re.S)
    if not m:
        return {"input_i": None, "input_tp": None, "input_lra": None}
    data = json.loads(m.group(0))
    def _f(key: str) -> float | None:
        try:
            return float(data[key])
        except (KeyError, ValueError, TypeError):
            return None
    return {"input_i": _f("input_i"), "input_tp": _f("input_tp"), "input_lra": _f("input_lra")}


def cmd_video(args: argparse.Namespace) -> int:
    path = Path(args.video)
    if not path.is_file():
        print(json.dumps({"status": "error", "message": f"File not found: {path}"}, ensure_ascii=False))
        return 2
    tokens = load_tokens()
    probe = _run_json([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path),
    ])
    v_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
    issues: list[str] = []

    if not v_stream:
        issues.append("missing_video_stream")
    else:
        w, h = int(v_stream.get("width", 0)), int(v_stream.get("height", 0))
        vt = tokens["video"]
        if (w, h) != (vt["width"], vt["height"]):
            issues.append(f"resolution_mismatch:{w}x{h}!={vt['width']}x{vt['height']}")
        fr = str(v_stream.get("r_frame_rate") or "0/1")
        try:
            num, _, den = fr.partition("/")
            fps_val = float(num) / float(den or 1)
        except (ValueError, ZeroDivisionError):
            fps_val = 0.0
        if getattr(args, "fps", None) is not None:
            allowed_fps = [float(args.fps)]
        else:
            allowed_fps = [float(x) for x in (vt.get("supported_fps") or [vt.get("fps", 30)])]
        if not any(abs(fps_val - af) <= 0.01 for af in allowed_fps):
            want_str = "/".join(f"{af:g}" for af in allowed_fps)
            issues.append(f"fps_mismatch:{fr}!={want_str}")
        if vt.get("codec") and v_stream.get("codec_name") != vt["codec"]:
            issues.append(f"codec_mismatch:{v_stream.get('codec_name')}!={vt['codec']}")
        if vt.get("pix_fmt") and v_stream.get("pix_fmt") != vt["pix_fmt"]:
            issues.append(f"pix_fmt_mismatch:{v_stream.get('pix_fmt')}!={vt['pix_fmt']}")

    lufs = {"input_i": None, "input_tp": None, "input_lra": None}
    if not a_stream:
        issues.append("missing_audio_stream")
    else:
        mt_fmt = (tokens.get("audio_cctv1_locked") or {}).get("master_targets") or {}
        want_sr, want_ch = int(mt_fmt.get("sample_rate", 48000)), int(mt_fmt.get("channels", 2))
        if int(a_stream.get("sample_rate") or 0) != want_sr:
            issues.append(f"sample_rate_mismatch:{a_stream.get('sample_rate')}!={want_sr}")
        if int(a_stream.get("channels") or 0) != want_ch:
            issues.append(f"channels_mismatch:{a_stream.get('channels')}!={want_ch}")
        lufs = _measure_lufs(path)
        aud_cfg = tokens.get("audio") or {}
        if "final_mix_target_lufs" in aud_cfg:
            target = float(aud_cfg["final_mix_target_lufs"])
            tol = float(aud_cfg.get("final_mix_lufs_tolerance", 1.5))
            tp_max = float(aud_cfg.get("true_peak_max_dbtp", -1.5))
        else:
            mt = (tokens.get("audio_cctv1_locked") or {}).get("master_targets") or {}
            rng = mt.get("integrated_lufs", [-17.0, -14.0])
            target = (float(rng[0]) + float(rng[1])) / 2.0
            tol = abs(float(rng[1]) - float(rng[0])) / 2.0
            tp_max = float(mt.get("true_peak_max_dbtp", -1.5))
        if lufs["input_i"] is not None and abs(lufs["input_i"] - target) > tol:
            issues.append(f"loudness_out_of_range:{lufs['input_i']} LUFS (target {target}±{tol})")
        if lufs["input_tp"] is not None and lufs["input_tp"] > tp_max:
            issues.append(f"true_peak_high:{lufs['input_tp']} dBTP (max {tp_max} dBTP)")

    report = {
        "status": "passed" if not issues else "failed",
        "file": str(path),
        "duration_s": float(probe.get("format", {}).get("duration", 0.0)),
        "video": {
            "width": v_stream.get("width") if v_stream else None,
            "height": v_stream.get("height") if v_stream else None,
            "r_frame_rate": v_stream.get("r_frame_rate") if v_stream else None,
            "codec": v_stream.get("codec_name") if v_stream else None,
            "pix_fmt": v_stream.get("pix_fmt") if v_stream else None,
        },
        "audio": {
            "sample_rate": a_stream.get("sample_rate") if a_stream else None,
            "channels": a_stream.get("channels") if a_stream else None,
            **lufs,
        },
        "issues": issues,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


_MOTION_W, _MOTION_H = 480, 272


def _probe_fps(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
         "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    num, _, den = out.partition("/")
    return float(num) / float(den or 1)


def _decode_gray(path: Path, max_seconds: float | None = None):
    import numpy as np

    cmd = ["ffmpeg", "-v", "error", "-i", str(path)]
    if max_seconds:
        cmd += ["-t", f"{max_seconds:.3f}"]
    cmd += ["-vf", f"scale={_MOTION_W}:{_MOTION_H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, _MOTION_H, _MOTION_W).astype(np.float32)


def _gauss_smooth(x, sigma: float):
    import numpy as np

    sigma = max(0.5, float(sigma))
    r = int(3 * sigma + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    x2 = x if x.ndim > 1 else x[:, None]
    pad = np.pad(x2, ((r, r), (0, 0)), mode="edge")
    out = np.stack([np.convolve(pad[:, c], k, mode="valid") for c in range(x2.shape[1])], axis=1)
    return out if x.ndim > 1 else out[:, 0]


def _phase_shift(a, b, win):
    import numpy as np

    A = np.fft.rfft2((a - a.mean()) * win)
    B = np.fft.rfft2((b - b.mean()) * win)
    R = A * np.conj(B)
    R /= np.abs(R) + 1e-6
    r = np.fft.irfft2(R, s=a.shape)
    iy, ix = np.unravel_index(int(np.argmax(r)), r.shape)
    h, w = r.shape

    def sub(c: float, m1: float, p1: float) -> float:
        d = m1 - 2 * c + p1
        return 0.0 if abs(d) < 1e-9 else 0.5 * (m1 - p1) / d

    dy = iy + sub(r[iy, ix], r[(iy - 1) % h, ix], r[(iy + 1) % h, ix])
    dx = ix + sub(r[iy, ix], r[iy, (ix - 1) % w], r[iy, (ix + 1) % w])
    if dy > h / 2:
        dy -= h
    if dx > w / 2:
        dx -= w
    return dx, dy


def _judder_spectrum(d, fps: float) -> tuple[float, float, float, float]:
    import numpy as np

    base = _gauss_smooth(d, fps * 0.5)
    dn = d / (base + 0.05)
    cadence_cv = float(dn.std())
    cadence_amp = float((d - base).std())  # 8-bit grey levels; tiny values = invisible codec cadence
    sig = (dn - dn.mean()) * np.hanning(len(dn))
    spec = np.abs(np.fft.rfft(sig))
    freqs = np.fft.rfftfreq(len(dn), 1.0 / fps)
    band = (freqs >= 2.0) & (freqs <= min(14.5, fps / 2.0 - 0.25))
    if band.sum() >= 4:
        bspec, bfreq = spec[band], freqs[band]
        k = int(np.argmax(bspec))
        return cadence_cv, cadence_amp, float(bfreq[k]), float(bspec[k] / (np.median(bspec) + 1e-9))
    return cadence_cv, cadence_amp, 0.0, 0.0


def _bg_wobble_similarity_3x3(tiles_a, tw: int, th: int, scale: float) -> float:
    """Estimate scene-wide non-rigid background boiling after removing rigid translation + isotropic zoom.

    Each 3x3 tile at grid index (ty, tx) moves under global translation (tx_m, ty_m) plus isotropic
    radial camera zoom eps as:
      pred_x = tx_m + (tx - 1) * tw * eps
      pred_y = ty_m + (ty - 1) * th * eps
    Estimating (tx_m, ty_m, eps) via spatial medians across opposing outer tile pairs keeps the
    estimator immune to 1-3 moving foreground tiles AND prevents smooth dolly-in / pull-back / crane
    zooms from false-failing as background_boiling, while true non-rigid diffusion warping still fails.
    """
    import numpy as np

    grid = tiles_a.reshape(3, 3, -1, 2)  # (row, col, T, xy)
    tx_m = np.median(tiles_a[:, :, 0], axis=0)  # (T,)
    ty_m = np.median(tiles_a[:, :, 1], axis=0)  # (T,)
    eps_x = (grid[:, 2, :, 0] - grid[:, 0, :, 0]) / max(1.0, 2.0 * tw)  # (3, T)
    eps_y = (grid[2, :, :, 1] - grid[0, :, :, 1]) / max(1.0, 2.0 * th)  # (3, T)
    eps = np.median(np.concatenate([eps_x, eps_y], axis=0), axis=0)  # (T,)
    pred = np.empty_like(tiles_a)
    for ty in range(3):
        for tx in range(3):
            idx = ty * 3 + tx
            pred[idx, :, 0] = tx_m + (tx - 1) * tw * eps
            pred[idx, :, 1] = ty_m + (ty - 1) * th * eps
    resid = tiles_a - pred
    tile_rms = np.sqrt((resid ** 2).sum(axis=2).mean(axis=1)) * scale
    return float(np.median(tile_rms))


_PERIM_4X4_IDX = (0, 1, 2, 3, 4, 7, 8, 11, 12, 13, 14, 15)


def _estimate_motion_perimeter_4x4(
    tile_shifts_a,
    tw: int,
    th: int,
    scale: float,
    fps: float,
    *,
    tile_stds=None,
    wobble: bool = True,
) -> dict[str, Any]:
    """Estimate rigid camera translation, shake, hitch, zoom, and background boiling from the 4x4 outer perimeter ring.

    Using the 12 textured perimeter tiles (excluding the 4 central interior tiles) keeps global_shake,
    velocity_hitch, and background_boiling immune to energetic medium/close-up character acting occupying
    central and lower-middle tiles, while still catching true camera jitter, temporal decode seams,
    and scene-wide non-rigid diffusion boiling.
    """
    import numpy as np

    T = int(tile_shifts_a.shape[1])
    if tile_stds is not None:
        valid = [i for i in _PERIM_4X4_IDX if float(tile_stds[i]) >= 1.5]
        if len(valid) < 6:
            valid = list(_PERIM_4X4_IDX)
    else:
        valid = list(_PERIM_4X4_IDX)
    valid_set = set(valid)

    def _fit_similarity(arr_16):
        grid = arr_16.reshape(4, 4, T, 2)
        eps_parts = []
        for ty in range(4):
            i_l, i_r = ty * 4, ty * 4 + 3
            if i_l in valid_set and i_r in valid_set:
                eps_parts.append((grid[ty, 3, :, 0] - grid[ty, 0, :, 0]) / max(1.0, 3.0 * tw))
        for tx in range(4):
            i_t, i_b = tx, 12 + tx
            if i_t in valid_set and i_b in valid_set:
                eps_parts.append((grid[3, tx, :, 1] - grid[0, tx, :, 1]) / max(1.0, 3.0 * th))
        if len(eps_parts) < 2:
            eps_parts = [
                *((grid[ty, 3, :, 0] - grid[ty, 0, :, 0]) / max(1.0, 3.0 * tw) for ty in range(4)),
                *((grid[3, tx, :, 1] - grid[0, tx, :, 1]) / max(1.0, 3.0 * th) for tx in range(4)),
            ]
        eps = np.median(np.stack(eps_parts, axis=0), axis=0)
        cx = np.array([((idx % 4) - 1.5) * tw for idx in valid], dtype=np.float32)[:, None]
        cy = np.array([((idx // 4) - 1.5) * th for idx in valid], dtype=np.float32)[:, None]
        u = arr_16[valid, :, 0] - cx * eps[None, :]
        v = arr_16[valid, :, 1] - cy * eps[None, :]
        return np.median(u, axis=0), np.median(v, axis=0), eps

    tx_step, ty_step, _ = _fit_similarity(tile_shifts_a)
    g = np.stack([tx_step, ty_step], axis=1)
    g_px = g * scale
    if len(g_px) >= 5:
        hitch = np.sqrt(((g_px[2:-2] - 0.5 * (g_px[:-4] + g_px[4:])) ** 2).sum(axis=1))
        max_hitch = float(hitch.max())
        hitch_frame = int(np.argmax(hitch)) + 3
    else:
        max_hitch, hitch_frame = 0.0, 0

    traj = np.cumsum(g, axis=0)
    hf = traj - _gauss_smooth(traj, fps * 0.25)
    shake = float(np.sqrt((hf ** 2).sum(axis=1).mean()) * scale)
    hf_shake_p2p = float(np.hypot(np.ptp(hf[:, 0]), np.ptp(hf[:, 1])) * scale)
    drift_p2p = float(np.hypot(np.ptp(traj[:, 0]), np.ptp(traj[:, 1])) * scale)

    wob = None
    bg_wob = None
    cam_zoom_pct = None
    if wobble:
        cum_tiles = np.cumsum(tile_shifts_a, axis=1)
        _, _, eps_cum = _fit_similarity(cum_tiles)
        cam_zoom_pct = float(eps_cum[-1] * 100.0)
        hf_tiles = np.array([tt - _gauss_smooth(tt, fps * 0.25) for tt in cum_tiles])
        resid_all = hf_tiles - hf_tiles.mean(axis=0, keepdims=True)
        wob = float(np.sqrt((resid_all ** 2).sum(axis=2).mean()) * scale)
        tx_hf, ty_hf, eps_hf = _fit_similarity(hf_tiles)
        cx = np.array([((idx % 4) - 1.5) * tw for idx in valid], dtype=np.float32)[:, None]
        cy = np.array([((idx // 4) - 1.5) * th for idx in valid], dtype=np.float32)[:, None]
        rx = hf_tiles[valid, :, 0] - (tx_hf[None, :] + cx * eps_hf[None, :])
        ry = hf_tiles[valid, :, 1] - (ty_hf[None, :] + cy * eps_hf[None, :])
        tile_rms = np.sqrt((rx ** 2 + ry ** 2).mean(axis=1)) * scale
        bg_wob = float(np.median(tile_rms))

    return {
        "max_hitch_px": max_hitch,
        "hitch_frame": hitch_frame,
        "shake_rms_px": shake,
        "hf_shake_p2p_px": hf_shake_p2p,
        "drift_p2p_px": drift_p2p,
        "camera_zoom_delta_pct": cam_zoom_pct,
        "bg_wobble_rms_px": bg_wob,
        "wobble_rms_px": wob,
    }


def measure_motion(
    path: Path,
    *,
    wobble: bool = True,
    max_seconds: float | None = None,
    target_last_frame: Path | None = None,
) -> dict[str, Any]:
    """Objective temporal-quality probe for one shot (no cuts inside).

    cadence_cv / judder_*: periodic frame-difference beating caused by frame-rate conversion or
    frame blending (e.g. 24->30 fps `framerate` blends beat at |30 - 24/stretch| Hz). Confirmed on
    active moving pixels so static-background H.264 I-B-B-B-P quantization refreshes (e.g. Flow
    omni-1.2 24/4=6 Hz P-frames on still walls) do not false-fail smooth native-fps shots.
    shake_rms_px / max_hitch_px: rigid global camera motion estimated via 3x3 tile spatial median
    (immune to large foreground character acting on a locked tripod, while catching true global
    camera jumps and VAEDecodeTiled seams), in 1080p pixels.
    wobble_rms_px: high-frequency non-rigid local warping (diffusion "boiling"), in 1080p pixels.
    """
    import numpy as np

    fps = _probe_fps(path)
    F = _decode_gray(path, max_seconds)
    n = len(F)
    if n < 16:
        raise ValueError(f"too few frames ({n}) for motion analysis: {path}")
    diff = np.abs(np.diff(F, axis=0))
    d = diff.mean(axis=(1, 2))
    cadence_cv, cadence_amp, judder_hz, judder_prom = _judder_spectrum(d, fps)
    pstd = F.std(axis=0)
    mov_mask = pstd >= max(3.0, float(np.percentile(pstd, 90)))
    if int(mov_mask.sum()) >= 200:
        _, _, active_judder_hz, active_judder_prom = _judder_spectrum(diff[:, mov_mask].mean(axis=1), fps)
    else:
        active_judder_hz, active_judder_prom = judder_hz, judder_prom
    # True duplicate/frozen frames have near-zero diff; an absolute 0.08 floor avoids flagging
    # natural gentle pauses (~0.12-0.20) after an energetic first half of a shot.
    dup_thresh = min(0.08, 0.2 * (float(np.median(d)) + 1e-3))
    dup_ratio = float((d < dup_thresh).mean())

    scale = 1920.0 / _MOTION_W
    th, tw = _MOTION_H // 4, _MOTION_W // 4
    twin = np.outer(np.hanning(th), np.hanning(tw)).astype(np.float32)
    tile_shifts = []
    tile_stds = []
    ref_frame = F[0]
    for ty in range(4):
        for tx in range(4):
            sl = (slice(ty * th, (ty + 1) * th), slice(tx * tw, (tx + 1) * tw))
            s = np.array([_phase_shift(F[i][sl], F[i - 1][sl], twin) for i in range(1, n)])
            tile_shifts.append(s)
            tile_stds.append(float(ref_frame[sl].std()))
    tile_shifts_a = np.array(tile_shifts)  # (16, n-1, 2)
    cam_stats = _estimate_motion_perimeter_4x4(
        tile_shifts_a, tw, th, scale, fps, tile_stds=tile_stds, wobble=wobble,
    )
    max_hitch = cam_stats["max_hitch_px"]
    hitch_frame = cam_stats["hitch_frame"]
    shake = cam_stats["shake_rms_px"]
    hf_shake_p2p = cam_stats["hf_shake_p2p_px"]
    drift_p2p = cam_stats["drift_p2p_px"]
    cam_zoom_pct = cam_stats["camera_zoom_delta_pct"]
    bg_wob = cam_stats["bg_wobble_rms_px"]
    wob = cam_stats["wobble_rms_px"]

    # Local animated-on-twos detector: consecutive alternating high/near-static MAD transitions
    # catches localized 12fps bursts in character motion even when the rest of the clip is quiet.
    alt: list[tuple[bool, bool]] = []
    for i in range(1, len(d)):
        hi, lo = float(max(d[i], d[i - 1])), float(min(d[i], d[i - 1]))
        alt.append(((hi >= 0.65) and (lo / (hi + 1e-6) < 0.35), bool(d[i] > d[i - 1])))
    max_twos_run, cur_run, twos_frame = 0, 0, 0
    for i, (is_drop, up) in enumerate(alt):
        if is_drop and (cur_run == 0 or up != alt[i - 1][1]):
            cur_run += 1
            if cur_run > max_twos_run:
                max_twos_run = cur_run
                twos_frame = i + 2
        else:
            cur_run = 1 if is_drop else 0

    stride_1s = max(1, int(round(fps)))
    if n > stride_1s:
        motion_1s_mad = float(np.abs(F[stride_1s:] - F[:-stride_1s]).mean())
    else:
        motion_1s_mad = float(np.abs(F[-1] - F[0]).mean())
    duration_s = float(n / max(fps, 1e-3))
    split_idx = max(2, min(n - 2, int(round(n * 0.65))))
    body_F, tail_F = F[:split_idx], F[split_idx:]
    cmp_stride = max(1, min(stride_1s, len(body_F) - 1, len(tail_F) - 1))
    body_motion_mad = float(np.abs(body_F[cmp_stride:] - body_F[:-cmp_stride]).mean())
    tail_motion_mad = float(np.abs(tail_F[cmp_stride:] - tail_F[:-cmp_stride]).mean())
    tail_to_body_ratio = float(tail_motion_mad / max(body_motion_mad, 1e-6))
    endpoint_reach_mad = None
    if target_last_frame is not None and Path(target_last_frame).is_file():
        from PIL import Image
        with Image.open(target_last_frame) as im:
            tgt = np.asarray(im.convert("L").resize((_MOTION_W, _MOTION_H), Image.Resampling.BILINEAR), dtype=np.float32)
        endpoint_reach_mad = float(np.abs(F[-1] - tgt).mean())
    return {
        "file": str(path),
        "fps": round(fps, 3),
        "frames": int(n),
        "duration_s": round(duration_s, 3),
        "cadence_cv": round(cadence_cv, 3),
        "cadence_amp": round(cadence_amp, 3),
        "judder_hz": round(judder_hz, 2),
        "judder_prominence": round(judder_prom, 2),
        "active_judder_hz": round(active_judder_hz, 2),
        "active_judder_prominence": round(active_judder_prom, 2),
        "dup_frame_ratio": round(dup_ratio, 3),
        "max_twos_run": int(max_twos_run),
        "twos_frame": int(twos_frame),
        "max_hitch_px": round(max_hitch, 3),
        "hitch_frame": int(hitch_frame),
        "shake_rms_px": round(shake, 3),
        "hf_shake_p2p_px": round(hf_shake_p2p, 2),
        "drift_p2p_px": round(drift_p2p, 1),
        "camera_zoom_delta_pct": None if cam_zoom_pct is None else round(cam_zoom_pct, 2),
        "motion_1s_mad": round(motion_1s_mad, 2),
        "body_motion_mad": round(body_motion_mad, 2),
        "tail_motion_mad": round(tail_motion_mad, 2),
        "tail_to_body_ratio": round(tail_to_body_ratio, 3),
        "endpoint_reach_mad": None if endpoint_reach_mad is None else round(endpoint_reach_mad, 2),
        "bg_wobble_rms_px": None if bg_wob is None else round(bg_wob, 3),
        "wobble_rms_px": None if wob is None else round(wob, 3),
    }


def _motion_limits(tokens: dict[str, Any]) -> dict[str, float]:
    lim = {
        "max_judder_prominence": 10.0,
        "min_judder_amp": 0.15,
        "max_dup_frame_ratio": 0.05,
        "max_twos_run": 5,
        "max_hitch_px": 0.75,
        "max_shake_rms_px": 0.6,
        "warn_shake_rms_px": 0.35,
        "max_bg_wobble_rms_px": 1.2,
        "warn_bg_wobble_rms_px": 0.7,
        "warn_wobble_rms_px": 1.2,
        "warn_min_motion_1s_mad": 3.5,
        "warn_endpoint_reach_mad": 18.0,
        "warn_dead_tail_mad": 1.8,
        "warn_dead_tail_ratio": 0.25,
        "dead_tail_min_body_mad": 4.0,
        "dead_tail_min_duration_s": 4.5,
    }
    lim.update(((tokens.get("video") or {}).get("motion_gate") or {}).get("limits") or {})
    return lim


def evaluate_motion(
    m: dict[str, Any],
    lim: dict[str, float],
    expect_fps: float | None,
    *,
    allow_camera_shake: bool = False,
) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    warnings: list[str] = []
    if expect_fps and abs(m["fps"] - expect_fps) > 0.01:
        issues.append(f"fps_mismatch:{m['fps']}!={expect_fps} (generate natively at the master fps; no conversion)")
    active_prom = m.get("active_judder_prominence", m["judder_prominence"])
    if (
        m["judder_prominence"] > lim["max_judder_prominence"]
        and active_prom > lim["max_judder_prominence"]
        and m["cadence_amp"] > lim["min_judder_amp"]
    ):
        issues.append(
            f"periodic_judder:{m['judder_hz']}Hz (prominence {m['judder_prominence']} / active {active_prom} > "
            f"{lim['max_judder_prominence']}, amplitude {m['cadence_amp']} > {lim['min_judder_amp']} grey levels) "
            "- frame-rate conversion/blending or half-rate source"
        )
    if m["dup_frame_ratio"] > lim["max_dup_frame_ratio"]:
        issues.append(f"duplicate_frames:{m['dup_frame_ratio']} > {lim['max_dup_frame_ratio']} (pulldown/freeze stutter)")
    if m.get("max_twos_run", 0) > lim["max_twos_run"]:
        fps_hint = f"{expect_fps:g}fps" if expect_fps else "native master fps"
        issues.append(
            f"half_rate_twos:run={m['max_twos_run']} around f{m.get('twos_frame', 0)} > {int(lim['max_twos_run'])} "
            f"(localized animated-on-twos stutter; regenerate at {fps_hint} with new seed)"
        )
    if m.get("max_hitch_px", 0.0) > lim["max_hitch_px"]:
        issues.append(
            f"velocity_hitch:{m['max_hitch_px']}px at f{m.get('hitch_frame', 0)} > {lim['max_hitch_px']}px "
            "(sudden brake/jump or VAEDecodeTiled temporal seam; use temporal_size>=length or regenerate)"
        )
    max_shake = float(lim.get("max_shake_rms_px", 0.6))
    warn_shake = float(lim.get("warn_shake_rms_px", 0.35))
    if m["shake_rms_px"] > max_shake:
        msg = (
            f"global_shake:{m['shake_rms_px']}px > {max_shake}px "
            "(severe camera jitter; regenerate with --sampler euler / full BF16 or opt in allow_camera_shake for tracking shots)"
        )
        (warnings if allow_camera_shake else issues).append(msg)
    elif m["shake_rms_px"] > warn_shake:
        warnings.append(
            f"global_shake:{m['shake_rms_px']}px > {warn_shake}px "
            "(visible handheld micro-shake; prefer --sampler euler, calmer prompt, or verified stabilize=tripod)"
        )
    bg_wob = m.get("bg_wobble_rms_px")
    max_bg_wob = float(lim.get("max_bg_wobble_rms_px", 1.2))
    warn_bg_wob = float(lim.get("warn_bg_wobble_rms_px", 0.7))
    bg_failed = False
    if bg_wob is not None:
        if bg_wob > max_bg_wob:
            msg = (
                f"background_boiling:{bg_wob}px > {max_bg_wob}px "
                "(scene-wide non-rigid wobble/boiling; regenerate with --sampler euler, calmer prompt, or full BF16 960x544)"
            )
            (warnings if allow_camera_shake else issues).append(msg)
            bg_failed = not allow_camera_shake
        elif bg_wob > warn_bg_wob:
            warnings.append(
                f"background_boiling:{bg_wob}px > {warn_bg_wob}px "
                "(noticeable background wobble; inspect and re-roll with --sampler euler if visible)"
            )
    if (not bg_failed) and m.get("wobble_rms_px") is not None and m["wobble_rms_px"] > lim["warn_wobble_rms_px"]:
        warnings.append(f"local_wobble:{m['wobble_rms_px']}px > {lim['warn_wobble_rms_px']}px (foreground motion or local boiling; inspect by eye)")
    min_1s = float(lim.get("warn_min_motion_1s_mad", 3.5))
    if m.get("motion_1s_mad") is not None and m["motion_1s_mad"] < min_1s:
        warnings.append(
            f"under_animated:motion_1s_mad={m['motion_1s_mad']} < {min_1s} "
            "(very low motion — check whether this shot collapsed into a near-static breathing wallpaper; ignore on deliberate quiet holds/finales)"
        )
    max_ep_mad = float(lim.get("warn_endpoint_reach_mad", 18.0))
    if m.get("endpoint_reach_mad") is not None and m["endpoint_reach_mad"] > max_ep_mad:
        warnings.append(
            f"endpoint_mismatch:final_frame_vs_last_png={m['endpoint_reach_mad']} > {max_ep_mad} "
            "(clip ending diverges from approved last.png; inspect reach or re-roll with --end-image)"
        )
    body_mad = m.get("body_motion_mad")
    tail_mad = m.get("tail_motion_mad")
    dur_s = m.get("duration_s")
    if dur_s is None and m.get("frames") and m.get("fps"):
        dur_s = float(m["frames"]) / max(float(m["fps"]), 1e-3)
    if body_mad is not None and tail_mad is not None:
        tail_ratio = m.get("tail_to_body_ratio")
        if tail_ratio is None:
            tail_ratio = float(tail_mad) / max(float(body_mad), 1e-6)
        min_dur = float(lim.get("dead_tail_min_duration_s", 4.5))
        min_body = float(lim.get("dead_tail_min_body_mad", 4.0))
        max_tail = float(lim.get("warn_dead_tail_mad", 1.8))
        max_ratio = float(lim.get("warn_dead_tail_ratio", 0.25))
        if (dur_s is None or float(dur_s) >= min_dur) and float(body_mad) >= min_body and float(tail_mad) < max_tail and float(tail_ratio) < max_ratio:
            warnings.append(
                f"dead_tail_freeze:tail_motion_mad={tail_mad} (< {max_tail}) vs body_motion_mad={body_mad} "
                f"(ratio={round(float(tail_ratio), 3)} < {max_ratio}) - action stalls in the final third; "
                "shorten or split this character beat into 4-6 s coverage cuts"
            )
    return issues, warnings


def cmd_motion(args: argparse.Namespace) -> int:
    tokens = load_tokens()
    lim = _motion_limits(tokens)
    expect_fps = None if args.any_fps else float(args.fps or (tokens.get("video") or {}).get("fps", 30))
    files: list[Path] = []
    for p in args.inputs:
        pp = Path(p)
        if pp.is_dir():
            files += sorted(pp.glob("*.mp4"))
        elif pp.is_file():
            files.append(pp)
    if not files:
        print(json.dumps({"status": "error", "message": "no video inputs found"}, ensure_ascii=False))
        return 2
    allow_set = {Path(x).name.casefold() for x in (getattr(args, "allow_shake_files", None) or [])}
    results = []
    failed = 0
    end_frame = getattr(args, "end_frame", None)
    if end_frame is not None and len(files) > 1:
        print(json.dumps({"status": "error", "message": "--end-frame applies to a single clip input"}, ensure_ascii=False))
        return 2
    move, record = args.camera_move, args.camera_review
    if (move or record) and (len(files) != 1 or not move or args.max_seconds is not None):
        print(json.dumps({"status": "error", "message": "Camera review requires one full clip and --camera-move"}))
        return 2
    for f in files:
        m = measure_motion(f, wobble=not args.no_wobble, max_seconds=args.max_seconds, target_last_frame=end_frame)
        allow_shake = bool(getattr(args, "allow_camera_shake", False)) or (f.name.casefold() in allow_set)
        issues, warnings = evaluate_motion(m, lim, expect_fps, allow_camera_shake=allow_shake)
        view = pending_view(f)
        camera_status = "pending"
        if move:
            try:
                if record:
                    view = json.loads(record.read_text(encoding="utf-8-sig"))
                require_view(move, view, f.name, clip=f)
                if view["interior_frame"] >= m["frames"] - 1:
                    raise ValueError("interior_frame must be inside the clip, excluding its endpoints")
                camera_status = "record_verified"
            except (ValueError, OSError) as exc:
                issues.append(f"camera_review: {exc}")
                camera_status = "rejected" if record else "pending"
        failed += bool(issues)
        results.append({
            **m,
            "camera_execution": camera_status,
            "camera_review": view,
            "allow_camera_shake": allow_shake,
            "status": "failed" if issues else "passed",
            "issues": issues,
            "warnings": warnings,
        })
    report = {"status": "passed" if not failed else "failed", "limits": lim, "failed_count": failed,
              "scope": "stability_and_camera_record" if move else "technical_stability_only", "clips": results}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failed else 1


def cmd_contact_sheet(args: argparse.Namespace) -> int:
    inputs = [Path(p) for p in args.inputs]
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_path.parent / "_contact_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    pct_points = [0.08, 0.32, 0.62, 0.88]
    row_imgs: list[Path] = []
    for idx, vid in enumerate(inputs):
        probe = _run_json(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(vid)])
        dur = max(0.5, float(probe.get("format", {}).get("duration", 1.0)))
        frame_files: list[Path] = []
        for j, pct in enumerate(pct_points):
            ts = max(0.1, min(dur - 0.15, dur * pct))
            frame_out = tmp_dir / f"v{idx}_f{j}.png"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{ts:.2f}", "-i", str(vid), "-frames:v", "1",
                "-vf", "scale=640:360", str(frame_out),
            ], check=True)
            frame_files.append(frame_out)
        row_out = tmp_dir / f"row_{idx}.png"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        for f in frame_files:
            cmd += ["-i", str(f)]
        cmd += ["-filter_complex", f"hstack=inputs={len(frame_files)}", str(row_out)]
        subprocess.run(cmd, check=True)
        row_imgs.append(row_out)

    if len(row_imgs) == 1:
        shutil.copy2(row_imgs[0], out_path)
    else:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        for r in row_imgs:
            cmd += ["-i", str(r)]
        cmd += ["-filter_complex", f"vstack=inputs={len(row_imgs)}", str(out_path)]
        subprocess.run(cmd, check=True)

    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(json.dumps({"status": "passed", "output": str(out_path), "rows": len(row_imgs)}, ensure_ascii=False))
    return 0


IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SHEET_LABEL_FONT = SHARED_ROOT / "assets" / "fonts" / "LXGWWenKai-Regular.ttf"


def _expand_images(items: list[str]) -> list[Path]:
    """Accept files, directories, or glob patterns (PowerShell does not expand globs for argv)."""
    found: list[Path] = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            found.extend(sorted(q for q in p.iterdir() if q.is_file() and not is_os_metadata(q) and q.suffix.lower() in IMG_EXTS))
        elif p.is_file():
            found.append(p)
        else:
            parent = p.parent if str(p.parent) not in ("", ".") else Path(".")
            found.extend(sorted(q for q in parent.glob(p.name) if q.is_file() and not is_os_metadata(q) and q.suffix.lower() in IMG_EXTS))
    seen: set[Path] = set()
    unique: list[Path] = []
    for p in found:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def cmd_keyframe_sheet(args: argparse.Namespace) -> int:
    """Build character_face_qa.png (with --reference char sheet) or all_keyframes_qa.png for visual QA before I2V."""
    from PIL import Image, ImageDraw, ImageFont

    ref = Path(args.reference) if args.reference else None
    if ref is not None and not ref.is_file():
        print(json.dumps({"status": "error", "message": f"Reference not found: {ref}"}, ensure_ascii=False))
        return 2
    imgs = _expand_images(args.inputs)
    if ref is not None:
        imgs = [p for p in imgs if p.resolve() != ref.resolve()]
    if not imgs:
        print(json.dumps({"status": "error", "message": "No input images found"}, ensure_ascii=False))
        return 2

    thumb_issues: list[str] = []
    for p in imgs:
        try:
            validate_production_frame(p)
        except (ValueError, OSError) as exc:
            thumb_issues.append(str(exc))
    if thumb_issues:
        print(json.dumps({
            "status": "failed",
            "issues": thumb_issues,
        }, ensure_ascii=False, indent=2))
        return 1

    tw = int(args.tile_width)
    th = round(tw * 9 / 16)
    label_h, gap = 34, 8
    bg, cell_bg = (10, 13, 15), (18, 23, 25)
    try:
        font = ImageFont.truetype(str(SHEET_LABEL_FONT), 20)
    except OSError:
        font = ImageFont.load_default()

    entries = ([(ref, True)] if ref is not None else []) + [(p, False) for p in imgs]
    cells = []
    for path, is_ref in entries:
        im = Image.open(path).convert("RGB")
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        cell = Image.new("RGB", (tw, th + label_h), cell_bg)
        cell.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
        draw = ImageDraw.Draw(cell)
        draw.text((10, th + 6), ("REF  " if is_ref else "") + path.name, fill=(242, 181, 120) if is_ref else (236, 232, 222), font=font)
        if is_ref:
            draw.rectangle([0, 0, tw - 1, th + label_h - 1], outline=(188, 62, 58), width=4)
        cells.append(cell)

    cols = max(1, min(int(args.cols), len(cells)))
    rows = -(-len(cells) // cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * (th + label_h) + (rows + 1) * gap), bg)
    for i, cell in enumerate(cells):
        r, c = divmod(i, cols)
        sheet.paste(cell, (gap + c * (tw + gap), gap + r * (th + label_h + gap)))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(json.dumps({
        "status": "built",
        "output": str(out),
        "reference": str(ref) if ref else None,
        "tiles": len(cells),
        "next": "Visually inspect the sheet; regenerate any keyframe with face or style drift before I2V.",
    }, ensure_ascii=False))
    return 0


BANNED_PROPRIETARY_FONTS = [
    "simkai",
    "simfang",
    "simsun",
    "simhei",
    "msyh",
    "yahei",
    "mingliu",
    "kaiti",
    "fangsong",
    "stsong",
    "stkaiti",
    "stfangso",
    "pingfang",
    "huawen",
    "fzkai",
    "fzss",
    "fzlt",
]


def cmd_fonts(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(SHARED_ROOT / "scripts"))
    from screen_typography import exported_type_issues

    proj = Path(args.project)
    if not proj.exists():
        print(json.dumps({"status": "error", "message": f"Project not found: {proj}"}, ensure_ascii=False))
        return 2
    issues = exported_type_issues(proj)
    # Check asset filenames
    fonts_dir = proj / "assets" / "fonts"
    if fonts_dir.is_dir():
        for f in fonts_dir.iterdir():
            low = f.name.lower()
            for banned in BANNED_PROPRIETARY_FONTS:
                if banned in low:
                    issues.append({"type": "banned_font_file", "path": str(f), "match": banned})
    # Check CSS font-family / @font-face src declarations in HTML (banned fonts + missing local font files)
    for html in list(proj.glob("*.html")) + list((proj / "compositions").glob("*.html")):
        raw_txt = html.read_text(encoding="utf-8", errors="replace")
        txt = raw_txt.lower()
        css_lines = [ln for ln in txt.splitlines() if ("font-family" in ln or "url(" in ln or "@font-face" in ln)]
        css_blob = "\n".join(css_lines)
        for banned in BANNED_PROPRIETARY_FONTS:
            if re.search(rf"['\"/,\s:]{re.escape(banned)}", css_blob):
                issues.append({"type": "banned_font_reference", "path": str(html), "match": banned})
        for m in re.finditer(r"url\(['\"]?(assets/fonts/[^'\"\)]+)['\"]?\)", raw_txt):
            rel_font = m.group(1)
            if not (proj / rel_font).is_file():
                issues.append({"type": "missing_font_file", "path": str(html), "match": rel_font})
    report = {
        "status": "passed" if not issues else "failed",
        "project": str(proj),
        "issues": issues,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


def cmd_captions(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(SHARED_ROOT / "scripts"))
    from screen_typography import exported_caption_issues

    proj = Path(args.project)
    if not proj.exists():
        print(json.dumps({"status": "error", "message": f"Project not found: {proj}"}, ensure_ascii=False))
        return 2
    issues = exported_caption_issues(proj)
    report = {
        "status": "passed" if not issues else "failed",
        "project": str(proj),
        "issue_count": len(issues),
        "issues": issues,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


GLOSSARY_PATH = SKILL_ROOT / "config" / "polyphone-glossary.json"


def cmd_polyphone(args: argparse.Namespace) -> int:
    src = Path(args.script)
    if not src.is_file():
        print(json.dumps({"status": "error", "message": f"File not found: {src}"}, ensure_ascii=False))
        return 2
    glossary = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    text = src.read_text(encoding="utf-8")
    updated = text
    applied: list[dict[str, str]] = []
    for rule in glossary.get("rules", []):
        pat = rule["pattern"]
        rep = rule["replacement"]
        # Annotate every remaining bare occurrence; annotated forms (e.g. 同<行|XING2>) no longer contain the bare pattern,
        # so partially annotated scripts are completed instead of skipped.
        new_text, count = re.subn(rf"(?<!<){re.escape(pat)}(?!\|)", rep, updated)
        if count > 0:
            updated = new_text
            applied.append({"pattern": pat, "replacement": rep, "count": str(count), "note": rule.get("note", "")})
    # Also scan for unannotated high-risk ambiguous polyphone chars outside <...|...>
    stripped = re.sub(r"<[^>]+>", "", updated)
    watch_chars = ["行", "泊", "塞", "单", "重", "还", "朝", "乐", "骑", "数", "属", "都", "燕", "长", "着"]
    unannotated = []
    for ch in watch_chars:
        for m in re.finditer(re.escape(ch), stripped):
            ctx = stripped[max(0, m.start() - 3):min(len(stripped), m.end() + 3)]
            unannotated.append({"char": ch, "context": ctx})

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(updated, encoding="utf-8")
    elif args.in_place:
        src.write_text(updated, encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "source": str(src),
        "output": str(args.output or (src if args.in_place else "")),
        "applied_rules": applied,
        "remaining_watch_chars": unannotated,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_preprocess_frames(args: argparse.Namespace) -> int:
    required_keys: list[str] | None = None
    finale_keys: list[str] = []
    if args.manifest is not None:
        if not args.manifest.is_file():
            print(json.dumps({"status": "error", "message": f"Manifest not found: {args.manifest}"}, ensure_ascii=False))
            return 2
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        required_keys = [sh["keyframe"] for sh in manifest.get("shots", []) if sh.get("keyframe")]
        finale_keys = [sh["keyframe"] for sh in manifest.get("shots", []) if sh.get("span") == "finale" and sh.get("keyframe")]
    try:
        report = verify_preprocess_frames(
            args.inputs,
            args.preprocess_handoff,
            required_keys=required_keys,
            finale_keys=finale_keys,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "failed", "issues": [str(exc)]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


def cmd_publish_kit(args: argparse.Namespace) -> int:
    from PIL import Image

    pk_dir = Path(args.publish_kit_dir)
    if not pk_dir.is_dir():
        print(json.dumps({"status": "error", "message": f"Publish kit directory not found: {pk_dir}"}, ensure_ascii=False))
        return 2

    tokens = load_tokens()
    pk_cfg = tokens.get("publish_kit", {})
    banned_brands = pk_cfg.get("banned_public_studio_names", ["追光", "Light Chaser", "Pixar", "Ghibli"])
    issues: list[str] = []
    try:
        slug = None if args.preprocess_handoff else pk_dir.resolve().parent.name
        check_cover_copy(pk_dir, confirmed_cover_hashes(args.preprocess_handoff, slug))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        issues.append(str(exc))

    # 1. Verify mandatory cover dimensions (two 1920x1080 16:9 covers + one 1440x1080 4:3 Xiaohongshu cover + one 1080x1440 3:4 vertical cover)
    covers: list[dict[str, Any]] = []
    n_16x9 = 0
    n_4x3 = 0
    n_3x4 = 0
    for p in sorted(pk_dir.iterdir()):
        if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        with Image.open(p) as im:
            w, h = im.size
        covers.append({"file": p.name, "width": w, "height": h, "bytes": p.stat().st_size})
        if (w, h) == (1920, 1080):
            n_16x9 += 1
        elif (w, h) == (1440, 1080):
            n_4x3 += 1
        elif (w, h) == (1080, 1440):
            n_3x4 += 1

    if n_16x9 < 2:
        issues.append(f"Expected >=2 16:9 covers (1920x1080) for A/B testing; found {n_16x9}")
    if n_4x3 < 1:
        issues.append(f"Expected >=1 4:3 landscape cover (1440x1080) for Xiaohongshu; found {n_4x3}")
    if n_3x4 < 1:
        issues.append(f"Expected >=1 3:4 vertical cover (1080x1440) for Douyin/mobile; found {n_3x4}")

    # 2. Verify publish_copy.md presence, platform coverage, chapters, and brand/resolution honesty
    warnings: list[str] = []
    copy_p = pk_dir / pk_cfg.get("copy_file", "publish_copy.md")
    if not copy_p.is_file():
        issues.append(f"Missing required multi-platform copy file: {copy_p.name}")
        copy_text = ""
    else:
        copy_text = copy_p.read_text(encoding="utf-8-sig")
        low = copy_text.lower()
        if not ("抖音" in copy_text or "头条" in copy_text or "西瓜" in copy_text):
            issues.append("publish_copy.md missing Douyin / Xigua / Toutiao section")
        if not ("b站" in low or "bilibili" in low or "哔哩哔哩" in copy_text):
            warnings.append("publish_copy.md missing Bilibili (B站) section (standard multi-platform copy; include both editions)")
        if "小红书" not in copy_text:
            warnings.append("publish_copy.md missing Xiaohongshu (小红书) section (required for standard multi-platform copy)")
        if "置顶评论" not in copy_text:
            warnings.append("publish_copy.md missing copy-ready pinned comment (置顶评论)")
        chapters = re.findall(r"(?m)^\s*0?0:00\b", copy_text)
        if not chapters:
            issues.append("publish_copy.md missing 00:00 / 0:00 chapter start timestamp")
        for b in banned_brands:
            if b.lower() in low:
                issues.append(f"publish_copy.md contains forbidden public studio/brand reference '{b}'")
        if args.master_height < 2160 and re.search(r"\b4k\b", low):
            issues.append(f"publish_copy.md claims '4K' but master_height is {args.master_height}p")

    report = {
        "status": "passed" if not issues else "failed",
        "publish_kit_dir": str(pk_dir),
        "covers": covers,
        "count_16x9": n_16x9,
        "count_4x3": n_4x3,
        "count_3x4": n_3x4,
        "copy_file_present": copy_p.is_file(),
        "issues": issues,
        "warnings": warnings,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


# ---------------------------------------------------------------- continuity (props / vehicles / costume / sets)

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _cont():
    import continuity  # noqa: WPS433 (local module next to this script)

    return continuity


def _continuity_limits(tokens: dict[str, Any]) -> dict[str, float]:
    lim = {"warn_cut_delta_e": 12.0, "warn_cut_top_delta_e": 14.0, "warn_cut_hist_dist": 0.45,
           "warn_in_clip_delta_e": 8.0, "warn_in_clip_top_delta_e": 10.0, "warn_in_clip_hist_dist": 0.35}
    lim.update(((tokens.get("continuity") or {}).get("clip_gate") or {}).get("limits", {}))
    return lim


def _group_sheet(groups: list[tuple[str, list[tuple[Any, str, bool]]]], out: Path, tw: int, cols: int,
                 tile_aspect: float = 16 / 9) -> None:
    """groups: [(header, [(path_or_PIL_image, label, is_ref), ...]), ...] -> one labelled sheet."""
    from PIL import Image, ImageDraw, ImageFont

    th = round(tw / tile_aspect)
    label_h, gap, head_h = 34, 8, 44
    try:
        font = ImageFont.truetype(str(SHEET_LABEL_FONT), 19)
        head_font = ImageFont.truetype(str(SHEET_LABEL_FONT), 24)
    except OSError:
        font = head_font = ImageFont.load_default()
    cols = max(1, cols)
    width = cols * tw + (cols + 1) * gap
    blocks = []
    for header, cells in groups:
        rows = max(1, -(-len(cells) // cols))
        block = Image.new("RGB", (width, head_h + rows * (th + label_h + gap) + gap), (10, 13, 15))
        d = ImageDraw.Draw(block)
        d.rectangle([0, 0, width, head_h - 4], fill=(32, 40, 42))
        d.text((12, 8), header, fill=(240, 226, 196), font=head_font)
        for i, (src, label, is_ref) in enumerate(cells):
            r, c = divmod(i, cols)
            cell = Image.new("RGB", (tw, th + label_h), (18, 23, 25))
            cd = ImageDraw.Draw(cell)
            im = None
            if hasattr(src, "size"):
                im = src.copy()
            elif src is not None and Path(src).is_file():
                im = Image.open(src).convert("RGB")
            if im is not None:
                im.thumbnail((tw, th), Image.Resampling.LANCZOS)
                cell.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
            else:
                cd.text((tw // 2 - 60, th // 2 - 12), "MISSING", fill=(220, 90, 80), font=head_font)
            cd.text((10, th + 6), label, fill=(242, 181, 120) if is_ref else (236, 232, 222), font=font)
            if is_ref:
                cd.rectangle([0, 0, tw - 1, th + label_h - 1], outline=(188, 62, 58), width=4)
            block.paste(cell, (gap + c * (tw + gap), head_h + gap + r * (th + label_h + gap)))
        blocks.append(block)
    sheet = Image.new("RGB", (width, sum(b.height for b in blocks)), (10, 13, 15))
    y = 0
    for b in blocks:
        sheet.paste(b, (0, y))
        y += b.height
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def cmd_footwear(args: argparse.Namespace) -> int:
    check = _cont().footwear_issues
    issues = []
    for filename in args.inputs:
        path = Path(filename)
        try:
            issues.extend(check(str(path), path.read_text(encoding="utf-8-sig")))
        except (OSError, UnicodeError) as exc:
            issues.append(f"{path}: {exc}")
    print(json.dumps({"status": "failed" if issues else "passed", "issues": issues}, ensure_ascii=False, indent=2))
    return 1 if issues else 0


def cmd_style_prompt(args: argparse.Namespace) -> int:
    cont = _cont()
    issues = []
    for filename in args.inputs:
        path = Path(filename)
        try:
            text = path.read_text(encoding="utf-8-sig")
            issues.extend(cont.character_style_issues(str(path), text, character=args.character))
            issues.extend(cont.eerie_imagery_issues(str(path), text))
            issues.extend(cont.eye_style_issues(str(path), text))
            issues.extend(cont.blank_paper_issues(str(path), text))
        except (OSError, UnicodeError) as exc:
            issues.append(f"{path}: {exc}")
    print(json.dumps({"status": "failed" if issues else "passed", "issues": issues}, ensure_ascii=False, indent=2))
    return 1 if issues else 0


def cmd_continuity_lint(args: argparse.Namespace) -> int:
    c = _cont()
    spec_path = Path(args.spec)
    spec, bible, bible_path = c.load_checked_spec(spec_path, args.bible)
    report = c.lint(spec, bible, bible_path=bible_path, spec_path=spec_path, check_files=args.check_files)
    report["spec"] = str(args.spec)
    report["bible"] = str(bible_path) if bible_path else None
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


def cmd_continuity_sheet(args: argparse.Namespace) -> int:
    """Keyframe continuity board: one block per scene (master first), per recurring object (object sheet first)
    and per character (character sheet first), so drift between shots is visible side by side before I2V."""
    c = _cont()
    spec, bible, bible_path = c.load_checked_spec(args.spec, args.bible)
    if bible is None:
        print(json.dumps({"status": "error", "message": "spec has no continuity_bible"}, ensure_ascii=False))
        return 2
    kdir = Path(args.keyframes_dir or spec["out_dir"])
    shots = [s for s in spec["shots"] if c.uses_continuity(s, bible) and s.get("scene") in (bible.get("scenes") or {})]
    for s in shots:
        s.setdefault("use_char", bool(spec.get("char_sheet")))
    kf = {s["key"]: kdir / f"{s['key']}.jpg" for s in shots}

    def label(s: dict) -> str:
        bits = [s["key"]]
        if s.get("scene_state", "default") != "default":
            bits.append(f"[{s['scene_state']}]")
        cs = s.get("char_state", "default")
        if s.get("use_char") and cs != "default":
            bits.append(f"<{cs if isinstance(cs, str) else ','.join(cs.values())}>")
        if s.get("continuity_break"):
            bits.append("BREAK")
        return " ".join(bits)

    groups: list[tuple[str, list[tuple[Any, str, bool]]]] = []
    missing = [k for k, p in kf.items() if not p.is_file()]
    fallback_sheet = Path(spec["char_sheet"]) if spec.get("char_sheet") else None
    for sid, sc in (bible.get("scenes") or {}).items():
        ss = [s for s in shots if s["scene"] == sid]
        if not ss:
            continue
        m = sc.get("master")
        ordered = [s for s in ss if s["key"] == m] + [s for s in ss if s["key"] != m]
        env = ", ".join(str(sc.get(f, "")) for f in c.SCENE_ENV_FIELDS if sc.get(f))
        cells = [(kf[s["key"]], ("MASTER " if s["key"] == m else "") + label(s), s["key"] == m) for s in ordered]
        groups.append((f"SCENE {sid} · {env}"[:140], cells))
    items = bible.get("items") or {}
    for iid, it in items.items():
        ss = [s for s in shots if iid in c.effective_items(s, bible)]
        if len(ss) < 2:
            continue
        sheet = c.bible_file(bible, bible_path, it.get("sheet") or (bible.get("item_sheet") if it.get("kind") in c.SHEET_KINDS else None))
        ref_cells = [(sheet, "REF object sheet", True)] if sheet else []
        if sheet is None and it.get("owner"):  # costume pieces are locked by the owner's character sheet
            owner = it["owner"]
            for state in dict.fromkeys(c.char_state_id(s, owner) for s in ss):
                ref = c.character_sheet_for(owner, bible, bible_path, fallback_sheet, state)
                if ref and all(ref != cell[0] for cell in ref_cells):
                    ref_cells.append((ref, f"REF {owner} {state}", True))
        cells = ref_cells + [(kf[s["key"]], label(s), False) for s in ss]
        groups.append((f"{it.get('kind', 'item').upper()} {iid} · {it.get('lock', '')}"[:140], cells))
    for cid, ch in (bible.get("characters") or {}).items():
        ss = [s for s in shots if cid in c.shot_characters(s, bible)]
        if not ss:
            continue
        for state in dict.fromkeys(c.char_state_id(s, cid) for s in ss):
            sheet = c.character_sheet_for(cid, bible, bible_path, fallback_sheet, state)
            cells = [(sheet, "REF character sheet", True)] if sheet else []
            cells.extend((kf[s["key"]], label(s), False) for s in ss if c.char_state_id(s, cid) == state)
            groups.append((f"CHARACTER {cid} · {state} · costume & carried props", cells))
    if not groups:
        print(json.dumps({"status": "error", "message": "no continuity shots found"}, ensure_ascii=False))
        return 2
    out = Path(args.output)
    _group_sheet(groups, out, int(args.tile_width), int(args.cols))
    print(json.dumps({
        "status": "built" if not missing else "built_with_missing",
        "output": str(out),
        "blocks": len(groups),
        "missing_keyframes": missing,
        "next": "Inspect every block left to right: set geography, background landmarks, time of day, light "
                "direction, every object's shape/color/material/hand, costume pieces. Regenerate any outlier "
                "(check the framing against the scene master) before I2V.",
    }, ensure_ascii=False, indent=2))
    return 0 if not missing else 1


def _clip_endpoints(video: Path, prefix: Path, trim_end: float | None) -> dict[str, Path]:
    """Select by decoded presentation-frame index, including for a one-frame or trimmed shot."""
    probe = ["ffprobe", "-v", "error", "-select_streams", "v:0"]
    streams = _run_json(probe + ["-show_entries", "stream=nb_frames", "-of", "json", str(video)])["streams"]
    count = (streams[0].get("nb_frames") if streams else None) or ""
    if trim_end is None and count.isdigit():
        last = int(count) - 1
    else:
        timeline = _run_json(probe + ["-show_frames", "-show_entries", "stream=time_base:frame=best_effort_timestamp",
                                      "-of", "json", str(video)])
        frames = timeline.get("frames", [])
        last = len(frames) - 1
        if frames and trim_end is not None:
            origin = int(frames[0]["best_effort_timestamp"])
            end_pts = origin + Fraction(str(trim_end)) / Fraction(timeline["streams"][0]["time_base"])
            last = max((i for i, f in enumerate(frames)
                        if int(f["best_effort_timestamp"]) < end_pts), default=-1)
    if last < 0:
        raise ValueError(f"{video.name}: no video frame before the trim")
    select = f"select='eq(n,0)+eq(n,{last})'"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-map", "0:v:0", "-vf", select,
                    "-fps_mode", "passthrough", "-frames:v", "2", "-start_number", "1",
                    str(prefix) + "_%d.png"], check=True, capture_output=True)
    first = Path(str(prefix) + "_1.png")
    end = first if last == 0 else Path(str(prefix) + "_2.png")
    if not (first.is_file() and end.is_file()):
        raise ValueError(f"{video.name}: could not decode requested first/last frames")
    return {"first": first, "last": end}


def _lab_stats(png: Path) -> dict[str, Any]:
    import numpy as np
    from PIL import Image

    rgb = np.asarray(Image.open(png).convert("RGB").resize((192, 108), Image.Resampling.BOX), np.float32) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = (lin @ m.T) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    lab = np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)
    hist, _ = np.histogramdd(lab.reshape(-1, 3), bins=(8, 8, 8), range=((0, 100), (-60, 60), (-60, 60)))
    hist = hist.ravel() / max(1.0, hist.sum())
    return {"mean": lab.reshape(-1, 3).mean(0), "top": lab[: lab.shape[0] // 3].reshape(-1, 3).mean(0), "hist": hist}


def _lab_compare(a: dict[str, Any], b: dict[str, Any]) -> dict[str, float]:
    import numpy as np

    bc = float(np.sum(np.sqrt(a["hist"] * b["hist"])))
    return {
        "delta_e": round(float(np.linalg.norm(a["mean"] - b["mean"])), 2),
        "top_delta_e": round(float(np.linalg.norm(a["top"] - b["top"])), 2),
        "hist_dist": round(float(np.sqrt(max(0.0, 1.0 - bc))), 3),
    }


def cmd_continuity_clips(args: argparse.Namespace) -> int:
    """Cut-continuity QA on animated clips: for every cut between two shots of the same scene, compare the
    outgoing last frame with the incoming first frame (overall palette, top-third sky/background band,
    Lab histogram), and for every clip compare its first and last frame (in-clip morphing of light, set or
    objects). Writes qa/continuity_clips_qa.json + a side-by-side cut sheet. Metrics are heuristics that
    point at suspicious cuts; the sheet is the gate."""
    from PIL import Image

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    tokens = load_tokens()
    lim = _continuity_limits(tokens)
    clips_dir = Path(manifest["clips_dir"])
    qa_dir = Path(manifest.get("qa_dir") or clips_dir.parent / "qa")
    shots = [s for s in manifest["shots"]]
    if not any(s.get("scene") for s in shots):
        print(json.dumps({"status": "error", "message": "manifest shots carry no 'scene' keys; add the keyframe "
                          "spec's scene id (and 'keyframe') to every shot"}, ensure_ascii=False))
        return 2
    spec_by_key: dict[str, dict] = {}
    metadata_errors = []
    if args.spec:
        spec_shots = json.loads(Path(args.spec).read_text(encoding="utf-8-sig")).get("shots", [])
        spec_by_key = {s["key"]: s for s in spec_shots}
        for s in shots:
            source = spec_by_key.get(s.get("keyframe"))
            if not source or not s.get("scene") or source.get("scene") != s["scene"]:
                metadata_errors.append(f"{s['file']}: keyframe and scene must match the supplied spec")
    edit = [spec_by_key.get(s.get("keyframe"), {}) for s in shots]
    state_rows = _cont().action_state_issues(edit)
    qa_dir.mkdir(parents=True, exist_ok=True)
    scratch = tempfile.TemporaryDirectory(prefix="continuity-", dir=qa_dir)
    tmp = Path(scratch.name)
    frames: list[dict[str, Any]] = []
    missing = []
    decode_errors = []
    for i, s in enumerate(shots):
        f = clips_dir / s["file"]
        if not f.is_file():
            missing.append(s["file"])
            frames.append({})
            continue
        try:
            trim_end = float(s["trim_end"]) if s.get("trim_end") is not None else None
            frames.append(_clip_endpoints(f, tmp / f"{i:02d}", trim_end))
        except (RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            decode_errors.append(f"{s['file']}: {exc}")
            frames.append({})

    in_clip, cuts = [], []
    warn_count = 0
    for i, s in enumerate(shots):
        fr = frames[i]
        if not fr.get("first") or not fr.get("last"):
            continue
        m = _lab_compare(_lab_stats(fr["first"]), _lab_stats(fr["last"]))
        w = [k for k, lk in (("delta_e", "warn_in_clip_delta_e"), ("top_delta_e", "warn_in_clip_top_delta_e"),
                             ("hist_dist", "warn_in_clip_hist_dist")) if m[k] > lim[lk]]
        warn_count += bool(w)
        in_clip.append({"file": s["file"], "scene": s.get("scene"), **m, "warnings": w})
    for i in range(len(shots) - 1):
        a, b = shots[i], shots[i + 1]
        same = a.get("scene") and a.get("scene") == b.get("scene")
        if not same and not args.all_cuts and not state_rows[i + 1]:
            continue
        fa, fb = frames[i].get("last"), frames[i + 1].get("first")
        if not fa or not fb:
            continue
        m = _lab_compare(_lab_stats(fa), _lab_stats(fb))
        w = []
        declared = edit[i + 1].get("continuity_break")
        if same and not declared:
            w = [k for k, lk in (("delta_e", "warn_cut_delta_e"), ("top_delta_e", "warn_cut_top_delta_e"),
                                 ("hist_dist", "warn_cut_hist_dist")) if m[k] > lim[lk]]
        if state_rows[i + 1]:
            w.append("action_state")
        warn_count += bool(w)
        cuts.append({"from": a["file"], "to": b["file"], "scene": a.get("scene") if same else
                     f"{a.get('scene')} -> {b.get('scene')}", "same_scene": bool(same), **m, "warnings": w,
                     "declared_break": declared,
                     "exit_state": edit[i].get("exit_state", {}), "entry_state": edit[i + 1].get("entry_state", {}),
                     "_a": fa, "_b": fb})

    def pair(p1: Path, p2: Path) -> Image.Image:
        i1, i2 = Image.open(p1).convert("RGB"), Image.open(p2).convert("RGB")
        h = 360
        i1 = i1.resize((round(i1.width * h / i1.height), h))
        i2 = i2.resize((round(i2.width * h / i2.height), h))
        im = Image.new("RGB", (i1.width + i2.width + 6, h), (188, 62, 58))
        im.paste(i1, (0, 0))
        im.paste(i2, (i1.width + 6, 0))
        return im

    groups = []
    if cuts:
        groups.append(("CUTS · outgoing last frame | incoming first frame", [
            (pair(cu["_a"], cu["_b"]),
             f"{'!! ' if cu['warnings'] else ''}{'BREAK ' if cu['declared_break'] else ''}"
             f"{Path(cu['from']).stem} > {Path(cu['to']).stem}  "
             f"dE {cu['delta_e']} top {cu['top_delta_e']} h {cu['hist_dist']}", bool(cu["warnings"]))
            for cu in cuts]))
    if in_clip:
        groups.append(("IN-CLIP · first frame | last frame", [
            (pair(frames[i]["first"], frames[i]["last"]),
             f"{'!! ' if r['warnings'] else ''}{Path(r['file']).stem}  dE {r['delta_e']} top {r['top_delta_e']} "
             f"h {r['hist_dist']}", bool(r["warnings"]))
            for i, r in zip([j for j, f in enumerate(frames) if f.get("first") and f.get("last")], in_clip)]))
    out_png = Path(args.output) if args.output else qa_dir / "continuity_cuts_qa.png"
    if groups:
        _group_sheet(groups, out_png, int(args.tile_width), 2, tile_aspect=32 / 9)
    scratch.cleanup()
    for cu in cuts:
        cu.pop("_a", None)
        cu.pop("_b", None)
    action_issues = [problem for row in state_rows for problem in row]
    failed = bool(missing or decode_errors or metadata_errors)
    report = {
        "status": "failed" if failed else ("review" if warn_count or action_issues else "passed"),
        "limits": lim,
        "missing_clips": missing,
        "decode_errors": decode_errors,
        "metadata_errors": metadata_errors,
        "action_state_issues": action_issues,
        "warning_count": warn_count,
        "cuts": cuts,
        "in_clip": in_clip,
        "sheet": str(out_png) if groups else None,
        "note": "Heuristic palette/background metrics; the cut sheet must still be inspected by eye.",
    }
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "continuity_clips_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Poetry Video Consistency Validator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_script = sub.add_parser("script", help="Screen narration script")
    p_script.add_argument("script")
    p_script.set_defaults(func=cmd_script)

    p_app = sub.add_parser("appreciation", help="Check the full appreciation script before drawing or recording")
    p_app.add_argument("voice_plan", type=Path)
    p_app.add_argument("--manifest", type=Path, required=True, help="Appreciation edit manifest")
    p_app.add_argument("--require-focus", action="store_true", help="Require the editorial focus for a new script")
    p_app.set_defaults(func=cmd_appreciation)

    p_poly = sub.add_parser("polyphone", help="Audit & apply IndexTTS-2.5 <字|PINYIN> polyphone annotations")
    p_poly.add_argument("script")
    p_poly.add_argument("--output", default=None, help="Write annotated TTS script to path")
    p_poly.add_argument("--in-place", action="store_true", help="Annotate script file in place")
    p_poly.set_defaults(func=cmd_polyphone)

    p_fonts = sub.add_parser("fonts", help="Audit HyperFrames project for commercial-free OFL fonts ONLY (blocks Windows proprietary fonts)")
    p_fonts.add_argument("project")
    p_fonts.set_defaults(func=cmd_fonts)

    p_caps = sub.add_parser("captions", help="Audit HyperFrames captions.html for one unified bottom-subtitle style and clean formatting")
    p_caps.add_argument("project")
    p_caps.set_defaults(func=cmd_captions)

    p_video = sub.add_parser("video", help="Audit rendered MP4 video/audio specs")
    p_video.add_argument("video")
    p_video.add_argument("--fps", type=float, default=None, help="Expected exact fps (default: any fps in brand-tokens supported_fps, i.e. 30 or 24)")
    p_video.set_defaults(func=cmd_video)

    p_mo = sub.add_parser("motion", help="Measure per-shot judder, duplicate frames, global shake and local wobble")
    p_mo.add_argument("inputs", nargs="+", help="Single-shot MP4 files or directories of clips (no cuts inside a file)")
    p_mo.add_argument("--fps", type=float, default=None, help="Expected fps (default: brand-token master fps)")
    p_mo.add_argument("--any-fps", action="store_true", help="Skip the native-fps check (diagnosing legacy clips)")
    p_mo.add_argument("--no-wobble", action="store_true", help="Skip the 3x3 tile wobble measurement (faster)")
    p_mo.add_argument("--max-seconds", type=float, default=None, help="Analyze only the first N seconds")
    p_mo.add_argument("--allow-camera-shake", action="store_true", help="Demote severe global_shake/background_boiling to warnings (intentional dynamic tracking shots only)")
    p_mo.add_argument("--allow-shake-files", nargs="*", default=[], help="Basenames exempted from hard-fail on global_shake/background_boiling")
    p_mo.add_argument("--end-frame", type=Path, default=None, help="Optional approved last.png for single-clip endpoint reach check")
    p_mo.add_argument("--camera-move", choices=ALLOWED_CAMERA_MOVES, help="Require a matching full-clip review")
    p_mo.add_argument("--camera-review", type=Path, help="Completed camera_review JSON object for that single clip")
    p_mo.set_defaults(func=cmd_motion)

    p_cs = sub.add_parser("contact-sheet", help="Build cross-episode visual comparison sheet from rendered videos")
    p_cs.add_argument("--inputs", nargs="+", required=True)
    p_cs.add_argument("--output", required=True)
    p_cs.set_defaults(func=cmd_contact_sheet)

    p_ks = sub.add_parser("keyframe-sheet", help="Build face-likeness / whole-storyboard QA sheet from keyframe images")
    p_ks.add_argument("--inputs", nargs="+", required=True, help="Image files, directories, or glob patterns")
    p_ks.add_argument("--reference", default=None, help="Character sheet shown first (for character_face_qa.png)")
    p_ks.add_argument("--output", required=True)
    p_ks.add_argument("--cols", type=int, default=4)
    p_ks.add_argument("--tile-width", type=int, default=480)
    p_ks.set_defaults(func=cmd_keyframe_sheet)

    p_pk = sub.add_parser("publish-kit", help="Audit four preprocessing covers and publish_copy.md")
    p_pk.add_argument("--preprocess-handoff", type=Path, help="Match the four JPEGs to the confirmed handoff")
    p_pk.add_argument("publish_kit_dir")
    p_pk.add_argument("--master-height", type=int, default=1080, help="Master vertical resolution for resolution-claim check (default 1080)")
    p_pk.set_defaults(func=cmd_publish_kit)

    p_pf = sub.add_parser(
        "preprocess-frames",
        help="Verify staged/imported preprocessing frames are native 1920x1080 PNGs matching handoff.json (blocks all thumbnails)",
    )
    p_pf.add_argument("inputs", nargs="+", help="Staged directory, preprocessing package, or frame PNG files")
    p_pf.add_argument("--preprocess-handoff", type=Path, required=True, help="Confirmed <package>/qa/preprocess/handoff.json")
    p_pf.add_argument("--manifest", type=Path, default=None, help="Optional edition manifest; verifies every shot's start frame is present")
    p_pf.set_defaults(func=cmd_preprocess_frames)

    p_fw = sub.add_parser("footwear", help="Check positive visual prompts for prohibited wooden footwear")
    p_fw.add_argument("inputs", nargs="+", help="UTF-8 prompt files used for image or animation generation")
    p_fw.set_defaults(func=cmd_footwear)

    p_sp = sub.add_parser("style-prompt", help="Check positive visual prompts for realism / game-CG drift, eerie / horror imagery, shifty-eye, and blank-paper triggers")
    p_sp.add_argument("inputs", nargs="+", help="UTF-8 prompt files used for character sheet or keyframe generation")
    p_sp.add_argument("--character", action="store_true", help="Also require character shape and matte shading cues")
    p_sp.set_defaults(func=cmd_style_prompt)

    p_cl = sub.add_parser("continuity-lint", help="Lint keyframe spec + continuity bible before keyframe generation")
    p_cl.add_argument("spec", help="Keyframe spec JSON (with continuity_bible)")
    p_cl.add_argument("--bible", default=None, help="Override the spec's continuity_bible path")
    p_cl.add_argument("--check-files", action="store_true", help="Also require style anchor / char / object sheets to exist")
    p_cl.set_defaults(func=cmd_continuity_lint)

    p_csh = sub.add_parser("continuity-sheet", help="Build continuity_qa.png grouped per scene / object / character")
    p_csh.add_argument("--spec", required=True)
    p_csh.add_argument("--bible", default=None)
    p_csh.add_argument("--keyframes-dir", default=None, help="Default: spec out_dir")
    p_csh.add_argument("--output", required=True)
    p_csh.add_argument("--cols", type=int, default=5)
    p_csh.add_argument("--tile-width", type=int, default=420)
    p_csh.set_defaults(func=cmd_continuity_sheet)

    p_cc = sub.add_parser("continuity-clips", help="Same-scene cut pairs + in-clip drift QA on animated clips")
    p_cc.add_argument("--manifest", required=True, help="Episode manifest whose shots carry 'scene' keys")
    p_cc.add_argument("--output", default=None, help="Default: <qa_dir>/continuity_cuts_qa.png")
    p_cc.add_argument("--all-cuts", action="store_true", help="Also show cuts between different scenes")
    p_cc.add_argument("--spec", default=None, help="Keyframe spec: cuts into a shot with continuity_break are labelled, not flagged")
    p_cc.add_argument("--tile-width", type=int, default=760)
    p_cc.set_defaults(func=cmd_continuity_clips)

    p_dr = sub.add_parser(
        "dual-recitation",
        help="Verify recitation voice, overlays, shared clips, and timing stay synchronized across 朗诵版 and 赏析版",
    )
    p_dr.add_argument("--recitation", type=Path, required=True, help="Recitation edition manifest (朗诵版)")
    p_dr.add_argument("--appreciation", type=Path, required=True, help="Appreciation edition manifest (赏析版)")
    p_dr.set_defaults(func=cmd_dual_recitation)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
