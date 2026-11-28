# Quality & Cross-Episode Consistency Gate

Before staging or releasing ANY episode, EVERY gate below MUST pass:

1. **Script, Structure & Polyphone Gate:**
   - Verified `3.50 s` breathing curtain-raiser → uninterrupted **Full-Poem Opening Recitation First** → explicit **WHO / WHEN / WHY** bridge into warm storytelling appreciation (zero cheap presenter transitions such as `刚刚这首 / 刚才这首 / 下面我们 / 接下来我们`).
   - `python scripts/check_consistency.py script <script.txt>` returns `status: "passed"` (blocks textbook clichés, cheap presenter transitions, AI clichés, clickbait, AND mechanical exam-style appreciation jargon).
   - `python scripts/check_consistency.py polyphone <script.txt>` executed cleanly against `config/polyphone-glossary.json`; zero `<...|...>` tags remain in display captions or `.srt`.
2. **Cross-Shot Face Lock & Whole-Episode Style Uniformity Gate (BEFORE Video Generation):**
   - Character-free 3D Guofeng `style_anchor.jpg` (`image_1`) and approved 3-view `char_sheet_<poet>.jpg` (`image_2`) locked before batch keyframe generation.
   - Visually inspect BOTH `character_face_qa.png` (side-by-side likeness check of every character keyframe against `char_sheet_<poet>.jpg`) AND `all_keyframes_qa.png` (uniform Light Chaser 3D Guofeng lighting, shader finish, matte cloth, and depth of field across every shot), built with `python scripts/check_consistency.py keyframe-sheet` (`--reference <char_sheet>` for the face sheet).
   - Zero AI-baked text/seals/watermarks, zero 2D linework mixing, zero blank right margin on narrative shots; regenerate ANY outlier before animating.
3. **Living Animation Frame QA, ZERO-LOOP & Anti-Judder Gate:**
   - Visually inspect `t0 / t1 / t2` frames of EVERY `LTX-2.3 22B BF16` / `Wan 2.2 A14B FP16` animated clip before assembly (reject or trim any clip with face morphing, exposure drop, foreground branch occlusion over faces/calligraphy, or edge drift).
   - Every clip was generated at `30 fps` with the `ltx_length` from `build_episode_master.py --plan-clips` and **single-chunk temporal VAE decode (`temporal_size >= length`)** so no 56-frame seam hitches occur; `python scripts/check_consistency.py motion <clips_dir>` reports zero failures (no periodic judder, no duplicate frames, no local animated-on-twos bursts, no velocity hitch spikes). Watch every clip that carries a `global_shake` / `local_wobble` warning and regenerate it (calmer motion or new seed) if the wobble is visible; use `"stabilize": "tripod"` only when it measurably lowers `shake_rms_px`.
   - Confirm strict single-pass forward playback at native speed (`loops=1`, `max_stretch = 1.0`, zero duplicate clip reuse, zero freeze-holds) and a passing per-shot `qa/motion_qa.json` from the build (auto-enforced by `scripts/build_episode_master.py`). Report measured motion metrics separately from what was actually watched.
   - Confirm remote Colab GPU session is stopped (`colab stop -s <session>`) once all clips pass visual QA.
4. **Font & HyperFrames Engineering Gate:**
   - If local GPU inference was used, stop local ComfyUI / free GPU VRAM before launching HyperFrames; ensure local `assets/vendor/gsap.min.js` is bundled.
   - `python scripts/check_consistency.py fonts <project>` returns `status: "passed", issues: []` (100% SIL OFL 1.1 and all local `@font-face` files physically exist).
   - `hyperframes lint <project> --json` returns `errorCount: 0, warningCount: 0`.
5. **Final Encoded Video, Dual-Edition & Full-Poem Finale Gate:**
   - Build and verify **BOTH** mandatory editions: `<slug>_赏析版_master.mp4` (Appreciation Edition) AND `<slug>_朗诵版_master.mp4` (Recitation Edition).
   - `python scripts/check_consistency.py video <final.mp4>` returns `passed` on **both** masters: resolution, fps, codec, pix_fmt, sample rate, channels, integrated loudness, and true peak all match `config/brand-tokens.json` (`1920×1080`, `30/1 fps`, `h264`/`yuv420p`, `48000 Hz` stereo, `-15.5 ± 1.5 LUFS`, `<= -1.5 dBTP`).
   - Visually inspect decoded QA sheets extracted from both final encoded MP4s: `master_qa_grid.png` (every shot midpoint + calligraphy/pinned-verse readability) AND `finale_full_poem_card.png` (complete uncut original poem/ci, right-to-left vertical typography, seal, and legibility).
6. **Cross-Episode Consistency Gate (When Comparing Multiple Episodes):**
   - Generate a multi-episode side-by-side contact sheet (`python scripts/check_consistency.py contact-sheet --inputs <ep_a.mp4> <ep_b.mp4> ... --output series_qa.jpg`) verifying identical Light Chaser 3D Guofeng visual craft, typography, seal style, caption zone, pinned-verse rail, `-15.5 ± 1.5 LUFS` loudness, and locked CCTV-1 voice identity across episodes while honoring each poem's distinct atmospheric palette.
7. **Covers & Multi-Platform Publishing Copy Gate (Mandatory before Review Sign-off & Approval):**
   - Generate all 3 commercial-safe SIL OFL covers into `<episode_dir>/publish_kit/` via `python scripts/build_publish_covers.py --spec <publish_covers.json>`: `cover_16x9_A_*.jpg` (`1920×1080` poetic calligraphy), `cover_16x9_B_*.jpg` (`1920×1080` high-CTR emotional portrait), and `cover_3x4_vertical.jpg` (`1080×1440` mobile/Xiaohongshu/WeChat Channels poster).
   - Write `<episode_dir>/publish_kit/publish_copy.md` covering **抖音 / 西瓜视频 / 今日头条 / 番茄小说** (plus optional Bilibili and Xiaohongshu / WeChat Channels; YouTube is not required) with exact `00:00` master-synced chapters computed from `voice_summary.json` + `voice_offset_s`; verify dates and poet age match the narrated episode script and resolution labels match the rendered master (`1080p`, never false `4K`).
   - `python scripts/check_consistency.py publish-kit <episode_dir>/publish_kit` returns `status: "passed"`.
   - Visually inspect ALL 3 rendered covers: zero `□` subset tofu boxes (strict pure Hanzi on `SourceHanSerifSC-Heavy.ttf`), zero text overlapping the poet's face/headwear/silhouette, and zero third-party animation studio names (`追光`, `Light Chaser`, etc.) on public thumbnails or copy.
8. **Audio Honesty Discipline & Env-Driven Delivery Gate:**
   - Always report instrument-measured metrics (LUFS, true peak, LRA, per-segment chars/sec, polyphone check) distinctly from human listening verification, and invite user ear check on final mixes.
   - Stage passed renders, QA sheets, materials, AND `publish_kit/` together into `$POETRY_VIDEO_REVIEW_DIR/<slug>/` via `scripts/deliver_episode.py stage --publish-kit-dir <publish_kit>`.
   - Only promote to `$POETRY_VIDEO_PUBLISH_DIR/<slug>/` via `scripts/deliver_episode.py approve` after explicit user sign-off. Approval enforces that `publish_kit/` (covers + `publish_copy.md`) is present, verifies file list, sizes, and master sha256 before removing the review copy, and refuses to overwrite an existing publish folder unless `--force` is given with user confirmation.
