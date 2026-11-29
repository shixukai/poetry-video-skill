---
name: poetry-video-preprocessing
description: Prepare storyboards and still images for classical Chinese poetry videos. Check a poem for duplicates, plan the recitation as a continuous visual story, write a Chinese storyboard (分镜说明), generate opening and closing frames for every recitation and appreciation shot, and review both edit orders before animation. Use for new episodes and existing frame packages.
---

# Poetry Video Preprocessing

Deliver two independent images per shot, both playback orders and the creator-facing `分镜说明.md`. The first image shows the opening instant. The last shows the designed endpoint of the action.

Use an episode name under `POETRY_VIDEO_PREPROCESS_DIR` for each new project. Keep the original generations, character and scene references, frame pairs, edit lists and review records together in the episode directory returned by the CLI. See the [working files and commands](references/workflow.md).

## Check the poem before generating assets

Run `scripts/preprocess.py dedup` with the author and full title. It queries the production status and duplicate checker for the published index, archive, publish queue and review queue. It also checks previously cleared episodes in the same preprocessing workspace. The receipt is `qa/preprocess/dedup.json`.

Start storyboarding and image generation after a `clear` result. Report the title and source of an existing match so the creator can resume that episode. For a shared ci tune with different subtitles, compare first lines or the original poems and record the distinction. Restore access and repeat the check if any required source is unavailable.

## Storyboard the appreciation as well as the recitation

- Work from the script and edit list of each edition. Cover the full poem and finale in the recitation edition. The appreciation edition also needs the transition into commentary and every explanatory beat. A change in an image's meaning, a historical recollection or a contrast between two lines may need its own shot.
- Give each distinct framing and action a stable shot key. Reuse the same pair across editions when framing, action and both endpoints agree. Preserve each edition's cut order. The required inventory is the union of both edit lists.
- Use the [keyframe specification](../shared/assets/keyframes-spec-template.json) and [continuity bible](../shared/assets/continuity-bible-template.json). Fix the character's age, face, headwear, clothing, footwear and carrying hand, recurring objects, set landmarks, weather, light and screen direction. Mark changes of place or time motivated by the commentary. Record continuing poses in `entry_state` and `exit_state`. Run `plan` to check coverage against the scripts before drawing.

### 朗诵段按整首诗设计分镜

朗诵版全篇和赏析版开头的朗诵都按同一原则设计。先用一句话写清观众从哪里进入、跟着什么变化、最后看见或领会什么。叙事诗可以跟随人物的行动与反应。写景、咏物和抒情诗可以沿视线、意象或情绪的变化展开，保留原诗的留白。

按可见的动作、视线转移或情绪转折决定切点。一镜可以跨过两句诗，一句之中也可因新的发现换镜。新排朗诵时，需要同镜呈现的相邻诗句可以编入同一个 `beat`，保留原文、顺序和停连。已有逐句音轨的项目，可以用上一镜的结束动作接续下一镜。

例如《游园不值》，观众跟书生沿苔径走到柴门前。手指轻叩之后，镜头在合着的门前多留一拍，让观众和他一起等。他收回手、抬眼，镜头才顺着他的目光给墙头红杏一个特写。这样，“久不开”的等待引出了看见春色的瞬间。

在项目配置写下朗诵主线。为新分镜用中文说明景别、首帧、镜内动作和尾帧，并在各版剪辑清单写明从前一镜切入的理由。运行 `plan` 会在本集目录生成《分镜说明》，按两版各自的播放顺序列出原诗或旁白及对应镜头。用户只要分镜说明时，出图前即可交付这份文档。字段与示例见[工作流程](references/workflow.md#分镜说明)。

## Generate the first and last images

1. Follow the [channel art guide](../shared/references/art-bible.md) and [continuity guide](../shared/references/continuity-bible.md). Approve the scenic style reference (`style_anchor.jpg`), period character sheets (benchmarked side-by-side against the channel's stylized `6.0–6.5`-head `char_style_anchor.jpg` in `char_style_lock_qa.png` so characters never drift into semi-realistic 3D game CG), recurring object references and one wide master per continuous set. An empty wide works well when a scene includes several unoccupied inserts.
2. Use the session's hosted image generator by default, or the engine specified by the creator. Log the actual prompts, reference images, engine and revisions in the episode workspace. Condition character shots on the approved sheet for the depicted age and costume.
3. Generate the first frame, inspect it, then supply it as an image reference for the last. Specify what moves and where it finishes. For a continuing action use the preceding approved endpoint, including when the camera position changes. Document a deliberate static hold in the shot specification.
4. Deliver full-bleed 16:9 PNGs at one size. Leave readable backgrounds for verse, pinned commentary lines and closing typography added in post. Copy the actual generation results into the episode's frame directories.
5. Inspect all visible footwear, including character references. Use period-appropriate shoes with a continuous soft sole. Wooden clogs, geta and raised wooden teeth are prohibited. Retain the original verse when it contains a term such as “屐齿”; a shot can show moss, a robe hem or a cloth shoe touching the ground. Run the production `check_consistency.py footwear` and `check_consistency.py style-prompt` checks on each final positive visual prompt before submission.

## Lock the approved background

**背景一旦确认就锁定。只调人物时，只改指定的人物区域。** Save the exact approved image as the background plate and record its path with the shot references. Keep its framing, scenery, color grade and lighting, including highlights, cast shadows and reflections. Revise the plate only when the creator explicitly requests a background or lighting change.

For a character revision, use the corresponding approved opening or closing frame as the base. Mask only the requested area, such as the face for a facial adjustment. Match the character to the light already in the scene. If the engine returns a full image, composite only the masked region onto the approved frame at its original size and position.

## Review and hand off

Run `review` and open every page it lists. Check the first and last frame of each shot against the approved references, then compare the outgoing last frame with the incoming first frame for every cut in each edition. Inspect faces, fingers and soles at full resolution. After a scenic insert, compare the returning character with their last visible state. Review commentary flashbacks against the script.

把两版的朗诵段分别按播放顺序连看一遍，暂时遮住字幕。检查上一镜的哪个动作、视线或意象引出了下一镜，并把看得见的衔接依据写入对应切点的审片记录。若某次切换的唯一理由是诗句换行，合并镜头或延续前一个动作，再看一遍。

Before showing a character-edit preview or delivering it, compare its decoded PNG pixels against the approved frame on the same pixel grid. Include the feathered edge in the edit mask. Require zero changed pixels outside it and record the count in the pair's review reason.

In `review.json`, record a decision and an observable reason for each pair and cut. Repair a failed image within the approved scope, rebuild the boards and revisit the affected cuts. Run `verify` after visual review. It checks file format, dimensions, hashes and current decisions. The handoff includes `分镜说明.md`, `frames/`, both edit lists, the shot specification, continuity bible and `qa/preprocess/`. For an images-only request deliver the requested frame pairs and keep the storyboard in the episode workspace.
