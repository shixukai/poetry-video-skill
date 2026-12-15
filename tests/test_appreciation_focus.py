"""Editorial focus, script evidence and whole-cut timing, without voice or artwork."""
import copy
import json
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared/scripts"))

from appreciation import appreciation_timing, check_appreciation, checked_production_script, script_by_beat


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.segments = [
            dict(beat=1, role="credit", text="《静夜思》，李白。", gap_after=1.05),
            dict(beat=1, role="poem", text="床前明月光，疑是地上霜。", gap_after=1.4),
            dict(beat=2, role="poem", text="举头望明月，低头思故乡。", gap_after=1.5),
            dict(beat=3, role="narration", text="月光怎么会看成霜？屋里亮得像铺了层霜。", gap_after=0.65),
            dict(beat=4, role="narration", text="刚才还仰着脸看月亮，一低头，心就回了家。", gap_after=20),
        ]
        self.review = {
            "focus": {"emotion": "夜深想家", "question": "望着月亮，怎么又低下头？", "progression": "从辨认月光到想起家乡",
                      "phrase": "低头", "landing": "心就回了家。"},
            "opening": {"scene": "月光怎么会看成霜"},
            "passages": [{"verse": self.segments[1]["text"], "beat": 3, "reading": "屋里亮得像铺了层霜"},
                         {"verse": self.segments[2]["text"], "beat": 4, "reading": "一低头，心就回了家"}],
        }

    def test_worked_reading_matches_its_spoken_evidence_before_storyboarding(self):
        """Exercise the guide's actual narration and review, not its literary merit."""
        guide = (ROOT / "shared/references/appreciation-script.md").read_text(encoding="utf-8")
        example = re.search(r"((?:^>[^\n]*\n)+).*?^```json\n(.*?)\n```", guide, re.M | re.S)
        self.assertIsNotNone(example)
        lines = ["应怜屐齿印苍苔，小扣柴扉久不开。", "春色满园关不住，一枝红杏出墙来。"]
        segments = [dict(beat=1, role="credit", text="《游园不值》，叶绍翁。")]
        segments.extend(dict(beat=i, role="poem", text=line) for i, line in enumerate(lines, 1))
        segments.extend(dict(beat=i, role="narration", text=line)
                        for i, line in enumerate(re.findall(r"^> (.+)", example[1], re.M), 3))
        manifest = json.loads(example[2])
        manifest.update(opening_quote=None, voice_offset_s=0,
                        full_poem_finale=dict(title="游园不值", author="宋·叶绍翁", columns=lines))
        with TemporaryDirectory() as folder:
            discussed, _ = checked_production_script(segments, manifest, Path(folder), require_focus=True)
        self.assertEqual(set(discussed), {3, 4})

    def test_scene_led_opening_still_needs_credit_source_coverage_and_closing_words(self):
        script = script_by_beat(self.segments, "appreciation")
        self.assertEqual(set(check_appreciation(script, self.review)), {3, 4})
        with self.assertRaisesRegex(ValueError, "title and author"):
            check_appreciation(script_by_beat(self.segments[1:], "appreciation"), self.review)
        for key, wrong in (("phrase", "白露"), ("tier", "fast"), ("landing", "看月亮"),
                           ("question", ""), ("progression", "待补"), ("emotion", "<fill>")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "focus." + key):
                draft = copy.deepcopy(self.review)
                draft["focus"][key] = wrong
                check_appreciation(script, draft)
        with self.assertRaisesRegex(ValueError, "opening.scene"):
            check_appreciation(script, dict(self.review, opening={"scene": "心就回了家"}))
        with self.assertRaisesRegex(ValueError, "举头望明月"):
            check_appreciation(script, dict(self.review, passages=self.review["passages"][:1]))

    def test_estimate_uses_credits_poem_internal_gaps_and_card_without_last_gap(self):
        job = {"segments": self.segments, "narration_target_cps": [3.0, 3.4], "narration_ideal_cps": 3.2}
        self.segments[-1].update(target_cps=[3.2, 3.6], ideal_cps=3.5)
        result = appreciation_timing(job, {"opening_quote": None, "finale_hold_s": 6}, {})
        lead = 25 / 1.72 + 1.05 + 1.4 + 1.5
        narration = sum(1 for c in self.segments[3]["text"] if c.isalpha()) / 3.2 + 0.65
        narration += sum(1 for c in self.segments[4]["text"] if c.isalpha()) / 3.5
        self.assertEqual(result["estimated_total_s"], round(lead + narration + 6.55, 2))
        self.assertEqual(result["narration_start_s"], round(lead, 2))
        self.assertEqual(result["narration_s"], round(narration, 2))
        self.assertEqual(result["closing_s"], 6.55)

    def test_duration_choice_never_changes_the_cadence_or_truncates_the_script(self):
        self.segments[3]["text"] = "山" * 340
        job = {"segments": self.segments}
        original = copy.deepcopy(job)
        reports = [appreciation_timing(job, {"voice_offset_s": 0}, {"tier": tier})
                   for tier in ("light", "standard", "deep", "extended")]
        self.assertEqual([r["fit"] for r in reports], ["above", "within", "below", "below"])
        self.assertEqual(len({r["estimated_total_s"] for r in reports}), 1)
        self.assertEqual(reports[0]["narration_s"], round(reports[0]["narration_hanzi"] / 3.55 + 0.65, 2))
        self.assertEqual(job, original)
        self.segments[3]["text"] = "山" * 1200
        long_reading = appreciation_timing(job, {}, {"tier": "extended"})
        self.assertEqual(long_reading["fit"], "within")
        self.assertEqual(long_reading["narration_s"], round(long_reading["narration_hanzi"] / 3.75 + 0.65, 2))
