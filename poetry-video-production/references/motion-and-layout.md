# Motion, High-Spec I2V, ZERO-LOOP Multi-Shot Coverage & Full-Poem Finale

Exact numeric thresholds live in [`shared/config/brand-tokens.json`](../../shared/config/brand-tokens.json). For Colab provisioning, file transfer and teardown syntax read [colab-cli.md](colab-cli.md); for optional Google Flow (`gflow-cli`) setup, flags and WAF wave pacing read [gflow-cli.md](gflow-cli.md).

## High-Spec Cloud Compute Policy (`colab_highspec_first`)

- **Primary Compute (`G4 96 GB` preferred, fallback `H100 80 GB` / `A100` / `L4`):**
  - Provision via `$POETRY_COLAB_CLI` following [colab-cli.md](colab-cli.md) (headless NVMe weight staging to `/content/models_active`, per-clip `127.0.0.1:8188` renders, warm-VM mtime guard, immediate `.dl` atomic local download, mandatory `colab stop -s <session>` after QA).
  - Never compromise to low-bit local presets on 80–96 GB cloud GPUs.
- **Primary Flagship Video Engine (`LTX-2.3 22B Distilled 1.1 BF16`, native `30 fps` default):**
  - Weights: `checkpoints/ltx-2.3-22b-distilled-1.1.safetensors`, `latent_upscale_models/ltx-2.3-spatial-upscaler-x2-1.1.safetensors`, `text_encoders/gemma_3_12B_it_fp8_scaled.safetensors`.
  - **Locked parameters (`scripts/gen_ltx2_i2v.py --node colab`):**
    - Stage-1 latent `960×544` → Stage-2 `2×` spatial latent upscaler → native `1920×1088` 1080p (`768×448 → 2×` only if forced onto 24 GB `L4` / `A100-40GB`).
    - Length: sized per shot from `build_episode_master.py --manifest <m> --plan-clips` (`8n+1`, e.g. `241 f` = `8.03 s`, `289 f` = `9.63 s`, `313 f` = `10.43 s`). Keep `--fps` equal to the manifest master rate (`30` default; `24` only when hybrid-finishing an `"fps": 24` Flow episode).
    - Conditioning: `strength = 0.95`, `img_compression = 18` (preserves Light Chaser 3D animation textures and facial planes).
  - **Single-chunk temporal VAE decode (anti-seam hitch):**
    - Never leave `VAEDecodeTiled` at `temporal_size = 64, temporal_overlap = 8` — LTX-2.3's causal 3D VAE loses temporal context at every `56`-frame seam (`f57 / f113 / f169`), creating a 2-frame velocity brake and snap-back.
    - Keep spatial tiling (`tile_size = 512, overlap = 64`) with `temporal_size >= clip_frames` (auto-resolved in `gen_ltx2_i2v.py`).
  - **Deterministic sampler & anti-pulldown / anti-twos rules:**
    - Default to deterministic `--sampler euler` (`cfg = 1.0`). Stochastic `euler_ancestral` amplifies handheld micro-shake, drift and background boiling (reserve strictly as an explicit opt-in if `euler` is overly static, and never accept a try that fails `shake_rms_px` or `bg_wobble_rms_px`).
    - When `LTXVConditioning` at `frame_rate = 30.0` triggers learned `25 -> 30` `1-in-6` duplicate-frame pulldown (`10 Hz` / `5 Hz` judder, `dup_frame_ratio > 0.05`), re-roll with `--cond-fps 25` (or `24` for `12 Hz` harmonics) while keeping `--sampler euler`, native target `--fps`, and `-fps_mode passthrough` so unique frames pack `1:1` with zero ffmpeg conversion.
    - On native `24 fps` hybrid shots, conditioning at `24.0` while putting `"animation"` in a side-profile walking prompt can trigger LTX-2.3's cartoon animated-on-twos (`12 fps`) prior (`half_rate_twos`). Omit `"animation"` and `"30fps"` from positive I2V motion prompts (the keyframe already locks the 3D look) and pass `--cond-fps 25` while packing `1:1` at `--fps 24`.
  - **Negative prompt rule:** Never put `"3d cgi"` in the negative prompt when animating Light Chaser 3D Guofeng keyframes. Keep anti-shake, anti-boiling, anti-twos and anti-pulldown terms (`camera shake, handheld shake, camera drift, jitter, wobble, warping background, texture boiling, stop motion, animated on twos, low framerate, choppy, stutter, frame skip, duplicate frames, repeated frame, pulldown, telecine`).
- **Co-Flagship High-Motion Engines (optional custom ComfyUI workflows on Colab):**
  - `Wan 2.2 I2V A14B Full FP16` (`1280×720`, `121 f`, `24–28` un-distilled steps, `cfg = 3.5`, no 4-step LoRA + optional `SeedVR2 7B Full FP16` 1080p) for complex multi-person walking or wind-swept cloth physics.
  - `HunyuanVideo 1.5 720p FP16 I2V + Native 1080p SR Distilled FP16` for long scenic tracking shots.
- **Optional Google Flow Route (`gflow-cli` `omni-1.2`, native `24 fps`):**
  - Follow [gflow-cli.md](gflow-cli.md) strictly (`--aspect 16:9 --model omni-1.2 --resolution 720p --browser-visibility headed --project <id> --max-credits 50 --out-file <clip.mp4> --json`; wave pacing `<= 3–4` clips with `45–60 s` gaps and `10–15 min` breathers; immediate stop on `WafRejectionError`).
  - Set `"fps": 24` in **both** edition manifests and size clips from `gflow_duration_s` printed by `--plan-clips`. Skip `gflow video upscale` (`direct_http` WAF risk); `stabilize_and_conform.py` natively Lanczos-upscales `720p -> 1080p` and strips Flow's ambient audio (`-an`) at native `24 fps` with zero frame-rate conversion.
  - If WAF blocks Flow mid-episode after approved `24 fps` clips exist, finish remaining shots on Colab `LTX-2.3` with `--fps 24 --cond-fps 25 --sampler euler` so the episode stays native `24 fps` end-to-end.
- **Local `LTX-2 19B Distilled FP8` Warning:** Do not substitute local `ltx-2-19b-distilled-fp8` (`:8191`) on long `> 5 s` (`233–313 f`) hero shots — structural coherence breaks past ~5 s. If used on short `<= 121 f` offline tests, use `--cond-fps 25 --fps 30 --sampler euler` (note `--cond-fps 24` triggers a `7.5 Hz` double-step skip on LTX-2 19B).

## IRON LAW — ZERO VIDEO LOOPING

- Every animated clip (native `30 fps` LTX `<= 321 f` / `10.7 s`, or native `24 fps` Flow `<= 10 s` with `--end-frame` / `<= 15 s` without) plays **strictly forward ONCE at native speed** (`max_stretch = 1.0`; at most a `<= 0.10 s` tail clone to absorb rounding, under the `0.15 s` freeze limit).
- **Strictly banned:** forward `xfade` clip loops, reverse/ping-pong loops, duplicate clip reuse in the same episode, and freeze-frame tail holds (`> 0.15 s`). Both `stabilize_and_conform.py` and `build_episode_master.py` hard-fail on violations.
- **Plan shots from the text.** Size shot count and duration from poem length, commentary depth and visible action. When a gesture ends before a long narration beat, watch the time that follows. Keep the pause when the viewer can see what the person is waiting for. If the narration moves to a different detail, follow it with a closer view or a change in framing. When a beat exceeds one forward clip (`> 10.5 s` at 30 fps), split it under the same `"beat": <N>` (optionally with `"weight"`) using a meaningful camera-scale cut or a same-scene continuation from the previous clip's exact last frame.
- **Dedicated finale shot:** Assign a dedicated serene scenic horizon shot (`"span": "finale"`) exclusively for the `5.5–7.5 s` Full-Poem Closing Showcase Card (template default `6.8 s`) so the last narration shot never loops under the closing poem.
- **Dual editions from one clip pool:** Render `<slug>_赏析版_master.mp4` and `<slug>_朗诵版_master.mp4` from the same single-pass clip pool (taking `max(recitation, appreciation)` duration for shared shots). Each edition must independently pass zero-loop and native-fps conform checks.

## Anti-Judder Native-FPS Conform (`scripts/stabilize_and_conform.py`)

- **Why pass-through is enforced:** Blending `24 -> 30 fps` (`framerate` or `minterpolate`) or `setpts` slow-down creates periodic sharp/ghost frame cadence beating at `|30 − 24/stretch|` Hz (`6 Hz` at `1.0×`, `11.5 Hz` at `1.3×`). Always-on `vidstab` tracks rain, cloth and mist as false camera shake and cannot fix non-rigid diffusion wobble.
- **Native rate, native speed:** Generate clips at the manifest's `fps` (`30` default, `24` when `"fps": 24`) and full span length. Conform performs pure pass-through trim, Lanczos `1920×1080` crop, `-an` audio strip and `<= 0.10 s` rounding pad. Mismatched fps or short clips hard-fail with the exact `--length` to regenerate. `allow_fps_conversion: true` exists only to rebuild legacy mismatched-fps episodes and is flagged as judder.
- **Opt-in stabilization:** Default is `"stabilize": "off"`. Use `"tripod"` for locked-off shots with rigid global shake or `"smooth"` (`smoothing`/`zoom`) for a moving camera with tremor. Keep it only when `check_consistency.py motion` confirms `shake_rms_px` dropped without raising `max_hitch_px`. Never use `unsharp` (amplifies texture boiling).
- **Motion gate (`check_consistency.py motion <clips> --fps <master_fps>`):**
  - Hard-fails: wrong fps, active-pixel periodic judder (`judder_prominence > 10.0` & `cadence_amp > 0.15`), duplicate frames (`dup_frame_ratio > 0.05`), local animated-on-twos bursts (`max_twos_run > 5`), velocity hitches (`max_hitch_px > 0.75 px`), severe global shake (`shake_rms_px > 0.60 px`, warn `> 0.35 px`), and scene-wide background boiling (`bg_wobble_rms_px > 1.20 px`, warn `> 0.70 px`; spatial median across 3×3 tiles so foreground acting does not false-fail).
  - Legacy 9-tile `wobble_rms_px > 1.20 px` emits an informational `local_wobble` warning for visual inspection.
  - Intentional dynamic tracking shots may opt in via `"allow_camera_shake": true` on that manifest shot to demote `global_shake` / `background_boiling` to warnings while keeping judder, twos and hitch strict.
  - Run `motion` on raw clips before tearing down Colab — never accept a boiling retry.
- **Reducing wobble at the source:** Describe one slow, small, continuous physical movement per shot (drifting rain, slow push, stirring sleeves); avoid combining fast camera motion + fast character motion + dense rain; never "fix" wobble with temporal blur/`tmix`.
- **Transitions:** Join native-fps shots via `0.60–0.80 s` dissolves (`xfade_d: 0.80`) veiled by subtle HyperFrames mist sweeps.

## Prompt Discipline & Visual Motion QA

- **Pure-positive `CFG = 1.0` discipline:** Enact the spoken verse physically using concise positive phrasing (`Static locked frame: ...`). Never include floating overlay/hardware nouns (`text / calligraphy / title / seal / blank / margin / camera / tripod`) or negated visual/camera nouns (`no mist`, `no smoke`, `no clouds`, `no dust`, `no sun orb`, `zero pan, tilt, or zoom`) — negated nouns still activate drift at `CFG = 1.0`. For physical in-world letters, scrolls, or book pages, preserve warm handmade Xuan paper and visible vertical dark-ink brushwork (never use blanket `"no chinese characters"` / `"no calligraphy"` negatives that erase writing off letters).
- **Continuity & back-view hygiene:** Pass `--continuity-spec <keyframes_spec.json> --shot <key>` to append locked set/costume/object/pose clauses (`--print-prompt` to preview). On strictly back-view shots, omit front-only facial, mustache, belt-buckle or throat-clasp tokens so LTX-2.3 / Gemma-3 does not rotate the character 180° toward camera. Never attach a pier/dock scene lock to an open-river sailing shot. Keep motion inside the framed set; prepare a new keyframe for reveals; see [continuity-bible.md](../../shared/references/continuity-bible.md).
- **Living craft, interaction & directional travel:** Animate subtle human activity aboard moving boats, carriages or mounts (boatman working the sculling oar, scholar steady inside the recessed deck behind the near gunwale), and sustain both characters' mutual facing posture and eyeline on two-character shots. For birds, describe `"gliding smoothly on outstretched wings with slow staggered wingbeats"` rather than rapid synchronized flapping (which can trigger a `~2 Hz` cadence flag).
- **Mandatory motion inspection:** Play back actual MP4s for directional travel (reject backwards-flying birds or sliding hooves) alongside `t0/t1/t2` checks. On every character locomotion, footstep or hand-contact shot (walking, knocking, pouring, bowing, turning), also inspect a **dense `5–6 fps` zoomed frame strip** (`ffmpeg -vf "crop=...,fps=6,tile=..."`) across the full duration to catch sub-second reverse foot slides ("moonwalks") or mid-action gesture glitches missed by 1 fps previews.
- **Banned:** Feeding any preprocessing thumbnail, overview grid (`分镜总览.jpg`), review/QA contact board (`qa/preprocess/*.jpg`), NAS `@eaDir/.../SYNOPHOTO_THUMB_*.jpg`, cover JPEG (`covers/*.jpg`), lettered v3 finale still (`frames/<finale>/*.png`), cropped tile, or downscaled / JPEG-recompressed image into I2V or compositing (`严禁使用预处理产物的缩略图去生产视频` — always pass byte-identical `1920×1080` PNGs verified by `check_consistency.py preprocess-frames` and `--preprocess-handoff`); static Ken-Burns slideshows; 2.5D cutout bouncing; looping/ping-pong/freeze-padding; mixing `24 fps` clips into a `30 fps` master; `framerate`/`minterpolate`/bare `fps=` conversion; `setpts` slow-down; always-on `vidstab`.

## Mandatory Full-Poem Closing Showcase

- Reserve the final **`5.5–7.5 s`** of every episode (default `finale_hold_s: 6.80`, after the last spoken line, over the dedicated tranquil horizon shot + lingering music tail) for the **Full-Poem Showcase Card**:
  - Soft translucent warm-mist veil (`rgba(250, 244, 230, 0.84)` radial vignette for daylight poems, or refined dark-jade veil `dark_theme: true` for nocturnal poems) keeping the living horizon breathing underneath while ensuring sharp legibility for every character.
  - Arrange **100% of the original poem/ci** in classical Right-to-Left vertical columns (`Noto Serif SC`, weight `700`), paired with `Ma Shan Zheng` brush title, Dynasty + Author (`<dynasty>·<author>`), and cinnabar seal (`#9E2A2B`).
  - Stagger columns smoothly right-to-left over `~1.8 s`, hold undisturbed for `>= 4.0 s`, then fade gracefully to deep ink (`#121719`).

## Commercial-Safe SIL OFL Typography & Safe Zones

- **Fonts (`../shared/assets/fonts/`, 100% SIL OFL 1.1):** Follow the [shared screen typography table](../../shared/references/episode-standards.md#typography-in-the-final-storyboard-shot) and `shared/config/brand-tokens.json → screen_typography_1080p`:
  - Brush Title & Seal: `MaShanZheng-Regular.ttf` (fallback `SourceHanSerifSC-Heavy.ttf`).
  - Vertical Poetry Verses: `NotoSerifSC-VF.ttf` (weight `700`; preserve size on keyword highlights).
  - Historical Annotations / Attribution: `LXGWWenKai-Regular.ttf` (`26 px`).
- **Unified Bottom Subtitles (`.cap-cue`):** All bottom subtitles — spoken poem (`role: poem`) AND commentary (`role: narration`), across both editions — MUST use the single `.cap-cue` role from `brand-tokens.json → screen_typography_1080p.caption` (`LXGWWenKai-Medium.ttf` 500, `38 px`, `#F6F1E6`, `letter-spacing: 2.5 px`, `line-height: 1.35`, `bottom: 48 px`, `left/right: 160 px`, `174 px` bottom scrim).
  - **Strictly banned subtitle drift:** No `.cap-verse` style fork; no `「...」`/`『...』` corner quotes around poem cues; uniform stripping of trailing `，。；、——`; single-line cues (`<= 22` target / `<= 32` hard cap). Enforced automatically by `check_consistency.py captions <project>`.
- **Calligraphy Backlit Halo & Dark-Scene Theme:** Daylight vertical ink panels use a feathered warm radial halo (`rgba(252, 246, 230, 0.56) -> transparent`). On nocturnal scenes, set `"dark_theme": true` on that `verse_overlays` entry for ivory calligraphy (`#f4eee1`) with warm-amber accents (`#f2b578`) over a soft dark scrim; never fade a panel in before its first character reveals.
- **Persistent Pinned Verse Anchor:** Appreciation beats (`pin_only: true` in `verse_overlays`) display the active lines in the upper-right `.pinned-verse` rail (`top: 44px; right: 48px`, `27 px Noto Serif SC`, warm-gold keyword accent, dark-ink backdrop + cinnabar right border) continuously until `0.45 s` before the next section or closing card.
