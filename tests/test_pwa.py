"""The web app's installable parts: the manifest, the icons, the service worker and the page's
links to them. What they do in a browser is checked in tests/web."""

import importlib.util
import json
import re
from pathlib import Path

import pygame
import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def found(pattern, text, flags=0):
    """re.search that says what it was looking for when there is no match."""
    match = re.search(pattern, text, flags)
    assert match is not None, f"not found: {pattern}"
    return match


@pytest.fixture(scope="module")
def build_web():
    spec = importlib.util.spec_from_file_location("build_web", ROOT / "tools" / "build_web.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def manifest():
    return json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))


def test_the_manifest_makes_a_standalone_app_that_starts_at_the_page_itself(manifest):
    assert manifest["name"] and manifest["short_name"]
    assert manifest["display"] == "standalone"
    # Relative, so it works under /snake_game_python/ on GitHub Pages as well as at a root.
    assert manifest["start_url"] == "./" and manifest["scope"] == "./"
    assert manifest["theme_color"].startswith("#") and manifest["background_color"].startswith("#")


def test_the_manifest_lists_the_icons_a_browser_needs_and_each_is_the_size_it_says(manifest):
    pygame.init()
    seen = set()
    for icon in manifest["icons"]:
        image = pygame.image.load(str(WEB / icon["src"]))
        width, height = (int(n) for n in icon["sizes"].split("x"))
        assert image.get_size() == (width, height), icon["src"]
        assert icon["type"] == "image/png"
        seen.add((width, icon["purpose"]))
    assert (192, "any") in seen and (512, "any") in seen  # what installing needs
    assert (512, "maskable") in seen  # so a phone can shape it to its own icons


def test_the_maskable_icon_fills_its_whole_square_and_the_others_may_have_corners():
    pygame.init()
    maskable = pygame.image.load(str(WEB / "icon-maskable-512.png"))
    assert all(maskable.get_at(p).a == 255 for p in [(0, 0), (511, 0), (0, 511), (511, 511)])


def test_the_page_links_the_manifest_and_registers_the_worker():
    page = (WEB / "page.tmpl").read_text(encoding="utf-8")
    assert '<link rel="manifest" href="manifest.webmanifest">' in page
    assert 'serviceWorker.register("sw.js")' in page
    assert (WEB / page.split('rel="apple-touch-icon" href="')[1].split('"')[0]).exists()


def test_the_share_preview_points_at_a_picture_the_build_publishes(build_web):
    """Link previews need absolute addresses, so the page names the published site; the picture
    must be one the build copies, at the size previews expect."""
    page = (WEB / "page.tmpl").read_text(encoding="utf-8")

    def meta(name):
        return found(rf'<meta (?:property|name)="{name}" content="([^"]+)"', page).group(1)

    site = meta("og:url")
    assert site.startswith("https://") and site.endswith("/")
    assert f'<link rel="canonical" href="{site}">' in page
    assert meta("twitter:card") == "summary_large_image"
    assert meta("og:image").startswith(site)
    name = meta("og:image").removeprefix(site)
    assert name in build_web.APP_FILES
    pygame.init()
    assert pygame.image.load(str(WEB / name)).get_size() == (1200, 630)
    assert (int(meta("og:image:width")), int(meta("og:image:height"))) == (1200, 630)
    assert meta("og:image:alt")


def test_the_page_is_pinned_to_the_screen_so_turning_a_phone_back_upright_refits_it():
    """Measured in a phone-sized browser: a canvas wider than the screen stretched the page, and
    the page then stayed that wide after the phone was turned back. See web/page.tmpl."""
    page = (WEB / "page.tmpl").read_text(encoding="utf-8")
    rule = found(r"\n\s*html \{([^}]*)\}", page).group(1)
    assert "position: fixed" in rule and "overflow: hidden" in rule


def test_the_page_template_has_no_braces_pygbag_would_try_to_fill_in():
    """The page is a template: a `{{` or `{%` that is not one of pygbag's would break the build."""
    page = (WEB / "page.tmpl").read_text(encoding="utf-8")
    assert not re.findall(r"\{\{(?!cookiecutter\.)|\{%(?!-? ?(?:if|endif|else))", page)


def test_the_worker_has_one_build_id_to_replace_and_a_build_stamps_it(build_web, tmp_path):
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    assert worker.count(build_web.BUILD_PLACEHOLDER) == 1
    (tmp_path / "index.html").write_text("page")
    (tmp_path / "src.tar.gz").write_bytes(b"game one")
    build_web.add_app_files(tmp_path)
    first = (tmp_path / "sw.js").read_text(encoding="utf-8")
    assert build_web.BUILD_PLACEHOLDER not in first
    (tmp_path / "src.tar.gz").write_bytes(b"game two")
    build_web.add_app_files(tmp_path)
    second = (tmp_path / "sw.js").read_text(encoding="utf-8")
    assert first != second  # a new game is a new worker, so visitors' old copies are replaced
    for name in build_web.APP_FILES:
        assert (tmp_path / name).exists()


def test_everything_the_worker_keeps_at_install_is_something_the_build_makes(build_web):
    """`addAll` fails the whole install if one file is missing, and then nothing is installed."""
    worker = (WEB / "sw.js").read_text(encoding="utf-8")
    shell = found(r"const SHELL = \[(.*?)\];", worker, re.S).group(1)
    names = re.findall(r'"([^"]+)"', shell)
    made = {"./", "index.html", "favicon.png", "src.tar.gz"}  # pygbag's own
    made |= set(build_web.APP_FILES) | set(build_web.PAGE_FILES)
    assert set(names) <= made, set(names) - made


def test_the_page_behind_the_board_is_the_colour_of_its_frame():
    """On a phone the page shows above and below the board; it should look like more frame, not a
    darker band. (The loading screen has its own background and is not affected.)"""
    from snake import constants as c

    page = (WEB / "page.tmpl").read_text(encoding="utf-8")
    frame = found(r"--frame:\s*#([0-9a-f]{6})", page).group(1)
    assert tuple(int(frame[i : i + 2], 16) for i in (0, 2, 4)) == c.FRAME
    assert re.search(r"body \{[^}]*background: var\(--frame\)", page, re.S)
    theme = found(r'name="theme-color" content="#([0-9a-f]{6})"', page).group(1)
    assert theme == frame
