"""Build the browser version into src/build/web. The tests and the Pages workflow both use this.

    uv run --group web python tools/build_web.py

Use this rather than running pygbag directly: it passes our page, our icon and the title, and
copies the page's font next to it.
"""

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


def build() -> int:
    command = [sys.executable, "-m", "pygbag", *OPTIONS, "--build", "src/main.py"]
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        return result.returncode
    for name in PAGE_FILES:
        shutil.copy(FONTS / name, OUTPUT / name)
    return 0


if __name__ == "__main__":
    sys.exit(build())
