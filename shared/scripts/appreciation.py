"""Check the spoken script and its editor's close-reading notes before drawing or recording."""
import json
import re

from episode_standards import (EDIT_FILES, POLYPHONE_TAG_RE, RECITATION_ROLES, STORYBOARD_NAME,
                               find_preprocess_handoff, hash_file, resolve_cadence, screen_script_text,
                               verse_characters, voice_offset_s)


# Editorial targets for the entire appreciation cut, independent of the TTS cadence tiers.
APPRECIATION_TIERS = {
    "light": ("轻赏析", 60, 90),
    "standard": ("常规赏析", 120, 180),
    "deep": ("深度赏析", 180, 300),
    "extended": ("长篇精品", 300, None),
}


def appreciation_timing(job, manifest, focus):
    """Estimate elapsed time up to commentary, through commentary and to the end of the card."""
    tier = focus.get("tier", "standard")
    label, low, high = APPRECIATION_TIERS[tier]
    segments = job["segments"]
    counts = [len(re.findall(r"[\u4e00-\u9fff]", s["text"])) for s in segments]
    total = sum(n for n, s in zip(counts, segments) if s["role"] == "narration")
    lead, commentary = voice_offset_s(manifest), 0.0
    for i, (n, segment) in enumerate(zip(counts, segments)):
        role = segment["role"]
        cadence = resolve_cadence(role, narration_hanzi=total, job=job, seg=segment)
        # The target rate covers a spoken segment including internal breaths.
        seconds = n / cadence["ideal_cps"]
        if i + 1 < len(segments):
            seconds += float(segment.get("gap_after", 0.55))
        if role == "narration":
            commentary += seconds
        else:
            lead += seconds
    # The builder uses the last speech end, ignoring the last segment's trailing gap.
    closing = 0.55 + float(manifest.get("finale_hold_s", 6.8))
    estimate = round(lead + commentary + closing, 2)
    fit = "within"
    if high is not None and estimate > high:
        fit = "above"
    elif estimate < low or (high is None and estimate == low):
        fit = "below"
    return {"tier": tier, "label": label, "target_s": [low, high], "fit": fit,
            "narration_hanzi": total, "narration_start_s": round(lead, 2),
            "narration_s": round(commentary, 2), "closing_s": round(closing, 2),
            "estimated_total_s": estimate}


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


def opening_selection(manifest):
    # An absent field identifies old, uninterrupted readings without a spoken title.
    return manifest.get("work_form", "poem"), manifest.get("opening_quote", "")


def check_opening(segments, manifest, project=None):
    """Enforce one title and author, then the full original in the same voice."""
    project = project or {}
    roles = [seg["role"] for seg in segments]
    if "opening_quote" not in manifest:
        if not project.get("opening_selection_required") and not {"credit", "quote"}.intersection(roles):
            return None
        raise ValueError("Set opening_quote to null in both edits for the title and author opening")
    form, selected = opening_selection(manifest)
    if form not in ("poem", "ci", "prose"):
        raise ValueError("work_form must be poem, ci or prose")
    if selected is not None or "quote" in roles:
        raise ValueError("Remove the opening excerpt and set opening_quote to null in both edits")
    if voice_offset_s(manifest) != 0:
        raise ValueError("Set voice_offset_s to 0 for the spoken opening")
    if (roles[:2] != ["credit", "poem"] or "credit" in roles[2:]
            or any(beat_number(seg["beat"]) != 1 for seg in segments[:2])):
        raise ValueError("Start beat 1 with one credit and the first poem segment, then read in order")
    card = manifest.get("full_poem_finale") or {}
    title = card.get("title") or project.get("title", "")
    attribution = card.get("author") or project.get("author", "")
    author = attribution.rsplit("·", 1)[-1].strip()
    if not title or not author or verse_characters(segments[0]["text"]) != verse_characters(title + author):
        raise ValueError("The credit must say the title followed by the author, without dynasty or commentary")
    if "shots" in manifest or "verse_overlays" in manifest:
        overlays = manifest.get("verse_overlays", [])
        titled = [ov for ov in overlays if ov.get("title") and not ov.get("pin_only")]
        first = [ov for ov in overlays if beat_number(ov.get("beat")) == 1]
        if (len(titled) != 1 or first != titled
                or verse_characters(titled[0]["title"]) != verse_characters(title)
                or verse_characters(titled[0].get("author", "")) != verse_characters(attribution)):
            raise ValueError("Show the title and attribution in one beat 1 panel in verse_overlays")
        start = "".join(seg["text"] for seg in segments if seg["role"] == "poem" and beat_number(seg["beat"]) == 1)
        if verse_characters("".join(first[0].get("columns", []))) != verse_characters(start):
            raise ValueError("Beat 1 verse_overlays must match the first full-text beat without an extra excerpt")
    return opening_selection(manifest)


def check_approved_opening(manifest, manifest_dir, edition):
    """Compare the spoken opening with the signed preprocessing edit."""
    receipt = find_preprocess_handoff(manifest, manifest_dir)
    if receipt is None:
        return
    record = json.loads(receipt.read_text(encoding="utf-8-sig"))
    if record.get("status") != "verified":
        return
    name = record.get("edit_lists", {}).get(edition, EDIT_FILES[edition])
    path = receipt.parents[2] / name
    expected = record.get("files_sha256", {}).get(name)
    if not expected and not path.is_file() and "opening_quote" not in manifest:
        return
    if expected and hash_file(path) != expected:
        raise ValueError(f"The approved edit failed SHA-256 verification: {path}")
    approved = json.loads(path.read_text(encoding="utf-8-sig"))
    if opening_selection(approved) != opening_selection(manifest):
        raise ValueError("The spoken opening differs from the approved storyboard. Revise the preprocessing edit first.")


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
        elif role not in RECITATION_ROLES or narration:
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


def check_focus(focus, passages, spoken):
    """Check source and ending evidence. The writer judges emotion, progression and emphasis."""
    tier = focus.get("tier", "standard")
    if not isinstance(tier, str) or tier not in APPRECIATION_TIERS:
        raise ValueError("appreciation_review.focus.tier must be one of " + ", ".join(APPRECIATION_TIERS))
    for field in ("emotion", "question", "progression", "phrase", "landing"):
        value = focus.get(field)
        if (not isinstance(value, str) or not value.strip() or value.strip() in ("待补", "待定", "TODO")
                or re.search(r"<[^<>]+>|[\r\n]", value)):
            raise ValueError(f"appreciation_review.focus.{field}: write a concrete, single-line editorial note")
    phrase = verse_characters(focus["phrase"])
    if not phrase or not any(phrase in verse_characters(p["verse"]) for p in passages):
        raise ValueError("appreciation_review.focus.phrase must quote the original in one reviewed passage")
    ending = verse_characters(focus["landing"])
    if not ending or not verse_characters(spoken).endswith(ending):
        raise ValueError("appreciation_review.focus.landing must quote the closing words of the narration")


def check_appreciation(script, review, *, require_focus=False):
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
    if (require_focus or "focus" in review) and not isinstance(review.get("focus"), dict):
        raise ValueError("Add appreciation_review.focus for the new script (shared/references/appreciation-script.md).")
    bridge = review.get("opening")
    fields = ("who", "when", "why")
    # The credit already names the poet. A focused reading can enter through the scene.
    if "focus" in review and isinstance(bridge, dict) and "scene" in bridge:
        if script[1][0][0] != "credit":
            raise ValueError("A scene opening needs the spoken title and author before the complete reading")
        fields = ("scene", *(f for f in fields if f in bridge))
    for field in fields:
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
    if "focus" in review:
        check_focus(review["focus"], passages, spoken)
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


def production_review(script, manifest, manifest_dir):
    """Use signed evidence when importing, including its original editorial choices."""
    review = manifest.get("appreciation_review")
    receipt = find_preprocess_handoff(manifest, manifest_dir)
    if receipt is not None:
        record = json.loads(receipt.read_text(encoding="utf-8-sig"))
        folder = receipt.parents[2]
        # The script checker also runs in the author's local workspace before a revised preview exists.
        local_preview = record.get("status") in ("requires_verification", "verified_local")
        if local_preview and not manifest.get("preprocess_handoff") and (folder / "preprocess.json").is_file():
            return review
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
        approved_edit = json.loads(edit.read_text(encoding="utf-8-sig"))
        if opening_selection(approved_edit) != opening_selection(manifest):
            raise ValueError("The spoken opening differs from the confirmed appreciation edit")
        review = approved_edit.get("appreciation_review", review)
    return review


def checked_production_script(segments, manifest, manifest_dir, *, require_focus=False):
    script = script_by_beat(segments, "appreciation")
    check_opening(segments, manifest, {"opening_selection_required": require_focus})
    review = production_review(script, manifest, manifest_dir)
    discussed = check_appreciation(script, review, require_focus=require_focus)
    return discussed, review


def check_production_appreciation(segments, manifest, manifest_dir):
    """Keep the beat-to-verse mapping used by existing production callers."""
    discussed, _ = checked_production_script(segments, manifest, manifest_dir)
    return discussed
