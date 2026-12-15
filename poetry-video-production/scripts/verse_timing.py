"""Carry dry-take boundaries into captions and panels without changing editorial segments."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from episode_standards import hash_file, verse_characters
from screen_typography import WRAPPER_QUOTE_PAIRS


def poem_clauses(text: str) -> list[str]:
    # Recognize display line breaks even when the TTS engine made one uninterrupted take.
    text = text.strip()
    for opening, closing in WRAPPER_QUOTE_PAIRS:
        if text.startswith(opening) and text.endswith(closing):
            text = text[1:-1]
    parts = re.findall(r"[^，。？！；、：,.!?;:\s]+[，。？！；、：,.!?;:]?", text.strip())
    return [p for p in parts if verse_characters(p)]


def resolve_ref(raw: str | None, *bases: Path) -> Path | None:
    if not raw or not isinstance(raw, str):
        return None
    p = Path(raw)
    if p.is_absolute():
        return p
    for base in bases:
        cand = base / p
        if cand.exists():
            return cand
    return (bases[0] / p) if bases else p


def clause_binding(record: dict, plan: list[dict], *, wav: Path | None = None) -> str:
    """Invalidate old marks if either the WAV, source cuts, or manual marks change."""
    fields = ("role", "text", "start", "end", "clause_source", "clause_spans_s")
    inputs = ("tts_text", "clause_pauses", "gap_after", "split_clauses", "manual_clause_spans_s", "seed", "patch_wav")
    evidence = [hash_file(wav if wav is not None else Path(record["out_voice_wav"])),
                [[s.get(k) for k in fields] for s in record["segments"]],
                [[p.get(k) for k in inputs] for p in plan]]
    return hashlib.sha256(json.dumps(evidence, allow_nan=False).encode()).hexdigest()


def verify_clause_track(record: dict, plan: list[dict], *bases: Path) -> Path | None:
    """Verify an edition's timing against its current plan and the WAV used by the master."""
    segments = record["segments"]
    if any(("manual_clause_spans_s" in ps) != (vs.get("clause_source") == "manual")
           for vs, ps in zip(segments, plan)):
        raise ValueError("Manual clause timing changed. Regenerate the voice summary.")

    timed = [seg for seg in segments if "clause_spans_s" in seg or "clause_source" in seg]
    if not timed and "clause_binding" not in record:
        return None  # Approved older summaries are not required to carry extra evidence.
    for seg in timed:
        verse_events(seg)
    binding = record.get("clause_binding")
    if not timed or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding):
        raise ValueError("Clause timing is missing its audio binding. Regenerate the voice summary.")
    wav = resolve_ref(record.get("out_voice_wav"), *bases, Path.cwd())
    if wav is None or not wav.is_file():
        raise ValueError("Clause timing cannot be verified without its synthesized voice WAV.")
    if clause_binding(record, plan, wav=wav) != binding:
        raise ValueError("Clause timing belongs to a different voice track or plan. Regenerate the audio.")
    return wav


def record_timing(record: dict, source: str, spans: list, origin: float) -> None:
    """Relative dry-take seconds -> absolute voice seconds. Do not round starts earlier."""
    def seconds(value):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Clause times must be finite, non-negative seconds")
        return (origin + value) * 1000

    if not isinstance(spans, list) or any(not isinstance(p, list) or len(p) != 2 for p in spans):
        raise ValueError("Expected [start, end] pairs in clause_spans_s")
    times, end = [], 0
    for a, b in spans:
        start, stop = seconds(a), seconds(b)
        if start < end:
            raise ValueError("Overlapping clause_spans_s")
        times.append([math.ceil(start - 1e-8) / 1000, math.floor(stop + 1e-8) / 1000])
        end = stop
    record["clause_source"] = source
    record["clause_spans_s"] = times
    verse_events(record)


def verse_events(seg: dict) -> list[dict]:
    """Use display text only. Missing evidence keeps a single legacy segment, never inferred events."""
    if "clause_spans_s" not in seg and "clause_source" not in seg:
        return [seg]
    parts = poem_clauses(seg["text"])
    spans = seg.get("clause_spans_s")
    if (seg["role"] != "poem" or seg.get("clause_source") not in ("split_pcm", "manual")
            or not parts or not isinstance(spans, list) or len(spans) != len(parts)
            or verse_characters("".join(parts)) != verse_characters(seg["text"])):
        raise ValueError("Clause timing must match the ordered original poem clauses")
    result = []
    prev = seg["start"]
    for pair, text in zip(spans, parts):
        if (not isinstance(pair, list) or len(pair) != 2
                or not all(type(s) in (float, int) and math.isfinite(s) and s == round(s, 3) for s in pair)
                or not prev <= pair[0] < pair[1] <= seg["end"] or round(pair[1] - pair[0], 3) < 0.25):
            raise ValueError("Invalid, overlapping or out-of-segment clause_spans_s")
        result.append({"role": "poem", "text": text, "start": pair[0], "end": pair[1]})
        prev = pair[1]
    return result


def character_starts(columns: list[str], events: list[dict], offset: float) -> list[float]:
    """Map by reading order, not one column per take. Only intra-clause motion is interpolated."""
    text = "".join(columns)
    if verse_characters(text) != verse_characters("".join(e["text"] for e in events)):
        raise ValueError("Timed verse columns must match this beat's original text in order")
    starts = []
    for e in events:
        count = len(verse_characters(e["text"]))
        step = (e["end"] - e["start"]) * 0.86 / count
        starts.extend(round(offset + e["start"] + k * step, 3) for k in range(count))
    result = []
    cursor = 0
    for c in text:
        size = len(verse_characters(c))
        # Same UTF-16 indexing as the composition's colText[k]; trailing punctuation stays with the line.
        result.extend([starts[cursor if size else max(0, cursor - 1)]] * (len(c.encode("utf-16-le")) // 2))
        cursor += size
    return result


def translation_anchors(clauses: list[dict], groups: list[list[dict]]) -> list[float]:
    """One translation per take, or delay a combined gloss until its last source clause."""
    flat = [event for group in groups for event in group]
    indexes = [c.get("seg_index") for c in clauses]
    if all(i is None for i in indexes):
        if len(clauses) == len(flat):
            return [e["start"] for e in flat]
        if len(clauses) == 1:
            return [flat[-1]["start"]]
        if len(clauses) == len(groups):
            return [group[-1]["start"] for group in groups]
    elif (all(i is not None and 0 <= i < len(groups) for i in indexes) and indexes == sorted(indexes)):
        anchors = []
        for i, group in enumerate(groups):
            n = indexes.count(i)
            if n == 1:
                anchors.append(group[-1]["start"])
            elif n == len(group):
                anchors.extend(e["start"] for e in group)
            elif n:
                break
        if len(anchors) == len(clauses):
            return anchors
    raise ValueError("Match translations to spoken clauses or use ordered seg_index groups")


def clause_review(segments: list[dict], offset: float, fps: int, centers: list[float], xfade: float) -> dict:
    """Candidate shots at each onset, including both sides of a dissolve. Not a viewing result."""
    pending, cues = [], []
    # Include a frame on each side for the native-timebase rounding at a dissolve edge.
    half = float(f"{xfade:.2f}") / 2 + 1 / fps
    for i, seg in enumerate(segments, 1):
        events = verse_events(seg)
        if seg["role"] != "poem":
            continue
        if "clause_spans_s" not in seg:
            if len(poem_clauses(seg["text"])) > 1:
                pending.append(i)
            continue
        for n, event in enumerate(events, 1):
            start = round(offset + event["start"], 3)
            frame = math.ceil(start * fps - 1e-8)
            shots = [j + 1 for j in range(len(centers) + 1)
                     if (not j or centers[j - 1] - half <= frame / fps)
                     and (j == len(centers) or frame / fps <= centers[j] + half)]
            cues.append({"segment": i, "clause": n, "source": seg["clause_source"],
                         "start_s": start, "frame": frame, "check_shots": shots})
    return {"pending_segments": pending, "onsets": cues}
