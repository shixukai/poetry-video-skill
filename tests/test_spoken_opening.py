"""Exercise the opening across the two editions, text coverage, captions and sound."""
import json
import shutil
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / folder / "scripts") for folder in
                ("shared", "poetry-video-preprocessing", "poetry-video-production")]

from appreciation import check_appreciation, check_opening, script_by_beat
from dual_edition import check_dual_recitation
from episode_standards import plan_card, resolve_cadence, voice_offset_s
from preprocess import edition_plan


def seg(beat, role, text, **extra):
    return dict(beat=beat, role=role, text=text, **extra)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


class SpokenOpeningTests(unittest.TestCase):
    def setUp(self):
        self.lines = ["国破山河在，城春草木深。", "感时花溅泪，恨别鸟惊心。",
                      "烽火连三月，家书抵万金。", "白头搔更短，浑欲不胜簪。"]
        self.edit = {"opening_quote": None, "voice_offset_s": 0,
                     "full_poem_finale": {"title": "春望", "author": "唐·杜甫", "columns": self.lines}}
        self.plan = [seg(1, "credit", "《春望》，杜甫。", gap_after=1.05)]
        self.plan.extend(seg(i, "poem", text) for i, text in enumerate(self.lines, 1))

    def test_credit_then_original_for_every_form_and_length(self):
        for form, title, author, lines in [
            ("poem", "静夜思", "李白", ["床前明月光，疑是地上霜", "举头望明月，低头思故乡"]),
            ("poem", "枫桥夜泊", "张继", ["月落乌啼霜满天，江枫渔火对愁眠。姑苏城外寒山寺，夜半钟声到客船。"]),
            ("poem", "春望", "杜甫", self.lines),
            ("poem", "短歌行", "曹操", ["青青子衿，悠悠我心。但为君故，沉吟至今。呦呦鹿鸣，食野之苹。"]),
            ("ci", "相见欢", "李煜", ["无言独上西楼，月如钩。", "寂寞梧桐深院锁清秋。",
                                 "剪不断，理还乱，是离愁。", "别是一般滋味在心头。"]),
            ("prose", "选段", "佚名", ["春风过岸，柳色初匀。舟行渐远，犹望归人。"]),
        ]:
            with self.subTest(title=title):
                project = {"author": author, "title": title, "opening_selection_required": True}
                plan = [seg(1, "credit", f"《{title}》，{author}。")]
                plan.extend(seg(i, "poem", line) for i, line in enumerate(lines, 1))
                edit = {"work_form": form, "opening_quote": None}
                self.assertEqual(check_opening(plan, edit, project), (form, None))
                self.assertEqual(plan_card(plan, None, project)["lines"], lines)
                for excerpt in (lines[0], lines[-1]):
                    with self.assertRaisesRegex(ValueError, "opening_quote"):
                        check_opening(plan, dict(edit, opening_quote=excerpt), project)
                    with self.assertRaisesRegex(ValueError, "opening_quote"):
                        check_opening([seg(1, "quote", excerpt), *plan], edit, project)

    def test_templates_agree_on_title_and_first_line(self):
        def asset(name):
            return json.loads((ROOT / "shared" / "assets" / name).read_text(encoding="utf-8"))
        edit = asset("episode-template.json")
        segments = asset("voice-plan-template.json")["jobs"][0]["segments"]
        self.assertIsNone(edit["opening_quote"])
        self.assertEqual(edit["voice_offset_s"], 0)
        self.assertEqual([(s["beat"], s["role"]) for s in segments[:2]], [(1, "credit"), (1, "poem")])
        self.assertNotIn("quote", {s["role"] for s in segments})
        self.assertEqual([s["beat"] for s in segments], [s["beat"] for s in edit["shots"][:-1]])
        self.assertEqual([r["beat"] for r in edit["verse_overlays"]], [1, 2, 3, 4])
        self.assertTrue(edit["verse_overlays"][0]["title"])
        frames = asset("keyframes-spec-template.json")["shots"]
        self.assertEqual([s["keyframe"] for s in edit["shots"]],
                         [s["key"] for s in frames if s.get("scene") and not s.get("reference_only")])

    def test_preview_shows_the_credit_once_when_title_and_verse_have_separate_shots(self):
        from storyboard_preview import preview_rows
        script = script_by_beat(self.plan, "recitation")[1]
        rows = [{"key": k, "beat": 1, "script": script} for k in ("title", "city")]
        shots = {"title": {"storyboard": {"text_cue": "春望"}},
                 "city": {"storyboard": {"text_cue": "国破山河在"}}}
        cards = list(preview_rows(rows, shots))
        self.assertEqual([row["script"] for row in cards], [[script[0]], [script[1]]])
        self.assertEqual(rows[0]["script"], script)
        self.assertEqual(list(preview_rows(rows[:1], shots)), rows[:1])
        shots["city"]["storyboard"].clear()
        self.assertEqual(list(preview_rows(rows, shots)), rows)

    def test_legacy_edits_keep_their_timing(self):
        body = self.plan[1:]
        self.assertIsNone(check_opening(body, {}))
        self.assertEqual(voice_offset_s({}), 3.50)
        self.assertEqual(voice_offset_s({"opening_quote": None}), 0)
        with self.assertRaisesRegex(ValueError, "opening_quote"):
            check_opening(body, {}, {"opening_selection_required": True})

    def test_reject_excerpt_missing_or_repeated_credit_and_delayed_speech(self):
        for plan, edit in [
            (self.plan, {**self.edit, "opening_quote": self.lines[2]}),
            (self.plan, {**self.edit, "opening_quote": ""}),
            (self.plan, {**self.edit, "voice_offset_s": 3.5}),
            (self.plan[1:], self.edit),
            ([seg(1, "credit", "《春望》，唐代杜甫。"), *self.plan[1:]], self.edit),
            ([seg(1, "credit", "《春望》。"), *self.plan[1:]], self.edit),
            ([self.plan[0], *self.plan[2:]], self.edit),
            ([*self.plan, self.plan[0]], self.edit),
            ([*self.plan, seg(4, "quote", self.lines[2])], self.edit),
        ]:
            with self.assertRaises(ValueError):
                check_opening(plan, edit)

    def test_first_panel_requires_the_title_author_and_first_original_words(self):
        edit = {**self.edit, "shots": [{"beat": 1}]}
        with self.assertRaisesRegex(ValueError, "verse_overlays"):
            check_opening(self.plan, edit)
        title = {"beat": 1, "title": "春望", "author": "唐·杜甫", "columns": [self.lines[0]]}
        edit["verse_overlays"] = [title]
        self.assertTrue(check_opening(self.plan, edit))
        for rows in ([dict(title, beat=2)], [dict(title, columns=[self.lines[2]])],
                     [{"beat": 1, "columns": [self.lines[2]]}, title]):
            with self.assertRaisesRegex(ValueError, "verse_overlays"):
                check_opening(self.plan, dict(edit, verse_overlays=rows))

    def test_storyboard_and_review_count_the_source_once_and_sync_both_editions(self):
        opening = "唐代安史之乱中，杜甫困在长安。"
        reading = "从满城草木读到家书难得，他的牵挂落在眼前的一根白发上。"
        review = {"opening": {"who": "杜甫", "when": "唐代", "why": "困在长安"},
                  "passages": [{"verse": "".join(self.lines), "beat": 5, "reading": reading}]}
        app = self.plan + [seg(5, "narration", opening), seg(5, "narration", reading)]
        self.assertEqual(check_appreciation(script_by_beat(app, "appreciation"), review), {5: ["".join(self.lines)]})
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = []
            for name, plan in (("recitation", self.plan), ("appreciation", app)):
                voice = save(root / f"{name}-voice.json", {"jobs": [{"segments": plan}]})
                shots = [{"beat": b, "keyframe": f"s{b}"} for b in range(1, plan[-1]["beat"] + 1)]
                shots.append({"span": "finale", "keyframe": "end"})
                edit = {**self.edit, "shots": shots, "voice_plan_json": voice.name,
                        "verse_overlays": [{"beat": 1, "title": "春望", "author": "唐·杜甫", "columns": [self.lines[0]]}]}
                if name == "appreciation":
                    edit["appreciation_review"] = review
                path = save(root / f"{name}.json", edit)
                paths.append(path)
                order, _, _ = edition_plan(name, {"manifest": path.name}, root,
                                            {row["keyframe"]: {} for row in shots}, {})
                self.assertEqual([r for r, _ in order[0]["script"]], ["credit", "poem"])
                self.assertEqual(order[-1]["finale_card"]["lines"], self.lines)
            result = check_dual_recitation(*paths)
            self.assertEqual(result["issues"], [])
            self.assertEqual(result["poem_segment_count"], 4)
            app[0]["gap_after"] = 2.0
            save(voice, {"jobs": [{"segments": app}]})
            self.assertEqual(check_dual_recitation(*paths)["status"], "failed")

    def test_credit_reveal_does_not_start_the_first_verse_or_its_translation(self):
        from build_episode_master import write_hyperframes_project
        overlays = [{"beat": 1, "title": "春望", "author": "唐·杜甫",
                     "columns": [self.lines[0]], "translation": ["长安春日，只有草木茂盛。"]}]
        edit = dict(self.edit, title="春望", voice_dur_s=35, verse_overlays=overlays)
        times = [(0, 2.15), (3.20, 8), (9, 14), (15, 20), (21, 26)]
        parts = [dict(s, start=a, end=b) for s, (a, b) in zip(self.plan, times)]
        with TemporaryDirectory() as tmp:
            target = Path(tmp)
            write_hyperframes_project(edit, parts, [(0, 8.5), (8.5, 14.5), (14.5, 20.5),
                                                   (20.5, 26.55)], [], 33, 26.55, target)
            def data(page, key):
                page = (target / "compositions" / page).read_text(encoding="utf-8")
                return json.JSONDecoder().raw_decode(page.split(f"const {key} = ", 1)[1])[0]
            body, = data("poetry-overlays.html", "overlays")
            self.assertEqual(body["credit_start"], 0)
            self.assertEqual(body["voice_start"], 3.20)
            self.assertGreaterEqual(body["translation_clauses"][0]["start"], 3.20)
            cues = data("captions.html", "cues")
            self.assertEqual([c["start"] for c in cues[:2]], [0, 3.20])

    @unittest.skipUnless(shutil.which("ffmpeg") and all(find_spec(p) for p in ("numpy", "soundfile", "torch")),
                         "requires the production audio environment")
    def test_same_reciter_and_quieter_credit_after_normalization(self):
        import numpy as np
        import soundfile as sf
        from synthesize_cctv_dual_register import process_segment_dsp
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "voice.wav"
            sf.write(raw, 0.1 * np.sin(2 * np.pi * 220 * np.arange(48000) / 24000), 24000)
            sounds = {}
            for role in ("credit", "poem"):
                self.assertEqual(resolve_cadence(role), resolve_cadence("poem"))
                path = root / f"{role}.wav"
                process_segment_dsp(raw, path, role)
                sounds[role] = sf.read(path)[0]
            delta = 20 * np.log10(np.linalg.norm(sounds["credit"]) / np.linalg.norm(sounds["poem"]))
            self.assertAlmostEqual(float(delta), -2.0, places=2)
