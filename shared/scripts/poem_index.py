"""Poem identity, episode slug parsing and the published-index reader shared by all three skills."""
from __future__ import annotations

import re
from pathlib import Path


PUBLISHED_INDEX_FILENAME = "已发布诗词索引.md"
STRIP_WRAPPERS = re.compile(r"[\s《》〈〉「」『』“”\"'‘’【】\[\]()（）]+")
_DYNASTY_PREFIX_RE = re.compile(
    r"^(?:先秦|汉|两汉|魏晋|南北朝|晋|隋|唐|初唐|盛唐|中唐|晚唐|五代|宋|北宋|南宋|辽|金|元|明|清|近代)[·•・\s]+"
)
_TITLE_SPLIT_RE = re.compile(r"[·•・:：—\-－]+")
_EP_PREFIX_RE = re.compile(r"^EP\d+[_\-\s]+", re.IGNORECASE)


def norm_author(author: str) -> str:
    s = STRIP_WRAPPERS.sub("", (author or "").strip())
    return _DYNASTY_PREFIX_RE.sub("", s).lower()


def split_poem_title(title: str) -> tuple[str, str, str]:
    parts = [p for p in _TITLE_SPLIT_RE.split((title or "").strip()) if p.strip()]
    cleaned = [STRIP_WRAPPERS.sub("", p).lower() for p in parts]
    cleaned = [c for c in cleaned if c]
    if not cleaned:
        return ("", "", "")
    return ("".join(cleaned), cleaned[0], "".join(cleaned[1:]) if len(cleaned) > 1 else "")


def parse_slug_author_title(slug: str) -> tuple[str, str]:
    core = _EP_PREFIX_RE.sub("", (slug or "").strip())
    parts = [p.strip() for p in core.split("_") if p.strip()]
    if len(parts) >= 2:
        return (parts[0], "·".join(parts[1:]))
    return ("", core)


_SLUG_UNSAFE_RE = re.compile(r'[\\/:*?"<>|\s]+')


def episode_slug(author: str, title: str) -> str:
    """Standard episode folder name: ``<作者>_<诗题>[_<副题>]`` without a dynasty prefix."""
    name = STRIP_WRAPPERS.sub("", _DYNASTY_PREFIX_RE.sub("", (author or "").strip()))
    parts = [STRIP_WRAPPERS.sub("", part) for part in _TITLE_SPLIT_RE.split((title or "").strip())]
    parts = [part for part in parts if part]
    if not name or not parts:
        raise ValueError("An episode name needs the author and the poem title")
    slug = _SLUG_UNSAFE_RE.sub("_", "_".join([name, *parts])).strip(" ._")
    if not slug or slug in (".", ".."):
        raise ValueError(f"Cannot derive an episode folder name from {author!r} and {title!r}")
    return slug


def match_poem(cand_author: str, cand_title: str, rec_author: str, rec_title: str) -> str | None:
    ca, ra = norm_author(cand_author), norm_author(rec_author)
    if ca and ra and ca != ra:
        return None
    cf, cb, cs = split_poem_title(cand_title)
    rf, rb, rs = split_poem_title(rec_title)
    if not cf or not rf:
        return None
    if cf == rf:
        return "exact"
    if cb == rb:
        if cs and rs and cs != rs:
            return "same_cipai_warning"
        return "likely"
    return None


def read_published_index(index_path: Path | None) -> list[dict[str, str]]:
    if index_path is None or not index_path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw_line in index_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if cells[0] == "作者" and cells[1] in ("诗词题目", "题目", "诗题"):
            continue
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
            continue
        if not cells[0] and not cells[1]:
            continue
        rows.append({
            "author": cells[0],
            "poem_title": cells[1],
            "slug": cells[2] if len(cells) > 2 else "",
            "editions": cells[3] if len(cells) > 3 else "",
            "published_at": cells[4] if len(cells) > 4 else "",
            "platforms": cells[5] if len(cells) > 5 else "",
        })
    return rows
