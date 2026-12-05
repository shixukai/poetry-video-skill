import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "poetry-video-publishing" / "scripts"))
import publishing_profile as profile


class PublishingProfileTests(unittest.TestCase):
    def test_inherit_defaults_and_replace_explicit_values(self):
        defaults = {"control": {"enabled": True, "mode": "manual"}, "targets": ["example"], "optional": 1}
        prefs = {"control": {"enabled": False}, "targets": [], "optional": None}
        self.assertEqual(profile.merge_settings(defaults, prefs),
                         {"control": {"enabled": False, "mode": "manual"}, "targets": [], "optional": None})
        self.assertTrue(defaults["control"]["enabled"])

    def test_explicit_and_configured_private_files(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {profile.CONFIG_DIR: tmp}):
            directory = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                profile.resolve_profile()
            local = directory / "publishing-profile.local.json"
            local.write_text(json.dumps({"video_download": {"allow_download": False}}), encoding="utf-8")
            notes = directory / "publishing-notes.local.md"
            notes.touch()
            settings, selected, selected_notes = profile.resolve_profile()
            self.assertEqual((selected, selected_notes), (local, notes))
            self.assertIs(settings["video_download"]["allow_download"], False)
            self.assertIn("verify_before_submission", settings["video_download"])
            override = directory / "other.json"
            override.write_text('{"video_download":{"allow_download":true}}', encoding="utf-8")
            self.assertIs(profile.resolve_profile(override)[0]["video_download"]["allow_download"], True)

    def test_bundled_profile_without_personal_configuration(self):
        with patch.dict(os.environ, {profile.CONFIG_DIR: ""}):
            self.assertEqual(profile.resolve_profile(), (profile.read_object(profile.DEFAULTS), None, None))

    def test_legacy_xigua_target_is_filtered_from_effective_profile(self):
        with TemporaryDirectory() as tmp:
            local = Path(tmp) / "publishing-profile.local.json"
            local.write_text(json.dumps({
                "platform_sync": {"enabled": True, "targets": ["douyin", "xigua", "toutiao", "fanqie_novel"]},
                "video_download": {"platforms": ["bilibili", "xigua"]},
            }), encoding="utf-8")
            settings, _, _ = profile.resolve_profile(local)
        self.assertIn("xigua", settings["excluded_platforms"])
        self.assertEqual(settings["platform_sync"]["targets"], ["douyin", "toutiao", "fanqie_novel"])
        self.assertEqual(settings["video_download"]["platforms"], ["bilibili"])

    def test_bilibili_defaults_to_back_to_back_appreciation_and_recitation(self):
        with patch.dict(os.environ, {profile.CONFIG_DIR: ""}):
            settings, _, _ = profile.resolve_profile()
        bilibili = settings["bilibili"]
        self.assertEqual(bilibili["default_editions"], ["appreciation", "recitation"])
        self.assertEqual(bilibili["recommended_min_gap_hours"], 0)
        self.assertEqual(settings["video_delivery"]["default_edition"], "appreciation")
        self.assertTrue(settings["video_delivery"]["publish_recitation_only_when_requested"])

    def test_banned_studio_names_match_brand_tokens(self):
        tokens = json.loads((ROOT / "shared" / "config" / "brand-tokens.json").read_text(encoding="utf-8"))
        defaults = profile.read_object(profile.DEFAULTS)
        self.assertEqual(
            defaults["copy_limits"]["banned_public_studio_names"],
            tokens["publish_kit"]["banned_public_studio_names"],
        )
        self.assertIn("Bilibili", tokens["publish_kit"]["mandatory_platforms"])
        self.assertEqual(defaults["video_delivery"]["supported_fps"], tokens["video"]["supported_fps"])

    def test_topics_and_activities_defaults(self):
        with patch.dict(os.environ, {profile.CONFIG_DIR: ""}):
            settings, _, _ = profile.resolve_profile()
        ta = settings["topics_and_activities"]
        self.assertTrue(ta["prefer_high_heat_relevant"])
        self.assertTrue(ta["relevance_over_heat"])
        self.assertTrue(ta["reject_separate_agreements_or_paid_promos"])
        self.assertTrue(ta["verify_eligibility_and_tag_limits"])
        platforms = ta["platforms"]
        self.assertEqual(set(platforms.keys()), {"douyin", "toutiao", "bilibili", "xiaohongshu"})
        for name in ("douyin", "toutiao", "bilibili"):
            self.assertTrue(platforms[name]["select_trending_relevant_topics"])
            self.assertIsNone(platforms[name]["join_eligible_activities"])
        self.assertTrue(platforms["xiaohongshu"]["suggest_trending_relevant_topics"])
        self.assertTrue(platforms["xiaohongshu"]["suggest_eligible_activities"])

    def test_legacy_douyin_activity_setting_harmonizes_with_nested_platforms(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {profile.CONFIG_DIR: tmp}):
            directory = Path(tmp)
            local = directory / "publishing-profile.local.json"

            # 1. Legacy key only -> propagates to nested douyin without altering toutiao/bilibili
            local.write_text(json.dumps({"douyin_join_eligible_activities": True}), encoding="utf-8")
            settings, _, _ = profile.resolve_profile()
            platforms = settings["topics_and_activities"]["platforms"]
            self.assertIs(platforms["douyin"]["join_eligible_activities"], True)
            self.assertIsNone(platforms["toutiao"]["join_eligible_activities"])
            self.assertIsNone(platforms["bilibili"]["join_eligible_activities"])

            # 2. Explicit nested douyin overrides legacy key; bilibili isolated
            local.write_text(
                json.dumps({
                    "douyin_join_eligible_activities": True,
                    "topics_and_activities": {
                        "platforms": {
                            "douyin": {"join_eligible_activities": False},
                            "bilibili": {"join_eligible_activities": True},
                        }
                    },
                }),
                encoding="utf-8",
            )
            settings, _, _ = profile.resolve_profile()
            platforms = settings["topics_and_activities"]["platforms"]
            self.assertIs(platforms["douyin"]["join_eligible_activities"], False)
            self.assertIs(platforms["bilibili"]["join_eligible_activities"], True)
            self.assertIsNone(platforms["toutiao"]["join_eligible_activities"])

            # 3. Nested douyin only -> syncs legacy douyin_join_eligible_activities
            local.write_text(
                json.dumps({
                    "topics_and_activities": {
                        "platforms": {
                            "douyin": {"join_eligible_activities": True},
                        }
                    }
                }),
                encoding="utf-8",
            )
            settings, _, _ = profile.resolve_profile()
            self.assertIs(settings["douyin_join_eligible_activities"], True)


if __name__ == "__main__":
    unittest.main()
