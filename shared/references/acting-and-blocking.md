# Character Blocking, Acting Choreography & LTX-2.3 Motion Craft

Single shared directing reference for `poetry-video-preprocessing` (shot blocking, dynamic keyframe staging, `acting_span` selection, endpoint delta review) and `poetry-video-production` (single-take biomechanical prompting, adaptive LTX-2.3 `strength`/`end_strength`, compact I2V continuity, and foreground-safe motion QA).

All choreography obeys the channel's [shared visual invariants](episode-standards.md#shared-visual-invariants), [art bible](art-bible.md), and [camera recipes](camera-recipes.md).

## 1. Core directing law: Pose tells the story BEFORE animation starts

Stiff character animation rarely starts in the video generator — it starts when `first.png` and `last.png` are posed like neutral turnaround sheets or symmetrical stage mannequins:

- **Turnaround regression (`定妆三视图姿态`):** Neutral straight-backed standing posture in center frame with arms hanging symmetrically at the sides.
- **News-anchor desk (`主播台正面坐姿`):** Character squared dead-front behind a horizontal desk parallel to the bottom frame edge.
- **Repeated parallel tables (`“最后的晚餐”式平行长桌`):** Consecutive shots lined up parallel to the camera plane with flat single-plane spacing.
- **Camera-only fake motion:** Zooming or pushing the camera between `first.png` and `last.png` while the character's spine, head, shoulders, and hands remain frozen.

**Directing rule:** Treat every occupied shot's `first.png` as **Anticipation / Tension (蓄势/起势)** and `last.png` as **Peak / Release / Aftermath (峰值/落态)**, connected by an unmistakable **Line of Action (C-curve, S-curve, or diagonal spine)** and a readable silhouette change at mobile viewing width.

## 2. Blocking & staging geometry rules (anti-mannequin laws)

1. **Break frontal symmetry on every occupied shot:** Angle tables, desks, railings, steps, and shoulders at **`30°–45°` oblique** to the lens. Never park a standing protagonist dead-center facing straight into the camera in an A-pose unless an explicit dramatic confrontation demands it.
2. **Shift weight and spine angle:** Load weight onto one hip, one knee, one forearm, or a prop corner (desk edge, stone parapet, boat gunwale, timber doorframe). Never leave both shoulders horizontal and both arms mirrored.
3. **Separate arms and sleeves from the torso silhouette:** Keep raised hands, cups, scrolls, collars, or wide robes breaking clean negative space outside the torso mass so the gesture reads unmistakably at phone width and gives I2V crisp spatial targets.
4. **Use level breaks and spatial depth:** Stage vertical posture transitions (leaning low → springing upright; braced forward over rock/rail → straightening into the wind; leaning over lamp-lit page → collapsing back into chair) and foreground/midground/background depth layers instead of flat single-plane staging.
5. **Vary blocking geometry across consecutive occupied shots:** Never repeat the same frontal seated-table framing or static standing medium shot back-to-back. Alternate oblique angles, elevation/scale shifts, side profiles, over-the-shoulder perspectives, and insert details (`Action → Detail → Reaction`).
6. **Stagger two-person interactions in depth and height:** Turn both torsos, heads, and eyelines directly along their shared axis; assign the active gesture to one primary actor while the listener holds an asymmetrical grounded reaction (head incline, lowered sleeve, subtle lean) — never script simultaneous competing arm swings for both figures in one clip.
7. **Cast sheets lock identity, NEVER pose:** When generating `pilot` or `frame` stills, use the approved cast sheet strictly for face geometry, hair, headwear, and costume cut — never copy its neutral turnaround stance.

## 3. `acting_span` taxonomy & the Lock-the-World / Free-the-Body law

Declare `acting_span` on every occupied playable shot in `keyframes_spec.json` (`storyboard.blocking` records the Chinese staging geometry and `storyboard.acting_arc` records the visible physical beat):

| `acting_span` | Chinese label | Use when | Endpoint staging law (`first.png` → `last.png`) | Recommended duration | LTX-2.3 preset (`--acting-span`) |
| --- | --- | --- | --- | --- | --- |
| `wide_pose` | 大姿态转换 | Full/upper-body level break, rising/collapsing spine, sweeping toast/sleeve arc, major weight transfer | **Lock-the-World / Free-the-Body:** lock camera framing, set perspective, lighting, and grounded foot placement across `first.png` & `last.png`; put 100% of the visual delta into spine, shoulders, arms, sleeves, and expression | **`4.0–5.5 s`** (`121–169 f @ 30 fps`) | `--strength 0.82 --end-strength 0.45` |
| `subtle_micro` | 细腻微表演 | Seated or close-up psychological turn: gaze drop/lift, finger release, page slip, breath/shoulder settle, `<= 90°` head turn | Pair clear micro-pose & expression delta with either `locked_still` or one gentle camera move (`slow_dolly_in`, `rack_focus`, `tilt_follow`) | **`4.0–6.0 s`** (`121–185 f @ 30 fps`) | `--strength 0.85 --end-strength 0.65` |
| `locomotion` | 行走位移 | Stepping across threshold, walking a path, boarding/rowing, turning into stride | Clear open travel path and `screen_direction`; torso angled into stride with natural arm/sleeve swing | **`4.5–6.0 s`** (`137–185 f @ 30 fps`) | `--strength 0.82 --end-strength 0.48` |
| `deliberate_hold` | 蓄势定格 | Intentional suspense freeze or quiet contemplation carried by living atmosphere (wind, rain, flame, water ripples) | Minimal deliberate body shift (`hold_reason` or `endpoint_delta_type: deliberate_hold`); strong living environmental motion | **`4.0–6.5 s`** | `--strength 0.92 --end-strength 0.72` |

### Why Lock-the-World / Free-the-Body matters on LTX-2.3

Combining a large full-body posture shift (`wide_pose`) with a simultaneous big camera zoom or perspective jump inside a single `4–6 s` clip overwhelms distilled 8-step LTX-2.3: the model either freezes the body and only zooms, or inserts a sudden mid-clip hard cut to satisfy both endpoints.

- **Rule:** On `wide_pose` shots, set `endpoint_delta_type: "same_frame_acting"` and keep `camera_move: "locked_still"` (or at most an imperceptible breath), keeping room/cliff perspective and grounded foot placement aligned between `first.png` and `last.png`.
- Put bold camera choreography (`pull_back_reveal`, `crane_rise`, `lateral_track`, `pan_sweep`, `arc_orbit`) on scenic vistas, `locomotion`, or `subtle_micro` shots when the beat calls for a moving view; retain purposeful holds and [verify the view against the set](camera-recipes.md#verify-the-view-against-the-set).

## 4. Duration sweet spot & Action-Detail-Reaction coverage

- **Character acting sweet spot:** **`4.0–6.0 s`** (`121–185 f @ 30 fps`). `--plan-clips` warns (`acting_beat_long: true`) above **`7.5 s`**.
- **Scenic camera glides:** **`6.0–10.0 s`**.
- **Never stretch one character endpoint pair over `9–13 s`:** Distilled video models exhaust planned motion in the first half and collapse into dead-tail blinking/freezing or ghosting in the second half.
- **Coverage splitting formula:** When a verse couplet or appreciation passage lasts `9–15 s`, split it under the same `"beat": <N>` into **`Action (4–5 s)` → `Detail / Insert (3–4 s)` → `Reaction / Spatial Release (4–6 s)`** (e.g., wide posture shift → close-up hand/cup/page/eye beat → scenic exhale or listener response).

## 5. Curated classical-poetry acting archetypes

Adapt these five reusable archetypes to each poem's dynasty, cast, and emotion:

1. **Exuberant Release / Level-Break (`豪放外放·起身舒展`)** — `acting_span: "wide_pose"` · `4.0–5.0 s`
   - *Blocking:* Oblique `35°–45°` table-corner staging; actor starts coiled forward, one palm bracing the table edge, off-hand holding wine vessel low.
   - *Endpoints:* `first.png` coiled forward anticipation with grounded feet → `last.png` tall upright chest-open hoist, cup raised high above shoulder line, wide sleeve flaring outward against open space, identical room perspective & foot placement.
   - *LTX single-take prompt:* `"In one unbroken continuous fluid motion with zero cuts, he pushes off the lacquer table corner with his left palm, uncoiling smoothly upward to full height as his right arm sweeps the bronze cup aloft in a bold diagonal arc; his wide robe sleeve trails and billows cleanly behind the rising wrist while warm lantern light glides across his jubilant face."`
2. **Burden & Endurance / Full-Body Weight Transfer (`沧桑负重·重心抬升`)** — `acting_span: "wide_pose"` · `4.0–5.5 s`
   - *Blocking:* Elevated cliff/terrace three-quarter angle with strong wind direction across the frame.
   - *Endpoints:* `first.png` bowed spine leaning breathless onto rough parapet/rock, one hand pressed against chest → `last.png` standing on the exact same stone footprint, spine lifted upright into the gale, hand dropped from chest to cloak hem/staff, chin raised toward distant river/valley, white hair and sleeves streaming downwind.
   - *LTX single-take prompt:* `"In one unbroken continuous fluid motion with zero cuts, he draws a deep breath and presses off the stone ledge, slowly straightening his bowed spine upward into the autumn gale on the same grounded footing as his hand leaves his chest to fall beside his hip; gusts whip his long sleeves and loose gray hair steadily downwind while his gaze lifts toward the vast valley."`
3. **Intimate Psychological Collapse / Micro-Release (`幽微心绪·泄力微表演`)** — `acting_span: "wide_pose"` (seated collapse) or `"subtle_micro"` · `4.0–5.5 s`
   - *Blocking:* `45°` oblique armchair/desk angle framing warm lamp on one side and cool moonlit window/door behind the actor's shoulder.
   - *Endpoints:* `first.png` leaning forward over warm-lit Xuan paper/letter/object, fingers lifting corner → `last.png` paper slipped flat to desk, hands sliding back along wooden armrests, spine sinking heavily against chair back, head tilting up toward cool moonlight.
   - *LTX single-take prompt:* `"In one unbroken continuous fluid motion with zero cuts, his fingers release the warm Xuan paper corner so the page settles flat onto the desk, his palms slide smoothly back onto the carved armrests, and his shoulders and spine sink gently into the chair back as his chin tilts upward into the cool moonlight while the oil-lamp flame flickers softly."`
4. **Staggered Two-Person Exchange (`双人错位呼应`)** — `acting_span: "subtle_micro"` · `4.5–6.0 s`
   - *Blocking:* Foreground actor angled three-quarter rear/side on one third; midground counterpart turned directly toward them across diagonal depth.
   - *Endpoints:* Primary actor executes one clean single-axis gesture (raising cup, offering scroll, turning wrist); listener shifts gaze, inclines head, and relaxes shoulders in quiet receipt.
   - *Guard:* Name the active gesturing character first in both `characters[]` and prompt; give the listener an explicit closed/grounded hand state.
5. **Threshold & Journey Locomotion (`行旅过境·步态跟拍`)** — `acting_span: "locomotion"` · `4.5–6.0 s`
   - *Blocking:* Diagonal lane, stone steps, wooden pier, or doorway opening cleanly along the declared `screen_direction`.
   - *Endpoints:* Weight shifted onto lead foot entering frame → settled two steps forward with natural opposite-arm/sleeve counter-swing and hem inertia.
   - *Guard:* Always inspect a dense `5–6 fps` zoomed footstep strip to reject reverse foot slides ("moonwalks").

## 6. LTX-2.3 single-take biomechanical prompting & anti-snap engineering

Empirically verified on distilled LTX-2 / LTX-2.3 with `--end-image`:

1. **Unbroken continuous phrasing (NO segmented cut triggers on LTX):**
   - **NEVER** write segmented temporal connectors (`"For the first second ... Then ... Finally ..."` or `[0-2s] / [2-5s]`) when driving LTX-2.3 with `--end-image` — combined with high `end_strength`, segmented phrasing tricks 8-step distilled LTX into inserting a **sudden mid-clip hard cut or pose snap**. (Reserve `[0-2s] / [2-5s]` brackets strictly for Google Flow `omni-1.2`.)
   - **DO** write one unbroken continuous biomechanical chain tracing **weight transfer → core/spine → arms/hands → secondary cloth/hair/prop lag**, opening with `"In one unbroken continuous fluid motion with zero cuts, ..."` on `wide_pose` shots.
2. **Adaptive `strength` & `end_strength` (`--acting-span`):**
   - Over-clamping (`strength >= 0.92`, `end_strength >= 0.72`) on a `wide_pose` arc causes mid-clip snaps or frozen bodies; dropping `--end-image` completely causes off-axis drift and missed endings.
   - Use **`--acting-span <wide_pose|subtle_micro|locomotion|deliberate_hold>`** in `gen_ltx2_i2v.py` (auto-read from `--continuity-spec` when `--acting-span auto`):
     - `wide_pose`: `strength = 0.82`, `end_strength = 0.45` (`0.80–0.84` / `0.40–0.50` sweet spot).
     - `subtle_micro`: `strength = 0.85`, `end_strength = 0.65`.
     - `locomotion`: `strength = 0.82`, `end_strength = 0.48`.
     - `deliberate_hold`: `strength = 0.92`, `end_strength = 0.72`.
3. **Anti-dampening cap (`<= 2` slow/soft adverbs):** `gen_ltx2_i2v.py` warns (`over_dampened_prompt`) at **`>= 3`** dampening adverbs (`locked / steady / gently / softly / calmly / slowly / subtle / faint / unhurried / lazily / quietly / serene`). Replace mood adverbs with crisp physical verbs (`uncoils`, `braces`, `sweeps`, `releases`, `settles`, `pivots`, `straightens`).
4. **Compact I2V continuity (`--compact-continuity`):** At `CFG = 1.0`, appending 150+ words of static facial/collar/button locks dilutes motion verbs. Because approved `first.png` and `last.png` pixels already anchor appearance, pass `--compact-continuity` (enabled automatically by `gen_ltx2_i2v.py` when `--acting-span` is a character acting span) to append only a concise 1-sentence identity/set/prop lock plus `entry_state` / `exit_state`.
5. **Anti-snap negative terms:** Keep `hard cut, jump cut, sudden snap, teleporting limb` in LTX negative prompts (included by default in `gen_ltx2_i2v.py`).

## 7. Automated preprocessing & production acting QA

- **Preprocessing `plan` (`storyboard.py`):** Emits `acting_warnings` for invalid `acting_span`, occupied non-finale shots missing physical `storyboard.acting_arc` (or using abstract emotion-only adjectives), `wide_pose` paired with `deliberate_hold` or simultaneous `camera_progression` zoom risk, and repeated static frontal/parallel-table blocking cues.
- **Preprocessing `review` (`frame_review.py`):** Measures full-frame `mad` plus **`center_mad`** (inner 60%) vs **`border_mad`** (outer frame ring) on each shot pair, flagging `camera_only_fake_motion` on occupied non-hold shots when outer borders shift strongly (`border_mad >= 10.0`) while the central character stays nearly frozen (`center_mad < 5.0` or `center_mad / border_mad < 0.45`).
- **Production `motion` (`check_consistency.py motion`):**
  - Uses a **perimeter-ring similarity estimator (`4×4` outer 12 textured tiles)** for `shake_rms_px`, `max_hitch_px`, and `bg_wobble_rms_px`, so energetic medium/close-up human acting occupying central tiles does NOT false-fail as camera shake or background boiling, while true camera jitter and scene-wide diffusion boiling still hard-fail.
  - Emits an informational **`dead_tail_freeze`** warning when a `>= 4.5 s` clip has healthy motion in its first 65% (`body_motion_mad >= 4.0`) but drops dead in its final 35% (`tail_motion_mad < 1.8` and `tail_to_body_ratio < 0.25`) — signaling a shot that should be shortened or split into `4–6 s` coverage cuts.
