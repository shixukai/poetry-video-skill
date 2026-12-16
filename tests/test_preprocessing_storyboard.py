"""Exercise the creator-facing storyboard through the normal preprocessing CLI."""
import json
import os
import shutil
import subprocess
import sys
import unittest

from camera_fixture import reviewed_index
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw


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
        base_env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
        self.env = {**base_env, "POETRY_VIDEO_ANCHOR_DIR": str(e / "_channel_anchors"),
                    "POETRY_VIDEO_PREPROCESS_DIR": str(self.delivery),
                    "POETRY_VIDEO_PREPROCESS_WORK_DIR": str(self.work)}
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
        for shot in shots[:-1]:
            shot.update(camera_move="locked_still", endpoint_delta_type="same_frame_acting")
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

    def production_script_check(self, manifest, expected=0, *, extra=()):
        args = [sys.executable, "-B", "-X", "utf8", str(CHECK), "appreciation",
                str(self.episode / "appreciation-text.json"), "--manifest", str(manifest), *extra]
        proc = subprocess.run(args, capture_output=True, encoding="utf-8", cwd=self.episode, env=self.env)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def production_cli(self, arguments, expected=0):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", *map(str, arguments)], capture_output=True,
                              input="", encoding="utf-8", env=self.env, cwd=self.episode)
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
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
        rejected("only an opening sentence")
        segments[-1]["text"] = OPENING + "叩门无人应，门外有青苔。"
        rejected("quote the words in the narration")
        segments[-1]["text"] = OPENING + READING
        review["opening"]["when"] = "某年三月"
        rejected("opening.when")
        review["opening"]["when"] = "南宋"
        review["passages"][0]["verse"] = "应怜屐齿印苍苔"
        rejected("小扣柴扉久不开")
        review["passages"][0]["beat"] = 1
        rejected("appreciation beat 1")

    def test_focused_script_precedes_shot_binding_and_an_outside_target_is_advisory(self):
        app_path = self.episode / "appreciation.json"
        strict = ("--require-focus",)
        self.assertIn("opening_quote", self.production_script_check(app_path, 1, extra=strict)["detail"])
        self.project.update(appreciation_focus_required=True, opening_selection_required=True)
        put(self.episode / "preprocess.json", self.project)
        for inputs in self.editions.values():
            voice_path = self.episode / inputs["voice_plan"]
            voice = json.loads(voice_path.read_text("utf-8"))
            segments = voice["jobs"][0]["segments"]
            segments.insert(0, {"role": "credit", "text": "《游园不值》，叶绍翁。", "beat": 1})
            put(voice_path, voice)
            card = {"title": "游园不值", "author": "宋·叶绍翁",
                    "columns": [s["text"] for s in segments if s["role"] == "poem"]}
            path = self.episode / inputs["manifest"]
            edit = json.loads(path.read_text("utf-8"))
            edit.update(opening_quote=None, full_poem_finale=card, verse_overlays=[dict(card, beat=1)])
            put(path, edit)
        app = json.loads(app_path.read_text("utf-8"))
        self.assertIn("appreciation_review.focus", self.cli("plan", expected=2)["detail"])
        self.assertIn("appreciation_review.focus", self.production_script_check(app_path, 1, extra=strict)["detail"])
        focus = {"emotion": "久候时仍体谅主人", "question": "门里没人应，他怎么猜想？",
                 "progression": "轻叩无声，转而替主人设想。", "phrase": "应", "landing": "连园主的面都没见着"}
        app["appreciation_review"]["focus"] = focus
        shots = app.pop("shots")
        overlays = app.pop("verse_overlays")
        put(app_path, app)
        timing = self.production_script_check(app_path, extra=strict)["appreciation_timing"]
        self.assertEqual((timing["tier"], timing["fit"]), ("standard", "below"))
        app["shots"] = shots
        app["verse_overlays"] = overlays
        for key in (None, "path", "end", "missing"):
            focus["keyframe"] = key
            put(app_path, app)
            self.assertIn("focus.keyframe", self.cli("plan", expected=2)["detail"])
        focus["keyframe"] = "detail"
        put(app_path, app)
        self.assertIn("text_cue", self.cli("plan", expected=2)["detail"])
        spec_path = self.episode / "spec.json"
        spec = json.loads(spec_path.read_text("utf-8"))
        spec["shots"][2]["storyboard"] = {"text_cue": "门外人的猜想", "visual_evidence": "他收回叩门的手，低头望向青苔。"}
        put(spec_path, spec)
        result = self.cli("plan")
        self.assertEqual(result["appreciation_timing"], timing)
        board = self.episode / result["storyboard"]
        for path in (board, self.episode / result["preview_html"]):
            contents = path.read_text("utf-8")
            self.assertIn(focus["question"], contents)
            self.assertIn("重点镜头", contents)
            self.assertIn("镜头 03", contents)
        sys.path.insert(0, str(CLI.parents[2] / "shared/scripts"))
        from appreciation import approved_narration
        self.assertEqual(approved_narration(board), {2: OPENING + READING})

        # The signed cut owns the creative choices even when the recording plan lives elsewhere.
        package = self.episode / "approved"
        put(package / "cuts/appreciation.json", app)
        shutil.copyfile(board, package / "分镜说明.md")
        receipt = package / "qa/preprocess/handoff.json"
        put(receipt, {"status": "verified", "delivery_status": "delivered"})
        app["preprocess_handoff"] = str(receipt)
        focus["tier"] = "extended"
        put(app_path, app)
        self.assertEqual(self.production_script_check(app_path)["appreciation_timing"], timing)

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
        self.assertIn("Appreciation beat 2 differs from the confirmed storyboard", self.production_script_check(manifest_path, expected=1)["detail"])

    def test_finale_can_show_a_later_beat_and_still_checks_the_full_recitation(self):
        card = {"title": "游园不值", "author": "宋·叶绍翁", "display_from_beat": 2, "columns": ["小扣柴扉久不开。"]}
        for edition, inputs in self.editions.items():
            voice_path = self.episode / inputs["voice_plan"]
            manifest_path = self.episode / inputs["manifest"]
            voice = json.loads(voice_path.read_text("utf-8"))
            manifest = json.loads(manifest_path.read_text("utf-8"))
            for segment in voice["jobs"][0]["segments"][1:]:
                segment["beat"] = 2 if segment["role"] == "poem" else 3
            manifest["shots"][1]["beat"] = 2
            manifest["full_poem_finale"] = card
            if edition == "appreciation":
                manifest["shots"][2]["beat"] = 3
                manifest["appreciation_review"]["passages"][0]["beat"] = 3
            put(voice_path, voice)
            put(manifest_path, manifest)
        self.cli("plan")
        board = (self.episode / "分镜说明.md").read_text("utf-8")
        self.assertEqual(board.count("**片尾画面全文**\n\n《游园不值》　宋·叶绍翁\n\n> 小扣柴扉久不开。"), 2)
        path = self.episode / self.editions["recitation"]["voice_plan"]
        voice = json.loads(path.read_text("utf-8"))
        voice["jobs"][0]["segments"][0]["text"] = "小园三月雨。"
        put(path, voice)
        self.assertIn("different recited verse", self.cli("plan", expected=2)["detail"])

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

    def test_html_preview_preserves_handwritten_pages_and_refreshes_partial_shots(self):
        from html.parser import HTMLParser
        from urllib.parse import unquote, urlsplit

        class PreviewLinks(HTMLParser):
            def __init__(self, page):
                super().__init__()
                self.images, self.links = [], []
                self.feed(page.read_text(encoding="utf-8"))

            def handle_starttag(self, tag, attrs):
                attributes = dict(attrs)
                if tag == "img":
                    self.images.append(attributes["src"])
                elif tag == "a":
                    self.links.append(attributes["href"])

        handwritten = self.episode / "人物与分镜预览.html"
        handwritten.write_text("我的分镜批注", encoding="utf-8")
        plan = self.cli("plan")
        page = self.episode / plan["preview_html"]
        self.assertNotEqual(page, handwritten)
        self.assertEqual(PreviewLinks(page).images, [])

        key = "look up"
        first = self.episode / "frames" / key / "first.png"
        first.parent.mkdir(parents=True)
        Image.new("RGB", (1600, 900), "green").save(first)
        self.assertEqual(self.cli("preview")["preview_html"], page.name)
        first_pass = PreviewLinks(page)
        self.assertIn("frames/look%20up/first.png", first_pass.links)
        self.assertNotIn("frames/look%20up/last.png", first_pass.links)
        self.assertEqual(len(set(first_pass.images)), 1)
        thumb = self.episode / unquote(urlsplit(first_pass.images[0]).path)
        with Image.open(thumb) as image:
            self.assertLess(image.width, 1600)

        Image.new("RGB", (1600, 900), "blue").save(first)
        self.cli("preview")
        refreshed = PreviewLinks(page)
        self.assertNotEqual(refreshed.images, first_pass.images)
        for ref in refreshed.links + refreshed.images:
            if not ref.startswith("#"):
                self.assertTrue((self.episode / unquote(urlsplit(ref).path)).is_file(), ref)
        self.assertEqual(handwritten.read_text(encoding="utf-8"), "我的分镜批注")
        self.assertFalse((self.qa / "handoff.json").exists())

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
        self.render_fixture_covers()
        self.approve_fixture_review()

    def render_fixture_covers(self):
        source = self.episode / "refs/visitor.png"
        source.parent.mkdir(parents=True, exist_ok=True)
        portrait = Image.new("RGB", (640, 360), "lightblue")
        draw = ImageDraw.Draw(portrait)
        draw.ellipse((300, 125, 340, 170), fill="bisque")
        draw.polygon([(300, 166), (340, 166), (359, 264), (282, 264)], fill="navy")
        portrait.save(source)
        art = {"keyframe": "refs/visitor.png", "character": "访客"}
        hooks = {"meta_line": "南宋·叶绍翁", "hook_line_1": "轻叩柴扉", "hook_line_2": "春色满园", "tagline": "全诗朗诵"}
        put(self.episode / "publish_covers.json", {
            "title": self.project["title"], "author": "南宋·叶绍翁", "seal": "诗心",
            "cover_a": {**art, "verse_col_1": "应怜屐齿印苍苔", "verse_col_2": "小扣柴扉久不开"},
            "cover_b": {**art, **hooks}, "cover_4x3": {**art, **hooks},
            "cover_vertical": {**art, "bottom_line_1": "春色满园", "bottom_line_2": "一枝红杏", "bottom_quote": "春色满园"},
        })
        return self.cli("covers")["covers"]

    def approve_fixture_review(self):
        self.cli("review")
        self.approve(json.loads((self.qa / "review.json").read_text("utf-8")))

    def add_cast(self):
        e = self.episode
        bible = json.loads((e / "bible.json").read_text("utf-8"))
        bible["characters"] = {cid: {"sheet": f"{cid}.png", "lock": "眉弓柔和，宽鼻尖与颊面简洁，发髻用宽束概括，穿宽袖布袍和软底布鞋。"}
                               for cid in ("poet", "friend")}
        put(e / "bible.json", bible)
        Image.new("RGB", (1024, 576), "pink").save(e / "benchmark.png")
        for name, color in (("poet", "gold"), ("friend", "blue")):
            Image.new("RGB", (80, 110), color).save(e / f"{name}.png")
        spec = json.loads((e / "spec.json").read_text("utf-8"))
        spec.update(char_style_anchor="benchmark.png", char_style_source="频道已采用的人物定稿 A",
                    character_style_sample="look up", character_style_face_box=[14, 18, 65, 82],
                    out_dir=str(e / "generated"))
        for shot in spec["shots"][1:3]:
            shot.update(use_char=True, characters=["poet", "friend"], acting_span="subtle_micro",
                        camera_move="locked_still", endpoint_delta_type="same_frame_acting")
            shot.setdefault("storyboard", {}).update(blocking="两人侧身错开，近处的人昂首。",
                                                     acting_arc="目光离开柴门，下颌抬起，望向墙头。")
        put(e / "spec.json", spec)
        return spec

    def returning_cast_fixture(self):
        spec = self.add_cast()
        e = self.episode
        pic = e / "earlier-face.png"
        Image.new("RGB", (180, 156), "#957050").save(pic)
        Image.new("RGB", (520, 300), "#314553").save(e / "rejected.png")
        spec["char_style_reject_board"] = "rejected.png"
        put(e / "spec.json", spec)
        sample = e / "frames/look up/first.png"
        sample.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "#234524").save(sample)
        bible = json.loads((e / "bible.json").read_text("utf-8"))
        bible["characters"]["poet"]["identity_reference"] = {
            "source_episode": "前作游园", "source_shots": ["s02", "00:07.5"], "images": [pic.name],
            "carry_over": "Preserve the broad cheek and soft chin.",
            "shift": "The older poet looks quietly toward the gate."}
        put(e / "bible.json", bible)
        return bible, pic

    def prepare_cast_readings(self):
        path = Path(self.cli("character-style")["record"])
        proof = json.loads(path.read_text("utf-8"))
        for key, row in proof["rows"].items():
            row.update(result="pass", shape="上睑围住虹膜，颊面收向圆下巴。",
                       surface="颊面有柔光，宽发束沿鬓边转弯。", closer_to="channel_animation_anchor",
                       wardrobe_fit="衣领交叠，低髻右后方露出一枚银簪。")
            if key.startswith("sheet/"):
                row.update(head_height_px=110, body_height_px=660,
                           face_distinctiveness="同一人的鼻尖与下巴在两幅图里相接，另一角色的颌面较宽。")
        put(path, proof)
        return path, proof

    def test_named_prior_face_leads_sheet_and_is_credited_in_storyboard(self):
        bible, pic = self.returning_cast_fixture()
        job = self.cli("image-job", extra=("--kind", "sheet", "--character", "poet", "--prompt", "在书房里的诗人。"))
        self.assertEqual([Path(p).name for p in job["refs"][:2]], [pic.name, "benchmark.png"])
        self.assertIn("PRIMARY FACIAL IDENTITY", job["prompt"])
        self.assertNotIn("COMPLETELY NEW, UNRELATED INDIVIDUAL", job["prompt"])
        self.assertIn(bible["characters"]["poet"]["identity_reference"]["shift"], job["prompt"])
        self.assertEqual(job["identity_reference"]["source_shots"], ["s02", "00:07.5"])
        self.cli("plan")
        self.assertIn("前作游园 · s02、00:07.5", (self.episode / "分镜说明.md").read_text("utf-8"))

    def test_aesthetic_reference_keeps_independent_casting(self):
        bible, pic = self.returning_cast_fixture()
        ch = bible["characters"]["poet"]
        ch.pop("identity_reference")
        ch["design_note"] = "借鉴前作领袖暗织纹在窗光下的层次。"
        put(self.episode / "bible.json", bible)
        job = self.cli("image-job", extra=("--kind", "sheet", "--character", "poet", "--prompt", "新角色的三视图。"))
        self.assertEqual(Path(job["refs"][0]).name, "benchmark.png")
        self.assertIn("COMPLETELY NEW, UNRELATED INDIVIDUAL", job["prompt"])
        self.assertNotIn(str(pic), job["refs"])
        self.assertNotIn("identity_reference", job)

    def test_returning_scene_jobs_use_the_current_costume_sheet(self):
        _, pic = self.returning_cast_fixture()
        self.prepare_cast_readings()
        self.cli("character-style", extra=("--confirm-pilot",))
        for kind, key in (("pilot", "look up"), ("frame", "detail")):
            job = self.cli("image-job", extra=("--kind", kind, "--shot", key, "--max-refs", "12",
                                               "--prompt", "诗人垂眸看门槛。"))
            self.assertEqual(Path(job["refs"][0]).name, "poet.png")
            self.assertNotIn(str(pic), job["refs"])

    def test_prior_face_hygiene_and_approval_follow_actual_sources(self):
        import hashlib
        bible, pic = self.returning_cast_fixture()
        e = self.episode
        anchors = e / "channel-identity-fixture"
        anchors.mkdir()
        legacy = e / "retired.png"
        Image.new("RGB", (472, 265), "brown").save(legacy)
        put(anchors / "anchors.json", {"rejected_legacy_anchors": [
            {"name": "old face", "sha256": hashlib.sha256(legacy.read_bytes()).hexdigest(), "reason": "retired"}]})
        self.env["POETRY_VIDEO_ANCHOR_DIR"] = str(anchors)
        ref = bible["characters"]["poet"]["identity_reference"]
        (e / "unreadable.png").write_bytes(b"not an image")
        for bad, reason in (("missing.png", "Missing"), ("retired.png", "retired reference"),
                            ("rejected.png", "review-only"), ("unreadable.png", "Unreadable")):
            ref["images"] = [bad]
            put(e / "bible.json", bible)
            problem = self.cli("image-job", expected=2, extra=("--kind", "sheet", "--character", "poet", "--prompt", "人物。"))
            self.assertIn(reason, problem["detail"])
            lint = subprocess.run([sys.executable, str(CHECK), "continuity-lint", str(e / "spec.json"), "--check-files"],
                                  cwd=e, env=self.env, capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(lint.returncode, 0)
            self.assertIn(reason, lint.stdout + lint.stderr)
        ref["images"] = [pic.name]
        put(e / "bible.json", bible)
        record, original = self.prepare_cast_readings()
        self.cli("character-style", extra=("--confirm-pilot",))
        Image.new("RGB", (180, 156), "coral").save(pic)
        self.assertIn("changed", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        self.cli("character-style")
        fresh = json.loads(record.read_text("utf-8"))
        for key in ("sheet/poet/default", "sample/look up"):
            self.assertNotEqual(original["rows"][key]["signature"], fresh["rows"][key]["signature"])
        self.assertEqual(original["rows"]["sheet/friend/default"]["signature"], fresh["rows"]["sheet/friend/default"]["signature"])
        self.assertIsNone(fresh["creator_confirmed_signature"])
        ref["source_shots"] = ["s03"]
        put(e / "bible.json", bible)
        self.assertIn("changed", self.cli("character-style", expected=2, extra=("--check",))["detail"])

    def test_visible_pilot_wardrobe_and_legacy_confirmed_reading(self):
        self.add_cast()
        sample = self.episode / "frames/look up/first.png"
        sample.parent.mkdir(parents=True)
        Image.new("RGB", (128, 96), "seagreen").save(sample)
        record, proof = self.prepare_cast_readings()
        row = proof["rows"]["sample/look up"]
        note = row["wardrobe_fit"]
        for value in ("", "符合"):
            row["wardrobe_fit"] = value
            put(record, proof)
            self.assertIn("wardrobe_fit", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        row["wardrobe_fit"] = note
        put(record, proof)
        self.cli("character-style", extra=("--confirm-pilot",))
        old = json.loads(record.read_text("utf-8"))
        old.pop("pilot_wardrobe_required")
        old["rows"]["sample/look up"].pop("wardrobe_fit")
        for key, old_sheet in old["rows"].items():
            if key.startswith("sheet/"):
                old_sheet.pop("face_distinctiveness")
                old_sheet.pop("wardrobe_fit")
        put(record, old)
        self.assertEqual(self.cli("character-style", extra=("--check",))["status"], "passed")
        self.cli("character-style")
        self.assertEqual(self.cli("character-style", extra=("--check",))["status"], "passed")

    def wardrobe_fixture(self, line, garment, visible):
        e = self.episode
        spec = self.add_cast()
        for shot in spec["shots"][1:3]:
            shot["characters"] = ["poet"]
        spec["shots"][1]["storyboard"].update(first=visible, action=visible)
        put(e / "spec.json", spec)
        for edition, files in self.editions.items():
            path = e / files["voice_plan"]
            voice = json.loads(path.read_text("utf-8"))
            voice["jobs"][0]["segments"][0]["text"] = line
            put(path, voice)
            if edition == "appreciation":
                path = e / files["manifest"]
                cut = json.loads(path.read_text("utf-8"))
                cut["appreciation_review"]["passages"][0]["verse"] = line + "小扣柴扉久不开。"
                put(path, cut)
        bible = json.loads((e / "bible.json").read_text("utf-8"))
        bible["characters"]["poet"]["states"] = {"default": garment}
        put(e / "bible.json", bible)
        return bible

    def test_literal_clothing_binds_source_state_shot_prompt_and_visual_review(self):
        e = self.episode
        garment = "有内衬的薄罗下裙，腰侧垂着两根窄带"
        visible = "女子拈开裙腰的带子，一幅薄罗垂过膝头。"
        bible = self.wardrobe_fixture("轻解罗裳，", garment, visible)
        job_args = ("--kind", "sheet", "--character", "poet", "--prompt", "宋代人物三视图。")
        for command, args in (("plan", ()), ("image-job", job_args), ("character-style", ("--check",))):
            self.assertIn("罗裳", self.cli(command, expected=2, extra=args)["detail"])
        cue = {"kind": "literal", "quote": "轻解罗裳", "reading": "罗为轻薄丝料，裳在下身，本镜取解带义。",
               "character": "poet", "state": "default", "costume_detail": garment, "shots": {"look up": visible}}
        bible["wardrobe_readings"] = [cue]
        for field, wrong, message in (("quote", "轻解罗裳裾", "verbatim"),
                                      ("costume_detail", "宽袖长袍", "actual outfit"),
                                      ("shots", {"path": visible}, "must show poet/default"),
                                      ("shots", {"look up": "拂开落花"}, "what can be seen")):
            saved, cue[field] = cue[field], wrong
            put(e / "bible.json", bible)
            self.assertIn(message, self.cli("plan", expected=2)["detail"])
            cue[field] = saved
        for wrong, message in (("厚棉褶裙", "silk gauze"), ("轻罗直领长衫", "lower garment")):
            cue["costume_detail"] = bible["characters"]["poet"]["states"]["default"] = wrong
            put(e / "bible.json", bible)
            self.assertIn(message, self.cli("plan", expected=2)["detail"])
        cue["costume_detail"] = bible["characters"]["poet"]["states"]["default"] = garment
        put(e / "bible.json", bible)
        spec = json.loads((e / "spec.json").read_text("utf-8"))
        spec["shots"][1]["storyboard"]["action"] = "她回头看向水面。"
        put(e / "spec.json", spec)
        self.assertIn("visible handling", self.cli("plan", expected=2)["detail"])
        spec["shots"][1]["storyboard"]["action"] = visible
        sheet_pose = "，定妆时腰侧系着一个蝴蝶结"
        tied, loose = "手指拈着腰侧的带结", "两根松开的带尾从裙腰垂下"
        bible["characters"]["poet"]["states"]["default"] = {"text": garment + sheet_pose, "sheet_only_pose": sheet_pose}
        put(e / "bible.json", bible)
        spec["shots"][1].setdefault("entry_state", {})["waist_tie"] = tied
        spec["shots"][1].setdefault("exit_state", {})["waist_tie"] = loose
        spec["shots"][2].setdefault("entry_state", {})["waist_tie"] = loose
        put(e / "spec.json", spec)
        self.cli("plan")
        self.assertIn("服饰所据原句", (e / "分镜说明.md").read_text("utf-8"))
        self.assertIn(garment + sheet_pose, self.cli("image-job", extra=job_args)["prompt"])
        pilot = self.cli("image-job", extra=("--kind", "pilot", "--shot", "look up", "--prompt", "临水近景。"))
        self.assertIn(visible, pilot["prompt"])
        self.assertIn(tied, pilot["prompt"])
        self.assertNotIn(sheet_pose, pilot["prompt"])
        self.assertNotIn(loose, pilot["prompt"])
        sample = e / "frames/look up/first.png"
        sample.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "#4a6955").save(sample)
        path, record = self.prepare_cast_readings()
        for row in record["rows"].values():
            row["wardrobe_observations"] = {"轻解罗裳": garment}
        put(path, record)
        self.assertIn("wardrobe_observations", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        for row in record["rows"].values():
            row["wardrobe_observations"]["轻解罗裳"] = "腰际结尾可分辨，裙摆的杏白里层从薄边透出。"
        put(path, record)
        self.cli("character-style", extra=("--confirm-pilot",))
        self.assertEqual(self.cli("character-style", extra=("--check",))["status"], "passed")
        for key, side in (("look up", "last"), (spec["shots"][2]["key"], "first")):
            prompt = self.cli("image-job", extra=("--kind", "frame", "--shot", key, "--side", side, "--prompt", "临水近景。"))["prompt"]
            self.assertIn(garment, prompt)
            self.assertIn(loose, prompt)
            self.assertNotIn(sheet_pose, prompt)
            self.assertNotIn(tied, prompt)
        cue["reading"] += "复层落在膝侧。"
        put(e / "bible.json", bible)
        self.assertIn("changed", self.cli("character-style", expected=2, extra=("--check",))["detail"])

    def test_two_named_garments_need_two_readings(self):
        garment, visible = "帽面有锦织花纹", "抬头时帽面织纹迎光显出。"
        bible = self.wardrobe_fixture("锦帽貂裘，", garment, visible)
        cue = {"kind": "literal", "quote": "锦帽", "reading": "头上的织锦帽在迎风时显出织纹。",
               "character": "poet", "costume_detail": garment, "shots": {"look up": visible}}
        bible["wardrobe_readings"] = [cue]
        put(self.episode / "bible.json", bible)
        self.assertIn("貂裘", self.cli("plan", expected=2)["detail"])
        cue["quote"] = "锦帽貂裘"
        put(self.episode / "bible.json", bible)
        self.assertIn("each named garment", self.cli("plan", expected=2)["detail"])
        cue["kind"] = "context"
        put(self.episode / "bible.json", bible)
        self.assertIn("锦帽", self.cli("plan", expected=2)["detail"])

    def test_inferred_costumes_and_offscreen_garments_have_distinct_readings(self):
        self.project["wardrobe_from_verse"] = True
        put(self.episode / "preprocess.json", self.project)
        garment, visible = "布履的薄底粘了泥", "人物抬脚，鞋边粘着苔痕。"
        bible = self.wardrobe_fixture("不见征衣，", garment, visible)
        bible["wardrobe_readings"] = [{"kind": "indirect", "quote": "征衣", "reading": "远人的衣服只在牵挂中出现。"}]
        put(self.episode / "bible.json", bible)
        self.assertIn("contextual", self.cli("plan", expected=2)["detail"])
        bible["wardrobe_readings"].append({"kind": "context", "quote": "小扣柴扉", "reading": "户外访人，鞋上可以带泥。",
                                           "character": "poet", "costume_detail": garment, "shots": {"look up": visible}})
        put(self.episode / "bible.json", bible)
        self.cli("plan")
        self.assertIn("远人的衣服只在牵挂中出现。", (self.episode / "分镜说明.md").read_text("utf-8"))

    def test_owned_ornament_state_and_motivated_change(self):
        spec = self.add_cast()
        e = self.episode
        bible = json.loads((e / "bible.json").read_text("utf-8"))
        outfit = "Muted silk jacket, pleated skirt and celadon continuous-sole embroidered silk slippers."
        bible["characters"]["friend"].update(gender="female", role="Song scholar",
            states={"default": outfit, "indoors": {"text": outfit, "removes": ["silver_pin"]}})
        bible["items"] = {"silver_pin": {"kind":"costume", "owner":"friend", "persistent":True,
            "lock":"A slender silver hairpin curves along the right side of the low bun."}}
        bible["scenes"]["garden"]["allowed_items"] = ["silver_pin"]
        put(e / "bible.json", bible)
        self.assertFalse(any("names no hair ornaments" in warn for warn in self.cli("plan")["continuity_warnings"]))
        spec["shots"][2]["char_state"] = {"friend":"indoors"}
        put(e / "spec.json", spec)
        self.assertIn("without continuity_break", self.cli("plan", expected=2)["detail"])
        spec["shots"][2]["continuity_break"] = "入室后摘簪，发髻轻拢在肩后。"
        put(e / "spec.json", spec)
        self.assertFalse(any("names no hair ornaments" in warn for warn in self.cli("plan")["continuity_warnings"]))


    def test_character_pilot_blocks_batch_before_submission(self):
        spec = self.add_cast()
        sample = self.episode / "frames/look up/first.png"
        sample.parent.mkdir(parents=True)
        Image.new("RGB", (128, 96), "green").save(sample)
        good_source = spec.pop("char_style_source")
        put(self.episode / "spec.json", spec)
        self.assertIn("char_style_source", self.cli("character-style", expected=2)["detail"])
        spec["char_style_source"] = good_source
        spec["char_style_anchor"] = "anchor.png"
        put(self.episode / "spec.json", spec)
        self.assertIn("unoccupied scenery reference", self.cli("character-style", expected=2)["detail"])
        spec["char_style_anchor"] = "benchmark.png"
        spec["shots"][1]["use_char"] = False
        put(self.episode / "spec.json", spec)
        self.assertIn("use_char=false", self.cli("character-style", expected=2)["detail"])
        del spec["shots"][1]["use_char"]  # The named cast also declares that this shot is occupied.
        put(self.episode / "spec.json", spec)
        gen = CHECK.parent / "gen_qwen21_keyframes.py"
        args = [sys.executable, "-B", "-X", "utf8", str(gen), "--spec", str(self.episode / "spec.json")]
        planned = subprocess.run([*args, "--only", "look up", "--dry-run"], cwd=self.episode, env=self.env,
                                 capture_output=True, encoding="utf-8")
        self.assertEqual(planned.returncode, 0, planned.stderr)
        self.assertIn("benchmark.png", planned.stdout)
        self.assertIn("friend.png", planned.stdout)
        attempt = subprocess.run([*args, "--only", "detail", "--skip-lint"], cwd=self.episode, env=self.env,
                                 capture_output=True, encoding="utf-8")
        self.assertNotEqual(attempt.returncode, 0)
        self.assertIn("Run character-style", attempt.stderr)
        self.assertFalse((self.episode / "generated").exists())

    def test_character_review_binds_the_pilot_supporting_cast_and_both_endpoints(self):
        self.review_fixture(master=True)
        old = self.cli("verify")
        self.add_cast()
        denied = self.cli("deliver", expected=2, extra=("--approved-preview", old["preview_id"]))
        self.assertIn("character-style", denied["detail"])
        self.assertFalse(list(self.delivery.iterdir()))

        result = self.cli("character-style")
        with Image.open(result["face_crop"]) as crop, Image.open(self.episode / "frames/look up/first.png") as first:
            self.assertEqual(crop.size, (51, 64))
            self.assertIsNone(ImageChops.difference(crop, first.crop((14, 18, 65, 82))).getbbox())
        record = Path(result["record"])
        proof = json.loads(record.read_text("utf-8"))
        reading = {"result": "pass", "shape": "眉外侧一弯接入轮廓。", "surface": "侧光在颊部形成一块柔和亮面。"}
        sheet_reading = {**reading, "closer_to": "channel_animation_anchor",
                         "head_height_px": 120, "body_height_px": 720,
                         "face_distinctiveness": "相比左图方颌浓眉的辛弃疾母版，本角色为清癯窄颌长脸、疏眉细眼、微须无方腮，绝非换装撞脸。",
                         "wardrobe_fit": "宋代士人青衫与软巾形制贴合诗境，非通用粗布农夫装。"}
        sample_reading = {**reading, "closer_to": "channel_animation_anchor",
                          "wardrobe_fit": "抬头时可见领口叠合和软巾下沿。"}
        for key, row in proof["rows"].items():
            if key != "sheet/friend/default":
                row.update(sheet_reading if key.startswith("sheet/") else sample_reading)
        put(record, proof)
        self.assertIn("sheet/friend", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        proof["rows"]["sheet/friend/default"].update(sheet_reading)
        proof["rows"]["sheet/friend/default"]["shape"] = "通过"
        put(record, proof)
        self.assertIn("shape", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        # Rubber-stamp or blank face_distinctiveness is blocked on cast sheets.
        proof["rows"]["sheet/friend/default"].update(sheet_reading, face_distinctiveness="不撞脸")
        put(record, proof)
        self.assertIn("face_distinctiveness", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        # Rubber-stamp or blank wardrobe_fit is blocked on cast sheets.
        proof["rows"]["sheet/friend/default"].update(sheet_reading, wardrobe_fit="符合")
        put(record, proof)
        self.assertIn("wardrobe_fit", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        # Over-realistic 7.5-head body ratio is blocked mathematically even with pass prose.
        proof["rows"]["sheet/friend/default"].update(sheet_reading, body_height_px=900)
        put(record, proof)
        self.assertIn("body-to-head ratio", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        proof["rows"]["sheet/friend/default"].update(sheet_reading)
        put(record, proof)
        # Before creator confirmation, --check pauses with awaiting_creator_confirmation (exit code 1).
        waiting = self.cli("character-style", expected=1, extra=("--check",))
        self.assertEqual(waiting["status"], "awaiting_creator_confirmation")
        confirmed = self.cli("character-style", extra=("--confirm-pilot", "--note", "确认3D国风动画试帧"))
        self.assertEqual((confirmed["status"], confirmed["creator_confirmed"]), ("passed", True))
        self.assertEqual(self.cli("character-style", extra=("--check",))["status"], "passed")

        self.approve_fixture_review()  # All legacy scenery, text and cut observations already pass.
        self.assertIn("character_style", self.cli("verify", expected=2)["detail"])
        path = self.qa / "review.json"
        review = json.loads(path.read_text("utf-8"))
        for row in review["rows"]:
            for cast in row.get("character_style", {}).values():
                for observation in cast.values():
                    observation.update(reading)
        pair = next(row for row in review["rows"] if row["id"] == "shot/look up")
        friend = pair["character_style"]["last"]["friend"]
        friend.update(result="fail", surface="鬓发逐丝发亮，面颊像蜡。")
        put(path, review)
        self.assertIn("last/friend", self.cli("verify", expected=2)["detail"])
        friend.update(reading)
        put(path, review)
        passed = self.cli("verify")
        self.assertEqual(passed["visual"]["character_style"]["status"], "passed")
        self.assertNotEqual(passed["preview_id"], old["preview_id"])
        self.cli("deliver", extra=("--approved-preview", passed["preview_id"]))
        delivered = self.cli("verify", episode=self.SLUG, extra=("--delivered",))
        self.assertEqual(delivered["preview_id"], passed["preview_id"])

        Image.new("RGB", (80, 110), "purple").save(self.episode / "friend.png")
        self.assertIn("sheet/friend", self.cli("character-style", expected=2, extra=("--check",))["detail"])
        self.cli("character-style")
        rows = json.loads(record.read_text("utf-8"))["rows"]
        self.assertEqual(rows["sheet/poet/default"]["result"], "pass")
        self.assertEqual(rows["sheet/friend/default"]["result"], "pending")
        self.assertEqual(rows["sample/look up"]["result"], "pending")

    def test_anchor_seeding_hygiene_female_anchor_and_image_job_gates(self):
        import hashlib

        self.channel()
        anchors_dir = self.episode / "_channel_anchors"
        anchors_dir.mkdir(parents=True)
        Image.new("RGB", (1280, 720), "teal").save(anchors_dir / "style_anchor.jpg")
        Image.new("RGB", (1280, 720), "navy").save(anchors_dir / "char_style_anchor.jpg")
        Image.new("RGB", (1280, 720), "plum").save(anchors_dir / "char_style_anchor_female.jpg")
        Image.new("RGB", (1280, 400), "maroon").save(anchors_dir / "reject_cg_examples.jpg")
        poisoned = self.episode / "poisoned_legacy.jpg"
        Image.new("RGB", (1280, 720), "gray").save(poisoned)
        poisoned_hash = hashlib.sha256(poisoned.read_bytes()).hexdigest()
        put(anchors_dir / "anchors.json", {
            "schema_version": "channel-anchors/1",
            "char_style_anchor": {"file": "char_style_anchor.jpg", "source": "EP04 辛弃疾标准母版"},
            "char_style_anchor_female": {"file": "char_style_anchor_female.jpg", "source": "EP04 女性标准母版"},
            "style_anchor": {"file": "style_anchor.jpg", "source": "江南雾山无人场景母图"},
            "review_reject_board": {"file": "reject_cg_examples.jpg"},
            "rejected_legacy_anchors": [{"name": "old_cg_anchor", "sha256": poisoned_hash, "reason": "半写实CG旧母图"}],
        })
        self.env["POETRY_VIDEO_ANCHOR_DIR"] = str(anchors_dir)

        # init automatically seeds all three canonical anchors from POETRY_VIDEO_ANCHOR_DIR
        self.cli("dedup", episode="ep-anchors", extra=("--author", "辛弃疾", "--title", "青玉案·元夕"))
        init = self.cli("init", episode="ep-anchors")
        ws = self.work / "ep-anchors"
        for key in ("style_anchor", "char_style_anchor", "char_style_anchor_female"):
            self.assertEqual(init["seeded_anchors"][key], f"refs/{key}.jpg")
            self.assertTrue((ws / f"refs/{key}.jpg").is_file())

        # Now exercise image-job, female anchor selection, hygiene guards, 3-column boards, and batch lock
        spec = self.add_cast()
        bible = json.loads((self.episode / "bible.json").read_text("utf-8"))
        bible["characters"]["friend"]["gender"] = "female"
        everyday = "Low coiled hair with a bone pin and a narrow-sleeved travel robe."
        on_stage = "A high double-loop coiffure with gilt pins and a pleated silk stage skirt."
        scholar = "A soft black cap, a round-collar blue robe and a narrow leather belt."
        bible["characters"]["poet"]["states"] = {"default": scholar}
        bible["characters"]["friend"]["states"] = {"default": everyday, "performance": {"text": on_stage}}
        put(self.episode / "bible.json", bible)
        spec["shots"][1]["char_state"] = {"friend": "performance"}
        spec["char_style_anchor_female"] = str(anchors_dir / "char_style_anchor_female.jpg")
        put(self.episode / "spec.json", spec)

        # Reject low-res (<1024px) anchor
        tiny = self.episode / "tiny_anchor.jpg"
        Image.new("RGB", (472, 265), "beige").save(tiny)
        spec["char_style_anchor"] = "tiny_anchor.jpg"
        put(self.episode / "spec.json", spec)
        self.assertIn("is too small", self.cli("image-job", expected=2, extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "中年唐代诗人三视图，平底布鞋。",
        ))["detail"])

        # Reject blacklisted legacy anchor hash
        spec["char_style_anchor"] = str(poisoned)
        put(self.episode / "spec.json", spec)
        self.assertIn("uses the retired reference", self.cli("image-job", expected=2, extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "中年唐代诗人三视图，平底布鞋。",
        ))["detail"])

        # Restore valid benchmark: sheet jobs put the gender-appropriate anchor FIRST
        spec["char_style_anchor"] = "benchmark.png"
        put(self.episode / "spec.json", spec)
        male_job = self.cli("image-job", extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "中年宋代诗人三视图，宽袖布袍，平底布鞋。",
        ))
        self.assertTrue(male_job["refs"][0].endswith("benchmark.png"))
        self.assertTrue(male_job["char_style_anchor_included"])
        self.assertIn(scholar, male_job["prompt"])
        female_job = self.cli("image-job", extra=(
            "--kind", "sheet", "--character", "friend", "--char-state", "performance", "--prompt", "女子三视图，平底布鞋。",
        ))
        self.assertTrue(female_job["refs"][0].endswith("char_style_anchor_female.jpg"))
        self.assertIn(on_stage, female_job["prompt"])
        self.assertNotIn(everyday, female_job["prompt"])

        # Occupied batch frame is blocked before pilot confirmation
        self.assertIn("character-style", self.cli("image-job", expected=2, extra=(
            "--kind", "frame", "--shot", "detail", "--side", "first", "--prompt", "两人在柴门外对话。",
        ))["detail"])

        # Pilot job is allowed before batch confirmation and generates tiled cast+style board when max-refs=2
        pilot_job = self.cli("image-job", extra=(
            "--kind", "pilot", "--shot", "look up", "--side", "first", "--max-refs", "2",
            "--prompt", "书生和女子在清晨光线下抬头望向杏花。",
        ))
        self.assertTrue(pilot_job["char_style_anchor_included"])
        self.assertTrue(any("_cast_boards" in r for r in pilot_job["refs"]))
        self.assertIn(scholar, pilot_job["prompt"])
        self.assertIn(on_stage, pilot_job["prompt"])
        self.assertNotIn(everyday, pilot_job["prompt"])

        # Create pilot image, verify 3-column board with reject_cg_examples, confirm pilot, then batch frame passes
        sample = self.episode / "frames/look up/first.png"
        sample.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "green").save(sample)
        cs = self.cli("character-style")
        self.assertIsNotNone(cs["reject_board"])
        with Image.open(self.qa / cs["boards"][0]) as board:
            self.assertEqual(board.width, 640 * 3)
        record = Path(cs["record"])
        proof = json.loads(record.read_text("utf-8"))
        for key, row in proof["rows"].items():
            row.update(result="pass", shape="眉眼放大且眼睑立体。", surface="颊面温润哑光，发束整块分组。",
                       closer_to="channel_animation_anchor")
            if key.startswith("sheet/"):
                row.update(head_height_px=120, body_height_px=720,
                           face_distinctiveness="相比左图辛弃疾方颌短须母版，本角色为瓜子鹅蛋脸/清瘦长脸，眉眼鼻颌完全独立，无撞脸。",
                           wardrobe_fit="唐代圆领青袍配软脚幞头与丝绸裙饰贴合角色身份，无母图串衣或粗布农夫化。")
            else:
                row["wardrobe_fit"] = "试帧可见男子圆领和女子绣边领口，发饰贴着发髻。"
        put(record, proof)
        self.cli("character-style", extra=("--confirm-pilot",))
        batch_job = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "detail", "--side", "first", "--max-refs", "8",
            "--prompt", "两人在墙边停留，柔和天光照亮面颊。",
        ))
        self.assertEqual(batch_job["status"], "ready")
        self.assertTrue(batch_job["char_style_anchor_included"])
        # On occupied scene frames, each character's own approved cast sheet precedes the shader-only benchmark.
        poet_idx = next(i for i, r in enumerate(batch_job["refs"]) if r.endswith("poet.png"))
        bench_idx = next(i for i, r in enumerate(batch_job["refs"]) if r.endswith("benchmark.png"))
        self.assertLess(poet_idx, bench_idx)
        self.assertIn("NEVER COPY THIS PERSON'S FACE", batch_job["prompt"])
        self.assertIn(everyday, batch_job["prompt"])
        self.assertNotIn(on_stage, batch_job["prompt"])
        # Pure scenic frame omits character style anchors completely
        scenic_job = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "path", "--side", "first",
            "--prompt", "清晨无人青苔小径与柴门远景。",
        ))
        self.assertFalse(scenic_job["char_style_anchor_included"])
        self.assertFalse(any("benchmark" in r for r in scenic_job["refs"]))
        self.assertNotIn(scholar, scenic_job["prompt"])
        self.assertNotIn(everyday, scenic_job["prompt"])

    @staticmethod
    def set_moving_opening(spec):
        for shot, move in zip(spec["shots"], ("slow_dolly_in", "tilt_follow")):
            shot.update(camera_move=move, endpoint_delta_type="camera_progression")

    def test_cast_wardrobe_diversity_storyboard_display_and_peasant_warnings(self):
        spec = self.add_cast()
        self.set_moving_opening(spec)
        put(self.episode / "spec.json", spec)
        bible = json.loads((self.episode / "bible.json").read_text("utf-8"))
        # 1. Vague & duplicate facial locks + generic coarse hemp + duplicate default wardrobe + female plain cloth shoes & bare hair trigger plan warnings.
        vague_lock = "A handsome middle-aged Tang person standing calmly in ancient attire."
        peasant_robe = "Plain grey-brown coarse hemp peasant tunic, unadorned hair knot, plain black cloth shoes."
        bible["characters"]["poet"].update(
            role="Mid-Tang demoted court official (江州司马)",
            design_note="据诗文背景设定为中唐江州司马。",
            lock=vague_lock,
            states={"default": peasant_robe},
        )
        bible["characters"]["friend"].update(
            gender="female",
            role="Chang'an pipa musician",
            design_note="据诗文设定为长安琵琶女，非农妇。",
            lock=vague_lock,
            states={"default": peasant_robe},
        )
        put(self.episode / "bible.json", bible)
        warned = self.cli("plan")
        joined_warnings = " | ".join(warned["continuity_warnings"])
        self.assertIn("lacks concrete facial bone-structure geometry", joined_warnings)
        self.assertIn("share identical facial lock text", joined_warnings)
        self.assertIn("rustic/peasant attire", joined_warnings)
        self.assertIn("share identical states.default wardrobe", joined_warnings)
        self.assertIn("female role uses generic/men's footwear", joined_warnings)
        self.assertIn("female state names no hair ornaments/headpieces", joined_warnings)

        # 2. Distinct 7-axis facial locks + tailored dynasty attire, gender-differentiated footwear & scene-rich female ornaments clears warnings and renders in 分镜说明.md.
        official_lock = (
            "Lean 44-year-old scholar-official with elongated gaunt face, high cheekbones, "
            "gentle downward-slanted brows, straight slender nose bridge, and sparse greying goatee."
        )
        musician_lock = (
            "Graceful 29-year-old woman with refined slender oval face, delicate pointed chin, "
            "thin arched willow-leaf brows, luminous almond eyes, and petite straight nose."
        )
        official_attire = (
            "Mid-Tang blue round-collar yuanlingpao of fine dyed silk, black soft-winged futou cap, "
            "black leather official belt with gilt clasp and fish pouch, black soft-shaft leather court boots with continuous thin sole."
        )
        musician_attire = (
            "Mid-Tang crimson pleated silk ruqun skirt with embroidered ivory collar and sheer pibo shawl, "
            "high coiled bun accented with a chased silver comb, pearl hairpin and swaying gold buyao, "
            "slender embroidered ivory-and-crimson silk cloud-toe slippers with thin continuous sole."
        )
        bible["characters"]["poet"]["lock"] = official_lock
        bible["characters"]["poet"]["states"] = {"default": official_attire}
        bible["characters"]["friend"]["lock"] = musician_lock
        bible["characters"]["friend"]["states"] = {"default": musician_attire}
        put(self.episode / "bible.json", bible)
        clean = self.cli("plan")
        self.assertEqual(clean["continuity_warnings"], [])
        md = (self.episode / "分镜说明.md").read_text("utf-8")
        self.assertIn("## 人物造型与服饰设定", md)
        self.assertIn("Mid-Tang demoted court official (江州司马)", md)
        self.assertIn("据诗文设定为长安琵琶女，非农妇。", md)
        self.assertIn(official_attire, md)
        self.assertIn(musician_attire, md)

        # 3. Sheet image-job explicitly rejects face cloning, injects role + face lock + state wardrobe, and reinforces theatrical richness, round eyes, and female footwear/ornaments.
        sheet_job = self.cli("image-job", extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "中唐江州司马三视图，平底官靴。",
        ))
        self.assertIn("NEVER COPY THIS PERSON'S FACE", sheet_job["prompt"])
        self.assertIn("Mid-Tang demoted court official", sheet_job["prompt"])
        self.assertIn(official_lock, sheet_job["prompt"])
        self.assertIn(official_attire, sheet_job["prompt"])
        self.assertIn("large open clearly rounded expressive animated eyes", sheet_job["prompt"])
        self.assertIn("theatrical Light Chaser 3D Guofeng feature-film costume richness", sheet_job["prompt"])
        female_sheet_job = self.cli("image-job", extra=(
            "--kind", "sheet", "--character", "friend", "--prompt", "中唐琵琶女三视图，绣花云头丝履。",
        ))
        self.assertIn("feminine continuous-sole silk/embroidered footwear", female_sheet_job["prompt"])
        self.assertIn(musician_attire, female_sheet_job["prompt"])

        # 3b. Overly plain / bare-collared non-labor attire triggers plan warnings; shifty eyes are hard-blocked at plan & image-job.
        bible["characters"]["poet"]["states"] = {
            "default": "Plain pale-blue cotton robe tied with a dark cloth belt, soft black cloth cap, plain cloth shoes."
        }
        put(self.episode / "bible.json", bible)
        plain_warned = " | ".join(self.cli("plan")["continuity_warnings"])
        self.assertIn("overly plain/austere", plain_warned)
        self.assertIn("lacks theatrical textile/trim or accessory richness", plain_warned)
        bible["characters"]["poet"]["states"] = {"default": official_attire}
        bible["characters"]["poet"]["lock"] = official_lock + " Narrow squinting eyes with a sly smirk."
        put(self.episode / "bible.json", bible)
        self.assertIn("贼眉鼠眼", self.cli("plan", expected=2)["detail"])
        bible["characters"]["poet"]["lock"] = official_lock
        put(self.episode / "bible.json", bible)
        shifty_err = self.cli("image-job", expected=2, extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "贼眉鼠眼的书生三视图，眯眯眼斜睨。",
        ))
        self.assertIn("贼眉鼠眼", shifty_err["detail"])

        # 4. Genuine rural labor role (e.g. boatman/farmer) wearing coarse hemp emits zero peasant/plain warning and skips ornate costume injection.
        bible["characters"]["poet"].update(
            role="Tang river boatman (船夫)",
            states={"default": "Dark coarse hemp short tunic, woven bamboo hat, rolled cuffs, straw sandals replaced by soft cloth shoes."},
        )
        put(self.episode / "bible.json", bible)
        rural_plan = self.cli("plan")
        self.assertEqual(rural_plan["continuity_warnings"], [])
        rural_sheet_job = self.cli("image-job", extra=(
            "--kind", "sheet", "--character", "poet", "--prompt", "唐代船夫三视图，软底布鞋。",
        ))
        self.assertNotIn("theatrical Light Chaser 3D Guofeng feature-film costume richness", rural_sheet_job["prompt"])

    def test_named_master_rejects_another_typography_tier_in_both_workflows(self):
        sys.path.insert(0, str(CLI.parents[2] / "shared/scripts"))
        from finale_template import check_handoff_finale

        title = "无门关·平常是道"
        lines = ["春有百花秋有月", "夏有凉风冬有雪", "若无闲事挂心头", "便是人间好时节"]
        reference = {"file": "channel.mp4", "sha256": "1" * 64, "at_s": 1,
                     "card": {"title": "定风波", "author": "宋·苏轼", "columns": ["词"] * 11}}
        self.project.update(title=title, author="无门慧开", finale_reference=reference)
        put(self.episode / "preprocess.json", self.project)
        put(self.qa / "dedup.json", {"status": "clear", "title": title, "author": self.project["author"]})
        for edition, config in self.editions.items():
            poem = [{"text": line, "role": "poem", "beat": 1} for line in lines]
            if edition == "appreciation":
                first = "南宋的无门慧开说到平常心，先把四时风物摆在眼前。"
                reading = "花和月谁都看得见，难得的是眼前有花，心里也有空处看它。"
                poem.extend({"role": "narration", "text": s, "beat": 2} for s in (first, reading))
                path = self.episode / config["manifest"]
                manifest = json.loads(path.read_text("utf-8"))
                manifest["appreciation_review"] = {
                    "opening": {"who": "无门慧开", "when": "南宋", "why": "说到平常心"},
                    "passages": [{"verse": "".join(lines), "beat": 2, "reading": reading}],
                }
                put(path, manifest)
            put(self.episode / config["voice_plan"], {"jobs": [{"segments": poem}]})
        detail = self.cli("plan", expected=2)["detail"]
        for delta in ("title_px 53 vs 86", "verse_px 54 vs 36", "column_gap_px 40 vs 20", "character_gap_px 12 vs 7"):
            self.assertIn(delta, detail)
        with self.assertRaisesRegex(ValueError, "verse_px 54 vs 36"):
            check_handoff_finale({"finale_reference": reference}, self.episode, {"title": title, "columns": lines},
                                CLI.parents[2] / "shared/assets/fonts")

    def test_named_master_requires_decoded_evidence_and_survives_delivery(self):
        import shutil
        sys.path.insert(0, str(CLI.parents[2] / "shared/scripts"))
        from finale_raster import lettering
        from finale_reference import decode_hold, hash_file, inspect_ink, inspect_reference
        from finale_template import check_handoff_finale

        self.review_fixture(master=True)
        base = self.cli("verify")
        self.assertEqual(base["visual"]["finale_typography"]["status"], "template_only")
        title = self.project["title"]
        flag = ("--match-finale", title)
        denial = self.cli("deliver", expected=2, extra=("--approved-preview", base["preview_id"], *flag))
        self.assertIn("missing from finale_reference", denial["detail"])
        self.assertFalse(list(self.delivery.iterdir()))
        self.assertIn("missing from finale_reference", self.cli("verify", expected=2, extra=flag)["detail"])
        self.assertIn("missing from finale_reference", self.cli("verify", expected=2, extra=("--match-finale",))["detail"])
        self.assertEqual(json.loads((self.qa / "handoff.json").read_text("utf-8"))["status"], "requires_verification")
        master = self.episode / "reference.mp4"
        Image.new("RGB", (1920, 1080), "black").save(self.episode / "ref0.png")
        shutil.copyfile(self.episode / "frames/end/last.png", self.episode / "ref1.png")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-framerate", "2", "-i", str(self.episode / "ref%d.png"),
                        "-vf", "fps=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "1", str(master)], check=True)
        card = base["visual"]["finale_cards"]["end"]
        reference = {"file": master.name, "sha256": hash_file(master), "at_s": 0.5, "card": card}
        self.project["finale_reference"] = reference
        put(self.episode / "preprocess.json", self.project)
        self.assertEqual(self.cli("plan")["finale_typography"]["status"], "reference_pending")
        self.approve_fixture_review()
        matched = self.cli("verify", extra=flag)
        proof = matched["visual"]["finale_typography"]
        self.assertEqual(proof["status"], "reference_verified")
        self.assertEqual(set(proof["endpoints"]), {"frames/end/first.png", "frames/end/last.png"})
        self.assertNotEqual(matched["preview_id"], base["preview_id"])
        fonts = CLI.parents[2] / "shared/assets/fonts"
        mask = lettering((1920, 1080), card, fonts, ink_mask=True)
        actual = decode_hold(reference, self.episode)
        for role, channel in (("title", "R"), ("verse", "G")):
            missing_role = actual.copy()
            missing_role.paste("white", mask.getchannel(channel).getbbox())
            with self.assertRaisesRegex(ValueError, f"{role} lettering"):
                inspect_ink(missing_role, mask, card)
        with self.assertRaisesRegex(ValueError, "Decoded frame differs"):
            inspect_reference({**reference, "at_s": 0}, self.episode, fonts)
        for ref in ({**reference, "sha256": "0" * 64}, {**reference, "at_s": 50}):
            with self.assertRaises(ValueError):
                decode_hold(ref, self.episode)
        self.assertIn("error", self.cli("deliver", expected=2, extra=("--approved-preview", base["preview_id"]))["status"])
        package = self.cli("deliver", extra=("--approved-preview", matched["preview_id"], *flag))
        folder = Path(package["episode_dir"])
        self.cli("verify", episode=folder.name, extra=("--delivered", *flag))
        self.cli("verify", episode=folder.name, expected=2, extra=("--delivered", "--match-finale", "另一首"))
        manifest = {"shots": [{"keyframe": key} for key in matched["orders"]["recitation"]]}
        self.assertEqual(check_handoff_finale(manifest, folder, card, fonts), proof)
        with self.assertRaisesRegex(ValueError, "changed the named master"):
            check_handoff_finale({**manifest, "finale_reference": {**reference, "at_s": 0}}, folder, card, fonts)
        # Manual staging must validate both actual master hashes before writing into the review queue.
        stage = CLI.parents[2] / "poetry-video-production/scripts/deliver_episode.py"
        staged = self.episode / "review-queue"
        other = self.episode / "second.mp4"
        shutil.copyfile(master, other)
        build_proof = {**proof, "encoded_master_sha256": hash_file(master),
                       "encoded_hold": {**proof["evidence"], "at_s": reference["at_s"]}}
        reviewed_index(master, self.qa, finale_typography=build_proof)
        cmd = [sys.executable, "-B", "-X", "utf8", str(stage), "stage", "--slug", folder.name, "--master", str(master),
               "--extra-masters", str(other), "--qa-dir", str(self.qa), *flag]
        def run_stage():
            return subprocess.run(cmd, capture_output=True, encoding="utf-8",
                                  env={**self.env, "POETRY_VIDEO_REVIEW_DIR": str(staged)}).returncode
        self.assertEqual(run_stage(), 2)
        self.assertFalse(staged.exists())
        put(self.qa / "second_cuts.json", {"finale_typography": {**build_proof, "encoded_master_sha256": "0" * 64}})
        self.assertEqual(run_stage(), 2)
        self.assertFalse(staged.exists())
        reviewed_index(other, self.qa, finale_typography=build_proof)
        self.assertEqual(run_stage(), 0)
        staged_receipt = json.loads((staged / folder.name / "delivery_receipt.json").read_text("utf-8"))
        self.assertEqual(staged_receipt["finale_reference"]["sha256"], reference["sha256"])
        receipt_path = folder / "qa/preprocess/handoff.json"
        receipt = json.loads(receipt_path.read_text("utf-8"))
        del receipt["visual"]["finale_typography"]
        put(receipt_path, receipt)
        self.assertIn("confirmed preview", self.cli("verify", episode=folder.name, expected=2,
                                                    extra=("--delivered", *flag))["detail"])
        with self.assertRaisesRegex(ValueError, "confirmed preview"):
            check_handoff_finale(manifest, folder, card, fonts)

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
        with Image.open(self.episode / "refs/lettering/end/text.png") as layer:
            self.assertGreater(layer.getchannel("A").getextrema()[0], 0)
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
            if "person_visible" in row:
                row.update(person_visible=True, observation="The visitor in blue is visible in the middle of the crop.")
            if "camera_review" in row:
                move = row["context"]["camera_move"]
                behavior = {"locked_still": "fixed", "rack_focus": "focus_transfer",
                            "pan_sweep": "sweep", "tilt_follow": "sweep"}.get(move, "parallax")
                row["camera_review"].update(observed_move=move,
                                            set_behavior=behavior, subject_grounded=True,
                                            landmark_a="Near hinge holds its left edge.",
                                            landmark_b="Far sill stays across the top.",
                                            subject="Visitor tilts his chin above the sill.")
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
        self.assertTrue((self.episode / local["preview_html"]).is_file())
        self.assertEqual(self.shared_entries(), [])
        result = self.cli("deliver", extra=("--approved-preview", local["preview_id"]))
        target = self.delivery / self.SLUG
        self.assertEqual((result["status"], Path(result["episode_dir"])), ("delivered", target.resolve()))
        self.assertEqual((result["format"], result["delivery_status"]), ("poetry-preprocessing/3", "delivered"))
        self.assertEqual(result["preview_id"], local["preview_id"])
        files = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
        expected = {*result["sha256"], "refs/plates/end/first.png", "refs/plates/end/last.png",
                    "covers/cover_16x9_A_poetic.jpg", "covers/cover_16x9_B_emotional.jpg",
                    "covers/cover_4x3_xiaohongshu.jpg", "covers/cover_3x4_vertical.jpg",
                    "分镜说明.md", "cuts/recitation.json", "cuts/appreciation.json",
                    "qa/preprocess/handoff.json"}
        self.assertEqual(files, expected)
        self.assertEqual(len(files), len(self.keys) * 2 + 10)
        # Clean finale plates are delivered and remain distinct from lettered finale targets; internal json is never copied.
        self.assertNotIn("refs/internal.json", files)
        self.assertNotIn("plates/internal.json", files)
        self.assertNotEqual((target / "refs/plates/end/first.png").read_bytes(),
                            (target / "frames/end/first.png").read_bytes())
        self.assertNotEqual((target / "refs/plates/end/last.png").read_bytes(),
                            (target / "frames/end/last.png").read_bytes())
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
        # Tampering with a delivered clean plate fails delivered verification.
        plate_backup = (target / "refs/plates/end/first.png").read_bytes()
        shutil.copyfile(target / "frames/end/first.png", target / "refs/plates/end/first.png")
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",), expected=2)["status"], "error")
        (target / "refs/plates/end/first.png").write_bytes(plate_backup)
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["delivery_status"], "delivered")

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
        self.assertIn("Appreciation beat 2 differs from the confirmed storyboard", self.production_script_check(production_manifest, expected=1)["detail"])
        self.assertIn("Appreciation beat 2 differs from the confirmed storyboard", plan_clips().stderr)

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

    def test_each_cover_needs_a_person_in_the_current_rendered_crop(self):
        self.review_fixture(master=True)
        first = self.cli("verify")["preview_id"]
        record = json.loads((self.qa / "review.json").read_text("utf-8"))
        vertical = next(r for r in record["rows"] if r["id"] == "cover/cover_vertical")
        vertical["person_visible"] = False
        put(self.qa / "review.json", record)
        self.assertIn("cover/cover_vertical", self.cli("verify", expected=2)["detail"])
        self.approve(record)
        spec_path = self.episode / "publish_covers.json"
        spec = json.loads(spec_path.read_text("utf-8"))
        spec["cover_vertical"]["crop_cx"] = 0.6
        put(spec_path, spec)
        self.assertIn("cover_vertical", self.cli("verify", expected=2)["detail"])
        self.cli("covers")
        self.cli("review")
        record = json.loads((self.qa / "review.json").read_text("utf-8"))
        pending = [r for r in record["rows"] if r["result"] == "pending"]
        self.assertEqual([r["id"] for r in pending], ["cover/cover_vertical"])
        self.assertIsNone(pending[0]["person_visible"])
        self.approve(record)
        second = self.cli("verify")["preview_id"]
        self.assertNotEqual(first, second)
        self.cli("deliver", expected=2, extra=("--approved-preview", first))
        (self.episode / "covers/cover_4x3_xiaohongshu.jpg").unlink()
        self.assertIn("cover_4x3", self.cli("deliver", expected=2, extra=("--approved-preview", second))["detail"])
        self.assertFalse(self.shared_entries())

    def test_cover_sources_and_destinations_are_checked_before_rendering(self):
        self.render_fixture_covers()
        spec_path = self.episode / "publish_covers.json"
        spec = json.loads(spec_path.read_text("utf-8"))
        for field, value, reason in (("character", "", "visible person"), ("character", "无人", "visible person"),
                                     ("output_name", "../elsewhere.jpg", "filename")):
            put(spec_path, {**spec, "cover_a": {**spec["cover_a"], field: value}})
            self.assertIn(reason, self.cli("covers", expected=2)["detail"])
        frame = self.episode / "frames/path/first.png"
        frame.parent.mkdir(parents=True)
        Image.new("RGB", (640, 360), "green").save(frame)
        put(spec_path, {**spec, "cover_a": {**spec["cover_a"], "keyframe": "frames/path/first.png"}})
        self.assertIn("declared cast", self.cli("covers", expected=2)["detail"])
        put(spec_path, {**spec, "output_dir": str(self.delivery)})
        self.assertIn("local preprocessing workspace", self.cli("covers", expected=2)["detail"])
        self.assertFalse(self.shared_entries())

    def test_v1_and_v2_remain_readable_and_upgrade_to_confirmed_v3(self):
        import hashlib

        self.channel()
        self.review_fixture(master=True)
        approved = self.cli("verify")["preview_id"]
        self.cli("deliver", extra=("--approved-preview", approved))
        folder = self.delivery / self.SLUG
        receipt_path = folder / "qa/preprocess/handoff.json"

        # 1. Downgrade to legacy v2 (4 covers, no delivered clean plates): readable by verify, audit, publish-kit, stage.
        v2_record = json.loads(receipt_path.read_text("utf-8"))
        v2_record["format"] = "poetry-preprocessing/2"
        v2_record["visual"].pop("finale_plates")
        v2_record["visual"].pop("camera_moves", None)
        for side in ("first", "last"):
            rel = f"refs/plates/end/{side}.png"
            del v2_record["files_sha256"][rel]
            (folder / rel).unlink()
        shutil.rmtree(folder / "refs")
        inputs = [v2_record["author"], v2_record["title"], v2_record["orders"], v2_record["files_sha256"],
                  v2_record["visual"]["covers"]]
        v2_record["preview_id"] = hashlib.sha256(
            json.dumps(inputs, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        put(receipt_path, v2_record)
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["preview_id"], v2_record["preview_id"])
        self.assertEqual(self.cli("audit")["standard_packages"], [self.SLUG])
        kit = self.episode / "v2_publish_kit"
        shutil.copytree(folder / "covers", kit)
        (kit / "publish_copy.md").write_text("抖音\n00:00 朗诵", encoding="utf-8")
        master = self.episode / "v2_master.mp4"
        master.write_bytes(b"v2 compatibility fixture")
        reviewed_index(master, self.qa, keys=v2_record["orders"]["recitation"])
        self.assertEqual(self.production_cli([CHECK, "publish-kit", kit, "--preprocess-handoff", receipt_path])["status"], "passed")
        self.assertEqual(self.production_cli([
            CHECK.with_name("deliver_episode.py"), "stage", "--slug", self.SLUG,
            "--master", master, "--qa-dir", self.qa, "--publish-kit-dir", kit, "--preprocess-handoff", receipt_path,
        ])["status"], "staged")

        # 2. Downgrade further to legacy v1 (no covers, no clean plates): readable and replaceable by v3 via --replace.
        v1_record = json.loads(receipt_path.read_text("utf-8"))
        v1_record["format"] = "poetry-preprocessing/1"
        v1_record["visual"].pop("covers")
        for jpeg in (folder / "covers").iterdir():
            del v1_record["files_sha256"]["covers/" + jpeg.name]
            jpeg.unlink()
        (folder / "covers").rmdir()
        inputs = [v1_record["author"], v1_record["title"], v1_record["orders"], v1_record["files_sha256"]]
        v1_record["preview_id"] = hashlib.sha256(
            json.dumps(inputs, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        put(receipt_path, v1_record)
        old = receipt_path.read_bytes()
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["preview_id"], v1_record["preview_id"])
        self.assertEqual(self.cli("audit")["standard_packages"], [self.SLUG])
        self.assertIn("--replace", self.cli("deliver", expected=2, extra=("--approved-preview", approved))["detail"])
        self.assertEqual(old, receipt_path.read_bytes())
        upgraded = self.cli("deliver", extra=("--approved-preview", approved, "--replace"))
        self.assertEqual(upgraded["format"], "poetry-preprocessing/3")
        self.assertEqual(len(list((folder / "covers").glob("*.jpg"))), 4)
        self.assertTrue((folder / "refs/plates/end/first.png").is_file())
        self.assertTrue((folder / "refs/plates/end/last.png").is_file())

    def test_dual_edition_staging_and_approval_guards(self):
        self.channel()
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        package = self.delivery / self.SLUG
        handoff = package / "qa/preprocess/handoff.json"
        kit = self.episode / "publish_kit"
        shutil.copytree(package / "covers", kit)
        (kit / "publish_copy.md").write_text("抖音\n00:00 朗诵", encoding="utf-8")

        app_master = self.episode / f"{self.SLUG}_赏析版_master.mp4"
        rec_master = self.episode / f"{self.SLUG}_朗诵版_master.mp4"
        app_master.write_bytes(b"appreciation-edition-bytes")
        rec_master.write_bytes(b"recitation-edition-bytes")
        app_qa = self.episode / "qa_appreciation"
        rec_qa = self.episode / "qa_recitation"
        app_qa.mkdir()
        rec_qa.mkdir()
        for qa_dir, master in ((app_qa, app_master), (rec_qa, rec_master)):
            Image.new("RGB", (64, 36), "navy").save(qa_dir / f"{master.stem}_qa_grid.png")
            Image.new("RGB", (64, 36), "teal").save(qa_dir / f"{master.stem}_finale_card.png")
            edition = "appreciation" if master == app_master else "recitation"
            reviewed_index(master, qa_dir, keys=json.loads(handoff.read_text("utf-8"))["orders"][edition])
            (qa_dir / f"{master.stem}_cuts.mp4").write_bytes(b"cut-review-" + master.name.encode("utf-8"))

        deliver_script = CHECK.with_name("deliver_episode.py")
        # Staging only appreciation first succeeds, then attempting to stage only recitation is refused.
        first_stage = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", app_master, "--qa-dir", app_qa,
            "--publish-kit-dir", kit, "--preprocess-handoff", handoff,
        ])
        self.assertEqual(first_stage["status"], "staged")
        blocked = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", rec_master, "--qa-dir", rec_qa,
            "--publish-kit-dir", kit, "--preprocess-handoff", handoff,
        ], expected=2)
        self.assertIn("Refusing to drop already-staged edition master", blocked["message"])

        # Staging both editions together preserves both masters and copies both editions' QA grids, finale cards, and cut reels.
        combined = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", app_master, "--extra-masters", rec_master,
            "--qa-dir", app_qa, "--cut-review-dir", rec_qa,
            "--publish-kit-dir", kit, "--preprocess-handoff", handoff,
        ])
        self.assertEqual(combined["status"], "staged")
        self.assertEqual(combined["master_file"], app_master.name)
        self.assertEqual([e["file"] for e in combined["extra_masters"]], [rec_master.name])
        dest = Path(combined["destination_dir"])
        qa_files = {p.name for p in (dest / "qa").iterdir() if p.is_file()}
        for master in (app_master, rec_master):
            self.assertTrue({
                f"{master.stem}_qa_grid.png",
                f"{master.stem}_finale_card.png",
                f"{master.stem}_cuts.json",
                f"{master.stem}_cuts.mp4",
            }.issubset(qa_files))

        # An untracked top-level .mp4 in 待评审/<slug>/ blocks approve.
        rogue = dest / "rogue_untracked.mp4"
        rogue.write_bytes(b"rogue")
        untracked_err = self.production_cli([deliver_script, "approve", "--slug", self.SLUG], expected=2)
        self.assertIn("not tracked in delivery_receipt.json", untracked_err["message"])
        rogue.unlink()

        # Explicit --replace-masters removes the dropped master file on disk so receipt and folder stay consistent.
        replaced = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", app_master, "--qa-dir", app_qa,
            "--publish-kit-dir", kit, "--preprocess-handoff", handoff, "--replace-masters",
        ])
        self.assertEqual(replaced["extra_masters"], [])
        self.assertFalse((dest / rec_master.name).exists())

        # Re-stage both editions cleanly and approve.
        self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", app_master, "--extra-masters", rec_master,
            "--qa-dir", app_qa, "--cut-review-dir", rec_qa,
            "--publish-kit-dir", kit, "--preprocess-handoff", handoff,
        ])
        approved = self.production_cli([deliver_script, "approve", "--slug", self.SLUG])
        self.assertEqual(approved["status"], "approved_moved")
        pub_dir = Path(approved["to"])
        self.assertTrue((pub_dir / app_master.name).is_file())
        self.assertTrue((pub_dir / rec_master.name).is_file())

    def test_archive_preprocess_requires_produced_and_confirmation_preserves_package_and_dedup(self):
        self.channel()
        pre_archive = self.episode / "channel/预处理归档"
        self.env["POETRY_VIDEO_PREPROCESS_ARCHIVE_DIR"] = str(pre_archive)
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        package = self.delivery / self.SLUG
        deliver_script = CHECK.with_name("deliver_episode.py")

        # 1. Refuses to archive before any video is staged/approved/published.
        unproduced = self.production_cli([deliver_script, "archive-preprocess", "--slug", self.SLUG, "--yes"], expected=2)
        self.assertIn("no produced episode found", unproduced["message"])
        self.assertTrue(package.is_dir())

        # 2. Stage finished episode -> stage output flags preprocess_package_pending=True.
        kit = self.episode / "publish_kit"
        shutil.copytree(package / "covers", kit)
        (kit / "publish_copy.md").write_text("抖音\n00:00 朗诵", encoding="utf-8")
        master = self.episode / f"{self.SLUG}_赏析版_master.mp4"
        master.write_bytes(b"finished-master-bytes")
        reviewed_index(master, self.qa, keys=self.keys)
        staged = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", master, "--qa-dir", self.qa, "--publish-kit-dir", kit,
        ])
        hint = staged["preprocess_archive_hint"]
        self.assertTrue(hint["preprocess_package_pending"])
        self.assertEqual(Path(hint["preprocess_package_dir"]), package)
        self.assertEqual(Path(hint["preprocess_archive_dir"]), pre_archive / self.SLUG)

        # 3. Non-interactive call without --yes refuses to archive silently (requires interactive confirmation).
        need_confirm = self.production_cli([deliver_script, "archive-preprocess", "--slug", self.SLUG], expected=2)
        self.assertEqual(need_confirm["status"], "confirmation_required")
        self.assertTrue(package.is_dir())
        self.assertFalse((pre_archive / self.SLUG).exists())

        # 4. --dry-run verifies handoff SHA-256 and produced status without moving files.
        dry = self.production_cli([deliver_script, "archive-preprocess", "--slug", self.SLUG, "--dry-run"])
        self.assertEqual((dry["status"], dry["handoff_verified"]), ("dry_run", True))
        self.assertIn("review_dir", dry["produced_locations"])
        self.assertTrue(package.is_dir())
        self.assertFalse((pre_archive / self.SLUG).exists())

        # 5. Confirmed archive (--yes) moves package byte-identically into 预处理归档 and clears 预处理.
        src_files = {
            p.relative_to(package).as_posix(): p.read_bytes()
            for p in package.rglob("*") if p.is_file()
        }
        archived = self.production_cli([deliver_script, "archive-preprocess", "--slug", self.SLUG, "--yes"])
        self.assertEqual((archived["status"], archived["handoff_verified"]), ("archived_preprocess", True))
        self.assertFalse(package.exists())
        archived_pkg = pre_archive / self.SLUG
        self.assertTrue(archived_pkg.is_dir())
        dst_files = {
            p.relative_to(archived_pkg).as_posix(): p.read_bytes()
            for p in archived_pkg.rglob("*") if p.is_file()
        }
        self.assertEqual(src_files, dst_files)
        self.assertEqual(self.cli("audit")["standard_packages"], [])

        # 6. Repeat call is idempotent; status reflects moved queue.
        again = self.production_cli([deliver_script, "archive-preprocess", "--slug", self.SLUG, "--yes"])
        self.assertEqual(again["status"], "already_archived")
        status = self.production_cli([deliver_script, "status"])
        self.assertEqual(status["preprocess_pending"], [])
        self.assertEqual(status["preprocess_archived"], [self.SLUG])

        # 7. Re-staging without explicit --preprocess-handoff still resolves confirmed covers from 预处理归档,
        #    and approve succeeds with preprocess_package_pending=False.
        restaged = self.production_cli([
            deliver_script, "stage", "--slug", self.SLUG,
            "--master", master, "--qa-dir", self.qa, "--publish-kit-dir", kit,
        ])
        self.assertFalse(restaged["preprocess_archive_hint"]["preprocess_package_pending"])
        approved = self.production_cli([deliver_script, "approve", "--slug", self.SLUG])
        self.assertEqual(approved["status"], "approved_moved")
        self.assertFalse(approved["preprocess_archive_hint"]["preprocess_package_pending"])

        # 8. Even if 待发布 were cleared, dedup still catches the poem in 预处理归档.
        shutil.rmtree(Path(approved["to"]))
        dup = self.cli("dedup", episode="fresh-check", expected=1,
                       extra=("--author", self.project["author"], "--title", self.project["title"]))
        self.assertEqual(dup["status"], "duplicate")
        self.assertTrue(any(m["source"] == "preprocessing_archive" for m in dup["matches"]))

    def test_production_checks_the_exact_reviewed_cover_bytes(self):
        self.channel()
        self.review_fixture(master=True)
        self.cli("deliver", extra=("--approved-preview", self.cli("verify")["preview_id"]))
        package = self.delivery / self.SLUG
        kit = self.episode / "publish_kit"
        shutil.copytree(package / "covers", kit)
        (kit / "publish_copy.md").write_text("抖音\n00:00 朗诵", encoding="utf-8")
        master = self.episode / "test.mp4"
        master.write_bytes(b"cover transfer fixture")
        reviewed_index(master, self.qa, keys=self.keys)
        handoff = package / "qa/preprocess/handoff.json"
        stage = [str(CHECK.with_name("deliver_episode.py")), "stage", "--slug", self.SLUG,
                 "--master", str(master), "--qa-dir", str(self.qa), "--publish-kit-dir", str(kit)]
        audit = [str(CHECK), "publish-kit", str(kit), "--preprocess-handoff", str(handoff)]
        self.assertEqual(self.production_cli(audit)["status"], "passed")
        # Two genuine JPEGs of the same dimensions cannot substitute for each other.
        a, b = kit / "cover_16x9_A_poetic.jpg", kit / "cover_16x9_B_emotional.jpg"
        shutil.copyfile(b, a)
        self.assertIn("reviewed JPEG", " ".join(self.production_cli(audit, 1)["issues"]))
        self.assertIn("reviewed JPEG", self.production_cli(stage, 2)["message"])
        shutil.copyfile(package / "covers" / a.name, a)
        staged = self.production_cli(stage)
        self.assertEqual(len(staged["cover_sha256"]), 4)
        submitted = Path(staged["destination_dir"]) / "publish_kit"
        shutil.copyfile(submitted / b.name, submitted / a.name)
        self.assertIn("reviewed JPEG", self.production_cli([stage[0], "approve", "--slug", self.SLUG], 2)["message"])

    def test_cover_only_html_works_without_edit_lists(self):
        project = {"author": self.project["author"], "title": self.project["title"]}
        put(self.episode / "preprocess.json", project)
        put(self.qa / "dedup.json", {**project, "status": "cover_revision", "revision_of": self.SLUG})
        covers = self.render_fixture_covers()
        result = self.cli("preview")
        self.assertEqual(result["status"], "preview_ready")
        page = (self.episode / result["preview_html"]).read_text(encoding="utf-8")
        for file in covers.values():
            self.assertIn(f'href="{file}"', page)
        self.assertFalse((self.qa / "cover_handoff.json").exists())

    def test_cover_only_confirmation_and_renamed_revision_reach_production(self):
        self.channel()
        current = self.render_fixture_covers()
        kit = self.episode / "release/publish_kit"
        shutil.copytree(self.episode / "covers", kit)
        (kit / "publish_copy.md").write_text("抖音\n00:00 朗诵", encoding="utf-8")
        master = self.episode / "test.mp4"
        master.write_bytes(b"cover transfer fixture")
        reviewed_index(master, self.qa)
        stage = [CHECK.with_name("deliver_episode.py"), "stage", "--slug", self.SLUG,
                 "--master", master, "--qa-dir", self.qa, "--publish-kit-dir", kit]
        audit = [CHECK, "publish-kit", kit]
        self.assertIn("--preprocess-handoff", self.production_cli(stage, 2)["message"])
        self.assertIn("--preprocess-handoff", " ".join(self.production_cli(audit, 1)["issues"]))
        unverified_kit = self.episode / "channel/待评审" / self.SLUG / "publish_kit"
        shutil.copytree(kit, unverified_kit)
        self.assertIn("confirmed preprocessing handoff",
                      self.production_cli([stage[0], "approve", "--slug", self.SLUG], 2)["message"])
        self.assertIn("person_visible", self.cli("covers", expected=2, extra=("--check",))["detail"])
        self.approve(json.loads((self.qa / "review.json").read_text("utf-8")))
        preview = self.cli("covers", extra=("--check",))
        binding = ["--preprocess-handoff", preview["receipt"]]
        self.assertIn("confirm", self.production_cli(stage + binding, 2)["message"])
        self.cli("covers", extra=("--approved-preview", preview["preview_id"]))
        self.assertEqual(self.production_cli(audit + binding)["status"], "passed")
        staged = self.production_cli(stage + binding)
        staged_kit = Path(staged["destination_dir"]) / "publish_kit"
        (staged_kit / "operator-notes.txt").write_text("Keep with this release.", encoding="utf-8")

        spec_path = self.episode / "publish_covers.json"
        spec = json.loads(spec_path.read_text("utf-8"))
        spec["cover_a"]["output_name"] = "cover_16x9_A_visitor.jpg"
        put(spec_path, spec)
        revised = self.cli("covers")["covers"]
        self.assertFalse((self.episode / current["cover_a"]).exists())
        review = json.loads((self.qa / "review.json").read_text("utf-8"))
        self.assertEqual([r["id"] for r in review["rows"] if r["result"] == "pending"], ["cover/cover_a"])
        self.approve(review)
        second = self.cli("covers", extra=("--check",))
        cover_page = (self.episode / second["preview_html"]).read_text(encoding="utf-8")
        self.assertIn(revised["cover_a"], cover_page)
        self.assertNotIn(current["cover_a"], cover_page)
        self.assertNotEqual(preview["preview_id"], second["preview_id"])
        self.cli("covers", extra=("--approved-preview", preview["preview_id"]), expected=2)
        self.cli("covers", extra=("--approved-preview", second["preview_id"]))
        (kit / Path(current["cover_a"]).name).unlink()
        shutil.copy(self.episode / revised["cover_a"], kit)
        self.production_cli(stage + binding)
        self.assertEqual({p.name for p in staged_kit.glob("*.jpg")}, {Path(f).name for f in revised.values()})
        self.assertTrue((staged_kit / "operator-notes.txt").is_file())
        self.production_cli([stage[0], "approve", "--slug", self.SLUG])
        self.assertEqual(self.shared_entries(), [])

    def test_archived_cover_revision_can_prepare_a_portrait_without_edit_lists(self):
        self.channel()
        (self.episode / "channel/已发布" / self.SLUG).mkdir()
        poem = ("--author", self.project["author"], "--title", self.project["title"])
        self.assertEqual(self.cli("dedup", episode=self.SLUG, extra=poem, expected=1)["status"], "duplicate")
        resume = self.cli("dedup", episode=self.SLUG, extra=(*poem, "--revise-covers"))
        self.assertEqual((resume["status"], resume["revision_of"]["source"]), ("cover_revision", "archive_dir"))
        self.cli("init", episode=self.SLUG)
        dest = self.work / self.SLUG
        self.assertIn("clear", self.cli("plan", episode=self.SLUG, expected=2)["detail"])
        for name, color in (("sky", "lightblue"), ("style", "gold"), ("visitor", "blue")):
            Image.new("RGB", (1024, 576), color).save(dest / "refs" / f"{name}.png")
        put(dest / "continuity_bible.json", {"characters": {"visitor": {"sheet": "refs/visitor.png"}},
                                             "scenes": {"garden": {"master": "garden_master"}}})
        put(dest / "keyframes_spec.json", {"style_anchor": "refs/sky.png", "char_style_anchor": "refs/style.png",
            "char_style_source": "频道已认可的角色定稿", "character_style_sample": "portrait",
            "continuity_bible": "continuity_bible.json", "shots": [
                {"key": "portrait", "scene": "garden", "character": "visitor", "reference_only": True}]})
        job = self.cli("image-job", episode=self.SLUG, extra=("--kind", "pilot", "--shot", "portrait",
                       "--prompt", "蓝袍访客站在柴门前抬眼看杏花，晨光落在面颊上。"))
        self.assertEqual(job["status"], "ready")
        self.assertFalse(list((dest / "cuts").iterdir()))
        missing = self.cli("dedup", episode="王维_终南别业", expected=1,
                           extra=("--author", "王维", "--title", "终南别业", "--revise-covers"))
        self.assertEqual(missing["status"], "no_matching_episode")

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
        for name in ("dedup", "init", "plan", "preview", "compose-finale", "covers", "review", "deliver"):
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
        # Revising while the same unapproved slug is also staged in 待评审 succeeds,
        # while a match in 待发布 still blocks full --revise.
        (self.episode / "channel/待评审" / self.SLUG).mkdir(parents=True, exist_ok=True)
        rev_with_review = self.cli("dedup", episode="next-episode", extra=(*args, "--revise"))
        self.assertEqual((rev_with_review["status"], rev_with_review["review_revision"]["source"]),
                         ("clear", "review_dir"))
        (self.episode / "channel/待发布" / self.SLUG).mkdir(parents=True, exist_ok=True)
        rev_blocked = self.cli("dedup", episode="next-episode", expected=1, extra=(*args, "--revise"))
        self.assertEqual(rev_blocked["status"], "duplicate")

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

    def test_each_edition_checks_and_displays_its_own_opening_action(self):
        spec_path = self.episode / "spec.json"
        app_path = self.episode / "appreciation.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        app = json.loads(app_path.read_text(encoding="utf-8"))

        app["shots"][0]["keyframe"] = "look up"
        app["shots"][1]["keyframe"] = "path"
        app["shots"][1]["cut_reason"] = "转回门前。"
        put(app_path, app)
        spec["shots"][1].pop("action", None)
        spec["shots"][1]["prompt"] = "looking up at the wall"
        put(spec_path, spec)
        planned = self.cli("plan")
        self.assertIn("appreciation/look up:action", planned["missing_storyboard_fields"])
        self.assertNotIn("recitation/path:action", planned["missing_storyboard_fields"])

        # A shared opener appears in both edit lists and needs an edition-specific diagnostic.
        app["shots"][0]["keyframe"] = "path"
        app["shots"][1]["keyframe"] = "look up"
        put(app_path, app)
        for bad_action in (None, "   ", {"motion": "push"}):
            with self.subTest(bad_action=bad_action):
                spec["shots"][0].pop("action", None)
                spec["shots"][0]["hold_reason"] = "静候。"
                spec["shots"][0]["prompt"] = "static gate"
                if bad_action is None:
                    spec["shots"][0].setdefault("storyboard", {}).pop("action", None)
                else:
                    spec["shots"][0].setdefault("storyboard", {})["action"] = bad_action
                put(spec_path, spec)
                planned = self.cli("plan")
                self.assertIn("recitation/path:action", planned["missing_storyboard_fields"])
                self.assertIn("appreciation/path:action", planned["missing_storyboard_fields"])

        opener = spec["shots"][0]
        earlier_action = "叩门的手停在半空。"
        authored_action = "手掌从门上收回半寸。"
        opener["action"] = earlier_action
        for override in (None, "   ", {"motion": "push"}, authored_action):
            with self.subTest(override=override):
                if override is None:
                    opener["storyboard"].pop("action", None)
                else:
                    opener["storyboard"]["action"] = override
                put(spec_path, spec)
                plan = self.cli("plan")
                self.assertFalse(any(f.endswith(":action") for f in plan["missing_storyboard_fields"]))
                expected = authored_action if override == authored_action else earlier_action
                board = (self.episode / plan["storyboard"]).read_text(encoding="utf-8")
                self.assertEqual(board.count(f"- **镜内动作**　{expected}\n"), 2)

    def test_verified_legacy_preview_can_be_retried_but_not_used_for_new_deliveries(self):
        spec_path = self.episode / "spec.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        opener = spec["shots"][0]
        opener.update(prompt="The visitor waits by the gate.", hold_reason=opener["action"])
        put(spec_path, spec)
        self.review_fixture(master=True)
        approved = self.cli("verify")["preview_id"]
        args = ("--approved-preview", approved)
        self.cli("deliver", extra=args)
        receipt = self.delivery / self.SLUG / "qa/preprocess/handoff.json"
        delivered = receipt.read_bytes()

        # Legacy projects could describe the very same motion exclusively in hold_reason.
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        del spec["shots"][0]["action"]
        put(spec_path, spec)
        self.approve_fixture_review()
        preview = self.cli("verify")
        self.assertEqual(preview["preview_id"], approved)
        self.assertEqual(set(preview["missing_storyboard_fields"]), {"recitation/path:action", "appreciation/path:action"})
        self.assertFalse(preview["storyboard_complete"])
        self.assertEqual(self.cli("deliver", extra=args)["status"], "already_delivered")
        self.assertEqual(self.cli("verify", episode=self.SLUG, extra=("--delivered",))["status"], "verified")

        empty = self.episode / "new-delivery"
        empty.mkdir()
        self.env["POETRY_VIDEO_PREPROCESS_DIR"] = str(empty)
        self.assertIn("recitation/path:action", self.cli("deliver", extra=args, expected=2)["detail"])
        self.assertEqual(list(empty.iterdir()), [])
        self.env["POETRY_VIDEO_PREPROCESS_DIR"] = str(self.delivery)

        spec["shots"][0]["hold_reason"] = "静候门内回音。"
        put(spec_path, spec)
        self.approve_fixture_review()
        revised = self.cli("verify")["preview_id"]
        self.assertNotEqual(revised, approved)
        result = self.cli("deliver", extra=("--approved-preview", revised, "--replace"), expected=2)
        self.assertIn("recitation/path:action", result["detail"])
        self.assertEqual(receipt.read_bytes(), delivered)

    def test_legacy_action_formatting_is_accepted_only_for_an_exact_delivery_retry(self):
        spec_path = self.episode / "spec.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        old_override = {"motion": "waiting"}
        # The previous renderer printed a non-string override literally. Make its exact approved bytes.
        spec["shots"][0]["storyboard"] = {"action": str(old_override)}
        put(spec_path, spec)
        self.review_fixture(master=True)
        preview = self.cli("verify")
        args = ("--approved-preview", preview["preview_id"])
        self.cli("deliver", extra=args)
        board = self.episode / preview["storyboard"]
        receipt = self.qa / "handoff.json"
        old_board, old_receipt = board.read_bytes(), receipt.read_bytes()

        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        spec["shots"][0]["storyboard"]["action"] = old_override
        put(spec_path, spec)
        self.approve_fixture_review()
        current = self.cli("verify")
        self.assertTrue(current["storyboard_complete"])
        self.assertNotEqual(current["preview_id"], preview["preview_id"])
        board.write_bytes(old_board)
        receipt.write_bytes(old_receipt)
        self.assertEqual(self.cli("deliver", extra=args)["status"], "already_delivered")

        empty = self.episode / "new-delivery"
        empty.mkdir()
        self.env["POETRY_VIDEO_PREPROCESS_DIR"] = str(empty)
        self.assertIn("refresh the opening action", self.cli("deliver", extra=args, expected=2)["detail"])
        self.assertEqual(list(empty.iterdir()), [])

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
        spec["shots"][1]["storyboard"]["first"] = "阴森的柴门笼罩在惨绿鬼火雾气中。"
        put(spec_path, spec)
        self.assertIn("eerie/horror imagery trigger", self.cli("plan", expected=2)["detail"])
        # Legitimate overcast/secluded poetic atmosphere and original verse quotes in text_cue must pass.
        spec["shots"][1]["storyboard"].update(
            first="阴雨初歇的幽静小院，墙瓦与红杏在清朗柔光下清晰入画。",
            text_cue="屐齿印苍苔",
            visual_evidence="布鞋轻踏苔径，树阴与薄雾通透柔和。",
        )
        put(spec_path, spec)
        self.cli("plan")

        # Scene lighting/palette in continuity_bible.json and image-job prompts also block eerie/horror triggers.
        bible_path = self.episode / "bible.json"
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        bible["scenes"]["garden"]["palette"] = "eerie sickly green horror"
        put(bible_path, bible)
        self.assertIn("eerie/horror imagery trigger", self.cli("plan", expected=2)["detail"])
        bible["scenes"]["garden"].pop("palette")
        put(bible_path, bible)

        spec["shots"].insert(0, {
            "key": "set_garden_wide",
            "scene": "garden",
            "reference_only": True,
            "use_char": False,
            "framing": "wide establishing view",
            "action": "clear morning mist over the stone path",
        })
        put(spec_path, spec)
        for bad_prompt in ("阴森诡异的柴门和惨白雾气。", "Wide shot of an eerie haunted courtyard in sickly green light."):
            with self.subTest(bad_prompt=bad_prompt):
                err = self.cli("image-job", expected=2, extra=(
                    "--kind", "scene-master", "--shot", "set_garden_wide", "--prompt", bad_prompt,
                ))
                self.assertIn("eerie/horror imagery trigger", err["detail"])
        ok_job = self.cli("image-job", extra=(
            "--kind", "scene-master", "--shot", "set_garden_wide",
            "--prompt", "Clear moonlit indigo mist over the mossy stone lane with a warm amber lantern by the wicket.",
        ))
        self.assertEqual(ok_job["status"], "ready")

        # Blank white paper cues are hard-blocked; unwritten letter/paper props trigger a warning and auto-inject diegetic Xuan paper & ink brushwork in image-job.
        spec["shots"][2]["storyboard"]["first"] = "案头摊着一张白纸和空白信纸。"
        put(spec_path, spec)
        self.assertIn("纸张/信件不得是白纸", self.cli("plan", expected=2)["detail"])
        spec["shots"][2]["storyboard"]["first"] = "石桌边展开一封家书。"
        put(spec_path, spec)
        paper_warned = " | ".join(self.cli("plan")["continuity_warnings"])
        self.assertIn("blank white paper", paper_warned)
        spec["shots"][2]["storyboard"]["first"] = "石桌边展开一封微黄宣纸家书，纸面写满竖排小楷墨迹。"
        put(spec_path, spec)
        self.assertFalse(any("blank white paper" in w for w in self.cli("plan")["continuity_warnings"]))
        blank_err = self.cli("image-job", expected=2, extra=(
            "--kind", "scene-master", "--shot", "set_garden_wide",
            "--prompt", "Close-up of a blank white letter paper resting on the stone bench.",
        ))
        self.assertIn("纸张/信件不得是白纸", blank_err["detail"])
        letter_job = self.cli("image-job", extra=(
            "--kind", "scene-master", "--shot", "set_garden_wide",
            "--prompt", "Warm lamplight over an unfolded family letter resting beside the timber gate.",
        ))
        self.assertEqual(letter_job["status"], "ready")
        self.assertIn("vertical columns of refined dark-ink Chinese brush handwriting", letter_job["prompt"])

    def test_opening_shot_hook_required_on_new_episodes_and_verified_in_review(self):
        # 1. init sets opening_hook_required=True on clear episodes and False on cover-only revisions.
        self.channel()
        self.cli("dedup", episode="fresh-hook", extra=("--author", "王维", "--title", "山居秋暝"))
        self.cli("init", episode="fresh-hook")
        fresh_cfg = json.loads((self.work / "fresh-hook" / "preprocess.json").read_text(encoding="utf-8"))
        self.assertIs(fresh_cfg.get("opening_hook_required"), True)
        self.assertIs(fresh_cfg.get("appreciation_focus_required"), True)

        (self.episode / "channel/已发布" / self.SLUG).mkdir()
        self.cli("dedup", episode="cover-hook", extra=("--author", self.project["author"], "--title", self.project["title"], "--revise-covers"))
        self.cli("init", episode="cover-hook")
        cover_cfg = json.loads((self.work / "cover-hook" / "preprocess.json").read_text(encoding="utf-8"))
        self.assertIs(cover_cfg.get("opening_hook_required"), False)
        self.assertIs(cover_cfg.get("appreciation_focus_required"), False)

        # 2. When opening_hook_required=True, missing/invalid/placeholder opening hooks are flagged in plan.
        self.project["opening_hook_required"] = True
        put(self.episode / "preprocess.json", self.project)
        missing_plan = self.cli("plan")
        self.assertIn("recitation/path:opening_hook_type", missing_plan["missing_storyboard_fields"])
        self.assertIn("appreciation/path:opening_hook_type", missing_plan["missing_storyboard_fields"])
        self.assertIn("recitation/path:opening_hook", missing_plan["missing_storyboard_fields"])
        self.assertIn("appreciation/path:opening_hook", missing_plan["missing_storyboard_fields"])
        self.assertTrue(any("missing opening_hook_type" in w for w in missing_plan["continuity_warnings"]))

        spec_path = self.episode / "spec.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        self.set_moving_opening(spec)
        spec["shots"][0]["opening_hook_type"] = "plain_warm_up"
        spec["shots"][0]["storyboard"] = {"opening_hook": "惊艳", "first": "青苔小径与紧闭柴门入画。", "last": "画面落定在门扉前。"}
        put(spec_path, spec)
        bad_plan = self.cli("plan")
        self.assertIn("recitation/path:opening_hook_type", bad_plan["missing_storyboard_fields"])
        self.assertIn("recitation/path:opening_hook", bad_plan["missing_storyboard_fields"])
        self.assertTrue(any("unknown opening_hook_type" in w for w in bad_plan["continuity_warnings"]))
        self.assertTrue(any("storyboard.opening_hook" in w for w in bad_plan["continuity_warnings"]))

        # 3. Eerie/horror suspense wording inside storyboard.opening_hook is hard-blocked at plan.
        spec["shots"][0]["opening_hook_type"] = "suspense"
        spec["shots"][0]["storyboard"]["opening_hook"] = "阴森恐怖的鬼影掠过门缝制造悬疑。"
        put(spec_path, spec)
        self.assertIn("eerie/horror imagery trigger", self.cli("plan", expected=2)["detail"])

        # 4. Static locked_still on a visual_awe opener warns, while suspense or motivated camera moves clear it.
        hook_text = "清晨斜阳劈开微湿青苔与半掩柴门，书生指节悬在叩门前的一瞬，抛出“门内是否有人”的静默悬疑。"
        spec["shots"][0]["opening_hook_type"] = "visual_awe"
        spec["shots"][0].update(camera_move="locked_still", endpoint_delta_type="same_frame_acting")
        spec["shots"][2].update(camera_move="pan_sweep", endpoint_delta_type="camera_progression")
        spec["shots"][0]["storyboard"]["opening_hook"] = hook_text
        put(spec_path, spec)
        static_warn = self.cli("plan")
        self.assertTrue(any("uses locked_still without a suspense/both hook" in w for w in static_warn["continuity_warnings"]))

        spec["shots"][0]["opening_hook_type"] = "suspense"
        put(spec_path, spec)
        self.assertEqual(self.cli("plan")["continuity_warnings"], [])

        spec["shots"][0]["opening_hook_type"] = "both"
        spec["shots"][0]["camera_move"] = "pull_back_reveal"
        spec["shots"][0]["endpoint_delta_type"] = "camera_progression"
        put(spec_path, spec)
        clean_plan = self.cli("plan")
        self.assertEqual(clean_plan["continuity_warnings"], [])
        self.assertFalse(any("opening_hook" in f for f in clean_plan["missing_storyboard_fields"]))

        # 5. Storyboard Markdown and HTML render the opening hook on Shot 01 only.
        md = (self.episode / clean_plan["storyboard"]).read_text(encoding="utf-8")
        self.assertEqual(md.count(f"- **开篇钩子**　惊艳兼悬疑（both）· {hook_text}\n"), 2)
        html = (self.episode / clean_plan["preview_html"]).read_text(encoding="utf-8")
        self.assertEqual(html.count("<dt>开篇钩子</dt>"), 2)

        # 6. Visual review requires a distinct, concrete opening_hook_observation on Shot 01 before verify/deliver.
        self.project["size"] = [1920, 1080]
        put(self.episode / "preprocess.json", self.project)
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
        self.render_fixture_covers()
        self.cli("review")
        record = json.loads((self.qa / "review.json").read_text(encoding="utf-8"))
        opener_row = next(r for r in record["rows"] if r["id"] == "shot/path")
        self.assertIs(opener_row["context"].get("is_opening"), True)
        self.assertEqual(opener_row["context"].get("opening_hook_type"), "both")
        self.assertIn("opening_hook_observation", opener_row)
        self.approve(record)

        # Empty, placeholder, or copied opening_hook_observation is blocked by verify.
        for bad_obs in ("", "很惊艳", hook_text):
            with self.subTest(bad_obs=bad_obs):
                record = json.loads((self.qa / "review.json").read_text(encoding="utf-8"))
                next(r for r in record["rows"] if r["id"] == "shot/path")["opening_hook_observation"] = bad_obs
                put(self.qa / "review.json", record)
                self.assertIn("opening_hook_observation", self.cli("verify", expected=2)["detail"])

        record = json.loads((self.qa / "review.json").read_text(encoding="utf-8"))
        next(r for r in record["rows"] if r["id"] == "shot/path")["opening_hook_observation"] = (
            "手机缩略宽度下冷青苔与暖晨光形成鲜明明暗层次，紧闭柴门与门前停驻主体一眼制造“门后是谁”的悬疑张力。"
        )
        put(self.qa / "review.json", record)
        local = self.cli("verify")
        self.assertEqual(local["status"], "verified_local")
        self.assertTrue(local["storyboard_complete"])
        delivered = self.cli("deliver", extra=("--approved-preview", local["preview_id"]))
        self.assertEqual(delivered["status"], "delivered")

    def test_legacy_folder_without_receipt_is_still_caught_by_dedup(self):
        put(self.delivery / "叶绍翁_游园不值_旧版/preprocess.json", {"author": "叶绍翁", "title": "游园不值"})
        self.channel()
        duplicate = self.cli("dedup", episode="fresh-try", expected=1,
                             extra=("--author", "叶绍翁", "--title", "游园不值"))
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertIn("叶绍翁_游园不值_旧版", [row["project"] for row in duplicate["matches"]])

    def test_scene_master_prop_sheet_and_ref_master_resolution(self):
        spec_path = self.episode / "spec.json"
        bible_path = self.episode / "bible.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        bible["scenes"]["garden"]["master"] = "set_garden_wide"
        put(bible_path, bible)
        spec["shots"].insert(0, {
            "key": "sheet_objects",
            "continuity": False,
            "use_char": False,
            "prompt": "3D Guofeng prop turnaround sheet of a wooden gate knocker on a plain ivory plate.",
        })
        spec["shots"].insert(1, {
            "key": "set_garden_wide",
            "scene": "garden",
            "reference_only": True,
            "use_char": False,
            "framing": "wide establishing view",
            "action": "morning light rests on the mossy lane and closed timber wicket",
        })
        put(spec_path, spec)
        # Prop sheet with continuity=false and no scene must succeed under --kind scene-master
        prop_job = self.cli("image-job", extra=(
            "--kind", "scene-master", "--shot", "sheet_objects",
            "--prompt", "Light Chaser 3D Guofeng prop sheet of a weathered brass gate ring on a neutral ivory plate.",
        ))
        self.assertEqual(prop_job["status"], "ready")
        # Reference-only scene master saved at image-job's default refs/<key>.png must resolve cleanly during review
        master_job = self.cli("image-job", extra=(
            "--kind", "scene-master", "--shot", "set_garden_wide",
            "--prompt", "Wide establishing view of the mossy stone lane and closed timber wicket.",
        ))
        master_target = Path(master_job["target"])
        master_target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", self.project["size"], "teal").save(master_target)
        self.review_fixture()
        self.assertEqual(self.cli("verify")["status"], "verified_local")

    def test_poetic_4x3_cover_handles_multiline_ci_title(self):
        self.project["title"] = "渔家傲\n天接云涛连晓雾"
        put(self.episode / "preprocess.json", self.project)
        source = self.episode / "refs/visitor.png"
        source.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (640, 360), "lightblue").save(source)
        art = {"keyframe": "refs/visitor.png", "character": "词人"}
        hooks = {"meta_line": "南宋·李清照", "hook_line_1": "星河欲转", "hook_line_2": "九万里风", "tagline": "全词朗诵"}
        put(self.episode / "publish_covers.json", {
            "title": "渔家傲\n天接云涛连晓雾", "author": "南宋·李清照", "seal": "易安",
            "cover_a": {**art, "verse_col_1": "天接云涛连晓雾", "verse_col_2": "星河欲转千帆舞"},
            "cover_b": {**art, **hooks},
            "cover_4x3": {**art, "style": "poetic", "verse_col_1": "天接云涛连晓雾", "verse_col_2": "星河欲转千帆舞"},
            "cover_vertical": {**art, "bottom_line_1": "天接云涛连晓雾", "bottom_line_2": "星河欲转千帆舞", "bottom_quote": "天接云涛连晓雾"},
        })
        put(self.qa / "dedup.json", {"author": "叶绍翁", "title": "渔家傲\n天接云涛连晓雾", "status": "clear"})
        res = self.cli("covers")
        self.assertEqual(res["status"], "composed")
        with Image.open(self.episode / res["covers"]["cover_4x3"]) as im:
            self.assertEqual(im.size, (1440, 1080))

    def test_per_shot_typography_is_checked_before_drawing(self):
        path = self.episode / "recitation.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for key, value in (("font_size", 41), ("font_family", "Another face"), ("title_size", 68)):
            with self.subTest(key=key):
                manifest["verse_overlays"] = [{"beat": 1, key: value}]
                put(path, manifest)
                self.assertIn("Channel typography", self.cli("plan", expected=2)["detail"])

    def test_camera_repeat_coaches_only_the_longer_edit_without_blocking(self):
        spec = json.loads((self.episode / "spec.json").read_text("utf-8"))
        for shot in spec["shots"]:
            shot.update(camera_move="pull_back_reveal", endpoint_delta_type="camera_progression")
        put(self.episode / "spec.json", spec)
        result = self.cli("plan")
        self.assertEqual(result["acting_blockers"], [])
        repeats = [w for w in result["continuity_warnings"] if w.startswith("camera_repeat:")]
        self.assertEqual(len(repeats), 1)
        self.assertIn("appreciation path -> look up -> detail repeat pull_back_reveal", repeats[0])

    def test_repeated_action_is_coached_in_the_edit_that_repeats_it(self):
        spec = self.add_cast()
        # Same actor and arc, different framing and punctuation, only paired in appreciation.
        spec["shots"][2].update(camera_move="slow_dolly_in", endpoint_delta_type="camera_progression")
        spec["shots"][2]["storyboard"]["acting_arc"] = "目光离开柴门，下颌抬起； 望向墙头！"
        put(self.episode / "spec.json", spec)
        for command in ("plan", "preview"):
            report = self.cli(command)
            self.assertEqual(report["acting_blockers"], [])
            repeated = [w for w in report["acting_warnings"] if "acting_repeat:" in w]
            self.assertEqual(len(repeated), 1)
            self.assertIn("appreciation look up -> detail", repeated[0])
            self.assertIn("poet", repeated[0])
        # A continued response with the same acting span is fine.
        spec["shots"][2]["storyboard"]["acting_arc"] = "目光仍在墙头，叩门的手松开垂下。"
        put(self.episode / "spec.json", spec)
        self.assertEqual(self.cli("plan")["acting_warnings"], [])

    def test_acting_plan_is_readable_but_invalid_performers_cannot_start_new_art(self):
        spec = self.add_cast()
        path = self.episode / "spec.json"
        pilot, detail = spec["shots"][1:3]
        args = ("--kind", "pilot", "--shot", "look up", "--prompt", "旅人立在门边。")
        del pilot["acting_span"]
        detail["acting_span"] = "wide_pose"
        detail["camera_move"] = "arc_orbit"
        put(path, spec)
        plan = self.cli("plan")
        self.assertEqual(plan["acting_blockers"], ["look up", "detail"])
        self.assertIn("missing acting_span", self.cli("image-job", expected=2, extra=args)["detail"])
        self.assertFalse((self.episode / "prompts").exists())

        # The direct Qwen path checks the selected shots, even with --skip-lint.
        cmd = [sys.executable, "-B", str(CHECK.parent / "gen_qwen21_keyframes.py"), "--spec", str(path),
               "--dry-run", "--skip-lint", "--only"]
        result = subprocess.run([*cmd, "detail"], cwd=self.episode, env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)
        self.assertIn("wide_pose requires locked_still", result.stderr)

        # A bad later shot does not prevent correcting this one. Keep the full arc off the still.
        pilot["storyboard"]["acting_span"] = "subtle_micro"
        pilot.pop("entry_state")
        pilot["action"] = "他抬头，" + pilot["storyboard"]["last"]
        put(path, spec)
        job = self.cli("image-job", extra=args)
        self.assertEqual(job["acting_span"], "subtle_micro")
        self.assertEqual(job["acting_arc"], pilot["storyboard"]["acting_arc"])
        self.assertIn(pilot["storyboard"]["first"], job["prompt"])
        self.assertNotIn(pilot["storyboard"]["last"], job["prompt"])
        self.assertNotIn(job["acting_arc"], job["prompt"])
        result = subprocess.run([*cmd, "look up"], cwd=self.episode, env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        for prompt in (job["prompt"], result.stdout):
            self.assertIn("small cue", prompt)
            self.assertNotIn("weight transfer", prompt)
            self.assertIn(pilot["storyboard"]["blocking"], prompt)
            self.assertIn(pilot["storyboard"]["first"], prompt)
            self.assertNotIn(pilot["storyboard"]["last"], prompt)
            self.assertNotIn(job["acting_arc"], prompt)

        self.prepare_cast_for_frame_test()
        frame = ("--kind", "frame", "--shot", "detail", "--side", "last", "--prompt", "诗人起身。")
        for move in ("arc_orbit", "lateral_track", "pull_back_reveal"):
            with self.subTest(move=move):
                detail["camera_move"] = move
                put(path, spec)
                self.assertIn("wide_pose requires locked_still", self.cli("image-job", 2, extra=frame)["detail"])

    def test_mixed_finale_keeps_clean_plate_routing_and_body_design_gate(self):
        spec = self.add_cast()
        detail = spec["shots"][2]
        recite_path = self.episode / "recitation.json"
        recite = json.loads(recite_path.read_text("utf-8"))
        recite["shots"][-1]["keyframe"] = detail["key"]
        put(recite_path, recite)
        detail["background_plates"] = {"first": "refs/plates/detail/first.png",
                                       "last": "refs/plates/detail/last.png"}
        del detail["acting_span"]
        path = self.episode / "spec.json"
        put(path, spec)
        self.assertEqual(self.cli("plan")["acting_blockers"], ["detail"])
        self.prepare_cast_for_frame_test()
        args = ("--kind", "frame", "--shot", "detail", "--prompt", "门边的旅人。")
        self.assertIn("missing acting_span", self.cli("image-job", expected=2, extra=args)["detail"])
        detail["acting_span"] = "subtle_micro"
        put(path, spec)
        first = Path(self.cli("image-job", extra=args)["target"])
        self.assertEqual(first, self.episode / "refs/plates/detail/first.png")
        first.parent.mkdir(parents=True)
        Image.new("RGB", (640, 360), "navy").save(first)
        last = self.cli("image-job", extra=(*args, "--side", "last"))
        self.assertIn(str(first), last["refs"])
        self.assertEqual(Path(last["target"]), first.with_name("last.png"))
        # Mixed use retains the body direction even with a fully valid design.
        cmd = [sys.executable, "-B", str(CHECK.parent / "gen_qwen21_keyframes.py"),
               "--spec", str(path), "--dry-run", "--skip-lint", "--only", detail["key"]]
        result = subprocess.run(cmd, cwd=self.episode, env=self.env, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("small cue", result.stdout)

    def test_deliberate_hold_with_camera_progression_does_not_require_a_body_move(self):
        spec = self.add_cast()
        path = self.episode / "spec.json"
        shot = spec["shots"][2]
        shot.update(acting_span="deliberate_hold", camera_move="slow_dolly_in",
                    endpoint_delta_type="camera_progression", hold_reason="等门里回声，人物停步不动。")
        shot["storyboard"].pop("acting_arc")
        put(path, spec)
        self.prepare_cast_for_frame_test()
        sample = self.episode / "frames/detail/first.png"
        sample.parent.mkdir(parents=True)
        Image.new("RGB", (640, 360), "navy").save(sample)
        job = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "detail", "--side", "last", "--prompt", "门边的旅人站定。"))
        self.assertIn("deliberately held pose", job["prompt"])
        self.assertIn("Advance only the planned camera progression (slow_dolly_in)", job["prompt"])
        self.assertNotIn("advancing BOTH", job["prompt"])
        self.assertNotIn("weight transfer", job["prompt"])
        self.assertNotIn("dynamic oblique", job["prompt"])
        self.assertIn("held pose, gaze and contacts unchanged", job["prompt"])

    def prepare_cast_for_frame_test(self):
        sample = self.episode / "frames/look up/first.png"
        sample.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "seagreen").save(sample)
        self.prepare_cast_readings()
        self.cli("character-style", extra=("--confirm-pilot",))

    def test_acting_choreography_blocking_image_job_and_fake_camera_motion_review(self):
        spec = self.add_cast()
        spec_path = self.episode / "spec.json"
        # 1. Invalid acting_span, wide_pose + camera_progression conflict, abstract acting_arc, and flat frontal staging trigger warnings.
        spec["shots"][1]["acting_span"] = "turbo_spin"
        spec["shots"][2]["acting_span"] = "wide_pose"
        spec["shots"][2]["camera_move"] = "slow_dolly_in"
        spec["shots"][2]["endpoint_delta_type"] = "camera_progression"
        spec["shots"][2].setdefault("storyboard", {})["acting_arc"] = "满怀惆怅与孤寂感。"
        spec["shots"][2]["storyboard"]["blocking"] = "人物正面平拍居中站桩。"
        put(spec_path, spec)
        bad_plan = self.cli("plan")
        joined_act = " | ".join(bad_plan["acting_warnings"])
        joined_cont = " | ".join(bad_plan["continuity_warnings"])
        self.assertIn("unknown acting_span", joined_act)
        self.assertIn("unknown acting_span", joined_cont)
        self.assertIn("Lock-the-World / Free-the-Body", joined_act)
        self.assertIn("Lock-the-World / Free-the-Body", joined_cont)
        self.assertIn("abstract/emotion-only", joined_act)
        self.assertIn("flat frontal or mannequin", joined_act)

        # 2. Clean wide_pose Lock-the-World/Free-the-Body + subtle_micro choreography clears acting_warnings and renders in 分镜说明.md & HTML.
        blocking_text = "斜45°侧低机位，左足踩稳青石，首尾锁死机位与落脚点，留出右上方宽袖舒展空间。"
        spec["shots"][1]["acting_span"] = "subtle_micro"
        spec["shots"][1]["camera_move"] = "slow_dolly_in"
        spec["shots"][1]["endpoint_delta_type"] = "camera_progression"
        spec["shots"][1].setdefault("storyboard", {})["blocking"] = "斜侧三四分位近景，肩线错开避免正面平拍。"
        spec["shots"][1]["storyboard"]["acting_arc"] = "指节离开门板，肩线微松后缓缓抬头望向墙头。"
        spec["shots"][2]["acting_span"] = "wide_pose"
        spec["shots"][2]["camera_move"] = "locked_still"
        spec["shots"][2]["endpoint_delta_type"] = "same_frame_acting"
        spec["shots"][2]["storyboard"]["blocking"] = blocking_text
        spec["shots"][2]["storyboard"]["acting_arc"] = "左手撑石起身挺直脊背，右臂抬起带动青袖在风中扬开。"
        put(spec_path, spec)
        clean_plan = self.cli("plan")
        self.assertEqual(clean_plan["acting_warnings"], [])
        md = (self.episode / clean_plan["storyboard"]).read_text(encoding="utf-8")
        self.assertIn(f"- **调度与姿态**　大姿态转换（wide_pose）· {blocking_text}", md)
        html = (self.episode / clean_plan["preview_html"]).read_text(encoding="utf-8")
        self.assertIn("<dt>调度与姿态</dt>", html)

        # 3. image-job injects anti-turnaround-pose cues, storyboard.blocking, and Lock-the-World/Free-the-Body on wide_pose last.png.
        sample = self.episode / "frames/look up/first.png"
        sample.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "seagreen").save(sample)
        pilot_job = self.cli("image-job", extra=(
            "--kind", "pilot", "--shot", "look up", "--side", "first",
            "--prompt", "书生斜侧微仰头望向墙头。",
        ))
        self.assertEqual(pilot_job["acting_span"], "subtle_micro")
        self.assertIn("NEVER copy its neutral standing turnaround pose", pilot_job["prompt"])
        self.assertIn("斜侧三四分位近景", pilot_job["prompt"])

        self.prepare_cast_readings()
        self.cli("character-style", extra=("--confirm-pilot",))
        detail_first = self.episode / "frames/detail/first.png"
        detail_first.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 96), "steelblue").save(detail_first)
        last_job = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "detail", "--side", "last",
            "--prompt", "书生原地挺直脊背，右臂扬起青袖。",
        ))
        self.assertEqual(last_job["acting_span"], "wide_pose")
        self.assertIn("LOCK-THE-WORLD / FREE-THE-BODY (wide_pose)", last_job["prompt"])
        self.assertIn(blocking_text, last_job["prompt"])

        # 4. frame_review catches camera_only_fake_motion when outer border shifts strongly while center character stays frozen.
        repo = CLI.parents[2]
        for p in (repo / "shared/scripts", repo / "poetry-video-production/scripts", CLI.parent):
            if str(p) not in sys.path:
                sys.path.insert(0, str(p))
        import frame_review as fr  # noqa: E402
        from PIL import ImageDraw

        with TemporaryDirectory() as td:
            f1 = Path(td) / "f1.png"
            f2_fake = Path(td) / "f2_fake.png"
            f2_real = Path(td) / "f2_real.png"
            # Outer ring dark vs bright, identical inner 60% center -> fake camera-only zoom
            im1 = Image.new("RGB", (320, 180), (20, 20, 20))
            ImageDraw.Draw(im1).rectangle((64, 36, 256, 144), fill=(120, 120, 120))
            im1.save(f1, format="PNG")
            im2_fake = Image.new("RGB", (320, 180), (220, 220, 220))
            ImageDraw.Draw(im2_fake).rectangle((64, 36, 256, 144), fill=(121, 121, 121))
            im2_fake.save(f2_fake, format="PNG")
            # Same outer ring, strong inner character pose change -> real acting
            im2_real = Image.new("RGB", (320, 180), (22, 22, 22))
            ImageDraw.Draw(im2_real).rectangle((64, 36, 256, 144), fill=(210, 210, 210))
            im2_real.save(f2_real, format="PNG")

            reg_fake = fr._endpoint_delta_regions(f1, f2_fake)
            self.assertGreater(reg_fake["border_mad"], 100.0)
            self.assertLess(reg_fake["center_mad"], 3.0)
            reg_real = fr._endpoint_delta_regions(f1, f2_real)
            self.assertLess(reg_real["border_mad"], 5.0)
            self.assertGreater(reg_real["center_mad"], 60.0)

        # Also confirm review.json surfaces camera_only_fake_motion and acting_span on occupied shots.
        w, h = tuple(self.project["size"])
        for key in self.keys:
            folder = self.episode / "frames" / key
            folder.mkdir(parents=True, exist_ok=True)
            for side, color in (("first", "green"), ("last", "yellow")):
                target_p = folder / f"{side}.png"
                if key == "look up" and side == "first":
                    # Preserve already-confirmed pilot dimensions at episode size and re-confirm below
                    Image.new("RGB", (w, h), "seagreen").save(target_p, format="PNG")
                else:
                    Image.new("RGB", (w, h), color).save(target_p, format="PNG")
                if key == "end":
                    plate = self.episode / "refs/plates" / key / f"{side}.png"
                    plate.parent.mkdir(parents=True, exist_ok=True)
                    Image.new("RGB", (w, h), color).save(plate, format="PNG")
        # Overwrite detail endpoints with fake camera-only frames (outer shifts, inner 60% frozen)
        im1_full = Image.new("RGB", (w, h), (20, 20, 20))
        ImageDraw.Draw(im1_full).rectangle((int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.8)), fill=(120, 120, 120))
        im1_full.save(self.episode / "frames/detail/first.png", format="PNG")
        im2_full = Image.new("RGB", (w, h), (220, 220, 220))
        ImageDraw.Draw(im2_full).rectangle((int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.8)), fill=(121, 121, 121))
        im2_full.save(self.episode / "frames/detail/last.png", format="PNG")
        self.cli("compose-finale")
        self.render_fixture_covers()
        self.prepare_cast_readings()
        self.cli("character-style", extra=("--confirm-pilot",))
        self.cli("review")
        review_rows = {r["id"]: r for r in json.loads((self.qa / "review.json").read_text("utf-8"))["rows"]}
        detail_ctx = review_rows["shot/detail"]["context"]
        self.assertEqual(detail_ctx.get("acting_span"), "wide_pose")
        self.assertEqual(detail_ctx.get("blocking"), blocking_text)
        self.assertTrue(detail_ctx["endpoint_delta"]["camera_only_fake_motion"])
        self.assertIn("camera-only zoom", detail_ctx["endpoint_delta"]["note"])

    def test_scene_continuity_spatial_map_masters_gate_and_review_boards(self):
        # 1. init sets scene_continuity_required=True on clear episodes and False on cover-only revisions.
        self.channel()
        self.cli("dedup", episode="fresh-scene", extra=("--author", "马致远", "--title", "天净沙·秋思"))
        self.cli("init", episode="fresh-scene")
        fresh_cfg = json.loads((self.work / "fresh-scene" / "preprocess.json").read_text(encoding="utf-8"))
        self.assertIs(fresh_cfg.get("scene_continuity_required"), True)

        (self.episode / "channel/已发布" / self.SLUG).mkdir()
        self.cli("dedup", episode="cover-scene", extra=("--author", self.project["author"], "--title", self.project["title"], "--revise-covers"))
        self.cli("init", episode="cover-scene")
        cover_cfg = json.loads((self.work / "cover-scene" / "preprocess.json").read_text(encoding="utf-8"))
        self.assertIs(cover_cfg.get("scene_continuity_required"), False)

        # 2. continuity lint warns on waterway without directional flow, missing spatial_map (>=4 shots),
        #    and overloaded single scene (>=8 shots).
        bible_path = self.episode / "bible.json"
        spec_path = self.episode / "spec.json"
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        bible["scenes"]["garden"]["lock"] = "Ancient northern river valley with a shallow pebble creek, gnarled elm tree and stone-walled cottage."
        bible["scenes"]["garden"]["screen_direction"] = "West wind blows reeds toward screen-left."
        bible["scenes"]["garden"]["master_image"] = "refs/set_garden_master.png"
        put(bible_path, bible)

        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        app_path = self.episode / "appreciation.json"
        app_orig = json.loads(app_path.read_text(encoding="utf-8"))
        self.set_moving_opening(spec)
        base_shots = list(spec["shots"])
        extra_shots = [
            {"key": f"extra_{i}", "scene": "garden", "use_char": False, "action": f"Slow dolly along bank {i}.",
             "camera_move": "slow_dolly_in", "endpoint_delta_type": "camera_progression"}
            for i in range(1, 7)
        ]
        spec["shots"] = base_shots[:-1] + extra_shots + [base_shots[-1]]
        put(spec_path, spec)
        app_over = json.loads(json.dumps(app_orig))
        last_beat = app_over["shots"][-2]["beat"]
        app_over["shots"] = app_over["shots"][:-1] + [
            {"keyframe": f"extra_{i}", "beat": last_beat, "cut_reason": f"延伸河岸第{i}镜。"}
            for i in range(1, 7)
        ] + [app_over["shots"][-1]]
        put(app_path, app_over)
        warn_plan = self.cli("plan")
        warns = warn_plan["continuity_warnings"]
        self.assertTrue(any("continuous entry-to-exit flow path" in w for w in warns), warns)
        self.assertTrue(any("without a spatial_map" in w for w in warns), warns)
        self.assertTrue(any("depend on a single scene master" in w for w in warns), warns)

        # Restore 4-shot fixture + add spatial_map & flow direction -> warnings clear.
        put(app_path, app_orig)
        spec["shots"] = base_shots
        spec["shots"][0]["derive"] = True
        spec["shots"][1]["ref_shots"] = ["path/first"]
        put(spec_path, spec)
        bible["scenes"]["garden"]["spatial_map"] = (
            "Left-bank gnarled elm (1), continuous shallow creek entering upper-right and flowing unbroken "
            "beneath single timber footbridge (1) to exit lower-left, far-left stone-walled cottage (1), "
            "right-bank pale-ochre road."
        )
        bible["scenes"]["garden"]["screen_direction"] = "Shallow creek flows continuously from upper-right to lower-left."
        put(bible_path, bible)
        self.assertEqual(self.cli("plan")["continuity_warnings"], [])

        # 3. With scene_continuity_required=True, batch --kind frame blocks until scene-masters --check passes.
        self.project["scene_continuity_required"] = True
        put(self.episode / "preprocess.json", self.project)
        master_img = self.episode / "refs/set_garden_master.png"
        master_img.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 72), (160, 120, 80)).save(master_img, format="PNG")
        blocked = self.cli("image-job", expected=2, extra=(
            "--kind", "frame", "--shot", "path", "--side", "first",
            "--prompt", "Wide view of the wooden bridge over the autumn creek.",
        ))
        self.assertIn("scene-masters --check", blocked["detail"])

        # Run scene-masters -> creates qa/preprocess/scene-masters-01.jpg + pending scene_masters.json.
        prep = self.cli("scene-masters")
        self.assertEqual(prep["status"], "awaiting_visual_review")
        self.assertTrue((self.qa / "scene-masters-01.jpg").is_file())
        sm_path = self.qa / "scene_masters.json"
        sm_doc = json.loads(sm_path.read_text(encoding="utf-8"))
        # Placeholder fails --check
        sm_doc["rows"]["scene/garden"].update(
            result="pass", landmark_topology="一致", waterway_continuity="无异常", cross_zone_harmony="ok",
        )
        put(sm_path, sm_doc)
        self.assertIn("landmark_topology", self.cli("scene-masters", expected=2, extra=("--check",))["detail"])

        # Concrete distinct readings pass --check and unlock image-job.
        sm_doc["rows"]["scene/garden"].update(
            result="pass",
            landmark_topology="左岸1棵孤榆与1间石墙灰瓦土屋、中下1座单跨木板桥、右岸平滑黄土古道。",
            waterway_continuity="浅溪自右后山口连续流经单跨木板桥下并从左下角完整流出画外，无树下断流，石墩稳落水中。",
            cross_zone_harmony="暖杏右侧斜照、干黄土谷与冷靛远山轮廓与频道画风母图过渡自然。",
        )
        put(sm_path, sm_doc)
        self.assertEqual(self.cli("scene-masters", extra=("--check",))["status"], "passed")

        # 4. image-job injects set geography lock, spatial_map, hydrology cue, derive=true layout role, and ref_shots.
        job_first = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "path", "--side", "first",
            "--prompt", "Wide view of the wooden footbridge over the shallow creek.",
        ))
        self.assertEqual(job_first["status"], "ready")
        self.assertIn("Set geography lock (garden):", job_first["prompt"])
        self.assertIn("Spatial map & fixed landmark topology:", job_first["prompt"])
        self.assertIn("Physical geography and hydrology continuity:", job_first["prompt"])
        self.assertIn("PRIMARY LAYOUT CANVAS - derive=true", job_first["prompt"])
        self.assertEqual(Path(job_first["refs"][0]).name, "set_garden_master.png")

        # Prepare look up ref_shot anchor and check ref_shots attachment on image-job.
        (self.episode / "frames/path").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (128, 72), (155, 118, 78)).save(self.episode / "frames/path/first.png", format="PNG")
        job_ref = self.cli("image-job", extra=(
            "--kind", "frame", "--shot", "look up", "--side", "first", "--max-refs", "8",
            "--prompt", "The wooden footbridge and creek bank seen from a closer angle.",
        ))
        self.assertIn(str((self.episode / "frames/path/first.png").resolve()), job_ref["refs"])

        # 5. review builds scene-consistency-01.jpg (master in col 1), computes palette_drift_warning,
        #    and verify blocks placeholder/missing scene_continuity_observation before passing.
        shutil.rmtree(self.episode / "frames")
        self.review_fixture()
        # Overwrite look up frames with strongly shifted blue-black palette so palette_drift_warning fires
        Image.new("RGB", self.project["size"], (10, 15, 30)).save(self.episode / "frames/look up/first.png", format="PNG")
        Image.new("RGB", self.project["size"], (12, 18, 35)).save(self.episode / "frames/look up/last.png", format="PNG")
        rev = self.cli("review")
        self.assertIn("scene-consistency", rev["boards"])
        self.assertTrue((self.qa / "scene-consistency-01.jpg").is_file())
        record = json.loads((self.qa / "review.json").read_text(encoding="utf-8"))
        rows_by_id = {r["id"]: r for r in record["rows"]}
        self.assertTrue(rows_by_id["shot/look up"]["context"]["scene_consistency"]["palette_drift_warning"])
        self.assertIn("scene_continuity_observation", rows_by_id["shot/path"])
        self.assertIs(rows_by_id["recitation/path/look up"]["context"]["same_scene"], True)

        self.approve(record)
        rows_by_id["shot/path"]["scene_continuity_observation"] = "场景一致"
        put(self.qa / "review.json", record)
        self.assertIn("scene_continuity_observation", self.cli("verify", expected=2)["detail"])

        for r in record["rows"]:
            if "scene_continuity_observation" in r:
                r["scene_continuity_observation"] = (
                    f"{r['id']}: 左岸孤榆与单间石墙土屋、中下唯一木板桥及右进左下出连续浅溪位置数量与场景母图一致，山脊与暖光统一。"
                )
        put(self.qa / "review.json", record)
        verified = self.cli("verify")
        self.assertEqual(verified["status"], "verified_local")
        self.assertEqual(verified["visual"]["scene_masters"]["status"], "passed")


    def scene_zones(self):
        ep = self.episode
        self.project.update(scene_continuity_required=True, scene_context_required=True)
        put(ep / "preprocess.json", self.project)
        spec = json.loads((ep / "spec.json").read_text("utf-8"))
        scenes = {}
        settings = {}
        for shot, sid in zip(spec["shots"], "ABC"):
            shot.update(scene=sid, continuity_break="Change of viewpoint.")
            scenes[sid] = dict(master=shot["key"], master_image=sid + ".png", lock="A stone path crosses the moss and reaches the single closed timber wicket in the garden wall.",
                               time_of_day="morning", weather="clear", light="warm daylight")
            settings[sid] = dict(quote="小扣柴扉", plane="present", place="门外小径", view=sid + "侧看藤蔓。",
                                 exclude="院中事物在画外", anchor="stone path")
        spec["shots"][-1]["scene"] = "C"
        put(ep / "spec.json", spec)
        context = dict(perspective="访客望向门楣", background="访园未遇", uncertainty="不知园主何在",
                       reading="取门外实景", settings=settings,
                       sources=[dict(kind=k, source=k, scope="门外", locator="第二句") for k in ("text", "context")])
        bible = dict(scenes=scenes, scene_context=context)
        put(ep / "bible.json", bible)
        return bible

    def reviewed_zones(self):
        report = self.cli("scene-masters")
        path = Path(report["record"])
        doc = json.loads(path.read_text("utf-8"))
        for key, row in doc["rows"].items():
            row.update(result="pass", setting_read="supported",
                       setting_observation="访客侧身可过窄门，藤墙紧贴石径，不是开阔的街口。",
                       landmark_topology="一段矮墙立在石径尽头", waterway_continuity="石径两侧均为旱地",
                       cross_zone_harmony="薄雾中日光从左边落下")
        put(path, doc)
        return report

    def test_scene_first_read_before_deriving_or_piloting(self):
        self.scene_zones()
        ep = self.episode
        draw = ("--kind", "scene-master", "--shot", "look up", "--prompt", "A walled garden.")
        self.cli("image-job", expected=2, extra=draw)
        Image.new("RGB", (128, 72), "orange").save(ep / "A.png")
        self.assertEqual(self.cli("scene-masters")["missing"], ["B", "C"])
        self.assertIn("Missing scene master", self.cli("scene-masters", 2, extra=("--check",))["detail"])
        self.cli("image-job", expected=2, extra=draw)
        self.reviewed_zones()
        job = self.cli("image-job", extra=(*draw, "--extra-ref", "A.png"))
        self.assertEqual(job["refs"], [str((ep / p).resolve()) for p in ("anchor.png", "A.png")])
        Image.new("RGB", (128, 72), "blue").save(ep / "B.png")
        Image.new("RGB", (128, 72), "red").save(ep / "C.png")
        self.assertIn("compare_to", self.cli("image-job", 2, extra=(*draw, "--extra-ref", "C.png"))["detail"])
        self.add_cast()
        self.reviewed_zones()
        pilot = ("--kind", "pilot", "--shot", "look up", "--prompt", "The visitors exchange a glance.")
        path = self.qa / "scene_masters.json"
        doc = json.loads(path.read_text("utf-8"))
        doc["rows"]["scene/B"]["setting_read"] = "unclear"
        put(path, doc)
        self.assertIn("setting_read", self.cli("image-job", 2, extra=pilot)["detail"])
        self.reviewed_zones()
        self.assertEqual(self.cli("image-job", extra=pilot)["status"], "ready")
        # If the pilot is itself the master it must be possible to produce that first frame.
        bible = json.loads((ep / "bible.json").read_text("utf-8"))
        del bible["scenes"]["B"]["master_image"]
        put(ep / "bible.json", bible)
        self.assertIn(str((ep / "A.png").resolve()), self.cli("image-job", extra=pilot)["refs"])
        self.cli("scene-masters", 2, extra=("--check",))

    def test_master_signatures_follow_actual_comparisons_and_local_settings(self):
        ep = self.episode
        bible = self.scene_zones()
        for sid in "ABC":
            Image.new("RGB", (128, 72), (ord(sid), 60, 10)).save(ep / (sid + ".png"))
        def pending():
            self.cli("scene-masters", 2, extra=("--check",))
            path = Path(self.cli("scene-masters")["record"])
            rows = json.loads(path.read_text("utf-8"))["rows"]
            return [k[-1] for k, r in rows.items() if r["result"] == "pending"]
        self.reviewed_zones()
        self.assertEqual(self.cli("scene-masters", extra=("--check",))["status"], "passed")
        Image.new("RGB", (128, 72), "orange").save(ep / "A.png")
        self.assertEqual(pending(), list("ABC"))
        self.reviewed_zones()
        Image.new("RGB", (128, 72), "red").save(ep / "anchor.png")
        self.assertEqual(pending(), list("ABC"))
        self.reviewed_zones()
        bible["scene_context"]["settings"]["B"]["view"] = "从门外望向墙头。"
        put(ep / "bible.json", bible)
        self.assertEqual(pending(), ["B"])
        bible["scenes"]["B"]["compare_to"] = []
        bible["scenes"]["C"]["compare_to"] = ["B"]
        put(ep / "bible.json", bible)
        self.reviewed_zones()
        Image.new("RGB", (128, 72), "green").save(ep / "A.png")
        self.assertEqual(pending(), ["A"])
        Image.new("RGB", (128, 72), "purple").save(ep / "B.png")
        self.reviewed_zones()
        (ep / "frames").mkdir(exist_ok=True)
        bible["scenes"]["C"].update(compare_to=["A", "B"], master_image="frames/../C.png")
        put(ep / "bible.json", bible)
        self.assertEqual(pending(), ["C"])
        draw = ("--kind", "scene-master", "--shot", "detail", "--prompt", "A walled path.")
        self.assertEqual(self.cli("image-job", extra=draw)["refs"][1:],
                         [str((ep / p).resolve()) for p in ("A.png", "B.png")])
        self.reviewed_zones()
        Image.new("RGB", (128, 72), "yellow").save(ep / "B.png")
        self.assertEqual(pending(), list("BC"))
        # A historical job is not proof of usage. Do not silently ignore a conflicting input.
        bible["scenes"]["C"]["compare_to"] = ["A"]
        put(ep / "bible.json", bible)
        self.assertIn("outside compare_to", self.cli("scene-masters", expected=2)["detail"])
        for invalid in (["C"], ["A", "A"], ["missing"], "A"):
            bible["scenes"]["C"]["compare_to"] = invalid
            put(ep / "bible.json", bible)
            self.assertIn("compare_to", self.cli("scene-masters", expected=2)["detail"])

    def test_scene_change_reopens_actual_pairs_and_both_edits_adjacent_cuts(self):
        ep = self.episode
        bible = self.scene_zones()
        for sid in "ABC":
            Image.new("RGB", (128, 72), (ord(sid), 60, 10)).save(ep / (sid + ".png"))
        self.reviewed_zones()
        # Review-stage fixture: no browser lettering or verified delivery is needed.
        for key in self.keys:
            for side, colour in (("first", "green"), ("last", "yellow")):
                image = Image.new("RGB", self.project["size"], colour)
                frame = ep / "frames" / key / f"{side}.png"
                frame.parent.mkdir(parents=True, exist_ok=True)
                image.save(frame)
                if key == "end":
                    plate = ep / "refs/plates/end" / frame.name
                    plate.parent.mkdir(parents=True, exist_ok=True)
                    image.save(plate)
        self.render_fixture_covers()
        self.approve_fixture_review()
        def pending():
            self.reviewed_zones()
            self.cli("review")
            rows = json.loads((self.qa / "review.json").read_text("utf-8"))["rows"]
            return {r["id"] for r in rows if r["result"] == "pending"}
        affected = {"shot/look up", "recitation/path/look up", "recitation/look up/end",
                    "appreciation/path/look up", "appreciation/look up/detail"}
        bible["scene_context"]["settings"]["B"]["view"] = "从门外望向墙头。"
        put(ep / "bible.json", bible)
        self.assertEqual(pending(), affected)
        self.approve_fixture_review()
        Image.new("RGB", (128, 72), "orange").save(ep / "B.png")
        self.assertEqual(pending(), affected)
        # A real extra reference can make a different shot a consumer too.
        self.cli("image-job", extra=("--kind", "frame", "--shot", "path", "--extra-ref", "B.png",
                                     "--prompt", "The path leads to the low garden wall."))
        self.approve_fixture_review()
        Image.new("RGB", (128, 72), "purple").save(ep / "B.png")
        self.assertEqual(pending(), affected | {"shot/path"})
        # The same file serving as an item sheet stays global.
        bible["item_sheet"] = "B.png"
        put(ep / "bible.json", bible)
        self.approve_fixture_review()
        Image.new("RGB", (128, 72), "blue").save(ep / "B.png")
        self.assertIn("shot/detail", pending())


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

    def test_long_text_recitation_side_translation_roles_sync_and_guards(self):
        import re

        repo = CLI.parents[2]
        sys.path.insert(0, str(repo / "poetry-video-production/scripts"))
        sys.path.insert(0, str(CLI.parent))
        from build_episode_master import write_hyperframes_project
        from finale_template import check_handoff_finale, template_digest
        from screen_typography import (
            check_type_overrides,
            exported_caption_issues,
            exported_type_issues,
            translation_type_css,
        )

        card = {
            "title": "归去来兮辞",
            "author": "东晋·陶渊明",
            "seal": "渊明",
            "columns": [
                "归去来兮", "田园将芜胡不归", "既自以心为形役", "奚惆怅而独悲",
                "悟已往之不谏", "知来者之可追", "实迷途其未远", "觉今是而昨非",
                "舟遥遥以轻飏", "风飘飘而吹衣", "问征夫以前路", "恨晨光之熹微",
            ],
        }
        voice_segs = [
            {"beat": 1, "role": "poem", "text": "归去来兮，田园将芜胡不归？", "start": 0.0, "end": 4.5},
            {"beat": 1, "role": "poem", "text": "既自以心为形役，奚惆怅而独悲？", "start": 5.2, "end": 10.0},
            {"beat": 2, "role": "poem", "text": "悟已往之不谏，知来者之可追。", "start": 11.4, "end": 16.0},
            {"beat": 2, "role": "poem", "text": "实迷途其未远，觉今是而昨非。", "start": 16.6, "end": 21.2},
            {"beat": 3, "role": "poem", "text": "舟遥遥以轻飏，风飘飘而吹衣。", "start": 22.6, "end": 27.0},
            {"beat": 3, "role": "poem", "text": "问征夫以前路，恨晨光之熹微。", "start": 27.6, "end": 32.0},
        ]
        manifest = {
            "title": "东晋·陶渊明《归去来兮辞》",
            "voice_dur_s": 32.0,
            "voice_offset_s": 3.5,
            "full_poem_finale": card,
            "shots": [{"seam_rgb": [224, 228, 224]} for _ in range(4)],
            "verse_overlays": [
                {
                    "beat": 1,
                    "side": "right",
                    "title": "归去来兮辞",
                    "author": "东晋·陶渊明",
                    "seal": "渊明",
                    "columns": ["归去来兮", "田园将芜胡不归", "既自以心为形役", "奚惆怅而独悲"],
                    "accents": ["心为形役"],
                    "translation": [
                        "回去吧！田园快荒芜了，为什么还不归去？",
                        "既然让心志被形体役使，何必独自惆怅悲伤？",
                    ],
                },
                {
                    "beat": 2,
                    "side": "left",
                    "dark_theme": True,
                    "translation_layout": "side_vertical",
                    "columns": ["悟已往之不谏", "知来者之可追", "实迷途其未远", "觉今是而昨非"],
                    "translation": [
                        {"text": "明白过去的事已无法挽回，未来尚且来得及追赶。", "seg_index": 0},
                        {"text": "误入歧途其实还不算太远，如今才觉悟过去错了。", "seg_index": 1},
                    ],
                },
                {
                    "beat": 3,
                    "side": "right",
                    "columns": ["舟遥遥以轻飏", "风飘飘而吹衣", "问征夫以前路", "恨晨光之熹微"],
                    "translation": [
                        "小船轻轻摇荡在水面上，微风拂动着身上衣襟。",
                        "趁着晨色还没大亮，先向过路的行人打听前路。",
                        "心里盼着早点回到家门，只嫌黎明前的光还太暗。",
                        "归意越急脚步越轻，远远已经望见屋檐和树影。",
                    ],
                },
            ],
        }
        beat_ranges = [(0.0, 14.2), (14.2, 25.4), (25.4, 36.05)]
        shot_cuts = [14.2, 25.4, 36.05, 42.85]
        fonts = repo / "shared/assets/fonts"

        with TemporaryDirectory() as tmp:
            project = Path(tmp)
            write_hyperframes_project(manifest, voice_segs, beat_ranges, shot_cuts, 42.85, 36.05, project)
            overlay_path = project / "compositions/poetry-overlays.html"
            overlay_html = overlay_path.read_text(encoding="utf-8")

            # Locked translation CSS roles are emitted without mutating finale template digest.
            self.assertIn(translation_type_css(), overlay_html)
            self.assertEqual(exported_type_issues(project), [])
            self.assertEqual(exported_caption_issues(project), [])

            receipt = {
                "status": "verified",
                "technical": {"size": [1920, 1080]},
                "orders": {"recitation": ["end"]},
                "visual": {"finale_template_sha256": {"end": template_digest(card, (1920, 1080), fonts)}},
            }
            put(project / "qa/preprocess/handoff.json", receipt)
            check_handoff_finale({"shots": [{"keyframe": "end"}]}, project, card, fonts)

            # Verify payload fields: exact couplet sync, vertical layout, and >65 char rolling window.
            m = re.search(r"const overlays = (\[.*?\]);", overlay_html)
            self.assertIsNotNone(m)
            emitted = json.loads(m.group(1))
            self.assertEqual(emitted[0]["translation_layout"], "side_horizontal")
            self.assertFalse(emitted[0]["translation_rolling_window"])
            self.assertEqual([c["start"] for c in emitted[0]["translation_clauses"]], [3.68, 8.88])
            self.assertEqual(emitted[1]["translation_layout"], "side_vertical")
            self.assertEqual([c["start"] for c in emitted[1]["translation_clauses"]], [15.08, 20.28])
            self.assertTrue(emitted[2]["translation_rolling_window"])
            self.assertEqual(len(emitted[2]["translation_clauses"]), 4)

            # CLI font and caption gates both pass cleanly.
            check_cli = repo / "poetry-video-production/scripts/check_consistency.py"
            for sub in ("fonts", "captions"):
                res = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(check_cli), sub, str(project)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

            # Tampering with .trans-p size must be caught by exported_type_issues.
            overlay_path.write_text(overlay_html.replace("font-size: 32px;", "font-size: 20px;", 1), encoding="utf-8")
            self.assertIn("channel_type_role", [issue["type"] for issue in exported_type_issues(project)])

        # Guardrails on invalid translation manifest inputs.
        for bad_overlay in (
            {"beat": 1, "translation_layout": "below_original", "translation": ["测试"]},
            {"beat": 1, "translation_font_size": 22, "translation": ["测试"]},
            {"beat": 1, "pin_only": True, "translation": ["赏析固定句不带译文"]},
            {"beat": 1, "translation": ["混入<长|ZHANG3>多音字标签"]},
            {"beat": 1, "translation": [{"text": "有效文本", "seg_index": -1}]},
        ):
            with self.subTest(bad_overlay=bad_overlay):
                with self.assertRaises(ValueError):
                    check_type_overrides(card, [bad_overlay])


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
        documents = sorted(p for p in repo.rglob("*.md") if ".git" not in p.parts)
        for document in documents:
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", document.read_text(encoding="utf-8")):
                if "://" in target or target.startswith("mailto:"):
                    continue
                with self.subTest(document=str(document.relative_to(repo)), target=target):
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

    def test_overview_layout_max_two_images_per_row(self):
        scripts_dir = str(CLI.parent)
        shared_dir = str(CLI.parents[2] / "shared/scripts")
        prod_dir = str(CLI.parents[2] / "poetry-video-production/scripts")
        for p in (scripts_dir, shared_dir, prod_dir):
            if p not in sys.path:
                sys.path.insert(0, p)
        import frame_review

        self.assertEqual(frame_review.OVERVIEW_MAX_IMAGES_PER_ROW, 2)
        with TemporaryDirectory() as tmp:
            ep = Path(tmp)
            shots = {}
            orders = {"recitation": [], "appreciation": []}
            for i in range(4):
                k = f"s{i:02d}"
                shots[k] = {"storyboard": {"title": f"镜{i + 1}"}}
                (ep / "frames" / k).mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (64, 36), "navy").save(ep / "frames" / k / "first.png")
                Image.new("RGB", (64, 36), "teal").save(ep / "frames" / k / "last.png")
                if i < 3:
                    orders["recitation"].append({"key": k})
                orders["appreciation"].append({"key": k})
            target = ep / "分镜总览.jpg"
            project = {"title": "测试诗", "author": "测试"}
            frame_review.make_overview(target, project, shots, orders, CLI.parents[1])
            with Image.open(target) as im:
                # 1 shot per row = strictly 2 images per row (first | last) at 640x360
                self.assertEqual(im.width, 2 * 32 + 2 * 640 + 12)
                expected_h = 32 + 64 + (64 + 3 * (360 + 38 + 20)) + (64 + 4 * (360 + 38 + 20)) + 32
                self.assertEqual(im.height, expected_h)
            with self.assertRaises(ValueError):
                frame_review.make_overview(target, project, shots, orders, CLI.parents[1], max_images_per_row=4)
            # Stress-check JPEG height cap on an ultra-long 180-row episode (still 2 images per row)
            long_orders = {
                "recitation": [{"key": "s00"} for _ in range(70)],
                "appreciation": [{"key": "s00"} for _ in range(110)],
            }
            frame_review.make_overview(target, project, shots, long_orders, CLI.parents[1])
            with Image.open(target) as im:
                self.assertLessEqual(im.height, frame_review.OVERVIEW_MAX_HEIGHT)
                self.assertLess(im.width, 2 * 32 + 2 * 640 + 12)


