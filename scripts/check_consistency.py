#!/usr/bin/env python3
"""Consistency validator for poetry-video-production.

Subcommands:
  script         Screen narration text for textbook clichés, exam-style jargon, AI tone, and banned phrases.
  polyphone      Audit & apply IndexTTS-2.5 <字|PINYIN> polyphone annotations from config/polyphone-glossary.json.
  fonts          Audit HyperFrames project for commercial-safe SIL OFL fonts only and verify local font files exist.
  video          Verify resolution, fps, codec, pix_fmt, sample rate, channels, LUFS and true peak against brand tokens.
  motion         Per-shot temporal QA: periodic judder (fps conversion/blending), duplicate frames, shake, wobble.
  contact-sheet  Build a multi-episode visual consistency comparison grid from rendered videos.
  keyframe-sheet Build character_face_qa.png / all_keyframes_qa.png grids from keyframe images.
  publish-kit    Audit mandatory 16:9 A/B + 3:4 covers and multi-platform publish_copy.md before delivery.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = SKILL_ROOT / "config" / "brand-tokens.json"

BANNED_GROUPS: dict[str, list[str]] = {
    "textbook_lecture": [
        "今天我们来学习",
        "今天我们来赏析",
        "这首诗表达了",
        "这首词表达了",
        "这首词抒发了",
        "这首诗抒发了",
        "全诗分为",
        "第一句写了",
        "第二句写了",
        "综上所述",
        "总结一下",
        "由此可见",
        "总而言之",
        "不难看出",
    ],
    "ai_cliche_sentiment": [
        "读懂了人生",
        "生命的真谛",
        "灵魂得到了升华",
        "岁月的长河",
        "穿越千年的时光",
        "何尝不是如此",
        "人生亦是如此",
        "让我们一起走进",
        "不妨静下心来",
        "治愈了无数人",
        "不禁潸然泪下",
    ],
    "clickbait_or_shouting": [
        "99%的人",
        "90%的人",
        "千万别再",
        "凭什么",
        "凭啥",
        "一秒看懂",
        "先说结论",
        "记住这一点",
        "点赞收藏",
    ],
    "slide_colon": [
        "核心在于：",
        "关键在于：",
        "原因如下：",
        "第一点：",
        "第二点：",
    ],
    "exam_style_appreciation": [
        "开篇一个",
        "诗眼落在",
        "全藏在",
        "过片之后",
        "颈联",
        "尾联",
        "以动衬静",
        "以物自比",
        "几何构图",
        "典故收束全诗",
        "表现了作者",
    ],
    "cheap_transition": [
        "刚刚这首",
        "刚才这首",
        "上面这首",
        "刚才那首",
        "下面我们",
        "接下来我们",
        "接下来一起",
        "下面一起",
    ],
}


def load_tokens() -> dict[str, Any]:
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def cmd_script(args: argparse.Namespace) -> int:
    path = Path(args.script)
    if not path.is_file():
        print(json.dumps({"status": "error", "message": f"File not found: {path}"}, ensure_ascii=False))
        return 2
    text = path.read_text(encoding="utf-8")
    findings: list[dict[str, str]] = []
    for category, phrases in BANNED_GROUPS.items():
        for phrase in phrases:
            if phrase in text:
                findings.append({"severity": "blocking", "category": category, "match": phrase})

    strawman = re.findall(r"(?:你以为.{1,18}其实|并非.{1,16}而是|不是.{1,12}而是)", text)
    if len(strawman) >= 2:
        findings.append({
            "severity": "warning",
            "category": "strawman_reversal_density",
            "match": "; ".join(strawman),
        })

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
        if abs(fps_val - float(vt.get("fps", 30))) > 0.01:
            issues.append(f"fps_mismatch:{fr}!={vt.get('fps', 30)}")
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
        if lufs["input_tp"] is not None and lufs["input_tp"] > tp_max + 0.3:
            issues.append(f"true_peak_high:{lufs['input_tp']} dBTP")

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


def measure_motion(path: Path, *, wobble: bool = True, max_seconds: float | None = None) -> dict[str, Any]:
    """Objective temporal-quality probe for one shot (no cuts inside).

    cadence_cv / judder_*: periodic frame-difference beating caused by frame-rate conversion or
    frame blending (e.g. 24->30 fps `framerate` blends beat at |30 - 24/stretch| Hz).
    shake_rms_px: high-frequency global (rigid) camera shake, in 1080p pixels.
    wobble_rms_px: high-frequency non-rigid local warping (diffusion "boiling"), in 1080p pixels.
    """
    import numpy as np

    fps = _probe_fps(path)
    F = _decode_gray(path, max_seconds)
    n = len(F)
    if n < 16:
        raise ValueError(f"too few frames ({n}) for motion analysis: {path}")
    d = np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))
    base = _gauss_smooth(d, fps * 0.5)
    dn = d / (base + 0.05)
    cadence_cv = float(dn.std())
    cadence_amp = float((d - base).std())  # 8-bit grey levels; tiny values = invisible codec cadence
    dup_ratio = float((d < 0.2 * (np.median(d) + 1e-3)).mean())
    sig = (dn - dn.mean()) * np.hanning(len(dn))
    spec = np.abs(np.fft.rfft(sig))
    freqs = np.fft.rfftfreq(len(dn), 1.0 / fps)
    band = (freqs >= 2.0) & (freqs <= min(14.5, fps / 2.0 - 0.25))
    if band.sum() >= 4:
        bspec, bfreq = spec[band], freqs[band]
        k = int(np.argmax(bspec))
        judder_hz = float(bfreq[k])
        judder_prom = float(bspec[k] / (np.median(bspec) + 1e-9))
    else:
        judder_hz, judder_prom = 0.0, 0.0

    scale = 1920.0 / _MOTION_W
    win = np.outer(np.hanning(_MOTION_H), np.hanning(_MOTION_W)).astype(np.float32)
    g = np.array([_phase_shift(F[i], F[i - 1], win) for i in range(1, n)])
    g_px = g * scale
    if len(g_px) >= 5:
        hitch = np.sqrt(((g_px[2:-2] - 0.5 * (g_px[:-4] + g_px[4:])) ** 2).sum(axis=1))
        max_hitch = float(hitch.max())
        hitch_frame = int(np.argmax(hitch)) + 3
    else:
        max_hitch, hitch_frame = 0.0, 0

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

    traj = np.cumsum(g, axis=0)
    hf = traj - _gauss_smooth(traj, fps * 0.25)
    shake = float(np.sqrt((hf ** 2).sum(axis=1).mean()) * scale)
    wob = None
    if wobble:
        th, tw = _MOTION_H // 3, _MOTION_W // 3
        twin = np.outer(np.hanning(th), np.hanning(tw)).astype(np.float32)
        tiles = []
        for ty in range(3):
            for tx in range(3):
                sl = (slice(ty * th, (ty + 1) * th), slice(tx * tw, (tx + 1) * tw))
                s = np.array([_phase_shift(F[i][sl], F[i - 1][sl], twin) for i in range(1, n)])
                tt = np.cumsum(s, axis=0)
                tiles.append(tt - _gauss_smooth(tt, fps * 0.25))
        tiles_a = np.array(tiles)
        resid = tiles_a - tiles_a.mean(axis=0, keepdims=True)
        wob = float(np.sqrt((resid ** 2).sum(axis=2).mean()) * scale)
    return {
        "file": str(path),
        "fps": round(fps, 3),
        "frames": int(n),
        "cadence_cv": round(cadence_cv, 3),
        "cadence_amp": round(cadence_amp, 3),
        "judder_hz": round(judder_hz, 2),
        "judder_prominence": round(judder_prom, 2),
        "dup_frame_ratio": round(dup_ratio, 3),
        "max_twos_run": int(max_twos_run),
        "twos_frame": int(twos_frame),
        "max_hitch_px": round(max_hitch, 3),
        "hitch_frame": int(hitch_frame),
        "shake_rms_px": round(shake, 3),
        "wobble_rms_px": None if wob is None else round(wob, 3),
    }


def _motion_limits(tokens: dict[str, Any]) -> dict[str, float]:
    lim = {
        "max_judder_prominence": 10.0,
        "min_judder_amp": 0.15,
        "max_dup_frame_ratio": 0.05,
        "max_twos_run": 5,
        "max_hitch_px": 0.75,
        "warn_shake_rms_px": 0.8,
        "warn_wobble_rms_px": 1.2,
    }
    lim.update(((tokens.get("video") or {}).get("motion_gate") or {}).get("limits") or {})
    return lim


def evaluate_motion(m: dict[str, Any], lim: dict[str, float], expect_fps: float | None) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    warnings: list[str] = []
    if expect_fps and abs(m["fps"] - expect_fps) > 0.01:
        issues.append(f"fps_mismatch:{m['fps']}!={expect_fps} (generate natively at the master fps; no conversion)")
    if m["judder_prominence"] > lim["max_judder_prominence"] and m["cadence_amp"] > lim["min_judder_amp"]:
        issues.append(
            f"periodic_judder:{m['judder_hz']}Hz (prominence {m['judder_prominence']} > {lim['max_judder_prominence']}, "
            f"amplitude {m['cadence_amp']} > {lim['min_judder_amp']} grey levels) - frame-rate conversion/blending or half-rate source"
        )
    if m["dup_frame_ratio"] > lim["max_dup_frame_ratio"]:
        issues.append(f"duplicate_frames:{m['dup_frame_ratio']} > {lim['max_dup_frame_ratio']} (pulldown/freeze stutter)")
    if m.get("max_twos_run", 0) > lim["max_twos_run"]:
        issues.append(
            f"half_rate_twos:run={m['max_twos_run']} around f{m.get('twos_frame', 0)} > {int(lim['max_twos_run'])} "
            "(localized animated-on-twos stutter; regenerate at 30fps with new seed)"
        )
    if m.get("max_hitch_px", 0.0) > lim["max_hitch_px"]:
        issues.append(
            f"velocity_hitch:{m['max_hitch_px']}px at f{m.get('hitch_frame', 0)} > {lim['max_hitch_px']}px "
            "(sudden brake/jump or VAEDecodeTiled temporal seam; use temporal_size>=length or regenerate)"
        )
    if m["shake_rms_px"] > lim["warn_shake_rms_px"]:
        warnings.append(f"global_shake:{m['shake_rms_px']}px > {lim['warn_shake_rms_px']}px (consider stabilize=tripod or regenerate)")
    if m.get("wobble_rms_px") is not None and m["wobble_rms_px"] > lim["warn_wobble_rms_px"]:
        warnings.append(f"local_wobble:{m['wobble_rms_px']}px > {lim['warn_wobble_rms_px']}px (diffusion boiling; calmer motion prompt or new seed)")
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
    results = []
    failed = 0
    for f in files:
        m = measure_motion(f, wobble=not args.no_wobble, max_seconds=args.max_seconds)
        issues, warnings = evaluate_motion(m, lim, expect_fps)
        failed += bool(issues)
        results.append({**m, "status": "failed" if issues else "passed", "issues": issues, "warnings": warnings})
    report = {"status": "passed" if not failed else "failed", "limits": lim, "failed_count": failed, "clips": results}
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
SHEET_LABEL_FONT = SKILL_ROOT / "assets" / "fonts" / "LXGWWenKai-Regular.ttf"


def _expand_images(items: list[str]) -> list[Path]:
    """Accept files, directories, or glob patterns (PowerShell does not expand globs for argv)."""
    found: list[Path] = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            found.extend(sorted(q for q in p.iterdir() if q.suffix.lower() in IMG_EXTS))
        elif p.is_file():
            found.append(p)
        else:
            parent = p.parent if str(p.parent) not in ("", ".") else Path(".")
            found.extend(sorted(q for q in parent.glob(p.name) if q.suffix.lower() in IMG_EXTS))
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
    proj = Path(args.project)
    if not proj.exists():
        print(json.dumps({"status": "error", "message": f"Project not found: {proj}"}, ensure_ascii=False))
        return 2
    issues: list[dict[str, str]] = []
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

    # 1. Verify mandatory cover dimensions (at least two 1920x1080 16:9 covers + one 1080x1440 3:4 vertical cover)
    covers: list[dict[str, Any]] = []
    n_16x9 = 0
    n_3x4 = 0
    for p in sorted(pk_dir.iterdir()):
        if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        with Image.open(p) as im:
            w, h = im.size
        covers.append({"file": p.name, "width": w, "height": h, "bytes": p.stat().st_size})
        if (w, h) == (1920, 1080):
            n_16x9 += 1
        elif (w, h) == (1080, 1440):
            n_3x4 += 1

    if n_16x9 < 2:
        issues.append(f"Expected >=2 16:9 covers (1920x1080) for A/B testing; found {n_16x9}")
    if n_3x4 < 1:
        issues.append(f"Expected >=1 3:4 vertical cover (1080x1440) for mobile/Xiaohongshu; found {n_3x4}")

    # 2. Verify publish_copy.md presence, platform coverage, chapters, and brand/resolution honesty
    copy_p = pk_dir / pk_cfg.get("copy_file", "publish_copy.md")
    if not copy_p.is_file():
        issues.append(f"Missing required multi-platform copy file: {copy_p.name}")
        copy_text = ""
    else:
        copy_text = copy_p.read_text(encoding="utf-8")
        low = copy_text.lower()
        if not ("抖音" in copy_text or "头条" in copy_text or "西瓜" in copy_text):
            issues.append("publish_copy.md missing Douyin / Xigua / Toutiao section")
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
        "count_3x4": n_3x4,
        "copy_file_present": copy_p.is_file(),
        "issues": issues,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Poetry Video Consistency Validator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_script = sub.add_parser("script", help="Screen narration script")
    p_script.add_argument("script")
    p_script.set_defaults(func=cmd_script)

    p_poly = sub.add_parser("polyphone", help="Audit & apply IndexTTS-2.5 <字|PINYIN> polyphone annotations")
    p_poly.add_argument("script")
    p_poly.add_argument("--output", default=None, help="Write annotated TTS script to path")
    p_poly.add_argument("--in-place", action="store_true", help="Annotate script file in place")
    p_poly.set_defaults(func=cmd_polyphone)

    p_fonts = sub.add_parser("fonts", help="Audit HyperFrames project for commercial-free OFL fonts ONLY (blocks Windows proprietary fonts)")
    p_fonts.add_argument("project")
    p_fonts.set_defaults(func=cmd_fonts)

    p_video = sub.add_parser("video", help="Audit rendered MP4 video/audio specs")
    p_video.add_argument("video")
    p_video.set_defaults(func=cmd_video)

    p_mo = sub.add_parser("motion", help="Measure per-shot judder, duplicate frames, global shake and local wobble")
    p_mo.add_argument("inputs", nargs="+", help="Single-shot MP4 files or directories of clips (no cuts inside a file)")
    p_mo.add_argument("--fps", type=float, default=None, help="Expected fps (default: brand-token master fps)")
    p_mo.add_argument("--any-fps", action="store_true", help="Skip the native-fps check (diagnosing legacy clips)")
    p_mo.add_argument("--no-wobble", action="store_true", help="Skip the 3x3 tile wobble measurement (faster)")
    p_mo.add_argument("--max-seconds", type=float, default=None, help="Analyze only the first N seconds")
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

    p_pk = sub.add_parser("publish-kit", help="Audit mandatory 16:9 A/B + 3:4 covers and publish_copy.md")
    p_pk.add_argument("publish_kit_dir")
    p_pk.add_argument("--master-height", type=int, default=1080, help="Master vertical resolution for resolution-claim check (default 1080)")
    p_pk.set_defaults(func=cmd_publish_kit)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
