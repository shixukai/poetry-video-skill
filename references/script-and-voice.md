# Script Craft & CCTV-1 Dual-Register Voice Architecture (`v1.4` Locked)

## 1. Mandatory 3.5 s Breathing Lead-In + Quote-First Opening + Seamless Causal Bridge + Deep Literary Appreciation (`3.5秒音画呼吸落墨 · 名句破题 · 丝滑承接 · 深度赏析`)
- **Opening Breathing Curtain-Raiser (`0.0–3.5 s`):** NEVER start speaking abruptly at `0.5 s`! Open with `3.5 s` of pure Guqin/Xiao + natural ambience over the living establishing shot while the brush title, Dynasty/Author, and cinnabar red seal settle unhurriedly over drifting sky/mist (`voice_offset_s: 3.50`, `217 f` clip for Beat 1).
- **Opening Hook (`Beat 1`, starting at `3.5 s`):** Once the atmosphere has settled, the **Baritone (`role: poem`)** recites **2 iconic lines** of the poem/ci before ANY narration begins.
- **Zero-Jump Bridge (`Beat 2`):** The VERY FIRST sentence spoken by the **Female Narrator (`role: narration`)** MUST explicitly state **WHO** wrote those lines, **WHEN** (historical year & turning point), and **WHY** the opening scene is taking place.
  - *BANNED:* Jumping from *"一蓑烟雨任平生"* straight into *"春天去乡下看一块荒地"* without stating who went and why!
  - *REQUIRED:* *"写下这两句词的，是四十六岁的苏轼。公元一〇八二年，他从乌台诗案死里逃生，被贬黄州已是第三年。"*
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
