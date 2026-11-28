# Art Bible — Light Chaser Theatrical 3D Guofeng Animation (`v2.1` Locked — Colab Pro+ Full-Precision High-Spec + Strict Cross-Shot Face Lock)

## Core Visual Signature
- **Style:** High-budget Chinese theatrical 3D animated feature film aesthetic (`追光院线级 3D 新国风动画风 · 《长安三万里 / 白蛇：浮生》电影质感`).
- **Look & Materials:** Exquisite stylized Oriental 3D character sculpting (warm expressive dignity, natural skin warmth without plastic gloss), authentic matte woven Song/Tang hemp-linen & silk robes with real cloth folds, natural soft overcast / twilight / golden-hour daylight filtering through translucent foliage, shallow cinema depth of field, glistening wet moss and raindrop refraction, clean luminous mineral-jade & warm-ivory palette.
- **STRICTLY BANNED:**
  - Live-action real-world photography (`不要实拍`).
  - Greasy dark teal-and-orange RPG concept-art filters, glowing neon rim-light halos, over-saturated AI digital painting (`坚决杜绝油腻厚涂AI概念图味`).
  - Flat ink-line storybook / lianhuanhua (`连环画淡彩线稿风`), dated yellowed dry parchment scrolls, or mixing 2D ink-line shots with 3D theatrical shots inside the same episode.

## High-Spec Cloud Compute Profile (`Colab Pro+ 96GB G4 / 80GB H100 / A100` — Primary Engine!)
When running on **Google Colab Pro+ high-VRAM GPUs (`G4 96GB` preferred, fallback `H100 80GB` / `A100 80GB`)**, ALWAYS exploit the full 80–96 GB VRAM headroom with **uncompressed full-precision models and studio sampling parameters** — NEVER use low-bit quantized local presets on cloud GPUs:
- **Primary Dual-Reference Keyframe Model (`Comfy-Org/Qwen-Image-2.1` Full `BF16`):**
  - UNet / Diffusion: **`qwen_image_2.1_bf16.safetensors`** (`~14.2 GB`, full `BF16` — zero GGUF/INT8 quantization loss!)
  - Vision-Language Encoder: **`qwen3vl_8b_bf16.safetensors`** (full `BF16` Qwen3-VL 8B!)
  - VAE: **`qwen_image_2.1_vae_bf16.safetensors`**
  - **Locked Colab High-Spec Sampling Parameters:**
    - `resolution = 1536` (for `16:9` `image_1`, outputs native **`2048 × 1152` 2K** directly!)
    - `steps = 36` (high convergence micro-texture & facial fidelity vs local 24 steps)
    - `QwenImage21Cache`: `device = "gpu"`, `dtype = "default"` (lossless full-precision GPU KV cache — zero int8/int4 degradation!)
    - Optional polish: `SeedVR2 7B Full FP16` (`seedvr2_7b_sharp_fp16.safetensors`) when extra crispness is desired on wide landscapes.
  - **Local 16GB Offline Fallback Only:** `qwen-image-2.1-UC-Q6_K.gguf` + `qwen3vl_8b_int8_convrot.safetensors`, `resolution = 1024`, `steps = 24`, `--disable-dynamic-vram`.
  - **Optional Cloud Alternatives:** Official `gemini-api` CLI (`GEMINI_API_KEY`: `Nano Banana 2`) or manual desktop Chrome Google Flow (`Nano Banana 2.1`).

## Two Mandatory Compositional Frame Types (`无字不留空块`)
1. **Type A — Narrative / Action Shots (NO vertical calligraphy):**
   - **100% edge-to-edge full-bleed `16:9` panoramic 3D cinema framing.** NEVER leave an empty beige margin on the right!
2. **Type B — Poetry / Title / Colophon Shots (WITH vertical calligraphy):**
   - Frame the hero subject cleanly on one two-thirds side and open the opposite third into **soft luminous misty depth, airy bamboo sky clearing, or radiant twilight clouds** — preserving identical 3D cinema depth and lighting.

## Cross-Episode Contrast Palettes (Same Theatrical 3D Guofeng Craft, Distinct Poetic Atmosphere)
- **EP01 苏轼《定风波》:** Fresh translucent misty emerald bamboo rain & natural overcast silver daylight → soft warm late-afternoon golden sunbeams clearing over mountain ridges.
- **EP02 张继《枫桥夜泊》:** Crisp midnight indigo frost canal & soft moonlight mist → warm glowing amber boat lanterns & deep crimson autumn maples.
- **EP03 王维《使至塞上》:** Vast luminous ochre Gobi desert & crisp twilight frontier air → pure straight beacon smoke & monumental glowing crimson setting sun over the Yellow River.

## Mandatory Cross-Shot Face-Lock & Style-Uniformity Workflow (`3D国风三视图锁脸 + 双图参考 + 全片风格硬审`)
- **Step 1 — Locked 3D Guofeng Style Anchor + 3-View Master Character Sheet (`char_sheet_<poet>.jpg`):**
  - Generate and visually approve ONE canonical 3-view 3D Guofeng Character Turnaround Sheet (`front-3/4 portrait`, `full-body standing costume/props`, `3/4 profile`) conditioned directly on the locked 3D Guofeng Style Anchor (`assets/style-anchor/kf01_master_anchor.jpg`), locking exact face bone structure, eyes, eyebrows, nose, beard cut, age, headwear, and matte woven robes.
- **Step 2 — Dual-Reference Image Conditioning on EVERY Shot (NEVER text-only character prompts!):**
  - Every character keyframe MUST reference **BOTH** `image_1 = Style Anchor` (lighting, shader, 16:9 lens depth-of-field lock) **AND** `image_2 = char_sheet_<poet>.jpg` (face, beard, headwear, and costume lock).
  - Every pure scenic/landscape keyframe MUST reference **ONLY** `image_1 = Style Anchor` (omit `image_2` so no human figure leaks in!), locking 100% of shots unmistakably into ONE single Light Chaser theatrical animated feature film!
- **Step 3 — Mandatory Face Likeness + Whole-Episode Style Uniformity Gate BEFORE Video Generation:**
  - Before generating a single animated clip, assemble and visually inspect BOTH `character_face_qa.png` (side-by-side face check against `char_sheet_<poet>.jpg`) AND `all_keyframes_qa.png` (full storyboard check for uniform 3D lighting, shader finish, and lens cohesion); regenerate ANY outlier immediately!
- ZERO AI-baked text, letters, signatures, seals, frames, or watermarks in any generated image or clip.
