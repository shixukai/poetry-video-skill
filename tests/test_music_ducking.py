"""Measure the music stem and the optional voice-plan mix on their playback timelines."""
import math
import shutil
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "poetry-video-production/scripts"))
from music_ducking import render_ducked_music


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and
                     all(find_spec(p) for p in ("numpy", "soundfile")), "requires the audio tools")
class MusicDuckingTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        import soundfile as sf

        self.np, self.sf = np, sf
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.music = self.root / "music.wav"
        self.voice = self.root / "voice.wav"
        self.output = self.root / "result.wav"
        self.sr = 24000
        t = np.arange(self.sr) / self.sr
        tone = 0.2 * np.sin(2 * np.pi * 200 * t)
        sf.write(self.music, np.column_stack((tone, tone * 0.5)), self.sr)

    def music_level(self, audio, at, window=0.04):
        # Project onto the music frequency so speech and master gain can be tested in a mixed file.
        np = self.np
        block = audio[round(at * 48000):round((at + window) * 48000), 0]
        phasor = np.exp(-2j * np.pi * 200 * np.arange(len(block)) / 48000)
        return 2 * abs(np.mean(block * phasor))

    def test_edition_uses_waveform_offset_and_loops_through_finale(self):
        np, sf, sr = self.np, self.sf, self.sr
        t = np.arange(4 * sr) / sr
        active = (t < 1) | ((t >= 1.09) & (t < 1.6)) | (t >= 3.4)
        # Voice in only one channel, including a quieter second phrase.
        speech = np.where(t < 3.4, 0.15, 0.025) * np.sin(2 * np.pi * 800 * t) * active
        sf.write(self.voice, np.column_stack((t * 0, speech)), sr)
        for offset in (0.5, 3.5):
            with self.subTest(offset=offset):
                duration = offset + 6.0
                render_ducked_music(self.music, self.voice, self.output, duration_s=duration, voice_offset_s=offset)
                audio, rate = sf.read(self.output)
                self.assertEqual((rate, audio.shape), (48000, (round(duration * 48000), 2)))
                np.testing.assert_allclose(audio[:, 1], audio[:, 0] / 2, atol=0.00002)
                low = self.music_level(audio, offset + 0.5)
                high = self.music_level(audio, 0.12)
                self.assertAlmostEqual(low / 0.2, 0.17, delta=0.001)
                self.assertAlmostEqual(20 * math.log10(high / low), 6.0, delta=0.08)
                for at in (1.02, 1.67, 3.42):
                    self.assertAlmostEqual(self.music_level(audio, offset + at), low, delta=0.0003)
                for at in (2.7, 5.4):
                    self.assertAlmostEqual(self.music_level(audio, offset + at), high, delta=0.0003)
                for at in (2.10, 3.32):
                    during_ramp = self.music_level(audio, offset + at, window=0.02)
                    self.assertTrue(low < during_ramp < high)

    def test_silent_voice_custom_volume_and_mute(self):
        self.sf.write(self.voice, self.np.zeros(self.sr), self.sr)
        for gain in (0.09, 0.0):
            with self.subTest(gain=gain):
                render_ducked_music(self.music, self.voice, self.output, duration_s=0.8,
                                    voice_offset_s=0, bgm_volume=gain)
                audio, _ = self.sf.read(self.output)
                self.assertAlmostEqual(self.music_level(audio, 0.4), 0.2 * gain * 10 ** (6 / 20), delta=0.0001)
                if gain == 0:
                    self.assertFalse(self.np.any(audio))

    @unittest.skipUnless(find_spec("torch"), "requires the voice production environment")
    def test_voice_preview_ducks_for_both_registers(self):
        from synthesize_cctv_dual_register import assemble_overlapping_stereo

        np, sf = self.np, self.sf
        t = np.arange(2 * 48000) / 48000
        tone = 0.17 * np.sin(2 * np.pi * 800 * t)
        take = self.root / "take.wav"
        sf.write(take, np.column_stack((tone, tone)), 48000)
        parts = [(take, 2.0, 2.5, "poem", "山远"), (take, 2.0, 2.5, "narration", "水清")]
        assemble_overlapping_stereo(parts, self.voice, self.music, self.output)
        preview, _ = sf.read(self.output)
        for at in (1.4, 5.5):
            lift = 20 * math.log10(self.music_level(preview, 3.8) / self.music_level(preview, at))
            self.assertAlmostEqual(lift, 6, delta=1.0)
        clean, _ = sf.read(self.voice)
        self.assertFalse(np.any(clean[2 * 48000:4 * 48000]))
