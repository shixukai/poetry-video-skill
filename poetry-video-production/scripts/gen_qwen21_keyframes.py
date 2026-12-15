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

Cross-Shot Continuity Lock (spec "continuity_bible", see shared/references/continuity-bible.md):
  - Shots declare scene / items / char_state by id; the prompt gets byte-identical locked descriptions of the
    set, costume, props and vehicles, and persistent costume pieces / carried props are auto-included.
  - References grow per shot: style anchor, character sheet(s), the APPROVED scene master (coverage shots),
    the object sheet, optional ref_shots; derive=true re-frames the scene master itself as image_1.
  - Scene masters are generated first; coverage shots abort if their master keyframe does not exist yet.
  - The bible is linted before any GPU work (--skip-lint to bypass), and every final prompt + reference list
    is written to <out_dir>/keyframe_prompts.json for audit and I2V reuse.
Spec schema: shared/assets/keyframes-spec-template.json, shared/assets/continuity-bible-template.json
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import mimetypes
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
import channel_storage  # noqa: E402
import continuity as cont  # noqa: E402
from acting_plan import acting_design_issues, direct_still_pose, edition_shot_keys  # noqa: E402
from episode_standards import BRAND, hash_file as sha256_file  # noqa: E402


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
    ref_uploads: list[str],
    *,
    seed: int,
    steps: int,
    cfg: float,
    resolution: int,
    prefix: str,
    negative: str,
) -> dict:
    """ref_uploads[0] becomes images.image_1 (it also fixes the output size), then image_2, image_3, ..."""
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
    }
    graph: dict = {
        "1": unet_node,
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": prof["clip_name"], "type": "qwen_image", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": prof["vae_name"]}},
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
    for i, up in enumerate(ref_uploads, 1):
        node_id = str(100 + i)
        graph[node_id] = {"class_type": "LoadImage", "inputs": {"image": up}}
        enc_inputs[f"images.image_{i}"] = [node_id, 0]
    return graph


def make_board(paths: list[Path], out: Path, height: int = 1152) -> Path:
    """Tile several references left->right into one image (used only when refs exceed --max-refs)."""
    ims = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        ims.append(im.resize((max(1, round(im.width * height / im.height)), height), Image.Resampling.LANCZOS))
    gap = 16
    board = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), height), (236, 232, 222))
    x = 0
    for im in ims:
        board.paste(im, (x, 0))
        x += im.width + gap
    board.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    board.save(out, quality=95)
    return out


def fit_refs(refs: list[tuple[Path, str]], max_refs: int, tmp_dir: Path, tag: str) -> list[tuple[Path, str]]:
    if len(refs) <= max_refs:
        return refs
    keep, extra = refs[: max_refs - 1], refs[max_refs - 1:]
    board = make_board([p for p, _ in extra], tmp_dir / f"board_{tag}.jpg")
    role = "a reference board combining, left to right: " + " | ".join(r for _, r in extra)
    return keep + [(board, role)]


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


def preprocessing_episode(spec_path: Path) -> Path | None:
    path = spec_path.resolve()
    for parent in path.parents:
        project = parent / "preprocess.json"
        if project.is_file():
            registered = cont.load_json(project).get("keyframes_spec")
            if registered and (parent / registered).resolve() == path:
                return parent
    return None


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
    ap.add_argument("--max-refs", type=int, default=6,
                    help="Max reference slots per shot (TextEncodeQwenImage21 accepts 16); extras are tiled into one board")
    phase = ap.add_mutually_exclusive_group()
    phase.add_argument("--masters-only", action="store_true", help="Generate scene masters for approval")
    phase.add_argument("--coverage-only", action="store_true",
                       help="Generate coverage shots using the existing scene masters and sheets")
    ap.add_argument("--skip-lint", action="store_true", help="Do not abort on continuity-bible lint issues")
    ap.add_argument("--dry-run", action="store_true",
                    help="Print the final prompts and reference plan without contacting ComfyUI")
    args = ap.parse_args()

    prof = dict(PROFILES[args.profile])
    res = args.resolution or prof["resolution"]
    steps = args.steps or prof["steps"]
    cfg = args.cfg if args.cfg is not None else prof["cfg"]

    spec, bible, bible_path = cont.load_checked_spec(args.spec)
    if args.coverage_only and bible is None:
        ap.error("--coverage-only needs a continuity_bible to identify the scene masters")
    episode = preprocessing_episode(args.spec)
    base = args.spec.parent if episode else Path.cwd()
    out_dir = base / spec["out_dir"]
    style_anchor = base / spec["style_anchor"]
    char_style_anchor = cont.resolve_path(args.spec.parent, spec.get("char_style_anchor"))
    char_style_anchor_female = cont.resolve_path(args.spec.parent, spec.get("char_style_anchor_female"))
    char_sheet = cont.resolve_path(base, spec.get("char_sheet"))
    negative = spec.get(
        "negative_prompt",
        "floating UI text overlay, subtitles, captions, watermark, corner logo, 2d flat cartoon, heavy dark shadows, neon teal orange, "
        "greasy shiny plastic skin, photorealistic real human photography, deformed hands, extra limbs",
    )

    if bible is not None:
        report = cont.lint(spec, bible, bible_path=bible_path, spec_path=args.spec)
        for w in report["warnings"]:
            print(f"[continuity warn] {w}", flush=True)
        if report["issues"]:
            msg = "\n  ".join(report["issues"])
            if not args.skip_lint:
                raise SystemExit(f"Continuity bible lint failed (fix the bible/spec or pass --skip-lint):\n  {msg}")
            print(f"[continuity] lint issues ignored (--skip-lint):\n  {msg}", flush=True)
    elif any(s.get("use_char") or s.get("scene") or s.get("items") for s in spec["shots"]):
        print("[continuity warn] spec has no continuity_bible: props, vehicles, costumes and sets are free-drawn "
              "per shot and will drift at cuts (see shared/references/continuity-bible.md)", flush=True)

    orig_index = {s["key"]: i for i, s in enumerate(spec["shots"], 1)}
    shots = [s for s in spec["shots"] if not args.only or s["key"] in args.only]
    masters = set()
    if bible is not None:
        masters = {sc.get("master") for sc in (bible.get("scenes") or {}).values() if sc.get("master")}
        if args.masters_only:
            shots = [s for s in shots if s["key"] in masters]
        # Bootstrap sheets (continuity=false) first, then scene masters, then coverage shots, so every
        # shot in the same run can reference what it depends on.
        boot = [s for s in shots if not cont.uses_continuity(s, bible)]
        rest = [s for s in shots if cont.uses_continuity(s, bible)]
        coverage = [s for s in rest if s["key"] not in masters]
        shots = coverage if args.coverage_only else boot + [s for s in rest if s["key"] in masters] + coverage

    # Check the selected work only, before writing a board or submitting any part of the batch.
    blocked = {s["key"]: issues for s in shots if (issues := acting_design_issues(s))}
    if episode and any(s.get("use_char") or s["key"] in blocked for s in shots):
        edits = cont.load_json(episode / "preprocess.json").get("editions", {})
        body, closing = edition_shot_keys(cont.load_json(episode / cfg["manifest"]) for cfg in edits.values())
        finales = closing - body
    else:
        finales = {s["key"] for s in shots if s.get("background_plates")}
    acting_issues = [issue for key, issues in blocked.items() if key not in finales for issue in issues]
    if acting_issues:
        ap.error(" | ".join(acting_issues))
    character_shots = [s for s in shots if s.get("use_char") or s.get("use_char_style_anchor")]
    if character_shots and (not char_style_anchor or (not args.dry_run and not char_style_anchor.is_file())):
        ap.error("Character images require char_style_anchor from an approved Guofeng animation character reference.")
    channel_anchors = channel_storage.resolve_channel_anchors()
    rejected_anchors = channel_anchors["rejected_legacy_hashes"]
    reject_board = channel_anchors.get("review_reject_board")
    reject_board_hash = sha256_file(reject_board) if (reject_board and reject_board.is_file()) else None
    min_char_w = int((BRAND.get("character_consistency") or {}).get("min_char_anchor_width_px", 1024))
    for label, candidate, require_min_w in (
        ("style_anchor", style_anchor, False),
        ("char_style_anchor", char_style_anchor, True),
        ("char_style_anchor_female", char_style_anchor_female, True),
    ):
        if candidate and candidate.is_file():
            digest = sha256_file(candidate)
            hit = rejected_anchors.get(digest)
            if hit:
                ap.error(f"{label} uses blacklisted legacy anchor '{hit['name']}': {hit['reason']}")
            if reject_board_hash and digest == reject_board_hash:
                ap.error(f"{label} uses the review-only rejection board as a generation reference.")
            if require_min_w and not args.dry_run:
                with Image.open(candidate) as anchor_im:
                    aw, ah = anchor_im.size
                if aw < min_char_w:
                    ap.error(
                        f"{label} is too small ({aw}x{ah}); minimum width is {min_char_w} px. "
                        "Use the authoritative high-res anchor from _channel_anchors/."
                    )
    # Only the selected scene-lit pilot and bootstrap sheets may be made before this preprocessing gate.
    batch = any(s.get("continuity", True) and s["key"] != spec.get("character_style_sample") for s in character_shots)
    if episode and batch and not args.dry_run:
        checker = Path(__file__).resolve().parents[2] / "poetry-video-preprocessing/scripts/preprocess.py"
        checked = subprocess.run([sys.executable, "-B", "-X", "utf8", str(checker),
                                  "character-style", str(episode), "--check"], capture_output=True, encoding="utf-8")
        if checked.returncode:
            ap.error(checked.stdout.strip() or checked.stderr.strip())
        if json.loads(checked.stdout)["status"] != "passed":
            ap.error("An occupied batch requires a reviewed character pilot.")

    def plan(shot: dict) -> tuple[str, list[tuple[Path, str]]]:
        if cont.uses_continuity(shot, bible):
            refs = cont.shot_reference_plan(shot, bible, bible_path, style_anchor=style_anchor,
                                            spec_char_sheet=char_sheet, keyframes_dir=out_dir,
                                            char_style_anchor=char_style_anchor,
                                            char_style_anchor_female=char_style_anchor_female)
            refs = fit_refs(refs, max(2, args.max_refs), tmp_dir, shot["key"])
            return cont.compose_keyframe_prompt(shot, bible, [r for _, r in refs]), refs
        # On character sheet bootstraps (use_char_style_anchor without an existing sheet), put
        # char_style_anchor FIRST as image_1 so stylized 3D animated sculpting dominates over scenery.
        prompt_text = shot["prompt"]
        if shot.get("use_char_style_anchor") and not shot["use_char"]:
            want_female = (
                str(shot.get("gender") or "").strip().casefold() in {"female", "woman", "f", "女", "女性"}
                or bool(bible and shot.get("character") and cont.is_female_character(shot["character"], bible))
            )
            boot_anchor = (
                char_style_anchor_female
                if (want_female and char_style_anchor_female and (args.dry_run or char_style_anchor_female.is_file()))
                else char_style_anchor
            )
            refs = [
                (
                    boot_anchor,
                    "the channel's stylized 3D animated character sculpting benchmark - 3D RENDERING SHADER & PROPORTION "
                    "STYLE ONLY (UNRELATED PERSON - NEVER COPY THIS PERSON'S FACE, JAW, EYES, BROWS, NOSE, BEARD OR AGE): "
                    "match ONLY its 5.5-6.4 head animated craft, simplified smooth 3D facial planes, large open clearly rounded "
                    "expressive animated eyes with sculpted eyelids and centered dark irises, grouped solid hair/beard locks and matte porcelain-clay "
                    "shading; sculpt a completely distinct, unrelated individual's face, bone structure, age, dynasty "
                    "garments, hairstyle, headwear and accessories",
                ),
                (style_anchor, "the film's soft ambient lighting and color-harmony reference only (never override character sculpting)"),
            ]
            prompt_text = f"{cont.animated_character_prompt(prompt_text).rstrip('. ')}. {cont.roles_sentence([r for _, r in refs])}"
            return prompt_text, refs
        refs = [(style_anchor, "the film's rendering style, lighting and lens reference")]
        if shot["use_char"]:
            if char_sheet is None:
                raise SystemExit(f"{shot['key']}: use_char=true but spec has no char_sheet (text-only character shots are banned).")
            refs.append((char_sheet, "the depicted person's PRIMARY facial identity, bone structure, age and costume"))
            refs.append((
                char_style_anchor,
                "the channel's stylized 3D animated character sculpting benchmark - 3D RENDERING SHADER STYLE ONLY "
                "(UNRELATED PERSON - NEVER COPY THIS PERSON'S FACE, JAW, EYES, BROWS, NOSE OR BEARD): match ONLY its "
                "5.5-6.4 head animated craft, simplified smooth 3D facial planes, large open clearly rounded expressive animated eyes "
                "with sculpted eyelids and centered dark irises, grouped solid hair/beard locks and matte porcelain-clay shading; preserve 100% "
                "of the depicted person's distinct face and costume from their character sheet",
            ))
            prompt_text = f"{cont.animated_character_prompt(prompt_text).rstrip('. ')}. {cont.roles_sentence([r for _, r in refs])}"
        return prompt_text, refs

    tmp_dir = out_dir.parent / "_qwen21_refs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)

    upload_cache: dict[str, str] = {}

    def upload_ref(path: Path) -> str:
        if not path.is_file():
            raise SystemExit(f"Reference image not found: {path} (generate and approve it first; scene masters "
                             f"must exist before their coverage shots: run --masters-only, review, then --coverage-only)")
        st = path.stat()
        digest = hashlib.sha1(f"{path.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:12]
        if digest not in upload_cache:
            dst = tmp_dir / f"ref_{digest}.jpg"
            im = Image.open(path).convert("RGB")
            im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            im.save(dst, quality=96)
            upload_cache[digest] = upload_image(args.url, args.token, dst, f"poetry_ref_{digest}.jpg")
        return upload_cache[digest]

    log_path = out_dir / "keyframe_prompts.json"
    log: dict = {}
    if log_path.is_file():
        try:
            log = json.loads(log_path.read_text(encoding="utf-8"))
        except Exception:
            log = {}

    for idx, s in enumerate(shots, 1):
        t0 = time.time()
        seed = int(s.get("seed", 108200 + orig_index[s["key"]])) + args.seed_offset
        prompt, refs = plan(s)
        if (s.get("use_char") and s.get("continuity") is not False
                and not s.get("reference_only") and s["key"] not in finales):
            prompt = direct_still_pose(prompt, s, "first")
        issues = (
            cont.footwear_issues(s["key"], prompt)
            + cont.character_style_issues(s["key"], prompt, character=bool(s.get("use_char") or s.get("use_char_style_anchor")))
            + cont.eerie_imagery_issues(s["key"], prompt)
            + cont.eye_style_issues(s["key"], prompt)
            + cont.blank_paper_issues(s["key"], prompt)
        )
        if issues:
            ap.error(issues[0])
        if args.dry_run:
            # Masters generated earlier in this same run will exist by the time coverage shots run.
            print(json.dumps({"key": s["key"], "seed": seed, "master": s["key"] in masters,
                              "refs": [f"image_{i}: {p}" for i, (p, _) in enumerate(refs, 1)],
                              "prompt": prompt}, ensure_ascii=False, indent=2), flush=True)
            continue
        ups = [upload_ref(p) for p, _ in refs]
        print(f"[{idx}/{len(shots)}] {s['key']} (use_char={s['use_char']}, refs={len(ups)}, res={res}, "
              f"steps={steps}, cfg={cfg}) ...", flush=True)
        g = build_graph(
            prof,
            prompt,
            ups,
            seed=seed,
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
        log[s["key"]] = {"seed": seed, "profile": args.profile, "prompt": prompt,
                         "refs": [str(p) for p, _ in refs], "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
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
