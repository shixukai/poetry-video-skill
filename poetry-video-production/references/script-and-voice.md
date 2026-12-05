# Script Craft & CCTV-1 Dual-Register Voice Architecture

## 1. Mandatory Dual Editions & Episode Structure
Every episode MUST synthesize **two distinct voice tracks** using the latest `scripts/synthesize_cctv_dual_register.py` (with clause-level poetic breathing + formant-preserved `rubberband` cadence guard) and render **two corresponding 1080p videos**:
1. **Recitation Edition (`朗诵版` — Pure Poetic Immersion):**
   - **Voice (`role: poem` ONLY, ZERO narration):** Recite 100% of the complete original poem / ci cleanly across line-by-line or couplet-by-couplet poetic beats (`1.45–1.95 Hanzi/s`, target `1.72 Hanzi/s`), using clause-level breath pauses (`0.52–0.75 s`) and generous inter-beat musical breathing (`1.2–1.9 s`) so the Guqin/Xiao and stereo hall reverb linger naturally.
   - **Structure:** `3.5 s` breathing title curtain-raiser → pure uninterrupted full-poem recitation with blooming vertical calligraphy over iconic zero-loop shots → `5.5–7.5 s` Full-Poem Closing Showcase Card (zero narration, zero `.pinned-verse` rail).
2. **Appreciation Edition (`赏析版` — Full Poem First + Warm Human Storytelling):**
   - **Opening music and picture (`0.0–3.5 s`).** Guqin or xiao and natural ambience accompany the [figure in the opening setting](../../shared/references/art-bible.md#opening-shot) from the first frame. The brush title, dynasty and author, and cinnabar seal settle into the space reserved for lettering. Start the first spoken verse at `voice_offset_s: 3.50` and size the opening clip with `build_episode_master.py --plan-clips`.
   - **Act I — Uninterrupted Full-Poem Opening Recitation (starting at `3.5 s`):** Before ANY narration begins, the **Baritone (`role: poem`)** recites **100% of the complete original poem / ci from start to finish** across `2–4` consecutive zero-loop beats, with synced vertical calligraphy blooming gracefully over distinct cinema shots tracing the piece's visual arc.
   - **Act II.** Allow a `1.3–1.6 s` Guqin breath after the last verse, then enter the narration. Use the [shared appreciation script and read-through](../../shared/references/appreciation-script.md) for the opening sentence, the interpretation of each passage and the return to the poem. During each discussion the upper-right `.pinned-verse` rail displays its exact source lines using `pin_only: true` in `verse_overlays`.
- Recite every original character in order and display the complete poem on the closing card for `5.5–7.5 s`.
- **Recitation-sync rule:** Any revision to a `role: poem` line, `tts_text`, clause pauses, `patch_wav`, or poem-beat structure must be applied to **both** `朗诵版` and `赏析版` voice plans and re-synthesized together (edits confined to `赏析版` Act II narration may stay single-edition).

## 2. Locked CCTV-1 Dual-Register & Dual-Soundstage Voice
- **NEVER use the same tone, cadence, or acoustics for poetic recitation and literary appreciation!**
- **Register A — Poetic Recitation (`role: poem`):**
  - **Voice Anchor:** Frozen original synthetic deep warm baritone (`assets/voice-anchors/anchor_male_poem_cctv1_dry.wav`, sculpted via Apache-2.0 `Qwen3-TTS-1.7B-VoiceDesign`, locked across all episodes via `Qwen3-TTS-12Hz-1.7B-Base` `generate_voice_clone`).
  - **Cadence & Acting:** Unhurried, dignified, warm chest resonance (**`1.45–1.95 Hanzi/s`**, target **`1.72 Hanzi/s`**) — synthesized clause-by-clause with authentic **`0.52–0.75 s`** poetic breath pauses at `，`/`？`/`！` so hall reverb blooms organically between phrases, plus gentle formant-preserved `rubberband` cadence guard (`>= 0.84×`) if raw TTS takes run fast. ZERO rushed delivery or melodramatic stage shouting.
  - **Broadcast Soundstage:** Chest EQ (`+2.6 dB @ 145 Hz`), soft high-mid warmth (`-1.2 dB @ 2.9 kHz`), silky FFT-convolved **stereo studio hall reverb** (`28 ms` pre-delay, `1.55 s` RT60, `20%` wet) whose tail decays organically into the post-verse silence gap.
- **Register B — Conversational Literary Appreciation (`role: narration`):**
  - **Voice Anchor:** Frozen original synthetic warm, unhurried literary female host (`assets/voice-anchors/anchor_female_narr_cctv1_dry.wav`, natively sculpted at slow broadcast cadence — NEVER a hurried `4.0+ Hanzi/s` anchor).
  - **Cadence & Acting (Length-Adaptive for Longer Appreciation):**
    - **Standard appreciation (`< 260` narration Hanzi):** aim for **`3.30 Hanzi/s`** within **`3.15–3.50 Hanzi/s`**.
    - **Medium-long appreciation (`260–419` narration Hanzi):** automatically steps up to **`3.55 Hanzi/s`** within **`3.35–3.75 Hanzi/s`**.
    - **Long in-depth appreciation (`>= 420` narration Hanzi):** automatically steps up to **`3.75 Hanzi/s`** within **`3.50–3.95 Hanzi/s`** (formant-preserved `rubberband` keeps vocal timbre natural; never push past the `4.00 Hanzi/s` clarity ceiling).
    - **Poem recitation (`role: poem`) never speeds up** (`1.45–1.95 Hanzi/s` always). Optional job-level `narration_pace` (`auto` | `standard` [alias `default`] | `medium_long` [alias `moderate`] | `long` [alias `brisk`]), job-level `narration_target_cps` / `narration_ideal_cps`, or segment-level `target_cps` / `ideal_cps` (ceiling `<= 4.00`) in the voice plan can override the automatic tier when needed.
    - Keep connected phrases moving, give the word under discussion a little emphasis, and breathe at changes of thought. Measure Hanzi over each spoken segment, including its internal pauses. The planned gap between segments is timed separately. Use the rendered durations for subtitles, cuts and chapters.
  - **Broadcast Soundstage:** Intimate close-mic clarity EQ (`highpass=85 Hz`, `+1.5 dB @ 3.2 kHz`) + ultra-subtle `6%` warm studio room air (`rt60=0.42 s`, `0%` concert hall echo) so she sits naturally in front of the listener while remaining distinctly separated from the vast poetic hall.

## 3. Music & Ambience
- Use a commercial-safe `ACE-Step 1.5` instrumental with guqin, xiao or pipa to suit the poem. Both masters and optional voice-plan mixes follow the actual recitation or commentary waveform at its playback offset.
- `bgm_volume` sets the music gain under speech (default `0.17`). The opening, long pauses and closing card can rise by `6 dB` (gain about `0.34` at the default). Music holds its level for `0.22 s` after speech, rises over `0.65 s`, and dips over the last `0.12 s` before the next spoken phrase. The [audio settings](../../shared/config/brand-tokens.json) govern both editions. Short music sources repeat with crossfaded seams through the end of the cut.
- **Ambience:** Manifest `ambience` = `rain` | `midnight_river` | `frontier_wind` (synthesized, commercial-safe) or `null`. Set `ambience_fade_out_beat` when the soundscape should resolve at a story beat (e.g. rain stopping as the mood clears).
- **Master targets:** Mastered to `-15.5 LUFS` / `-1.8 dBTP`; gate `-15.5 ± 1.5 LUFS`, true peak `<= -1.5 dBTP`, `48 kHz` stereo (verified by `scripts/check_consistency.py video <master.mp4> --fps <manifest fps>`).

## 4. Polyphone & Clean Caption Hygiene
- Always run `scripts/check_consistency.py polyphone <script.txt>` against `config/polyphone-glossary.json` before TTS. The annotated `<字|PINYIN>` output is for IndexTTS only; Qwen3-TTS receives clean text (use a segment's `tts_text` for homophone workarounds).
- **Patch flow for a misread sentence:** render it with `scripts/synthesize_poetry_emo_voice.py` (IndexTTS-2.5, `spk_prompt` = the same dry anchor, job `"skip_polish": true`), set that file as the segment's `patch_wav` in the voice plan, and rerun `scripts/synthesize_cctv_dual_register.py` — the patch then receives the identical role DSP and timeline placement. When patching a `role: poem` segment, apply the identical `patch_wav` and re-synthesize **both** `朗诵版` and `赏析版` voice plans together.
- Screen captions and `.srt` files MUST contain 100% clean Hanzi (zero `<...|...>` tags).
