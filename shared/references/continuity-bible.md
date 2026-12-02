# Continuity Bible — Props, Vehicles, Costume, Sets Across Cuts

Command examples use the repository root as their working directory.

A cut may change the **camera**, never the **world**. If the boat changes shape, the staff jumps hands, the cape disappears, the mountains behind the poet rearrange, or the afternoon turns into dusk between two shots of the same moment, the shot is a reject — same severity as face drift.

## Why things drift (and what fixes each cause)

| Cause | Symptom | Fix in this pipeline |
| --- | --- | --- |
| Each keyframe prompt is written by hand; wording varies ("a boat" / "a wooden skiff") | vehicle/prop changes type, color, size | Items are declared **by id**; the bible's lock text is pasted **byte-identical** into every shot |
| An object is only mentioned in some shots | hat / cape / staff vanishes in the next shot | `persistent` + `owner`: worn and carried items are auto-added whenever the owner is in frame |
| Only the style anchor and character sheet are referenced | the same set is reinvented for every angle | Approved **scene master** attached to every coverage shot; `derive: true` re-frames the master itself |
| Objects have no visual reference at all | prop shape/material drifts even with identical text | One approved **object sheet** (`item_sheet`) attached to every shot that shows a recurring object |
| Object sheet shows an empty boat/carriage and shots never declare occupants | **ghost vehicle** — a boat or carriage glides along with nobody aboard | Declare `"occupants"` (crew/operator + passenger) on `kind: "vehicle"` in `continuity_bible.json` (auto-injected into keyframes & I2V, enforced by `continuity-lint`); reserve empty decks for declared `vehicle_state: "moored_empty"` / `vehicle_scale: "pinpoint"` / `unmanned_allowed: true` |
| States change silently | time of day, weather, costume flip at a cut | Named `states`; any change needs `continuity_break` (lint fails otherwise) |
| I2V invents what the keyframe does not show | background morphs during pans/orbits, objects melt mid-clip | Continuity clause appended to the LTX prompt; motion confined to the framed set; cut-pair QA |
| Negative prompts are used to "forbid" variants | no effect — keyframes and LTX run at CFG 1.0 | `forbid` lists are enforced by the **lint** on shot text, not by negative prompts |

## Files (episode workspace, never the skill)

- `continuity_bible.json` — from [continuity-bible-template.json](../assets/continuity-bible-template.json): `characters` (lock + `states`), `items` (`kind`: prop / vehicle / creature / costume / set_dressing), `item_sheet`, `scenes` (set `lock`, `time_of_day`, `weather`, `light`, `palette`, `screen_direction`, `master`, `allowed_items`, `states`).
- `keyframes_spec.json` — from [keyframes-spec-template.json](../assets/keyframes-spec-template.json), `"continuity_bible": "continuity_bible.json"`, shots in **play order**.
- `continuity/item_sheet.jpg` — approved object turnaround sheet.
- `qa/continuity_qa.png`, `qa/continuity_cuts_qa.png`, `qa/continuity_clips_qa.json` — gate evidence.

## Dress for the passage

### Distinct facial identity and cast diversity (anti-clone)

Give different people distinct faces. The channel benchmarks define sculpting, proportion and shader craft. A creator may explicitly identify a character in an earlier work as the same person to portray again. Use the [returning character reference](#returning-characters) for that case. Specify concrete facial geometry in the character's `lock`.

1. **Age & build:** Exact age band and frame (e.g., slender 20-year-old youth, lean gaunt 58-year-old poet, warm sturdy 42-year-old official, petite 18-year-old maiden, poised 45-year-old noblewoman) — never default every poet to a 38-year-old stern bearded man.
2. **Skull & jaw silhouette:** Contrasting face shape (elongated gaunt face with narrow pointed chin, slender oval, fuller warm round cheeks, strong square jaw, high prominent cheekbones, delicate heart-shaped face).
3. **Brows & eyes:** Distinct brow arch/thickness and eye geometry (slender phoenix-tilted eyes, wide bright round eyes, gentle drooping outer corners, sharp slanted sword brows, thin arched willow-leaf brows, weathered heavy brows).
4. **Nose & lips:** Distinct bridge and profile (high aquiline bridge, straight slender bridge, petite gently upturned tip, broad warm rounded nose; composed thin lips vs. fuller warm smile).
5. **Facial hair & hairline:** Distinct per age and character (clean-shaven youth, wispy long scholar goatee, neat trimmed mustache-and-chin beard, full martial beard, frost-streaked temples, high hairline, soft side locks).
6. **Skin tone & life wear:** Varied natural matte tones (fair ivory, warm cream, light olive, sun-weathered frontier bronze) and age-appropriate stylized crease cues (smooth youthful vs. subtle eye-corner character lines on elders — still matte animated, never realistic pores).
7. **Recognizable identity.** For a newly cast person, compare the shape of the face, eyes, brows, nose and jaw with the channel model and the other people in the scene. For a returning person, compare these landmarks with the named earlier portrayal and record how age, lighting or performance changes their appearance.

| Archetype example | Distinct 7-axis facial geometry (all within Light Chaser 3D Guofeng style) |
| --- | --- |
| **Youthful romantic poet / young nobleman (20–26)** | Lean tapered oval face, clean-shaven jaw, bright lively upturned eyes, crisp arching brows, straight slender nose, fair warm ivory tone, agile `6.2`-head slender build |
| **Warm genial middle-aged literatus (38–48)** | Softer fuller oval face, kind slightly curved eyes with gentle outer corners, rounded warm cheeks, medium rounded nose bridge, sparse neat mustache & chin tuft, warm easy expression |
| **Gaunt weary exiled / elder poet (52–65)** | Narrow elongated face with sculpted high cheekbones and hollow lower cheeks, deep-set compassionate eyes with slightly downward-slanted brows, slender prominent aquiline nose, frost-streaked temples, long wispy silver-black beard, lean slightly stooped shoulders |
| **Heroic frontier general / chivalric knight (28–40)** | Strong angular cheekbones and square jaw, fierce slanted sword brows, focused bold eyes, high straight bridge, sun-weathered warm bronze skin, crisp short martial beard or clean-shaven jaw, broad shoulders (`5.9`-head sturdy build) |
| **Serene scholarly lady / literati woman (24–36)** | Refined slender oval face with delicate chin, long thin arched willow-leaf brows, calm luminous almond eyes, petite straight nose, gentle composed lips, translucent warm ivory skin (`5.6–6.0`-head graceful build) |
| **Vivacious festive maiden / young dancer (16–22)** | Soft heart-shaped face with youthful fullness, large sparkling rounded eyes, softly arched brows, small delicate nose, bright expressive smile (`5.3–5.6`-head lively build) |
| **Dignified mature noblewoman / elder matron (42–58)** | Balanced mature oval face with serene poise, steady warm eyes with subtle stylized laughter lines, refined bridge, calm maternal dignity |
| **Weathered boatman / mountain elder (50–65+)** | Broad sun-tanned warm face, thick expressive bushy brows, crinkled laughing/squinting eyes, broader rounded nose, stubby grey-white beard or hearty weathered chin |

### Returning characters

When the creator names the same person in an earlier work, inspect recognizable source frames. A quiet three-quarter view often identifies the person. A profile or a moment from the finished film can clarify a silhouette or show how the lids and mouth move. Record the episode and shot or timecode, and stage the original frame or a readable native face crop under the local episode's `refs/`.

Set `characters.<id>.identity_reference` for that person. For a request about another character's elegance, materials or acting, describe the particular quality to borrow in `design_note`, `lock` or the outfit state. The source character's facial identity stays with its own casting.

```json
{
  "source_episode": "《如梦令·常记溪亭日暮》",
  "source_shots": ["s02", "s13", "朗诵版 00:07.5"],
  "images": ["refs/prior_three_quarter.png", "refs/prior_front.png"],
  "carry_over": "Small rounded nose tip, soft chin and brown irises enclosed by curved lids.",
  "shift": "Mature cheek planes and a quieter gaze in the window light."
}
```

`source_episode`, `source_shots` and `images` identify the source. Use `carry_over` and `shift` when naming a particular feature or change helps. The current episode's state supplies its clothing, hair and props. The prior face leads the turnaround job. Scene images use the resulting current cast sheet.

### Choose dynasty garments, textiles and status from the passage

**Never default characters to generic peasant/farmer attire (农夫/农妇 — drab grey-brown coarse hemp tunics, burlap wraps, unadorned peasant buns, or straw hats).** Reserve rustic field clothes strictly for people whose occupation in the poem or commentary is genuinely agricultural labor, fishing, woodcutting, ferrying, or rural poverty. A riverside, autumn wind, mountain path, courtyard, exile, nostalgia, or melancholic mood is NOT evidence of peasant status — a demoted Tang official is still a Tang official, a Song noblewoman in solitude still wears Song silk and proper hairpins, and a Chang'an musician still carries her urban craft and taste.

In the creator-facing `design_note`, quote the words that identify the person or the occasion. When the work leaves their occupation open, label your casting as an interpretation and name the visible detail that carries it. In 《蜀道难》, “问君西游何时还” gives the direction of travel and a relationship. A manuscript case can make this episode’s choice of a traveling scholar legible. The addressee's historical identity remains open. Apply the same distinction to women, including anonymous speakers. Let the work and the scene determine whether someone dresses for fieldwork, a journey, a performance or a private visit.

Design every cast member's appearance, clothing, hairstyle, headwear, and ornaments directly from **four cues in the poem and appreciation script**:

1. **Dynasty & era:** Match historical cuts and proportions (e.g., High/Mid/Late Tang round-collar *yuanlingpao* & *futou*, high-waisted *qixiong* / *qiyao* *ruqun* & flowing *pibo* shawl; Song *lanshan* / *zhiduo* / *daopao* & *dongpojin* / *fujin* caps, long slender *beizi* & pleated *baidiequn*; Wei-Jin wide robes; Han *quju* / *zhiju*).
2. **Social identity & occupation:** Declare `"role"` (English dynasty + social identity) and `"design_note"` (Chinese creator-facing rationale, rendered into `分镜说明.md` under `## 人物造型与服饰设定` before any image is generated) on every character in `continuity_bible.json`.
3. **Occasion & life stage:** Differentiate court audience, banquet, Lantern Festival, travel/exile, study, boudoir/garden, temple/seclusion, and frontier military watch — plus youth vs prime vs elder.
4. **Textiles, silhouette, headwear & ornaments:** Specify fabric grade (fine dyed silk, damask, brocade trim, gauze, wool/felt travel cloak, lacquered leather armor — vs coarse linen ONLY for manual labor), color harmony, waist fastening (leather/jade/gilded belt, silk ribbon, jade pendant, purse/fan/sword), and complete head styling (coiffure, *futou* / *jin* / *guan* / *zanhua* / gold, silver, pearl, jade, or tortoiseshell hairpins, combs, ear drops). Keep hands, playing sleeves, and sightlines clear; consult dated artifacts or period paintings when a distinctive form is uncertain.

| Poem / commentary archetype | Garment cut, layers & textiles | Headwear, coiffure & ornaments |
| --- | --- | --- |
| **Court / local official** (e.g. 江州司马、朝臣) | Dynasty-accurate round-collar *yuanlingpao* (Tang: scarlet/crimson/blue-green by rank; Song: long *gongfu* or *lanshan* over inner robe), crisp pleated hem, fine matte silk or woven damask | *Futou* (soft-winged Tang or straight-winged Song) or scholar *jin*; leather/jade/gilded official belt (*diexie* / *gedai*), fish-tally pouch or waist jade |
| **Literatus / scholar / traveling poet** | Layered *daopao* / *zhiduo* / wide-sleeved *shenyi* in refined mineral hues (celadon, indigo, moon-white, ink-teal, warm ochre), fine dyed silk or combed cotton-silk; felt/silk travel cloak (*dapeng* / *hechang*) in cold/rain | Neat topknot with *dongpojin*, *fujin*, *wushamao*, or jade/horn hairpin (*fazan*); silk waist sash with jade pendant, folding fan, scroll, or wine gourd (never default burlap) |
| **Noblewoman / palace or literati lady** (e.g. 李清照、闺阁/贵妇) | High-waisted Tang *ruqun* with translucent *pibo* shawl, or Song layered *beizi* over patterned *moxiong* and pleated silk skirt; soft woven silk/gauze with embroidered collar/cuff borders | Period-specific bun (Tang high *jiji* / *duomaji* / *shuanghuan*; Song *gaoji* / crown comb), pearl, jade, gold or silver hairpins, floral ornaments (*zanhua*), delicate ear drops, silk ribbon |
| **Musician / courtesan / festive maiden** (e.g. 琵琶女、元夕游女) | Expressive dyed silk stage or festival attire (cinnabar red, apricot, kingfisher blue, ivory brocade trim); on quieter river/later-life passages, refined faded silk with clear playing sleeves rather than peasant rags | Signature silver/gold comb (*yinbi*), *buyao* / butterfly or willow-blossom ornaments (*xue-liu*), neat braided/coiled bun with a smaller silver or jade pin when off-stage |
| **Young nobleman / chivalric knight** (游侠、少年公子) | Fitted narrow-sleeved riding robe (*quelingpao* / *hufu*), contrasting embroidered collar/cuffs, brocade sash, riding boots | Jade or silver crown (*shufaguan*), braided hair ribbon, gilded belt clasp, sword/dagger with lacquered scabbard |
| **Frontier general / soldier** (边塞将士) | Lacquered lamellar armor (*mingguangjia* / *buyanjia*) over dyed battle tunic, layered shoulder guards, leather/silk war cloak | Period helmet (*doumou*) or tied battle headscarf/crown, armored waist belt, bowcase/quiver/spear/blade |
| **Daoist / Buddhist monastic / mountain hermit** | Clean crane-robe (*hechang*) / *daopao* with contrasting dark edge trim, or *jiasha* / monk robe — serene and neat, not dirty rags | Lotus crown (*lianhuaguan*), wood/jade hairpin, or clean tonsured head;拂尘, prayer beads, or lacquer qin |
| **Actual rural worker** (农夫、渔翁、艄公、樵夫 — **ONLY when poem/script depicts rural labor**) | Practical short jacket (*duanhe*), coarse linen/hemp tunic, rolled cuffs, straw rain cape (*suoyi*) / woven bamboo hat (*douli*) when working in fields, boats, or rain | Simple cloth head-wrap, woven bamboo hat, or neat village bun with dyed cloth ribbon / wood pin / wildflower |

### Differentiate men's and women's period footwear

Never put male and female characters in the same generic plain black cloth shoes. Lock exact gender-, dynasty-, and role-appropriate footwear on every cast sheet while strictly preserving a thin, continuous stitched cloth or low leather sole (zero wooden clogs, geta, or raised wooden teeth; keep natural healthy proportions — never bound feet):

| Gender & role | Period footwear silhouette, textile & color |
| --- | --- |
| **Men — scholar / literatus / quiet travel** | Black, deep-indigo, or slate stitched cloth *lü* / square-toe (*fangtou*) or gently upturned cloud-toe (*qiaotou*) cloth shoes with crisp cotton-cloth binding and continuous thin stitched sole |
| **Men — court official / imperial audience** | Black satin or matte soft-shaft court boots (*wupíxué* / *liuhéxué*) paired with round-collar *yuanlingpao* / *gongfu*, smooth continuous low sole |
| **Men — frontier general / young nobleman / rider** | Fitted dark-brown or black leather riding boots with stitched cuff trim and continuous low leather sole |
| **Men — monastic / actual rural worker** | Grey-indigo monastic cloth shoes (*sengxie* / *shifangxie*) or practical flat woven hemp/cloth work shoes (only when poem depicts rural labor) |
| **Women — noblewoman / literati lady / palace or festival scene** | Slender dyed-silk or brocade **embroidered shoes (*xiuhuaxie*)** or upturned **cloud-toe / ruyi-toe silk slippers (*qiaotoulü* / *yuntoulü*)** harmonized with the skirt/sash (ivory, blush-apricot, cinnabar, celadon, mist-blue, plum with gold/silk floral or cloud embroidery), slim continuous stitched cloth/silk sole |
| **Women — quiet courtyard / autumn river / travel** | Feminine tapered dyed-silk or fine woven cloth flat shoes with delicate embroidered piping or subtle woven motif (still clearly slimmer and more refined than men's shoes) |
| **Women — equestrian / chivalric heroine** | Trim fitted soft leather riding boots paired with narrow-sleeved riding attire (only when the passage depicts riding or martial action) |

### Scene-rich women's coiffure and head ornaments

Choose headwear for the passage, its social occasion and the wearer's approved appearance. Specify the count, material, fastening, shape and anatomical side of a distinctive piece. On a turn, its visible face foreshortens or disappears behind the hair. A single well-crafted ornament can carry a quiet indoor scene. Contrasting occasions can use separate states and a motivated `continuity_break`.

| Scene & occasion | Dynasty coiffure silhouette | Head ornaments, textiles & placement |
| --- | --- | --- |
| **Lantern Festival / Chang'an streets / Spring outing** (元夕灯会、春游赏花) | Lush Tang twin-loop (*shuanghuanji*) / high *duomaji* / *feixianji*, or Song festive *gaoji* | Seasonal *zanhua* silk/fresh blossoms (peony, apricot, snow-willow *xueliu* & gilt moth *e'er* ornaments), swaying gold-pearl *buyao* (步摇), paired floral combs (*huashu*), braided silk ribbons (*fadaì*), delicate pearl/jade ear drops |
| **Palace banquet / Court & stage performance** (宫宴、教坊乐舞、酒楼奏乐) | Sculpted high Tang *jiji* / *baoji* or Song *chaotianji* crown bun | Chased silver or gold crescent comb (*yinbi* / *jinshu*) at the crown, gilt filigree *huasheng* / paired *chaidui* pins, pearl strands (*zhulian*), kingfisher-blue enamel floral pins (点翠风), optional subtle Tang forehead *huadian* (花钿) |
| **Boudoir / Garden / Study & reading** (闺阁书房、庭院品茶、题词赏花) | Graceful Song *tongxinji* / low-side *woji* or Tang *banduoji* | White-jade or tortoiseshell crescent comb tucked on one side, matched twin pearl/jade hairpins (*zhuchai* / *yuzan*), a small seasonal flower sprig (osmanthus, plum, crabapple), slender teardrop jade/pearl ear drops |
| **Autumn river / Parting / Moonlit boat / Travel** (秋江别离、舟行羁旅、月夜怀人) | Neatly dressed low coiled bun or soft side-swept chignon | Chased silver or celadon-jade hairpin, small carved comb at the temple/crown, narrow silk hair ribbon, or sheer gauze travel veil (*weimao* / *fujin*) in wind/rain — restrained elegance, never rustic rags |
| **Winter snow / Hearth / Cold-weather outing** (雪夜围炉、冬日出行) | Soft low chignon or wrapped crown bun | Warm red-plum branch, amber/coral, or pearl hairpin, plus an embroidered silk forehead band (*mò'é* / 抹额) with a centered jade/pearl clasp when Song/Ming winter chill applies |
| **Fresh village / lotus-picking / silk-reeling** (采莲、采桑、浣纱 — ONLY when poem depicts it) | Clean lively twin buns or neat low braid/coil | Dyed indigo or peach patterned cloth hair-tie, simple smooth silver/bamboo/wood pin, or a single freshly plucked lotus bud / wildflower |

In 《琵琶行》 the performer's account names a silver comb and a red silk skirt. Use the garment and her rehearsed ease on the Chang’an stage. In the tapping scene the comb is in her hand. On the river, a smaller pin in a neatly dressed bun and sleeves that clear the strings can carry her history into her present life. The host's blue official robe, *futou* cap, and black court boots/cloth *lü*, the departing friend's refined travelling robe, and the performer's slender silk embroidered slippers should all read separately. Distinguish every recurring cast member through silhouette, textile grade, footwear, headwear, and ornament placement — not merely by recoloring the same generic tunic.

Keep facial identity in the character's `lock`. Describe the cut, overlap and layers of the garments, the main ornament and the placement of woven or embroidered details in the appropriate outfit state. Judge the work in the framing it will occupy. A close-up reveals a pin and its fastening, a raised arm may reveal a cuff and its lining, and a seated or standing full figure shows how the skirt meets the shoe and the sole meets the floor. Record the visible details in the existing `wardrobe_fit` observations for the sheet and scene-lit pilot. Use the existing shot observation for details visible in subsequent endpoints.

For an on-screen action such as lifting a comb from the hair into a hand, carry its position through `entry_state` and `exit_state`. For a motivated single-piece change between scenes, use an owned item and the outfit state's `adds` or `removes`. A different outfit can have its own `states.<id>.sheet`. Select the state with `char_state` and describe the transition in `continuity_break`.

## Writing locks

- One lock per thing, written once, in English, as **visible facts**: shape, material, color, size relative to the body, wear marks, how it is held/worn and **which hand / side**, orientation (bow points screen-left).
  - Weak: `a boat`. Strong: `small weathered dark-wood sampan, single curved woven-bamboo canopy at mid-deck, one long oar at the stern, bow pointing screen-left`.
- Set locks describe geography, not mood: foreground / midground / background, landmark silhouettes (twin peaks, a leaning pine, a stone bridge with three arches), ground material, architecture, water direction.
- Locks are reused in LTX prompts: no `text / calligraphy / title / seal / margin / camera / tripod / watermark`, no negations (`no X`, `without X`). The lint rejects them.
- `aliases` = nouns (English and Chinese) that mean the item in shot text; `forbid` = wrong variants the model likes to draw. Shot text that mentions an alias of an undeclared item, or any forbidden variant, fails the lint.
- A shot's `action` says **what happens**, never what things look like. Do not re-describe locked items there.
- **No ghost vehicles (`occupants` on `kind: "vehicle"`):** whenever a boat, ferry, carriage, or mount moves in frame (and is closer than an extreme horizon pinpoint), declare an `"occupants"` lock on the vehicle item in `continuity_bible.json` naming the period operator/crew and any visible passenger (e.g., `"a Tang boatman in a weathered bamboo hat and dark-brown hemp tunic working the long wooden stern sculling oar, and the departing scholar in a muted slate-blue Tang robe standing near the bow beneath the woven-bamboo awning"`). `continuity.py` appends `occupants` automatically to keyframes and I2V prompts unless a shot explicitly declares `"vehicle_state": "moored_empty"`, `"vehicle_scale": "pinpoint"`, or `"unmanned_ok": true` (or the vehicle sets `"unmanned_allowed": true` for poems that genuinely call for an empty drifting craft such as *野渡无人舟自横*). Also avoid blanket `"two people, multiple characters"` suppression in `negative_prompt` on populated vehicle shots, and always describe occupants standing/seated **deep inside the deck behind the near gunwale/railing** so the near hull rim cleanly occludes their ankles and lower robe hem (never clipping over or standing outside the hull).

## Matching an action across a cut

Use the shot's `entry_state` and `exit_state` when the audience should see an action carry across a cut. Each is a JSON object. Give each visible fact a stable key and a short English phrase that makes sense in a prompt. For example, two shots of a cup can use the following entries.

| Shot | `entry_state` | `exit_state` |
| --- | --- | --- |
| Medium, hand lifting | `{"cup_pose":"the cup is in the right hand at waist height"}` | `{"cup_pose":"the cup is in the right hand at chest height"}` |
| Profile, continuing the lift | `{"cup_pose":"the cup is in the right hand at chest height"}` | `{"cup_pose":"the cup touches the lower lip"}` |

- Specify the character's anatomical hand. Describe travel or gaze in screen coordinates relative to the established axis. A prop's permanent lock describes its shape and material. Put a deliberate handoff or lift in the shot states.
- Copy the phrase when the fact stays the same. The lint compares authored facts in play order. An omitted fact persists in that scene across an empty insert or an excursion into a separate memory scene. A weather or costume change preserves the last known hand and pose. For an intentional time jump, give its reason in `continuity_break` and name the facts that restart in `reset_facts`, for example `["cup_pose"]`.
- With `entry_state`, the keyframe generator draws the opening pose in the requested framing. Include any essential visible action detail in that pose. I2V receives the opening and ending phrases alongside the motion prompt. A custom keyframe `prompt` should depict that opening instant. Leave unobserved facts out of an insert's prompt.

## Workflow (inside SKILL step 4 → 5)

1. **Breakdown.** From the script and shot list, list every recurring person, costume piece, prop, vehicle, creature, and set. Group shots into scenes (one per physical set + continuous time). Decide legitimate state changes from the poem (rain stops, cape removed, lantern lit) and name them.
2. **Bible.** Fill `continuity_bible.json`; mark worn/carried items `persistent` with an `owner`.
3. **Sheets.** Character sheet as before. Object sheet: a `continuity: false`, `use_char: false` shot conditioned on the style anchor showing every recurring prop/vehicle front and side on a plain plate. Approve both, set `item_sheet`.
4. **Lint.** `python poetry-video-production/scripts/check_consistency.py continuity-lint <keyframes_spec.json> --check-files` → `status: passed`. (The keyframe generator also lints and aborts on issues.)
5. **Masters first.** `python poetry-video-production/scripts/gen_qwen21_keyframes.py ... --spec <spec> --masters-only`. Approve a wide with the set's landmarks and physical light source readable. For recurring landscape inserts, choose an unoccupied wide as the scene's `master` and mark it `use_char: false`. Derive the occupied views with their character sheets. Keep the shared set and direction text about geography, water or wind. Put actor positions and gaze in actor shots. A populated wide can remain a `ref_shots` reference for matching those positions. Landscape inserts should reference views free of figures.
6. **Coverage.** After approving the wides, rerun the generator with `--coverage-only` to use those exact images and sheets. Prefer `derive: true` for another scale on the same set. Use `ref_shots` to match a specific reverse angle or blocking. Preview the planned references with `--coverage-only --dry-run` and repair individual shots with `--coverage-only --only <shot_key>`. Generated prompts are logged to `<keyframes>/keyframe_prompts.json`.
7. **Keyframe gate.** `python poetry-video-production/scripts/check_consistency.py continuity-sheet --spec <spec> --output <qa>/continuity_qa.png` and inspect block by block (scene → object → character): set geography, background landmarks, time/weather/light direction, each object's shape/color/material/hand, every costume piece, screen direction. Regenerate outliers (new seed, `derive: true`, or add `ref_shots`) before any I2V.
8. **I2V.** `gen_ltx2_i2v.py ... --continuity-spec <spec> --shot <key>` appends the shot's locks to the motion prompt (`--print-prompt` to preview). Motion stays inside what the keyframe shows: slow push-in, drift, cloth/water/rain motion. No pans, orbits or reveals onto unseen areas — the model invents a new background there; if the verse needs a reveal, make a new keyframe from the scene master.
9. **Clip gate.** Put `scene` and `keyframe` on every manifest shot, then `python poetry-video-production/scripts/check_consistency.py continuity-clips --manifest <manifest.json> --spec <keyframes_spec.json>` (`--spec` labels cuts into a declared `continuity_break` as `BREAK` instead of flagging them). Inspect `continuity_cuts_qa.png`: each same-scene cut (outgoing last frame | incoming first frame) and each clip's first | last frame. Flagged rows (`!!`, red border) are heuristic leads (palette ΔE, top-third sky/background ΔE, Lab histogram distance); unflagged rows still need a look. Regenerate clips whose objects morph mid-shot; regenerate or re-order shots whose cut jumps.

## Rules of thumb

- **Same moment, same world.** Within one scene and state: identical set, light direction, weather, costume pieces, objects in the same hand/position unless the action moves them.
- **`derive: true` vs `derive: false` (avoiding frozen master cameras at Qwen `cfg = 1.0`).** `derive: true` places the approved scene master into `image_1`, which Qwen-Image-2.1 uses as the spatial layout canvas. Use `derive: true` **only** when keeping the master's framing (e.g., placing a character into the wide vista or shifting time-of-day on the same view). Whenever a coverage shot needs a genuinely different camera angle or scale (interior window close-up, ground-level macro insert, low-angle upward hero shot, river-level telephoto, upward sky vista, over-the-shoulder reverse), set **`derive: false`** — the generator still attaches the approved scene master as a secondary reference (`image_2/3`) alongside the character/object sheets, unlocking real camera movement while keeping identical set materiality, lighting, and props.
- **Keep optional/movable elements out of `scene.lock` and `scene.screen_direction`.** Because `scene.lock` and `scene.screen_direction` are injected verbatim into EVERY shot of that scene, never hardcode a creature flock, a single foreground prop, a specific signal tower, or a visible sun disc inside `scene.lock` or `screen_direction` — otherwise they leak into empty inserts, macro close-ups, and post-sunset afterglow/finale cards. Keep `scene.lock` and `screen_direction` strictly to permanent terrain/architecture and compass/wind axis; place the sun/sky illumination inside `scene.light` (so `states.<afterglow|twilight_hush>.light` cleanly replaces it), and attach movable props/creatures/structures via `items[]` only on shots where they appear.
- **Omit exterior vehicle/mount `items[]` on interior close-ups and distant horizon silhouettes.** Attaching a vehicle or mount item feeds its standalone empty turnaround from `item_sheet` into the shot. On an interior cabin/window close-up, omit the exterior vehicle item (describe only the interior timber/lattice frame) so the model does not fall back to an exterior wide view; on a tiny distant silhouette of mounted troops, omit the standalone riderless mount item so empty full-size horses are not pasted onto the ridge.
- **Screen direction & multi-actor gesture binding.** Establish the axis and landmarks in the wide and verify `screen_direction` matches the approved scene master's actual left/right geography BEFORE running `--coverage-only` (a reversed left/right phrase in `screen_direction` causes reverse/over-the-shoulder shots to point back at the wrong landmark). Put shared movement such as river flow or wind in `screen_direction`, and describe actor gaze/travel only on actor shots. When two characters share a frame and only one gestures/points while the other listens, list the gesturing character FIRST in both `characters[]` and `action`, and give the listening character an explicit closed-hand posture (hands folded inside sleeves or clasped at the waist) so the model does not swap the raised arm onto the wrong character. Keep the anatomical hand identifiable across angle changes.
- **Eyeline & interaction blocking.** Whenever two characters interact in the same frame (waving farewell, toasting, conversing, exchanging an object), explicitly turn both characters' torso, head, gaze, and gesture direction directly along their shared axis (`character A on screen-left turned in three-quarter side/rear profile facing screen-right directly toward character B; character B on screen-right turned facing screen-left directly toward character A`) — never leave a character facing straight at the camera waving or talking into empty air while their counterpart stands to the side.
- **Continuation.** For the same angle, continue from the actual last decoded frame of the approved usable range. The source-pair sheet honors `trim_end`. For a native-fps clip (`30 fps` or `24 fps`), `ffmpeg -i usable.mp4 -vf "select=eq(n\,LAST_INDEX)" -frames:v 1 next_kf.png` extracts the frame at its zero-based index. For a change of angle, derive the new framing from the scene master and match the outgoing pose. For a reveal into new space, approve that view first.
- **Both edits.** Run `continuity-clips --manifest <edition_manifest> --spec <keyframes_spec>` for each different shot order, with separate QA directories. The report checks authored action facts in that order. The final build exports `<master_stem>_cuts.mp4` and `<master_stem>_cuts.json` into the edition's QA directory. Watch the silent reel at 1×. Each excerpt covers one second on either side of the cut or dissolve center, bounded by the master. Check whether a hand restarts its movement, a gaze flips or an object jumps. Use the JSON frame index to open the original cut at full size.
- **Give each cut a reason.** In `cut_reason`, name the gaze, sound, action or turn of feeling that leads into the next shot. In “明月松间照，清泉石上流”, a cut from moonlight between the pines to water over stone follows the shift from something seen to something also heard. When a gesture or object returns later, show what has changed since its first appearance.
- **Honesty.** Report lint/metric results separately from what was actually inspected by eye.
