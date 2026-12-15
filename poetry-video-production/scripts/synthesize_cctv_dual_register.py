#!/usr/bin/env python3
"""CCTV-grade dual-register & dual-soundstage classical Chinese poetry voice synthesizer.

Implements authentic broadcast separation between:
  - `credit` and `poem` share the reciter's anchor, chest EQ, slower poetic cadence,
    and wide warm stereo hall reverb (28ms pre-delay, 1.55s silky damped decay) for immersive poetic space.
  - `role == "narration"` (literary commentary): intimate close-mic center soundstage (6% small-room air, no hall),
    clean intelligibility EQ, restrained natural storytelling cadence.

Engines: `voice_clone_base` (production default — Qwen3-TTS Base cloned from the frozen anchors in
assets/voice-anchors), `voice_design`, or `custom_voice`. Cadence windows are read from
shared/config/brand-tokens.json; each segment gets up to MAX_TAKES takes to land inside its window.

A segment may set `patch_wav` (e.g. an IndexTTS-2.5 <字|PINYIN> polyphone fix rendered with
synthesize_poetry_emo_voice.py and "skip_polish": true); it skips TTS but receives the identical role DSP
and timeline placement. Plan schema: shared/assets/voice-plan-template.json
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
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
from episode_standards import BRAND, RECITATION_ROLES, resolve_cadence
from verse_timing import clause_binding, poem_clauses, record_timing, verse_events
from music_ducking import render_ducked_music

if TYPE_CHECKING:
    from qwen_tts import Qwen3TTSModel

MODELS_ROOT = Path(os.environ.get("POETRY_QWEN3_TTS_DIR") or os.environ.get("AI_MODELS_ROOT") or "./models")
VD_MODEL_DIR = Path(os.environ.get("QWEN3_TTS_VD_DIR") or (MODELS_ROOT / "Qwen3-TTS-12Hz-1.7B-VoiceDesign"))
CV_MODEL_DIR = Path(os.environ.get("QWEN3_TTS_CV_DIR") or (MODELS_ROOT / "Qwen3-TTS-12Hz-1.7B-CustomVoice"))
BASE_MODEL_DIR = Path(os.environ.get("QWEN3_TTS_BASE_DIR") or (MODELS_ROOT / "Qwen3-TTS-12Hz-1.7B-Base"))
ANCHOR_DIR = Path(__file__).resolve().parent.parent / "assets" / "voice-anchors"
FFMPEG = Path(os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg")
HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
CLAUSE_SPLIT_RE = re.compile(r"[^，。？！；]+[，。？！；]?")
TOKENS_PATH = Path(__file__).resolve().parents[2] / "shared" / "config" / "brand-tokens.json"
MAX_TAKES = 6
_DEFAULT_CADENCE = {"poem": (1.45, 1.95, 1.72), "narration": (3.15, 3.50, 3.30)}
_HAS_RUBBERBAND: bool | None = None


def _ffmpeg_has_rubberband(ff: str) -> bool:
    global _HAS_RUBBERBAND
    if _HAS_RUBBERBAND is None:
        try:
            out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, check=False)
            _HAS_RUBBERBAND = "rubberband" in (out.stdout + out.stderr)
        except OSError:
            _HAS_RUBBERBAND = False
    return _HAS_RUBBERBAND


def split_poem_clauses(text: str, custom_pauses: list[float] | None = None) -> list[tuple[str, float]]:
    """Split a poem/ci beat into natural poetic breath clauses with hall-reverb pause durations."""
    raw_parts = [p.strip() for p in CLAUSE_SPLIT_RE.findall(text.strip()) if p.strip()]
    clauses = [p for p in raw_parts if HANZI_RE.search(p)]
    if len(clauses) <= 1:
        return [(text.strip(), 0.0)]
    out: list[tuple[str, float]] = []
    for i, c in enumerate(clauses):
        if i == len(clauses) - 1:
            pause = 0.0
        elif custom_pauses and i < len(custom_pauses):
            pause = float(custom_pauses[i])
        else:
            n_hz = len(HANZI_RE.findall(c))
            if c.endswith(("？", "！")) or n_hz <= 3:
                pause = 0.72
            else:
                pause = 0.56
        out.append((c, pause))
    return out


def apply_gentle_tempo(arr: np.ndarray, sr: int, tempo: float, td_p: Path, tag: str) -> np.ndarray:
    """Apply transparent formant-preserved tempo polish (rubberband preferred, atempo fallback)."""
    if 0.985 <= tempo <= 1.015:
        return arr
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    in_p = td_p / f"_tempo_in_{tag}.wav"
    out_p = td_p / f"_tempo_out_{tag}.wav"
    sf.write(str(in_p), arr, sr, subtype="PCM_16")
    if _ffmpeg_has_rubberband(ff):
        af = f"rubberband=tempo={tempo:.4f}:formant=preserved:pitchq=quality:transients=crisp:window=standard"
    else:
        af = f"atempo={tempo:.4f}"
    subprocess.run(
        [ff, "-y", "-v", "error", "-i", str(in_p), "-af", af, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(out_p)],
        check=True,
    )
    stretched, _ = sf.read(str(out_p), dtype="float32")
    return stretched.astype(np.float32)


def cadence_window(
    role: str,
    *,
    narration_hanzi: int | None = None,
    job: dict | None = None,
    seg: dict | None = None,
) -> tuple[float, float, float]:
    """Return (min, max, target) chars/sec for a role from brand-tokens.json, adapting narration pace for long scripts."""
    key = "poem" if role in RECITATION_ROLES else "narration"
    try:
        brand = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
        cfg = resolve_cadence(key, narration_hanzi=narration_hanzi, job=job, seg=seg, brand=brand)
        return cfg["min_cps"], cfg["max_cps"], cfg["ideal_cps"]
    except (OSError, KeyError, TypeError):
        return _DEFAULT_CADENCE[key]


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def trim_edges(audio: np.ndarray, sr: int, thresh: float = 0.004, pad_s: float = 0.08) -> np.ndarray:
    if audio.size == 0:
        return audio
    idx = np.where(np.abs(audio) > thresh)[0]
    if idx.size == 0:
        return audio
    s = max(0, int(idx[0]) - int(sr * 0.03))
    e = min(audio.size, int(idx[-1]) + int(sr * pad_s))
    return audio[s:e]


def apply_warm_stereo_hall(mono_48k: np.ndarray, sr: int = 48000, wet: float = 0.19, rt60: float = 1.55, predelay_ms: float = 28.0) -> np.ndarray:
    """Silky, non-metallic classical Chinese studio hall reverb via FFT convolution (preserves crisp vocal attack)."""
    rng = np.random.default_rng(108201)
    ir_len = int(sr * (rt60 + 0.35))
    pd = int(sr * predelay_ms / 1000.0)
    t = np.arange(ir_len, dtype=np.float32) / float(sr)

    # Smooth exponential decay envelope starting after pre-delay
    env = np.zeros(ir_len, dtype=np.float32)
    active = t >= (predelay_ms / 1000.0)
    t_rel = t[active] - (predelay_ms / 1000.0)
    # Gentle attack ramp over 35ms so reverb blooms smoothly behind consonants
    attack = np.minimum(1.0, t_rel / 0.035)
    env[active] = attack * np.exp(-6.9078 * t_rel / rt60)

    def make_ch(seed_offset: int) -> np.ndarray:
        r = np.random.default_rng(108201 + seed_offset)
        noise = r.standard_normal(ir_len).astype(np.float32)
        ir = noise * env
        # Warm low-pass damping (~3.8 kHz) via simple multi-pass moving average for silk-hall warmth
        for _ in range(3):
            kernel = np.array([0.2, 0.6, 0.2], dtype=np.float32)
            ir = np.convolve(ir, kernel, mode="same")
        # Normalize IR energy cleanly
        norm = np.sqrt(np.sum(ir * ir)) + 1e-8
        return ir / norm

    ir_l = make_ch(1)
    ir_r = make_ch(2)

    # Pad mono input so reverb tail rings cleanly out (0.9s tail kept)
    tail_pad = int(sr * 0.90)
    x = np.concatenate([mono_48k, np.zeros(tail_pad, dtype=np.float32)])
    n_fft = 1 << int(np.ceil(np.log2(len(x) + ir_len)))
    X = np.fft.rfft(x, n=n_fft)
    wet_l = np.fft.irfft(X * np.fft.rfft(ir_l, n=n_fft), n=n_fft)[: len(x)]
    wet_r = np.fft.irfft(X * np.fft.rfft(ir_r, n=n_fft), n=n_fft)[: len(x)]

    # Balance dry center + wide silky stereo hall tail
    dry_gain = 1.0 - wet * 0.35
    out_l = x * dry_gain + wet_l * (wet * 1.45)
    out_r = x * dry_gain + wet_r * (wet * 1.45)
    stereo = np.stack([out_l, out_r], axis=-1)
    peak = np.max(np.abs(stereo)) + 1e-8
    if peak > 0.92:
        stereo = stereo * (0.92 / peak)
    return stereo.astype(np.float32)


def process_segment_dsp(in_wav: Path, out_stereo_48k: Path, role: str) -> float:
    """Apply role-specific broadcast EQ & soundstage (poem = chest + stereo hall; narration = dry intimate center)."""
    ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
    tmp_mono = in_wav.with_name(in_wav.stem + "_eq48.wav")

    if role in RECITATION_ROLES:
        # Chest resonance (+2.6dB @ 145Hz), smooth upper warmth, gentle dynamics, normalize segment to -18.5 LUFS
        af = (
            "highpass=f=60,"
            "equalizer=f=145:t=q:w=1.0:g=2.6,"
            "equalizer=f=2900:t=q:w=1.4:g=-1.2,"
            "equalizer=f=8500:t=q:w=1.0:g=1.2,"
            "acompressor=threshold=-22dB:ratio=1.5:attack=25:release=180,"
            "loudnorm=I=-18.5:TP=-2.5:LRA=8.0"
        )
    else:
        # Intimate close-mic documentary narration: clean low-cut, crisp presence (+1.5dB @ 3.2kHz), 6% studio-room air (no hall)
        af = (
            "highpass=f=85,"
            "equalizer=f=200:t=q:w=1.2:g=0.8,"
            "equalizer=f=3200:t=q:w=1.3:g=1.5,"
            "equalizer=f=9000:t=q:w=1.0:g=0.8,"
            "acompressor=threshold=-20dB:ratio=1.8:attack=18:release=140,"
            "loudnorm=I=-18.0:TP=-2.5:LRA=7.0"
        )

    subprocess.run(
        [ff, "-y", "-v", "error", "-i", str(in_wav), "-af", af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_f32le", str(tmp_mono)],
        check=True,
    )
    mono, sr = sf.read(str(tmp_mono), dtype="float32")
    speech_dur = len(mono) / float(sr)

    if role in RECITATION_ROLES:
        stereo = apply_warm_stereo_hall(mono, sr=sr, wet=0.20, rt60=1.55, predelay_ms=28.0)
        if role == "credit":
            # Apply after normalization so the title and name sit below the reading.
            stereo *= 10 ** (BRAND["audio_cctv1_locked"]["credit_gain_db"] / 20.0)
    else:
        # Subtle 6% intimate warm studio-room presence (zero harsh clinical dryness, zero hall echo)
        stereo = apply_warm_stereo_hall(mono, sr=sr, wet=0.06, rt60=0.42, predelay_ms=12.0)

    sf.write(str(out_stereo_48k), stereo, sr, subtype="PCM_16")
    return speech_dur


def assemble_overlapping_stereo(
    rendered_parts: list[tuple[Path, float, float, str, str]],
    out_voice_wav: Path,
    bgm_wav: Path | None,
    out_mix_wav: Path | None,
    *,
    bgm_volume: float | None = None,
    clause_tracks: dict | None = None,
) -> tuple[float, list[dict]]:
    """Place stereo segments on a single timeline so poetic hall reverb tails decay organically into gaps!"""
    sr = 48000
    # Compute exact start offset of each segment (based on DRY speech duration + gap_after, so hall tails bleed naturally!)
    cursor = 0.0
    placed = []
    max_samples = 0
    for wav_p, speech_dur, gap_after, role, txt in rendered_parts:
        data, s = sf.read(str(wav_p), dtype="float32")
        assert s == sr
        st_idx = int(round(cursor * sr))
        en_idx = st_idx + len(data)
        max_samples = max(max_samples, en_idx)
        placed.append((st_idx, data, cursor, cursor + speech_dur, role, txt))
        cursor += speech_dur + gap_after

    total_samples = max(max_samples, int(round((cursor + 0.6) * sr)))
    canvas = np.zeros((total_samples, 2), dtype=np.float32)
    seg_records = []
    for st_idx, data, st_s, en_s, role, txt in placed:
        canvas[st_idx : st_idx + len(data)] += data
        n_hz = len(HANZI_RE.findall(txt))
        dur = en_s - st_s
        seg_records.append({
            "role": role,
            "text": txt,
            "start": round(st_s, 3),
            "end": round(en_s, 3),
            "speech_dur_s": round(dur, 3),
            "chars_per_sec": round(n_hz / dur, 2) if dur > 0 else 0.0,
        })

        timing = (clause_tracks or {}).get(len(seg_records) - 1)
        if timing:
            record_timing(seg_records[-1], *timing, origin=st_idx / sr)

    # Gentle safety ceiling on assembled voice master
    peak = np.max(np.abs(canvas)) + 1e-8
    if peak > 0.90:
        canvas *= (0.90 / peak)
    out_voice_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_voice_wav), canvas, sr, subtype="PCM_16")
    total_dur = total_samples / float(sr)

    if bgm_wav and out_mix_wav and bgm_wav.is_file():
        ff = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
        out_mix_wav.parent.mkdir(parents=True, exist_ok=True)
        preview_voice_offset = 0.0
        fade_out_st = max(0.5, total_dur - 2.2)
        with tempfile.TemporaryDirectory(dir=out_mix_wav.parent) as temp:
            bed = Path(temp) / "bgm_ducked.wav"
            render_ducked_music(bgm_wav, out_voice_wav, bed, duration_s=total_dur + 0.8,
                                voice_offset_s=preview_voice_offset, bgm_volume=bgm_volume)
            subprocess.run(
                [
                    ff, "-y", "-v", "error", "-i", str(out_voice_wav), "-i", str(bed),
                    "-filter_complex",
                    f"[0:a]adelay={round(preview_voice_offset * 1000)}:all=1[v];"
                    f"[1:a]afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_st:.3f}:d=2.2[b];"
                    "[v][b]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-16.0:TP=-1.8:LRA=8.0[out]",
                    "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_mix_wav),
                ],
                check=True,
            )

    return total_dur, seg_records


def run_plan(plan_path: Path) -> None:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    bgm_wav = Path(plan["bgm_wav"]) if plan.get("bgm_wav") else None

    loaded_models: dict[str, Qwen3TTSModel] = {}

    def get_model(kind: str) -> Qwen3TTSModel:
        if kind not in loaded_models:
            from qwen_tts import Qwen3TTSModel

            # Free any previously loaded model first so 16GB VRAM stays super clean
            for old_k in list(loaded_models.keys()):
                del loaded_models[old_k]
            torch.cuda.empty_cache()
            if kind == "voice_design":
                mdir = VD_MODEL_DIR
            elif kind == "voice_clone_base":
                mdir = BASE_MODEL_DIR
            else:
                mdir = CV_MODEL_DIR
            print(f"Loading {kind} from {mdir} ...", flush=True)
            loaded_models[kind] = Qwen3TTSModel.from_pretrained(
                str(mdir),
                device_map="cuda:0",
                dtype=torch.bfloat16,
                attn_implementation="eager",
                local_files_only=True,
            )
        return loaded_models[kind]

    clone_prompt_cache: dict[str, object] = {}

    def get_clone_prompt(model: Qwen3TTSModel, role: str, anchors_meta: dict) -> object:
        if role not in clone_prompt_cache:
            key = "male_poem" if role == "poem" else "female_narration"
            info = anchors_meta[key]
            ref_wav = ANCHOR_DIR / info["file"]
            print(f"Building locked voice_clone_prompt for {role} from {ref_wav} ...", flush=True)
            clone_prompt_cache[role] = model.create_voice_clone_prompt(
                ref_audio=str(ref_wav),
                ref_text=info["ref_text"],
            )
        return clone_prompt_cache[role]

    results = []
    anchors_meta = json.loads((ANCHOR_DIR / "anchors.json").read_text(encoding="utf-8")) if (ANCHOR_DIR / "anchors.json").is_file() else {}
    for job in plan["jobs"]:
        name = job["name"]
        engine = job["engine"]  # "voice_clone_base", "voice_design", or "custom_voice"
        seed = int(job.get("seed", 1082))
        out_voice = Path(job["out_voice_wav"])
        out_mix = Path(job["out_mix_wav"]) if job.get("out_mix_wav") else None
        out_srt = Path(job["out_srt"]) if job.get("out_srt") else None
        seg_dir_opt = Path(job["segments_dir"]) if job.get("segments_dir") else None
        job_narration_hanzi = sum(
            len(HANZI_RE.findall(s["text"])) for s in job["segments"] if s.get("role") == "narration"
        )
        brand_tokens = json.loads(TOKENS_PATH.read_text(encoding="utf-8")) if TOKENS_PATH.is_file() else None
        job_narr_cadence = (
            resolve_cadence("narration", narration_hanzi=job_narration_hanzi, job=job, brand=brand_tokens)
            if job_narration_hanzi > 0
            else None
        )
        print(f"=== Synthesizing CCTV Dual-Register Job: {name} ({engine}) ===", flush=True)
        if job_narr_cadence:
            print(
                f"  Narration cadence tier: {job_narr_cadence['tier']} "
                f"({job_narration_hanzi} Hanzi -> {job_narr_cadence['min_cps']:.2f}–{job_narr_cadence['max_cps']:.2f} Hanzi/s, "
                f"ideal {job_narr_cadence['ideal_cps']:.2f})",
                flush=True,
            )

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

        if seg_dir_opt:
            seg_dir_opt.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(prefix=f"cctv_{name}_") as td:
            td_p = seg_dir_opt if seg_dir_opt else Path(td)
            rendered_parts = []
            clause_tracks = {}
            for idx, seg in enumerate(job["segments"]):
                # Retain the editorial role in summaries and captions, but clone one reciter.
                part = seg["role"]
                if part not in (*RECITATION_ROLES, "narration"):
                    raise ValueError(f"Unknown voice role {part!r}")
                role = "poem" if part in RECITATION_ROLES else "narration"
                txt = seg["text"]
                tts_txt = seg.get("tts_text", txt)
                inst = seg.get("instruct", "")
                temp = float(seg.get("temperature", 0.72))
                base_seg_seed = int(seg["seed"]) if seg.get("seed") is not None else (seed + idx * 17)
                n_hz = max(1, len(HANZI_RE.findall(txt)))

                # Automatic cadence/runaway guard: clause-level poetic breathing for poem + length-adaptive narration pace
                min_cps, max_cps, target_cps = cadence_window(
                    role,
                    narration_hanzi=job_narration_hanzi if role == "narration" else None,
                    job=job,
                    seg=seg,
                )
                best_arr, best_sr = None, 24000

                def _synth_one(sub_text: str, sub_seed: int, c_min: float, c_max: float, c_target: float, tempo_floor: float, tag: str) -> tuple[np.ndarray, int]:
                    model = get_model(engine)
                    n_sub = max(1, len(HANZI_RE.findall(sub_text)))
                    b_arr, b_sr, b_err = None, 24000, 1e9
                    for attempt in range(MAX_TAKES):
                        cur_seed = sub_seed + attempt * 101
                        torch.manual_seed(cur_seed)
                        if torch.cuda.is_available():
                            torch.cuda.manual_seed_all(cur_seed)
                        if engine == "voice_clone_base":
                            vcp = get_clone_prompt(model, role, anchors_meta)
                            wavs, s_rate = model.generate_voice_clone(
                                text=sub_text,
                                language="Chinese",
                                voice_clone_prompt=vcp,
                                non_streaming_mode=True,
                                do_sample=True,
                                temperature=temp,
                                top_p=0.90 if role == "poem" else 0.92,
                                repetition_penalty=1.04 if role == "poem" else 1.05,
                                max_new_tokens=2048,
                            )
                        elif engine == "voice_design":
                            wavs, s_rate = model.generate_voice_design(
                                text=sub_text,
                                language="Chinese",
                                instruct=inst,
                                non_streaming_mode=True,
                                do_sample=True,
                                temperature=temp,
                                top_p=0.92,
                                repetition_penalty=1.05,
                                max_new_tokens=2048,
                            )
                        else:
                            wavs, s_rate = model.generate_custom_voice(
                                text=sub_text,
                                language="Chinese",
                                speaker=seg["speaker"],
                                instruct=inst,
                                non_streaming_mode=True,
                                do_sample=True,
                                temperature=temp,
                                top_p=0.92,
                                repetition_penalty=1.05,
                                max_new_tokens=2048,
                            )
                        cand = trim_edges(np.asarray(wavs[0], dtype=np.float32), s_rate, thresh=0.0035, pad_s=0.10 if role == "poem" else 0.08)
                        cand_dur = max(0.12, len(cand) / float(s_rate))
                        cand_cps = n_sub / cand_dur
                        err = abs(cand_cps - c_target)
                        if err < b_err:
                            b_arr, b_sr, b_err = cand, s_rate, err
                        if c_min <= cand_cps <= c_max:
                            b_arr, b_sr = cand, s_rate
                            break
                        print(f"    [take {attempt+1}/{MAX_TAKES}] ({role}) cps={cand_cps:.2f} outside [{c_min:.2f},{c_max:.2f}] for: {sub_text}", flush=True)

                    assert b_arr is not None
                    raw_cps = n_sub / max(0.12, len(b_arr) / float(b_sr))
                    if role == "poem" and raw_cps > c_max:
                        tempo = max(tempo_floor, c_target / raw_cps)
                        b_arr = apply_gentle_tempo(b_arr, b_sr, tempo, td_p, tag)
                    return b_arr, b_sr

                spans = []
                if seg.get("patch_wav"):
                    # Pre-rendered patch (e.g. IndexTTS-2.5 polyphone fix) gets identical role DSP + timeline placement
                    patch_data, patch_sr = sf.read(str(seg["patch_wav"]), dtype="float32")
                    if patch_data.ndim > 1:
                        patch_data = patch_data.mean(axis=1)
                    best_arr, best_sr = trim_edges(patch_data, patch_sr), patch_sr
                    print(f"    [patch] ({role}) using {seg['patch_wav']}", flush=True)
                elif role == "poem" and seg.get("split_clauses", True):
                    # Synthesize each poetic clause separately with authentic CCTV-1 breath pauses (0.52-0.75s)
                    clauses = split_poem_clauses(tts_txt, seg.get("clause_pauses"))
                    parts_mono: list[np.ndarray] = []
                    cursor = 0
                    clause_sr = None
                    for c_i, (c_txt, c_pause) in enumerate(clauses):
                        c_hz = max(1, len(HANZI_RE.findall(c_txt)))
                        c_min = 1.25 if c_hz <= 3 else 1.55
                        c_max = 1.90 if c_hz <= 3 else 2.15
                        c_tgt = 1.55 if c_hz <= 3 else 1.85
                        c_arr, best_sr = _synth_one(c_txt, base_seg_seed + c_i * 31, c_min, c_max, c_tgt, 0.84, f"s{idx:02d}_c{c_i}")
                        if clause_sr is not None and best_sr != clause_sr:
                            raise ValueError("Cannot mix different sample rates in one poem segment")
                        clause_sr = best_sr
                        spans.append([cursor / best_sr, (cursor + len(c_arr)) / best_sr])
                        parts_mono.append(c_arr)
                        cursor += len(c_arr)
                        if c_pause > 0:
                            parts_mono.append(np.zeros(int(round(c_pause * best_sr)), dtype=np.float32))
                            cursor += len(parts_mono[-1])
                    best_arr = np.concatenate(parts_mono)
                else:
                    best_arr, best_sr = _synth_one(tts_txt, base_seg_seed, min_cps, max_cps, target_cps, 0.88, f"s{idx:02d}")

                arr, sr = best_arr, best_sr
                if role == "narration" and len(arr):
                    # Use the caption text for the timing of both synthesized takes and pronunciation patches.
                    take_cps = n_hz * sr / len(arr)
                    if not min_cps <= take_cps <= max_cps:
                        arr = apply_gentle_tempo(arr, sr, target_cps / take_cps, td_p, f"narr_{idx:02d}")
                raw_p = td_p / f"raw_{idx:02d}.wav"
                dsp_p = td_p / f"dsp_{idx:02d}.wav"
                sf.write(str(raw_p), arr, sr, subtype="PCM_16")
                speech_dur = process_segment_dsp(raw_p, dsp_p, role=part)
                if "manual_clause_spans_s" in seg:
                    if part != "poem" or (not seg.get("patch_wav") and seg.get("split_clauses", True)):
                        raise ValueError("Manual clause timing is only for patched or unsplit poem takes")
                    clause_tracks[idx] = ("manual", seg["manual_clause_spans_s"])
                elif part == "poem" and spans:
                    # The cue text always comes from the approved original, not a pronunciation hint.
                    spoken = [len(HANZI_RE.findall(t)) for t, _ in clauses]
                    displayed = [len(HANZI_RE.findall(t)) for t in poem_clauses(txt)]
                    if (spoken == displayed
                            and abs(len(arr) / sr - speech_dur) <= 0.001):
                        spans[-1][1] = speech_dur
                        clause_tracks[idx] = ("split_pcm", spans)
                cps = n_hz / speech_dur if speech_dur > 0 else 0.0
                if role == "narration" and not min_cps <= cps <= max_cps:
                    raise ValueError(f"Narration segment {idx + 1} measured {cps:.3f} chars/s after processing "
                                     f"(expected {min_cps:.2f}–{max_cps:.2f}). Check the take for: {txt}")
                print(f"  [{idx+1}/{len(job['segments'])}] ({part:9s}) {speech_dur:.2f}s ({cps:.2f} Hanzi/s) | {txt}", flush=True)
                rendered_parts.append((dsp_p, speech_dur, float(seg.get("gap_after", 0.55)), part, txt))

            total_dur, seg_records = assemble_overlapping_stereo(
                rendered_parts, out_voice, bgm_wav, out_mix, bgm_volume=plan.get("bgm_volume"), clause_tracks=clause_tracks,
            )
            if out_srt:
                out_srt.parent.mkdir(parents=True, exist_ok=True)
                lines = [
                    f"{i}\n{format_srt_ts(s['start'])} --> {format_srt_ts(s['end'])}\n{s['text']}\n"
                    for i, s in enumerate((e for seg in seg_records for e in verse_events(seg)), start=1)
                ]
                out_srt.write_text("\n".join(lines), encoding="utf-8")

            rec = {
                "name": name,
                "engine": engine,
                "out_voice_wav": str(out_voice),
                "out_mix_wav": str(out_mix) if out_mix else None,
                "duration_s": round(total_dur, 3),
                "segments": seg_records,
            }
            if clause_tracks:
                rec["clause_binding"] = clause_binding(rec, job["segments"])
            if job_narr_cadence:
                rec["narration_hanzi"] = job_narration_hanzi
                rec["narration_cadence"] = job_narr_cadence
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
    run_plan(args.plan)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
