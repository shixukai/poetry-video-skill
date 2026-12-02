# Poetry Video Release & Archive Handoff Sheet

## 1. Release Bundle & Verification
- **Episode Slug & Poem (`<author>_<poem_title>[_<subtitle>]`)**:
- **Edition Released (`赏析版` [default] | `朗诵版` [only if explicitly requested]) & Version**:
- **16:9 Native Master Path & SHA-256** (`1920×1080`, native `30 fps` or `24 fps`, no 9:16 repackaging):
- **Covers Selected (`cover_16x9_A` / `cover_16x9_B` + `cover_4x3_xiaohongshu.jpg` [4:3] + `cover_3x4_vertical.jpg` [3:4]) Paths & SHA-256**:
- **Final Title (`<= 30` codepoints, edition clearly distinguished, zero studio names/4K claims)**:
- **Final Description & Tags (`<= 1000` codepoints, vivid opening lines 1–2, historical dates/age verified against audio, zero `@` mentions or exam jargon)**:
- **Pinned Comment (`置顶评论`, required — 1 personal resonance prompt, next-poem request, or closing full-poem card tip)**:
- **Creative Tags (for later retrospective comparison)**: `edition` / `mood_palette` / `title_angle` / `cover_variant` / `timing_tie_in` / `search_words`

## 2. Destination Controls Checked Pre-Submit (YouTube Excluded)
- **Douyin Creator Center**:
  - Cross-posts selected: `抖音` / `西瓜视频` / `今日头条` / `番茄小说`
  - Collection selected (`添加到合集`): `none (not configured)` | `<authorized existing collection>`
  - Core & poem tags verified (`古诗词` etc.): `yes / unavailable`
  - Horizontal (`16:9`) & vertical (`3:4`) cover crop previews checked: `yes`
  - Eligible activities joined:
  - Monetization (`广告分成` / Xigua) & `原创`:
  - Authorized save and download setting and verification status:
  - AI disclosure (`内容由 AI 生成`, optional category OFF): `verified`
  - Scheduled local time (`Asia/Shanghai`, respecting `>= 6 h` spacing incl. dual editions):
  - Action taken: `submitted, creator review pending` | `ready for user submission`
- **Standalone Toutiao Backfill** *(when applicable)*:
  - Exact-edition SHA-256 matched & duplicate Works/drafts checked: `yes / n/a`
  - Destination restricted to `今日头条` only, `AI生成` on, `生成图文` off: `yes / n/a`
  - Authorized download and monetization settings and verification status:
  - Action taken: `submitted, creator review pending` | `ready for user submission` | `n/a`
- **Xiaohongshu** (`16:9` landscape video + `4:3` cover `1440×1080`):
  - Combined handoff given (title + literary `#古诗词` body + paste-ready `16:9` master & `cover_4x3_xiaohongshu.jpg` directory/file paths): `yes / n/a`
  - Action taken: `ready for user submission` | `n/a`

## 3. Storage & Verified Archive Move (`待发布` → `已发布`)
- **Pre-publish (`$POETRY_VIDEO_PUBLISH_DIR/<slug>/`) verified path**:
- **User publication confirmation received (`yes` | `pending`)**:
- **Archive scope (`appreciation` | `recitation` | `all`) & pending editions still in `待发布`**:
- **Post-confirmation (`$POETRY_VIDEO_ARCHIVE_DIR/<slug>/`) destination path & read-back SHA-256**:
- **Published index updated (`$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md` — 作者 + 诗词题目)**: `yes / pending`
- **User-supplied work ID / URL (recorded ONLY when user supplies evidence)**:
