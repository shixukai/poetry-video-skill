"""A synthetic encoded review for tests of unrelated delivery gates."""
import hashlib
import json


def reviewed_index(master, directory, keys=(None,), **extra):
    shot = {"file": "fixture.mp4", "planned": "locked_still", "observed_move": "locked_still",
            "set_behavior": "fixed", "continuous": True, "subject_grounded": True,
            "landmark_a": "Left hinge keeps its edge.", "landmark_b": "Top sill stays level.",
            "subject": "The visitor turns to the door."}
    files = [f"fixture{i}.mp4" for i in range(len(keys))]
    shots = [dict(shot, file=f, keyframe=k, interior_frame=i * 30 + 12) for i, (f, k) in enumerate(zip(files, keys))]
    record = {"master": master.name, "master_frame_count": 30 * len(keys),
              "cuts": [{"from": a, "to": b, "master_cut_frame": i * 30}
                       for i, (a, b) in enumerate(zip(files, files[1:]), 1)],
              "camera_files": files, **extra,
              "camera_review": {"sha256": hashlib.sha256(master.read_bytes()).hexdigest(),
                                "watched_1x": True, "shots": shots}}
    path = directory / f"{master.stem}_cuts.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return path
