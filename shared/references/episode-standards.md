# Shared episode standards

`poetry-video-preprocessing` and `poetry-video-production` use this page for every requirement that crosses their handoff. Each row names the single source that owns the rule. Change that source once and verify both entry points. Keep episode preferences and stage-specific deliverables in their respective manifests and workflows.

| Shared decision | Authoritative source and handoff |
| --- | --- |
| Poem identity and duplicate check | [Poem index](../scripts/poem_index.py) `match_poem` decides whether two poems are the same, for both skills. Production `deliver_episode.py check-duplicate` covers the published index and the review, publish and archive folders. Preprocessing `dedup` runs that check and also scans local workspaces and the preprocessing folder. A `duplicate`, `needs_comparison` or `unverified` result stops new work. |
| Episode folder name | [Poem index](../scripts/poem_index.py) `episode_slug`: `<作者>_<诗题>[_<副题>]` without a dynasty prefix, for example `李清照_渔家傲_天接云涛连晓雾`. The preprocessing package folder and the production `delivery_slug` use the same name. A revision keeps the name. Never add a suffix such as `_重制版` or `_本地待确认` in a channel folder. |
| Poem text, narration craft and edition order | Use [brand tokens](../config/brand-tokens.json) (`narration_craft`), [episode standards](../scripts/episode_standards.py) (`screen_script_text`), [voice plan](../assets/voice-plan-template.json) and [episode manifest](../assets/episode-template.json). Carry the same title, dynasty, author, source text, line order and stanza divisions from the verified scripts to both editions. The appreciation edition recites the complete poem before warm storytelling narration; both stages block textbook clichés, exam-style jargon, cheap presenter transitions and leaked `<字\|PINYIN>` tags in display text. |
| Canvas, safe areas, theme, palette and text roles | Use the native canvas, overlay settings, font assets and colour definitions in [brand tokens](../config/brand-tokens.json) through [episode standards](../scripts/episode_standards.py) and [screen typography](../scripts/screen_typography.py). Compose on the native grid. Resize the complete canvas uniformly for a preview. Changes of season or place can change the light within a single channel treatment. |
| Character, scenery and lens treatment | [Shared visual invariants](#shared-visual-invariants). Every approved shot carries the same channel scenic reference, character sheet, age, costume, footwear and recurring object references into animation. |
| Shot identity, continuity and composition | Use the [keyframe specification](../assets/keyframes-spec-template.json), [continuity bible schema](../assets/continuity-bible-template.json) and [continuity guide](continuity-bible.md). Preserve shot IDs, opening and closing states, camera axis, props, light and motivated transitions across both edit orders. Both skills run the production continuity and positive-prompt checks. |
| Final storyboard shot and video closing card | Both consume the same `full_poem_finale` from the production edit manifest and the same [finale template](../scripts/finale_template.py). Use its fixed right-to-left arrangement, column order, title and attribution, seal, spacing, day or night veil, and the bundled fonts. The storyboard endpoints show its fully revealed state. The film animates that same layout and compares its fully revealed hold with the approved still. |
| Asset identity and acceptance | The [standard handoff](#standard-storyboard-handoff) defines the package. Verify the receipt before using an episode. Use unlettered approved background plates for the closing animation. The reviewed lettered frames are the comparison images. Composite the shared text layer once. The [joint quality checks](quality-and-consistency-gate.md) cover both sides of the handoff. |
| Writes into channel folders | [Channel folder writes](#channel-folder-writes). |

## Shared visual invariants

These rules apply to every character sheet, reference, storyboard frame, clip and cover in both skills. The owning guide holds the full rule. Both skills run the same checks.

| Invariant | Owning guide | Checks |
| --- | --- | --- |
| **Look:** Light Chaser theatrical stylized 3D Guofeng. No live action, semi-realistic game CG, 2D linework, parchment washes, teal-orange grading, plastic skin, neon rim light or AI-baked text. | [Art guide, core visual signature](art-bible.md#core-visual-signature) | `check_consistency.py style-prompt <positive-prompt.txt>` before every submission; `all_keyframes_qa.png` |
| **Character lock:** `6.0–6.5`-head stylized sculpting. A new sheet passes `char_style_lock_qa.png` against `char_style_anchor.jpg` before any keyframe. Character shots use `style_anchor.jpg` (or the approved scene master) plus the approved sheet, never a text-only prompt. | [Art guide, face lock workflow](art-bible.md#mandatory-cross-shot-face-lock--style-uniformity-workflow) | `keyframe-sheet` → `char_style_lock_qa.png`, `character_face_qa.png` |
| **Footwear:** flat, soft cloth shoes with a continuous sole. Wooden clogs, geta and raised wooden teeth are prohibited, even when the verse names them; show moss, a hem or a cloth step instead. | [Art guide, face lock workflow](art-bible.md#mandatory-cross-shot-face-lock--style-uniformity-workflow) | `check_consistency.py footwear <positive-prompt.txt>`; inspect every visible sole |
| **Continuity lock:** a cut changes the camera, never the world. Objects, costumes and sets are declared by ID with identical lock text; state changes only at a declared `continuity_break`. | [Continuity guide](continuity-bible.md) | `continuity-lint <spec> --check-files`, `continuity_qa.png`, cut reviews |
| **Living craft:** a moving vehicle visibly carries its crew or passengers inside the hull, unless the poem depicts an empty craft and the bible declares it. | [Continuity guide, ghost vehicles](continuity-bible.md#why-things-drift-and-what-fixes-each-cause) | `continuity-lint`; inspect occupants in both endpoints and in clip frames |

Preprocessing applies them to both endpoints of every shot. Production applies them again to clip frames and covers. Gates 0, 2, 2a and 2b of the [quality checks](quality-and-consistency-gate.md) belong to both skills.

## Channel folder writes

The configured channel folders are shared. Each has exactly one owning command. Never copy, mirror or edit files there by hand or with another script.

| Folder | Owning command | Allowed content | Written when |
| --- | --- | --- | --- |
| `POETRY_VIDEO_PREPROCESS_DIR` (`预处理`) | `poetry-video-preprocessing/scripts/preprocess.py deliver` | One [standard package](#standard-storyboard-handoff) per poem, named by `episode_slug` | After the creator explicitly confirms the exact local preview (`preview_id`) |
| `POETRY_VIDEO_REVIEW_DIR` (`待评审`) | `poetry-video-production/scripts/deliver_episode.py stage` | Both masters, cut reviews and `publish_kit/` | When the episode is ready for review |
| `POETRY_VIDEO_PUBLISH_DIR` (`待发布`) | `deliver_episode.py approve` | The approved review package | After explicit sign-off |
| `POETRY_VIDEO_ARCHIVE_DIR` (`已发布`) | `poetry-video-publishing/scripts/archive_episode.py` | Confirmed editions and the published-poem index | After publication is confirmed |

All work happens in local workspaces outside these folders. Both skills read channel folders freely, for duplicate checks and imports, but never change them outside the owning command.

`预处理` is the strictest folder: before and after delivery it holds only standard packages. Duplicate-check receipts, reservations, locks, previews and working files never go there. The deliverer assembles the package in a short-lived `.preprocess-transfer-*` sibling, verifies the copy and exposes it with one rename. A failed transfer leaves the folder as it was. `preprocess.py audit` lists everything in `预处理` that is not a valid standard package.

## Standard storyboard handoff

Both stages use the same [package names, endpoints, edition IDs and native dimensions](../scripts/episode_standards.py). A package contains exactly two images per distinct playable shot plus four files: **2N + 4 files** for N shots. The receipt declares `poetry-preprocessing/1`. Working references, clean plates, prompts, originals, review boards and the overview stay in the local workspace.

| Deliverable | Standard format |
| --- | --- |
| `分镜说明.md` | Chinese UTF-8 Markdown. One episode title, non-empty recitation arc and separate `## 朗诵版` and `## 赏析版` sections in playback order. Each shot identifies its opening frame, action and endpoint and links to the matching PNGs; each cut states its reason. Zero `待补` placeholders. Both endings print the title, attribution and complete poem. |
| `cuts/recitation.json` and `cuts/appreciation.json` | Two UTF-8 JSON objects. Each ordered `shots` array uses stable `keyframe` IDs and script `beat` numbers. Its last entry has `span` set to `finale`. Reuse a shot ID for the same image pair in both editions. |
| `frames/<key>/first.png` and `frames/<key>/last.png` | Exactly two independent, full-bleed, **1920 × 1080**, opaque, 8-bit RGB still PNGs per shot. Both endpoints of each closing shot show the complete typeset poem. |
| `qa/preprocess/handoff.json` | UTF-8 JSON receipt. `format` is `poetry-preprocessing/1`, `status` is `verified` and `delivery_status` is `delivered`. It records author, title, `standard_name`, the confirmed `preview_id`, both playback orders, dimensions, shot and frame counts, the closing-card cards and template fingerprints and SHA-256 hashes for every other file. |

`preprocess.py verify --delivered <episode>` checks a delivered package read-only: folder name, exact inventory, hashes, frame format, edit orders, finale template and `preview_id`. Auto-generated OS or NAS sidecar entries (`Thumbs.db`, `.DS_Store`, `desktop.ini`, `._*`, `@eaDir`) are ignored during read-only inspection and reported separately; all other extra files fail verification.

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

The opening calligraphy, appreciation rail and bottom captions use their own production text roles from the same resolver. Both editions use the single `caption` role and its cue-formatting rules for all bottom subtitles. Apply the corresponding role whenever an element is previewed. Keep both editions' type choices, line breaks and theme identical for the same finale, including when their closing backgrounds differ. Read every line in both endpoint PNGs and at the fully visible hold of each finished film. A change to a shared font, role, template or poem invalidates the earlier finale review.
