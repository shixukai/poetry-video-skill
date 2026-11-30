"""Native Chromium rendering of the shared closing card and its typography inspection mask."""
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from episode_standards import MASTER_SIZE
from finale_template import still_document


INK_MASK_CSS = """
#full-poem-finale { background: transparent !important; }
.fp-frame { border-color: transparent; }
.fp-rule, .fp-meta, .fp-seal, .fp-stanza-gap { visibility: hidden; }
.fp-title, .fp-title *, .fp-col, .fp-col * { text-shadow: none; }
.fp-title, .fp-title * { color: red; }
.fp-col, .fp-col * { color: lime; }
"""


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


def lettering(size, card, fonts, *, ink_mask=False):
    """Capture the film's fully revealed transparent overlay on its native 1920 × 1080 grid."""
    from PIL import Image

    browser = chromium()
    with TemporaryDirectory(prefix="poetry-finale-", ignore_cleanup_errors=True) as tmp:
        scratch = Path(tmp).resolve()
        page, png = scratch / "card.html", scratch / "text.png"
        document = still_document(card, fonts.resolve().as_uri())
        if ink_mask:
            # Preserve every glyph's font and DOM geometry. The two colours identify the
            # title and verse independently, including secondary columns and punctuation.
            document = document.replace("</style>", INK_MASK_CSS + "</style>", 1)
        page.write_text(document, encoding="utf-8")
        # Chromium can reserve part of the requested window height for browser chrome, even
        # in headless mode. Give the fixed-size document that extra room before cropping.
        capture_width, capture_height = MASTER_SIZE[0], MASTER_SIZE[1] + 96
        args = [browser, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-default-apps", "--no-default-browser-check",
                "--hide-scrollbars", "--force-device-scale-factor=1", "--default-background-color=00000000",
                "--allow-file-access-from-files", "--virtual-time-budget=6000", f"--window-size={capture_width},{capture_height}",
                f"--user-data-dir={scratch / 'profile'}", f"--screenshot={png}", page.as_uri()]
        try:
            proc = subprocess.run(args, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("The local browser timed out rendering the channel finale") from exc
        if proc.returncode or not png.is_file():
            raise ValueError("The local browser could not render the channel finale: "
                             + proc.stderr.decode(errors="replace")[-500:])
        with Image.open(png) as screenshot:
            if screenshot.width < MASTER_SIZE[0] or screenshot.height < MASTER_SIZE[1]:
                raise ValueError("The browser screenshot is smaller than the native finale canvas")
            layer = screenshot.convert("RGBA").crop((0, 0, *MASTER_SIZE))
        alpha_min, alpha_max = layer.getchannel("A").getextrema()
        if alpha_max != 255:
            raise ValueError("The finale was not rendered at 1920 × 1080 with loaded fonts and visible lettering")
        if not ink_mask and alpha_min == 0:
            raise ValueError("The browser clipped the finale veil before the edge of the native canvas")
        return layer if layer.size == tuple(size) else layer.resize(size, Image.Resampling.LANCZOS)
