# Motion, Colab Pro+ Full-Precision High-Spec I2V, ZERO-LOOP Multi-Shot Coverage & Full-Poem Finale

## High-Spec Cloud Compute Policy (`colab_highspec_first` — Zero Browser, Zero reCAPTCHA, Full BF16/FP16)
- **Primary Compute (`G4 96GB RTX PRO 6000 Blackwell` preferred, fallback `H100 80GB` / `A100 80GB`):**
  - Provision via `$POETRY_COLAB_CLI` (`colab new -s poetry-g4 --gpu G4`), mount cached model weights from `$POETRY_COLAB_MODELS_DIR` (never hardcode personal/cross-project Drive paths!), expose ComfyUI with `--highvram`, and connect via `$POETRY_AIPIPE_ROOT/scripts/colab_node.py connect`.
  - **NEVER compromise to low-res / quantized local presets when running on 80–96 GB Colab GPUs!**
  - **Primary Flagship Video Engine (`LTX-2.3 22B Full BF16`):**
    - Weights: `checkpoints/ltx-2.3-22b-distilled-1.1.safetensors` + `latent_upscale_models/ltx-2.3-spatial-upscaler-x2-1.1.safetensors` + `text_encoders/gemma_3_12B_it_fp8_scaled.safetensors`.
    - **Locked Colab High-Spec Parameters (`scripts/gen_ltx2_i2v.py --node colab`):**
      - Stage-1 latent `960×544` → Stage-2 `2×` spatial latent upscaler → **native `1920×1088` 1080p**.
      - Length: **`193` frames (`8.04 s` @ `24 fps`)** (or `217` frames / `9.04 s` for Beat 1 opening curtain-raiser).
      - Conditioning: `strength = 0.95`, `img_compression = 18` (preserves ultra-crisp Light Chaser 3D animation textures & face details).
      - **CRITICAL NEGATIVE PROMPT RULE (`v2.1`):** NEVER put `"3d cgi"` in the negative prompt when animating Light Chaser 3D Guofeng keyframes!
  - **Co-Flagship High-Motion Video Engine (`Wan 2.2 I2V A14B Full FP16` / `HunyuanVideo 1.5 1080p SR FP16`):** no bundled client script — run these through your own ComfyUI workflow on the same Colab node, then feed the clips into the same stabilize/build pipeline.
    - Use **`Wan 2.2 I2V A14B Full FP16`** (`wan2.2_i2v_high_noise_14B_fp16` + `low_noise_14B_fp16` + `umt5_xxl_fp16`, `1280×720`, `121 f`, **`24–28` full un-distilled steps**, `cfg = 3.5` — NO 4-step LoRA shortcut on Colab) + optional `SeedVR2 7B Full FP16` 1080p polish whenever complex multi-person walking or wind-swept cloth physics needs Wan 2.2's extra motion coherence.
    - Or **`HunyuanVideo 1.5 720p FP16 I2V + Native 1080p SR Distilled FP16`** for long scenic tracking shots.
  - **Mandatory Shutdown Hygiene:** Maintain active heartbeats during batch runs and ALWAYS execute `colab stop -s <session>` immediately after downloading and visually inspecting all clips!

## IRON LAW — ZERO VIDEO LOOPING (`严禁画面循环 / 一镜不过十秒`)
- Every animated clip (`169–193 f @ 24 fps`, `7.04–8.04 s`) MUST play **strictly forward ONCE** (`max_stretch <= 1.42x`, single-shot screen duration `<= 10.5 s` for `193 f` / `<= 9.5 s` for `169 f`).
- **STRICTLY BANNED FOREVER:** forward `xfade` clip loops, reverse/ping-pong loops, duplicate clip reuse in the same episode, and freeze-frame tail holds (`> 0.15 s`). Both `stabilize_and_conform.py` and `build_episode_master.py` enforce a hard error on any violation!
- **Content-Driven Flexible Shot Planning (`按诗词篇幅与详细讲解动态分镜，严禁固定镜数一刀切`):** NEVER apply a one-size-fits-all shot count across short quatrains, regulated poems, Song ci, and long ballads! Determine total duration and scene count strictly from poem length, detailed appreciation depth, and genuine visual beats. When a detailed commentary beat exceeds a single forward clip (`> 10.5 s`), maintain ZERO-LOOP either by transitioning to genuine new imagery/camera scales (`宽景 → 意象特写 → 远景`) via `"beat": <N>` + optional `"weight"`, OR by **same-scene Last-Frame Continuation (`同场景尾帧续接` — continuing seamlessly from the exact last frame of the prior clip so the scene breathes without choppy cutaways or looping)**.
- **Dedicated Finale Shot:** Assign a dedicated serene scenic horizon shot (`"span": "finale"`) exclusively for the `6.8–7.0 s` Full-Poem Closing Showcase Card so the final narration shot NEVER loops under the closing poem!

## Mandatory Anti-Jitter Stabilization & Fluid 30fps Conform (`scripts/stabilize_and_conform.py`)
- **Pass 1 & 2 (`vidstab`):** `vidstabdetect=shakiness=5:accuracy=15` → `vidstabtransform=smoothing=16–30:optalgo=gauss:maxshift=36:maxangle=0.04:crop=black:zoom=1.5–3:optzoom=0:interpol=bicubic,unsharp=3:3:0.30:3:3:0.0` eliminates diffusion tremor while preserving crisp 3D film rendering.
- **Fluid Temporal Conforming:** Always resample to `30 fps` via `framerate=fps=30:interp_start=0:interp_end=255:scene=100` AFTER `setpts`, NEVER bare `fps=30` nearest-neighbor frame duplication.
- **Living Cinema Shots:** Every unique shot is animated from its locked Light Chaser 3D Guofeng keyframe, stabilized & fluid-conformed to `30 fps` CFR, and joined via `0.60–0.80 s` dissolves veiled by subtle HyperFrames mountain-mist sweeps.
- **Action-to-Verse Rule & Prompt Discipline (`CFG = 1.0`, Pure-Positive Anti-Token-Bleed):** Every I2V prompt MUST physically enact the spoken poetic line. NEVER mention words like `"text / calligraphy / title / seal / blank / margin"`, NEVER write literal physical hardware nouns like `"tripod"` or `"camera"`, AND **NEVER write negated visual nouns like `"no mist"`, `"no smoke"`, `"no clouds"`, `"no dust"`, or `"no sun orb"`** in positive LTX-2 prompts! Describe ONLY the gentle positive physical motion that should occur.
- **BANNED:** Static Ken-Burns slideshows; 2.5D cutout bouncing; ANY video looping/ping-pong/freeze-padding; unstabilized clips; bare `fps=30` pulldown.

## Mandatory Full-Poem Closing Showcase (`全诗/全词完整典藏尾页`)
- Reserve the final **`5.5–7.5 s`** of every episode (after the last narration line, over the tranquil horizon shot + lingering Guqin/Xiao tail) for a **Full-Poem Showcase Card**:
  - Soft translucent warm-mist / twilight veil (`rgba(250, 244, 230, 0.84)` radial vignette for daylight poems, or refined smoky dark-jade veil `dark_theme: true` for nocturnal poems) that keeps the living horizon breathing underneath while guaranteeing razor-sharp legibility for EVERY single character of the complete poem/ci.
  - Arrange **100% of the original poem/ci** in classical Right-to-Left vertical columns (`Noto Serif SC`, `font-weight: 700`), paired with the `Ma Shan Zheng` brush title, Dynasty + Author (`<朝代>·<作者>`), optional date/preface, and cinnabar red seal (`#9E2A2B`).
  - Stagger columns smoothly right-to-left over `~1.8 s`, hold undisturbed for **`>= 4.0 s`** for comfortable reading & screenshotting, then fade gracefully to deep ink (`#121719`).

## Commercial-Safe SIL OFL Typography & Safe Zones
- **Fonts (`assets/fonts/`, 100% SIL OFL 1.1):**
  - Brush Title & Seal (`<诗题>`, `<雅号>`): `MaShanZheng-Regular.ttf` (fallback `SourceHanSerifSC-Heavy.ttf`).
  - Vertical Poetry Verses: `NotoSerifSC-VF.ttf` (`font-weight: 700`, `42–52 px`, cinnabar `#9E2A2B` highlight on poetic-eye keywords).
  - Historical Annotations & Bottom Captions: `LXGWWenKai-Regular.ttf` / `LXGWWenKai-Medium.ttf` (`38 px`, `bottom: 48 px`, `left/right: 160–192 px`, over subtle bottom gradient scrim).
- **Calligraphy Backlit Halo:** Place a subtle feathered radial light halo (`rgba(252, 246, 230, 0.56) -> transparent`) behind vertical ink panels so calligraphy stays razor-sharp over moving animated clouds without looking like an opaque box.
- **Persistent Pinned Verse Anchor (`赏析期常驻诗签`):** On appreciation beats (`pin_only: true` in `verse_overlays`), display the active poetic lines in a compact vertical `.pinned-verse` rail (`top: 44px; right: 48px`, `27px Noto Serif SC`, warm-gold accent on poetic-eye keywords, subtle dark-ink translucent backdrop + cinnabar right border) that stays fixed on screen across ALL appreciation sub-shots until `0.45 s` before the NEXT section starts (or `0.45 s` before the Full-Poem Closing Showcase). Never drop the verse text during appreciation!
