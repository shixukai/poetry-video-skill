# Publish Kit — Commercial-Safe Covers & Multi-Platform Copy

Every episode MUST produce a complete, visually inspected `publish_kit/` directory **before** final review sign-off and promotion to `$POETRY_VIDEO_PUBLISH_DIR`.

## Required Deliverables (`<episode_dir>/publish_kit/`)

1. **Cover A (`cover_16x9_A_<slug>.jpg`, `1920×1080`)** — Poetic vertical calligraphy + cinnabar seal edition for Bilibili humanistic collections and YouTube.
2. **Cover B (`cover_16x9_B_<slug>.jpg`, `1920×1080`)** — High-CTR emotional portrait + bold two-line hook edition for Bilibili / YouTube A/B testing.
3. **Vertical Cover (`cover_3x4_vertical.jpg`, `1080×1440`)** — 3:4 movie-poster composition for Xiaohongshu, WeChat Channels, and mobile feeds.
4. **Multi-Platform Copy (`publish_copy.md`)** — Ready-to-paste titles, descriptions, verified chapter timestamps, tags, and interactive pinned comment for **Bilibili**, **YouTube** (CN/EN bilingual), and **Xiaohongshu / WeChat Channels / Douyin** — explicitly covering **both** the main **赏析版 (Appreciation Edition)** and the short-form pure **朗诵版 (Recitation Edition)** so creators can dual-publish or pair long-form + short-form feeds.

## Cover Design & Typography Invariants

- **Generate with `scripts/build_publish_covers.py --spec <publish_covers.json>`** (schema: [publish-covers-template.json](../assets/publish-covers-template.json)).
- **100% bundled SIL OFL fonts only:** `MaShanZheng-Regular.ttf` (brush title & seal), `SourceHanSerifSC-Heavy.ttf` (high-impact verse/hook lines), `LXGWWenKai-Medium.ttf` (badges, metadata, quotes).
- **Pure-Hanzi guard for `SourceHanSerifSC-Heavy.ttf`:** the bundled heavy serif subset lacks ASCII spaces, middots (`·`), pipes (`|`), Latin letters, and digits, which render as `□` tofu boxes. Pass **strictly pure Hanzi** to `SourceHanSerifSC-Heavy.ttf` and put any mixed line (`EP01`, `·`, `|`, years) in `LXGWWenKai-Medium.ttf`.
- **Zero overlap on subject:** never let title, hook, or subtitle touch the poet's face, headwear, or silhouette. For `cover_3x4_vertical.jpg`, select a wide keyframe with open sky/mist across the top 35% headroom. Use `dark_theme: true` / `top_dark: true` for night poems.
- **Public brand safety:** NEVER print third-party animation studio or internal style-benchmark names (e.g. `追光`, `Light Chaser`, `Pixar`, `Ghibli`) on public thumbnails or copy. Keep public badges strictly channel-native (`古诗词赏析 · EP0X`, `国风动画 · 古诗词赏析 EP0X`).
- **Mandatory visual inspection:** open and inspect all 3 rendered JPEGs before staging. Re-render immediately if any glyph, halo, crop, or margin looks crowded or unaligned.

## Multi-Platform Copy Invariants (`publish_copy.md`)

- **Bilibili:**
  - 3–5 candidate titles covering narrative storytelling, emotional resonance, and classic collection angles (warm, restrained, zero clickbait shouting).
  - Recommended category (e.g. `人文历史 → 文学 / 古诗词`), concise description, full original poem/ci, 8–10 tags, and one interactive pinned comment inviting reflection + next-episode requests.
  - Exact chapter table (`00:00`, opening recitation start, each story/appreciation beat, closing full-poem showcase card) computed from the episode's actual `voice_summary.json` + `voice_offset_s` (and `finale_start`) — never guessed.
- **YouTube:**
  - 3 candidate titles (Chinese-first + concise English subtitle/poem title).
  - Bilingual CN/EN description with exact **YouTube Chapters** starting at `0:00`, original poem text, and bilingual tags.
  - **Resolution honesty:** never claim `4K` in titles or descriptions when the rendered master is `1080p`.
- **Xiaohongshu / WeChat Channels / Douyin:**
  - 3 short hook titles, restrained literary body copy (matching the episode's emotional arc without exam jargon), and clean hashtags.
- **Script parity:** historical dates, place names, and poet age in `publish_copy.md` MUST match the narrated episode script verbatim.

## Gate & Staging

```bash
python scripts/build_publish_covers.py --spec <episode_dir>/publish_covers.json
python scripts/check_consistency.py publish-kit <episode_dir>/publish_kit
python scripts/deliver_episode.py stage \
  --slug "<episode_slug>" \
  --master <master.mp4> \
  --qa-dir <qa_dir> \
  --publish-kit-dir <episode_dir>/publish_kit \
  --script-dir <script_dir> \
  --audio-dir <audio_dir> \
  --keyframes-dir <keyframes_dir> \
  --clips-dir <clips_dir>
```

`scripts/deliver_episode.py approve` refuses to promote an episode to `$POETRY_VIDEO_PUBLISH_DIR` unless `publish_kit/` (covers + `publish_copy.md`) is present inside the review folder.
