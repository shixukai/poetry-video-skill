"""Build the closing card from the recited text and its two approved clean plates."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))
from episode_standards import MASTER_SIZE, plan_card, verse_characters
from finale_template import still_document, template_digest


def plate_path(episode, shot, side):
    name = shot.get("background_plates", {}).get(side, f"refs/plates/{shot['key']}/{side}.png")
    return episode / name


def chromium():
    override = os.environ.get("POETRY_VIDEO_CHROMIUM")
    if override:
        executable = shutil.which(override)
        if executable:
            return executable
        raise ValueError(f"Cannot open POETRY_VIDEO_CHROMIUM: {override}")
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
        if executable := shutil.which(name):
            return executable
    roots = [os.environ.get(var) for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    locations = [Path(root) / name for root in roots if root for name in
                 ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    locations += [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                  Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    for path in locations:
        if path.is_file():
            return str(path)
    raise ValueError("The channel HTML renderer needs Chrome, Edge or Chromium to compose a new card. "
                     "Set POETRY_VIDEO_CHROMIUM to an installed executable.")


def lettering(size, card, fonts):
    """Capture the film's fully revealed transparent overlay on its native 1920 × 1080 grid."""
    from PIL import Image

    browser = chromium()
    with TemporaryDirectory(prefix="poetry-finale-", ignore_cleanup_errors=True) as tmp:
        scratch = Path(tmp).resolve()
        page, png = scratch / "card.html", scratch / "text.png"
        page.write_text(still_document(card, fonts.resolve().as_uri()), encoding="utf-8")
        args = [browser, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-default-apps", "--no-default-browser-check",
                "--hide-scrollbars", "--force-device-scale-factor=1", "--default-background-color=00000000",
                "--allow-file-access-from-files", "--virtual-time-budget=6000", f"--window-size={MASTER_SIZE[0]},{MASTER_SIZE[1]}",
                f"--user-data-dir={scratch / 'profile'}", f"--screenshot={png}", page.as_uri()]
        try:
            proc = subprocess.run(args, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("The local browser timed out rendering the channel finale") from exc
        if proc.returncode or not png.is_file():
            raise ValueError("The local browser could not render the channel finale: "
                             + proc.stderr.decode(errors="replace")[-500:])
        with Image.open(png) as screenshot:
            layer = screenshot.convert("RGBA")
        if layer.size != MASTER_SIZE or layer.getchannel("A").getextrema()[1] != 255:
            raise ValueError("The finale was not rendered at 1920 × 1080 with loaded fonts and visible lettering")
        return layer if layer.size == tuple(size) else layer.resize(size, Image.Resampling.LANCZOS)


def cached_layer(episode, key, size, recipe):
    from PIL import Image

    folder = episode / "refs" / "lettering" / key
    spec, png = folder / "layout.json", folder / "text.png"
    if not spec.is_file() or not png.is_file():
        return None
    try:
        record = json.loads(spec.read_text(encoding="utf-8-sig"))
        if (isinstance(record, dict) and record.get("template_sha256") == recipe and
                record.get("overlay_sha256") == hashlib.sha256(png.read_bytes()).hexdigest()):
            with Image.open(png) as image:
                if image.mode == "RGBA" and image.size == tuple(size):
                    return image.copy()
    except (OSError, ValueError):
        return None
    return None


def save_png(image, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        image.save(temporary, format="PNG")
        temporary.replace(dest)
    finally:
        temporary.unlink(missing_ok=True)


def compose(episode, shots, orders, size, fonts):
    from PIL import Image
    from preprocess import write_json

    cards = {order[-1]["key"]: order[-1]["finale_card"] for order in orders.values()}
    # load_plan has checked that both editions use the same visible card.
    shared_card = next(iter(cards.values()))
    recipe = template_digest(shared_card, size, fonts)
    layer = None
    for key in cards:
        layer = cached_layer(episode, key, size, recipe)
        if layer is not None:
            break
    if layer is None:
        layer = lettering(size, shared_card, fonts)
    outputs = []
    for key, card in cards.items():
        frame_dir = episode / "frames" / key
        sources = [plate_path(episode, shots[key], side) for side in ("first", "last")]
        targets = [frame_dir / "first.png", frame_dir / "last.png"]
        if {p.resolve() for p in sources} & {p.resolve() for p in targets}:
            raise ValueError(f"{key}: keep clean plates and lettered frames in separate files")
        pair = []
        for source in sources:
            with Image.open(source) as plate:
                if plate.size != size:
                    raise ValueError(f"Clean finale plate must be {size[0]}x{size[1]}: {source}")
                pair.append(Image.alpha_composite(plate.convert("RGBA"), layer).convert("RGB"))
        overlay = episode / "refs" / "lettering" / key / "text.png"
        save_png(layer, overlay)
        write_json(overlay.with_name("layout.json"), {**card, "size": list(size), "template_sha256": recipe,
                   "overlay_sha256": hashlib.sha256(overlay.read_bytes()).hexdigest()})
        for frame, dest in zip(pair, targets):
            save_png(frame, dest)
            outputs.append(dest.relative_to(episode).as_posix())
    return outputs
