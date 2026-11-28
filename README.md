# poetry-video-production

A reusable Agent Skill (`poetry-video-production`, **v2.4.0**) for planning, animating, narrating, compositing, and delivering serialized `16:9` (`1920×1080`) classical Chinese poetry appreciation videos (both **赏析版** and **朗诵版**) in a locked **Light Chaser Theatrical 3D Guofeng Animation (追光院线级 3D 新国风动画 · 《长安三万里 / 白蛇：浮生》质感)** aesthetic for adult domestic video audiences (Douyin / Xigua / Toutiao / Bilibili) — powered primarily by **Google Colab Pro+ full-precision cloud GPUs** (`Qwen-Image-2.1 Full BF16 2K` + `LTX-2.3 22B BF16 1080p` / `Wan 2.2 A14B FP16`).

Start at [SKILL.md](SKILL.md) for the complete 10-law production specification and workflow.

The [poetry-video-preprocessing skill](poetry-video-preprocessing/SKILL.md) checks an episode for duplicates, prepares the first and last image for every recitation and appreciation shot, and reviews the cuts in both editions before animation.

The separate [poetry-video-publishing skill](poetry-video-publishing/SKILL.md) covers authorized releases, archive verification and platform analytics. Its [example profile](poetry-video-publishing/config/publishing-profile.json) contains generic settings. Keep account-specific profiles and release records outside the repository.

---

## Key Capabilities

- **Light Chaser Theatrical 3D Guofeng Aesthetic (`追光院线级 3D 新国风动画`)**: Clean, luminous Oriental 3D feature-film visual craft with authentic matte woven robes, natural overcast/twilight daylight, and real shallow depth of field — strictly banning live-action photography, flat 2D linework/yellowed parchment washes, greasy dark teal-orange RPG filters, and AI plastic shine.
- **High-Spec Colab Pro+ Full-Precision Cloud Pipeline (`colab_highspec_first`)**: Runs uncompressed `Qwen-Image-2.1 Full BF16` (`2048×1152` 2K, `36` steps, lossless GPU KV cache) and `LTX-2.3 22B Distilled BF16` (`960×544 → 2× 1920×1088`, native `30 fps`, per-shot `--length` from `--plan-clips`, `img_compression=18`) or `Wan 2.2 I2V A14B Full FP16` with zero browser reCAPTCHA friction (`gemini-api` CLI, manual Google Flow, and local 16 GB VRAM quantized presets are optional alternatives/fallbacks).
- **Character-Free Style Anchor + Cross-Shot Face Lock (`人物定妆三视图 · 跨镜面容锁死`)**: Pairs a character-free 3D Guofeng style anchor (`image_1`) with a per-poet 3-view turnaround sheet (`char_sheet_<poet>.jpg`, `image_2`) on character shots, and enforces both `character_face_qa.png` and `all_keyframes_qa.png` gates before video generation.
- **Cross-Shot Continuity Bible (`场记连戏锁 · 切镜不换世界`)**: An episode `continuity_bible.json` locks props, vehicles, costume pieces/states and sets (geography, time of day, weather, light, screen direction). Shots reference them by id so lock text is byte-identical everywhere; persistent worn/carried items are auto-included; every coverage shot is conditioned on the approved scene master (or re-frames it with `derive: true`) plus an approved object sheet; state changes need an explicit `continuity_break`. Gated by `continuity-lint`, `continuity_qa.png`, and the clip cut-pair sheet `continuity_cuts_qa.png`.
- **Full-Poem Opening Recitation First → Detailed Warm Appreciation (`开篇先通读全诗词，再入详细娓娓赏析`)**: Opens with a `3.50 s` Guqin/title breathing curtain-raiser, then recites **100% of the complete poem/ci uninterrupted** in CCTV-1 baritone before transitioning seamlessly into warm human storytelling appreciation — pinning the exact discussed verse in the upper-right dark-jade cinnabar rail (`.pinned-verse`) throughout each commentary section.
- **Content-Driven Flexible Shot Planning & ZERO-LOOP Hard Gate (`严禁画面循环 / 按篇幅动态分镜`)**: Never hardcodes fixed shot counts across poems of different lengths; supports both meaningful camera-scale transitions and same-scene last-frame continuations while enforcing strict single-pass forward playback (`loops=1`, `max_stretch = 1.0`) in `scripts/stabilize_and_conform.py` and `scripts/build_episode_master.py`.
- **Anti-Judder Native 30 fps & Single-Chunk Temporal VAE Decode**: Clips are generated at the 30 fps master rate and exact shot length with `temporal_size >= length` (eliminating 56-frame `VAEDecodeTiled` velocity brakes), so the build never blends or slows frames (the old `vidstab` + `framerate=30` chain measurably caused 6–12 Hz judder). Stabilization is opt-in per shot, and `check_consistency.py motion` gates judder, duplicate frames, local animated-on-twos bursts, velocity hitches, shake and wobble.
- **Dual Editions (`一诗双版：赏析版 + 朗诵版`) & CCTV-1 Dual-Register Audio**: Synthesizes both Recitation Edition (pure clause-breathed baritone, `1.45–1.95 chars/s`, warm hall reverb) and Appreciation Edition (baritone full-poem first + poised dry literary female narrator, `2.30–3.15 chars/s`), blocking textbook clichés, exam-style jargon, and cheap presenter transitions (`刚刚这首 / 下面我们`).
- **Full-Poem Closing Showcase (`片尾全诗/全词典藏落版`)**: Reserves the final `5.5–7.5 s` to display 100% of the complete original poem/ci in vertical Right-to-Left `Noto Serif SC` + `Ma Shan Zheng` calligraphy with cinnabar seal.
- **100% Commercial-Safe SIL OFL Typography**: Bundled SIL OFL 1.1 fonts (`Ma Shan Zheng`, `Source Han Serif SC Heavy`, `Noto Serif SC`, `LXGW WenKai`) with automated font-license & file-existence auditing.
- **Mandatory Publish Kit (Covers + Multi-Platform Copy)**: Generates 4 commercial-safe SIL OFL covers (`16:9` poetic A, `16:9` high-CTR B, `4:3` Xiaohongshu landscape, `3:4` mobile poster) via `scripts/build_publish_covers.py` (with pure-Hanzi tofu prevention & public brand-safety checks) plus `publish_copy.md` (Douyin / Xigua / Toutiao, Xiaohongshu + optional Bilibili master-synced chapters & WeChat Channels; no YouTube), audited by `check_consistency.py publish-kit` and required before release approval.
- **Environment-Driven Staged Delivery**: Zero hardcoded paths — automatically stages rendered masters, QA sheets, materials, and `publish_kit/` into `$POETRY_VIDEO_REVIEW_DIR/<slug>/` and moves user-approved episodes into `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`.

---

## Repository Structure

```text
poetry-video-production/
├── SKILL.md                             # Main Skill contract: workflow, gates, invariants
├── agents/openai.yaml                   # Agent metadata
├── config/
│   ├── brand-tokens.json                # Locked v2.1 style DNA, compute routing, mood palettes, audio/video specs
│   └── polyphone-glossary.json          # Reusable classical Chinese polyphone pronunciation rules
├── references/
│   ├── art-bible.md                     # Light Chaser 3D Guofeng, Qwen-Image-2.1 BF16 & Face Lock guide
│   ├── continuity-bible.md              # Props / vehicles / costume / set continuity across cuts
│   ├── motion-and-layout.md             # Colab LTX-2.3 / Wan 2.2 I2V, clip sizing, ZERO-LOOP, anti-judder, pinned verse & finale
│   ├── script-and-voice.md              # Full-poem-first, warm storytelling narration, dual-soundstage DSP
│   ├── publish-kit.md                   # Mandatory 16:9 A/B + 3:4 covers & multi-platform publishing copy spec
│   └── quality-and-consistency-gate.md  # Pre-animation, pre-render, cross-episode, publish-kit & delivery gates
├── scripts/
│   ├── gen_qwen21_keyframes.py          # Multi-reference Qwen-Image-2.1 BF16 2K keyframe client (face + continuity lock)
│   ├── continuity.py                    # Shared continuity-bible logic (prompt locks, reference plan, lint)
│   ├── gen_ltx2_i2v.py                  # Colab-first LTX-2.3 22B BF16 / LTX-2 I2V client (supports multi-GPU URL)
│   ├── stabilize_and_conform.py         # ZERO-LOOP + native-fps gate, pass-through conform, opt-in vidstab
│   ├── build_episode_master.py          # End-to-end HyperFrames master builder + QA grids + auto-staging
│   ├── build_publish_covers.py          # Commercial-safe SIL OFL 16:9 A/B + 3:4 cover generator (tofu & brand guards)
│   ├── synthesize_cctv_dual_register.py # Dual-register Qwen3-TTS voice cloner + dual-soundstage DSP (+ patch_wav injection)
│   ├── synthesize_poetry_emo_voice.py   # IndexTTS-2.5 <字|PINYIN> polyphone-override patch renderer
│   ├── check_consistency.py             # Script/jargon, polyphone, fonts, video, QA sheets, continuity & publish-kit auditor
│   └── deliver_episode.py               # Env-driven staging (`stage`) and publish-kit-verified release (`approve`)
└── assets/
    ├── episode-template.json            # Manifest template for build_episode_master.py
    ├── voice-plan-template.json         # Voice plan template for synthesize_cctv_dual_register.py
    ├── keyframes-spec-template.json     # Keyframe spec template for gen_qwen21_keyframes.py
    ├── continuity-bible-template.json   # Episode continuity bible template (characters, items, scenes)
    ├── publish-covers-template.json     # Cover spec template for build_publish_covers.py
    ├── fonts/                           # Bundled SIL OFL 1.1 CJK fonts + license notices
    ├── vendor/gsap.min.js               # Bundled GSAP runtime for HyperFrames animations
    └── voice-anchors/                   # 100% synthetic Qwen3-TTS VoiceDesign dry anchors + metadata
```

---

## Environment Variables

All external paths and tool locations are configurable via environment variables (no hardcoded machine or NAS paths):

| Variable | Purpose | Default / Fallback |
| :--- | :--- | :--- |
| `POETRY_VIDEO_PREPROCESS_DIR` | Shared root for each episode's source images, references, first/last frames and visual review (`<root>/<episode>/`) | Windows current-user setting when absent from the process; explicit episode paths are also accepted |
| `POETRY_VIDEO_REVIEW_DIR` | Target directory for rendered episodes awaiting review (`<dir>/<slug>/`) | `<POETRY_VIDEO_DELIVERY_ROOT>/待评审` |
| `POETRY_VIDEO_PUBLISH_DIR` | Target directory for user-approved episodes ready to publish | `<POETRY_VIDEO_DELIVERY_ROOT>/待发布` |
| `POETRY_VIDEO_ARCHIVE_DIR` | Target directory for confirmed published episodes & `已发布诗词索引.md` | `<POETRY_VIDEO_DELIVERY_ROOT>/已发布` or sibling `已发布` of `待发布` |
| `POETRY_VIDEO_DELIVERY_ROOT` | Optional parent root when review/publish/archive dirs aren't set separately | *(disabled if unset)* |
| `HYPERFRAMES_CMD` | Path to HyperFrames CLI binary | `hyperframes` on `PATH` |
| `FFMPEG_BIN` | Path to `ffmpeg` executable | `ffmpeg` on `PATH` |
| `POETRY_AIPIPE_ROOT` | Path to `ai-pipeline` (`aipipe`) directory for Colab/ComfyUI compute routing | `PYTHONPATH` |
| `POETRY_COLAB_CLI` | Path to Google Colab CLI (`colab`) | `colab` on `PATH` |
| `POETRY_COLAB_MODELS_DIR` | Mounted Google Drive / remote cache directory for Colab ComfyUI model weights | *(configured per Colab session)* |
| `POETRY_QWEN3_TTS_DIR` | Parent directory containing `Qwen3-TTS-12Hz-1.7B-*` weights | `$AI_MODELS_ROOT` or `./models` |
| `INDEXTTS_ROOT` | Path to local IndexTTS-2.5 directory (for `<字|PINYIN>` polyphone patching) | `./tools/indextts2` |
| `POETRY_GSAP_JS` | Custom path to `gsap.min.js` | Bundled `assets/vendor/gsap.min.js` |

---

## Quick Verification & Delivery Commands

```bash
# Check published index (已发布诗词索引.md) & queued folders before planning a new poem
python scripts/deliver_episode.py check-duplicate --author "<作者>" --poem-title "<诗词题目>"

# Validate narration script (blocks textbook & exam-style jargon), polyphones, and SIL OFL fonts
python scripts/check_consistency.py script <script.txt>
python scripts/check_consistency.py polyphone <script.txt>
python scripts/check_consistency.py fonts <hyperframes_project_dir>

# Build face-likeness and whole-storyboard QA sheets before any I2V
python scripts/check_consistency.py keyframe-sheet --reference <char_sheet.jpg> --inputs <character_keyframes...> --output qa/character_face_qa.png
python scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output qa/all_keyframes_qa.png

# Continuity: lint the bible before keyframes, inspect per-scene/object/character sheet, then same-scene cut pairs after I2V
python scripts/check_consistency.py continuity-lint <keyframes_spec.json> --check-files
python scripts/check_consistency.py continuity-sheet --spec <keyframes_spec.json> --output qa/continuity_qa.png
python scripts/check_consistency.py continuity-clips --manifest <episode_manifest.json>

# Build a complete 1920x1080 30fps ZERO-LOOP master + QA grids + stage to review dir
python scripts/build_episode_master.py --manifest <episode_manifest.json>

# Generate and audit mandatory commercial-safe covers + multi-platform publishing copy
python scripts/build_publish_covers.py --spec <publish_covers.json>
python scripts/check_consistency.py publish-kit <episode_dir>/publish_kit

# Promote an approved episode (master + QA + publish_kit) from review to publish directory
python scripts/deliver_episode.py approve --slug "<episode_slug>"
```

---

## Licenses

- **Fonts (`assets/fonts/`)**: 100% **SIL Open Font License 1.1 (OFL)** — commercial-safe (`Ma Shan Zheng`, `Source Han Serif SC`, `Noto Serif SC`, `LXGW WenKai`). License files are included in `assets/fonts/`.
- **Voice Anchors (`assets/voice-anchors/`)**: 100% synthetic original timbres generated with Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign` (zero third-party or celebrity voice sampling).
