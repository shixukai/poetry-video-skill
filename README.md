# Poetry video skills

Four Codex skills cover a classical Chinese poetry episode from selection and production to publication and viewer comment interaction. Open the entry point for the stage you are working on.

| Stage | Skill entry point | Deliverable |
| --- | --- | --- |
| Preprocessing | [poetry-video-preprocessing](poetry-video-preprocessing/SKILL.md) | Duplicate check, shot endpoints, reviewed cuts in both editions and four covers each featuring a person, delivered together after creator confirmation |
| Production | [poetry-video-production](poetry-video-production/SKILL.md) | Recitation and appreciation masters, audio and master-synced release copy packaged with the confirmed covers |
| Publishing | [poetry-video-publishing](poetry-video-publishing/SKILL.md) | Authorized platform submissions, release records and verified archival |
| Comments | [poetry-video-comments](poetry-video-comments/SKILL.md) | Viewer comment triage, zero-AI witty replies with varied sentence structures and fitting emojis, unfriendly-comment safety gates and authorized platform replies |

Use English by default when writing or updating these skills. The [authoring language guide](AGENTS.md) covers Chinese source material, deliverables and exact labels.

## Shared resources

- [Shared episode standards](shared/references/episode-standards.md) list every rule that crosses the preprocessing/production handoff and name its single owning guide.
- The [appreciation script standard](shared/references/appreciation-script.md) guides the finished narration, passage-by-passage reading and reuse of the creator-approved script in both stages.
- [Art guide](shared/references/art-bible.md), [continuity specification](shared/references/continuity-bible.md) and [quality checks](shared/references/quality-and-consistency-gate.md) guide frame preparation and production. The [release-kit specification](shared/references/publish-kit.md) defines the production-to-publishing handoff.
- [Brand tokens](shared/config/brand-tokens.json) define the channel's palette, typography, audio and video settings. [Reusable templates and licensed fonts](shared/assets) support the shot list, voice plan, covers, review boards and finished masters.
- [Poem identity and index parsing](shared/scripts/poem_index.py) give all stages the same title matching and published-index rules. Publishing owns index updates. Production owns staging and approval.

Install the four named skill directories and `shared/` as siblings, or link them from a stable checkout. Each skill has its own `SKILL.md`. The shared directory contains resources only. Run examples inside the relevant skill unless a guide explicitly uses the repository root.

For account-specific publishing preferences, set `POETRY_VIDEO_PUBLISHING_CONFIG_DIR` to an absolute directory outside the checkout and the installed skills. Store overrides in `publishing-profile.local.json` and optional account notes in `publishing-notes.local.md` alongside it. The [profile reader](poetry-video-publishing/scripts/publishing_profile.py) merges nested settings with the bundled defaults. Lists, explicit `false` and `null` values replace their defaults. Run it without arguments to check which files are in use.

For optional comment-reply persona or platform overrides, place `comments-profile.local.json` (and optional `comments-notes.local.md`) in `POETRY_VIDEO_COMMENTS_CONFIG_DIR` or beside the publishing profile in `POETRY_VIDEO_PUBLISHING_CONFIG_DIR`, and inspect the active config with [comments_profile.py](poetry-video-comments/scripts/comments_profile.py).

## Episode storage

| Environment variable | Contents | Folder under the delivery root |
| --- | --- | --- |
| `POETRY_VIDEO_DELIVERY_ROOT` | Parent directory for the channel | — |
| `POETRY_VIDEO_ANCHOR_DIR` | Authoritative channel visual anchors (`style_anchor.jpg`, `char_style_anchor.jpg`, `char_style_anchor_female.jpg`, review-only `reject_cg_examples.jpg`, `anchors.json`) | `_channel_anchors` |
| `POETRY_VIDEO_PREPROCESS_DIR` | Active creator-confirmed packages (`poetry-preprocessing/3`) awaiting production: two frames per shot, clean closing-card plates (`refs/plates/<finale>/`), four publishing covers, `分镜说明.md`, both edit lists and the receipt | `预处理` |
| `POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR` | Archived preprocessing packages moved out of `预处理` via `deliver_episode.py archive-preprocess` after production completes and the user confirms interactively | `预处理归档` |
| `POETRY_VIDEO_PREPROCESS_WORK_DIR` | Local preprocessing workspaces (references, generations, plates, review, previews). Must lie outside the preprocessing folder | — (local; defaults to `./work/poetry-previews`) |
| `POETRY_VIDEO_REVIEW_DIR` | Finished episodes awaiting review | `待评审` |
| `POETRY_VIDEO_PUBLISH_DIR` | Approved episodes awaiting publication | `待发布` |
| `POETRY_VIDEO_ARCHIVE_DIR` | Confirmed editions, archive receipts and the published-poem index | `已发布` |
| `POETRY_VIDEO_EXPORT_DIR` | Channel-level exports such as avatars and banners | `exports` |

Set absolute paths in the environment. Each stage directory can override its folder under the delivery root. Preprocessing, production, and publishing use the [same path resolver](shared/scripts/channel_storage.py). An open Windows app fills missing variables from saved current-user settings. Redirecting the delivery root or a review, publish or archive directory in the process selects an independent delivery configuration. Episode-relative paths such as `frames/` and `publish_kit/` follow their episode.

After publication is confirmed, the publishing skill moves each released edition from the publish queue into the matching archive episode folder. Other editions stay in the queue. The publisher verifies the archived master against the source SHA-256 and records the edition in the published-poem index before removing the queued copy.

Keep storage addresses, episode media and account-specific publishing profiles in the configured workspaces. See the [production environment table](poetry-video-production/README.md#environment-variables) for tool settings.
