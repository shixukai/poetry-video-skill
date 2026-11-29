# Working files and commands

`K` denotes the preprocessing skill directory, `P` the production skill directory and `E` the resolved episode workspace. Set `POETRY_VIDEO_PREPROCESS_DIR` to the absolute shared materials directory, or set `POETRY_VIDEO_DELIVERY_ROOT` to use its `预处理` folder. Pass an episode name to use `<preprocess_dir>/<episode>/`. Each command reports `episode_dir`. An open Windows app can read the current user's saved settings. An absolute path also opens an existing workspace directly. The CLI locates the sibling production skill, with an optional `--production <P>` override. Use Python 3.10+ and Pillow for review boards.

## Duplicate check

```text
python <K>/scripts/preprocess.py dedup <episode> --author "叶绍翁" --title "游园不值"
```

The production queues use `POETRY_VIDEO_DELIVERY_ROOT` or the individual review, publish and archive environment variables in the [repository guide](../../README.md). The checker reads successful receipts from sibling episode directories. A short-lived file lock serializes simultaneous selections in the same shared workspace. Resuming the same directory excludes its own receipt.

A `duplicate` result identifies the source. For `needs_comparison`, check subtitles, first lines or original texts, then repeat with `--distinction "evidence distinguishing the two poems"`. This option resolves same-tune warnings. An actual duplicate or unavailable source stays visible in the receipt.

## Inputs

After a clear check, create `E/preprocess.json` with the exact author and title checked above and the real documents for both editions.

```json
{
  "author": "叶绍翁",
  "title": "游园不值",
  "size": [1920, 1080],
  "keyframes_spec": "keyframes_spec.json",
  "editions": {
    "recitation": {"manifest": "cuts/recitation.json", "voice_plan": "script/recitation.json"},
    "appreciation": {"manifest": "cuts/appreciation.json", "voice_plan": "script/appreciation.json"}
  }
}
```

- Each text plan uses the [voice-plan format](../../shared/assets/voice-plan-template.json). Read `beat`, `role` and original `text` from `jobs[0].segments[]`. A beat can have several sentences. Audio is optional at this stage. If `voice_plan` is omitted, use `voice_plan_json` from the corresponding edit manifest.
- Edit manifests use the [production shot-list format](../../shared/assets/episode-template.json). A shared opening could be `{"keyframe":"verse_wide","beat":1}`. The appreciation edit might add `{"keyframe":"visitor_waiting","beat":2}` and `{"keyframe":"detail_revealed","beat":2}`. Finish each edition with a dedicated `{"keyframe":"closing","span":"finale"}`. Compare the complete recited text against the original poem and the commentary visuals against the actual explanations.
- Each playable shot in the [keyframe specification](../../shared/assets/keyframes-spec-template.json) has a `key`, `scene` and `action`. Use `entry_state` and `exit_state` for visible action facts. A master used only for reference can set `reference_only: true`; character and object sheets use `continuity: false`. Use `hold_reason` for deliberately identical endpoint pixels.
- Paths in `preprocess.json` are relative to `E`. A manifest's own `voice_plan_json` is relative to that manifest. Character sheets, item sheets and optional `master_image` paths are relative to the continuity bible. A played scene master uses its first frame. A reference-only master defaults to `<out_dir>/<master>.jpg`; set `master_image` for another approved file.
- `plan` checks every scripted beat and every playable shot in the two edit orders. Include transitions and closing cards with their own backgrounds.

```text
python <K>/scripts/preprocess.py plan <episode>
python <P>/scripts/check_consistency.py footwear <positive-visual-prompt.txt>
```

## 分镜说明

`plan` validates the scripts and edit lists, then writes `E/分镜说明.md` before images are generated. It lists the recitation edition and appreciation edition separately in playback order. Shots sharing a beat appear under the same verse or narration. Each shot has its own opening image, action and ending image. On `review` and `verify` the document is rebuilt from the inputs, with links to the available frame PNGs. The CLI and the verified handoff report its path in `storyboard`.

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

Earlier projects can run the same commands. Their existing framing, actions, continuity states and documented transitions populate the storyboard. Missing endpoint descriptions or cut reasons are marked “待补” so the creator can add them before handoff. If the episode already contains a handwritten `分镜说明.md`, the CLI keeps it and reports a separate generated file.

## Images and review

Store original generations in `E/originals/`, references in `E/refs/` and delivery PNGs in `E/frames/<key>/first.png` and `last.png`. Preserve the original when conforming to the episode size. Copy hosted-engine temporary results to the shared episode directory before handoff.

```text
python <K>/scripts/preprocess.py review <episode>
python <K>/scripts/preprocess.py verify <episode>
```

Open all pages listed in the `boards` section of `qa/preprocess/review.json`. Inspect both endpoints per shot and every adjacent cut per edition. Each row includes its scene and script context. Record `pass` or `fail` in `result` and a concrete `observation`, for example “The right knuckles remain on the same door plank after the cut to profile.” Recheck the last visible character state after a cutaway.

After changing an image or edit order, rerun `review`. Matching decisions are retained and affected rows return to `pending`. Run `verify` after all rows pass; the resulting `qa/preprocess/handoff.json` lists edit orders, review counts, dimensions and SHA-256 hashes.

For animation, the production `gen_ltx2_i2v.py` accepts `--image <E>/frames/<key>/first.png --continuity-spec <spec> --shot <key>`. Describe the approved ending state in the motion prompt and compare the last usable decoded frame with `last.png`. Engines with two endpoint inputs can take both approved images directly.
