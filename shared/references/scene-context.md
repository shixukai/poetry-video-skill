# Scene research and viewpoint

Applies to poems, lyrics and prose in both editions, including a remake, a new cover setting or an extra shot. Research **before** selecting a location, composing the hook, sketching a set, casting a role or reusing pictures. No additional creator sign-off is needed for routine research.

## Read before designing

1. Read the entire chosen edition including title, subtitle, preface, notes, stanza or paragraph turns and ending. Resolve text variants that change the image. Read a reliable annotation or scholarly edition in context. Check an authoritative biography, primary account, local gazetteer, museum object or architectural source when the design depends on it. Inspect sources directly. Never infer a site from a search snippet, stock image, another episode or a title alone.
2. Identify the author, speaker, addressee and people portrayed separately. Account for genre, assumed voices, reported events, travel, exile, separation, social position, occasion and what a person can do or see. Separate composition date and place from the story's date, place and season. For prose follow changes of observer, route, quoted speech and narrative order. Do not dress a narrator as the author by default.
3. Record the literal evidence, independently supported context and the chosen interpretation separately. Identify source title, exact page, section or working URL, and the claim each supports. Check disputed or visually decisive assertions with independent evidence. State competing readings and their limits. When evidence runs out, preserve uncertainty and frame only supported relationships. A place name or a word such as 楼 supplies no address, ownership, use, floor count or skyline by itself. Identify a building as a residence, palace, guard post or prison only when warranted.
4. For each setting decide what is present, remembered, imagined, narrated, dreamed, metaphorical or allusive. A distant homeland, historical event or absent person must not slide into the present view. Separate an actual cutaway to another time or place with its own scene ID and a legible transition. Explain a figurative gesture staged on the present set as an invention. A metaphor alone cannot establish a literal prop, action or biographical incident.
5. Derive one **visible relationship** from the work that makes the opening worth watching. Specify viewpoint, horizon, threshold, distances, what interrupts the eye, which light or gesture changes on the line, and what stays unseen. Test the image with the sound off. If it fits any poem of that period unchanged, revise it. Earn scale from the writing. Never add a street, crowd, palace, landscape or spectacle just to fill space. A reference image establishes style only. Check plausible period, region, building function, materials, costume, season, flora and access before using its content.

## Before the first storyboard

Record the complete original in the recitation plan (`role: poem` also covers prose). For a new visual episode, `init` sets `scene_context_required`. On a remake or a revision inventing a new setting, set it to true in the working copy, including old projects. Store `scene_context` at the top level of `continuity_bible.json`. Write creator notes in Chinese. Use the form below as an example, never as a reusable biography or location. Before design, `scenes`, `anchor` and the shot list can wait.

```json
{
  "scene_context": {
    "perspective": "词中人独自登楼。镜头随他的目光转向院内。",
    "background": "南唐亡后李煜归宋。由一国之主变为降臣，是理解他处境的一条线索。",
    "uncertainty": "写于亡国前后有不同说法。词中未交代西楼的用途和确址，也没有点明离愁的对象。",
    "reading": "取亡国后怀远的读法。越登高，眼前可见的天地反而越小。",
    "sources": [
      {"kind": "text", "source": "香港教育局《积学与涵泳》选篇四十二〈相见欢〉", "locator": "https://www.edb.gov.hk/attachment/tc/curriculum-development/kla/chi-edu/resources/secondary-edu/lang/chi_chapter/P042.pdf", "scope": "原词、背景资料与注释。系年有争议，锁有笼罩之意。"},
      {"kind": "context", "source": "《宋史》", "locator": "卷四百七十八，南唐李氏", "scope": "可核李煜降宋后的处境，无法据此确定词中的楼址。"}
    ],
    "settings": {
      "west": {
        "quote": "寂寞梧桐深院锁清秋",
        "plane": "present",
        "place": "从楼上看深院，只取栏边、院墙和一株梧桐。",
        "view": "仰看时一钩月悬在空处。读到锁，视线从树冠落到围合的墙角。",
        "exclude": "江南留给思念。画外不补街市，院里不添铁锁或看守。",
        "anchor": "walled courtyard",
        "avoid": ["住宅楼", "residential tower", "sea of rooftops"]
      }
    }
  }
}
```

Run `python scripts/preprocess.py context <episode>` from preprocessing before writing any shots. This checks the brief and original without requiring completed shots, images or audio. Resolve issues in the research first. Keep evidence out of the spoken title, poem and screen text. Write an accurate, natural appreciation if the background matters there.

## From the brief to the actual image

- Match every `settings` key to a `scenes` key, including any establishing or cover-only set. Use a contiguous `quote` from the recited original and a `plane` of `present`, `memory`, `imagined`, `dream`, `allusion`, `metaphor` or `narrated`. Explain creative choices in `view`. Copy a concrete visible phrase from that scene's English `lock` or `spatial_map` to `anchor`. Scope optional `avoid` phrases to the particular setting and the languages used in positive prompts. Keep exclusions out of generation text. Check the actual prompts for synonyms too.
- `plan`, image jobs, scene masters and the production inputs recheck the binding. A fresh production spec uses `scene_context_required: true` and `scene_context_voice_plan` relative to the spec if the preprocessing config is absent. Use the shared template and run `check_consistency.py continuity-lint` before generating. The checks verify structure, quotes, concrete anchors and literal conflicts. They cannot establish source reliability, architectural identity or visual truth.
- Read **创作背景与场景依据** in both creator previews. Recheck the setting at both endpoints, during motion and after lettering or cropping. If the picture suggests a different place, correct the source and its dependent views before presenting a new preview.
- For a verified import, carry the signed manuscript's reading through production. An old unmodified package need not be rewritten. If the note is absent, reconstruct the evidence locally before planning motion. Existing cover crops may keep their approval. For a new visual setting or any conflict, return to preprocessing on a local copy. Do not silently invent new scenery during animation.

### Can the place be read?

Test a key setting **before using it as a reference**. Show just the image at phone width, without the title, prompt, location label, caption or comparison board. Ask what kind of place it looks like and what could move through it. Get an unbriefed reading when available. Otherwise make a critical image-only inspection and identify it as your own, never as an independent viewing.

Then compare with the sources and the blocking. What visible clue rules out the nearest plausible wrong place? Can the people or objects fit, move and see what the passage requires? A convincing texture or a well-placed landmark cannot fix the wrong function or scale. If the poem leaves the exact site open, judge only the relationship it establishes; never invent a grander structure to make it easier to name.

For a researched master, record the first reading, distinguishing clue and scale evidence together in `setting_observation`. Set `setting_read` to `supported` only when those cues are visible and consistent with the research. Use `mismatch` for a wrong reading, `unclear` for a missing necessary cue, and leave an unseen image `pending`. Stop dependent work, revise the viewpoint or set, and look again. The [scene-master check](../../poetry-video-preprocessing/references/workflow.md#scene-masters) validates the recorded decision and its inputs, not the truth of the description.
