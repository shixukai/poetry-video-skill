"""Check the two registers and their emitted timings through a real audio plan."""
import json
import shutil
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory


SCRIPTS = Path(__file__).resolve().parents[1] / "poetry-video-production/scripts"
sys.path.insert(0, str(SCRIPTS))


class NarrationCadenceTests(unittest.TestCase):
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
