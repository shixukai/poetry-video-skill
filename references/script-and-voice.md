# Script Craft & CCTV-1 Dual-Register Voice Architecture

## 1. Mandatory Dual Editions (`一诗双版：朗诵版 + 赏析版`) & Episode Structure
Every episode MUST synthesize **two distinct voice tracks** using the latest `scripts/synthesize_cctv_dual_register.py` (with clause-level poetic breathing + formant-preserved `rubberband` cadence guard) and render **two corresponding 1080p videos**:
1. **Recitation Edition (`朗诵版` — Pure Poetic Immersion):**
   - **Voice (`role: poem` ONLY, ZERO narration):** Recite 100% of the complete original poem / ci cleanly across line-by-line or couplet-by-couplet poetic beats (`1.45–1.95 字/秒`, target `1.72 字/秒`), using clause-level breath pauses (`0.32–0.75 s`) and generous inter-beat musical breathing (`1.2–1.9 s`) so the Guqin/Xiao and stereo hall reverb linger naturally.
   - **Structure:** `3.5 s` breathing title curtain-raiser → pure uninterrupted full-poem recitation with blooming vertical calligraphy over iconic zero-loop shots → `5.5–7.5 s` Full-Poem Closing Showcase Card (zero narration, zero `.pinned-verse` rail).
2. **Appreciation Edition (`赏析版` — Full Poem First + Warm Human Storytelling):**
   - **Opening Breathing Curtain-Raiser (`0.0–3.5 s`):** NEVER start speaking abruptly at `0.5 s`! Open with `3.5 s` of pure Guqin/Xiao + natural ambience over the living establishing shot while the brush title, Dynasty/Author, and cinnabar red seal settle unhurriedly over drifting sky/mist (`voice_offset_s: 3.50`, `193–217 f` clip for Beat 1).
   - **Act I — Uninterrupted Full-Poem Opening Recitation (`先朗读全诗词`, starting at `3.5 s`):** Before ANY narration begins, the **Baritone (`role: poem`)** recites **100% of the complete original poem / ci from start to finish** across `2–4` consecutive zero-loop beats, with synced vertical calligraphy blooming gracefully over distinct cinema shots tracing the piece's visual arc.
   - **Act II — Zero-Jump Bridge into Appreciation (`再开始赏析`):** After a `1.3–1.6 s` Guqin breath once the complete poem finishes, the VERY FIRST sentence spoken by the **Female Narrator (`role: narration`)** MUST explicitly state **WHO** wrote the poem, **WHEN** (historical year & turning point), and **WHY** the scene took place, then unpack each section organically while the upper-right `.pinned-verse` rail displays the exact lines currently being discussed (`"pin_only": true` in `verse_overlays`).
  - *BANNED:* Jumping into context without naming the poet/year, chopping the opening full-poem reading mid-way, OR starting narration with cheap presenter/PPT transition clichés (`刚刚这首`, `刚才这首`, `上面这首`, `刚才那首`, `下面我们`, `接下来我们`, `接下来一起`, `下面一起` — blocked by `scripts/check_consistency.py script`).
  - *STRUCTURAL PATTERN (example template — enter the scene directly, zero meta-pointer):* *"《<诗题>》，写于公元<年份>的<时节>。那一年，<年龄/处境的诗人>正经历<人生转折>，在<具体场景>里写下了这些句子。"* (or direct narrative immersion: *"公元<年份>的<时节>，<年龄/处境的诗人>正经历<人生转折>……"*).
- **Warm Human Storytelling Exposition — NEVER Exam-Style Dissection (`娓娓道来式人文讲解 · 严禁死搬硬套鉴赏腔`):**
  - Speak like a deeply cultured friend sharing a story by a warm lamp — NOT a teacher reading a high-school exam grading rubric!
  - **STRICTLY BANNED textbook/exam dissection phrasing (enforced by `scripts/check_consistency.py script`):** `开篇一个`, `诗眼落在`, `全藏在`, `过片之后`, `颈联`, `尾联`, `以动衬静`, `以物自比`, `几何构图`, `典故收束全诗`, `表现了作者`.
  - **REQUIRED storytelling craft:** Bring the viewer *inside* the poet's lived sensory moment and human vulnerability, letting the wordcraft, emotional contrast, biographical stakes, and elevation emerge effortlessly through vivid, human, conversational literary prose — NEVER dry technical labels AND NEVER flat mechanical word-for-word translation!
- **Every Original Character Included + Full-Poem Closing Showcase:** Recite 100% of the complete original poem/ci in sequence across the episode, AND display 100% of the full poem on the closing showcase card (`5.5–7.5 s`).
- **Voice Screening:** Zero textbook clichés (`今天我们来学习`, `这首词表达了`, `综上所述`), zero AI sentiment clichés (`读懂了人生`, `岁月的长河`), zero clickbait shouting (`99%的人`). Always run `scripts/check_consistency.py script <script.txt>`.

## 2. Locked CCTV-1 Dual-Register & Dual-Soundstage Voice (`诗境声场 × 舒缓赏析声场`)
- **NEVER use the same tone, cadence, or acoustics for poetic recitation and literary appreciation!**
- **Register A — Poetic Recitation (`role: poem`):**
  - **Voice Anchor:** Frozen original synthetic deep warm baritone (`assets/voice-anchors/anchor_male_poem_cctv1_dry.wav`, sculpted via Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign`, locked across all episodes via `Qwen3-TTS-12Hz-1.7B-Base` `generate_voice_clone`).
  - **Cadence & Acting:** Unhurried, dignified, warm chest resonance (**`1.45–1.95 字/秒`**, target **`1.72 字/秒`**) — synthesized clause-by-clause with authentic **`0.52–0.75 s`** poetic breath pauses at `，`/`？`/`！` so hall reverb blooms organically between phrases, plus gentle formant-preserved `rubberband` cadence guard (`>= 0.84×`) if raw TTS takes run fast. ZERO rushed delivery or melodramatic stage shouting.
  - **Broadcast Soundstage:** Chest EQ (`+2.6 dB @ 145 Hz`), soft high-mid warmth (`-1.2 dB @ 2.9 kHz`), silky FFT-convolved **stereo studio hall reverb** (`28 ms` pre-delay, `1.55 s` RT60, `20%` wet) whose tail decays organically into the post-verse silence gap.
- **Register B — Poised Unhurried Literary Appreciation (`role: narration`):**
  - **Voice Anchor:** Frozen original synthetic warm, unhurried literary female host (`assets/voice-anchors/anchor_female_narr_cctv1_dry.wav`, natively sculpted at slow broadcast cadence — NEVER a hurried `4.0+ 字/秒` anchor).
  - **Cadence & Acting:** Unhurried, poised, warm cultural-documentary pacing (**`2.30–3.15 字/秒`**, target **`2.75 字/秒`**) — *"减法美学"* (sincere, unhurried, breathing gently between clauses, ZERO rushing, ZERO urgent news-anchor pitch).
  - **Broadcast Soundstage:** Intimate close-mic clarity EQ (`highpass=85 Hz`, `+1.5 dB @ 3.2 kHz`) + ultra-subtle `6%` warm studio room air (`rt60=0.42 s`, `0%` concert hall echo) so she sits naturally in front of the listener while remaining distinctly separated from the vast poetic hall.

## 3. Music & Ambience
- **BGM:** Commercial-safe `ACE-Step 1.5` minimalist classical instrumental (Guqin / Xiao / Pipa matched to the poem's mood). Manifest `bgm_volume` (default `0.17`); `build_episode_master.py` crossfade-extends short beds so the Guqin rings through the full-poem finale.
- **Ambience:** Manifest `ambience` = `rain` | `midnight_river` | `frontier_wind` (synthesized, commercial-safe) or `null`. Set `ambience_fade_out_beat` when the soundscape should resolve at a story beat (e.g. rain stopping as the mood clears).
- **Master targets:** `-15.5 ± 1.5 LUFS`, true peak `<= -1.5 dBTP`, `48 kHz` stereo (verified by `scripts/check_consistency.py video`).

## 4. Polyphone & Clean Caption Hygiene
- Always run `scripts/check_consistency.py polyphone <script.txt>` against `config/polyphone-glossary.json` before TTS. The annotated `<字|PINYIN>` output is for IndexTTS only; Qwen3-TTS receives clean text (use a segment's `tts_text` for homophone workarounds).
- **Patch flow for a misread sentence:** render it with `scripts/synthesize_poetry_emo_voice.py` (IndexTTS-2.5, `spk_prompt` = the same dry anchor, job `"skip_polish": true`), set that file as the segment's `patch_wav` in the voice plan, and rerun `scripts/synthesize_cctv_dual_register.py` — the patch then receives the identical role DSP and timeline placement.
- Screen captions and `.srt` files MUST contain 100% clean Hanzi (zero `<...|...>` tags).
