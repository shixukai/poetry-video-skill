# Working files and commands

`K` denotes the preprocessing skill directory, `P` the production skill directory and `E` the local episode workspace. Use Python 3.10+ and Pillow. The CLI locates the sibling production skill, with an optional `--production <P>` override. Each command prints JSON with `episode_dir` and `status`; exit code 0 means the step passed, 1 means a reported finding (for example `duplicate`) and 2 an error.

## Locations

| Setting | Meaning |
| --- | --- |
| `POETRY_VIDEO_ANCHOR_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/_channel_anchors`) | Authoritative channel master anchors (`char_style_anchor.jpg` [EP04 Xin Qiji], `char_style_anchor_female.jpg` [EP04 female elements], `style_anchor.jpg` [character-free Jiangnan mist], review-only `reject_cg_examples.jpg`, and `anchors.json`). Read-only; `init` automatically seeds the 3 master anchors into the local workspace `refs/`. |
| `POETRY_VIDEO_PREPROCESS_WORK_DIR` | Absolute **local** work root. A bare episode name opens `<work root>/<episode>/`. Without it the work root is `./work/poetry-previews/`. It must lie outside the preprocessing folder. |
| `POETRY_VIDEO_PREPROCESS_DIR` (or `<POETRY_VIDEO_DELIVERY_ROOT>/预处理`) | Shared preprocessing folder. Read for duplicate checks, `verify --delivered` and `audit`; written only by a confirmed `deliver`. |

Name the episode `<作者>_<诗题>[_<副题>]`, the `episode_slug` from the [shared standards](../../shared/references/episode-standards.md). `dedup` reports it as `standard_name`; `deliver` always uses it for the destination folder, whatever the local folder is called. An absolute path also opens an existing local workspace directly.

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

- Each text plan uses the [voice-plan format](../../shared/assets/voice-plan-template.json). Read `beat`, `role` and original `text` from `jobs[0].segments[]`. A beat can have several sentences. Audio is optional at this stage. If `voice_plan` is omitted, use `voice_plan_json` from the corresponding edit manifest.
- Edit manifests use the [production shot-list format](../../shared/assets/episode-template.json). A shared opening could be `{"keyframe":"verse_wide","beat":1}`. The appreciation edit might add `{"keyframe":"visitor_waiting","beat":2}` and `{"keyframe":"detail_revealed","beat":2}`. Finish each edition with a dedicated `{"keyframe":"closing","span":"finale"}`. Compare the complete recited text against the original poem and the commentary visuals against the actual explanations.
- Each playable shot in the [keyframe specification](../../shared/assets/keyframes-spec-template.json) has a `key`, `scene` and `action`. Use `entry_state` and `exit_state` for visible action facts. A master used only for reference can set `reference_only: true`; character and object sheets use `continuity: false`. Use `hold_reason` for deliberately identical endpoint pixels.
- Paths in `preprocess.json` are relative to `E`. A manifest's own `voice_plan_json` is relative to that manifest. Character sheets, item sheets and optional `master_image` paths are relative to the continuity bible. A played scene master uses its first frame. A reference-only master defaults to `<out_dir>/<master>.jpg`; set `master_image` for another approved file.
- Write the full narration in the appreciation voice plan, then complete `appreciation_review` in the appreciation edit manifest using the [shared writing and read-through standard](../../shared/references/appreciation-script.md). Run `plan` before drawing. It matches those excerpts to the actual narration and original verse and checks script order, shot coverage, wording, continuity, footwear and visual style.
- Each edition's final storyboard entry prints the title, author and complete on-screen poem from the poem-role segments. This display has no additional voice beat. When the manifest supplies `full_poem_finale.columns`, their characters and order must match those segments. Both editions share the same card specification, including when their closing shots differ.

## 4. 分镜说明

```text
python <K>/scripts/preprocess.py plan <episode>
python <P>/scripts/check_consistency.py footwear <positive-visual-prompt.txt>
python <P>/scripts/check_consistency.py style-prompt <positive-visual-prompt.txt>
```

`plan` validates the scripts and edit lists, then writes `E/分镜说明.md` before images are generated. It lists the recitation edition and appreciation edition separately in playback order. Shots sharing a beat appear under the same verse or narration. Each shot has its own opening image, action and ending image. On `review` and `verify` the document is rebuilt from the inputs, with links to the available frame PNGs. The CLI and the verified receipt report its path in `storyboard`.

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

Earlier projects can run the same commands. Their existing framing, actions, continuity states and documented transitions populate the storyboard. Missing endpoint descriptions or cut reasons are marked “待补” so the creator can add them before confirmation. If the workspace already contains a handwritten `分镜说明.md`, the CLI keeps it and writes `分镜说明_生成版.md`; delivery still exports the generated document under the standard name `分镜说明.md`.

## 5–6. Images and the closing card

For a poem or commentary shot, put an exact phrase from its own voice beat in `storyboard.text_cue`. Use `storyboard.visual_evidence` to describe the visible relationship, gesture, motion, weather, light or scale that conveys it. For instance, a kindly question needs a legible relationship between speaker and listener. Review the actual images independently and record what is visible in the pair's `text_image_observation`.

Store hosted-engine originals in `E/originals/`, logged prompts in `E/prompts/`, references in `E/refs/` and 1920 × 1080 PNGs in `E/frames/<key>/first.png` and `last.png`. Preserve the original when conforming to the episode size.

### 统一出图作业打包（`image-job`）

托管 `image_gen`、Qwen 与手工生图统一通过 `preprocess.py image-job` 准备参考图与提示词，禁止手写一次性脚本跳过参考图装配或批量门禁：

```text
python <K>/scripts/preprocess.py image-job <episode> --kind sheet --character <cid> --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind scene-master --shot <master_key> --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind pilot --shot <sample_key> --side first --prompt-file <p.txt>
python <K>/scripts/preprocess.py image-job <episode> --kind frame --shot <key> --side <first|last> [--prev <prev_key/side>] --prompt-file <p.txt>
```

- **自动母图卫生拦截**：自动拦截已拉黑的旧版 `472×265` EP05 半写实缩略图、EP05 1080p CG 三视图、近似实拍雨竹图、审片专用反例板，以及任何宽度小于 `1024 px` 的低清人物母图。
- **自动参考槽位排序与拼板**：`--kind sheet` 强制把 `char_style_anchor`（若角色在 `continuity_bible.json` 标 `"gender": "female"` 则自动切换 `char_style_anchor_female`）放在第 1 槽位；`--kind pilot` 和 `--kind frame` 的每个有人物镜头（含尾帧）都强制携带人物风格母版与角色设定表，当参考数超过 `--max-refs`（默认 4）时自动拼接带标签的人物风格板 `refs/_cast_boards/`。
- **自动提示词前缀与门禁**：有人物任务默认自动注入 `CHAR_STYLE_PREFIX` 并运行 `style-prompt --character` 与 `footwear` 校验，把最终提示词与参考哈希写入 `E/prompts/<name>.txt` 和 `.json`；**任何非试帧人物镜头在 `character-style --confirm-pilot` 完成前都会被硬拦截。**

### 人物试帧

`init` 会从 `_channel_anchors/` 自动同步权威母图到 `refs/style_anchor.jpg`、`refs/char_style_anchor.jpg`（辛弃疾标准母版）与 `refs/char_style_anchor_female.jpg`（EP04 女性标准母版）。在 `keyframes_spec.json` 填好 `char_style_anchor`、`char_style_source`（有女性角色时一并填 `char_style_anchor_female` 并在 `continuity_bible.json` 为该角色加 `"gender": "female"`）。无人风景只供环境参考。本集刚生成的人物、被退回的预览和被拉黑的旧母图不能充当基准。

用 `character_style_sample` 选定一镜，通过 `image-job --kind pilot` 在 `frames/<该镜>/first.png` 制作本集实际灯光下的近景或中近景。正面或四分之三侧面应能看清眼眶、鼻颊和发际。全片只有背影或手部时，可单列 `reference_only: true` 的人物试镜，沿用正片布光。在 `character_style_face_box` 填写这张 PNG 上的 `[左, 上, 右, 下]` 像素坐标，框住脸与发际。

```text
python <K>/scripts/preprocess.py character-style <episode>
python <K>/scripts/preprocess.py character-style <episode> --check
# 向创作者展示三栏对照页与原像素脸裁切，收到明确画风确认后：
python <K>/scripts/preprocess.py character-style <episode> --confirm-pilot --note "创作者确认人物3D动画画风"
```

第一条命令生成 `qa/preprocess/character_style.json`、**三栏对照页（`频道真动画母图 | 本次生成图/原像素脸裁切 | 禁止的CG写实反例`）** 和原像素脸部裁切。打开原图逐个检查 `sheet/<角色>/<状态>` 和 `sample/<镜头>`：
- 在 `shape` 记下眉眼大小与立体眼睑、鼻颊大面、头身剪影的可见特征，在 `surface` 记下脸颊哑光受光与发须成块分组的实际表现；
- 在 `closer_to` 填写对照判断——只有明确更接近左侧真动画母图才填 `"channel_animation_anchor"`（若接近右侧 CG 反例必须返工）；
- 对每个 `sheet/*` 角色设定页，实测全身站姿的像素高度并填写正整数 `head_height_px`（下巴至头顶，不含高冠发髻）和 `body_height_px`（头顶至鞋底），脚本自动校验头身比须在 **`4.8–6.6` 头身**（目标 `5.5–6.4` 头身；超过 `6.6` 头身视为写实 CG 漂移自动 `fail`）；
- 自审与头身比检查通过后，`character-style --check` 会返回 `awaiting_creator_confirmation` 并暂停批量出图；向创作者展示对照页与原像素脸裁切，获明确确认后运行 `--confirm-pilot`（写入绑定当前设定图与试帧哈希的确认签章），`--check` 返回 `passed` 方可展开其余人物镜头批量生成。任何设定图或试帧改动都会自动令旧确认失效。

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

Inspect both 16:9 covers at feed size, then the actual 4:3 and 3:4 JPEGs. Check the person's pose or silhouette survives each crop, that lettering leaves the person clear and that the face and clothes match the chosen character reference. In each `cover/<variant>` row of `review.json`, set `person_visible` to `true` only after seeing the person and describe their position in `observation`. For a failed crop, adjust the crop centre, move the lettering or select another source, then run `covers` and `review` again. Each decision is bound to its source, layout and JPEG bytes.

## 8–9. Review and local preview

For a standalone cover revision, `covers` prepares just its four rows in `qa/preprocess/review.json`. Fill them after inspecting the JPEGs. Run `covers <episode> --check`, show all four images and, after explicit creator confirmation, run `covers <episode> --approved-preview <preview_id>`. These commands work in the checked local episode workspace without edit lists or film masters. They produce the local `qa/preprocess/cover_handoff.json` for production's `--preprocess-handoff` option. Only full episode packages use the shared preprocessing folder.

```text
python <K>/scripts/preprocess.py review <episode>
python <K>/scripts/preprocess.py verify <episode>
```

Open all pages listed in the `boards` section of `qa/preprocess/review.json`. Inspect both endpoints per shot and every adjacent cut per edition. Each row includes its scene and script context. Record `pass` or `fail` in `result` and a concrete `observation`, for example “The right knuckles remain on the same door plank after the cut to profile.” Recheck the last visible character state after a cutaway.

On each pairs page the left image is the channel reference, followed by the opening and closing frames. Record an actual material, lighting, depth or sculpting comparison in the pair's `style_observation`, including scenic and finale backgrounds. Mark a style drift as `fail`. A missing style observation blocks `verify`.

For occupied shots also open the `character-frames` pages and each original PNG. Fill `character_style.first.<character>` and `character_style.last.<character>` separately with `result`, `shape` and `surface`. For a cropped hand or back, describe the visible shape and shading. If someone is entirely outside the frame at one endpoint, use `result: out_of_frame` and describe the entrance or exit in `observation`. The opposite endpoint requires a visual pass. If an undeclared figure appears, correct the cast or remove the stray figure before reviewing. A failed, missing or stale character reading blocks preview and delivery. The pilot, face crop and review boards stay local.

After changing an image or edit order, rerun `review`. Matching decisions are retained and affected rows return to `pending`. Run `verify` after all rows pass. It writes `qa/preprocess/handoff.json` with `status: verified_local` and renders `分镜总览.jpg`. The `preview_id` binds the frames, storyboard, both edit lists and all four reviewed covers. The overview stays local.

## 10–11. Confirmation and delivery

Show all four exported covers alongside the local `分镜说明.md`, `分镜总览.jpg`, the lettered closing frame and any revised frames. Wait for the creator to confirm that version. The operator supplies the `preview_id` on the creator's behalf after confirmation.

```text
python <K>/scripts/preprocess.py deliver <episode> --approved-preview <confirmed-preview-id> [--replace]
```

`deliver` reads the local workspace without writing to it, except for the final `qa/preprocess/delivery.json` record. In order it:

1. requires a `verified_local` receipt whose `preview_id` equals the confirmed one, re-runs every `verify` check read-only and recomputes the preview hash;
2. requires a complete storyboard (`missing_storyboard_fields` is empty — no `待补` placeholders or missing `recitation_arc`) and 1920 × 1080 opaque 8-bit RGB frames;
3. resolves `<preprocessing folder>/<standard_name>` and refuses when the same poem exists under another folder name;
4. returns `already_delivered` when that folder already holds this preview; refuses to touch a folder that is not a valid standard package; and requires `--replace` to supersede an earlier confirmed version;
5. assembles the 2N + 8 files including the receipt (`verified`, `delivered`, `preview_id`, `delivered_at`) in a `.preprocess-transfer-*` sibling, verifies the staging copy strictly, and exposes it with one rename. A replaced package is moved into the same temporary folder and removed with it.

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

For the finale, animate the clean `background_plates` from the local workspace and apply the full-poem typography once in the edit. The text-bearing `frames/<key>/` pair is the readable storyboard reference.
