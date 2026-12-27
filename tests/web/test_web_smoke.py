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
from snake.layout import cell_rects
from snake.menu import (
    MORE_ROWS,
    OPEN_MORE,
    OPEN_TOUCH,
    SETTINGS_ROWS,
    game_panel,
    more_panel,
    settings_panel,
    touch_panel,
)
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
    def log_message(self, format, *args):  # noqa: A002  (the name the base class uses)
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


def arrow(layout, row, side):
    """The centre of one of a choice row's two arrows (0 left, 1 right)."""
    arrows = layout.arrows[row]
    assert arrows is not None, "that row has no arrows"
    return arrows[side].center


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
        click(page, arrow(settings, 0, 1))  # the right arrow of "Difficulty": Hard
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
        tap(settings.rows[SETTINGS_ROWS.index(OPEN_MORE)].center)  # "More options" opens a page
        page.wait_for_timeout(700)
        more = panel_layout(fonts, more_panel(Settings()), board)
        tap(more.rows[MORE_ROWS.index(OPEN_TOUCH)].center)  # and "Touch controls" another
        page.wait_for_timeout(700)
        controls = panel_layout(fonts, touch_panel(Settings()), board)
        tap(arrow(controls, 0, 1))  # its first row, Controls: right arrow, Auto -> Swipe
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


def test_developer_options_in_the_address_reach_the_game(site, tmp_path):
    """?debug=1 starts with the overlay on, which draws a white grid over the board, and
    ?length=30 starts a long snake. Neither is there without them."""
    pygame.init()
    pygame.display.set_mode((1, 1))
    rects = cell_rects(c.COLUMNS, c.ROWS, c.CELL_SIZE, c.GAP, c.BOARD_ORIGIN)
    left, top, _, _ = rects[c.ROWS - 1][0]  # the bottom left cell, clear of the title panel
    spot = (left + 10, top)  # on the top edge of that cell, where the overlay draws a line
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for query, grid in (("?seed=1&length=30&debug=1", True), ("", False)):
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
            page.add_init_script(BLOCK_AUTOPLAY)
            page.on("console", lambda message: console.append(message.text))
            page.goto(site + query)
            wait_for(
                page,
                lambda page=page: teal_share(pixels(page, tmp_path / "title.png")) > 0.2,
                "the board never appeared",
                console,
            )
            page.wait_for_timeout(1500)
            image = pixels(page, tmp_path / "dev.png")
            assert (tuple(image.get_at(spot))[:3] == c.DEBUG_GRID) is grid, query
            page.close()
        assert not [line for line in console if "Traceback" in line], "\n".join(console)
        browser.close()


def test_the_f_key_takes_the_page_fullscreen_and_back(site, tmp_path):
    """The game asks the page (window.toggle_fullscreen) a frame after the key, still inside the
    browser's window for acting on a gesture, and the canvas is fitted to the page again."""
    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.add_init_script(BLOCK_AUTOPLAY)
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(
            page,
            lambda: teal_share(pixels(page, tmp_path / "title.png")) > 0.2,
            "the board never appeared",
            console,
        )
        page.wait_for_timeout(1000)
        assert page.evaluate("typeof window.toggle_fullscreen") == "function"
        page.keyboard.press("f")
        wait_for(
            page,
            lambda: page.evaluate("document.fullscreenElement !== null"),
            "F did not take the page fullscreen",
            console,
        )
        page.keyboard.press("f")
        wait_for(
            page,
            lambda: page.evaluate("document.fullscreenElement === null"),
            "F again did not leave fullscreen",
            console,
        )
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


def test_a_swipe_that_starts_outside_the_canvas_steers_on_a_phone(site, tmp_path):
    """Held upright, a phone shows the tall board with a sliver of page above and below it. A swipe
    that starts in that page is passed on to the game (see web/page.tmpl). The snake starts
    heading right; swiping down from above the canvas must turn it down."""
    from snake.shape import tall_for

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
        viewport = page.viewport_size
        assert box is not None and viewport is not None
        assert box["y"] > 8, "the phone's canvas should leave some page above it"
        shape = tall_for(viewport["width"], viewport["height"])
        assert tuple(page.evaluate("[canvas.width, canvas.height]")) == shape.screen_size
        scale = box["width"] / shape.screen_size[0]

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
            pygame.Rect(shape.board_origin, (shape.board_width, shape.board_height)),
        )
        # Play, then swipe at once: the snake runs into the wall in about two seconds, and a phone
        # screenshot takes a good fraction of one on a slow machine, so nothing is taken between.
        send("touchStart", [inside(title.rows[0].center)])
        send("touchEnd", [])
        x, top = box["x"] + box["width"] / 2, box["y"] / 2  # in the page above the canvas
        send("touchStart", [(x, top)])
        for step in range(1, 7):
            send("touchMove", [(x, top + 14 * step)])
        send("touchEnd", [])
        page.wait_for_timeout(500)
        image = pixels(page, tmp_path / "after.png")
        # The snake starts level, in the middle row, heading right. If it had turned down its green is
        # lower on average than that row; if the swipe had not got through it would not be.
        dpr = image.get_width() / viewport["width"]  # a phone's screenshot is in device pixels
        row = cell_rects(shape.columns, shape.rows, c.CELL_SIZE, c.GAP, shape.board_origin)[
            shape.start[1]
        ]
        _, top_of_cell, _, cell_height = row[shape.start[0]]
        level = (box["y"] + (top_of_cell + cell_height / 2) * scale) * dpr
        height = snake_height(image)
        assert height > level + 10, (
            f"the snake did not turn down (at {height:.0f}, level is {level:.0f})"
        )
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


CANVAS_BOX = """() => {
  const canvas = document.getElementById('canvas'), box = canvas.getBoundingClientRect();
  return {size: [canvas.width, canvas.height], left: box.left, top: box.top,
          width: box.width, height: box.height, page: [innerWidth, innerHeight]};
}"""


def test_a_phone_gets_a_tall_board_that_follows_it_when_it_is_turned(site, tmp_path):
    """Held upright a phone is a tall, narrow screen: the board is tall to fill it, becomes the
    wide board when the phone is turned sideways, and fits the screen again when turned back.
    (Turned back, the page once stayed as wide as the sideways board and the game overflowed.)"""
    from snake.shape import WIDE, tall_for

    console = []
    upright = sync_api.ViewportSize(width=390, height=844)
    sideways = sync_api.ViewportSize(width=844, height=390)
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport=upright, has_touch=True, is_mobile=True)
        page = context.new_page()
        page.on("console", lambda message: console.append(message.text))
        page.goto(site)
        wait_for(
            page,
            lambda: not page.locator("#splash").count(),
            "the loading screen never went away",
            console,
        )

        def settled(shape, viewport, what):
            """The canvas is the shape's size and fills the page's width or height, centred."""

            def fits():
                box = page.evaluate(CANVAS_BOX)
                if tuple(box["size"]) != shape.screen_size or box["page"] != list(
                    viewport.values()
                ):
                    return False
                full = abs(box["width"] - viewport["width"]) < 2 or (
                    abs(box["height"] - viewport["height"]) < 2
                )
                inside = (
                    box["width"] <= viewport["width"] + 1
                    and box["height"] <= viewport["height"] + 1
                )
                return full and inside

            wait_for(page, fits, what + "\n" + str(page.evaluate(CANVAS_BOX)), console, seconds=20)
            box = page.evaluate(CANVAS_BOX)
            shot = pixels(page, tmp_path / "turned.png")
            # the part of the board away from the title panel and the snake is teal tiles: the top
            # of a tall board (the panel is below the start), the bottom of a wide one (above it)
            rows = (0.86, 0.88, 0.9, 0.92) if shape == WIDE else (0.12, 0.15, 0.18, 0.21)
            ys = [int(box["top"] + box["height"] * f) for f in rows]
            xs = [int(box["left"] + box["width"] * f) for f in (0.2, 0.35, 0.5, 0.65, 0.8)]
            teal = [_is_teal(shot.get_at((x, y))) for x in xs for y in ys]
            return box, sum(teal) / len(teal) > 0.3

        box, teal = settled(
            tall_for(390, 844), upright, "the upright phone did not get the tall board"
        )
        assert box["height"] > 0.9 * upright["height"]  # it fills the screen, not a strip in it
        assert teal

        page.set_viewport_size(sideways)
        box, teal = settled(WIDE, sideways, "turning sideways did not give the wide board")
        assert teal

        page.set_viewport_size(upright)
        box, teal = settled(
            tall_for(390, 844), upright, "turning back did not give the tall board again"
        )
        assert teal
        assert not any("Traceback" in line for line in console), console
        browser.close()


@pytest.mark.parametrize(
    ("choice", "viewport", "shape"),
    [
        ("wide", {"width": 390, "height": 844}, "wide"),  # a phone held upright, but Wide chosen
        ("tall", {"width": 844, "height": 390}, "tall"),  # held sideways, but Tall chosen
    ],
)
def test_a_board_shape_chosen_in_settings_wins_over_the_phone(
    site, tmp_path, choice, viewport, shape
):
    """The setting is kept in the browser and read when the game starts."""
    from snake.shape import SHAPES

    console = []
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport=viewport, has_touch=True, is_mobile=True)
        context.add_init_script(
            "localStorage.setItem('fake-snake-settings', "
            f"JSON.stringify({{version: 1, board_shape: '{choice}'}}))"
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
        wait_for(
            page,
            lambda: tuple(page.evaluate(CANVAS_BOX)["size"]) == SHAPES[shape].screen_size,
            f"{choice} was chosen but the board is {page.evaluate(CANVAS_BOX)['size']}",
            console,
            seconds=20,
        )
        box = page.evaluate(CANVAS_BOX)
        assert box["width"] <= viewport["width"] + 1 and box["height"] <= viewport["height"] + 1
        assert not any("Traceback" in line for line in console), console
        browser.close()
