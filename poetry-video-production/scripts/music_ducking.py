"""Prepare a full-length music bed from the speech and pauses in an edition's voice track."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
from array import array
from pathlib import Path

from stabilize_and_conform import probe_dur


SAMPLE_RATE = 48000
CONTROL_RATE = 250
TOKENS_PATH = Path(__file__).resolve().parents[2] / "shared/config/brand-tokens.json"


def _quiet_spans(ffmpeg: str, voice: Path, offset: int, frames: int, settings: dict):
    # Detect on the same timeline as the music, including silence after the voice file ends.
    align = f"adelay={offset}S:all=1" if offset >= 0 else f"atrim=start_sample={-offset}"
    filters = (f"aresample={SAMPLE_RATE},{align},asetpts=N/SR/TB,apad,atrim=end_sample={frames},"
               f"silencedetect=noise={settings['speech_threshold_dbfs']}dB:d={settings['hold_s']},"
               "ametadata=print:file=-")
    metadata = subprocess.check_output(
        [ffmpeg, "-nostdin", "-v", "error", "-i", str(voice), "-map", "0:a:0",
         "-af", filters, "-f", "null", "-"], text=True, encoding="utf-8",
    )
    start = None
    for line in metadata.splitlines():
        key, _, value = line.partition("=")
        if key == "lavfi.silence_start":
            start = float(value)
        elif key == "lavfi.silence_end" and start is not None:
            yield start, float(value)
            start = None
    if start is not None:
        yield start, None  # No next word after a trailing pause.


def _smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _gain_envelope(spans, frames: int, speech_gain: float, settings: dict) -> bytes:
    count = math.ceil(frames * CONTROL_RATE / SAMPLE_RATE)
    gains = array("f", [speech_gain]) * count
    lift = speech_gain * (10 ** (settings["pause_lift_db"] / 20) - 1)
    for start, end in spans:
        stop = count if end is None else min(count, math.ceil(end * CONTROL_RATE))
        for i in range(math.ceil(start * CONTROL_RATE), stop):
            t = i / CONTROL_RATE
            rise = 1.0 if start == 0 else _smoothstep((t - start - settings["hold_s"]) / settings["release_s"])
            fall = 1.0 if end is None else _smoothstep((end - t) / settings["attack_s"])
            gains[i] = speech_gain + lift * rise * fall
    gains.extend([gains[-1]] * 64)  # Let the resampler interpolate through the last output frame.
    if sys.byteorder != "little":
        gains.byteswap()
    return gains.tobytes()


def _music_filter(source_frames: int, frames: int) -> str:
    music = f"[0:a:0]aresample={SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
    if source_frames < frames:
        overlap = min(6 * SAMPLE_RATE, round(source_frames * 0.15))
        period = source_frames - overlap
        if overlap:
            # The second pass starts with the blended seam. Repeat that seam and the body together.
            music += (f"asplit=2[first][next];[first][next]acrossfade=ns={overlap}:c1=tri:c2=tri,"
                      f"aloop=loop=-1:start={period}:size={period},")
        else:
            music += f"aloop=loop=-1:size={period},"
    return music + f"atrim=end_sample={frames},asetpts=N/SR/TB[bed]"


def render_ducked_music(source: Path, voice: Path, output: Path, *, duration_s: float,
                        voice_offset_s: float, bgm_volume: float | None = None) -> None:
    """Bake the music gain once, leaving the voice, ambience and final fades to the mixer."""
    settings = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))["audio_cctv1_locked"]["bgm"]
    speech_gain = float(settings["mix_volume"] if bgm_volume is None else bgm_volume)
    if not math.isfinite(speech_gain) or speech_gain < 0:
        raise ValueError("bgm_volume must be a finite non-negative gain")
    frames = round(duration_s * SAMPLE_RATE)
    source_frames = round(probe_dur(source) * SAMPLE_RATE)
    if min(frames, source_frames) < 1:
        raise ValueError("Music source and mix duration must each contain audio frames")
    ffmpeg = os.environ.get("FFMPEG_BIN") or "ffmpeg"
    spans = _quiet_spans(ffmpeg, voice, round(voice_offset_s * SAMPLE_RATE), frames, settings)
    envelope = _gain_envelope(spans, frames, speech_gain, settings)
    graph = (_music_filter(source_frames, frames)
             + f";[1:a]aresample={SAMPLE_RATE},pan=stereo|c0=c0|c1=c0[gain];[bed][gain]amultiply[out]")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "music.wav"
        subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(source), "-f", "f32le", "-ar", str(CONTROL_RATE),
             "-ac", "1", "-i", "pipe:0", "-filter_complex", graph, "-map", "[out]",
             "-c:a", "pcm_f32le", str(staged)], input=envelope, check=True,
        )
        staged.replace(output)
