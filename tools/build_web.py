"""Build the browser version into src/build/web. The tests and the Pages workflow both use this.

    uv run --group web python tools/build_web.py

Use this rather than running pygbag directly: it passes our page, our icon and the title, and
copies the page's font next to it.
"""

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src" / "build" / "web"
FONTS = ROOT / "src" / "snake" / "assets" / "fonts"

OPTIONS = [
    "--title", "Fake Snake",
    "--template", "web/page.tmpl",  # our loading screen
    "--icon", "web/icon.png",
    "--ume_block", "0",
]  # fmt: skip

# The loading screen draws its title in the game's own font, so the font goes next to the page.
PAGE_FILES = ["LilitaOne-Regular.ttf", "OFL-LilitaOne.txt"]

# What makes it an installable app that works offline: web/manifest.webmanifest and the icons it
# lists, and the service worker web/sw.js, whose build id is replaced on every build.
WEB = ROOT / "web"
APP_FILES = [
    "manifest.webmanifest",
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
    "preview.png",  # the picture in a link preview (see web/page.tmpl)
]
BUILD_PLACEHOLDER = "__BUILD__"


def build_id(output: Path) -> str:
    """A short fingerprint of what was built (the page and the game), so that a new build is a
    new service worker and visitors' old copies are replaced."""
    digest = hashlib.sha256()
    for name in ("index.html", "src.tar.gz"):
        digest.update((output / name).read_bytes())
    return digest.hexdigest()[:12]


def add_app_files(output: Path = OUTPUT) -> None:
    for name in APP_FILES:
        shutil.copy(WEB / name, output / name)
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    (output / "sw.js").write_text(
        worker.replace(BUILD_PLACEHOLDER, build_id(output)), encoding="utf-8"
    )


def build() -> int:
    command = [sys.executable, "-m", "pygbag", *OPTIONS, "--build", "src/main.py"]
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        return result.returncode
    for name in PAGE_FILES:
        shutil.copy(FONTS / name, OUTPUT / name)
    add_app_files()
    return 0


if __name__ == "__main__":
    sys.exit(build())
