#!/usr/bin/env python3
"""Deeply expressive, slow-paced classical Chinese poetry narrator powered by local Qwen3-TTS-12Hz-1.7B-CustomVoice.

Supports sentence-by-sentence natural-language emotional & pacing direction (`instruct`),
poetic breath gaps (`gap_after`), dynamic-preserving warm broadcast polish (preserving rich LRA),
and clean Hanzi SRT emission with exact per-segment speed metrics (chars/sec).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

MODELS_ROOT = Path(os.environ.get("POETRY_QWEN3_TTS_DIR") or os.environ.get("AI_MODELS_ROOT") or "./models")
DEFAULT_MODEL_DIR = Path(os.environ.get("QWEN3_TTS_CV_DIR") or (MODELS_ROOT / "Qwen3-TTS-12Hz-1.7B-CustomVoice"))
FFMPEG = Path(os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg")
HANZI_RE = re.compile(r"[\u4e00-\u9fff]")


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def trim_silence_edges(audio: np.ndarray, sr: int, thresh: float = 0.004, pad_s: float = 0.08) -> np.ndarray:
    """Trim excessive leading/trailing dead silence while preserving natural breath tail."""
    if audio.size == 0:
        return audio
    abs_a = np.abs(audio)
    idx = np.where(abs_a > thresh)[0]
    if idx.size == 0:
        return audio
    pad = int(sr * pad_s)
    start = max(0, int(idx[0]) - int(sr * 0.04))
    end = min(audio.size, int(idx[-1]) + pad)
    return audio[start:end]


def polish_poetic_voice(raw_wav: Path, out_wav: Path) -> dict:
    """Warm, dynamic-preserving poetry recitation polish (keeps rich emotional LRA intact!)."""
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    chain = (
        "highpass=f=65,"
        "equalizer=f=160:t=q:w=1.1:g=2.0,"
        "equalizer=f=2800:t=q:w=1.3:g=-1.0,"
        "equalizer=f=9000:t=q:w=1.0:g=1.4,"
        "acompressor=threshold=-22dB:ratio=1.6:attack=25:release=180,"
        "loudnorm=I=-18.0:TP=-2.0:LRA=9.0:print_format=json"
    )
    proc = subprocess.run(
        [ff, "-y", "-hide_banner", "-i", str(raw_wav), "-af", chain, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.DOTALL)
    return json.loads(m.group(0)) if m else {}


def concat_with_gaps(parts: list[tuple[Path, float]], out_raw: Path) -> list[tuple[float, float]]:
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    timings: list[tuple[float, float]] = []
    cur = 0.0
    inputs: list[str] = []
    filters: list[str] = []
    concat_refs: list[str] = []
    idx = 0

    for i, (wav_p, gap_after) in enumerate(parts):
        dur = wav_duration(wav_p)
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


def synthesize_batch(plan_path: Path, model_dir: Path) -> None:
    from qwen_tts import Qwen3TTSModel

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    print(f"Loading Qwen3-TTS CustomVoice from {model_dir} ...", flush=True)
    model = Qwen3TTSModel.from_pretrained(
        str(model_dir),
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="eager",
        local_files_only=True,
    )
    print("Supported speakers:", model.get_supported_speakers(), flush=True)

    results = []
    for job in plan["jobs"]:
        name = job["name"]
        speaker = job["speaker"]
        seed = int(job.get("seed", 1082))
        out_wav = Path(job["out_wav"])
        out_srt = Path(job["out_srt"]) if job.get("out_srt") else None
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        print(f"=== Synthesizing Qwen3-TTS job: {name} (speaker={speaker}) ===", flush=True)

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

        with tempfile.TemporaryDirectory(prefix=f"qwen3_poetry_{name}_") as td:
            td_p = Path(td)
            parts: list[tuple[Path, float]] = []
            texts: list[str] = []
            seg_meta: list[dict] = []

            for idx, seg in enumerate(job["segments"]):
                txt = seg["text"]
                inst = seg["instruct"]
                temp = float(seg.get("temperature", 0.85))
                top_p = float(seg.get("top_p", 0.95))
                wavs, sr = model.generate_custom_voice(
                    text=txt,
                    language="Chinese",
                    speaker=speaker,
                    instruct=inst,
                    non_streaming_mode=True,
                    do_sample=True,
                    temperature=temp,
                    top_p=top_p,
                    repetition_penalty=1.05,
                    max_new_tokens=2048,
                )
                wav_arr = trim_silence_edges(np.asarray(wavs[0], dtype=np.float32), sr)
                seg_wav = td_p / f"seg_{idx:02d}.wav"
                sf.write(str(seg_wav), wav_arr, sr, subtype="PCM_16")
                dur = wav_arr.size / float(sr)
                n_hanzi = len(HANZI_RE.findall(txt))
                cps = round(n_hanzi / dur, 2) if dur > 0 else 0.0
                print(f"  [{idx+1}/{len(job['segments'])}] {dur:.2f}s ({cps} 字/秒) | {txt}", flush=True)
                parts.append((seg_wav, float(seg.get("gap_after", 0.60))))
                texts.append(txt)
                seg_meta.append({"text": txt, "dur_s": round(dur, 3), "hanzi": n_hanzi, "chars_per_sec": cps})

            raw_cat = td_p / "raw_cat.wav"
            timings = concat_with_gaps(parts, raw_cat)
            stats = polish_poetic_voice(raw_cat, out_wav)
            total_dur = wav_duration(out_wav)

            if out_srt:
                out_srt.parent.mkdir(parents=True, exist_ok=True)
                srt_lines = []
                for idx, ((st, en), txt) in enumerate(zip(timings, texts), start=1):
                    srt_lines.append(f"{idx}\n{format_srt_ts(st)} --> {format_srt_ts(en)}\n{txt}\n")
                out_srt.write_text("\n".join(srt_lines), encoding="utf-8")

            for sm, (st, en) in zip(seg_meta, timings):
                sm["start"] = round(st, 3)
                sm["end"] = round(en, 3)

            rec = {
                "name": name,
                "speaker": speaker,
                "out_wav": str(out_wav),
                "out_srt": str(out_srt) if out_srt else None,
                "duration_s": round(total_dur, 3),
                "segments": seg_meta,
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
    ap.add_argument("--model-dir", default=DEFAULT_MODEL_DIR, type=Path)
    args = ap.parse_args()
    synthesize_batch(args.plan, args.model_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
