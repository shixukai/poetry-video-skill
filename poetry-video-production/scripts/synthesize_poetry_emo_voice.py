#!/usr/bin/env python3
"""Expressive classical Chinese poetry narration synthesizer.

Combines studio-grade vocal timbres (from clean reference prompts or Edge Neural seeds)
with local IndexTTS-2.5 + QwenEmotion (`qwen0.6bemo4-merge`) for sentence-by-sentence
emotional direction AND deterministic native `<字|PINYIN>` polyphone override.

Clean Hanzi captions (.srt) are emitted automatically with all `<字|PINYIN>` tags stripped.

Polyphone patch flow: use the same dry anchor as `spk_prompt`, set `"skip_polish": true` on the job, then
reference the output as `patch_wav` on the matching segment of the dual-register voice plan so the patch
receives the identical role DSP and timeline placement.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

INDEXTTS_ROOT = Path(os.environ.get("INDEXTTS_ROOT") or "./tools/indextts2")
CKPT_DIR = INDEXTTS_ROOT / "checkpoints"
CFG_PATH = CKPT_DIR / "config.yaml"
FFMPEG = Path(os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg")
POLYPHONE_TAG_RE = re.compile(r"<([^|>\n]+)\|[^>\n]+>")


def strip_pinyin(text: str) -> str:
    return POLYPHONE_TAG_RE.sub(r"\1", text)


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def polish_voice(raw_wav: Path, out_wav: Path) -> dict:
    """Broadcast-grade warm poetry polish: clean low-cut, warm presence, gentle compression, -18 LUFS / -2 dBTP."""
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    chain = (
        "highpass=f=70,"
        "equalizer=f=180:t=q:w=1.1:g=1.6,"
        "equalizer=f=3000:t=q:w=1.4:g=-1.2,"
        "equalizer=f=8500:t=q:w=1.0:g=1.2,"
        "acompressor=threshold=-20dB:ratio=2.0:attack=15:release=140,"
        "loudnorm=I=-18.0:TP=-2.0:LRA=7.0:print_format=json"
    )
    proc = subprocess.run(
        [ff, "-y", "-hide_banner", "-i", str(raw_wav), "-af", chain, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.DOTALL)
    return json.loads(m.group(0)) if m else {}


def concat_with_gaps(parts: list[tuple[Path, float]], out_raw: Path) -> list[tuple[float, float]]:
    """Concatenate mono WAV segments with natural breath gaps; returns (start_s, end_s) per segment."""
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    timings: list[tuple[float, float]] = []
    cur = 0.0
    inputs: list[str] = []
    filters: list[str] = []
    concat_refs: list[str] = []
    idx = 0

    for i, (wav_p, gap_after) in enumerate(parts):
        dur = wav_duration(wav_p)
        # Trim trailing tiny silence safely via duration record
        timings.append((cur, cur + dur))
        inputs.extend(["-i", str(wav_p)])
        filters.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=mono[s{i}]")
        concat_refs.append(f"[s{i}]")
        idx += 1
        cur += dur
        if gap_after > 0.01 and i < len(parts) - 1:
            filters.append(f"anullsrc=r=48000:cl=mono:d={gap_after:.3f}[g{i}]")
            concat_refs.append(f"[g{i}]")
            cur += gap_after

    fc = ";".join(filters) + f";{''.join(concat_refs)}concat=n={len(concat_refs)}:v=0:a=1[out]"
    subprocess.run(
        [ff, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_raw)],
        check=True,
    )
    return timings


def synthesize_batch(plan_path: Path) -> None:
    """Run one or more voice auditions / episodes in a single IndexTTS-2.5 + QwenEmotion load."""
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    sys.path.insert(0, str(INDEXTTS_ROOT))
    from indextts.infer_v2_5 import IndexTTS2

    tts = IndexTTS2(
        cfg_path=str(CFG_PATH),
        model_dir=str(CKPT_DIR),
        use_bf16=True,
        use_cuda_kernel=False,
        use_qwen_emo=True,
    )

    results = []
    for job in plan["jobs"]:
        name = job["name"]
        spk_prompt = Path(job["spk_prompt"])
        out_wav = Path(job["out_wav"])
        out_srt = Path(job["out_srt"]) if job.get("out_srt") else None
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        print(f"=== Synthesizing emotional voice job: {name} ===", flush=True)

        with tempfile.TemporaryDirectory(prefix=f"poetry_emo_{name}_") as td:
            td_p = Path(td)
            parts: list[tuple[Path, float]] = []
            clean_texts: list[str] = []
            for idx, seg in enumerate(job["segments"]):
                seg_wav = td_p / f"seg_{idx:02d}.wav"
                emo_text = seg.get("emo_text")
                emo_vec = seg.get("emo_vector")
                emo_alpha = float(seg.get("emo_alpha", 0.78))
                dur_fac = float(seg.get("duration_factor", 1.0))
                tts.infer(
                    spk_audio_prompt=str(spk_prompt),
                    text=seg["text"],
                    output_path=str(seg_wav),
                    lang="ZH",
                    emo_alpha=emo_alpha,
                    emo_vector=emo_vec,
                    use_emo_text=bool(emo_text and not emo_vec),
                    emo_text=emo_text if not emo_vec else None,
                    interval_silence=int(seg.get("interval_silence", 220)),
                    duration_factor=dur_fac,
                    verbose=False,
                )
                parts.append((seg_wav, float(seg.get("gap_after", 0.45))))
                clean_texts.append(strip_pinyin(seg["text"]))

            raw_cat = td_p / "raw_cat.wav"
            timings = concat_with_gaps(parts, raw_cat)
            if job.get("skip_polish"):
                # Raw 48 kHz mono for `patch_wav` in synthesize_cctv_dual_register.py, which applies the role DSP
                shutil.copy2(raw_cat, out_wav)
                stats = {}
            else:
                stats = polish_voice(raw_cat, out_wav)
            total_dur = wav_duration(out_wav)

            if out_srt:
                out_srt.parent.mkdir(parents=True, exist_ok=True)
                srt_lines = []
                for idx, ((st, en), txt) in enumerate(zip(timings, clean_texts), start=1):
                    srt_lines.append(f"{idx}\n{format_srt_ts(st)} --> {format_srt_ts(en)}\n{txt}\n")
                out_srt.write_text("\n".join(srt_lines), encoding="utf-8")

            rec = {
                "name": name,
                "out_wav": str(out_wav),
                "out_srt": str(out_srt) if out_srt else None,
                "duration_s": round(total_dur, 3),
                "segments": [{"start": round(s, 3), "end": round(e, 3), "text": t} for (s, e), t in zip(timings, clean_texts)],
                "loudnorm": stats,
            }
            results.append(rec)
            print(json.dumps(rec, ensure_ascii=False), flush=True)

    if plan.get("summary_out"):
        sp = Path(plan["summary_out"])
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    args = ap.parse_args()
    synthesize_batch(args.plan)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
