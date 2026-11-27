#!/usr/bin/env python3
"""Consistency validator for poetry-video-production.

Subcommands:
  script         Screen narration text for textbook clichés, AI tone, and banned phrases.
  video          Verify 1920x1080 resolution, CFR fps, audio streams, and LUFS loudness via ffmpeg/ffprobe.
  contact-sheet  Build a multi-video visual consistency comparison grid (e.g., Route 1 vs Route 2, or EP01-03).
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
        if (w, h) != (tokens["video"]["width"], tokens["video"]["height"]):
            issues.append(f"resolution_mismatch:{w}x{h}!=1920x1080")

    lufs = {"input_i": None, "input_tp": None, "input_lra": None}
    if not a_stream:
        issues.append("missing_audio_stream")
    else:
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
        # Skip if already annotated with <...|...>
        if pat in updated and rep not in updated:
            # Replace only bare occurrences not already inside <...|...>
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Poetry 2D Video Consistency Validator")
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

    p_cs = sub.add_parser("contact-sheet", help="Build cross-route or cross-episode visual comparison sheet")
    p_cs.add_argument("--inputs", nargs="+", required=True)
    p_cs.add_argument("--output", required=True)
    p_cs.set_defaults(func=cmd_contact_sheet)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
