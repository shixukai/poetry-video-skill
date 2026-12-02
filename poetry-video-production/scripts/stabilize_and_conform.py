#!/usr/bin/env python3
"""Native-fps, zero-loop conform for living poetry I2V clips (anti-judder pass-through).

Why native pass-through is enforced (measured on a real episode, see references/motion-and-layout.md):
  * 24 -> 30 fps `framerate` blending (and `setpts` slow-down + blending) creates a periodic
    sharp/ghost frame cadence that beats at |30 - 24/stretch| Hz (6 Hz at 1.0x, 11.5 Hz at 1.3x).
    That beating is the visible "picture shake". ffmpeg `minterpolate` does not remove it either.
  * Always-on rigid `vidstab` made AI clips slightly WORSE (it tracks rain, cloth and mist as if
    they were camera shake) and cannot fix the non-rigid diffusion wobble that dominates.

Default behaviour is therefore a pure pass-through conform:
  1. The clip must already be at the manifest's native master fps (30 fps default for Colab LTX-2.3,
     or 24 fps when `"fps": 24` is set in both manifests for Google Flow).
     A mismatching fps FAILS unless `allow_fps_conversion=True` (legacy clips only; judder).
  2. The clip must already be long enough (`target_dur <= src_dur * max_stretch`, default 1.0,
     i.e. no slow-down). Size clip length from the narration with
     `build_episode_master.py --manifest <m> --plan-clips`.
  3. Stabilization is OFF by default. Opt in per shot with `stabilize="tripod"` (locked-off shots
     with real global shake) or `stabilize="smooth"` (moving camera with tremor). Verify the result
     with `check_consistency.py motion` - keep it only if shake/wobble actually went down.
  4. ZERO-LOOP HARD GATE: every shot plays strictly forward ONCE. Loops, ping-pong and freeze holds
     (> 0.15 s) are banned; a too-short clip FAILS so the beat gets a longer or an additional shot.

Usage:
  python stabilize_and_conform.py --input clip.mp4 --output conformed.mp4 --target-dur 8.5 \
      [--trim-end 6.0] [--stabilize off|tripod|smooth]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

STABILIZE_MODES = ("off", "tripod", "smooth")
TAIL_TOLERANCE_S = 0.05  # covered by a <=0.10 s clone pad, well under the 0.15 s freeze limit


def probe_dur(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
        text=True,
    ).strip()
    return float(out)


def probe_fps(p: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
         "-of", "csv=p=0", str(p)],
        text=True,
    ).strip()
    num, _, den = out.partition("/")
    return float(num) / float(den or 1)


def ltx_frames_for(seconds: float, fps: int = 30, margin_frames: int = 6) -> int:
    """Smallest LTX-valid frame count (8n+1) covering `seconds` at `fps` plus a small safety margin."""
    need = int(seconds * fps + 0.999) + margin_frames
    n = max(1, (need - 1 + 7) // 8)
    return 8 * n + 1


def stabilize_and_conform(
    src: Path,
    dst: Path,
    target_dur: float,
    *,
    trim_end: float | None = None,
    stabilize: str = "off",
    smoothing: int = 30,
    zoom: float = 3.0,
    max_stretch: float = 1.0,
    fps: int = 30,
    crf: int = 16,
    allow_fps_conversion: bool = False,
    sharpen: bool = False,
) -> dict:
    if stabilize not in STABILIZE_MODES:
        raise ValueError(f"stabilize must be one of {STABILIZE_MODES}, got {stabilize!r}")
    raw_dur = probe_dur(src)
    src_fps = probe_fps(src)
    src_dur = min(raw_dur, trim_end) if trim_end else raw_dur
    max_stretch = max(1.0, float(max_stretch))
    max_allowed_dur = src_dur * max_stretch
    if target_dur > max_allowed_dur + TAIL_TOLERANCE_S:
        raise ValueError(
            f"ZERO-LOOP VIOLATION on {src.name}: target_dur={target_dur:.2f}s exceeds single-pass limit "
            f"{max_allowed_dur:.2f}s (src_dur={src_dur:.2f}s * max_stretch={max_stretch:.2f}x). Regenerate this "
            f"shot with `--fps {fps} --length {ltx_frames_for(target_dur, fps)}`, or split the beat into another "
            f"unique shot / last-frame continuation. Looping, ping-pong and freeze holds are forbidden."
        )

    native_fps = abs(src_fps - fps) < 0.01
    if not native_fps and not allow_fps_conversion:
        raise ValueError(
            f"FPS MISMATCH on {src.name}: clip is {src_fps:g} fps but the master is {fps} fps. Frame-rate "
            f"conversion produces periodic judder (the visible 'shake'). Regenerate with "
            f"`gen_ltx2_i2v.py --fps {fps}`, or set allow_fps_conversion=true (legacy clips only)."
        )
    stretch = target_dur / max(0.5, src_dur)
    retime = stretch > 1.0 + 1e-3 and target_dur > src_dur + TAIL_TOLERANCE_S
    eff_ratio = stretch if retime else 1.0
    needs_blend = retime or not native_fps
    warnings: list[str] = []
    if needs_blend:
        warnings.append(
            f"LEGACY temporal resample ({src_fps:g}->{fps} fps, stretch {eff_ratio:.2f}x): expect judder near "
            f"{abs(fps - src_fps / eff_ratio):.1f} Hz"
        )
        print(f"[conform] WARNING {src.name}: {warnings[-1]}", file=sys.stderr, flush=True)

    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="poetry_stab_") as td:
        trf = Path(td) / "transforms.trf"
        trf_ff = trf.as_posix().replace(":", r"\:")
        trim_vf = f"trim=0:{src_dur:.3f},setpts=PTS-STARTPTS," if trim_end else ""

        stab_vf = ""
        if stabilize != "off":
            tripod = stabilize == "tripod"
            detect = f"vidstabdetect=shakiness=5:accuracy=15:mincontrast=0.15:result='{trf_ff}'"
            if tripod:
                detect += ":tripod=1"
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
                 "-vf", f"{trim_vf}{detect}", "-f", "null", "-"],
                check=True,
            )
            motion = "tripod=1" if tripod else f"smoothing={smoothing}:optalgo=gauss"
            stab_vf = (
                f"vidstabtransform=input='{trf_ff}':{motion}:maxshift=36:maxangle=0.04:crop=black:"
                f"zoom={zoom}:optzoom=0:interpol=bicubic,"
            )

        vf = (
            f"{trim_vf}{stab_vf}"
            + ("unsharp=3:3:0.30:3:3:0.0," if sharpen else "")
            + "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,"
            + (f"setpts={eff_ratio:.6f}*PTS," if retime else "")
            + (f"framerate=fps={fps}:interp_start=0:interp_end=255:scene=100," if needs_blend else "")
            + "tpad=stop_mode=clone:stop_duration=0.10"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", vf,
             "-t", f"{target_dur:.4f}", "-r", str(fps), "-c:v", "libx264", "-crf", str(crf),
             "-pix_fmt", "yuv420p", "-an", str(dst)],
            check=True,
        )

    actual_dur = probe_dur(dst)
    return {
        "src": str(src),
        "dst": str(dst),
        "src_fps": round(src_fps, 3),
        "src_dur_s": round(src_dur, 3),
        "target_dur_s": round(target_dur, 3),
        "actual_dur_s": round(actual_dur, 3),
        "stretch_ratio": round(eff_ratio, 3),
        "fps_converted": not native_fps,
        "temporal_blend": needs_blend,
        "stabilize": stabilize,
        "hold_tail_s": round(max(0.0, target_dur - src_dur), 3),
        "loops": 1,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--target-dur", required=True, type=float)
    ap.add_argument("--trim-end", type=float, default=None)
    ap.add_argument("--stabilize", choices=STABILIZE_MODES, default="off")
    ap.add_argument("--smoothing", type=int, default=30, help="vidstab smoothing (stabilize=smooth only)")
    ap.add_argument("--zoom", type=float, default=3.0, help="vidstab edge zoom %% (stabilize on only)")
    ap.add_argument("--max-stretch", type=float, default=1.0, help="Legacy slow-down limit (>1.0 blends frames)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--allow-fps-conversion", action="store_true", help="Legacy clips only: blends frames (judder)")
    ap.add_argument("--sharpen", action="store_true", help="Legacy unsharp pass (amplifies texture boiling)")
    args = ap.parse_args()
    res = stabilize_and_conform(
        args.input,
        args.output,
        args.target_dur,
        trim_end=args.trim_end,
        stabilize=args.stabilize,
        smoothing=args.smoothing,
        zoom=args.zoom,
        max_stretch=args.max_stretch,
        fps=args.fps,
        allow_fps_conversion=args.allow_fps_conversion,
        sharpen=args.sharpen,
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
