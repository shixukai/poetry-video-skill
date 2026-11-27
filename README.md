# poetry-video-skill

A production-ready Agent Skill (`poetry-video-production`, **v1.6 Golden Master**) for planning, animating, narrating, compositing, and delivering serialized `16:9` (`1920×1080`, `30 fps`) classical Chinese poetry appreciation videos in a locked **Cinema-Grade Painterly Guofeng (电影厚涂新国风 · 动画电影级)** aesthetic for adult Bilibili / YouTube audiences.

Start at [SKILL.md](SKILL.md) for the complete 10-law production specification and workflow.

---

## Key Capabilities (`v1.6` Golden Master)

- **Full-Poem Opening Recitation First → Warm Appreciation (`开篇先通读全诗词，再入娓娓赏析`)**: Opens with a `3.50 s` Guqin/title breathing curtain-raiser, then recites **100% of the complete poem/ci uninterrupted** in CCTV-1 baritone across `2–4` non-repeating cinematic beats before transitioning seamlessly into warm human storytelling appreciation — pinning the exact discussed verse in the upper-right dark-jade cinnabar rail (`.pinned-verse`) throughout each commentary section.

- **Character-Sheet Face Lock (`人物定妆三视图 · 跨镜面容锁死`)**: Requires a canonical 3-view character turnaround sheet (`char_sheet_<poet>.jpg`) per poet, reference-conditions every character keyframe on that sheet, and enforces a side-by-side Face Likeness QA Grid before animation.
- **ZERO-LOOP Hard Gate (`严禁画面循环 / 一镜不过十秒`)**: Every LTX-2 clip plays strictly forward once (`loops=1`, `max_stretch <= 1.42x`), enforced in code by `scripts/stabilize_and_conform.py` and `scripts/build_episode_master.py`. Long commentary beats split across 2–3 distinct camera scales, plus a dedicated serene finale shot.
- **Anti-Jitter Stabilization & Fluid 30 fps Conform**: Two-pass `vidstab` (`smoothing=30`) + motion-interpolated `framerate=30` removes diffusion micro-tremor without frame-doubling judder.
- **3.5 s Breathing Curtain-Raiser & Persistent Pinned Verse Anchor**: Opens with `3.50 s` of Guqin/Xiao + ambience + brush title reveal before recitation begins; pins the recited verse in the upper-right dark-jade cinnabar rail (`.pinned-verse`) throughout all appreciation sub-shots until the next verse begins.
- **CCTV-1 Dual-Register & Dual-Soundstage Audio**: Frozen synthetic baritone (recitation, warm hall reverb) + poised literary female narrator (dry close-mic storytelling, `2.40–3.05 chars/s`), banning mechanical exam-style jargon (`诗眼落在` / `颈联` / `以动衬静`).
- **Full-Poem Closing Showcase (`片尾全诗/全词典藏落版`)**: Reserves the final `5.5–7.5 s` to display 100% of the complete original poem/ci in vertical Right-to-Left `Noto Serif SC` + `Ma Shan Zheng` calligraphy with cinnabar seal.
- **100% Commercial-Safe SIL OFL Typography**: Bundled SIL OFL 1.1 fonts (`Ma Shan Zheng`, `Source Han Serif SC Heavy`, `Noto Serif SC`, `LXGW WenKai`) with automated font-license & file-existence auditing.
- **Environment-Driven Staged Delivery**: Zero hardcoded paths — automatically stages rendered masters + materials into `$POETRY_VIDEO_REVIEW_DIR/<slug>/` and moves user-approved episodes into `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`.

---

## Repository Structure

```text
poetry-video-skill/
├── SKILL.md                             # Main Skill contract (v1.5 Golden Master)
├── agents/openai.yaml                   # Agent metadata
├── config/
│   ├── brand-tokens.json                # Locked style DNA, audio/video specs, delivery env vars
│   ├── polyphone-glossary.json          # Classical Chinese polyphone pronunciation rules
│   └── series-plan.json                 # Cross-episode series cadence plan
├── references/
│   ├── art-bible.md                     # Direction B painterly Guofeng & Face Lock guide
│   ├── motion-and-layout.md             # ZERO-LOOP, vidstab, LTX-2 pure-positive prompt discipline, pinned verse
│   ├── script-and-voice.md              # Warm storytelling narration, bans on exam jargon, dual-soundstage DSP
│   └── quality-and-consistency-gate.md  # Automated audits, visual QA, and env-driven delivery lifecycle
├── scripts/
│   ├── build_episode_master.py          # End-to-end HyperFrames master builder + QA + auto-staging
│   ├── stabilize_and_conform.py         # ZERO-LOOP hard gate + 2-pass vidstab + fluid 30 fps conform
│   ├── gen_ltx2_i2v.py                  # Colab-first LTX-2 / LTX-2.3 I2V client (supports multi-GPU direct URL)
│   ├── synthesize_cctv_dual_register.py # Dual-register Qwen3-TTS voice cloner + dual-soundstage DSP
│   ├── synthesize_poetry_emo_voice.py   # IndexTTS-2.5 polyphone-override voice patcher
│   ├── synthesize_poetry_qwen3_tts.py   # CustomVoice Qwen3-TTS synthesizer
│   ├── build_25d_layers.py              # Depth-layer parallax helper
│   ├── check_consistency.py             # Script, polyphone, SIL OFL font, video/LUFS, and contact-sheet QA
│   └── deliver_episode.py               # Env-driven staging (`stage`) and release promotion (`approve`)
└── assets/
    ├── episode-template.json            # Episode manifest template
    ├── fonts/                           # Bundled SIL OFL 1.1 CJK fonts + license notices
    ├── style-anchor/                    # Direction B visual anchor frames
    ├── vendor/gsap.min.js               # Bundled GSAP runtime for HyperFrames animations
    └── voice-anchors/                   # 100% synthetic Qwen3-TTS VoiceDesign dry anchors + metadata
```

---

## Environment Variables

All external paths and tool locations are configurable via environment variables (no hardcoded machine or NAS paths):

| Variable | Purpose | Default / Fallback |
| :--- | :--- | :--- |
| `POETRY_VIDEO_REVIEW_DIR` | Target directory for rendered episodes awaiting review (`<dir>/<slug>/`) | `<POETRY_VIDEO_DELIVERY_ROOT>/待评审` |
| `POETRY_VIDEO_PUBLISH_DIR` | Target directory for user-approved episodes ready to publish | `<POETRY_VIDEO_DELIVERY_ROOT>/待发布` |
| `POETRY_VIDEO_DELIVERY_ROOT` | Optional parent root when review/publish dirs aren't set separately | *(disabled if unset)* |
| `HYPERFRAMES_CMD` | Path to HyperFrames CLI binary | `hyperframes` on `PATH` |
| `FFMPEG_BIN` | Path to `ffmpeg` executable | `ffmpeg` on `PATH` |
| `POETRY_AIPIPE_ROOT` | Path to `ai-pipeline` (`aipipe`) directory for Colab/ComfyUI compute routing | `PYTHONPATH` |
| `POETRY_COLAB_CLI` | Path to Google Colab CLI (`colab`) | `colab` on `PATH` |
| `POETRY_QWEN3_TTS_DIR` | Parent directory containing `Qwen3-TTS-12Hz-1.7B-*` weights | `$AI_MODELS_ROOT` or `./models` |
| `INDEXTTS_ROOT` | Path to local IndexTTS-2.5 directory (for polyphone patching) | `./tools/indextts2` |
| `POETRY_GSAP_JS` | Custom path to `gsap.min.js` | Bundled `assets/vendor/gsap.min.js` |

---

## Quick Verification & Delivery Commands

```bash
# Validate scripts & fonts
python scripts/check_consistency.py polyphone --script <script.txt>
python scripts/check_consistency.py fonts <hyperframes_project_dir>

# Build a complete 1920x1080 30fps ZERO-LOOP master + QA grids + stage to review dir
python scripts/build_episode_master.py --manifest <episode_manifest.json>

# Promote an approved episode from review to publish directory
python scripts/deliver_episode.py approve --slug "EP01_苏轼_定风波"
```

---

## Licenses

- **Fonts (`assets/fonts/`)**: 100% **SIL Open Font License 1.1 (OFL)** — commercial-safe (`Ma Shan Zheng`, `Source Han Serif SC`, `Noto Serif SC`, `LXGW WenKai`). License files are included in `assets/fonts/`.
- **Voice Anchors (`assets/voice-anchors/`)**: 100% synthetic original timbres generated with Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign` (zero third-party or celebrity voice sampling).
