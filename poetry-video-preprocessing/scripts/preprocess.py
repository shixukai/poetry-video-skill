"""Deduplicate a poem, validate both shooting orders, and review designed frame pairs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile


EDITIONS = ("recitation", "appreciation")
PREPROCESS_DIR = "POETRY_VIDEO_PREPROCESS_DIR"
DELIVERY_DIRS = ("POETRY_VIDEO_DELIVERY_ROOT", "POETRY_VIDEO_REVIEW_DIR",
                 "POETRY_VIDEO_PUBLISH_DIR", "POETRY_VIDEO_ARCHIVE_DIR")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def path_setting(name):
    if name in os.environ or os.name != "nt":
        return os.environ.get(name, "").strip()
    # An already-running desktop app can predate a change to the Windows user environment.
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, kind = winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return ""
    if kind == winreg.REG_EXPAND_SZ:
        return winreg.ExpandEnvironmentStrings(value).strip()
    return str(value).strip()


def episode_directory(requested):
    if requested.is_absolute():
        return requested.resolve()
    value = path_setting(PREPROCESS_DIR)
    if not value:
        return requested.resolve()
    if len(requested.parts) != 1 or requested.anchor or requested.name == "..":
        legacy = requested.resolve()
        if (legacy / "preprocess.json").is_file() or (legacy / "qa" / "preprocess" / "dedup.json").is_file():
            return legacy
        raise ValueError(f"Supply one episode name under {PREPROCESS_DIR}, or an explicit absolute episode path")
    require(not any(c in requested.name for c in '\\/:*?"<>|') and not requested.name.endswith((" ", ".")),
            f"Invalid episode folder name: {requested.name!r}")
    root = Path(value)
    require(root.is_absolute() and root.is_dir(), f"{PREPROCESS_DIR} is not an accessible absolute directory: {root}")
    root = root.resolve(strict=True)
    episode = (root / requested.name).resolve()
    require(episode.parent == root, f"Episode folder must resolve directly under {PREPROCESS_DIR}: {requested}")
    return episode


def production_root(override):
    here = Path(__file__).resolve().parents[1]
    candidates = [Path(override)] if override else [here.parent, here.parent / "poetry-video-production"]
    for path in candidates:
        if (path / "scripts" / "deliver_episode.py").is_file() and (path / "scripts" / "continuity.py").is_file():
            return path.resolve()
    raise ValueError("Set --production to the poetry-video-production directory.")


def production_query(root, *arguments):
    command = [sys.executable, "-B", "-X", "utf8", str(root / "scripts" / "deliver_episode.py"), *arguments]
    env = os.environ.copy()
    if os.name == "nt" and not any(name in env for name in DELIVERY_DIRS):
        for name in DELIVERY_DIRS:
            value = path_setting(name)
            if value:
                env[name] = value
    proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=env)
    if proc.returncode not in (0, 1) or not proc.stdout.strip():
        raise ValueError(proc.stderr.strip() or f"Production query failed ({proc.returncode})")
    result = json.loads(proc.stdout)
    require(proc.returncode == 0 or result.get("duplicate") is True, "Production query did not complete")
    return result


@contextmanager
def selection_lock(area):
    # Release the OS lock on process exit, including interrupted checks on a shared volume.
    with (area / ".poetry-preprocessing.lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def deduplicate(args, episode, qa, root, area):
    import deliver_episode

    author, title = args.author.strip(), args.title.strip()
    require(author and title, "Author and full poem title are required")
    receipt = {"status": "checking", "author": author, "title": title,
               "checked_at": datetime.now(timezone.utc).isoformat()}
    path = qa / "dedup.json"
    write_json(path, receipt)
    try:
        sources = production_query(root, "status")
        fields = ("review_dir_accessible", "publish_dir_accessible", "archive_dir_accessible", "published_index_exists")
        receipt["sources"] = {key: bool(sources.get(key)) for key in fields}
        missing = [key for key in fields if not receipt["sources"][key]]
        require(not missing, f"Unavailable production sources: {', '.join(missing)}")
        result = production_query(root, "check-duplicate", "--author", author, "--poem-title", title)
        require(result.get("status") in ("clear", "duplicate") and result.get("published_index_exists"),
                "Production index could not be confirmed")
        matches, warnings = list(result["matches"]), list(result["warnings"])
        for folder in sorted(area.iterdir()):
            if not folder.is_dir() or folder.resolve() == episode:
                continue
            other_path = folder / "qa" / "preprocess" / "dedup.json"
            if not other_path.is_file():
                continue
            other = read_json(other_path)
            if other.get("status") != "clear":
                continue
            level = deliver_episode._match_poem(author, title, other["author"], other["title"])
            if level:
                entry = {"source": "preprocessing", "project": folder.name, "author": other["author"],
                         "poem_title": other["title"], "match_type": level}
                (warnings if level == "same_cipai_warning" else matches).append(entry)
        receipt.update(published_index=result["published_index_path"], projects_root=str(area),
                       matches=matches, warnings=warnings)
        if matches:
            receipt["status"] = "duplicate"
        elif warnings and not (args.distinction or "").strip():
            receipt["status"] = "needs_comparison"
        else:
            receipt["status"] = "clear"
            if warnings:
                receipt["distinction"] = args.distinction.strip()
    except (OSError, KeyError, ValueError) as exc:
        receipt.update(status="unverified", reason=str(exc))
    write_json(path, receipt)
    return receipt


def beat_number(value):
    require(not isinstance(value, bool), f"Invalid beat: {value}")
    if not isinstance(value, (int, str)) or not str(value).strip().isdigit() or int(value) < 1:
        raise ValueError(f"Invalid beat: {value}")
    return int(value)


def edition_plan(edition, config, episode, shots):
    manifest_path = episode / config["manifest"]
    manifest = read_json(manifest_path)
    voice_path = (episode / config["voice_plan"] if config.get("voice_plan")
                  else manifest_path.parent / manifest["voice_plan_json"])
    jobs = read_json(voice_path)["jobs"]
    require(len(jobs) == 1, f"{edition}: expected one edition-specific text/voice plan")
    segments = jobs[0]["segments"]
    roles = [s["role"] for s in segments]
    require(roles and set(roles) <= {"poem", "narration"} and "poem" in roles, f"{edition}: missing verse or invalid roles")
    if edition == "recitation":
        require("narration" not in roles, "recitation: expected poem beats")
    else:
        require("narration" in roles and "poem" not in roles[roles.index("narration"):],
                "appreciation: expected the full poem followed by narration")
    by_beat = {}
    for seg in segments:
        beat = beat_number(seg["beat"])
        require(isinstance(seg.get("text"), str) and seg["text"].strip(), f"{edition}: empty script beat {beat}")
        by_beat.setdefault(beat, []).append([seg["role"], seg["text"]])
    ordered_beats = [beat_number(s["beat"]) for s in segments]
    require(ordered_beats == sorted(ordered_beats) and list(by_beat) == list(range(1, len(by_beat) + 1)),
            f"{edition}: script beats must be ordered and contiguous")
    rows = manifest["shots"]
    require(isinstance(rows, list) and rows, f"{edition}: empty shot list")
    require(rows[-1].get("span") == "finale" and sum(r.get("span") == "finale" for r in rows) == 1,
            f"{edition}: expected one dedicated closing shot at the end")
    order, beats = [], []
    for row in rows:
        key = row.get("keyframe")
        require(key in shots, f"{edition}: unknown shot key {key!r}")
        ref = shots[key]
        require(ref.get("continuity", True) and not ref.get("reference_only"), f"{edition}: reference {key} is not a shot")
        require(not row.get("scene") or row["scene"] == ref.get("scene"), f"{edition}: scene mismatch for {key}")
        beat = "finale" if row.get("span") == "finale" else beat_number(row.get("beat"))
        if beat != "finale":
            require(beat in by_beat, f"{edition}: {key} uses unknown beat {beat}")
            beats.append(beat)
        order.append({"key": key, "beat": beat, "script": by_beat.get(beat, [])})
    require(set(beats) == set(by_beat) and beats == sorted(beats),
            f"{edition}: uncovered or out-of-order script beats; missing {sorted(set(by_beat) - set(beats))}")
    require(len({r["key"] for r in order}) == len(order), f"{edition}: repeated shot; use a distinct key for distinct action")
    verse = unicodedata.normalize("NFKC", "".join(s["text"] for s in segments if s["role"] == "poem"))
    return order, "".join(char for char in verse if not char.isspace() and not unicodedata.category(char).startswith("P"))


def load_plan(episode, qa, check_files):
    import continuity

    config = read_json(episode / "preprocess.json")
    receipt = read_json(qa / "dedup.json")
    require(receipt.get("status") == "clear" and
            (receipt.get("author"), receipt.get("title")) == (config["author"], config["title"]),
            "Run dedup for this exact episode before planning or generating frames")
    spec_path = episode / config["keyframes_spec"]
    spec, bible, bible_path = continuity.load_spec_and_bible(spec_path)
    require(bible and spec.get("style_anchor"), "The continuity bible and channel style reference are required")
    for field in ("style_anchor", "char_sheet"):
        if spec.get(field):
            spec[field] = str((spec_path.parent / spec[field]).resolve())
    shots = {}
    for shot in spec["shots"]:
        key = shot["key"]
        require(isinstance(key, str) and bool(key.strip()) and key not in (".", "..") and
                not any(c in key for c in '\\/:*?"<>|') and key not in shots, f"Invalid or duplicate shot key: {key!r}")
        shots[key] = shot
    plans = {ed: edition_plan(ed, config["editions"][ed], episode, shots) for ed in EDITIONS}
    require(plans["recitation"][1] == plans["appreciation"][1], "The two editions contain different recited verse")
    orders = {ed: result[0] for ed, result in plans.items()}
    used = {r["key"] for order in orders.values() for r in order}
    expected = {key for key, s in shots.items() if s.get("continuity", True) and not s.get("reference_only")}
    require(used == expected, f"Shots absent from both edit lists: {sorted(expected - used)}")

    # Keep masters and references available to the production linter, but never
    # interpret an unused reference as part of the edition's action timeline.
    facts = sorted({fact for shot in shots.values() for side in ("entry_state", "exit_state")
                    if isinstance(shot.get(side), dict) for fact in shot[side]})
    for edition, order in orders.items():
        keys = [r["key"] for r in order]
        context = [shots[k] for k in keys]
        for key, shot in shots.items():
            if key not in keys:
                context.append({**shot, "continuity_break": "Reference outside this edit", "reset_facts": facts})
        report = continuity.lint({**spec, "shots": context}, bible, bible_path=bible_path, check_files=check_files)
        require(not report["issues"], f"{edition}: " + " | ".join(report["issues"]))
    width, height = config.get("size", [1920, 1080])
    require(all(type(n) is int and n > 0 for n in (width, height)) and width * 9 == height * 16,
            "Use a positive 16:9 delivery size")
    refs = {Path(spec[field]) for field in ("style_anchor", "char_sheet") if spec.get(field)}
    for entity in [*bible.get("characters", {}).values(), *bible.get("items", {}).values()]:
        if entity.get("sheet"):
            refs.add(bible_path.parent / entity["sheet"])
    if bible.get("item_sheet"):
        refs.add(bible_path.parent / bible["item_sheet"])
    for scene in bible.get("scenes", {}).values():
        master = scene.get("master")
        if scene.get("master_image"):
            refs.add(bible_path.parent / scene["master_image"])
        elif master in used:
            refs.add(episode / "frames" / master / "first.png")
        elif master:
            refs.add(spec_path.parent / spec.get("out_dir", "keyframes") / f"{master}.jpg")
    return {k: shot for k, shot in shots.items() if k in used}, orders, (width, height), bible, refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("dedup", "plan", "review", "verify"):
        p = sub.add_parser(name)
        p.add_argument("episode", type=Path, help=f"Episode name under {PREPROCESS_DIR} or an explicit workspace path")
        p.add_argument("--production", type=Path, help="Optional explicit path to the production skill")
        if name == "dedup":
            p.add_argument("--author", required=True)
            p.add_argument("--title", required=True)
            p.add_argument("--distinction", help="First-line or textual evidence distinguishing a same-cipai warning")
    args = parser.parse_args()
    qa = None
    try:
        episode = episode_directory(args.episode)
        qa = episode / "qa" / "preprocess"
        if args.command in ("dedup", "review", "verify") and (qa / "handoff.json").exists():
            write_json(qa / "handoff.json", {"status": "requires_verification"})
        root = production_root(args.production)
        sys.path.insert(0, str(root / "scripts"))
        if args.command == "dedup":
            area = episode.parent
            area.mkdir(parents=True, exist_ok=True)
            with selection_lock(area):
                report = deduplicate(args, episode, qa, root, area)
        else:
            shots, orders, size, bible, refs = load_plan(episode, qa, args.command != "plan")
            if args.command == "plan":
                report = {"status": "planned", "unique_shots": len(shots), "required_images": 2 * len(shots),
                          "orders": {e: [{"key": r["key"], "beat": r["beat"]} for r in rows] for e, rows in orders.items()}}
            else:
                from frame_review import review_frames
                report = review_frames(args.command, episode, qa, root, shots, orders, size, bible, refs)
        print(json.dumps({"episode_dir": str(episode), **report}, ensure_ascii=False, indent=2))
        return 0 if report["status"] in ("clear", "planned", "awaiting_visual_review", "verified") else 1
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        if args.command == "dedup" and qa is not None and qa.exists():
            write_json(qa / "dedup.json", {"status": "unverified", "author": args.author,
                                          "title": args.title, "reason": str(exc)})
        print(json.dumps({"status": "error", "detail": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
