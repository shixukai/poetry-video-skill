"""A late image in the same voice segment must not arrive with the first half-line."""
import contextlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import unittest

from camera_fixture import reviewed_index
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "poetry-video-production/scripts"
sys.path.insert(0, str(SCRIPTS))
from build_episode_master import _verse_panels, write_hyperframes_project
from dual_edition import check_dual_recitation
from screen_typography import exported_caption_issues
from verse_timing import clause_binding, clause_review, record_timing, verse_events

LINES = ["春色满园关不住", "一枝红杏出墙来"]
TEXT = "，".join(LINES) + "。"
CARD = {"title": "游园不值", "author": "宋·叶绍翁", "columns": LINES}
POEM = {"beat": 1, "role": "poem", "text": TEXT, "start": 0.0, "end": 8.7}
TIMED = dict(POEM, clause_spans_s=[[0, 4.25], [4.971, 8.7]], clause_source="split_pcm")
OVERLAY = {"beat": 1, "columns": LINES, "translation": ["满园春色关不住。", "红杏伸出墙外。"]}


def manifest(**extra):
    return {"title": "游园不值", "full_poem_finale": CARD, "voice_dur_s": 14.5,
            "verse_overlays": [OVERLAY], **extra}


def payload(project, page, key):
    source = (project / "compositions" / page).read_text(encoding="utf-8")
    return json.JSONDecoder().raw_decode(source.split(f"const {key} = ", 1)[1])[0]


class VerseTimingTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and find_spec("numpy") and find_spec("scipy"), "needs numerical audio tools")
    def test_split_pcm_srt_and_manual_patch_without_a_model(self):
        import numpy as np
        from scipy.io import wavfile

        # Stand in for the generator and audio file wrapper only; real trim, pauses, DSP, mix and SRT.
        def read(path, dtype):
            rate, signal = wavfile.read(path)
            return signal.astype(dtype), rate

        def write(path, signal, rate, subtype):
            wavfile.write(path, rate, signal.astype("float32"))

        rate = 24000
        model = Mock()
        def generate(text, **kwargs):
            duration = 4.25 if text.endswith("，") else 3.729
            tone = 0.1 * np.cos(2 * np.pi * 240 * np.arange(round(rate * duration)) / rate)
            return [tone], rate

        model.generate_voice_clone.side_effect = generate
        modules = {"torch": Mock(), "soundfile": Mock(read=read, write=write), "qwen_tts": Mock()}
        modules["qwen_tts"].Qwen3TTSModel.from_pretrained.return_value = model
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, modules), contextlib.redirect_stdout(io.StringIO()):
            sys.modules.pop("synthesize_cctv_dual_register", None)
            import synthesize_cctv_dual_register as voice
            root = Path(tmp)
            plan, report, wav, srt = [root / n for n in ("plan.json", "summary.json", "test.wav", "cues.srt")]
            segment = dict(POEM, clause_pauses=[0.721], tts_text=TEXT.replace("杏", "幸"))
            job = {"name": "test", "engine": "voice_clone_base", "out_voice_wav": str(wav),
                   "out_srt": str(srt), "segments": [segment]}

            def synthesize():
                plan.write_text(json.dumps({"summary_out": str(report), "jobs": [job]}), encoding="utf-8")
                voice.run_plan(plan)
                result, = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(result["clause_binding"], clause_binding(result, job["segments"]))
                row, = result["segments"]
                self.assertEqual(row["clause_spans_s"], TIMED["clause_spans_s"])
                subtitles = srt.read_text(encoding="utf-8")
                self.assertEqual(subtitles.count(LINES[1]), 1)
                self.assertNotIn("幸", subtitles)
                self.assertIn("00:00:04,971 --> 00:00:08,700", subtitles)
                return row["clause_source"]

            self.assertEqual(synthesize(), "split_pcm")
            take = root / "take.wav"
            wavfile.write(take, rate, np.full(round(rate * 8.7), 0.1, dtype="float32"))
            segment.update(patch_wav=str(take), manual_clause_spans_s=TIMED["clause_spans_s"])
            self.assertEqual(synthesize(), "manual")
            self.assertEqual(model.generate_voice_clone.call_count, 2)

    def test_both_editions_share_the_clock_but_only_commentary_pins(self):
        for fps, narration in [(24, False), (30, True)]:
            with self.subTest(fps=fps), TemporaryDirectory() as tmp:
                project = Path(tmp)
                parts = [TIMED]
                panels = [OVERLAY]
                beats = [(0, 12.75)]
                if narration:
                    panels.append({"beat": 2, "pin_only": True, "columns": [LINES[1]]})
                    parts.append(dict(role="narration", beat=2, text="只看一个出字。", start=10.2, end=14.5))
                    beats = [(0, 12.95), (12.95, 18.55)]
                edit = manifest(fps=fps, verse_overlays=panels)
                end = beats[-1][1]
                write_hyperframes_project(edit, parts, beats, [], end + 6.8, end, project)
                self.assertEqual(exported_caption_issues(project), [])
                cues = payload(project, "captions.html", "cues")
                overlays = payload(project, "poetry-overlays.html", "overlays")
                self.assertEqual([c["text"] for c in cues if c["role"] == "poem"], LINES)
                self.assertEqual([(c["start"], c["end"]) for c in cues[:2]], [(3.5, 7.75), (8.471, 12.2)])
                self.assertEqual(overlays[0]["character_starts"][7], 8.471)
                self.assertEqual(overlays[0]["translation_clauses"][1]["start"], 8.651)
                self.assertIsNone(overlays[0]["pin_start"])
                if narration:
                    self.assertEqual(overlays[1]["pin_start"], 13.7)
                    self.assertEqual(overlays[1]["translation_clauses"], [])

    def test_legacy_and_untimed_patch_are_not_claimed_as_measured(self):
        with TemporaryDirectory() as tmp:
            project = Path(tmp)
            write_hyperframes_project(manifest(), [POEM], [(0, 12.75)], [], 19.55, 12.75, project)
            cue, = payload(project, "captions.html", "cues")
            self.assertEqual(cue["text"], TEXT[:-1])
            overlay, = payload(project, "poetry-overlays.html", "overlays")
            self.assertNotIn("character_starts", overlay)
            self.assertEqual(clause_review([POEM], 3.5, 30, [], 0.8), {"pending_segments": [1], "onsets": []})

    def test_ambiguous_translation_and_reordered_panel_are_rejected(self):
        def panel(**update):
            return _verse_panels(manifest(verse_overlays=[dict(OVERLAY, **update)]),
                                 [TIMED], [(0, 12.75)], 12.75)[0][0]
        self.assertEqual(panel(translation=["合译两句。"])["translation_clauses"][0]["start"], 8.651)
        with self.assertRaisesRegex(ValueError, "translations"):
            panel(translation=["一", "二", "三"])
        with self.assertRaisesRegex(ValueError, "columns"):
            panel(columns=LINES[::-1])
        with self.assertRaisesRegex(ValueError, "Pin"):
            panel(pin_only=True, translation=None)
        for invalid in [[], ["沉舟侧畔千帆过"]]:
            edit = manifest(verse_overlays=[OVERLAY, {"beat": 2, "pin_only": True, "columns": invalid}])
            narration = dict(role="narration", beat=2, text="只看一个出字。", start=10.2, end=14.5)
            with self.assertRaisesRegex(ValueError, "Pin"):
                _verse_panels(edit, [TIMED, narration], [(0, 12.95), (12.95, 18.55)], 18.55)

    def test_no_mapping_for_unmeasured_ascii_or_line_breaks(self):
        for delimiter in (",", "\n", " ", "；"):
            segment = dict(POEM, text=delimiter.join(LINES))
            self.assertEqual(clause_review([segment], 0, 24, [], 0.8)["pending_segments"], [1])
            with self.assertRaisesRegex(ValueError, "ordered"):
                record_timing(segment, "split_pcm", [[0, 8.7]], 0)
            record_timing(segment, "manual", TIMED["clause_spans_s"], 0)
            self.assertEqual(len(verse_events(segment)), 2)

    def test_bad_or_missing_marks_never_create_fake_events(self):
        for bad in [[], [[1, 3]], [[0, 4], [3, 8]], [[0, 4], [5, 9]], [[0, True], [5, 7]],
                    [[0, 4], [float("nan"), 7]], [[0, 4], [5, 7, "another text"]]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                record_timing(dict(POEM), "manual", bad, 0)
        with self.assertRaises(ValueError):
            verse_events(dict(TIMED, role="narration"))
        with self.assertRaises(ValueError):
            verse_events(dict(POEM, clause_source="split_pcm"))

    def test_dual_editions_cannot_disagree_on_cues(self):
        with TemporaryDirectory() as tmp:
            paths = []
            for name in ["reading", "commentary"]:
                root = Path(tmp) / name
                root.mkdir()
                plan, summary, edit, wav = [root / n for n in ("plan.json", "voice.json", "edit.json", "voice.wav")]
                wav.write_bytes(name.encode())
                parts = [TIMED]
                if paths:
                    parts.append(dict(role="narration", beat=2, text="只看一个出字。", start=10.2, end=14.5))
                plan.write_text(json.dumps({"jobs": [{"segments": parts}]}), encoding="utf-8")
                record = dict(segments=parts, out_voice_wav=wav.name)
                record["clause_binding"] = clause_binding(record, parts, wav=wav)
                summary.write_text(json.dumps([record]), encoding="utf-8")
                edit.write_text(json.dumps(manifest(voice_plan_json=plan.name, voice_summary_json=summary.name)),
                                encoding="utf-8")
                paths.append(edit)
            self.assertEqual(check_dual_recitation(*paths)["issues"], [])
            parts[0] = POEM
            summary.write_text(json.dumps([{"segments": parts}]), encoding="utf-8")
            self.assertIn("clause timing mismatch", str(check_dual_recitation(*paths)["issues"]))

    def test_stage_blocks_stale_missing_or_unbound_per_edition_timing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "review"
            paths, masters, plans, summaries, tracks = [], [], [], [], []
            source_spans = TIMED["clause_spans_s"]
            for label in ("朗诵版", "赏析版"):
                edition = root / label
                audio = edition / "audio"
                audio.mkdir(parents=True)
                plan, summary, wav, edit, master = (
                    edition / "plan.json", audio / "voice.json", audio / "voice.wav",
                    edition / "edit.json", edition / f"{label}.mp4",
                )
                manual = dict(POEM, split_clauses=False, manual_clause_spans_s=source_spans)
                segments = [manual]
                spoken = [dict(TIMED, clause_source="manual")]
                if paths:
                    narration = dict(role="narration", beat=2, text="只看一个出字。", start=10.2, end=14.5)
                    segments.append(narration)
                    spoken.append(narration)
                wav.write_bytes(f"voice {label}".encode())
                record = dict(segments=spoken, out_voice_wav=wav.name)
                record["clause_binding"] = clause_binding(record, segments, wav=wav)
                plan.write_text(json.dumps({"jobs": [{"segments": segments}]}), encoding="utf-8")
                summary.write_text(json.dumps([record]), encoding="utf-8")
                edit.write_text(json.dumps(manifest(voice_plan_json=plan.name,
                                                   voice_summary_json=summary.relative_to(edition).as_posix())),
                                encoding="utf-8")
                master.write_bytes(f"master {label}".encode())
                paths.append(edit)
                masters.append(master)
                reviewed_index(master, root)
                plans.append(plan)
                summaries.append(summary)
                tracks.append(wav)

            def stage(code, reason=None):
                env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
                env["POETRY_VIDEO_REVIEW_DIR"] = str(review_dir)
                args = ["stage", "--slug", "timed-poem", "--master", str(masters[1]),
                        "--extra-masters", str(masters[0]), "--qa-dir", str(root), "--recitation-manifest", str(paths[0]),
                        "--appreciation-manifest", str(paths[1])]
                proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / "deliver_episode.py"), *args],
                                      cwd=root, env=env, text=True, encoding="utf-8", capture_output=True)
                self.assertEqual(proc.returncode, code, (proc.stdout, proc.stderr))
                result = json.loads(proc.stdout)
                if code:
                    self.assertFalse((review_dir / "timed-poem").exists())
                    self.assertIn(reason, " ".join(result["issues"]))
                else:
                    self.assertEqual(result["status"], "staged")

            old_plans = [p.read_bytes() for p in plans]
            for path in plans:
                plan = json.loads(path.read_text(encoding="utf-8"))
                plan["jobs"][0]["segments"][0]["manual_clause_spans_s"] = [[0, 3.5], [3.95, 8.7]]
                path.write_text(json.dumps(plan), encoding="utf-8")
            stage(2, "different voice track or plan")
            for path, old in zip(plans, old_plans):
                path.write_bytes(old)

            old_voice = tracks[1].read_bytes()
            tracks[1].write_bytes(old_voice + b"!")
            stage(2, "appreciation voice_summary_json: Clause timing belongs to a different voice track")
            tracks[1].write_bytes(old_voice)

            old_summaries = [p.read_bytes() for p in summaries]
            for path in summaries:
                summary = json.loads(path.read_text(encoding="utf-8"))
                summary[0].pop("clause_binding")
                path.write_text(json.dumps(summary), encoding="utf-8")
            stage(2, "missing its audio binding")

            for path in summaries:
                path.unlink()
            stage(2, "manual clause timing requires its synthesized voice summary")
            for path, old in zip(summaries, old_summaries):
                path.write_bytes(old)
            stage(0)

    def test_plan_both_fps_dissolve_and_stale_audio(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            wav, summary, plan, edit = [root / n for n in ("voice.wav", "summary.json", "plan.json", "edit.json")]
            wav.write_bytes(b"test-take")
            record = dict(segments=[TIMED], duration_s=9.6, out_voice_wav=wav.name)
            record["clause_binding"] = clause_binding(record, [POEM], wav=wav)
            summary.write_text(json.dumps([record]), encoding="utf-8")
            plan.write_text(json.dumps({"jobs": [{"segments": [POEM]}]}), encoding="utf-8")
            shots = [{"file": "a.mp4", "beat": 1, "weight": 2}, {"file": "b.mp4", "beat": 1, "weight": 1},
                     {"file": "end.mp4", "span": "finale"}]
            def run(fps):
                data = manifest(fps=fps, shots=shots, voice_summary_json=summary.name, voice_plan_json=plan.name)
                edit.write_text(json.dumps(data), encoding="utf-8")
                return subprocess.run([sys.executable, "-B", str(SCRIPTS / "build_episode_master.py"),
                                       "--manifest", str(edit), "--plan-clips"], text=True, capture_output=True)
            for fps in (24, 30):
                result = run(fps)
                self.assertEqual(result.returncode, 0, result.stderr)
                onsets = json.loads(result.stdout)["planned_clause_review"]["onsets"]
                self.assertEqual(onsets[1]["frame"], math.ceil(8.471 * fps))
                self.assertEqual(onsets[1]["check_shots"], [1, 2])
                shifted = clause_review([TIMED], 3.5, fps, [7.81, 12.74], 0.8)
                self.assertEqual(shifted["onsets"][1]["check_shots"], [2])
            old = summary.read_bytes()
            record["segments"] = [dict(TIMED, clause_spans_s=[[0, 2.5], [3.3, 8.7]])]
            summary.write_text(json.dumps([record]), encoding="utf-8")
            self.assertIn("different voice track", run(30).stderr)
            summary.write_bytes(old)
            plan.write_text(json.dumps({"jobs": [{"segments": [dict(POEM, patch_wav="new.wav")]}]}), encoding="utf-8")
            self.assertIn("different voice track", run(30).stderr)
            plan.write_text(json.dumps({"jobs": [{"segments": [POEM]}]}), encoding="utf-8")
            wav.write_bytes(b"replaced")
            self.assertIn("different voice track", run(24).stderr)
            summary.write_text(json.dumps([dict(segments=[POEM], duration_s=9.6)]), encoding="utf-8")
            old = run(30)
            self.assertEqual(json.loads(old.stdout)["planned_clause_review"]["pending_segments"], [1])
            self.assertIn("pending", old.stderr)
