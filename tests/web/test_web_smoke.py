"""Build the web version and check that it loads, starts and plays in a headless browser.

Python errors don't reach the browser console by themselves, so src/main.py sends them there
and logs "game: started". Needs network access (pygbag loads its runtime from a CDN) and a
browser. Run with:

    uv run --group web playwright install chromium
    uv run --group web pytest -m web
"""

import functools
import http.server
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pygame
import pytest

from snake import constants as c
from snake.game import Status
from snake.menu import OPEN_TOUCH, SETTINGS_ROWS, game_panel, settings_panel, touch_panel
from snake.settings import Settings
from snake.ui import Fonts, panel_layout

sync_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.web

ROOT = Path(__file__).resolve().parents[2]
WIDTH, HEIGHT = c.SCREEN_SIZE

# Chromium allows sound without a click when it is driven by a script; a person's browser does
# not. This makes `play()` fail until the first click or key, as it would for a visitor.
BLOCK_AUTOPLAY = """
(() => {
  let allowed = false;
  const real = HTMLMediaElement.prototype.play;
  for (const name of ['pointerdown', 'mousedown', 'keydown', 'touchstart', 'click'])
    window.addEventListener(name, () => { allowed = true; }, true);
  HTMLMediaElement.prototype.play = function () {
    return allowed ? real.call(this)
                   : Promise.reject(new DOMException('blocked', 'NotAllowedError'));
  };
})();
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    subprocess.run(
        [sys.executable, "tools/build_web.py"], cwd=ROOT, check=True, capture_output=True
    )
    handler = functools.partial(QuietHandler, directory=str(ROOT / "src" / "build" / "web"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def pixels(page, path):
    page.screenshot(path=str(path))
    return pygame.image.load(str(path))


def teal_share(image):
    """The share of sampled pixels that look like the board's teal tiles."""
    points = [(x, y) for x in range(0, WIDTH, 8) for y in range(0, HEIGHT, 8)]
    teal = sum(1 for p in points if _is_teal(image.get_at(p)))
    return teal / len(points)


def _is_teal(colour):
    red, green, blue = colour[:3]
    return green > 150 and blue > 130 and red < 110


def click(page, point):
    """Move to a point, give the game a moment to see the pointer, then click."""
    page.mouse.move(*point)
    page.wait_for_timeout(300)
    page.mouse.click(*point, delay=100)


def wait_for(page, condition, what, console, seconds=60):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"{what}\n" + "\n".join(console)
        page.wait_for_timeout(250)


def test_the_web_build_loads_starts_and_plays(site, tmp_path):
    pygame.init()
    pygame.display.set_mode((1, 1))
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.add_init_script(BLOCK_AUTOPLAY)
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)

        # The loading screen shows, and the game starts by itself, with no click.
        assert "Fake Snake" in page.title()
        assert page.locator("#splash h1").get_attribute("aria-label") == "Fake Snake"
        wait_for(
            page,
            lambda: not page.locator("#splash").count(),
            "the loading screen never went away",
            console,
        )
        wait_for(
            page,
            lambda: teal_share(pixels(page, tmp_path / "title.png")) > 0.2,
            "the board never appeared",
            console,
        )
        # A crashed game leaves its last frame on screen, so only the console can tell.
        page.wait_for_timeout(2000)
        assert any("game: started" in line for line in console), "main.py doesn't report errors"

        # The mouse: open Settings from the title, change the difficulty with its arrow, and
        # close the page with the button in the corner. The choice is kept in the browser.
        # (Nothing here depends on a snake that is moving, so it is not a race.)
        board = pygame.Rect(c.BOARD_ORIGIN, (c.BOARD_WIDTH, c.BOARD_HEIGHT))
        fonts = Fonts()
        title = panel_layout(fonts, game_panel(Status.READY), board)
        click(page, title.rows[1].center)  # "Settings"
        face = pygame.Rect(c.MENU_BUTTON)
        bare = (face.centerx, face.top + 4)  # above the three bars, where the button is plain
        wait_for(
            page,
            lambda: pixels(page, tmp_path / "settings.png").get_at(bare)[:3] == c.MENU_BUTTON_FILL,
            "Settings did not open, so the click on the menu did not work",
            console,
            seconds=15,
        )
        settings = panel_layout(fonts, settings_panel(Settings()), board)
        click(page, settings.arrows[0][1].center)  # the right arrow of "Difficulty": Hard
        wait_for(
            page,
            lambda: page.evaluate("localStorage.getItem('fake-snake-settings')"),
            "the settings were not saved",
            console,
            seconds=15,
        )
        saved = json.loads(page.evaluate("localStorage.getItem('fake-snake-settings')"))
        assert saved["difficulty"] == "hard"

        click(page, face.center)  # the button closes the settings, back to the title
        wait_for(
            page,
            lambda: pixels(page, tmp_path / "title2.png").get_at(bare)[:3] != c.MENU_BUTTON_FILL,
            "the corner button did not close Settings",
            console,
            seconds=15,
        )

        errors = [line for line in console if "Traceback" in line]
        assert not errors, "\n".join(errors)
        browser.close()


def test_a_touch_screen_can_tap_through_the_menus_and_change_the_touch_setting(site, tmp_path):
    """Touch reaches the game as mouse events marked as touch. Tap Settings, then "Touch controls",
    then the right arrow of its Controls row, and the choice is kept. (A static screen, so nothing races.)"""
    pygame.init()
    pygame.display.set_mode((1, 1))
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT}, has_touch=True)
        page = context.new_page()
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(
            page,
            lambda: not page.locator("#splash").count(),
            "the loading screen never went away",
            console,
        )
        wait_for(
            page,
            lambda: teal_share(pixels(page, tmp_path / "title.png")) > 0.2,
            "the board never appeared",
            console,
        )
        page.wait_for_timeout(1500)

        def tap(point):
            page.touchscreen.tap(*point)
            page.wait_for_timeout(300)

        board = pygame.Rect(c.BOARD_ORIGIN, (c.BOARD_WIDTH, c.BOARD_HEIGHT))
        fonts = Fonts()
        # A browser with a touch screen says its pointer is coarse, so the title already tells
        # a touch player how to steer.
        title = panel_layout(fonts, game_panel(Status.READY, touch_mode="swipe"), board)
        tap(title.rows[1].center)  # "Settings"
        face = pygame.Rect(c.MENU_BUTTON)
        bare = (face.centerx, face.top + 4)
        wait_for(
            page,
            lambda: pixels(page, tmp_path / "settings.png").get_at(bare)[:3] == c.MENU_BUTTON_FILL,
            "a tap did not open Settings",
            console,
            seconds=15,
        )
        settings = panel_layout(fonts, settings_panel(Settings()), board)
        tap(settings.rows[SETTINGS_ROWS.index(OPEN_TOUCH)].center)  # "Touch controls" opens a page
        page.wait_for_timeout(700)
        controls = panel_layout(fonts, touch_panel(Settings()), board)
        tap(controls.arrows[0][1].center)  # its first row, Controls: right arrow, Auto -> Swipe
        wait_for(
            page,
            lambda: page.evaluate("localStorage.getItem('fake-snake-settings')"),
            "the touch setting was not saved",
            console,
            seconds=15,
        )
        saved = json.loads(page.evaluate("localStorage.getItem('fake-snake-settings')"))
        assert saved["touch"] == "swipe"
        assert not [line for line in console if "Traceback" in line], "\n".join(console)
        browser.close()
