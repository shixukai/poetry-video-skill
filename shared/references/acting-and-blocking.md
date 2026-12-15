# Character Blocking, Acting Choreography & LTX-2.3 Motion Craft

Single shared directing reference for `poetry-video-preprocessing` (shot blocking, dynamic keyframe staging, `acting_span` selection, endpoint delta review) and `poetry-video-production` (single-take biomechanical prompting, adaptive LTX-2.3 `strength`/`end_strength`, compact I2V continuity, and foreground-safe motion QA).

All choreography obeys the channel's [shared visual invariants](episode-standards.md#shared-visual-invariants), [art bible](art-bible.md), and [camera recipes](camera-recipes.md).

## 1. Core directing law: Pose tells the story BEFORE animation starts

Before blaming the generator, check the staging of `first.png` and `last.png`:

- **Turnaround regression (`定妆三视图姿态`):** Neutral straight-backed standing posture in center frame with arms hanging symmetrically at the sides.
- **News-anchor desk (`主播台正面坐姿`):** Character squared dead-front behind a horizontal desk parallel to the bottom frame edge.
- **Repeated parallel tables (`“最后的晚餐”式平行长桌`):** Consecutive shots lined up parallel to the camera plane with flat single-plane spacing.
- **Camera-only fake motion:** On an active beat, zooming or pushing the camera between `first.png` and `last.png` while the character's spine, head, shoulders, and hands remain frozen.

**Start with a task, not an emotion.** What is the person already trying to do? Which cue in the poem or approved scene changes that intention? What will the viewer actually see them do, resist or stop doing? If the same gesture fits every line, find a more specific response. Do not invent a prop or a new plot to create movement.

## 2. Stage the performance

- **Draw one instant at a time.** Use the cast sheet for identity and costume, not pose. In `storyboard.blocking`, place the actor’s support, target and line of sight. Make the decisive contact, silhouette or gaze legible at phone width. Use an oblique angle or depth separation when it helps; a deliberate frontal confrontation is not a turnaround pose.
- **Give the action timing.** In `storyboard.acting_arc`, name what leads, what resists or follows, and where the effort ends. A planted palm can take the load before the chest rises; a hand can stop sharply while the sleeve settles. For a small reaction the hand may stop *instead of* the body turning. Pick the telling contrast, not an inventory of moving joints or three equal poses. Draw the entry in `first.png` and the achieved state in `last.png`. Let the result read before the cut, not only on the final frame.
- **Keep contact credible.** Anchor a loaded foot, palm or prop until the weight transfers or the grip releases. Give a reaching hand a clear path; keep the response visible against its support. In travel, follow the established screen direction. Do not slide a figure across the ground.
- **Share the frame.** Name the active character first in `characters[]` and in the prompt. Separate the figures in depth along a shared eyeline. Keep the listener’s hands accounted for; let the listener take over when the cue reaches them rather than making both bodies move in unison.

## 3. `acting_span` taxonomy & the Lock-the-World / Free-the-Body law

Declare `acting_span` on every occupied non-finale shot in `keyframes_spec.json` (`storyboard.blocking` records the Chinese staging geometry and `storyboard.acting_arc` records the visible physical beat):

| `acting_span` | Chinese label | Use when | Endpoint staging law (`first.png` → `last.png`) | Recommended duration | LTX-2.3 preset (`--acting-span`) |
| --- | --- | --- | --- | --- | --- |
| `wide_pose` | 大姿态转换 | Full/upper-body level break, rising/collapsing spine, sweeping toast/sleeve arc, major weight transfer | **Lock-the-World / Free-the-Body:** lock camera framing, set perspective, lighting, and grounded foot placement across `first.png` & `last.png`; put 100% of the visual delta into spine, shoulders, arms, sleeves, and expression | **`4.0–5.5 s`** (`121–169 f @ 30 fps`) | `--strength 0.82 --end-strength 0.45` |
| `subtle_micro` | 细腻微表演 | Seated or close-up psychological turn: gaze drop/lift, finger release, page slip, breath/shoulder settle, `<= 90°` head turn | Pair clear micro-pose & expression delta with either `locked_still` or one gentle camera move (`slow_dolly_in`, `rack_focus`, `tilt_follow`) | **`4.0–6.0 s`** (`121–185 f @ 30 fps`) | `--strength 0.85 --end-strength 0.65` |
| `locomotion` | 行走位移 | Stepping across threshold, walking a path, boarding/rowing, turning into stride | Clear open travel path and `screen_direction`; torso angled into stride with natural arm/sleeve swing | **`4.5–6.0 s`** (`137–185 f @ 30 fps`) | `--strength 0.82 --end-strength 0.48` |
| `deliberate_hold` | 蓄势定格 | A person waits, listens or withholds a response while the scene stays alive | Minimal deliberate body shift (`hold_reason` or `endpoint_delta_type: deliberate_hold`); the actor holds while the planned camera or environment changes | **`4.0–6.5 s`** | `--strength 0.92 --end-strength 0.72` |

### Why Lock-the-World / Free-the-Body matters on LTX-2.3

Combining a large full-body posture shift (`wide_pose`) with a simultaneous big camera zoom or perspective jump inside a single `4–6 s` clip overwhelms distilled 8-step LTX-2.3: the model either freezes the body and only zooms, or inserts a sudden mid-clip hard cut to satisfy both endpoints.

- **Rule:** On `wide_pose` shots, set `endpoint_delta_type: "same_frame_acting"` and keep `camera_move: "locked_still"`, keeping room/cliff perspective and grounded foot placement aligned between `first.png` and `last.png`. LTX adds a fixed-camera instruction and rejects explicit camera directions on this span. Describe the actor's motion, not the camera's.
- Put bold camera choreography (`pull_back_reveal`, `crane_rise`, `lateral_track`, `pan_sweep`, `arc_orbit`) on scenic vistas, `locomotion`, or `subtle_micro` shots only where the move reveals something; respect the [camera budget](camera-recipes.md).

## 4. Duration and coverage

Aim for `4.0–6.0 s` for acting and `6.0–10.0 s` for scenic glides. When `--plan-clips` flags `acting_beat_long` (above `7.5 s`), check for dead time. Cover a long passage under the same `beat` rather than stretching one endpoint pair over `9–13 s`. Cut when the audience needs a different piece of information. Action → detail → reaction is one option, not a required shot list. Stay with the actor if the change reads better without a cut.

## 5. Direct the sequence

Read each edition in **play order**, including inserts. Follow the actor’s task from one appearance to the next, not just consecutive shot numbers.

1. **Continue or change the task.** Carry the [visible state](continuity-bible.md) through the cut: which hand, how far into the reach, where the weight and gaze landed. If cutting during movement, resume from that phase, not a fresh wind-up. If the beat is finished, show its consequence, a new obstacle or the other person’s response. Put the reason for the change of attention in `cut_reason`.
2. **Compare the rhythm and the result.** Do adjacent beats amount to the same gaze lift, nod or sleeve sweep, even with different words, angles or backdrops? Keep a deliberate echo when its changed context is legible. Otherwise combine redundant coverage or redirect the action. Two `subtle_micro` shots can do different work; there is no quota for gestures or spans.
3. **Let stillness mean something.** Establish what the person is waiting for or holding back, and what changes around them. Use `deliberate_hold` for that choice, never to excuse a failed performance, duplicate frames or a padded tail. A cutaway, drifting mist or zoom cannot stand in for an actor’s missing decision.

For example, in a farewell already staged beside a boat, do not ask for three versions of “looks into the distance”. A possible storyboard:

> 岸上的人伸出手，船头的人俯身去接。船已离岸，特写里两只手还差一点就能碰到，缝里露出的水面却越来越宽。切回时，他的手还悬在原处，指尖先松下来，手臂才垂下，视线仍留在岸上。

The widening gap explains why the gesture breaks off. Keep that gap and the unfinished reach in the edit; removing either can turn the release into an unexplained arm swing.

## 6. LTX-2.3 single-take biomechanical prompting & anti-snap engineering

For distilled LTX-2 / LTX-2.3 with `--end-image`:

1. **Unbroken continuous phrasing (NO segmented cut triggers on LTX):**
   - **NEVER** write segmented temporal connectors (`"For the first second ... Then ... Finally ..."` or `[0-2s] / [2-5s]`) when driving LTX-2.3 with `--end-image` — combined with high `end_strength`, segmented phrasing tricks 8-step distilled LTX into inserting a **sudden mid-clip hard cut or pose snap**. (Reserve `[0-2s] / [2-5s]` brackets strictly for Google Flow `omni-1.2`.)
   - Translate the planned action into one continuous physical phrase. On `wide_pose`, open with `"In one unbroken continuous fluid motion with zero cuts, ..."`. For a restrained reaction, describe what stays supported as the action changes: `"His outstretched fingers slacken, the arm sinking under its own weight while his gaze stays on the bank."` Use only visible cues. Do not paste the whole storyboard into the generator.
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

- **Before drawing:** `plan` and `preview` list affected shot IDs in `acting_blockers` and explain them in `acting_warnings`. The [same design check](../scripts/acting_plan.py) blocks new or redrawn occupied narrative shots selected for `image-job` (pilot/frame) or direct Qwen, not reading an approved package. Declare one `acting_span` per such shot. For active spans provide `camera_move`, `endpoint_delta_type`, `storyboard.blocking` and `storyboard.acting_arc`; enforce the locked pair above for `wide_pose`. For intentional stillness use `deliberate_hold` with a reason or matching delta (identical pixels require the reason). Abstract wording and repetitive staging remain coaching warnings. `acting_repeat` compares copied arcs for the same lead in the same continuous scene per edit, even across inserts. It cannot judge paraphrases, intention or rendered motion; check the [sequence](#5-direct-the-sequence) even when the list is empty. Passing design checks does not certify movement: apply [Gate 3](quality-and-consistency-gate.md#first-view-check).
- **Preprocessing `review` (`frame_review.py`):** Measures full-frame `mad` plus **`center_mad`** (inner 60%) vs **`border_mad`** (outer frame ring) on each shot pair, flagging `camera_only_fake_motion` on occupied non-hold shots when outer borders shift strongly (`border_mad >= 10.0`) while the central character stays nearly frozen (`center_mad < 5.0` or `center_mad / border_mad < 0.45`).
- **Production `motion` (`check_consistency.py motion`):**
  - Uses a **perimeter-ring similarity estimator (`4×4` outer 12 textured tiles)** for `shake_rms_px`, `max_hitch_px`, and `bg_wobble_rms_px`, so energetic medium/close-up human acting occupying central tiles does NOT false-fail as camera shake or background boiling, while true camera jitter and scene-wide diffusion boiling still hard-fail.
  - Emits an informational **`dead_tail_freeze`** warning when a `>= 4.5 s` clip has healthy motion in its first 65% (`body_motion_mad >= 4.0`) but drops dead in its final 35% (`tail_motion_mad < 1.8` and `tail_to_body_ratio < 0.25`) — signaling a shot that should be shortened or split into `4–6 s` coverage cuts.
