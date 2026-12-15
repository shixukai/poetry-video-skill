# Publish Kit — Commercial-Safe Covers & Multi-Platform Copy

Command examples use the repository root as their working directory.

Every episode MUST produce a complete, visually inspected `publish_kit/` directory **before** final review sign-off and promotion to `$POETRY_VIDEO_PUBLISH_DIR`.

## Required Deliverables (`<episode_dir>/publish_kit/`)

1. **Cover A (`cover_16x9_A_<variant_or_slug>.jpg`, default `cover_16x9_A_poetic.jpg`, `1920×1080`)** — Poetic vertical calligraphy + cinnabar seal edition for `16:9` horizontal cover slots (Douyin / Toutiao / Bilibili).
2. **Cover B (`cover_16x9_B_<variant_or_slug>.jpg`, default `cover_16x9_B_emotional.jpg`, `1920×1080`)** — High-CTR emotional portrait + bold two-line hook edition for `16:9` horizontal A/B testing.
3. **Xiaohongshu `4:3` Cover (`cover_4x3_xiaohongshu.jpg`, `1440×1080`)** — Independently composed `4:3` landscape cover for Xiaohongshu (paired with the `1920×1080` 16:9 landscape master; supports `"emotional"` and `"poetic"` layouts).
4. **Vertical `3:4` Cover (`cover_3x4_vertical.jpg`, `1080×1440`)** — `3:4` vertical movie-poster composition for Douyin / Toutiao / WeChat Channels mobile feed slots (do NOT use `3:4` for Xiaohongshu).
5. **Multi-platform copy (`publish_copy.md`).** Prepare paste-ready Chinese titles, descriptions, verified chapters, tags and a pinned comment for both the appreciation and recitation editions. Cover Douyin Creator Center and its Toutiao and Fanqie Novel destinations, plus Bilibili and Xiaohongshu. Include WeChat Channels when requested. YouTube is outside the release scope.

## Cover Design & Typography Invariants

- The [preprocessing cover workflow](../../poetry-video-preprocessing/references/workflow.md#publishing-covers) owns source selection, layout, rendering and visual review. Each final JPEG must show a recognizable person, including the poetic A variant and covers for scenery-only edits.
- **100% bundled SIL OFL fonts only:** `MaShanZheng-Regular.ttf` (brush title & seal), `SourceHanSerifSC-Heavy.ttf` (high-impact verse/hook lines), `LXGWWenKai-Medium.ttf` (badges, metadata, quotes).
- **Pure-Hanzi guard for `SourceHanSerifSC-Heavy.ttf`:** the bundled heavy serif subset lacks ASCII spaces, middots (`·`), pipes (`|`), Latin letters, and digits, which render as `□` tofu boxes. Pass **strictly pure Hanzi** to `SourceHanSerifSC-Heavy.ttf` and put any mixed line (`EP01`, `·`, `|`, years) in `LXGWWenKai-Medium.ttf`.
- **Zero overlap on subject:** never let title, hook, or subtitle touch the poet's face, headwear, or silhouette. For `cover_3x4_vertical.jpg`, select a wide keyframe with open sky/mist across the top 35% headroom. Use `dark_theme: true` / `top_dark: true` for night poems.
- **One promise for both cuts.** All four JPEGs travel with both editions. Use a line, image or feeling each cut delivers. Keep badges channel-native (`古诗词`, `国风动画 · 古诗词`); put `朗诵版`, `赏析版` and any promise of commentary in the corresponding release title or copy, not the shared artwork. Check explicit overrides and older badges and taglines against the recitation alone before confirming.
- **Public brand safety:** NEVER print third-party animation studio or internal style-benchmark names (e.g. `追光`, `Light Chaser`, `Pixar`, `Ghibli`, `Disney`, `迪士尼`) on public thumbnails or copy.
- **Preprocessing visual review.** Open all four exported JPEGs at phone size and check the visible person, crop, lettering, glyphs and margins in each. Show all four with the local preview for creator confirmation.

## Multi-Platform Copy Invariants (`publish_copy.md`)

- **Shared hygiene & tone (all destinations):**
  - Keep titles, descriptions, tags and pinned comments audience-focused and restrained in literary tone — strip third-party animation studio or benchmark names (`追光`, `Light Chaser`, `Pixar`, `Ghibli`, `Disney`, etc.), software/model/render credits, and exam-style jargon (`诗眼`, `颈联`, `以动衬静`, `表现了作者`); use platform AI disclosure controls instead.
  - **Opening lines (lines 1–2):** Mobile players overlay the first two lines over the playing video. Open with vivid poetic atmosphere or the poet's real human moment rather than textbook summaries or spoiling the closing emotional turn.
  - **Search findability:** Place searchable anchor words (poem title, poet name, famous verse line, dynasty/form such as `唐诗` / `宋词`) early in the title and naturally in description/tags — never stuff unrelated trending words. `publish_copy.md` supplies stable core search anchors and poem/poet/dynasty tags, while live high-heat platform topics (`#话题` / `参与话题`) and eligible activities (`活动` / `参与活动`) are inspected and associated per platform at publishing time via `poetry-video-publishing` without displacing core anchors.
  - **Off-video pinned comment (`置顶评论`, required):** Because the film ends cleanly on the full-poem calligraphy closing card with zero verbal subscribe-begging or tail questions, every public release packages one copy-ready pinned comment (and optional closing line below line 2 of the description) using one natural move:
    1. **Personal resonance prompt:** invite viewers to recall a lived moment tied to a key verse (`你是在哪一个瞬间，突然读懂了这句「……」？评论区聊聊`),
    2. **Next-poem request:** invite viewers to nominate the next poet or poem (`下一期想听哪一首古诗词，欢迎在评论区点题`), or
    3. **Full-poem closing card tip:** gently note that the full vertical poem card sits at the end for saving/screenshots (in copy/pinned comment only, never spoken over the ending).
  - **Resolution & script parity:** Never claim `4K` when the rendered master is `1080p`. Historical dates, place names, and poet age in `publish_copy.md` must match the narrated episode script verbatim. YouTube copy is not required.
- **Douyin Creator Center** (primary route for Douyin, Toutiao and Fanqie Novel)
  - Write separate, searchable titles for the appreciation and recitation editions, each `<= 30` codepoints. Use the poem or poet’s name and keep the wording warm and restrained.
  - Concise literary description (`<= 1000` codepoints including tags, zero `@` mentions) with vivid non-spoiling lines 1–2, full original poem/ci, core tags (`#古诗词` etc.), and one copy-ready `置顶评论`.
- **Xiaohongshu** (mandatory)
  - 3 short hook titles (keep concise for Xiaohongshu's note title field, clearly distinguishing `赏析` vs `纯享朗诵` when needed), restrained literary body copy (matching the episode's emotional arc without exam jargon), clean hashtags (`#古诗词`, poet/poem/dynasty), and a resonance question or next-poem prompt.
- **Bilibili**
  - Prepare copy for two independent works. Provide 3–5 title candidates across the pair. Each chosen public title must include its edition label (`赏析版` or `朗诵版`). The appreciation title can introduce a reading of the poem, and the recitation title can use a recognizable line.
  - Give each edition a concise description, the full original poem, 8–10 relevant tags, a pinned-comment draft and a suitable available category such as `知识`. Verify its chapter times against its own master and timing records (`voice_summary.json`, `voice_offset_s`, `finale_start`). Include the opening, recitation, any commentary present in that cut, and the closing poem card.
- **WeChat Channels** (when requested). Prepare short literary hook titles, concise body copy, and clean hashtags.
- **Read the copy aloud.** What could a viewer tell a friend in one sentence about this particular poem? For 《游园不值》, “他没能进园，却从墙头那一枝红杏，看见了满园春色。” The poem can supply wonder, surprise, solitude or quiet grief. Choose the feeling the words and finished film actually convey.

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
