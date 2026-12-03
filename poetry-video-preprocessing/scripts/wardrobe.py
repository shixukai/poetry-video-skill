"""Bind an editorial reading of the poem to the worn garment and its visible shot."""
import re

import continuity
from appreciation import edition_segments
from preprocess import read_json


# A backstop for explicit textile/garment compounds in existing plans. The
# editor also records unlisted terms and distinguishes literal from figurative uses.
NAMED_GARMENT = re.compile(
    r"[罗羅纱紗绮綺绫綾绣繡锦錦素缟縞布麻青白红紅绿綠紫绯緋][裳裙衫襦袍衣冠帽履袜襪]"
    r"|[狐貂羊]裘|[蓑铁鐵征缁緇]衣|短褐|鹤氅|鶴氅|芒鞋|箬笠"
)
# Check the high-confidence features of a literal garment in either prompt language.
# The chosen colour, fastening and staging remain with the episode's editor.
FABRIC_AND_FORM = (
    (r"[罗羅]", r"[罗羅纱紗]|绞经|絞經|gauze|leno|open[- ]weave|(?:sheer|openwork) silk", "silk gauze"),
    (r"[锦錦]", r"[锦錦]|brocade|(?:patterned|figured|woven-pattern) silk", "brocade"),
    (r"貂", r"貂|marten|sable", "marten fur"),
    (r"裙|[罗羅]裳", r"[裳裙]|下[衣装裝]|skirt|lower garment", "lower garment"),
    (r"帽", r"帽|头冠|頭冠|headwear|headpiece|headdress|cap\b|hat\b", "headwear"),
    (r"裘", r"[裘氅]|外[衣套袍]|皮[袍衣]|coat|cloak|mantle|robe|fur outer", "fur outer garment"),
)
HANDLING_VERB = r"(?:解|脱|脫|换|換|拢|攏|卸|掀|撩|[挽提]起|[披穿系繫]上)(?:[开開下上起去]|一[件袭襲身])?"


def worn_readings(bible, character, state):
    return [r for r in bible.get("wardrobe_readings", [])
            if r.get("character") == character and r.get("state", "default") == state]


def shot_readings(bible, key):
    return [r for r in bible.get("wardrobe_readings", []) if key in r.get("shots", {})]


def edition_manifest(episode, edition):
    path = episode / edition["manifest"] if edition.get("manifest") else None
    return read_json(path) if path and path.is_file() else {}


def original_verse(episode, edition, manifest):
    if edition.get("voice_plan"):
        path = episode / edition["voice_plan"]
    elif manifest.get("voice_plan_json"):
        path = (episode / edition["manifest"]).parent / manifest["voice_plan_json"]
    else:
        return "", []
    poem, spans = "", []
    if path.is_file():
        for segment in edition_segments(read_json(path)):
            if segment["role"] == "poem":
                start = len(poem)
                poem += segment["text"]
                spans.append((start, len(poem), int(segment["beat"])))
    return poem, spans


def passage_shots(quote, poem, spans, rec, app):
    # A quoted phrase can straddle two recordings or recur at a later beat.
    beats = set()
    for match in re.finditer(re.escape(quote), poem):
        beats.update(beat for start, end, beat in spans if start < match.end() and end > match.start())
    discussed = {int(p["beat"]) for p in app.get("appreciation_review", {}).get("passages", [])
                 if quote in p["verse"]}
    return ({s["keyframe"] for s in rec.get("shots", []) if int(s.get("beat") or 0) in beats}
            | {s["keyframe"] for s in app.get("shots", []) if int(s.get("beat") or 0) in discussed})


def check_literal(label, quote, detail, witnesses, shots, poem, spans, rec, app, on_camera):
    relevant = passage_shots(quote, poem, spans, rec, app).intersection(witnesses)
    if not relevant:
        raise ValueError(f"{label}: show the named garment in a shot reading or discussing {quote!r}")
    for term in NAMED_GARMENT.findall(quote):
        for source_word, feature, description in FABRIC_AND_FORM:
            if re.search(source_word, term) and not all(re.search(feature, text, re.IGNORECASE) for text in (detail, on_camera)):
                raise ValueError(f"{label}: the bound detail for {term!r} must describe its {description}")
        # Quoting only the noun cannot drop a handling verb in its source phrase.
        for verb in re.finditer(HANDLING_VERB + re.escape(term), poem):
            phrase = verb.group()
            if phrase in quote or quote in phrase:
                handling = relevant.intersection(passage_shots(phrase, poem, spans, rec, app))
                if not any(witnesses[k] in (shots[k].get("storyboard", {}).get("action") or "") for k in handling):
                    raise ValueError(f"{label}: quote the visible handling of {phrase!r} from its shot's storyboard.action")


def validate_wardrobe(episode, project, bible, shots, *, legacy_clues=True):
    """Use verse for provenance. Narration alone must not invent a source cue."""
    records = bible.get("wardrobe_readings", [])
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ValueError("wardrobe_readings must be a list of readings")
    strict = project.get("wardrobe_from_verse") is True
    if not (strict or records or any(continuity.shot_characters(s, bible) for s in shots.values()
                                      if not s.get("reference_only"))):
        return
    editions = project.get("editions", {})
    rec_edit = editions.get("recitation", {})
    rec = edition_manifest(episode, rec_edit)
    poem, spans = original_verse(episode, rec_edit, rec)
    if not poem:
        if strict or records:
            raise ValueError("The original recitation is needed to check wardrobe_readings")
        return  # Earlier art-only workspaces can lack a voice plan.
    terms = set(NAMED_GARMENT.findall(poem)) if strict or legacy_clues else set()
    if not (strict or records or terms):
        return
    named = set()
    for record in records:
        if record.get("kind", "literal") in ("literal", "indirect"):
            items = set(NAMED_GARMENT.findall(str(record.get("quote", ""))))
            if len(items) > 1:
                raise ValueError("Give each named garment its own quoted phrase, interpretation and evidence: "
                                 + ", ".join(sorted(items)))
            named.update(items)
    missing = sorted(terms - named)
    if missing:
        raise ValueError("Add wardrobe_readings for the poem's clothing language: " + ", ".join(missing))
    app = edition_manifest(episode, editions.get("appreciation", {}))
    playable = {s["keyframe"] for cut in (rec, app) for s in cut.get("shots", [])}
    if playable:
        shots = {k: s for k, s in shots.items() if k in playable}
    used = {(cid, continuity.char_state_id(s, cid)) for s in shots.values() if not s.get("reference_only")
            for cid in continuity.shot_characters(s, bible)}
    covered = set()
    for i, r in enumerate(records, 1):
        label = f"wardrobe_readings[{i}]"
        quote, reading, kind = r.get("quote"), r.get("reading"), r.get("kind", "literal")
        if not isinstance(quote, str) or not quote.strip() or quote not in poem:
            raise ValueError(f"{label}: quote the original recited verse verbatim")
        if not isinstance(reading, str) or not reading.strip() or reading.strip() == quote:
            raise ValueError(f"{label}: explain the clothing, action or contextual inference in {quote!r}")
        if kind == "indirect":
            if r.get("character") or r.get("shots") or r.get("costume_detail"):
                raise ValueError(f"{label}: an indirect reading explains an unworn image without assigning an outfit")
            continue
        if kind not in ("literal", "context"):
            raise ValueError(f"{label}: kind must be literal, context or indirect")
        cid, state = r.get("character"), r.get("state", "default")
        if (cid, state) not in used:
            raise ValueError(f"{label}: {cid}/{state} must be worn by a character in a playable shot")
        material = r.get("costume_detail")
        outfit = continuity.costume_for_state(bible, cid, state)
        if not isinstance(material, str) or not material.strip() or material not in outfit or material.strip() == quote:
            raise ValueError(f"{label}: quote the visible garment detail from {cid}/{state}'s actual outfit")
        witnesses = r.get("shots")
        if not isinstance(witnesses, dict) or not witnesses:
            raise ValueError(f"{label}: name the shot and the visible action or garment detail")
        for key, visible in witnesses.items():
            shot = shots.get(key, {})
            if (shot.get("reference_only") or cid not in continuity.shot_characters(shot, bible)
                    or continuity.char_state_id(shot, cid) != state):
                raise ValueError(f"{label}: shot {key!r} must show {cid}/{state}")
            notes = shot.get("storyboard", {})
            if (not isinstance(visible, str) or not visible.strip() or visible.strip() == quote
                    or not any(visible in str(notes.get(n, "")) for n in ("first", "action", "last"))):
                raise ValueError(f"{label}: quote what can be seen in the first frame, action or last frame of {key}")
        if kind == "literal":
            on_camera = continuity.costume_for_state(bible, cid, state, on_camera=True)
            check_literal(label, quote, material, witnesses, shots, poem, spans, rec, app, on_camera)
        covered.add((cid, state))
    if strict and (unexplained := used - covered):
        names = ", ".join(f"{cid}/{state}" for cid, state in sorted(unexplained))
        raise ValueError(f"Ground the visible wardrobe of {names} in the verse; use a contextual reading when the clothing is inferred")


def require_observations(row, readings, label):
    observations = row.get("wardrobe_observations", {})
    for r in readings:
        quote = r["quote"]
        seen = observations.get(quote) if isinstance(observations, dict) else None
        placeholders = {"", "ok", "pass", "通过", "符合", "同上", quote, r.get("costume_detail"), r.get("expected"),
                        r.get("reading"), *r.get("shots", {}).values()}
        copied = {s.strip().casefold() for s in placeholders if isinstance(s, str)}
        if not isinstance(seen, str) or seen.strip().casefold() in copied:
            raise ValueError(f"{label}: record the visible material, cut or handling for {quote!r} in wardrobe_observations")
