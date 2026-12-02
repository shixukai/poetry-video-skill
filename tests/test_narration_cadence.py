"""Check the two registers and their emitted timings through a real audio plan."""
import json
import shutil
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory


SCRIPTS = Path(__file__).resolve().parents[1] / "poetry-video-production/scripts"
SHARED_SCRIPTS = Path(__file__).resolve().parents[1] / "shared/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SHARED_SCRIPTS))


class NarrationCadenceTests(unittest.TestCase):
    def test_adaptive_narration_cadence_tiers_overrides_and_poem_lock(self):
        from episode_standards import resolve_cadence

        # Poem recitation never speeds up regardless of appreciation length or job narration_pace.
        poem_cfg = resolve_cadence("poem", narration_hanzi=600, job={"narration_pace": "brisk"})
        self.assertEqual((poem_cfg["min_cps"], poem_cfg["max_cps"], poem_cfg["ideal_cps"], poem_cfg["tier"]),
                         (1.45, 1.95, 1.72, "poem_standard"))

        # Standard (<260 Hanzi), medium_long (260-419), and long (>=420) auto tiers.
        std = resolve_cadence("narration", narration_hanzi=180)
        self.assertEqual((std["min_cps"], std["max_cps"], std["ideal_cps"], std["tier"]), (3.15, 3.50, 3.30, "standard"))
        med = resolve_cadence("narration", narration_hanzi=320)
        self.assertEqual((med["min_cps"], med["max_cps"], med["ideal_cps"], med["tier"]), (3.35, 3.75, 3.55, "medium_long"))
        lng = resolve_cadence("narration", narration_hanzi=480)
        self.assertEqual((lng["min_cps"], lng["max_cps"], lng["ideal_cps"], lng["tier"]), (3.50, 3.95, 3.75, "long"))

        # Explicit job-level narration_pace and target_cps overrides + clarity ceiling (<= 4.00).
        forced_std = resolve_cadence("narration", narration_hanzi=520, job={"narration_pace": "standard"})
        self.assertEqual(forced_std["tier"], "standard")
        brisk = resolve_cadence("narration", narration_hanzi=120, job={"narration_pace": "brisk"})
        self.assertEqual((brisk["min_cps"], brisk["max_cps"], brisk["ideal_cps"]), (3.50, 3.95, 3.75))
        custom_job = resolve_cadence("narration", narration_hanzi=500, job={"narration_target_cps": [3.55, 3.90], "narration_ideal_cps": 3.70})
        self.assertEqual((custom_job["min_cps"], custom_job["max_cps"], custom_job["ideal_cps"], custom_job["tier"]),
                         (3.55, 3.90, 3.70, "job_override"))
        custom_seg = resolve_cadence("narration", narration_hanzi=500, job={"narration_pace": "brisk"}, seg={"target_cps": [3.20, 3.45]})
        self.assertEqual((custom_seg["min_cps"], custom_seg["max_cps"], custom_seg["tier"]), (3.20, 3.45, "segment_override"))
        with self.assertRaises(ValueError):
            resolve_cadence("narration", job={"narration_target_cps": [3.60, 4.30]})
        with self.assertRaises(ValueError):
            resolve_cadence("narration", job={"narration_pace": "turbo"})

    @unittest.skipUnless(shutil.which("ffmpeg") and all(find_spec(p) for p in ("numpy", "soundfile", "torch")),
                         "requires the production audio environment")
    def test_slow_narration_patch_speeds_up_after_poem(self):
        import numpy as np
        import soundfile as sf
        import synthesize_cctv_dual_register as voice

        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            sample = directory / "take.wav"
            sr = 24000
            seconds = np.arange(round(2.4 * sr)) / sr
            sf.write(sample, 0.1 * np.sin(2 * np.pi * 220 * seconds), sr)
            entries = [
                {"role": "poem", "text": "山雨初歇", "patch_wav": str(sample), "gap_after": 1.3},
                {"role": "narration", "text": "晓风吹散了山雨", "patch_wav": str(sample)},
            ]
            report = directory / "summary.json"
            srt = directory / "captions.srt"
            job = {"name": "cadence", "engine": "voice_clone_base", "out_srt": str(srt),
                   "out_voice_wav": str(directory / "voice.wav"), "segments": entries}
            plan = directory / "plan.json"
            plan.write_text(json.dumps({"summary_out": str(report), "jobs": [job]}), encoding="utf-8")

            voice.run_plan(plan)

            poem, narration = json.loads(report.read_text(encoding="utf-8"))[0]["segments"]
            self.assertAlmostEqual(poem["speech_dur_s"], 2.4, places=2)
            self.assertAlmostEqual(narration["start"], poem["end"] + 1.3, places=3)
            lo, hi, _ = voice.cadence_window("narration")
            self.assertLess(narration["speech_dur_s"], poem["speech_dur_s"])
            self.assertTrue(lo <= narration["chars_per_sec"] <= hi)
            cue = f"{voice.format_srt_ts(narration['start'])} --> {voice.format_srt_ts(narration['end'])}"
            self.assertIn(cue, srt.read_text(encoding="utf-8"))
