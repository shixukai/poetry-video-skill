"""A clean cadence, moving foreground, or changed file cannot stand in for camera review."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
from camera_fixture import reviewed_index

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "poetry-video-production/scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "shared/scripts")]
import build_episode_master as builder
import gen_ltx2_i2v as ltx
from camera_review import (ALLOWED_CAMERA_MOVES, DIRECTIONS, bind_approved_moves, camera_design_issues,
                           pending_view, require_master_view,
                           require_view, view_direction)
from deliver_episode import stage_camera
from episode_standards import HANDOFF_FORMAT, HANDOFF_RECEIPT, hash_file, preview_id


def cli(script, *args, expected=0, **opts):
    result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)],
                            capture_output=True, encoding="utf-8", **opts)
    if result.returncode != expected:
        raise AssertionError(result.stderr + result.stdout)
    return result.stdout


def example(move, behavior):
    """Synthetic observations only; never a shortcut for inspecting production shots."""
    return {"observed_move": move, "set_behavior": behavior, "subject_grounded": True,
            "landmark_a": "Left jamb holds along the border.", "landmark_b": "Far sill stays level.",
            "subject": "The traveller walks across the fixed threshold."}


class CameraReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_planning_checks_landscapes_and_held_performers_without_forcing_motion(self):
        self.assertEqual(set(DIRECTIONS), set(ALLOWED_CAMERA_MOVES))
        held = {"characters": ["poet"], "acting_span": "deliberate_hold", "hold_reason": "等雨停。"}
        for actor in ({}, held):
            for move, delta in ((None, None), (None, "same_frame_acting"), ("unknown", "deliberate_hold"),
                                ("lateral_track", "same_frame_acting"), ("locked_still", "camera_progression")):
                shot = dict(actor, key="a", camera_move=move, endpoint_delta_type=delta)
                self.assertTrue(camera_design_issues(shot), shot)
            self.assertTrue(camera_design_issues(dict(actor, key="a")))
            for move, delta in (("locked_still", "deliberate_hold"), ("lateral_track", "camera_progression")):
                shot = dict(actor, key="a", camera_move=move, endpoint_delta_type=delta)
                self.assertEqual(camera_design_issues(shot), [])

    def test_official_storyboard_template_has_no_body_shots_without_a_plan(self):
        spec = json.loads((ROOT / "shared/assets/keyframes-spec-template.json").read_text(encoding="utf-8"))
        for shot in spec["shots"][:-1]:
            if shot.get("reference_only") or shot.get("continuity") is False:
                continue
            self.assertEqual(camera_design_issues(shot), [], shot["key"])
            self.assertTrue(shot["storyboard"]["camera"].strip(), shot["key"])

    def test_moving_subject_is_not_a_camera_instruction(self):
        for text in ("Her chin tilts upward.", "The boat glides leftward.", "A crane glides upward.",
                     "He turns to look up. Avoid a dolly-in.", "他抬头。不要推镜。"):
            self.assertFalse(ltx.has_camera_move_intent(text), text)
        for plan in ALLOWED_CAMERA_MOVES:
            for prior in ALLOWED_CAMERA_MOVES:
                self.assertEqual(bool(ltx.camera_conflict(plan, view_direction(prior))), plan != prior, (plan, prior))
        self.assertIsNone(ltx.camera_conflict("rack_focus", "Static locked frame. Shift focus to the man."))
        for move, text in (("slow_dolly_in", "The camera dollies out."), ("slow_dolly_in", "Zoom in."),
                           ("rack_focus", "The camera moves sideways."), ("rack_focus", "Smooth dolly-in."),
                           ("pan_sweep", "固定镜头。"), ("pan_sweep", "缓缓推近。"), ("locked_still", "镜头向上摇。"),
                           ("pan_sweep", "Smooth tilt up."), ("lateral_track", "The camera remains fixed.")):
            self.assertTrue(ltx.camera_conflict(move, text), (move, text))

    def test_legacy_conversion_keeps_only_actual_conversion_cadence_exception(self):
        f = "s01_conformed.mp4"
        cadence = "periodic_judder: conversion cadence"
        report = {"clips": [{"file": f, "issues": [cadence]}]}
        self.assertEqual(builder._legacy_conversion_cadence(report, 1, {f}), {f: [cadence]})
        self.assertEqual(builder._legacy_conversion_cadence(report, 1, set()), {})
        self.assertEqual(builder._legacy_conversion_cadence(report, 2, {f}), {})
        report["clips"][0]["issues"].append("global_shake: significant drift")
        self.assertEqual(builder._legacy_conversion_cadence(report, 1, {f}), {})

    def test_legacy_spec_can_use_explicit_view_but_never_replace_authored_values(self):
        spec = self.root / "spec.json"
        command = ("gen_ltx2_i2v.py", "--continuity-spec", spec, "--shot", "a",
                   "--image", self.root / "first.png", "--output", self.root / "out.mp4", "--print-prompt",
                   "--prompt", "He walks past the doorway while his chin tilts upward.")
        def set_shot(**fields):
            spec.write_text(json.dumps({"shots": [{"key": "a", **fields}]}), encoding="utf-8")

        set_shot()
        cli(*command, expected=2)
        self.assertIn(view_direction("locked_still"), cli(*command, "--planned-view", "locked_still"))
        set_shot(endpoint_delta_type="deliberate_hold")
        cli(*command, "--planned-view", "locked_still")
        set_shot(endpoint_delta_type="camera_progression")
        cli(*command, "--planned-view", "locked_still", expected=2)
        for declared in ("", None, 2, "pan_sweep", "nonsense"):
            with self.subTest(declared=declared):
                set_shot(camera_move=declared, endpoint_delta_type="same_frame_acting")
                cli(*command, "--planned-view", "locked_still", expected=2)
        # A new spec that already declares a view must supply the matching endpoint type.
        set_shot(camera_move="locked_still")
        cli(*command, "--planned-view", "locked_still", expected=2)

    def test_handoff_binds_the_shot_both_endpoints_and_the_view(self):
        handoff = self.root / HANDOFF_RECEIPT
        handoff.parent.mkdir(parents=True)
        files = {}
        for key in ("lock", "pan", "end"):
            for side in ("first", "last"):
                rel = f"frames/{key}/{side}.png"
                frame = self.root / rel
                frame.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (1920, 1080), (45 + len(files), 80, 120)).save(frame)
                files[rel] = hash_file(frame)
        record = {"author": "甲", "title": "过门", "format": HANDOFF_FORMAT, "status": "verified",
                  "technical": {"size": [1920, 1080]}, "files_sha256": files,
                  "orders": {"recitation": ["lock", "pan", "end"]},
                  "visual": {"camera_moves": {"lock": "locked_still", "pan": "pan_sweep"}}}

        def save():
            record["preview_id"] = preview_id(record, files)
            handoff.write_text(json.dumps(record), encoding="utf-8")

        def prompt(start, end, *extra, expected=0):
            return cli("gen_ltx2_i2v.py", "--image", self.root / "frames" / start, "--end-image",
                       self.root / "frames" / end, "--print-prompt", "--output", self.root / "test.mp4",
                       "--prompt", "The boat glides leftward.", *extra, expected=expected)

        save()
        self.assertIn(view_direction("pan_sweep"), prompt("pan/first.png", "pan/last.png"))
        old_spec = self.root / "legacy-spec.json"
        old_spec.write_text(json.dumps({"shots": [{"key": "pan"}]}), encoding="utf-8")
        self.assertIn(view_direction("pan_sweep"), prompt("pan/first.png", "pan/last.png",
                                                         "--shot", "pan", "--continuity-spec", old_spec))
        for first, last in (("pan/first.png", "lock/last.png"), ("pan/last.png", "pan/last.png")):
            prompt(first, last, expected=2)
        prompt("pan/first.png", "pan/last.png", "--planned-view", "locked_still", expected=2)
        with self.assertRaises(ValueError):
            bind_approved_moves([{"keyframe": "pan", "camera_move": "locked_still"}], record["visual"]["camera_moves"])
        record["visual"].pop("camera_moves")
        save()
        original = handoff.read_bytes()
        prompt("lock/first.png", "lock/last.png", expected=2)
        prompt("lock/first.png", "lock/last.png", "--planned-view", "locked_still")
        self.assertEqual(handoff.read_bytes(), original)

    def test_distinguishes_set_evidence_from_local_motion_without_requiring_parallax_everywhere(self):
        for move in ALLOWED_CAMERA_MOVES:
            allowed = {"locked_still": ["fixed"], "rack_focus": ["focus_transfer"],
                       "pan_sweep": ["sweep"], "tilt_follow": ["sweep"]}.get(
                           move, ["perspective", "occlusion", "parallax"])
            for behavior in allowed:
                require_view(move, example(move, behavior), move)
            for bad in ["object_only", "zoom_only", "unknown"] + (["fixed"] if move != "locked_still" else []):
                with self.assertRaises(ValueError):
                    require_view(move, example(move, bad), move)
        row = example("locked_still", "fixed")
        for field, values in (("subject_grounded", [1, "true", False]), ("result", ["failed", "pending"]),
                              ("landmark_a", ["-", "？", "未通过。", "未核实", "无法判断", "FAIL", "通过", row["subject"]])):
            for value in values:
                with self.assertRaises(ValueError):
                    require_view("locked_still", {**row, field: value}, "hold")

    def test_first_stage_refuses_missing_review_and_reuses_only_a_matching_reviewed_master(self):
        master = self.root / "episode.mp4"
        master.write_bytes(b"test media")
        dest = self.root / "review"
        args = ["stage", "--master", master, "--slug", "episode"]
        env = {k: v for k, v in os.environ.items() if not k.startswith("POETRY_VIDEO_")}
        env["POETRY_VIDEO_REVIEW_DIR"] = str(dest)
        cli("deliver_episode.py", *args, expected=2, env=env)
        self.assertFalse((dest / "episode").exists())
        reviewed_index(master, self.root, keys=["gate", "shore"])
        cli("deliver_episode.py", *args, "--qa-dir", self.root, env=env)
        cli("deliver_episode.py", *args, env=env)
        staged = dest / "episode"
        digest = hash_file(master)
        handoff = self.root / "handoff.json"
        for plan in ({"orders": {"recitation": ["gate", "shore", "river"]}},
                     {"orders": {"recitation": ["gate", "shore"]}, "visual": {"camera_moves": {"gate": "slow_dolly_in"}}}):
            handoff.write_text(json.dumps(plan), encoding="utf-8")
            with self.assertRaises(ValueError):
                stage_camera([master], [], handoff, staged, {master.name: digest})
        (staged / "qa" / "episode_cuts.json").unlink()
        cli("deliver_episode.py", *args, expected=2, env=env)
        master.write_bytes(b"new render")
        cli("deliver_episode.py", *args, "--qa-dir", self.root, expected=2, env=env)
        self.assertEqual(hash_file(staged / master.name), digest)

    def test_encoded_frames_must_belong_to_this_shot_and_this_edition(self):
        master = self.root / "master.mp4"
        master.write_bytes(b"fixture")
        report = json.loads(reviewed_index(master, self.root, keys=["near", "far"]).read_text())
        require_master_view(master, report)
        for frame in (0, 29, 30, 50, 1000, True, 4.0):
            report["camera_review"]["shots"][0]["interior_frame"] = frame
            with self.assertRaises(ValueError):
                require_master_view(master, report)
        report["camera_review"]["shots"][0]["interior_frame"] = 14
        report["camera_review"]["shots"].pop()
        with self.assertRaises(ValueError):
            require_master_view(master, report)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires ffmpeg/ffprobe")
    def test_real_motion_cli_and_build_cannot_convert_a_clean_cadence_to_an_approved_view(self):
        import numpy as np
        background = np.random.default_rng(123).integers(30, 150, (270, 600, 3), dtype="uint8")
        for scene in ("locked", "jump", "pan"):
            video = self.root / f"{scene}.mp4"
            frames = []
            for i in range(120):
                origin = i if scene == "pan" else 0
                f = background[:, origin:origin + 480].copy()
                x = 12 + i * 2 - (69 if scene == "jump" and i >= 61 else 0)
                f[105:165, x:x + 52] = [242, 206, 33]
                frames.append(f)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "480x270",
                            "-r", "30", "-i", "pipe:0", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                            str(video)], input=np.asarray(frames).tobytes(), check=True)
            args = ["check_consistency.py", "motion", video, "--fps", "30"]
            if scene == "pan":
                # The existing stability estimator treats sustained travel as shake.
                # The permitted flag affects only that check, not camera evidence.
                args.append("--allow-camera-shake")
            tech = json.loads(cli(*args))
            self.assertEqual(tech["scope"], "technical_stability_only")
            self.assertEqual(tech["clips"][0]["camera_execution"], "pending")
            rowfile = self.root / "review.json"
            move = "pan_sweep" if scene == "pan" else "locked_still"
            row = dict(pending_view(video), **example(move, "sweep" if scene == "pan" else "fixed"),
                       continuous=scene != "jump", watched_1x=True, interior_frame=61)
            if scene == "pan":
                row.update(landmark_a="Left texture exits left.", landmark_b="Right texture follows left.")
            rowfile.write_text(json.dumps(row))
            flags = ["--camera-move", move, "--camera-review", rowfile]
            cli(*args, *flags, expected=1 if scene == "jump" else 0)
            if scene != "locked":
                continue
            cli(*args, "--camera-move", "lateral_track", expected=1)
            rowfile.write_text(json.dumps(dict(row, observed_move="lateral_track")))
            cli(*args, "--camera-move", "lateral_track", "--camera-review", rowfile, "--allow-camera-shake", expected=1)
            fragmented = self.root / "stream.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-c", "copy",
                            "-movflags", "frag_keyframe+empty_moov", str(fragmented)], check=True)
            self.assertEqual(builder._frame_count(fragmented), 120)
            shot = {"file": video.name, "camera_move": move, "camera_review": row}
            plan = {"clips_dir": str(self.root), "shots": [shot], "allow_fps_conversion": True}
            def build():
                builder.build_base_video(plan, [(0, 3)], 3, self.root / "out.mp4", self.root)
            shot.update(file=fragmented.name, camera_review=dict(row, sha256=hash_file(fragmented)))
            with patch.object(builder, "stabilize_and_conform", side_effect=RuntimeError("reached conform")):
                with self.assertRaisesRegex(RuntimeError, "reached conform"):
                    build()
                shot["camera_review"]["interior_frame"] = 99999
                with self.assertRaisesRegex(ValueError, "interior_frame"):
                    build()
            shot["file"] = video.name
            for change in ({"sha256": "0" * 64}, {"interior_frame": 119}, {"watched_1x": 1}):
                shot["camera_review"] = {**row, **change}
                with self.assertRaises(ValueError):
                    build()
            shot["camera_review"] = row
            info = dict(actual_dur_s=3, src_fps=30, stretch_ratio=1, temporal_blend=False, stabilize="off")
            with patch.object(builder, "stabilize_and_conform", return_value=info), \
                    patch.object(builder.subprocess, "check_output", return_value=b"120"), \
                    patch.object(builder, "probe_dur", return_value=4), patch.object(builder, "probe_fps", return_value=30), \
                    patch.object(builder.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, '{"clips":[]}')):
                with self.assertRaisesRegex(RuntimeError, "MOTION GATE FAILED"):
                    build()
            builder.write_cut_review(video, self.root, [shot], [])
            index = json.loads((self.root / "locked_cuts.json").read_text())
            with self.assertRaises(ValueError):
                require_master_view(video, index)
