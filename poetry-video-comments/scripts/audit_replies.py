"""Audit drafted classical Chinese poetry comment replies for AI traces, variety, emojis, and safety.

Standard-library only. Exits 0 on pass/warn (or 1 on fail; with --strict also exits 1 on warn).
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import comments_profile


VALID_RISK_TIERS = {"friendly", "neutral", "solemn", "U1", "U2", "U3", "U4", "U5"}
UNFRIENDLY_TIERS = {"U1", "U2", "U3", "U4", "U5"}
VALID_ACTIONS = {"reply", "like_only", "skip", "moderate_pending_approval"}

BRACKET_EMOJI_RE = re.compile(r"\[[^\[\]\s]{1,12}\]")
XHS_R_SUFFIX_RE = re.compile(r"^\[[\u4e00-\u9fff]{1,6}R\]$")
UNICODE_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "\u2600-\u27BF"
    "]"
)
HANZI_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
GRATITUDE_OPENER_RE = re.compile(r"(?:感谢|谢谢|多谢)")
BOT_CLOSER_RE = re.compile(
    r"(?:继续努力|敬请期待|持续关注|欢迎关注|天天开心|生活愉快|一起加油|支持与喜爱)"
)
PARROT_OPENER_RE = re.compile(r"^(?:确实|没错|是的|对的|您说得|你说得|说得对|太对了)")


def extract_emojis(text: str) -> tuple[list[str], list[str]]:
    brackets = BRACKET_EMOJI_RE.findall(text)
    unicodes = UNICODE_EMOJI_RE.findall(text)
    return brackets, unicodes


def visible_length(text: str) -> int:
    """Count display-approximate length where each bracket emoji counts as 1 unit."""
    collapsed = BRACKET_EMOJI_RE.sub("E", text.strip())
    return len(collapsed)


def normalize_for_similarity(text: str) -> str:
    stripped = BRACKET_EMOJI_RE.sub("", text)
    stripped = UNICODE_EMOJI_RE.sub("", stripped)
    return re.sub(r"[\s，。！？、；：,.!?;:~～—\-（）()\"'“”‘’]+", "", stripped).lower()


def char_bigrams(text: str) -> set[str]:
    if len(text) < 2:
        return {text} if text else set()
    return {text[i : i + 2] for i in range(len(text) - 1)}


def bigram_jaccard(a: str, b: str) -> float:
    sa, sb = char_bigrams(a), char_bigrams(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def opening_stem(text: str) -> str:
    cleaned = BRACKET_EMOJI_RE.sub("", text).strip()
    cleaned = UNICODE_EMOJI_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"^[\s，。！？、；：,.!?;:~～—\-“”‘’\"'（）()]+", "", cleaned)
    if not cleaned:
        return ""
    if cleaned.startswith("哈") or cleaned.lower().startswith("hhh"):
        return "哈哈"
    lead = re.split(r"[\s，。！？、；：,.!?;:~～—\-]+", cleaned)[0]
    return lead[:2].lower()


def ending_punct_bucket(text: str) -> str:
    stripped = text.strip()
    while True:
        new_stripped = re.sub(r"(?:\[[^\[\]\s]{1,12}\]|\s)+$", "", stripped)
        new_stripped = re.sub(
            r"(?:[\U0001F300-\U0001F5FF\U0001F600-\U0001F64F\U0001F680-\U0001F6FF"
            r"\U0001F900-\U0001F9FF\U0001FA70-\U0001FAFF\u2600-\u27BF])+$",
            "",
            new_stripped,
        ).strip()
        if new_stripped == stripped:
            break
        stripped = new_stripped
    if not stripped:
        return "none"
    last = stripped[-1]
    if last in ("！", "!"):
        return "exclamation"
    if last == "。":
        return "period"
    if last in ("？", "?"):
        return "question"
    if last in ("～", "~"):
        return "tilde"
    return "none"


def ends_with_emoji(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if BRACKET_EMOJI_RE.search(stripped) and stripped.endswith("]"):
        if re.search(r"\[[^\[\]\s]{1,12}\]$", stripped):
            return True
    return bool(UNICODE_EMOJI_RE.fullmatch(stripped[-1]))


def length_bucket(length: int) -> str:
    if length <= 10:
        return "ultra_short"
    if length <= 22:
        return "short"
    if length <= 40:
        return "medium"
    return "long"


def has_shared_hanzi_substring(viewer_comment: str, reply: str, min_len: int = 6) -> bool:
    viewer_runs = HANZI_RUN_RE.findall(viewer_comment)
    reply_hanzi = "".join(HANZI_RUN_RE.findall(reply))
    if len(reply_hanzi) < min_len:
        return False
    for run in viewer_runs:
        if len(run) < min_len:
            continue
        for i in range(len(run) - min_len + 1):
            if run[i : i + min_len] in reply_hanzi:
                return True
    return False


def match_token_list(text: str, phrases: list[str]) -> list[str]:
    hits = []
    lower = text.lower()
    for phrase in phrases:
        if not phrase:
            continue
        if phrase.isascii():
            if phrase.lower() in lower:
                hits.append(phrase)
        elif phrase in text:
            hits.append(phrase)
    return hits


def audit_batch(payload: dict | list, settings: dict) -> dict:
    if isinstance(payload, list):
        default_platform = None
        items = payload
    elif isinstance(payload, dict):
        default_platform = payload.get("platform")
        items = payload.get("items")
        if not isinstance(items, list):
            raise ValueError("Batch payload must contain an 'items' list")
    else:
        raise ValueError("Batch payload must be a JSON object or list")

    platforms_cfg = settings.get("platforms") or {}
    excluded_platforms = set(settings.get("excluded_platforms") or [])
    exclusive_owners = settings.get("platform_exclusive_emoji_owners") or {}
    valid_shapes = set(settings.get("sentence_shapes") or [])
    diversity_cfg = settings.get("diversity_targets") or {}
    banned = settings.get("banned_ai_patterns") or {}
    triage_cfg = settings.get("unfriendly_triage_tiers") or {}

    compiled_llm_regexes = [re.compile(pattern) for pattern in banned.get("llm_structural_regexes") or []]

    item_reports: list[dict] = []
    active_replies: list[dict] = []
    total_errors = 0
    total_warnings = 0

    for idx, raw in enumerate(items):
        if not isinstance(raw, dict):
            raise ValueError(f"Item at index {idx} must be an object")

        comment_id = str(raw.get("comment_id") or f"item_{idx + 1}")
        platform = str(raw.get("platform") or default_platform or "douyin").strip().lower()
        risk_tier = str(raw.get("risk_tier") or "friendly").strip()
        action = str(raw.get("action") or "reply").strip()
        shape = raw.get("shape")
        if isinstance(shape, str):
            shape = shape.strip() or None
        reply = str(raw.get("reply") or "").strip()
        viewer_comment = str(raw.get("viewer_comment") or "").strip()
        creator_confirmed = raw.get("creator_confirmed") is True

        errors: list[dict] = []
        warnings: list[dict] = []

        if platform in excluded_platforms:
            errors.append({"code": "excluded_platform", "message": f"Platform '{platform}' is excluded from the channel workflow"})
        if risk_tier not in VALID_RISK_TIERS:
            errors.append({"code": "invalid_risk_tier", "message": f"Unknown risk_tier '{risk_tier}'"})
        if action not in VALID_ACTIONS:
            errors.append({"code": "invalid_action", "message": f"Unknown action '{action}'"})

        is_unfriendly = risk_tier in UNFRIENDLY_TIERS
        requires_confirmation = is_unfriendly or action == "moderate_pending_approval" or risk_tier == "solemn"

        if is_unfriendly and risk_tier in triage_cfg:
            allowed_actions = triage_cfg[risk_tier].get("allowed_actions") or []
            if action == "reply" and "reply" not in allowed_actions and not creator_confirmed:
                errors.append({
                    "code": "u4_u5_reply_blocked",
                    "message": f"{risk_tier} comments must default to skip or moderate_pending_approval unless explicitly creator_confirmed",
                })

        if action != "reply":
            if reply:
                warnings.append({
                    "code": "reply_text_on_non_reply_action",
                    "message": f"Action is '{action}' but non-empty reply text is present; clear reply text to avoid accidental posting",
                })
        else:
            if not reply:
                errors.append({"code": "empty_reply", "message": "Action is 'reply' but reply text is empty"})
            else:
                if shape and valid_shapes and shape not in valid_shapes:
                    warnings.append({"code": "unknown_sentence_shape", "message": f"Unrecognized sentence shape '{shape}'"})

                # 1. Anti-AI phrases & structures
                cs_hits = match_token_list(reply, banned.get("customer_service_cliches") or [])
                if cs_hits:
                    errors.append({"code": "ai_customer_service_cliche", "matches": cs_hits, "message": "Customer-service / bot cliché detected"})

                llm_hits = [rx.pattern for rx in compiled_llm_regexes if rx.search(reply)]
                if llm_hits:
                    errors.append({"code": "ai_llm_structural_tic", "matches": llm_hits, "message": "LLM essay/contrastive/colon structure detected"})

                tb_hits = match_token_list(reply, banned.get("textbook_and_sentiment_cliches") or [])
                if tb_hits:
                    errors.append({"code": "ai_textbook_or_sentiment_cliche", "matches": tb_hits, "message": "Textbook or hollow sentiment cliché detected"})

                # 2. Brand & internal pipeline leaks
                studio_hits = match_token_list(reply, banned.get("banned_public_studio_names") or [])
                if studio_hits:
                    errors.append({"code": "banned_studio_name", "matches": studio_hits, "message": "Third-party studio benchmark name is banned in public comments"})

                tool_hits = match_token_list(reply, banned.get("banned_internal_tool_names") or [])
                if tool_hits:
                    errors.append({"code": "internal_tool_leak", "matches": tool_hits, "message": "Internal production tool/model name leaked into public reply"})

                # 3. Defensive escalation check
                esc_hits = match_token_list(reply, banned.get("defensive_escalation_phrases") or [])
                if esc_hits:
                    errors.append({"code": "defensive_escalation", "matches": esc_hits, "message": "Combative or passive-aggressive escalation phrase detected"})

                # 4. Solemn-comment playful guard
                if risk_tier == "solemn":
                    playful_hits = match_token_list(reply, banned.get("solemn_banned_playful_tokens") or [])
                    if playful_hits:
                        errors.append({"code": "solemn_playful_token", "matches": playful_hits, "message": "Playful/laughing wording or emoji used on a solemn comment"})

                # 5. Platform-native emoji check
                brackets, unicodes = extract_emojis(reply)
                for tok in brackets:
                    owner = exclusive_owners.get(tok)
                    if owner and owner != platform:
                        errors.append({
                            "code": "cross_platform_emoji",
                            "matches": [tok],
                            "message": f"Emoji token '{tok}' belongs to '{owner}', not '{platform}'",
                        })
                    elif platform != "xiaohongshu" and XHS_R_SUFFIX_RE.fullmatch(tok):
                        errors.append({
                            "code": "cross_platform_emoji",
                            "matches": [tok],
                            "message": f"Xiaohongshu R-suffix emoji '{tok}' cannot be used on '{platform}'",
                        })
                    if tok == "[微笑]":
                        warnings.append({
                            "code": "ambiguous_smile_emoji",
                            "matches": [tok],
                            "message": "'[微笑]' often reads passive-aggressive on Chinese platforms; replace or drop",
                        })

                emoji_count = len(brackets) + len(unicodes)
                if emoji_count >= 4:
                    warnings.append({
                        "code": "excessive_emojis",
                        "message": f"Reply contains {emoji_count} emojis; keep to 0–2 natural accents",
                    })

                # 6. Platform length limits
                plat_cfg = platforms_cfg.get(platform) or {}
                max_len = plat_cfg.get("max_reply_codepoints")
                if isinstance(max_len, int) and len(reply) > max_len:
                    errors.append({
                        "code": "exceeds_platform_limit",
                        "message": f"Reply length {len(reply)} exceeds {platform} limit ({max_len})",
                    })
                casual_warn_max = int(diversity_cfg.get("casual_reply_max_warn_chars", 85))
                if risk_tier in ("friendly", "neutral") and len(reply) > casual_warn_max:
                    warnings.append({
                        "code": "casual_reply_too_long",
                        "message": f"Casual reply is {len(reply)} chars (>{casual_warn_max}); tighten for natural comment pacing",
                    })

                # 7. Advisory AI-feel heuristics
                if GRATITUDE_OPENER_RE.search(reply) and BOT_CLOSER_RE.search(reply):
                    warnings.append({
                        "code": "three_part_bot_formula",
                        "message": "Combines gratitude opener with a canned closing promise/wish (AI 3-part formula)",
                    })

                if viewer_comment and PARROT_OPENER_RE.search(reply) and has_shared_hanzi_substring(viewer_comment, reply):
                    warnings.append({
                        "code": "viewer_comment_parroting",
                        "message": "Reply echoes a long verbatim chunk of the viewer's comment after a stock agreement opener",
                    })

                if reply.count("——") >= 2:
                    warnings.append({"code": "stacked_em_dashes", "message": "Multiple em-dashes in a short reply read overly literary/LLM-styled"})

                if risk_tier == "friendly" and "您" in reply:
                    warnings.append({"code": "formal_nin_on_friendly", "message": "Avoid overly formal '您' in lighthearted friendly banter"})

                vlen = visible_length(reply)
                active_replies.append({
                    "comment_id": comment_id,
                    "platform": platform,
                    "risk_tier": risk_tier,
                    "shape": shape,
                    "reply": reply,
                    "normalized": normalize_for_similarity(reply),
                    "opening": opening_stem(reply),
                    "ending_punct": ending_punct_bucket(reply),
                    "emojis": brackets + unicodes,
                    "has_emoji": emoji_count > 0,
                    "ends_with_emoji": ends_with_emoji(reply),
                    "visible_len": vlen,
                    "length_bucket": length_bucket(vlen),
                })

        total_errors += len(errors)
        total_warnings += len(warnings)
        item_reports.append({
            "comment_id": comment_id,
            "platform": platform,
            "risk_tier": risk_tier,
            "action": action,
            "shape": shape,
            "requires_creator_confirmation": requires_confirmation,
            "auto_post_ready": (not requires_confirmation or creator_confirmed) and len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        })

    # Batch-level diversity checks
    batch_errors: list[dict] = []
    batch_warnings: list[dict] = []
    n_replies = len(active_replies)

    # Pairwise duplicate / near-duplicate replies
    jaccard_limit = float(diversity_cfg.get("max_pairwise_bigram_jaccard", 0.52))
    for i in range(n_replies):
        for j in range(i + 1, n_replies):
            a, b = active_replies[i], active_replies[j]
            na, nb = a["normalized"], b["normalized"]
            if na and na == nb:
                batch_errors.append({
                    "code": "duplicate_reply",
                    "pair": [a["comment_id"], b["comment_id"]],
                    "message": f"Exact duplicate reply text between {a['comment_id']} and {b['comment_id']}",
                })
            elif len(na) >= 6 and len(nb) >= 6:
                sim = bigram_jaccard(na, nb)
                if sim >= jaccard_limit:
                    batch_errors.append({
                        "code": "near_duplicate_replies",
                        "pair": [a["comment_id"], b["comment_id"]],
                        "similarity": round(sim, 3),
                        "message": f"Replies {a['comment_id']} and {b['comment_id']} are too structurally similar (Jaccard {sim:.2f} >= {jaccard_limit:.2f})",
                    })

    min_div = int(diversity_cfg.get("min_batch_for_diversity_audit", 3))
    min_dist = int(diversity_cfg.get("min_batch_for_distribution_audit", 4))

    openings = [r["opening"] for r in active_replies if r["opening"]]
    opening_counts = Counter(openings)
    shapes = [r["shape"] for r in active_replies if r["shape"]]
    buckets = Counter(r["length_bucket"] for r in active_replies)
    puncts = Counter(r["ending_punct"] for r in active_replies)

    playful_replies = [r for r in active_replies if r["risk_tier"] in ("friendly", "neutral")]
    n_playful = len(playful_replies)
    playful_with_emoji = sum(1 for r in playful_replies if r["has_emoji"])
    playful_trailing_emoji = sum(1 for r in playful_replies if r["ends_with_emoji"])

    if n_replies >= min_div:
        # Consecutive same opening
        for i in range(1, n_replies):
            prev_open, cur_open = active_replies[i - 1]["opening"], active_replies[i]["opening"]
            if prev_open and prev_open == cur_open:
                batch_warnings.append({
                    "code": "consecutive_same_opening",
                    "pair": [active_replies[i - 1]["comment_id"], active_replies[i]["comment_id"]],
                    "opening": cur_open,
                    "message": f"Adjacent replies share the same opening stem '{cur_open}'",
                })

        # Repeated opening across batch
        max_open_ratio = float(diversity_cfg.get("max_same_opening_ratio", 0.34))
        max_allowed_open = max(1, int(n_replies * max_open_ratio))
        for stem, count in opening_counts.items():
            if count > max_allowed_open:
                batch_warnings.append({
                    "code": "repeated_opening_stem",
                    "opening": stem,
                    "count": count,
                    "message": f"Opening stem '{stem}' repeats {count}/{n_replies} times; diversify reply openings",
                })

        # Consecutive same shape
        for i in range(1, n_replies):
            prev_s, cur_s = active_replies[i - 1]["shape"], active_replies[i]["shape"]
            if prev_s and prev_s == cur_s:
                batch_warnings.append({
                    "code": "consecutive_same_shape",
                    "pair": [active_replies[i - 1]["comment_id"], active_replies[i]["comment_id"]],
                    "shape": cur_s,
                    "message": f"Adjacent replies reuse the same sentence shape '{cur_s}'",
                })

    if n_replies >= min_dist:
        # Shape variety across declared shapes
        if len(shapes) >= min_dist:
            distinct_shapes = len(set(shapes))
            min_required = min(len(shapes), 4)
            if distinct_shapes < min_required:
                batch_warnings.append({
                    "code": "low_shape_diversity",
                    "distinct_shapes": distinct_shapes,
                    "declared_count": len(shapes),
                    "message": f"Only {distinct_shapes} distinct sentence shapes across {len(shapes)} replies; rotate more patterns",
                })

        # Uniform explicit ending punctuation
        max_punct_ratio = float(diversity_cfg.get("max_single_ending_punct_ratio", 0.80))
        for punct_name in ("exclamation", "period", "question", "tilde"):
            ratio = puncts.get(punct_name, 0) / n_replies
            if ratio >= max_punct_ratio:
                batch_warnings.append({
                    "code": "uniform_ending_punctuation",
                    "punctuation": punct_name,
                    "ratio": round(ratio, 3),
                    "message": f"{puncts[punct_name]}/{n_replies} replies end with '{punct_name}'; vary ending cadence naturally",
                })

    if n_replies >= 5:
        min_buckets = int(diversity_cfg.get("min_length_buckets_for_batch_5_plus", 2))
        if len(buckets) < min_buckets:
            batch_warnings.append({
                "code": "flat_length_band",
                "length_buckets": dict(buckets),
                "message": "All 5+ replies sit in one narrow length band; mix ultra-short punches with medium banter",
            })

    if n_playful >= min_dist:
        emoji_ratio = playful_with_emoji / n_playful
        trailing_ratio = playful_trailing_emoji / n_playful
        emoji_min = float(diversity_cfg.get("emoji_ratio_min", 0.25))
        emoji_max = float(diversity_cfg.get("emoji_ratio_max", 0.75))
        trailing_max = float(diversity_cfg.get("max_trailing_emoji_ratio", 0.75))
        if emoji_ratio == 0.0:
            batch_warnings.append({
                "code": "zero_emojis_in_playful_batch",
                "emoji_ratio": 0.0,
                "message": "No friendly/neutral replies include emojis; sprinkle fitting emojis on ~30%-65% of playful replies",
            })
        elif emoji_ratio < emoji_min:
            batch_warnings.append({
                "code": "low_emoji_ratio",
                "emoji_ratio": round(emoji_ratio, 3),
                "message": f"Only {playful_with_emoji}/{n_playful} playful replies include emojis (target ~30%-65%)",
            })
        if emoji_ratio > emoji_max and trailing_ratio > trailing_max:
            batch_warnings.append({
                "code": "mechanical_trailing_emoji_pattern",
                "emoji_ratio": round(emoji_ratio, 3),
                "trailing_emoji_ratio": round(trailing_ratio, 3),
                "message": f"{playful_trailing_emoji}/{n_playful} playful replies end with a trailing emoji; leave some pure-text or vary placement",
            })

    emoji_bearing_replies = [r for r in active_replies if r["has_emoji"]]
    if len(emoji_bearing_replies) >= 3:
        per_reply_emoji_counts: Counter[str] = Counter()
        for r in emoji_bearing_replies:
            for tok in set(r["emojis"]):
                per_reply_emoji_counts[tok] += 1
        top_tok, top_count = per_reply_emoji_counts.most_common(1)[0]
        if top_count >= 3 and (top_count / len(emoji_bearing_replies)) >= 0.75:
            batch_warnings.append({
                "code": "repeated_same_emoji",
                "emoji": top_tok,
                "count": top_count,
                "emoji_bearing_replies": len(emoji_bearing_replies),
                "message": f"Emoji '{top_tok}' appears in {top_count}/{len(emoji_bearing_replies)} emoji-bearing replies; vary expressions",
            })

    total_errors += len(batch_errors)
    total_warnings += len(batch_warnings)

    status = "fail" if total_errors > 0 else "warn" if total_warnings > 0 else "pass"

    return {
        "status": status,
        "summary": {
            "total_items": len(items),
            "active_replies": n_replies,
            "confirmation_required_items": sum(1 for r in item_reports if r["requires_creator_confirmation"]),
            "error_count": total_errors,
            "warning_count": total_warnings,
        },
        "batch_metrics": {
            "distinct_openings": len(opening_counts),
            "distinct_shapes": len(set(shapes)),
            "length_buckets": dict(buckets),
            "ending_punctuation": dict(puncts),
            "playful_reply_count": n_playful,
            "playful_emoji_ratio": round(playful_with_emoji / n_playful, 3) if n_playful else None,
            "playful_trailing_emoji_ratio": round(playful_trailing_emoji / n_playful, 3) if n_playful else None,
        },
        "batch_errors": batch_errors,
        "batch_warnings": batch_warnings,
        "items": item_reports,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch_json", type=Path, help="Path to a UTF-8 JSON reply batch file")
    parser.add_argument("--profile", type=Path, help="Optional private comments profile JSON")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors")
    args = parser.parse_args()

    try:
        settings, _, _ = comments_profile.resolve_profile(args.profile)
        payload = json.loads(args.batch_json.read_text(encoding="utf-8-sig"))
        report = audit_batch(payload, settings)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["status"] == "fail":
        return 1
    if args.strict and report["status"] == "warn":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
