"""Tests for dual-edition recitation synchronization across 朗诵版 and 赏析版."""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from camera_fixture import reviewed_index


REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "poetry-video-production" / "scripts"
CHECK_CLI = SCRIPTS / "check_consistency.py"
DELIVER_CLI = SCRIPTS / "deliver_episode.py"


def _write_json(path: Path, data: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


class DualRecitationSyncTests(unittest.TestCase):
    def _build_fixture(self, root: Path) -> dict[str, Path]:
        patch = root / "audio" / "patches" / "b1_fix.wav"
        patch.parent.mkdir(parents=True, exist_ok=True)
        patch.write_bytes(b"RIFF-fake-patch-wav")

        rec_segs = [
            {
                "beat": 1,
                "role": "poem",
                "text": "春风又绿江南岸，",
                "tts_text": "春风又绿江南岸，",
                "patch_wav": str(patch),
                "clause_pauses": [0.56],
                "gap_after": 1.40,
            },
            {
                "beat": 2,
                "role": "poem",
                "text": "明月何时照我还。",
                "gap_after": 1.60,
            },
        ]
        app_segs = [
            *copy.deepcopy(rec_segs[:-1]),
            {**copy.deepcopy(rec_segs[-1]), "gap_after": 1.45},
            {"beat": 3, "role": "narration", "text": "北宋熙宁年间，王安石再次经京口北上。", "gap_after": 0.65},
        ]

        rec_plan = _write_json(
            root / "script" / "rec_voice_plan.json",
            {"summary_out": str(root / "audio" / "rec_summary.json"), "jobs": [{"name": "rec", "engine": "voice_clone_base", "segments": rec_segs}]},
        )
        app_plan = _write_json(
            root / "script" / "app_voice_plan.json",
            {"summary_out": str(root / "audio" / "app_summary.json"), "jobs": [{"name": "app", "engine": "voice_clone_base", "segments": app_segs}]},
        )

        rec_sum = _write_json(
            root / "audio" / "rec_summary.json",
            [{"name": "rec", "segments": [
                {"beat": 1, "role": "poem", "text": "春风又绿江南岸，", "speech_dur_s": 4.2, "start": 0.0, "end": 4.2},
                {"beat": 2, "role": "poem", "text": "明月何时照我还。", "speech_dur_s": 4.1, "start": 5.6, "end": 9.7},
            ]}],
        )
        app_sum = _write_json(
            root / "audio" / "app_summary.json",
            [{"name": "app", "segments": [
                {"beat": 1, "role": "poem", "text": "春风又绿江南岸，", "speech_dur_s": 4.2, "start": 0.0, "end": 4.2},
                {"beat": 2, "role": "poem", "text": "明月何时照我还。", "speech_dur_s": 4.1, "start": 5.6, "end": 9.7},
                {"beat": 3, "role": "narration", "text": "北宋熙宁年间，王安石再次经京口北上。", "speech_dur_s": 4.5, "start": 11.15, "end": 15.65},
            ]}],
        )

        card = {
            "title": "泊船瓜洲",
            "author": "北宋·王安石",
            "seal": "安石",
            "columns": ["京口瓜洲一水间", "钟山只隔数重山", "春风又绿江南岸", "明月何时照我还"],
            "dark_theme": False,
        }
        shared_overlays = [
            {
                "beat": 1,
                "side": "right",
                "title": "泊船瓜洲",
                "author": "北宋·王安石",
                "seal": "安石",
                "columns": ["春风又绿江南岸"],
                "accents": ["绿"],
                "translation": ["和煦的春风又吹绿了大江南岸。"],
            },
            {
                "beat": 2,
                "side": "left",
                "columns": ["明月何时照我还"],
                "accents": ["还"],
                "translation": ["明月啊，你什么时候才能照着我回到家乡。"],
            },
        ]
        shared_shots = [
            {"beat": 1, "keyframe": "kf01", "file": "shot_01.mp4"},
            {"beat": 2, "keyframe": "kf02", "file": "shot_02.mp4"},
        ]

        rec_manifest = _write_json(
            root / "recitation_manifest.json",
            {
                "delivery_slug": "王安石_泊船瓜洲",
                "fps": 30,
                "voice_offset_s": 3.50,
                "finale_hold_s": 6.80,
                "voice_plan_json": str(rec_plan),
                "voice_summary_json": str(rec_sum),
                "full_poem_finale": card,
                "shots": [*copy.deepcopy(shared_shots), {"span": "finale", "keyframe": "kf_end", "file": "shot_finale.mp4"}],
                "verse_overlays": copy.deepcopy(shared_overlays),
            },
        )
        app_manifest = _write_json(
            root / "appreciation_manifest.json",
            {
                "delivery_slug": "王安石_泊船瓜洲",
                "fps": 30,
                "voice_offset_s": 3.50,
                "finale_hold_s": 6.80,
                "voice_plan_json": str(app_plan),
                "voice_summary_json": str(app_sum),
                "full_poem_finale": card,
                "shots": [
                    *copy.deepcopy(shared_shots),
                    {"beat": 3, "keyframe": "kf03", "file": "shot_03.mp4"},
                    {"span": "finale", "keyframe": "kf_end", "file": "shot_finale.mp4"},
                ],
                "verse_overlays": [
                    *copy.deepcopy(shared_overlays),
                    {"beat": 3, "pin_only": True, "columns": ["春风又绿江南岸"], "accents": ["绿"]},
                ],
            },
        )
        return {
            "patch": patch,
            "rec_plan": rec_plan,
            "app_plan": app_plan,
            "rec_sum": rec_sum,
            "app_sum": app_sum,
            "rec_manifest": rec_manifest,
            "app_manifest": app_manifest,
        }

    def _run_dual_cli(self, rec_manifest: Path, app_manifest: Path, expected: int = 0) -> dict:
        proc = subprocess.run(
            [
                sys.executable, "-B", "-X", "utf8", str(CHECK_CLI),
                "dual-recitation", "--recitation", str(rec_manifest), "--appreciation", str(app_manifest),
            ],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, expected, (proc.stdout, proc.stderr))
        return json.loads(proc.stdout)

    def test_dual_recitation_cli_passes_when_synced_and_rejects_single_edition_drift(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            fx = self._build_fixture(root)

            ok = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=0)
            self.assertEqual(ok["status"], "passed")
            self.assertEqual(ok["issues"], [])

            # 1. Editing poem tts_text only in recitation fails
            rec_plan = json.loads(fx["rec_plan"].read_text(encoding="utf-8"))
            orig_plan = copy.deepcopy(rec_plan)
            rec_plan["jobs"][0]["segments"][1]["tts_text"] = "明月何时照我还<还|HUAN2>。"
            _write_json(fx["rec_plan"], rec_plan)
            bad_tts = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=1)
            self.assertTrue(any("tts_text mismatch" in i for i in bad_tts["issues"]), bad_tts)
            _write_json(fx["rec_plan"], orig_plan)

            # 2. Removing patch_wav from only appreciation fails
            app_plan = json.loads(fx["app_plan"].read_text(encoding="utf-8"))
            orig_app_plan = copy.deepcopy(app_plan)
            app_plan["jobs"][0]["segments"][0].pop("patch_wav")
            _write_json(fx["app_plan"], app_plan)
            bad_patch = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=1)
            self.assertTrue(any("patch_wav mismatch" in i for i in bad_patch["issues"]), bad_patch)
            _write_json(fx["app_plan"], orig_app_plan)

            # 3. Changing verse_overlays translation only in recitation fails
            rec_man = json.loads(fx["rec_manifest"].read_text(encoding="utf-8"))
            orig_rec_man = copy.deepcopy(rec_man)
            rec_man["verse_overlays"][0]["translation"] = ["修改了朗诵版译文。"]
            _write_json(fx["rec_manifest"], rec_man)
            bad_ov = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=1)
            self.assertTrue(any("verse_overlays" in i for i in bad_ov["issues"]), bad_ov)
            _write_json(fx["rec_manifest"], orig_rec_man)

            # 4. Changing shared recitation clip file only in recitation fails
            rec_man = copy.deepcopy(orig_rec_man)
            rec_man["shots"][0]["file"] = "shot_01_rerolled.mp4"
            _write_json(fx["rec_manifest"], rec_man)
            bad_shot = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=1)
            self.assertTrue(any("file mismatch" in i for i in bad_shot["issues"]), bad_shot)
            _write_json(fx["rec_manifest"], orig_rec_man)

            # 5. Stale voice_summary_json relative to voice_plan_json fails
            rec_sum = json.loads(fx["rec_sum"].read_text(encoding="utf-8"))
            orig_sum = copy.deepcopy(rec_sum)
            rec_sum[0]["segments"][0]["text"] = "旧版文本"
            _write_json(fx["rec_sum"], rec_sum)
            bad_sum = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=1)
            self.assertTrue(any("stale or differs" in i for i in bad_sum["issues"]), bad_sum)
            _write_json(fx["rec_sum"], orig_sum)

            # 6. Non-final gap_after difference emits a warning without blocking
            rec_plan = copy.deepcopy(orig_plan)
            rec_plan["jobs"][0]["segments"][0]["gap_after"] = 1.85
            _write_json(fx["rec_plan"], rec_plan)
            warn_ok = self._run_dual_cli(fx["rec_manifest"], fx["app_manifest"], expected=0)
            self.assertTrue(any("gap_after differs" in w for w in warn_ok["warnings"]), warn_ok)

    def test_deliver_stage_blocks_single_edition_recitation_revision_and_manifest_drift(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            fx = self._build_fixture(root)
            review_dir = root / "review"
            env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
            env["POETRY_VIDEO_REVIEW_DIR"] = str(review_dir)

            slug = "王安石_泊船瓜洲"
            app_master = root / f"{slug}_赏析版_master.mp4"
            rec_master = root / f"{slug}_朗诵版_master.mp4"
            app_master.write_bytes(b"app-v1")
            rec_master.write_bytes(b"rec-v1")

            def run_stage(*extra: str, expected: int = 0) -> dict:
                for master in (app_master, rec_master):
                    reviewed_index(master, root)
                proc = subprocess.run(
                    [
                        sys.executable, "-B", "-X", "utf8", str(DELIVER_CLI),
                        "stage", "--slug", slug,
                        "--master", str(app_master), "--extra-masters", str(rec_master), "--qa-dir", str(root),
                        *extra,
                    ],
                    env=env, capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(proc.returncode, expected, (proc.stdout, proc.stderr))
                return json.loads(proc.stdout)

            first = run_stage(
                "--recitation-manifest", str(fx["rec_manifest"]),
                "--appreciation-manifest", str(fx["app_manifest"]),
            )
            self.assertEqual(first["status"], "staged")

            # Rebuilding ONLY 朗诵版 while 赏析版 is unchanged is blocked
            rec_master.write_bytes(b"rec-v2")
            blocked = run_stage(expected=2)
            self.assertIn("unchanged", blocked["message"])

            # Explicit escape hatch allows strictly recitation-exclusive visual fix
            escaped = run_stage("--allow-recitation-only-revision", expected=0)
            self.assertEqual(escaped["status"], "staged")

            # Modifying ONLY 赏析版 (valid for Act II narration edits) succeeds with revision_notice
            app_master.write_bytes(b"app-v2")
            narr_only = run_stage(expected=0)
            self.assertEqual(narr_only["status"], "staged")
            self.assertIn("Act II narration", narr_only.get("revision_notice", ""))

            # Rebuilding both editions with unsynced manifests is blocked by stage
            app_master.write_bytes(b"app-v3")
            rec_master.write_bytes(b"rec-v3")
            rec_man = json.loads(fx["rec_manifest"].read_text(encoding="utf-8"))
            rec_man["voice_offset_s"] = 4.0
            _write_json(fx["rec_manifest"], rec_man)
            bad_sync = run_stage(
                "--recitation-manifest", str(fx["rec_manifest"]),
                "--appreciation-manifest", str(fx["app_manifest"]),
                expected=2,
            )
            self.assertIn("Dual-edition recitation sync check failed", bad_sync["message"])


if __name__ == "__main__":
    unittest.main()
