# Shared episode standards

Contents: [Shared visual invariants](#shared-visual-invariants) · [Channel folder writes](#channel-folder-writes) · [Standard storyboard handoff](#standard-storyboard-handoff) · [Typography in the final storyboard shot](#typography-in-the-final-storyboard-shot) ([Matching a named finished film](#matching-a-named-finished-film))

`poetry-video-preprocessing` and `poetry-video-production` use this page for every requirement that crosses their handoff. Each row names the single source that owns the rule. Change that source once and verify both entry points. Keep episode preferences and stage-specific deliverables in their respective manifests and workflows.

| Shared decision | Authoritative source and handoff |
| --- | --- |
| Poem identity and duplicate check | [Poem index](../scripts/poem_index.py) `match_poem` decides whether two poems are the same, for both skills. Production `deliver_episode.py check-duplicate` covers the published index and the review, publish and archive folders. Preprocessing `dedup` runs that check and also scans local workspaces and the preprocessing folder. A `duplicate`, `needs_comparison` or `unverified` result stops new work. |
| Episode folder name | [Poem index](../scripts/poem_index.py) `episode_slug`: `<author>_<poem_title>[_<subtitle>]` without a dynasty prefix, for example `李清照_渔家傲_天接云涛连晓雾`. The preprocessing package folder and the production `delivery_slug` use the same name. A revision keeps the name. Never add a suffix such as `_重制版` or `_本地待确认` in a channel folder. |
| Poem text, narration craft and edition order | The [appreciation script standard](appreciation-script.md) owns writing, editorial depth and reuse of the approved narration. Both stages check the [voice plan](../assets/voice-plan-template.json) and [edit manifest](../assets/episode-template.json) with the [shared script check](../scripts/appreciation.py) and the [channel phrase list](../config/brand-tokens.json). Carry the same title, dynasty, author, original text, verse order and stanza divisions into both editions. |
| Canvas, safe areas, theme, palette and text roles | Use the native canvas, overlay settings, font assets and colour definitions in [brand tokens](../config/brand-tokens.json) through [episode standards](../scripts/episode_standards.py) and [screen typography](../scripts/screen_typography.py). Compose on the native grid. Resize the complete canvas uniformly for a preview. Changes of season or place can change the light within a single channel treatment. |
| Character, scenery and lens treatment | [Shared visual invariants](#shared-visual-invariants). Every approved shot carries the same channel scenic reference, character sheet, age, costume, footwear and recurring object references into animation. |
| First played shot in each edition | The [opening shot standard](art-bible.md#opening-shot) guides the choice of figure, setting and action. Preprocessing checks the first frame in each edit order. Production reviews the opening of each encoded master with its lettering and fade in place. |
| Shot identity, continuity and composition | Use the [keyframe specification](../assets/keyframes-spec-template.json), [continuity bible schema](../assets/continuity-bible-template.json) and [continuity guide](continuity-bible.md). Preserve shot IDs, opening and closing states, camera axis, props, light and motivated transitions across both edit orders. Both skills run the production continuity and positive-prompt checks. |
| Final storyboard shot and video closing card | Both consume the same `full_poem_finale` from the production edit manifest and the same [finale template](../scripts/finale_template.py). Use its fixed right-to-left arrangement, column order, title and attribution, seal, spacing, day or night veil, and the bundled fonts. The storyboard endpoints show its fully revealed state. The film animates that same layout and compares its fully revealed hold with the approved still. |
| Asset identity and acceptance | The [standard handoff](#standard-storyboard-handoff) defines the package. Verify the receipt before using an episode. **NEVER use preprocessing thumbnails, overview grids (`分镜总览.jpg`), QA review boards (`qa/preprocess/*.jpg`), OS/NAS sidecars (`@eaDir/.../SYNOPHOTO_THUMB_*.jpg`), publishing covers (`covers/*.jpg`), cropped tiles, or downscaled/re-encoded copies to produce videos (`严禁使用预处理产物的缩略图去生产视频`)** — animate only the byte-identical native `1920 × 1080` PNGs in `frames/<key>/{first,last}.png` and unlettered `refs/plates/<finale>/{first,last}.png` verified against `handoff.json` (`check_consistency.py preprocess-frames`). The reviewed lettered finale frames are comparison images only. Composite the shared text layer once. The [joint quality checks](quality-and-consistency-gate.md) cover both sides of the handoff. |
| Writes into channel folders | [Channel folder writes](#channel-folder-writes). |

## Shared visual invariants

These rules apply to every character sheet, reference, storyboard frame, clip and cover in both skills. The owning guide holds the full rule. Both skills run the same checks.

| Invariant | Owning guide | Checks |
| --- | --- | --- |
| **Look:** Light Chaser / Pixar theatrical stylized 3D Guofeng anchored on `_channel_anchors/` (EP04 Xin Qiji male master, EP04 female elements master, character-free Jiangnan mist master). No live action, semi-realistic game CG, 2D flat/linework, parchment washes, teal-orange grading, plastic skin, neon rim light, blacklisted legacy anchors or floating UI/overlay text and watermarks. | [Art guide, core visual signature](art-bible.md#core-visual-signature) | `preprocess.py image-job` / `check_consistency.py style-prompt --character <positive-prompt.txt>` before every submission; `all_keyframes_qa.png` |
| **Diegetic paper & letters (no blank white paper):** Physical letters, poem sheets, scrolls and open book pages in the scene must be warm handmade Xuan/mulberry paper with fiber grain, creases or faint ruled lines and visible vertical dark-ink Chinese brush handwriting — never blank stark-white paper (`纸张/信件不得是白纸`). Keep floating UI subtitles/titles/watermarks out of raw stills, and verify close-up writing has no garbled pseudo-Hanzi. | [Art guide, diegetic paper & letters](art-bible.md#diegetic-paper-letters-and-ink-writing) | `preprocess.py plan` / `image-job`, `check_consistency.py style-prompt` / `continuity-lint`; inspect every visible paper/letter prop during visual review |
| **Atmosphere (no eerie imagery):** Keep every cast sheet, scene master, frame pair, finale plate and cover clear, breathable and humane — never eerie, creepy, sinister, ghastly or horror-styled (`阴森`画面). Stage nocturnal, wintry, solitary or mourning poems with poetic restraint, luminous atmospheric depth, readable faces and grounded moonlight or warm practical light instead of sickly green casts, crushed pitch-black voids, horror under-lighting or macabre motifs. | [Art guide, no eerie or horror imagery](art-bible.md#no-eerie-or-horror-imagery) | `preprocess.py plan` / `image-job`, `check_consistency.py style-prompt` / `continuity-lint`; reject eerie frames or covers during visual review |
| **Character lock, round eyes & distinct facial identity:** Use `_channel_anchors/` (`char_style_anchor.jpg` / `char_style_anchor_female.jpg`, width `>= 1024 px`) for 3D animated shader craft only (never as a face-clone template). Author 7-axis facial geometry with large open rounded animated eyes (`圆眼睛为准`; reject shifty/narrow/squinting `贼眉鼠眼`); place cast sheets ahead of `char_style_anchor` on occupied frames; measure `4.8–6.6` heads tall (`body ÷ head`) on every `sheet/*` and pass creator pilot confirmation before batch generation. | [Art guide, face lock workflow](art-bible.md#mandatory-cross-shot-face-lock--style-uniformity-workflow) & [Anti-clone facial guide](continuity-bible.md#distinct-facial-identity-and-cast-diversity-anti-clone) | [Preprocessing pilot, native face crop, distinctiveness/ratio checks and creator confirmation](../../poetry-video-preprocessing/references/workflow.md#character-pilot). Production compares the same design on clip frames and covers. |
| **Costume in context (theatrical richness):** Dress non-labor, non-mourning roles to Light Chaser feature-film richness (《长安三万里》 / 《白蛇：浮生》) from the poem and commentary — never generic peasant wear or overly plain monochrome attire (`衣着过于朴素`). | [Dress for the passage](continuity-bible.md#dress-for-the-passage) | Cast table in `分镜说明.md`, `continuity-lint` costume/footwear/ornament warnings, `wardrobe_fit` checks on cast sheets and pilot, endpoint/clip/cover review |
| **Footwear:** Gender- and role-differentiated period footwear with thin continuous cloth or low leather soles (natural proportions, zero foot-binding). Wooden clogs, geta and raised wooden teeth are prohibited, even when the verse names them. | [Footwear table](continuity-bible.md#differentiate-mens-and-womens-period-footwear) | `check_consistency.py footwear <positive-prompt.txt>`; `continuity-lint` female footwear warning; inspect every visible sole |
| **Continuity lock:** a cut changes the camera, never the world. Objects, costumes and sets are declared by ID with identical lock text; state changes only at a declared `continuity_break`. | [Continuity guide](continuity-bible.md) | `continuity-lint <spec> --check-files`, `continuity_qa.png`, cut reviews |
| **Living craft:** a moving vehicle visibly carries its crew or passengers inside the hull, unless the poem depicts an empty craft and the bible declares it. | [Continuity guide, ghost vehicles](continuity-bible.md#why-things-drift-and-what-fixes-each-cause) | `continuity-lint`; inspect occupants in both endpoints and in clip frames |

Preprocessing applies these checks to both endpoints of every shot and each exported cover. Production checks the animated clip frames and verifies that the release kit contains the exact reviewed JPEGs. Gates 0, 2, 2a and 2b of the [quality checks](quality-and-consistency-gate.md) belong to both skills.

## Channel folder writes

The configured channel folders are shared. Each has exactly one owning command. Never copy, mirror or edit files there by hand or with another script.

| Folder | Owning command | Allowed content | Written when |
| --- | --- | --- | --- |
| `POETRY_VIDEO_PREPROCESS_DIR` (`预处理`) | `poetry-video-preprocessing/scripts/preprocess.py deliver` (adds active packages); `poetry-video-production/scripts/deliver_episode.py archive-preprocess` (moves produced packages out to `预处理归档`) | Active unproduced [standard packages](#standard-storyboard-handoff) per poem, named by `episode_slug` | Added after creator confirms the exact local preview (`preview_id`); moved out to `预处理归档` only after production finishes the episode and the user confirms interactively |
| `POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR` (`预处理归档`) | `poetry-video-production/scripts/deliver_episode.py archive-preprocess` | Byte-identical standard preprocessing packages whose videos have already been produced | At the final step of video production, after explicit interactive user confirmation (verified SHA-256 copy before removing the `预处理` copy) |
| `POETRY_VIDEO_REVIEW_DIR` (`待评审`) | `poetry-video-production/scripts/deliver_episode.py stage` | Both masters, cut reviews and `publish_kit/` | When the episode is ready for review |
| `POETRY_VIDEO_PUBLISH_DIR` (`待发布`) | `deliver_episode.py approve` (adds); `poetry-video-publishing/scripts/archive_episode.py archive` (removes archived editions) | The approved review package | Added after explicit sign-off; removed per edition after confirmed archival |
| `POETRY_VIDEO_ARCHIVE_DIR` (`已发布`) | `poetry-video-publishing/scripts/archive_episode.py` | Confirmed editions and the published-poem index | After publication is confirmed |
| `POETRY_VIDEO_ANCHOR_DIR` (`_channel_anchors`) / `POETRY_VIDEO_EXPORT_DIR` (`exports`) | Creator-maintained shared assets (read-only during episode runs) | Channel visual anchors (`anchors.json`) and channel-level avatars/banners | Updated only on explicit channel-branding changes |

All work happens in local workspaces outside these folders. Both skills read channel folders freely, for duplicate checks and imports, but never change them outside the owning command. **Never drag, rename, or delete episode folders manually across NAS/SMB shares** — manual moves skip SHA-256 verification, omit `archive_receipt.json`, leave `已发布诗词索引.md` out of sync, and can leave unreadable empty SMB ghost folders behind.

### Post-production delivery & two-stage native Q&A protocol

Whenever an episode finishes rendering and packaging, never push files into NAS queues or archive preprocessing packages silently. Drive every NAS transition through the owning CLI commands behind a **two-stage native interactive Q&A gate** (use the runtime's native multiple-choice Q&A tool — `ask_question` / `request_user_input` — and fall back to concise numbered options only when no native Q&A tool exists):

1. **Stage 1 — Post-build completion (after Step 6 masters + Step 7 `publish_kit/` pass locally):**
   - Present the local master paths, QA metrics (separating measured checks from watched/listened checks), and clickable preview links.
   - Ask via native Q&A before writing to NAS:
     - **Video destination:** `(Recommended)` Stage to `待评审/<slug>/` for review (`deliver_episode.py stage`), promote directly to `待发布/<slug>/` when the creator has already reviewed the local renders (verified `stage` → `approve`), or keep in the local workspace only.
     - **Preprocessing package (only if `预处理/<slug>/` is still active):** Keep in `预处理/` until final sign-off `(Recommended when staging to 待评审)` or archive immediately to `预处理归档/<slug>/` (`deliver_episode.py archive-preprocess --yes`, recommended when promoting straight to `待发布`).
2. **Stage 2 — Sign-off or confirmed publication (unified move + archive check-in):**
   - When the creator signs off on a `待评审/<slug>/` episode, confirms platform publication of a `待发布/<slug>/` episode, or at a natural follow-up moment when pending queue items exist, ask via native Q&A to confirm the verified transfer and archival together:
     - **Review sign-off:** `(Recommended)` Move `待评审/<slug>/` → `待发布/<slug>/` (`deliver_episode.py approve`) and archive `预处理/<slug>/` → `预处理归档/<slug>/` (`deliver_episode.py archive-preprocess --yes`), move to `待发布/` only, or keep in `待评审/`.
     - **Confirmed publication:** `(Recommended)` Archive confirmed edition(s) `待发布/<slug>/` → `已发布/<slug>/` and update `已发布诗词索引.md` (`archive_episode.py archive`), plus archive any still-pending `预处理/<slug>/` package; or keep in `待发布/`.

Run `python poetry-video-production/scripts/deliver_episode.py audit` (alongside `preprocess.py audit`) at any time (read-only) to verify NAS directory hygiene across all five queues (`预处理`, `预处理归档`, `待评审`, `待发布`, `已发布`) and `已发布诗词索引.md`.

`预处理` is the strictest folder: before and after delivery it holds only standard packages. Duplicate-check receipts, reservations, locks, previews and working files never go there. The deliverer assembles the package in a short-lived `.preprocess-transfer-*` sibling, verifies the copy and exposes it with one rename. A failed transfer leaves the folder as it was. `preprocess.py audit` lists everything in `预处理` that is not a valid standard package.

## Standard storyboard handoff

A cover-only revision of an exact existing episode can use the [local cover workflow](../../poetry-video-preprocessing/references/workflow.md#publishing-covers). Its confirmed JPEGs can enter production with their local cover receipt. New storyboard deliveries follow the complete package contract.

Both stages use the same [package names, endpoints, edition IDs and native dimensions](../scripts/episode_standards.py). A new `poetry-preprocessing/3` package contains **2N + 2F + 8 files** for N distinct playable shots and F distinct closing-card shots (typically **2N + 10** when both editions share one closing shot, or **2N + 12** when they end on different closing backgrounds). Working references, lettering layers, cover layouts, prompts, originals, review boards and the overview stay local.

| Deliverable | Standard format |
| --- | --- |
| `分镜说明.md` | Chinese UTF-8 Markdown. One episode title, non-empty recitation arc and separate `## 朗诵版` and `## 赏析版` sections in playback order. Each shot identifies its opening frame, action and endpoint and links to the matching PNGs; each cut states its reason. Zero `待补` placeholders. Both endings print the title, attribution and complete poem. |
| `cuts/recitation.json` and `cuts/appreciation.json` | Two UTF-8 JSON objects. Each ordered `shots` array uses stable `keyframe` IDs and script `beat` numbers. Its last entry has `span` set to `finale`. Reuse a shot ID for the same image pair in both editions. |
| `frames/<key>/first.png` and `frames/<key>/last.png` | Exactly two independent, full-bleed, **1920 × 1080**, opaque, 8-bit RGB still PNGs per shot. Both endpoints of each closing shot show the complete typeset poem. |
| `refs/plates/<finale>/first.png` and `refs/plates/<finale>/last.png` | Two full-bleed, **1920 × 1080**, opaque, 8-bit RGB clean unlettered closing-card plates per distinct closing shot, so production can animate the finale directly from the delivered package on any machine and composite the shared closing card once. |
| `covers/*.jpg` | Four [publishing covers](publish-kit.md) prepared in preprocessing. The exported 16:9 A and B, 4:3 and 3:4 crops each show a clearly recognizable person. Production copies these exact JPEGs into `publish_kit/`. |
| `qa/preprocess/handoff.json` | UTF-8 JSON receipt with `format: poetry-preprocessing/3`, `status: verified` and `delivery_status: delivered`. It records author, title, `standard_name`, confirmed `preview_id`, edit orders, frame counts and dimensions, finale template fingerprints, clean plate hashes (`visual.finale_plates`), per-cover visual observations and SHA-256 hashes for every other file. |

Previously delivered `poetry-preprocessing/1` (2N + 4 files) and `poetry-preprocessing/2` (2N + 8 files, without delivered clean closing plates) packages retain their original inventory and preview identity. Verification, audit and cover-hash checks still read them. To upgrade an earlier delivery to `poetry-preprocessing/3`, verify from the local workspace, show the new preview, then deliver the confirmed revision with `--replace`.

`preprocess.py verify --delivered <episode>` checks a delivered package read-only: folder name, exact inventory, hashes, frame format, edit orders, finale template and `preview_id`. Auto-generated OS or NAS sidecar entries (`Thumbs.db`, `.DS_Store`, `desktop.ini`, `._*`, `@eaDir`, `#recycle`) are ignored during read-only inspection and reported separately; all other extra files fail verification.

## Typography in the final storyboard shot

On import, the production builder finds `qa/preprocess/handoff.json` beside the edit lists or their frame folder. For a separate package, give the production manifest its `preprocess_handoff` path. The builder checks the approved edit order, master dimensions and the hash of the rendered card recipe and font files before clip planning or rendering.

The production closing card defines this appearance. [Screen typography](../scripts/screen_typography.py) resolves the bundled font file, weight and size from the [brand tokens](../config/brand-tokens.json) and the complete production manifest. Both renderers use its CSS and the same populated markup. A still exporter must use this fully revealed overlay on each approved clean plate.

| Part of the closing card | Production type treatment at native 1080p |
| --- | --- |
| Title | Ma Shan Zheng Regular, 400. The production resolver uses 86 px for a short single-column title, its length formula for a longer single column, and 72 px for a multi-column title. It honours the production manifest's explicit title size for a long or multi-column title. |
| Secondary title | Ma Shan Zheng Regular, 400. The base size is 50 px. An explicitly separated long secondary column uses the production length formula. |
| Complete original poem | Noto Serif SC, weight 700. Up to five columns use 54 px, six to eight use 44 px, nine or more use 36 px. Count the columns in the complete poem. |
| Dynasty and author | LXGW WenKai Regular, 400, 26 px. |
| Seal inscription | Ma Shan Zheng Regular, 400, 18 px for the standard seal. Both renderers use the same seal grid for longer inscriptions. |

The opening calligraphy, long-text recitation side-translation (`verse_translation` / `verse_translation_tag`), appreciation rail and bottom captions use their own production text roles from the same resolver (the side-translation roles emit only into `poetry-overlays.html` so closing-card template digests stay unaffected). Both editions use the single `caption` role and its cue-formatting rules for all bottom subtitles. Apply the corresponding role whenever an element is previewed. Keep both editions' type choices, line breaks and theme identical for the same finale, including when their closing backgrounds differ. Read every line in both endpoint PNGs and at the fully visible hold of each finished film. A change to a shared font, role, template or poem invalidates the earlier finale review.

### Matching a named finished film

For “跟成片片尾一致”, identify the actual master from the brief or an existing episode reference. If its identity is unresolved, report the measured episode sizes and ask which master to compare. The bare `--match-finale` flag requires an actual reference even when the request omits its name. A template preview alone only supports the wording “符合本集片尾模板”.

Record the creator's named master in `preprocess.json` as `finale_reference` before planning or revising. A standalone production uses the same field in its manifest. Production importing a verified handoff inherits its reference. The native-frame check uses local Chromium, FFmpeg, ffprobe, Pillow and NumPy.

| Field | Value |
| --- | --- |
| `file`, `sha256` | Original native MP4 path (absolute or relative to this manifest) and the lowercase SHA-256 of its bytes. |
| `at_s` | Time in seconds within the fully revealed closing hold. Inspect the decoded frame to choose the time. |
| `card` | The reference film's displayed title, dynasty and author, original verse columns in reading order, theme, seal, stanza break and any supported title size. Take these from its production manifest or transcribe its actual hold. |

For a named comparison, run `preprocess.py verify <episode> --match-finale "<reference on-screen title>"`. Pass the same `--match-finale` when delivering the confirmed preview, building the production project and staging the two editions. A mismatch in title size, verse size, secondary title sizes, column gap or inter-character gap stops the plan. Keep the poem wording and natural line breaks when reporting the two sets of measurements.

Read the scope in `finale_typography.status` before describing the result to the creator. `template_only` supports the statement that the endpoints follow this episode's template. `reference_pending` records the intended comparison. Only `reference_verified` supports a named-master typography match. Verification decodes the specified MP4, checks the title and verse strokes against the shared fonts at native size, and checks both exported PNGs. Production checks the encoded hold of each edition. The existing receipts bind the result to the preview or master hash. Report alignment of typography separately from changes in scenery or the number of poem columns.
