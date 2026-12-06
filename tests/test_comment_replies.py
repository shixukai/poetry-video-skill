import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "poetry-video-comments"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import audit_replies as auditor
import comments_profile as profile


class CommentProfileTests(unittest.TestCase):
    def test_bundled_defaults_without_local_config(self):
        with patch.dict(os.environ, {profile.CONFIG_DIR: "", profile.FALLBACK_CONFIG_DIR: ""}):
            settings, path, notes = profile.resolve_profile()
        self.assertIsNone(path)
        self.assertIsNone(notes)
        self.assertEqual(settings, profile.read_object(profile.DEFAULTS))

    def test_explicit_comments_config_dir_and_fallback_publishing_dir(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with patch.dict(os.environ, {profile.CONFIG_DIR: tmp, profile.FALLBACK_CONFIG_DIR: ""}):
                with self.assertRaises(FileNotFoundError):
                    profile.resolve_profile()
                local = directory / profile.PROFILE_FILENAME
                local.write_text(
                    json.dumps({"voice_persona": {"self_reference_default": "小生"}, "default_posting_mode": "confirm_friendly_only"}),
                    encoding="utf-8",
                )
                notes = directory / profile.NOTES_FILENAME
                notes.write_text("Prefer gentle self-deprecation.\n", encoding="utf-8")
                settings, selected, selected_notes = profile.resolve_profile()
            self.assertEqual((selected, selected_notes), (local, notes))
            self.assertEqual(settings["voice_persona"]["self_reference_default"], "小生")
            self.assertTrue(settings["voice_persona"]["drop_podium_in_comments"])
            self.assertEqual(settings["default_posting_mode"], "confirm_friendly_only")

            # Fallback to POETRY_VIDEO_PUBLISHING_CONFIG_DIR when COMMENTS_CONFIG_DIR unset
            with patch.dict(os.environ, {profile.CONFIG_DIR: "", profile.FALLBACK_CONFIG_DIR: tmp}):
                fb_settings, fb_path, _ = profile.resolve_profile()
            self.assertEqual(fb_path, local)
            self.assertEqual(fb_settings["voice_persona"]["self_reference_default"], "小生")

            # Fallback dir without comments-profile.local.json cleanly uses bundled defaults
            local.unlink()
            with patch.dict(os.environ, {profile.CONFIG_DIR: "", profile.FALLBACK_CONFIG_DIR: tmp}):
                _, fb_missing, _ = profile.resolve_profile()
            self.assertIsNone(fb_missing)

    def test_rejects_profile_inside_skill_tree(self):
        with self.assertRaises(ValueError):
            profile.resolve_profile(profile.DEFAULTS)

    def test_banned_studio_names_sync_with_brand_tokens(self):
        tokens = json.loads((ROOT / "shared" / "config" / "brand-tokens.json").read_text(encoding="utf-8"))
        defaults = profile.read_object(profile.DEFAULTS)
        self.assertEqual(
            defaults["banned_ai_patterns"]["banned_public_studio_names"],
            tokens["publish_kit"]["banned_public_studio_names"],
        )


class CommentAuditTests(unittest.TestCase):
    def setUp(self):
        self.settings = profile.read_object(profile.DEFAULTS)

    def test_varied_witty_human_batch_passes_cleanly(self):
        batch = {
            "platform": "douyin",
            "items": [
                {
                    "comment_id": "h1",
                    "viewer_comment": "这段配乐绝了",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "shape": "ultra_short_zinger",
                    "reply": "懂行",
                },
                {
                    "comment_id": "h2",
                    "viewer_comment": "原来应怜屐齿印苍苔是替主人着想",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "shape": "conspiracy_whisper",
                    "reply": "嘘，我小时候还以为是主人抠门不开门呢[捂脸]",
                },
                {
                    "comment_id": "h3",
                    "viewer_comment": "下期能不能讲辛弃疾的破阵子",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "shape": "poet_persona_riff",
                    "reply": "稼轩先生已经牵好马在后台排队了，催更收到[狗头]",
                },
                {
                    "comment_id": "h4",
                    "viewer_comment": "我背这首诗的时候老是把两句背串",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "shape": "rhetorical_tease",
                    "reply": "说，是不是现在刷着视频也偷偷在心里背了一遍？",
                },
                {
                    "comment_id": "h5",
                    "viewer_comment": "画面那个茶杯裂纹好细",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "shape": "direct_detail_catch",
                    "reply": "那道裂纹调了三遍光才顺眼，居然真有人放大盯着看",
                },
                {
                    "comment_id": "h6",
                    "viewer_comment": "听了想起以前教我背诗的爷爷，他走好几年了",
                    "risk_tier": "solemn",
                    "action": "reply",
                    "shape": "understated_warmth",
                    "reply": "有些词隔几年再听才真正落进心里，愿你一切安好",
                },
            ],
        }
        report = auditor.audit_batch(batch, self.settings)
        self.assertEqual(report["status"], "pass", report)
        self.assertEqual(report["summary"]["error_count"], 0)
        self.assertEqual(report["summary"]["warning_count"], 0)
        self.assertEqual(report["summary"]["confirmation_required_items"], 1)  # solemn item

    def test_ai_traces_brand_leaks_and_bot_formula_caught(self):
        batch = {
            "platform": "douyin",
            "items": [
                {
                    "comment_id": "ai1",
                    "viewer_comment": "讲得很好",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "reply": "感谢您的支持！我们会继续努力，一起感受古诗词的魅力，祝您生活愉快！",
                },
                {
                    "comment_id": "ai2",
                    "viewer_comment": "这句很有味道",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "reply": "这首诗写的不是春景，而是诗人的豁达，诗眼在于红杏，表现了作者穿越千年的浪漫。",
                },
                {
                    "comment_id": "ai3",
                    "viewer_comment": "画面挺像电影",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "reply": "参考了追光和Pixar的质感，用LTX-2生成的动画。",
                },
                {
                    "comment_id": "ai4",
                    "viewer_comment": "这个雨夜灯火的画面特别有氛围感",
                    "risk_tier": "friendly",
                    "action": "reply",
                    "reply": "确实，雨夜灯火的画面特别有氛围感，太对了",
                },
            ],
        }
        report = auditor.audit_batch(batch, self.settings)
        self.assertEqual(report["status"], "fail")
        by_id = {item["comment_id"]: item for item in report["items"]}
        self.assertIn("ai_customer_service_cliche", {e["code"] for e in by_id["ai1"]["errors"]})
        self.assertIn("three_part_bot_formula", {w["code"] for w in by_id["ai1"]["warnings"]})
        self.assertIn("formal_nin_on_friendly", {w["code"] for w in by_id["ai1"]["warnings"]})

        ai2_codes = {e["code"] for e in by_id["ai2"]["errors"]}
        self.assertIn("ai_llm_structural_tic", ai2_codes)
        self.assertIn("ai_textbook_or_sentiment_cliche", ai2_codes)

        ai3_codes = {e["code"] for e in by_id["ai3"]["errors"]}
        self.assertIn("banned_studio_name", ai3_codes)
        self.assertIn("internal_tool_leak", ai3_codes)

        self.assertIn("viewer_comment_parroting", {w["code"] for w in by_id["ai4"]["warnings"]})

    def test_batch_diversity_repetition_and_emoji_distribution_checks(self):
        # Robotic batch: same opening, same shape, flat length band, 100% exclamation & trailing same emoji, cloned pair
        batch = {
            "platform": "douyin",
            "items": [
                {"comment_id": "r1", "risk_tier": "friendly", "action": "reply", "shape": "self_deprecation", "reply": "哈哈被你发现了，这期确实抠图抠到半夜三点！[捂脸]"},
                {"comment_id": "r2", "risk_tier": "friendly", "action": "reply", "shape": "self_deprecation", "reply": "哈哈被你发现了，这期确实剪片剪到半夜三点！[捂脸]"},
                {"comment_id": "r3", "risk_tier": "friendly", "action": "reply", "shape": "self_deprecation", "reply": "哈哈你说得真准，那段鼓点改了好几回才顺耳！[捂脸]"},
                {"comment_id": "r4", "risk_tier": "friendly", "action": "reply", "shape": "self_deprecation", "reply": "哈哈眼力真毒，灯笼的反光差点就没调出来呢！[捂脸]"},
                {"comment_id": "r5", "risk_tier": "friendly", "action": "reply", "shape": "self_deprecation", "reply": "哈哈安排上了，下期马上就轮到那首词出场啦！[捂脸]"},
            ],
        }
        report = auditor.audit_batch(batch, self.settings)
        self.assertEqual(report["status"], "fail")
        err_codes = {e["code"] for e in report["batch_errors"]}
        warn_codes = {w["code"] for w in report["batch_warnings"]}
        self.assertIn("near_duplicate_replies", err_codes)
        self.assertIn("consecutive_same_opening", warn_codes)
        self.assertIn("repeated_opening_stem", warn_codes)
        self.assertIn("consecutive_same_shape", warn_codes)
        self.assertIn("low_shape_diversity", warn_codes)
        self.assertIn("uniform_ending_punctuation", warn_codes)
        self.assertIn("flat_length_band", warn_codes)
        self.assertIn("mechanical_trailing_emoji_pattern", warn_codes)
        self.assertIn("repeated_same_emoji", warn_codes)

    def test_zero_emoji_warning_in_playful_batch(self):
        batch = {
            "platform": "bilibili",
            "items": [
                {"comment_id": "z1", "risk_tier": "friendly", "action": "reply", "shape": "ultra_short_zinger", "reply": "懂行"},
                {"comment_id": "z2", "risk_tier": "friendly", "action": "reply", "shape": "rhetorical_tease", "reply": "说，是不是偷偷跟着背了一遍？"},
                {"comment_id": "z3", "risk_tier": "friendly", "action": "reply", "shape": "poet_persona_riff", "reply": "老苏已经在后台端着东坡肉排队了"},
                {"comment_id": "z4", "risk_tier": "friendly", "action": "reply", "shape": "direct_detail_catch", "reply": "那片云的光影改了三稿才压住"},
            ],
        }
        report = auditor.audit_batch(batch, self.settings)
        self.assertEqual(report["status"], "warn")
        self.assertIn("zero_emojis_in_playful_batch", {w["code"] for w in report["batch_warnings"]})

    def test_cross_platform_emoji_leak_caught(self):
        batch = {
            "items": [
                {"comment_id": "p1", "platform": "bilibili", "risk_tier": "friendly", "action": "reply", "reply": "太白听了都想再来一杯[笑哭R]"},
                {"comment_id": "p2", "platform": "xiaohongshu", "risk_tier": "friendly", "action": "reply", "reply": "课代表请上座[doge]"},
                {"comment_id": "p3", "platform": "bilibili", "risk_tier": "friendly", "action": "reply", "reply": "这都能让你听出来[妙啊]"},
                {"comment_id": "p4", "platform": "xiaohongshu", "risk_tier": "friendly", "action": "reply", "reply": "偷偷记进小本本了[偷笑R]"},
            ]
        }
        report = auditor.audit_batch(batch, self.settings)
        by_id = {item["comment_id"]: item for item in report["items"]}
        self.assertIn("cross_platform_emoji", {e["code"] for e in by_id["p1"]["errors"]})
        self.assertIn("cross_platform_emoji", {e["code"] for e in by_id["p2"]["errors"]})
        self.assertEqual(by_id["p3"]["errors"], [])
        self.assertEqual(by_id["p4"]["errors"], [])

    def test_unfriendly_and_solemn_safety_gates(self):
        batch = {
            "platform": "douyin",
            "items": [
                {
                    "comment_id": "u1_bad",
                    "risk_tier": "U3",
                    "action": "reply",
                    "reply": "不爱看别看，你行你上啊",
                },
                {
                    "comment_id": "u4_reply_unconfirmed",
                    "risk_tier": "U4",
                    "action": "reply",
                    "reply": "别骂人啦",
                    "creator_confirmed": False,
                },
                {
                    "comment_id": "u4_skip",
                    "risk_tier": "U4",
                    "action": "skip",
                    "reply": "",
                },
                {
                    "comment_id": "u1_good",
                    "risk_tier": "U1",
                    "action": "reply",
                    "reply": "真抓包了，这字读音确实考证漏了，小本本记下[抱拳]",
                    "creator_confirmed": False,
                },
                {
                    "comment_id": "solemn_bad",
                    "risk_tier": "solemn",
                    "action": "reply",
                    "reply": "哈哈别难过啦[笑哭]",
                },
            ],
        }
        report = auditor.audit_batch(batch, self.settings)
        by_id = {item["comment_id"]: item for item in report["items"]}
        self.assertIn("defensive_escalation", {e["code"] for e in by_id["u1_bad"]["errors"]})
        self.assertIn("u4_u5_reply_blocked", {e["code"] for e in by_id["u4_reply_unconfirmed"]["errors"]})
        self.assertEqual(by_id["u4_skip"]["errors"], [])
        self.assertTrue(by_id["u4_skip"]["requires_creator_confirmation"])
        self.assertFalse(by_id["u4_skip"]["auto_post_ready"])
        self.assertEqual(by_id["u1_good"]["errors"], [])
        self.assertTrue(by_id["u1_good"]["requires_creator_confirmation"])
        self.assertFalse(by_id["u1_good"]["auto_post_ready"])
        self.assertIn("solemn_playful_token", {e["code"] for e in by_id["solemn_bad"]["errors"]})

    def test_cli_template_passes_strict_and_skill_structure_is_valid(self):
        cli = SKILL_DIR / "scripts" / "audit_replies.py"
        template = SKILL_DIR / "assets" / "reply-batch-template.json"
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(cli), str(template), "--strict"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        parsed = json.loads(proc.stdout)
        self.assertEqual(parsed["status"], "pass")

        # Validate SKILL.md frontmatter, links, and openai.yaml
        skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---", skill_md, re.DOTALL)
        self.assertIsNotNone(m)
        fm = m.group(1)
        self.assertRegex(fm, re.compile(r"^name:\s*poetry-video-comments$", re.MULTILINE), msg="Missing or mismatched skill name")
        desc_match = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        self.assertIsNotNone(desc_match)
        desc = desc_match.group(1).strip()
        self.assertLessEqual(len(desc), 1024)
        self.assertNotIn("<", desc)
        self.assertNotIn(">", desc)
        self.assertNotIn("[TODO:", skill_md)

        for rel in (
            "agents/openai.yaml",
            "config/comments-profile.json",
            "assets/reply-batch-template.json",
            "references/style-and-variety.md",
            "references/unfriendly-comments.md",
            "references/platform-workflows.md",
            "scripts/comments_profile.py",
            "scripts/audit_replies.py",
        ):
            self.assertTrue((SKILL_DIR / rel).is_file(), f"Missing skill file: {rel}")

        openai_yaml = (SKILL_DIR / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$poetry-video-comments", openai_yaml)
        self.assertIn("allow_implicit_invocation: true", openai_yaml)


if __name__ == "__main__":
    unittest.main()
