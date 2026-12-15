# Working files and commands

Contents: [Locations](#locations) · [1. Duplicate check](#1-duplicate-check) · [2. Workspace](#2-workspace) · [3. Inputs](#3-inputs) · [4. Creator storyboard](#4-creator-storyboard) · [5–6. Images and the closing card](#56-images-and-the-closing-card) ([Image jobs](#image-jobs), [Scene masters](#scene-masters), [Character pilot](#character-pilot), [Closing card](#closing-card)) · [Publishing covers](#publishing-covers) · [8–9. Review and local preview](#89-review-and-local-preview) · [10–11. Confirmation and delivery](#1011-confirmation-and-delivery) · [Inspect the preprocessing folder](#inspect-the-preprocessing-folder) · [Production import](#production-import)

`K` denotes the preprocessing skill directory, `P` the production skill directory and `E` the local episode workspace. Use Python 3.10+ and Pillow. The CLI locates the sibling production skill, with an optional `--production <P>` override. Episode commands print JSON with `episode_dir` and `status` (`audit` prints `preprocess_dir` and `status`; errors print `status: "error"` and `detail`). Exit code `0` means the step passed (`clear`, `cover_revision`, `initialized`, `planned`, `ready`, `not_required`, `passed`, `composed`, `confirmed`, `awaiting_visual_review`, `verified`, `verified_local`, `delivered`, `already_delivered`, `clean`), `1` means a non-passing finding or pending action (such as `duplicate`, `needs_comparison`, `unverified`, `no_matching_episode`, `awaiting_creator_confirmation`, `needs_attention`, or `delivered_cleanup_pending` — the last two are status reports, not failed runs), and `2` means an error.

## Locations

| Setting | Meaning |
| --- | --- |
| `POETRY_VIDEO_ANCHOR_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors`) | Authoritative channel master anchors (`char_style_anchor.jpg` [EP04 Xin Qiji], `char_style_anchor_female.jpg` [EP04 female elements], `style_anchor.jpg` [character-free Jiangnan mist], review-only `reject_cg_examples.jpg`, and `anchors.json`). Read-only; `init` automatically seeds the 3 master anchors into the local workspace `refs/`. |
| `POETRY_VIDEO_PREPROCESS_WORK_DIR` | Absolute local work root. A bare episode name opens `<work root>/<episode>/`. Without it the work root is `./work/poetry-previews/`. It must lie outside the preprocessing folder. |
| `POETRY_VIDEO_PREPROCESS_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/预处理`) | Shared active preprocessing queue. Read only by `dedup`, `verify --delivered` and `audit`; populated by a confirmed `deliver`, and cleared of produced episodes into `预处理归档` only by `deliver_episode.py archive-preprocess` after interactive user confirmation. |
| `POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/预处理归档`) | Archived standard preprocessing packages whose videos have already been produced (read by `dedup` and cover-hash fallback; written only by `deliver_episode.py archive-preprocess`). |
| `POETRY_VIDEO_CHROMIUM` | Optional explicit path to Chrome, Edge or Chromium for `compose-finale` and named-master typography verification when the browser is not on `PATH` or in a standard install location. |

Name the episode `<author>_<poem_title>[_<subtitle>]`, the `episode_slug` from the [shared standards](../../shared/references/episode-standards.md). `dedup` reports it as `standard_name`; `deliver` always uses it for the destination folder, whatever the local folder is called. An absolute path also opens an existing local workspace directly.

### Standard local workspace

```text
<work root>/<author>_<poem_title>[_<subtitle>]/
  preprocess.json              keyframes_spec.json        continuity_bible.json
  script/recitation.json       script/appreciation.json
  cuts/recitation.json         cuts/appreciation.json
  refs/                        style anchor, cast and object sheets, scene masters
  refs/_cast_boards/           auto-tiled cast + shader boards when slots exceed --max-refs
  refs/plates/<finale>/        clean unlettered closing plates (first.png, last.png)
  refs/lettering/<finale>/     frozen closing-card layer and fingerprint
  prompts/  originals/         logged prompts (.txt/.json) and untouched generations
  frames/<key>/first.png       frames/<key>/last.png
  publish_covers.json          covers/ (four final JPEGs)
  分镜说明.md                  (分镜说明_生成版.md if handwritten kept)   分镜总览.jpg
  人物与分镜预览.html          creator's offline preview (封面预览.html for a cover-only revision)
  qa/preprocess/               dedup.json, scene_masters.json, character_style.json,
                               character-style-face.png, cover_render.json, cover_handoff.json,
                               review.json, boards (*.jpg), handoff.json, delivery.json
```

## 1. Duplicate check

```text
python <K>/scripts/preprocess.py dedup <episode> --author "叶绍翁" --title "游园不值"
```

The production queues use `POETRY_VIDEO_DELIVERY_ROOT` or the individual review, publish and archive environment variables in the [repository guide](../../README.md). The checker also reads receipts from local sibling workspaces, active packages in `预处理`, and archived packages in `预处理归档`. Its receipt `qa/preprocess/dedup.json` and its lock stay in the local work root. Resuming the same local directory excludes its own receipt.

- A `duplicate` result identifies the matching source; stop and report it so the creator can resume that episode.
- For `needs_comparison` (for example a shared ci tune with different subtitles), compare subtitles, first lines or original poems, then repeat with `--distinction "evidence distinguishing the two poems"`.
- For `unverified` (a required storage source was unavailable), restore access and rerun `dedup`.
- To revise this poem's own delivered package from a new workspace, add `--revise`: the matching package at the standard name is recorded as `revision_of`, and every other match still blocks.
- When an already archived or queued film needs covers in a fresh workspace, run `dedup <episode> --author … --title … --revise-covers`. An exact existing episode returns `cover_revision` with its source (`no_matching_episode` if none matches). Follow with `init` and the [local cover workflow](#publishing-covers). `cover_revision` permits cover artwork (including a cast sheet and a `reference_only` portrait), while full storyboard creation and delivery still require `clear`.

## 2. Workspace

```text
python <K>/scripts/preprocess.py init <episode>
```

After a `clear` (or `cover_revision`) check, `init` writes `E/preprocess.json` with the checked author and title, the 1920 × 1080 size, `appreciation_focus_required`, `wardrobe_from_verse`, `opening_hook_required`, `opening_selection_required` and `scene_continuity_required` (`true` after `clear`, `false` after `cover_revision`), and the standard input names, seeds the three channel anchors into `refs/`, and creates the standard folders. It never overwrites an existing `preprocess.json`. The report lists the inputs to author next with their shared templates, and `nonstandard_inputs` lists any input that departs from the standard names.

```json
{
  "author": "叶绍翁",
  "title": "游园不值",
  "size": [1920, 1080],
  "appreciation_focus_required": true,
  "wardrobe_from_verse": true,
  "opening_hook_required": true,
  "opening_selection_required": true,
  "scene_continuity_required": true,
  "recitation_arc": "",
  "keyframes_spec": "keyframes_spec.json",
  "editions": {
    "recitation": {"manifest": "cuts/recitation.json", "voice_plan": "script/recitation.json"},
    "appreciation": {"manifest": "cuts/appreciation.json", "voice_plan": "script/appreciation.json"}
  }
}
```

## 3. Inputs

Start visual work with [scene research and viewpoint](../../shared/references/scene-context.md). Run `python scripts/preprocess.py context <episode>` after recording the original text and before composing either storyboard. For each master, inspect the picture against that brief and fill `setting_observation` alongside the spatial review. See the research section of both creator previews before accepting any cover or frame.

`init` sets `wardrobe_from_verse: true` for a new full episode (`false` for a cover-only revision). For each played costume state, fill in the bible's [wardrobe_readings](../../shared/references/continuity-bible.md#clothing-in-the-verse) before `plan` or a character image job. The planner checks quoted verse, the wearer's actual costume text and the cited shot and action. Existing character plans that contain explicit garment compounds are checked on revision. Costume sheet review and designated `shot/*` review rows require a `wardrobe_observations` entry (keyed by quote) for each quoted cue. If the words are figurative or refer to someone out of sight, explain that reading. Review the material and interpretation against the image itself.

- Plan the [spoken title and author](../../shared/references/appreciation-script.md#spoken-opening) first. Record the same `work_form` and set `opening_quote` to null in both cuts. Show the actual words of each opening segment in the preview. Plan the image or sound that leads into the first full line in `cut_reason`.
- Each text plan uses the [voice-plan format](../../shared/assets/voice-plan-template.json). Read `beat`, `role` and original `text` from `jobs[0].segments[]`. A beat can have several sentences. Audio is optional at this stage. If `voice_plan` is omitted, use `voice_plan_json` from the corresponding edit manifest.
- Edit manifests use the [production shot-list format](../../shared/assets/episode-template.json). Each shot `keyframe` may appear only once per edition, and `beat` numbers must be non-decreasing (ascending). A shared opening could be `{"keyframe":"visitor_at_gate","beat":1}`, with the visitor raising a hand to knock and the mossy threshold visible. The appreciation edit might add `{"keyframe":"visitor_waiting","beat":2}` and `{"keyframe":"detail_revealed","beat":2}`. Finish each edition with a dedicated `{"keyframe":"closing","span":"finale"}`. Compare the complete recited text against the original poem and the commentary visuals against the actual explanations.
- Each playable shot in the [keyframe specification](../../shared/assets/keyframes-spec-template.json) has a `key`, `scene` and `action`. On **each edition's first shot (`镜头 01`)**, follow the [opening shot standard](../../shared/references/art-bible.md#opening-shot) to hook viewers in `0–2 s` via visual spectacle or poetic suspense (never a bland warm-up): declare `opening_hook_type` (`visual_awe` | `suspense` | `both`) and Chinese `storyboard.opening_hook` alongside a visible `storyboard.action`. Use `entry_state` and `exit_state` for visible action and emotional-gaze deltas (avoid identical static poses on acting shots). Declare the [planned `camera_move`](../../shared/references/camera-recipes.md#direct-attention-across-shots), `endpoint_delta_type` (`same_frame_acting` | `camera_progression` | `deliberate_hold`), and on occupied shots follow [acting and blocking](../../shared/references/acting-and-blocking.md) for `acting_span`, Chinese staging and [coverage in each edit](../../shared/references/acting-and-blocking.md#5-direct-the-sequence). A master used only for reference can set `reference_only: true`; character and object sheets use `continuity: false`. Use `hold_reason` for deliberately identical endpoint pixels.
- Paths in `preprocess.json` are relative to `E`. A manifest's own `voice_plan_json` is relative to that manifest. Character sheets, item sheets and optional `master_image` paths are relative to the continuity bible. A played scene master uses its first frame. A reference-only master defaults to `refs/<master>.png` (also checking `refs/<master>.jpg` and `<out_dir>/<master>.png|.jpg`); set `master_image` for another approved file.
- Choose the [focus and depth](../../shared/references/appreciation-script.md#choose-one-discovery) before writing the appreciation voice plan. After the read-through, finish `appreciation_review` in `cuts/appreciation.json`. For a full storyboard [link its focal shot](../../shared/references/appreciation-script.md#carry-the-thread-into-the-shots). New full projects require this focus. Existing projects can opt in by adding it. Run `plan` before drawing. It checks the excerpts against the actual narration and verse, the focal shot, script order, coverage, wording, continuity, footwear, style, paper and atmosphere.
- **Script-only request.** After `dedup` and `init`, verify the full work and the context needed for your reading. Write the appreciation voice plan and edit manifest with the correct credit, `full_poem_finale` and `appreciation_review`. Omit `shots` and `verse_overlays` until storyboarding. Run the text check below.
  ```text
  python <P>/scripts/check_consistency.py appreciation <voice-plan.json> --manifest <appreciation-edit.json> --require-focus
  ```
  For an earlier approved script omit `--require-focus`. Show the finished script, what the listener can discover in the original words and the estimated total duration when present. Stop here. No shot key, artwork or audio is needed for a script-only request.
- Each edition's final storyboard entry prints the title, author and complete on-screen poem from the poem-role segments. This display has no additional voice beat. When the manifest supplies `full_poem_finale.columns`, their characters and order must match those segments. Both editions share the same card specification, including when their closing shots differ.

## 4. Creator storyboard

```text
python <K>/scripts/preprocess.py plan <episode>
# Optional manual checks for a hand-written positive prompt (image-job runs both automatically):
python <P>/scripts/check_consistency.py footwear <positive-visual-prompt.txt>
python <P>/scripts/check_consistency.py style-prompt --character <positive-visual-prompt.txt>
```

Review **赏析设计** in the Markdown and HTML previews for a focused script. Use **查看重点镜头** in the HTML to open the relevant shot in 赏析版. Check the estimated duration, the visible change against the spoken reading and the closing image against the intended ending. The plan is editorial material only.

`plan` validates the scripts and edit lists, then writes `E/分镜说明.md` before images are generated. When `continuity_bible.json` defines cast members, it also prints `## 人物造型与服饰设定` (showing each character's `role`, Chinese `design_note`, facial `lock`, and `states` attire/footwear/headwear/ornaments) and returns any `continuity_warnings` (such as vague or duplicate facial locks that risk same-face cloning, missing wardrobe states, unintended peasant/coarse-hemp or overly plain costume wording on non-labor roles, duplicate wardrobes across distinct cast members, plain men's black cloth shoes on female roles, female states missing scene-appropriate hair ornaments, or paper/letter/scroll props described without visible ink brushwork). It also blocks shifty/narrow/squinting eye triggers, explicit blank-paper cues (`白纸`), and eerie/horror triggers. It lists the recitation edition and appreciation edition separately in playback order. Shots sharing a beat appear under the same verse or narration. Each shot has its own opening image, action and ending image. On `review` and `verify` the document is rebuilt from the inputs, with links to the available frame PNGs. The CLI and the verified receipt report its path in `storyboard`.

For a new plan, write the creator-facing notes in Chinese in these three source files. Edit the sources to revise the generated document.

- In `preprocess.json`, set `recitation_arc` to one sentence covering the change across the poem, for example “书生踏苔访园，叩门久候，抬眼见到墙头红杏，才想见墙内春色。”
- In the keyframe spec, give each playable shot a `storyboard` object. The same notes serve both editions whenever they share the shot.

```json
{
  "title": "久候抬眸",
  "opening_hook": "（仅首镜填写）晨光斜切苔阶与紧闭柴扉，书生叩门后指节仍贴着门板，寂静中抛出“门内究竟有无主人”的悬疑，立刻留住观众。",
  "blocking": "斜45°侧面机位，门板在画右纵深、书生略倾身立于画左，重心前压、抬臂与躯干拉开清晰剪影，拒绝正面站桩。",
  "framing": "侧面近景，门板和书生的脸同框。",
  "camera": "指节停住时缓推近，等视线离开门板，停在侧脸上，右上方留出他望去的方向。",
  "acting_arc": "门内无人回应。他想再叩，指节刚离开门板就停住；目光越过门楣时，手才放下。",
  "first": "书生的指节还贴着门板，目光停在门上。",
  "action": "他等了一会儿，慢慢收手，朝墙头望去。",
  "last": "镜头推至更近的侧脸，手已放下，脸微仰，视线落在画面右上方。"
}
```

- For every poem or commentary shot, also put a short verbatim phrase from its voice beat in `storyboard.text_cue` and describe the visible relationship, gesture, motion, weather, light or scale that conveys it in `storyboard.visual_evidence`. Review the actual images independently and record what is visible in the pair's `text_image_observation`.
- In each edition's edit manifest, add `cut_reason` to the incoming shot when it follows another one. For the branch close-up after the waiting shot, use `{"keyframe":"s05","beat":3,"cut_reason":"顺着书生抬起的目光切到墙头，揭晓他刚看见的红杏。"}`. A shared finale can have different reasons in the two edits.

For each edition's first played shot (`镜头 01`), declare a scroll-stopping `0–2 s` retention hook per [art-bible.md#opening-shot](../../shared/references/art-bible.md#opening-shot): set `opening_hook_type` (`visual_awe` | `suspense` | `both`) on the shot, write concrete Chinese `storyboard.opening_hook` (never a rubber-stamp tag like `惊艳` or `有悬疑`), and put the visible change in `storyboard.action`. The planner and storyboard renderer use the first nonblank string in `storyboard.action` or the older `shot.action` field. A generation `prompt` or a `hold_reason` alone leaves the action missing. `plan` lists `<edition>/<key>:action` (and, when `opening_hook_required` is `true`, `<edition>/<key>:opening_hook_type` and `<edition>/<key>:opening_hook`) for each affected edition, warns if an opening shot uses `locked_still` or `deliberate_hold` without a `suspense`/`both` hook, and screens `storyboard.opening_hook` through the eerie-imagery and continuity guards. Local `verify` records any missing entries and sets `storyboard_complete` to `false`.

Earlier projects can run the same commands. Their existing framing, actions, continuity states and documented transitions populate the storyboard. Missing endpoint descriptions or cut reasons are marked “待补” so the creator can add them before confirmation. If the workspace already contains a handwritten `分镜说明.md`, the CLI keeps it and writes `分镜说明_生成版.md`; delivery still exports the generated document under the standard name `分镜说明.md`.

### Creator HTML preview

`plan`, `review` and local `verify` render the same [offline template](../assets/storyboard-preview.html). Give the creator the path reported in `preview_html`. The page opens directly from disk. Its first section follows both edit orders, with the first shot expanded in each edition. Each shot pairs the original verse or narration with its staging, action, endpoint and transition. Desktop places the two frames side by side. Phones stack them in reading order. Selecting an image opens the original at full size.

Run `python <K>/scripts/preprocess.py preview <episode>` after an intermediate change, such as a new pilot, a costume revision or a replacement endpoint. It refreshes the manuscript and HTML from the current plan and regenerates the overview when all endpoints exist. The `preview_ready` result is for viewing. Final confirmation uses the `preview_id` from local `verify` or the cover-only `covers --check`.

The pilot, native face crop, comparison boards, cast sheets, scene masters, finale plates and publishing covers appear as available. Use the scene's optional `label` and `design_note` for a Chinese caption. To show a specific revision, add an optional `preview_comparisons` entry in `preprocess.json`, for example `{"section": "cast", "file": "qa/鞋履对照.jpg", "caption": "两套服饰的鞋履对照"}`. The section IDs are `cuts`, `pilot`, `cast`, `sets`, `finale` and `covers`. Episode-specific artwork and wording come from the local inputs.

Keep the HTML, its linked originals and `qa/preprocess/preview-media/` together when sharing a local copy. A handwritten HTML page is preserved alongside the generated version. HTML and its cached images stay in the local workspace.

## 5–6. Images and the closing card

Store hosted-engine originals in `E/originals/`, logged prompts in `E/prompts/`, references in `E/refs/`, narrative 1920 × 1080 PNGs in `E/frames/<key>/first.png` and `last.png`, and clean unlettered closing plates in `E/refs/plates/<finale>/first.png` and `last.png`. Preserve the original when conforming to the episode size.

### Image jobs

Use `preprocess.py image-job` to assemble the references and prompt for every hosted `image_gen`, Qwen or manual generation job. The same reference and batch checks apply to each route.

```text
python <K>/scripts/preprocess.py image-job <episode> --kind sheet --character <cid> [--char-state <state>] [--include-scenic-light] [--target <rel_path>] --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind scene-master --shot <master_or_prop_sheet_key> [--target <rel_path>] --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind pilot --shot <sample_key> --side first --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind frame --shot <key> --side <first|last> [--prev <prev_key/side>] --prompt-file <p.txt>
```

`image-job` only prepares the generation job — it does not render an image. It prints JSON with `status: "ready"`, `prompt`, the ordered `refs` paths, `refs_sha256`, `target`, and `prompt_file` / `job_file`. Send `prompt` and the `refs` images in the exact listed order to the chosen image engine, save the untouched engine output in `E/originals/`, and save the conformed 1920 × 1080 opaque 8-bit RGB PNG at `target`.

- **Closing-card plate routing:** For a closing shot (the final shot in either edit list, or one declaring `background_plates`), `image-job --kind frame` automatically sets `target` to `refs/plates/<finale>/<side>.png`, not `frames/<finale>/`. Its `--side last` job requires `refs/plates/<finale>/first.png` to exist first. `compose-finale` then composites the lettering into `frames/<finale>/{first,last}.png` and refuses identical source and target paths.
- **Additional flags:** `--prompt "<text>"` is an inline alternative to `--prompt-file`; `--prev <shot_key>/<first|last>` attaches a preceding approved frame to carry pose and screen direction; `--extra-ref <path>` (repeatable) appends supplementary approved references; `--name <id>` sets the prompt log filename; `--target <rel_path>` overrides the output path; `--include-scenic-light` appends `style_anchor` on sheet jobs as a secondary ambient reference. Do not pass `--no-auto-prefix` on standard character jobs (it disables automatic `CHAR_STYLE_PREFIX` injection).
- **Reference checks.** The command rejects the retired 472 × 265 EP05 semi-realistic thumbnail, the EP05 1080p CG turnaround, the photorealistic rain-on-bamboo image, the review-only rejection board and character style references under 1024 px wide.
- **Reference order (automated).** A new person's sheet starts with `char_style_anchor` for rendering craft. A [creator-specified returning person's](../../shared/references/continuity-bible.md#returning-characters) sheet starts with the named earlier face, then the channel shader reference. Earlier identity images stay out of automatic pilot and endpoint reference assembly. A character with `"gender": "female"` in `continuity_bible.json` uses `char_style_anchor_female`. `--kind scene-master` also supports unoccupied recurring prop sheets (`continuity: false`, passing `--target` if saving outside `refs/<key>.png`). On every occupied `--kind pilot` or `--kind frame` job, `image-job` automatically places the depicted cast sheet(s) first (primary facial identity) and attaches `char_style_anchor` after them strictly as a secondary 3D shader safeguard (`DO NOT COPY FACE`), including ending frames. Above `--max-refs` (default 4), it tiles them into labeled boards in `refs/_cast_boards/` with cast sheets on the left and the shader-only benchmark on the right.
- **Prompts, wardrobe, expressive acting and endpoint progression.** Character jobs automatically inject each depicted character's selected `char_state` wardrobe text from `continuity_bible.json` (plus `role`, facial `lock`, and any requested identity continuity on sheet jobs), reinforce theatrical layered costume richness for non-labor roles, prepend `CHAR_STYLE_PREFIX` (locking large open clearly rounded animated eye anatomy while permitting natural gaze shifts and emotional brow/eyelid acting on narrative frames; neutral centered gaze applies to cast sheets), and run `style-prompt --character` (including eerie/horror, shifty-eye, and blank-paper checks) and `footwear`; unoccupied jobs also run `style-prompt` and `footwear`. On occupied `--kind pilot` and `--kind frame` jobs, `image-job` explicitly instructs the engine to match ONLY facial identity/costume from the cast sheet and **never copy its neutral standing turnaround pose** (injecting `storyboard.blocking` and the requested endpoint when supplied; the full `acting_arc` travels in the local job JSON, not as poses to draw simultaneously). Both `image-job` and direct Qwen use span-specific pose cues on acting shots. Author `--prompt` for that endpoint only and Qwen’s `shot.prompt` for the opening instant. Check the assembled prompt: custom prose is not filtered for other poses. On `--side last`, `image-job` uses the approved opening to lock the world for `wide_pose`, preserve a held pose even on a camera move, or advance the planned action and framing together. Whenever a job or its attached items depict physical letters, paper sheets, scrolls or open book pages, `image-job` automatically reinforces warm handmade Xuan paper with vertical columns of refined dark-ink Chinese brush handwriting so paper never renders blank white. Keep eerie/horror, blank-paper, and narrow/sly/shifty-eye vocabulary (even negated) out of positive prompts and write clear, luminous poetic lighting instead. The final prompt and reference hashes are saved in `E/prompts/<name>.txt` and `.json`. `character-style --confirm-pilot` unlocks subsequent batch character frames.

- **Scene geography, `derive`, `ref_shots` and hydrology injection.** For every `--kind scene-master`, `--kind pilot` and non-finale `--kind frame` job whose shot belongs to a declared scene, `image-job` automatically injects the scene's `lock`, optional `spatial_map`, `screen_direction`, active `scene_state` lighting/palette (`time_of_day`, `weather`, `light`, `palette`), and (whenever a waterway or bridge appears) a positive physical-hydrology cue locking unbroken edge-to-edge water flow and grounded bank-to-bank bridge piers. Closing-card plates receive only the active `scene_state` atmosphere/lighting so busy foreground landmarks do not crowd full-poem typography. When `derive: true` on `--side first`, the approved scene master is labeled as `PRIMARY LAYOUT CANVAS`; declared `ref_shots` (`"<shot_key>"` or `"<shot_key>/<first|last>"`) whose PNGs already exist are attached automatically as sibling-angle anchors. For new episodes follow the [scene-master gate](#scene-masters) before deriving images.

### Scene masters

Split distinct physical zones or drastically different altitudes (e.g., bridge/village fork vs open post road vs distant mountain pass, or eye-level fork vs high aerial vista) into separate `scenes` in `continuity_bible.json`, each with its own `master_image` and explicit `spatial_map` (fixed landmark counts, left/center/right and near/far placement, and continuous entry-to-exit waterway flow). By default each secondary zone compares to the first active master in shot-spec order. Only for another arrangement, set `scenes.<id>.compare_to` to the ordered IDs of its source zones, or `[]` for an independent primary. Keep these relationships acyclic. With `scene_continuity_required`, `image-job` attaches the reviewed source masters automatically. Explicit `--extra-ref` on a master must match those files in order. Check recorded inputs against the actual artwork: a prepared job does not prove which image was generated. Reconcile conflicting old jobs or move superseded attempts out of `prompts/` for safekeeping.

```text
python <K>/scripts/preprocess.py scene-masters <episode>
python <K>/scripts/preprocess.py scene-masters <episode> --check
```

Run bare `scene-masters` as soon as a primary exists. It prepares available rows in `qa/preprocess/scene_masters.json` and lists any missing zones. Do the [unlabeled setting check](../../shared/references/scene-context.md#can-the-place-be-read) first. Then open the full-size masters and the listed `scene-masters-*.jpg` boards (style, master and each direct comparison). Record distinct observations:

- `landmark_topology`: exact left/center/right and near/far positions and counts of fixed landmarks (trees, bridges, buildings, walls, bluffs, mountain ridges).
- `waterway_continuity`: verify every visible river/creek flows unbroken from its upstream entry edge through the scene and exits off-frame (reject dead-ending streams under trees or streams vanishing mid-field) and every bridge spans bank-to-bank over water on grounded piers (or state explicitly when a dry zone has no water).
- `cross_zone_harmony`: verify unified light direction, terrain material, vegetation and mountain skyline against `style_anchor` and sibling zone masters.

Set `result: "pass"` only after inspecting the image. The next dependent master needs its upstream reviews, not yet-undrawn siblings. Repeat for remaining zones. Run `scene-masters --check` for the complete set before the pilot and body frames. If a played opening frame or pilot is itself a master, draw that first frame using checked upstream sources, then inspect it before reuse. Use a separate unoccupied `master_image` when the establishing shot would otherwise need an unconfirmed cast.

After a change, rerun `scene-masters` and `review`. A local setting edit reopens its master, shots and adjoining cuts in both edits. A changed source image also reopens rows compared against it. A changed channel anchor, shared research, mixed-use asset or unreadable usage log can require wider review. Recheck any manual references not recorded in the jobs. A scoped review never replaces final preview confirmation.

### Character pilot

`init` copies the approved references from `_channel_anchors/` to `refs/style_anchor.jpg`, `refs/char_style_anchor.jpg` (Xin Qiji) and `refs/char_style_anchor_female.jpg` (EP04 female reference). In `keyframes_spec.json`, set `char_style_anchor` and `char_style_source` (identify the actual work, shot or approved sheet; placeholders such as `待定`, `待补`, `已认可`, `已批准` are rejected). For a female character, also set `char_style_anchor_female` and mark her `"gender": "female"` in `continuity_bible.json`. Use the unoccupied landscape for setting only. Exclude newly generated episode characters, rejected previews and retired references from the benchmarks.

Select a shot in `character_style_sample`. Use `image-job --kind pilot` to generate `frames/<key>/first.png` in the episode’s lighting, in close-up or medium close-up. Show the eye sockets, nose, cheeks and hairline in front or three-quarter view. If the finished film shows only backs or hands, add a `reference_only: true` pilot under the same lighting. Set `character_style_face_box` to `[left, top, right, bottom]` in pixels on that PNG, enclosing the face and hairline.

```text
python <K>/scripts/preprocess.py character-style <episode>
python <K>/scripts/preprocess.py character-style <episode> --check
# After showing the comparison board and native-resolution face crop and receiving explicit approval
python <K>/scripts/preprocess.py character-style <episode> --confirm-pilot --note "Creator approved the 3D animated character style in the pilot"
```

An all-scenery episode returns `status: "not_required"`. Otherwise, bare `character-style` returns `status: "awaiting_visual_review"`, writes `qa/preprocess/character_style.json`, saves the native-resolution face crop (`character-style-face.png`), and builds a comparison board placing the channel's animation reference beside the generated image or face crop (plus the rejected realistic CG panel when configured, and credited earlier views for returning characters). Open the originals for every `sheet/<character>/<state>` and `sample/<shot>`.

- **Non-placeholder, distinct observations:** `shape`, `surface`, `face_distinctiveness` and `wardrobe_fit` reject rubber-stamp values (`ok`, `pass`, `同上`, `通过`, `符合`, `国风动画`, `符合要求`, `一致`, `不撞脸`, `无撞脸`, `不同`) and must contain distinct text from each other.
- In `shape`, describe the brows and eyes — confirming large, open, clearly rounded animated eyes with centered irises, relaxed brows and a frank gaze (reject and redraw any narrow, squinting, slanted or shifty look; see [art-bible.md](../../shared/references/art-bible.md#core-visual-signature)) — along with eyelid volume, nose and cheek planes, and head/body silhouette. In `surface`, record how light falls on the matte cheek and how the hair and beard are grouped.
- Set `closer_to` to `"channel_animation_anchor"` only when the result is visibly closer to the approved animation reference on the left. Rework a result that resembles the CG example.
- On each `sheet/<character>/<state>` row (not on the pilot), measure the standing figure and enter positive integers for `head_height_px` (chin to crown, excluding tall headwear or a topknot) and `body_height_px` (crown to soles). The accepted height ratio (`body_height_px ÷ head_height_px`) is **4.8–6.6 heads tall**, with a target of **5.5–6.4** (values below `4.8` fail as chibi; values above `6.6` fail as realistic CG).
- In `face_distinctiveness` (on each `sheet/*`), record concrete differences from the benchmark and other cast or, for a named returning person, features shared with the earlier film and any age or performance change.
- In `wardrobe_fit` (on each `sheet/*` and the `sample/*` pilot), record the visible layered tailoring, textile sheen/weave, embroidered or brocade borders, waist hardware/pendants, headwear/ornaments and ground contact — rejecting any non-labor outfit that reads overly plain, flat monochrome, or bare-collared per [Dress for the passage](../../shared/references/continuity-bible.md#dress-for-the-passage). When `wardrobe_from_verse` is true, also fill `wardrobe_observations` keyed by each quoted verse cue.
- After visual and proportion checks pass, `character-style --check` returns `status: "awaiting_creator_confirmation"` (exit 1). Show the creator the comparison board and native face crop. Once they explicitly approve, `--confirm-pilot` records a receipt bound to the current sheet and pilot hashes, and `--check` returns `status: "passed"` (exit 0), unlocking batch `--kind frame` jobs. Changes to the current sheet, pilot, or credited identity evidence invalidate the confirmation.

### Closing card

For a closing shot, keep its unlettered, delivery-size opening and closing plates in `refs/plates/<key>/first.png` and `last.png` (generated via `image-job --kind frame`). Existing episodes can point the shot's `background_plates.first` and `.last` at their clean sources. Then run:

```text
python <K>/scripts/preprocess.py compose-finale <episode>
```

The still compositor and production master use the same HTML, CSS and bundled fonts. For a new card `compose-finale` finds a local Chrome, Edge or Chromium. If the executable is in a nonstandard location, set `POETRY_VIDEO_CHROMIUM` to its path. It renders the fully visible lettering once and saves the transparent layer and template fingerprint under `refs/lettering/<key>/`. A matching cached layer can be reused and verified offline with Pillow.

Set `full_poem_finale` in both manifests to the same title, dynasty and author, seal text, verse columns, stanza breaks and theme. Use the documented author name when no separate seal inscription is supplied. The template adjusts spacing for the number of columns and fits longer titles and poems. Both final PNGs (`frames/<finale>/first.png` and `last.png`) are the matching clean plate plus the same layer. Read each actual PNG against the `finale_card` in its review context at full and reduced size, then record `"full_text_readable": {"first":"pass","last":"pass"}`. A substituted layout, a shifted text layer or an unlettered plate fails `verify`. After a template, text or font change, rerun `compose-finale` and review the new frames.

## Publishing covers

Save the [cover template](../assets/publish-covers-template.json) as `E/publish_covers.json` and run `python <K>/scripts/preprocess.py covers <episode>`. The command reports `status: "composed"` and the four JPEG paths under `E/covers/`. The [publish kit guide](../../shared/references/publish-kit.md) defines the channel fonts, text fields, output dimensions and platform slots.

- **Validator guards:** `covers` rejects non-Hanzi characters (spaces, middots, digits, Latin letters) in `verse_col_*`, `hook_line_*` and `bottom_line_*` (to prevent `□` tofu glyphs in `SourceHanSerifSC-Heavy.ttf`), bans third-party studio or benchmark names in all public cover text, and refuses to rename a variant if its older exported JPEG was edited locally (move the old file aside first).
- In each layout, select `keyframe` and name the depicted person in `character`. For a storyboard endpoint use a cast ID from that shot, for example `"keyframe": "frames/visitor_at_gate/first.png", "character": "visitor"`. For separate approved artwork use its local path and the person's name or role. When a scenic edit needs new cover art, add an occupied `reference_only` shot to the keyframe spec and use it as the `character_style_sample` if there is no occupied playable shot. Use the existing sheet, pilot and image-job workflow. A cover source adds no shot to either edit order.
- Inspect both 16:9 covers at feed size, then the actual 4:3 and 3:4 JPEGs. Check that the person's pose or silhouette survives each crop, that lettering leaves the person clear, that the face and clothes match the chosen character reference, and that the lighting and atmosphere stay clear, humane and free of eerie or horror tones. In each `cover/<variant>` row of `review.json`, set `result: "pass"` and `person_visible: true` only after seeing the person, and describe their position in `observation`. For a failed crop or eerie tone, adjust the crop centre, move the lettering or replace the source, then rerun `covers` and `review`. Each decision is bound to its source, layout and JPEG bytes.
- **Standalone cover-only revision:** After `dedup --revise-covers` (`status: "cover_revision"`) and `init`, `covers` prepares just the four `cover/*` rows in `qa/preprocess/review.json`. Fill them after inspecting the four JPEGs. Run `covers <episode> --check` — it returns `status: "verified_local"` and prints a cover-specific `preview_id` saved in `qa/preprocess/cover_handoff.json` (distinct from a full-episode `handoff.json` `preview_id`). Show all four JPEGs to the creator. After explicit confirmation, run `covers <episode> --approved-preview <cover_preview_id>` → `status: "confirmed"`. Pass `qa/preprocess/cover_handoff.json` to production's `--preprocess-handoff`. Only full episode packages enter the shared preprocessing folder.

## 8–9. Review and local preview

```text
python <K>/scripts/preprocess.py review <episode>
python <K>/scripts/preprocess.py verify <episode> [--match-finale "<reference on-screen title>"]
```

`review` returns `status: "awaiting_visual_review"` and populates `qa/preprocess/review.json`. Open all pages listed in its `boards` section. Inspect both endpoints per shot and every adjacent cut per edition. Each row includes its scene and script context. Record `"pass"` or `"fail"` in `result` and a concrete visual `observation` (for example, “The right knuckles remain on the same door plank after the cut to profile.”). Recheck the last visible character state after a cutaway.

- **Scene consistency boards (`scene-consistency-*.jpg`):** Open every `scene-consistency` page (tiling each shot's own approved `scene_master` in Column 1 directly beside `FIRST` and `LAST` at 640 px width) and check `context.scene_consistency` (`palette_drift_warning`). On every non-finale shot, fill `scene_continuity_observation` with concrete landmark count/topology, unbroken entry-to-exit waterway/bridge grounding, and skyline/lighting alignment against the scene master (required, non-placeholder, and distinct from `observation`/`style_observation` when `scene_continuity_required: true`). On same-scene cut rows (`context.same_scene: true`), confirm landmarks and waterways stay continuous across the cut. Redraw immediately if any stream dead-ends under a tree, a bridge floats in dry grass, buildings/trees multiply or vanish, or terrain mutates inside a scene.
- On each pairs page, the left image is the channel reference, followed by the opening and closing frames. Record an actual material, lighting, depth or sculpting comparison in the pair's `style_observation`, including scenic and finale backgrounds. On each edition's opening shot (`context.is_opening: true`), inspect both endpoints at phone-feed width and record concrete visual evidence in `opening_hook_observation` explaining what actually makes the rendered opening frame stunning or suspenseful (rubber-stamp phrases or verbatim copies of `storyboard.opening_hook` fail `verify`; redraw bland warm-up openers before approving). Also check `context.endpoint_delta` in `review.json` — treat `low_motion_warning` and `camera_only_fake_motion` as inspection cues. Compare the intended gesture against a stable support at phone width. If it disappears, restage that contact or change the framing to make it readable, not to inflate the pixel difference. Mark a style drift, eerie/horror lighting or motif, blank white paper, upside-down-to-reader (`反着对人`) or sideways (`横着`) book/letter text, cross-spine impossible page folding, or garbled close-up pseudo-Hanzi as `"fail"`. A missing `style_observation` blocks `verify`.
- For occupied shots, also open the `character-frames` pages and each original PNG. Fill `character_style.first.<character>` and `character_style.last.<character>` separately with `result`, `shape` and `surface` (same non-placeholder and distinct-field rules as the pilot). For a cropped hand or back, describe the visible shape and shading. If someone is entirely outside the frame at one endpoint, use `result: "out_of_frame"` and describe the entrance or exit in `observation`; the opposite endpoint requires a visual pass. For shots named in `wardrobe_readings`, also fill `wardrobe_observations` per quoted cue. If an undeclared figure appears, correct the cast or remove the stray figure before reviewing.
- For a character-only revision against an approved background plate, run a manual pixel-grid diff against the approved frame (including the feathered edge in the edit mask), require zero changed pixels outside the mask, and record that count in the pair's `observation` (this pixel-diff check is manual, not enforced by the CLI).
- After changing an image, cover or edit order, rerun `review` (matching decisions stay intact; affected rows return to `pending`; rerunning `covers` resets `handoff.json` / `cover_handoff.json` to `status: "requires_verification"`).
- Run `verify` after all rows pass. It writes `qa/preprocess/handoff.json` with `status: "verified_local"`, `preview_id`, `storyboard_complete`, and `missing_storyboard_fields`, and renders `分镜总览.jpg` (both editions in playback order, strictly **at most 2 images per row** — one shot's opening and closing frame side by side per row at reading size, capped safely under JPEG's height limit). **Check that `status` is `"verified_local"` AND `storyboard_complete` is `true` (`missing_storyboard_fields` is empty)** before presenting the preview — `verify` still returns `verified_local` when `待补` placeholders remain, but `deliver` will reject the package and force a fresh confirmation cycle. The overview stays local.

## 10–11. Confirmation and delivery

Open the verified `preview_html` as the creator's entry point. Show all four exported covers, the linked local manuscript and overview, the lettered finale and any revised frames at reading size. For a cover-only revision use the `封面预览.html` returned by `covers --check`. Wait for explicit confirmation of this preview. The operator passes the saved `preview_id` on the creator's behalf after confirmation.

```text
python <K>/scripts/preprocess.py deliver <episode> --approved-preview <confirmed-preview-id> [--replace] [--match-finale "<reference on-screen title>"]
```

Pass the same `--match-finale` value used at `verify` when matching a named finished film. `deliver` records the result in the local `qa/preprocess/delivery.json` and checks the package in this order:

1. Match the confirmed `preview_id` to the `verified_local` receipt. Reverify local sources read-only, recompute the preview hash and check the 1920 × 1080 opaque 8-bit RGB frames and plates.
2. Resolve `<preprocessing folder>/<standard_name>` and refuse when the same poem sits under another folder name. If the destination exists, verify its receipt and file hashes. An invalid destination stops delivery without modifying it; report it to the creator.
3. Return `already_delivered` (exit 0) for the exact preview already present, including a previously approved package that predates the opening-action check.
4. For a new or revised package, require an empty `missing_storyboard_fields` list. Replacing an earlier confirmed preview also requires `--replace` (start from the original local workspace, or run `dedup --revise` in a new one).
5. Assemble the `2N + 2F + 8` files (`N` distinct playable shots, `F` distinct closing shots; typically `2N + 10` when both editions share one closing shot) — including clean closing plates under `refs/plates/<finale>/` and the `poetry-preprocessing/3` receipt (`verified`, `delivered`, `preview_id`, `delivered_at`) — in a `.preprocess-transfer-*` sibling, verify that copy strictly and expose it with one rename. A replaced package is moved into the same temporary folder and removed with it.

Any failure before the rename leaves the preprocessing folder unchanged. If the temporary folder cannot be removed afterwards, `deliver` returns `status: "delivered_cleanup_pending"` (exit 1) with the temp path — delivery succeeded, so remove that sibling once the share releases it. Link the creator to files under the returned `episode_dir`; keep full archives or ZIPs local unless asked.

## Inspect the preprocessing folder

```text
python <K>/scripts/preprocess.py verify --delivered <episode> [--match-finale "<reference on-screen title>"]
python <K>/scripts/preprocess.py audit
```

`verify --delivered` checks the package of that name in the preprocessing folder read-only: folder name, exact inventory, hashes, frame format, edit orders, finale template and `preview_id`. Auto-generated OS or NAS metadata (`Thumbs.db`, `.DS_Store`, `desktop.ini`, `._*`, `@eaDir`, `#recycle`) is ignored for validity and reported under `os_metadata`; any other unexpected file fails. `audit` reads the whole folder and prints `preprocess_dir`, `status` (`"clean"` exit 0 or `"needs_attention"` exit 1), `standard_packages`, `invalid_packages`, `nonstandard_folders` (such as older full workspaces or reservations), `stray_files`, `interrupted_transfers` and `os_metadata`. Neither command writes. Show the creator what `audit` finds; clearing older content is the creator's decision.

To revise an older folder that is not a standard package, copy it to a local workspace, make the changes there, show the preview and deliver after confirmation once the creator has cleared or renamed the old folder.

## Production import

Copy the four confirmed JPEGs from the delivered `covers/` directory into production's `publish_kit/` with their original filenames. Use the [publish kit check](../../shared/references/publish-kit.md#gate--staging) to compare their hashes with the handoff after adding the master-synced copy.

Use the [confirmed narration](../../shared/references/appreciation-script.md#using-a-confirmed-storyboard) in the production voice plan. The delivered appreciation edit list contains the review excerpts, and its companion `分镜说明.md` contains every spoken sentence under its beat.

For animation, the production `gen_ltx2_i2v.py` accepts `--image <package>/frames/<key>/first.png --end-image <package>/frames/<key>/last.png --acting-span auto [--camera-move] --continuity-spec <spec> --shot <key> --preprocess-handoff <package>/qa/preprocess/handoff.json`. Pass `--end-image` on the final (or single) segment so LTX-2.3 reaches the approved ending pose/framing cleanly, and verify with `check_consistency.py motion --end-frame <last.png>`. Engines with two native endpoint inputs (such as Google Flow `omni-1.2`, `<= 10 s`) take both approved images directly (`--initial-frame` + `--end-frame`) with timecoded direction following the [Flow guide](../../poetry-video-production/references/gflow-cli.md).

For the finale, animate the clean unlettered plates delivered inside `<package>/refs/plates/<finale>/{first,last}.png` (passing `--finale-plate` to `gen_ltx2_i2v.py`, or staging byte-identical local copies for Flow) and apply the full-poem typography once in the edit. The text-bearing `frames/<key>/` pair is the readable storyboard reference.
