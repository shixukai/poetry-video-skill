---
name: poetry-video-preprocessing
description: Prepare classical Chinese poetry video storyboards, 1080p shot endpoints and four publishing covers (each showing a clearly visible person). Handles duplicate checks, dual-edition storytelling, wardrobe derivation, character-style pilots, full-poem closing cards, visual review and confirmed delivery. Use for new episodes, storyboard/cover requests and revisions; not for voice, I2V, compositing (poetry-video-production) or platform publishing and archival (poetry-video-publishing).
---

# Poetry Video Preprocessing

Deliver two independent 1920 × 1080 PNG endpoints per shot, both edit orders (`recitation` and `appreciation`), the creator-facing `分镜说明.md`, clean closing-card plates and four publishing covers. Each exported cover must show at least one clearly recognizable person at phone size, including covers for landscape poems.

Read the [shared episode standards](../shared/references/episode-standards.md) before planning or revising a handoff; they govern poem identity, `<author>_<poem_title>[_<subtitle>]` slugs, visual invariants, closing-card typography, channel-folder writes and the `poetry-preprocessing/3` package contract.

## Nothing reaches the preprocessing folder before confirmation

**Prepare and review the episode in the local workspace. Write one standard package to the preprocessing delivery folder only after the creator explicitly confirms the final preview.**

- Keep the workspace under `POETRY_VIDEO_PREPROCESS_WORK_DIR`, never inside `POETRY_VIDEO_PREPROCESS_DIR`. Only `dedup`, `verify --delivered` and `audit` read the preprocessing folder; only `deliver` writes to it.
- Never write to the preprocessing folder by hand, by mirroring or with helper scripts. Receipts, locks, references, generations, lettering layers, prompts, boards, previews and the overview stay local; only `deliver` copies the standard package (including the approved clean closing plates `refs/plates/<finale>/{first,last}.png`).
- A start request, a revision request, silence, approval of a single sample, visual QA or a passing local `verify` is not confirmation. If any cover, frame, text, edit list or overview changes after the creator saw it, verify again, show the new preview and wait for fresh confirmation.
- A natural-language confirmation of the preview just shown is enough; pass the saved `preview_id` on the creator's behalf.

## Standard pipeline

Run every step through [`scripts/preprocess.py`](scripts/preprocess.py) with `<episode>` = `<author>_<poem_title>[_<subtitle>]` (for example `李清照_渔家傲_天接云涛连晓雾`). Do not advance until a step's gate passes. Full commands, flags, workspace layout and status codes live in [references/workflow.md](references/workflow.md).

| Step | Command or action | Standard output (local unless stated) | Gate |
| --- | --- | --- | --- |
| 1. Duplicate check | `dedup <episode> --author … --title …` | `qa/preprocess/dedup.json` | `status: clear` (or `cover_revision` for cover-only) |
| 2. Workspace | `init <episode>` | `preprocess.json`, standard folders, auto-seeded anchors in `refs/` | `nonstandard_inputs` is empty |
| 3. Scripts and shots | Write the [appreciation narration](../shared/references/appreciation-script.md), resolve garment cues in `wardrobe_readings`, author both cuts from [shared assets](../shared/assets) | `script/*.json`, `cuts/*.json`, `keyframes_spec.json`, `continuity_bible.json`, `preprocess.json:recitation_arc` | Editorial read-through complete; `plan` passes script, wardrobe, continuity and prompt checks (script-only requests stop here via [workflow §3](references/workflow.md#3-inputs)) |
| 4. Storyboard | `plan <episode>` | `分镜说明.md` (with `## 人物造型与服饰设定` when characters appear) and `人物与分镜预览.html` | Cover every beat in both editions and review cast and costumes. Storyboard-only requests stop here with the HTML and complete manuscript. |
| 5. References and frames | `image-job --kind sheet` / `scene-master` → `--kind pilot` → `character-style` → fill readings → `character-style --check` → creator approval → `character-style --confirm-pilot` → `image-job --kind frame` | `refs/`, `prompts/`, `originals/`, `frames/<key>/{first,last}.png`, clean plates `refs/plates/<finale>/{first,last}.png` | `character-style --check` returns `passed` (or `not_required` for all-scenery) before batch `--kind frame` |
| 6. Closing card | `compose-finale <episode>` | `refs/lettering/<finale>/`, lettered `frames/<finale>/{first,last}.png` | Both endpoints show the full poem in shared production typography |
| 7. Publishing covers | `covers <episode>` using [publish-covers-template.json](assets/publish-covers-template.json) | Four JPEGs in `covers/` | Two 16:9 variants, one 4:3 and one 3:4, each showing a recognizable person |
| 8. Visual review | `review <episode>` | `qa/preprocess/review.json`, `qa/preprocess/*.jpg` boards | Every row passes (`result: pass`), including `person_visible: true` per cover |
| 9. Local preview | `verify <episode>` | `人物与分镜预览.html`, `分镜总览.jpg` and `qa/preprocess/handoff.json` (`preview_id`) | `status: verified_local` **and** `storyboard_complete: true` (empty `missing_storyboard_fields`) |
| 10. Creator confirmation | Open the reported `preview_html`. Show the four covers, complete manuscript, overview, lettered finale and revised shots at reading size. | — | Explicit confirmation of this exact preview |
| 11. Delivery | `deliver <episode> --approved-preview <preview_id>` (`--replace` for a confirmed revision) | One `poetry-preprocessing/3` package (`2N + 2F + 8` files for `N` playable and `F` closing shots, typically `2N + 10`) in `预处理` + local receipt | `status: delivered` (or `already_delivered`) |

Run `audit` at any time (read-only) to report anything in `预处理` that is not a valid standard package.

Use the shared [creator preview template](assets/storyboard-preview.html) for every local HTML preview. It follows the 《江城子·密州出猎》 reference with a warm paper background, deep green Song-style headings, edition switches and expandable shots with both endpoints. Refresh it with `preview <episode>` when presenting a pilot or revision. Open the path in `preview_html`. [Preview workflow](references/workflow.md#creator-html-preview)

## Storyboard both editions as living visual storytelling

- **Deduplicate first.** Start storyboarding or generation only after `dedup` returns `clear` (or `cover_revision` via `--revise-covers` for standalone covers on an existing film). See [workflow §1](references/workflow.md#1-duplicate-check).
- **Finish the appreciation narration before choosing shots.** Follow the [shared appreciation standard](../shared/references/appreciation-script.md) so commentary renders concrete sensory imagery and complete *意境* without truncating middle or closing lines; production carries the approved narration verbatim into the voice plan.
- **Storyboard the recitation as one continuous poem.** Apply the same through-line to the recitation edition and the opening reading of the appreciation edition. In one sentence (`preprocess.json:recitation_arc`), state where the viewer starts, what shifts and what they understand at the end. Cut on a visible action, a shift of gaze or an emotional turn — a shot may span two lines, or a discovery may split one line. Preserve the original words and order.
  - For example, in 《游园不值》, follow the scholar along the mossy path to the gate, hold on the closed gate after his knock so the viewer waits with him, then follow his raised gaze to the apricot blossom above the wall — the wait in “久不开” gives the glimpse of spring its timing.
- **Cover every beat in both edit orders.** Choose each edition's opening shot per the [opening shot standard](../shared/references/art-bible.md#opening-shot) with an explicit visible `storyboard.action` within two seconds. Give each distinct framing and action a unique shot key (once per edition, ascending beats; reuse the same key across editions when framing, action and both endpoints agree). Pair a verbatim `text_cue` and `visual_evidence` on each playable shot, and explain every transition in `cut_reason`. See [workflow §3–4](references/workflow.md#4-creator-storyboard).
- **Design expressive endpoints & motivated camera movement (anti-static-slideshow rule):** Never design an entire episode as locked-tripod stills with tiny hand twitches. On every playable non-finale shot, declare `camera_move` (`slow_dolly_in`, `pull_back_reveal`, `lateral_track`, `pan_sweep`, `arc_orbit`, `follow_track`, `crane_rise`, `crane_descend`, `tilt_follow`, `rack_focus`, or deliberate `locked_still`, keeping `locked_still <= 50%`), `endpoint_delta_type` (`same_frame_acting`, `camera_progression`, or `deliberate_hold`), and Chinese `storyboard.camera` (运镜方式与情绪动机) + `storyboard.acting_arc` (`起势 → 顿挫/转折 → 落态` observable physical micro-beats — gaze shift, breath/shoulders, fingers, sleeve lag — never abstract mood adjectives). Follow [camera-recipes.md](../shared/references/camera-recipes.md) for per-move first-frame preconditions (contact-proximal hands, `<= 90°` head turns/pans, `30°–90°` single-figure arcs, living internal motion on `locked_still`, and clean frame borders) and curated classical-poetry recipes. Split long appreciation beats (`> 8.5–10 s`) into **2–3 complementary shots** (`4–7 s` per character acting beat; `6–10 s` per scenic glide) instead of expecting production to stretch one pair across 15–25 s. When `endpoint_delta_type == "camera_progression"`, let `last.png` visibly advance framing/scale/elevation/focus inside the same set and lighting, and allow honest emotional gaze/brow shifts while preserving rounded eye anatomy ([art-bible.md](../shared/references/art-bible.md#core-visual-signature)).

## Derive clothing from the verse before casting

Read the original verse for every named garment, material, fastening and handling verb, and record each cue in `continuity_bible.json` under [wardrobe_readings](../shared/references/continuity-bible.md#clothing-in-the-verse). Carry a handled garment's visible state through `entry_state` and `exit_state` into later shots (marking any temporary pose already drawn on an approved sheet as `sheet_only_pose`).

For details the poem leaves open, design dynasty-accurate, feature-film-rich garments, textiles, waist accessories, gender-appropriate footwear and coordinated headwear per [Dress for the passage](../shared/references/continuity-bible.md#dress-for-the-passage) — never default non-labor, non-mourning roles to overly plain monochrome attire (`衣着过于朴素`). Inspect the cast sheet and scene-lit pilot against this evidence before approval.

## Generate references, frames and closing card

Prepare every image generation job with `preprocess.py image-job` (for hosted `image_gen`, Qwen and manual routes alike). It prepares the prompt and ordered references (`target` is `frames/<key>/{first,last}.png` for narrative shots and clean `refs/plates/<finale>/{first,last}.png` for closing shots), places cast sheets ahead of `char_style_anchor` automatically, injects wardrobe and diegetic paper cues, and runs `style-prompt` and `footwear`. See [Image jobs](references/workflow.md#image-jobs) and [Character pilot](references/workflow.md#character-pilot).

**Visual fail criteria (redraw before advancing):**
- **Character style, proportions & eyes:** Follow [art-bible.md](../shared/references/art-bible.md#core-visual-signature) (`_channel_anchors/` male/female/scenic masters). Measure every `sheet/<character>/<state>` row: full standing figures must sit within **4.8–6.6 heads tall** (`body_height_px ÷ head_height_px`; target `5.5–6.4`). Reject realistic 7–8-head CG, chibi `< 4.8`, pores/wrinkles/strands, 2D flat fills, narrow/squinting/slanted/shifty eyes (`贼眉鼠眼` — large open rounded animated eyes only), or same-face cloning.
- **Costume richness & footwear:** Reject overly plain monochrome outfits on non-labor roles ([Dress for the passage](../shared/references/continuity-bible.md#dress-for-the-passage)), mismatched gender footwear, and any wooden clog/geta/raised-teeth sole.
- **No eerie or horror imagery:** Keep every sheet, pilot, frame, finale plate and cover clear, breathable and humane — never eerie, sinister or horror-styled (`阴森`). `plan` and `image-job` block eerie triggers automatically ([art-bible.md](../shared/references/art-bible.md#no-eerie-or-horror-imagery)).
- **Diegetic paper & letters:** Physical letters, scrolls, manuscripts and open books must render as warm handmade Xuan paper with vertical dark-ink brush writing — never blank white paper (`所有纸张/信件不得是白纸`) or sharp garbled pseudo-Hanzi. `plan` and `image-job` block blank-paper cues and inject ink cues automatically ([art-bible.md](../shared/references/art-bible.md#diegetic-paper-letters-and-ink-writing)).
- **Natural graying:** Follow the [natural graying standard](../shared/references/art-bible.md#natural-graying); repair dye-like solid white streaks before pilot approval.

**Pilot gate:** Generate cast sheets and one face-readable scene-lit pilot, run `character-style`, measure every `sheet/*` row, fill non-placeholder `shape`, `surface`, `face_distinctiveness` and `wardrobe_fit`, run `character-style --check`, show the comparison board and native face crop to the creator, and run `character-style --confirm-pilot` after explicit approval to unlock batch character frames.

**Closing card & typography:** Run `compose-finale <episode>` on the approved clean plates (`refs/plates/<finale>/{first,last}.png`) to produce both lettered `frames/<finale>/` PNGs from the [shared finale template](../shared/scripts/finale_template.py) and [shared production typography](../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot). Both editions share identical lettering, seal, stanza breaks and theme. When the creator requests a match to a named finished film, record `finale_reference` before running the pipeline and pass the same `--match-finale` to `verify` and `deliver` ([named-master rules](../shared/references/episode-standards.md#matching-a-named-finished-film)); claim a match only when `visual.finale_typography.status == "reference_verified"`.

## Lock the approved background

After a shot's background is approved, keep its framing, scenery, grade, highlights, cast shadows and reflections fixed unless the creator explicitly requests a background or lighting change. For a character-only revision, save the approved frame as the background plate, edit only the masked character region matched to the existing scene light (compositing only the masked region onto the approved frame if the engine returns a full image), and manually verify zero changed pixels outside the feathered edit mask, recording that count in the pair's `observation`.

## Publishing covers

Choose a person who belongs in the poem's world (a landscape poem may use a dedicated `reference_only` portrait without adding a shot to either edit order). Prepare `publish_covers.json` and run `covers <episode>`. Inspect all four exported JPEGs (`16:9` A/B, `4:3` Xiaohongshu, `3:4` vertical) at phone width, confirm the person is clearly visible and unobstructed by text, and reject any eerie tone. For a standalone cover-only request, use `dedup --revise-covers`, `covers --check` (prints the cover `preview_id` in `cover_handoff.json`), show all four JPEGs, and run `covers --approved-preview <preview_id>` (`status: confirmed`) after creator confirmation. Full details in [workflow.md#publishing-covers](references/workflow.md#publishing-covers).

## Review, verify and deliver

Run `review <episode>` and open every board listed in `qa/preprocess/review.json`, recording `result` and a concrete visual `observation` for every row ([workflow §8–9](references/workflow.md#89-review-and-local-preview)):

- **Pairs & style:** Inspect both endpoints against the channel reference (`style_observation`), checking faces, fingers, soles, paper props, and absence of eerie tone. Check `context.endpoint_delta` in `review.json` — redraw any non-hold shot whose endpoints are near-identical (`mad < 6.0`) so I2V has real pose, gaze or camera-framing distance to animate. Compare the last scenic shot with each finale's clean plate.
- **Text-image & posture:** Cover the captions, read the assigned passage and record visible proof in `text_image_observation`; verify hand/waist/surface silhouettes at preview size.
- **Recitation flow & cuts:** Play each edition's recitation in order without subtitles and verify every cut carries action, gaze, sound or meaning across line breaks and cutaways.
- **Character frames:** Open the `character-frames` board and originals for occupied shots, recording `shape` and `surface` at each endpoint (`out_of_frame` allowed on one endpoint only).
- **Finale & covers:** Read every character of both lettered finale PNGs (`full_text_readable`) and confirm `person_visible: true` on all four cover rows.

Run `verify <episode>` and confirm both `status: verified_local` and `storyboard_complete: true`. Present the verified HTML with all four covers, the manuscript, overview, lettered finale and changed shots. After explicit confirmation run `deliver <episode> --approved-preview <preview_id>` (adding `--replace` for a confirmed revision). See [workflow §10–11](references/workflow.md#1011-confirmation-and-delivery).
