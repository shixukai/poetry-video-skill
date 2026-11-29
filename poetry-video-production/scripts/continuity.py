#!/usr/bin/env python3
"""Shared continuity-bible logic (场记 / 连戏锁) for keyframes, I2V prompts and QA.

One episode-level `continuity_bible.json` (template: shared/assets/continuity-bible-template.json) is the single
source of truth for everything that must not change at a cut: characters (+ costume states), props,
vehicles, creatures, set dressing, and scenes (set geography, time of day, weather, light, screen
direction). The keyframe spec references it; shots declare WHAT is in frame by id instead of
re-describing it in free text, so every shot receives byte-identical descriptions plus the same
reference images (character sheet, item sheet, approved scene master).

Used by:
  gen_qwen21_keyframes.py  -> compose_keyframe_prompt(), shot_reference_plan(), lint()
  gen_ltx2_i2v.py          -> i2v_clause()
  check_consistency.py     -> lint(), continuity sheets
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ITEM_KINDS = {"prop", "vehicle", "creature", "costume", "set_dressing"}
SHEET_KINDS = {"prop", "vehicle", "creature", "set_dressing"}  # drawn on the item sheet; costumes live on the char sheet
SCENE_ENV_FIELDS = ("time_of_day", "weather", "light")
SCENE_STATE_FIELDS = SCENE_ENV_FIELDS + ("palette",)
STYLE_PREFIX = "Light Chaser theatrical stylized 3D Guofeng animated feature film still"
CHAR_STYLE_PREFIX = (
    "Pixar / Light Chaser theatrical stylized 3D Guofeng animated feature film still, "
    "6.2-head animated proportions, simplified smooth sculpted 3D facial planes, "
    "noticeably enlarged expressive animated eyes with thick sculpted eyelids, "
    "hair grouped into broad sculpted masses, warm matte porcelain-clay skin with continuous soft 3D volume wrapping around rounded cheeks"
)
# Locks are injected verbatim into LTX I2V prompts, so they must obey the I2V prompt discipline
# (motion-and-layout.md): no overlay/hardware words and no negated nouns (they bleed in at CFG 1.0).
I2V_BANNED_WORDS = ("text", "calligraphy", "title", "seal", "blank", "margin", "camera", "tripod", "watermark")
NEGATION_RE = re.compile(r"\b(no|without|not|never)\s+[a-z]", re.IGNORECASE)
MIN_LOCK_CHARS = 25
WOODEN_FOOTWEAR = re.compile(
    r"木屐|下駄|屐[齿齒]|木底(?:鞋|履)|鞋底[^。，,.\n]{0,14}木[齿齒]"
    r"|\b(?:clogs?|geta|wooden[ -]+(?:shoes?|sandals?|soles?)"
    r"|wood(?:en)?[ -]soled[ -]+(?:shoes?|boots?|sandals?|footwear))\b",
    re.IGNORECASE,
)
REALISTIC_STYLE_TRIGGERS = re.compile(
    r"真人写实|实拍照片|写实游戏|次[世时]代(?:写实)?|毛孔细节|写实皮肤|写实人脸|写实古装|写实肌理"
    r"|游戏\s*CG|网游捏脸|古装\s*CG|仙侠\s*CG|国风\s*CG|唯美\s*CG|蜡像皮肤|细碎胡茬"
    r"|根根分明的(?:发丝|胡须)|扫描(?:人脸|皮肤)|照片微距|实拍微距"
    r"|\b(?:PBR[- ]?skin|scanned[- ]?(?:face|skin)|strand[- ]by[- ]strand[- ](?:hair|beard)|individual[- ]+(?:hair|beard)[- ]+strands?)\b"
    r"|\b(?:photorealistic|photo[- ]?realistic|photoreal|hyper[- ]?realistic|ultra[- ]?realistic"
    r"|semi[- ]?realistic|live[- ]?action|dslr|photograph(?:y|ic)?|real[- ]?human"
    r"|human[- ]?actor|unreal[- ]?engine|ue[45]|metahuman|game[- ]?cg|wuxia[- ]?game|3d[- ]?game|cinematic[- ]?cg"
    r"|octane[- ]?render|arnold[- ]?render|v-?ray|real[- ]?cloth[- ]?folds|realistic[- ]?anatomy"
    r"|skin[- ]?(?:pores|roughness)|weathered[- ]?skin|realistic[- ]?(?:skin|face|jaw|eyes|beard|hair|proportions)"
    r"|7(?:\.0|\.5)?[- ]?head|8[- ]?head)\b",
    re.IGNORECASE,
)
FLAT_CHARACTER_RENDERING = re.compile(
    r"(?:颜料|平涂色块|硬边色块)(?:塑出|画出|拼出|拼成)(?:一[张个颗])?(?:脸|人脸|头|五官)"
    r"|(?:脸部|人脸|五官|面部)(?:用|以|采用)(?:硬边色块|平涂色块|矢量平涂)"
    r"|\bflat[- ](?:vector|gouache|cel[- ]shaded)[- ](?:face|portrait|character)\b",
    re.IGNORECASE,
)
VEHICLE_OCCUPANT_RE = re.compile(
    r"船夫|艄公|舟子|船家|渔翁|渔夫|摇橹|划桨|撑篙|掌舵|乘客|旅人|游子|故人|友人|诗人|士人|车夫|轿夫|骑手|骑士|马夫|人影|身影|立于船头|坐于船舱"
    r"|\b(?:boatman|boatmen|oarsman|oarsmen|helmsman|ferryman|sailor|sailors|crew|row(?:er|ing)"
    r"|scull(?:er|ing)|paddl(?:er|ing)|poling|steer(?:er|ing)|driver|coachman|charioteer|rider"
    r"|horseman|groom|bearer|bearers|travel(?:l)?er|scholar|poet|friend"
    r"|passengers?(?!\s+(?:boat|ship|vessel|sailboat|craft|skiff|ferry|carriage|cart))"
    r"|figure|figures|silhouette|aboard|on[ -]?board|seated[ -]?(?:in|under|on)[ -]?the"
    r"|standing[ -]?(?:at|on)[ -]?the[ -]?(?:bow|stern|deck|prow))\b",
    re.IGNORECASE,
)
MULTI_PERSON_NEG_RE = re.compile(r"\b(?:two\s+people|multiple\s+characters|extra\s+people|crowd)\b", re.IGNORECASE)


def footwear_issues(where: str, positive_visual_text: str) -> list[str]:
    match = WOODEN_FOOTWEAR.search(positive_visual_text)
    if match:
        return [f"{where}: prohibited footwear '{match.group()}'; describe a period cloth shoe with a continuous sole"]
    return []


def character_style_issues(where: str, positive_visual_text: str, *, character: bool = False) -> list[str]:
    match = REALISTIC_STYLE_TRIGGERS.search(positive_visual_text)
    if match:
        return [
            f"{where}: realism/game-CG trigger '{match.group()}' (even negated words bleed in at CFG 1.0); "
            "describe positive stylized 3D animated film sculpting instead (6.0-6.5 head proportions, "
            "simplified smooth facial planes, softly enlarged animated eyes, matte porcelain-clay skin)"
        ]
    if character:
        flat = FLAT_CHARACTER_RENDERING.search(positive_visual_text)
        if flat:
            return [f"{where}: '{flat.group()}' directs the character toward flat illustration. "
                    "Describe facial volume and light wrapping around the lids, nose or cheek."]
        shape = r"(?:simplified|sculpted|expressive|grouped|exaggerated|graphic).{0,35}(?:face|facial|plane|brow|eye|hair|silhouette|shape)|概括|块面|眉眼|成组|剪影"
        surface = r"\bmatte\b|broad (?:light|shadow|shapes of light)|哑光|大色块|明暗块|大块明暗"
        if not (re.search(shape, positive_visual_text, re.I) and re.search(surface, positive_visual_text, re.I)):
            return [f"{where}: character prompts need visible animated shape and surface cues "
                    "(for example simplified facial planes, grouped hair and warm matte skin)"]
    return []


def animated_character_prompt(body: str) -> str:
    return body if CHAR_STYLE_PREFIX in body else f"{CHAR_STYLE_PREFIX}. {body}"


# ---------------------------------------------------------------- loading

def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def resolve_path(base: Path, value: str | None) -> Path | None:
    if not value:
        return None
    p = Path(value)
    return p if p.is_absolute() else (base / p)


def load_spec_and_bible(spec_path: str | Path, bible_override: str | Path | None = None):
    """Return (spec, bible | None, bible_path | None). Relative bible paths resolve from the spec's folder."""
    spec_path = Path(spec_path)
    spec = load_json(spec_path)
    for shot in spec.get("shots", []):
        named_cast = shot.get("characters") or shot.get("character")
        if named_cast and shot.get("use_char") is False:
            raise ValueError(f"{shot.get('key')}: listed characters conflict with use_char=false")
        shot.setdefault("use_char", bool(named_cast or spec.get("char_sheet")))
    ref = bible_override or spec.get("continuity_bible")
    if not ref:
        return spec, None, None
    bible_path = resolve_path(spec_path.parent, str(ref))
    return spec, load_json(bible_path), bible_path


def bible_file(bible: dict, bible_path: Path | None, value: str | None) -> Path | None:
    """Resolve a path stored inside the bible (relative to the bible file)."""
    base = bible_path.parent if bible_path else Path(".")
    return resolve_path(base, value)


# ---------------------------------------------------------------- shot helpers

def uses_continuity(shot: dict, bible: dict | None) -> bool:
    return bible is not None and shot.get("continuity", True) is not False


def shot_characters(shot: dict, bible: dict) -> list[str]:
    """Characters in frame. Explicit `characters` list wins; otherwise use_char=true means the bible's
    only character (or `poet`)."""
    if not shot.get("use_char", False):
        return []
    if shot.get("characters"):
        return list(shot["characters"])
    if shot.get("character"):
        return [shot["character"]]
    chars = list((bible.get("characters") or {}).keys())
    if len(chars) == 1:
        return chars
    return ["poet"] if "poet" in chars else chars[:1]


def char_state_id(shot: dict, cid: str) -> str:
    st = shot.get("char_state", "default")
    if isinstance(st, dict):
        return st.get(cid, "default")
    return st or "default"


def _state_def(states: dict | None, sid: str) -> dict:
    raw = (states or {}).get(sid, "")
    if isinstance(raw, str):
        return {"text": raw, "removes": [], "adds": []}
    return {"text": raw.get("text", ""), "removes": list(raw.get("removes", [])), "adds": list(raw.get("adds", []))}


def scene_env(bible: dict, scene_id: str, state_id: str | None) -> dict[str, str]:
    sc = bible["scenes"][scene_id]
    env = {f: sc.get(f, "") for f in SCENE_STATE_FIELDS}
    if state_id and state_id != "default":
        env.update((sc.get("states") or {}).get(state_id, {}))
    return env


def effective_items(shot: dict, bible: dict) -> list[str]:
    """Declared items + persistent items owned/worn by characters in frame (minus items their state
    removes, plus items it adds). Auto-including persistent costume pieces and carried props is what
    stops a hat, cape or staff from silently vanishing in the next shot."""
    items = bible.get("items") or {}
    out: list[str] = list(shot.get("items", []))
    for cid in shot_characters(shot, bible):
        st = _state_def((bible["characters"].get(cid) or {}).get("states"), char_state_id(shot, cid))
        for iid, it in items.items():
            if it.get("persistent") and it.get("owner") == cid and iid not in st["removes"] and iid not in out:
                out.append(iid)
        for iid in st["adds"]:
            if iid not in out:
                out.append(iid)
    return out  # an explicitly declared item always stays (e.g. the removed hat lying on the table)


def _char_text(bible: dict, cid: str, state_id: str) -> str:
    ch = bible["characters"][cid]
    st = _state_def(ch.get("states"), state_id)
    label = ch.get("label", cid)
    txt = f"{label}: {ch.get('lock', '').strip()}"
    return f"{txt}; {st['text'].strip()}" if st["text"].strip() else txt


def continuity_clause(shot: dict, bible: dict) -> str:
    """Byte-identical locked descriptions for everything continuity-relevant in this shot."""
    sid = shot["scene"]
    sc = bible["scenes"][sid]
    env = scene_env(bible, sid, shot.get("scene_state"))
    parts = []
    setting = sc.get("lock", "").strip()
    env_txt = ", ".join(env[f].strip() for f in SCENE_ENV_FIELDS if env.get(f, "").strip())
    parts.append(f"setting: {setting}" + (f"; {env_txt}" if env_txt else ""))
    if sc.get("screen_direction"):
        parts.append(f"screen direction: {sc['screen_direction'].strip()}")
    for cid in shot_characters(shot, bible):
        parts.append(_char_text(bible, cid, char_state_id(shot, cid)))
    items = bible.get("items") or {}
    locks = []
    for iid in effective_items(shot, bible):
        if iid not in items:
            continue
        it = items[iid]
        lock_txt = it["lock"].strip().rstrip(". ")
        if (
            it.get("kind") == "vehicle"
            and str(it.get("occupants") or "").strip()
            and shot.get("vehicle_state") != "moored_empty"
            and shot.get("vehicle_scale") != "pinpoint"
            and not shot.get("unmanned_ok")
        ):
            lock_txt = f"{lock_txt}, visibly carrying {str(it['occupants']).strip().rstrip('. ')}"
        locks.append(lock_txt)
    if locks:
        parts.append("objects: " + "; ".join(locks))
    return ". ".join(p.rstrip(". ") for p in parts if p)


# ---------------------------------------------------------------- reference images

def item_sheets_for(shot: dict, bible: dict, bible_path: Path | None) -> list[Path]:
    items = bible.get("items") or {}
    sheets: list[Path] = []
    default_sheet = bible_file(bible, bible_path, bible.get("item_sheet"))
    for iid in effective_items(shot, bible):
        it = items.get(iid) or {}
        p = bible_file(bible, bible_path, it.get("sheet")) if it.get("sheet") else (
            default_sheet if it.get("kind") in SHEET_KINDS else None)
        if p is not None and p not in sheets:
            sheets.append(p)
    return sheets


def character_sheet_for(cid: str, bible: dict, bible_path: Path | None, spec_char_sheet: Path | None,
                        state_id: str = "default") -> Path | None:
    ch = (bible.get("characters") or {}).get(cid) or {}
    state = (ch.get("states") or {}).get(state_id)
    variant = state.get("sheet") if isinstance(state, dict) else None
    return bible_file(bible, bible_path, variant or ch.get("sheet")) or spec_char_sheet


def scene_master_key(shot: dict, bible: dict) -> str | None:
    return (bible["scenes"].get(shot["scene"]) or {}).get("master")


def shot_reference_plan(
    shot: dict,
    bible: dict,
    bible_path: Path | None,
    *,
    style_anchor: Path,
    spec_char_sheet: Path | None,
    keyframes_dir: Path,
    char_style_anchor: Path | None = None,
) -> list[tuple[Path, str]]:
    """Ordered (path, role) references for one continuity shot.

    master shot  : style anchor, character sheet(s), item sheet(s)
    coverage shot: style anchor, character sheet(s), APPROVED scene master, item sheet(s), ref_shots
    derive=true  : the approved scene master REPLACES the style anchor as image_1 (re-frame the same set;
                   the master already carries the anchor's look) - strongest set/background lock.
    """
    refs: list[tuple[Path, str]] = []
    master = scene_master_key(shot, bible)
    is_master = master == shot["key"]
    master_path = keyframes_dir / f"{master}.jpg" if master else None
    derive = bool(shot.get("derive")) and not is_master and master_path is not None
    if derive:
        refs.append((master_path, "the approved master frame of this scene - keep its exact set, background "
                                  "landmarks, objects, lighting and rendering style, and re-frame it as described"))
    else:
        refs.append((style_anchor, "the film's rendering style, lighting and lens reference"))
    characters = shot_characters(shot, bible)
    if shot.get("use_char") and not characters:
        raise ValueError(f"{shot['key']}: a character shot must identify a character in the bible")
    for cid in characters:
        sheet = character_sheet_for(cid, bible, bible_path, spec_char_sheet, char_state_id(shot, cid))
        if sheet is None:
            raise ValueError(f"{shot['key']}: character {cid} needs an approved sheet")
        label = (bible["characters"].get(cid) or {}).get("label", cid)
        refs.append((sheet, f"the character sheet of {label} - same face, hair, beard, headwear, costume "
                            f"cut and colors"))
    if characters and char_style_anchor and all(p.resolve() != char_style_anchor.resolve() for p, _ in refs):
        refs.append((char_style_anchor, "the approved Guofeng animation character style: match its simplified "
                                        "facial planes, grouped hair and matte shading; keep each cast member's identity"))
    if master_path is not None and not is_master and not derive:
        refs.append((master_path, "the approved master frame of this scene - keep the identical set geography, "
                                  "background landmarks, objects and lighting direction"))
    for sheet in item_sheets_for(shot, bible, bible_path):
        refs.append((sheet, "the object sheet - match the hull, structure, material, color and size of these "
                            "props and vehicles while depicting any described crew, operators, or passengers "
                            "visibly aboard"))
    for k in shot.get("ref_shots", []):
        refs.append((keyframes_dir / f"{k}.jpg", f"approved shot {k} of the same sequence - match its objects "
                                                  f"and set"))
    return refs


def roles_sentence(roles: list[str]) -> str:
    return "Reference images: " + "; ".join(f"image_{i} is {r}" for i, r in enumerate(roles, 1)) + "."


def compose_keyframe_prompt(shot: dict, bible: dict, roles: list[str]) -> str:
    body = shot.get("prompt")
    entry = state_description(shot, "entry_state")
    characters = shot_characters(shot, bible)
    if not body:
        prefix = CHAR_STYLE_PREFIX if characters else STYLE_PREFIX
        lead = ", ".join(x for x in (prefix, shot.get("framing", "").strip()) if x)
        body = lead if entry else f"{lead}, {shot['action'].strip()}"
    elif characters:
        body = animated_character_prompt(body)
    if entry:
        body = f"{body.rstrip('. ')}. At the opening instant, {entry}"
    return (f"{body.rstrip('. ')}. Continuity lock - {continuity_clause(shot, bible)}. "
            f"{roles_sentence(roles)} Full-bleed 16:9.")


def i2v_clause(shot: dict, bible: dict) -> str:
    """Appended to the positive LTX motion prompt so the clip keeps the locked objects stable."""
    entry = state_description(shot, "entry_state")
    exit_pose = state_description(shot, "exit_state")
    if entry or exit_pose:
        parts = [f"Retain the appearance of the setting, costumes and objects. {continuity_clause(shot, bible)}."]
        if entry:
            parts.append(f"At the start, {entry}.")
        if exit_pose:
            parts.append(f"By the end, {exit_pose}.")
        return " ".join(parts)
    return (f"Everything stays exactly as in the first frame and consistent with the rest of the sequence - "
            f"{continuity_clause(shot, bible)}.")


def state_description(shot: dict, field: str) -> str:
    facts = shot.get(field, {})
    if not isinstance(facts, dict):
        return ""
    return ". ".join(v.strip().rstrip(".") for v in facts.values() if isinstance(v, str) and v.strip())


def action_state_issues(shots: list[dict]) -> list[list[str]]:
    """Check the given edit order. A scenic insert can leave an action unobserved until the return."""
    memory: dict[str, dict[str, tuple[str, str]]] = {}
    issues: list[list[str]] = [[] for _ in shots]
    for shot, row in zip(shots, issues):
        scene = shot.get("scene")
        if not scene or shot.get("continuity") is False:
            continue
        key = shot.get("key", "?")
        known = memory.setdefault(scene, {})
        resets = shot.get("reset_facts", [])
        if not isinstance(resets, list) or any(not isinstance(f, str) or not f.strip() for f in resets):
            row.append(f"{key}: reset_facts needs a list of fact keys")
        elif resets:
            if not isinstance(shot.get("continuity_break"), str) or not shot["continuity_break"].strip():
                row.append(f"{key}: reset_facts needs a continuity_break explaining the jump")
            else:
                for fact in resets:
                    known.pop(fact, None)
        for field in ("entry_state", "exit_state"):
            facts = shot.get(field, {})
            if not isinstance(facts, dict):
                row.append(f"{key}: {field} needs a JSON object mapping fact keys to visible phrases")
                continue
            for fact, value in facts.items():
                if not isinstance(fact, str) or not fact.strip() or not isinstance(value, str) or not value.strip():
                    row.append(f"{key}: {field} needs a nonempty fact key and a nonempty phrase for each fact")
                    continue
                phrase = " ".join(value.split()).rstrip(".").casefold()
                if field == "entry_state" and fact in known:
                    prev_key, prev_value = known[fact]
                    if phrase != " ".join(prev_value.split()).rstrip(".").casefold():
                        row.append(f"{key}: {fact} enters as '{value}', last seen in {prev_key} as '{prev_value}'")
                known[fact] = (key, value)
    return issues


# ---------------------------------------------------------------- lint

def _mentions(alias: str, text: str) -> bool:
    a = alias.lower().strip()
    if not a:
        return False
    if re.fullmatch(r"[a-z0-9 \-']+", a):
        return re.search(rf"(?<![a-z]){re.escape(a)}(?:e?s)?(?![a-z])", text) is not None
    return a in text


def _lock_problems(where: str, lock: str) -> list[str]:
    out = footwear_issues(where, lock) + character_style_issues(where, lock)
    low = lock.lower()
    for w in I2V_BANNED_WORDS:
        if re.search(rf"(?<![a-z]){w}(?![a-z])", low):
            out.append(f"{where}: lock contains I2V-banned word '{w}' (bleeds into LTX prompts)")
    if NEGATION_RE.search(lock):
        out.append(f"{where}: lock contains a negated noun ('no/without ...'); describe only what IS there")
    return out


def lint(spec: dict, bible: dict | None, *, bible_path: Path | None = None, check_files: bool = False) -> dict:
    issues: list[str] = []
    warnings: list[str] = []
    if bible is None:
        return {"status": "failed", "issues": ["keyframe spec has no continuity_bible (props, vehicles, costumes "
                                                 "and sets would be free-drawn per shot and drift at every cut)"],
                "warnings": [], "scenes": {}, "items": {}}
    scenes = bible.get("scenes") or {}
    items = bible.get("items") or {}
    chars = bible.get("characters") or {}
    if not scenes:
        issues.append("bible defines no scenes")

    for cid, ch in chars.items():
        if len(ch.get("lock", "").strip()) < MIN_LOCK_CHARS:
            issues.append(f"character {cid}: lock missing/too vague (age, face, hair/beard, headwear, robe cut, "
                          f"colors, material, belt, shoes)")
        issues += _lock_problems(f"character {cid}", ch.get("lock", ""))
        for sid in (ch.get("states") or {}):
            st = _state_def(ch.get("states"), sid)
            issues += _lock_problems(f"character {cid} state {sid}", st["text"])
            for iid in st["removes"] + st["adds"]:
                if iid not in items:
                    issues.append(f"character {cid} state {sid}: unknown item '{iid}'")
    for iid, it in items.items():
        if it.get("kind") not in ITEM_KINDS:
            issues.append(f"item {iid}: kind must be one of {sorted(ITEM_KINDS)}")
        lock = it.get("lock", "")
        if len(lock.strip()) < MIN_LOCK_CHARS:
            issues.append(f"item {iid}: lock missing/too vague (name shape, material, color, size, distinctive mark, "
                          f"and which hand/side it is on)")
        issues += _lock_problems(f"item {iid}", lock)
        occ = str(it.get("occupants") or "").strip()
        if occ:
            issues += _lock_problems(f"item {iid}.occupants", occ)
        if it.get("persistent") and it.get("owner") not in chars:
            issues.append(f"item {iid}: persistent items need an owner that is a bible character")
    for sid, sc in scenes.items():
        if len(sc.get("lock", "").strip()) < MIN_LOCK_CHARS:
            issues.append(f"scene {sid}: set lock missing/too vague (geography, landmarks, ground, background "
                          f"silhouettes, architecture)")
        issues += _lock_problems(f"scene {sid}", sc.get("lock", ""))
        for f in SCENE_ENV_FIELDS:
            if not str(sc.get(f, "")).strip():
                issues.append(f"scene {sid}: missing {f}")
            issues += _lock_problems(f"scene {sid}.{f}", str(sc.get(f, "")))
        for st_id, st in (sc.get("states") or {}).items():
            for f, v in st.items():
                issues += _lock_problems(f"scene {sid} state {st_id}.{f}", str(v))

    all_keys = [s.get("key") for s in spec.get("shots", [])]
    for k, n in Counter(all_keys).items():
        if n > 1:
            issues.append(f"duplicate shot key {k}")
    shot_by_key = {s.get("key"): s for s in spec.get("shots", [])}
    issues.extend(problem for row in action_state_issues(spec.get("shots", [])) for problem in row)

    per_scene: dict[str, list[str]] = {}
    item_usage: Counter = Counter()
    prev_scene_state: dict[str, str] = {}
    prev_char_state: dict[str, str] = {}
    for s in spec.get("shots", []):
        k = s.get("key", "?")
        for field in ("prompt", "action", "framing"):
            val = str(s.get(field) or "")
            issues += footwear_issues(f"{k}.{field}", val)
            issues += character_style_issues(f"{k}.{field}", val)
        sb = s.get("storyboard")
        if isinstance(sb, dict):
            # Screen visual descriptions only; text_cue quotes the original poem verbatim.
            for field in ("framing", "first", "action", "last", "visual_evidence"):
                val = str(sb.get(field) or "")
                issues += footwear_issues(f"{k}.storyboard.{field}", val)
                issues += character_style_issues(f"{k}.storyboard.{field}", val)
        if not uses_continuity(s, bible):
            continue
        if not s.get("action") and not s.get("prompt"):
            issues.append(f"{k}: needs action (preferred) or prompt")
        sid = s.get("scene")
        if not sid:
            issues.append(f"{k}: missing scene (every continuity shot belongs to exactly one bible scene; set "
                          f"\"continuity\": false only for sheets/bootstraps)")
            continue
        if sid not in scenes:
            issues.append(f"{k}: unknown scene '{sid}'")
            continue
        per_scene.setdefault(sid, []).append(k)
        brk = s.get("continuity_break")
        sst = s.get("scene_state", "default")
        if sst != "default" and sst not in (scenes[sid].get("states") or {}):
            issues.append(f"{k}: unknown scene_state '{sst}' for {sid}")
        if sid in prev_scene_state and prev_scene_state[sid] != sst and not brk:
            issues.append(f"{k}: scene {sid} changes state {prev_scene_state[sid]} -> {sst} without "
                          f"continuity_break (time/weather/light would jump at the cut)")
        prev_scene_state[sid] = sst
        on_screen = shot_characters(s, bible)
        if s.get("use_char") and not on_screen:
            issues.append(f"{k}: use_char=true needs a character in the bible")
        for cid in on_screen:
            if cid not in chars:
                issues.append(f"{k}: unknown character '{cid}'")
                continue
            cst = char_state_id(s, cid)
            if not (spec.get("char_sheet") or character_sheet_for(cid, bible, bible_path, None, cst)):
                issues.append(f"{k}: no approved character sheet specified for {cid}")
            if cst != "default" and cst not in (chars[cid].get("states") or {}):
                issues.append(f"{k}: unknown char_state '{cst}' for {cid}")
            if cid in prev_char_state and prev_char_state[cid] != cst and not brk:
                issues.append(f"{k}: {cid} costume state {prev_char_state[cid]} -> {cst} without continuity_break")
            prev_char_state[cid] = cst
        allowed = scenes[sid].get("allowed_items")
        for iid in s.get("items", []):
            if iid not in items:
                issues.append(f"{k}: unknown item '{iid}'")
            elif allowed is not None and iid not in allowed:
                issues.append(f"{k}: item '{iid}' is not in allowed_items of scene {sid}")
        eff = effective_items(s, bible)
        for iid in eff:
            if iid in items:
                item_usage[iid] += 1
        shot_text = [str(s.get(f, "")) for f in ("prompt", "action", "framing")]
        for field in ("entry_state", "exit_state"):
            description = state_description(s, field)
            issues += _lock_problems(f"{k}.{field}", description)
            shot_text.append(description)
        text = " ".join(shot_text).lower()
        for iid, it in items.items():
            for bad in it.get("forbid", []):
                if _mentions(bad, text):
                    issues.append(f"{k}: '{bad}' is a forbidden variant of item {iid}")
            if iid not in eff:
                for al in it.get("aliases", []):
                    if _mentions(al, text):
                        issues.append(f"{k}: text mentions '{al}' but item {iid} is not in this shot's items "
                                      f"(undeclared objects are free-drawn and drift)")
                        break
        spec_neg = str(s.get("negative_prompt", spec.get("negative_prompt", "")) or "")
        for iid in eff:
            it = items.get(iid) or {}
            if it.get("kind") != "vehicle":
                continue
            unmanned_justified = (
                bool(it.get("unmanned_allowed"))
                or bool(s.get("unmanned_ok"))
                or s.get("vehicle_state") == "moored_empty"
                or s.get("vehicle_scale") == "pinpoint"
            )
            if unmanned_justified:
                continue
            has_occ = bool(str(it.get("occupants") or "").strip()) or bool(
                VEHICLE_OCCUPANT_RE.search(f"{it.get('lock', '')} {text}")
            )
            if not has_occ:
                issues.append(
                    f"{k}: vehicle '{iid}' has no visible operator or passenger (ghost-vehicle risk); "
                    f"add 'occupants' to '{iid}' in continuity_bible.json (e.g. boatman/driver + passenger), "
                    f"describe who is aboard in action/prompt, or set 'vehicle_state': 'moored_empty' / "
                    f"'vehicle_scale': 'pinpoint' / 'unmanned_ok': true only if the poem intentionally shows "
                    f"an empty craft"
                )
            elif MULTI_PERSON_NEG_RE.search(spec_neg):
                warnings.append(
                    f"{k}: populated vehicle '{iid}' shares a negative_prompt that suppresses multiple people "
                    f"('{MULTI_PERSON_NEG_RE.search(spec_neg).group()}'); override negative_prompt or remove "
                    f"multi-person suppression so crew/passengers are not erased"
                )
        for rk in s.get("ref_shots", []):
            if rk not in shot_by_key:
                issues.append(f"{k}: ref_shots '{rk}' is not a shot key")
            elif not s.get("use_char") and shot_by_key[rk].get("use_char"):
                warnings.append(f"{k}: scenic shot references occupied view {rk}; check for a stray figure")
        if s.get("derive") and not scenes[sid].get("master"):
            issues.append(f"{k}: derive=true needs a master for scene {sid}")

    for sid, ks in per_scene.items():
        m = scenes[sid].get("master")
        if len(ks) >= 2 and not m:
            issues.append(f"scene {sid} has {len(ks)} shots but no master (approve one wide establishing frame "
                          f"first and reference it from the rest)")
        if m and m not in ks:
            issues.append(f"scene {sid}: master '{m}' is not one of its shots {ks}")
        if shot_by_key.get(m, {}).get("use_char") and any(not shot_by_key.get(k, {}).get("use_char") for k in ks):
            warnings.append(f"scene {sid}: scenic coverage references a master with a character. Consider an "
                            "approved empty wide of this set as master to keep landscape inserts unoccupied.")
    for sid in scenes:
        if sid not in per_scene:
            warnings.append(f"scene {sid} is defined but unused")

    multi = sorted(i for i, c in item_usage.items() if c >= 2 and items[i].get("kind") in SHEET_KINDS)
    if multi and not bible.get("item_sheet") and not all(items[i].get("sheet") for i in multi):
        issues.append(f"items {multi} recur across shots but bible has no item_sheet (generate one object "
                      f"turnaround sheet from the style anchor and approve it)")
    for iid in items:
        if iid not in item_usage:
            warnings.append(f"item {iid} is defined but never in frame")

    files: dict[str, bool] = {}
    if check_files:
        if bible.get("item_sheet"):
            files["item_sheet"] = bool(bible_file(bible, bible_path, bible["item_sheet"]).is_file())
        for cid, ch in chars.items():
            if ch.get("sheet"):
                files[f"char_sheet:{cid}"] = bool(bible_file(bible, bible_path, ch["sheet"]).is_file())
            for sid, state in (ch.get("states") or {}).items():
                if isinstance(state, dict) and state.get("sheet"):
                    files[f"char_sheet:{cid}:{sid}"] = bible_file(bible, bible_path, state["sheet"]).is_file()
        for iid, it in items.items():
            if it.get("sheet"):
                files[f"item_sheet:{iid}"] = bool(bible_file(bible, bible_path, it["sheet"]).is_file())
        base_dir = bible_path.parent if bible_path else Path(".")
        for name in ("style_anchor", "char_style_anchor", "char_style_anchor_female", "char_sheet"):
            if spec.get(name):
                resolved = resolve_path(base_dir, str(spec[name]))
                files[name] = bool(resolved and resolved.is_file())
        for name, ok in files.items():
            if not ok:
                issues.append(f"missing reference file: {name}")

    return {
        "status": "passed" if not issues else "failed",
        "issues": issues,
        "warnings": warnings,
        "scenes": {sid: {"shots": ks, "master": scenes[sid].get("master")} for sid, ks in per_scene.items()},
        "items": dict(item_usage),
        "files": files,
    }
