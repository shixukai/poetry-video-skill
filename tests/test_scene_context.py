"""Setting preflight for poems, prose, real visual prompts and legacy plans."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d / "scripts") for d in ("shared", "poetry-video-production", "poetry-video-preprocessing")]
import continuity
from scene_context import check_visual_text, creator_notes, validate_context, check_workspace
from scene_masters import _require_scene_row


class SettingTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(quote="寂寞梧桐深院", plane="present", place="西楼上，深院内外有别。",
                        view="梧桐落在围墙以内，月亮在墙外。", exclude="不指定楼的用途，故国在画外。",
                        anchor="walled courtyard", avoid=["住宅楼", "residential tower", "sea of roofs"])
        self.brief = dict(perspective="登楼人是词里的抒情者。", background="李煜在南唐灭亡后入宋。",
                          uncertainty="作年有分歧，西楼确址未明。", reading="取后期说，故国之思藏在月色里。",
                          sources=[dict(kind="text", source="《相见欢》", locator="选注原词", scope="上片物象"),
                                   dict(kind="context", source="《宋史》", locator="卷四七八", scope="李煜归宋")],
                          settings={"west": self.row})
        self.original = "无言独上西楼，月如钩。寂寞梧桐深院锁清秋。"
        self.bible = dict(scene_context=self.brief, scenes={"west": {"lock": "One walled courtyard."}})

    def test_research_precedes_layout(self):
        self.bible.pop("scenes")
        self.assertEqual(validate_context(self.bible, self.original, before_design=True)["status"], "passed")
        with self.assertRaisesRegex(ValueError, "scene IDs"):
            validate_context(self.bible, self.original)

    def test_sources_and_uncertainty_are_required(self):
        self.brief["uncertainty"] = "待定"
        with self.assertRaisesRegex(ValueError, "uncertainty"):
            validate_context(self.bible, self.original)
        self.brief["uncertainty"] = "楼的用途不明。"
        self.brief["sources"].pop()
        with self.assertRaisesRegex(ValueError, "context evidence"):
            validate_context(self.bible, self.original)

    def test_scene_id_quote_plane_and_visible_anchor(self):
        for field, value in (("quote", "楼下是汴京"), ("plane", "maybe"), ("anchor", "palace")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                validate_context(dict(self.bible, scene_context=dict(self.brief, settings={
                    "west": dict(self.row, **{field: value})})), self.original)
        self.bible["scenes"]["dream"] = {}
        with self.assertRaisesRegex(ValueError, "dream"):
            validate_context(self.bible, self.original)

    def test_local_exclusions_in_set_shot_and_final_prompt(self):
        self.bible["scenes"]["west"]["spatial_map"] = "一片住宅楼"
        with self.assertRaisesRegex(ValueError, "住宅楼"):
            validate_context(self.bible, self.original)
        self.bible["scenes"]["west"].pop("spatial_map")
        with self.assertRaisesRegex(ValueError, "sea of roofs"):
            validate_context(self.bible, self.original, [dict(scene="west", storyboard={"last": "Sea of roofs"})])
        with self.assertRaisesRegex(ValueError, "residential tower"):
            check_visual_text(self.bible, "west", "pilot", "A RESIDENTIAL   tower.")
        self.row["avoid"] = []
        check_visual_text(self.bible, "west", "another work", "住宅楼")

    def test_prose_and_narrated_plane(self):
        self.row.update(quote="土地平旷，屋舍俨然", plane="narrated", view="渔人眼前的屋舍与田地。",
                        place="渔人走出山口，进入村落。", anchor="village", avoid=[])
        self.bible["scenes"]["west"]["lock"] = "A village with fields"
        self.assertEqual(validate_context(self.bible, "豁然开朗。土地平旷，屋舍俨然。")["status"], "passed")
        self.assertIn("叙述中的事件", "".join(creator_notes(self.bible)))

    def test_master_needs_a_distinct_observation(self):
        row = dict(result="pass", landmark_topology="树在院内", waterway_continuity="院里只有干地",
                   cross_zone_harmony="同一处月光")
        _require_scene_row(row, "west")
        with self.assertRaisesRegex(ValueError, "setting_observation"):
            _require_scene_row(row, "west", check_setting=True)
        row["setting_observation"] = "只见一段墙头，无法判断院子有多深。"
        for reading in ("pending", "mismatch", "unclear", None):
            row["setting_read"] = reading
            with self.assertRaisesRegex(ValueError, "setting_read"):
                _require_scene_row(row, "west", check_setting=True)
        row.update(setting_read="supported", setting_observation="墙线围住三面，非临街门楼；楼栏俯看院中整株梧桐。")
        _require_scene_row(row, "west", check_setting=True)

    def test_direct_production_and_preprocessing_share_the_gate(self):
        with TemporaryDirectory() as temp:
            wd = Path(temp)
            def write(name, obj):
                (wd / name).write_text(json.dumps(obj), encoding="utf-8")
            spec = dict(continuity_bible="bible.json", shots=[])
            write("spec.json", spec)
            write("bible.json", {"scenes": {}})
            self.assertFalse(creator_notes(continuity.load_checked_spec(wd / "spec.json")[1]))
            self.assertEqual(check_workspace(wd, spec, {}, project={"scene_context_required": False})["status"],
                             "not_required")
            write("preprocess.json", dict(scene_context_required=True))
            with self.assertRaisesRegex(ValueError, "scene_context"):
                continuity.load_checked_spec(wd / "spec.json")
            write("preprocess.json", {})
            write("spec.json", dict(spec, scene_context_required=True, scene_context_voice_plan="rec.json"))
            with self.assertRaisesRegex(ValueError, "scene_context"):
                continuity.load_checked_spec(wd / "spec.json")
            write("bible.json", self.bible)
            write("rec.json", dict(jobs=[dict(segments=[dict(role="credit", text="相见欢，李煜。"),
                                                        dict(role="poem", text=self.original)])]))
            continuity.load_checked_spec(wd / "spec.json")
            self.row["quote"] = "相见欢"
            write("bible.json", self.bible)
            with self.assertRaisesRegex(ValueError, "quote"):
                continuity.load_checked_spec(wd / "spec.json")
