# Platform Data Retrospective & Next-Production Feedback

Use this guide for a requested platform analytics review, supplied backend exports, or a supplied `next_production_brief`. For a brief alone, read only [Section 4](#4-output-a-compact-next_production_brief) and use the supplied evidence; do not open analytics by default. Keep all real account metrics, work IDs, screenshots, and user comments in private project ledgers — never inside public Skills.

## 1. Export first, then reconcile coverage

- Start from authorized work-level exports before reading individual detail pages. Inspect workbook sheets, headers, row counts, and the last actually populated date (never sum truncated hourly series as lifetime views or mix account-day and work-lifetime figures).
- Preserve exact native field names, denominators, statistical windows, update timestamps, and `field_states` (`observed`, `missing`, `not_updated`, `unknown`). Never interpret an unconfirmed `0` or early retention drop as algorithmic throttling ([Douyin algorithm disclosure](https://trust.douyin.com/algorithm/)).
- Keep the exact observed time grid: never interpolate missing retention seconds, equate final-sample retention to completion rate, or divide raw homepage visit events into unique-person conversion rates.
- **Compare like with like:** Compare `赏析版` only with `赏析版` and `朗诵版` only with `朗诵版`, on the same platform with similar runtimes and matched windows since publication. Use the same metric and denominator. Separate traffic sources (such as feed vs search) where exposed; if the mix changed or is unknown, report that limitation instead of attributing the difference to the edit.

## 2. Diagnose entry, recitation, transition, and payoff separately

Locate the drop or rise on the **actual published edit** of the affected edition. Use just the events near it: the first readable action, spoken credit, first words or end of the first complete line, end of the reading, first commentary sentence (appreciation only), or the closing card. In the private notes record the edition and published version, the verified event time or range, and the native samples before and after it at their actual times.

On a matching master, locate spoken segments using `voice_summary.json` plus that edit's `voice_offset_s` once. A segment can contain several lines: confirm line boundaries from the actual audio or verified line-level timing, not a segment ending or caption estimate. Check visual events against playback. If the published edit does not match the master, or an event cannot be verified, do not transfer timings; use a range where supported or mark it unknown. A sampled drop near an event is a clue, not proof of its cause.

| Observed signal | Inspect next on the actual published video | Do NOT infer |
| --- | --- | --- |
| High search traffic share | Compare actual search queries (poem title, poet, famous line) to title, cover, first two lines, and opening; keep separate from feed cohorts | Aggregate retention equals search retention; stuffing unrelated trending words helps |
| Early drop | At phone-feed width, hide text to see what the first image and action communicate, then check the title/author credit and entry into the first line with synchronized sound. Use the actual [spoken opening](../../shared/references/appreciation-script.md#spoken-opening), preserving the approved legacy lead-in where applicable rather than assuming 3.5 s for a new edit | The quiet pacing, credit or natural breath caused the drop |
| Sharp drop after the reading as commentary begins (`赏析版`) | Check the incoming shot, change of voice and whether the first commentary sentence carries a concrete question or feeling from the verse instead of starting a biography or repeating the line | Viewers dislike all commentary, or more background is required |
| Good early hold, weak mid/late retention | Check whether a visual change is missing or mistimed at a turn in the verse. In `赏析版`, also check for repeated explanation and pinned-verse legibility at phone width | Faster reading fixes pacing, or every pause needs a cut |
| Big relative platform gain | Display absolute value, baseline definition, and window beside the percentage | Relative gain means absolute benchmark achieved |
| Weak click-through on search / profile / collection surfaces while retention is normal | Compare Cover A (vertical calligraphy), Cover B (emotional portrait + hook), `cover_4x3_xiaohongshu.jpg` (`4:3` for Xiaohongshu), and `cover_3x4_vertical.jpg` (`3:4` for Douyin) at thumbnail size, plus poem/poet search terms in the title | A pacing fix will raise clicks; clickbait shouting fits the channel |
| Good completion but few likes, saves, shares, or comments | Check whether the closing full-poem card is crisp/screenshot-worthy, whether an emotional peak lands cleanly, and whether the pinned comment offers a concrete personal resonance prompt or next-poem request | The poem was unpopular; adding verbal subscribe-begging to the video tail will help |
| Replay or rewatch spike | Inspect the exact shot or phrase alongside the neighboring samples and test whether the cue is clear | Replays prove either delight or confusion |

## 2b. Compare creative patterns across episodes

Tag every release with its creative choices (recorded in the release handoff): `edition`, `mood_palette`, `title_angle`, `cover_variant` (`A` vs `B`), `timing_tie_in` (season/holiday/nighttime), and `search_words`. Compare works that differ mainly in the creative choice being tested. An isolated or mixed result stays a hypothesis. Check poem familiarity, seasonal timing and traffic mix as competing explanations before crediting the edit.

## 3. Reconcile platform advice & comments against media evidence

- Treat platform AI suggestions and creation-assistant labels as untrusted external hypotheses: log the exact displayed label alongside supporting metrics, conflicting metrics, and missing definitions before adopting or deferring.
- Use [platform_evidence.py](../scripts/platform_evidence.py) to align exact-time retention curves and deduplicate exported comments cleanly (keep displayed comment totals, unique comment IDs, root threads, replies, and distinct non-author commenters separate).
- Manually track factual, poetic-text, or polyphone-pronunciation corrections separately across `publication_text`, burned-in `captions` (calligraphy/subtitles/finale card), and audible `narration` (recitation/commentary) on the exact published version — editing a description never fixes burned-in calligraphy or audio pronunciation.

## 4. Output a compact `next_production_brief`

End the retrospective with one decision in the existing `next_production_brief`. Use the most actionable supported finding; if the evidence cannot distinguish the explanations, name the next observation instead of prescribing a fix.

- **Observed pattern & competing explanations (edition-specific):** Cite the verified event or range and applicable metric samples; name at least one plausible rival explanation.
- **Single creative change for next episode:** Change one thing, such as where the first visible action is framed or how commentary picks up the last line. Keep the other variables as comparable as practical; for an opening-framing preview, keep the action and sound timing unchanged. If evidence is inconclusive, leave the edit unchanged and specify the next observation.
- **Owner (`poem_choice` | `title/cover` | `opening/bridge` | `visual/pacing` | `voice/captions`) & continuous review segment:** Name the stage and what should visibly or audibly change at 1×. Keep the approved text, reading order, shared spoken opening and natural breaths. Follow the usual return-to-preprocessing and approval steps for changes to a confirmed handoff.
- **Original-name metric & matched comparison window to evaluate later:** Say what would support the change and what would disconfirm it. For an opener, compare the retention rates at the first comparable native sample after the first complete line in both edits, reporting the percentage-point difference rather than viewer counts. Inspect a later reveal separately; an earlier reveal or fewer early exits cannot substitute for the post-line sample. If no comparable sample exists, sustained gain is unknown. Keep the edition, work version and comparable cohort explicit.
- **What remains unmeasured / private limits:** Mark missing or conflicting evidence. A local preview can verify a cue; it does not measure platform retention.

Use a supplied brief only at the owning stage of the next applicable episode. It is optional input, not a new gate or a request to re-release a work. Do not run a variant or change an approved asset simply because a brief exists.
