---
name: poetry-video-preprocessing
description: Prepare storyboards and still images for classical Chinese poetry videos. Check a poem for duplicates, plan the recitation as a continuous visual story, write a Chinese storyboard (分镜说明), generate opening and closing frames for every recitation and appreciation shot, review both edit orders, and deliver one standard package to the preprocessing folder after the creator confirms the local preview. Use for new episodes, revisions and existing frame packages.
---

# Poetry Video Preprocessing

Deliver two independent images per shot, both playback orders and the creator-facing `分镜说明.md`. The first image shows the opening instant. The last shows the designed endpoint of the action.

Read the [shared episode standards](../shared/references/episode-standards.md) before planning or revising a handoff. They govern both this skill and `poetry-video-production`: poem identity, episode folder names, visual invariants, the closing card, channel folder writes and the package contract. Change a common rule in its owning shared source and verify both consumers.

## Nothing reaches the preprocessing folder before confirmation

**所有制作都在本地工作区完成。创作者明确确认这一版最终效果之前，不得向预处理文件夹写入任何东西。确认后也只写入一个标准交付包。**

- Work in a local workspace under `POETRY_VIDEO_PREPROCESS_WORK_DIR`, never inside `POETRY_VIDEO_PREPROCESS_DIR`. Every command except `deliver` refuses a path inside the preprocessing folder. Read that folder only for duplicate checks or to look at an earlier delivery.
- Duplicate-check receipts, locks, references, generations, plates, prompts, boards, previews and the overview stay local. This includes manual copies, mirrors and helper scripts.
- A start request, a revision request, silence, approval of a single sample, visual QA or a passing local `verify` is not confirmation. If any frame, text, edit list or the overview changes after the creator looked at it, verify again, show the new preview and wait for fresh confirmation.
- A natural-language confirmation of the preview just shown is enough. The creator need not supply a code; pass the saved `preview_id` on their behalf.

## Standard pipeline

Run every step through [`scripts/preprocess.py`](scripts/preprocess.py) with the same `<episode>`: the standard name `<作者>_<诗题>[_<副题>]` (for example `李清照_渔家傲_天接云涛连晓雾`), which opens `<work root>/<episode>/`. Do not advance until a step's gate passes. Commands and fields are in the [workflow reference](references/workflow.md).

| Step | Command or action | Standard output (local unless stated) | Gate |
| --- | --- | --- | --- |
| 1. Duplicate check | `dedup <episode> --author … --title …` | `qa/preprocess/dedup.json` | `status: clear` |
| 2. Workspace | `init <episode>` | `preprocess.json` with standard input names; standard folders | `nonstandard_inputs` is empty |
| 3. Scripts and shots | Finish the [production-standard appreciation narration](../shared/references/appreciation-script.md), then author shots from the [shared templates](../shared/assets) | `script/recitation.json`, `script/appreciation.json`, `cuts/recitation.json`, `cuts/appreciation.json`, `keyframes_spec.json`, `continuity_bible.json`, `recitation_arc` | Editorial read-through complete and `plan` passes the shared script, continuity and visual prompt checks |
| 4. Storyboard | `plan <episode>` | `分镜说明.md` | Every beat covered in both editions; zero `missing_storyboard_fields` before confirmation (a storyboard-only request stops here and gets the local file) |
| 5. References and frames | Image generation (below) | `refs/`, `prompts/`, `originals/`, `frames/<key>/first.png` and `last.png`, `refs/plates/<finale>/first.png` and `last.png` | Prompt checks pass; frames inspected |
| 6. Closing card | `compose-finale <episode>` | `refs/lettering/<finale>/`, lettered `frames/<finale>/first.png` and `last.png` | Both endpoints show the full poem |
| 7. Visual review | `review <episode>` | `qa/preprocess/review.json`, `qa/preprocess/*.jpg` boards | Every row `pass` with observations |
| 8. Local preview | `verify <episode>` | `qa/preprocess/handoff.json` (`verified_local`, `preview_id`), `分镜总览.jpg` | `status: verified_local` |
| 9. Creator confirmation | Show `分镜说明.md`, `分镜总览.jpg`, `frames/<finale>/last.png` and any changed shots at reading size | — | Explicit confirmation of this preview |
| 10. Delivery | `deliver <episode> --approved-preview <preview_id>` | **Preprocessing folder:** `<episode>/` with 2N + 4 files. Local: `qa/preprocess/delivery.json` | `status: delivered` |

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
  分镜说明.md                 分镜总览.jpg
  qa/preprocess/             dedup.json, review.json, boards, handoff.json, delivery.json
```

### Standard delivery package

`deliver` copies only the [shared package](../shared/references/episode-standards.md#standard-storyboard-handoff) to `<preprocessing folder>/<作者>_<诗题>/`: for N distinct playable shots, two native frame PNGs per shot, `分镜说明.md`, `cuts/recitation.json`, `cuts/appreciation.json` and `qa/preprocess/handoff.json`. It re-verifies the local workspace without writing, checks the preview hash against the confirmed `preview_id`, refuses when the same poem already sits in another folder, assembles and verifies the copy in a temporary sibling, and exposes it with one rename.

- A repeat with the same preview returns `already_delivered` and changes nothing.
- A confirmed revision of a delivered poem keeps the folder name and needs `--replace`. Start it from the original local workspace, or run `dedup --revise` in a new one.
- A folder that is not a valid standard package is never modified. Report it to the creator.
- Link the creator to files under the returned `episode_dir`. A full working archive or ZIP stays local unless the creator asks for it.

### On-screen typography

Use the [shared production typography](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot) for every typeset image. Select the actual production role for the opening title, recited verse, appreciation rail, bottom captions or fully revealed finale. The final storyboard shot uses the production closing-card renderer with the same manifest, font files, weights, sizes, line breaks and spacing. Inspect exported previews at the same width.

## Check the poem before generating assets

`dedup` queries the production status and duplicate checker for the published index, archive, publish queue and review queue. It also checks local workspaces and every package in the preprocessing folder. It writes only the local receipt.

Start storyboarding and image generation after a `clear` result. Report the title and source of an existing match so the creator can resume that episode. For a shared ci tune with different subtitles, compare first lines or the original poems and repeat with `--distinction`. Restore access and repeat the check if any required source is unavailable.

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

Every image obeys the [shared visual invariants](../shared/references/episode-standards.md#shared-visual-invariants): look, character lock, footwear, continuity lock and living craft. Run `check_consistency.py style-prompt` and `check_consistency.py footwear` from the production skill on each final positive visual prompt before submission, and inspect every visible sole.

1. Approve the scenic style reference (`style_anchor.jpg`), period character sheets (passing `char_style_lock_qa.png` against `char_style_anchor.jpg`), recurring object references and one wide master per continuous set. An empty wide works well when a scene includes several unoccupied inserts.
2. Use the existing character-free reference from the channel workspace as `style_anchor` across episodes. Supply it to every scenic, character, commentary and closing shot in both editions. Derive new views from the approved scene master and carry the same materials, sculpting, light falloff and lens depth through both endpoints. Season and time may change light and colour within this treatment. Use the session's hosted image generator or the creator's chosen engine, log prompts in `prompts/`, keep untouched results in `originals/`, and condition character shots on the approved sheet for the depicted age and costume.
3. Generate the first frame, inspect it, then supply it as an image reference for the last. Specify what moves and where it finishes. For a continuing action use the preceding approved endpoint, including when the camera position changes. Document a deliberate static hold in the shot specification.
4. Save full-bleed 16:9 PNGs at 1920 × 1080 in `frames/<key>/`. Allow space for timed verse and commentary overlays in the earlier shots. The final shot in each edition shows the title, dynasty and author, and every line of the poem on both `frames/<finale>/first.png` and `last.png`. Preserve each clean animation plate under `refs/plates/<finale>/`.

### Channel style for the full-poem finale

Run `compose-finale` on the approved plates. It uses the [shared finale template](../shared/scripts/finale_template.py) in its fully revealed state. Reserve the centre of the background for the type, veil and seal defined in the [shared finale standard](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot).

Both editions use the same lettering, seal, stanza breaks and light or dark theme, even when they end on different backgrounds. Composite the frozen transparent layer onto both endpoints. Changes to the series design belong in the shared template. Episode-specific fonts, alignment, title colours or a separately drawn final slide fail style review.

## Lock the approved background

**背景一旦确认就锁定。只调人物时，只改指定的人物区域。** Save the exact approved image as the background plate and record its path with the shot references. Keep its framing, scenery, color grade and lighting, including highlights, cast shadows and reflections. Revise the plate only when the creator explicitly requests a background or lighting change.

For a character revision, use the corresponding approved opening or closing frame as the base. Mask only the requested area, such as the face for a facial adjustment. Match the character to the light already in the scene. If the engine returns a full image, composite only the masked region onto the approved frame at its original size and position.

## Review

Run `review` and open every page it lists. Check the first and last frame of each shot against the approved references, then compare the outgoing last frame with the incoming first frame for every cut in each edition. Inspect faces, fingers and soles at full resolution. After a scenic insert, compare the returning character with their last visible state. Review commentary flashbacks against the script.

Look at each pair with the captions covered, then read the assigned passage. Record in `text_image_observation` the detail in the exported frames that conveys its meaning. If a key speaker, change of light, action or shift of scale exists only in the notes, revise the art and inspect the new pair.

When posture carries the meaning of a line, read the silhouette at preview size. Check where the hands, waist and supporting surface meet and which parts a foreground object hides. Record the posture visible to the viewer and revise an ambiguous pose before presenting it.

把两版的朗诵段分别按播放顺序连看一遍，暂时遮住字幕。检查上一镜的哪个动作、视线或意象引出了下一镜，并把看得见的衔接依据写入对应切点的审片记录。若某次切换的唯一理由是诗句换行，合并镜头或延续前一个动作，再看一遍。

Before showing a character-edit preview, compare its decoded PNG pixels against the approved frame on the same pixel grid. Include the feathered edge in the edit mask. Require zero changed pixels outside it and record the count in the pair's review reason.

In `review.json`, record a decision and an observable reason for each pair and cut. Repair a failed image within the approved scope, rerun `review` and revisit the affected rows.

Read the pairs board from the channel reference to each opening and closing frame. Record the visible comparison in `style_observation`, citing a material, depth cue or character detail. For example, compare the wet stone's broad, soft reflection across a cut from moonlight to dawn. Compare the last scenic shot with the finale's clean plate for each edition. Rework a failed image or layer and review the affected cuts again.

Open both lettered finale PNGs at reading size and in a phone-size preview. Check the title, attribution, seal, stanza order, punctuation, rare characters and last line. Mark each endpoint in `full_text_readable` after reading it.

## Preview, confirm and deliver

Run `verify` after all rows pass. It checks file format, dimensions, hashes and current decisions, writes the local `handoff.json` with its `preview_id`, and renders the standard overview `分镜总览.jpg` (both editions in playback order, opening and closing frame per shot). Show the creator the local `分镜说明.md`, `分镜总览.jpg` and the lettered `frames/<finale>/last.png`; for a revision also the changed shots at reading size. Then stop and wait.

After explicit confirmation of that preview, run `deliver <episode> --approved-preview <preview_id>` (add `--replace` for a confirmed revision of an already delivered poem). Confirm `status: delivered`, `format: poetry-preprocessing/1` and the 2N + 4 files under the returned `episode_dir`, and link the creator there. Keep local-only requests local.
