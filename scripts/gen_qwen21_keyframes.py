#!/usr/bin/env python3
"""Dual-Reference Face-Locked 2K Keyframe Generator via Qwen-Image-2.1 (ComfyUI).

Profiles:
  - colab_highspec (DEFAULT for Colab Pro+ G4 96GB / H100 / A100):
      * Full uncompressed BF16 UNet: qwen_image_2.1_bf16.safetensors
      * Full uncompressed BF16 Vision-Language Encoder: qwen3vl_8b_bf16.safetensors
      * Full BF16 VAE: qwen_image_2.1_vae_bf16.safetensors
      * Native 2K resolution=1536 (2048x1152 for 16:9), steps=36, lossless GPU KV cache!
  - local_16gb (Offline local 16GB VRAM GPU fallback):
      * Quantized GGUF UNet: qwen-image-2.1-UC-Q6_K.gguf (UnetLoaderGGUF)
      * INT8 Encoder: qwen3vl_8b_int8_convrot.safetensors
      * resolution=1024 (1376x768 -> Lanczos 1920x1080), steps=24, int8 KV cache.

Strictly enforces Cross-Shot Face Lock:
  - Character shots attach BOTH image_1 (character-free Style Anchor) AND image_2 (3-view Character Sheet).
  - Pure landscape shots ("use_char": false) attach ONLY image_1 so no stray figure intrudes.
  - "char_sheet" may be omitted from the spec only when every shot is scenic, e.g. while generating the
    character sheet itself from the style anchor; any use_char=true shot without a sheet aborts.
Spec schema: assets/keyframes-spec-template.json
"""
from __future__ import annotations

import argparse
import io
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from PIL import Image


PROFILES = {
    "colab_highspec": {
        "unet_loader": "UNETLoader",
        "unet_name": "qwen_image_2.1_bf16.safetensors",
        "clip_name": "qwen3vl_8b_bf16.safetensors",
        "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        "resolution": 1536,
        "steps": 36,
        "cfg": 1.0,
        "cache_device": "gpu",
        "cache_dtype": "default",
    },
    "local_16gb": {
        "unet_loader": "UnetLoaderGGUF",
        "unet_name": "qwen-image-2.1-UC-Q6_K.gguf",
        "clip_name": "qwen3vl_8b_int8_convrot.safetensors",
        "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        "resolution": 1024,
        "steps": 24,
        "cfg": 1.0,
        "cache_device": "auto",
        "cache_dtype": "int8",
    },
}


def _headers(token: str | None) -> dict[str, str]:
    h = {"User-Agent": "poetry-qwen21/2.1"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def upload_image(base_url: str, token: str | None, path: Path, upload_name: str) -> str:
    boundary = f"----ComfyBoundary{uuid.uuid4().hex}"
    ctype = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    data = path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{upload_name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode("utf-8") + data + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue'
        f"\r\n--{boundary}--\r\n"
    ).encode("utf-8")
    hdrs = _headers(token)
    hdrs["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    req = urllib.request.Request(f"{base_url.rstrip('/')}/upload/image", data=body, headers=hdrs, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["name"]


def build_graph(
    prof: dict,
    prompt: str,
    style_up: str,
    char_up: str | None,
    *,
    seed: int,
    steps: int,
    cfg: float,
    resolution: int,
    prefix: str,
    negative: str,
) -> dict:
    if prof["unet_loader"] == "UNETLoader":
        unet_node = {"class_type": "UNETLoader", "inputs": {"unet_name": prof["unet_name"], "weight_dtype": "default"}}
    else:
        unet_node = {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": prof["unet_name"]}}

    enc_inputs = {
        "clip": ["2", 0],
        "vae": ["4", 0],
        "prompt": prompt,
        "negative_prompt": negative,
        "resolution": resolution,
        "images.image_1": ["10", 0],
    }
    graph: dict = {
        "1": unet_node,
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": prof["clip_name"], "type": "qwen_image", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": prof["vae_name"]}},
        "10": {"class_type": "LoadImage", "inputs": {"image": style_up}},
        "15": {
            "class_type": "QwenImage21Cache",
            "inputs": {"model": ["1", 0], "device": prof["cache_device"], "dtype": prof["cache_dtype"]},
        },
        "3": {"class_type": "TextEncodeQwenImage21", "inputs": enc_inputs},
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["15", 0],
                "positive": ["3", 0],
                "negative": ["3", 1],
                "latent_image": ["3", 2],
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["4", 0]}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": prefix}},
    }
    if char_up:
        graph["11"] = {"class_type": "LoadImage", "inputs": {"image": char_up}}
        enc_inputs["images.image_2"] = ["11", 0]
    return graph


def run_prompt(base_url: str, token: str | None, graph: dict, timeout: int = 420) -> bytes:
    url = base_url.rstrip("/")
    hdrs = _headers(token)
    hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{url}/prompt", data=json.dumps({"prompt": graph}).encode("utf-8"), headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            pid = json.loads(r.read())["prompt_id"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"ComfyUI /prompt HTTP {e.code}: {e.read().decode('utf-8', 'replace')}") from None

    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(2.0)
        hreq = urllib.request.Request(f"{url}/history/{pid}", headers=_headers(token))
        try:
            with urllib.request.urlopen(hreq, timeout=20) as r:
                hist = json.loads(r.read())
        except Exception:
            continue
        if pid in hist:
            entry = hist[pid]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(status, ensure_ascii=False)}")
            for node_out in entry.get("outputs", {}).values():
                imgs = node_out.get("images") or []
                if imgs:
                    im = imgs[0]
                    qs = urllib.parse.urlencode({
                        "filename": im["filename"],
                        "subfolder": im.get("subfolder", ""),
                        "type": im.get("type", "output"),
                    })
                    vreq = urllib.request.Request(f"{url}/view?{qs}", headers=_headers(token))
                    with urllib.request.urlopen(vreq, timeout=60) as ir:
                        return ir.read()
            raise RuntimeError(f"No output image in history for {pid}")
    raise TimeoutError(f"Timed out waiting for {pid}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True, type=Path, help="JSON spec with style_anchor, char_sheet, out_dir, shots[]")
    ap.add_argument("--profile", choices=list(PROFILES.keys()), default="colab_highspec")
    ap.add_argument("--url", default=os.environ.get("AIPIPE_COMFY_URL", "http://127.0.0.1:8190"))
    ap.add_argument("--token", default=os.environ.get("AIPIPE_COMFY_TOKEN"))
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--resolution", type=int, default=None)
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--cfg", type=float, default=None)
    ap.add_argument("--seed-offset", type=int, default=0)
    args = ap.parse_args()

    prof = dict(PROFILES[args.profile])
    res = args.resolution or prof["resolution"]
    steps = args.steps or prof["steps"]
    cfg = args.cfg if args.cfg is not None else prof["cfg"]

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    out_dir = Path(spec["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    style_anchor = Path(spec["style_anchor"])
    char_sheet = Path(spec["char_sheet"]) if spec.get("char_sheet") else None
    negative = spec.get(
        "negative_prompt",
        "text, watermark, signature, logo, 2d flat cartoon, heavy dark shadows, neon teal orange, "
        "greasy shiny plastic skin, photorealistic real human photography, deformed hands, extra limbs",
    )

    shots = [s for s in spec["shots"] if not args.only or s["key"] in args.only]

    def wants_char(shot: dict) -> bool:
        # Default: character shots when a char sheet exists; scenic shots must set "use_char": false explicitly.
        return bool(shot.get("use_char", char_sheet is not None))

    need_char = any(wants_char(s) for s in shots)
    if need_char and char_sheet is None:
        bad = [s["key"] for s in shots if wants_char(s)]
        raise SystemExit(f"Shots {bad} request use_char=true but spec has no char_sheet (text-only character shots are banned).")

    tmp_dir = out_dir.parent / "_qwen21_refs"
    tmp_dir.mkdir(exist_ok=True)
    style_ref = tmp_dir / "ref_style_anchor.jpg"
    char_ref = tmp_dir / "ref_char_sheet.jpg"
    refs = [(style_anchor, style_ref)] + ([(char_sheet, char_ref)] if need_char else [])
    for src, dst in refs:
        im = Image.open(src).convert("RGB")
        im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        im.save(dst, quality=96)

    style_up = upload_image(args.url, args.token, style_ref, "poetry_ref_style_anchor.jpg")
    char_up = upload_image(args.url, args.token, char_ref, "poetry_ref_char_sheet.jpg") if need_char else None
    print(f"[{args.profile}] Uploaded refs to {args.url}: image_1={style_up}, image_2={char_up}", flush=True)

    for idx, s in enumerate(shots, 1):
        t0 = time.time()
        use_char = wants_char(s)
        print(f"[{idx}/{len(shots)}] {s['key']} (use_char={use_char}, res={res}, steps={steps}, cfg={cfg}) ...", flush=True)
        g = build_graph(
            prof,
            s["prompt"],
            style_up,
            char_up if use_char else None,
            seed=int(s.get("seed", 108200 + idx)) + args.seed_offset,
            steps=steps,
            cfg=cfg,
            resolution=res,
            prefix=f"poetry_qwen21/{s['key']}",
            negative=negative,
        )
        raw_png = run_prompt(args.url, args.token, g)
        im = Image.open(io.BytesIO(raw_png)).convert("RGB")
        # Keep >= 1920x1080 native 2K crispness (ensure clean exact 16:9 >= 1920x1080)
        if im.width < 1920 or im.height < 1080:
            # Upscale preserving aspect ratio (cover), then center-crop to exact 1920x1080 (never stretch faces)
            scale = max(1920 / im.width, 1080 / im.height)
            im = im.resize((round(im.width * scale), round(im.height * scale)), Image.Resampling.LANCZOS)
            left, top = (im.width - 1920) // 2, (im.height - 1080) // 2
            im = im.crop((left, top, left + 1920, top + 1080))
        out_path = out_dir / f"{s['key']}.jpg"
        im.save(out_path, quality=96, subsampling=0)
        print(f"  -> SAVED {out_path.name} ({im.size[0]}x{im.size[1]}, {out_path.stat().st_size//1024} KB) in {time.time()-t0:.1f}s", flush=True)
        # Clear ComfyUI VRAM cache between shots to prevent fragmentation spill on 16GB cards
        try:
            freq = urllib.request.Request(
                f"{args.url.rstrip('/')}/free",
                data=json.dumps({"unload_models": False, "free_memory": True}).encode("utf-8"),
                headers={**_headers(args.token), "Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(freq, timeout=10).read()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
