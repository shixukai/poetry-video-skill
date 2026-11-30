# Art Bible — Light Chaser Theatrical 3D Guofeng Animation

Command examples use the repository root as their working directory.

## Core Visual Signature
- **Style.** Use the channel’s Light Chaser theatrical 3D Guofeng look, with 《长安三万里》 and 《白蛇：浮生》 as film references. The approved character sculpt is the EP04 Xin Qiji turnaround from 《青玉案·元夕》.
- **Look & Materials (Characters vs. Scenery separated cleanly):**
  - **Characters:** Pixar / Light Chaser theatrical 3D animated sculpting with clean warm matte porcelain-clay skin (continuous soft 3D volume, zero pores or plastic gloss), simplified broad cloth drapery with matte woven softness (never hyper-detailed realistic fabric noise), and hair/beard built from smooth solid grouped 3D locks.
  - **Scenery & Atmosphere:** Soft painterly-3D theatrical animated landscapes anchored on the channel's character-free Jiangnan mist & pavilion `style_anchor.jpg` — volumetric haze, layered mineral-jade mountains, soft overcast / twilight / golden-hour daylight, shallow cinema depth of field, and clean ivory-mineral color harmony. **Never** use photorealistic macro foliage or water-droplet close-ups as a channel style anchor, as they pull character skin and cloth toward UE5 game CG.
- **Stylized 3D Character Sculpting Standard (Anti-CG & Anti-2D Lock):**
  - Match poets, supporting characters and figures in a crowd to the approved channel references in `POETRY_VIDEO_ANCHOR_DIR` or `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors/`. The general character benchmark is the Xin Qiji turnaround (`char_style_anchor.jpg`, 2048 × 1152). In model prompts, describe visible sculpted shapes and how light moves across them.
    - **Proportions:** **`5.8–6.3`-head** stylized animated feature silhouette (measured full-body ratio strictly **`<= 6.6` heads**; slightly larger head and expressive hands than human anatomy; never `7.0–8.0`-head realistic actor or Xianxia game proportions).
    - **Facial Planes & Eyes:** Smooth, simplified, softly rounded **3D sculptural volumes** with clean brow/cheek/nose geometry and **noticeably enlarged expressive animated eyes** whose thick sculpted eyelids wrap clearly around spherical eyeballs (never narrow live-action eye sockets, sharp cheekbone hollows, or realistic skin creases).
    - **Skin and Hair:** Clean warm matte porcelain-clay animated skin with continuous soft 3D tonal roll-off across cheeks and nose, and hair/beard constructed as **a few smooth, solid, grouped 3D sculpted locks/clumps**. A close-up fails immediately when pores, waxy specular glare, fine stubble, equally spaced hair grooves, or individual strands appear — even under warm candlelight or moonlight.
    - **Check depth in profile.** Look at how far the nose tip, upper lip and chin project. In the pilot, check that the eyelids wrap around the eyeballs and that light rolls across the cheeks into soft contact shadows. Redraw faces that break into hard-edged flat fills or look like paper cutouts.
  - **Hosted `image_gen` (Codex) & Qwen Positive Prompt Formula:**
    - At Qwen `cfg = 1.0` and in hosted `image_gen`, negated realism words can still bias the generation. Always use positive 3D animation maquette language, and keep strong 3D animated anchors (`Pixar / Light Chaser theatrical stylized 3D animated feature film character`, `5.8–6.3 head stylized animated proportions`, `noticeably enlarged expressive animated eyes with thick sculpted lids`, `hair and beard sculpted as smooth solid grouped 3D locks`, `clean warm matte porcelain-clay skin with continuous soft 3D volume`).
    - Run `python poetry-video-production/scripts/check_consistency.py style-prompt --character <prompt.txt>` (or prepare every job through `poetry-video-preprocessing/scripts/preprocess.py image-job`) on every cast sheet and every occupied frame.
- **STRICTLY BANNED:**
  - Live-action photography.
  - Semi-realistic game characters, including Unreal Engine / UE5 MetaHuman and xianxia game faces. Reject realistic 7–8-head anatomy, skin pores or wrinkles, narrow live-action eyes and individually rendered beard or hair strands.
  - Legacy poisoned anchors: the low-res `472×265` EP05 young Li Bai thumbnail, the `1920×1080` EP05 semi-realistic Li Bai sheet, and the photorealistic macro rainy bamboo close-up (`kf07a_rain_bamboo_leaves.jpg`) are permanently blacklisted in `_channel_anchors/anchors.json`.
  - Greasy, thickly painted RPG concept art, dark teal-and-orange filters, neon rim lighting and oversaturated digital painting.
  - Flat ink-line, flat gouache and cel-shaded illustration, line-drawn comic panels, aged yellow parchment, and cuts that mix 2D illustration with the episode’s theatrical 3D imagery.

## Opening shot

Open each edition with the figure and their surroundings in the same frame. Choose the location from the opening verse and a gesture or gaze that shows the figure’s situation. At phone size, the viewer should see where the person is and what they are doing or watching. Place the title in open space so both the person and the object of their attention remain visible.

- **Use depth for an expansive scene.** For a riverside farewell, frame the departing boat in the middle distance from behind the person on the near bank. Let the river and distant hills open in the boat’s direction. In the first two seconds, the strip of bright water between the boat and shore widens as the boat pulls away.
- **Use light and detail for an intimate scene.** A night reader sits by a window. The lamp lights the pages and half the reader’s face, and rain marks the pane. A breeze lifts the page corner. As the reader holds it down, the hand’s shadow moves across the paper.

Hide the text and inspect the first frame at phone-feed width. If the gesture is hard to read in a wide shot, bring the figure closer or separate the silhouette from the background with light. In a close-up, retain a detail that locates the figure in the setting of the verse.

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
  - **Local 16 GB VRAM Offline Fallback Only (`:8190`):** `qwen-image-2.1-UC-Q6_K.gguf` + `qwen3vl_8b_int8_convrot.safetensors`, `resolution = 1024`, `steps = 24`, `--disable-dynamic-vram --reserve-vram 1.5`.
    - **Worker split & crash guards on Windows 16 GB:** NEVER run Qwen-Image-2.1 Q6_K on a dynamic-VRAM / `--fast-disk` heavy worker (`:8191`) — it fails with `RuntimeError: aimdo memory compile error`. Because Windows `ComfyUI-GGUF` can hit an `unpatch_model` C++ access violation when unloading UNet for the next shot, recycle the `:8190` process cleanly between shots (spawned with `stdin=DEVNULL`, file-redirected logs, and `DETACHED_PROCESS`, never `cmd /c ...cmd` piped into PowerShell). Pass `--max-refs 4` on local 16 GB so 5+ reference slots are auto-tiled into one board (~4–5 s/it instead of ~15 s/it exceeding the 420 s timeout).
    - **Bootstrap identity-cloning & proportion guards (`cfg = 1.0`):** When bootstrapping a new cast sheet at `cfg = 1.0`, inspect the first sheet immediately for face or dynasty-headwear leakage from `char_style_anchor` (e.g., copying another poet's hat onto a different dynasty character or soldier helmet). Never use bare `"Pixar-grade"` without Oriental `5.8–6.3`-head theatrical sculpting qualifiers, or proportions drift toward 5-head chibi toys.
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
- **Step 1 — Authoritative Channel Anchor Pack (`_channel_anchors/`) + 3-View Master Character Sheet (`char_sheet_<poet>.jpg`):**
  - Load official anchors from `POETRY_VIDEO_ANCHOR_DIR` (defaults to `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors/`, never bundled inside the Skill and never grabbed from random older episodes):
    - `char_style_anchor.jpg` (**EP04 Xin Qiji three-view master, `2048×1152`**) locks male/general 3D animated character sculpting, `5.8–6.3`-head proportions, enlarged animated eyes, solid grouped hair/beard locks, and matte porcelain-clay skin.
    - `char_style_anchor_female.jpg` (**EP04 female elements master, `2048×1152`**, composed from creator-selected `kf25_dim_lanterns_solitary_figure.jpg` + `kf20_snow_willow_ornaments.jpg`) locks female 3D animated character sculpting, `5.2–6.2`-head silhouette, sculpted hair buns/ornaments, and soft drapery. Declare `"gender": "female"` on female cast members in `continuity_bible.json` so `image-job` and `character-style` bind it automatically.
    - `style_anchor.jpg` (**character-free Jiangnan misty pavilion landscape, `2048×1152`**) locks 3D theatrical scenic lighting, volumetric mist, and painterly-3D materiality without leaking any human figure or photorealistic macro foliage.
    - `reject_cg_examples.jpg` is **strictly review-only** (displayed beside generated characters during QA; **NEVER** pass it to any image generator).
  - Every episode depicting people MUST reference `char_style_anchor.jpg` (minimum width `1024 px`, never a blacklisted legacy thumbnail) and record its origin in `char_style_source`. A new or rejected episode portrait can never establish its own style benchmark.
  - **Reference Ordering Rule (Critical for Hosted `image_gen` & Qwen):**
    - On a **new character turnaround sheet**, place `char_style_anchor` **FIRST (`image_1`)** so its stylized 3D animated proportions and facial sculpting dominate; place `style_anchor` (if used at all) second strictly as soft ambient harmony, never as a material override. Specify each character's identity, age, face structure, headwear, and dynasty costume independently.
    - On **every occupied scene shot (opening AND closing frame)**, ALWAYS carry `char_style_anchor` together with the depicted cast sheet(s) and scene master (tile `char_style_anchor` + cast sheet into one labeled character board if input slots are limited — `preprocess.py image-job` automates this). Never drop `char_style_anchor` when rendering occupied scene frames.
  - **Mandatory Pilot + Creator Confirmation Gate:** Compare every cast sheet (measuring full-body head-to-body ratio `<= 6.6` heads) and one face-readable scene-lit pilot against `char_style_anchor` AND `reject_cg_examples` via `preprocess.py character-style`. Show the 3-column review board and native face crop to the creator and obtain explicit pilot confirmation (`character-style --confirm-pilot`) BEFORE batch-generating the remaining character shots.
  - When a poet returns in another episode, start from an approved 3D-animated character sheet for that age (never an older semi-realistic CG sheet). If backs or distant figures recur, include a full-length rear view with a readable crown, shoulder line, robe hem and the side of any carried item. Judge a close-up by facial features and a distant or turned figure by its silhouette.
- **Step 2 — Dual-Reference Image Conditioning on EVERY Shot (NEVER text-only character prompts!):**
  - Supply the scenic reference or approved master for lighting, the accepted character-style reference for form and surface, and the depicted cast sheets for identity. Carry the character references into both endpoints. Tile labeled character references if the engine limits input slots.
  - Every pure scenic/landscape keyframe MUST reference the character-free `style_anchor.jpg` and NO character sheet (zero stray human figure leaks in!), locking 100% of shots unmistakably into ONE single Light Chaser theatrical animated feature film.
  - **Continuity references (props / vehicles / costume / set, [continuity-bible.md](continuity-bible.md)):** with a `continuity_bible` in the spec, `gen_qwen21_keyframes.py` appends further slots after the style anchor and character sheet — the approved **scene master** (coverage shots), the approved **object sheet** (shots with recurring props/vehicles), and any `ref_shots` — and pastes the bible's lock text verbatim into the prompt. `derive: true` puts the approved scene master in `image_1` (it already carries the anchor's look) for the strongest set/background lock. `TextEncodeQwenImage21` takes up to 16 references and sizes the output from `image_1`; beyond `--max-refs` the extras are tiled into one board.
  - Keyframes run at `cfg = 1.0`, so the negative prompt does not forbid anything: wrong prop/vehicle variants are blocked by the bible lint (`forbid` / `aliases`), not by negatives.
- **Step 3 — Mandatory Face Likeness + Whole-Episode Style Uniformity + Continuity Gate BEFORE Video Generation:**
  - Before generating a single animated clip, assemble and visually inspect `character_face_qa.png` (side-by-side face check against `char_sheet_<poet>.jpg`), `all_keyframes_qa.png` (full storyboard check for uniform 3D lighting, shader finish, and lens cohesion) AND `continuity_qa.png` (keyframes grouped per scene with its master, per recurring object with the object sheet, per character with the costume sheet); regenerate ANY outlier immediately! Build them with `poetry-video-production/scripts/check_consistency.py keyframe-sheet --reference <char_sheet> --inputs <character keyframes> --output character_face_qa.png`, `poetry-video-production/scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output all_keyframes_qa.png` and `poetry-video-production/scripts/check_consistency.py continuity-sheet --spec <spec> --output continuity_qa.png`.
- ZERO AI-baked text, letters, signatures, seals, frames, or watermarks in any generated image or clip.
