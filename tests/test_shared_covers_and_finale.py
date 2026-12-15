"""Exercise both publishing edges without generating a film or depending on a browser."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "poetry-video-preprocessing"
PRO = ROOT / "poetry-video-production/scripts"
sys.path.insert(0, str(PRO))
from build_episode_master import plan_finale_timing, write_cut_review, write_hyperframes_project


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return str(path)


def cli(folder, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
    env["POETRY_VIDEO_PREPROCESS_DIR"] = str(folder / "unused")
    return subprocess.run([sys.executable, "-B", "-X", "utf8", *map(str, args)],
                          cwd=folder, capture_output=True, encoding="utf-8", env=env)


class SharedCoverTests(unittest.TestCase):
    def test_template_and_actual_export_preserve_neutral_copy_and_explicit_choices(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = {"title": "春望", "author": "杜甫"}
            save(root / "preprocess.json", project)
            save(root / "qa/preprocess/dedup.json", dict(project, status="clear"))
            Image.new("RGB", (640, 360), "lightblue").save(root / "source.png")
            spec = json.loads((PRE / "assets/publish-covers-template.json").read_text(encoding="utf-8"))
            spec.update(title="春望", author="唐·杜甫", seal="子美", episode_label="EP07")
            for key in ("cover_a", "cover_b", "cover_4x3", "cover_vertical"):
                spec[key].update(keyframe="source.png", character="诗人")
            spec["cover_a"].update(verse_col_1="国破山河在", verse_col_2="城春草木深")
            for key in ("cover_b", "cover_4x3"):
                spec[key].update(hook_line_1="烽火连三月", hook_line_2="家书抵万金", meta_line="唐·杜甫")
            spec["cover_vertical"].update(bottom_line_1="感时花溅泪", bottom_line_2="恨别鸟惊心",
                                          bottom_quote="感时花溅泪，恨别鸟惊心")

            def render():
                save(root / "publish_covers.json", spec)
                result = cli(root, PRE / "scripts/preprocess.py", "covers", root)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return {k: (root / p).read_bytes() for k, p in json.loads(result.stdout)["covers"].items()}

            default = render()
            spec["cover_a"]["badge"] = spec["cover_4x3"]["badge"] = "古诗词 · EP07"
            spec["cover_b"]["badge"] = "国风动画 · 古诗词 · EP07"
            spec["cover_vertical"]["subtitle"] = "唐·杜甫  |  古诗词 · EP07"
            for key in ("cover_b", "cover_4x3"):
                spec[key].pop("tagline", None)
            self.assertEqual(render(), default)  # not the old commentary promise on a recitation
            spec["cover_b"]["tagline"] = "一封家书"
            spec["cover_vertical"]["subtitle"] = "唐·杜甫"
            changed = render()
            self.assertEqual({k for k in default if changed[k] != default[k]}, {"cover_b", "cover_vertical"})
            spec["cover_a"]["badge"] = "Disney"
            save(root / "publish_covers.json", spec)
            rejected = cli(root, PRE / "scripts/preprocess.py", "covers", root)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn("brand", rejected.stdout.lower())


class FinaleTimingTests(unittest.TestCase):
    def test_readable_interval_excludes_both_transitions_even_off_the_frame_grid(self):
        for fps in (24, 30):
            for count in (1, 2, 4, 8, 9, 24):
                card = {"columns": ["春"] * count}
                for span in (5.5, 6.8, 7.5):
                    for start_ms in range(1000, 1100):
                        timing = plan_finale_timing(card, start_ms / 1000, span, fps)
                        first, stop = timing["readable_frame_range"]
                        self.assertGreaterEqual(first / fps, timing["fully_visible_s"])
                        self.assertLessEqual(stop / fps, timing["fade_start_s"])
                        self.assertGreaterEqual(stop - first, fps * 4)
                        self.assertEqual(timing["readable_s"], round((stop - first) / fps, 3))
                        self.assertAlmostEqual(timing["fade_start_s"] + timing["fade_s"], start_ms / 1000 + span)
                        self.assertGreaterEqual(timing["fade_s"], 0.5)
                        self.assertGreater(timing["entry_scale"], 0)
                        if count > 1:
                            self.assertGreater(timing["reveal_s"], timing["entry_scale"])

    def test_plan_distinguishes_flow_end_frame_limit_from_extension(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = {"title": "春望", "author": "唐·杜甫", "columns": ["国破山河在", "城春草木深"]}
            for need, duration, over, extend in (
                (9, 9, False, False), (10, 10, False, False), (10.001, 11, True, False),
                (10.1, 11, True, False), (15, 15, True, False), (15.001, 16, True, True),
            ):
                with self.subTest(need=need):
                    # Middle shot starts at 3.01 s and adds two 0.40 s handles to the visible span.
                    voice = [{"beat": 1, "role": "credit", "text": "《春望》，杜甫。", "start": 0, "end": 2.485},
                             {"beat": 1, "role": "poem", "text": "国破山河在，", "start": 3.535, "end": need + 1.71},
                             {"beat": 2, "role": "poem", "text": "城春草木深。", "start": need + 2.71, "end": need + 7}]
                    edit = {"title": "春望", "opening_quote": None, "full_poem_finale": card, "fps": 24,
                            "voice_plan_json": save(root / "voice.json", {"jobs": [{"segments": voice}]}),
                            "voice_summary_json": save(root / "summary.json", [{"duration_s": need + 7, "segments": voice}]),
                            "shots": [{"file": "title.mp4", "beat": 1}, {"file": "one.mp4", "beat": 1},
                                      {"file": "two.mp4", "beat": 2}, {"file": "card.mp4", "span": "finale"}],
                            "verse_overlays": [dict(card, beat=1, columns=[card["columns"][0]]),
                                               {"beat": 2, "columns": [card["columns"][1]]}]}
                    result = cli(root, PRO / "build_episode_master.py", "--manifest", save(root / "edit.json", edit),
                                 "--plan-clips")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    shot = json.loads(result.stdout)["shots"][1]
                    self.assertEqual(shot["needs_s"], need)
                    self.assertEqual(shot["gflow_duration_s"], duration)
                    self.assertIs(shot["gflow_end_frame_too_long"], over)
                    self.assertIs(shot["gflow_needs_extend"], extend)

    def test_plan_and_render_share_the_same_clock_with_a_stanza_divider(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            lines = ["国破山河在", "城春草木深", "感时花溅泪", "恨别鸟惊心",
                     "烽火连三月", "家书抵万金", "白头搔更短", "浑欲不胜簪"]
            card = {"title": "春望", "author": "唐·杜甫", "columns": lines, "stanza_break_after": 3}
            voice = [{"beat": 1, "role": "credit", "text": "《春望》，杜甫。", "start": 0, "end": 2},
                     {"beat": 1, "role": "poem", "text": "，".join(lines), "start": 3, "end": 18.982}]
            edit = {"title": "春望", "opening_quote": None, "full_poem_finale": card, "fps": 24,
                    "voice_plan_json": save(root / "voice.json", {"jobs": [{"segments": voice}]}),
                    "voice_summary_json": save(root / "summary.json", [{"duration_s": 19, "segments": voice}]),
                    "shots": [{"file": "one.mp4", "beat": 1}, {"file": "card.mp4", "span": "finale"}],
                    "verse_overlays": [dict(card, beat=1)]}

            def plan():
                manifest = save(root / "edit.json", edit)
                return cli(root, PRO / "build_episode_master.py", "--manifest", manifest, "--plan-clips")

            result = plan()
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            timing = data["finale_timing"]
            self.assertEqual(data["shots"][-1]["span_s"], [19.532, 26.332])
            self.assertEqual(timing["readable_s"], 4)
            edit["voice_dur_s"] = 19
            write_hyperframes_project(edit, voice, [(0, 19.532)], [19.532, 26.332], 26.332, 19.532, root)
            overlay = (root / "compositions/poetry-overlays.html").read_text(encoding="utf-8")
            self.assertEqual(overlay.count('class="fp-col"'), 8)
            self.assertEqual(overlay.count('class="fp-stanza-gap"'), 1)
            self.assertIn(f'const colStep = ({timing["reveal_s"]:.3f} - entry) / Math.max(1, fpCols.length - 1)', overlay)
            index = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'duration: {timing["fade_s"]:.3f}, ease: "sine.inOut" }}, {timing["fade_start_s"]:.3f}', index)
            for invalid in (5.49, 7.51):
                edit["finale_hold_s"] = invalid
                rejected = plan()
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn("finale_hold_s", rejected.stderr)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_cut_report_binds_the_planned_hold_to_available_frames(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "sample.mp4"
            timing = plan_finale_timing({"columns": ["春"] * 4}, 1, 6.8, 30)
            for n in (234, timing["readable_frame_range"][1] - 1):
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=30",
                                "-frames:v", str(n), "-c:v", "libx264", str(path)], check=True)
                if n == 234:
                    write_cut_review(path, root, [{}], [], fps=30, finale_timing=timing)
                    report = json.loads((root / "sample_cuts.json").read_text(encoding="utf-8"))
                    self.assertEqual(report["finale_timing"], timing)
                else:
                    with self.assertRaisesRegex(ValueError, "full-poem hold"):
                        write_cut_review(path, root, [{}], [], fps=30, finale_timing=timing)
