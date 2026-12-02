# Publish Kit — Commercial-Safe Covers & Multi-Platform Copy

Command examples use the repository root as their working directory.

Every episode MUST produce a complete, visually inspected `publish_kit/` directory **before** final review sign-off and promotion to `$POETRY_VIDEO_PUBLISH_DIR`.

## Required Deliverables (`<episode_dir>/publish_kit/`)

1. **Cover A (`cover_16x9_A_<variant_or_slug>.jpg`, default `cover_16x9_A_poetic.jpg`, `1920×1080`)** — Poetic vertical calligraphy + cinnabar seal edition for `16:9` horizontal cover slots (Douyin / Xigua / Toutiao / Bilibili).
2. **Cover B (`cover_16x9_B_<variant_or_slug>.jpg`, default `cover_16x9_B_emotional.jpg`, `1920×1080`)** — High-CTR emotional portrait + bold two-line hook edition for `16:9` horizontal A/B testing.
3. **Xiaohongshu `4:3` Cover (`cover_4x3_xiaohongshu.jpg`, `1440×1080`)** — Independently composed `4:3` landscape cover for Xiaohongshu (paired with the `1920×1080` 16:9 landscape master; supports `"emotional"` and `"poetic"` layouts).
4. **Vertical `3:4` Cover (`cover_3x4_vertical.jpg`, `1080×1440`)** — `3:4` vertical movie-poster composition for Douyin / Toutiao / WeChat Channels mobile feed slots (do NOT use `3:4` for Xiaohongshu).
5. **Multi-platform copy (`publish_copy.md`).** Prepare paste-ready Chinese titles, descriptions, verified chapters, tags and a pinned comment for both the appreciation and recitation editions. Cover Douyin Creator Center and its Xigua Video, Toutiao and Fanqie Novel destinations, plus Xiaohongshu. Include Bilibili and WeChat Channels when requested. YouTube is outside the release scope.

## Cover Design & Typography Invariants

- The [preprocessing cover workflow](../../poetry-video-preprocessing/references/workflow.md#publishing-covers) owns source selection, layout, rendering and visual review. Each final JPEG must show a recognizable person, including the poetic A variant and covers for scenery-only edits.
- **100% bundled SIL OFL fonts only:** `MaShanZheng-Regular.ttf` (brush title & seal), `SourceHanSerifSC-Heavy.ttf` (high-impact verse/hook lines), `LXGWWenKai-Medium.ttf` (badges, metadata, quotes).
- **Pure-Hanzi guard for `SourceHanSerifSC-Heavy.ttf`:** the bundled heavy serif subset lacks ASCII spaces, middots (`·`), pipes (`|`), Latin letters, and digits, which render as `□` tofu boxes. Pass **strictly pure Hanzi** to `SourceHanSerifSC-Heavy.ttf` and put any mixed line (`EP01`, `·`, `|`, years) in `LXGWWenKai-Medium.ttf`.
- **Zero overlap on subject:** never let title, hook, or subtitle touch the poet's face, headwear, or silhouette. For `cover_3x4_vertical.jpg`, select a wide keyframe with open sky/mist across the top 35% headroom. Use `dark_theme: true` / `top_dark: true` for night poems.
- **Public brand safety:** NEVER print third-party animation studio or internal style-benchmark names (e.g. `追光`, `Light Chaser`, `Pixar`, `Ghibli`, `Disney`, `迪士尼`) on public thumbnails or copy. Keep public badges strictly channel-native (`古诗词赏析 · EP0X`, `国风动画 · 古诗词赏析 EP0X`).
- **Preprocessing visual review.** Open all four exported JPEGs at phone size and check the visible person, crop, lettering, glyphs and margins in each. Show all four with the local preview for creator confirmation.

## Multi-Platform Copy Invariants (`publish_copy.md`)

- **Douyin Creator Center** (primary route for Douyin, Xigua Video, Toutiao and Fanqie Novel)
  - Write separate, searchable titles for the appreciation and recitation editions, each at most 30 code points. Use the poem or poet’s name and keep the wording warm and restrained.
  - Concise literary description (`<= 1000` codepoints including tags, zero `@` mentions) with vivid, non-spoiling opening lines 1–2, full original poem/ci, core tags (`#古诗词` etc.), and one copy-ready interactive **pinned comment (`置顶评论`)** inviting personal resonance or next-poem requests.
  - **Resolution honesty:** never claim `4K` in titles or descriptions when the rendered master is `1080p`.
- **Xiaohongshu** (mandatory)
  - 3 short hook titles (clearly distinguishing `赏析` vs `纯享朗诵` when needed), restrained literary body copy (matching the episode's emotional arc without exam jargon), clean hashtags (`#古诗词`, poet/poem/dynasty), and a resonance question or next-poem prompt.
- **Bilibili and WeChat Channels** (optional — include when requested)
  - Bilibili: 3–5 candidate titles covering narrative storytelling, emotional resonance, and classic collection angles; recommended category (e.g. `人文历史 → 文学 / 古诗词`), concise description, full original poem/ci, 8–10 tags, interactive pinned comment, and exact chapter table (`00:00`, opening recitation start, each story/appreciation beat, closing full-poem showcase card) computed from the episode's actual `voice_summary.json` + `voice_offset_s` (and `finale_start`) — never guessed.
  - WeChat Channels: short literary hook titles, concise body copy, and clean hashtags.
- **Read the copy aloud.** What could a viewer tell a friend in one sentence about this particular poem? For 《游园不值》, “他没能进园，却从墙头那一枝红杏，看见了满园春色。” The poem can supply wonder, surprise, solitude or quiet grief. Choose the feeling the words and finished film actually convey.
- **Script parity:** historical dates, place names, and poet age in `publish_copy.md` MUST match the narrated episode script verbatim. YouTube copy is not required.

## Gate & Staging

Copy all four JPEGs together. Both the publish-kit check and staging compare them with a confirmed preprocessing receipt. They can locate a delivered package by its standard episode name. For a standalone cover commission, pass the confirmed local `qa/preprocess/cover_handoff.json` to `--preprocess-handoff`. A new crop or replacement goes back through preprocessing review and creator confirmation.

```bash
# Copy the four confirmed JPEGs from <package>/covers/ into <episode_dir>/publish_kit/.
python poetry-video-production/scripts/check_consistency.py publish-kit <episode_dir>/publish_kit --preprocess-handoff <package>/qa/preprocess/handoff.json
python poetry-video-production/scripts/deliver_episode.py stage \
  --slug "<episode_slug>" \
  --master <appreciation_master.mp4> \
  --extra-masters <recitation_master.mp4> \
  --qa-dir <appreciation_qa_dir> \
  --cut-review-dir <recitation_qa_dir> \
  --publish-kit-dir <episode_dir>/publish_kit \
  --preprocess-handoff <package>/qa/preprocess/handoff.json \
  --script-dir <script_dir> \
  --audio-dir <audio_dir> \
  --keyframes-dir <keyframes_dir> \
  --clips-dir <clips_dir>
```

`poetry-video-production/scripts/deliver_episode.py approve` refuses to promote an episode to `$POETRY_VIDEO_PUBLISH_DIR` unless `publish_kit/` (covers + `publish_copy.md`) is present inside the review folder.
