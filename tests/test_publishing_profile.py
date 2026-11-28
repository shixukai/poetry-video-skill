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


if __name__ == "__main__":
    unittest.main()
