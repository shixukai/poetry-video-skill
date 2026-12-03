---
name: poetry-video-preprocessing
description: Prepare storyboards, shot endpoints and publishing covers for classical Chinese poetry videos. Check for duplicates, plan the recitation as a continuous visual story, write the creator’s Chinese storyboard, review both edit orders and create four covers that each feature a clearly visible person. Deliver the standard package after the creator confirms the local preview. Use for new episodes, cover requests and revisions. Do not use for voice synthesis, I2V animation, HyperFrames compositing (use poetry-video-production), or platform publishing and archival (use poetry-video-publishing).
---

# Poetry Video Preprocessing

Deliver two independent images per shot, both playback orders, the creator-facing `分镜说明.md` and four publishing covers. Each finished cover must show at least one clearly recognizable person at phone size, including covers for landscape poems.

Read the [shared episode standards](../shared/references/episode-standards.md) before planning or revising a handoff. They govern both this skill and `poetry-video-production`: poem identity, episode folder names, visual invariants, the closing card, channel folder writes and the package contract. Change a common rule in its owning shared source and verify both consumers.

## Nothing reaches the preprocessing folder before confirmation

**Prepare and review the episode in the local workspace. Write one standard package to the preprocessing delivery folder only after the creator explicitly confirms the final preview.**

- Work in a local workspace under `POETRY_VIDEO_PREPROCESS_WORK_DIR`, never inside `POETRY_VIDEO_PREPROCESS_DIR`. Every command except `deliver` refuses a path inside the preprocessing folder. Read that folder only for duplicate checks or to look at an earlier delivery.
- Duplicate-check receipts, locks, references, generations, lettering layers, prompts, boards, previews and the overview stay local (only the final approved clean closing plates `refs/plates/<finale>/{first,last}.png` travel inside the confirmed delivery package). This includes manual copies, mirrors and helper scripts.
- A start request, a revision request, silence, approval of a single sample, visual QA or a passing local `verify` is not confirmation. If a cover, frame, text, edit list or the overview changes after the creator looked at it, verify again, show the new preview and wait for fresh confirmation.
- A natural-language confirmation of the preview just shown is enough. The creator need not supply a code; pass the saved `preview_id` on their behalf.

## Standard pipeline

Run every step through [`scripts/preprocess.py`](scripts/preprocess.py) with the same `<episode>`: the standard name `<author>_<poem_title>[_<subtitle>]` (for example `李清照_渔家傲_天接云涛连晓雾`), which opens `<work root>/<episode>/`. Do not advance until a step's gate passes. Commands and fields are in the [workflow reference](references/workflow.md).

| Step | Command or action | Standard output (local unless stated) | Gate |
| --- | --- | --- | --- |
| 1. Duplicate check | `dedup <episode> --author … --title …` | `qa/preprocess/dedup.json` | `status: clear` |
| 2. Workspace | `init <episode>` | `preprocess.json` with standard input names; standard folders; auto-seeded channel anchors in `refs/` | `nonstandard_inputs` is empty |
| 3. Scripts and shots | Finish the [production-standard appreciation narration](../shared/references/appreciation-script.md). Read each clothing cue in the poem, design the garment and its action, and fill in period and status details. Author both cuts from the [shared templates](../shared/assets). | `script/recitation.json`, `script/appreciation.json`, `cuts/recitation.json`, `cuts/appreciation.json`, `keyframes_spec.json`, `continuity_bible.json`, `recitation_arc` | Editorial read-through complete and `plan` passes the verse-to-wardrobe, script, continuity and visual prompt checks |
| 4. Storyboard | `plan <episode>` | `分镜说明.md` (includes `## 人物造型与服饰设定` when characters appear) | Every beat covered in both editions; cast roles, costumes & ornaments reviewed; zero `missing_storyboard_fields` before confirmation (a storyboard-only request stops here and gets the local file) |
| 5. References and frames | `image-job --kind sheet` / `--kind scene-master` → `--kind pilot` → `character-style` → measure proportions, verify facial identity and visible wardrobe in the sheet and pilot, and review the three panels with the creator → `character-style --confirm-pilot` → `image-job --kind frame` | `refs/`, `prompts/`, `originals/`, `frames/<key>/first.png` and `last.png`, clean finale plates | Batch character frames after creator confirmation and a `passed` result from `character-style --check`. An all-scenery episode returns `not_required`. |
| 6. Closing card | `compose-finale <episode>` | `refs/lettering/<finale>/`, lettered `frames/<finale>/first.png` and `last.png` | Both endpoints show the full poem |
| 7. Publishing covers | `covers <episode>` using the [cover template](assets/publish-covers-template.json) | Four JPEGs in `covers/` | Two 16:9 variants, one 4:3 and one 3:4, each featuring a person |
| 8. Visual review | `review <episode>` | `qa/preprocess/review.json`, `qa/preprocess/*.jpg` boards | Every row passes, including a visible-person observation for each exported cover |
| 9. Local preview | `verify <episode>` | `qa/preprocess/handoff.json` (`verified_local`, `preview_id`), `分镜总览.jpg` | `status: verified_local` |
| 10. Creator confirmation | Show all four JPEGs, `分镜说明.md`, `分镜总览.jpg`, `frames/<finale>/last.png` and any changed shots at reading size | — | Explicit confirmation of this preview |
| 11. Delivery | `deliver <episode> --approved-preview <preview_id>` | One `poetry-preprocessing/3` package (`2N + 2F + 8` files, typically `2N + 10`) in the preprocessing folder and a local delivery receipt | `status: delivered` |

Run `audit` at any time to list everything in the preprocessing folder that is not a valid standard package. It only reads.

### Standard workspace

```text
<work root>/<author>_<poem_title>/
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

`deliver` copies the [shared package](../shared/references/episode-standards.md#standard-storyboard-handoff) to `<preprocessing folder>/<author>_<poem_title>/`. It includes two native PNGs per shot, two clean unlettered closing plates per distinct finale shot under `refs/plates/<finale>/`, four approved JPEGs in `covers/`, `分镜说明.md`, both edit lists and `qa/preprocess/handoff.json`. It re-verifies the local workspace without writing, checks the preview hash against the confirmed `preview_id`, refuses when the same poem already sits in another folder, assembles and verifies the copy in a temporary sibling, and exposes it with one rename.

- A repeat with the same preview returns `already_delivered` and changes nothing.
- A confirmed revision of a delivered poem keeps the folder name and needs `--replace`. Start it from the original local workspace, or run `dedup --revise` in a new one.
- A folder that is not a valid standard package is never modified. Report it to the creator.
- Link the creator to files under the returned `episode_dir`. A full working archive or ZIP stays local unless the creator asks for it.

### On-screen typography

Use the [shared production typography](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot) for every typeset image. Select the actual production role for the opening title, recited verse, appreciation rail, bottom captions or fully revealed finale. The final storyboard shot uses the production closing-card renderer with the same manifest, font files, weights, sizes, line breaks and spacing. Inspect exported previews at the same width.

When the creator asks for a match to a finished film, identify and record its [master and hold](../shared/references/episode-standards.md#matching-a-named-finished-film) before running the pipeline. Verify with `--match-finale`, passing the on-screen title when named. Claim a match only from `visual.finale_typography.status == "reference_verified"`. On a mismatch, give the actual and reference title and verse sizes.

## Check the poem before generating assets

`dedup` queries the production status and duplicate checker for the published index, archive, publish queue and review queue. It also checks local workspaces, every active package in the preprocessing folder (`预处理`), and any archived preprocessing packages (`预处理归档`). It writes only the local receipt.

Start storyboarding and image generation after a `clear` result. Report the title and source of an existing match so the creator can resume that episode. For a shared ci tune with different subtitles, compare first lines or the original poems and repeat with `--distinction`. Restore access and repeat the check if any required source is unavailable.

For an existing queued or archived film with no original local workspace, `dedup --revise-covers` can identify the exact episode and return `cover_revision`. Use that local workspace for its cover artwork and standalone cover confirmation.

Carry a handled garment's visible state from the action into later shots. The [clothing continuity reference](../shared/references/continuity-bible.md#clothing-in-the-verse) covers endpoint facts and the temporary pose on an approved sheet.

## Storyboard the appreciation as well as the recitation

Write and read through the complete recordable narration using the [shared appreciation standard](../shared/references/appreciation-script.md) before choosing shots. Make the appreciation **concrete and complete in poetic conception (*意境*)** — paint each movement's sensory world (light, color, sound, distance, gesture), unpack specific words and turns without falling back on hollow mood labels, and do not truncate middle or closing imagery for fear of length (production adapts narration pace smoothly for longer commentary). Use its passage-by-passage review to catch a thin gloss or missing interpretation while it is still a script edit. The creator approves those spoken words with the frames, and production carries them into the voice plan.

For a script-only request, run `python ../poetry-video-production/scripts/check_consistency.py appreciation <voice-plan.json> --manifest <appreciation-edit.json>` as soon as the narration and its review excerpts are ready. Shots, images and audio can come later.

- Work from the script and edit list of each edition. Cover the full poem and finale in the recitation edition. The appreciation edition also needs the transition into commentary and every explanatory beat. A change in an image's meaning, a historical recollection or a contrast between two lines may need its own shot.
- Choose the opening shot in each edition’s own playback order. In `storyboard.first`, describe the figure, the setting and what connects them at first glance. In `storyboard.action`, describe what the viewer can follow within two seconds, such as a hand pausing at a closed gate. Each opening shot needs a written action. Inspect the actual `first.png` at phone-feed width and record the gesture or gaze you can see in `text_image_observation`. Follow the [opening shot standard](../shared/references/art-bible.md#opening-shot).
- Read each passage before locking its setting. Mark who speaks to whom, the time and place, and the image or action that carries the line. When a dream, recollection, change of speaker or change of scale moves the poem elsewhere, give that passage a suitable setting and explain the cut. In each playable shot's `storyboard`, pair a short verbatim `text_cue` from its script with `visual_evidence` describing what the viewer can see. A metaphor can be staged through action, distance, light or gesture.
- Give each distinct framing and action a stable shot key. Reuse the same pair across editions when framing, action and both endpoints agree. Preserve each edition's cut order. The required inventory is the union of both edit lists.
- Use the [keyframe specification](../shared/assets/keyframes-spec-template.json) and [continuity bible](../shared/assets/continuity-bible-template.json). Fix the character's age, face, headwear, clothing, footwear and carrying hand, recurring objects, set landmarks, weather, light and screen direction. Mark changes of place or time motivated by the commentary. Record continuing poses in `entry_state` and `exit_state`. Run `plan` to check coverage against the scripts before drawing.

### Storyboard the recitation as a whole poem

Use the same approach for the recitation edition and the opening reading in the appreciation edition. In one sentence, describe where the viewer starts, which change they follow and what they see or understand at the end. A narrative poem can follow a character’s actions and reactions. A landscape poem, an ode or a lyric can follow a shifting gaze, image or mood and leave room for what the poem leaves unsaid.

Cut on a visible action, a shift of gaze or an emotional turn. A shot can span two lines, and a discovery can justify a cut within one line. In a new reading, adjacent lines that share a shot can share a `beat`. Preserve the original words, their order and phrasing. With an existing line-by-line voice track, carry the outgoing action into the next shot.

In 《游园不值》, for example, follow the scholar along the mossy path to the gate. Hold on the closed gate for a beat after his knock so the viewer waits with him. When he lowers his hand and looks up, follow his gaze to a close-up of the apricot blossom above the wall. The wait in “久不开” gives the glimpse of spring its timing.

Record the recitation’s through-line in `preprocess.json` under `recitation_arc`. For the creator’s Chinese storyboard, describe each new shot’s framing, opening frame, action and ending frame in Chinese. In each edition’s edit list, explain the cut from the previous shot. `plan` writes `分镜说明.md` in episode order for each edition, pairing the verse or narration with its shots. See the [storyboard fields and example](references/workflow.md#4-creator-storyboard).

### Derive clothing from the words before casting

Read the original verse for who wears, handles or imagines each named garment. Resolve its historical garment type, position on the body, textile and any action the line gives it. Record the quotation, interpretation, visible costume detail and shot in [wardrobe_readings](../shared/references/continuity-bible.md#clothing-in-the-verse). Where the poem leaves the outfit open, use its activity, weather or social situation and identify the artistic choice. Dynasty examples supply the remaining details.

**Dress non-labor, non-mourning characters to Light Chaser theatrical feature-film richness (《长安三万里》 / 《白蛇：浮生》) — never overly plain or unadorned (`衣着过于朴素`).** Unless the verse or commentary explicitly calls for manual rural labor, poverty, monastic asceticism, mourning, illness, or plain coarse cloth, never settle for a flat single-color robe, bare unadorned collar/cuffs, plain cloth waist tie, or sparse hair. Specify layered contrasting inner collars and sleeve linings, luminous mineral-dyed silk/damask/gauze sheen, woven jacquard or embroidered/brocade borders, structured belts or brocade waist sashes with jade/gilt clasps, pendants or tassels, and coordinated period headwear and ornaments — even in autumn, nocturnal, or solitary scenes.

Read the cast sheet against that evidence before approving the outfit, rejecting any non-labor sheet or pilot whose clothing looks flat, monochrome, or overly plain. In the corresponding actual frame pair, inspect what the viewer sees the textile or fastening do. Record those observations in the pilot and shot reviews as applicable.

## Generate the first and last images

**Apply the channel’s character style to leads, supporting cast, crowds and flashbacks in both edits.** Follow the [character art standard](../shared/references/art-bible.md#core-visual-signature). `init` copies the approved originals from `_channel_anchors/` into the episode’s `refs/`. Use the EP04 Xin Qiji turnaround for the general or male character reference, the EP04 female reference board for women, and the Jiangnan mist and pavilion image for unoccupied settings. Exclude legacy 472 px thumbnails and photorealistic bamboo images. Inspect front and profile views for **large, open, clearly rounded expressive animated eyes (`圆眼睛为准`) with thick sculpted eyelids, generous vertical eye opening, centered dark luminous irises, relaxed natural eyebrows and a frank dignified gaze**, broad brow, nose and cheek planes, matte poreless skin, solid groups of hair and beard, and theatrical layered costume craftsmanship. A full standing figure must measure **4.8–6.6 heads tall**, with a target of **5.5–6.4**. Mark `fail` and redraw realistic 7–8-head figures, pores or wrinkles, individual hairs or stubble, waxy game faces, facial features that flatten into 2D color blocks, **narrow, squinting, beady, triangular, overly slanted or shifty eyes and cunning sideways smirks (`贼眉鼠眼`)**, or **overly plain, flat monochrome, under-adorned clothing (`衣着过于朴素`)** on non-labor roles.

When a passage calls for gray hair, apply the [natural graying standard](../shared/references/art-bible.md#natural-graying) to the cast state and prompts. Inspect the temples on the cast sheet and scene-lit pilot at native and phone size. A solid white streak that reads as dye needs correction before pilot approval.

**Never draw eerie, creepy, sinister, ghastly, or horror-styled images (`阴森`画面).** Follow the [no eerie or horror imagery standard](../shared/references/art-bible.md#no-eerie-or-horror-imagery) across every cast sheet, scene master, pilot, shot endpoint, finale plate and publishing cover. Keep nocturnal, rainy, wintry, solitary or mourning poems translucent, breathable and humane — pair clear moonlit or overcast atmosphere with grounded moonlight or warm lantern/twilight accents so faces retain warm matte skin and clear expressive eyes, and convey grief or desolation through quiet poetic scenery rather than sickly green casts, crushed pitch-black voids, bottom-up horror lighting, ghosts, skulls/bones or haunted motifs. Keep eerie or horror vocabulary (even negated) out of positive prompts, continuity locks and storyboard visual descriptions; `plan` and `image-job` block those triggers automatically.

**Never draw physical letters, scrolls, manuscripts, or open book pages as blank white paper (`所有纸张/信件不得是白纸`).** Follow the [diegetic paper and ink writing standard](../shared/references/art-bible.md#diegetic-paper-letters-and-ink-writing): keep floating on-screen UI subtitles, title cards and watermarks out of generated stills, while always rendering in-world letters, poem sheets, scrolls and open books as warm ivory/aged handmade Xuan paper with fiber grain, fold creases or faint ruled column borders, visibly filled with vertical columns of refined dark-ink Chinese brush handwriting (never blank stark-white sheets). `plan` and `image-job` block explicit blank-paper cues, warn on unwritten paper/letter props, and automatically reinforce diegetic Xuan paper and vertical dark-ink brushwork whenever paper or letter props appear.

**Prepare every image job with `preprocess.py image-job`**, including hosted `image_gen`, Qwen and manual generation. Its reference assembly and batch checks apply to all three routes. See the [image job workflow](references/workflow.md#image-jobs) and [character pilot](references/workflow.md#character-pilot).

1. **Prepare the references and cast sheets.** Define the role, individual facial geometry, age, dynasty garments, textiles, footwear, hair and ornaments in `continuity_bible.json`. Record the creator-facing rationale in `design_note` and the current appearance in `lock` and `states`. Choose details visible in the episode's actual framing. For a creator-named **returning person**, inspect the earlier work and declare its [identity reference](../shared/references/continuity-bible.md#returning-characters). For an aesthetic reference, describe the particular design traits to borrow. `image-job --kind sheet` uses the earlier person as the primary facial reference when specified. New cast designs use the channel's character benchmark for rendering craft. Set `gender` for the appropriate style benchmark. Use `image-job --kind scene-master` for unoccupied sets and recurring prop sheets. Follow [Dress for the passage](../shared/references/continuity-bible.md#dress-for-the-passage).
2. **Confirm one pilot in the episode’s lighting.** Once the cast sheets are ready, use `image-job --kind pilot` for a single shot with a clearly visible face (putting the cast sheet **before** `char_style_anchor` so the protagonist's unique face dominates). `character-style <episode>` creates a three-panel comparison of the approved animation reference, the generated image with its native-resolution face crop, and the rejected realistic CG reference. Measure `head_height_px` and `body_height_px` for each standing character (a ratio above `6.6` fails), record `shape` (explicitly verifying **large open rounded eyes**, centered irises and relaxed brows — rejecting any narrow, squinting, slanted or shifty `贼眉鼠眼` look), `surface`, `closer_to`, **`face_distinctiveness`** on each cast sheet (compare new casting with the benchmark and other people, or match the returning person's facial landmarks), and **`wardrobe_fit`** for both the full figure and the details visible in the pilot (explicitly rejecting overly plain, flat monochrome or bare-collared outfits on non-labor roles). Show the board and face crop to the creator. After explicit approval, run `character-style <episode> --confirm-pilot` to unlock the remaining character frames.
3. **Use the style reference for both endpoints.** Prepare each endpoint with `image-job --kind frame --shot <key> --side first|last`. For occupied shots it attaches the character style reference and cast sheets, combining them into labeled boards in `refs/_cast_boards/` when slots are limited. It runs `style-prompt --character` and `footwear`, then saves the final positive prompt and reference hashes in `prompts/`. Keep uncropped originals in `originals/`. Inspect the first frame before generating `--side last`, and specify where the action ends. Use scenery references alone for unoccupied shots.
4. **Save the frames and closing card.** Write full-frame 1920 × 1080 PNGs at 16:9 to `frames/<key>/`. Leave room for subtitles and vertical verse in earlier shots. For each edition, `frames/<finale>/first.png` and `last.png` must show the complete title, dynasty, author and poem. Keep the clean unlettered plates in `refs/plates/<finale>/`.

Apply all other [shared visual invariants](../shared/references/episode-standards.md#shared-visual-invariants) to every image and inspect every visible sole.

### Channel style for the full-poem finale

Run `compose-finale` on the approved plates. It uses the [shared finale template](../shared/scripts/finale_template.py) in its fully revealed state. Reserve the centre of the background for the type, veil and seal defined in the [shared finale standard](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot).

Both editions use the same lettering, seal, stanza breaks and light or dark theme, even when they end on different backgrounds. Composite the frozen transparent layer onto both endpoints. Changes to the series design belong in the shared template. Episode-specific fonts, alignment, title colours or a separately drawn final slide fail style review.

## Lock the approved background

**Lock the background after approval.** For a character-only revision, edit the specified character region. Save the exact approved image as the background plate and record its path with the shot references. Keep its framing, scenery, color grade and lighting, including highlights, cast shadows and reflections. Revise the plate only when the creator explicitly requests a background or lighting change.

For a character revision, use the corresponding approved opening or closing frame as the base. Mask only the requested area, such as the face for a facial adjustment. Match the character to the light already in the scene. If the engine returns a full image, composite only the masked region onto the approved frame at its original size and position.

## Publishing covers

Choose a person who belongs in the poem's world. A landscape poem can use a separate portrait or a figure observing the scene while its scenic shots keep their original composition. Prepare `publish_covers.json` and run `covers <episode>` locally. The [cover workflow](references/workflow.md#publishing-covers) covers source selection, typography and crop review.

Open each final JPEG at phone width. Check who is visible after the horizontal or vertical crop and where the title falls relative to their face, headwear and silhouette. Record the visible person and position for each variant. Reframe or replace any cover where the figure disappears, reads as a speck, is obscured by text, or reads as eerie, sinister or horror-like.

For a cover-only request, use the same four review rows and run `covers <episode> --check`. Show the four JPEGs. After the creator confirms that set, run `covers <episode> --approved-preview <preview_id>`. Production can use the returned local cover receipt. A full episode uses the standard combined preview and delivery below.

## Review

Run `review` and open every page it lists. Check the first and last frame of each shot against the approved references, then compare the outgoing last frame with the incoming first frame for every cut in each edition. Inspect faces, fingers and soles at full resolution. After a scenic insert, compare the returning character with their last visible state. Review commentary flashbacks against the script.

Look at each pair with the captions covered, then read the assigned passage. Record in `text_image_observation` the detail in the exported frames that conveys its meaning. If a key speaker, change of light, action or shift of scale exists only in the notes, revise the art and inspect the new pair.

When posture carries the meaning of a line, read the silhouette at preview size. Check where the hands, waist and supporting surface meet and which parts a foreground object hides. Record the posture visible to the viewer and revise an ambiguous pose before presenting it.

Play each edition’s recitation in order with subtitles hidden. For each cut, record the action, gaze, sound or paired image that leads into the next shot. When the verse changes line in the middle of one action, carry the action through the break and watch the sequence again. If an early object or gesture returns, check that the later shot gives it meaning.

Before showing a character-edit preview, compare its decoded PNG pixels against the approved frame on the same pixel grid. Include the feathered edge in the edit mask. Require zero changed pixels outside it and record the count in the pair's review reason.

In `review.json`, record a decision and an observable reason for each pair and cut. Repair a failed image within the approved scope, rerun `review` and revisit the affected rows.

Read the pairs board from the channel reference to each opening and closing frame. Record the visible comparison in `style_observation`, citing a material, depth cue or character detail. For example, compare the wet stone's broad, soft reflection across a cut from moonlight to dawn. Compare the last scenic shot with the finale's clean plate for each edition. Mark any frame, finale plate or cover as `fail` and redraw it if its lighting, color cast, expression or motifs read as eerie, sinister, ghastly or horror-like (such as sickly green casts, crushed pitch-black voids swallowing faces or sets, bottom-up horror lighting or macabre tropes), or if any visible physical letter, paper sheet, scroll or open book renders as blank white paper or sharp garbled pseudo-Hanzi. Rework a failed image or layer and review the affected cuts again.

For occupied shots, open the `character-frames` comparison and both original images. Record each character’s shape and surface in `character_style` at each endpoint. For rear views, inspect the hair knot, shoulders, neck, folds and silhouette. For a hand-only shot, inspect the fingers and the light on them. Redraw any frame that departs from the character style and recheck the cuts that use it.

Open both lettered finale PNGs at reading size and in a phone-size preview. Check the title, attribution, seal, stanza order, punctuation, rare characters and last line. Mark each endpoint in `full_text_readable` after reading it.

## Preview, confirm and deliver

Run `verify` after all rows pass. It checks file format, dimensions, hashes and current decisions, writes the local `handoff.json` with its `preview_id`, and renders the standard overview `分镜总览.jpg` (both editions in playback order, opening and closing frame per shot). Show the creator all four final covers, the local `分镜说明.md`, `分镜总览.jpg` and the lettered `frames/<finale>/last.png`. Include the changed shots at reading size on a revision. Wait for confirmation of this version.

After explicit confirmation of that preview, run `deliver <episode> --approved-preview <preview_id>` (add `--replace` for a confirmed revision of an already delivered poem). Confirm `status: delivered`, `format: poetry-preprocessing/3` and the `2N + 2F + 8` files (typically `2N + 10`) under the returned `episode_dir`, and link the creator there. Keep local-only requests local.
