# Working files and commands

`K` denotes the preprocessing skill directory, `P` the production skill directory and `E` the local episode workspace. Use Python 3.10+ and Pillow. The CLI locates the sibling production skill, with an optional `--production <P>` override. Each command prints JSON with `episode_dir` and `status`; exit code 0 means the step passed, 1 means a reported finding (for example `duplicate`) and 2 an error.

## Locations

| Setting | Meaning |
| --- | --- |
| `POETRY_VIDEO_ANCHOR_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors`) | Authoritative channel master anchors (`char_style_anchor.jpg` [EP04 Xin Qiji], `char_style_anchor_female.jpg` [EP04 female elements], `style_anchor.jpg` [character-free Jiangnan mist], review-only `reject_cg_examples.jpg`, and `anchors.json`). Read-only; `init` automatically seeds the 3 master anchors into the local workspace `refs/`. |
| `POETRY_VIDEO_PREPROCESS_WORK_DIR` | Absolute **local** work root. A bare episode name opens `<work root>/<episode>/`. Without it the work root is `./work/poetry-previews/`. It must lie outside the preprocessing folder. |
| `POETRY_VIDEO_PREPROCESS_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/预处理`) | Shared active preprocessing queue. Read for duplicate checks, `verify --delivered` and `audit`; populated by a confirmed `deliver`, and cleared of produced episodes into `预处理归档` only by `deliver_episode.py archive-preprocess` after interactive user confirmation. |
| `POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/预处理归档`) | Archived standard preprocessing packages whose videos have already been produced (read by `dedup` and cover-hash fallback; written only by `deliver_episode.py archive-preprocess`). |
| `POETRY_VIDEO_CHROMIUM` | Optional explicit path to Chrome, Edge or Chromium for `compose-finale` and named-master typography verification when the browser is not on `PATH` or in a standard install location. |

Name the episode `<author>_<poem_title>[_<subtitle>]`, the `episode_slug` from the [shared standards](../../shared/references/episode-standards.md). `dedup` reports it as `standard_name`; `deliver` always uses it for the destination folder, whatever the local folder is called. An absolute path also opens an existing local workspace directly.

## 1. Duplicate check

```text
python <K>/scripts/preprocess.py dedup <episode> --author "叶绍翁" --title "游园不值"
```

The production queues use `POETRY_VIDEO_DELIVERY_ROOT` or the individual review, publish and archive environment variables in the [repository guide](../../README.md). The checker also reads receipts from local sibling workspaces and every package in the preprocessing folder. Its receipt `qa/preprocess/dedup.json` and its lock stay in the local work root. Resuming the same local directory excludes its own receipt.

A `duplicate` result identifies the source. For `needs_comparison`, check subtitles, first lines or original texts, then repeat with `--distinction "evidence distinguishing the two poems"`. An actual duplicate or unavailable source stays visible in the receipt. To revise this poem's own delivered package from a new workspace, add `--revise`: the matching package at the standard name is recorded as `revision_of`, and every other match still blocks.

## 2. Workspace

When an already archived or queued film needs covers in a fresh workspace, use `dedup <episode> --author … --title … --revise-covers`. An exact existing episode returns `cover_revision` with its source. Follow with `init` and the local cover workflow. This result permits cover artwork, including a character sheet and reference-only portrait, while full storyboard creation and delivery still require `clear`.

```text
python <K>/scripts/preprocess.py init <episode>
```

After a clear check, `init` writes `E/preprocess.json` with the checked author and title, the 1920 × 1080 size and the standard input names, and creates the standard folders. It never overwrites an existing `preprocess.json`. The report lists the inputs to author next with their shared templates, and `nonstandard_inputs` lists any input that departs from the standard names.

```json
{
  "author": "叶绍翁",
  "title": "游园不值",
  "size": [1920, 1080],
  "recitation_arc": "",
  "keyframes_spec": "keyframes_spec.json",
  "editions": {
    "recitation": {"manifest": "cuts/recitation.json", "voice_plan": "script/recitation.json"},
    "appreciation": {"manifest": "cuts/appreciation.json", "voice_plan": "script/appreciation.json"}
  }
}
```

## 3. Inputs

New full episodes set `wardrobe_from_verse: true` in `preprocess.json`. For each played costume state, fill in the bible's [wardrobe_readings](../../shared/references/continuity-bible.md#clothing-in-the-verse) before `plan` or a character image job. The planner checks quoted verse, the wearer's actual costume text and the cited shot and action. Existing character plans that contain explicit garment compounds are checked on revision. Costume sheet review and designated frame pairs need a visual observation for each quoted cue. If the words are figurative or refer to someone out of sight, explain that reading. Review the material and interpretation against the image itself.

- Each text plan uses the [voice-plan format](../../shared/assets/voice-plan-template.json). Read `beat`, `role` and original `text` from `jobs[0].segments[]`. A beat can have several sentences. Audio is optional at this stage. If `voice_plan` is omitted, use `voice_plan_json` from the corresponding edit manifest.
- Edit manifests use the [production shot-list format](../../shared/assets/episode-template.json). A shared opening could be `{"keyframe":"visitor_at_gate","beat":1}`, with the visitor raising a hand to knock and the mossy threshold visible. The appreciation edit might add `{"keyframe":"visitor_waiting","beat":2}` and `{"keyframe":"detail_revealed","beat":2}`. Finish each edition with a dedicated `{"keyframe":"closing","span":"finale"}`. Compare the complete recited text against the original poem and the commentary visuals against the actual explanations.
- Each playable shot in the [keyframe specification](../../shared/assets/keyframes-spec-template.json) has a `key`, `scene` and `action`. Use `entry_state` and `exit_state` for visible action facts. A master used only for reference can set `reference_only: true`; character and object sheets use `continuity: false`. Use `hold_reason` for deliberately identical endpoint pixels.
- Paths in `preprocess.json` are relative to `E`. A manifest's own `voice_plan_json` is relative to that manifest. Character sheets, item sheets and optional `master_image` paths are relative to the continuity bible. A played scene master uses its first frame. A reference-only master defaults to `refs/<master>.png` (also checking `refs/<master>.jpg` and `<out_dir>/<master>.png|.jpg`); set `master_image` for another approved file.
- Write the full narration in the appreciation voice plan, then complete `appreciation_review` in the appreciation edit manifest using the [shared writing and read-through standard](../../shared/references/appreciation-script.md). Run `plan` before drawing. It matches those excerpts to the actual narration and original verse and checks script order, shot coverage, wording, continuity, footwear, visual style and the no-eerie-imagery guard.
- Each edition's final storyboard entry prints the title, author and complete on-screen poem from the poem-role segments. This display has no additional voice beat. When the manifest supplies `full_poem_finale.columns`, their characters and order must match those segments. Both editions share the same card specification, including when their closing shots differ.

## 4. Creator storyboard

```text
python <K>/scripts/preprocess.py plan <episode>
python <P>/scripts/check_consistency.py footwear <positive-visual-prompt.txt>
python <P>/scripts/check_consistency.py style-prompt <positive-visual-prompt.txt>
```

`plan` validates the scripts and edit lists, then writes `E/分镜说明.md` before images are generated. When `continuity_bible.json` defines cast members, it also prints `## 人物造型与服饰设定` (showing each character's `role`, Chinese `design_note`, facial `lock`, and `states` attire/footwear/headwear/ornaments) and returns any `continuity_warnings` (such as vague or duplicate facial locks that risk same-face cloning, missing wardrobe states, unintended peasant/coarse-hemp or overly plain/under-detailed costume wording on non-labor roles, duplicate wardrobes across distinct cast members, plain men's black cloth shoes on female roles, female states missing scene-appropriate hair ornaments, or paper/letter/scroll props described without visible ink brushwork). It also blocks shifty/narrow/squinting eye triggers (`贼眉鼠眼`), explicit blank-paper cues (`白纸`), and eerie/horror triggers. It lists the recitation edition and appreciation edition separately in playback order. Shots sharing a beat appear under the same verse or narration. Each shot has its own opening image, action and ending image. On `review` and `verify` the document is rebuilt from the inputs, with links to the available frame PNGs. The CLI and the verified receipt report its path in `storyboard`.

For a new plan, write the creator-facing notes in Chinese in these three source files. Edit the sources to revise the generated document.

- In `preprocess.json`, set `recitation_arc` to one sentence covering the change across the poem, for example “书生踏苔访园，叩门久候，抬眼见到墙头红杏，才想见墙内春色。”
- In the keyframe spec, give each playable shot a `storyboard` object. The same notes serve both editions whenever they share the shot.

```json
{
  "title": "久候抬眸",
  "framing": "侧面近景，门板和书生的脸同框。",
  "first": "书生的指节还贴着门板，目光停在门上。",
  "action": "他等了一会儿，慢慢收手，朝墙头望去。",
  "last": "手已放下，脸微仰，视线落在画面右上方。"
}
```

- In each edition's edit manifest, add `cut_reason` to the incoming shot when it follows another one. For the branch close-up after the waiting shot, use `{"keyframe":"s05","beat":3,"cut_reason":"顺着书生抬起的目光切到墙头，揭晓他刚看见的红杏。"}`. A shared finale can have different reasons in the two edits.

For each edition's first played shot, put the visible change in `storyboard.action`. The planner and storyboard renderer use the first nonblank string in `storyboard.action` or the older `shot.action` field. A generation `prompt` or a `hold_reason` alone leaves the action missing. `plan` lists `<edition>/<key>:action` for each affected edition, including both when they share the opener. Local `verify` records the missing entries and sets `storyboard_complete` to false.

Earlier projects can run the same commands. Their existing framing, actions, continuity states and documented transitions populate the storyboard. Missing endpoint descriptions or cut reasons are marked “待补” so the creator can add them before confirmation. If the workspace already contains a handwritten `分镜说明.md`, the CLI keeps it and writes `分镜说明_生成版.md`; delivery still exports the generated document under the standard name `分镜说明.md`.

## 5–6. Images and the closing card

For a poem or commentary shot, put an exact phrase from its own voice beat in `storyboard.text_cue`. Use `storyboard.visual_evidence` to describe the visible relationship, gesture, motion, weather, light or scale that conveys it. For instance, a kindly question needs a legible relationship between speaker and listener. Review the actual images independently and record what is visible in the pair's `text_image_observation`.

Store hosted-engine originals in `E/originals/`, logged prompts in `E/prompts/`, references in `E/refs/` and 1920 × 1080 PNGs in `E/frames/<key>/first.png` and `last.png`. Preserve the original when conforming to the episode size.

### Image jobs

Use `preprocess.py image-job` to assemble the references and prompt for every hosted `image_gen`, Qwen or manual generation job. The same reference and batch checks apply to each route.

```text
python <K>/scripts/preprocess.py image-job <episode> --kind sheet --character <cid> [--char-state <state>] --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind scene-master --shot <master_or_prop_sheet_key> [--target <rel_path>] --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind pilot --shot <sample_key> --side first --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind frame --shot <key> --side <first|last> [--prev <prev_key/side>] --prompt-file <p.txt>
```

- **Reference checks.** The command rejects the retired 472 × 265 EP05 semi-realistic thumbnail, the EP05 1080p CG turnaround, the photorealistic rain-on-bamboo image, the review-only rejection board and character style references under 1024 px wide.
- **Reference order.** A new person's sheet starts with `char_style_anchor` for rendering craft. A [creator-specified returning person's](../../shared/references/continuity-bible.md#returning-characters) sheet starts with the named earlier face, then the channel shader reference. Earlier identity images stay out of automatic pilot and endpoint reference assembly. A character with `"gender": "female"` in `continuity_bible.json` uses `char_style_anchor_female`. `--kind scene-master` also supports unoccupied recurring prop sheets (`continuity: false`, passing `--target` if saving outside `refs/<key>.png`). Every occupied `--kind pilot` or `--kind frame` job places the depicted **cast sheet(s) FIRST** (primary facial identity) and attaches `char_style_anchor` **AFTER** the cast sheet(s) strictly as a secondary 3D shader safeguard (`DO NOT COPY FACE`), including ending frames. Above `--max-refs` (default 4), the command combines them into labeled boards in `refs/_cast_boards/` with cast sheets on the left and the shader-only benchmark on the right.
- **Prompts, wardrobe and approval.** Character jobs automatically inject each depicted character's selected `char_state` wardrobe text from `continuity_bible.json` (plus `role`, facial `lock`, and any requested identity continuity on sheet jobs), reinforce theatrical layered costume richness for non-labor roles, prepend `CHAR_STYLE_PREFIX` (locking **large open clearly rounded animated eyes** with centered irises and relaxed brows), and run `style-prompt --character` (including eerie/horror imagery, shifty-eye, and blank-paper checks) and `footwear`; unoccupied jobs also run `style-prompt` (including eerie/horror imagery and blank-paper checks) and `footwear`. Whenever a job or its attached items depict physical letters, paper sheets, scrolls or open book pages, `image-job` automatically reinforces warm handmade Xuan paper with vertical columns of refined dark-ink Chinese brush handwriting so paper never renders blank white. Keep eerie/horror, blank-paper, and narrow/sly/shifty-eye vocabulary (even negated) out of positive prompts and write clear, luminous poetic lighting instead. The final prompt and reference hashes are saved in `E/prompts/<name>.txt` and `.json`. `character-style --confirm-pilot` unlocks subsequent character frames.

### Character pilot

`init` copies the approved references from `_channel_anchors/` to `refs/style_anchor.jpg`, `refs/char_style_anchor.jpg` (Xin Qiji) and `refs/char_style_anchor_female.jpg` (EP04 female reference). In `keyframes_spec.json`, set `char_style_anchor` and `char_style_source`. For a female character, also set `char_style_anchor_female` and mark her `"gender": "female"` in `continuity_bible.json`. Use the unoccupied landscape for setting only. Exclude newly generated episode characters, rejected previews and retired references from the benchmarks.

Select a shot in `character_style_sample`. Use `image-job --kind pilot` to generate `frames/<key>/first.png` in the episode’s lighting, in close-up or medium close-up. Show the eye sockets, nose, cheeks and hairline in front or three-quarter view. If the finished film shows only backs or hands, add a `reference_only: true` pilot under the same lighting. Set `character_style_face_box` to `[left, top, right, bottom]` in pixels on that PNG, enclosing the face and hairline.

```text
python <K>/scripts/preprocess.py character-style <episode>
python <K>/scripts/preprocess.py character-style <episode> --check
# After showing the three-panel comparison and native-resolution face crop and receiving explicit approval
python <K>/scripts/preprocess.py character-style <episode> --confirm-pilot --note "Creator approved the 3D animated character style in the pilot"
```

The first command writes `qa/preprocess/character_style.json`, the native-resolution face crop and a three-panel sheet comparing the channel’s animation reference, the generated image or face crop, and the rejected realistic CG example. Open the originals for every `sheet/<character>/<state>` and `sample/<shot>`.
- In `shape`, describe the brows and eyes — explicitly confirming **large, open, clearly rounded animated eyes** with centered irises, relaxed brows and a frank gaze (reject and redraw any narrow, squinting, slanted or shifty `贼眉鼠眼` look) — along with the volume of the eyelids, the nose and cheek planes, and the head and body silhouette. In `surface`, record how light falls on the matte cheek and how the hair and beard are grouped.
- Set `closer_to` to `"channel_animation_anchor"` only when the result is visibly closer to the approved reference on the left. Rework a result that resembles the CG example on the right.
- For each `sheet/*`, measure the standing figure and verify facial distinctiveness, round-eye clarity, and theatrical historical wardrobe richness. Enter positive integers for `head_height_px` (chin to crown, excluding tall headwear or a topknot) and `body_height_px` (crown to soles); the accepted body-to-head ratio is **4.8–6.6**, with a target of **5.5–6.4** (values above 6.6 fail). In `face_distinctiveness`, record concrete differences from other cast or, for the named returning person, features shared with the earlier film and any age or performance change. The comparison board includes the credited earlier views. In `wardrobe_fit`, record the full figure's layered tailoring, textile sheen/weave, embroidered or brocade borders, waist hardware/pendants, headwear/ornaments and ground contact on the sheet — rejecting any non-labor outfit that reads overly plain, flat monochrome, or bare-collared (`衣着过于朴素`) — then check the visible headwear, collar, sleeve, trim or ornament details in the new `sample/*` pilot. The existing batch shot observations carry costume continuity through both endpoints.
- After visual and proportion checks pass, `character-style --check` returns `awaiting_creator_confirmation`. Show the creator the board and face crop. Once they explicitly approve, `--confirm-pilot` records a receipt bound to the current sheet and pilot hashes. Batch generation starts when `--check` returns `passed`. Changes to the current sheet, pilot, or credited identity evidence invalidate the confirmation. Existing confirmed records with the same images and no prior identity reference remain valid.

### Closing card

For a closing shot, keep its unlettered, delivery-size opening and closing images in `refs/plates/<key>/first.png` and `last.png`. Existing episodes can point the shot's `background_plates.first` and `.last` at their clean sources. Then run:

```text
python <K>/scripts/preprocess.py compose-finale <episode>
```

The still compositor and production master use the same HTML, CSS and bundled fonts. For a new card `compose-finale` finds a local Chrome, Edge or Chromium. If the executable is in a nonstandard location, set `POETRY_VIDEO_CHROMIUM` to its path. It renders the fully visible lettering once and saves the transparent layer and template fingerprint under `refs/lettering/<key>/`. A matching cached layer can be reused and verified offline with Pillow.

Set `full_poem_finale` in both manifests to the same title, dynasty and author, seal text, verse columns, stanza breaks and theme. Use the documented author name when no separate seal inscription is supplied. The template adjusts spacing for the number of columns and fits longer titles and poems. Both final PNGs are the matching clean plate plus the same layer. Read each actual PNG against the `finale_card` in its review context at full and reduced size, then record `"full_text_readable": {"first":"pass","last":"pass"}`. A substituted layout, a shifted text layer or an unlettered plate fails `verify`. After a template, text or font change, rerun `compose-finale` and review the new frames.

## Publishing covers

Save the [cover template](../assets/publish-covers-template.json) as `E/publish_covers.json` and run `python <K>/scripts/preprocess.py covers <episode>`. The command reports the four JPEG paths under `E/covers/`. The [publish kit guide](../../shared/references/publish-kit.md) defines the channel fonts, text fields, output dimensions and platform slots.

In each layout, select `keyframe` and name the depicted person in `character`. For a storyboard endpoint use a cast ID from that shot, for example `"keyframe": "frames/visitor_at_gate/first.png", "character": "visitor"`. For separate approved artwork use its local path and the person's name or role. When a scenic edit needs new cover art, add an occupied `reference_only` shot to the keyframe spec and use it as the `character_style_sample` if there is no occupied playable shot. Use the existing sheet, pilot and image-job workflow. A cover source adds no shot to either edit order.

Inspect both 16:9 covers at feed size, then the actual 4:3 and 3:4 JPEGs. Check the person's pose or silhouette survives each crop, that lettering leaves the person clear, that the face and clothes match the chosen character reference, and that the lighting and atmosphere stay clear, humane and free of eerie or horror tones. In each `cover/<variant>` row of `review.json`, set `person_visible` to `true` only after seeing the person and describe their position in `observation`. For a failed crop or eerie tone, adjust the crop centre, move the lettering or replace the source, then run `covers` and `review` again. Each decision is bound to its source, layout and JPEG bytes.

## 8–9. Review and local preview

For a standalone cover revision, `covers` prepares just its four rows in `qa/preprocess/review.json`. Fill them after inspecting the JPEGs. Run `covers <episode> --check`, show all four images and, after explicit creator confirmation, run `covers <episode> --approved-preview <preview_id>`. These commands work in the checked local episode workspace without edit lists or film masters. They produce the local `qa/preprocess/cover_handoff.json` for production's `--preprocess-handoff` option. Only full episode packages use the shared preprocessing folder.

```text
python <K>/scripts/preprocess.py review <episode>
python <K>/scripts/preprocess.py verify <episode>
```

Open all pages listed in the `boards` section of `qa/preprocess/review.json`. Inspect both endpoints per shot and every adjacent cut per edition. Each row includes its scene and script context. Record `pass` or `fail` in `result` and a concrete `observation`, for example “The right knuckles remain on the same door plank after the cut to profile.” Recheck the last visible character state after a cutaway.

On each pairs page the left image is the channel reference, followed by the opening and closing frames. Record an actual material, lighting, depth or sculpting comparison in the pair's `style_observation`, including scenic and finale backgrounds. Mark a style drift, any eerie, sinister, ghastly or horror-like lighting, cast or motif, or any physical letter/paper/scroll/book rendering as blank white paper (or garbled close-up pseudo-Hanzi) as `fail`. A missing style observation blocks `verify`.

For occupied shots also open the `character-frames` pages and each original PNG. Fill `character_style.first.<character>` and `character_style.last.<character>` separately with `result`, `shape` and `surface`. For a cropped hand or back, describe the visible shape and shading. If someone is entirely outside the frame at one endpoint, use `result: out_of_frame` and describe the entrance or exit in `observation`. The opposite endpoint requires a visual pass. If an undeclared figure appears, correct the cast or remove the stray figure before reviewing. A failed, missing or stale character reading blocks preview and delivery. The pilot, face crop and review boards stay local.

After changing an image or edit order, rerun `review`. Matching decisions are retained and affected rows return to `pending`. Run `verify` after all rows pass. It writes `qa/preprocess/handoff.json` with `status: verified_local` and renders `分镜总览.jpg`. The `preview_id` binds the frames, storyboard, both edit lists and all four reviewed covers. The overview stays local.

## 10–11. Confirmation and delivery

Show all four exported covers alongside the local `分镜说明.md`, `分镜总览.jpg`, the lettered closing frame and any revised frames. Wait for the creator to confirm that version. The operator supplies the `preview_id` on the creator's behalf after confirmation.

```text
python <K>/scripts/preprocess.py deliver <episode> --approved-preview <confirmed-preview-id> [--replace]
```

`deliver` records the result in the local `qa/preprocess/delivery.json` and checks the package in this order.

1. Match the confirmed `preview_id` to the `verified_local` receipt. Reverify the local sources read-only, recompute the preview hash and check the 1920 × 1080 opaque 8-bit RGB frames and plates.
2. Resolve `<preprocessing folder>/<standard_name>` and check for the same poem under another folder name. If the destination exists, verify its receipt and file hashes. An invalid destination stops delivery.
3. Return `already_delivered` for the exact preview already present, including a previously approved package that predates the opening-action check.
4. For a new or revised package, require an empty `missing_storyboard_fields` list. Replacing an earlier confirmed preview also requires `--replace`.
5. Assemble the `2N + 2F + 8` files (including clean closing plates under `refs/plates/<finale>/` and the `poetry-preprocessing/3` receipt with `verified`, `delivered`, `preview_id`, `delivered_at`) in a `.preprocess-transfer-*` sibling, verify that copy strictly and expose it with one rename. A replaced package is moved into the same temporary folder and removed with it.

Any failure before the rename leaves the preprocessing folder exactly as it was. If the temporary folder cannot be removed afterwards, the status is `delivered_cleanup_pending` with its path; remove it once the share releases it. Use the `episode_dir` returned by `deliver` for the creator's links.

## Inspect the preprocessing folder

```text
python <K>/scripts/preprocess.py verify --delivered <episode>
python <K>/scripts/preprocess.py audit
```

`verify --delivered` checks the package of that name in the preprocessing folder read-only: folder name, exact inventory, hashes, frame format, edit orders, finale template and `preview_id`. Auto-generated OS or NAS metadata (`Thumbs.db`, `.DS_Store`, `desktop.ini`, `._*`, `@eaDir`) is ignored for validity and reported under `os_metadata`; any other unexpected file fails. `audit` reads the whole folder and reports `standard_packages`, `invalid_packages`, `nonstandard_folders` (for example older full workspaces or reservations), `stray_files`, `interrupted_transfers` and `os_metadata`. Neither command writes. Show the creator what `audit` finds; clearing older content is the creator's decision.

To revise an older folder that is not a standard package, copy it to a local workspace, make the changes there, show the preview and deliver after confirmation once the creator has cleared or renamed the old folder.

## Production import

Copy the four confirmed JPEGs from the delivered `covers/` directory into production's `publish_kit/` with their original filenames. Use the [publish kit check](../../shared/references/publish-kit.md#gate--staging) to compare their hashes with the handoff after adding the master-synced copy.

Use the [confirmed narration](../../shared/references/appreciation-script.md#using-a-confirmed-storyboard) in the production voice plan. The delivered appreciation edit list contains the review excerpts, and its companion `分镜说明.md` contains every spoken sentence under its beat.

For animation, the production `gen_ltx2_i2v.py` accepts `--image <package>/frames/<key>/first.png --continuity-spec <spec> --shot <key>`. Describe the approved ending state in the motion prompt and compare the last usable decoded frame with `last.png`. Engines with two endpoint inputs can take both approved images directly.

For the finale, animate the clean unlettered plates delivered inside `<package>/refs/plates/<finale>/{first,last}.png` (falling back to the local preprocessing workspace only for legacy v1/v2 packages) and apply the full-poem typography once in the edit. The text-bearing `frames/<key>/` pair is the readable storyboard reference.
