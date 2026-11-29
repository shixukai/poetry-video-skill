# Continuity Bible — Props, Vehicles, Costume, Sets Across Cuts

Command examples use the repository root as their working directory.

A cut may change the **camera**, never the **world**. If the boat changes shape, the staff jumps hands, the cape disappears, the mountains behind the poet rearrange, or the afternoon turns into dusk between two shots of the same moment, the shot is a reject — same severity as face drift.

## Why things drift (and what fixes each cause)

| Cause | Symptom | Fix in this pipeline |
| --- | --- | --- |
| Each keyframe prompt is written by hand; wording varies ("a boat" / "a wooden skiff") | vehicle/prop changes type, color, size | Items are declared **by id**; the bible's lock text is pasted **byte-identical** into every shot |
| An object is only mentioned in some shots | hat / cape / staff vanishes in the next shot | `persistent` + `owner`: worn and carried items are auto-added whenever the owner is in frame |
| Only the style anchor and character sheet are referenced | the same set is reinvented for every angle | Approved **scene master** attached to every coverage shot; `derive: true` re-frames the master itself |
| Objects have no visual reference at all | prop shape/material drifts even with identical text | One approved **object sheet** (`item_sheet`) attached to every shot that shows a recurring object |
| Object sheet shows an empty boat/carriage and shots never declare occupants | **ghost vehicle** — a boat or carriage glides along with nobody aboard | Declare `"occupants"` (crew/operator + passenger) on `kind: "vehicle"` in `continuity_bible.json` (auto-injected into keyframes & I2V, enforced by `continuity-lint`); reserve empty decks for declared `vehicle_state: "moored_empty"` / `vehicle_scale: "pinpoint"` / `unmanned_allowed: true` |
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
- **No ghost vehicles (`occupants` on `kind: "vehicle"`):** whenever a boat, ferry, carriage, or mount moves in frame (and is closer than an extreme horizon pinpoint), declare an `"occupants"` lock on the vehicle item in `continuity_bible.json` naming the period operator/crew and any visible passenger (e.g., `"a Tang boatman in a weathered bamboo hat and dark-brown hemp tunic working the long wooden stern sculling oar, and the departing scholar in a muted slate-blue Tang robe standing near the bow beneath the woven-bamboo awning"`). `continuity.py` appends `occupants` automatically to keyframes and I2V prompts unless a shot explicitly declares `"vehicle_state": "moored_empty"`, `"vehicle_scale": "pinpoint"`, or `"unmanned_ok": true` (or the vehicle sets `"unmanned_allowed": true` for poems that genuinely call for an empty drifting craft such as *野渡无人舟自横*). Also avoid blanket `"two people, multiple characters"` suppression in `negative_prompt` on populated vehicle shots, and always describe occupants standing/seated **deep inside the deck behind the near gunwale/railing** so the near hull rim cleanly occludes their ankles and lower robe hem (never clipping over or standing outside the hull).

## Matching an action across a cut

Use the shot's `entry_state` and `exit_state` when the audience should see an action carry across a cut. Each is a JSON object. Give each visible fact a stable key and a short English phrase that makes sense in a prompt. For example, two shots of a cup can use the following entries.

| Shot | `entry_state` | `exit_state` |
| --- | --- | --- |
| Medium, hand lifting | `{"cup_pose":"the cup is in the right hand at waist height"}` | `{"cup_pose":"the cup is in the right hand at chest height"}` |
| Profile, continuing the lift | `{"cup_pose":"the cup is in the right hand at chest height"}` | `{"cup_pose":"the cup touches the lower lip"}` |

- Specify the character's anatomical hand. Describe travel or gaze in screen coordinates relative to the established axis. A prop's permanent lock describes its shape and material. Put a deliberate handoff or lift in the shot states.
- Copy the phrase when the fact stays the same. The lint compares authored facts in play order. An omitted fact persists in that scene across an empty insert or an excursion into a separate memory scene. A weather or costume change preserves the last known hand and pose. For an intentional time jump, give its reason in `continuity_break` and name the facts that restart in `reset_facts`, for example `["cup_pose"]`.
- With `entry_state`, the keyframe generator draws the opening pose in the requested framing. Include any essential visible action detail in that pose. I2V receives the opening and ending phrases alongside the motion prompt. A custom keyframe `prompt` should depict that opening instant. Leave unobserved facts out of an insert's prompt.

## Workflow (inside SKILL step 4 → 5)

1. **Breakdown.** From the script and shot list, list every recurring person, costume piece, prop, vehicle, creature, and set. Group shots into scenes (one per physical set + continuous time). Decide legitimate state changes from the poem (rain stops, cape removed, lantern lit) and name them.
2. **Bible.** Fill `continuity_bible.json`; mark worn/carried items `persistent` with an `owner`.
3. **Sheets.** Character sheet as before. Object sheet: a `continuity: false`, `use_char: false` shot conditioned on the style anchor showing every recurring prop/vehicle front and side on a plain plate. Approve both, set `item_sheet`.
4. **Lint.** `python poetry-video-production/scripts/check_consistency.py continuity-lint <keyframes_spec.json> --check-files` → `status: passed`. (The keyframe generator also lints and aborts on issues.)
5. **Masters first.** `python poetry-video-production/scripts/gen_qwen21_keyframes.py ... --spec <spec> --masters-only`. Approve a wide with the set's landmarks and physical light source readable. For recurring landscape inserts, choose an unoccupied wide as the scene's `master` and mark it `use_char: false`. Derive the occupied views with their character sheets. Keep the shared set and direction text about geography, water or wind. Put actor positions and gaze in actor shots. A populated wide can remain a `ref_shots` reference for matching those positions. Landscape inserts should reference views free of figures.
6. **Coverage.** After approving the wides, rerun the generator with `--coverage-only` to use those exact images and sheets. Prefer `derive: true` for another scale on the same set. Use `ref_shots` to match a specific reverse angle or blocking. Preview the planned references with `--coverage-only --dry-run` and repair individual shots with `--coverage-only --only <shot_key>`. Generated prompts are logged to `<keyframes>/keyframe_prompts.json`.
7. **Keyframe gate.** `python poetry-video-production/scripts/check_consistency.py continuity-sheet --spec <spec> --output <qa>/continuity_qa.png` and inspect block by block (scene → object → character): set geography, background landmarks, time/weather/light direction, each object's shape/color/material/hand, every costume piece, screen direction. Regenerate outliers (new seed, `derive: true`, or add `ref_shots`) before any I2V.
8. **I2V.** `gen_ltx2_i2v.py ... --continuity-spec <spec> --shot <key>` appends the shot's locks to the motion prompt (`--print-prompt` to preview). Motion stays inside what the keyframe shows: slow push-in, drift, cloth/water/rain motion. No pans, orbits or reveals onto unseen areas — the model invents a new background there; if the verse needs a reveal, make a new keyframe from the scene master.
9. **Clip gate.** Put `scene` and `keyframe` on every manifest shot, then `python poetry-video-production/scripts/check_consistency.py continuity-clips --manifest <manifest.json> --spec <keyframes_spec.json>` (`--spec` labels cuts into a declared `continuity_break` as `BREAK` instead of flagging them). Inspect `continuity_cuts_qa.png`: each same-scene cut (outgoing last frame | incoming first frame) and each clip's first | last frame. Flagged rows (`!!`, red border) are heuristic leads (palette ΔE, top-third sky/background ΔE, Lab histogram distance); unflagged rows still need a look. Regenerate clips whose objects morph mid-shot; regenerate or re-order shots whose cut jumps.

## Rules of thumb

- **Same moment, same world.** Within one scene and state: identical set, light direction, weather, costume pieces, objects in the same hand/position unless the action moves them.
- **Screen direction.** Establish the axis and landmarks in the wide. Put shared movement such as the river's direction in `screen_direction`. In a scene with empty inserts, describe the scholar's direction of travel or gaze only on the shots where the scholar appears. Keep the anatomical hand identifiable across angle changes.
- **Eyeline & interaction blocking.** Whenever two characters interact in the same frame (waving farewell, toasting, conversing, exchanging an object), explicitly turn both characters' torso, head, gaze, and gesture direction directly along their shared axis (`character A on screen-left turned in three-quarter side/rear profile facing screen-right directly toward character B; character B on screen-right turned facing screen-left directly toward character A`) — never leave a character facing straight at the camera waving or talking into empty air while their counterpart stands to the side.
- **Continuation.** For the same angle, continue from the actual last decoded frame of the approved usable range. The source-pair sheet honors `trim_end`. For a native 30 fps clip, `ffmpeg -i usable.mp4 -vf "select=eq(n\,LAST_INDEX)" -frames:v 1 next_kf.png` extracts the frame at its zero-based index. For a change of angle, derive the new framing from the scene master and match the outgoing pose. For a reveal into new space, approve that view first.
- **Both edits.** Run `continuity-clips --manifest <edition_manifest> --spec <keyframes_spec>` for each different shot order, with separate QA directories. The report checks authored action facts in that order. The final build exports `<master_stem>_cuts.mp4` and `<master_stem>_cuts.json` into the edition's QA directory. Watch the silent reel at 1×. Each excerpt covers one second on either side of the cut or dissolve center, bounded by the master. Check whether a hand restarts its movement, a gaze flips or an object jumps. Use the JSON frame index to open the original cut at full size.
- **Honesty.** Report lint/metric results separately from what was actually inspected by eye.
