---
name: poetry-video-publishing
description: Publish finished classical Chinese poetry videos on Douyin and Bilibili (赏析版 and 朗诵版), organize Douyin collections, handle Toutiao and Fanqie Novel sync, submit Xiaohongshu video notes with the Agent, archive confirmed releases, and review performance. Use poetry-video-comments for viewer replies.
---

# Classical Chinese Poetry Video Publishing

Handle approved native `16:9` masters from preflight through submission, confirmed archival (`待发布` → `已发布`), and requested performance reviews. For an authorized all-platform release (`发各个平台`), include Agent submission on Xiaohongshu alongside Douyin, its authorized native destinations, and Bilibili. Resolve editions separately for each destination in Section 2.

> **Scope:** Publishing needs only this file, the [release-kit specification](../shared/references/publish-kit.md) and, for analytics, [platform-retrospective.md](references/platform-retrospective.md). Do not load the art, continuity, motion, voice, Colab or HyperFrames guides.

## 1. Entry & scope

Before preparing a release, run `python -X utf8 "<skill_dir>/scripts/publishing_profile.py" --effective`. Use its `settings` and read the local account notes if it returns a `notes` path (pass `--profile <path>` for a release-specific private profile). If the command exits non-zero (for example, `POETRY_VIDEO_PUBLISHING_CONFIG_DIR` is set without `publishing-profile.local.json`), report the error and do not modify account controls until the creator fixes or waives the profile. Standing preferences apply within the creator's authorized destinations and editions.

**Browser tabs (all platforms):** Reuse an existing authenticated creator-center tab. Continue the matching composer or draft where it is open. For another work, navigate a suitable existing tab on that platform directly to a fresh composer and preserve any unrelated draft. Open one plain tab only when no suitable tab exists. Keep publishing tabs ungrouped and check the group state before uploading. If Chrome grouped the tab, remove only that tab from the group and verify before continuing.

- **Platform boundary:** Publish only to authorized destinations covered below (**Douyin Creator Center** with native cross-posts `今日头条` / `番茄小说`, **standalone Toutiao backfill**, **Bilibili**, and **Xiaohongshu**). Exclude `西瓜视频` from new poetry releases, including requests for all platforms. Keep prior Xigua publication records available for archival and retrospectives. YouTube remains outside the workflow.
- **Direct release of an existing finished file:** When the creator names an existing finished `16:9` video file for authorized publication, apply Section 2 pre-publish checks and Section 3 submission rules directly without re-running production gates. For a backfill, use the requested destination's procedure in Section 3.
- **Production-managed release (`$POETRY_VIDEO_PUBLISH_DIR/<slug>/`):** Expect approved episode folders promoted via `poetry-video-production` containing `1920×1080` `16:9` native-fps masters (native `30 fps` or `24 fps` as encoded; `<slug>_赏析版_master.mp4` and `<slug>_朗诵版_master.mp4`, or a single approved master), `publish_kit/` (`cover_16x9_A_*.jpg`, `cover_16x9_B_*.jpg`, `cover_4x3_xiaohongshu.jpg`, `cover_3x4_vertical.jpg`, `publish_copy.md`), and `delivery_receipt.json` with SHA-256. Do not publish directly from `$POETRY_VIDEO_REVIEW_DIR` (`待评审`) unless the creator explicitly authorizes overriding review.
- **Authorization and duplicate checks.** Confirm the account, poem, destinations and versions. Run `python -X utf8 "<skill_dir>/scripts/archive_episode.py" check-duplicate --author "<author>" --poem-title "<poem_title>"`. A match (`exit 1`) can be the source folder itself. Resolve a different matching slug before uploading. The index merges editions and platforms into separate lists. For example, a Bilibili recitation and a Douyin appreciation can share one row. Use per-edition records, the destination's works and its drafts to check each account, poem and edition separately.
- **Public copy & creative tags:** Follow the [release-kit copy rules](../shared/references/publish-kit.md#multi-platform-copy-invariants-publish_copymd) (restrained literary tone, non-spoiling opening lines 1–2, searchable anchors, mandatory copy-ready `置顶评论`, zero studio names or exam jargon, resolution & script parity) and the resolved profile's `copy_limits`. Re-run Section 2 check 3 on the final form text. Record creative tags (`edition`, `mood_palette`, `title_angle`, `cover_variant`, `timing_tie_in`, `search_words`) in the release handoff for retrospective comparison.

## 2. Video format routing, dual editions & pre-publish checks

- **Native `16:9` everywhere (no `9:16` repackaging):** Hand off the accepted `1920×1080` `16:9` native-fps landscape master (`30 fps` or `24 fps`, zero frame-rate conversion) directly across Douyin Creator Center, standalone Toutiao backfills, Bilibili, and Xiaohongshu. Never re-encode or wrap into a `9:16` dark-band video.
- **Edition selection:**
  - **Appreciation edition** (`<slug>_赏析版_master.mp4`, typically 2–4 min): uninterrupted full-poem recitation, commentary, and closing poem card.
  - **Recitation edition** (`<slug>_朗诵版_master.mp4`, typically 30–60 s): pure full recitation and closing poem card.
  - A named master, single edition, narrower destination list or explicit timing takes precedence. Publish only the approved files available for that request. Report a missing edition and continue with the others.
  - **Douyin and Bilibili** each default to `["appreciation", "recitation"]` in their own `default_editions`. Submit `赏析版` first and `朗诵版` second as two separate works with distinct titles. Bilibili uses its own back-to-back timing in Section 3.4.
  - **Toutiao, Fanqie Novel and Xiaohongshu** default to `赏析版`. Include `朗诵版` there only on explicit request. Use `platform_sync.default_editions` for native cross-posts and `xiaohongshu.default_editions` for notes. The `video_delivery` defaults apply only where a destination has no edition list.
- **Cover routing (`publish_kit/`):**
  - **Landscape covers.** Use reviewed `cover_16x9_A_*.jpg` (calligraphy) or `cover_16x9_B_*.jpg` (portrait) in `16:9` slots. For Douyin's `4:3` slot, prefer the matching reviewed `cover_4x3_xiaohongshu.jpg`. For older releases without it, position the reviewed A/B crop to preserve the title, seal and face. Check the actual preview.
  - **Douyin / Toutiao vertical `3:4` cover slot:** Use `cover_3x4_vertical.jpg` (`1080×1440`).
  - **Xiaohongshu `4:3` landscape cover (mandatory):** Pair the `16:9` landscape master with `cover_4x3_xiaohongshu.jpg` (`1440×1080`); never upload `cover_3x4_vertical.jpg` to Xiaohongshu. If an older episode lacks a `4:3` cover, obtain the reviewed JPEG from [poetry-video-preprocessing](../poetry-video-preprocessing/SKILL.md#publishing-covers) and have production update `publish_kit/` first.
- **Pre-publish checks (required for first releases and revised editions):**
  1. Run `python -X utf8 "<skill_dir>/scripts/archive_episode.py" inspect --slug <slug>` (pass `--source archive` for an already-archived backfill, or compute SHA-256 directly for standalone files) to confirm master path(s), cover path(s), and SHA-256 hashes match `delivery_receipt.json` (exits `1` on receipt mismatches).
  2. Verify exact **three-way alignment** across platform title, selected cover text, and the uploaded file's actual edition (`赏析版` vs `朗诵版`) and `0–10 s` opening.
  3. Confirm copy & cover safety: zero third-party studio names, zero `□` tofu glyphs, zero false `4K` claims, title `<= 30` codepoints (concise hook titles for Xiaohongshu), description + tags `<= 1000` codepoints, zero `@` mentions, and clean text/face margins inside platform crop previews.

## 3. Platform submission & handoff rules

The [profile reader](scripts/publishing_profile.py) merges [bundled defaults](config/publishing-profile.json) with the creator's local preferences. Empty destination and collection lists carry no account selections; `null` settings leave optional controls untouched unless the creator supplies a preference. Read back actual toggle states before submitting. Keep account identifiers, private profiles, storage paths, release records and raw analytics outside this repository.

**Platform-specific high-heat topics & activities (`topics_and_activities`):**
- Inspect live platform topic pickers (`#话题` / `参与话题`) and activity lists (`添加活动` / `参与活动`) before submission — never fabricate heat counts or activity names.
- **Relevance strictly overrides heat:** select only topics and activities whose theme, eligibility rules (including edition duration/format), and tone genuinely fit the poem and video. Never chase off-topic viral trends, clickbait challenges, paid promotions, exclusivity locks, or separate legal agreements without explicit creator authorization.
- Keep core poem/poet/dynasty search anchors intact, confirm auto-inserted activity hashtags coexist cleanly without duplicates or exceeding platform character/tag limits, and read back attached topics and activities before submitting.
- Respect `topics_and_activities.platforms.<platform>.join_eligible_activities` (with legacy fallback `douyin_join_eligible_activities` for Douyin): auto-join compatible activities when `true` or explicitly authorized for the release, leave untouched or surface top candidates for creator confirmation when `null`, and skip activities when `false`.

### 3.1 Douyin Creator Center for Douyin, Toutiao and Fanqie Novel
Check the account's works in all states and its drafts before the first upload. Match by poem, edition and duration. Skip submitted, scheduled, under-review and published editions. Resume matching drafts. For a backfill, verify the missing edition against its original receipt and submit only that edition. For a collection-only change, organize the existing work in `作品合集`.

Use one authenticated form per edition and check these fields before each submission.

1. **Video and covers.** Upload the verified `16:9` master and the landscape and `3:4` covers from Section 2. Check both previews. Match the file, opening, title label (`赏析版` or `朗诵版`) and collection. Use the matching edition's `recommended_topic` alongside the shared core tags. For a recitation, feature a verse or listening cue and `#古诗词朗诵`. Keep commentary claims in the appreciation copy.
2. **Public copy, tags & pinned-comment draft:** Fill final title (`<= 30` codepoints) and restrained literary description (`<= 1000` codepoints, zero `@` mentions, studio names or exam jargon), keep core poetry anchors (`#古诗词` + poem/poet/dynasty/form), inspect the live `#` topic picker's heat/play-count indicators to supplement with 1–3 high-heat relevant cultural, literary, Guofeng, seasonal/solar-term, or poet/poem topics within `<= 1000` codepoints, and deliver a copy-ready `置顶评论` for the creator to post after publication.
3. **Douyin collections.** With `douyin_collections.enabled`, select exactly one existing collection for each public poetry work using `添加到合集` / `选择合集`. Match the verified edition to the configured collection ID. By default `appreciation` goes to `赏析版` and `recitation` to `朗诵版`. Read back the selected title before submitting. If a required choice is missing or ambiguous, keep that edition pending and report it. For requested library updates, compare members by poem and edition, add only missing works and preserve newest-first ordering. Creating, renaming or reordering collections requires a specific request.
4. **Native cross-posts.** Check `platform_sync` on each form. Select only the authorized destinations for this edition among `今日头条` and `番茄小说`. For the default recitation, Douyin-only releases and Douyin-only backfills, select `不同时发布` and verify that any previously selected targets are cleared. Record actual selections and unavailable controls per edition.
5. **Eligible activities (`topics_and_activities.platforms.douyin.join_eligible_activities` / `douyin_join_eligible_activities`):** Inspect displayed options (including `更多` / `查看全部`); when `true` or explicitly authorized, prioritize high-heat or traffic-supported cultural, literary, poetry, Guofeng, or seasonal activities whose terms and format fit the work (prefer narrower subject fit if capped), verify any auto-added hashtags coexist cleanly within the `1000`-codepoint limit, and never enroll in separate agreements or paid promos.
6. **Monetization and originality (`video_monetization`):** Apply authorized revenue settings where available and select original-work status where provenance qualifies.
7. **Download permissions (`video_download.allow_download`):** Apply the authorized preference on each destination that exposes a save/download control.
8. **AI disclosure (`optional_ai_creation`):** Enable `内容由 AI 生成` / `AI 创作` (or current equivalent). Follow `optional_ai_creation` for the separate optional creation category.
9. **Release timing.** Follow the requested timing. The `6 h` gap in `publication_spacing` is planning guidance. For an immediate release, complete both authorized submissions in the same session. Schedule only for an explicitly authorized local date and time (`Asia/Shanghai`). Read back the time and settings, submit once per edition and apply Section 3.6.

### 3.2 Standalone Toutiao backfill
- Confirm exact account, edition, and destination. Check Toutiao's Works list (all statuses) and drafts for that work before uploading.
- Verify the original publication and match the local `16:9` master file to its release record / `delivery_receipt.json` by SHA-256 (`archive_episode.py inspect --source archive --slug <slug>` when already archived). Upload that exact `16:9` edition with its reviewed covers (`16:9` landscape and `3:4` vertical where exposed), and check title and cover text in Toutiao's crop preview.
- Reuse existing verification evidence for an exact-edition backfill; apply Section 2 checks to any revised or previously unpublished file.
- In the Toutiao Creator Center video composer, confirm `今日头条` is the only destination, inspect exposed `#话题` suggestions for high-heat relevant cultural/poetry/history topics alongside core anchors, join compatible high-heat activities (`参与活动` / creator campaigns) when authorized (`topics_and_activities.platforms.toutiao.join_eligible_activities` or explicit release authorization) after verifying terms and copy limits, select `AI生成` when applicable, leave `生成图文` off unless requested, and apply authorized download (`video_download.allow_download`) and monetization (`video_monetization`) preferences where exposed. Record unavailable controls and hand off the pinned-comment copy.
- Submit once using authorized timing and apply Section 3.6 HARD STOP.

### 3.3 Xiaohongshu (Agent submission, 16:9 video + 4:3 cover)

For a Xiaohongshu or all-platform release (`发各个平台`), the Agent handles upload through the final `发布` click by default (`xiaohongshu.mode = agent_submission`). A request for copy, a draft or manual submission stops at the requested stage.

1. Verify the poetry account in the [video composer](https://creator.xiaohongshu.com/publish/publish?from=menu&target=video). Check existing notes and drafts for this poem and edition. Reuse a matching draft and skip any submitted, pending, scheduled or published note.
2. Upload the verified native `16:9` master and set `cover_4x3_xiaohongshu.jpg` (`1440×1080`). Check the thumbnail, lettering and face after cropping. Wait for upload and processing to finish.
3. Enter the adapted title and literary body within the live limits. Use the correct edition wording (`赏析` or `纯享朗诵`), a question below the opening lines and relevant `#话题` from the live picker (`古诗词`, poem, poet, dynasty). Verify attached topics, authorized activities and the final text. Supply the pinned-comment draft separately.
4. Review visibility, timing, `笔记含AI合成内容` where applicable, and the configured save/download preference where available. Read back the account, media, cover and controls. Submit once and apply Section 3.6. Record unavailable settings and the actual outcome.
5. If a step needs the creator, such as login or verification, preserve the draft and request just that step. Resume the same note after the creator finishes. For an explicit manual handoff, provide the title, body, topics and both file paths together.

### 3.4 Bilibili (哔哩哔哩 / B站) standalone video submission

1. Use `bilibili.default_editions` (`["appreciation", "recitation"]`) and `bilibili.recommended_min_gap_hours` (`0`) for a paired release (submit appreciation first, then recitation). Check `稿件管理` and drafts **once** before the first upload (and once more only when resuming in a new session). On resumption, continue the matching unsubmitted form or draft from its current upload state, skipping any edition already submitted, scheduled or published. For a backfill, match each master’s SHA-256 to its original release record (`archive_episode.py inspect --source archive --slug <slug>`).
2. Use one `视频投稿` form per independent work. Continue any matching form already open. For the next edition, reuse a suitable existing Bilibili tab and navigate directly to [视频投稿](https://member.bilibili.com/platform/upload/video/frame). Each form takes one verified native `16:9` master. Replace the filename-derived title with the public title containing the matching literal label, `赏析版` or `朗诵版`. After `上传完成`, read the title back alongside the filename in the upload row.
3. In `封面制作`, upload the reviewed landscape cover for this edition. Use `双比例同步改动` to apply the source to both slots when needed. Check `首页推荐封面（4:3）` and `个人空间封面（16:9）` separately. Reposition the crop until the lettering and face fit, click `完成`, and verify the custom thumbnail on the form.
4. Use the Bilibili description, tags, chapter times and pinned comment from `publish_copy.md`, or prepare them from this edition’s verified master and episode details. Paste the description and chapters, and give the creator the pinned-comment text. After the upload finishes, recheck the selected category, topic, activities, and tags (automatic suggestions can change the category to `vlog` or add filename fragments such as `master`), choosing a suitable available category (such as `知识` for poetry):
   - **`参与话题` (Topic):** inspect live topic search/recommendations for the chosen category and associate one high-heat relevant cultural, knowledge, Guofeng, poetry, or seasonal topic when exposed.
   - **`参与活动` (Activities):** when authorized (`topics_and_activities.platforms.bilibili.join_eligible_activities` or explicit release authorization), inspect activity cards below tags (expanding more options if exposed) and join compatible high-heat cultural, knowledge, humanities, Guofeng, animation, or seasonal campaigns — verifying edition-specific eligibility (such as minimum video duration rules that may fit `赏析版` [2–4 min] but not `朗诵版` [30–60 s]).
   - **`标签` (Tags):** keep core poem/poet/dynasty/edition anchors, add relevant high-heat platform-recommended tags, remove unrelated auto-suggested tags (`vlog`, `master`), and verify any auto-injected activity tag fits within Bilibili's 10-tag cap without dropping core tags. Read back category, selected `参与话题`, joined `参与活动`, and final tag chips before submitting. [Release-kit copy guidelines](../shared/references/publish-kit.md#multi-platform-copy-invariants-publish_copymd)
5. Under `创作声明`, select `含AI生成内容` for AI-generated material (older forms may label it `该视频使用人工智能合成技术`). Set the source according to the work’s provenance and the creator’s rights preferences. On the current form the optional `内容为自制：未经作者允许，禁止转载` can be selected alongside the AI declaration; confirm both selections when applicable. Apply first-release or exclusivity settings only when authorized and consistent with the work’s release history. [Bilibili’s AI disclosure guidance](https://www.bilibili.com/opus/1106496554576904197)
6. Apply authorized download and revenue preferences where offered. For an immediate paired release, submit the first edition (`赏析版`) and apply Section 3.6 to it. Start the second edition (`朗诵版`) at the direct upload URL in a suitable existing tab. For a scheduled release, read back the exact authorized local time (`Asia/Shanghai`) on each form. Submit once per edition and record each outcome separately (including any missing master or uncertain submission). Once the creator confirms publication, include `bilibili` in `--platforms` for the confirmed edition(s) (Section 4).

### 3.5 File chooser handoff & local review links
- Before operating any file picker, output the verified absolute directory in one standalone code block and exact filename/full path in a second code block using native OS separators (`\\...` or `C:\...`).
- For user preview of local files, return verified clickable Markdown links (`[label](file:///...)`) — never bare unclickable paths or redundant uploads.

### 3.6 HARD STOP after submission (all platforms)
Once an authorized submit/schedule click is dispatched — or a ready composer is handed to the creator — **STOP interacting with that destination for the submitted work immediately**:
- **Do NOT** reload result pages, browse published posts to verify them, poll creator dashboards, take post-publish screenshots, or retry an uncertain submission.
- **Paired releases and batches.** Apply the stop per work. Proceed to each outstanding authorized edition or poem in a fresh composer on the same platform. For Bilibili use the direct upload URL in Section 3.4. Leave the submitted work's result and management pages alone. A separate request to organize existing Douyin works may use collection management to verify membership.
- Record status as `submitted, creator review pending` or `ready for user submission` (or report uncertainty for the creator to decide).
- Record final published URLs, work IDs (e.g. BV号), or post-publish receipts ONLY from evidence supplied by the creator when asked.

## 4. Verified archive lifecycle (`待发布` → `已发布`)

Use `scripts/archive_episode.py status` to read the configured channel directories (on Windows this includes saved current-user settings). The [episode storage table](../README.md#episode-storage) lists every channel directory; `publish_dir` resolves from `$POETRY_VIDEO_PUBLISH_DIR` (fallback `<DELIVERY_ROOT>/待发布`) and `archive_dir` from `$POETRY_VIDEO_ARCHIVE_DIR` (fallback `<DELIVERY_ROOT>/已发布` or sibling `已发布` beside `待发布`). `<archive_dir>/已发布诗词索引.md` records every published poem's `作者` + `诗词题目`, slug, editions, date, and platforms.

Lifecycle rules:
- **Pending publication:** Approved episode folders (`赏析版` + `朗诵版` + `publish_kit/` + `qa/` + `materials/` + `delivery_receipt.json`) stay in `待发布/<slug>/`. Scheduled or moderation-pending editions stay in `待发布`. Never move NAS folders manually across SMB shares.
- **After publication is confirmed (Stage 2 native Q&A):** Follow [Stage 2 of the two-stage native Q&A protocol](../shared/references/episode-standards.md#post-production-delivery--two-stage-native-qa-protocol) — when the creator confirms publication (or at a suitable check-in for submitted works), prompt via the native Q&A tool (`ask_question` / `request_user_input`) to confirm archiving the released edition(s) with `archive_episode.py archive` (and archiving any still-pending `预处理/<slug>/` package via `deliver_episode.py archive-preprocess --yes`). Preview with `--dry-run` before the first real move. The script verifies the archived master's SHA-256, updates `已发布诗词索引.md`, then removes the queued copy while leaving any unconfirmed edition in `待发布`. When the final edition is archived, companion files (`publish_kit/`, `qa/`, `materials/`, receipts) move to `已发布/<slug>/`. Use `archive_episode.py init-index` and `deliver_episode.py audit` to keep `已发布诗词索引.md` and NAS queues synchronized.
- **Mixed-destination & backfill releases:** `archive` only operates on editions still sitting in `待发布`. If an edition was already archived after an earlier destination (for example, `赏析版` archived after Douyin and later released alongside `朗诵版` on Bilibili), use `index-add --platforms bilibili` for the already-archived edition and `archive --edition recitation --platforms bilibili` for the still-queued edition. When several destinations confirm publication the same day, archive once with all confirmed `--platforms` using the current keys `douyin toutiao fanqie_novel bilibili xiaohongshu`. Use `xigua` when recording a creator-confirmed historical Xigua release.
- **Standalone masters:** To bring an external master into the channel queue under [channel-folder ownership](../shared/references/episode-standards.md#channel-folder-writes), stage and approve it through production (`deliver_episode.py stage` → `approve`) so it enters `待发布` with a receipt (then archive via `archive --file <exact_filename>` after publication). Otherwise leave the standalone file in place and record confirmed publication directly via `index-add`. (`index-add --edition` accepts both `appreciation`/`recitation` and `赏析版`/`朗诵版`.)

```bash
# Inspect queues, index path, and SHA-256 hashes (pass --source archive for archived backfills)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" status
python -X utf8 "<skill_dir>/scripts/archive_episode.py" inspect --slug "<episode_slug>" [--source archive] [--file "<exact.mp4>"]

# Initialize or check the published poems index (`已发布诗词索引.md`)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" init-index
python -X utf8 "<skill_dir>/scripts/archive_episode.py" check-duplicate --author "<author>" --poem-title "<poem_title>"

# Preview, then archive the confirmed Appreciation Edition (keeps any pending recitation edition in 待发布)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --platforms douyin toutiao --dry-run
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --platforms douyin toutiao

# Archive the Recitation Edition once its publication is confirmed (e.g. after a Bilibili paired release), or archive all queued editions at once
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --edition recitation --platforms bilibili
python -X utf8 "<skill_dir>/scripts/archive_episode.py" archive --slug "<episode_slug>" --edition all --platforms douyin bilibili

# Record a creator-confirmed backfill on an already archived edition (optional --published-at, --work-id, --work-url from creator evidence only)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" index-add --slug "<episode_slug>" --author "<author>" --poem-title "<poem_title>" --edition 赏析版 --platforms bilibili

# Verify archived files offline against recorded SHA-256 hashes (masters + covers)
python -X utf8 "<skill_dir>/scripts/archive_episode.py" verify --slug "<episode_slug>" --source archive
```

- **Verify every move:** Pass `--force` only after the creator explicitly confirms replacing a differing archived file. Across volumes/SMB shares, the script copies to a temporary partial file, reads back size and SHA-256, verifies unchanged source identity, renames atomically, and deletes the source only after full verification succeeds (on failure, exits `3` and leaves the source untouched).
- Record release settings, edition hashes, creative tags, and archive moves in [release-handoff-template.md](assets/release-handoff-template.md).

## 5. Post-publish data retrospective (on demand)

When the creator commissions a platform performance review or supplies exported backend analytics, load [platform-retrospective.md](references/platform-retrospective.md) (and optionally run `scripts/platform_evidence.py` for exact-time curve alignment and comment deduplication). Close with one [`next_production_brief`](references/platform-retrospective.md#4-output-a-compact-next_production_brief) for the owning next-episode stage.
