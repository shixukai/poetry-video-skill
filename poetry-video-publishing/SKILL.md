---
name: poetry-video-publishing
description: Prepare and submit authorized releases of finished classical Chinese poetry videos (appreciation and recitation editions, native 16:9 masters) to Douyin Creator Center (with native cross-posts to Xigua Video, Toutiao, and Fanqie Novel), standalone Toutiao backfills, Bilibili (哔哩哔哩 / B站) video submissions, and Xiaohongshu (16:9 video + 4:3 cover handoff), manage verified archiving from the publish queue, and review post-publication performance. Excludes YouTube. Do not use for poem selection, scripting, voice synthesis, keyframe or I2V generation, or video rendering.
---

# Classical Chinese Poetry Video Publishing

Own everything **after** a finished poetry video exists: pre-publish release verification for `16:9` native masters (`赏析版` and `朗诵版`), authorized platform release preparation/submission (Douyin Creator Center with native cross-posts, standalone Toutiao backfill, Bilibili Creator Center submission, and Xiaohongshu user-operated handoff; **YouTube excluded**), verified file archival (`$POETRY_VIDEO_PUBLISH_DIR` `待发布` → `$POETRY_VIDEO_ARCHIVE_DIR` `已发布`), and post-publish performance retrospectives feeding back a `next_production_brief`.

> **Strict isolation:** Do NOT load `poetry-video-production` art-bible, motion-and-layout, script-and-voice, or Colab/HyperFrames guides during publishing or retrospective tasks. Load [platform-retrospective.md](references/platform-retrospective.md) ONLY when doing platform data review.

The [shared release-kit specification](../shared/references/publish-kit.md) defines the cover formats and copy delivered with a production-managed episode.

## 1. Entry & scope

Before preparing a release, run `python -X utf8 "<skill_dir>/scripts/publishing_profile.py" --effective`. Use its `settings` and read the local account notes if it returns a `notes` path. To use a private profile supplied for this release, pass `--profile <path>`. Standing preferences apply within the creator's authorized destinations and editions.

**Browser tabs (all platforms):** Do not create browser tab groups at any point in a video publishing task. Publish from ungrouped tabs only. In Chrome extension sessions, opening links from a managed tab, including Ctrl-click, can auto-group the new tab after it loads. Use an existing ungrouped publishing tab or a browser interface that opens plain tabs. Check the group state after the composer loads and before uploading; if the current interface can only create grouped tabs, switch interfaces. If a publishing tab was grouped, remove only that tab from the group and verify it before continuing.

- **Explicit platform boundary:** Publish ONLY to authorized domestic destinations covered below (**Douyin Creator Center** with native cross-posts `西瓜视频` / `今日头条` / `番茄小说`, **standalone Toutiao backfill**, **Bilibili** through its own Creator Center, and **Xiaohongshu**). **Do NOT publish to YouTube** or prepare YouTube Studio submissions.
- **Direct release of an existing finished file:** When the user names an existing finished `16:9` video file for authorized publication, apply Section 2 pre-publish checks and Section 3 submission rules directly without re-running production gates. For a destination-only backfill, follow Section 3.2 for Toutiao or Section 3.4 for Bilibili.
- **Production-managed release (`$POETRY_VIDEO_PUBLISH_DIR/<slug>/`):** Expect approved episode folders promoted via `poetry-video-production` containing `1920×1080` `16:9` native-fps masters (`30 fps` for Colab LTX-2.3 or `24 fps` for Google Flow `omni-1.2` / Veo; `<slug>_赏析版_master.mp4` and `<slug>_朗诵版_master.mp4`, or a single approved master), `publish_kit/` (`cover_16x9_A_*.jpg`, `cover_16x9_B_*.jpg`, `cover_4x3_xiaohongshu.jpg`, `cover_3x4_vertical.jpg`, `publish_copy.md`), and `delivery_receipt.json` with SHA-256. Do not publish directly from `$POETRY_VIDEO_REVIEW_DIR` (`待评审`) unless the creator explicitly authorizes overriding review.
- **Authorization & duplicate guard:** Verify existing authorization covers the account, poem, destinations and file versions. Resolve the editions per destination (Section 2) and honor any narrower request. Check `$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md` (via `scripts/archive_episode.py check-duplicate`), local release records, or user-supplied evidence for duplicate/pending submissions before uploading.
- **Public copy hygiene, literary restraint & off-video engagement CTA (mandatory):**
  - Keep title (`<= 30` codepoints), description + tags (`<= 1000` codepoints, zero `@` friend mentions), and pinned comments strictly audience-focused and restrained in literary tone.
  - **Brand & technical hygiene:** Strip third-party animation studio or style-benchmark names (`追光`, `Light Chaser`, `Pixar`, `Ghibli`, `Disney`), software/model/render credits, and exam-style jargon (`诗眼`, `颈联`, `以动衬静`, `表现了作者`) from public copy; use platform AI disclosure controls instead.
  - **Resolution & script parity:** Never claim `4K` when the rendered master is `1080p`. Historical dates, place names, and poet age in public copy must match the narrated episode verbatim.
  - **Opening lines (lines 1–2):** Mobile players overlay the first two lines of the description over the playing video. Open with vivid poetic atmosphere or the poet's real human moment rather than dry textbook summaries or spoiling the closing emotional turn.
  - **Off-video audience prompt:** Because the video itself ends cleanly on the full-poem calligraphy closing card with zero verbal subscribe-begging or tail questions, **every public release MUST package one ready-to-use pinned comment (`置顶评论`)** (and optional closing line below line 2 of the description) using one natural move:
    1. **Personal resonance prompt:** invite viewers to recall a lived moment tied to a key verse (`你是在哪一个瞬间，突然读懂了这句「……」？评论区聊聊`),
    2. **Next-poem request:** invite viewers to nominate the next poet or poem (`下一期想听哪一首古诗词，欢迎在评论区点题`), or
    3. **Full-poem closing card tip:** gently note that the full vertical poem card sits at the end for saving/screenshots (strictly in copy/pinned comment, never spoken over the ending).
- **Search findability & creative tags:** Put searchable anchor words (poem title, poet name, famous verse line, dynasty/form such as `唐诗` / `宋词`) early in the title and naturally in description/tags — never stuff unrelated trending words. Record creative tags (`edition`, `mood_palette`, `title_angle`, `cover_variant`, `timing_tie_in`, `search_words`) in the release handoff for retrospective comparison.

## 2. Video format routing, dual editions & pre-publish checks

- **Native `16:9` everywhere (NO `9:16` repackaging):** Hand off the accepted **`1920×1080` `16:9` native-fps landscape master** (`30 fps` or `24 fps`, matching the video engine's native rate with zero frame-rate conversion) directly across Douyin Creator Center (`抖音` / `西瓜视频` / `今日头条` / `番茄小说`), standalone Toutiao backfills, **Bilibili (`B站`)**, and **Xiaohongshu (`小红书`)**. Do NOT re-encode or wrap into a `9:16` dark-band video; the master's edge-to-edge 3D Guofeng framing, sky calligraphy, pinned-verse rail, and full-poem closing card are authored for native `16:9` playback.
- **Edition selection**
  - **Appreciation edition** (`<slug>_赏析版_master.mp4`, typically 2–4 minutes). It opens with an uninterrupted reading of the complete poem, followed by commentary and the closing poem card.
  - **Recitation edition** (`<slug>_朗诵版_master.mp4`, typically 30–60 seconds). It presents the full recitation across selected shots and the closing poem card.
  - For Bilibili, an authorized release of a poem covers both approved editions by default. Submit them back-to-back as separate works under Section 3.4. An explicit request for a single edition takes precedence.
  - Other destinations default to appreciation and include recitation only when explicitly requested. When both are authorized, give each its own title and use the recommended `6 h` spacing unless the creator requests a closer schedule.
- **Cover routing (`publish_kit/`):**
  - **Landscape cover for Douyin / Xigua / Toutiao / Bilibili.** Use `cover_16x9_A_*.jpg` (poetic vertical calligraphy + seal) or `cover_16x9_B_*.jpg` (high-CTR emotional portrait + bold two-line hook) per creator preference or edition fit. Check the visible crop in each destination’s preview.
  - **Douyin / Toutiao vertical `3:4` cover slot:** Use `cover_3x4_vertical.jpg` (`1080×1440`).
  - **Xiaohongshu (`小红书`) `4:3` landscape cover (mandatory):** Pair the `1920×1080` `16:9` landscape master with the independently composed **`4:3` landscape cover (`cover_4x3_xiaohongshu.jpg`, `1440×1080`)** — do NOT upload `cover_3x4_vertical.jpg` to Xiaohongshu. If an older episode's `publish_kit/` lacks a `4:3` cover, obtain the reviewed `cover_4x3_xiaohongshu.jpg` from [poetry-video-preprocessing](../poetry-video-preprocessing/SKILL.md#publishing-covers) and have production update the release kit before submission.
- **Pre-publish checks (mandatory for first releases and revised editions):**
  1. Run `python -X utf8 "<skill_dir>/scripts/archive_episode.py" inspect --slug <slug>` (or compute SHA-256 directly for standalone files) to confirm exact master path(s), cover paths, and SHA-256 match `delivery_receipt.json`.
  2. Verify exact **three-way alignment** across platform title, selected cover text, and the uploaded file's actual edition (appreciation or recitation) and `0–10 s` opening.
  3. Confirm cover & copy safety: zero third-party studio names, zero `□` subset tofu glyphs, zero false `4K` claims, title `<= 30` codepoints, description + tags `<= 1000` codepoints, zero `@` mentions, and clean text/face margins inside platform crop previews.

## 3. Platform submission & handoff rules

The [profile reader](scripts/publishing_profile.py) combines the [bundled defaults](config/publishing-profile.json) with the creator's local preferences. Empty destination and collection lists carry no account selections. Null settings leave optional controls untouched unless the creator supplies a preference. Read back actual toggle states before submitting. Keep account identifiers, private profiles, storage paths, release records and raw analytics outside this repository.

### 3.1 Douyin Creator Center for Douyin, Xigua Video, Toutiao and Fanqie Novel
Use ONE authenticated Douyin Creator Center form for Douyin and all authorized native cross-posts:
1. **Upload media & covers:** Upload the verified `1920×1080` `16:9` master (the appreciation edition by default, or recitation if explicitly requested) and current reviewed covers (`cover_16x9_A/B` for horizontal cover + `cover_3x4_vertical.jpg` for `3:4` vertical cover). Inspect both landscape and vertical crop previews before proceeding.
2. **Public copy, tags & pinned-comment draft:** Fill final title (`<= 30` codepoints) and restrained literary description (vivid opening in lines 1–2, optional full poem text within limit, zero studio names or exam jargon), select core poetry tags (`古诗词`, plus poem/poet/dynasty/form tags within platform limits), and deliver a copy-ready **pinned comment (`置顶评论`)** for the creator to post after publication.
3. **Douyin collections.** Check the applicable profile for collection settings.
   - While `douyin_collections.enabled` is `false` (collection routing is disabled), do **not** require a collection; if the account already has an appropriate collection and the creator authorizes selecting it for this video, select it.
   - Once the creator populates `douyin_collections.collections` and sets `enabled: true`, classify strictly by `classification_priority` and select ONE standing collection before submission.
   - Never create ad-hoc collections or change collection order without creator authorization.
4. **Native cross-posts:** Select authorized destinations (`西瓜视频`, `今日头条`, `番茄小说`) in the same form.
5. **Eligible Douyin activities.** Join compatible cultural, literary or humanities activities when authorized. Verify that the terms and hashtags fit the work.
6. **Monetization and originality.** Apply the authorized revenue settings where available and select original-work status where provenance qualifies.
7. **Download permissions.** Apply the authorized preference on each destination that exposes a save or download control.
8. **AI-generated content declaration:** Enable **`内容由 AI 生成`** / **`AI 创作`** (or current equivalent). Use `optional_ai_creation` from the resolved settings for the separate optional creation category.
9. **Release timing:** Apply the creator's authorized timing. Use `publication_spacing.recommended_min_gap_hours` (`6 h`) as editorial guidance (including spacing between the appreciation and recitation editions). Create a scheduled post only when the creator explicitly authorizes the exact local date and time (`Asia/Shanghai`). Read back the exact local date and time before submitting a scheduled post once.

### 3.2 Standalone Toutiao backfill
- When the creator authorizes a standalone backfill, confirm the exact account, episode/edition (appreciation or recitation), and destination. Check Toutiao's Works list (all statuses) and drafts for that work before uploading.
- Verify the original publication and match the local `16:9` master file to its release record / `delivery_receipt.json` by SHA-256. Upload that exact `16:9` edition with its reviewed covers (`16:9` landscape and `3:4` vertical where exposed), and check title and cover text in Toutiao's crop preview.
- Reuse existing verification evidence for an exact-edition backfill. Apply Section 2 checks to any revised or previously unpublished file.
- Use the Toutiao Creator Center video composer. Verify `今日头条` is the only destination, select `AI生成` when applicable, and leave `生成图文` off unless requested. Apply the authorized download and revenue preferences where the form exposes those controls. Record any unavailable controls and prepare the pinned-comment copy as a handoff.
- Submit once using authorized timing (immediate publication when requested) and apply the Section 3.6 HARD STOP.

### 3.3 Xiaohongshu (user-operated composer handoff, 16:9 landscape video + 4:3 cover)
- Open the official publish page when requested (in an ungrouped browser tab).
- Deliver ONE combined handoff containing:
  1. Adapted title (concise and searchable, clearly distinguishing `赏析` vs `纯享朗诵`, zero studio names or false `4K` claims),
  2. Adapted restrained literary description including `#古诗词`, poem/poet/dynasty hashtags, and a personal resonance question or next-poem request below the opening lines (plus an optional pinned-comment draft), and
  3. **Paste-ready native directory and file paths** (in separate code blocks, e.g. `\\...` or `C:\...`) for the accepted **`1920×1080` `16:9` landscape video master** (the appreciation edition by default, or recitation if explicitly requested) AND the finished **`4:3` landscape cover (`cover_4x3_xiaohongshu.jpg`, `1440×1080`)**.
- Paste plain text ONLY into a title or body field already focused by the creator, then wait. The creator operates upload, `4:3` cover selection, topic picker, declarations, save and download settings, and submission. Apply Section 3.6 HARD STOP immediately.

### 3.4 Bilibili (哔哩哔哩 / B站) standalone video submission

1. Use the platform-specific `bilibili.default_editions` and `bilibili.recommended_min_gap_hours` for a paired release. Check `稿件管理` and drafts for both editions before the first upload. On resumption, continue the matching unsubmitted form or draft from its current upload state. Skip any edition already submitted, scheduled or published and proceed with the outstanding edition. For a backfill, match each master’s SHA-256 to its original release record.
2. Use a separate `视频投稿` form for each edition, with one verified native `16:9` master per work. Select the reviewed landscape cover and inspect the lettering and face in the crop preview. Put the literal label `赏析版` or `朗诵版` in the corresponding public title. Read back the title alongside the uploaded filename before submitting. [Bilibili Creator Center](https://member.bilibili.com/platform/upload/video/frame)
3. Use the Bilibili copy in `publish_copy.md`. If it is missing, draft it from the verified master and episode details using the release-kit specification. Fill the title, description and tags. Choose a relevant literature or culture category from those offered and use only chapter times verified against this edition. Give the creator the pinned-comment text. [Release-kit copy guidelines](../shared/references/publish-kit.md#multi-platform-copy-invariants-publish_copymd)
4. Set `自制` or `转载` according to the source. For AI-generated material, select `创作声明` → `该视频使用人工智能合成技术` or its current equivalent. Apply first-release or exclusivity settings only when authorized and consistent with the work’s release history. [Bilibili’s AI disclosure guidance](https://www.bilibili.com/opus/1106496554576904197)
5. Apply authorized download and revenue preferences where offered. For an immediate paired release, submit the two works in the same session with a zero-hour gap. For a scheduled release, read back the exact authorized local time (`Asia/Shanghai`) on each form. Submit once per edition and apply Section 3.6 to that edition. Record each outcome separately, including any missing master or uncertain submission. Once the creator confirms publication, include `bilibili` in `--platforms` for the confirmed edition(s) (Section 4).

### 3.5 File chooser handoff & local review links
- Before operating any file picker, output the verified absolute directory in one standalone code block and exact filename/full path in a second code block using native OS separators (`\\...` or `C:\...`).
- For user preview of local files, return verified clickable Markdown links (`[label](file:///...)`) — never bare unclickable paths or redundant uploads.

### 3.6 HARD STOP after submission (ALL platforms)
Once an authorized submit/schedule click is dispatched — or a ready composer is handed to the creator — **STOP interacting with that destination for the submitted work immediately**:
- **Do NOT** reload result pages, browse published posts to verify them, poll creator dashboards, take post-publish screenshots, or retry an uncertain submission.
- Record status as `submitted, creator review pending` or `ready for user submission` (or report uncertainty for the creator to decide).
- Record final published URLs, work IDs, or post-publish receipts ONLY from evidence supplied by the creator when asked.

## 4. Verified archive lifecycle (`待发布` → `已发布`)

Use `scripts/archive_episode.py status` to read the channel directories from the environment. On Windows this includes saved current-user settings. The [environment table](../poetry-video-production/README.md#environment-variables) lists all six channel directories.
- **Pending publication (`publish_dir`):** `$POETRY_VIDEO_PUBLISH_DIR` (fallback: `<POETRY_VIDEO_DELIVERY_ROOT>/待发布`).
- **Published archive (`archive_dir`):** `$POETRY_VIDEO_ARCHIVE_DIR` (fallback: `<POETRY_VIDEO_DELIVERY_ROOT>/已发布`, or sibling `已发布` beside `$POETRY_VIDEO_PUBLISH_DIR` when its folder name is `待发布`).
- **Published poems index (`<archive_dir>/已发布诗词索引.md`, mandatory):** Persistent Markdown table recording every published poem's **`作者` + `诗词题目`** (along with episode slug, published edition(s), date, and platforms). `poetry-video-production` queries this index before planning new episodes so poems are never duplicated.

Lifecycle rules:
- **Pending publication:** Approved episode folders (`赏析版` + `朗诵版` + `publish_kit/` + `qa/` + `materials/` + `delivery_receipt.json`) stay in `待发布/<slug>/`. Scheduled or moderation-pending editions stay in `待发布`.
- **After confirmation of publication.** Run `archive` for the confirmed edition under `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`. Creator confirmation is sufficient. The script checks the archived master's SHA-256, records the edition in `$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md`, then removes the queued copy. Keep other editions pending until their publication is confirmed. When the final edition is archived, the companion files move into `$POETRY_VIDEO_ARCHIVE_DIR/<slug>/` with the masters.
- **Standalone masters.** Before submitting a standalone release, place a verified copy of its approved master in the configured publish queue under its episode slug. After publication, use `archive --file <exact_filename>` to archive that edition. Use `index-add` for historical index corrections.

```bash
# Inspect queues, index path, and SHA-256 hashes
python -X utf8 "<skill_dir>/scripts/archive_episode.py" status
python -X utf8 "<skill_dir>/scripts/archive_episode.py" inspect --slug "<episode_slug>"

# Initialize or check the published poems index (`已发布诗词索引.md`) to prevent duplicates
python -X utf8 "<skill_dir>/scripts/archive_episode.py" init-index
python -X utf8 "<skill_dir>/scripts/archive_episode.py" check-duplicate --author "<author>" --poem-title "<poem_title>"

# Archive the default confirmed Appreciation Edition (auto-updates 已发布诗词索引.md; keeps any pending recitation edition in the publish queue)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>"

# Archive Recitation Edition when explicitly published, or archive the entire episode folder at once
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --edition recitation
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --edition all

# Add a creator-confirmed Bilibili backfill to an already archived edition
python -X utf8 "<skill_dir>/scripts/archive_episode.py" index-add --slug "<episode_slug>" --author "<author>" --poem-title "<poem_title>" --edition 赏析版 --platforms bilibili

# Verify archived files offline against recorded SHA-256 hashes
python -X utf8 "<skill_dir>/scripts/archive_episode.py" verify --slug "<episode_slug>" --source archive
```

- **Verify every move:** Never overwrite another work/version without explicit `--force` confirmation. Across volumes/SMB shares, copy to a temporary partial file in the destination directory, read back size and SHA-256, verify unchanged source identity, rename to the final filename, and delete the source only after full verification succeeds. If storage is unavailable or verification fails, leave the source untouched and log a pending move.
- Record release settings, edition hashes, and archive moves in [release-handoff-template.md](assets/release-handoff-template.md).

## 5. Post-publish data retrospective (on demand)

When the user commissions a platform performance review or supplies exported backend analytics, load [platform-retrospective.md](references/platform-retrospective.md) (and optionally run `scripts/platform_evidence.py` for exact-time curve alignment and comment deduplication). Close with a concise `next_production_brief` to feed back into `poetry-video-production`.
