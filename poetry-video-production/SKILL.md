---
name: poetry-video-production
description: Produce, review, or maintain the channel's 16:9 classical Chinese poetry videos (赏析版 and 朗诵版 masters) for Douyin/Xigua/Toutiao/Fanqie, Bilibili and Xiaohongshu (WeChat Channels on request; YouTube excluded). Covers confirmed preprocessing import or scratch keyframes, appreciation scripting, dual-register voice, I2V (Colab LTX-2.3 30 fps or Google Flow omni-1.2 24 fps), continuity and motion QA, HyperFrames compositing, publish-kit packaging, staging and approval. Not for storyboards, still endpoints or covers (poetry-video-preprocessing) or platform submission and archiving (poetry-video-publishing).
---

# Classical Chinese Poetry Video Production

Produce serialized `16:9` poetry videos (`1920×1080`, native `30 fps` default for Colab `LTX-2.3` or native `24 fps` when `"fps": 24` is set for Google Flow `omni-1.2` episodes, optionally finished on Colab) that look, sound, and read like one channel. Exact numbers live in [brand-tokens.json](../shared/config/brand-tokens.json); commands below assume this skill directory as CWD (shared references use repo-root paths).

Read the [shared episode standards](../shared/references/episode-standards.md) before importing a storyboard or changing cross-stage deliverables.

## Skill vs. episode boundary

- **In the skill:** rules, scripts, JSON templates, SIL OFL fonts, the two frozen voice anchors, the polyphone glossary, brand tokens.
- **In the channel/episode workspace, never in the skill:** `_channel_anchors/` (`POETRY_VIDEO_ANCHOR_DIR`), `char_sheet_<poet>.jpg`, keyframes, clips, scripts, voice plans, manifests, renders, QA sheets, `publish_kit/` covers and publishing copy.
- Generalize reusable lessons before adding them here; never commit poem-specific palettes, text, or episode IDs.

## Workflow

Each step ends in a gate; do not advance until it passes. Templates live in [shared assets](../shared/assets).

### 1. Deduplicate & choose route
- **Duplicate check (first check):** Run `python scripts/deliver_episode.py check-duplicate --author "<author>" --poem-title "<poem_title>"` (`--list` shows published and queued poems; exits `1` on a duplicate; an episode imported from its own confirmed preprocessing package is the same episode, not a duplicate).
- **Route A — Import a confirmed preprocessing package (preferred):** For stills or any new/revised cover, use [poetry-video-preprocessing](../poetry-video-preprocessing/SKILL.md). Import only from `$POETRY_VIDEO_PREPROCESS_DIR/<author>_<poem_title>/`:
  - Verify first: `python ../poetry-video-preprocessing/scripts/preprocess.py verify --delivered <author>_<poem_title>`. Keep `预处理` read-only throughout Steps 1–7 (archiving happens only in Step 8 after interactive user confirmation). Preserve both edit orders.
  - Use only the native `1920×1080` PNGs allowed by the [zero-thumbnail invariant](#invariants) (`frames/<key>/{first,last}.png` for narrative shots; clean `<package>/refs/plates/<finale>/{first,last}.png` for closing shots — treat lettered `frames/<finale>/` strictly as visual targets).
  - Skip Step 4 keyframe generation for every shot supplied by the package; never regenerate replacement stills in production.
- **Route B — Produce from scratch:** Pick a mood from `mood_palette_presets` in brand tokens, size the shot list from poem length and appreciation depth, and open both editions per the [opening shot standard](../shared/references/art-bible.md#opening-shot) with a readable action or expectation gap in the first `2 s` from frame 0.

### 2. Script
Write and read through the narration per [appreciation-script.md](../shared/references/appreciation-script.md) (for a confirmed storyboard, carry the approved spoken words and beat order verbatim; substantive script edits go back to preprocessing). Use [script-and-voice.md](references/script-and-voice.md) for performance and timing.
- **Gate:**
  - `python scripts/check_consistency.py script <script.txt>` (blocking banned-phrase screen)
  - `python scripts/check_consistency.py appreciation <appreciation-voice-plan.json> --manifest <appreciation-edit.json>`
  - `python scripts/check_consistency.py polyphone <script.txt> --output <annotated.txt>` (audit; exits `0`; `<字|PINYIN>` tags are for IndexTTS patches only)

### 3. Voice (both editions)
Synthesize two separate voice tracks via `python scripts/synthesize_cctv_dual_register.py --plan <voice_plan.json>` ([voice-plan-template.json](../shared/assets/voice-plan-template.json)):
- **Recitation (`朗诵版`):** `role: poem` only, ceremonial cadence with clause pauses (`0.52–0.75 s`) and inter-beat gaps (`1.2–1.9 s`).
- **Appreciation (`赏析版`):** Act I uninterrupted full-poem recitation (`role: poem`) → `1.3–1.6 s` Guqin breath → Act II storytelling narration (`role: narration`).
- Cadence windows come from `brand-tokens.json → audio_cctv1_locked` (poem `1.45–1.95 Hanzi/s`; narration auto-selects by Hanzi count up to ceiling `<= 4.00`); see [script-and-voice.md](references/script-and-voice.md). Patch misread polyphones via `synthesize_poetry_emo_voice.py` (`"skip_polish": true`) and set `patch_wav` on that segment so it receives identical role DSP. Time captions and shots from the rendered voice track.
- **Gate:** The synthesizer hard-fails `role: narration` segments outside their cadence window, but does **not** hard-fail `role: poem` speed or `gap_after`. Read every printed `role: poem` `Hanzi/s` and re-render any line outside `1.45–1.95`; confirm recitation `gap_after` values sit in `1.2–1.9 s` (Act I→II breath `1.3–1.6 s`). Report ear-check separately from measurements.

### 4. Continuity & look lock (scratch or creator-approved extra shots only)
Skip for shots already supplied by a confirmed preprocessing package. Provision Colab per [colab-cli.md](references/colab-cli.md#keyframe-compute-profiles) (or use `gflow image` per [gflow-cli.md](references/gflow-cli.md) when Google Flow is explicitly chosen), then follow [continuity-bible.md](../shared/references/continuity-bible.md) and [art-bible.md](../shared/references/art-bible.md):
- Write `continuity_bible.json` and `keyframes_spec.json` in play order (`entry_state`/`exit_state`, period attire per [Dress for the passage](../shared/references/continuity-bible.md#dress-for-the-passage), vehicles with `occupants`), lock cast sheets to `_channel_anchors/`, approve one scene-lit pilot and `item_sheet`, and pass `python scripts/check_consistency.py continuity-lint <spec> --check-files`.
- Generate scene masters first: `python scripts/gen_qwen21_keyframes.py --profile colab_highspec --url <url> --token <token> --spec <spec.json> --masters-only` (always pass `--url`/`--token` explicitly on Colab — `--url` defaults to the local worker; never pass `--skip-lint`). Verify `screen_direction` matches the master's actual geography, then run `--coverage-only` (`derive: true` only when keeping the master's framing; `derive: false` for new angles/scales; keep movable props/sun discs out of `scene.lock`/`screen_direction`; omit exterior vehicles on interior close-ups/distant silhouettes). Local 16 GB fallback: `--profile local_16gb --url http://127.0.0.1:8190 --max-refs 4` ([colab-cli.md](references/colab-cli.md#keyframe-compute-profiles)).
- **Gate:** Inspect all three QA sheets and regenerate outliers before animating:
  - `python scripts/check_consistency.py keyframe-sheet --reference <char_sheet> --inputs <character keyframes> --output <qa>/character_face_qa.png`
  - `python scripts/check_consistency.py keyframe-sheet --inputs <keyframes_dir> --output <qa>/all_keyframes_qa.png`
  - `python scripts/check_consistency.py continuity-sheet --spec <spec.json> --output <qa>/continuity_qa.png`

### 5. Animate
Size every clip from the finished `voice_summary.json` first: `python scripts/build_episode_master.py --manifest <manifest.json> --plan-clips` prints per-shot `ltx_length` (`30 fps`) or `gflow_duration_s` (`"fps": 24`) plus verified `1920×1080` `preprocess_sources`. For shots shared across editions, take `max(recitation, appreciation)` duration so one clip pool covers both with zero stretch.

For preprocessing imports, stage byte-identical `1:1` local `1920×1080` PNG copies, set `preprocess_handoff` and `preprocess_frames_dir` in both manifests so the build repeats the frame gate, and run before every upload:
`python scripts/check_consistency.py preprocess-frames <staged_dir> --preprocess-handoff <package>/qa/preprocess/handoff.json --manifest <manifest.json>`

- **Primary route — Colab `LTX-2.3 22B BF16` (native `30 fps`):** Do not substitute local LTX-2 19B on `> 5 s` shots. Always pass `--model ltx2.3` (default `--model auto` can fall back to LTX-2 19B) and `--finale-plate` (with `--side`) for closing-card shots:
  `python scripts/gen_ltx2_i2v.py --node colab --model ltx2.3 --image <kf.png> --prompt "<positive physical motion>" --continuity-spec <spec.json> --shot <key> [--preprocess-handoff <package>/qa/preprocess/handoff.json] [--finale-plate] --length <ltx_length> --output <clip.mp4>`
  (`--sampler euler`, `960×544 → 2×`, `img_compression=18`, single-chunk temporal VAE decode, built-in prompt lint). Omit front-only facial/belt/clasp tokens on back-view shots. Follow [colab-cli.md](references/colab-cli.md) for `bundle.zip` staging, headless `aria2c`, localhost renders, warm-VM mtime checks and `.dl` atomic downloads.
- **Optional route — Google Flow (`gflow-cli` `omni-1.2`, native `24 fps`):** Set `"fps": 24` in both manifests and follow [gflow-cli.md](references/gflow-cli.md) (`--initial-frame` + `--end-frame` on locked-camera/matched-crop pairs, keeping `gflow_duration_s <= 10` whenever `--end-frame` is passed; `--initial-frame` only on identical-still ambient shots or clean finale plates; wave pacing `<= 3–4` clips; immediate stop on `WafRejectionError`; skip `gflow video upscale`).
- Keep motion inside the framed keyframe using pure-positive wording. Split beats where `--plan-clips` reports `too_long: true` via camera-scale cuts or last-frame continuation ([motion-and-layout.md](references/motion-and-layout.md)).
- **Gate:**
  - Inspect `t0/t1/t2` frames (or full short clips) of every shot, plus a dense `5–6 fps` zoomed frame strip on locomotion, footstep and hand-contact shots ([motion-and-layout.md](references/motion-and-layout.md#prompt-discipline--visual-motion-qa)).
  - `python scripts/check_consistency.py motion <clips_dir> --fps <master_fps>` has zero failures (manifest `"allow_camera_shake": true` maps to `--allow-shake-files` for intentional tracking shots).
  - With `scene` and `keyframe` on every manifest shot, inspect `qa/continuity_cuts_qa.png` from `python scripts/check_consistency.py continuity-clips --manifest <manifest.json> --spec <spec.json>`.
  - **If a gate fails:** re-roll failing clips before teardown (new seed; `--cond-fps 25` for duplicate-frame/judder/twos failures; calmer prompt for shake/boiling).
  - Tear down remote compute (`colab stop -s <session>`) once all clips pass.

### 6. Build (both editions)
Render both `1080p` masters locally via `python scripts/build_episode_master.py --manifest <manifest.json>` ([episode-template.json](../shared/assets/episode-template.json)): `<slug>_赏析版_master.mp4` and `<slug>_朗诵版_master.mp4`.
- Keep `voice_offset_s: 3.50` and `finale_hold_s` within `5.5–7.5` (template `6.80`; builder does not range-check them and sets `finale_start = last speech end + 0.55 s`). The builder hard-fails if `voice_summary.json` differs from the voice plan, ducks each edition's BGM against its own voice waveform, conforms natively at the manifest's `fps`, runs motion/font/caption/HyperFrames/video gates, and writes edition-named `<master_stem>_qa_grid.png`, `_finale_card.png`, `_motion_qa.json` and `_cuts.{mp4,json}` locally (pass `--stage` only for intentional single-edition staging).
- **Named-master typography match:** When the creator names a finished film as the typography reference, carry `finale_reference` from the handoff into both manifests, pass `--match-finale "<reference on-screen title>"` to `build_episode_master.py` and `deliver_episode.py stage`, and cite each encoded master's verified result ([named-master rules](../shared/references/episode-standards.md#matching-a-named-finished-film)).
- **Gate:** Watch each encoded master's first `5 s` muted at phone-feed width and its `qa/<master_stem>_cuts.mp4` muted at `1×` speed. Complete [quality-and-consistency-gate.md](../shared/references/quality-and-consistency-gate.md) for both editions.

### 7. Package & stage for review
Copy the four confirmed JPEGs from `<package>/covers/` into `<episode_dir>/publish_kit/` as exact byte copies (e.g. `Copy-Item`/`shutil.copy2`; route any crop or art change back to [poetry-video-preprocessing](../poetry-video-preprocessing/SKILL.md#publishing-covers)). Write `publish_copy.md` for both editions covering Douyin / Xigua / Toutiao / Fanqie, Bilibili (one block per edition) and Xiaohongshu (WeChat Channels when requested), with master-synced chapters and script-matched dates/ages ([publish-kit.md](../shared/references/publish-kit.md)). For a standalone cover commission on an existing film, copy the four JPEGs from its local preprocessing workspace and pass `qa/preprocess/cover_handoff.json` to `--preprocess-handoff`.
- **Gate & stage both editions together:**
  - `python scripts/check_consistency.py publish-kit <publish_kit> --preprocess-handoff <package>/qa/preprocess/handoff.json` (hard-fails on cover mismatch, missing `00:00`, missing Douyin/Xigua/Toutiao, banned studio names, or false `4K`; warns on missing Bilibili, Xiaohongshu, or `置顶评论` — resolve all warnings before staging).
  - `python scripts/deliver_episode.py stage --slug <slug> --master <appreciation_master.mp4> --extra-masters <recitation_master.mp4> --qa-dir <appreciation_qa> --cut-review-dir <recitation_qa> --publish-kit-dir <publish_kit> --keyframes-dir <staged_frames_dir> --preprocess-handoff <package>/qa/preprocess/handoff.json`
  - Confirm the JSON output prints **`status: "staged"`** (`status: "skipped"` with exit `0` means `POETRY_VIDEO_REVIEW_DIR` / `POETRY_VIDEO_DELIVERY_ROOT` is unset) and confirm `delivery_receipt.json` lists **both** `_赏析版` and `_朗诵版` masters (`stage` only refuses to drop an already-staged sister edition unless `--replace-masters` is passed).

### 8. Review handoff, approval & interactive preprocessing archive
Follow this exact sequence:
1. **Hand off for review and stop:** Give the creator the staged review folder (`$POETRY_VIDEO_REVIEW_DIR/<slug>/`), report instrument metrics separately from watched/listened checks, and wait for explicit sign-off.
2. **Offer preprocessing archival if pending:** Whenever `stage` (or `approve` below) reports `preprocess_archive_hint.preprocess_package_pending: true`, **interactively ask the user** (using the multiple-choice question tool when available, showing exact source `预处理/<slug>/` and target `预处理归档/<slug>/` paths) whether to archive now (Recommended) or keep in `预处理/` for now.
3. **Approve only after explicit sign-off:** Run `python scripts/deliver_episode.py approve --slug <slug>` (checks `publish_kit/`, blocks untracked top-level `.mp4` files, verifies every tracked master's SHA-256 before moving to `$POETRY_VIDEO_PUBLISH_DIR`; pass `--force` or `--allow-no-publish-kit` only on explicit user override). If `preprocess_package_pending` is still true, ask the archive question again.
4. **Archive preprocessing only after a "yes":** Run `python scripts/deliver_episode.py archive-preprocess --slug <slug> --yes` (optional `--dry-run` first; SMB-safe copy + SHA-256 verification into `预处理归档/<slug>/` before removing the `预处理/` copy). **Never** move or delete `预处理/<slug>/` silently (`confirmation_required` with exit `2` in a non-interactive shell means ask the user, not an error; `cancelled` and `already_archived` exit `0`; `--force` and `--allow-unproduced` require explicit user override).

Post-approval platform submission, `待发布 → 已发布` archival, and post-release analytics belong to [poetry-video-publishing](../poetry-video-publishing/SKILL.md) (keep real platform metrics in private project ledgers, never inside skill files).

## Invariants

- **Zero thumbnail inputs (`严禁使用预处理产物的缩略图去生产视频`):** Animate and composite only the byte-identical native `1920×1080` 8-bit RGB PNGs recorded in `qa/preprocess/handoff.json` (`frames/<key>/{first,last}.png` for narrative shots; clean unlettered `refs/plates/<finale>/{first,last}.png` for closing shots). Never feed overview grids (`分镜总览.jpg`), review/QA boards (`qa/preprocess/*.jpg`), OS/NAS sidecars (`@eaDir/.../SYNOPHOTO_THUMB_*.jpg`, `Thumbs.db`, `._*`), publishing covers (`covers/*.jpg`), lettered v3 finale stills, cropped tiles, or resized/re-encoded copies ([full contract](../shared/references/episode-standards.md#standard-storyboard-handoff)). Enforced by `check_consistency.py preprocess-frames`, `gen_ltx2_i2v.py --preprocess-handoff`, `build_episode_master.py` (when `preprocess_frames_dir` or `keyframes_dir` is set), and `deliver_episode.py stage --keyframes-dir`.
- **Shared visual invariants:** Follow the [shared table](../shared/references/episode-standards.md#shared-visual-invariants) (look, diegetic paper & dark-ink brushwork, humane non-eerie atmosphere, character lock & round eyes, theatrical costume richness, footwear, continuity lock, living craft) and the [natural graying standard](../shared/references/art-bible.md#natural-graying). Screen every positive prompt with `style-prompt` and `footwear`, and regenerate drifted or eerie shots rather than explaining them away.
- **Composition:** Narrative shots full-bleed `16:9`; calligraphy sits over living sky/mist with a feathered halo (never an opaque box); long-text recitation (`>= 80` Hanzi or `>= 4` poem beats, `朗诵版` & `赏析版` Act I) pairs optional `translation` beside the original via the `verse_translation` role (`32 px` `LXGWWenKai-Medium` `side_horizontal` default, `28 px` `side_vertical` tight-frame fallback; [motion-and-layout.md](references/motion-and-layout.md#commercial-safe-sil-ofl-typography--safe-zones)); discussed lines stay pinned top-right (`.pinned-verse`, original only) throughout appreciation.
- **Zero loop:** Every clip plays forward once (`max_stretch = 1.0`, no reuse, no ping-pong, no freeze `> 0.15 s`), plus a dedicated finale shot. Build scripts hard-fail on violations.
- **Zero judder & zero shake:** Generate natively at the manifest's `fps` (`30` default for Colab `LTX-2.3` with `--model ltx2.3 --sampler euler` and single-chunk temporal VAE decode; `24` when `"fps": 24` for Flow `omni-1.2` episodes). No `framerate`/`minterpolate`/`fps=` conversion and no always-on `vidstab`. Re-roll pulldown with `--cond-fps 25` (or `24`). `check_consistency.py motion` enforces `brand-tokens.json → video.motion_gate` ([motion-and-layout.md](references/motion-and-layout.md)).
- **Dual editions & structure:** Every episode ships both `<slug>_赏析版_master.mp4` and `<slug>_朗诵版_master.mp4` sharing one zero-loop clip pool. Appreciation = `3.5 s` breathing lead-in → uninterrupted full poem → warm appreciation → `5.5–7.5 s` full-poem closing card; Recitation = `3.5 s` lead-in → pure uninterrupted full poem with generous breathing → `5.5–7.5 s` closing card.
- **Voice:** Both registers cloned from frozen anchors via Qwen3-TTS Base (poem with hall reverb, narration near-dry; no exam jargon or banned clichés).
- **Compute:** Colab Pro+ full precision first; optional `gflow-cli` per [gflow-cli.md](references/gflow-cli.md); local quantized presets are offline fallbacks only.
- **Fonts & unified bottom subtitles:** Bundled SIL OFL fonts only (`check_consistency.py fonts`). Every bottom subtitle cue across both editions uses the single `.cap-cue` role (`check_consistency.py captions`; [motion-and-layout.md](references/motion-and-layout.md#commercial-safe-sil-ofl-typography--safe-zones)).
- **Master spec:** `1920×1080`, native `30 fps` (or `24 fps` when `"fps": 24`), `h264/yuv420p`, `48 kHz` stereo, mastered to `−15.5 LUFS` / `−1.8 dBTP` (gate `−15.5 ± 1.5 LUFS`, `<= −1.5 dBTP`), verified by `check_consistency.py video <master> --fps <manifest fps>`.
- **Publish kit:** Exact four creator-confirmed preprocessing JPEGs + `publish_copy.md` with master-synced chapters, verified against the preprocessing handoff before staging.
- **Paths & channel folder ownership:** Never hardcode machine or NAS paths; see [episode storage](../README.md#episode-storage) and [tool env vars](README.md#environment-variables). Write channel folders only through their [owning commands](../shared/references/episode-standards.md#channel-folder-writes); `预处理` is cleared only via Step 8.
- **Honesty:** Always report measured metrics separately from what was actually watched or listened to.

## References

Read only what the current step needs:

- [art-bible.md](../shared/references/art-bible.md): look, character sheets, channel anchors, opening shots, mood palettes, natural graying, eerie/paper rules.
- [continuity-bible.md](../shared/references/continuity-bible.md): continuity bible, costume in context, footwear, coiffure, object sheets, scene masters, state changes, living craft, cut QA.
- [colab-cli.md](references/colab-cli.md): `google-colab-cli` syntax, GPU/shape rules, `--timeout 0`, `--config` isolation, headless NVMe staging, keyframe compute profiles & port legend, atomic downloads, teardown.
- [gflow-cli.md](references/gflow-cli.md): optional `gflow-cli` setup, `labs.google` proxy routing, desktop login, `16:9` flags, preprocessing import, native `24 fps` builds, WAF wave/credit guards.
- [motion-and-layout.md](references/motion-and-layout.md): I2V engines, clip sizing, zero-loop planning, native-fps conform & motion gate, dense frame-strip QA, prompt discipline, overlays, unified captions, finale card.
- [appreciation-script.md](../shared/references/appreciation-script.md) & [script-and-voice.md](references/script-and-voice.md): shared narration craft and read-through; dual-register voice synthesis, ducked BGM, ambience, polyphone patching.
- [publish-kit.md](../shared/references/publish-kit.md): four approved covers, multi-platform copy (including Bilibili both editions), chapter sync, staging gate.
- [quality-and-consistency-gate.md](../shared/references/quality-and-consistency-gate.md): full pre-animation, pre-render, cross-episode, publish-kit, and delivery checklist.
