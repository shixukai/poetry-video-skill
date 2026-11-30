"""Check the spoken script and its editor's close-reading notes before drawing or recording."""
import json
import re

from episode_standards import (EDIT_FILES, POLYPHONE_TAG_RE, STORYBOARD_NAME, find_preprocess_handoff, hash_file,
                               screen_script_text, verse_characters)


def beat_number(value):
    if not isinstance(value, (int, str)) or not str(value).strip().isdecimal() or int(value) < 1:
        raise ValueError(f"Invalid beat: {value}")
    return int(value)


def edition_segments(plan):
    jobs = plan.get("jobs") if isinstance(plan, dict) else None
    if not isinstance(jobs, list) or len(jobs) != 1 or not isinstance(jobs[0], dict):
        raise ValueError("Expected one edition-specific text/voice plan")
    segments = jobs[0].get("segments")
    if not isinstance(segments, list) or not all(isinstance(seg, dict) for seg in segments):
        raise ValueError("Expected jobs[0].segments to contain the spoken segments")
    return segments


def script_by_beat(segments, edition):
    by_beat = {}
    narration = []
    previous = 0
    for seg in segments:
        role, beat, text = seg["role"], beat_number(seg["beat"]), seg.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{edition}: empty script beat {beat}")
        if POLYPHONE_TAG_RE.search(text):
            raise ValueError(f"{edition}: polyphone markup leaked into display text on beat {beat}")
        if beat not in (previous, previous + 1):
            raise ValueError(f"{edition}: script beats must be ordered and contiguous")
        if role == "narration":
            if edition != "appreciation" or not by_beat:
                raise ValueError(f"{edition}: expected the full poem first, followed by narration only in appreciation")
            narration.append(text)
        elif role != "poem" or narration:
            raise ValueError(f"{edition}: unexpected role {role!r} at beat {beat}")
        by_beat.setdefault(beat, []).append([role, text])
        previous = beat
    if not by_beat or (edition == "appreciation" and not narration):
        raise ValueError(f"{edition}: missing verse or appreciation narration")
    blocking = [f"{f['category']}: {f['match']}" for f in screen_script_text("\n".join(narration))
                if f["severity"] == "blocking"]
    if blocking:
        raise ValueError(f"{edition}: narration script failed shared channel craft check: " + " | ".join(blocking))
    return by_beat


def narration_by_beat(script):
    narration = {}
    for beat, lines in script.items():
        words = "".join(text.strip() for role, text in lines if role == "narration")
        if words:
            narration[beat] = words
    return narration


def check_appreciation(script, review):
    """Match the editor's evidence to the words the audience will hear. Literary judgment is editorial."""
    narration = narration_by_beat(script)
    spoken = "".join(narration.values())
    if re.search(r"<[^<>]+>", spoken):
        raise ValueError("Replace the placeholders in the appreciation narration with recordable sentences.")
    opening = re.split(r"(?<=[。！？!?])", spoken, maxsplit=1)[0]
    if not spoken[len(opening):].strip("”’」』 \n"):
        raise ValueError("The appreciation narration contains only an opening sentence. Follow the setting with a recordable close reading of the verse.")
    if not isinstance(review, dict):
        raise ValueError("Add appreciation_review to the appreciation edit manifest: mark the opening context "
                         "and quote the finished reading of each passage (shared/references/appreciation-script.md).")
    bridge = review.get("opening")
    for field in ("who", "when", "why"):
        cue = bridge.get(field) if isinstance(bridge, dict) else None
        if not isinstance(cue, str) or not cue.strip() or cue.strip() not in opening:
            raise ValueError(f"appreciation_review.opening.{field}: quote the actual opening sentence: {opening}")

    # A passage can share the bridge's beat, or several delivery segments can share one beat.
    after_bridge = {}
    skip = len(opening)
    for beat, words in narration.items():
        after_bridge[beat] = words[skip:]
        skip = max(0, skip - len(words))
    poem = verse_characters("".join(text for lines in script.values() for role, text in lines if role == "poem"))
    passages = review.get("passages")
    if not isinstance(passages, list) or not passages:
        raise ValueError("appreciation_review.passages: map the poem's movements to their spoken close readings")
    offset = 0
    discussed = {}
    for index, passage in enumerate(passages, 1):
        if not isinstance(passage, dict):
            raise ValueError(f"appreciation_review.passages[{index}]: expected verse, beat and reading")
        verse = passage.get("verse")
        source = verse_characters(verse) if isinstance(verse, str) else ""
        if not source or not poem.startswith(source, offset):
            raise ValueError(f"Passage {index} differs from the recitation. Continue from “{poem[offset:offset+12]}”.")
        beat = beat_number(passage.get("beat"))
        reading = passage.get("reading")
        if (not isinstance(reading, str) or not reading.strip() or reading.strip() not in after_bridge.get(beat, "")
                or verse_characters(reading) in poem):
            raise ValueError(f"For appreciation beat {beat}, quote the words in the narration that explain “{verse}”.")
        discussed.setdefault(beat, []).append(verse)
        offset += len(source)
    if offset != len(poem):
        raise ValueError(f"The appreciation script still needs commentary on the verse starting with “{poem[offset:offset+12]}”.")
    return discussed


def approved_narration(board):
    """Read the spoken blocks of the standard storyboard, including previously delivered editions."""
    lines = board.read_text(encoding="utf-8-sig").splitlines()
    if "## 赏析版" not in lines:
        raise ValueError(f"Missing the approved appreciation edition in {board}")
    approved = {}
    beat = None
    reading = False
    for line in lines[lines.index("## 赏析版") + 1:]:
        if line.startswith("## "):
            break
        if line.startswith("### "):
            heading = re.fullmatch(r"### 第 (\d+) 段", line)
            beat = int(heading[1]) if heading else None
        if reading and line.startswith(">"):
            approved[beat].append(line[1:].strip())
        elif line.strip():
            reading = beat is not None and line == "**赏析旁白**"
            if reading:
                approved.setdefault(beat, [])
    if not approved:
        raise ValueError(f"Missing approved appreciation narration in {board}")
    return {beat: "".join(lines) for beat, lines in approved.items()}


def check_production_appreciation(segments, manifest, manifest_dir):
    script = script_by_beat(segments, "appreciation")
    review = manifest.get("appreciation_review")
    receipt = find_preprocess_handoff(manifest, manifest_dir)
    if receipt is not None:
        record = json.loads(receipt.read_text(encoding="utf-8-sig"))
        folder = receipt.parents[2]
        # The script checker also runs in the author's local workspace before a revised preview exists.
        local_preview = record.get("status") in ("requires_verification", "verified_local")
        if local_preview and not manifest.get("preprocess_handoff") and (folder / "preprocess.json").is_file():
            return check_appreciation(script, review)
        if record.get("status") not in ("verified", "verified_local"):
            raise ValueError(f"The preprocessing handoff requires verification: {receipt}")
        board = folder / record.get("storyboard", STORYBOARD_NAME)
        edit_name = EDIT_FILES["appreciation"]
        edit = folder / record.get("edit_lists", {}).get("appreciation", edit_name)
        for name, path in ((STORYBOARD_NAME, board), (edit_name, edit)):
            expected = record.get("files_sha256", {}).get(name)
            if expected and hash_file(path) != expected:
                raise ValueError(f"The approved storyboard package failed SHA-256 verification: {path}")
        approved = approved_narration(board)
        current = narration_by_beat(script)
        for beat in sorted(approved.keys() | current.keys()):
            if "".join(approved.get(beat, "").split()) != "".join(current.get(beat, "").split()):
                raise ValueError(f"Appreciation beat {beat} differs from the confirmed storyboard. Use the approved text or revise this passage in the preprocessing workspace.")
        review = json.loads(edit.read_text(encoding="utf-8-sig")).get("appreciation_review", review)
    return check_appreciation(script, review)
