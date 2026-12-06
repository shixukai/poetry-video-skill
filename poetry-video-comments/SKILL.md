---
name: poetry-video-comments
description: Draft, audit, and publish authorized creator replies to viewer comments on published classical Chinese poetry videos across Douyin, Toutiao, Fanqie Novel, Bilibili, Xiaohongshu, and WeChat Channels (on request). Enforces natural human voice with zero AI-comment traces, endlessly varied sentence structures, platform-appropriate emojis, lighthearted humorous wit, and careful de-escalation or creator-hold gates for unfriendly comments. Not for storyboarding (poetry-video-preprocessing), production (poetry-video-production), or video upload, archival, and performance retrospectives (poetry-video-publishing).
---

# Classical Chinese Poetry Video Comments

Manage creator interaction in the comment section of published classical Chinese poetry videos: triage viewer comments, write natural human replies with zero AI traces and rich sentence variety, handle unfriendly or sensitive comments with extra care, audit every batch before delivery or submission, and publish authorized replies cleanly across supported platforms.

> **Scope & progressive loading:** Load [style-and-variety.md](references/style-and-variety.md) when drafting replies, [unfriendly-comments.md](references/unfriendly-comments.md) whenever any critical, snarky, hostile, factual-dispute, or sensitive comment appears, and [platform-workflows.md](references/platform-workflows.md) when reading or posting in live creator-center tabs. Do not load preprocessing, art, I2V, or video-publishing upload guides.

## 1. Entry, profile & execution modes

Before drafting or posting a session's replies, run `python -X utf8 "<skill_dir>/scripts/comments_profile.py" --effective` to resolve bundled defaults merged with any optional local creator profile (`POETRY_VIDEO_COMMENTS_CONFIG_DIR/comments-profile.local.json`, or fallback `POETRY_VIDEO_PUBLISHING_CONFIG_DIR/comments-profile.local.json` when present) and read `notes` (`comments-notes.local.md`) if returned. If an explicit profile directory is configured with a broken file, report the error instead of guessing account preferences.

- **Privacy & repo boundary:** Never store viewer usernames, exported comment logs, account IDs, screenshots, or private persona notes inside this repository. Keep temporary batch JSONs in a local scratch/work folder outside the skill tree.
- **Authentic creator scope only:** Reply only to real viewer comments on the creator's own poetry works. Never fabricate viewer comments, run sockpuppet threads, or spam other creators' comment sections.
- **Two operating modes:**
  1. **Draft & Review Mode (default):** Used whenever comments are pasted, screenshotted, exported, or inspected on a platform without explicit live-post authorization. Triage, draft, audit via `audit_replies.py`, and present copy-ready replies grouped by risk tier (`Ready Friendly/Neutral` · `Creator Review Required [U1–U5 / Solemn]` · `Recommended Like-Only / Skip`).
  2. **Authorized Live Posting Mode:** Used only when the creator explicitly authorizes posting replies on a named authenticated platform/account. Still draft and audit the full visible batch first, confirm the batch before posting (unless the creator explicitly pre-authorized posting `friendly`/`neutral` replies directly), and **always hold `U1–U5` comments and any hide/delete/block/report actions for explicit item-by-item creator confirmation**.

## 2. Triage every comment before writing

Not every comment wants a full paragraph—and some comments should never receive a public reply at all. Classify each comment first:

| Category | Meaning | Default action | Tone rule |
| --- | --- | --- | --- |
| `friendly` | Praise, poem-line quoting, joke/meme, next-poem request, art/voice detail, nostalgia | `reply` (or `like_only` for pure repetitive 1-word praises in huge batches) | Lighthearted, cheerful, witty, approachable |
| `neutral` | Factual question, casual remark, "is this AI?", curiosity about history/edition | `reply` | Breezy, candid, zero defensiveness, zero lecturing |
| `solemn` | Genuine personal grief, bereavement, homesickness, heavy life reflection | `reply` (brief) or `like_only` | **Switch humor OFF immediately.** Reply with 1–2 quiet, sincere, understated human sentences; zero laughing emojis, zero hollow comfort templates |
| `U1` | Sharp but substantive critique (polyphone misread, date/costume error, hand artifact, textual debate) | `reply` **after fact-check & creator confirmation** | Calm, graceful, honest; own real mistakes lightly, welcome valid alternate readings |
| `U2` | AI-skepticism or taste criticism (`又是AI`, `配音不好听`, `画风塑料`) | Light disarm, breezy exit, or `skip` (**creator confirmation**) | Zero defensiveness, zero explaining "how hard AI is", zero begging |
| `U3` | Snark, nitpicking, mild provocation (`就这？`, `李白棺材板压不住了`) | Soft judo (`四两拨千斤`) or `skip` (**creator confirmation**) | Never match heat, never fire back sarcastically (`你行你上`), never write an essay |
| `U4` | Pure abuse, profanity, personal insults, hate speech, deliberate flame-bait | `skip` or `moderate_pending_approval` (**never draft a public comeback**) | Engaging boosts the troll's algorithmic weight; wait for creator to authorize hide/delete/report/block |
| `U5` | Copyright accusation, political/historical trap, scam/spam link, legal dispute | `moderate_pending_approval` / escalate (**creator only**) | Never improvise legal, copyright, or political statements |

## 3. Natural human voice, zero AI traces & endless sentence variety

Read [style-and-variety.md](references/style-and-variety.md) for the full 16-shape catalog, side-by-side anti-AI rewrites, and platform-native emoji table. Enforce every invariant below:

- **Channel comment persona:** Inside the film, the channel is restrained and literary. In the comment section, drop the podium and chat like a witty, warm tea-table friend who genuinely loves poetry—playful, quick on the uptake, lightly self-deprecating, culturally sharp without lecturing (`有文化但不端着、幽默但不低俗、接梗但不油腻`).
- **Zero AI comment traces:**
  - **Ban the 3-part AI bot formula:** never write `[Canned thanks] + [Paraphrase viewer's comment] + [Promise to keep working hard / generic wish]` (e.g., `感谢您的认可！您说得太有道理了，以后会继续努力做出更好的作品，祝您生活愉快！`).
  - **Ban customer-service & PR stiffness:** avoid `感谢您的支持`, `宝贵意见`, `深表歉意`, `不好体验`, `敬请期待`, `持续关注`, `一起感受古诗词的魅力`, and unnecessary `您` in casual banter.
  - **Ban LLM & textbook tics:** avoid contrastive flips (`不是……而是……`, `与其说……不如说……`, `表面……实则……`), summary colons (`说白了：`, `核心在于：`), stacked em-dashes, exam jargon (`诗眼`, `颈联`, `表现了作者`), and hollow sentiment (`穿越千年`, `读懂了人生`, `灵魂共鸣`).
  - **Brand & pipeline safety:** never mention benchmark studio names (`追光`, `Light Chaser`, `Pixar`, `皮克斯`, `Ghibli`, `吉卜力`, `Disney`, `迪士尼`) or internal tool names (`LTX`, `Qwen`, `HyperFrames`). If a viewer asks whether AI was used, answer casually and honestly without defensiveness.
- **Radical sentence-structure variety (`句型千变万化`):**
  - Draft the **entire batch together** so replies complement each other across the thread instead of cloning one cadence.
  - Rotate across distinct sentence shapes—ultra-short 3–10-char zingers, self-deprecating behind-the-scenes asides, playful rhetorical toss-backs, ancient-modern poet riffs, direct detail catches (skipping all greetings), whisper/conspiracy lines, deadpan literal jokes, micro-fragments, role-reversal handoffs, half-line poetry riffs, and crisp honest nods.
  - **Break batch uniformity:** never start two adjacent replies with the same opening (`哈哈`, `谢谢`, `确实`, `对`, `哇`, `这句`), never reuse the same sentence shape back-to-back, vary punctuation naturally (don't stamp every reply with `！` or formal trailing `。`), and spread lengths across short punches, medium banter, and occasional longer stories.
- **Appropriate, platform-native emojis (`适当带上表情`):**
  - Use emojis on roughly **30%–65%** of friendly/playful replies in a batch—never 0% (too dry) and never mechanically tacked onto the end of 100% of replies.
  - Vary placement (standalone reaction, mid-sentence beat, end accent, or pure text with no emoji).
  - Match each platform's exact emoji syntax (e.g., Douyin `[捂脸]` `[狗头]` `[笑哭]`; Bilibili `[doge]` `[妙啊]` `[脱单doge]`; Xiaohongshu `[笑哭R]` `[偷笑R]` `[抱拳R]`; standard Unicode where appropriate). **Never leak one platform's bracket code onto another platform.**
  - Skip laughing/playful emojis on `solemn`, `U4`, `U5`, and genuinely angry `U1`–`U3` replies.

## 4. Extra care for unfriendly comments (`U1–U5`)

Whenever a batch contains any unfriendly, skeptical, critical, or sensitive comment, load [unfriendly-comments.md](references/unfriendly-comments.md) before drafting:

1. **Verify facts first (`U1`):** Never blindly apologize for a true reading and never defensively deny a real mistake. For pronunciation, verse text, or historical catches, check the actual poem and note which published surface is involved (`publication_text` vs burned-in `captions` vs audible `narration`—never promise a quick edit to burned-in video or audio as if it were editable caption text).
2. **Never argue or counter-attack:** Banned escalations include `你行你上`, `爱看不看`, `不爱看别看`, `杠精`, `键盘侠`, `没文化`, `先看清楚再说`, or passive-aggressive `您说得都对`.
3. **Cold-shoulder beats feeding trolls (`U4`):** Pure insults and flame-bait get `skip` or `moderate_pending_approval`, never a witty dunk that feeds engagement algorithms.
4. **Hard confirmation gate:** Every `U1–U5` reply draft and every moderation recommendation (`hide` / `delete` / `report` / `block`) requires explicit creator confirmation before execution.

## 5. Mandatory batch audit before delivery or posting

Stage the planned reply batch as UTF-8 JSON outside the skill tree (schema in [reply-batch-template.json](assets/reply-batch-template.json)) and run:

```bash
python -X utf8 "<skill_dir>/scripts/audit_replies.py" "<path/to/reply_batch.json>"
```

- Pass `--strict` when auditing a live posting batch to treat warnings as blocking until reviewed.
- Fix every `fail` finding (AI clichés, LLM tics, brand/studio leaks, defensive escalations, unconfirmed `U4`/`U5` replies, solemn-thread laughing emojis, cross-platform emoji mismatches, or cloned replies) before showing final replies or typing into any platform box.
- Review every `warn` finding (repeated openings, adjacent identical shapes, flat length band, 0% or 100% trailing emoji uniformity, or viewer-comment parroting) and diversify the batch until it reads like one lively human sitting in the comment section.

## 6. Live platform posting discipline

When authorized to operate live creator-center tabs, load [platform-workflows.md](references/platform-workflows.md) and enforce:

- **Ungrouped tabs:** Reuse an existing authenticated creator-center tab; never create Chrome tab groups (ungroup only that tab if Chrome auto-grouped it).
- **Dedup before replying:** Check whether the creator has already replied to a comment thread before drafting or typing—never double-reply.
- **Target verification:** Confirm the exact work title, commenter handle/snippet, and focused reply box match the intended item before clicking send.
- **Human pacing & Xiaohongshu caution:** Space live replies naturally (avoid rapid-fire robotic bursts). For Xiaohongshu, default to draft + paste-ready handoff unless the creator explicitly authorizes live reply clicks on the open tab.
- **Uncertain-send stop rule:** If a submit click times out or its UI confirmation is ambiguous, **stop and report uncertainty to the creator** instead of blind-retrying and causing duplicate replies.
