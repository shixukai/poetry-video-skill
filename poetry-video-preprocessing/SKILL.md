---
name: poetry-video-preprocessing
description: Prepare storyboards, shot endpoints and publishing covers for classical Chinese poetry videos. Check for duplicates, plan the recitation as a continuous visual story, write 分镜说明, review both edit orders and create four covers that each feature a clearly visible person. Deliver the standard package after the creator confirms the local preview. Use for new episodes, cover requests and revisions.
---

# Poetry Video Preprocessing

Deliver two independent images per shot, both playback orders, the creator-facing `分镜说明.md` and four publishing covers. Each finished cover must show at least one clearly recognizable person at phone size, including covers for landscape poems.

Read the [shared episode standards](../shared/references/episode-standards.md) before planning or revising a handoff. They govern both this skill and `poetry-video-production`: poem identity, episode folder names, visual invariants, the closing card, channel folder writes and the package contract. Change a common rule in its owning shared source and verify both consumers.

## Nothing reaches the preprocessing folder before confirmation

**所有制作都在本地工作区完成。创作者明确确认这一版最终效果之前，不得向预处理文件夹写入任何东西。确认后也只写入一个标准交付包。**

- Work in a local workspace under `POETRY_VIDEO_PREPROCESS_WORK_DIR`, never inside `POETRY_VIDEO_PREPROCESS_DIR`. Every command except `deliver` refuses a path inside the preprocessing folder. Read that folder only for duplicate checks or to look at an earlier delivery.
- Duplicate-check receipts, locks, references, generations, plates, prompts, boards, previews and the overview stay local. This includes manual copies, mirrors and helper scripts.
- A start request, a revision request, silence, approval of a single sample, visual QA or a passing local `verify` is not confirmation. If a cover, frame, text, edit list or the overview changes after the creator looked at it, verify again, show the new preview and wait for fresh confirmation.
- A natural-language confirmation of the preview just shown is enough. The creator need not supply a code; pass the saved `preview_id` on their behalf.

## Standard pipeline

Run every step through [`scripts/preprocess.py`](scripts/preprocess.py) with the same `<episode>`: the standard name `<作者>_<诗题>[_<副题>]` (for example `李清照_渔家傲_天接云涛连晓雾`), which opens `<work root>/<episode>/`. Do not advance until a step's gate passes. Commands and fields are in the [workflow reference](references/workflow.md).

| Step | Command or action | Standard output (local unless stated) | Gate |
| --- | --- | --- | --- |
| 1. Duplicate check | `dedup <episode> --author … --title …` | `qa/preprocess/dedup.json` | `status: clear` |
| 2. Workspace | `init <episode>` | `preprocess.json` with standard input names; standard folders; auto-seeded channel anchors in `refs/` | `nonstandard_inputs` is empty |
| 3. Scripts and shots | Finish the [production-standard appreciation narration](../shared/references/appreciation-script.md), then author shots from the [shared templates](../shared/assets) | `script/recitation.json`, `script/appreciation.json`, `cuts/recitation.json`, `cuts/appreciation.json`, `keyframes_spec.json`, `continuity_bible.json`, `recitation_arc` | Editorial read-through complete and `plan` passes the shared script, continuity and visual prompt checks |
| 4. Storyboard | `plan <episode>` | `分镜说明.md` | Every beat covered in both editions; zero `missing_storyboard_fields` before confirmation (a storyboard-only request stops here and gets the local file) |
| 5. References and frames | `image-job --kind sheet` / `--kind pilot` → `character-style` → 实测头身比与三栏审片 → **展示试帧待创作者确认** → `character-style --confirm-pilot` → `image-job --kind frame` 批量出其余帧 | `refs/`, `prompts/`, `originals/`, `frames/<key>/first.png` and `last.png`, clean finale plates | 有人物须经创作者确认试帧且 `character-style --check` 返回 `passed` 才能批量出图。纯风景返回 `not_required`。 |
| 6. Closing card | `compose-finale <episode>` | `refs/lettering/<finale>/`, lettered `frames/<finale>/first.png` and `last.png` | Both endpoints show the full poem |
| 7. Publishing covers | `covers <episode>` using the [cover template](assets/publish-covers-template.json) | Four JPEGs in `covers/` | Two 16:9 variants, one 4:3 and one 3:4, each featuring a person |
| 8. Visual review | `review <episode>` | `qa/preprocess/review.json`, `qa/preprocess/*.jpg` boards | Every row passes, including a visible-person observation for each exported cover |
| 9. Local preview | `verify <episode>` | `qa/preprocess/handoff.json` (`verified_local`, `preview_id`), `分镜总览.jpg` | `status: verified_local` |
| 10. Creator confirmation | Show all four JPEGs, `分镜说明.md`, `分镜总览.jpg`, `frames/<finale>/last.png` and any changed shots at reading size | — | Explicit confirmation of this preview |
| 11. Delivery | `deliver <episode> --approved-preview <preview_id>` | One package of 2N + 8 files in the preprocessing folder and a local delivery receipt | `status: delivered` |

Run `audit` at any time to list everything in the preprocessing folder that is not a valid standard package. It only reads.

### Standard workspace

```text
<work root>/<作者>_<诗题>/
  preprocess.json            keyframes_spec.json        continuity_bible.json
  script/recitation.json     script/appreciation.json
  cuts/recitation.json       cuts/appreciation.json
  refs/                      style anchor, character and object sheets, scene masters
  refs/plates/<finale>/      clean closing plates (first.png, last.png)
  refs/lettering/<finale>/   frozen closing-card layer and fingerprint
  prompts/  originals/       logged prompts and untouched generations
  frames/<key>/first.png     frames/<key>/last.png
  publish_covers.json        covers/ (four final JPEGs)
  分镜说明.md                 分镜总览.jpg
  qa/preprocess/             dedup.json, review.json, boards, handoff.json, delivery.json
```

### Standard delivery package

`deliver` copies the [shared package](../shared/references/episode-standards.md#standard-storyboard-handoff) to `<preprocessing folder>/<作者>_<诗题>/`. It includes two native PNGs per shot, four approved JPEGs in `covers/`, `分镜说明.md`, both edit lists and `qa/preprocess/handoff.json`. It re-verifies the local workspace without writing, checks the preview hash against the confirmed `preview_id`, refuses when the same poem already sits in another folder, assembles and verifies the copy in a temporary sibling, and exposes it with one rename.

- A repeat with the same preview returns `already_delivered` and changes nothing.
- A confirmed revision of a delivered poem keeps the folder name and needs `--replace`. Start it from the original local workspace, or run `dedup --revise` in a new one.
- A folder that is not a valid standard package is never modified. Report it to the creator.
- Link the creator to files under the returned `episode_dir`. A full working archive or ZIP stays local unless the creator asks for it.

### On-screen typography

Use the [shared production typography](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot) for every typeset image. Select the actual production role for the opening title, recited verse, appreciation rail, bottom captions or fully revealed finale. The final storyboard shot uses the production closing-card renderer with the same manifest, font files, weights, sizes, line breaks and spacing. Inspect exported previews at the same width.

When the creator asks for a match to a finished film, identify and record its [master and hold](../shared/references/episode-standards.md#matching-a-named-finished-film) before running the pipeline. Verify with `--match-finale`, passing the on-screen title when named. Claim a match only from `visual.finale_typography.status == "reference_verified"`. On a mismatch, give the actual and reference title and verse sizes.

## Check the poem before generating assets

`dedup` queries the production status and duplicate checker for the published index, archive, publish queue and review queue. It also checks local workspaces and every package in the preprocessing folder. It writes only the local receipt.

Start storyboarding and image generation after a `clear` result. Report the title and source of an existing match so the creator can resume that episode. For a shared ci tune with different subtitles, compare first lines or the original poems and repeat with `--distinction`. Restore access and repeat the check if any required source is unavailable.

For an existing queued or archived film with no original local workspace, `dedup --revise-covers` can identify the exact episode and return `cover_revision`. Use that local workspace for its cover artwork and standalone cover confirmation.

## Storyboard the appreciation as well as the recitation

Write and read through the complete recordable narration using the [shared appreciation standard](../shared/references/appreciation-script.md) before choosing shots. Use its passage-by-passage review to catch a missing interpretation while it is still a script edit. The creator approves those spoken words with the frames, and production carries them into the voice plan.

For a script-only request, run `python ../poetry-video-production/scripts/check_consistency.py appreciation <voice-plan.json> --manifest <appreciation-edit.json>` as soon as the narration and its review excerpts are ready. Shots, images and audio can come later.

- Work from the script and edit list of each edition. Cover the full poem and finale in the recitation edition. The appreciation edition also needs the transition into commentary and every explanatory beat. A change in an image's meaning, a historical recollection or a contrast between two lines may need its own shot.
- Read each passage before locking its setting. Mark who speaks to whom, the time and place, and the image or action that carries the line. When a dream, recollection, change of speaker or change of scale moves the poem elsewhere, give that passage a suitable setting and explain the cut. In each playable shot's `storyboard`, pair a short verbatim `text_cue` from its script with `visual_evidence` describing what the viewer can see. A metaphor can be staged through action, distance, light or gesture.
- Give each distinct framing and action a stable shot key. Reuse the same pair across editions when framing, action and both endpoints agree. Preserve each edition's cut order. The required inventory is the union of both edit lists.
- Use the [keyframe specification](../shared/assets/keyframes-spec-template.json) and [continuity bible](../shared/assets/continuity-bible-template.json). Fix the character's age, face, headwear, clothing, footwear and carrying hand, recurring objects, set landmarks, weather, light and screen direction. Mark changes of place or time motivated by the commentary. Record continuing poses in `entry_state` and `exit_state`. Run `plan` to check coverage against the scripts before drawing.

### 朗诵段按整首诗设计分镜

朗诵版全篇和赏析版开头的朗诵都按同一原则设计。先用一句话写清观众从哪里进入、跟着什么变化、最后看见或领会什么。叙事诗可以跟随人物的行动与反应。写景、咏物和抒情诗可以沿视线、意象或情绪的变化展开，保留原诗的留白。

按可见的动作、视线转移或情绪转折决定切点。一镜可以跨过两句诗，一句之中也可因新的发现换镜。新排朗诵时，需要同镜呈现的相邻诗句可以编入同一个 `beat`，保留原文、顺序和停连。已有逐句音轨的项目，可以用上一镜的结束动作接续下一镜。

例如《游园不值》，观众跟书生沿苔径走到柴门前。手指轻叩之后，镜头在合着的门前多留一拍，让观众和他一起等。他收回手、抬眼，镜头才顺着他的目光给墙头红杏一个特写。这样，“久不开”的等待引出了看见春色的瞬间。

在 `preprocess.json` 写下朗诵主线 `recitation_arc`。为新分镜用中文说明景别、首帧、镜内动作和尾帧，并在各版剪辑清单写明从前一镜切入的理由。运行 `plan` 会在本集目录生成《分镜说明》，按两版各自的播放顺序列出原诗或旁白及对应镜头。字段与示例见[工作流程](references/workflow.md#分镜说明)。

## Generate the first and last images

**人物画风是一票否决项，主角、配角、群像、回忆镜头和两版剪辑同样执行。** 依[频道人物美术标准](../shared/references/art-bible.md#core-visual-signature)制作院线级 3D 国风动画（以频道权威母图库 `_channel_anchors/` 的 **EP04 辛弃疾三视图** 为通用/男性标准母版、**EP04 女性元素拼版** 为女性标准母版、**江南雾山亭台** 为无人场景母图；`init` 会自动同步到本集 `refs/`，严禁翻找历史集里的旧 472px 缩略图或写实雨竹图）。看正脸与侧脸时，眼形要明显放大且眼睑有立体厚度，眉弓与鼻颊用简洁柔和的 3D 雕塑大面转折，皮肤为无毛孔的哑光瓷泥质感，头发和胡须成整块光滑的立体发束。全身实测头身比须在 **4.8–6.6 头身**（目标 **5.5–6.4 头身**）。若出现 7–8 头身写实比例、毛孔/皱纹/单根发丝胡茬、上蜡游戏捏脸，或五官退化成 2D 扁平平涂色块，一律直接判 `fail` 重画。

**强制使用 `preprocess.py image-job` 准备每次出图任务（托管 `image_gen`、Qwen 和手工出图均走此入口，禁止手写一次性脚本跳过母图挂载或批量门禁）。** 详见[统一出图作业打包与人物试帧工作流程](references/workflow.md#人物试帧)。

1. **先建权威参考与角色定稿：** 依[分场服饰标准](../shared/references/continuity-bible.md#dress-for-the-passage)定装。`init` 自动同步 `refs/style_anchor.jpg`、`refs/char_style_anchor.jpg` 和 `refs/char_style_anchor_female.jpg`（女性角色在 `continuity_bible.json` 标 `"gender": "female"` 即可自动挂载女性母版）。用 `image-job --kind sheet` 生成各角色三视图时，系统强制把人物画风母版放在 **第 1 参考槽位**，不被风景图稀释。同时用 `image-job --kind scene-master` 完成无人物场景母图和固定道具表。
2. **单张灯光试帧 + 创作者强制确认点：** 角色三视图齐全后，**只生成一张**实际正片布光、脸部清晰的人物试帧（`image-job --kind pilot`）。运行 `character-style <episode>` 生成 **三栏对照板（`频道真动画母图 | 本次生成图与原像素脸裁切 | 禁止的CG写实反例`）**。逐一实测角色全身 `head_height_px` 与 `body_height_px`（头身比超过 `6.6` 自动拦截），对照反例板填写 `shape`、`surface` 与 `closer_to: "channel_animation_anchor"`。**然后向创作者展示三栏对照板与原像素脸裁切，停下等待创作者明确认可人物画风；获确认后运行 `character-style <episode> --confirm-pilot`，再批量生成其余人物首尾帧。** `image-job --kind frame` 会在确认前硬拦截所有后续人物帧。
3. **每张人物首尾帧全程携带人物画风母版：** 用 `image-job --kind frame --shot <key> --side first|last` 准备每一帧。系统对所有有人物帧（含尾帧）自动绑定人物风格母版与角色设定表（槽位紧张时自动拼成带标签的人物风格板 `refs/_cast_boards/`），并自动执行 `style-prompt --character` 与 `footwear` 检查，将最终正向提示词与参考哈希写入 `prompts/`；未裁切原图保留在 `originals/`。生成首帧并核查后，再用 `--side last` 生成尾帧，明确写出动作终点。纯风景空镜严禁混入人物母图或角色表。
4. **成图规格与全诗片尾：** 在 `frames/<key>/` 保存满画幅 16:9 的 1920 × 1080 PNG，前段镜头为字幕和竖排诗句留出空间。两版最后一镜在 `frames/<finale>/first.png` 和 `last.png` 均显示完整标题、朝代作者与全诗；干净无字底图保存在 `refs/plates/<finale>/`。

Apply all other [shared visual invariants](../shared/references/episode-standards.md#shared-visual-invariants) to every image and inspect every visible sole.

### Channel style for the full-poem finale

Run `compose-finale` on the approved plates. It uses the [shared finale template](../shared/scripts/finale_template.py) in its fully revealed state. Reserve the centre of the background for the type, veil and seal defined in the [shared finale standard](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot).

Both editions use the same lettering, seal, stanza breaks and light or dark theme, even when they end on different backgrounds. Composite the frozen transparent layer onto both endpoints. Changes to the series design belong in the shared template. Episode-specific fonts, alignment, title colours or a separately drawn final slide fail style review.

## Lock the approved background

**背景一旦确认就锁定。只调人物时，只改指定的人物区域。** Save the exact approved image as the background plate and record its path with the shot references. Keep its framing, scenery, color grade and lighting, including highlights, cast shadows and reflections. Revise the plate only when the creator explicitly requests a background or lighting change.

For a character revision, use the corresponding approved opening or closing frame as the base. Mask only the requested area, such as the face for a facial adjustment. Match the character to the light already in the scene. If the engine returns a full image, composite only the masked region onto the approved frame at its original size and position.

## Publishing covers

Choose a person who belongs in the poem's world. A landscape poem can use a separate portrait or a figure observing the scene while its scenic shots keep their original composition. Prepare `publish_covers.json` and run `covers <episode>` locally. The [cover workflow](references/workflow.md#publishing-covers) covers source selection, typography and crop review.

Open each final JPEG at phone width. Check who is visible after the horizontal or vertical crop and where the title falls relative to their face, headwear and silhouette. Record the visible person and position for each variant. Reframe or replace any cover where the figure disappears, reads as a speck or is obscured by text.

For a cover-only request, use the same four review rows and run `covers <episode> --check`. Show the four JPEGs. After the creator confirms that set, run `covers <episode> --approved-preview <preview_id>`. Production can use the returned local cover receipt. A full episode uses the standard combined preview and delivery below.

## Review

Run `review` and open every page it lists. Check the first and last frame of each shot against the approved references, then compare the outgoing last frame with the incoming first frame for every cut in each edition. Inspect faces, fingers and soles at full resolution. After a scenic insert, compare the returning character with their last visible state. Review commentary flashbacks against the script.

Look at each pair with the captions covered, then read the assigned passage. Record in `text_image_observation` the detail in the exported frames that conveys its meaning. If a key speaker, change of light, action or shift of scale exists only in the notes, revise the art and inspect the new pair.

When posture carries the meaning of a line, read the silhouette at preview size. Check where the hands, waist and supporting surface meet and which parts a foreground object hides. Record the posture visible to the viewer and revise an ambiguous pose before presenting it.

把两版的朗诵段分别按播放顺序连看一遍，暂时遮住字幕。检查上一镜的哪个动作、视线或意象引出了下一镜，并把看得见的衔接依据写入对应切点的审片记录。若某次切换的唯一理由是诗句换行，合并镜头或延续前一个动作，再看一遍。

Before showing a character-edit preview, compare its decoded PNG pixels against the approved frame on the same pixel grid. Include the feathered edge in the edit mask. Require zero changed pixels outside it and record the count in the pair's review reason.

In `review.json`, record a decision and an observable reason for each pair and cut. Repair a failed image within the approved scope, rerun `review` and revisit the affected rows.

Read the pairs board from the channel reference to each opening and closing frame. Record the visible comparison in `style_observation`, citing a material, depth cue or character detail. For example, compare the wet stone's broad, soft reflection across a cut from moonlight to dawn. Compare the last scenic shot with the finale's clean plate for each edition. Rework a failed image or layer and review the affected cuts again.

人物镜头还要打开 `character-frames` 对照页和两张原图。按首帧、尾帧逐人填写 `character_style` 的造型与表面观察。背影看发髻、肩颈、衣褶和剪影，只露手时看手指造型与受光。有人物画风跑偏就重画该帧，并复核使用它的切点。

Open both lettered finale PNGs at reading size and in a phone-size preview. Check the title, attribution, seal, stanza order, punctuation, rare characters and last line. Mark each endpoint in `full_text_readable` after reading it.

## Preview, confirm and deliver

Run `verify` after all rows pass. It checks file format, dimensions, hashes and current decisions, writes the local `handoff.json` with its `preview_id`, and renders the standard overview `分镜总览.jpg` (both editions in playback order, opening and closing frame per shot). Show the creator all four final covers, the local `分镜说明.md`, `分镜总览.jpg` and the lettered `frames/<finale>/last.png`. Include the changed shots at reading size on a revision. Wait for confirmation of this version.

After explicit confirmation of that preview, run `deliver <episode> --approved-preview <preview_id>` (add `--replace` for a confirmed revision of an already delivered poem). Confirm `status: delivered`, `format: poetry-preprocessing/2` and the 2N + 8 files under the returned `episode_dir`, and link the creator there. Keep local-only requests local.
