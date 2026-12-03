# poetry-video-production

A reusable Agent Skill (`poetry-video-production`) for planning, animating, narrating, compositing, and delivering serialized `16:9` (`1920×1080`, native `30 fps` default or native `24 fps` for all-Flow episodes) classical Chinese poetry appreciation videos in both appreciation and recitation editions in a locked **Light Chaser theatrical 3D Guofeng animation** (visual references include 《长安三万里》 and 《白蛇：浮生》) aesthetic for adult domestic video audiences (Douyin / Xigua / Toutiao / Xiaohongshu; optional Bilibili / WeChat Channels; YouTube excluded) — powered primarily by **Google Colab Pro+ full-precision cloud GPUs** (`Qwen-Image-2.1 Full BF16 2K` + `LTX-2.3 22B BF16 1080p` / `Wan 2.2 A14B FP16`) or optional subscription-backed `gflow-cli` (`omni-1.2` native `24 fps`).

Start at [SKILL.md](SKILL.md) for the complete production workflow, gates, and channel invariants.

The [poetry-video-preprocessing skill](../poetry-video-preprocessing/SKILL.md) checks an episode for duplicates, prepares the first and last image for every recitation and appreciation shot, creates the four reviewed publishing covers (each featuring a person), and reviews the cuts in both editions before animation.

The separate [poetry-video-publishing skill](../poetry-video-publishing/SKILL.md) covers authorized releases, archive verification and platform analytics. Its [example profile](../poetry-video-publishing/config/publishing-profile.json) contains generic settings. Keep account-specific profiles and release records outside the repository.

---

## Key Capabilities

- **Light Chaser Theatrical 3D Guofeng Aesthetic**: Clean, luminous Oriental 3D feature-film visual craft with historically grounded period garments, silks, headwear, and ornaments (never defaulting every cast member to coarse peasant wear), natural overcast/twilight daylight, and real shallow depth of field — strictly banning live-action photography, flat 2D linework/yellowed parchment washes, greasy dark teal-orange RPG filters, and AI plastic shine.
- **High-Spec Colab Pro+ Full-Precision Cloud Pipeline (`colab_highspec_first`)**: Runs uncompressed `Qwen-Image-2.1 Full BF16` (`2048×1152` 2K, `36` steps, lossless GPU KV cache) and `LTX-2.3 22B Distilled BF16` (`960×544 → 2× 1920×1088`, deterministic `euler`, native `30 fps`, per-shot `--length` from `--plan-clips`, `img_compression=18`) or `Wan 2.2 I2V A14B Full FP16` with zero browser reCAPTCHA friction (`gflow-cli` native `24 fps` per [gflow-cli.md](references/gflow-cli.md), `gemini-api` CLI, manual Google Flow, and local 16 GB VRAM quantized presets are optional alternatives/fallbacks).
- **Channel Character Lock + Cross-Shot Face Lock**: Anchors every occupied shot on `_channel_anchors/` (`style_anchor.jpg`, `char_style_anchor.jpg` / `char_style_anchor_female.jpg`) plus each cast member's 3-view turnaround sheet (`char_sheet_<poet>.jpg`), and enforces `character_face_qa.png`, `all_keyframes_qa.png`, and `continuity_qa.png` gates before video generation.
- **Cross-Shot Continuity Bible**: An episode `continuity_bible.json` locks props, vehicles (with required `occupants` for moving craft), costume pieces/states and sets (geography, time of day, weather, light, screen direction). Shots reference them by id so lock text is byte-identical everywhere; persistent worn/carried items are auto-included; every coverage shot is conditioned on the approved scene master (or re-frames it with `derive: true`) plus an approved object sheet; state changes need an explicit `continuity_break`. Gated by `continuity-lint`, `continuity_qa.png`, and the clip cut-pair sheet `continuity_cuts_qa.png`.
- **Full-Poem Opening Recitation First → Detailed Warm Appreciation**: Opens with a `3.50 s` Guqin/title breathing curtain-raiser, then recites **100% of the complete poem/ci uninterrupted** in CCTV-1 baritone before transitioning seamlessly into warm human storytelling appreciation — pinning the exact discussed verse in the upper-right dark-jade cinnabar rail (`.pinned-verse`) throughout each commentary section.
- **Content-Driven Flexible Shot Planning & ZERO-LOOP Hard Gate**: Never hardcodes fixed shot counts across poems of different lengths; supports both meaningful camera-scale transitions and same-scene last-frame continuations while enforcing strict single-pass forward playback (`loops=1`, `max_stretch = 1.0`) in `scripts/stabilize_and_conform.py` and `scripts/build_episode_master.py`.
- **Anti-Judder Native-FPS Conform & Single-Chunk Temporal VAE Decode**: Clips are generated natively at the manifest's `fps` (`30 fps` default for Colab `LTX-2.3`, or `24 fps` when `"fps": 24` for all-Flow episodes) and exact shot length with `temporal_size >= length` on LTX-2.3 (eliminating 56-frame `VAEDecodeTiled` velocity brakes), so the build never blends or slows frames. Stabilization is opt-in per shot, and `check_consistency.py motion` gates judder, duplicate frames, local animated-on-twos bursts, velocity hitches, global camera shake, and scene-wide background boiling.
- **Dual Editions & CCTV-1 Dual-Register Audio**: Synthesizes both Recitation Edition (pure clause-breathed baritone, `1.45–1.95 chars/s`, warm hall reverb) and Appreciation Edition (baritone full-poem first + close-miked literary female narrator with length-adaptive pacing: `3.30 chars/s` [`3.15–3.50`] baseline, automatically stepping up to `3.55` [`3.35–3.75`] / `3.75` [`3.50–3.95`] for longer concrete *意境* commentary, ceiling `<= 4.00`), blocking textbook clichés, exam-style jargon, and cheap presenter transitions (`刚刚这首 / 下面我们`).
- **Full-Poem Closing Showcase**: Reserves the final `5.5–7.5 s` to display 100% of the complete original poem/ci in vertical Right-to-Left `Noto Serif SC` + `Ma Shan Zheng` calligraphy with cinnabar seal.
- **100% Commercial-Safe SIL OFL Typography & Unified Subtitles**: Bundled SIL OFL 1.1 fonts (`Ma Shan Zheng`, `Source Han Serif SC Heavy`, `Noto Serif SC`, `LXGW WenKai`) with automated font-license, role-scale, and single-style `.cap-cue` caption auditing.
- **Mandatory publish kit.** Production copies the four approved JPEGs from the [preprocessing package](../poetry-video-preprocessing/SKILL.md#publishing-covers) into `publish_kit/` and writes `publish_copy.md` with master-synced chapters. The publish-kit check compares the cover hashes against the handoff before release approval.
- **Environment-Driven Staged Delivery**: Zero hardcoded paths — stages both rendered masters, QA sheets, cut reviews, materials, and `publish_kit/` into `$POETRY_VIDEO_REVIEW_DIR/<slug>/` and moves user-approved episodes into `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`.

---

## Resource locations

Run the commands below from the production skill directory. Production scripts, motion and voice guides, voice anchors, the pronunciation glossary and the bundled compositor runtime live here. The [shared assets](../shared/assets) contain episode templates and fonts. The [shared references](../shared/references) contain the art, continuity, QA and release-kit guidance. See the [repository overview](../README.md) for the three skill entry points.

## Environment Variables

All external paths and tool locations are configurable via environment variables (no hardcoded machine or NAS paths):

| Variable | Purpose | Default / Fallback |
| :--- | :--- | :--- |
| `POETRY_VIDEO_DELIVERY_ROOT` | Parent directory for all channel storage | Set in the environment or configure the stage paths individually |
| `POETRY_VIDEO_ANCHOR_DIR` | Authoritative channel visual anchors (`_channel_anchors/`: `style_anchor.jpg`, `char_style_anchor.jpg`, `char_style_anchor_female.jpg`, review-only `reject_cg_examples.jpg`, `anchors.json`) | `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors` |
| `POETRY_VIDEO_PREPROCESS_DIR` | Active creator-confirmed storyboard packages waiting for production (read-only during Steps 1–7; archived out via `archive-preprocess` after interactive confirmation) | `<POETRY_VIDEO_DELIVERY_ROOT>/预处理` |
| `POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR` | Archived preprocessing packages whose videos have already been produced (`deliver_episode.py archive-preprocess`) | `<POETRY_VIDEO_DELIVERY_ROOT>/预处理归档` or sibling `预处理归档` of `预处理` |
| `POETRY_VIDEO_PREPROCESS_WORK_DIR` | Local preprocessing workspace root (working previews, cover-only receipts, and legacy v1/v2 clean-plate fallback) | `./work/poetry-previews` |
| `POETRY_VIDEO_REVIEW_DIR` | Target directory for rendered episodes awaiting review (`<dir>/<slug>/`) | `<POETRY_VIDEO_DELIVERY_ROOT>/待评审` |
| `POETRY_VIDEO_PUBLISH_DIR` | Target directory for user-approved episodes ready to publish | `<POETRY_VIDEO_DELIVERY_ROOT>/待发布` |
| `POETRY_VIDEO_ARCHIVE_DIR` | Target directory for confirmed published episodes & `已发布诗词索引.md` | `<POETRY_VIDEO_DELIVERY_ROOT>/已发布` or sibling `已发布` of `待发布` |
| `POETRY_VIDEO_EXPORT_DIR` | Channel-level artwork exports such as avatars and banners | `<POETRY_VIDEO_DELIVERY_ROOT>/exports` |
| `POETRY_VIDEO_CHROMIUM` | Optional explicit browser binary for finale card rendering and named-master verification | Auto-detected Chrome / Edge / Chromium |
| `HYPERFRAMES_CMD` | Path to HyperFrames CLI binary | `hyperframes` on `PATH` |
| `FFMPEG_BIN` | Path to `ffmpeg` executable | `ffmpeg` on `PATH` |
| `POETRY_AIPIPE_ROOT` | Path to `ai-pipeline` (`aipipe`) directory for Colab/ComfyUI compute routing | `PYTHONPATH` |
| `POETRY_COLAB_CLI` | Path to Google Colab CLI (`colab`, `google-colab-cli`; see [colab-cli.md](references/colab-cli.md)) | `colab` on `PATH` |
| `POETRY_COLAB_MODELS_DIR` | Optional pre-mounted Google Drive / remote cache directory for Colab ComfyUI model weights (unattended CLI sessions stage weights directly to `/content/models_active` via `aria2c`; never call interactive `colab drivemount`) | `/content/models_active` |
| `GFLOW_CLI_HOME` | Optional Google Flow CLI (`gflow-cli`; see [gflow-cli.md](references/gflow-cli.md)) home holding `.env`, SQLite catalog, and signed-in Chrome profiles (never commit profiles) | `%LOCALAPPDATA%\ffroliva\gflow-cli` (Windows) |
| `GFLOW_CLI_BROWSER_PROXY` | Optional credential-free proxy (`http://host:port` or `socks5://host:port`) for `gflow-cli` browsers when not using a transparent gateway (export matching `HTTPS_PROXY` in shell/MCP env; route `labs.google` + `flow.google.com` through the same exit) | Unset (uses system/gateway routing) |
| `POETRY_QWEN3_TTS_DIR` | Parent directory containing `Qwen3-TTS-12Hz-1.7B-*` weights | `$AI_MODELS_ROOT` or `./models` |
| `INDEXTTS_ROOT` | Path to local IndexTTS-2.5 directory (for `<字|PINYIN>` polyphone patching) | `./tools/indextts2` |
| `POETRY_GSAP_JS` | Custom path to `gsap.min.js` | Bundled `assets/vendor/gsap.min.js` |

---

## Quick Verification & Delivery Commands

```bash
# Check published index (已发布诗词索引.md) & queued folders before planning a new poem
python scripts/deliver_episode.py status
python scripts/deliver_episode.py check-duplicate --author "<author>" --poem-title "<poem_title>"

# Validate narration script, polyphones, visual prompts, SIL OFL fonts, and unified captions
python scripts/check_consistency.py script <script.txt>
python scripts/check_consistency.py appreciation <appreciation-voice-plan.json> --manifest <appreciation-edit.json>
python scripts/check_consistency.py polyphone <script.txt>
python scripts/check_consistency.py style-prompt --character <positive-prompt.txt>
python scripts/check_consistency.py footwear <positive-prompt.txt>
python scripts/check_consistency.py fonts <hyperframes_project_dir>
python scripts/check_consistency.py captions <hyperframes_project_dir>

# Build face-likeness and whole-storyboard QA sheets before any I2V (or audit staged 1920x1080 preprocessing PNGs against handoff.json — blocks all thumbnails!)
python scripts/check_consistency.py preprocess-frames <staged_frames_dir> --preprocess-handoff <package>/qa/preprocess/handoff.json --manifest <episode_manifest.json>
python scripts/check_consistency.py keyframe-sheet --reference <char_sheet.jpg> --inputs <character_keyframes...> --output qa/character_face_qa.png
python scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output qa/all_keyframes_qa.png

# Continuity & clip motion QA
python scripts/check_consistency.py continuity-lint <keyframes_spec.json> --check-files
python scripts/check_consistency.py continuity-sheet --spec <keyframes_spec.json> --output qa/continuity_qa.png
python scripts/check_consistency.py motion <clips_dir> --fps <30|24>
python scripts/check_consistency.py continuity-clips --manifest <episode_manifest.json> --spec <keyframes_spec.json>

# Size clips, then build each 1920x1080 native-fps ZERO-LOOP master + edition-named QA sheets (renders locally; does not auto-stage unless --stage is passed)
python scripts/build_episode_master.py --manifest <episode_manifest.json> --plan-clips
python scripts/build_episode_master.py --manifest <episode_manifest.json>

# Audit the four confirmed preprocessing JPEGs + publish_copy.md, then stage BOTH editions for review
python scripts/check_consistency.py publish-kit <episode_dir>/publish_kit --preprocess-handoff <package>/qa/preprocess/handoff.json
python scripts/deliver_episode.py stage --slug "<episode_slug>" --master <appreciation_master.mp4> --extra-masters <recitation_master.mp4> --qa-dir <appreciation_qa> --cut-review-dir <recitation_qa> --publish-kit-dir <episode_dir>/publish_kit --preprocess-handoff <package>/qa/preprocess/handoff.json

# Promote an approved episode (both masters + QA + publish_kit) from review to publish directory
python scripts/deliver_episode.py approve --slug "<episode_slug>"

# At the final step, ONLY after interactive user confirmation, move produced materials out of 预处理 into 预处理归档
python scripts/deliver_episode.py archive-preprocess --slug "<episode_slug>" --yes
```

---

## Licenses

- **Fonts (`../shared/assets/fonts/`)**: 100% **SIL Open Font License 1.1 (OFL)** — commercial-safe (`Ma Shan Zheng`, `Source Han Serif SC`, `Noto Serif SC`, `LXGW WenKai`). License files are included in `../shared/assets/fonts/`.
- **Voice Anchors (`assets/voice-anchors/`)**: 100% synthetic original timbres generated with Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign` (zero third-party or celebrity voice sampling).
