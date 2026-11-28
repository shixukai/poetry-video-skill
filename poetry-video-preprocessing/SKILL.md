---
name: poetry-video-preprocessing
description: Prepare still images for classical Chinese poetry videos. Check a proposed poem for duplicates, generate opening and closing frames for every recitation and appreciation shot, and review both edit orders for visual continuity before animation. Use for new episodes and existing frame packages.
---

# Poetry Video Preprocessing

Deliver two independent images per shot and the playback order of both editions. The first image shows the opening instant. The last shows the designed endpoint of the action.

Use an episode name under `POETRY_VIDEO_PREPROCESS_DIR` for each new project. Keep the original generations, character and scene references, frame pairs, edit lists and review records together in the episode directory returned by the CLI. See the [working files and commands](references/workflow.md).

## Check the poem before generating assets

Run `scripts/preprocess.py dedup` with the author and full title. It queries the production status and duplicate checker for the published index, archive, publish queue and review queue. It also checks previously cleared episodes in the same preprocessing workspace. The receipt is `qa/preprocess/dedup.json`.

Start storyboarding and image generation after a `clear` result. Report the title and source of an existing match so the creator can resume that episode. For a shared ci tune with different subtitles, compare first lines or the original poems and record the distinction. Restore access and repeat the check if any required source is unavailable.

## Storyboard the appreciation as well as the recitation

- Work from the script and edit list of each edition. Cover the full poem and finale in the recitation edition. The appreciation edition also needs the transition into commentary and every explanatory beat. A change in an image's meaning, a historical recollection or a contrast between two lines may need its own shot.
- Give each distinct framing and action a stable shot key. Reuse the same pair across editions when framing, action and both endpoints agree. Preserve each edition's cut order. The required inventory is the union of both edit lists.
- Use the [keyframe specification](../shared/assets/keyframes-spec-template.json) and [continuity bible](../shared/assets/continuity-bible-template.json). Fix the character's age, face, headwear, clothing, footwear and carrying hand, recurring objects, set landmarks, weather, light and screen direction. Mark changes of place or time motivated by the commentary. Record continuing poses in `entry_state` and `exit_state`. Run `plan` to check coverage against the scripts before drawing.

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

Before showing a character-edit preview or delivering it, compare its decoded PNG pixels against the approved frame on the same pixel grid. Include the feathered edge in the edit mask. Require zero changed pixels outside it and record the count in the pair's review reason.

In `review.json`, record a decision and an observable reason for each pair and cut. Repair a failed image within the approved scope, rebuild the boards and revisit the affected cuts. Run `verify` after visual review. It checks file format, dimensions, hashes and current decisions. The handoff includes `frames/`, both edit lists, the shot specification, continuity bible and `qa/preprocess/`. For an images-only request deliver the requested frame pairs.
