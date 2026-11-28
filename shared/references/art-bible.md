# Art Bible — Light Chaser Theatrical 3D Guofeng Animation

Command examples use the repository root as their working directory.

## Core Visual Signature
- **Style:** High-budget Chinese theatrical 3D animated feature film aesthetic (`追光院线级 3D 新国风动画风 · 《长安三万里 / 白蛇：浮生》电影质感`).
- **Look & Materials:** Exquisite stylized Oriental 3D character sculpting (warm expressive dignity, natural skin warmth without plastic gloss), authentic matte woven Tang/Song hemp-linen & silk robes with real cloth folds, natural soft overcast / twilight / golden-hour daylight filtering through translucent foliage, shallow cinema depth of field, glistening wet moss and raindrop refraction, clean luminous mineral-jade & warm-ivory palette.
- **Stylized 3D Character Sculpting Standard (Anti-Realism Lock):**
  - Every poet and supporting character MUST read immediately as a **theatrical stylized 3D animated movie character** (`Light Chaser《长安三万里 / 白蛇：浮生》` & `Pixar-grade stylized 3D character sculpting`) — NEVER as a realistic live-action actor or semi-realistic video-game CG model:
    - **Proportions:** **`6.0–6.5`-head** stylized animated feature silhouette (slightly larger head and expressive upper-face readability than real human anatomy; never `7.5–8`-head realistic actor proportions).
    - **Facial Planes & Eyes:** Smooth, simplified, softly rounded sculptural planes with clean brow/cheek/nose geometry and **softly enlarged expressive animated eyes** (never narrow live-action eye sockets, harsh cheekbone creases, or hyper-detailed facial wrinkles).
    - **Skin & Hair/Beard Materiality:** Warm **matte porcelain-clay subsurface scattering (`matte SSS`)** with clean stylized shading; hair and beards sculpted in clean readable **stylized tufts / clumps** (never individual photorealistic skin pores, stubble, or fine real-human hair strands).
  - **CFG = 1.0 Prompt Discipline for Bearded / Martial / Mature Male Poets:** Qwen-Image-2.1 runs at `cfg = 1.0`, where negative prompts do NOT suppress realism and even negated words (`"NOT live-action"`, `"no photograph"`) bleed into the image. Avoid realism-pulling triggers (`photorealistic`, `hyperrealistic`, `live-action`, `unreal engine`, `metahuman`, `game CG`, `real human`, `skin pores`, `poet-warrior`, `realistic beard`) in positive prompts. Describe dignified mature or heroic poets purely through positive stylized animation craft (`Pixar-grade stylized 3D animated feature film character sculpting`, `6.2-head stylized animated proportions`, `simplified smooth sculpted facial planes`, `softly enlarged expressive animated eyes`, `sculpted stylized beard tufts`, `matte porcelain-clay subsurface skin`). Run `python poetry-video-production/scripts/check_consistency.py style-prompt <prompt.txt>` before submitting any online or manual character prompt.
- **STRICTLY BANNED:**
  - Live-action real-world photography (`不要实拍`).
  - **Semi-realistic 3D video-game CG (`Unreal Engine / UE5 MetaHuman / 写实古装网游 CG 脸`), `7.5–8`-head realistic human anatomy, photorealistic skin pores/wrinkles, narrow live-action eyes, and realistic individual beard/hair strands (`坚决杜绝偏写实游戏 CG 人物画风漂移`).**
  - Greasy dark teal-and-orange RPG concept-art filters, glowing neon rim-light halos, over-saturated AI digital painting (`坚决杜绝油腻厚涂AI概念图味`).
  - Flat ink-line storybook / lianhuanhua (`连环画淡彩线稿风`), dated yellowed dry parchment scrolls, or mixing 2D ink-line shots with 3D theatrical shots inside the same episode.

## High-Spec Cloud Compute Profile (`Colab Pro+ 96GB G4 / 80GB H100 / A100` — Primary Engine)
When running on **Google Colab Pro+ high-VRAM GPUs (`G4 96GB` preferred, fallback `H100 80GB` / `A100 80GB`)**, ALWAYS exploit the full 80–96 GB VRAM headroom with **uncompressed full-precision models and studio sampling parameters** — NEVER use low-bit quantized local presets on cloud GPUs:
- **Primary Dual-Reference Keyframe Model (`Comfy-Org/Qwen-Image-2.1` Full `BF16`):**
  - UNet / Diffusion: **`qwen_image_2.1_bf16.safetensors`** (`~14.2 GB`, full `BF16` — zero GGUF/INT8 quantization loss)
  - Vision-Language Encoder: **`qwen3vl_8b_bf16.safetensors`** (full `BF16` Qwen3-VL 8B)
  - VAE: **`qwen_image_2.1_vae_bf16.safetensors`**
  - **Locked Colab High-Spec Sampling Parameters:**
    - `resolution = 1536` (for `16:9` `image_1`, outputs native **`2048 × 1152` 2K** directly)
    - `steps = 36` (high convergence micro-texture & facial fidelity vs local 24 steps)
    - `QwenImage21Cache`: `device = "gpu"`, `dtype = "default"` (lossless full-precision GPU KV cache — zero int8/int4 degradation)
    - Optional polish: `SeedVR2 7B Full FP16` (`seedvr2_7b_sharp_fp16.safetensors`) when extra crispness is desired on wide landscapes.
  - **Local 16 GB VRAM Offline Fallback Only:** `qwen-image-2.1-UC-Q6_K.gguf` + `qwen3vl_8b_int8_convrot.safetensors`, `resolution = 1024`, `steps = 24`, `--disable-dynamic-vram`.
  - **Optional Cloud Alternatives:** Official `gemini-api` CLI (`GEMINI_API_KEY`: `Nano Banana 2`) or manual desktop Chrome Google Flow (`Nano Banana 2.1`).

## Two Mandatory Compositional Frame Types
1. **Type A — Narrative / Action Shots (NO vertical calligraphy):**
   - **100% edge-to-edge full-bleed `16:9` panoramic 3D cinema framing.** NEVER leave an empty beige margin on the right!
2. **Type B — Poetry / Title / Colophon Shots (WITH vertical calligraphy):**
   - Frame the hero subject cleanly on one two-thirds side and open the opposite third into **soft luminous misty depth, airy sky clearing, or radiant twilight clouds** — preserving identical 3D cinema depth and lighting.

## Mood-Adaptive Poetic Palettes (Same Theatrical 3D Guofeng Craft, Distinct Poetic Atmosphere)
Every episode shares the exact same Light Chaser 3D Guofeng shader, surface materiality, and optical lens feel while shifting color atmosphere to fit the poem's emotional arc (canonical presets live in `shared/config/brand-tokens.json` under `mood_palette_presets`):
- **Misty Rain → Clearing (`rainy_emerald_clearing`):** Translucent misty emerald foliage & natural overcast silver daylight → soft warm late-afternoon golden sunbeams breaking over mountain ridges.
- **Frosty Moonlit Night (`midnight_frost_lantern`):** Crisp midnight indigo frost waters & soft moonlight mist → warm glowing amber boat/temple lanterns & deep crimson autumn leaves.
- **Frontier Desert Dusk (`frontier_ochre_dusk`):** Vast luminous ochre frontier expanse & cool twilight air → monumental crimson-gold setting sun over distant river horizon.
- **Spring Morning Mist (`spring_ink_blossom`):** Soft morning celadon fog & pale willow-green waters → delicate peach-ivory floral warmth.

## Mandatory Cross-Shot Face-Lock & Style-Uniformity Workflow

- **Footwear.** Lock the upper, sole material and side silhouette on the character sheet. For cloth shoes describe a thin, continuous stitched textile sole from heel to toe. Reject wooden clogs and any raised wooden blocks or teeth on the outsole, including in reference images. A crop of an otherwise suitable reference can supply the face alone. For a verse about footprints, the compressed moss or a passing robe hem can carry the image.
- **Step 1 — Character-Free Scenic Style Anchor (`style_anchor.jpg`) + Stylized Character Style Anchor (`char_style_anchor.jpg`) + 3-View Master Character Sheet (`char_sheet_<poet>.jpg`):**
  - Keep a **character-free** 3D Guofeng scenic/lighting Style Anchor (`style_anchor.jpg` — NO poet figure in frame) inside the channel workspace (never bundle single-episode poet portraits inside the generic Skill!). It locks scenic lighting, lens depth, and shader craft across episodes.
  - Because a landscape-only anchor cannot constrain animated head-to-body ratio or facial stylization, also maintain a channel-workspace **Stylized Character Style Anchor (`char_style_anchor.jpg`, optional but strongly recommended)** — taken from an approved stylized 3D animated character sheet in the channel (e.g., `6.0–6.5`-head Pixar-grade / Light Chaser sculpting). Never bundle it inside the generic Skill.
  - Use one approved 3-view 3D Guofeng character sheet for the depicted poet and age (`char_sheet_<poet>.jpg`, front three-quarter portrait, full-body costume and three-quarter profile). When a new sheet is needed, generate it with `poetry-video-production/scripts/gen_qwen21_keyframes.py` (`continuity: false`, `use_char: false`, no `char_sheet` in the spec) conditioned on `image_1 = style_anchor.jpg` and (when available) `image_2 = char_style_anchor.jpg` (`"char_style_anchor"` in the spec + `"use_char_style_anchor": true` on the sheet shot), explicitly directing a **new identity, age, face, and dynasty costume** while matching ONLY the stylized animated proportions, simplified facial planes, eye scale, and matte porcelain-clay shading.
  - **Mandatory Pre-Keyframe Character Style Lock (`char_style_lock_qa.png`):** Before generating a single episode keyframe, place `char_sheet_<poet>.jpg` side-by-side against `char_style_anchor.jpg` (or an approved prior episode character sheet) via `poetry-video-production/scripts/check_consistency.py keyframe-sheet --reference <char_style_anchor> --inputs <char_sheet> --output qa/char_style_lock_qa.png`. Verify visually that head-to-body ratio (`6.0–6.5` heads), simplified facial planes, animated eye scale, sculpted beard/hair tufts, footwear, headwear, and matte SSS belong unmistakably to the same animated film — NOT realistic game CG. Regenerate the character sheet immediately if it looks more realistic than the channel benchmark.
  - When a poet returns in another episode, start from the approved character sheet for that age. Reuse it directly for the same look. For a different costume or age, approve a variant against the established face. If backs or distant figures recur, include a full-length rear view with a readable crown, shoulder line, robe hem and the side of any carried item. Judge a close-up by facial features and a distant or turned figure by its silhouette.
- **Step 2 — Dual-Reference Image Conditioning on EVERY Shot (NEVER text-only character prompts!):**
  - Every character keyframe MUST reference **BOTH** `image_1 = style_anchor.jpg` (lighting, shader, 16:9 lens depth-of-field lock) **AND** `char_sheet_<poet>.jpg` (face, beard, headwear, and costume lock).
  - Every pure scenic/landscape keyframe MUST reference the character-free `style_anchor.jpg` and NO character sheet (zero stray human figure leaks in!), locking 100% of shots unmistakably into ONE single Light Chaser theatrical animated feature film.
  - **Continuity references (props / vehicles / costume / set, [continuity-bible.md](continuity-bible.md)):** with a `continuity_bible` in the spec, `gen_qwen21_keyframes.py` appends further slots after the style anchor and character sheet — the approved **scene master** (coverage shots), the approved **object sheet** (shots with recurring props/vehicles), and any `ref_shots` — and pastes the bible's lock text verbatim into the prompt. `derive: true` puts the approved scene master in `image_1` (it already carries the anchor's look) for the strongest set/background lock. `TextEncodeQwenImage21` takes up to 16 references and sizes the output from `image_1`; beyond `--max-refs` the extras are tiled into one board.
  - Keyframes run at `cfg = 1.0`, so the negative prompt does not forbid anything: wrong prop/vehicle variants are blocked by the bible lint (`forbid` / `aliases`), not by negatives.
- **Step 3 — Mandatory Face Likeness + Whole-Episode Style Uniformity + Continuity Gate BEFORE Video Generation:**
  - Before generating a single animated clip, assemble and visually inspect `character_face_qa.png` (side-by-side face check against `char_sheet_<poet>.jpg`), `all_keyframes_qa.png` (full storyboard check for uniform 3D lighting, shader finish, and lens cohesion) AND `continuity_qa.png` (keyframes grouped per scene with its master, per recurring object with the object sheet, per character with the costume sheet); regenerate ANY outlier immediately! Build them with `poetry-video-production/scripts/check_consistency.py keyframe-sheet --reference <char_sheet> --inputs <character keyframes> --output character_face_qa.png`, `poetry-video-production/scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output all_keyframes_qa.png` and `poetry-video-production/scripts/check_consistency.py continuity-sheet --spec <spec> --output continuity_qa.png`.
- ZERO AI-baked text, letters, signatures, seals, frames, or watermarks in any generated image or clip.
