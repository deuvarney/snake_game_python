"""Draw the pictures used by the README (docs/screenshots/) and by link previews
(web/preview.png), from the real game, offscreen. Run again after the look changes.

uv run python tools/make_screenshots.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pygame  # noqa: E402

from snake import constants as c  # noqa: E402
from snake.app import App, Page  # noqa: E402
from snake.game import Direction, Status  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
PREVIEW = ROOT / "web" / "preview.png"
PREVIEW_SIZE = (1200, 630)  # what link previews (Open Graph, Twitter) expect
PREVIEW_BACKGROUND = (11, 29, 34)  # the page's theme colour

# A snake winding down the board, head first, with a meal on its way to the tail.
SNAKE = [(8, 2), (7, 2), (6, 2), (5, 2), (4, 2), (3, 2), (3, 3), (3, 4), (4, 4), (5, 4), (6, 4)]
SNAKE += [(7, 4), (8, 4), (8, 5), (8, 6), (7, 6), (6, 6), (5, 6)]
FOOD = (10, 2)
WARM_UP_FRAMES = 40  # lets the face's eyes settle on the food before the frame that is kept


def render(app: App, frames: int = WARM_UP_FRAMES) -> pygame.Surface:
    """Draw a few frames, as the loop would, and return the last."""
    now = 0
    for _ in range(frames):
        now += 16
        app.renderer.draw(app.game, 0.6, now, app.view())
    return app.renderer.screen.copy()


def playing(app: App) -> None:
    game = app.game
    game.start()
    game.status = Status.PLAYING
    game.direction = Direction.RIGHT
    game.snake = list(SNAKE)
    game.previous_snake = SNAKE[1:] + [(4, 6)]
    game.food = FOOD
    game.meals = [3, 9]
    game.score = 7
    game.last_eaten = None


def make() -> dict[str, pygame.Surface]:
    shots = {}
    app = App(sound=False, store=None)
    shots["title"] = render(app, 4)

    playing(app)
    shots["playing"] = render(app)

    app.page = Page.SETTINGS
    app.game.status = Status.PAUSED
    shots["settings"] = render(app, 4)

    app.page = Page.GRAPHICS
    shots["graphics"] = render(app, 4)
    return shots


def preview(shot: pygame.Surface) -> pygame.Surface:
    """The playing frame, as large as fits, on the page's own colour."""
    canvas = pygame.Surface(PREVIEW_SIZE)
    canvas.fill(PREVIEW_BACKGROUND)
    scale = min(PREVIEW_SIZE[0] / shot.get_width(), PREVIEW_SIZE[1] / shot.get_height())
    size = (round(shot.get_width() * scale), round(shot.get_height() * scale))
    scaled = pygame.transform.smoothscale(shot, size)
    canvas.blit(scaled, ((PREVIEW_SIZE[0] - size[0]) // 2, (PREVIEW_SIZE[1] - size[1]) // 2))
    return canvas


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    shots = make()
    for name, surface in shots.items():
        pygame.image.save(surface, SHOTS / f"{name}.png")
    pygame.image.save(preview(shots["playing"]), PREVIEW)
    print(f"{len(shots)} screenshots in {SHOTS.relative_to(ROOT)}, and {PREVIEW.relative_to(ROOT)}")
    print(f"window {c.SCREEN_SIZE}")


if __name__ == "__main__":
    main()
