"""Still-frame inspection sheets and content-bound visual review decisions."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageFont

from preprocess import read_json, require, write_json
from storyboard import STORYBOARD_NAME


def file_hash(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda: stream.read(1 << 20), b""):
            sha.update(buf)
    return sha.hexdigest()


def fingerprint(*values):
    data = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def check_image(path, size):
    with Image.open(path) as img:
        require(img.format == "PNG" and img.size == size, f"Expected {size[0]}x{size[1]} PNG: {path}")
        require(getattr(img, "n_frames", 1) == 1, f"Expected a single still: {path}")
        img.load()
        if "A" in img.getbands() or "transparency" in img.info:
            require(img.convert("RGBA").getchannel("A").getextrema() == (255, 255),
                    f"Visible transparency in a full-bleed frame: {path}")
        return hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()


def board_font(root):
    path = root.parent / "shared" / "assets" / "fonts" / "LXGWWenKai-Regular.ttf"
    if path.is_file():
        return ImageFont.truetype(str(path), 19)
    try:
        return ImageFont.truetype("msyh.ttc", 18)
    except OSError:
        return ImageFont.load_default()


def make_boards(group, rows, qa, root):
    width, height, heading, rows_per_page = 448, 252, 32, 4
    pages = []
    font = board_font(root)
    for start in range(0, len(rows), rows_per_page):
        batch = rows[start:start + rows_per_page]
        page = Image.new("RGB", (2 * width, (height + heading) * len(batch)), "#20252a")
        draw = ImageDraw.Draw(page)
        for pos, row in enumerate(batch):
            top = pos * (height + heading)
            for side, (label, path) in enumerate((row["left"], row["right"])):
                left = side * width
                draw.text((left + 8, top + 4), label, font=font, fill="#f6f3ea")
                with Image.open(path) as im:
                    page.paste(im.convert("RGB").resize((width, height), Image.Resampling.LANCZOS), (left, top + heading))
        name = f"{group}-{start // rows_per_page + 1:02d}.jpg"
        page.save(qa / name, quality=90)
        pages.append(name)
    return pages


def review_frames(command, episode, qa, root, shots, orders, size, bible, refs, *, storyboard_name=STORYBOARD_NAME):
    reference_signature = fingerprint(bible, sorted(file_hash(path) for path in refs))
    usage = defaultdict(list)
    for edition, order in orders.items():
        for row in order:
            usage[row["key"]].append((edition, row["beat"], row["script"]))
    groups = {"pairs": []}
    frame_files, frame_hashes, shot_signatures = {}, {}, {}
    for key, shot in shots.items():
        files, pixels = {}, {}
        for side in ("first", "last"):
            path = episode / "frames" / key / f"{side}.png"
            pixels[side] = check_image(path, size)
            files[side] = path
            frame_hashes[path.relative_to(episode).as_posix()] = file_hash(path)
        hold_reason = shot.get("hold_reason")
        require(pixels["first"] != pixels["last"] or (isinstance(hold_reason, str) and hold_reason.strip()),
                f"{key}: identical endpoint pixels; provide the intended motion or document a deliberate hold")
        frame_files[key] = files
        shot_signatures[key] = fingerprint(shot, usage[key], reference_signature)
        groups["pairs"].append({
            "id": f"shot/{key}", "sig": fingerprint(shot_signatures[key], pixels),
            "left": (f"{key}  FIRST", files["first"]), "right": (f"{key}  LAST", files["last"]),
            "context": {"scene": shot["scene"], "action": shot.get("action"), "entry": shot.get("entry_state", {}),
                        "exit": shot.get("exit_state", {}), "script": usage[key]},
        })
    for edition, order in orders.items():
        rows = []
        for outgoing, incoming in zip(order, order[1:]):
            a, b = outgoing["key"], incoming["key"]
            left, right = frame_files[a]["last"], frame_files[b]["first"]
            hashes = [frame_hashes[p.relative_to(episode).as_posix()] for p in (left, right)]
            signature_inputs = [shot_signatures[a], shot_signatures[b], hashes]
            reason = incoming.get("cut_reason")
            if reason:
                signature_inputs.append(reason)
            rows.append({
                "id": f"{edition}/{a}/{b}", "sig": fingerprint(*signature_inputs),
                "left": (f"{a}  LAST", left), "right": (f"{b}  FIRST", right),
                "context": {"from_scene": shots[a]["scene"], "to_scene": shots[b]["scene"],
                            "transition": shots[b].get("continuity_break"), "cut_reason": reason, "from_script": outgoing["script"],
                            "to_script": incoming["script"]},
            })
        groups[f"cuts-{edition}"] = rows

    decisions_path = qa / "review.json"
    old_rows = read_json(decisions_path)["rows"] if decisions_path.is_file() else []
    old = {row["id"]: row for row in old_rows}
    require(len(old) == len(old_rows), "Duplicate row ID in the review record")
    expected = [row for group in groups.values() for row in group]
    expected_ids = {row["id"] for row in expected}
    if command == "review":
        decisions, pages = [], {}
        for group, rows in groups.items():
            pages[group] = make_boards(group, rows, qa, root)
            for row in rows:
                prior = old.get(row["id"], {})
                if prior.get("signature") != row["sig"]:
                    prior = {}
                decisions.append({"id": row["id"], "signature": row["sig"], "context": row["context"],
                                  "result": prior.get("result", "pending"), "observation": prior.get("observation", "")})
        write_json(decisions_path, {"boards": pages, "rows": decisions})
        return {"status": "awaiting_visual_review", "record": str(decisions_path), "boards": pages}

    require(set(old) == expected_ids, "Missing or outdated review rows. Run review before verify.")
    failed = []
    for row in expected:
        decision = old[row["id"]]
        observation = decision.get("observation")
        if (decision.get("signature") != row["sig"] or decision.get("result") != "pass"
                or not isinstance(observation, str) or not observation.strip()):
            failed.append(row["id"])
    require(not failed, "Pending, rejected or changed rows: " + ", ".join(failed))
    project = read_json(episode / "preprocess.json")
    receipt = {"status": "verified", "verified_at": datetime.now(timezone.utc).isoformat(),
               "author": project["author"], "title": project["title"], "keyframes_spec": project["keyframes_spec"],
               "edit_lists": {e: project["editions"][e]["manifest"] for e in orders}, "storyboard": storyboard_name,
               "visual_record": "qa/preprocess/review.json",
               "technical": {"unique_shots": len(shots), "image_count": len(frame_hashes), "size": list(size)},
               "visual": {"pair_reviews": len(shots), "cut_reviews": {e: len(o) - 1 for e, o in orders.items()}},
               "orders": {e: [r["key"] for r in order] for e, order in orders.items()}, "sha256": frame_hashes}
    write_json(qa / "handoff.json", receipt)
    return receipt
