# Writing the appreciation narration

Preprocessing and production use the same finished Chinese voice script. Write the complete poem in order as `role: poem`, followed by the words the narrator will actually speak as `role: narration`. Finish the editorial read-through before fixing the shot list or generating stills. A standalone production does the same work before voice synthesis.

## From the poem to the spoken reading

- Open the first narration sentence inside the circumstances of the poem. Name the poet, place the listener in time and explain the occasion or predicament that gives these lines their stakes. Use the year and biographical turning point when established. If the date or occasion is uncertain, give the defensible period and distinguish what the speaker experiences in the poem from what is known about the writer.
- Follow the poem through its major movements. For each, choose a word, image, sound, action, allusion or change of address. Let the listener experience it, then explain what that choice lets them hear or understand. Make the link to the next movement audible. A translation can orient the listener. The reading earns its place by explaining something the translation leaves open.
- Speak as one person telling another what they noticed. Bring in biography where it changes the reading of a particular line. Let the ending return to an image or phrase whose meaning has changed over the course of the poem. Use the depth the poem calls for. Lines can be discussed together, a short lyric can stay concise, and a ci with several turns may need room for each one. The [channel phrase list](../config/brand-tokens.json) covers presenter transitions, exam jargon, stock sentiment and clickbait.

For example, “诗人访园未遇，却见到了春色” retells the event. A close reading might say “你听这个‘应’字。门里一直没有人答，他连园主的面都没见着，怜惜青苔是他替人家想的理由。等到那枝红杏伸出墙来，他还是没进园，却已经敢说里面春色满园了。” The listener can now hear the distance between the opening guess and the confidence of the final lines.

## Review before storyboarding or recording

Read the narration aloud in running order with the poem and the storyboard notes covered. Check the opening facts, where each change of image or feeling happens, which words support the interpretation and what the ending brings back. If a passage has only a translation, a topic label, a general sentiment or an explanation confined to the shot notes, revise its spoken sentences here. Choose cuts from that read-through. Carry each discussion into its shot, visible detail and production pinned-verse overlay.

Record this read-through in `appreciation_review` in the appreciation edit manifest. The script author fills it from the finished narration. The creator sees the complete prose in `分镜说明.md`.

- `opening.who`, `when` and `why` are verbatim excerpts from the first spoken narration sentence. They identify the author, the supported time and the occasion.
- Each `passages` entry groups the exact source `verse` for a meaningful movement, names the narration `beat`, and quotes a `reading` from that beat that explains the effect. List the source groups in poem order so they cover the complete recitation. Several groups may use the same beat. A bridge and a reading can share a beat or a recording segment. The spoken commentary may revisit an earlier line.

For an opening sentence of “南宋的叶绍翁把一次访园未遇写进了诗里。” and the reading above in beat 3, the existing appreciation edit list would carry this object.

```json
{
  "appreciation_review": {
    "opening": {"who": "叶绍翁", "when": "南宋", "why": "一次访园未遇"},
    "passages": [
      {"verse": "应怜屐齿印苍苔，小扣柴扉久不开。", "beat": 3, "reading": "怜惜青苔是他替人家想的理由"},
      {"verse": "春色满园关不住，一枝红杏出墙来。", "beat": 3, "reading": "他还是没进园，却已经敢说里面春色满园了"}
    ]
  }
}
```

Preprocessing `plan` and the production command below run the [same script check](../scripts/appreciation.py). It checks edition order, channel wording, quoted opening and reading evidence, and coverage against the recited text. The editor judges historical accuracy, depth and how the prose sounds. Word counts, shot counts and running time do not establish those qualities.

```text
python poetry-video-production/scripts/check_consistency.py appreciation <appreciation-voice-plan.json> --manifest <appreciation-edit.json>
```

## Using a confirmed storyboard

Start the production voice plan from the approved voice plan in the local preprocessing workspace or transcribe the **赏析旁白** blocks of the delivered `分镜说明.md` by beat. Run the command above before recording, pointing the local production manifest's `preprocess_handoff` to the verified receipt when the package is elsewhere. The command and the master builder read the review excerpts from the delivered appreciation edit list and compare the current narration with the approved words in beat order. Breathing splits and pronunciation fields can be adjusted while preserving the spoken copy.

For an earlier package, add any missing review excerpts to the local production manifest using its approved prose. If the prose meets the shared standard, use it as written. If there is a specific omission or factual correction, identify the affected verse, spoken passage and shots. Revise the local preprocessing sources and show the changed preview under the existing confirmation workflow.
