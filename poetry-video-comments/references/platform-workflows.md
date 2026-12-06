# Platform Comment Workflows & Live Posting Discipline

Load this guide when inspecting or posting replies in live platform creator centers or delivering platform-specific copy handoffs.

## 1. Browser tab & session rules (all platforms)

Consistent with `poetry-video-publishing`:
- **Reuse an existing authenticated tab:** Use an existing logged-in creator-center tab on the target platform. Open a plain new tab only if no suitable tab exists.
- **Never create Chrome tab groups:** Operate from ungrouped tabs only. Check group state before interacting; if Chrome auto-grouped the tab, remove only that tab from the group first.
- **Account & work verification:** Confirm the logged-in account and target video title (`赏析版` vs `朗诵版`, poem title) match the creator's authorization before typing a single character.

## 2. Standard live-reply loop

1. **Read & capture visible comments first:** Collect the visible batch (commenter handle, comment snippet, whether already replied to by the creator, parent thread context, timestamp). Keep raw comment captures strictly in local scratch outside this skill repository.
2. **Dedup check (mandatory):** Skip any comment that already shows a creator reply (`作者回复` / `UP主觉得很赞` + existing author reply / `作者已回复`), unless the viewer posted a new follow-up reply asking a fresh question.
3. **Batch draft & audit BEFORE typing reply #1:**
   - Triage every item (`friendly`, `neutral`, `solemn`, `U1`–`U5`).
   - Draft all replies together so sentence shapes, openings, lengths, and emojis vary naturally across the whole comment section.
   - Stage the temporary batch JSON outside the skill tree and run:
     `python -X utf8 "<skill_dir>/scripts/audit_replies.py" "<batch.json>" --strict`
   - Fix all failures and diversity/AI-tone warnings.
4. **Creator confirmation gate:**
   - Present the audited batch grouped by:
     1. Ready friendly/neutral replies (`reply` / `like_only`),
     2. Held items requiring explicit creator decision (`U1`–`U5`, `solemn`, and any `hide`/`delete`/`report`/`block` recommendations).
   - Post friendly/neutral replies only after creator approval (or when the creator explicitly pre-authorized posting `friendly`/`neutral` replies for this session).
   - **Never post `U1–U5` replies or click hide/delete/block/report without explicit item-by-item creator confirmation.**
5. **Verified, human-paced submission:**
   - Click `回复` on the exact target comment row, verify the focused input box belongs to that commenter/thread, enter the approved reply text, and verify any platform bracket emoji rendered cleanly (or select it via the platform emoji picker).
   - Pause naturally between submissions (`~8–25 s` recommended; avoid rapid-fire robotic bursts and take a pause after ~15 replies to avoid platform anti-spam throttling).
   - **Uncertain-send stop rule:** If a `发送` / `回复` click freezes, times out, or produces an ambiguous response, **STOP on that item and report it as `uncertain` to the creator**—never blindly click send again and create duplicate replies.

## 3. Platform-specific notes

### 3.1 Douyin Creator Center (`抖音创作者中心`)
- **Where:** `互动管理` → `评论管理` (filter by work or `未回复` when available).
- **Length & tone:** Crisp mobile-first replies (`4–48` chars ideal; `<= 100` safe). Douyin audiences respond great to quick wit, self-deprecation, and poet memes.
- **Emojis:** Native bracket codes (`[捂脸]`, `[狗头]`, `[笑哭]`, `[机智]`, `[偷笑]`, `[抱拳]`, `[赞]`, `[思考]`) or Unicode (`😂`, `👀`, `🍵`, `🙏`). Verify bracket conversion in the web composer or select from the picker.
- **Like-only option:** For repetitive 1-word praise (`好听`, `好看`, `赞`) in large batches, using `点赞` (`like_only`) on some and witty replies on specific/conversational comments feels far more human than replying to 50 one-word praises identically.

### 3.2 Toutiao Creator Center (`头条号创作平台`) & Fanqie Novel (`番茄小说`)
- **Where:** `互动管理` → `评论管理` (Toutiao); creator comment panel (Fanqie Novel).
- **Length & tone:** Readers skew slightly older and more discussion-oriented; keep the same lighthearted, witty warmth, with slightly clearer phrasing and fewer obscure youth-slang memes. `6–55` chars ideal.
- **Emojis:** Use Douyin/Toutiao-compatible tokens (`[捂脸]`, `[狗头]`, `[笑哭]`, `[抱拳]`, `[赞]`) or clean Unicode (`🍵`, `🙏`, `😂`). Never use Xiaohongshu `[xxxR]` or Bilibili `[doge]`/`[妙啊]` tokens.

### 3.3 Bilibili Creator Center (`哔哩哔哩创作中心`)
- **Where:** `互动管理` → `评论管理` (note that `赏析版` and `朗诵版` are separate BVs—always verify which edition the comment belongs to before referencing commentary vs pure recitation!).
- **Length & tone:** Bilibili commenters love playfulness, lore catches, sharp eyes (`课代表`, `细节党`, `催更`), and witty banter (`4–58` chars ideal).
- **Emojis:** Native Bilibili tokens (`[doge]`, `[妙啊]`, `[笑哭]`, `[脱单doge]`, `[偷笑]`, `[滑稽]`, `[捂眼]`, `[支持]`, `[打call]`, `[抱拳]`) render natively. Never paste Xiaohongshu `[xxxR]` tokens here.
- **Edition awareness:** If a viewer comments under `朗诵版` asking "why is there no explanation?", reply lightly pointing them to the `赏析版` on the channel homepage (`纯享朗诵版负责洗耳朵，带讲解的赏析版在主页隔壁躺着呢[doge]`).

### 3.4 Xiaohongshu (`小红书创作服务平台`)
- **Cautious handoff posture:** Consistent with `poetry-video-publishing`, default to **Draft & Copy-Ready Handoff** (grouping audited replies by commenter snippet so the creator can paste/send directly, or pasting only into a reply box focused by the creator). Operate live send clicks on Xiaohongshu only when the creator explicitly authorizes live posting on an open authenticated tab.
- **Tone & emojis:** Warm, aesthetic, playful, slightly closer/conversational (`5–50` chars ideal). Native Xiaohongshu tokens use the `R` suffix (`[笑哭R]`, `[偷笑R]`, `[捂脸R]`, `[抱拳R]`, `[赞R]`, `[喝奶茶R]`, `[暗中观察R]`)—never use Bilibili `[doge]` or `[妙啊]` here.

### 3.5 WeChat Channels (`微信视频号`, on request)
- **Where:** `互动管理` → `评论管理`.
- **Tone & emojis:** Friendly, warm, witty, accessible across age groups; WeChat native tokens (`[捂脸]`, `[破涕为笑]`, `[偷笑]`, `[机智]`, `[抱拳]`, `[旺柴]`, `[愉快]`) or Unicode.
