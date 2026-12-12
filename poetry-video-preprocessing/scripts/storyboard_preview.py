"""Render the local, offline creator preview from the storyboard and the episode's current artwork."""
from __future__ import annotations

from html import escape
from itertools import groupby
from pathlib import Path
from shutil import copyfileobj
from string import Template
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit

import continuity
from episode_standards import COVER_LAYOUTS, FRAME_SIDES, cover_filename, frame_file, hash_file
from finale_card import plate_path
from scene_context import creator_notes
from preprocess import QA_DIR, read_json, scene_master_file, write_text
from storyboard import (
    EDITION_NAMES,
    GENERATED_MARK,
    ROLE_NAMES,
    appreciation_notes,
    generated_path,
    shot_acting_arc,
    shot_blocking_note,
    shot_camera_note,
    shot_directions,
    shot_notes,
    shot_opening_hook_note,
)

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "storyboard-preview.html"
HEADER = "<!doctype html>" + GENERATED_MARK
PREVIEW_NAME = "人物与分镜预览.html"
COVER_LABELS = {"cover_a": "横版 A · 16∶9", "cover_b": "横版 B · 16∶9",
                "cover_4x3": "横版 · 4∶3", "cover_vertical": "竖版 · 3∶4"}
SIDES = {"first": "首帧", "last": "尾帧"}


def uri(path, root):
    return quote(path.relative_to(root).as_posix(), safe="/")


def link(path, root, label):
    if path and path.is_file():
        return f'<a href="{uri(path, root)}">{escape(label)}</a>'
    return ""


def cache_file(target, writer):
    if target.parent.resolve() != target.parent:
        raise ValueError(f"Expected a local preview cache: {target.parent}")
    if target.is_file():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".preview-", dir=target.parent) as directory:
        temp = Path(directory) / target.name
        with temp.open("wb") as stream:
            writer(stream)
        temp.replace(target)


class PreviewImages:
    def __init__(self, episode):
        self.episode = episode
        self.cache = episode / QA_DIR / "preview-media"
        self.images = {}

    def sources(self, path):
        from PIL import Image

        # Reused shots keep a single thumbnail across both editions. A retouched original
        # gets a new URL even when its filename and dimensions stay the same.
        digest = hash_file(path)
        with Image.open(path) as im:
            width, height = im.size
            if not path.is_relative_to(self.episode):
                original = self.cache / (digest + path.suffix.lower())
                with path.open("rb") as source:
                    cache_file(original, lambda out: copyfileobj(source, out))
            else:
                original = path
            if width <= 1200 and height <= 1000 and im.format in ("PNG", "JPEG", "WEBP"):
                small = uri(original, self.episode) + "?v=" + digest[:12]
            else:
                thumb = self.cache / (digest + "-1200.jpg")

                def save_thumbnail(out):
                    from PIL import ImageOps

                    image = ImageOps.exif_transpose(im)
                    image.thumbnail((1200, 1000), Image.Resampling.LANCZOS)
                    if "A" in image.getbands() or "transparency" in image.info:
                        rgba = image.convert("RGBA")
                        image = Image.new("RGB", rgba.size, "#f5f1e8")
                        image.paste(rgba, mask=rgba.getchannel("A"))
                    image.convert("RGB").save(out, format="JPEG", quality=88)

                cache_file(thumb, save_thumbnail)
                small = uri(thumb, self.episode)
        return uri(original, self.episode), small, width, height

    def figure(self, path, caption, *, alt=None, description=None):
        if not path or not path.is_file():
            return ""
        path = path.resolve()
        if path not in self.images:
            self.images[path] = self.sources(path)
        href, src, width, height = self.images[path]
        text = escape(caption)
        if description:
            text = f"<strong>{text}</strong>{escape(description)}"
        return (f'<figure><a class="photo" href="{href}"><img src="{src}" alt="{escape(alt or caption)}" '
                f'width="{width}" height="{height}" loading="lazy"></a>'
                f'<figcaption>{text}</figcaption></figure>')


def grid(figures, classes="gallery"):
    contents = "".join(figures)
    return f'<div class="{classes}">{contents}</div>' if contents else ""


def scene_label(bible, sid):
    return ((bible.get("scenes") or {}).get(sid) or {}).get("label") or sid or ""


def shot_html(images, bible, shot, row, position):
    key = row["key"]
    notes = shot_notes(shot)
    title = notes.get("title") or key
    if "focus" in row:
        title = f"重点镜头 · {title}"
    scene = scene_label(bible, shot.get("scene"))
    pair = grid((images.figure(images.episode / frame_file(key, side), SIDES[side], alt=f"{title} · {SIDES[side]}")
                 for side in FRAME_SIDES), "pair")
    framing, first, action, last, cut = shot_directions(shot, row, position)
    hook_note = shot_opening_hook_note(shot) if position == 1 else None
    blocking_note = shot_blocking_note(shot)
    cam_note = shot_camera_note(shot)
    acting_arc = shot_acting_arc(shot)
    cue = notes.get("text_cue")
    fields = [("开篇钩子", hook_note), ("景别与构图", framing), ("调度与姿态", blocking_note), ("运镜设计", cam_note), ("起幅", first), ("表演节拍", acting_arc),
              ("动作", action), ("落幅", last),
              ("对应词句", cue if all(cue != words for _, words in row["script"]) else None),
              ("诗意落点", notes.get("visual_evidence")), ("由上一镜切入", cut)]
    details = "".join(f'<div class="shotline"><dt>{label}</dt><dd>{escape(value)}</dd></div>'
                      for label, value in fields if value)
    passage = []
    for role, words in row["script"]:
        passage.append(f'<div class="meta">{ROLE_NAMES[role]}</div><blockquote>{escape(words)}</blockquote>')
    if card := row.get("finale_card"):
        byline = f'《{card["title"]}》　{card["author"]}'
        verse = "\n".join(card["lines"])
        passage.append(f'<div class="meta">{escape(byline)}</div><blockquote>{escape(verse)}</blockquote>')
    if verse := row.get("discussed_verse"):
        passage.append(f'<p class="meta">赏析所据原句　{escape("　".join(verse))}</p>')
    opened = " open" if position == 1 else ""
    anchor = ' id="focus-shot"' if "focus" in row else ""
    return (f'<details class="shot"{anchor}{opened}><summary><span class="ord">{position:02d}</span>'
            f'<span>{escape(title)}</span><small>{escape(scene)}</small></summary>'
            f'<div class="expanded">{pair}{"".join(passage)}<dl>{details}</dl></div></details>')


def preview_rows(rows, shots):
    """Show one spoken segment per shot when their cues establish a one-to-one match."""
    for _, group in groupby(rows, key=lambda row: row["beat"]):
        beat = list(group)
        lines = beat[0]["script"]
        if len(beat) == len(lines) > 1:
            cues = [shot_notes(shots[row["key"]]).get("text_cue") for row in beat]
            if all(cue and cue in words for cue, (_, words) in zip(cues, lines)):
                for row, line in zip(beat, lines):
                    yield dict(row, script=[line])
                continue
        yield from beat


def storyboard_section(images, project, shots, orders, bible, overview):
    parts = []
    if arc := project.get("recitation_arc"):
        parts.append(f"<p>{escape(arc)}</p>")
    if overview:
        parts.append('<div class="tools">' + link(overview, images.episode, "打开两版首尾帧总览") + "</div>")
    buttons, editions = [], []
    for edition, label in EDITION_NAMES.items():
        rows = orders[edition]
        buttons.append(f'<button type="button" aria-controls="{edition}">{label} · {len(rows)} 镜</button>')
        cards = "".join(shot_html(images, bible, shots[row["key"]], row, i)
                        for i, row in enumerate(preview_rows(rows, shots), 1))
        editions.append(f'<div class="edition" id="{edition}"><h3>{label}<small>{len(rows)} 镜</small></h3>{cards}</div>')
    parts.append('<div class="switch" role="group" aria-label="选择版本" hidden>' + "".join(buttons) + "</div>")
    return "".join(parts + editions)


def cast_section(images, bible, bible_path, spec_sheet):
    people = []
    for cid, character in (bible.get("characters") or {}).items():
        name = character.get("label") or cid
        sheets = {}
        for state in ("default", *(character.get("states") or {})):
            path = continuity.character_sheet_for(cid, bible, bible_path, spec_sheet, state)
            if path and path.is_file():
                caption = "定妆图" if state == "default" else f"定妆图 · {state}"
                sheets.setdefault(path, caption)
        photos = "".join(images.figure(path, caption, alt=f"{name} · {caption}") for path, caption in sheets.items())
        role = f'<p class="role">{escape(character["role"])}</p>' if character.get("role") else ""
        note = f'<p>{escape(character["design_note"])}</p>' if character.get("design_note") else ""
        people.append(f'<article class="person">{photos}<h3>{escape(name)}</h3>{role}{note}</article>')
    return grid(people)


def pilot_section(images, spec, shots, scene_paths):
    sample = spec.get("character_style_sample")
    if sample not in shots:
        return ""
    pilot = images.figure(images.episode / frame_file(sample, "first"), shot_notes(shots[sample]).get("title") or "人物试画")
    if not pilot:
        return ""
    qa = images.episode / QA_DIR
    reference = images.figure(scene_paths.get(shots[sample].get("scene")), "场景母图")
    face = images.figure(qa / "character-style-face.png", "同一帧的脸部原图")
    if face:
        reference += f'<div class="face">{face}</div>'
    aside = f'<aside class="references">{reference}</aside>' if reference else ""
    record = qa / "character_style.json"
    boards = read_json(record).get("boards", []) if record.is_file() else []
    links = "".join(link(qa / name, images.episode, f"人物画风对照 · {i}") for i, name in enumerate(boards, 1))
    tools = f'<div class="tools">{links}</div>' if links else ""
    return f'<div class="hero">{pilot}{aside}</div>{tools}'


def finale_section(images, shots, orders):
    endings = {}
    for edition, label in EDITION_NAMES.items():
        endings.setdefault(orders[edition][-1]["key"], []).append(label)
    parts = []
    for key, labels in endings.items():
        lettered = [images.figure(images.episode / frame_file(key, side), "带字" + SIDES[side]) for side in FRAME_SIDES]
        clean = [images.figure(plate_path(images.episode, shots[key], side), "无字" + SIDES[side]) for side in FRAME_SIDES]
        figures = grid(lettered + clean)
        if figures:
            if len(endings) > 1:
                parts.append(f'<h3>{"、".join(labels)}</h3>')
            parts.append(figures)
    return "".join(parts)


def covers_section(images):
    directory = images.episode / "covers"
    if not directory.is_dir() or not any(directory.glob("*.jpg")):
        return ""
    config_path = images.episode / "publish_covers.json"
    config = read_json(config_path) if config_path.is_file() else {}
    figures = []
    for variant, (default, _) in COVER_LAYOUTS.items():
        layout = config.get(variant, {})
        if not isinstance(layout, dict):
            continue
        try:
            name = cover_filename(variant, layout.get("output_name", default))
        except ValueError:
            # A draft cover recipe may still be incomplete during storyboard planning.
            continue
        figures.append(images.figure(directory / name, COVER_LABELS[variant]))
    return grid(figures, "gallery cover-grid")


def sources_footer(project):
    notes = []
    for source in project.get("editorial_sources") or []:
        if not isinstance(source, dict) or not source.get("source"):
            continue
        label = escape(source["source"])
        url = source.get("url") or ""
        if urlsplit(url).scheme in ("http", "https"):
            label = f'<a href="{escape(url)}">{label}</a>'
        notes.append(f'<p>{label}　{escape(source.get("scope") or "")}</p>')
    return "<footer>" + "".join(notes) + "</footer>" if notes else ""


def write_page(images, project, filename, subtitle, sections, *, credit=None, storyboard=None):
    nav, body = [], []
    for anchor, label, contents in sections:
        if contents:
            nav.append(f'<a href="#{anchor}">{label}</a>')
            body.append(f'<section id="{anchor}"><h2>{label}</h2>{contents}</section>')
    page = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        header=HEADER, title=escape(project["title"]), credit=escape(credit or project["author"]),
        subtitle=subtitle, manuscript=link(storyboard, images.episode, "打开完整分镜稿"),
        navigation="".join(nav), sections="\n".join(body), sources=sources_footer(project),
    )
    path = generated_path(images.episode / filename, HEADER)
    write_text(path, page)
    return path.name


def write_storyboard_preview(episode, project, shots, orders, bible, storyboard, *, overview=None):
    images = PreviewImages(episode)
    spec_path = episode / project["keyframes_spec"]
    spec = read_json(spec_path)
    bible_path = continuity.resolve_path(spec_path.parent, spec.get("continuity_bible"))
    sheet = continuity.resolve_path(spec_path.parent, spec.get("char_sheet"))
    scenes = bible.get("scenes") or {}
    scene_paths = {sid: scene_master_file(episode, spec_path, spec, bible, bible_path, sid) for sid in scenes}
    sets = grid(images.figure(path, scene_label(bible, sid), description=scenes[sid].get("design_note"))
                for sid, path in scene_paths.items())
    design = "".join(f'<div class="shotline"><dt>{label}</dt><dd>{escape(value)}</dd></div>'
                     for label, value in appreciation_notes(orders, shots))
    sections = [
        ("setting", "创作背景与场景依据", "".join(f"<p>{escape(line)}</p>" for line in creator_notes(bible))),
        ("focus", "赏析设计", f'<dl>{design}</dl><a href="#focus-shot">查看重点镜头</a>' if design else ""),
        ("cuts", "逐镜分镜", storyboard_section(images, project, shots, orders, bible, overview)),
        ("pilot", "人物试画", pilot_section(images, spec, shots, scene_paths)),
        ("cast", "人物定妆与服饰", cast_section(images, bible, bible_path, sheet)),
        ("sets", "场景母图", sets),
        ("finale", "片尾全诗", finale_section(images, shots, orders)),
        ("covers", "发布封面", covers_section(images)),
    ]
    for i, (anchor, label, contents) in enumerate(sections):
        extras = [images.figure(episode / item["file"], item["caption"])
                  for item in project.get("preview_comparisons") or [] if item["section"] == anchor]
        if gallery := grid(extras):
            sections[i] = (anchor, label, contents + f'<details class="comparisons"><summary>查看细节对照</summary>{gallery}</details>')
    credit = orders["recitation"][-1]["finale_card"]["author"]
    subtitle = "人物定妆与双版分镜" if bible.get("characters") else "双版分镜"
    return write_page(images, project, PREVIEW_NAME, subtitle, sections, credit=credit, storyboard=storyboard)


def write_cover_preview(episode, project):
    images = PreviewImages(episode)
    covers = covers_section(images)
    if not covers:
        raise ValueError("Render the cover JPEGs before opening the cover preview")
    return write_page(images, project, "封面预览.html", "封面预览", [("covers", "发布封面", covers)])
