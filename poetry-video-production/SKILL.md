---
name: poetry-video-production
description: Plan, produce, review, or maintain 16:9 classical Chinese poetry appreciation videos (古诗词赏析视频) for domestic video platforms (Douyin/Xigua/Toutiao, Bilibili, etc.; YouTube excluded) in the channel's locked Light Chaser 3D Guofeng style. Use for episode planning, recitation and appreciation scripts, face-locked keyframes and I2V clips on Colab, cross-shot continuity of props, vehicles, costumes, sets and backgrounds (continuity bible), dual-register voice synthesis, HyperFrames compositing, commercial-safe covers and multi-platform publishing copy, QA gates, and review/publish delivery.
---

# Classical Chinese Poetry Video Production

Produce serialized 16:9 poetry appreciation episodes (1920×1080, 30 fps master) that look, sound, and read like one channel. Exact numbers live in [brand-tokens.json](../shared/config/brand-tokens.json); this file holds the workflow and the invariants.

## Skill vs. episode boundary

- **In the skill:** rules, scripts, JSON templates, SIL OFL fonts, the two frozen voice anchors, the polyphone glossary, brand tokens.
- **In the channel/episode workspace, never in the skill:** the character-free `style_anchor.jpg`, `char_sheet_<poet>.jpg`, keyframes, clips, scripts, voice plans, manifests, renders, QA sheets, `publish_kit/` covers and publishing copy.
- When an episode teaches something reusable, generalize it before adding it here. Don't add poem-specific text, palettes, or episode IDs.

## Workflow

Each step ends in a gate; don't advance until it passes. The episode input templates are in [shared assets](../shared/assets).

For a stills-only commission, use [poetry-video-preprocessing](../poetry-video-preprocessing/SKILL.md). When taking a verified frame package into production, run its `verify` on the episode, retain both edit orders, and use each approved `frames/<key>/first.png` as the motion input. Compare the actual usable clip ending with its approved `last.png` during step 5.

1. **Plan & Deduplicate (Mandatory first check).** Before selecting or scripting any poem, check `$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md` (and in-flight `待评审` / `待发布` folders) to ensure `(作者 + 诗词题目)` has not already been published or queued:
   `python scripts/deliver_episode.py check-duplicate --author "<作者>" --poem-title "<诗词题目>"` (or `--list` to inspect all published and queued poems).
   Then pick a mood from `mood_palette_presets` in brand tokens. Size the shot list from poem length and appreciation depth; there is no fixed shot count.
2. **Script.** Recite the whole poem first, then bridge directly into WHO/WHEN/WHY (no cheap presenter transitions like `刚刚这首 / 下面我们`), then warm storytelling appreciation ([script-and-voice.md](references/script-and-voice.md)).
   Gate: `python scripts/check_consistency.py script <script.txt>` passes; `python scripts/check_consistency.py polyphone <script.txt> --output <annotated.txt>` reviewed (annotated text is only for IndexTTS patches).
3. **Voice (Dual Editions — Mandatory).** Synthesize **two separate voice tracks** with `python scripts/synthesize_cctv_dual_register.py --plan <voice_plan.json>` ([voice-plan-template.json](../shared/assets/voice-plan-template.json)) using the latest clause-breathed cadence guard:
   - **Recitation Edition (`朗诵版`):** pure `role: poem` only (no narration), slow ceremonial cadence (`1.45–1.95 chars/s`), generous `1.2–1.9 s` musical breathing gaps between poetic beats.
   - **Appreciation Edition (`赏析版`):** Act I uninterrupted full-poem recitation (`role: poem`, `1.45–1.95 chars/s`) + Act II warm storytelling appreciation (`role: narration`, `2.30–3.15 chars/s`).
   Fix misread polyphones by rendering the sentence with `synthesize_poetry_emo_voice.py` (`"skip_polish": true`) and setting `patch_wav` on that segment so it gets the same DSP.
   Gate: per-segment chars/s inside the token windows for both editions; listening review reported separately from measurements.
4. **Continuity & look lock.** Start Colab (`colab new -s <session> --gpu G4`; weights from `$POETRY_COLAB_MODELS_DIR`). Then, in order ([continuity-bible.md](../shared/references/continuity-bible.md), [art-bible.md](../shared/references/art-bible.md)):
   - Break the shot list into scenes and write `continuity_bible.json` ([continuity-bible-template.json](../shared/assets/continuity-bible-template.json)): one lock per character/costume state, prop, vehicle, and set (time of day, weather, light, screen direction), with named state changes.
   - Use the approved sheet for this poet at the depicted age, or create a matching `char_sheet_<poet>.jpg` from the style anchor. Include a rear full-body view when the shot list relies on backs. Approve the recurring object sheet (`item_sheet`).
   - Write the keyframe spec ([keyframes-spec-template.json](../shared/assets/keyframes-spec-template.json)) in play order. Shots name the scene and items by id. For actions carried across a cut, record `entry_state` and `exit_state` (入镜状态 / 出镜状态). Landscape inserts may leave these empty. Gate: `python scripts/check_consistency.py continuity-lint <spec> --check-files` passes.
   - Generate one wide per scene with `python scripts/gen_qwen21_keyframes.py --profile colab_highspec --url <url> --token <token> --spec <spec.json> --masters-only`. Prefer an unoccupied wide for sets with recurring empty inserts. After approval, run the same command with `--coverage-only` in place of `--masters-only`. For another scale, use `derive: true` and add the character sheet on actor shots. Either phase supports `--dry-run`.
   Gate: build and inspect all three sheets, regenerating any drifted shot:
   `python scripts/check_consistency.py keyframe-sheet --reference <char_sheet> --inputs <character keyframes> --output <qa>/character_face_qa.png`
   `python scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output <qa>/all_keyframes_qa.png`
   `python scripts/check_consistency.py continuity-sheet --spec <spec.json> --output <qa>/continuity_qa.png`
5. **Animate.** Size every clip from the narration first: `python scripts/build_episode_master.py --manifest <manifest.json> --plan-clips` prints each shot's `ltx_length` at 30 fps. Then `python scripts/gen_ltx2_i2v.py --node colab --image <kf.jpg> --prompt "<positive physical motion>" --continuity-spec <spec.json> --shot <key> --length <ltx_length> --output <clip.mp4>` (defaults: 30 fps, 241 f, img_compression 18, 960×544 → 2× on ≥36 GB GPUs; `--continuity-spec` appends the shot's locked set/costume/object text). Motion stays inside what the keyframe shows (no pans or reveals onto unseen set). Clips are generated at the master fps and long enough to play once — never converted or slowed down later. `too_long` beats get camera-scale cuts or last-frame continuation ([motion-and-layout.md](references/motion-and-layout.md)).
   Gate: t0/t1/t2 frames of every clip inspected; `python scripts/check_consistency.py motion <clips_dir>` has no failures (regenerate clips with wobble/shake warnings when they're visible); with `scene` + `keyframe` on every manifest shot, `python scripts/check_consistency.py continuity-clips --manifest <manifest.json> --spec <spec.json>` built and `qa/continuity_cuts_qa.png` inspected (every same-scene cut pair and every clip's first | last frame); then `colab stop -s <session>`.
6. **Build (Dual Editions — Mandatory).** Build **both** 1080p masters via `python scripts/build_episode_master.py --manifest <manifest.json>` ([episode-template.json](../shared/assets/episode-template.json)):
   - **Appreciation Edition (`<slug>_赏析版_master.mp4`):** full episode cut (all zero-loop shots + opening recitation + warm appreciation with pinned verse + closing full-poem card).
   - **Recitation Edition (`<slug>_朗诵版_master.mp4`):** pure poetic film reusing selected iconic zero-loop shots from the same clip pool + dedicated finale shot (blooming vertical calligraphy per poetic beat, zero narration, zero pinned-verse rail, zero extra GPU rendering).
   Each build conforms clips natively at 30 fps (no frame blending, stabilization only where a shot opts in), enforces zero-loop and native fps, runs the per-shot motion gate (`qa/motion_qa.json`), renders HyperFrames, masters loudness, runs font/video checks, and writes `master_qa_grid.png` and `finale_full_poem_card.png`.
   Gate: Watch each edition's `qa/<master_stem>_cuts.mp4` muted at normal speed to check motion at the actual edits. The matching JSON gives frame positions in that master. Complete [quality-and-consistency-gate.md](../shared/references/quality-and-consistency-gate.md) for **both** editions.
7. **Package (Mandatory before review sign-off).** Generate the 4 commercial-safe covers (`16:9` poetic A, `16:9` high-CTR B, `4:3` Xiaohongshu, `3:4` Douyin/mobile vertical) via `python scripts/build_publish_covers.py --spec <publish_covers.json>` ([publish-covers-template.json](../shared/assets/publish-covers-template.json)) and write multi-platform `publish_copy.md` (covering both Appreciation and Recitation editions for Douyin / Xigua / Toutiao and Xiaohongshu + optional Bilibili / WeChat Channels with exact master-synced chapters; YouTube not required) into `<episode_dir>/publish_kit/` ([publish-kit.md](../shared/references/publish-kit.md)). Stage both masters, cut reviews and the publish kit together with `python scripts/deliver_episode.py stage --slug <slug> --master <appreciation_master.mp4> --extra-masters <recitation_master.mp4> --qa-dir <appreciation_qa> --cut-review-dir <recitation_qa> --publish-kit-dir <publish_kit>`.
   Gate: `python scripts/check_consistency.py publish-kit <publish_kit>` passes AND all 4 rendered covers are visually inspected (zero `□` tofu glyphs, zero face/figure overlap, zero third-party studio names); chapter timestamps match the rendered master and dates/age match the narration script.
8. **Deliver.** Only after the user approves: `python scripts/deliver_episode.py approve --slug <slug>` (verifies both editions' hashes and `publish_kit/` before promoting to `$POETRY_VIDEO_PUBLISH_DIR`). Add `--force` only if the user confirms replacing an existing published folder. Post-approval platform submission and `待发布 → 已发布` archival are handled by `poetry-video-publishing`.

## Invariants

- **Footwear.** Every visible character wears period-appropriate footwear, usually flat, soft cloth shoes with a continuous stitched sole. Wooden clogs, geta and raised wooden teeth under a shoe are prohibited on character sheets, references used for people, first/last frames, clips and covers. Preserve the original poem even when it names such footwear. Show the moss, hem or a soft-cloth step. For online image generation, run `python scripts/check_consistency.py footwear <positive-prompt.txt>` before submitting the prompt. Inspect the actual sole wherever feet appear and replace any frame that violates this rule.
- **Look:** Light Chaser theatrical 3D Guofeng (《长安三万里》/《白蛇：浮生》 craft). No live action, 2D linework or parchment washes, teal-orange RPG grading, plastic skin, neon rim light, or AI-baked text.
- **Face lock:** character shots use `image_1 = style_anchor.jpg` (or, for `derive: true` coverage, the approved scene master that was itself generated from it) + `char_sheet_<poet>.jpg`; scenic shots use the anchor (+ continuity references) only. Never text-only character prompts. All QA sheets are inspected before any I2V.
- **Continuity lock:** a cut changes the camera, never the world. Every episode has a `continuity_bible.json`; props, vehicles, costume pieces and sets are declared by id and their lock text is identical in every shot (never re-described per shot); recurring objects are conditioned on an approved object sheet; every multi-shot scene has an approved master that its coverage shots reference (or re-frame with `derive: true`); time of day, weather, light, costume state and screen direction change only at a declared `continuity_break`. `continuity-lint` passes and `continuity_qa.png` + `continuity_cuts_qa.png` are inspected; drifted shots are regenerated, not explained away.
- **Composition:** narrative shots full-bleed 16:9; calligraphy sits on living sky or mist with a soft halo, never an opaque block; the discussed lines stay pinned top-right during appreciation.
- **Zero loop:** each clip plays forward once (no slow-down: stretch 1.0, no reuse, no ping-pong, no freeze > 0.15 s), plus a dedicated finale shot. The build scripts fail on violations.
- **Zero judder:** clips are generated natively at `30 fps` with single-chunk temporal VAE decode (`temporal_size >= length`, eliminating 56-frame seam hitches); no `framerate`/`minterpolate`/`fps=` conversion and no always-on `vidstab` (both measurably add shake). `check_consistency.py motion` fails periodic judder, duplicate frames, local animated-on-twos bursts, and velocity hitch spikes.
- **Dual editions (mandatory):** every episode produces BOTH **赏析版 (`<slug>_赏析版_master.mp4`)** and **朗诵版 (`<slug>_朗诵版_master.mp4`)** — two dedicated voice masters synthesized with the latest `v2.2.1+` clause-breathed engine and two rendered 1080p video masters sharing the episode's zero-loop clip pool.
- **Structure:** Appreciation Edition = 3.5 s breathing lead-in → full poem recited without interruption → warm appreciation → 5.5–7.5 s full-poem closing card; Recitation Edition = 3.5 s breathing lead-in → pure uninterrupted full-poem recitation with generous musical breathing → 5.5–7.5 s full-poem closing card.
- **Voice:** both registers cloned from the frozen anchors with Qwen3-TTS Base. Poem gets hall reverb, narration stays near-dry. No exam-style jargon (the script gate blocks it).
- **Compute:** Colab Pro+ full precision first. Quantized local presets are an offline fallback. Always stop the Colab session after downloading.
- **Fonts:** bundled SIL OFL fonts only; `check_consistency.py fonts <project>` reports no issues.
- **Master:** 1920×1080, 30 fps, h264/yuv420p, 48 kHz stereo, −15.5 ± 1.5 LUFS, ≤ −1.5 dBTP, checked by `check_consistency.py video`.
- **Publish kit:** mandatory 4 SIL OFL covers (`16:9` A/B + `4:3` Xiaohongshu + `3:4` Douyin/mobile vertical, pure Hanzi on `SourceHanSerifSC-Heavy`, zero studio names) + `publish_copy.md` with master-synced chapters, audited by `check_consistency.py publish-kit` and visually inspected before delivery.
- **Published index dedup:** Always check `$POETRY_VIDEO_ARCHIVE_DIR/已发布诗词索引.md` (plus `待评审` / `待发布` folders) via `scripts/deliver_episode.py check-duplicate` before creating a new episode so the same `(作者 + 诗词题目)` is never produced twice.
- **Paths:** never hardcode machine or NAS paths; use the environment variables in [README.md](README.md).
- **Honesty:** report measured metrics separately from what was actually watched or listened to.

## References

Read only what the current step needs:

- [art-bible.md](../shared/references/art-bible.md): keyframes, character sheets, style anchor, mood palettes, image-model parameters.
- [continuity-bible.md](../shared/references/continuity-bible.md): continuity bible, object sheet, scene masters, state changes, I2V camera discipline, keyframe and cut continuity QA.
- [motion-and-layout.md](references/motion-and-layout.md): I2V engines and parameters, clip sizing, zero-loop shot planning, anti-judder rules and opt-in stabilization, prompt discipline, overlays, typography, finale card.
- [script-and-voice.md](references/script-and-voice.md): episode structure, narration craft, voice registers, music and ambience, polyphone patching.
- [publish-kit.md](../shared/references/publish-kit.md): mandatory 16:9 A/B + 3:4 covers, pure-Hanzi/brand-safety rules, multi-platform publishing copy and exact chapter sync.
- [quality-and-consistency-gate.md](../shared/references/quality-and-consistency-gate.md): the full pre-animation, pre-render, cross-episode, publish-kit, and delivery checklist.
