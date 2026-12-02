# Writing the appreciation narration

Preprocessing and production use the same finished Chinese voice script. Write the complete poem in order as `role: poem`, followed by the words the narrator will actually speak as `role: narration`. Finish the editorial read-through before fixing the shot list or generating stills. A standalone production does the same work before voice synthesis.

## From the poem to the spoken reading

- **Open inside the concrete stakes of the poem.** Name the poet, place the listener in time and location, and explain the occasion or predicament that gives these lines their weight. Use the year and biographical turning point when established. If the date or occasion is uncertain, give the defensible period and distinguish what the speaker experiences in the poem from what is known about the writer.
- **Express the poem's complete poetic conception (*意境*) concretely — never stop at abstract mood labels.** Do not gloss a couplet with hollow labels such as “写出了孤寂/旷达/思乡/春意盎然” or skip straight from one line to a vague moral. Put the listener physically inside every movement of the poem:
  - **Sensory world (*景*):** Name the exact light, color contrast, temperature, weather, distance, sound, silence, or physical gesture the poem puts in front of the eye and ear.
  - **Spatial & rhythmic architecture (*境*):** Trace how the perspective moves (near ↔ far, stillness ↔ motion, narrow courtyard ↔ boundless sky, bright crowd ↔ dim lamp, past splendor ↔ present solitude) and how each word choice, verb, sound, or allusion builds that atmosphere.
  - **Human weight and unspoken resonance (*情*与*留白*).** Show what changes for the person in the scene. Where a turn in the poem suggests a familiar human situation, let the listener recognize it through a particular word or gesture. In 《游园不值》 the visitor can only guess why the gate stays closed. A narrator might say, “门里一直没人应，他却猜，也许是主人心疼那一地青苔。这个‘应’字，是站在门外的人替门里的人想。” The uncertainty in “应” leaves room for that generous reading.
- **Cover every movement and turning point completely.** Walk through the poem in order (`起 → 承 → 转 → 合` or upper stanza *上片* → pivot *过片* → lower stanza *下片*) without rushing the middle or closing imagery. For each movement, pick a specific word, image, sound, action, allusion, or change of address, let the listener see and hear it first, then show what it unlocks in the overall *意境*. Make the transition into the next movement audible. A plain paraphrase can orient the listener, but the appreciation earns its place by revealing concrete texture and emotional depth that paraphrase alone leaves flat.
- **Speak warmly and specifically, with room to go deep.** Talk as one thoughtful reader telling another what they actually saw and heard inside the poem. Bring in biography only where it sharpens a specific image or line. Let the closing sentences circle back to an opening image or phrase whose meaning has deepened over the poem, gathering the whole *意境* into one lingering picture. Do **not** cut concrete imagery short out of fear of length: for a rich *lüshi*, *ci*, or narrative poem, give every scene and emotional turn full expression — production automatically adapts the narration speaking rate (`3.30` up to `3.55–3.75 Hanzi/s` for longer commentary) so fuller appreciation stays crisp and engaging rather than dragging. The [channel phrase list](../config/brand-tokens.json) still blocks presenter transitions, exam jargon, stock sentiment, and clickbait.

Compare a thin summary with a concrete, *意境*-complete reading:
- **Too abstract (avoid):** “这首诗写了诗人拜访友人没遇见，却在墙头看见红杏，表现了关不住的春意和惊喜。”
- **Concrete & full *意境* (target):** “你先看门外那片安静。早春微湿的石径上铺着青苔，诗人轻轻一扣柴门，怕木声太重惊了这方清静，可门里半天没有回响。他连园主的面都没见着，却先替人家找了个温柔的台阶——大概是主人怜惜青苔，才不肯轻启门扉。就在他停手微愣、目光顺着灰白院墙往上抬的那一刻，一枝鲜亮的红杏正探出墙头，在微凉的晨光里一下子把整幅画点活了。他始终没有跨进门去，却从这一枝伸出来的春色里，听见了满园都关不住的生机。” Notice how the listener sees the damp moss, hears the soft knock and long silence, feels the gentle turn of mind in “应怜”, and witnesses the bright apricot branch lighting up the wall.

## Review before storyboarding or recording

Read the narration aloud in running order with the poem and the storyboard notes covered. Check the opening facts, whether every movement renders concrete sensory imagery and the full *意境* (rather than bare paraphrase or hollow mood tags), which specific words support each reading, how transitions link movements, and what the ending gathers back. If a passage has only a translation, a topic label, a general sentiment, or visual detail trapped inside the shot notes instead of spoken aloud, revise its spoken sentences here. Choose cuts from that read-through. Carry each discussion into its shot, visible detail, and production pinned-verse overlay.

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
