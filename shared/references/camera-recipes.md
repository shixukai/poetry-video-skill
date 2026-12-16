# Classical Poetry Camera Choreography, Preconditions & Curated Shot Recipes

Single shared reference for `poetry-video-preprocessing` (first-frame staging & storyboard `camera_move` selection) and `poetry-video-production` (pure-positive `CFG = 1.0` I2V motion prompting for Colab `LTX-2.3` and Google Flow `omni-1.2`). Pair with [acting-and-blocking.md](acting-and-blocking.md) for character blocking geometry, dynamic `first.png -> last.png` pose arcs (`wide_pose` / `subtle_micro` / `locomotion`), the Lock-the-World / Free-the-Body rule, and LTX-2.3 single-take biomechanical phrasing. All recipes obey the channel's [shared visual invariants](episode-standards.md#shared-visual-invariants) (Light Chaser theatrical 3D Guofeng, zero hardware/overlay nouns, zero eerie triggers, warm Xuan paper with dark-ink brushwork).

## Direct attention across shots

Read each edition in play order. At each beat, ask **what should the eye find first, what leads it elsewhere, and what becomes clear there?** Write the answer in Chinese in `storyboard.camera`, not just a move name. Put the link from the preceding view in the incoming shot’s `cut_reason` in that edition. If staying put conveys more, say what we would lose by cutting. Translate that choice into `framing`, both endpoint prompts and the animation direction. The note alone does not direct the models.

- **Enter the moment.** At the [opening](art-bible.md#opening-shot), show a readable subject in its setting from frame zero. If the verse starts in motion, catch the action already underway, leave room ahead and keep a landmark in sight. Let the path open beside the subject in one follow, or pick up the motion in a wider view. A quiet opening can draw the eye with a change of light, distance or expectation. Stay with the first thought through the [spoken opening](appreciation-script.md#spoken-opening); never borrow a later climax.
- **Stay, move or cut.** Hold when distance, hesitation or contact is the point. Follow only as far as the action takes us. If a look, sound or opening in the landscape changes what matters, let the cue register before revealing its source or effect. Move within the [verified view](scene-context.md#from-the-brief-to-the-actual-image) if the route itself matters. Otherwise cut to approved coverage. When absence matters, show the response without inventing a source.
- **Land the change.** Let the new relationship read before leaving it. Across a continuous action, match its phase and screen direction. Carry a landmark or eyeline through a change of height or scale. Show a turn or re-establish the axis before reversing direction. Give a new place or memory its own scene, not an invented extension of the set. Plan cuts between clips, not inside an I2V prompt.
- **Check the sequence.** If every line gets the same push or unveiling, try removing one. Keep a repeated move when it continues a journey or changes the meaning of a familiar view. In commentary let the [focal words](appreciation-script.md#carry-the-thread-into-the-shots) decide what to notice afresh. Leave room for the last image to settle before the closing card.

## Verify the view against the set

**A moving subject does not prove a moving viewpoint.** Before drawing each non-finale shot, including landscapes and held poses, name two separated, immobile features in `storyboard.camera` (different depths if available). Describe their projected changes from opening to landing and, separately, the subject’s action relative to its support. For example: a near pillar crosses the far roofline as we travel; the jar stays on the same stone. If the pillar and roof stay fixed while the jar slides, the track failed. A person carrying the jar through a locked view is a different, valid shot.

| Planned `camera_move` | Evidence in `camera_review.set_behavior` |
|---|---|
| Track, follow, push, pull, arc or crane | `parallax`, `perspective` or `occlusion`: depth-ordered travel, changing faces/angles, or a fixed edge exposing the expected surface. A tracked figure may stay centred. |
| Pan or tilt | `sweep`: landmarks pass in order on the intended axis. Rotation need not produce depth parallax. |
| Rack focus | `focus_transfer`: sharpness trades planes within the held composition. |
| `locked_still` | `fixed`: the set holds while the planned action or pause reads. Use `same_frame_acting` or `deliberate_hold`; all other moves take `camera_progression`. |

Use two distant contours or successive fixed reveals where foreground depth is unavailable. Smoke, water, a moving prop, jitter and moving lettering are not landmarks. An approved editorial crop/zoom must transform the whole picture coherently; note it separately, judge the underlying view, and never count scaling alone as a dolly.

1. **Endpoints.** Compare both stills at full size. In the pair’s `camera_review` enter `observed_move`, `set_behavior`, distinct observations `landmark_a`, `landmark_b` and `subject` (or what holds/changes in an empty set). Set `subject_grounded: true` only for stable contact or physically motivated independent action. Correct bad geometry in preprocessing and reapprove changed stills.
2. **Animation.** Match `--plan-clips` to the approved storyboard. For legacy imports or local plans with `camera_pending`, recover `camera_move` per shot in the local production manifest; never edit a confirmed handoff or default to locked. Pass `--planned-view <camera_move>` to LTX; carry the same positive direction and landmarks into Flow. Use `motion`’s blank `clips[0].camera_review` for each full raw clip. Have an independent human or video-capable reviewer watch at normal speed, muted, from first through last; inspect the middle and step through suspect frames. Record the same fields, including the trajectory and an inspected zero-based `interior_frame`; retain the SHA, set `watched_1x` and `continuous` true only after checking. Validate with `check_consistency.py motion <clip> --fps <fps> --camera-move <label> --camera-review <row.json>` and attach this object as the manifest shot’s `camera_review` before building.
3. **Edit.** Watch each encoded edition in full, including cuts after conform and overlays. Complete `camera_review.shots` in that edition’s `<master_stem>_cuts.json` using zero-based absolute master frame numbers strictly inside each shot’s cut centres, then mark that edition watched. Supply both indexes at staging. For a previously unindexed edit, regenerate the index with `write_cut_review` from the actual shot list, moves and cut centres; a prior file hash alone is not evidence.

A stability pass is not camera approval. Scripts check the record and media identity, not the truth of observations. If the view is ambiguous, motion reverses without cause, a rooted item jumps or only a cut creates the promised move, withhold approval. Reroll only the faulty take with clearer fixed cues, or repair the edit if the source worked. Recheck changed media and affected cuts. To choose a different view, revise the plan first; never relabel a failed move to pass.

## 1. Camera move taxonomy, first-frame preconditions & failure guardrails

Keep **at most ONE dominant camera move per `4–10 s` clip** (`gen_ltx2_i2v.py` warns on `multi_camera_move_conflict` when competing camera families are stacked). Match the approved endpoints. Use `camera_progression` for a change of framing or focus. A held **actor** can still have a moving view: use `acting_span: deliberate_hold` with a concrete `hold_reason` and `endpoint_delta_type: camera_progression`. A `wide_pose` always locks the view.

`plan` flags three consecutive uses of a moving camera label or more than 50% `locked_still` among at least three declared non-finale shots **per edit**. Check for dead time or repetition, not a target mix. Never move a camera to clear a warning. Judge the result in [playback](quality-and-consistency-gate.md#first-view-check).

| `camera_move` | Chinese label | Poetic / dramatic job | First-frame precondition (`first.png` setup) | When NOT to use (I2V failure guard) |
| --- | --- | --- | --- | --- |
| `slow_dolly_in` | 缓推近 | Intimacy, introspection, emotional turn toward eyes or a hand-held token | High-clarity focal target with breathable foreground/background separation | Avoid pushing deeply into low-detail or distant tiny faces; avoid combining with a wide orbit |
| `pull_back_reveal` | 缓拉远 | Solitude, spatial release, vast scale, chapter exhale | Clean outer frame borders and coherent wide geography (`scene_master` verified) | Never pull back rapidly from a tight facial close-up (facial geometry warps); avoid cluttered edges that invite outpainting artifacts |
| `lateral_track` | 平移跟拍 | Parallax glide across architectural layers, markets, or a walking path | Clear foreground/midground/background depth strata along a clean horizontal aisle | Avoid thick dark pillars cutting across mid-frame unless planning an intentional wipe; avoid fast lateral speeds on dense foliage |
| `pan_sweep` | 水平缓摇 | Linking two co-existing anchors in one vista (e.g., lone boat -> misty stone bridge) | Both start anchor and target direction share one continuous horizon and light | Cap sweep at **`<= 60°–90°`** (wider blind sweeps hallucinate distorted backgrounds); avoid dense overlapping foreground branches (ghosting) |
| `arc_orbit` | 小弧环绕 | Sculptural depth around a single figure, pavilion, or symbolic vessel | Single centered subject with clean surrounding separation and rim/backlight | Cap at **`30°–90°`** gentle arc; **never** run `360°` orbits or orbit multi-person groups (back-side anatomy collapse) or detailed inscribed fronts |
| `follow_track` | 前后跟拍 | Immersive walking journey (rear follow down a lane, parallel side glide beside a boat/horse) | Open travel path ahead of or behind the moving subject; verify `screen_direction` | Rear follow cannot carry facial acting beats; front follow breaks on fast strides (leg-crossing glitches); avoid dense crowds that break subject lock |
| `crane_rise` | 缓升俯览 | Rising above eaves, pines, or rooftops to open mountains, river, or sky | Layered vertical skyline already hinted behind the foreground roof/ridge | Never use inside low-ceiling rooms (hits ceiling within `2 s`); keep vertical rise smooth without simultaneous pan/orbit |
| `crane_descend` | 缓降落幅 | Settling from sky/ridge down onto a courtyard, boat, or lone traveler | Clear landing anchor seated in the lower-middle frame | Avoid when the subject already sits near the top edge (clips the subject out of frame) |
| `tilt_follow` | 仰俯摇镜 | Following a raised gaze upward (gate -> wall-top blossom) or settling from clouds to a shore | Clear start anchor AND unmistakable visual landing point at the destination edge | Avoid upward tilt on small tabletop objects (no vertical scale); avoid downward tilt into an empty bottom margin |
| `rack_focus` | 焦点转移 | Silent psychological link between foreground prop/flower and midground figure/doorway | Strong front-to-back depth separation and clean silhouette contrast legible at phone scale | Avoid subtle low-contrast focus shifts (invisible on phones) or simultaneous fast camera travel |
| `locked_still` | 静置定镜 | Contemplative stillness, quiet wait, atmospheric tableau, or full-poem finale | Must carry visible **internal living motion** (flame, steam, rain, ripples, falling petals, breathing posture) | Never use on completely motionless scenery/props (collapses into a dead still / triggers `under_animated`) |

## 2. Pre-animation staging & acting preconditions

Design `first.png` and `last.png` in preprocessing so I2V animates **expressive, physically grounded acting** rather than stiff mannequins or distorted limbs (see [acting-and-blocking.md](acting-and-blocking.md) for staging, movement and continuity across cuts):

1. **Lock-the-World / Free-the-Body on `wide_pose` acting shots:** For bold full/upper-body posture arcs (pushing off a table corner to toast, straightening from a bowed cliff lean into the wind, collapsing back into an armchair), keep camera framing, set perspective, and grounded foot placement **identical** across `first.png` and `last.png` (`camera_move: locked_still`, `acting_span: wide_pose`, `endpoint_delta_type: same_frame_acting`) so 100% of LTX-2.3's motion budget goes into spine, arm, sleeve, and facial choreography rather than fighting a simultaneous zoom. Reserve big camera moves (`pull_back_reveal`, `crane_rise`, `lateral_track`, `pan_sweep`, `arc_orbit`) for scenic vistas, `locomotion`, or `subtle_micro` beats.
2. **Dynamic hand & prop staging (never frozen turnaround arms):** On knocking, pouring, cup-lifting, page-turning, or letter-holding beats, frame the contact against a clear background; for delicate finger contact (`subtle_micro`), start fingers close to the prop surface along a clean single-axis path to avoid extra-finger fusion, while for bold `wide_pose` hoists/sweeps let the arm sweep clearly across open negative space inside `4.0–5.5 s`.
3. **Portrait turn ceiling (`<= 90°`):** For head turns, glances back (`回眸`), or profile-to-three-quarter turns, keep rotation `<= 90°` and preserve rounded eye anatomy so facial identity stays locked to the cast sheet.
4. **Two-person staggered blocking & gesture hygiene:** Stagger depth and torso angles along the shared eyeline; assign the active gesture to one primary actor while the listener shows an asymmetrical grounded reaction (head incline, lowered sleeve, torso shift) — never script simultaneous competing arm swings for both characters in one clip.
5. **Static vessel during fluid physics:** When pouring tea/wine or showing ripples, droplets, or rising steam, keep the receiving cup/pot grounded and avoid moving the container and camera simultaneously.
6. **Weather & particle restraint:** Keep falling snow, rain, embers, or petals at moderate density so foreground strokes stay readable and never dissolve into whiteout noise.
7. **Diegetic paper & calligraphy hygiene:** On open books, scrolls, or letters (including wind-turned pages), pair warm handmade Xuan paper with visible vertical dark-ink brush columns oriented upright for the in-world reader ([art-bible.md](art-bible.md#diegetic-paper-letters-and-ink-writing)), and describe natural ink-line texture rather than demanding specific legible small Hanzi per page.
8. **Back-view token hygiene:** On rear `follow_track` or back-view silhouettes, omit front-only facial, mustache, throat-clasp, or belt-buckle descriptors so LTX-2.3 / Gemma-3 does not twist the figure `180°` toward the lens.

## 3. Curated classical-poetry shot recipes

Adapt these reusable patterns to the episode's dynasty, palette, and `continuity_bible.json`. Prompts below follow pure-positive `CFG = 1.0` grammar (hardware-free framing verbs, `<= 2` dampening adverbs, observable physical beats, zero floating-text/hardware words).

### A. Landscape, architecture & epic expansion

1. **Cliff / Ridge Solitary Reveal (`悬崖云海缓拉远`)** — `pull_back_reveal` · `camera_progression`
   - *First frame:* Lone scholar or traveler seen from behind near a textured rock ledge; layered clouds and distant ridges already visible at the frame flanks.
   - *I2V pattern:* `"Smooth pull-back widening from the traveler's silhouette on the rocky ledge to unveil the sweeping sea of clouds and sunlit ridges below; his cloak hem stirs in the mountain draft while mist drifts across the valley."`
   - *Guard:* Keep outer rock/cloud edges clean; omit front-face tokens.
2. **Roofline Rise to Distant Peaks (`林屋抬升见远山`)** — `crane_rise` · `camera_progression`
   - *First frame:* Low eye-level view of a timber cottage or riverside pavilion with curling hearth smoke and higher snow/mist peaks peeking above the eaves.
   - *I2V pattern:* `"Smooth rising glide lifting above the timber eaves and curling chimney smoke to reveal the broad mountain range and open dawn sky behind."`
   - *Guard:* Exterior or tall courtyard only; never low-ceiling interiors.
3. **Misty Water-Town Horizontal Sweep (`江南烟雨缓摇`)** — `pan_sweep` · `camera_progression`
   - *First frame:* Black-awning wooden boat anchored on the right of a mirror-calm canal; an arched stone bridge sits dimly in mist toward the left.
   - *I2V pattern:* `"Smooth leftward horizontal sweep gliding from the moored wooden boat across the misty canal toward the distant stone arch bridge; faint concentric ripples spread around the bow while mist thins over the water."`
   - *Guard:* Keep sweep `<= 60°–90°`; avoid foreground willow thickets crossing close to the lens.
4. **Red-Wall Snowfall Slow Drift (`红墙落雪慢镜`)** — `slow_dolly_in` · `camera_progression`
   - *First frame:* Symmetrical palace corridor with vermilion walls, snow-dusted glazed tiles, and clear atmospheric depth ahead.
   - *I2V pattern:* `"Smooth forward push-in along the quiet palace corridor as large unhurried snowflakes drift past the vermilion walls and settle lightly along the tiled eaves."`
   - *Guard:* Keep snow density moderate; maintain humane luminous winter light (never eerie or pitch-dark).
5. **Ancient Market / Street Scroll (`古代市井长卷横移`)** — `lateral_track` · `camera_progression`
   - *First frame:* Medium-wide depth-layered Tang/Song street lined with warm lanterns, wooden shopfronts, stalls, and small midground townsfolk.
   - *I2V pattern:* `"Smooth rightward lateral tracking glide passing warm lantern-lit market stalls and timber eaves; lanterns sway in the evening breeze while merchants tend wares and pedestrians walk naturally down the flagstone lane."`
   - *Guard:* Keep pedestrians at medium-wide scale (never close-up random background faces).
6. **Desert / Frontier Lone Horizon (`大漠孤影拉远`)** — `pull_back_reveal` · `camera_progression`
   - *First frame:* Small cloaked rider or traveler standing along a sunlit dune crest with sharp wind-carved sand ridges.
   - *I2V pattern:* `"Wide pull-back widening from the lone traveler on the dune ridge; fine sand streams low across the golden crests under warm late light."`
   - *Guard:* Keep the figure genuinely small relative to the terrain for scale.
7. **Forest Tyndall Light Glide (`林间光柱穿行`)** — `slow_dolly_in` · `camera_progression`
   - *First frame:* Mossy cedar/bamboo path with angled morning sunbeams piercing the canopy along an open central corridor.
   - *I2V pattern:* `"Smooth forward glide through the mossy timber path as warm sunbeams slant through high leaves and fine golden motes drift across the shafts of light."`
   - *Guard:* Keep the central path clear of closely spaced trunks.
8. **Starry Sky / Moonlit Night Passage (`星河云夜延时`)** — `locked_still` · `same_frame_acting` (or `deliberate_hold` for finale)
   - *First frame:* Grounded foreground ridge, lone pavilion, or riverside silhouette beneath a crisp deep-blue night sky and bright star band/moon.
   - *I2V pattern:* `"Composed still wide framing holding the quiet ridge and warm pavilion lantern grounded while clouds thin and high stars wheel smoothly across the deep indigo sky."`
   - *Guard:* Reserve fast timelapse acceleration strictly for cosmic/cloud beats, never with nearby walking figures.

### B. Character emotion, gaze & human presence

9. **Profile Turn & Gentle Recognition (`人物回眸`)** — `slow_dolly_in` · `camera_progression`
   - *First frame:* Medium close-up in warm sidelight or golden backlight, figure standing in three-quarter profile with readable cheek/eye brightness.
   - *I2V pattern:* `"Smooth push-in toward her face as she pauses, turns her head from profile to a three-quarter glance toward the foreground, hair strands lifting in the breeze while a faint warm smile settles at the corners of her mouth."`
   - *Guard:* Keep turn `<= 90°`; preserve facial illumination against backlight.
10. **Intimate Gaze Shift (`眼神微动流露心绪`)** — `locked_still` · `same_frame_acting`
    - *First frame:* Natural window-lit close-up showing rounded animated eyes, clear eyelids, and grounded cheek/nose lighting.
    - *I2V pattern:* `"Intimate still framing holding on his eyes; he blinks once, his brow eases, his gaze lifts from the tabletop toward the bright doorway as dappled leaf shadows drift across his cheek."`
    - *Guard:* Avoid extreme crying/screaming facial distortions; convey emotion through blinks, gaze direction, breath, and shoulder drop.
11. **Backlit Arc Around a Lone Figure (`半弧逆光环绕`)** — `arc_orbit` · `camera_progression`
    - *First frame:* Single figure standing amid autumn reeds or golden wheat in warm rim light with clean background separation.
    - *I2V pattern:* `"Smooth curved arc gliding forty-five degrees from front-three-quarter toward side profile around the standing scholar; reed plumes ripple in the wind and loose ribbon ends lift cleanly."`
    - *Guard:* Single person only; cap arc at `30°–90°`; never `360°`.
12. **Rear Follow Down a Wet Stone Lane (`雨巷/林荫后跟拍`)** — `follow_track` · `camera_progression`
    - *First frame:* Rain-damp flagstone alley or maple lane with the traveler walking away under an oiled-paper umbrella, warm doorway lanterns flanking both sides.
    - *I2V pattern:* `"Smooth rear-following glide advancing behind the umbrella-bearing traveler along the wet stone lane; fine rain slants through warm lantern light while coat hems sway in step."`
    - *Guard:* Use `follow_track` only for journey/atmosphere beats (never facial reaction beats); omit front-face descriptors; inspect `5–6 fps` footstep strip for reverse foot slides.
13. **Still Protagonist Amid Hurrying Crowd (`人流中的孤立静定`)** — `slow_dolly_in` · `camera_progression`
    - *First frame:* Centered scholar/poet standing calm in a bustling market lane or ferry dock surrounded by midground passersby.
    - *I2V pattern:* `"Smooth push-in toward the motionless poet standing centered on the bridge; he holds his posture and steady breath while blurred passersby brush past on either side."`
    - *Guard:* Explicitly state the protagonist remains motionless so crowd motion does not smear the hero.

### C. Atmospheric still-life, diegetic props & transitions

14. **Foreground Blossom / Cup to Midground Figure (`移焦连意`)** — `rack_focus` · `camera_progression`
    - *First frame:* Sharp foreground plum twig or celadon cup on one third of frame; softly defocused doorway or waiting figure in the opposite deeper plane.
    - *I2V pattern:* `"Smooth rack focus holding clarity on the foreground celadon cup and rising tea wisp for two seconds, then shifting crisp focus back onto the scholar pausing beside the open courtyard doorway."`
    - *Guard:* Ensure strong depth contrast and clear silhouettes at mobile viewing size.
15. **Passing Through an Open Window / Threshold (`穿窗入室/冷暖过渡`)** — `slow_dolly_in` · `camera_progression`
    - *First frame:* Cool snowy/rainy exterior facing a wide-open timber casement or doorway framing a warmly lit study desk, lamp, and books inside.
    - *I2V pattern:* `"Smooth forward glide passing cleanly through the open timber window from the chilly dusk lane into the warm lantern-lit study where incense smoke curls above the scroll table."`
    - *Guard:* Keep the window/door aperture wide and brightly framed on `first.png` so I2V does not stall at the sill.
16. **Rain-Streaked Study / Fireplace & Tea Still Life (`雨窗茶烟/炉火空镜`)** — `locked_still` · `same_frame_acting`
    - *First frame:* Warm timber study desk with a porcelain teacup, inkstone, glowing oil lamp, and rain-beaded lattice window overlooking soft night foliage.
    - *I2V pattern:* `"Composed still framing across the study desk; fine curls of white steam rise from the teacup, the oil-lamp flame sways once in a draft, and clear raindrops slide down the wooden lattice."`
    - *Guard:* Keep tabletop scrolls/books rendered as warm Xuan paper with vertical ink brushwork (never blank white paper).
17. **Hand Turning a Page / Wind-Settled Scroll (`翻书/风翻定页特写`)** — `slow_dolly_in` · `camera_progression`
    - *First frame:* Angled close-up of an open thread-bound classic on warm Xuan paper filled with vertical dark-ink brush columns, fingers already resting on the page edge (or open pages exposed to a window breeze).
    - *I2V pattern:* `"Warm angled close-up pushing in as slender fingers lift and turn one cream Xuan paper page with vertical dark-ink brushwork smoothly to rest, while fine sunlit dust drifts through the window beam."`
    - *Guard:* Keep hand action single-axis and unhurried; never request specific legible tiny characters on every flipping page.
18. **Stylized Ink-Drop Chapter Bridge (`水墨晕染意象过渡`, optional special beat)** — `locked_still` · `same_frame_acting`
    - *First frame:* Overhead view of warm textured Xuan paper with a rich black ink drop touching center and generous calm negative space.
    - *I2V pattern:* `"Overhead still framing as the wet black ink blooms organically across the fibrous Xuan paper into layered silhouettes of distant mountains and river mist while a single ink bird glides across the upper margin."`
    - *Guard:* Use strictly as an intentional poetic prologue/chapter-bridge visual when motivated by the verse; never inject flat 2D ink style onto regular 3D Guofeng character shots.

## 4. Explicitly excluded moves & motifs (do not adopt into classical poetry)

Exclude the following commercial/short-video gimmicks unless the creator explicitly commissions an experimental departure:
- **Whip-pan (`甩镜头`), FPV dive (`穿越机极速俯冲`), barrel roll (`旋转翻转`), Hitchcock dolly-zoom (`希区柯克变焦`):** Clash with classical poetic rhythm and trigger LTX-2.3 / Flow structural warping.
- **Full `360°` orbits around people or groups:** High back-side identity/costume collapse.
- **Commercial black-void studio lighting, product exploded views, neon cyberpunk cities, surreal sci-fi/fantasy props:** Violate the Light Chaser classical Chinese world in [art-bible.md](art-bible.md#core-visual-signature).
- **Fixed 5-second uniform clip cadence:** Always size clips from `voice_summary.json` via `build_episode_master.py --plan-clips` (`4–6 s` character acting, `6–10 s` scenic glides).
