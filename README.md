# Poetry video skills

Three Codex skills cover a classical Chinese poetry episode from selection to publication. Open the entry point for the stage you are working on.

| Stage | Skill entry point | Deliverable |
| --- | --- | --- |
| Preprocessing | [poetry-video-preprocessing](poetry-video-preprocessing/SKILL.md) | Duplicate check, first and last images for every shot, and reviewed cuts in both editions |
| Production | [poetry-video-production](poetry-video-production/SKILL.md) | Recitation and appreciation masters, audio, covers and release materials |
| Publishing | [poetry-video-publishing](poetry-video-publishing/SKILL.md) | Authorized platform submissions, release records and verified archival |

Write skill instructions, UI descriptions and workflow notes in English. Preserve original Chinese verse, platform control labels, filenames and strings used by validation rules where their exact wording matters.

## Shared resources

- [Art and continuity guides](shared/references/art-bible.md), [continuity specification](shared/references/continuity-bible.md) and [quality checks](shared/references/quality-and-consistency-gate.md) guide frame preparation and production. The [release-kit specification](shared/references/publish-kit.md) defines the production-to-publishing handoff.
- [Brand tokens](shared/config/brand-tokens.json) define the channel's palette, typography, audio and video settings. [Reusable templates and licensed fonts](shared/assets) support the shot list, voice plan, covers, review boards and finished masters.
- [Poem identity and index parsing](shared/scripts/poem_index.py) give all stages the same title matching and published-index rules. Publishing owns index updates. Production owns staging and approval.

Install the three named skill directories and `shared/` as siblings, or link them from a stable checkout. Each skill has its own `SKILL.md`. The shared directory contains resources only. Run examples inside the relevant skill unless a guide explicitly uses the repository root.

## Episode storage

| Environment variable | Contents |
| --- | --- |
| `POETRY_VIDEO_PREPROCESS_DIR` | Per-episode source images, references, first/last frames, edit lists and visual review |
| `POETRY_VIDEO_REVIEW_DIR` | Finished episodes awaiting review |
| `POETRY_VIDEO_PUBLISH_DIR` | Approved episodes awaiting publication |
| `POETRY_VIDEO_ARCHIVE_DIR` | Confirmed publications and the published-poem index |

Keep actual storage locations, episode media and account-specific publishing profiles in the configured workspaces. See the [production environment table](poetry-video-production/README.md#environment-variables) for fallback rules and tool settings.
