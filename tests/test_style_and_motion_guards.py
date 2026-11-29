"""Tests for stylized 3D character anti-realism guards, char_style_anchor planning, and LTX-2.3 anti-pulldown graph options."""
import json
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
import continuity as cont  # noqa: E402
import gen_ltx2_i2v as ltx  # noqa: E402


class StyleAndMotionGuardTests(unittest.TestCase):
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
        self.assertIn("6.2-head animated proportions", char_prompt)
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
        self.assertEqual(g_default["11"]["inputs"]["sampler_name"], "euler_ancestral")

        g_antipulldown = ltx.build_ltx2_i2v_graph(
            models, "img.jpg", "gentle drift", length=297, fps=30.0, cond_fps=25.0, sampler_name="euler"
        )
        self.assertEqual(g_antipulldown["5"]["inputs"]["frame_rate"], 25.0)
        self.assertEqual(g_antipulldown["8"]["inputs"]["frame_rate"], 25.0)
        self.assertEqual(g_antipulldown["18"]["inputs"]["fps"], 30.0)
        self.assertEqual(g_antipulldown["11"]["inputs"]["sampler_name"], "euler")
        self.assertGreaterEqual(g_antipulldown["16"]["inputs"]["temporal_size"], 297)


if __name__ == "__main__":
    unittest.main()
