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


def snake_height(image):
    """How far down the snake's green is on average (its body is the only green)."""
    ys = [
        y
        for x in range(0, image.get_width(), 2)
        for y in range(0, image.get_height(), 2)
        if (p := image.get_at((x, y))).g > p.r + 30 and p.g > p.b + 30
    ]
    assert ys, "no snake on screen"
    return sum(ys) / len(ys)


def on_title(page, image, box, row):
    """Whether the title's highlighted "Play" row is still there: a plain spot at the left end of
    its green fill (clear of the text), which is teal board once the game has started."""
    dpr = (
        image.get_width() / page.viewport_size["width"]
    )  # a phone's screenshot is in device pixels
    scale = box["width"] / WIDTH
    x = (box["x"] + (row.left + 14) * scale) * dpr
    y = (box["y"] + row.centery * scale) * dpr
    colour = image.get_at((round(x), round(y)))
    return colour.g > colour.b + 40  # the row's fill is green; the board's tiles are teal


def test_a_swipe_that_starts_outside_the_canvas_steers_on_a_phone(site, tmp_path):
    """Held upright, a phone shows the game as a strip with page above and below it. A swipe that
    starts in that page is passed on to the game (see web/page.tmpl). The snake starts heading
    right; swiping down from above the canvas must turn it down."""
    pygame.init()
    pygame.display.set_mode((1, 1))
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(**playwright.devices["Pixel 7"])
        context.add_init_script(
            "localStorage.setItem('fake-snake-settings', "
            "JSON.stringify({version: 1, difficulty: 'easy', touch: 'swipe'}))"
        )
        page = context.new_page()
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(
            page,
            lambda: not page.locator("#splash").count(),
            "the loading screen never went away",
            console,
        )
        page.wait_for_timeout(1500)
        box = page.locator("canvas#canvas").bounding_box()
        assert box["y"] > 60, "the phone's canvas should leave room above it"
        scale = box["width"] / WIDTH

        def inside(point):
            return (box["x"] + point[0] * scale, box["y"] + point[1] * scale)

        touch = context.new_cdp_session(page)

        def send(kind, points):
            touch.send(
                "Input.dispatchTouchEvent",
                {"type": kind, "touchPoints": [{"x": x, "y": y} for x, y in points]},
            )
            page.wait_for_timeout(40)

        title = panel_layout(
            Fonts(),
            game_panel(Status.READY, touch_mode="swipe"),
            pygame.Rect(c.BOARD_ORIGIN, (c.BOARD_WIDTH, c.BOARD_HEIGHT)),
        )
        # Tap Play. The first tap after loading can land before the game is listening, so tap
        # again until the title has gone (a second tap on a game that has started only steers).
        for _attempt in range(5):
            send("touchStart", [inside(title.rows[0].center)])  # Play
            send("touchEnd", [])
            page.wait_for_timeout(400)
            if not on_title(page, pixels(page, tmp_path / "play.png"), box, title.rows[0]):
                break
        else:
            raise AssertionError("tapping Play did not start the game\n" + "\n".join(console))
        before = snake_height(pixels(page, tmp_path / "before.png"))

        x, top = box["x"] + box["width"] / 2, box["y"] / 2  # in the page above the canvas
        send("touchStart", [(x, top)])
        for step in range(1, 7):
            send("touchMove", [(x, top + 14 * step)])
        send("touchEnd", [])
        page.wait_for_timeout(700)
        after = snake_height(pixels(page, tmp_path / "after.png"))
        assert after > before + 8, f"the snake did not turn down ({before:.0f} -> {after:.0f})"
        assert not [line for line in console if "Traceback" in line], "\n".join(console)
        browser.close()


def test_the_game_is_installable_and_plays_with_no_network(site, tmp_path):
    """The manifest is served, a service worker takes charge and keeps what the game needs
    (including pygbag's runtime from its CDN), and then a reload with the network off still
    starts the game."""
    pygame.init()
    pygame.display.set_mode((1, 1))
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT})
        page = context.new_page()
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(
            page,
            lambda: not page.locator("#splash").count(),
            "the loading screen never went away",
            console,
        )

        manifest = page.evaluate("fetch('manifest.webmanifest').then(r => r.json())")
        assert manifest["display"] == "standalone" and manifest["icons"]
        page.evaluate("navigator.serviceWorker.ready")

        def kept():
            return page.evaluate(
                "caches.open('fake-snake-runtime').then(c => c.keys())"
                ".then(keys => keys.map(r => r.url))"
            )

        # Once the game is running, the page tells the worker what the runtime was, and it keeps it.
        wait_for(
            page,
            lambda: (
                any(u.endswith("main.wasm") for u in kept())
                and any(".whl" in u for u in kept())  # pygbag writes its address ending in "#"
            ),
            "the runtime was not kept for offline play",
            console,
            seconds=120,
        )
        assert page.evaluate("caches.keys()") and any(
            name.startswith("fake-snake-app-") for name in page.evaluate("caches.keys()")
        )

        context.set_offline(True)
        console.clear()
        page.reload()
        wait_for(
            page,
            lambda: any("game: started" in line for line in console),
            "the game did not start with the network off",
            console,
            seconds=90,
        )
        wait_for(
            page,
            lambda: teal_share(pixels(page, tmp_path / "offline.png")) > 0.2,
            "the board did not appear with the network off",
            console,
        )
        assert not [line for line in console if "Traceback" in line], "\n".join(console)
        browser.close()
