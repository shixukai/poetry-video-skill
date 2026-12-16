#!/usr/bin/env python3
"""First-frame Image-to-Video generator for Light Chaser 3D Guofeng poetry clips.

Compute Routing (`colab_first` by default):
  1. Uses `aipipe` (from `PYTHONPATH` or `$POETRY_AIPIPE_ROOT` / `$AIPIPE_ROOT`) via `aipipe.compute.select_comfy`
     to prefer **Google Colab Pro+ (RTX PRO 6000 Blackwell 96GB / H100 / A100 / L4)** whenever online,
     automatically selecting **LTX-2.3 22B BF16** (`960x544 -> 2x 1920x1088` native 1080p)
     or **LTX-2 19B** if present on the remote node.
  2. Automatically handles Bearer authentication, cross-OS model path normalization, and
     transient Cloudflare tunnel retries (or accepts direct `--colab-url` / `--colab-token` for multi-GPU workers).
  3. Falls back cleanly to local heavy ComfyUI (`LTX-2 19B FP8`,
     `768x448 -> 2x 1536x896 -> 1080p`) only when `--node auto` and Colab is offline.
     Pass `--node colab` to enforce Colab-only execution without local fallback.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_aipipe_env = os.environ.get("POETRY_AIPIPE_ROOT") or os.environ.get("AIPIPE_ROOT")
if _aipipe_env:
    AIPIPE_ROOT = Path(_aipipe_env)
    if AIPIPE_ROOT.is_dir() and str(AIPIPE_ROOT) not in sys.path:
        sys.path.insert(0, str(AIPIPE_ROOT))

try:
    from aipipe import compute, config as aipipe_config  # noqa: E402
except ModuleNotFoundError:
    compute = None  # type: ignore[assignment]
    aipipe_config = None  # type: ignore[assignment]

DEFAULT_NEGATIVE = (
    "floating subtitle overlay, UI text, on-screen caption, watermark, corner logo, picture frame border, "
    "scene cut, hard cut, jump cut, sudden snap, teleporting limb, camera jump, camera shake, handheld shake, "
    "camera drift, jitter, wobble, warping background, texture boiling, morphing face, extra limbs, live-action photo, "
    "greasy plastic skin, oversaturated neon, blurry, flicker, distorted anatomy, "
    "stop motion, animated on twos, low framerate, choppy, stutter, frame skip, "
    "duplicate frames, repeated frame, pulldown, telecine"
)
# Camera-move negative omits "camera drift" so intentional dolly/glide/crane/tilt moves are not suppressed,
# while still suppressing handheld jitter, sudden jump cuts, snaps, boiling, and low-framerate stutter.
CAMERA_MOVE_NEGATIVE = DEFAULT_NEGATIVE.replace("camera drift, ", "")

ACTING_STRENGTH_PRESETS: dict[str, tuple[float, float]] = {
    "wide_pose": (0.82, 0.45),
    "subtle_micro": (0.85, 0.65),
    "locomotion": (0.82, 0.48),
    "deliberate_hold": (0.92, 0.72),
}
COMPACT_CONTINUITY_SPANS = frozenset(("wide_pose", "subtle_micro", "locomotion"))

# Direction at the start of a sentence, not the motion of a figure in the scene.
_DIRECTION_LEAD = r"(?:^|[.;!?]\s*)(?:(?:smooth|steady|gentle|slow|leftward|rightward)\s+){0,3}"
_FORWARD_GLIDE = _DIRECTION_LEAD + r"forward glide\b"

CAMERA_MOVE_FAMILY_PATTERNS: dict[str, re.Pattern[str]] = {
    "push_in": re.compile(
        r"\b(?:doll(?:y|ies|ying)[- ]?in|push[- ]?in|pushing\s+in|glid(?:e|es|ing)\s+forward)\b|" + _FORWARD_GLIDE,
        re.IGNORECASE,
    ),
    "pull_back": re.compile(
        r"\b(?:doll(?:y|ies|ying)[- ]?(?:out|back)|pull[- ]?back|pulling\s+back|glid(?:e|es|ing)\s+backward)\b",
        re.IGNORECASE,
    ),
    "lateral_or_follow": re.compile(
        r"\b(?:lateral[- ]?(?:glide|track(?:ing)?)|tracking[- ]?(?:glide|shot|move)|"
        r"(?:front|rear|side)[- ]?follow(?:ing)?[- ]?(?:glide|track(?:ing)?|shot|move)|"
        r"glid(?:e|es|ing)\s+(?:leftward|rightward))\b",
        re.IGNORECASE,
    ),
    "pan_sweep": re.compile(
        r"\b(?:panning|pans?\s+(?:left|right|across|sweep)|(?:leftward|rightward|horizontal)\s+(?:pan|sweep))\b",
        re.IGNORECASE,
    ),
    "arc_orbit": re.compile(
        r"\b(?:arc(?:ing)?[- ]?(?:orbit|around|glide|move)|orbit(?:s|ing)?(?:\s+(?:around|smoothly|slowly))?|"
        r"(?:curved|semi[- ]?circular)\s+arc(?:\s+(?:glide|move|around))?)\b",
        re.IGNORECASE,
    ),
    "crane_vertical": re.compile(
        r"\b(?:crane[- ]?(?:rise|up|down|descend)|(?:rising|descending)\s+(?:crane\s+)?glide|"
        r"glid(?:e|es|ing)\s+(?:upward|downward))\b",
        re.IGNORECASE,
    ),
    "tilt": re.compile(
        r"\b(?:tilt(?:s|ing)?[- ]?(?:up|down|upward|downward)|(?:upward|downward)\s+tilt)\b",
        re.IGNORECASE,
    ),
    "rack_focus": re.compile(r"\brack[- ]?focus\b", re.IGNORECASE),
}
# Natural compound phrasing pairs that stay physically coherent inside one continuous shot.
ALLOWED_COMPOUND_CAMERA_PAIRS = {
    frozenset(("pull_back", "crane_vertical")),
    frozenset(("push_in", "tilt")),
    frozenset(("pull_back", "tilt")),
}
# This detector recognizes instructions to the camera, not every motion word.
# In a locked shot "her chin tilts upward" and "a crane glides upward" are still valid directions.
_EXPLICIT_CAMERA_MOTION = re.compile(
    r"\b(?:camera|lens|framing|viewpoint|shot)\b\s*(?::\s*)?"
    r"(?:(?:is|will|be|should|must|then|now|still|slow|smooth|gentle|subtle|gradual|slight|"
    r"[a-z]+ly|begins? to|starts? to|continues? to)\s+)*"
    r"(?:(?:does|makes?|executes?|performs?)\s+(?:an?\s+)?(?:(?:gentle|subtle|gradual)\s+)?)?"
    r"(?:doll(?:y|ies|ying)(?:[- ]+(?:in|back|out))?|zoom(?:s|ing)?|pan(?:s|ning)?|tilt(?:s|ing)?|orbit(?:s|ing)?|"
    r"track(?:s|ing)?|cran(?:e|es|ing)|glid(?:e|es|ing)|follow(?:s|ing)?|"
    r"mov(?:e|es|ing)|shift(?:s|ing)?|rotat(?:e|es|ing)|refocus(?:es|ing)?|"
    r"pull(?:s|ing)?[- ]+(?:in|back)|push(?:es|ing)?[- ]+in|rack(?:s|ing)?[- ]+focus)\b"
    r"|\b(?:dolly[- ]+(?:in|out|back)|rack(?:s|ing)?[- ]+focus|zoom(?:s|ing)?[- ]+(?:in|out)|"
    r"push-in|pull-back|(?:tracking|panning|orbiting)[- ]+shot|lateral[- ]+tracking[- ]+glide|arc[- ]+orbit)\b"
    r"|\b(?:(?:front|rear|side)[- ]follow(?:ing)?[- ](?:glide|track(?:ing)?|shot|move)|close[- ]up pushing in)\b"
    rf"|{_DIRECTION_LEAD}(?:pan (?:left|right|across)|tilt (?:up|down)|crane (?:up|down|rise|descend)|"
    r"push in|pull back|orbit around|(?:upward|downward) tilt|horizontal sweep|curved arc gliding|"
    r"(?:rising|descending)(?: crane)? glide|forward glide)\b"
    r"|(?:镜头|机位|相机|摄影机|摄像机)\s*[:：]?\s*"
    r"(?:缓缓|缓慢|平稳|稍微|慢慢|逐渐|(?:向|往)[左右前后上下])*"
    r"(?:推进|推近|推远|拉远|环绕|跟拍|平移|摇移|移动|变焦|移焦|转向|[上下左右横]摇|摇[上下左右]?|升起|下降|后退|前进|"
    r"围?绕着?[^，。；,.;]{1,10}(?:移动|旋转|滑动))"
    r"|(?:^|[。；，！])\s*(?:缓慢|缓缓)?(?:推镜|拉镜|推近|拉远|上摇|下摇|左摇|右摇|横摇|移焦|变焦)",
    re.IGNORECASE,
)
_NEGATED_CAMERA_MOTION = re.compile(
    r"(?:\b(?:no|not|never|without|avoid|instead of|rather than|don['’]t|doesn['’]t)"
    r"(?:\s+(?:a|the|any|camera|lens|slow|smooth|gradual|slight|intentional))*|"
    r"不|不要|不让|无|禁止|避免)\s*$", re.IGNORECASE,
)
_NEGATED_MOVE_LIST = re.compile(
    r"\b(?:no|not|without|avoid)\s+(?:(?:pann?ing|pan|tilting|tilt|zoom(?:ing)?(?: in| out)?|"
    r"dolly(?:ing)?(?:[- ]in|[- ]out|[- ]back)?|orbit(?:ing)?)(?:,\s*|\s+)(?:(?:or|and)\s+)?)+$",
    re.IGNORECASE,
)
_WIDE_POSE_LOCK = "The camera holds the opening viewpoint, framing and focus for the full take."

DAMPENING_ADVERB_RE = re.compile(
    r"\b(?:locked|steady|steadily|gentl\w*|soft\w*|calm\w*|slow\w*|subtle\w*|faint\w*|unhurried\w*|lazily|quietly|serene\w*)\b",
    re.IGNORECASE,
)
LOCKED_FRAME_RE = re.compile(
    r"\b(?:(?:locked(?:[- ]off)?|static|fixed)\s+(?:camera|frame|viewpoint|framing|shot|steady)|"
    r"(?:camera|viewpoint|framing)\s+(?:(?:is|remains|stays)\s+)?(?:locked|static|fixed)|"
    r"no camera (?:movement|motion))\b|(?:固定|锁定|静止)(?:机位|镜头)|(?:机位|镜头)(?:不动|固定|锁死|静止)", re.I,
)
CUT_TRIGGER_RE = re.compile(
    r"(?:\[\s*\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?\s*s\s*\]|"
    r"\bfor\s+the\s+first\s+(?:second|few\s+seconds|\d+\s+seconds?)\b|"
    r"\bfirst\s*,[^.]{0,120}\bthen\s+(?:suddenly|abruptly|he|she|they)\b|"
    r"\b(?:next\s+shot|cut\s+to|scene\s+switches)\b)",
    re.IGNORECASE,
)


def resolve_acting_strengths(
    acting_span: str | None,
    *,
    strength: float | None = None,
    end_strength: float | None = None,
) -> tuple[float, float]:
    """Resolve start/end conditioning strengths from acting_span unless explicitly overridden."""
    span = str(acting_span or "").strip().lower()
    default_s, default_e = ACTING_STRENGTH_PRESETS.get(span, (0.95, 0.75))
    return (
        float(strength) if strength is not None else default_s,
        float(end_strength) if end_strength is not None else default_e,
    )


def detect_camera_move_families(prompt: str) -> list[str]:
    text = prompt or ""
    return [name for name, pat in CAMERA_MOVE_FAMILY_PATTERNS.items() if pat.search(text)]


def has_camera_move_intent(prompt: str) -> bool:
    return explicit_camera_motion(prompt or "") is not None


def _camera_cues(prompt: str):
    for match in _EXPLICIT_CAMERA_MOTION.finditer(prompt):
        prior = prompt[:match.start()]
        cue = match.group().strip()
        if _NEGATED_CAMERA_MOTION.search(prior):
            continue
        if _NEGATED_MOVE_LIST.search(prior) and not re.match(r"(?:camera|lens|shot|viewpoint|framing)\b", cue, re.I):
            continue
        yield cue


def explicit_camera_motion(prompt: str) -> str | None:
    return next(_camera_cues(prompt), None)


def camera_conflict(move, prompt):
    """Block clear contradictions only. A fixed frame is right for a focus transfer."""
    from camera_review import DIRECTIONS
    # A pre-resolved Colab prompt must belong to the same plan, even when reused verbatim.
    for label, direction in DIRECTIONS.items():
        if label != move and direction in prompt:
            return direction
    if move != "locked_still" and _WIDE_POSE_LOCK in prompt:
        return _WIDE_POSE_LOCK
    if move not in ("locked_still", "rack_focus"):
        for lock in LOCKED_FRAME_RE.finditer(prompt):
            if not _NEGATED_CAMERA_MOTION.search(prompt[:lock.start()]):
                return lock.group()
    family = {"slow_dolly_in": "push_in", "pull_back_reveal": "pull_back",
              "lateral_track": "lateral_or_follow", "follow_track": "lateral_or_follow",
              "tilt_follow": "tilt", "crane_rise": "crane_vertical",
              "crane_descend": "crane_vertical"}.get(move, move)
    for cue in _camera_cues(prompt):
        if move == "locked_still":
            return cue
        if re.search(r"zoom|变焦", cue, re.I):
            return cue
        if ((move == "crane_rise" and re.search(r"down|descend|下降", cue, re.I))
                or (move == "crane_descend" and re.search(r"up|ris(?:e|ing)|升起", cue, re.I))):
            return cue
        if move == "rack_focus" and not re.search(r"focus|移焦", cue, re.I):
            return cue
        kinds = detect_camera_move_families(cue)
        for kind, pattern in (("rack_focus", r"focus|移焦"), ("tilt", r"tilt|[上下]摇|摇[上下]"),
                              ("pan_sweep", r"\bpan|[左右横]摇|摇[左右]"), ("push_in", r"push|推进|推近|推镜|前进"),
                              ("pull_back", r"pull|拉远|推远|拉镜|后退"), ("arc_orbit", r"orbit|环绕"),
                              ("crane_vertical", r"升起|下降"), ("lateral_or_follow", r"平移|跟拍")):
            if re.search(pattern, cue, re.I):
                kinds.append(kind)
        if any(k != family and frozenset((k, family)) not in ALLOWED_COMPOUND_CAMERA_PAIRS for k in kinds):
            return cue
    return None


def analyze_motion_prompt(
    prompt: str,
    *,
    camera_move: bool | None = None,
    end_image: bool = False,
    acting_span: str | None = None,
    end_strength: float | None = None,
) -> list[str]:
    """Return non-blocking coaching warnings when a motion prompt over-dampens acting, risks mid-clip snaps, or stacks conflicting camera moves."""
    warnings: list[str] = []
    text = prompt or ""
    damp = DAMPENING_ADVERB_RE.findall(text)
    if len(damp) >= 3:
        warnings.append(
            f"over_dampened_prompt: {len(damp)} slow/soft/locked adverbs ({', '.join(damp[:6])}) "
            "may collapse LTX-2.3 into a near-static breathing still; keep <= 2 dampening adverbs and describe crisp physical beats"
        )
    effective_move = has_camera_move_intent(text) if camera_move is None else camera_move
    if effective_move and LOCKED_FRAME_RE.search(text) and not re.search(r"focus|移焦", text, re.I):
        warnings.append(
            "conflicting_camera_prompt: prompt combines 'Static locked frame'/'Locked steady' with camera movement; "
            "remove the locked prefix so the planned camera move can execute"
        )
    families = detect_camera_move_families(text) if effective_move else []
    if len(families) >= 2 and not (len(families) == 2 and frozenset(families) in ALLOWED_COMPOUND_CAMERA_PAIRS):
        warnings.append(
            f"multi_camera_move_conflict: prompt stacks multiple primary camera moves ({', '.join(families)}) in one clip; "
            "keep at most one dominant camera move per 4-10 s clip to avoid trajectory fighting, drift, or warping"
        )
    if end_image and CUT_TRIGGER_RE.search(text):
        warnings.append(
            "cut_trigger_phrasing: prompt uses segmented beat phrasing ('For the first second... Then...' or '[0-2s]') "
            "with --end-image, which triggers sudden mid-clip hard cuts/snaps on 8-step distilled LTX; rewrite as one "
            "unbroken continuous biomechanical flow ('In one unbroken continuous fluid motion with zero cuts, ...')"
        )
    span = str(acting_span or "").strip().lower()
    if span == "wide_pose" and end_image and end_strength is not None and float(end_strength) >= 0.65:
        warnings.append(
            f"wide_pose_high_end_strength: acting_span='wide_pose' with --end-strength {float(end_strength):.2f} >= 0.65 "
            "risks a mid-clip snap on distilled LTX; use --end-strength 0.40-0.50 (preset 0.45)"
        )
    return warnings


def analyze_local_vram_risk(
    *,
    is_remote: bool,
    vram_gb: float | None,
    length: int,
    upscale: bool,
) -> list[str]:
    """Return non-blocking warnings when a local <20 GB GPU job exceeds the safe short-test envelope."""
    if is_remote:
        return []
    eff_vram = float(vram_gb) if vram_gb is not None else 16.0
    if eff_vram >= 20.0:
        return []
    warnings: list[str] = []
    if length > 153:
        warnings.append(
            f"local_vram_length_risk: --length {length} (~{length / 30.0:.1f}s @ 30fps) exceeds the safe "
            f"<=153f (~5s) envelope on {eff_vram:.1f} GB local VRAM; use --local-draft (--length 121..153 "
            "--no-upscale) for offline motion trials or --node colab for full hero clips"
        )
    if upscale and length > 121:
        warnings.append(
            f"local_vram_upscale_risk: 2x spatial latent upscaler at --length {length} on {eff_vram:.1f} GB "
            "local VRAM risks OOM or heavy offload; pass --no-upscale or --local-draft for fast local tests"
        )
    return warnings


def resolve_temporal_size(length: int, requested: int = 0, vram_gb: float = 80.0) -> int:
    """Ensure causal 3D VAE decodes the full clip in ONE temporal chunk (eliminates 56-frame seam hitches)."""
    if requested > 0:
        return int(requested)
    aligned = ((int(length) + 63) // 64) * 64
    floor = 512 if vram_gb >= 20.0 else 256
    return max(floor, aligned)


def build_ltx2_i2v_graph(
    models: dict[str, Any],
    image_ref: str,
    prompt: str,
    *,
    negative: str | None = None,
    width: int = 768,
    height: int = 448,
    length: int = 241,
    fps: float = 30.0,
    cond_fps: float | None = None,
    sampler_name: str | None = None,
    seed: int = 1082,
    strength: float = 0.95,
    end_image_ref: str | None = None,
    end_strength: float = 0.75,
    camera_move: bool | None = None,
    img_compression: int = 18,
    temporal_size: int = 0,
    temporal_overlap: int = 24,
    upscale: bool = True,
    prefix: str = "poetry/ltx2_i2v",
) -> dict[str, Any]:
    ckpt = models["ckpt"]
    text_encoder = models["text_encoder"]
    upscaler = models["upscaler"]
    eff_cond_fps = float(cond_fps) if cond_fps and float(cond_fps) > 0 else float(fps)
    eff_sampler = sampler_name if sampler_name and sampler_name != "auto" else "euler"
    # Callers may supply a resolved lock; never infer movement again from the prompt in that case.
    eff_camera_move = has_camera_move_intent(prompt) if camera_move is None else camera_move
    eff_negative = negative if negative is not None else (CAMERA_MOVE_NEGATIVE if eff_camera_move else DEFAULT_NEGATIVE)
    graph: dict[str, Any] = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {
            "class_type": "LTXAVTextEncoderLoader",
            "inputs": {
                "text_encoder": text_encoder,
                "ckpt_name": ckpt,
                "device": "default",
            },
        },
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": eff_negative}},
        "5": {"class_type": "LTXVConditioning", "inputs": {"positive": ["3", 0], "negative": ["4", 0], "frame_rate": eff_cond_fps}},
        "40": {"class_type": "LoadImage", "inputs": {"image": image_ref}},
        "41": {
            "class_type": "ImageScale",
            "inputs": {"image": ["40", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"},
        },
        "42": {"class_type": "LTXVPreprocess", "inputs": {"image": ["41", 0], "img_compression": int(img_compression)}},
        "6": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": width, "height": height, "length": length, "batch_size": 1}},
        "43": {
            "class_type": "LTXVImgToVideoInplace",
            "inputs": {
                "vae": ["1", 2],
                "image": ["42", 0],
                "latent": ["6", 0],
                "strength": float(strength),
                "bypass": False,
            },
        },
        "7": {"class_type": "LTXVAudioVAELoader", "inputs": {"ckpt_name": ckpt}},
        "8": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"frames_number": length, "frame_rate": eff_cond_fps, "batch_size": 1, "audio_vae": ["7", 0]}},
        "9": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["43", 0], "audio_latent": ["8", 0]}},
        "10": {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": ["5", 0], "negative": ["5", 1], "cfg": 1.0}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": eff_sampler}},
        "12": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "13": {
            "class_type": "ManualSigmas",
            "inputs": {"sigmas": "1., 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"},
        },
        "14": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["12", 0], "guider": ["10", 0], "sampler": ["11", 0], "sigmas": ["13", 0], "latent_image": ["9", 0]},
        },
        "15": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["14", 1]}},
    }

    stage1_video_ref: list[Any] = ["15", 0]
    stage2_guider_id = "10"
    if end_image_ref:
        graph.update({
            "50": {"class_type": "LoadImage", "inputs": {"image": end_image_ref}},
            "51": {
                "class_type": "ImageScale",
                "inputs": {"image": ["50", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"},
            },
            "52": {"class_type": "LTXVPreprocess", "inputs": {"image": ["51", 0], "img_compression": int(img_compression)}},
            "53": {
                "class_type": "LTXVAddGuide",
                "inputs": {
                    "positive": ["5", 0],
                    "negative": ["5", 1],
                    "vae": ["1", 2],
                    "latent": ["43", 0],
                    "image": ["52", 0],
                    "frame_idx": -1,
                    "strength": float(end_strength),
                },
            },
            "54": {
                "class_type": "LTXVCropGuides",
                "inputs": {"positive": ["53", 0], "negative": ["53", 1], "latent": ["15", 0]},
            },
        })
        graph["9"]["inputs"]["video_latent"] = ["53", 2]
        graph["10"]["inputs"]["positive"] = ["53", 0]
        graph["10"]["inputs"]["negative"] = ["53", 1]
        stage1_video_ref = ["54", 2]
        if upscale:
            graph["58"] = {
                "class_type": "CFGGuider",
                "inputs": {"model": ["1", 0], "positive": ["54", 0], "negative": ["54", 1], "cfg": 1.0},
            }
            stage2_guider_id = "58"

    decode_video_ref = stage1_video_ref
    decode_audio_ref: list[Any] = ["15", 1]
    if upscale:
        up_w, up_h = width * 2, height * 2
        graph.update({
            "20": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": upscaler}},
            "21": {
                "class_type": "LTXVLatentUpsampler",
                "inputs": {"samples": stage1_video_ref, "upscale_model": ["20", 0], "vae": ["1", 2]},
            },
            "44": {
                "class_type": "ImageScale",
                "inputs": {"image": ["40", 0], "upscale_method": "lanczos", "width": up_w, "height": up_h, "crop": "center"},
            },
            "45": {"class_type": "LTXVPreprocess", "inputs": {"image": ["44", 0], "img_compression": int(img_compression)}},
            "46": {
                "class_type": "LTXVImgToVideoInplace",
                "inputs": {
                    "vae": ["1", 2],
                    "image": ["45", 0],
                    "latent": ["21", 0],
                    "strength": float(min(0.95, strength)),
                    "bypass": False,
                },
            },
            "22": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["46", 0], "audio_latent": ["15", 1]}},
            "23": {"class_type": "RandomNoise", "inputs": {"noise_seed": int(seed) + 1}},
            "24": {"class_type": "ManualSigmas", "inputs": {"sigmas": "0.909375, 0.725, 0.421875, 0.0"}},
            "25": {
                "class_type": "SamplerCustomAdvanced",
                "inputs": {"noise": ["23", 0], "guider": [stage2_guider_id, 0], "sampler": ["11", 0], "sigmas": ["24", 0], "latent_image": ["22", 0]},
            },
            "26": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["25", 1]}},
        })
        decode_video_ref = ["26", 0]
        decode_audio_ref = ["26", 1]

    eff_temporal = resolve_temporal_size(length, temporal_size)
    graph.update({
        "16": {
            "class_type": "VAEDecodeTiled",
            "inputs": {
                "samples": decode_video_ref,
                "vae": ["1", 2],
                "tile_size": 512,
                "overlap": 64,
                "temporal_size": eff_temporal,
                "temporal_overlap": int(temporal_overlap),
            },
        },
        "17": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": decode_audio_ref, "audio_vae": ["7", 0]}},
        "18": {"class_type": "CreateVideo", "inputs": {"images": ["16", 0], "fps": float(fps), "audio": ["17", 0]}},
        "19": {
            "class_type": "SaveVideo",
            "inputs": {
                "video": ["18", 0],
                "filename_prefix": prefix,
                "format": "mp4",
                "format.codec": "h264",
                "format.codec.encoding": "auto",
            },
        },
    })
    return graph


def resolve_ltx_i2v(
    cfg: dict[str, Any],
    *,
    requested_model: str,
    node: str,
    prompt: str,
    width: int,
    height: int,
    length: int,
    fps: float,
    seed: int,
    strength: float,
    img_compression: int,
    upscale: bool,
    end_image_ref: str | None = None,
    end_strength: float = 0.75,
    camera_move: bool | None = None,
) -> tuple[str, dict[str, Any], compute.ResolvedNode]:
    models_cfg = cfg.get("models") or {}
    candidates: list[tuple[str, str]] = []
    if requested_model in ("auto", "ltx2.3"):
        candidates.append(("ltx2.3", "ltx2_3"))
    if requested_model in ("auto", "ltx2"):
        candidates.append(("ltx2", "ltx2"))

    last_err: Exception | None = None
    for variant_id, cfg_key in candidates:
        if cfg_key not in models_cfg:
            continue
        models = models_cfg[cfg_key]
        try:
            resolved = compute.select_comfy(
                cfg,
                heavy=True,
                node=node,
                probe_graph_builder=lambda _info, m=models: build_ltx2_i2v_graph(
                    m,
                    "<uploaded>",
                    prompt,
                    width=width,
                    height=height,
                    length=length,
                    fps=fps,
                    seed=seed,
                    strength=strength,
                    end_image_ref=end_image_ref,
                    end_strength=end_strength,
                    camera_move=camera_move,
                    img_compression=img_compression,
                    upscale=upscale,
                    prefix="poetry/preflight",
                ),
            )
            return variant_id, models, resolved
        except Exception as exc:
            last_err = exc
            if requested_model == variant_id:
                msg = f"LTX model ({variant_id}) unavailable on node={node}: {exc}"
                if "serve_heavy.py" in msg and _aipipe_env:
                    msg += f"  [run: python {Path(_aipipe_env) / 'scripts' / 'serve_heavy.py'}]"
                raise SystemExit(msg) from None
            print(f"[ltx-i2v] {cfg_key} unavailable on node={node} ({exc}); trying next variant...", file=sys.stderr)

    err_msg = str(last_err or f"No LTX I2V model available for node={node}")
    if "serve_heavy.py" in err_msg and _aipipe_env:
        err_msg += f"  [run: python {Path(_aipipe_env) / 'scripts' / 'serve_heavy.py'}]"
    raise SystemExit(err_msg)


def normalize_1080p(src: Path, dst: Path, fps: int = 30) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,setsar=1",
        "-fps_mode", "passthrough", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-an", str(dst),
    ], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", required=True, type=Path)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--node", choices=["auto", "colab", "local"], default="auto",
                    help="Compute node preference (default: auto = colab_first with local fallback; use colab for Colab-only)")
    ap.add_argument("--colab-url", default="", help="Optional explicit Colab ComfyUI endpoint URL for multi-GPU parallel workers")
    ap.add_argument("--colab-token", default="", help="Optional explicit Bearer token matching --colab-url")
    ap.add_argument("--model", choices=["auto", "ltx2.3", "ltx2"], default="auto",
                    help="Model family (default: auto selects LTX-2.3 22B BF16 on Colab, LTX-2 19B locally)")
    ap.add_argument("--width", type=int, default=0, help="Base width (0 = auto: 960 on Colab >=32GB, 768 locally)")
    ap.add_argument("--height", type=int, default=0, help="Base height (0 = auto: 544 on Colab >=32GB, 448 locally)")
    ap.add_argument("--length", type=int, default=None,
                    help="Frames, must be 8n+1 (default 241 = 8.03 s @ 30 fps, or 121 = 4.03 s with --local-draft). "
                         "Size each shot with build_episode_master.py --manifest <m> --plan-clips")
    ap.add_argument("--local-draft", action="store_true",
                    help="Safe offline 16 GB local GPU trial preset: sets --node local, --model ltx2, --no-upscale, "
                         "--cond-fps 25 (when --fps=30 and --cond-fps=0), and defaults --length to 121 (4.03 s)")
    ap.add_argument("--fps", type=float, default=30.0,
                    help="Output video fps; keep equal to the manifest master fps (30 default, or 24 when manifest sets fps=24) so no frame-rate conversion (judder) is needed")
    ap.add_argument("--cond-fps", type=float, default=0.0,
                    help="LTXVConditioning frame_rate (0 = match --fps). Pass 25 or 24 when --fps 30 triggers learned "
                         "25->30 10Hz/1-in-6 pulldown; denoised frames are still packed 1:1 at --fps with zero conversion")
    ap.add_argument("--sampler", choices=["auto", "euler", "euler_ancestral"], default="auto",
                    help="Sampler override (default: auto = deterministic euler to prevent ancestral camera shake, "
                         "background boiling, and velocity hitches; pass euler_ancestral only as an explicit opt-in)")
    ap.add_argument("--seed", type=int, default=1082)
    ap.add_argument("--acting-span", choices=["auto", "none", "wide_pose", "subtle_micro", "locomotion", "deliberate_hold"],
                    default="auto",
                    help="Character acting span preset (auto reads acting_span from --continuity-spec). Sets empirically "
                         "verified strength/end_strength (wide_pose 0.82/0.45, subtle_micro 0.85/0.65, locomotion 0.82/0.48, "
                         "deliberate_hold 0.92/0.72) and auto-enables compact continuity on character acting spans")
    ap.add_argument("--strength", type=float, default=None,
                    help="Start-frame conditioning strength (default: from --acting-span preset, or 0.95 when unset)")
    ap.add_argument("--end-image", type=Path, default=None,
                    help="Optional approved last.png endpoint guided via LTXVAddGuide(frame_idx=-1) + LTXVCropGuides "
                         "(attach ONLY to single-part or final-part segments)")
    ap.add_argument("--end-strength", type=float, default=None,
                    help="End-frame LTXVAddGuide strength when --end-image is set (default: from --acting-span preset — "
                         "0.45 for wide_pose, 0.65 for subtle_micro, 0.48 for locomotion, or 0.75 when unset)")
    cont_grp = ap.add_mutually_exclusive_group()
    cont_grp.add_argument("--compact-continuity", action="store_true",
                          help="Append a concise low-dilution continuity anchor (auto-enabled on character acting spans)")
    cont_grp.add_argument("--full-continuity", action="store_true",
                          help="Force the full verbose continuity_clause even on character acting spans")
    ap.add_argument("--planned-view", help="Approved camera_move label for a legacy or local shot")
    ap.add_argument("--camera-move", action="store_true",
                    help="Drop 'camera drift' from the negative prompt so intentional dolly/glide/crane/tilt moves execute cleanly")
    ap.add_argument("--img-compression", type=int, default=18)
    ap.add_argument("--temporal-size", type=int, default=0,
                    help="VAEDecodeTiled temporal chunk size (0 = auto >= length for single-chunk decode with zero 56-frame seam hitches)")
    ap.add_argument("--temporal-overlap", type=int, default=24,
                    help="VAEDecodeTiled temporal overlap when --temporal-size splits a clip (default 24)")
    ap.add_argument("--no-upscale", action="store_true")
    ap.add_argument("--unload", action="store_true", help="Unload checkpoint from VRAM after this shot (default: keep cached for multi-shot speed)")
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument("--continuity-spec", type=Path, default=None,
                    help="Keyframe spec with continuity_bible: appends the shot's locked set/costume/prop/vehicle "
                         "descriptions to --prompt so they stay stable through the clip (use with --shot)")
    ap.add_argument("--shot", default=None, help="Shot key in --continuity-spec (default: --image file stem)")
    ap.add_argument("--preprocess-handoff", type=Path, default=None,
                    help="Confirmed preprocessing handoff.json; enforces native 1920x1080 PNG + exact SHA-256 match "
                         "(auto-discovered when --image is inside a preprocessing package)")
    ap.add_argument("--side", choices=["auto", "first", "last"], default="auto",
                    help="Preprocessing endpoint side when validating against --preprocess-handoff (default: auto)")
    ap.add_argument("--finale-plate", action="store_true",
                    help="Mark this shot as a closing-card shot requiring clean unlettered refs/plates/<finale>/*.png")
    ap.add_argument("--print-prompt", action="store_true", help="Print the final prompt and exit (no GPU work)")
    args = ap.parse_args()
    if args.local_draft:
        if args.colab_url:
            ap.error("--local-draft cannot be combined with --colab-url")
        args.node = "local"
        args.model = "ltx2"
        args.no_upscale = True
        if args.length is None:
            args.length = 121
        if args.cond_fps == 0.0 and abs(args.fps - 30.0) <= 0.01:
            args.cond_fps = 25.0
    elif args.length is None:
        args.length = 241
    if args.length < 9 or (args.length - 1) % 8 != 0:
        ap.error(f"--length must be 8n+1 (e.g. 241, 289, 313); got {args.length}")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
    import continuity as cont  # noqa: E402
    from episode_standards import validate_production_frame  # noqa: E402
    c_shot = None
    c_bible = None
    if args.continuity_spec:
        c_spec, c_bible, _ = cont.load_checked_spec(args.continuity_spec)
        key = args.shot or args.image.stem
        c_shot = next((s for s in c_spec.get("shots", []) if s.get("key") == key), None)
        if c_shot is None:
            ap.error(f"shot '{key}' not found in {args.continuity_spec}")
    from camera_review import bind_approved_moves, camera_design_issues, view_direction
    from episode_standards import find_package_handoff_for_image, load_verified_handoff
    raw_span = (
        (c_shot.get("acting_span") or (c_shot.get("storyboard") or {}).get("acting_span"))
        if isinstance(c_shot, dict) else None
    )
    planned_span = raw_span.strip().lower() if isinstance(raw_span, str) and raw_span.strip() else None
    if args.acting_span == "auto":
        eff_acting_span = planned_span
        if eff_acting_span not in ACTING_STRENGTH_PRESETS:
            eff_acting_span = None
    elif args.acting_span == "none":
        eff_acting_span = None
    else:
        eff_acting_span = args.acting_span
    args.strength, args.end_strength = resolve_acting_strengths(
        eff_acting_span,
        strength=args.strength,
        end_strength=args.end_strength,
    )
    use_compact_cont = (
        True if args.compact_continuity
        else False if args.full_continuity
        else (eff_acting_span in COMPACT_CONTINUITY_SPANS)
    )
    if args.continuity_spec and c_shot is not None:
        key = args.shot or args.image.stem
        if cont.uses_continuity(c_shot, c_bible):
            clause = cont.i2v_clause_compact(c_shot, c_bible) if use_compact_cont else cont.i2v_clause(c_shot, c_bible)
            args.prompt = f"{args.prompt.rstrip('. ')}. {clause}"
        else:
            print(f"[ltx-i2v] WARNING: shot '{key}' has no continuity bible entry; prompt left unchanged", file=sys.stderr)
    frame_meta = {}
    if not args.print_prompt or args.image.exists() or args.preprocess_handoff is not None:
        inferred_side = None if args.side == "auto" else args.side
        if inferred_side is None and args.image.stem.lower() in ("first", "last"):
            inferred_side = args.image.stem.lower()
        try:
            frame_meta = validate_production_frame(
                args.image,
                handoff=args.preprocess_handoff,
                shot_key=args.shot,
                side=inferred_side,
                is_finale=args.finale_plate,
            )
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
    end_meta = {}
    source = frame_meta.get("handoff")
    source_key = Path(frame_meta["matched_handoff_file"]).parent.name if source else args.shot
    if args.end_image is not None and (not args.print_prompt or args.end_image.exists() or source):
        try:
            if source and Path(frame_meta["matched_handoff_file"]).stem != "first":
                raise ValueError("A paired preprocessing input must start with the approved first frame")
            discovered = find_package_handoff_for_image(args.end_image)
            if source and discovered and Path(source).resolve() != discovered.resolve():
                raise ValueError("Both endpoints must come from the same preprocessing handoff")
            end_meta = validate_production_frame(
                args.end_image,
                handoff=source or args.preprocess_handoff,
                shot_key=source_key,
                side="last",
                is_finale=args.finale_plate,
            )
        except (ValueError, OSError) as exc:
            ap.error(f"--end-image: {exc}")
    # A continuation may use a locally extracted first frame but an approved final guide.
    if not source and end_meta.get("handoff"):
        frame_meta = end_meta
    view = {"keyframe": args.shot or args.image.stem}
    if args.planned_view is not None:
        view["camera_move"] = args.planned_view
    try:
        declared_view = c_shot.get("camera_move") if c_shot else None
        if isinstance(declared_view, str) and declared_view.strip():
            bind_approved_moves([view], {view["keyframe"]: declared_view.strip().lower()})
        if frame_meta.get("handoff"):
            handoff = load_verified_handoff(frame_meta["handoff"])
            view["keyframe"] = Path(frame_meta["matched_handoff_file"]).parent.name
            bind_approved_moves([view], handoff.get("visual", {}).get("camera_moves", {}))
            if "camera_move" not in view and any(view["keyframe"] in seq[:-1] for seq in handoff["orders"].values()):
                raise ValueError("Recover the shot's --planned-view from the confirmed storyboard first")
        else:
            bind_approved_moves([view], {})
    except ValueError as exc:
        ap.error(str(exc))
    move = view.get("camera_move")
    if c_shot and not args.finale_plate:
        design = c_shot
        if "camera_move" not in c_shot and move:
            # Legacy continuity specs predate the view field. Recover only from the
            # explicit storyboard choice or verified handoff; never replace written values.
            design = {**c_shot, "camera_move": move}
            lock_delta = "deliberate_hold" if planned_span == "deliberate_hold" or c_shot.get("hold_reason") else "same_frame_acting"
            design.setdefault("endpoint_delta_type", lock_delta if move == "locked_still" else "camera_progression")
        if issues := camera_design_issues(design):
            ap.error(issues[0])
    locked_pose = "wide_pose" in (planned_span, eff_acting_span)
    if locked_pose:
        requested_move = "--camera-move" if args.camera_move else explicit_camera_motion(args.prompt)
        if requested_move:
            ap.error(f"wide_pose requires a locked camera; remove {requested_move!r} or put the move in another shot")
        if not args.prompt.startswith(_WIDE_POSE_LOCK):
            args.prompt = f"{_WIDE_POSE_LOCK} {args.prompt}"
    if locked_pose and move not in (None, "locked_still"):
        ap.error("wide_pose requires a locked camera")
    if move == "locked_still" and args.camera_move:
        ap.error("locked_still conflicts with a moving camera instruction")
    if (move or locked_pose) and (conflict := camera_conflict(move or "locked_still", args.prompt)):
        ap.error(f"{move or 'locked_still'} conflicts with {conflict!r}; keep the approved camera direction")
    if move and not locked_pose and not args.prompt.startswith(view_direction(move)):
        args.prompt = f"{view_direction(move)} {args.prompt}"
    camera_move = (move != "locked_still" if move else
                   not locked_pose and (args.camera_move or has_camera_move_intent(args.prompt)))
    label = args.shot or args.image.stem
    issues = (
        cont.footwear_issues(label, args.prompt)
        + cont.eerie_imagery_issues(label, args.prompt)
        + cont.eye_style_issues(label, args.prompt)
        + cont.blank_paper_issues(label, args.prompt)
    )
    if issues:
        ap.error(issues[0])
    prompt_warnings = analyze_motion_prompt(
        args.prompt,
        camera_move=camera_move,
        end_image=(args.end_image is not None),
        acting_span=eff_acting_span,
        end_strength=args.end_strength,
    )
    for w in prompt_warnings:
        print(f"[ltx-i2v] WARNING: {w}", file=sys.stderr)
    if args.print_prompt:
        print(args.prompt)
        return 0
    tokens_path = Path(__file__).resolve().parents[2] / "shared" / "config" / "brand-tokens.json"
    supported_fps = [30.0, 24.0]
    try:
        vt = json.loads(tokens_path.read_text(encoding="utf-8")).get("video") or {}
        supported_fps = [float(x) for x in (vt.get("supported_fps") or [vt.get("fps", 30)])]
    except (OSError, ValueError, TypeError):
        pass
    if not any(abs(args.fps - sf) <= 0.01 for sf in supported_fps):
        allowed_str = "/".join(f"{sf:g}" for sf in supported_fps)
        print(f"[ltx-i2v] WARNING: --fps {args.fps:g} is outside supported master rates ({allowed_str} fps); "
              f"build_episode_master.py will reject this clip unless allow_fps_conversion=true (legacy, causes judder)",
              file=sys.stderr)
    elif abs(args.fps - 30.0) > 0.01:
        print(f"[ltx-i2v] INFO: --fps {args.fps:g} selected; ensure both episode manifests set \"fps\": {int(round(args.fps))} "
              f"for native {args.fps:g} fps end-to-end builds.", file=sys.stderr)

    if compute is None or aipipe_config is None:
        raise SystemExit(
            "Missing `aipipe` package for ComfyUI GPU dispatch; set POETRY_AIPIPE_ROOT / AIPIPE_ROOT "
            "or add ai-pipeline to PYTHONPATH."
        )
    t0 = time.time()
    cfg = aipipe_config.load()

    # Probe with conservative dimensions first, then scale up to native 960x544 on high-VRAM Colab if auto
    probe_w = args.width or 768
    probe_h = args.height or 448

    if args.colab_url:
        # Direct multi-worker Colab target (enables parallel Colab GPU sessions without clobbering colab-node.local.json)
        from aipipe.comfy import Comfy  # noqa: E402
        comfy = Comfy(args.colab_url.rstrip("/"), auth_token=(args.colab_token or None))
        stats = comfy.stats(timeout=20.0)
        info = comfy.object_info()
        dev = (stats.get("devices") or [{}])[0]
        vram_gb = round((dev.get("vram_total") or 0) / (1024**3), 1)
        models_cfg = cfg.get("models") or {}
        if args.model == "ltx2.3" or (args.model == "auto" and vram_gb >= 36.0 and "ltx2_3" in models_cfg):
            variant_id, models = "ltx2.3", models_cfg["ltx2_3"]
        else:
            variant_id, models = "ltx2", models_cfg["ltx2"]
        # Validate chosen model exists on this worker, fallback to ltx2 if auto
        try:
            ckpts = info.get("CheckpointLoaderSimple", {}).get("input", {}).get("required", {}).get("ckpt_name", [[]])[0]
            if variant_id == "ltx2.3" and models["ckpt"] not in ckpts and args.model == "auto":
                variant_id, models = "ltx2", models_cfg["ltx2"]
        except Exception:
            pass
        class _DirectResolved:
            is_remote = True
            vram_total_gb = vram_gb
            def __init__(self, c, i, url, d, v):
                self.comfy = c; self.info = i; self._url = url; self._dev = d; self._v = v
            def meta(self):
                return {"requested": "colab_direct", "selected": "colab_direct", "is_remote": True, "endpoint": self._url, "gpu": self._dev.get("name"), "vram_total_gb": self._v}
        resolved = _DirectResolved(comfy, info, args.colab_url.rstrip("/"), dev, vram_gb)
    else:
        variant_id, models, resolved = resolve_ltx_i2v(
            cfg,
            requested_model=args.model,
            node=args.node,
            prompt=args.prompt,
            width=probe_w,
            height=probe_h,
            length=args.length,
            fps=args.fps,
            seed=args.seed,
            strength=args.strength,
            img_compression=args.img_compression,
            upscale=not args.no_upscale,
            end_image_ref=("<uploaded_end>" if args.end_image is not None else None),
            end_strength=args.end_strength,
            camera_move=camera_move,
        )

    # Auto native-1080p base resolution on high-VRAM Colab GPUs (96GB G4 / 80GB H100 / A100)
    if args.width == 0 or args.height == 0:
        if resolved.is_remote and (resolved.vram_total_gb or 0) >= 36.0:
            gen_w, gen_h = 960, 544
        else:
            gen_w, gen_h = 768, 448
    else:
        gen_w, gen_h = args.width, args.height

    vram_warnings = analyze_local_vram_risk(
        is_remote=bool(resolved.is_remote),
        vram_gb=resolved.vram_total_gb,
        length=args.length,
        upscale=not args.no_upscale,
    )
    for vw in vram_warnings:
        print(f"[ltx-i2v] WARNING: {vw}", file=sys.stderr)

    comfy = resolved.comfy
    up_meta = comfy.upload(args.image, subfolder="poetry", overwrite=True)
    sub = up_meta.get("subfolder") or ""
    up_ref = f"{sub}/{up_meta['name']}" if sub else up_meta["name"]
    end_ref = None
    if args.end_image is not None:
        end_meta = comfy.upload(args.end_image, subfolder="poetry", overwrite=True)
        esub = end_meta.get("subfolder") or ""
        end_ref = f"{esub}/{end_meta['name']}" if esub else end_meta["name"]

    eff_temporal_size = resolve_temporal_size(
        args.length,
        args.temporal_size,
        vram_gb=float(resolved.vram_total_gb or (80.0 if resolved.is_remote else 16.0)),
    )
    raw_graph = build_ltx2_i2v_graph(
        models,
        up_ref,
        args.prompt,
        width=gen_w,
        height=gen_h,
        length=args.length,
        fps=args.fps,
        cond_fps=(args.cond_fps if args.cond_fps > 0 else None),
        sampler_name=args.sampler,
        seed=args.seed,
        strength=args.strength,
        end_image_ref=end_ref,
        end_strength=args.end_strength,
        camera_move=camera_move,
        img_compression=args.img_compression,
        temporal_size=eff_temporal_size,
        temporal_overlap=args.temporal_overlap,
        upscale=not args.no_upscale,
        prefix=f"poetry/{args.output.stem}",
    )
    graph = compute.adapt_graph_for_info(raw_graph, resolved.info)

    prompt_id = comfy.submit(graph)
    entry = comfy.wait(prompt_id, timeout=args.timeout, interval=3.0)

    raw_out = args.output.with_name(args.output.stem + "_raw.mp4")
    with tempfile.TemporaryDirectory(prefix="poetry_ltx_dl_") as td:
        saved = comfy.download(
            entry,
            td,
            local_output_root=None if resolved.is_remote else cfg.get("comfy_output_dir"),
            match_prefix=f"poetry/{args.output.stem}",
            extensions=(".mp4",),
        )
        if not saved:
            raise RuntimeError(f"No video output returned by ComfyUI for prompt {prompt_id}")
        raw_out.parent.mkdir(parents=True, exist_ok=True)
        raw_out.write_bytes(saved[0].read_bytes())

    normalize_1080p(raw_out, args.output, fps=int(round(args.fps)))

    try:
        comfy._request("/free", {"unload_models": bool(args.unload), "free_memory": True})
    except Exception:
        pass

    elapsed = round(time.time() - t0, 2)
    eff_cond_fps = args.cond_fps if args.cond_fps > 0 else args.fps
    eff_sampler = args.sampler if args.sampler != "auto" else "euler"
    print(json.dumps({
        "status": "ok",
        "node": resolved.meta(),
        "model_variant": variant_id,
        "base_res": [gen_w, gen_h],
        "upscaled": not args.no_upscale,
        "output": str(args.output),
        "raw": str(raw_out),
        "elapsed_s": elapsed,
        "frames": args.length,
        "fps": args.fps,
        "cond_fps": eff_cond_fps,
        "sampler": eff_sampler,
        "temporal_size": eff_temporal_size,
        "acting_span": eff_acting_span,
        "strength": args.strength,
        "end_image": str(args.end_image) if args.end_image is not None else None,
        "end_strength": args.end_strength if args.end_image is not None else None,
        "compact_continuity": use_compact_cont,
        "camera_move": camera_move,
        "planned_view": move,
        "local_draft": bool(args.local_draft),
        "prompt_warnings": prompt_warnings,
        "vram_warnings": vram_warnings,
        "prompt": args.prompt,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
