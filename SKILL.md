---
name: poetry-video-production
description: Plan, produce, review, and maintain exquisite 16:9 widescreen classical Chinese poetry appreciation videos in a locked Light Chaser Theatrical 3D Guofeng Animation (追光院线级3D新国风动画 · 《长安三万里 / 白蛇：浮生》质感) aesthetic for adult Bilibili/YouTube audiences — powered by Google Flow cloud flagship generation (Nano Banana 2.1 + Veo 3.1 / Omni 1080p), strict cross-shot character-sheet face lock, full-poem opening recitation first, warm storytelling narration, ZERO-LOOP motion, and SIL OFL typographic consistency.
---

# Classical Chinese Poetry Video Production (`v2.0` Golden Master — Light Chaser 3D Guofeng + Google Flow Cloud + Full-Poem-First + Cross-Shot Face Lock + Zero-Loop)

Use this skill to produce serialized `16:9` (`1920×1080`, `24/30 fps`) classical Chinese poetry appreciation videos for adult humanistic audiences on **Bilibili** and **YouTube**, guaranteeing theatrical feature-film consistency across consecutive episodes (e.g., EP01 苏轼《定风波》 → EP02 张继《枫桥夜泊》 → EP03 王维《使至塞上》).

## 10 Non-Negotiable Production Laws (`v2.0` Locked)

1. **Visual Aesthetic (`追光院线级 3D 新国风动画风 · 《长安三万里 / 白蛇：浮生》质感` Locked) + MANDATORY Cross-Shot Face Lock (`人物定妆三视图 · 跨镜面容强制锁死`):**
   - **Locked Theatrical 3D Oriental Aesthetic:** Exquisite luminous 3D Chinese animated feature-film craft (*长安三万里 / 白蛇：浮生*): finely sculpted stylized Oriental character anatomy, natural matte woven Song/Tang hemp & silk cloth texture, soft natural overcast / twilight / golden-hour daylight filtering through translucent foliage, real shallow optical depth of field, wet specular mossy stones and delicate water-droplet refraction, clean refined mineral-jade & ivory color grading.
   - **STRICTLY BANNED:** greasy dark teal-and-orange RPG concept-art filters, neon glowing rim-light, Midjourney shiny plastic skin, live-action photography (`不要实拍`), thick uniform black comic outlines, dated yellowed dry paper washes, or baked-in AI text/watermarks/seals.
   - **MANDATORY CROSS-SHOT FACE LOCK (`人物定妆三视图 · 跨镜面容强制锁死` — NEVER weaken, NEVER text-only character prompts!):**
     1. Before generating ANY episode keyframe, generate and visually approve ONE canonical 3-view **3D Guofeng Master Character Turnaround Sheet** (`char_sheet_<poet>.jpg` — front-3/4 portrait, full-body standing costume/props, and 3/4 profile) inside **Google Flow (`Nano Banana 2.1`)** rendered in the **EXACT same luminous Light Chaser 3D Guofeng shader, soft overcast lighting, and matte fabric finish** as the episode's locked Style Anchor (`assets/style-anchor/kf01_master_anchor.jpg`).
     2. **Every single keyframe showing the poet MUST be conditioned directly on `char_sheet_<poet>.jpg` as an explicit image reference (AND paired with the episode's locked 3D Guofeng Style Anchor)** so **face bone structure, eyes, eyebrows, nose, beard cut, age, headwear, and robe stay 100% identical from Shot 1 to the Finale** — while EVERY shot (character AND landscape/detail) locks into the **exact same theatrical 3D animated feature film**!
     3. Before animating a single video clip, assemble and visually inspect BOTH the side-by-side **Face Likeness QA Sheet** (`character_face_qa.png`, comparing every character keyframe directly against `char_sheet_<poet>.jpg`) AND the **Full Storyboard Contact Sheet** (`all_keyframes_qa.png`, checking uniform lighting, shader finish, and depth of field across every shot); immediately regenerate ANY shot with facial drift OR style drift BEFORE video generation!
   - Cross-episode unity comes from identical 3D Guofeng shader/lighting craft, typography system, and voice hosts — while each episode shifts its signature poetic atmosphere (EP01 清透烟雨竹林→山头暖阳 / EP02 寒江暮蓝→渔火暖灯 / EP03 苍茫赭金大漠→长河落日).

2. **Zero Awkward Blank Margin + Persistent Pinned Verse Anchor (`无字不留空块 · 赏析期常驻诗签`):**
   - **Narrative / Action Shots (no large calligraphy overlay):** MUST be **100% edge-to-edge full-bleed `16:9`** panoramic compositions. NEVER leave a blank beige/tan strip on the right!
   - **Calligraphy / Verse / Title Shots (when vertical ink text blooms during recitation):** Integrate typography organically over **living luminous sky, sunlit cloud sea, or misty clearing** (with a soft radial backlit halo so strokes stay razor-legible over moving clouds), NEVER a dead opaque beige rectangle.
   - **Persistent Pinned Verse Anchor During Appreciation (`赏析期常驻诗签 · 直到下一句开诵再切换`):** Once a poetic line finishes reciting and the literary appreciation commentary begins, the recited line MUST remain gracefully pinned in the upper-right safe corner (`.pinned-verse`, vertical `Noto Serif SC` with cinnabar/warm-gold poetic-eye accent on a subtle translucent dark-jade pill) across ALL commentary sub-shots UNTIL the next poetic line begins reciting (or the Full-Poem Closing Showcase unfurls), so viewers can always refer back to the exact words being analyzed!

3. **Cloud Flagship Living Animation — Google Flow First (`Nano Banana 2.1` + `Veo 3.1 / Omni 1080p`) + ZERO-LOOP Content-Driven Coverage (`google_flow_first` + `zero_loop` Locked):**
   - **Primary Cloud Route (`google_flow_first`):** ALWAYS prioritize **Google Flow (`https://flow.google.com/` Web UI or authenticated `gemini-api` CLI)** for flagship cloud generation:
     - **Keyframes & Character Sheet:** `Nano Banana 2.1` (16:9, Thinking High, `2K/4K` download, multi-image reference conditioning for rock-solid Cross-Shot Face Lock + Style Lock).
     - **Animated Cinema Clips:** **`Veo 3.1 - Fast / Quality`** or **`Omni 1.2 Flash`** conditioned via Flow **`Frames` (Image-to-Video)** on our approved face-locked keyframes, downloaded strictly at **`1080p Upscaled`** (NEVER `720p Original`!), prompting **pure physical foley only** (rain, wind, bamboo rustling — zero dialogue/speech so Veo never garbles voices!). Follow calm 1-by-1 serial submission at `>= 1440×900` desktop viewport and stop immediately on any login/CAPTCHA/anti-bot check.
     - **Optional Fallback Compute:** Google Colab Pro+ (`colab` CLI + `$POETRY_AIPIPE_ROOT/scripts/colab_node.py`, `LTX-2.3 22B` / `LTX-2 19B` + `ACE-Step 1.5` BGM) when explicitly requested or offline from Flow; always `colab stop -s <name>` immediately after clip QA.
   - **IRON LAW — ZERO VIDEO LOOPING (`严禁画面循环 / 一镜不过十秒`):** Every `LTX-2` clip (`169–193 f @ 24 fps`, `7.04–8.04 s`) MUST play **strictly forward ONCE** (`max_stretch <= 1.42x`, single-shot screen duration `<= 10.5 s` for `193f` / `<= 9.5 s` for `169f`). **STRICTLY BANNED FOREVER:** forward clip looping (`xfade` loops), reverse/ping-pong looping, clip file reuse within an episode, and static freeze-holds (`> 0.15 s`).
   - **Content-Driven Flexible Shot Planning (`按诗词体裁、篇幅与详细讲解节奏动态分镜，严禁一刀切固定镜数`):**
     - **NEVER hardcode or enforce a fixed shot count or fixed video duration across poems of different lengths!** A 20-char quatrain, 28-char jueju, 40-char regulated poem, 62-char Song ci, and long ballad naturally require different durations and different scene counts driven strictly by **detailed literary appreciation depth and real narrative/visual beats**.
     - Whenever a detailed appreciation beat exceeds a single forward `LTX-2` clip (`> 10.5 s`), satisfy ZERO-LOOP using whichever fits the director's intent best: (a) **distinct scene / camera-scale transitions** (`宽景定场 → 意象特写 → 情绪远景`) when the narration introduces new imagery/action, OR (b) **same-scene Last-Frame Continuation (`同场景尾帧续接`)** — feeding Clip A's exact final frame into LTX-2 I2V to extend the SAME continuous scene seamlessly forward with zero looping and zero unnecessary scene jumping. Plus **1 dedicated serene scenic shot** exclusively for the `5.5–7.5 s` Full-Poem Closing Showcase Card (`"span": "finale"`). Both `stabilize_and_conform.py` and `build_episode_master.py` enforce a hard error on any loop violation!
   - **Mandatory Anti-Jitter Stabilization & Fluid 30fps Conform (`零画面抖动`):** EVERY `LTX-2` animated clip MUST pass through **`scripts/stabilize_and_conform.py`** (2-pass `vidstabdetect` → `vidstabtransform` Gaussian `smoothing=30`, `zoom=3%` + smooth sub-frame `framerate=fps=30:interp_start=0:interp_end=255:scene=100`).
   - **Action-to-Verse Matching & Fixed Framing Guard:** Every shot physically enacts the spoken poetic imagery; opening/closing calligraphy or empty-horizon shots MUST use `"Fixed motionless wide framing with zero panning and zero foreground objects"` (NEVER write literal hardware nouns like `"tripod"` or `"camera"`, which LTX-2 can draw into the scene!) and pass `t0 / t1 / t2` visual QA.
   - **BANNED:** Static Ken-Burns slideshows; cutout bouncing; ANY video looping/ping-pong/freeze-padding; bare `fps=30` pulldown.

4. **CCTV-1 Dual-Register & Dual-Soundstage Voice (`诗境声场 × 舒缓赏析声场` Locked):**
   - **Poetic Recitation (`role: poem`):** Locked CCTV-1 resonant baritone anchor (`assets/voice-anchors/anchor_male_poem_cctv1_dry.wav`), unhurried ceremonial poetic cadence (`~1.6–2.25 字/秒`), chest-resonance EQ (`+2.6 dB @ 145 Hz`) + warm silk stereo hall reverb (`28 ms` pre-delay, `1.55 s` damped decay, `20%` wet) — zero theatrical shouting or forced crying!
   - **Poised Literary Appreciation (`role: narration`):** Locked CCTV-1 warm unhurried literary female anchor (`assets/voice-anchors/anchor_female_narr_cctv1_dry.wav`, sculpted natively at `~2.65 字/秒`), relaxed calm cultural-program cadence (**`2.40–3.05 字/秒`**, NEVER hurried `>= 3.4 字/秒`!), subtle `6%` studio room presence (`0%` concert hall echo) + clarity EQ — *"减法美学"* (unhurried, poised, sincere, zero urgency!).
   - **Warm Human Storytelling & Insightful Exposition (NEVER Mechanical Exam-Style Appreciation!):** Commentary MUST sound like a warm, deeply cultured host walking beside the poet and sharing the human heartbeat behind the lines (`娓娓道来式人文讲解`). Naturally weave craft, imagery, and life story into vivid spoken narrative — **STRICTLY BANNED:** mechanical textbook/exam dissection jargon (`开篇一个…`, `诗眼落在…`, `全藏在…字里`, `过片之后`, `颈联`, `尾联`, `以动衬静`, `以物自比`, `几何构图`, `用……典故收束全诗`) AND flat literal plot translation!
   - **Music & Ambience:** Commercial-safe `ACE-Step 1.5` minimalist classical Chinese instrumental BGM (Guqin/Xiao/Pipa matched to episode mood) + restrained natural ambience (rain / river / desert wind), mastered to **`-15.5 ± 1.5 LUFS`**, true peak **`<= -1.5 dBTP`**, `48 kHz` stereo.
   - **Cross-Episode Voice Identity Lock:** Synthesize via `Qwen3-TTS-12Hz-1.7B-Base` `generate_voice_clone` from the two frozen dry anchors so all episodes share 100% identical channel hosts.

5. **Mandatory 3.5 s Breathing Lead-In + FULL-POEM Opening Recitation First + Seamless Bridge into Warm Appreciation (`3.5秒落墨呼吸 · 开篇完整通读全诗词 · 再入娓娓赏析` — `v1.6` Locked):**
   - **NEVER ambush the viewer with speech at `0.5 s`!** Every episode opens with a serene **`3.5 s` Breathing Curtain-Raiser** (`voice_offset_s: 3.50`): deep ink fades smoothly up (`0.0–0.9 s`), classical Guqin/Xiao + subtle natural ambience breathe in first, and the brush-calligraphy title, Dynasty/Author, and cinnabar red seal settle unhurriedly over living moving clouds (`0.9–2.7 s`).
   - **ACT I — Uninterrupted Full-Poem Opening Recitation (`先朗读全诗词`):** Starting at **`3.5 s`**, BEFORE any narration begins, the **Baritone (`role: poem`)** recites **100% of the ENTIRE poem / ci from first character to last character** without interruption, structured across `2–4` consecutive zero-loop visual beats (each synced with blooming vertical calligraphy over a distinct living painting shot that traces the emotional arc of the piece; use a `217 f / 9.04 s` clip for Beat 1 so the 3.5 s intro + first couplet stays strictly single-pass ZERO-LOOP!).
   - **ACT II — Seamless Bridge into Warm Human Storytelling Appreciation (`再开始赏析`):** After a poised `1.3–1.6 s` Guqin breath following the final character of the opening recitation, the **Female Narrator (`role: narration`)** enters calmly, immediately anchoring **WHO** wrote the poem, **WHEN**, and **WHY**, and then unpacks the work section by section in warm conversational prose. During each appreciation section, pin the exact poetic lines being discussed in the upper-right `.pinned-verse` rail (`"pin_only": true` in `verse_overlays`, switching smoothly from section to section until the closing showcase)!

6. **Mandatory Full-Poem Closing Showcase (`片尾全诗/全词完整典藏页`):**
   - Every episode MUST conclude with a dedicated **`5.5–7.5 s` Full-Poem Showcase** after the final narration line while the classical Guqin/Xiao fades peacefully out over the final horizon shot.
   - Display **100% of the complete original poem / ci** (brush title in `Ma Shan Zheng` + Dynasty & Author + Cinnabar Red Seal + EVERY original line arranged in balanced Right-to-Left vertical `Noto Serif SC` columns over a translucent atmospheric mist scrim — legible, collectible, zero truncation!).

7. **100% Commercial-Safe SIL OFL Fonts Only (`零侵权字体 + 零缺失校验`):**
   - **STRICTLY BANNED:** Windows/macOS proprietary CJK fonts (`simkai.ttf`, `simfang.ttf`, `simsun`, `simhei`, `msyh`, `STSong`, `PingFang`, `FangSong`, `KaiTi`).
   - **EXCLUSIVELY ALLOWED:** `Ma Shan Zheng` (brush title & seal), `Source Han Serif SC Heavy` (display fallback), `Noto Serif SC` (vertical poetry verses), `LXGW WenKai Regular / Medium` (annotations & captions).
   - Automated gate `scripts/check_consistency.py fonts <project>` MUST pass `issues: []` (enforcing BOTH zero banned fonts AND verifying every local `@font-face` file physically exists!).

8. **Polyphone Audit & Clean Caption Hygiene:**
   - Every narration & poem script MUST pass `scripts/check_consistency.py polyphone` against `config/polyphone-glossary.json` before voice synthesis.
   - Any polyphone misread detected in listening/ASR review MUST be patched seamlessly via `IndexTTS-2.5` `<字|PINYIN>` cloned from the exact same `anchor_*.wav`.
   - Screen captions & `.srt` files MUST contain 100% clean Hanzi (zero `<...|...>` tags).

9. **Visual & Technical Consistency Gates Before Delivery:**
   - Inspect `t0 / t1 / t2` frames of EVERY `LTX-2` animated clip (reject or trim any clip with face morphing, exposure drop, edge drift, or foreground occlusion).
   - Stabilize & fluid-conform ALL clips via `scripts/stabilize_and_conform.py` before assembly.
   - Always stop local ComfyUI (`serve_heavy.py --stop`) before launching HyperFrames; always bundle local `assets/vendor/gsap.min.js`.
   - Run `check_consistency.py fonts`, `hyperframes lint --json` (`0 error / 0 warning`), `check_consistency.py video` (`1920×1080`, `30 fps`, `-15.5 ± 1.5 LUFS`, `<= -1.5 dBTP`), and inspect a decoded multi-frame QA sheet (including the full-poem finale frame!) from the final encoded MP4.
   - For audio review, clearly separate instrument-verified metrics from human listening verification.

10. **Environment-Variable Driven Delivery & Approval Lifecycle (`环境变量解耦 · 绝不硬编码路径`):**
   - **NEVER hardcode NAS/local review or publish directories inside the Skill or scripts!** Control destinations strictly via environment variables:
     - `POETRY_VIDEO_REVIEW_DIR` — Root folder for newly rendered episodes awaiting review (auto-creates per-episode subfolder `<slug>/` containing master `.mp4`, QA sheets, scripts, `.srt`, audio, keyframes, and animated clips).
     - `POETRY_VIDEO_PUBLISH_DIR` — Root folder for user-approved episodes ready for publishing.
     - `POETRY_VIDEO_DELIVERY_ROOT` — Optional single-root fallback (`<root>/待评审` and `<root>/待发布`).
   - **Stage for Review:** Automatically run `scripts/deliver_episode.py stage --slug <episode_slug> --master <master.mp4> ...` right after rendering passes QA.
   - **Promote on Approval:** Once the user approves an episode, move the entire episode subfolder from `$POETRY_VIDEO_REVIEW_DIR/<slug>/` to `$POETRY_VIDEO_PUBLISH_DIR/<slug>/` via `scripts/deliver_episode.py approve --slug <episode_slug>` (SMB-safe copy + verify + remove).

## Core Pipeline Commands

1. **Provision/Verify Colab Node (`colab_first`):** `colab.exe new -s poetry-gpu --gpu <G4|A100|L4|T4>` → `colab_node.py status`
2. **Script & Polyphone Gate:** `python scripts/check_consistency.py script <script.txt>` & `python scripts/check_consistency.py polyphone <script.txt>`
3. **CCTV-1 Dual-Register Voice Master:** `python scripts/synthesize_cctv_dual_register.py --plan <voice_plan.json>` (locked slow literary anchors via `Qwen3-TTS-12Hz-1.7B-Base`)
4. **Direction B Keyframes → Living Animation (`Colab First`):** `python scripts/gen_ltx2_i2v.py --node auto --image <kf.jpg> --prompt "<action>" --output <clip.mp4> --length 169 --fps 24`
5. **Stabilize, Compose (with Full-Poem Finale), Render & Stage to Review:** `python scripts/build_episode_master.py --manifest <episode_manifest.json>` (auto-runs `stabilize_and_conform.py`, `check_consistency.py fonts/video`, `hyperframes lint/render`, and `deliver_episode.py stage` into `$POETRY_VIDEO_REVIEW_DIR/<slug>/`)
6. **Promote Approved Episode to Publish:** `python scripts/deliver_episode.py approve --slug <episode_slug>` (moves to `$POETRY_VIDEO_PUBLISH_DIR/<slug>/`)
7. **Cross-Episode Consistency Sheet:** `python scripts/check_consistency.py contact-sheet --inputs ep01.mp4 ep02.mp4 ep03.mp4 --output series_qa.jpg`

## Reference Map

- [config/brand-tokens.json](config/brand-tokens.json) — Locked v1.0 tokens: Direction B style DNA, CCTV-1 dual-soundstage DSP specs, SIL OFL font manifest, loudness targets.
- [config/series-plan.json](config/series-plan.json) — 3-episode contrast trilogy manifest (`定风波` / `枫桥夜泊` / `使至塞上`).
- [config/polyphone-glossary.json](config/polyphone-glossary.json) — Reusable classical Chinese poetry polyphone dictionary.
- [references/art-bible.md](references/art-bible.md) — Direction B visual rules, full-bleed vs calligraphy framing, episode palettes.
- [references/motion-and-layout.md](references/motion-and-layout.md) — LTX-2 19B action-to-verse prompting, tripod guards, mist-veil transitions, typography safe zones.
- [references/script-and-voice.md](references/script-and-voice.md) — Quote-first + causal bridge structure, CCTV-1 dual-register acting & DSP specs.
- [references/quality-and-consistency-gate.md](references/quality-and-consistency-gate.md) — Pre-render & cross-episode release gates.
