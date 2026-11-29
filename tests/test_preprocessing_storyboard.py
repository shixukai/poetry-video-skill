"""Exercise the creator-facing storyboard through the normal preprocessing CLI."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


CLI = Path(__file__).resolve().parents[1] / "poetry-video-preprocessing" / "scripts" / "preprocess.py"


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.episode = e = Path(folder.name)
        self.qa = e / "qa" / "preprocess"
        self.editions = {name: {"manifest": f"{name}.json", "voice_plan": f"{name}-text.json"}
                         for name in ("recitation", "appreciation")}
        self.project = {"author": "叶绍翁", "title": "游园不值", "keyframes_spec": "spec.json",
                        "size": [32, 18], "editions": self.editions, "recitation_arc": "访园未遇，抬头见春。"}
        put(e / "preprocess.json", self.project)
        put(self.qa / "dedup.json", {"author": "叶绍翁", "title": "游园不值", "status": "clear"})
        scene = {"lock": "A stone path crosses the moss and reaches the single closed timber wicket in the wall.",
                 "time_of_day": "morning", "weather": "clear", "light": "warm daylight", "master": "path"}
        put(e / "bible.json", {"scenes": {"garden": scene}})
        self.keys = ["path", "look up", "detail", "end"]
        shots = [{"key": key, "scene": "garden", "use_char": False, "action": "镜头移向门楣。",
                  "entry_state": {"gate": "木门合着。"}} for key in self.keys]
        shots[1]["storyboard"] = {"title": "抬头", "first": "墙瓦先入画。", "last": "杏花枝头清晰可见。"}
        put(e / "spec.json", {"continuity_bible": "bible.json", "style_anchor": "anchor.png", "shots": shots})
        Image.new("RGB", (32, 18)).save(e / "anchor.png")
        poem = [{"role": "poem", "text": line, "beat": 1} for line in ("应怜屐齿印苍苔，", "小扣柴扉久不开。")]
        for name, inputs in self.editions.items():
            voice = poem.copy()
            rows = [{"keyframe": "path", "beat": 1}, {"keyframe": "look up", "beat": 1, "cut_reason": "循视线看花。"}]
            if name == "appreciation":
                voice.append({"role": "narration", "text": "这是门外人的猜想。", "beat": 2})
                rows.append({"keyframe": "detail", "beat": 2})
            rows.append({"keyframe": "end", "span": "finale", "cut_reason": f"{name} 收束"})
            put(e / inputs["voice_plan"], {"jobs": [{"segments": voice}]})
            put(e / inputs["manifest"], {"shots": rows})

    def cli(self, command, expected=0):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(CLI), command, str(self.episode)],
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def test_plan_writes_both_editions_before_images_and_supports_old_specs(self):
        plan = self.cli("plan")
        self.assertEqual(plan["required_images"], 8)
        path = self.episode / plan["storyboard"]
        md = path.read_text(encoding="utf-8")
        recitation, appreciation = md.split("## 赏析版\n")
        self.assertIn(self.project["recitation_arc"], md)
        self.assertEqual(md.count("小扣柴扉久不开。"), 2)
        self.assertNotIn("这是门外人的猜想。", recitation)
        self.assertIn("这是门外人的猜想。", appreciation)
        self.assertNotIn("appreciation 收束", recitation)
        self.assertIn("墙瓦先入画。", md)
        self.assertIn("杏花枝头清晰可见。", md)
        self.assertIn("木门合着。", md)
        self.assertNotIn("](frames/", md)
        del self.project["recitation_arc"]
        put(self.episode / "preprocess.json", self.project)
        self.cli("plan")
        self.assertIn("按现有分镜记录的动作", path.read_text(encoding="utf-8"))

    def test_review_links_images_and_rechecks_only_the_edited_cut(self):
        handwritten = self.episode / "分镜说明.md"
        handwritten.write_text("导演手记", encoding="utf-8")
        for key in self.keys:
            folder = self.episode / "frames" / key
            folder.mkdir(parents=True)
            for side, color in (("first", "green"), ("last", "yellow")):
                Image.new("RGB", (32, 18), color).save(folder / f"{side}.png")
        self.cli("review")
        decisions = self.qa / "review.json"
        record = json.loads(decisions.read_text(encoding="utf-8"))
        for row in record["rows"]:
            row.update(result="pass", observation="Fixture approval for this signature.")
        put(decisions, record)
        handoff = self.cli("verify")
        saved = json.loads((self.qa / "handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["storyboard"], handoff["storyboard"])
        self.assertNotEqual(saved["storyboard"], handwritten.name)
        self.assertEqual(handwritten.read_text(encoding="utf-8"), "导演手记")
        md = (self.episode / saved["storyboard"]).read_text(encoding="utf-8")
        self.assertIn("](frames/look%20up/last.png)", md)
        manifest = self.episode / "recitation.json"
        cuts = json.loads(manifest.read_text(encoding="utf-8"))
        cuts["shots"][-1]["cut_reason"] = "沿枝头回看全诗。"
        put(manifest, cuts)
        self.assertIn("recitation/look up/end", self.cli("verify", expected=2)["detail"])
        self.cli("review")
        rows = json.loads(decisions.read_text(encoding="utf-8"))["rows"]
        pending = [row for row in rows if row["result"] == "pending"]
        self.assertEqual([row["id"] for row in pending], ["recitation/look up/end"])
        self.assertEqual(pending[0]["context"]["cut_reason"], "沿枝头回看全诗。")
