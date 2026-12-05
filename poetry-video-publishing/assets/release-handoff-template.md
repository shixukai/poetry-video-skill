# Poetry Video Release & Archive Handoff Sheet

## 1. Release Bundle & Verification
- **Episode Slug & Poem (`<author>_<poem_title>[_<subtitle>]`)**:
- **Edition and file version** — complete this section for each work. Bilibili defaults to both `赏析版` and `朗诵版`.
- **16:9 Native Master Path & SHA-256** (`1920×1080`, native `30 fps` or `24 fps`, no 9:16 repackaging):
- **Covers Selected (`cover_16x9_A` / `cover_16x9_B` + `cover_4x3_xiaohongshu.jpg` [4:3] + `cover_3x4_vertical.jpg` [3:4]) Paths & SHA-256**:
- **Final Title (`<= 30` codepoints, edition clearly distinguished, zero studio names/4K claims)**:
- **Final Description & Tags (`<= 1000` codepoints, vivid opening lines 1–2, historical dates/age verified against audio, zero `@` mentions or exam jargon)**:
- **Pinned Comment (`置顶评论`, required — 1 personal resonance prompt, next-poem request, or closing full-poem card tip)**:
- **Creative Tags (for later retrospective comparison)**: `edition` / `mood_palette` / `title_angle` / `cover_variant` / `timing_tie_in` / `search_words`

## 2. Destination Controls Checked Pre-Submit (YouTube Excluded)
- **Douyin Creator Center**:
  - Cross-posts selected: `今日头条` / `番茄小说` (record unavailable controls)
  - Collection selected (`添加到合集`): `none (not configured)` | `<authorized existing collection>`
  - Core & selected high-heat relevant `#话题` verified (`古诗词` etc., within `1000` codepoints): `yes / unavailable`
  - Horizontal (`16:9`) & vertical (`3:4`) cover crop previews checked: `yes`
  - High-heat eligible activities joined (terms & auto-tags verified):
  - Monetization (`广告分成` where exposed) & `原创`:
  - Authorized save and download setting and verification status:
  - AI disclosure (`内容由 AI 生成`, optional category per `optional_ai_creation`): `verified`
  - Scheduled local time (`Asia/Shanghai`; recommended `6 h` between editions unless the creator set closer timing):
  - Action taken: `submitted, creator review pending` | `ready for user submission`
- **Standalone Toutiao Backfill** *(when applicable)*:
  - Exact-edition SHA-256 matched & duplicate Works/drafts checked: `yes / n/a`
  - Destination restricted to `今日头条` only, `AI生成` on, `生成图文` off: `yes / n/a`
  - High-heat relevant `#话题` and eligible activities attached (or `unavailable` / `n/a`):
  - Authorized download and monetization settings and verification status:
  - Action taken: `submitted, creator review pending` | `ready for user submission` | `n/a`
- **Xiaohongshu** (`16:9` landscape video + `4:3` cover `1440×1080`):
  - Combined handoff given (title + literary `#古诗词` body + candidate trending relevant `#话题` / activity guidance + paste-ready `16:9` master & `cover_4x3_xiaohongshu.jpg` directory/file paths): `yes / n/a`
  - Action taken: `ready for user submission` | `n/a`
- **Bilibili (哔哩哔哩 / B站)** (standalone `视频投稿`)
  - Record the following fields separately for each edition submitted in this release.
  - Public title and matching master — `<title containing 赏析版 or 朗诵版>`, `<filename and SHA-256>`
  - Duplicate check in submissions and drafts — `<result>`
  - Landscape cover — `<A or B>`, `<首页推荐 4:3 crop>`, `<个人空间 16:9 crop>`
  - Final category, selected `参与话题`, joined `参与活动` (edition rules verified), final tag chips (`<= 10` tags), and verified chapter times — `<values for this edition>`
  - Rights and AI declaration — `<自制 or 转载>`, `<declaration selected>`
  - Release timing — `immediate` | `<authorized date and time in Asia/Shanghai>`
  - Action taken — `submitted, creator review pending` | `ready for user submission` | `uncertain` | `n/a`

## 3. Storage & Verified Archive Move (`待发布` → `已发布`)
- **Pre-publish (`$POETRY_VIDEO_PUBLISH_DIR/<slug>/`) verified path**:
- **User publication confirmation received (`yes` | `pending`)**:
- **Archive scope (`appreciation` | `recitation` | `all`) & pending editions still in `待发布`**:
- **Post-confirmation (`$POETRY_VIDEO_ARCHIVE_DIR/<slug>/`) destination path & read-back SHA-256**:
- **Published index updated (`$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md` — 作者 + 诗词题目)**: `yes / pending`
- **User-supplied work ID / URL (e.g. Bilibili BV号, recorded ONLY when user supplies evidence)**:
