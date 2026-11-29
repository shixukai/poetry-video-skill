"""Exercise the creator-facing storyboard through the normal preprocessing CLI."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops


CLI = Path(__file__).resolve().parents[1] / "poetry-video-preprocessing" / "scripts" / "preprocess.py"
CHECK = CLI.parents[2] / "poetry-video-production/scripts/check_consistency.py"
OPENING = "南宋的叶绍翁把访园未遇写进了诗里。"
READING = "这是门外人的猜想。一个“应”字留下了余地，他连园主的面都没见着。"


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.episode = e = Path(folder.name)
        delivery = TemporaryDirectory()
        self.addCleanup(delivery.cleanup)
        self.delivery = Path(delivery.name)
        self.work = e / "work" / "poetry-previews"
        self.env = {**os.environ, "POETRY_VIDEO_PREPROCESS_DIR": str(self.delivery),
                    "POETRY_VIDEO_PREPROCESS_WORK_DIR": str(self.work)}
        self.env.pop("POETRY_VIDEO_DELIVERY_ROOT", None)
        self.qa = e / "qa" / "preprocess"
        self.editions = {name: {"manifest": f"{name}.json", "voice_plan": f"{name}-text.json"}
                         for name in ("recitation", "appreciation")}
        self.project = {"author": "叶绍翁", "title": "游园不值", "keyframes_spec": "spec.json",
                        "size": [640, 360], "editions": self.editions, "recitation_arc": "访园未遇，抬头见春。"}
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
            manifest = {"shots": rows}
            if name == "appreciation":
                voice.extend({"role": "narration", "text": text, "beat": 2} for text in (OPENING, READING))
                manifest["appreciation_review"] = {
                    "opening": {"who": "叶绍翁", "when": "南宋", "why": "访园未遇"},
                    "passages": [{"verse": "".join(s["text"] for s in poem), "beat": 2, "reading": READING}],
                }
                rows.append({"keyframe": "detail", "beat": 2})
            rows.append({"keyframe": "end", "span": "finale", "cut_reason": f"{name} 收束"})
            put(e / inputs["voice_plan"], {"jobs": [{"segments": voice}]})
            put(e / inputs["manifest"], manifest)

    def cli(self, command, expected=0, *, episode=None, extra=()):
        target = [] if command == "audit" else [str(episode or self.episode)]
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(CLI), command, *target, *map(str, extra)],
                              capture_output=True, encoding="utf-8", env=self.env, cwd=self.episode)
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def production_script_check(self, manifest, expected=0):
        args = [sys.executable, "-B", "-X", "utf8", str(CHECK), "appreciation",
                str(self.episode / "appreciation-text.json"), "--manifest", str(manifest)]
        proc = subprocess.run(args, capture_output=True, encoding="utf-8", cwd=self.episode, env=self.env)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def test_both_script_gates_check_the_spoken_reading_before_images(self):
        voice_path = self.episode / "appreciation-text.json"
        manifest_path = self.episode / "appreciation.json"
        voice = json.loads(voice_path.read_text("utf-8"))
        manifest = json.loads(manifest_path.read_text("utf-8"))
        segments = voice["jobs"][0]["segments"]
        review = manifest["appreciation_review"]

        def rejected(reason):
            put(voice_path, voice)
            put(manifest_path, manifest)
            pre = self.cli("plan", expected=2)["detail"]
            prod = self.production_script_check(manifest_path, expected=1)["detail"]
            self.assertEqual(pre, prod)
            self.assertIn(reason, pre)

        # A compact reading is enough, including when the bridge and reading share one recording segment.
        segments[-2:] = [{"beat": 2, "role": "narration", "text": OPENING + READING}]
        put(voice_path, voice)
        self.cli("plan")
        self.assertEqual(self.production_script_check(manifest_path)["matched_passages"], 1)
        self.assertIn("**赏析所据原句**　应怜屐齿印苍苔，小扣柴扉久不开。", (self.episode / "分镜说明.md").read_text("utf-8"))

        segments[-1]["text"] = "这是门外人的猜想。"
        rejected("只有开场一句")
        segments[-1]["text"] = OPENING + "叩门无人应，门外有青苔。"
        rejected("请摘出旁白")
        segments[-1]["text"] = OPENING + READING
        review["opening"]["when"] = "某年三月"
        rejected("opening.when")
        review["opening"]["when"] = "南宋"
        review["passages"][0]["verse"] = "应怜屐齿印苍苔"
        rejected("小扣柴扉久不开")
        review["passages"][0]["beat"] = 1
        rejected("第 1 段")

    def test_legacy_spoken_blocks_support_local_review_without_changing_the_package(self):
        voice_path = self.episode / "appreciation-text.json"
        manifest_path = self.episode / "appreciation.json"
        plan = json.loads(voice_path.read_text("utf-8"))
        plan["jobs"][0]["segments"][-1]["beat"] = 3
        put(voice_path, plan)
        manifest = json.loads(manifest_path.read_text("utf-8"))
        manifest["appreciation_review"]["passages"][0]["beat"] = 3
        put(manifest_path, manifest)
        # During a new local revision the writer can check the script before regenerating the storyboard.
        put(self.qa / "handoff.json", {"status": "requires_verification"})
        self.production_script_check(manifest_path)
        # Older deliveries already have the full narration under the beat headings but no review excerpts.
        package = self.episode / "prior-package"
        put(package / "cuts/appreciation.json", {"shots": manifest["shots"]})
        receipt = package / "qa/preprocess/handoff.json"
        put(receipt, {"status": "verified", "delivery_status": "delivered"})
        board = package / "分镜说明.md"
        old_text = (f"## 赏析版\n\n### 第 2 段\n\n**赏析旁白**\n\n> {OPENING}\n\n"
                    f"### 第 3 段\n\n**赏析旁白**\n\n> {READING}\n\n"
                    "### 片尾\n\n**片尾画面全文**\n\n> 小扣柴扉久不开。\n")
        board.write_text(old_text, encoding="utf-8")
        manifest["preprocess_handoff"] = str(receipt)
        put(manifest_path, manifest)
        self.production_script_check(manifest_path)
        self.assertEqual(board.read_text("utf-8"), old_text)
        plan["jobs"][0]["segments"][-1]["beat"] = 2
        put(voice_path, plan)
        self.assertIn("第 2 段与已确认", self.production_script_check(manifest_path, expected=1)["detail"])

    def test_plan_writes_both_editions_before_images_and_supports_old_specs(self):
        plan = self.cli("plan")
        self.assertEqual(plan["required_images"], 8)
        path = self.episode / plan["storyboard"]
        md = path.read_text(encoding="utf-8")
        recitation, appreciation = md.split("## 赏析版\n")
        self.assertIn(self.project["recitation_arc"], md)
        for edition in (recitation, appreciation):
            last = edition.split("### 片尾\n")[1]
            self.assertIn("《游园不值》　叶绍翁", last)
            self.assertIn("应怜屐齿印苍苔，", last)
            self.assertIn("小扣柴扉久不开。", last)
            self.assertNotIn("这是门外人的猜想。", last)
            self.assertNotIn("**朗诵**", last)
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

    def review_fixture(self, *, master=False, complete_storyboard=True):
        if master:
            self.project["size"] = [1920, 1080]
            put(self.episode / "preprocess.json", self.project)
            if complete_storyboard:
                spec_path = self.episode / "spec.json"
                spec = json.loads(spec_path.read_text(encoding="utf-8"))
                for shot in spec["shots"]:
                    notes = shot.setdefault("storyboard", {})
                    notes.setdefault("first", "青苔小径与柴门入画。")
                    notes.setdefault("last", "画面落定在设计好的终点。")
                put(spec_path, spec)
                app_path = self.episode / "appreciation.json"
                app = json.loads(app_path.read_text(encoding="utf-8"))
                for row in app["shots"][1:]:
                    row.setdefault("cut_reason", "承接上一镜视线转入赏析。")
                put(app_path, app)
        for key in self.keys:
            folder = self.episode / "frames" / key
            folder.mkdir(parents=True)
            for side, color in (("first", "green"), ("last", "yellow")):
                img = Image.new("RGB", self.project["size"], color)
                img.save(folder / f"{side}.png")
                if key == "end":
                    plate = self.episode / "refs" / "plates" / key / f"{side}.png"
                    plate.parent.mkdir(parents=True, exist_ok=True)
                    img.save(plate)
        self.cli("compose-finale")
        self.cli("review")
        decisions = self.qa / "review.json"
        record = json.loads(decisions.read_text(encoding="utf-8"))
        for row in record["rows"]:
            row.update(result="pass", observation="Fixture approval for this signature.")
            if "style_observation" in row:
                row["style_observation"] = "Both fixture frames have the reference's flat surface shading."
            if "full_text_readable" in row:
                row["full_text_readable"] = {"first": "pass", "last": "pass"}
            elif "text_image_observation" in row:
                row["text_image_observation"] = "Fixture evidence for the assigned words."
        put(decisions, record)

    def test_card_columns_must_match_the_complete_script_in_order(self):
        path = self.episode / "recitation.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for columns in (["应怜屐齿印苍苔"], ["小扣柴扉久不开", "应怜屐齿印苍苔"], ["应怜屐齿印青苔", "小扣柴扉久不开"]):
            with self.subTest(columns=columns):
                manifest["full_poem_finale"] = {"columns": columns}
                put(path, manifest)
                self.assertIn("complete recited poem", self.cli("plan", expected=2)["detail"])

    def test_misassigned_visual_cue_is_rejected(self):
        path = self.episode / "spec.json"
        spec = json.loads(path.read_text(encoding="utf-8"))
        notes = spec["shots"][1]["storyboard"]
        notes.update(text_cue="九万里风鹏正举", visual_evidence="羽翼越过云肩。")
        put(path, spec)
        self.assertIn("its actual script beat", self.cli("plan", expected=2)["detail"])
        notes.update(text_cue="小扣柴扉", visual_evidence="手指叩在门扇上。")
        put(path, spec)
        self.cli("plan")
        self.assertIn("手指叩在门扇上。", (self.episode / "分镜说明.md").read_text(encoding="utf-8"))

    def test_both_editions_share_the_card_even_on_different_backgrounds(self):
        path = self.episode / "spec.json"
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["shots"].append({**spec["shots"][-1], "key": "other end"})
        put(path, spec)
        path = self.episode / "appreciation.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["shots"][-1]["keyframe"] = "other end"
        put(path, manifest)
        self.cli("plan")
        manifest["full_poem_finale"] = {"columns": ["应怜屐齿印苍苔", "小扣柴扉久不开"], "dark_theme": True}
        put(path, manifest)
        self.assertIn("Both editions must use the same", self.cli("plan", expected=2)["detail"])

    def test_full_text_in_the_wrong_position_fails_even_after_visual_approval(self):
        self.review_fixture()
        target = self.episode / "frames/end/last.png"
        correct_pixels = target.read_bytes()
        with Image.open(self.episode / "refs/plates/end/last.png") as plate, \
                Image.open(self.episode / "refs/lettering/end/text.png") as layer:
            shifted = ImageChops.offset(layer, 12, 0)
            Image.alpha_composite(plate.convert("RGBA"), shifted).convert("RGB").save(target)
        self.cli("review")
        path = self.qa / "review.json"
        decisions = json.loads(path.read_text(encoding="utf-8"))
        finale = next(row for row in decisions["rows"] if row["id"] == "shot/end")
        self.assertEqual(finale["context"]["off_template"], ["last"])
        finale.update(result="pass", observation="All the words are still present.",
                      full_text_readable={"first": "pass", "last": "pass"})
        put(path, decisions)
        self.assertIn("channel finale style mismatch (last)", self.cli("verify", expected=2)["detail"])
        self.env["POETRY_VIDEO_CHROMIUM"] = str(self.episode / "no-browser")
        self.cli("compose-finale")
        self.assertEqual(target.read_bytes(), correct_pixels)

    def test_each_final_frame_needs_visible_text_and_its_own_readthrough(self):
        self.review_fixture()
        self.cli("verify")
        record_path = self.qa / "review.json"
        record = json.loads(record_path.read_text(encoding="utf-8"))
        row = next(r for r in record["rows"] if r["id"] == "shot/end")
        row["full_text_readable"]["last"] = "pending"
        put(record_path, record)
        self.assertIn("full_text_readable", self.cli("verify", expected=2)["detail"])
        row["full_text_readable"]["last"] = "pass"
        put(record_path, record)
        scenic = next(r for r in record["rows"] if r["id"] == "shot/path")
        previous_style = scenic.pop("style_observation")
        put(record_path, record)
        self.assertIn("style_observation", self.cli("verify", expected=2)["detail"])
        scenic["style_observation"] = previous_style
        put(record_path, record)
        for side in ("first", "last"):
            with self.subTest(side=side):
                target = self.episode / "frames/end" / f"{side}.png"
                saved = target.read_bytes()
                with Image.open(self.episode / "refs/plates/end" / target.name) as plate:
                    plate.save(target, compress_level=1)
                self.assertIn("full poem missing from " + side, self.cli("verify", expected=2)["detail"])
                target.write_bytes(saved)
        self.cli("verify")

    def test_review_links_images_and_rechecks_only_the_edited_cut(self):
        handwritten = self.episode / "分镜说明.md"
        handwritten.write_text("导演手记", encoding="utf-8")
        self.review_fixture()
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
        rows = json.loads((self.qa / "review.json").read_text(encoding="utf-8"))["rows"]
        pending = [row for row in rows if row["result"] == "pending"]
        self.assertEqual([row["id"] for row in pending], ["recitation/look up/end"])
        self.assertEqual(pending[0]["context"]["cut_reason"], "沿枝头回看全诗。")

    SLUG = "叶绍翁_游园不值"

    def shared_entries(self):
        return sorted(p.relative_to(self.delivery).as_posix() for p in self.delivery.rglob("*"))

    def channel(self):
        channel = self.episode / "channel"
        for name in ("待评审", "待发布", "已发布"):
            (channel / name).mkdir(parents=True, exist_ok=True)
        (channel / "已发布/已发布诗词索引.md").write_text("# 已发布诗词索引\n", encoding="utf-8")
        self.env["POETRY_VIDEO_DELIVERY_ROOT"] = str(channel)

    def approve(self, record):
        for row in record["rows"]:
            row.update(result="pass", observation="Fixture approval for this signature.")
            if "style_observation" in row:
                row["style_observation"] = "Both fixture frames have the reference's flat surface shading."
            if "full_text_readable" in row:
                row["full_text_readable"] = {"first": "pass", "last": "pass"}
            elif "text_image_observation" in row:
                row["text_image_observation"] = "Fixture evidence for the assigned words."
        put(self.qa / "review.json", record)

    def test_confirmed_delivery_writes_exactly_one_standard_package(self):
        self.review_fixture(master=True)
        for folder in ("originals", "prompts", "refs", "plates"):
            put(self.episode / folder / "internal.json", {"source": "retained locally"})
        local = self.cli("verify")
        self.assertEqual((local["status"], local["delivery_status"]), ("verified_local", "pending"))
        self.assertEqual(local["standard_name"], self.SLUG)
        self.assertTrue((self.episode / "分镜总览.jpg").is_file())
        self.assertEqual(self.shared_entries(), [])
        result = self.cli("deliver", extra=("--approved-preview", local["preview_id"]))
        target = self.delivery / self.SLUG
        self.assertEqual((result["status"], Path(result["episode_dir"])), ("delivered", target.resolve()))
        self.assertEqual((result["format"], result["delivery_status"]), ("poetry-preprocessing/1", "delivered"))
        self.assertEqual(result["preview_id"], local["preview_id"])
        files = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
        expected = {*result["sha256"], "分镜说明.md", "cuts/recitation.json", "cuts/appreciation.json",
                    "qa/preprocess/handoff.json"}
        self.assertEqual(files, expected)
        self.assertEqual(len(files), len(self.keys) * 2 + 4)
        # Nothing besides the package: no lock, reservation, overview or transfer folder.
        self.assertEqual([p.name for p in self.delivery.iterdir()], [self.SLUG])
        record = json.loads((self.qa / "delivery.json").read_text(encoding="utf-8"))
        self.assertEqual(record["preview_id"], local["preview_id"])
        # A repeat is idempotent, and verify on the shared package never writes.
        receipt = target / "qa/preprocess/handoff.json"
        saved = receipt.read_bytes()
        self.assertEqual(self.cli("deliver", extra=("--approved-preview", local["preview_id"]))["status"],
                         "already_delivered")
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["delivery_status"], "delivered")
        self.assertEqual(receipt.read_bytes(), saved)

        # A separate production project can use just the package's reviewed words and edit evidence.
        voice_path = self.episode / "appreciation-text.json"
        plan = json.loads(voice_path.read_text("utf-8"))
        segments = plan["jobs"][0]["segments"]
        segments[-2:] = [{"role": "narration", "beat": 2, "text": OPENING + READING}]
        put(voice_path, plan)
        summary = [{"duration_s": 12, "segments": [
            {**seg, "start": i * 3.0, "end": i * 3.0 + 2.5} for i, seg in enumerate(segments)]}]
        summary_path = self.episode / "speech.json"
        put(summary_path, summary)
        manifest = json.loads((target / "cuts/appreciation.json").read_text("utf-8"))
        del manifest["appreciation_review"]
        manifest.update(preprocess_handoff=str(receipt), voice_plan_json=str(voice_path),
                        voice_summary_json=str(summary_path), full_poem_finale=local["visual"]["finale_cards"]["end"])
        for shot in manifest["shots"]:
            shot["file"] = shot["keyframe"] + ".mp4"
        production_manifest = self.episode / "production.json"
        put(production_manifest, manifest)
        self.assertEqual(self.production_script_check(production_manifest)["status"], "passed")
        builder = CHECK.with_name("build_episode_master.py")
        cmd = [sys.executable, "-B", "-X", "utf8", str(builder), "--manifest", str(production_manifest), "--plan-clips"]
        def plan_clips():
            return subprocess.run(cmd, capture_output=True, encoding="utf-8", cwd=self.episode, env=self.env)
        built = plan_clips()
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual(len(json.loads(built.stdout)["shots"]), len(manifest["shots"]))
        summary[0]["segments"][-1]["text"] = "仍然引用的是上一稿配音。"
        put(summary_path, summary)
        self.assertIn("synthesized voice summary", plan_clips().stderr)
        segments[-1]["text"] += "此处又添了一句。"
        put(voice_path, plan)
        self.assertIn("第 2 段与已确认", self.production_script_check(production_manifest, expected=1)["detail"])
        self.assertIn("第 2 段与已确认", plan_clips().stderr)

    def test_unconfirmed_or_changed_preview_leaves_shared_root_empty(self):
        self.review_fixture(master=True)
        confirmed = self.cli("verify")["preview_id"]
        self.assertIn("not the preview the creator confirmed",
                      self.cli("deliver", extra=("--approved-preview", "wrong-version"), expected=2)["detail"])
        frame = self.episode / "frames/path/first.png"
        Image.new("RGB", (1920, 1080), "blue").save(frame)
        self.cli("deliver", extra=("--approved-preview", confirmed), expected=2)
        frame.unlink()
        self.cli("deliver", extra=("--approved-preview", confirmed), expected=2)
        self.assertEqual(self.shared_entries(), [])

    def test_preview_size_cannot_be_delivered_as_a_standard_master(self):
        self.review_fixture()
        confirmed = self.cli("verify")["preview_id"]
        self.assertIn("1920x1080", self.cli("deliver", extra=("--approved-preview", confirmed), expected=2)["detail"])
        self.assertEqual(self.shared_entries(), [])

    def test_revision_replaces_the_package_only_when_confirmed(self):
        self.review_fixture(master=True)
        first = self.cli("verify")["preview_id"]
        self.cli("deliver", extra=("--approved-preview", first))
        manifest = self.episode / "recitation.json"
        cuts = json.loads(manifest.read_text(encoding="utf-8"))
        cuts["shots"][-1]["cut_reason"] = "沿枝头回看全诗。"
        put(manifest, cuts)
        self.cli("review")
        self.approve(json.loads((self.qa / "review.json").read_text(encoding="utf-8")))
        second = self.cli("verify")["preview_id"]
        self.assertNotEqual(first, second)
        target = self.delivery / self.SLUG
        before = (target / "cuts/recitation.json").read_bytes()
        self.assertIn("--replace", self.cli("deliver", extra=("--approved-preview", second), expected=2)["detail"])
        self.assertEqual((target / "cuts/recitation.json").read_bytes(), before)
        result = self.cli("deliver", extra=("--approved-preview", second, "--replace"))
        self.assertEqual((result["status"], result["replaced"], result["preview_id"]), ("delivered", True, second))
        self.assertIn("沿枝头回看全诗。", (target / "cuts/recitation.json").read_text(encoding="utf-8"))
        self.assertEqual([p.name for p in self.delivery.iterdir()], [self.SLUG])

    def test_nonstandard_or_duplicate_folders_are_never_touched(self):
        self.review_fixture(master=True)
        confirmed = self.cli("verify")["preview_id"]
        legacy = self.delivery / self.SLUG / "originals" / "draft.json"
        put(legacy, {"draft": True})
        detail = self.cli("deliver", extra=("--approved-preview", confirmed, "--replace"), expected=2)["detail"]
        self.assertIn("not a valid standard package", detail)
        self.assertEqual(self.shared_entries(), [f"{self.SLUG}", f"{self.SLUG}/originals", f"{self.SLUG}/originals/draft.json"])
        (legacy).unlink()
        legacy.parent.rmdir()
        legacy.parent.parent.rmdir()
        put(self.delivery / f"{self.SLUG}_重制版/qa/preprocess/dedup.json",
            {"status": "clear", "author": "叶绍翁", "title": "游园不值"})
        detail = self.cli("deliver", extra=("--approved-preview", confirmed), expected=2)["detail"]
        self.assertIn(f"{self.SLUG}_重制版", detail)
        self.assertFalse((self.delivery / self.SLUG).exists())

    def test_tampering_with_a_delivered_package_is_detected_read_only(self):
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        target = self.delivery / self.SLUG
        receipt = target / "qa/preprocess/handoff.json"
        saved = receipt.read_bytes()
        extra_copy = target / "最后一帧_全诗.png"
        extra_copy.write_bytes((target / "frames/end/last.png").read_bytes())
        self.assertIn("Unexpected file", self.cli("verify", episode=self.SLUG, extra=("--delivered",), expected=2)["detail"])
        extra_copy.unlink()
        damaged = target / "frames/path/first.png"
        original = damaged.read_bytes()
        damaged.write_bytes(b"damaged")
        self.assertIn("SHA-256", self.cli("verify", episode=self.SLUG, extra=("--delivered",), expected=2)["detail"])
        self.assertEqual(receipt.read_bytes(), saved)
        damaged.write_bytes(original)
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["delivery_status"], "delivered")

    def test_local_commands_never_write_to_the_shared_folder(self):
        self.channel()
        args = ("--author", "叶绍翁", "--title", "游园不值")
        result = self.cli("dedup", episode="new-episode", extra=args)
        workspace = self.work / "new-episode"
        self.assertEqual((Path(result["episode_dir"]), result["standard_name"]), (workspace, self.SLUG))
        self.assertTrue((workspace / "qa/preprocess/dedup.json").is_file())
        init = self.cli("init", episode="new-episode")
        config = json.loads((workspace / "preprocess.json").read_text(encoding="utf-8"))
        self.assertEqual((init["status"], init["nonstandard_inputs"]), ("initialized", []))
        self.assertEqual(config["editions"]["recitation"], {"manifest": "cuts/recitation.json",
                                                            "voice_plan": "script/recitation.json"})
        for name in ("dedup", "init", "plan", "compose-finale", "review", "deliver"):
            extra = args if name == "dedup" else ("--approved-preview", "x") if name == "deliver" else ()
            self.cli(name, episode=self.delivery / "new-episode", extra=extra, expected=2)
        self.assertEqual(self.shared_entries(), [])

    def test_dedup_sees_delivered_packages_and_supports_a_revision(self):
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        self.channel()
        args = ("--author", "叶绍翁", "--title", "游园不值")
        duplicate = self.cli("dedup", episode="next-episode", expected=1, extra=args)
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertIn(self.SLUG, [row["project"] for row in duplicate["matches"]])
        revision = self.cli("dedup", episode="next-episode", extra=(*args, "--revise"))
        self.assertEqual((revision["status"], revision["revision_of"]["project"]), ("clear", self.SLUG))

    def test_audit_lists_everything_that_is_not_a_standard_package(self):
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        target = self.delivery / self.SLUG
        # OS / NAS thumbnail sidecars never invalidate a clean delivered package.
        (target / "Thumbs.db").write_bytes(b"thumb")
        (self.delivery / ".DS_Store").write_bytes(b"finder")
        clean = self.cli("audit")
        self.assertEqual(clean["status"], "clean")
        self.assertEqual(clean["standard_packages"], [self.SLUG])
        self.assertEqual(clean["os_metadata"], [".DS_Store"])
        verified = self.cli("verify", episode=self.SLUG, extra=("--delivered",))
        self.assertEqual(verified["delivery_status"], "delivered")
        self.assertEqual(verified["os_metadata"], ["Thumbs.db"])
        # Real stray files (such as an old lock file) and legacy folders fail audit.
        (self.delivery / ".poetry-preprocessing.lock").write_bytes(b"")
        put(self.delivery / "李白_独坐敬亭山/originals/a.json", {})
        report = self.cli("audit", expected=1)
        self.assertEqual(report["standard_packages"], [self.SLUG])
        self.assertEqual(report["stray_files"], [".poetry-preprocessing.lock"])
        self.assertEqual([row["name"] for row in report["nonstandard_folders"]], ["李白_独坐敬亭山"])

    def test_incomplete_storyboard_is_blocked_from_delivery(self):
        self.review_fixture(master=True, complete_storyboard=False)
        local = self.cli("verify")
        self.assertFalse(local["storyboard_complete"])
        self.assertTrue(local["missing_storyboard_fields"])
        detail = self.cli("deliver", extra=("--approved-preview", local["preview_id"]), expected=2)["detail"]
        self.assertIn("待补", detail)
        self.assertEqual(self.shared_entries(), [])

    def test_shared_narration_and_visual_gates_block_violations_at_plan(self):
        voice_path = self.episode / "appreciation-text.json"
        voice = json.loads(voice_path.read_text(encoding="utf-8"))
        for bad_text, snippet in (("刚刚这首诗写的是春游。", "cheap_transition"),
                                  ("诗眼落在一个扣字上。", "exam_style_appreciation"),
                                  ("走过岁月的长河仍觉动人。", "ai_cliche_sentiment"),
                                  ("应怜<屐|JI1>齿印苍苔。", "polyphone markup")):
            with self.subTest(bad_text=bad_text):
                voice["jobs"][0]["segments"][-1]["text"] = bad_text
                put(voice_path, voice)
                self.assertIn(snippet, self.cli("plan", expected=2)["detail"])
        voice["jobs"][0]["segments"][-1]["text"] = READING
        put(voice_path, voice)
        spec_path = self.episode / "spec.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        spec["shots"][1]["storyboard"]["first"] = "书生踩着木屐走过青苔。"
        put(spec_path, spec)
        self.assertIn("prohibited footwear", self.cli("plan", expected=2)["detail"])
        spec["shots"][1]["storyboard"]["first"] = "UE5 MetaHuman 风格书生抬头看墙头。"
        put(spec_path, spec)
        self.assertIn("realism/game-CG trigger", self.cli("plan", expected=2)["detail"])
        # Original poem text in text_cue may still quote 屐齿 while visual description shows cloth shoes.
        spec["shots"][1]["storyboard"].update(first="墙瓦先入画。", text_cue="屐齿印苍苔", visual_evidence="布鞋轻踏苔径。")
        put(spec_path, spec)
        self.cli("plan")

    def test_legacy_folder_without_receipt_is_still_caught_by_dedup(self):
        put(self.delivery / "叶绍翁_游园不值_旧版/preprocess.json", {"author": "叶绍翁", "title": "游园不值"})
        self.channel()
        duplicate = self.cli("dedup", episode="fresh-try", expected=1,
                             extra=("--author", "叶绍翁", "--title", "游园不值"))
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertIn("叶绍翁_游园不值_旧版", [row["project"] for row in duplicate["matches"]])

    def test_per_shot_typography_is_checked_before_drawing(self):
        path = self.episode / "recitation.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for key, value in (("font_size", 41), ("font_family", "Another face"), ("title_size", 68)):
            with self.subTest(key=key):
                manifest["verse_overlays"] = [{"beat": 1, key: value}]
                put(path, manifest)
                self.assertIn("Channel typography", self.cli("plan", expected=2)["detail"])


class ScreenTypeTests(unittest.TestCase):
    def test_production_and_preprocessing_use_the_same_type_roles(self):
        repo = CLI.parents[2]
        sys.path.insert(0, str(repo / "poetry-video-production/scripts"))
        sys.path.insert(0, str(CLI.parent))
        from build_episode_master import write_hyperframes_project
        from finale_card import still_document
        from finale_template import check_handoff_finale, finale_markup, template_digest
        from screen_typography import exported_type_issues, sizes, type_css

        card = {"title": "无门关·平常是道", "author": "宋·无门慧开", "columns": ["春有百花秋有月", "夏有凉风冬有雪"]}
        with TemporaryDirectory() as tmp:
            project = Path(tmp)
            write_hyperframes_project({"title": card["title"], "voice_dur_s": 5, "full_poem_finale": card},
                                      [], [], [], 15, 9, project)
            overlay = (project / "compositions/poetry-overlays.html").read_text(encoding="utf-8")
            still = still_document(card, "fonts")
            for doc in (still, overlay):
                self.assertIn(finale_markup(card), doc)
                self.assertIn(type_css(card["title"], 2), doc)
            self.assertEqual([sizes(card["title"], n)["verse"] for n in (4, 6, 9)], [54, 44, 36])
            self.assertEqual(sizes(card["title"], 4)["title"], 53)
            self.assertEqual(sizes("定风波", 4)["title"], 86)
            self.assertEqual(sizes("无门关\n平常是道", 4)["title"], 72)
            self.assertEqual(sizes(card["title"], 4, title_size=61)["title"], 61)
            self.assertEqual(exported_type_issues(project), [])
            fonts = repo / "shared/assets/fonts"
            receipt = {"status": "verified", "technical": {"size": [1920, 1080]}, "orders": {"recitation": ["end"]},
                       "visual": {"finale_template_sha256": {"end": template_digest(card, (1920, 1080), fonts)}}}
            put(project / "qa/preprocess/handoff.json", receipt)
            manifest = {"shots": [{"keyframe": "end"}]}
            check_handoff_finale(manifest, project, card, fonts)
            with self.assertRaisesRegex(ValueError, "differs from the approved storyboard"):
                check_handoff_finale(manifest, project, {**card, "title_size": 61}, fonts)
            path = project / "compositions/captions.html"
            original = path.read_text(encoding="utf-8")
            for wrong in ('font-size: 35px', 'font-family: "SongBrushTitle"'):
                path.write_text(original.replace('font-size: 38px', wrong), encoding="utf-8")
                self.assertIn("channel_type_role", [issue["type"] for issue in exported_type_issues(project)])


class SharedStandardsTests(unittest.TestCase):
    def test_episode_names_follow_the_shared_slug(self):
        sys.path.insert(0, str(CLI.parents[2] / "shared/scripts"))
        from poem_index import episode_slug, parse_slug_author_title

        cases = {("叶绍翁", "游园不值"): "叶绍翁_游园不值",
                 ("宋·李清照", "渔家傲·天接云涛连晓雾"): "李清照_渔家傲_天接云涛连晓雾",
                 ("李白", "《望庐山瀑布二首·其二》"): "李白_望庐山瀑布二首_其二",
                 ("无门慧开", "无门关·平常是道"): "无门慧开_无门关_平常是道"}
        for (author, title), slug in cases.items():
            self.assertEqual(episode_slug(author, title), slug)
            self.assertEqual(parse_slug_author_title(slug)[0], slug.split("_")[0])
        with self.assertRaises(ValueError):
            episode_slug("", "游园不值")

    def test_skill_documents_link_to_existing_files(self):
        import re

        repo = CLI.parents[2]
        documents = [repo / "poetry-video-preprocessing/SKILL.md", repo / "poetry-video-production/SKILL.md",
                     repo / "poetry-video-preprocessing/references/workflow.md",
                     repo / "shared/references/episode-standards.md", repo / "shared/references/appreciation-script.md",
                     repo / "poetry-video-production/references/script-and-voice.md", repo / "README.md"]
        for document in documents:
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", document.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                with self.subTest(document=document.name, target=target):
                    self.assertTrue((document.parent / target).exists())

    def test_production_script_cli_uses_shared_narration_rules(self):
        check_cli = CLI.parents[2] / "poetry-video-production/scripts/check_consistency.py"
        with TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.txt"
            good = Path(tmp) / "good.txt"
            bad.write_text("刚刚这首诗的诗眼落在一个扣字上。", encoding="utf-8")
            good.write_text("公元一二一一年春，叶绍翁走到朋友园门外。", encoding="utf-8")
            r_bad = subprocess.run([sys.executable, "-B", "-X", "utf8", str(check_cli), "script", str(bad)],
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r_bad.returncode, 1)
            cats = {f["category"] for f in json.loads(r_bad.stdout)["findings"]}
            self.assertEqual(cats, {"cheap_transition", "exam_style_appreciation"})
            r_good = subprocess.run([sys.executable, "-B", "-X", "utf8", str(check_cli), "script", str(good)],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r_good.returncode, 0, r_good.stderr)
            self.assertEqual(json.loads(r_good.stdout)["status"], "passed")

