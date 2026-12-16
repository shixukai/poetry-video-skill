"""Tests for stylized 3D character anti-realism guards, char_style_anchor planning, and LTX-2.3 anti-pulldown graph options."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "poetry-video-production" / "scripts"
CHECK_CLI = SCRIPTS / "check_consistency.py"
GEN_KF_CLI = SCRIPTS / "gen_qwen21_keyframes.py"

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "shared/scripts"))
from acting_plan import acting_design_issues, edition_shot_keys  # noqa: E402
import continuity as cont  # noqa: E402
import gen_ltx2_i2v as ltx  # noqa: E402


class StyleAndMotionGuardTests(unittest.TestCase):
    def test_template_opens_on_a_character_in_the_referenced_set(self):
        assets = REPO / "shared" / "assets"
        spec, bible, _ = cont.load_spec_and_bible(
            assets / "keyframes-spec-template.json", assets / "continuity-bible-template.json"
        )
        manifest = json.loads((assets / "episode-template.json").read_text(encoding="utf-8"))
        play_order = [shot["keyframe"] for shot in manifest["shots"]]
        shots = {shot["key"]: shot for shot in spec["shots"]}
        self.assertEqual([issue for key in play_order[:-1] for issue in acting_design_issues(shots[key])], [])
        self.assertFalse(any(cont.action_state_issues([shots[key] for key in play_order])))
        self.assertNotIn("cut_reason", manifest["shots"][0])
        self.assertTrue(all(row.get("cut_reason") for row in manifest["shots"][1:]))
        for key in play_order[:-1]:
            self.assertTrue(shots[key]["storyboard"]["camera"])
        opening = shots[play_order[0]]
        self.assertTrue(cont.shot_characters(opening, bible))
        self.assertFalse(opening.get("reference_only"))
        self.assertIn(opening.get("opening_hook_type"), ("visual_awe", "suspense", "both"))
        self.assertTrue(str((opening.get("storyboard") or {}).get("opening_hook") or "").strip())
        lint_issues = cont.lint(spec, bible, check_files=False)["issues"]
        self.assertFalse(any(issue.startswith(opening["key"]) for issue in lint_issues), lint_issues)
        set_reference = shots[cont.scene_master_key(opening, bible)]
        self.assertTrue(set_reference["reference_only"])
        self.assertFalse(cont.shot_characters(set_reference, bible))
        self.assertNotIn(set_reference["key"], play_order)

    def test_selected_costumes_use_their_own_sheet_in_group_shots(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            bible_path = root / "bible.json"
            bible = {
                "characters": {
                    "officer": {"sheet": "home.jpg", "lock": "Square jaw and short grey beard",
                                "states": {"muster": {"sheet": "muster.jpg", "text": "Dark laced armor"}}},
                    "messenger": {"sheet": "courier.jpg", "lock": "Slender face and straight brows",
                                  "states": {"wet": "Wet travelling coat"}},
                },
                "scenes": {"field": {"master": "wide"}},
            }
            shot = {"key": "wide", "scene": "field", "use_char": True, "characters": ["officer", "messenger"],
                    "char_state": {"officer": "muster", "messenger": "wet"}}
            for name in ("style.jpg", "home.jpg", "courier.jpg"):
                (root / name).touch()
            refs = cont.shot_reference_plan(shot, bible, bible_path, style_anchor=root / "style.jpg",
                                            spec_char_sheet=None, keyframes_dir=root)
            self.assertEqual([p.name for p, _ in refs], ["style.jpg", "muster.jpg", "courier.jpg"])
            self.assertIn("Dark laced armor", cont.continuity_clause(shot, bible))
            spec = {"style_anchor": "style.jpg", "shots": [shot]}
            report = cont.lint(spec, bible, bible_path=bible_path, check_files=True)
            self.assertFalse(report["files"]["char_sheet:officer:muster"])
            (root / "muster.jpg").touch()
            self.assertTrue(cont.lint(spec, bible, bible_path=bible_path, check_files=True)
                            ["files"]["char_sheet:officer:muster"])
            self.assertEqual(cont.character_sheet_for("officer", bible, bible_path, None), root / "home.jpg")

    def test_character_style_issues_accepts_stylized_and_blocks_realism(self):
        clean = (
            "Pixar-grade stylized 3D animated feature film character turnaround sheet of a 35-year-old "
            "Song scholar with 6.2-head animated proportions, simplified smooth facial planes, softly "
            "enlarged expressive animated eyes, sculpted stylized beard tufts, and matte porcelain-clay skin."
        )
        self.assertEqual(cont.character_style_issues("clean", clean), [])

        bad_samples = [
            "photorealistic Song warrior with strong jaw",
            "Unreal Engine 5 MetaHuman character portrait",
            "NOT live-action photography, stylized 3D render",
            "detailed skin pores and realistic beard strands",
            "8-head proportions in semi-realistic wuxia game CG",
            "写实古装游戏CG人物特写",
            "扫描人脸，根根分明的发丝",
            "PBR skin with strand-by-strand beard",
            "国风CG人物，细碎胡茬和写实肌理",
            "hemp robe with real cloth folds and 7.0-head proportions",
            "individual beard strands rendered in Octane Render",
        ]
        for sample in bad_samples:
            issues = cont.character_style_issues("bad", sample)
            self.assertTrue(issues, f"Expected realism trigger to fail: {sample!r}")

    def test_eerie_imagery_issues_blocks_eerie_and_allows_poetic_night_and_melancholy(self):
        clean_samples = [
            "Clear moonlit indigo mist over a quiet stone bridge, warm amber boat lantern glowing softly, tranquil autumn river.",
            "Soft overcast silver-jade rain on a secluded bamboo grove, calm dark-indigo scholar robe and warm matte skin.",
            "Elongated narrow skull silhouette and jaw structure, warm matte porcelain-clay skin, frost-streaked charcoal hair.",
            "阴雨绵绵的江南幽谷，树阴下青苔石径清晰可见，孤舟停泊在清冷月色中，远山薄雾透着微光。",
            "独坐幽篁里，银白清辉映照苍松与一盏温润孤灯，十年生死两茫茫的怀念化作静谧松岗。",
        ]
        for sample in clean_samples:
            with self.subTest(clean=sample):
                self.assertEqual(cont.eerie_imagery_issues("clean", sample), [])

        bad_samples = [
            "阴森的古宅走廊，墙角泛着幽绿冷光",
            "惨白的月光下鬼火飘荡，林间阴风阵阵",
            "恐怖氛围，枯骨与骷髅散落在死黑虚空中",
            "诡异的惨绿雾气里浮现一张死气沉沉的脸",
            "eerie moonlit forest with creepy mist",
            "NOT eerie, not horror lighting, no ghosts in the courtyard",
            "sickly green glow and corpse-pale skin with hollow eye sockets",
            "sinister haunted graveyard with skeletal trees and bleached bones",
            "human skull resting beneath ominous dark fantasy clouds",
        ]
        for sample in bad_samples:
            with self.subTest(bad=sample):
                issues = cont.eerie_imagery_issues("bad", sample)
                self.assertTrue(issues, f"Expected eerie imagery trigger to fail: {sample!r}")
                self.assertIn("eerie/horror imagery trigger", issues[0])

    def test_eye_style_issues_enforces_round_eyes_and_blocks_shifty_eyes(self):
        self.assertIn("large open clearly rounded expressive animated eyes", cont.CHAR_STYLE_PREFIX)
        clean_samples = [
            "Lean 44-year-old scholar with narrow jaw, gentle downward-slanted brows, large open clearly rounded animated eyes with centered dark luminous irises and frank warm gaze.",
            "Graceful Song lady in narrow-sleeved silk beizi with luminous almond eyes and willow-leaf brows.",
            "圆润大眼，眉宇舒展，目光坦荡温润，细眉衬托瓜子脸。",
        ]
        for sample in clean_samples:
            with self.subTest(clean=sample):
                self.assertEqual(cont.eye_style_issues("clean", sample), [])

        bad_samples = [
            "贼眉鼠眼的书生斜眼偷瞄着门口",
            "眯眯眼配三角眼和狡黠微笑",
            "吊梢眼细长眸，带着一丝奸笑",
            "Middle-aged scholar with narrow eyes and a sly smirk",
            "beady eyes with a shifty sideways glance and cocked eyebrow",
            "squinting eyes and rat-eyed cunning smile",
            "phoenix-tilted eyes with a subtle side-eye look",
        ]
        for sample in bad_samples:
            with self.subTest(bad=sample):
                issues = cont.eye_style_issues("bad", sample)
                self.assertTrue(issues, f"Expected shifty-eye trigger to fail: {sample!r}")
                self.assertIn("贼眉鼠眼", issues[0])

    def test_blank_paper_issues_and_diegetic_ink_cue_injection(self):
        clean_samples = [
            "Warm ivory handmade Xuan paper folded in thirds with subtle fiber grain and vertical columns of refined dark-ink Chinese brush handwriting.",
            "书案上摊开一页微黄宣纸，乌丝栏内写满竖排小楷墨迹，墨色浓淡自然。",
            "银白月光照在暗纹云卷织锦袖口上，画面右侧留白透气。",
        ]
        for sample in clean_samples:
            with self.subTest(clean=sample):
                self.assertEqual(cont.blank_paper_issues("clean", sample), [])

        bad_samples = [
            "书生手里捧着一张白纸低头细看",
            "桌案上摊开空白信纸和毛笔",
            "手中展开一册无字书页",
            "scholar reading a blank white letter by candlelight",
            "unwritten scroll unrolled across the timber desk",
            "plain white sheet of paper held in both hands",
        ]
        for sample in bad_samples:
            with self.subTest(bad=sample):
                issues = cont.blank_paper_issues("bad", sample)
                self.assertTrue(issues, f"Expected blank-paper trigger to fail: {sample!r}")
                self.assertIn("纸张/信件不得是白纸", issues[0])

        self.assertTrue(cont.needs_diegetic_ink_cue("the scholar unfolds a family letter on the desk"))
        self.assertTrue(cont.needs_diegetic_ink_cue("书生在灯下展开一封家书"))
        self.assertFalse(cont.needs_diegetic_ink_cue("brocade collar with woven cloud scrolls and jade pendant"))
        self.assertFalse(cont.needs_diegetic_ink_cue("a sealed envelope resting beside the tea cup"))

        bible = {
            "characters": {},
            "items": {
                "letter": {
                    "kind": "prop",
                    "lock": "warm ivory folded letter paper with faint vermilion ruled borders and vertical dark-ink handwriting",
                }
            },
            "scenes": {
                "study": {
                    "lock": "warm timber scholar study table beside a latticed window facing misty bamboo",
                    "time_of_day": "evening",
                    "weather": "light rain",
                    "light": "warm amber oil lamp glow",
                }
            },
        }
        shot = {"key": "s01", "scene": "study", "use_char": False, "items": ["letter"], "framing": "close-up", "action": "lamp light falls across the unfolded letter"}
        prompt = cont.compose_keyframe_prompt(shot, bible, ["style anchor"])
        self.assertIn(cont.DIEGETIC_PAPER_INK_CUE, prompt)
        self.assertIn("parallel to the book spine", prompt)
        self.assertIn("in-world reader's", prompt)
        # LTX negative prompt blocks floating UI overlays without wiping diegetic Chinese brushwork off physical letters.
        self.assertNotIn("chinese characters", ltx.DEFAULT_NEGATIVE.lower())
        self.assertIn("floating subtitle overlay", ltx.DEFAULT_NEGATIVE.lower())

    def test_character_prompt_rejects_painting_the_face_flat(self):
        for direction in ("用三四块漂亮的矿物颜料塑出一个头", "五官用硬边色块拼出", "flat vector portrait"):
            with self.subTest(direction=direction):
                prompt = cont.animated_character_prompt(direction)
                self.assertTrue(cont.character_style_issues("cast", prompt, character=True))
        palette = cont.animated_character_prompt("屏风用矿物颜料画出花纹，光线顺着颊面转过去")
        self.assertEqual(cont.character_style_issues("cast", palette, character=True), [])

    def test_compose_keyframe_prompt_separates_character_and_scenic_prefix(self):
        bible = {
            "characters": {
                "poet": {
                    "label": "Song poet",
                    "lock": "35-year-old Song scholar in deep slate-navy robe with charcoal fujin cap and soft cloth boots",
                }
            },
            "items": {},
            "scenes": {
                "canal": {
                    "lock": "arched stone canal bridge lined with warm silk lanterns and misty willow trees",
                    "time_of_day": "Lantern Festival night",
                    "weather": "clear cool mist",
                    "light": "warm amber lantern glow under cool moonlight",
                }
            },
        }
        scenic = {"key": "s01", "scene": "canal", "use_char": False, "framing": "wide shot", "action": "mist drifts slowly"}
        char_shot = {"key": "s02", "scene": "canal", "use_char": True, "framing": "medium close-up", "action": "poet pauses"}

        scenic_prompt = cont.compose_keyframe_prompt(scenic, bible, ["style anchor"])
        char_prompt = cont.compose_keyframe_prompt(char_shot, bible, ["style anchor", "char sheet"])

        self.assertNotIn("character sculpting", scenic_prompt)
        self.assertIn("hair grouped into broad sculpted masses", char_prompt)
        self.assertIn("stylized 5.5-6.4 head animated proportions", char_prompt)
        custom = cont.compose_keyframe_prompt({**char_shot, "prompt": "The poet raises a cup."}, bible, [])
        self.assertIn("The poet raises a cup", custom)
        self.assertIn(cont.CHAR_STYLE_PREFIX, custom)
        self.assertEqual(cont.character_style_issues("custom", custom, character=True), [])

    def test_continuity_lint_catches_realism_triggers_and_checks_char_style_anchor(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            anchor = root / "style_anchor.jpg"
            c_anchor = root / "char_style_anchor.jpg"
            c_sheet = root / "char_sheet.jpg"
            for p in (anchor, c_anchor, c_sheet):
                p.write_bytes(b"jpg")

            bible = {
                "characters": {
                    "poet": {
                        "label": "Song poet",
                        "lock": "35-year-old Song scholar with realistic skin pores and dark robe with cloth boots",
                    }
                },
                "items": {},
                "scenes": {
                    "canal": {
                        "lock": "misty stone canal bridge lined with glowing silk lanterns at twilight",
                        "time_of_day": "night",
                        "weather": "light mist",
                        "light": "warm lantern glow",
                    }
                },
            }
            bible_p = root / "bible.json"
            bible_p.write_text(json.dumps(bible), encoding="utf-8")
            spec = {
                "style_anchor": str(anchor),
                "char_style_anchor": str(c_anchor),
                "char_sheet": str(c_sheet),
                "continuity_bible": "bible.json",
                "out_dir": str(root / "kf"),
                "shots": [
                    {"key": "s01", "scene": "canal", "use_char": True, "framing": "medium shot", "action": "poet looks across water"}
                ],
            }
            rep = cont.lint(spec, bible, bible_path=bible_p, check_files=True)
            self.assertEqual(rep["status"], "failed")
            self.assertTrue(any("realistic skin" in x for x in rep["issues"]))
            self.assertTrue(rep["files"]["char_style_anchor"])

    def test_style_prompt_cli(self):
        with TemporaryDirectory() as td:
            good_p = Path(td) / "good.txt"
            bad_p = Path(td) / "bad.txt"
            good_p.write_text("Pixar-grade stylized 3D animated character with matte porcelain-clay skin", encoding="utf-8")
            bad_p.write_text("UE5 MetaHuman hyperrealistic poet portrait", encoding="utf-8")

            r_ok = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt", str(good_p)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
            self.assertEqual(json.loads(r_ok.stdout)["status"], "passed")

            r_bad = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt", str(bad_p)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_bad.returncode, 1)
            self.assertEqual(json.loads(r_bad.stdout)["status"], "failed")

            for prompt, expected in [("国风、唐装、电影感，烛光打在铜杯上", 1),
                                     ("眉眼舒展，发须成组，脸颊用两块柔和的哑光明暗表现。", 0)]:
                good_p.write_text(prompt, encoding="utf-8")
                proc = subprocess.run([sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt",
                                       "--character", str(good_p)], capture_output=True, encoding="utf-8")
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)

            for eerie_prompt in ("阴森诡异的月夜枯林，地面浮着幽绿鬼火", "eerie haunted pavilion with sickly green mist"):
                bad_p.write_text(eerie_prompt, encoding="utf-8")
                r_eerie = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt", str(bad_p)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(r_eerie.returncode, 1, r_eerie.stdout + r_eerie.stderr)
                payload = json.loads(r_eerie.stdout)
                self.assertEqual(payload["status"], "failed")
                self.assertTrue(any("eerie/horror imagery trigger" in x for x in payload["issues"]), payload)

            for shifty_prompt in ("贼眉鼠眼的儒生眯眯眼斜睨着门外", "scholar portrait with beady squinting eyes and sly smirk"):
                bad_p.write_text(shifty_prompt, encoding="utf-8")
                r_eye = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt", str(bad_p)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(r_eye.returncode, 1, r_eye.stdout + r_eye.stderr)
                payload = json.loads(r_eye.stdout)
                self.assertEqual(payload["status"], "failed")
                self.assertTrue(any("贼眉鼠眼" in x for x in payload["issues"]), payload)

            for blank_prompt in ("书生捧着空白信纸读信", "close-up of a blank white letter on a wooden desk"):
                bad_p.write_text(blank_prompt, encoding="utf-8")
                r_blank = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(CHECK_CLI), "style-prompt", str(bad_p)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(r_blank.returncode, 1, r_blank.stdout + r_blank.stderr)
                payload = json.loads(r_blank.stdout)
                self.assertEqual(payload["status"], "failed")
                self.assertTrue(any("纸张/信件不得是白纸" in x for x in payload["issues"]), payload)

    def test_gen_qwen21_char_style_anchor_dry_run_and_realism_block(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            anchor = root / "style_anchor.jpg"
            c_anchor = root / "char_style_anchor.jpg"
            anchor.write_bytes(b"jpg")
            c_anchor.write_bytes(b"jpg")

            spec_ok = {
                "style_anchor": str(anchor),
                "char_style_anchor": str(c_anchor),
                "out_dir": str(root / "char_sheet"),
                "shots": [{
                    "key": "char_sheet_poet",
                    "continuity": False,
                    "use_char": False,
                    "use_char_style_anchor": True,
                    "seed": 42,
                    "prompt": "Stylized 3D animated turnaround sheet with 6.2-head proportions and matte porcelain-clay skin",
                }],
            }
            sp_ok = root / "spec_ok.json"
            sp_ok.write_text(json.dumps(spec_ok), encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(GEN_KF_CLI), "--spec", str(sp_ok), "--dry-run"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            payload = json.loads(r.stdout)
            self.assertEqual(len(payload["refs"]), 2)
            self.assertIn("char_style_anchor.jpg", payload["refs"][0])
            self.assertIn("style_anchor.jpg", payload["refs"][1])
            self.assertIn("image_1 is the channel's stylized 3D animated character sculpting benchmark", payload["prompt"])

            spec_bad = json.loads(json.dumps(spec_ok))
            spec_bad["shots"][0]["prompt"] = "Photorealistic live-action human actor turnaround sheet"
            sp_bad = root / "spec_bad.json"
            sp_bad.write_text(json.dumps(spec_bad), encoding="utf-8")
            r_bad = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(GEN_KF_CLI), "--spec", str(sp_bad), "--dry-run"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertIn("realism/game-CG trigger", r_bad.stderr)

            spec_eerie = json.loads(json.dumps(spec_ok))
            spec_eerie["shots"][0]["prompt"] = (
                "Stylized 3D animated turnaround sheet with 6.2-head proportions, matte porcelain-clay skin, and eerie ghostly mist"
            )
            sp_eerie = root / "spec_eerie.json"
            sp_eerie.write_text(json.dumps(spec_eerie), encoding="utf-8")
            r_eerie = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(GEN_KF_CLI), "--spec", str(sp_eerie), "--dry-run"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_eerie.returncode, 0)
            self.assertIn("eerie/horror imagery trigger", r_eerie.stderr)

    def test_ltx2_i2v_graph_cond_fps_and_sampler_options(self):
        models = {
            "ckpt": "ltx-2.3-22b-distilled-1.1.safetensors",
            "text_encoder": "gemma_3_12B_it_fp8_scaled.safetensors",
            "upscaler": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
        }
        g_default = ltx.build_ltx2_i2v_graph(models, "img.jpg", "gentle drift", length=241, fps=30.0)
        self.assertEqual(g_default["5"]["inputs"]["frame_rate"], 30.0)
        self.assertEqual(g_default["8"]["inputs"]["frame_rate"], 30.0)
        self.assertEqual(g_default["18"]["inputs"]["fps"], 30.0)
        self.assertEqual(g_default["11"]["inputs"]["sampler_name"], "euler")
        neg = g_default["4"]["inputs"]["text"].lower()
        self.assertIn("camera shake", neg)
        self.assertIn("texture boiling", neg)
        self.assertNotIn("3d cgi", neg)

        g_antipulldown = ltx.build_ltx2_i2v_graph(
            models, "img.jpg", "gentle drift", length=297, fps=30.0, cond_fps=25.0, sampler_name="euler_ancestral"
        )
        self.assertEqual(g_antipulldown["5"]["inputs"]["frame_rate"], 25.0)
        self.assertEqual(g_antipulldown["8"]["inputs"]["frame_rate"], 25.0)
        self.assertEqual(g_antipulldown["18"]["inputs"]["fps"], 30.0)
        self.assertEqual(g_antipulldown["11"]["inputs"]["sampler_name"], "euler_ancestral")
        self.assertGreaterEqual(g_antipulldown["16"]["inputs"]["temporal_size"], 297)

    def test_motion_gate_rejects_real_judder_hitch_shake_and_boiling_without_foreground_false_positives(self):
        import check_consistency as cc

        lim = cc._motion_limits({})
        # 1. Static-wall I-B-B-B-P 6 Hz codec cadence (full prom > 10, active moving pixels smooth < 10) -> PASS
        flow_codec_cadence = {
            "fps": 24.0,
            "judder_hz": 6.0,
            "judder_prominence": 12.2,
            "active_judder_hz": 6.0,
            "active_judder_prominence": 7.1,
            "cadence_amp": 0.26,
            "dup_frame_ratio": 0.01,
            "max_twos_run": 2,
            "max_hitch_px": 0.01,
            "shake_rms_px": 0.02,
            "bg_wobble_rms_px": 0.07,
            "wobble_rms_px": 0.4,
        }
        issues, warns = cc.evaluate_motion(flow_codec_cadence, lim, 24.0)
        self.assertEqual(issues, [])
        self.assertEqual(warns, [])

        # 2. Clean locked tripod with 1 foreground moving hand (high 9-tile RMS wobble, tiny bg_wobble) -> PASS + warn
        clean_hand_move = {**flow_codec_cadence, "fps": 30.0, "shake_rms_px": 0.05, "bg_wobble_rms_px": 0.07, "wobble_rms_px": 3.60}
        issues_fg, warns_fg = cc.evaluate_motion(clean_hand_move, lim, 30.0)
        self.assertEqual(issues_fg, [])
        self.assertTrue(any("local_wobble" in x for x in warns_fg))

        # 3. True 24->30 frame-blending judder (BOTH full and active pixels beat > 10) -> FAIL
        real_blend_judder = {
            **flow_codec_cadence,
            "fps": 30.0,
            "judder_prominence": 14.25,
            "active_judder_prominence": 20.12,
        }
        issues_j, _ = cc.evaluate_motion(real_blend_judder, lim, 30.0)
        self.assertTrue(any("periodic_judder" in x for x in issues_j))

        # 4. True global camera hitch (> 0.75 px) -> FAIL
        real_hitch = {**flow_codec_cadence, "max_hitch_px": 1.2, "hitch_frame": 50}
        issues_h, _ = cc.evaluate_motion(real_hitch, lim, 24.0)
        self.assertTrue(any("velocity_hitch" in x for x in issues_h))

        # 5. Severe static-shot camera shake (> 0.60 px) -> FAIL by default, WARN with allow_camera_shake=True
        severe_shake = {**flow_codec_cadence, "fps": 30.0, "shake_rms_px": 0.86}
        issues_s, _ = cc.evaluate_motion(severe_shake, lim, 30.0)
        self.assertTrue(any("global_shake" in x for x in issues_s))
        issues_s_ok, warns_s_ok = cc.evaluate_motion(severe_shake, lim, 30.0, allow_camera_shake=True)
        self.assertEqual(issues_s_ok, [])
        self.assertTrue(any("global_shake" in x for x in warns_s_ok))

        # 6. Moderate handheld micro-shake (0.35 < shake <= 0.60) -> WARN
        mild_shake = {**flow_codec_cadence, "fps": 30.0, "shake_rms_px": 0.42}
        issues_ms, warns_ms = cc.evaluate_motion(mild_shake, lim, 30.0)
        self.assertEqual(issues_ms, [])
        self.assertTrue(any("global_shake" in x for x in warns_ms))

        # 7. Severe scene-wide background boiling (bg_wobble > 1.20 px) -> FAIL by default
        boiling = {**flow_codec_cadence, "fps": 30.0, "bg_wobble_rms_px": 2.63, "wobble_rms_px": 3.91}
        issues_b, _ = cc.evaluate_motion(boiling, lim, 30.0)
        self.assertTrue(any("background_boiling" in x for x in issues_b))

        # 8. Half-rate twos failure reports the expected master fps (24fps, not hardcoded 30fps)
        twos_24 = {**flow_codec_cadence, "fps": 24.0, "max_twos_run": 12, "twos_frame": 30}
        issues_t, _ = cc.evaluate_motion(twos_24, lim, 24.0)
        self.assertTrue(any("24fps" in x and "30fps" not in x for x in issues_t))

    def test_female_anchor_in_qwen_plan_and_subfolder_bible_lint(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / "refs").mkdir()
            (root / "continuity").mkdir()
            for name in ("style_anchor.jpg", "char_style_anchor.jpg", "char_style_anchor_female.jpg", "female_sheet.jpg"):
                (root / "refs" / name).write_bytes(b"jpg")
            bible = {
                "characters": {
                    "lady": {
                        "label": "Tang lady",
                        "gender": "female",
                        "sheet": "../refs/female_sheet.jpg",
                        "lock": "Young Tang woman with rounded cheeks, expressive animated eyes, and matte porcelain skin.",
                    }
                },
                "items": {},
                "scenes": {
                    "pavilion": {
                        "lock": "Timber waterside pavilion framed by misty willow branches over a calm pond.",
                        "time_of_day": "dawn",
                        "weather": "light mist",
                        "light": "soft pale morning glow",
                        "master": "s01",
                    }
                },
            }
            bible_p = root / "continuity" / "bible.json"
            bible_p.write_text(json.dumps(bible), encoding="utf-8")
            spec = {
                "style_anchor": "refs/style_anchor.jpg",
                "char_style_anchor": "refs/char_style_anchor.jpg",
                "char_style_anchor_female": "refs/char_style_anchor_female.jpg",
                "continuity_bible": "continuity/bible.json",
                "out_dir": "keyframes",
                "shots": [
                    {
                        "key": "boot_lady",
                        "continuity": False,
                        "use_char": False,
                        "use_char_style_anchor": True,
                        "gender": "female",
                        "prompt": "Stylized 3D animated female turnaround with simplified facial planes and warm matte skin.",
                    },
                    {
                        "key": "s01",
                        "scene": "pavilion",
                        "use_char": True,
                        "characters": ["lady"],
                        "framing": "medium shot",
                        "acting_span": "deliberate_hold",
                        "camera_move": "locked_still",
                        "endpoint_delta_type": "deliberate_hold",
                        "action": "she pauses by the railing",
                    },
                ],
            }
            spec_p = root / "spec.json"
            spec_p.write_text(json.dumps(spec), encoding="utf-8")
            rep = cont.lint(spec, bible, bible_path=bible_p, spec_path=spec_p, check_files=True)
            self.assertEqual(rep["status"], "passed", rep["issues"])
            self.assertTrue(rep["files"]["char_style_anchor_female"])

            r = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(GEN_KF_CLI), "--spec", str(spec_p), "--dry-run"],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("char_style_anchor_female.jpg", r.stdout)
            self.assertNotIn("image_1: " + str(root / "refs" / "char_style_anchor.jpg"), r.stdout)

    def test_single_source_brand_tokens_shared_by_preprocessing_and_production(self):
        tokens = json.loads((REPO / "shared/config/brand-tokens.json").read_text(encoding="utf-8"))
        ep_tmpl = json.loads((REPO / "shared/assets/episode-template.json").read_text(encoding="utf-8"))
        self.assertIn(ep_tmpl["fps"], tokens["video"]["supported_fps"])

        sys.path.insert(0, str(REPO / "shared/scripts"))
        sys.path.insert(0, str(REPO / "poetry-video-preprocessing/scripts"))
        import build_publish_covers as bpc  # noqa: E402
        import character_style as cs  # noqa: E402

        cc = tokens["character_consistency"]
        self.assertEqual(cs.MIN_CHAR_ANCHOR_WIDTH, cc["min_char_anchor_width_px"])
        self.assertEqual(cs.MIN_HEAD_TO_BODY_RATIO, cc["min_head_to_body_ratio"])
        self.assertEqual(cs.MAX_HEAD_TO_BODY_RATIO, cc["max_head_to_body_ratio"])
        self.assertIn("disney", bpc.BANNED_PUBLIC_BRANDS)
        self.assertIn("迪士尼", bpc.BANNED_PUBLIC_BRANDS)
        expected_brands = tuple(str(x).lower() for x in tokens["publish_kit"]["banned_public_studio_names"])
        self.assertEqual(bpc.BANNED_PUBLIC_BRANDS, expected_brands)
        # Anti-same-face guard: CHAR_STYLE_PREFIX must not force a single hardcoded face/ratio template onto every character.
        self.assertNotIn("rounded cheeks", cont.CHAR_STYLE_PREFIX.lower())
        self.assertNotIn("6.2-head", cont.CHAR_STYLE_PREFIX.lower())

    def test_video_gate_enforces_strict_true_peak_ceiling(self):
        import argparse
        import contextlib
        import io
        from unittest import mock
        import check_consistency as cc

        fake_probe = {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "codec_name": "h264", "pix_fmt": "yuv420p"},
                {"codec_type": "audio", "sample_rate": "48000", "channels": 2},
            ],
            "format": {"duration": "60.0"},
        }
        with TemporaryDirectory() as td:
            mp4 = Path(td) / "master.mp4"
            mp4.write_bytes(b"mp4")
            args = argparse.Namespace(video=str(mp4), fps=30)

            for tp, want_rc in ((-1.5, 0), (-1.4, 1)):
                buf = io.StringIO()
                with mock.patch.object(cc, "_run_json", return_value=fake_probe), \
                     mock.patch.object(cc, "_measure_lufs", return_value={"input_i": -15.5, "input_tp": tp, "input_lra": 6.0}), \
                     contextlib.redirect_stdout(buf):
                    rc = cc.cmd_video(args)
                rep = json.loads(buf.getvalue())
                self.assertEqual(rc, want_rc, rep)
                if want_rc == 0:
                    self.assertEqual(rep["status"], "passed")
                else:
                    self.assertEqual(rep["status"], "failed")
                    self.assertTrue(any("true_peak_high:-1.4 dBTP (max -1.5 dBTP)" in x for x in rep["issues"]), rep["issues"])

    def test_anti_thumbnail_production_frame_gates(self):
        from PIL import Image

        sys.path.insert(0, str(REPO / "shared/scripts"))
        from episode_standards import (
            HANDOFF_FORMAT,
            HANDOFF_RECEIPT,
            hash_file,
            preview_id,
            resolve_preprocess_shot_sources,
            validate_production_frame,
            verify_preprocess_frames,
        )

        with TemporaryDirectory() as td:
            pkg = Path(td) / "杜甫_春望"
            s01_first = pkg / "frames/s01/first.png"
            s01_last = pkg / "frames/s01/last.png"
            f01_lettered_first = pkg / "frames/f01/first.png"
            f01_lettered_last = pkg / "frames/f01/last.png"
            f01_plate_first = pkg / "refs/plates/f01/first.png"
            f01_plate_last = pkg / "refs/plates/f01/last.png"
            cover_a = pkg / "covers/cover_16x9_A_poetic.jpg"

            for p, rgb in (
                (s01_first, (42, 68, 84)),
                (s01_last, (48, 72, 88)),
                (f01_lettered_first, (210, 202, 188)),
                (f01_lettered_last, (212, 204, 190)),
                (f01_plate_first, (160, 172, 168)),
                (f01_plate_last, (162, 174, 170)),
            ):
                p.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (1920, 1080), rgb).save(p, format="PNG")

            cover_a.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1920, 1080), (90, 60, 50)).save(cover_a, format="JPEG", quality=92)

            files_sha = {
                "frames/s01/first.png": hash_file(s01_first),
                "frames/s01/last.png": hash_file(s01_last),
                "frames/f01/first.png": hash_file(f01_lettered_first),
                "frames/f01/last.png": hash_file(f01_lettered_last),
                "refs/plates/f01/first.png": hash_file(f01_plate_first),
                "refs/plates/f01/last.png": hash_file(f01_plate_last),
                "covers/cover_16x9_A_poetic.jpg": hash_file(cover_a),
            }
            record = {
                "format": HANDOFF_FORMAT,
                "status": "verified",
                "delivery_status": "delivered",
                "contents": "deliverables",
                "author": "杜甫",
                "title": "春望",
                "standard_name": "杜甫_春望",
                "technical": {"size": [1920, 1080]},
                "orders": {
                    "recitation": ["s01", "f01"],
                    "appreciation": ["s01", "f01"],
                },
                "visual": {
                    "finale_plates": {
                        "f01": {
                            "first": files_sha["refs/plates/f01/first.png"],
                            "last": files_sha["refs/plates/f01/last.png"],
                        }
                    }
                },
                "files_sha256": files_sha,
            }
            record["preview_id"] = preview_id(record, files_sha)
            handoff_path = pkg / HANDOFF_RECEIPT
            handoff_path.parent.mkdir(parents=True, exist_ok=True)
            handoff_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

            # 1. Valid native 1920x1080 PNGs and clean finale plates pass (auto-discovering handoff or explicit)
            res_s01 = validate_production_frame(s01_first)
            self.assertEqual(res_s01["matched_handoff_file"], "frames/s01/first.png")
            res_f01 = validate_production_frame(f01_plate_first)
            self.assertEqual(res_f01["matched_handoff_file"], "refs/plates/f01/first.png")
            srcs = resolve_preprocess_shot_sources(handoff_path, "f01", is_finale=True)
            self.assertEqual(srcs["first"]["rel"], "refs/plates/f01/first.png")

            # Staged byte-identical local copies pass preprocess-frames CLI
            staged = Path(td) / "staged_frames"
            staged.mkdir()
            (staged / "s01_first.png").write_bytes(s01_first.read_bytes())
            (staged / "f01_plate_first.png").write_bytes(f01_plate_first.read_bytes())
            manifest_p = Path(td) / "manifest.json"
            manifest_p.write_text(
                json.dumps({"shots": [{"keyframe": "s01", "beat": 1}, {"keyframe": "f01", "span": "finale"}]}),
                encoding="utf-8",
            )
            cli_ok = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(CHECK_CLI),
                    "preprocess-frames", str(staged),
                    "--preprocess-handoff", str(handoff_path),
                    "--manifest", str(manifest_p),
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(cli_ok.returncode, 0, cli_ok.stdout + cli_ok.stderr)

            # 2. Forbidden thumbnails, boards, covers, downscaled/re-encoded copies, and upscaled fake PNGs ALL fail
            synology_thumb = pkg / "frames/s01/@eaDir/first.png/SYNOPHOTO_THUMB_XL.jpg"
            synology_thumb.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1280, 720), (42, 68, 84)).save(synology_thumb, format="JPEG")

            overview_board = Path(td) / "分镜总览.jpg"
            Image.new("RGB", (2028, 1200), (29, 34, 38)).save(overview_board, format="JPEG")

            qa_board = Path(td) / "qa/preprocess/character-frames-01.jpg"
            qa_board.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1920, 1568), (32, 37, 42)).save(qa_board, format="JPEG")

            downscaled_png = Path(td) / "s01_half.png"
            Image.new("RGB", (960, 540), (42, 68, 84)).save(downscaled_png, format="PNG")

            reencoded_jpg = Path(td) / "s01_first.jpg"
            Image.new("RGB", (1920, 1080), (42, 68, 84)).save(reencoded_jpg, format="JPEG")

            upscaled_from_thumb = Path(td) / "s01_upscaled_from_320x180.png"
            tiny = Image.new("RGB", (320, 180), (43, 69, 85))
            tiny.resize((1920, 1080), Image.Resampling.LANCZOS).save(upscaled_from_thumb, format="PNG")

            for bad_path, kwargs in (
                (synology_thumb, {}),
                (overview_board, {}),
                (qa_board, {}),
                (downscaled_png, {}),
                (downscaled_png, {"handoff": handoff_path}),
                (reencoded_jpg, {"handoff": handoff_path}),
                (upscaled_from_thumb, {"handoff": handoff_path, "shot_key": "s01", "side": "first"}),
                (cover_a, {}),
                (f01_lettered_first, {"handoff": handoff_path, "shot_key": "f01", "is_finale": True}),
            ):
                with self.subTest(bad=str(bad_path), kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        validate_production_frame(bad_path, **kwargs)

            # 3. gen_ltx2_i2v.py hard-fails immediately when fed a thumbnail
            ltx_cli = SCRIPTS / "gen_ltx2_i2v.py"
            bad_ltx = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(ltx_cli),
                    "--image", str(downscaled_png),
                    "--prompt", "Static locked frame: soft spring breeze stirs grass blades.",
                    "--output", str(Path(td) / "out.mp4"),
                    "--print-prompt",
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(bad_ltx.returncode, 0)
            self.assertIn("缩略图", bad_ltx.stderr)

            # Dropping a thumbnail into staged_frames causes verify_preprocess_frames to fail
            (staged / "bad_thumb.png").write_bytes(upscaled_from_thumb.read_bytes())
            bad_rep = verify_preprocess_frames([staged], handoff_path, required_keys=["s01", "f01"])
            self.assertEqual(bad_rep["status"], "failed")
            self.assertTrue(any("缩略图" in x for x in bad_rep["issues"]), bad_rep["issues"])

    def test_publish_kit_warns_when_bilibili_copy_missing(self):
        import argparse
        import contextlib
        import hashlib
        import io
        from PIL import Image
        import check_consistency as cc

        sys.path.insert(0, str(REPO / "shared/scripts"))
        import episode_standards as es  # noqa: E402

        with TemporaryDirectory() as td:
            root = Path(td)
            pk = root / "publish_kit"
            pk.mkdir()
            covers = {
                "cover_a": ("cover_16x9_A_poetic.jpg", (1920, 1080)),
                "cover_b": ("cover_16x9_B_emotional.jpg", (1920, 1080)),
                "cover_4x3": ("cover_4x3_xiaohongshu.jpg", (1440, 1080)),
                "cover_vertical": ("cover_3x4_vertical.jpg", (1080, 1440)),
            }
            handoff_covers = {}
            for idx, (variant, (fname, size)) in enumerate(covers.items()):
                p = pk / fname
                Image.new("RGB", size, (30 + idx * 10, 50, 70)).save(p, format="JPEG")
                handoff_covers[variant] = {
                    "file": fname,
                    "character": "poet",
                    "person_visible": True,
                    "observation": "Poet visible right of center",
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                }
            record = {
                "format": es.COVER_HANDOFF_FORMAT,
                "status": "confirmed",
                "author": "叶绍翁",
                "title": "游园不值",
                "standard_name": "叶绍翁_游园不值",
                "visual": {"covers": handoff_covers},
            }
            record["preview_id"] = es.cover_preview_id(record)
            handoff = root / "cover_handoff.json"
            handoff.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
            copy_md = pk / "publish_copy.md"
            base_copy = "## 抖音 / 西瓜视频 / 今日头条\n00:00 开场\n置顶评论：欢迎留言\n\n## 小红书\n简短文案\n"
            copy_md.write_text(base_copy, encoding="utf-8")

            args = argparse.Namespace(publish_kit_dir=str(pk), preprocess_handoff=handoff, master_height=1080)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cc.cmd_publish_kit(args)
            rep = json.loads(buf.getvalue())
            self.assertEqual(rc, 0, rep)
            self.assertTrue(any("Bilibili" in w for w in rep["warnings"]), rep["warnings"])

            copy_md.write_text(base_copy + "\n## Bilibili\n赏析版与朗诵版\n", encoding="utf-8")
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc2 = cc.cmd_publish_kit(args)
            rep2 = json.loads(buf2.getvalue())
            self.assertEqual(rc2, 0, rep2)
            self.assertFalse(any("Bilibili" in w for w in rep2["warnings"]), rep2["warnings"])

    def test_camera_feedback_follows_each_edit_not_the_union_of_shots(self):
        sys.path.insert(0, str(REPO / "poetry-video-preprocessing/scripts"))
        import storyboard as sb

        # The closing shot of one cut can be a body shot in the other.
        shots = {k: {"key": k, "camera_move": "locked_still", "acting_span": "wide_pose"}
                 for k in ("a", "b", "c")}
        shots.update({k: {"key": k, "camera_move": "follow_track"} for k in ("x", "y", "z")})
        shots["insert"] = {"key": "insert"}
        shots["end"] = {"key": "end", "camera_move": "follow_track"}
        orders = {"recitation": [{"key": k} for k in ("a", "b", "c", "end")],
                  "appreciation": [{"key": k} for k in ("x", "y", "z", "c")]}
        warnings = sb.camera_diversity_warnings(shots, orders)
        self.assertEqual(len(warnings), 2)
        self.assertIn("camera_diversity: recitation 3/3", warnings[0])
        self.assertIn("camera_repeat: appreciation x -> y -> z", warnings[1])
        # An undeclared insert breaks a run, and exactly half locked is not over the limit.
        orders["appreciation"].insert(1, {"key": "insert"})
        orders["recitation"] = [{"key": k} for k in ("a", "b", "x", "y", "end")]
        self.assertEqual(sb.camera_diversity_warnings(shots, orders), [])

    def test_ltx2_end_image_and_camera_move_graph_and_prompt_lint(self):
        from PIL import Image

        models = {
            "ckpt": "ltx-2.3-22b-distilled-1.1.safetensors",
            "text_encoder": "gemma_3_12B_it_fp8_scaled.safetensors",
            "upscaler": "ltx-2.3-spatial-upscaler-x2-1.1.safetensors",
        }
        # 1. With --end-image + --camera-move and upscale=True
        g_up = ltx.build_ltx2_i2v_graph(
            models, "first.png",
            "Smooth slow dolly-in toward her eyes as she lowers the porcelain cup and exhales.",
            length=185, fps=30.0, end_image_ref="last.png", end_strength=0.72, camera_move=True, upscale=True,
        )
        self.assertEqual(g_up["50"]["inputs"]["image"], "last.png")
        self.assertEqual(g_up["53"]["class_type"], "LTXVAddGuide")
        self.assertEqual(g_up["53"]["inputs"]["frame_idx"], -1)
        self.assertAlmostEqual(g_up["53"]["inputs"]["strength"], 0.72)
        self.assertEqual(g_up["54"]["class_type"], "LTXVCropGuides")
        self.assertEqual(g_up["9"]["inputs"]["video_latent"], ["53", 2])
        self.assertEqual(g_up["21"]["inputs"]["samples"], ["54", 2])
        self.assertEqual(g_up["25"]["inputs"]["guider"], ["58", 0])
        self.assertEqual(g_up["16"]["inputs"]["samples"], ["26", 0])
        neg = g_up["4"]["inputs"]["text"].lower()
        self.assertNotIn("camera drift", neg)
        self.assertIn("camera shake", neg)
        self.assertIn("texture boiling", neg)
        self.assertNotIn("3d cgi", neg)

        # 2. With --end-image and upscale=False
        g_no_up = ltx.build_ltx2_i2v_graph(
            models, "first.png", "Smooth rising crane glide over the autumn river.",
            length=185, fps=30.0, end_image_ref="last.png", end_strength=0.78, upscale=False,
        )
        self.assertEqual(g_no_up["16"]["inputs"]["samples"], ["54", 2])
        self.assertEqual(g_no_up["17"]["inputs"]["samples"], ["15", 1])
        self.assertNotIn("58", g_no_up)
        # Auto-detected camera move intent from "crane glide" drops "camera drift"
        self.assertNotIn("camera drift", g_no_up["4"]["inputs"]["text"].lower())

        # 3. Prompt lint catches over-dampening, locked-vs-camera-move conflict & multi-camera-move stacking
        over_damp = (
            "Locked steady calm framing. He slowly, gently, softly lifts the cup steadily "
            "while serene quiet mist drifts lazily and faintly."
        )
        warns_d = ltx.analyze_motion_prompt(over_damp, camera_move=False)
        self.assertTrue(any("over_dampened_prompt" in w for w in warns_d), warns_d)
        warns_c = ltx.analyze_motion_prompt("Static locked frame: smooth dolly-in toward his face.", camera_move=True)
        self.assertTrue(any("conflicting_camera_prompt" in w for w in warns_c), warns_c)
        warns_stack = ltx.analyze_motion_prompt(
            "Smooth dolly-in while orbiting around the scholar and pulling back to reveal the valley.",
            camera_move=True,
        )
        self.assertTrue(any("multi_camera_move_conflict" in w for w in warns_stack), warns_stack)
        warns_lat_pan = ltx.analyze_motion_prompt(
            "Smooth lateral tracking glide while panning across the courtyard.",
            camera_move=True,
        )
        self.assertTrue(any("multi_camera_move_conflict" in w for w in warns_lat_pan), warns_lat_pan)
        # Coupled natural compound ("pull-back and rising crane glide") and new pan/arc/follow moves stay clean
        self.assertEqual(
            ltx.analyze_motion_prompt(
                "Smooth pull-back and rising crane glide widening over the lone traveler on the ridge.",
                camera_move=True,
            ),
            [],
        )
        for move_prompt in (
            "Smooth leftward horizontal sweep gliding from the moored wooden boat toward the misty stone arch bridge.",
            "Smooth curved arc gliding forty-five degrees around the lone backlit scholar amid autumn reeds.",
            "Smooth rear-following glide advancing behind the umbrella-bearing traveler along the wet stone lane.",
        ):
            self.assertTrue(ltx.has_camera_move_intent(move_prompt), move_prompt)
            self.assertEqual(ltx.analyze_motion_prompt(move_prompt, camera_move=True), [], move_prompt)
            g_mv = ltx.build_ltx2_i2v_graph(models, "first.png", move_prompt, length=185, fps=30.0, upscale=False)
            self.assertNotIn("camera drift", g_mv["4"]["inputs"]["text"].lower())
        warns_ok = ltx.analyze_motion_prompt(
            "Smooth dolly-in toward his eyes. He lifts the lacquer cup toward his lips, hesitates as his "
            "fingers tighten on the rim, then drops his gaze to the quivering wine reflection.",
            camera_move=True,
        )
        self.assertEqual(warns_ok, [])

        # 4. --end-image also enforces anti-thumbnail validation
        with TemporaryDirectory() as td:
            p1 = Path(td) / "first.png"
            bad_end = Path(td) / "last_small.png"
            Image.new("RGB", (1920, 1080), (40, 50, 60)).save(p1, format="PNG")
            Image.new("RGB", (960, 540), (45, 55, 65)).save(bad_end, format="PNG")
            r_bad = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "gen_ltx2_i2v.py"),
                    "--image", str(p1), "--end-image", str(bad_end),
                    "--prompt", "Smooth dolly-in toward the gate.",
                    "--output", str(Path(td) / "out.mp4"), "--print-prompt",
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertIn("--end-image", r_bad.stderr)

        # 5. Local <20 GB VRAM guard catches risky length/upscale combinations and stays quiet on Colab or safe drafts
        self.assertEqual(ltx.analyze_local_vram_risk(is_remote=True, vram_gb=96.0, length=289, upscale=True), [])
        self.assertEqual(ltx.analyze_local_vram_risk(is_remote=False, vram_gb=16.0, length=121, upscale=False), [])
        self.assertEqual(ltx.analyze_local_vram_risk(is_remote=False, vram_gb=16.0, length=153, upscale=False), [])
        w_len = ltx.analyze_local_vram_risk(is_remote=False, vram_gb=16.0, length=241, upscale=True)
        self.assertTrue(any("local_vram_length_risk" in w for w in w_len), w_len)
        self.assertTrue(any("local_vram_upscale_risk" in w for w in w_len), w_len)
        w_up = ltx.analyze_local_vram_risk(is_remote=False, vram_gb=16.0, length=153, upscale=True)
        self.assertFalse(any("local_vram_length_risk" in w for w in w_up), w_up)
        self.assertTrue(any("local_vram_upscale_risk" in w for w in w_up), w_up)

    def test_motion_gate_similarity_3x3_allows_smooth_zoom_and_warns_under_animated_or_endpoint_mismatch(self):
        import numpy as np
        import check_consistency as cc

        tw, th = cc._MOTION_W // 3, cc._MOTION_H // 3
        scale = 1920.0 / cc._MOTION_W
        T = 60

        # 1. Pure radial camera zoom/dolly-in (up to ~5px radial shift at outer tiles) -> ~0 non-rigid boiling
        eps = 0.015 * np.sin(np.linspace(0, 6 * np.pi, T))
        zoom_tiles = np.zeros((9, T, 2), dtype=np.float32)
        for ty in range(3):
            for tx in range(3):
                idx = ty * 3 + tx
                zoom_tiles[idx, :, 0] = 0.5 + (tx - 1) * tw * eps
                zoom_tiles[idx, :, 1] = -0.3 + (ty - 1) * th * eps
        bg_zoom = cc._bg_wobble_similarity_3x3(zoom_tiles, tw, th, scale)
        self.assertLess(bg_zoom, 0.01)

        # 2. True independent non-rigid diffusion boiling across tiles -> stays high (> 1.2 px)
        rng = np.random.default_rng(42)
        boil_tiles = rng.normal(0.0, 2.5 / scale, size=(9, T, 2)).astype(np.float32)
        bg_boil = cc._bg_wobble_similarity_3x3(boil_tiles, tw, th, scale)
        self.assertGreater(bg_boil, 1.5)

        # 3. Expressive motion & endpoint reach warnings (non-blocking)
        lim = cc._motion_limits({})
        base = {
            "fps": 30.0, "judder_hz": 5.0, "judder_prominence": 2.0, "active_judder_prominence": 2.0,
            "cadence_amp": 0.05, "dup_frame_ratio": 0.0, "max_twos_run": 0, "max_hitch_px": 0.1,
            "shake_rms_px": 0.05, "bg_wobble_rms_px": 0.1, "wobble_rms_px": 0.2,
            "motion_1s_mad": 1.8, "endpoint_reach_mad": 24.5,
        }
        issues, warns = cc.evaluate_motion(base, lim, 30.0)
        self.assertEqual(issues, [])
        self.assertTrue(any("under_animated" in w for w in warns), warns)
        self.assertTrue(any("endpoint_mismatch" in w for w in warns), warns)

        healthy = {**base, "motion_1s_mad": 7.5, "endpoint_reach_mad": 9.2}
        issues_ok, warns_ok = cc.evaluate_motion(healthy, lim, 30.0)
        self.assertEqual(issues_ok, [])
        self.assertEqual(warns_ok, [])

    def test_expressive_acting_and_camera_diversity_and_endpoint_mad(self):
        from PIL import Image

        # 1. CHAR_STYLE_PREFIX locks rounded eye anatomy without forcing flat neutral gaze on every shot
        self.assertIn("large open clearly rounded expressive animated eyes", cont.CHAR_STYLE_PREFIX)
        self.assertNotIn("centered dark luminous irises", cont.CHAR_STYLE_PREFIX)
        self.assertNotIn("relaxed natural eyebrows", cont.CHAR_STYLE_PREFIX)

        # 2. i2v_clause fallback no longer freezes shots with "Everything stays exactly as in the first frame"
        bible = {
            "characters": {},
            "items": {},
            "scenes": {
                "river": {"lock": "autumn riverbank with white reed plumes", "time_of_day": "night",
                          "weather": "clear", "light": "warm lantern glow"}
            },
        }
        clause = cont.i2v_clause({"key": "s01", "scene": "river", "use_char": False}, bible)
        self.assertNotIn("Everything stays exactly as in the first frame", clause)
        self.assertIn("framing progression", clause)

        self.assertTrue(ltx.has_camera_move_intent("Smooth forward glide toward the gate."))
        self.assertEqual(ltx.detect_camera_move_families("Smooth forward glide toward the gate."), ["push_in"])

        # 3. Preprocessing storyboard camera diversity warnings + rendering
        sys.path.insert(0, str(REPO / "shared/scripts"))
        sys.path.insert(0, str(REPO / "poetry-video-preprocessing/scripts"))
        import frame_review as fr  # noqa: E402
        import storyboard as sb  # noqa: E402

        orders = {"recitation": [{"key": "s1"}, {"key": "s2"}, {"key": "s3"}, {"key": "fin"}]}
        all_locked = {
            "s1": {"key": "s1", "camera_move": "locked_still"},
            "s2": {"key": "s2", "camera_move": "locked_still"},
            "s3": {"key": "s3", "camera_move": "locked_still"},
            "fin": {"key": "fin", "camera_move": "locked_still"},
        }
        cw = sb.camera_diversity_warnings(all_locked, orders)
        self.assertTrue(any("camera_diversity" in w for w in cw), cw)

        varied = {
            "s1": {"key": "s1", "camera_move": "slow_dolly_in", "endpoint_delta_type": "camera_progression"},
            "s2": {"key": "s2", "camera_move": "pan_sweep", "endpoint_delta_type": "camera_progression"},
            "s3": {"key": "s3", "camera_move": "arc_orbit", "endpoint_delta_type": "camera_progression"},
            "s4": {"key": "s4", "camera_move": "follow_track", "endpoint_delta_type": "camera_progression"},
            "s5": {"key": "s5", "camera_move": "locked_still", "endpoint_delta_type": "same_frame_acting"},
            "fin": {"key": "fin", "camera_move": "locked_still", "endpoint_delta_type": "deliberate_hold"},
        }
        orders_ext = {"recitation": [{"key": k} for k in ("s1", "s2", "s3", "s4", "s5", "fin")]}
        self.assertEqual(sb.camera_diversity_warnings(varied, orders_ext), [])
        self.assertEqual(sb.CAMERA_MOVE_LABELS["pan_sweep"], "水平缓摇")
        self.assertEqual(sb.CAMERA_MOVE_LABELS["arc_orbit"], "小弧环绕")
        self.assertEqual(sb.CAMERA_MOVE_LABELS["follow_track"], "前后跟拍")

        bad_val = {"s1": {"key": "s1", "camera_move": "whip_spin", "endpoint_delta_type": "magic"}}
        bw = sb.camera_diversity_warnings(bad_val, {"recitation": [{"key": "s1"}, {"key": "fin"}]})
        self.assertTrue(any("unknown camera_move" in w for w in bw), bw)
        self.assertTrue(any("unknown endpoint_delta_type" in w for w in bw), bw)

        # 4. Endpoint MAD detects near-static pairs vs real visual progression
        with TemporaryDirectory() as td:
            a = Path(td) / "a.png"
            b_same = Path(td) / "b_same.png"
            b_diff = Path(td) / "b_diff.png"
            Image.new("RGB", (320, 180), (60, 70, 80)).save(a, format="PNG")
            Image.new("RGB", (320, 180), (62, 71, 81)).save(b_same, format="PNG")
            Image.new("RGB", (320, 180), (140, 120, 100)).save(b_diff, format="PNG")
            self.assertLess(fr._endpoint_mad(a, b_same), 6.0)
            self.assertGreater(fr._endpoint_mad(a, b_diff), 20.0)

    def test_acting_echo_follows_the_lead_across_inserts_but_not_between_edits(self):
        sys.path.insert(0, str(REPO / "poetry-video-preprocessing/scripts"))
        import storyboard

        lead = {"scene": "gate", "use_char": True, "characters": ["poet", "friend"],
                "acting_span": "subtle_micro", "camera_move": "locked_still",
                "endpoint_delta_type": "same_frame_acting",
                "storyboard": {"blocking": "左手倚门。", "acting_arc": "右手抬起。"}}
        shots = {"a": dict(lead, key="a"), "b": dict(lead, key="b"),
                 "wall": {"key": "wall", "scene": "gate", "use_char": False,
                          "camera_move": "locked_still", "endpoint_delta_type": "deliberate_hold"},
                 "reply": dict(lead, key="reply", characters=["friend", "poet"]),
                 "end": {"key": "end"}}
        orders = {"recitation": [{"key": k} for k in ("a", "b")],  # b only closes this cut
                  "appreciation": [{"key": k} for k in ("b", "wall", "reply", "a", "end")]}
        warnings = storyboard.acting_choreography_warnings(shots, orders)
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("acting_repeat: appreciation b -> a", warnings[0])
        for change in ({"scene": "river"}, {"continuity_break": "次日重逢。"},
                       {"reference_only": True}, {"continuity": False},
                       {"acting_span": "deliberate_hold", "endpoint_delta_type": "deliberate_hold"}):
            with self.subTest(change=change):
                edited = {**shots, "a": {**shots["a"], **change}}
                self.assertEqual(storyboard.acting_choreography_warnings(edited, orders), [])

    def test_acting_checks_only_design_not_inferred_character_motion(self):
        actor = {"key": "a", "use_char": True}
        for changes in ({"reference_only": True}, {"continuity": False}, {"use_char": False},
                        {"acting_span": "deliberate_hold", "hold_reason": "他等雨停。"}):
            self.assertEqual(acting_design_issues({**actor, "camera_move": "locked_still",
                                                   "endpoint_delta_type": "deliberate_hold", **changes}), [])
        beat = {**actor, "acting_span": "wide_pose", "camera_move": "locked_still",
                "endpoint_delta_type": "same_frame_acting",
                "storyboard": {"blocking": "侧身撑案。", "acting_arc": "手掌压案，转身直起。"}}
        self.assertEqual(acting_design_issues(beat), [])
        for changes in ({"hold_reason": "等候。"}, {"hold_reason": "待补"}, {"camera_move": "tilt_follow"},
                        {"endpoint_delta_type": "camera_progression"}, {"acting_span": "unknown"},
                        {"acting_span": "deliberate_hold"}, {"storyboard": {"acting_arc": []}},
                        {"storyboard": {**beat["storyboard"], "acting_span": "subtle_micro"}},
                        {"storyboard": {**beat["storyboard"], "acting_arc": "   "}},
                        {"storyboard": {**beat["storyboard"], "blocking": "待补"}}):
            with self.subTest(changes=changes):
                self.assertTrue(acting_design_issues({**beat, **changes}))

        edits = [{"shots": [{"keyframe": "a", "span": "finale"}]},
                 {"shots": [{"keyframe": "a"}, {"keyframe": "b", "span": "finale"}]}]
        self.assertEqual(edition_shot_keys(edits), ({"a"}, {"a", "b"}))

    def test_wide_pose_ltx_rejects_camera_directions_but_keeps_actor_motion(self):
        cli = [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "gen_ltx2_i2v.py"), "--print-prompt",
               "--image", "__test_missing_first.png", "--output", "__test_no_render.mp4", "--acting-span", "wide_pose"]
        for prompt, extra in (
            ("He rises.", ("--camera-move",)),
            ("Camera dolly-in as the poet rises.", ()),
            ("The camera orbits around her as she stands.", ()),
            ("Camera: slow pan left.", ()),
            ("The camera is panning across the hall.", ()),
            ("他起身时，镜头向前缓慢推进。", ()),
            ("Lens zooms toward the scholar as she stands.", ()),
            ("Smooth dolly-in toward her eyes.", ()),
            ("Smooth forward glide through the open casement.", ()),
            ("Smooth side-following glide beside the traveler.", ()),
            ("Smooth rising glide lifting above the timber eaves.", ()),
            ("Smooth leftward horizontal sweep gliding toward the bridge.", ()),
            ("Smooth curved arc gliding around the scholar.", ()),
            ("Warm angled close-up pushing in as fingers turn the page.", ()),
            ("The camera executes a slight push-in.", ()),
            ("The camera racks focus from her to the ridge.", ()),
            ("No panning, the camera then zooms.", ()),
            ("The poet rises. Tilt down to his footing.", ()),
            ("他起身时，镜头缓缓环绕。", ()),
            ("相机绕着旅人旋转。", ()),
        ):
            with self.subTest(prompt=prompt, extra=extra):
                res = subprocess.run([*cli, "--prompt", prompt, *extra], capture_output=True, encoding="utf-8")
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("wide_pose requires a locked camera", res.stderr)
        for prompt in (
            "She stands, raises her hand and tilts upward to the sky as a crane glides upward.",
            "The bird settles into a smooth forward glide as the reader rises.",
            "He draws a curved arc gliding his brush across the paper.",
            "He rises without a dolly-in or a zoom.",
            "Hold the camera on the scholar without panning, zooming in or orbiting.",
            "镜头不动，诗人抬手望向山崖。",
            "不让镜头环绕，诗人抬手望向山崖。",
            "The camera is locked; he rises and his chin tilts upward.",
        ):
            with self.subTest(prompt=prompt):
                res = subprocess.run([*cli, "--prompt", prompt], capture_output=True, encoding="utf-8")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(res.stdout.strip(), f"{ltx._WIDE_POSE_LOCK} {prompt}")
                self.assertNotIn("conflicting_camera_prompt", res.stderr)
        with TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"shots": [{"key": "hero", "acting_span": "wide_pose",
                                                    "camera_move": "locked_still", "endpoint_delta_type": "same_frame_acting"}]}), encoding="utf-8")
            # The conditioning preset may be overridden without throwing away the storyboard's camera lock.
            res = subprocess.run([*cli, "--acting-span", "none", "--continuity-spec", str(spec), "--shot", "hero",
                                  "--prompt", "Camera dolly-in as he stands."], capture_output=True, encoding="utf-8")
            self.assertEqual(res.returncode, 2, res.stderr)
            self.assertIn("wide_pose requires a locked camera", res.stderr)

    def test_ltx_probe_submit_and_receipt_use_the_same_camera_mode(self):
        import contextlib
        import io
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from PIL import Image

        models = {"ckpt": "c", "text_encoder": "t", "upscaler": "u"}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, output = root / "first.png", root / "clip.mp4"
            Image.new("RGB", (1920, 1080), "navy").save(first)
            for span, motion, moving in (
                ("wide_pose", "She rises and tilts upward as a crane glides upward.", False),
                ("subtle_micro", "Camera dolly-in as she raises her chin.", True),
            ):
                with self.subTest(span=span):
                    self.assertIs(ltx.has_camera_move_intent(motion), moving)
                    comfy = Mock()
                    comfy.upload.return_value = {"name": first.name}
                    comfy.submit.return_value = "fake-id"
                    observed = {}
                    resolved = SimpleNamespace(info={}, is_remote=True, vram_total_gb=80.0, comfy=comfy,
                                               meta=lambda: {"selected": "fake"})
                    def select_comfy(cfg, *, heavy, node, probe_graph_builder):
                        observed["probe"] = probe_graph_builder(resolved.info)
                        return resolved
                    def download(entry, tmpdir, **kwargs):
                        p = Path(tmpdir) / "clip.mp4"
                        p.write_bytes(b"fake video")
                        return [p]
                    comfy.download.side_effect = download
                    args = [str(ltx.__file__), "--image", str(first), "--output", str(output),
                            "--acting-span", span, "--prompt", motion]
                    capture = io.StringIO()
                    compute = SimpleNamespace(select_comfy=select_comfy, adapt_graph_for_info=lambda graph, info: graph)
                    with patch.object(sys, "argv", args), patch.object(ltx, "compute", compute), \
                         patch.object(ltx, "aipipe_config", SimpleNamespace(load=lambda: {"models": {"ltx2_3": models}})), \
                         patch.object(ltx, "normalize_1080p"), contextlib.redirect_stdout(capture):
                        self.assertEqual(ltx.main(), 0)
                    receipt = json.loads(capture.getvalue())
                    submitted = comfy.submit.call_args.args[0]
                    self.assertIs(receipt["camera_move"], moving)
                    for graph in (observed["probe"], submitted):
                        self.assertEqual(graph["3"]["inputs"]["text"], receipt["prompt"])
                        self.assertEqual("camera drift" in graph["4"]["inputs"]["text"], not moving)
                    self.assertEqual(receipt["prompt"], motion if moving else f"{ltx._WIDE_POSE_LOCK} {motion}")

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for the dissolve fixture")
    def test_contact_inside_both_trims_can_disappear_in_the_shorter_dissolve(self):
        """A white contact marker stands in for the result, not an acting score."""
        from build_episode_master import shot_target_durs
        fps, contact, fade = 30, 131, 0.8

        def samples(cut):
            need = shot_target_durs({"xfade_d": fade}, [(0, cut), (cut, cut + 1.6)])[0]
            self.assertLess(contact / fps, need)
            graph = (f"[0:v]drawbox=x=20:y=20:w=24:h=24:color=white:t=fill:enable='gte(n,{contact})',"
                     f"trim=end={need}[a];[a][1:v]xfade=transition=fade:duration={fade:.2f}:"
                     f"offset={need - fade:.4f},crop=8:8:28:28,format=gray")
            pixels = subprocess.check_output([
                "ffmpeg", "-v", "error", "-filter_complex_threads", "1",
                "-f", "lavfi", "-i", f"color=black:s=64x64:r={fps}:d=6",
                "-f", "lavfi", "-i", f"color=black:s=64x64:r={fps}:d=2",
                "-filter_complex", graph, "-f", "rawvideo", "-pix_fmt", "gray", "-"])
            return pixels[::64]

        short, long = samples(4.0), samples(5.2)
        self.assertLess(max(short), 20)
        self.assertGreater(min(long[contact:contact + 10]), 240)

    def test_acting_blocking_ltx_presets_prompt_guards_and_compact_continuity(self):
        from PIL import Image

        # 1. brand-tokens.json schema sync for camera moves, acting spans, presets, and dead-tail limits
        tokens = json.loads((REPO / "shared/config/brand-tokens.json").read_text(encoding="utf-8"))
        ca = tokens["video"]["camera_and_acting"]
        for move in ("pan_sweep", "arc_orbit", "follow_track"):
            self.assertIn(move, ca["allowed_camera_moves"])
        self.assertEqual(ca["allowed_acting_spans"], ["wide_pose", "subtle_micro", "locomotion", "deliberate_hold"])
        self.assertEqual(ca["character_acting_target_s"], [4.0, 6.0])
        self.assertEqual(ca["character_acting_warn_s"], 7.5)
        self.assertEqual(ca["acting_strength_presets"]["wide_pose"], {"strength": 0.82, "end_strength": 0.45})
        self.assertEqual(tokens["video"]["motion_gate"]["camera_motion_model"], "perimeter_similarity_4x4")
        self.assertIn("warn_dead_tail_mad", tokens["video"]["motion_gate"]["limits"])

        # 2. Anti-snap terms live in both DEFAULT_NEGATIVE and CAMERA_MOVE_NEGATIVE
        for neg in (ltx.DEFAULT_NEGATIVE.lower(), ltx.CAMERA_MOVE_NEGATIVE.lower()):
            for term in ("hard cut", "jump cut", "sudden snap", "teleporting limb"):
                self.assertIn(term, neg)

        # 3. Adaptive acting_span conditioning strength presets & explicit overrides
        self.assertEqual(ltx.resolve_acting_strengths("wide_pose"), (0.82, 0.45))
        self.assertEqual(ltx.resolve_acting_strengths("subtle_micro"), (0.85, 0.65))
        self.assertEqual(ltx.resolve_acting_strengths("locomotion"), (0.82, 0.48))
        self.assertEqual(ltx.resolve_acting_strengths("deliberate_hold"), (0.92, 0.72))
        self.assertEqual(ltx.resolve_acting_strengths(None), (0.95, 0.75))
        self.assertEqual(ltx.resolve_acting_strengths("wide_pose", strength=0.80, end_strength=0.42), (0.80, 0.42))

        # 4. Tightened dampening cap (>= 3 warns, <= 2 clean), cut_trigger_phrasing & wide_pose_high_end_strength
        w3 = ltx.analyze_motion_prompt("He slowly, gently, calmly raises the bronze wine cup.")
        self.assertTrue(any("over_dampened_prompt" in w for w in w3), w3)
        self.assertEqual(ltx.analyze_motion_prompt("He slowly raises the cup and settles calmly onto the stool."), [])

        cut_prompt = "For the first second he stays bowed over the ledge. Then he rises upright into the wind."
        w_cut = ltx.analyze_motion_prompt(cut_prompt, end_image=True)
        self.assertTrue(any("cut_trigger_phrasing" in w for w in w_cut), w_cut)
        self.assertEqual(ltx.analyze_motion_prompt(cut_prompt, end_image=False), [])

        tc_prompt = "[0-2s] He leans forward over the page. [2-5s] He sinks back into the wooden chair."
        self.assertTrue(any("cut_trigger_phrasing" in w for w in ltx.analyze_motion_prompt(tc_prompt, end_image=True)))

        fluid_prompt = (
            "In one unbroken continuous fluid motion with zero cuts, he pushes off the lacquer corner with his "
            "left palm, uncoiling upright as his right arm sweeps the bronze cup aloft and his wide sleeve trails."
        )
        self.assertEqual(
            ltx.analyze_motion_prompt(fluid_prompt, end_image=True, acting_span="wide_pose", end_strength=0.45),
            [],
        )
        w_high = ltx.analyze_motion_prompt(fluid_prompt, end_image=True, acting_span="wide_pose", end_strength=0.72)
        self.assertTrue(any("wide_pose_high_end_strength" in w for w in w_high), w_high)

        # 5. Compact I2V continuity avoids verbose static lock dilution while preserving entry/exit & cast/props
        bible = {
            "characters": {
                "poet": {
                    "label": "Poet",
                    "lock": (
                        "Lean 44-year-old Tang scholar with elongated face, high cheekbones, large open rounded "
                        "expressive eyes, straight nose bridge, sparse goatee, neat hair bun with jade pin"
                    ),
                    "states": {
                        "default": (
                            "Mid-Tang celadon wide-sleeved silk robe with crisp ivory inner collar lining, woven "
                            "cloud-pattern jacquard cuff borders, embroidered indigo waist sash with jade clasp and "
                            "tassel, soft black continuous-sole court boots"
                        )
                    },
                }
            },
            "items": {
                "wine_cup": {"label": "bronze wine cup", "lock": "engraved bronze footed goblet with dark lacquer sheen"}
            },
            "scenes": {
                "hall": {
                    "lock": "carved timber banquet hall with vermilion pillars and warm lanterns",
                    "time_of_day": "night",
                    "weather": "clear",
                    "light": "warm amber lantern glow",
                }
            },
        }
        shot = {
            "key": "s_toast",
            "scene": "hall",
            "use_char": True,
            "characters": ["poet"],
            "items": ["wine_cup"],
            "acting_span": "wide_pose",
            "camera_move": "locked_still",
            "endpoint_delta_type": "same_frame_acting",
            "entry_state": {"posture": "coiled forward with left palm bracing the lacquer table corner"},
            "exit_state": {"posture": "standing tall raising the bronze cup high above his shoulder"},
        }
        full_c = cont.i2v_clause(shot, bible)
        compact_c = cont.i2v_clause_compact(shot, bible)
        self.assertLess(len(compact_c), len(full_c) * 0.65)
        self.assertIn("coiled forward", compact_c)
        self.assertIn("standing tall", compact_c)
        self.assertIn("Poet", compact_c)
        self.assertIn("bronze wine cup", compact_c)
        self.assertNotIn("jacquard cuff borders", compact_c)

        # 6. CLI --print-prompt auto-selects compact continuity on wide_pose and supports --full-continuity override
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / "bible.json").write_text(json.dumps(bible, ensure_ascii=False), encoding="utf-8")
            spec = {"continuity_bible": "bible.json", "shots": [shot]}
            spec_p = root / "spec.json"
            spec_p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            img1 = root / "first.png"
            img2 = root / "last.png"
            Image.new("RGB", (1920, 1080), (40, 50, 60)).save(img1, format="PNG")
            Image.new("RGB", (1920, 1080), (60, 70, 80)).save(img2, format="PNG")
            r_compact = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "gen_ltx2_i2v.py"),
                    "--image", str(img1), "--end-image", str(img2),
                    "--continuity-spec", str(spec_p), "--shot", "s_toast",
                    "--prompt", fluid_prompt, "--output", str(root / "out.mp4"), "--print-prompt",
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_compact.returncode, 0, r_compact.stderr)
            self.assertNotIn("jacquard cuff borders", r_compact.stdout)
            self.assertIn("coiled forward", r_compact.stdout)
            self.assertEqual(r_compact.stderr.strip(), "")

            r_full = subprocess.run(
                [
                    sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "gen_ltx2_i2v.py"),
                    "--image", str(img1), "--end-image", str(img2),
                    "--continuity-spec", str(spec_p), "--shot", "s_toast",
                    "--full-continuity", "--end-strength", "0.72",
                    "--prompt", cut_prompt, "--output", str(root / "out.mp4"), "--print-prompt",
                ],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_full.returncode, 0, r_full.stderr)
            self.assertIn("jacquard cuff borders", r_full.stdout)
            self.assertIn("cut_trigger_phrasing", r_full.stderr)
            self.assertIn("wide_pose_high_end_strength", r_full.stderr)

    def test_motion_gate_perimeter_4x4_acting_immunity_and_dead_tail_freeze(self):
        import numpy as np
        import check_consistency as cc

        tw, th = cc._MOTION_W // 4, cc._MOTION_H // 4
        scale = 1920.0 / cc._MOTION_W
        T = 90
        fps = 30.0
        textured = np.full(16, 18.0, dtype=np.float32)

        # 1. Pure smooth radial zoom across all 16 tiles -> zero shake, hitch, and bg_wobble
        eps_step = np.full(T, 0.0005, dtype=np.float32)
        zoom_shifts = np.zeros((16, T, 2), dtype=np.float32)
        for ty in range(4):
            for tx in range(4):
                idx = ty * 4 + tx
                zoom_shifts[idx, :, 0] = (tx - 1.5) * tw * eps_step
                zoom_shifts[idx, :, 1] = (ty - 1.5) * th * eps_step
        res_zoom = cc._estimate_motion_perimeter_4x4(zoom_shifts, tw, th, scale, fps, tile_stds=textured)
        self.assertLess(res_zoom["shake_rms_px"], 0.01)
        self.assertLess(res_zoom["max_hitch_px"], 0.01)
        self.assertLess(res_zoom["bg_wobble_rms_px"], 0.01)
        self.assertGreater(res_zoom["camera_zoom_delta_pct"], 4.0)

        # 2. Energetic character acting occupying 7 of 16 tiles (4 interior + 3 center-top/bottom perimeter)
        #    while outer background stays rock-steady -> passes global_shake, hitch, and bg_wobble!
        rng = np.random.default_rng(7)
        acting_shifts = np.zeros((16, T, 2), dtype=np.float32)
        for fg_idx in (5, 6, 9, 10, 1, 13, 14):
            acting_shifts[fg_idx] = rng.normal(0.0, 2.2 / scale, size=(T, 2)).astype(np.float32)
        res_act = cc._estimate_motion_perimeter_4x4(acting_shifts, tw, th, scale, fps, tile_stds=textured)
        self.assertLess(res_act["shake_rms_px"], 0.05)
        self.assertLess(res_act["max_hitch_px"], 0.05)
        self.assertLess(res_act["bg_wobble_rms_px"], 0.05)
        self.assertGreater(res_act["wobble_rms_px"], 1.5)

        # 3. True global camera shake across all 16 tiles -> hard-fails global_shake (> 0.6 px)
        t_axis = np.arange(T, dtype=np.float32)
        jitter = (2.0 / scale) * np.sin(2.0 * np.pi * 6.0 * t_axis / fps)
        shake_shifts = np.zeros((16, T, 2), dtype=np.float32)
        shake_shifts[:, :, 0] = jitter[None, :]
        res_shake = cc._estimate_motion_perimeter_4x4(shake_shifts, tw, th, scale, fps, tile_stds=textured)
        self.assertGreater(res_shake["shake_rms_px"], 1.0)

        # 4. True scene-wide diffusion boiling across all 16 tiles -> hard-fails background_boiling (> 1.2 px)
        boil_shifts = rng.normal(0.0, 2.5 / scale, size=(16, T, 2)).astype(np.float32)
        res_boil = cc._estimate_motion_perimeter_4x4(boil_shifts, tw, th, scale, fps, tile_stds=textured)
        self.assertGreater(res_boil["bg_wobble_rms_px"], 1.5)

        # 5. Dead-tail freeze detector warns on long clips whose tail stalls while staying silent on active or short clips
        lim = cc._motion_limits({})
        base = {
            "fps": 30.0, "frames": 240, "duration_s": 8.0, "judder_hz": 5.0, "judder_prominence": 2.0,
            "active_judder_prominence": 2.0, "cadence_amp": 0.05, "dup_frame_ratio": 0.0, "max_twos_run": 0,
            "max_hitch_px": 0.08, "shake_rms_px": 0.04, "bg_wobble_rms_px": 0.09, "wobble_rms_px": 0.5,
            "motion_1s_mad": 6.2, "endpoint_reach_mad": 8.0,
        }
        issues_dt, warns_dt = cc.evaluate_motion(
            {**base, "body_motion_mad": 9.2, "tail_motion_mad": 0.9, "tail_to_body_ratio": 0.098},
            lim, 30.0,
        )
        self.assertEqual(issues_dt, [])
        self.assertTrue(any("dead_tail_freeze" in w for w in warns_dt), warns_dt)

        issues_alive, warns_alive = cc.evaluate_motion(
            {**base, "body_motion_mad": 9.2, "tail_motion_mad": 6.4, "tail_to_body_ratio": 0.696},
            lim, 30.0,
        )
        self.assertEqual(issues_alive, [])
        self.assertFalse(any("dead_tail_freeze" in w for w in warns_alive), warns_alive)

        issues_short, warns_short = cc.evaluate_motion(
            {**base, "frames": 120, "duration_s": 4.0, "body_motion_mad": 9.2, "tail_motion_mad": 0.9, "tail_to_body_ratio": 0.098},
            lim, 30.0,
        )
        self.assertEqual(issues_short, [])
        self.assertFalse(any("dead_tail_freeze" in w for w in warns_short), warns_short)


if __name__ == "__main__":
    unittest.main()
