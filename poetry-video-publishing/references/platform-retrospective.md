# Platform Data Retrospective & Next-Production Feedback

Load this file ONLY when the user commissions platform analytics review or supplies backend exports. Keep all real account metrics, work IDs, screenshots, and user comments in private project ledgers — never inside public Skills.

## 1. Export first, then reconcile coverage

- Start from authorized work-level exports before reading individual detail pages. Inspect workbook sheets, headers, row counts, and the last actually populated date (never sum truncated hourly series as lifetime views or mix account-day and work-lifetime figures).
- Preserve exact native field names, denominators, statistical windows, update timestamps, and `field_states` (`observed`, `missing`, `not_updated`, `unknown`). Never interpret an unconfirmed `0` or early retention drop as algorithmic throttling ([Douyin algorithm disclosure](https://trust.douyin.com/algorithm/)).
- Keep the exact observed time grid: never interpolate missing retention seconds, equate final-sample retention to completion rate, or divide raw homepage visit events into unique-person conversion rates.
- **Separate dual editions strictly:** Compare `赏析版` (~2–4 min) only against `赏析版` cohorts and `朗诵版` (~30–60 s) only against `朗诵版` cohorts. Never pool retention curves or completion rates across editions of very different durations.

## 2. Diagnose entry, recitation, transition, and payoff separately

| Observed signal | Inspect next on the actual published video | Do NOT infer |
| --- | --- | --- |
| High search traffic share | Compare actual search queries (poem title, poet, famous line) to title, cover, first two lines, and opening; keep separate from feed cohorts | Aggregate retention equals search retention; stuffing unrelated trending words helps |
| Steep drop in `0–5 s` opening | Inspect `3.5 s` breathing lead-in visual hook, frame-0 recognizability at mobile 16:9 scale, title/calligraphy contrast, and Guqin/voice onset | Dropping the breathing lead-in automatically improves completion without watching |
| Strong `Act I` recitation hold, sharp drop entering `Act II` (`赏析版`) | Inspect the `poem → WHO/WHEN/WHY` causal bridge, male baritone → female narrator vocal handoff, and whether the opening appreciation line feels warm vs textbook-like | Viewers dislike appreciation altogether; cutting recitation helps |
| Good early hold, weak mid/late retention (`赏析版`) | Inspect slow visual stretches, shot transitions, pinned-verse legibility at phone width, and narration density (`chars/s`) | Speeding up narration uniformly fixes pacing |
| Big relative platform gain | Display absolute value, baseline definition, and window beside the percentage | Relative gain means absolute benchmark achieved |
| Weak click-through on search / profile / collection surfaces while retention is normal | Compare Cover A (vertical calligraphy), Cover B (emotional portrait + hook), `cover_4x3_xiaohongshu.jpg` (`4:3` for Xiaohongshu), and `cover_3x4_vertical.jpg` (`3:4` for Douyin) at thumbnail size, plus poem/poet search terms in the title | A pacing fix will raise clicks; clickbait shouting fits the channel |
| Good completion but few likes, saves, shares, or comments | Check whether the closing full-poem card is crisp/screenshot-worthy, whether an emotional peak lands cleanly, and whether the pinned comment offers a concrete personal resonance prompt or next-poem request | The poem was unpopular; adding verbal subscribe-begging to the video tail will help |
| Replay or rewatch spike at one timestamp | Identify the exact shot or verse transition there (often a striking 3D Guofeng visual reveal, an emotional verse peak, or the closing full-poem card) and reuse that craft in the next brief | A replay spike means confusion without watching the shot |

## 2b. Compare creative patterns across episodes

Tag every release with its creative choices (recorded in the release handoff): `edition`, `mood_palette`, `title_angle`, `cover_variant` (`A` vs `B`), `timing_tie_in` (season/holiday/nighttime), and `search_words`. Across several episodes of the same edition, compare matched windows on the same metric for episodes that differ mainly in one tag, so the channel learns which cover styles, title angles, and moods resonate with its audience. Treat fewer than three comparable episodes per tag as a hypothesis, not a finding, and never credit a pattern for a gain that poem fame, seasonal timing, or traffic source explains better.

## 3. Reconcile platform advice & comments against media evidence

- Treat platform AI suggestions and creation-assistant labels as untrusted external hypotheses: log the exact displayed label alongside supporting metrics, conflicting metrics, and missing definitions before adopting or deferring.
- Use `scripts/platform_evidence.py` to align exact-time retention curves and deduplicate exported comments cleanly (keep displayed comment totals, unique comment IDs, root threads, replies, and distinct non-author commenters separate).
- Manually track factual, poetic-text, or polyphone-pronunciation corrections separately across `publication_text`, burned-in `captions` (calligraphy/subtitles/finale card), and audible `narration` (recitation/commentary) on the exact published version — editing a description never fixes burned-in calligraphy or audio pronunciation.

## 4. Output a compact `next_production_brief`

End every retrospective with ONE concrete next-episode handoff (feeding back into `poetry-video-production`), changing **one main creative variable per round**:
- **Observed pattern & competing explanations (edition-specific):**
- **Single creative change for next episode:**
- **Owner (`poem_choice` | `title/cover` | `opening/bridge` | `visual/pacing` | `voice/captions`) & continuous review segment:**
- **Original-name metric & matched comparison window to evaluate later:**
- **What remains unmeasured / private limits:**
