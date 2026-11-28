# Continuity Bible — Props, Vehicles, Costume, Sets Across Cuts (`场记连戏锁`)

A cut may change the **camera**, never the **world**. If the boat changes shape, the staff jumps hands, the cape disappears, the mountains behind the poet rearrange, or the afternoon turns into dusk between two shots of the same moment, the shot is a reject — same severity as face drift.

## Why things drift (and what fixes each cause)

| Cause | Symptom | Fix in this pipeline |
| --- | --- | --- |
| Each keyframe prompt is written by hand; wording varies ("a boat" / "a wooden skiff") | vehicle/prop changes type, color, size | Items are declared **by id**; the bible's lock text is pasted **byte-identical** into every shot |
| An object is only mentioned in some shots | hat / cape / staff vanishes in the next shot | `persistent` + `owner`: worn and carried items are auto-added whenever the owner is in frame |
| Only the style anchor and character sheet are referenced | the same set is reinvented for every angle | Approved **scene master** attached to every coverage shot; `derive: true` re-frames the master itself |
| Objects have no visual reference at all | prop shape/material drifts even with identical text | One approved **object sheet** (`item_sheet`) attached to every shot that shows a recurring object |
| States change silently | time of day, weather, costume flip at a cut | Named `states`; any change needs `continuity_break` (lint fails otherwise) |
| I2V invents what the keyframe does not show | background morphs during pans/orbits, objects melt mid-clip | Continuity clause appended to the LTX prompt; motion confined to the framed set; cut-pair QA |
| Negative prompts are used to "forbid" variants | no effect — keyframes and LTX run at CFG 1.0 | `forbid` lists are enforced by the **lint** on shot text, not by negative prompts |

## Files (episode workspace, never the skill)

- `continuity_bible.json` — from [continuity-bible-template.json](../assets/continuity-bible-template.json): `characters` (lock + `states`), `items` (`kind`: prop / vehicle / creature / costume / set_dressing), `item_sheet`, `scenes` (set `lock`, `time_of_day`, `weather`, `light`, `palette`, `screen_direction`, `master`, `allowed_items`, `states`).
- `keyframes_spec.json` — from [keyframes-spec-template.json](../assets/keyframes-spec-template.json), `"continuity_bible": "continuity_bible.json"`, shots in **play order**.
- `continuity/item_sheet.jpg` — approved object turnaround sheet.
- `qa/continuity_qa.png`, `qa/continuity_cuts_qa.png`, `qa/continuity_clips_qa.json` — gate evidence.

## Writing locks

- One lock per thing, written once, in English, as **visible facts**: shape, material, color, size relative to the body, wear marks, how it is held/worn and **which hand / side**, orientation (bow points screen-left).
  - Weak: `a boat`. Strong: `small weathered dark-wood sampan, single curved woven-bamboo canopy at mid-deck, one long oar at the stern, bow pointing screen-left`.
- Set locks describe geography, not mood: foreground / midground / background, landmark silhouettes (twin peaks, a leaning pine, a stone bridge with three arches), ground material, architecture, water direction.
- Locks are reused in LTX prompts: no `text / calligraphy / title / seal / margin / camera / tripod / watermark`, no negations (`no X`, `without X`). The lint rejects them.
- `aliases` = nouns (English and Chinese) that mean the item in shot text; `forbid` = wrong variants the model likes to draw. Shot text that mentions an alias of an undeclared item, or any forbidden variant, fails the lint.
- A shot's `action` says **what happens**, never what things look like. Do not re-describe locked items there.

## Workflow (inside SKILL step 4 → 5)

1. **Breakdown.** From the script and shot list, list every recurring person, costume piece, prop, vehicle, creature, and set. Group shots into scenes (one per physical set + continuous time). Decide legitimate state changes from the poem (rain stops, cape removed, lantern lit) and name them.
2. **Bible.** Fill `continuity_bible.json`; mark worn/carried items `persistent` with an `owner`.
3. **Sheets.** Character sheet as before. Object sheet: a `continuity: false`, `use_char: false` shot conditioned on the style anchor showing every recurring prop/vehicle front and side on a plain plate. Approve both, set `item_sheet`.
4. **Lint.** `python scripts/check_consistency.py continuity-lint <keyframes_spec.json> --check-files` → `status: passed`. (The keyframe generator also lints and aborts on issues.)
5. **Masters first.** `python scripts/gen_qwen21_keyframes.py ... --spec <spec> --masters-only`. Approve one wide establishing master per scene: every set landmark and every object of the scene clearly visible, the scene's light direction readable.
6. **Coverage.** Generate the rest. Same set → prefer `derive: true` (image_1 = approved master, re-framed); use `ref_shots` for reverse angles or matching a specific earlier shot. Use `--dry-run` first to read the composed prompts and reference plan; every final prompt is logged to `<keyframes>/keyframe_prompts.json`.
7. **Keyframe gate.** `python scripts/check_consistency.py continuity-sheet --spec <spec> --output <qa>/continuity_qa.png` and inspect block by block (scene → object → character): set geography, background landmarks, time/weather/light direction, each object's shape/color/material/hand, every costume piece, screen direction. Regenerate outliers (new seed, `derive: true`, or add `ref_shots`) before any I2V.
8. **I2V.** `gen_ltx2_i2v.py ... --continuity-spec <spec> --shot <key>` appends the shot's locks to the motion prompt (`--print-prompt` to preview). Motion stays inside what the keyframe shows: slow push-in, drift, cloth/water/rain motion. No pans, orbits or reveals onto unseen areas — the model invents a new background there; if the verse needs a reveal, make a new keyframe from the scene master.
9. **Clip gate.** Put `scene` and `keyframe` on every manifest shot, then `python scripts/check_consistency.py continuity-clips --manifest <manifest.json> --spec <keyframes_spec.json>` (`--spec` labels cuts into a declared `continuity_break` as `BREAK` instead of flagging them). Inspect `continuity_cuts_qa.png`: each same-scene cut (outgoing last frame | incoming first frame) and each clip's first | last frame. Flagged rows (`!!`, red border) are heuristic leads (palette ΔE, top-third sky/background ΔE, Lab histogram distance); unflagged rows still need a look. Regenerate clips whose objects morph mid-shot; regenerate or re-order shots whose cut jumps.

## Rules of thumb

- **Same moment, same world.** Within one scene and state: identical set, light direction, weather, costume pieces, objects in the same hand/position unless the action moves them.
- **Screen direction.** Keep travel and gaze directions consistent (180° rule); write them in `screen_direction`, and don't mirror keyframes.
- **Continuation over re-generation.** When one beat needs more than one clip of the same action, continue from the last frame of the previous clip (`ffmpeg -sseof -0.1 -i prev.mp4 -frames:v 1 -update 1 next_kf.png`) instead of generating a fresh keyframe.
- **Recitation edition** reuses the same clip pool, so it inherits the same continuity. Re-run `continuity-clips` on its manifest if its shot order differs.
- **Honesty.** Report lint/metric results separately from what was actually inspected by eye.
