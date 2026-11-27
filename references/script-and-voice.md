# Script Craft & CCTV-1 Dual-Register Voice Architecture (`v1.6` Locked)

## 1. Mandatory 3.5 s Breathing Lead-In + FULL-POEM Opening Recitation First + Seamless Bridge into Warm Appreciation (`3.5秒落墨呼吸 · 开篇完整通读全诗词 · 再入娓娓赏析`)
- **Opening Breathing Curtain-Raiser (`0.0–3.5 s`):** NEVER start speaking abruptly at `0.5 s`! Open with `3.5 s` of pure Guqin/Xiao + natural ambience over the living establishing shot while the brush title, Dynasty/Author, and cinnabar red seal settle unhurriedly over drifting sky/mist (`voice_offset_s: 3.50`, `217 f` clip for Beat 1).
- **Act I — Uninterrupted Full-Poem Opening Recitation (`先朗读全诗词`, starting at `3.5 s`):** Before ANY narration begins, the **Baritone (`role: poem`)** recites **100% of the complete original poem / ci from start to finish** across `2–4` consecutive zero-loop beats, with synced vertical calligraphy blooming gracefully over distinct cinema shots tracing the piece's visual arc.
- **Act II — Zero-Jump Bridge into Appreciation (`再开始赏析`):** After a `1.3–1.6 s` Guqin breath once the complete poem finishes, the VERY FIRST sentence spoken by the **Female Narrator (`role: narration`)** MUST explicitly state **WHO** wrote the poem, **WHEN** (historical year & turning point), and **WHY** the scene took place, then unpack each section organically while the upper-right `.pinned-verse` rail displays the exact lines currently being discussed (`"pin_only": true` in `verse_overlays`).
  - *BANNED:* Jumping into context without naming the poet/year, or chopping the opening full-poem reading mid-way!
  - *REQUIRED:* *"刚刚这首《定风波》，写于公元一〇八二年的春天。那一年，四十六岁的苏轼刚从乌台诗案里死里逃生，被贬在黄州已是第三个年头。"*
- **Warm Human Storytelling Exposition — NEVER Exam-Style Dissection (`娓娓道来式人文讲解 · 严禁死搬硬套鉴赏腔`):**
  - Speak like a deeply cultured friend sharing a story by a warm lamp — NOT a teacher reading a high-school exam grading rubric!
  - **STRICTLY BANNED textbook/exam dissection phrasing:** `开篇一个…`, `诗眼落在…`, `全藏在…字里`, `过片之后`, `颈联`, `尾联`, `以动衬静`, `以物自比`, `几何构图`, `用……典故收束全诗`, `表现了作者……`.
  - **REQUIRED storytelling craft:** Bring the viewer *inside* the poet's lived moment (`淋透了雨，微寒的春风一吹，他也会忍不住打个冷战。苏轼从来不硬撑着装英雄……`), letting the wordcraft, emotional contrast, biographical stakes, and elevation emerge effortlessly through vivid, human, conversational literary prose — NEVER dry technical labels AND NEVER flat mechanical word-for-word translation!
- **Every Original Character Included + Full-Poem Closing Showcase:** Recite 100% of the complete original poem/ci in sequence across the episode, AND display 100% of the full poem on the closing showcase card (`5.5–7.5 s`).
- **Voice Screening:** Zero textbook clichés (`今天我们来学习`, `这首词表达了`, `综上所述`), zero AI sentiment clichés (`读懂了人生`, `岁月的长河`), zero shouting (`99%的人`). Run `scripts/check_consistency.py script`.

## 2. Locked CCTV-1 Dual-Register & Dual-Soundstage Voice (`诗境声场 × 舒缓赏析声场`)
- **NEVER use the same tone, cadence, or acoustics for poetic recitation and literary appreciation!**
- **Register A — Poetic Recitation (`role: poem`):**
  - **Voice Anchor:** Frozen original synthetic deep warm baritone (`assets/voice-anchors/anchor_male_poem_cctv1_dry.wav`, sculpted via Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign`, locked across all episodes via `Qwen3-TTS-12Hz-1.7B-Base` `generate_voice_clone`).
  - **Cadence & Acting:** Unhurried, dignified, warm chest resonance (`1.55–2.25 字/秒`), savouring rhyme and natural pauses — ZERO melodramatic stage shouting or forced sobbing.
  - **Broadcast Soundstage:** Chest EQ (`+2.6 dB @ 145 Hz`), soft high-mid warmth (`-1.2 dB @ 2.9 kHz`), silky FFT-convolved **stereo studio hall reverb** (`28 ms` pre-delay, `1.55 s` RT60, `20%` wet) whose tail decays organically into the post-verse silence gap.
- **Register B — Poised Unhurried Literary Appreciation (`role: narration`):**
  - **Voice Anchor:** Frozen original synthetic warm, unhurried literary female host (`assets/voice-anchors/anchor_female_narr_cctv1_dry.wav`, natively sculpted at `~2.55–2.85 字/秒` — NEVER a fast `4.0+ 字/秒` anchor!).
  - **Cadence & Acting:** Unhurried, poised, warm cultural-documentary pacing (**`2.35–3.10 字/秒`**, target **`2.75 字/秒`**) — *"减法美学"* (sincere, unhurried, breathing gently between clauses, ZERO rushing, ZERO urgent news-anchor pitch!).
  - **Broadcast Soundstage:** Intimate close-mic clarity EQ (`highpass=85 Hz`, `+1.5 dB @ 3.2 kHz`) + ultra-subtle `6%` warm studio room air (`rt60=0.42 s`, `0%` concert hall echo) so she sits naturally in front of the listener while remaining distinctly separated from the vast poetic hall!

## 3. Polyphone & Clean Caption Hygiene
- Always run `scripts/check_consistency.py polyphone` against `config/polyphone-glossary.json` before TTS.
- Screen captions and `.srt` files MUST contain 100% clean Hanzi (zero `<...|...>` tags).
