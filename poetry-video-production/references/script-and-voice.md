# Script Craft & CCTV-1 Dual-Register Voice Architecture

## 1. Shared spoken opening and full reading

Synthesize two tracks with `scripts/synthesize_cctv_dual_register.py` using the [spoken title and author](../../shared/references/appreciation-script.md#spoken-opening) and [voice template](../../shared/assets/voice-plan-template.json). Keep the same credit, reciter, text, pauses, patches and shot timing in 朗诵版 and 赏析版 Act I.

- **Opening.** Start speaking on frame zero. Read the title softly, pause briefly (try `0.38 s`), say the author and take one breath (try `1.05 s`) before the first line. Adjust the pauses by ear in both plans.
- **Voice and timing.** The credit and poem share Register A. Choose a gentle, intelligible credit take. The mixer applies `audio_cctv1_locked.credit_gain_db` after normalization. Avoid a whispered name or an announcer delivery. The credit shares the first full-text beat, so title lettering starts on its voice and verse lettering waits for the first poem syllable. Time from the actual voice summary and check the first word, breathing, captions and music by ear.
- **Full reading.** Record the complete original in order as `poem`. Keep `1.45–1.95 Hanzi/s` (target `1.72`), `0.52–0.75 s` internal clause breaths and `1.2–1.9 s` inter-beat gaps for the poem. Check each measured verse speed. Re-record outliers. The credit has its own pauses. Keep the entire reading uninterrupted.
- **Ending.** 朗诵版 has no commentary or pinned verse. In 赏析版, leave `1.3–1.6 s` after the final verse, then start Register B with the approved narration. Pin each discussed passage via `pin_only: true`. End both editions with the complete original on the closing card for `5.5–7.5 s`. Rebuild both for opening or reading revisions. Edits confined to commentary can stay in 赏析版.

### Listen for the turn

Before committing the full reading, audition two readings of just one or two pivotal lines. In local notes mark the word that carries the thought, what stays connected and where to release the breath. Never add directions to the spoken text. Keep the words, locked voice and cadence. Vary the breath within the allowed `clause_pauses` range or try a different segment `seed` for a change of stress. Compare at 1× in context, first voice alone, then with music and any intended ambience. Prefer the reading that makes the change audible without watching. A quiet poem need not crescendo.

The clone path does not act on `instruct`; an in-range take is not a performance verdict. Record the chosen take and the heard difference, or `pending` if unheard. Carry any change through both readings and their [text timing](motion-and-layout.md#clause-timing).

## 2. Locked CCTV-1 Dual-Register & Dual-Soundstage Voice
- **NEVER use the same tone, cadence, or acoustics for poetic recitation and literary appreciation!**
- **Register A — Poetic Recitation (`credit`, `poem`):**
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
- **Sound as a cue:** If a sound changes what someone does or notices, identify its source (possibly off screen), onset or cessation, and visible response. Compare at 1× with and without the sound. Keep it only if it clarifies the moment without masking the words or announcing a later reveal. Silence is valid. The builder offers continuous beds from zero with a beat-based fade, not spot effects. If the turn requires an unavailable synchronized effect, keep it pending or stage a visible cue instead; never count a bed or a prompt as a heard event.
- **Master targets:** Mastered to `-15.5 LUFS` / `-1.8 dBTP`; gate `-15.5 ± 1.5 LUFS`, true peak `<= -1.5 dBTP`, `48 kHz` stereo (verified by `scripts/check_consistency.py video <master.mp4> --fps <manifest fps>`).

## 4. Polyphone & Clean Caption Hygiene
- Always run `scripts/check_consistency.py polyphone <script.txt>` against `config/polyphone-glossary.json` before TTS. The annotated `<字|PINYIN>` output is for IndexTTS only; Qwen3-TTS receives clean text (use a segment's `tts_text` for homophone workarounds).
- **Patch flow for a misread sentence:** render it with `scripts/synthesize_poetry_emo_voice.py` (IndexTTS-2.5, `spk_prompt` = the same dry anchor, job `"skip_polish": true`), set that file as the segment's `patch_wav` in the voice plan, and rerun `scripts/synthesize_cctv_dual_register.py` — the patch then receives the identical role DSP and timeline placement. When patching the credit or a poem segment, apply the identical `patch_wav` and re-synthesize **both** `朗诵版` and `赏析版` voice plans together.
- Screen captions and `.srt` files MUST contain 100% clean Hanzi (zero `<...|...>` tags).
