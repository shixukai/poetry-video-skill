# poetry-video-production

A reusable Agent Skill (`poetry-video-production`, **v2.4.0**) for planning, animating, narrating, compositing, and delivering serialized `16:9` (`1920×1080`) classical Chinese poetry appreciation videos in both appreciation and recitation editions in a locked **Light Chaser theatrical 3D Guofeng animation** (visual references include 《长安三万里》 and 《白蛇：浮生》) aesthetic for adult domestic video audiences (Douyin / Xigua / Toutiao / Bilibili) — powered primarily by **Google Colab Pro+ full-precision cloud GPUs** (`Qwen-Image-2.1 Full BF16 2K` + `LTX-2.3 22B BF16 1080p` / `Wan 2.2 A14B FP16`).

Start at [SKILL.md](SKILL.md) for the complete 10-law production specification and workflow.

The [poetry-video-preprocessing skill](../poetry-video-preprocessing/SKILL.md) checks an episode for duplicates, prepares the first and last image for every recitation and appreciation shot, and reviews the cuts in both editions before animation.

The separate [poetry-video-publishing skill](../poetry-video-publishing/SKILL.md) covers authorized releases, archive verification and platform analytics. Its [example profile](../poetry-video-publishing/config/publishing-profile.json) contains generic settings. Keep account-specific profiles and release records outside the repository.

---

## Key Capabilities

- **Light Chaser Theatrical 3D Guofeng Aesthetic**: Clean, luminous Oriental 3D feature-film visual craft with authentic matte woven robes, natural overcast/twilight daylight, and real shallow depth of field — strictly banning live-action photography, flat 2D linework/yellowed parchment washes, greasy dark teal-orange RPG filters, and AI plastic shine.
- **High-Spec Colab Pro+ Full-Precision Cloud Pipeline (`colab_highspec_first`)**: Runs uncompressed `Qwen-Image-2.1 Full BF16` (`2048×1152` 2K, `36` steps, lossless GPU KV cache) and `LTX-2.3 22B Distilled BF16` (`960×544 → 2× 1920×1088`, native `30 fps`, per-shot `--length` from `--plan-clips`, `img_compression=18`) or `Wan 2.2 I2V A14B Full FP16` with zero browser reCAPTCHA friction (`gemini-api` CLI, subscription-backed `gflow-cli` per [gflow-cli.md](references/gflow-cli.md), manual Google Flow, and local 16 GB VRAM quantized presets are optional alternatives/fallbacks).
- **Character-Free Style Anchor + Cross-Shot Face Lock**: Pairs a character-free 3D Guofeng style anchor (`image_1`) with a per-poet 3-view turnaround sheet (`char_sheet_<poet>.jpg`, `image_2`) on character shots, and enforces both `character_face_qa.png` and `all_keyframes_qa.png` gates before video generation.
- **Cross-Shot Continuity Bible**: An episode `continuity_bible.json` locks props, vehicles, costume pieces/states and sets (geography, time of day, weather, light, screen direction). Shots reference them by id so lock text is byte-identical everywhere; persistent worn/carried items are auto-included; every coverage shot is conditioned on the approved scene master (or re-frames it with `derive: true`) plus an approved object sheet; state changes need an explicit `continuity_break`. Gated by `continuity-lint`, `continuity_qa.png`, and the clip cut-pair sheet `continuity_cuts_qa.png`.
- **Full-Poem Opening Recitation First → Detailed Warm Appreciation**: Opens with a `3.50 s` Guqin/title breathing curtain-raiser, then recites **100% of the complete poem/ci uninterrupted** in CCTV-1 baritone before transitioning seamlessly into warm human storytelling appreciation — pinning the exact discussed verse in the upper-right dark-jade cinnabar rail (`.pinned-verse`) throughout each commentary section.
- **Content-Driven Flexible Shot Planning & ZERO-LOOP Hard Gate**: Never hardcodes fixed shot counts across poems of different lengths; supports both meaningful camera-scale transitions and same-scene last-frame continuations while enforcing strict single-pass forward playback (`loops=1`, `max_stretch = 1.0`) in `scripts/stabilize_and_conform.py` and `scripts/build_episode_master.py`.
- **Anti-Judder Native 30 fps & Single-Chunk Temporal VAE Decode**: Clips are generated at the 30 fps master rate and exact shot length with `temporal_size >= length` (eliminating 56-frame `VAEDecodeTiled` velocity brakes), so the build never blends or slows frames (the old `vidstab` + `framerate=30` chain measurably caused 6–12 Hz judder). Stabilization is opt-in per shot, and `check_consistency.py motion` gates judder, duplicate frames, local animated-on-twos bursts, velocity hitches, shake and wobble.
- **Dual Editions & CCTV-1 Dual-Register Audio**: Synthesizes both Recitation Edition (pure clause-breathed baritone, `1.45–1.95 chars/s`, warm hall reverb) and Appreciation Edition (baritone full-poem first + close-miked literary female narrator, target `3.30 chars/s` within `3.15–3.50`), blocking textbook clichés, exam-style jargon, and cheap presenter transitions (`刚刚这首 / 下面我们`).
- **Full-Poem Closing Showcase**: Reserves the final `5.5–7.5 s` to display 100% of the complete original poem/ci in vertical Right-to-Left `Noto Serif SC` + `Ma Shan Zheng` calligraphy with cinnabar seal.
- **100% Commercial-Safe SIL OFL Typography**: Bundled SIL OFL 1.1 fonts (`Ma Shan Zheng`, `Source Han Serif SC Heavy`, `Noto Serif SC`, `LXGW WenKai`) with automated font-license & file-existence auditing.
- **Mandatory publish kit.** Production copies the four approved JPEGs from the [preprocessing package](../poetry-video-preprocessing/SKILL.md#publishing-covers) into `publish_kit/` and writes `publish_copy.md` with master-synced chapters. The publish-kit check compares the cover hashes against the handoff before release approval.
- **Environment-Driven Staged Delivery**: Zero hardcoded paths — automatically stages rendered masters, QA sheets, materials, and `publish_kit/` into `$POETRY_VIDEO_REVIEW_DIR/<slug>/` and moves user-approved episodes into `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`.

---

## Resource locations

Run the commands below from the production skill directory. Production scripts, motion and voice guides, voice anchors, the pronunciation glossary and the bundled compositor runtime live here. The [shared assets](../shared/assets) contain episode templates and fonts. The [shared references](../shared/references) contain the art, continuity, QA and release-kit guidance. See the [repository overview](../README.md) for the three skill entry points.

## Environment Variables

All external paths and tool locations are configurable via environment variables (no hardcoded machine or NAS paths):

| Variable | Purpose | Default / Fallback |
| :--- | :--- | :--- |
| `POETRY_VIDEO_DELIVERY_ROOT` | Parent directory for all channel storage | Set in the environment or configure the stage paths individually |
| `POETRY_VIDEO_PREPROCESS_DIR` | Creator-confirmed storyboard packages (read-only for production) | `<POETRY_VIDEO_DELIVERY_ROOT>/预处理` |
| `POETRY_VIDEO_REVIEW_DIR` | Target directory for rendered episodes awaiting review (`<dir>/<slug>/`) | `<POETRY_VIDEO_DELIVERY_ROOT>/待评审` |
| `POETRY_VIDEO_PUBLISH_DIR` | Target directory for user-approved episodes ready to publish | `<POETRY_VIDEO_DELIVERY_ROOT>/待发布` |
| `POETRY_VIDEO_ARCHIVE_DIR` | Target directory for confirmed published episodes & `已发布诗词索引.md` | `<POETRY_VIDEO_DELIVERY_ROOT>/已发布` or sibling `已发布` of `待发布` |
| `POETRY_VIDEO_EXPORT_DIR` | Channel-level artwork exports such as avatars and banners | `<POETRY_VIDEO_DELIVERY_ROOT>/exports` |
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

# Validate narration script (blocks textbook & exam-style jargon), polyphones, and SIL OFL fonts
python scripts/check_consistency.py script <script.txt>
python scripts/check_consistency.py appreciation <appreciation-voice-plan.json> --manifest <appreciation-edit.json>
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

# Audit the four confirmed preprocessing JPEGs and the master-synced publishing copy
# Copy the four JPEGs in <package>/covers/ into <episode_dir>/publish_kit/.
python scripts/check_consistency.py publish-kit <episode_dir>/publish_kit --preprocess-handoff <package>/qa/preprocess/handoff.json

# Promote an approved episode (master + QA + publish_kit) from review to publish directory
python scripts/deliver_episode.py approve --slug "<episode_slug>"
```

---

## Licenses

- **Fonts (`../shared/assets/fonts/`)**: 100% **SIL Open Font License 1.1 (OFL)** — commercial-safe (`Ma Shan Zheng`, `Source Han Serif SC`, `Noto Serif SC`, `LXGW WenKai`). License files are included in `../shared/assets/fonts/`.
- **Voice Anchors (`assets/voice-anchors/`)**: 100% synthetic original timbres generated with Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign` (zero third-party or celebrity voice sampling).
