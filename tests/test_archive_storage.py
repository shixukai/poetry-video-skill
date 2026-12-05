"""Exercise the queue-to-archive transition using isolated directories."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]
PUBLISHER = REPO / "poetry-video-publishing" / "scripts" / "archive_episode.py"
PRODUCER = REPO / "poetry-video-production" / "scripts" / "deliver_episode.py"
sys.path.insert(0, str(REPO / "shared" / "scripts"))
import channel_storage


class ArchiveStorageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
        self.env["POETRY_VIDEO_DELIVERY_ROOT"] = str(self.root)
        self.slug = "EP99_作者_样片"
        self.pending = self.root / "待发布" / self.slug
        self.archive = self.root / "已发布" / self.slug
        self.index = self.archive.parent / "已发布诗词索引.md"
        self.pending.mkdir(parents=True)
        self.masters = ("sample_赏析版_master.mp4", "sample_朗诵版_master.mp4")
        for name in self.masters:
            (self.pending / name).write_bytes(name.encode())
        first, last = self.masters
        receipt = {
            "master_file": first, "master_sha256": hashlib.sha256(first.encode()).hexdigest(),
            "extra_masters": [{"file": last, "sha256": hashlib.sha256(last.encode()).hexdigest()}],
        }
        (self.pending / "delivery_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
        (self.pending / "publish_kit").mkdir()
        (self.pending / "publish_kit" / "publish_copy.md").write_bytes(b"copy")

    def cli(self, *args, script=PUBLISHER, code=0):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *args],
                              env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, code, (proc.stdout, proc.stderr))
        return json.loads(proc.stdout)

    def test_process_configuration_and_sibling_fallback(self):
        self.env["POETRY_VIDEO_EXPORT_DIR"] = str(self.root / "art")
        for script in (PRODUCER, PUBLISHER):
            state = self.cli("status", script=script)
            for key, folder in (("PREPROCESS_DIR", "预处理"), ("PREPROCESS_ARCHIVE_DIR", "预处理归档"),
                                ("REVIEW_DIR", "待评审"), ("PUBLISH_DIR", "待发布"),
                                ("ARCHIVE_DIR", "已发布"), ("EXPORT_DIR", "art")):
                self.assertEqual(state["POETRY_VIDEO_" + key], str(self.root / folder))
        del self.env["POETRY_VIDEO_DELIVERY_ROOT"]
        self.env["POETRY_VIDEO_PUBLISH_DIR"] = str(self.pending.parent)
        self.env["POETRY_VIDEO_PREPROCESS_DIR"] = str(self.root / "预处理")
        status = self.cli("status")
        self.assertEqual(status["POETRY_VIDEO_ARCHIVE_DIR"], str(self.archive.parent))
        self.assertEqual(status["POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR"], str(self.root / "预处理归档"))
        self.assertEqual(status["archive_dir_source"], "inferred_sibling_of_publish_dir")
        self.assertIsNone(status["POETRY_VIDEO_REVIEW_DIR"])

    @unittest.skipUnless(os.name == "nt", "Windows saved user environment")
    def test_already_open_app_reads_new_user_paths(self):
        saved = {"POETRY_VIDEO_DELIVERY_ROOT": str(self.root),
                 "POETRY_VIDEO_REVIEW_DIR": str(self.root / "待评审"),
                 "POETRY_VIDEO_ARCHIVE_DIR": str(self.root / "archive-override")}
        with patch.dict(os.environ, {"POETRY_VIDEO_REVIEW_DIR": saved["POETRY_VIDEO_REVIEW_DIR"]}, clear=True), \
                patch.object(channel_storage, "_saved_windows_paths", return_value=saved):
            self.assertEqual(channel_storage.resolve_storage()["archive_dir"], self.root / "archive-override")
            os.environ["POETRY_VIDEO_DELIVERY_ROOT"] = str(self.root / "redirected")
            self.assertEqual(channel_storage.resolve_storage()["archive_dir"], self.root / "redirected" / "已发布")

    def test_only_confirmed_file_then_final_edition(self):
        first, last = self.masters
        first_args = ("archive", "--slug", self.slug, "--edition", "all", "--file", first)
        self.assertEqual(self.cli(*first_args, "--dry-run")["mode"], "single_edition_archive")
        self.assertFalse(self.archive.parent.exists())
        self.assertEqual(self.cli(*first_args)["status"], "partially_archived")
        self.assertFalse((self.pending / first).exists())
        self.assertTrue((self.pending / last).is_file())
        self.assertFalse((self.archive / last).exists())
        row = self.cli("check-duplicate", "--author", "作者", "--poem-title", "样片", code=1)
        self.assertTrue(row["duplicate"])
        self.assertIn("赏析版", self.index.read_text(encoding="utf-8"))
        self.assertNotIn("朗诵版", self.index.read_text(encoding="utf-8"))
        final = self.cli("archive", "--slug", self.slug, "--edition", "recitation")
        self.assertEqual(final["status"], "archived_published")
        self.assertEqual(final["published_index"]["total_indexed"], 1)
        self.assertIn("朗诵版", final["published_index"]["entry"]["editions"])
        self.assertFalse(self.pending.exists())
        self.assertEqual((self.archive / "publish_kit" / "publish_copy.md").read_bytes(), b"copy")
        self.assertEqual(self.cli("verify", "--slug", self.slug)["status"], "passed")
        for name in self.masters:
            self.assertEqual((self.archive / name).read_bytes(), name.encode())

    def test_failed_index_write_can_be_retried(self):
        self.index.mkdir(parents=True)
        args = ("archive", "--slug", self.slug, "--edition", "all")
        self.assertEqual(self.cli(*args, code=3)["status"], "error")
        for name in self.masters:
            self.assertEqual((self.pending / name).read_bytes(), name.encode())
        self.index.rmdir()
        self.assertEqual(self.cli(*args)["status"], "archived_published")
        self.assertFalse(self.pending.exists())

    def test_receipt_and_path_guards_preserve_source(self):
        first, _ = self.masters
        (self.pending / first).write_bytes(b"changed")
        result = self.cli("archive", "--slug", self.slug, code=3)
        self.assertIn("sha256 mismatch", result["message"])
        self.assertFalse((self.archive / first).exists())
        self.assertFalse(self.index.exists())
        self.env["POETRY_VIDEO_ARCHIVE_DIR"] = str(self.pending.parent)
        self.assertIn("overlap", self.cli("archive", "--slug", self.slug, code=2)["message"])
        self.assertEqual((self.pending / first).read_bytes(), b"changed")

    def test_inspect_and_verify_check_cover_hashes_against_receipt(self):
        cover_name = "cover_16x9_A_poetic.jpg"
        cover_path = self.pending / "publish_kit" / cover_name
        cover_path.write_bytes(b"cover-bytes")
        rec_path = self.pending / "delivery_receipt.json"
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        rec["cover_sha256"] = {cover_name: hashlib.sha256(b"cover-bytes").hexdigest()}
        rec_path.write_text(json.dumps(rec), encoding="utf-8")

        ok = self.cli("inspect", "--slug", self.slug)
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(ok["receipt_issues"], [])

        cover_path.write_bytes(b"tampered-cover")
        bad = self.cli("inspect", "--slug", self.slug, code=1)
        self.assertEqual(bad["status"], "warning")
        self.assertTrue(any(cover_name in item and "sha256 mismatch" in item for item in bad["receipt_issues"]), bad["receipt_issues"])

        bad_ver = self.cli("verify", "--slug", self.slug, "--source", "publish", code=1)
        self.assertEqual(bad_ver["status"], "failed")
        self.assertTrue(any(cover_name in item and "sha256 mismatch" in item for item in bad_ver["issues"]), bad_ver["issues"])

    def test_deliver_approve_atomic_and_nas_audit_flags_hygiene_anomalies(self):
        # 1. Stage a review episode and approve it atomically to 待发布
        rev_slug = "杜甫_春夜喜雨"
        rev_ep = self.root / "待评审" / rev_slug
        rev_ep.mkdir(parents=True)
        m1 = f"{rev_slug}_赏析版_master.mp4"
        m2 = f"{rev_slug}_朗诵版_master.mp4"
        (rev_ep / m1).write_bytes(b"app-video")
        (rev_ep / m2).write_bytes(b"rec-video")
        pk = rev_ep / "publish_kit"
        pk.mkdir()
        (pk / "publish_copy.md").write_text("copy", encoding="utf-8")
        cover_hashes = {}
        for cname in ("cover_16x9_A.jpg", "cover_16x9_B.jpg", "cover_4x3_xiaohongshu.jpg", "cover_3x4_vertical.jpg"):
            data = f"img-{cname}".encode()
            (pk / cname).write_bytes(data)
            cover_hashes[cname] = hashlib.sha256(data).hexdigest()
        rec = {
            "schema_version": 2,
            "slug": rev_slug,
            "stage": "pending_review",
            "master_file": m1,
            "master_sha256": hashlib.sha256(b"app-video").hexdigest(),
            "extra_masters": [{"file": m2, "sha256": hashlib.sha256(b"rec-video").hexdigest()}],
            "cover_sha256": cover_hashes,
        }
        (rev_ep / "delivery_receipt.json").write_text(json.dumps(rec), encoding="utf-8")

        approved = self.cli("approve", "--slug", rev_slug, script=PRODUCER)
        self.assertEqual(approved["status"], "approved_moved")
        self.assertFalse(rev_ep.exists())
        pub_ep = self.root / "待发布" / rev_slug
        self.assertTrue((pub_ep / m1).is_file())
        self.assertEqual(json.loads((pub_ep / "delivery_receipt.json").read_text(encoding="utf-8"))["stage"], "ready_to_publish")

        # 2. Introduce NAS hygiene anomalies and verify `deliver_episode.py audit` catches all of them
        (self.root / "待评审" / "残留空壳").mkdir(parents=True)
        (self.root / "待评审" / rev_slug).mkdir(parents=True)  # cross-queue duplicate with 待发布
        (self.root / "已发布" / "王维_鹿柴").mkdir(parents=True)
        (self.root / "已发布" / "王维_鹿柴" / "王维_鹿柴_赏析版_master.mp4").write_bytes(b"pub")
        (self.root / "预处理" / "王维_鹿柴").mkdir(parents=True)  # unarchived preprocess for published poem
        (self.root / "预处理" / rev_slug).mkdir(parents=True)    # in-review/pending preprocess (informational only)

        bad = self.cli("audit", script=PRODUCER, code=1)
        self.assertEqual(bad["status"], "needs_attention")
        self.assertTrue(any(d["slug"] == "残留空壳" for d in bad["unreadable_or_empty_dirs"]), bad)
        self.assertTrue(any(d["slug"] == rev_slug for d in bad["cross_queue_duplicates"]), bad)
        self.assertIn("王维_鹿柴", bad["unarchived_preprocess_published"])
        self.assertIn("王维_鹿柴", bad["missing_from_published_index"])
        self.assertIn(rev_slug, bad["informational"]["unarchived_preprocess_in_review"])
        self.assertIn("王维_鹿柴", bad["informational"]["missing_archive_receipt"])

        # 3. Clean up the anomalies and verify `audit` reports clean (exit 0)
        (self.root / "待评审" / "残留空壳").rmdir()
        (self.root / "待评审" / rev_slug).rmdir()
        (self.root / "预处理" / "王维_鹿柴").rmdir()
        self.cli("init-index", script=PUBLISHER)
        clean = self.cli("audit", script=PRODUCER, code=0)
        self.assertEqual(clean["status"], "clean")
        self.assertEqual(clean["unreadable_or_empty_dirs"], [])
        self.assertEqual(clean["cross_queue_duplicates"], [])
        self.assertEqual(clean["unarchived_preprocess_published"], [])
        self.assertEqual(clean["missing_from_published_index"], [])


if __name__ == "__main__":
    unittest.main()
