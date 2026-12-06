# Unfriendly & Sensitive Comment Handling Playbook (`U1–U5`)

Load this guide whenever any comment contains criticism, mockery, AI-hostility, factual challenges, profanity, flame-bait, copyright accusations, or sensitive cultural/political hooks.

## Core principles

1. **De-escalate, never win an argument:** In a public comment section, the real audience is the 100 silent readers watching how the creator handles friction—not the one angry commenter. Staying calm, light, and unbothered makes the channel look confident and likable; snapping back ruins the vibe for everyone.
2. **Silence is a valid strategic reply:** On Douyin, Bilibili, Toutiao, and Xiaohongshu, replying to a hostile comment boosts its interaction weight and pushes it higher in the thread. Ignoring (`skip`) or quietly moderating pure abuse beats feeding a troll every time.
3. **Never auto-execute:** Every `U1–U5` reply draft and every moderation action (`hide` / `delete` / `report` / `block`) MUST wait for explicit creator confirmation (`creator_confirmed: true`).
4. **Zero defensive clichés and zero counter-attacks:** Strictly forbid both corporate apologies (`非常抱歉给您带来不好的观看体验，我们深表歉意`) and combative clapbacks (`你行你上`, `爱看不看`, `不爱看别看`, `杠精`, `键盘侠`, `没文化`, `先看清楚再说`, passive-aggressive `您说得都对`).

## Decision tree

```text
Unfriendly / critical comment arrives
  ├── Contains copyright claim, scam/spam link, or political/sensitive trap?
  │     └── U5 → ESCALATE to creator (no improvised reply; recommend moderate/verify)
  ├── Pure profanity, personal insult, hate speech, or obvious flame-bait with zero substance?
  │     └── U4 → SKIP (cold-shoulder) or recommend HIDE/DELETE/REPORT/BLOCK (never reply)
  ├── Snark / nitpicking / mild teasing provocation?
  │     └── U3 → Offer creator choice: [A] 1-line soft judo (四两拨千斤) OR [B] SKIP
  ├── AI-hate / visual / voice / taste criticism ("又是AI", "看着怪")?
  │     └── U2 → Offer creator choice: [A] Light self-deprecating disarm / breezy exit OR [B] SKIP
  └── Points out a concrete factual, pronunciation, textual, costume, or visual flaw?
        └── U1 → FACT-CHECK FIRST against poem + published video surface:
              ├── Confirmed mistake → Own it gracefully + thank briefly (no over-apology, no false edit promises)
              ├── Debatable literary reading → Validate their angle warmly without lecturing
              └── Viewer misheard / misread → Clarify gently in 1 short sentence, zero smugness
```

## Tier-by-tier playbook & examples

### U1 — Sharp but substantive critique (`尖锐但言之有物`)

**Step 1 — Verify before writing:**
- Check the actual classical verse, authoritative modern standard Mandarin reading (e.g., current standard textbook/dictionary reading vs older poetic reading for polyphones like `斜`, `骑`, `衰`, `远上寒山石径斜`), dynasty/date, or visual frame.
- Identify which published surface is affected (`publication_text`, burned-in `captions`, or audible `narration`). Never falsely promise "I'll edit that pronunciation in the video right now" on platforms where replacing audio/burned-in frames requires re-uploading.

**Step 2 — Draft cleanly:**

| Situation | Bad reply (AI / defensive) | Good reply (human, graceful, light) |
| --- | --- | --- |
| Real pronunciation or text typo caught | `非常抱歉给您带来不好的体验，感谢您的宝贵意见，我们后续一定会加强审核！` | `真抓包了，这字读音确实考证漏了，我先记在小本本上，后面重制一定改过来[抱拳]` |
| Real visual/AI artifact (`这手六根指头`) | `AI生成视频难免有瑕疵，做一期视频很不容易，请多理解。` | `好眼力，剪的时候愣是没发现他偷偷多长了一根，下期一定盯紧点[捂脸]` |
| Modern standard reading vs traditional poetry reading debate (`斜`读 `xié` 还是 `xiá`) | `根据现行普通话审音表，您的说法是不准确的，现在规范读音就是……` | `这个字确实两派吵了好多年，我们这版按现行规范读的，不过按老念法押韵听着也确实顺耳` |
| Disagreement over poem interpretation | `这首诗的中心思想并不是您说的那样，其实它表现了作者……` | `你这个读法也挺有意思，好词本来就经得起换个角度嚼` |
| Viewer misread a detail that is actually right | `你没看仔细吧，我明明讲了是南宋！` | `哈哈可能我念太快滑过去了，前面提了一嘴是南宋的，下回放慢点` |

### U2 — AI skepticism & taste criticism (`嫌弃AI/画风/配音`)

Viewers have every right not to like AI-assisted animation or a voice style. Never lecture them on how many hours the episode took, never mention studio/model names, and never beg for sympathy.

| Viewer comment | Bad reply | Good options for creator review |
| --- | --- | --- |
| `又是AI做的，没灵魂` | `虽然是AI辅助，但我们投入了大量心血打磨脚本和分镜，请尊重创作者！` | Option A (light disarm): `确实是AI画的，魂儿还在慢慢往里攒，争取下回能顺眼点[抱拳]` · Option B: `SKIP` |
| `配音听着怪怪的，不如真人` | `这是专门调教的声线，很多人觉得很好听，众口难调。` | Option A (breezy): `审美各有所爱，这版没合你胃口，路过辛苦啦🍵` · Option B: `SKIP` |
| `人物长得有点僵` | `非常抱歉让您出戏了，感谢宝贵建议，我会继续努力提升！` | Option A (self-roast): `确实，这回表情收太紧了，下期给诗人松松筋骨[捂脸]` |

### U3 — Snark, nitpicking & mild provocation (`阴阳怪气/杠精/抬杠`)

Use **four-ounce judo (`四两拨千斤`)** only when a breezy one-liner genuinely diffuses the room and makes bystanders smile. If the commenter looks hungry for a multi-round fight, choose **`SKIP`**.

| Viewer comment | Bad reply | Good options for creator review |
| --- | --- | --- |
| `李白棺材板都压不住了` | `没必要这样说话吧，不爱看可以划走。` | Option A (judo): `太白要是真掀盖子了，估计第一句先问我酒摆哪儿呢[狗头]` · Option B: `SKIP` |
| `就这？小学生水平也敢发` | `你行你上啊，键盘侠真多。` | Option A (judo): `小学生正在努力冲刺初中，谢谢督促[抱拳]` · Option B: `SKIP` |
| `讲得什么玩意儿，根本不懂诗` | `我讲的都是有文献依据的，请你指出哪里不对！` | Default: `SKIP` (or Option A if creator wants one calm line: `确实还在边学边讲，你要有更绝的解读欢迎甩出来让我抄抄作业`) |

### U4 — Pure abuse, profanity, hate & flame-bait (`纯辱骂/恶意引战`)

- **Default action:** `skip` (cold-shoulder) or `moderate_pending_approval` (hide / delete / block / report, pending creator approval).
- **Never draft a public comeback.** Do not even "roast them brilliantly"—winning a mudfight in a poetry comment section attracts more trolls and drags the thread down.
- In the review summary, briefly quote the offending snippet, explain why it is `U4`, and ask whether the creator wants to ignore it (`冷处理`) or hide/delete/block it.

### U5 — Copyright, legal, scam, or sensitive cultural/political traps (`版权/诈骗/敏感引战`)

- **Default action:** `moderate_pending_approval` / escalate immediately to the creator.
- **Examples:** Accusations of stolen art/audio/script, scam/ad links, political or regional-discrimination bait hung onto a historical poet.
- **Never improvise** a legal admission, copyright rebuttal, or historical/political argument. Summarize the comment neutrally, list any relevant facts from local episode records if available, and wait for creator direction.
