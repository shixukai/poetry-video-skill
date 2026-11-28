#!/usr/bin/env python3
"""Unified Golden Master Episode Builder for poetry-video-production (`v2.1`).

Reads an episode manifest JSON (`episode_manifest.json`) + synthesized CCTV-1 dual-register
voice summary (`voice_summary.json`), then automatically:
  1. Conforms all LTX-2 living clips to exact voice-driven beat spans with 0.80s xfade dissolves:
     native 30 fps pass-through (no frame-rate conversion, no slow-down, stabilization opt-in per
     shot), then runs the `check_consistency.py motion` judder gate on every conformed shot.
     `--plan-clips` prints the LTX frame count each shot needs BEFORE animation.
  2. Builds an optional ambience bed (`ambience`: rain | midnight_river | frontier_wind), optionally
     fading out at a story beat (`ambience_fade_out_beat`, legacy alias `rain_stop_beat`).
Manifest and voice-plan templates are in shared/assets at the repository root.
  3. Generates the complete HyperFrames project (`index.html`, `scroll-atmosphere.html`,
     `poetry-overlays.html` INCLUDING the mandatory 6.5s Full-Poem Closing Showcase Card,
     and `captions.html` strictly synced to actual voice segment timestamps).
  4. Runs `check_consistency.py fonts`, `hyperframes lint --json`, `hyperframes render`,
     broadcast loudness mastering (`-15.5 LUFS`, `TP <= -1.8 dBTP`), `check_consistency.py video`,
     and extracts a decoded multi-beat QA contact sheet (including the Full-Poem Finale frame!).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

SKILL_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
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


def split_clean_captions(text: str, start: float, end: float, is_poem: bool, max_chars: int = 21) -> list[dict]:
    """Split a spoken sentence proportionally across clause punctuation into comfortable single-line captions."""
    clean = text.strip()
    if is_poem:
        # Split long poems cleanly at 。/？/； into balanced poetic captions
        if len(clean) <= 22:
            return [{"text": f"「{clean}」", "start": round(start, 3), "end": round(end, 3), "verse": True}]
        parts = [p.strip() for p in re.split(r"(?<=[。？！；])", clean) if p.strip()]
    else:
        # Strip trailing sentence period for cleaner broadcast subtitle look
        clean_disp = re.sub(r"[。]$", "", clean)
        if len(clean_disp) <= max_chars:
            return [{"text": clean_disp, "start": round(start, 3), "end": round(end, 3), "verse": False}]
        raw_clauses = [c.strip() for c in re.split(r"(?<=[，。；！？——])", clean_disp) if c.strip()]
        # Merge tiny clauses so no orphan 2-4 char subtitle flashes
        parts: list[str] = []
        for c in raw_clauses:
            c_clean = re.sub(r"[，。；——]+$", "", c).strip()
            if not c_clean:
                continue
            if parts and len(parts[-1]) + len(c_clean) + 1 <= max_chars:
                parts[-1] = parts[-1] + "，" + c_clean
            else:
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
        disp = f"「{p}」" if is_poem else p
        cues.append({"text": disp, "start": round(cur, 3), "end": round(max(cur + 0.25, nxt - 0.03), 3), "verse": is_poem})
        cur = nxt
    return cues


def build_ambience_wav(out_wav: Path, kind: str, dur_s: float, fade_zero_at: float | None = None, sr: int = 48000) -> None:
    """Synthesize subtle commercial-safe natural ambience bed (rain, midnight_river, or frontier_wind)."""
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


def build_base_video(manifest: dict, shot_spans: list[tuple[float, float]], total_dur: float, out_mp4: Path, tmp_dir: Path) -> list[float]:
    """Native-30fps conform every unique LTX-2 clip (ZERO LOOPS, no fps conversion), judder-gate it, then chain via xfade."""
    xfade_d = float(manifest.get("xfade_d", 0.80))
    clips_dir = Path(manifest["clips_dir"])
    shots = manifest["shots"]
    assert len(shots) == len(shot_spans)
    master_fps = 30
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
        conformed.append(dst)
        clip_durs.append(info["actual_dur_s"])
        print(
            f"  [Shot {idx+1:02d}/{len(shots)}] {shot['file']:32s} -> {info['actual_dur_s']:.2f}s "
            f"(src {info['src_fps']:g}fps, stretch={info['stretch_ratio']:.2f}x, blend={info['temporal_blend']}, "
            f"stabilize={info['stabilize']}, loops=1)",
            flush=True,
        )

    # Per-shot temporal QA gate (judder / duplicate frames hard-fail; shake / wobble warn)
    motion_json = Path(manifest.get("qa_dir") or tmp_dir) / "motion_qa.json"
    motion_json.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, str(CHECK_SCRIPT), "motion", *[str(p) for p in conformed], "--fps", str(master_fps)],
        capture_output=True, text=True, encoding="utf-8",
    )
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
        if allow_fps_conv:
            print("  [motion] legacy allow_fps_conversion=true -> reporting only:\n" + msg, flush=True)
        else:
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
        "-r", "30", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    mode = "LEGACY fps-converted (judder expected)" if allow_fps_conv else "native-30fps"
    print(f"Built ZERO-LOOP {mode} base video: {out_mp4} ({probe_dur(out_mp4):.3f}s)", flush=True)
    return cut_centers


def write_cut_review(master: Path, qa_dir: Path, shots: list[dict], centers: list[float]) -> Path | None:
    """Make one silent, normal-speed reel per edition from the encoded master, including its dissolves."""
    if len(centers) != len(shots) - 1:
        raise ValueError("Cut centers must correspond to the adjacent shots in this edition")
    qa_dir.mkdir(parents=True, exist_ok=True)
    reel = qa_dir / f"{master.stem}_cuts.mp4"
    index = qa_dir / f"{master.stem}_cuts.json"
    probe = ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=nb_frames", "-of", "csv=p=0"]
    total = int(subprocess.check_output(probe + [str(master)]))
    fps = 30  # The master has passed the native 30 fps gate.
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
            if int(subprocess.check_output(probe + [str(movie)])) != reel_frame:
                raise RuntimeError(f"Incomplete cut review for {master.name}")
            movie.replace(reel)
        else:
            reel.unlink(missing_ok=True)
        report = {"master": master.name, "reel": reel.name if windows else None, "fps": fps,
                  "frame_ranges": "zero-based, end exclusive", "cuts": windows}
        payload = scratch / "index.json"
        payload.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        payload.replace(index)
    return reel if windows else None


def write_hyperframes_project(
    manifest: dict,
    voice_segs: list[dict],
    beat_ranges: list[tuple[float, float]],
    shot_cuts: list[float],
    total_dur: float,
    finale_start: float,
    proj_dir: Path,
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

    voice_offset = float(manifest.get("voice_offset_s", 3.50))
    voice_dur = float(manifest["voice_dur_s"])
    has_amb = bool(manifest.get("ambience"))
    amb_dur = float(manifest.get("ambience_dur_s", total_dur))
    amb_vol = float(manifest.get("ambience_volume", 0.20))
    bgm_vol = float(manifest.get("bgm_volume", 0.17))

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

    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <title>{html.escape(manifest['title'])}</title>
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      @font-face {{ font-family: "SongPoetrySerif"; src: url("assets/fonts/NotoSerifSC-VF.ttf") format("truetype"); font-weight: 200 900; }}
      @font-face {{ font-family: "SongTitleHeavy"; src: url("assets/fonts/SourceHanSerifSC-Heavy.ttf") format("truetype"); font-weight: 900; }}
      @font-face {{ font-family: "SongBrushTitle"; src: url("assets/fonts/MaShanZheng-Regular.ttf") format("truetype"); font-weight: 400; }}
      @font-face {{ font-family: "SongWenKai"; src: url("assets/fonts/LXGWWenKai-Regular.ttf") format("truetype"); font-weight: 400; }}
      @font-face {{ font-family: "SongWenKaiMed"; src: url("assets/fonts/LXGWWenKai-Medium.ttf") format("truetype"); font-weight: 500; }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body, #root {{ width: 1920px; height: 1080px; overflow: hidden; background: #121719; position: relative; }}
      #cinema-base {{ position: absolute; inset: 0; width: 1920px; height: 1080px; object-fit: cover; z-index: 1; }}
      #scroll-vignette {{
        position: absolute; inset: 0; z-index: 24; pointer-events: none;
        background: radial-gradient(ellipse at 50% 48%, rgba(14, 18, 20, 0) 64%, rgba(10, 14, 16, 0.26) 100%);
      }}
      #end-ink-veil {{ position: absolute; inset: 0; z-index: 28; pointer-events: none; background: #121719; opacity: 0; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1920" data-height="1080">
      <video
        id="cinema-base"
        class="clip"
        src="assets/video/base_30fps.mp4"
        data-start="0"
        data-duration="{total_dur:.3f}"
        data-track-index="1"
        data-width="1920"
        data-height="1080"
        muted
        playsinline
        data-layout-ignore
      ></video>
      <div id="scroll-atmosphere" class="clip" data-composition-id="scroll-atmosphere" data-composition-src="compositions/scroll-atmosphere.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="2" data-track-kind="graphics" data-width="1920" data-height="1080" style="z-index: 10"></div>
      <div id="poetry-overlays" class="clip" data-composition-id="poetry-overlays" data-composition-src="compositions/poetry-overlays.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="3" data-track-kind="graphics" data-width="1920" data-height="1080" style="z-index: 14"></div>
      <div id="captions-layer" class="clip" data-composition-id="captions-layer" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total_dur:.3f}" data-track-index="4" data-track-kind="captions" data-width="1920" data-height="1080" style="z-index: 18"></div>
      <div id="scroll-vignette" data-layout-ignore></div>
      <div id="end-ink-veil" data-layout-ignore></div>

      <audio id="audio-narration" class="clip" src="assets/audio/voice_stereo.wav" data-start="{voice_offset:.3f}" data-duration="{voice_dur:.3f}" data-track-index="5" data-volume="1.0"></audio>
      <audio id="audio-bgm" class="clip" src="assets/audio/bgm.wav" data-start="0" data-duration="{total_dur:.3f}" data-track-index="6" data-volume="{bgm_vol:.2f}" data-fade-in="1.2" data-fade-out="3.4"></audio>{amb_tag}
    </div>
    <script>
      const rootTl = gsap.timeline({{ paused: true }});
      rootTl.to({{}}, {{ duration: {total_dur:.3f} }}, 0);
      rootTl.fromTo("#end-ink-veil", {{ opacity: 0.65 }}, {{ opacity: 0, duration: 0.90, ease: "power2.out" }}, 0);
      rootTl.to("#end-ink-veil", {{ opacity: 1, duration: 1.50, ease: "sine.inOut" }}, {(total_dur - 1.50):.3f});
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
    #atmos-canvas {{ position: absolute; inset: 0; width: 1920px; height: 1080px; pointer-events: none; }}
  </style>
  <div id="root" data-composition-id="scroll-atmosphere" data-width="1920" data-height="1080">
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
    overlays_cfg = []
    raw_overlays = manifest.get("verse_overlays", [])
    for idx_ov, ov in enumerate(raw_overlays):
        b_idx = int(ov["beat"]) - 1
        b_st, b_en = beat_ranges[b_idx]
        pin_only = bool(ov.get("pin_only", False))
        # Find exact poem segment timestamps inside this beat
        p_segs = [s for s in voice_segs if int(s["beat"]) == int(ov["beat"]) and s["role"] == "poem"]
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

        overlays_cfg.append({
            **ov,
            "pin_only": pin_only,
            "panel_in": round(max(0.0, b_st + (0.0 if b_idx == 0 else 0.15)), 3),
            "panel_out": round(p_out, 3),
            "voice_start": round(v_st, 3),
            "voice_end": round(v_en, 3),
            "pin_start": pin_start,
            "pin_end": pin_end,
            "pin_side": ov.get("pin_side", "right"),
        })

    full_poem = manifest["full_poem_finale"]
    fp_dark = bool(full_poem.get("dark_theme", False))
    fp_ink = "#f4efe2" if fp_dark else "#182024"
    fp_sub = "#d4d9dc" if fp_dark else "#3b4644"
    fp_shadow = "0 2px 18px rgba(8, 12, 18, 0.85)" if fp_dark else "0 0 22px rgba(252, 246, 232, 0.92), 0 1px 4px rgba(255, 250, 238, 0.72)"
    fp_veil_bg = (
        "radial-gradient(ellipse at 50% 48%, rgba(12, 18, 28, 0.80) 0%, rgba(12, 18, 28, 0.62) 62%, rgba(10, 14, 22, 0.42) 100%)"
        if fp_dark else
        "radial-gradient(ellipse at 50% 48%, rgba(250, 244, 230, 0.84) 0%, rgba(250, 244, 230, 0.68) 58%, rgba(246, 238, 220, 0.36) 100%)"
    )
    fp_col_count = len(full_poem["columns"])
    # Automatically scale vertical font size elegantly for 4-col (28 char), 8-col (40 char), or 12-col (62 char) poems!
    fp_font_px = 54 if fp_col_count <= 5 else (44 if fp_col_count <= 8 else 36)
    fp_gap_px = 40 if fp_col_count <= 5 else (28 if fp_col_count <= 8 else 20)
    fp_char_gap = 12 if fp_col_count <= 5 else (9 if fp_col_count <= 8 else 7)

    overlays_html = f"""<template>
  <style>
    @font-face {{ font-family: "SongPoetrySerif"; src: url("assets/fonts/NotoSerifSC-VF.ttf") format("truetype"); font-weight: 200 900; }}
    @font-face {{ font-family: "SongTitleHeavy"; src: url("assets/fonts/SourceHanSerifSC-Heavy.ttf") format("truetype"); font-weight: 900; }}
    @font-face {{ font-family: "SongBrushTitle"; src: url("assets/fonts/MaShanZheng-Regular.ttf") format("truetype"); font-weight: 400; }}
    @font-face {{ font-family: "SongWenKai"; src: url("assets/fonts/LXGWWenKai-Regular.ttf") format("truetype"); font-weight: 400; }}
    #root {{ position: absolute; inset: 0; pointer-events: none; overflow: hidden; }}

    .callig-panel {{
      position: absolute; display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 22px;
      padding: 20px 28px; opacity: 0;
      background: radial-gradient(ellipse at 50% 48%, rgba(252, 246, 230, 0.56) 0%, rgba(252, 246, 230, 0.24) 55%, rgba(252, 246, 230, 0) 84%);
    }}
    .title-col {{ display: flex; flex-direction: column; align-items: center; gap: 10px; }}
    .brush-title {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 10px;
      font-family: "SongBrushTitle", "SongTitleHeavy", serif;
      font-size: 94px; line-height: 1.02; color: #192024;
      text-shadow: 0 0 18px rgba(252, 246, 230, 0.90), 0 1px 4px rgba(255, 250, 238, 0.72);
    }}
    .brush-title-col {{ display: flex; flex-direction: column; align-items: center; gap: 4px; }}
    .brush-title-sub {{ font-size: 52px; margin-top: 26px; gap: 5px; opacity: 0.96; }}
    .ch {{ display: block; opacity: 0; }}
    .author-row {{ display: flex; flex-direction: column; align-items: center; gap: 14px; margin-top: 16px; }}
    .author-txt {{
      writing-mode: vertical-rl; font-family: "SongWenKai", "SongPoetrySerif", serif;
      font-size: 26px; letter-spacing: 6px; color: #2b3538; opacity: 0;
      text-shadow: 0 0 14px rgba(252, 246, 230, 0.88);
    }}
    .seal {{
      width: 38px; height: 38px; background: rgba(158, 42, 43, 0.92); border: 2px solid #9e2a2b;
      color: #f4eee1; font-family: "SongBrushTitle", "SongTitleHeavy", serif;
      font-size: 17px; line-height: 1.02; display: flex; flex-direction: column;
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
      font-family: "SongPoetrySerif", serif; font-weight: 700; font-size: 46px; line-height: 1.08;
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
      font-family: "SongPoetrySerif", serif; font-weight: 600; font-size: 27px; line-height: 1.08;
      color: #f4efe2; text-shadow: 0 1px 6px rgba(6, 10, 14, 0.85);
    }}
    .pinned-accent {{ color: #f2b578; font-weight: 700; }}

    /* === MANDATORY FULL-POEM CLOSING SHOWCASE SCROLL === */
    #full-poem-finale {{
      position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
      background: {fp_veil_bg}; opacity: 0;
    }}
    .fp-frame {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: {fp_gap_px + 12}px;
      padding: 46px 72px;
      border-top: 1.5px solid rgba(158, 42, 43, 0.32);
      border-bottom: 1.5px solid rgba(158, 42, 43, 0.32);
    }}
    .fp-head {{ display: flex; flex-direction: column; align-items: center; gap: 18px; padding-left: 16px; }}
    .fp-title {{
      display: flex; flex-direction: row-reverse; align-items: flex-start; gap: 10px;
      font-family: "SongBrushTitle", "SongTitleHeavy", serif;
      font-size: 86px; line-height: 1.02; color: {fp_ink}; text-shadow: {fp_shadow};
    }}
    .fp-title-col {{ display: flex; flex-direction: column; align-items: center; gap: 6px; }}
    .fp-title-sub {{ font-size: 50px; margin-top: 24px; gap: 5px; opacity: 0.96; }}
    .fp-meta {{
      writing-mode: vertical-rl; font-family: "SongWenKai", "SongPoetrySerif", serif;
      font-size: 26px; letter-spacing: 7px; color: {fp_sub}; text-shadow: {fp_shadow};
    }}
    .fp-seal {{
      width: 42px; height: 42px; background: rgba(158, 42, 43, 0.94); border: 2px solid #9e2a2b;
      color: #f6f0e2; font-family: "SongBrushTitle", "SongTitleHeavy", serif;
      font-size: 18px; line-height: 1.02; display: flex; flex-direction: column;
      align-items: center; justify-content: center; border-radius: 2px;
    }}
    .fp-rule {{
      width: 1.5px; height: 520px; align-self: center;
      background: linear-gradient(to bottom, rgba(158, 42, 43, 0.08), rgba(158, 42, 43, 0.52), rgba(158, 42, 43, 0.08));
      transform-origin: top center;
    }}
    .fp-body {{ display: flex; flex-direction: row-reverse; align-items: flex-start; gap: {fp_gap_px}px; margin-top: 8px; }}
    .fp-col {{
      display: flex; flex-direction: column; align-items: center; gap: {fp_char_gap}px;
      font-family: "SongPoetrySerif", serif; font-weight: 700; font-size: {fp_font_px}px; line-height: 1.08;
      color: {fp_ink}; text-shadow: {fp_shadow}; opacity: 0;
    }}
    .fp-stanza-gap {{
      width: 1px; height: 420px; margin: 18px 8px 0 8px;
      background: linear-gradient(to bottom, rgba(74, 107, 98, 0.06), rgba(74, 107, 98, 0.45), rgba(74, 107, 98, 0.06));
      opacity: 0;
    }}
    .fp-accent {{ color: #a82b2c; }}
  </style>

  <div id="root" data-composition-id="poetry-overlays" data-width="1920" data-height="1080">
    <div id="verse-panels-host"></div>
    <div id="full-poem-finale">
      <div class="fp-frame">
        <div class="fp-head" id="fp-head" style="opacity:0">
          <div class="fp-title" id="fp-title"></div>
          <div class="fp-meta" id="fp-meta"></div>
          <div class="fp-seal" id="fp-seal" data-layout-ignore></div>
        </div>
        <div class="fp-rule" id="fp-rule" data-layout-ignore></div>
        <div class="fp-body" id="fp-body"></div>
      </div>
    </div>
  </div>

  <script>
    (function () {{
      const overlays = {json.dumps(overlays_cfg, ensure_ascii=False)};
      const fullPoem = {json.dumps(full_poem, ensure_ascii=False)};
      const finaleStart = {finale_start:.3f};
      const host = document.getElementById("verse-panels-host");
      const tl = gsap.timeline({{ paused: true }});

      overlays.forEach(function (ov, idx) {{
        const accentWords = ov.accents || [];
        if (!ov.pin_only) {{
        const p = document.createElement("div");
        p.id = "ov-" + idx;
        p.className = "callig-panel";
        if (ov.side === "left") {{ p.style.left = (ov.offset_x || 76) + "px"; }}
        else {{ p.style.right = (ov.offset_x || 68) + "px"; }}
        p.style.top = (ov.offset_y || 82) + "px";

        const titleChs = [];
        if (ov.title) {{
          const tcol = document.createElement("div");
          tcol.className = "title-col";
          const bt = document.createElement("div");
          bt.className = "brush-title";
          const tParts = ov.title.split("\\n").filter(Boolean);
          if (tParts.length > 1) {{ bt.style.fontSize = (ov.title_size || 74) + "px"; }}
          else if (ov.title.length > 5) {{ bt.style.fontSize = (ov.title_size || Math.max(52, Math.round(450 / ov.title.length))) + "px"; }}
          tParts.forEach(function (part, pIdx) {{
            const col = document.createElement("div");
            col.className = pIdx === 0 ? "brush-title-col" : "brush-title-col brush-title-sub";
            if (pIdx > 0 && part.length > 6) {{ col.style.fontSize = Math.max(42, Math.round(350 / part.length)) + "px"; }}
            for (let k = 0; k < part.length; k++) {{
              const s = document.createElement("span");
              s.className = "ch"; s.textContent = part[k];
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
          const stxt = ov.seal || "";
          for (let k = 0; k < stxt.length; k++) {{
            const sp = document.createElement("span"); sp.textContent = stxt[k]; se.appendChild(sp);
          }}
          arow.appendChild(au); arow.appendChild(se);
          tcol.appendChild(arow);
          p.appendChild(tcol);
          p._authorEl = au; p._sealEl = se;
        }}

        const rule = document.createElement("div");
        rule.className = "v-rule"; rule.setAttribute("data-layout-ignore", "");
        p.appendChild(rule);

        const vwrap = document.createElement("div");
        vwrap.className = "verse-wrap";
        const allChars = [];
        (ov.columns || []).forEach(function (colText) {{
          const cEl = document.createElement("div");
          cEl.className = "verse-col";
          if (ov.font_size) cEl.style.fontSize = ov.font_size + "px";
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
        p.appendChild(vwrap);
        host.appendChild(p);

        // Animate panel in (opening Beat 1 uses graceful 3.5s breathing lead-in for title/author/seal before recitation!)
        if (ov.panel_in <= 0.05) {{
          tl.set(p, {{ opacity: 1 }}, 0);
        }} else {{
          tl.to(p, {{ opacity: 1, duration: 0.45, ease: "power2.out" }}, ov.panel_in);
        }}
        const isHeroOpen = (ov.panel_in <= 0.05 && titleChs.length > 0 && ov.voice_start >= 2.2);
        const tBase = isHeroOpen ? 0.90 : (ov.panel_in + 0.16);
        const tStep = isHeroOpen ? 0.24 : 0.16;
        tl.fromTo(rule, {{ scaleY: 0, opacity: 0 }}, {{ scaleY: 1, opacity: 1, duration: isHeroOpen ? 0.70 : 0.50, ease: "power3.out" }}, isHeroOpen ? 0.80 : (ov.panel_in + 0.15));

        titleChs.forEach(function (el, k) {{
          tl.fromTo(el, {{ opacity: 0, filter: "blur(8px)", y: -10 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: isHeroOpen ? 0.50 : 0.36, ease: "power3.out" }}, tBase + k * tStep);
        }});
        if (p._authorEl) tl.fromTo(p._authorEl, {{ opacity: 0 }}, {{ opacity: 0.90, duration: 0.48, ease: "power2.out" }}, isHeroOpen ? 1.95 : (ov.panel_in + 0.65));
        if (p._sealEl) tl.fromTo(p._sealEl, {{ opacity: 0, scale: 1.16 }}, {{ opacity: 0.95, scale: 1.0, duration: 0.38, ease: "power3.out" }}, isHeroOpen ? 2.35 : (ov.panel_in + 0.85));

        const span = Math.max(1.2, (ov.voice_end - ov.voice_start) * 0.86);
        const step = allChars.length > 1 ? (span / allChars.length) : 0.25;
        allChars.forEach(function (sp, k) {{
          const t0 = ov.voice_start + k * step;
          tl.fromTo(sp, {{ opacity: 0, filter: "blur(6px)", y: -7 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: 0.26, ease: "power3.out" }}, t0);
          if (sp._accent) {{
            tl.to(sp, {{ color: "#9E2A2B", duration: 0.32, ease: "power2.out" }}, t0 + 0.18);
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
      const fpTitle = document.getElementById("fp-title");
      const fpParts = fullPoem.title.split("\\n").filter(Boolean);
      if (fpParts.length > 1) {{ fpTitle.style.fontSize = (fullPoem.title_size || 72) + "px"; }}
      else if (fullPoem.title.length > 5) {{ fpTitle.style.fontSize = (fullPoem.title_size || Math.max(48, Math.round(420 / fullPoem.title.length))) + "px"; }}
      fpParts.forEach(function (part, pIdx) {{
        const col = document.createElement("div");
        col.className = pIdx === 0 ? "fp-title-col" : "fp-title-col fp-title-sub";
        if (pIdx > 0 && part.length > 6) {{ col.style.fontSize = Math.max(40, Math.round(340 / part.length)) + "px"; }}
        for (let k = 0; k < part.length; k++) {{
          const s = document.createElement("span"); s.textContent = part[k]; col.appendChild(s);
        }}
        fpTitle.appendChild(col);
      }});
      document.getElementById("fp-meta").textContent = fullPoem.author;
      const fpSeal = document.getElementById("fp-seal");
      for (let k = 0; k < (fullPoem.seal || "").length; k++) {{
        const s = document.createElement("span"); s.textContent = fullPoem.seal[k]; fpSeal.appendChild(s);
      }}
      const fpBody = document.getElementById("fp-body");
      const fpCols = [];
      const stanzaBreakAfter = fullPoem.stanza_break_after || -1;
      fullPoem.columns.forEach(function (colText, idx) {{
        const cEl = document.createElement("div");
        cEl.className = "fp-col";
        for (let k = 0; k < colText.length; k++) {{
          const sp = document.createElement("span");
          sp.textContent = colText[k];
          cEl.appendChild(sp);
        }}
        fpBody.appendChild(cEl);
        fpCols.push(cEl);
        if (idx === stanzaBreakAfter) {{
          const gap = document.createElement("div");
          gap.className = "fp-stanza-gap"; gap.setAttribute("data-layout-ignore", "");
          fpBody.appendChild(gap);
          fpCols.push(gap);
        }}
      }});

      tl.fromTo("#full-poem-finale", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.95, ease: "power2.out" }}, finaleStart);
      tl.fromTo("#fp-head", {{ opacity: 0, y: -12 }}, {{ opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }}, finaleStart + 0.25);
      tl.fromTo("#fp-rule", {{ scaleY: 0, opacity: 0 }}, {{ scaleY: 1, opacity: 1, duration: 0.65, ease: "power3.out" }}, finaleStart + 0.35);
      const colStep = Math.min(0.18, 1.55 / Math.max(1, fpCols.length));
      fpCols.forEach(function (el, idx) {{
        tl.fromTo(el, {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.55, ease: "power3.out" }}, finaleStart + 0.45 + idx * colStep);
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
        cues.extend(split_clean_captions(seg["text"], voice_offset + seg["start"], voice_offset + seg["end"], seg["role"] == "poem"))

    scrim_end = round(min(finale_start - 0.15, cues[-1]["end"] + 0.25), 3) if cues else finale_start
    captions_html = f"""<template>
  <style>
    @font-face {{ font-family: "SongWenKaiMed"; src: url("assets/fonts/LXGWWenKai-Medium.ttf") format("truetype"); font-weight: 500; }}
    @font-face {{ font-family: "SongPoetrySerif"; src: url("assets/fonts/NotoSerifSC-VF.ttf") format("truetype"); font-weight: 200 900; }}
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    .cap-scrim {{
      position: absolute; left: 0; right: 0; bottom: 0; height: 174px; opacity: 0;
      background: linear-gradient(to top, rgba(12, 16, 18, 0.76) 0%, rgba(12, 16, 18, 0.36) 56%, rgba(12, 16, 18, 0) 100%);
    }}
    .cap-cue {{
      position: absolute; left: 160px; right: 160px; bottom: 48px; text-align: center;
      font-family: "SongWenKaiMed", "SongPoetrySerif", serif; font-weight: 500;
      font-size: 38px; line-height: 1.35; letter-spacing: 2.5px; color: #f6f1e6;
      text-shadow: 0 2px 12px rgba(10, 14, 16, 0.80); opacity: 0;
    }}
    .cap-verse {{ font-family: "SongPoetrySerif", serif; font-size: 35px; color: #f2e8d0; letter-spacing: 5px; }}
  </style>
  <div id="root" data-composition-id="captions-layer" data-width="1920" data-height="1080">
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
        div.className = c.verse ? "cap-cue cap-verse" : "cap-cue";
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
    ap.add_argument("--plan-clips", action="store_true",
                    help="Print per-shot required seconds and LTX --length at 30 fps (run after voice, before animation), then exit")
    args = ap.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    summary_list = json.loads(Path(manifest["voice_summary_json"]).read_text(encoding="utf-8"))
    voice_rec = summary_list[0]
    voice_segs = voice_rec["segments"]
    voice_plan = json.loads(Path(manifest["voice_plan_json"]).read_text(encoding="utf-8"))
    plan_segs = voice_plan["jobs"][0]["segments"]
    assert len(voice_segs) == len(plan_segs), "voice_summary segment count mismatch with voice_plan"
    for vs, ps in zip(voice_segs, plan_segs):
        vs["beat"] = int(ps["beat"])

    voice_offset = float(manifest.get("voice_offset_s", 3.50))
    manifest["voice_dur_s"] = float(voice_rec["duration_s"])
    n_beats = max(int(s["beat"]) for s in voice_segs)
    shots = manifest["shots"]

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
    total_dur = round(finale_start + finale_hold, 2)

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

    if args.plan_clips:
        # Pre-animation sizing: every clip is generated natively at 30 fps and long enough to play once.
        targets = shot_target_durs(manifest, shot_spans)
        tokens = json.loads((SKILL_ROOT.parent / "shared" / "config" / "brand-tokens.json").read_text(encoding="utf-8"))
        max_frames = int((tokens.get("video") or {}).get("ltx2_max_frames", 321))
        plan = []
        for idx, (sh, (st_t, en_t), need) in enumerate(zip(shots, shot_spans, targets), 1):
            frames = ltx_frames_for(need, 30)
            plan.append({
                "shot": idx,
                "file": sh["file"],
                "span_s": [round(st_t, 3), round(en_t, 3)],
                "needs_s": round(need, 3),
                "ltx_length": frames,
                "ltx_seconds": round(frames / 30.0, 3),
                "too_long": frames > max_frames,
            })
        print(json.dumps({
            "fps": 30,
            "max_frames": max_frames,
            "total_dur_s": total_dur,
            "note": "gen_ltx2_i2v.py --fps 30 --length <ltx_length>; too_long=true -> split the beat (camera-scale cut or last-frame continuation)",
            "shots": plan,
        }, ensure_ascii=False, indent=2))
        return 0
    print(
        f"=== Building {manifest['title']} (total={total_dur:.2f}s, finale_start={finale_start:.2f}s, "
        f"beats={n_beats}, unique_shots={len(shots)}, ZERO-LOOP enforced) ===",
        flush=True,
    )

    proj_dir = Path(manifest["project_dir"])
    tmp_dir = Path(manifest["work_dir"]) / "_conform_stab_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Stage audio (voice + BGM auto-extended seamlessly if shorter than total_dur + optional ambience)
    aud_dir = proj_dir / "assets" / "audio"
    aud_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(voice_rec["out_voice_wav"], aud_dir / "voice_stereo.wav")
    bgm_src = Path(manifest["bgm_wav"])
    bgm_dst = aud_dir / "bgm.wav"
    bgm_dur = probe_dur(bgm_src)
    if bgm_dur >= total_dur + 0.5:
        shutil.copy2(bgm_src, bgm_dst)
    else:
        # Seamlessly crossfade-extend BGM so Guqin rings cleanly through the entire Full-Poem Finale Showcase!
        xf_s = min(6.0, bgm_dur * 0.15)
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(bgm_src), "-i", str(bgm_src),
                "-filter_complex", f"[0:a][1:a]acrossfade=d={xf_s:.2f}:c1=tri:c2=tri,atrim=0:{total_dur + 2.0:.3f}[a]",
                "-map", "[a]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(bgm_dst),
            ],
            check=True,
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

    # 2. Build ZERO-LOOP native-30fps base video (+ per-shot motion/judder gate)
    cut_centers = build_base_video(manifest, shot_spans, total_dur,
                                   proj_dir / "assets" / "video" / "base_30fps.mp4", tmp_dir)

    # 3. Write complete HyperFrames project (with Full-Poem Closing Showcase!)
    write_hyperframes_project(manifest, voice_segs, beat_ranges, shot_cuts, total_dur, finale_start, proj_dir)

    # 4. Run SIL OFL font gate & HyperFrames lint
    subprocess.run([sys.executable, str(CHECK_SCRIPT), "fonts", str(proj_dir)], check=True)
    subprocess.run([HYPERFRAMES_CMD, "lint", str(proj_dir), "--json"], check=True)

    # 5. Render HyperFrames -> broadcast loudness master (-15.5 LUFS, TP <= -1.8 dBTP)
    out_raw = Path(manifest["out_raw_mp4"])
    out_master = Path(manifest["out_master_mp4"])
    out_raw.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([HYPERFRAMES_CMD, "render", str(proj_dir), "--output", str(out_raw), "--fps", "30", "--quality", "looks"], check=True)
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
    subprocess.run([sys.executable, str(CHECK_SCRIPT), "video", str(out_master)], check=True)

    # 7. Extract decoded QA grid (every unique shot midpoint + Full-Poem Finale Showcase frame!)
    qa_dir = Path(manifest["qa_dir"])
    qa_dir.mkdir(parents=True, exist_ok=True)
    cut_review = write_cut_review(out_master, qa_dir, shots, cut_centers)
    sample_ts = [round((st + en) * 0.5, 2) for st, en in shot_spans]
    sample_ts[-1] = round(min(total_dur - 2.2, finale_start + 3.2), 2)  # Guarantee Finale Showcase is captured!
    # Also save dedicated full-resolution finale card screenshot for crisp inspection
    finale_png = qa_dir / "finale_full_poem_card.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{sample_ts[-1]:.2f}", "-i", str(out_master), "-frames:v", "1", str(finale_png)],
        check=True,
    )
    tiles = []
    for idx, ts in enumerate(sample_ts, 1):
        p = qa_dir / f"tile_{idx:02d}.png"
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
        row_p = qa_dir / f"qa_row_{r // cols}.png"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        for c in chunk:
            cmd += ["-i", str(c)]
        cmd += ["-filter_complex", f"hstack=inputs={cols}", str(row_p)]
        subprocess.run(cmd, check=True)
        rows.append(row_p)

    grid_out = qa_dir / "master_qa_grid.png"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for rp in rows:
        cmd += ["-i", str(rp)]
    cmd += ["-filter_complex", f"vstack=inputs={len(rows)}", str(grid_out)]
    subprocess.run(cmd, check=True)

    # 8. Auto-stage into env-configured Review directory (<POETRY_VIDEO_REVIEW_DIR>/<delivery_slug>/)
    delivery_info = None
    if manifest.get("delivery_slug"):
        deliver_script = SKILL_ROOT / "scripts" / "deliver_episode.py"
        d_cmd = [
            sys.executable, str(deliver_script), "stage",
            "--slug", manifest["delivery_slug"],
            "--master", str(out_master),
            "--qa-dir", str(qa_dir),
            "--clips-dir", str(manifest["clips_dir"]),
        ]
        if manifest.get("script_dir"):
            d_cmd += ["--script-dir", str(manifest["script_dir"])]
        if manifest.get("audio_dir"):
            d_cmd += ["--audio-dir", str(manifest["audio_dir"])]
        if manifest.get("keyframes_dir"):
            d_cmd += ["--keyframes-dir", str(manifest["keyframes_dir"])]
        if manifest.get("publish_kit_dir") and Path(manifest["publish_kit_dir"]).is_dir():
            d_cmd += ["--publish-kit-dir", str(manifest["publish_kit_dir"])]
        proc = subprocess.run(d_cmd, capture_output=True, text=True, encoding="utf-8", check=True)
        try:
            delivery_info = json.loads(proc.stdout)
        except Exception:
            delivery_info = proc.stdout.strip()

    print(json.dumps({
        "status": "ok",
        "master": str(out_master),
        "qa_grid": str(grid_out),
        "cut_review": str(cut_review) if cut_review else None,
        "finale_card": str(finale_png),
        "delivery": delivery_info,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
