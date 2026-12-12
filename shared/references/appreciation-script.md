# Writing the appreciation narration

Preprocessing and production use the same finished Chinese script. Plan the opening for both editions, then the complete text in order as `role: poem`. Only 赏析版 continues with `role: narration` after the full reading. Finish the read-through before choosing shots, drawing or synthesizing.

## Spoken opening

For **every poem, ci and prose work**, start both editions with one soft title and author credit. Use the same reciter for the credit and the entire text. Give the name one breath, then begin at the very first word and read through in order. A famous line belongs at its original position. Never preview it in speech, subtitles or a separate shot, even if it is the first line.

For 《相见欢》 say “《相见欢》，李煜。” Pause, then read “无言独上西楼，月如钩。” Leave “剪不断，理还乱，是离愁。” for the lower stanza.

- **Plan.** In each [edit](../assets/episode-template.json) set `work_form` to `poem`, `ci` or `prose`, `opening_quote` to JSON `null` and `voice_offset_s` to `0`. Begin [both voice plans](../assets/voice-plan-template.json) on beat 1 with `credit` followed by the first `poem` segment. Only `poem` supplies the original text, verse translation, coverage and closing card. The first commentary sentence in `appreciation_review.opening` follows the entire reading.
- **Stage.** Start speaking over the first [moving image](art-bible.md#opening-shot). Use a single beat 1 overlay. Show the title and attribution as the reciter speaks, including the dynasty on screen only. Hold the verse lettering and translation until the first word of the text. In `cut_reason` describe what carries the viewer into that line. Keep movement and music continuous, with no presenter introduction or blank title card.
- **Check.** Caption the credit and original separately. Listen from frame zero through the first complete line in both edits. When revising an old excerpt opening, remove its segment, shot, captions and overlay together. Reindex the beats, shots, commentary references and timings in both edits. Recheck the first image and regenerate both previews. Preserve approved legacy readings without `opening_quote` until an opening revision is requested.

## Plan the emotional through-line

Read the whole work first. Apply the [research and viewpoint guidance](scene-context.md#read-before-designing) to the claims in the script. Reserve the visual setup for storyboarding. Work out what changes for the speaker, or for the viewer in a landscape poem. Pick one feeling the listener can follow through its changes. Allow surprise, conflicting feelings and a quiet unresolved ending when the writing calls for them.

In the appreciation edit only, sketch `appreciation_review.focus` in Chinese. Record the feeling in this situation (`emotion`), a question the text raises (`question`), the progression from the first image through the turn (`progression`), and the exact word or short phrase worth lingering on (`phrase`). Imagine the closing picture. The question guides the writer. It need not be asked aloud or shown on screen. Keep the existing `recitation_arc` about the action and viewpoint of the shared reading.

### Choose the depth before writing

Choose one `focus.tier` for the **whole 赏析版**. The two delivered editions stay the same. The creator's brief takes precedence. These are flexible editing targets, independent of the voice engine's pace settings.

| Tier | Planned length | Editorial choice |
| --- | --- | --- |
| `light` · 轻赏析 | 60–90 s | A short work with one discovery. Connect the other lines in a sentence or two. |
| `standard` · 常规赏析 (default) | 2–3 min | Let the listener follow one change in feeling. Spend the most time where the central word or gesture changes the scene. |
| `deep` · 深度赏析 | 3–5 min | A change of time, addressee or perspective needs context. Bring each detail back to the same question. |
| `extended` · 长篇精品 | Over 5 min | A long reading or several necessary narrative turns need space. Keep a single thread across them. |

Reserve the title and author, full reading, breaths, handoff and closing card first. Use the [voice plan](../assets/voice-plan-template.json) and [cadence settings](../../poetry-video-production/references/script-and-voice.md) to budget the time left for commentary. Move to a longer cut if the poem and its essential turn need it. A finished reading between ranges can stand. Never pad a short draft, cut verse or push delivery faster to hit a target.

## From the poem to the spoken reading

- **Enter the scene as soon as commentary begins.** Use the silence after a knock, a hand still holding a cup, or a question earned by what we just saw. Cut a year, place or biography detail if removing it leaves the listener's understanding unchanged. Keep full historical evidence in the research notes. Distinguish the speaker from the author and interpretation from documented events.
- **Give the lines different amounts of time.** Let a brief spoken connection carry adjacent lines that do the same work. Preserve the middle, reversals and ending. Linger over one or two words, the particular sound, distance or gesture they create, and what the person in that scene now feels or understands. In a light reading one discovery can connect the entire work. In a deep reading each added passage should change how we hear that same discovery.
- **Speak to one listener.** Use natural Mandarin, concrete verbs and varied sentence lengths. Remove serial paraphrases, lists of techniques, repeated emotion labels and sentences that merely describe the animation. Give enough sensory detail for the listener to follow with eyes closed. End on a particular image, sound or action that answers or deepens the opening question. Leave the final silence intact.
- **Read it through without the shot notes.** Can the listener say what changed, which words made the difference and what stayed with them? Check the [phrase list](../config/brand-tokens.json), historical claims, uncertainties and transitions. If long, first remove background detours, repeated explanations and the summary after the closing image.

## Review before storyboarding or recording

Complete the same `appreciation_review` after the read-through. Keep editorial labels out of the voice track, subtitles and final card.

- Set `focus.landing` to the closing words of the final spoken image. Add `focus.keyframe` only when designing the shots.
- With a focus and a spoken title and author, `opening.scene` can quote a concrete situation from the **first commentary sentence**. For a context-led opening, use the existing `opening.who`, `when` and `why` excerpts from that sentence. Supply only verifiable dates or periods. Older reviews retain this three-part check.
- Group the full original text in order in `passages[].verse`. Each group names the narration `beat` and quotes a verbatim `reading` after the first sentence explaining its contribution. A short bridge counts. Several groups can share a beat. Keep the focal phrase together in a single group. The spoken interpretation can return to earlier words.

For example, in 《游园不值》 the long wait and the surprise belong to one story. A light reading after the complete poem could sound like this.

> 柴门一直没开，叶绍翁怎么知道园子里满是春色？你听，轻轻一敲，门里久久没人应。他还替主人想了个缘故，兴许是心疼那一地青苔，怕人踩坏了。
>
> 等了这么久，他一抬头，看见一枝红杏探出墙头。再读这个“出”字。原先他等着有人从门里出来。门还关着，出来迎他的，倒是春天。

The two paragraphs are beats 3 and 4 here. The shot key is illustrative.

```json
{
  "appreciation_review": {
    "focus": {
      "tier": "light",
      "emotion": "久候落空之后的意外欢喜",
      "question": "连园门都没进去，怎么就看见了满园春色？",
      "progression": "轻叩柴扉，等不到人，抬眼却等来一枝红杏。",
      "phrase": "出",
      "landing": "门还关着，出来迎他的，倒是春天。",
      "keyframe": "apricot_over_wall"
    },
    "opening": {"scene": "柴门一直没开"},
    "passages": [
      {"verse": "应怜屐齿印苍苔，小扣柴扉久不开。", "beat": 3, "reading": "他还替主人想了个缘故"},
      {"verse": "春色满园关不住，一枝红杏出墙来。", "beat": 4, "reading": "原先他等着有人从门里出来。门还关着，出来迎他的，倒是春天。"}
    ]
  }
}
```

For new scripts run the [shared check](../scripts/appreciation.py) before drawing. Omit `--require-focus` when importing an approved storyboard or checking a legacy script. The check verifies spoken order, source coverage, quoted evidence and channel wording. Judge literary quality by ear.

```text
python poetry-video-production/scripts/check_consistency.py appreciation <appreciation-voice-plan.json> --manifest <appreciation-edit.json> --require-focus
```

The script check and preprocessing `plan` report `appreciation_timing` for focused scripts. The estimate applies the configured segment rates to Hanzi counts, including the credit and any narration pace overrides. It treats internal pauses as part of the rate, adds the voice offset and gaps between segments, then 0.55 s and the configured finale hold. `fit` is advisory. After synthesis use `--plan-clips` and its `total_dur_s` for timing. Report the encoded duration separately.

## Carry the thread into the shots

Make the [opening action](art-bible.md#opening-shot) visible in the first two seconds. By five seconds the audience should sense a specific situation even on mute. Save later discoveries for their own lines. Across the full reading, let each cut follow a change in action, gaze, space or sound. Mark the change in `cut_reason`. Replace consecutive lookalike vistas or gazes with a revealing detail, what caused it or the response.

In the commentary, choose the shot where the focal reading becomes visible. Set `focus.keyframe` to that shot's key on the beat discussing `focus.phrase`. Pair a verbatim narration `storyboard.text_cue` with `storyboard.visual_evidence` describing the change we see. For the example, let the viewer wait facing the closed door during the poem. On the later commentary about “出”, a fresh side angle can show the tip of the branch reaching past the wall toward the visitor. A change in distance or light can carry the turn in a landscape without adding a person. After the turn let a reaction or the environment settle in living motion. When appropriate, echo the opener from a changed viewpoint before the full-text card.

Check the shared reading muted, then the transition into commentary with sound. Does the focal shot add something the words leave for the eye? Does the closing image carry the last spoken words? Keep the discussed passage pinned during commentary.

## Using a confirmed storyboard

Use the approved voice plan in the local preprocessing workspace or transcribe the **轻声报篇名和作者**, **朗诵** and **赏析旁白** blocks actually present in `分镜说明.md` by beat. Keep the approved opening in both edits. Run the command above without `--require-focus` before recording, pointing `preprocess_handoff` to the verified receipt when the package is elsewhere. The command and builder compare the current narration with the approved words in beat order. Breathing splits and pronunciation fields can be adjusted while preserving the spoken copy.

For an earlier package, add any missing review excerpts to the local production manifest using its approved prose. If the prose meets the shared standard, use it as written. If there is a specific omission or factual correction, identify the affected verse, spoken passage and shots. Revise the local preprocessing sources and show the changed preview under the existing confirmation workflow.
