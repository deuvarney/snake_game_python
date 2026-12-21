"""Drawing the board, the snake, the food and the text."""

import math

import pygame

from snake import constants as c
from snake.game import Game, Status
from snake.layout import Rect
from snake.motion import mark_distances, points_at, resample, smooth, snake_path
from snake.sprites import make_apple, make_blob_shadow, make_board

Layers = list[tuple[float, float, c.Colour]]


class Renderer:
    def __init__(self, screen: pygame.Surface, rects: list[list[Rect]]):
        self.screen = screen
        self.rects = rects
        self.centres_x = [left + w / 2 for left, _, w, _ in rects[0]]
        self.centres_y = [row[0][1] + row[0][3] / 2 for row in rects]

        self.board = make_board(rects)
        self.apple = make_apple(c.FOOD_RADIUS)
        self.apple_shadow = make_blob_shadow(c.FOOD_RADIUS)
        self.hud_font = pygame.font.Font(None, c.HUD_FONT_SIZE)
        self.prompt_font = pygame.font.Font(None, c.PROMPT_FONT_SIZE)
        self.result_font = pygame.font.Font(None, c.RESULT_FONT_SIZE)

    # --- coordinates ---------------------------------------------------------------

    @staticmethod
    def _along(centres: list[float], index: float) -> float:
        """Pixel position for a fractional cell index, between neighbouring cell centres."""
        index = min(max(index, 0.0), len(centres) - 1.0)
        i = min(int(index), len(centres) - 2)
        return centres[i] + (centres[i + 1] - centres[i]) * (index - i)

    def _pixels(self, point: tuple[float, float]) -> tuple[float, float]:
        """Pixel position of a point given in cells (a cell's centre is column + 0.5)."""
        return (
            self._along(self.centres_x, point[0] - 0.5),
            self._along(self.centres_y, point[1] - 0.5),
        )

    def _cell_centre(self, position: tuple[int, int]) -> tuple[float, float]:
        x, y = position
        return (self.centres_x[x], self.centres_y[y])

    # --- drawing -------------------------------------------------------------------

    def draw(self, game: Game, progress: float = 1.0, now_ms: int = 0) -> None:
        """Draw everything.

        progress is how far through the current move the snake is, 0 to 1; now_ms is the
        time, for things that move on their own, like the food bobbing.
        """
        self.screen.blit(self.board, (0, 0))
        self._draw_hud(game)
        if game.food is not None:
            self._draw_food(game.food, now_ms)
        self._draw_snake(game, progress)
        self._draw_message(game)
        pygame.display.update()

    def _text(self, font, text, colour, centre, shadow=True):
        if shadow:
            dark = font.render(text, True, c.TEXT_SHADOW)
            self.screen.blit(dark, dark.get_rect(center=(centre[0] + 2, centre[1] + 3)))
        surface = font.render(text, True, colour)
        rect = surface.get_rect(center=centre)
        self.screen.blit(surface, rect)
        return rect

    def _draw_hud(self, game: Game) -> None:
        self._text(
            self.hud_font, f"Score  {game.score}", c.WHITE, (c.SCREEN_WIDTH // 2, c.HUD_HEIGHT // 2)
        )

    def _draw_food(self, position: tuple[int, int], now_ms: int) -> None:
        cx, cy = self._cell_centre(position)
        wave = math.sin(now_ms / 1000 * c.BOB_SPEED * 2 * math.pi)
        lift = (wave + 1) / 2 * c.BOB_HEIGHT * 2  # 0 at the bottom of the bob, up to 2 * BOB_HEIGHT
        shadow = self.apple_shadow
        self.screen.blit(shadow, shadow.get_rect(center=(cx + 3, cy + c.FOOD_RADIUS * 0.8)))
        self.screen.blit(self.apple, self.apple.get_rect(center=(cx, cy - lift)))

    def _draw_discs(self, layer, points, radius, layers: Layers, scale: int, origin) -> None:
        """Draw a shaded tube: for each layer, a disc at every point, shifted toward the light."""
        lx, ly = c.LIGHT
        ox, oy = origin
        for fraction, shift, colour in layers:
            dx = lx * radius * shift * 0.55
            dy = ly * radius * shift * 0.55
            r = radius * fraction * scale
            for x, y in points:
                pygame.draw.circle(layer, colour, ((x - ox + dx) * scale, (y - oy + dy) * scale), r)

    def _draw_snake(self, game: Game, progress: float) -> None:
        path = smooth(snake_path(game.previous_snake, game.snake, progress, game.grew))
        cells = resample(path, c.PATH_SPACING)
        body = [self._pixels(p) for p in cells]
        scale = c.SUPERSAMPLE

        # Work on just the part of the screen the snake covers, at a larger size.
        pad = c.HEAD_RADIUS + max(c.SHADOW_OFFSET) + 6
        xs, ys = [p[0] for p in body], [p[1] for p in body]
        area = pygame.Rect(
            int(min(xs)) - pad,
            int(min(ys)) - pad,
            int(max(xs) - min(xs)) + 2 * pad,
            int(max(ys) - min(ys)) + 2 * pad,
        ).clip(self.screen.get_rect())
        layer = pygame.Surface((area.w * scale, area.h * scale), pygame.SRCALPHA)
        layer.fill((0, 0, 0, 0))
        origin = area.topleft

        # Shadow, softest edge first; it is opaque-on-replace so overlaps don't darken.
        sx, sy = c.SHADOW_OFFSET
        shadow_points = [(x + sx, y + sy) for x, y in body]
        for grow, alpha in ((5, 26), (3, 36), (1, 46)):
            r = (c.BODY_RADIUS + grow) * scale
            for x, y in reversed(shadow_points):
                pygame.draw.circle(
                    layer, (0, 30, 30, alpha), ((x - origin[0]) * scale, (y - origin[1]) * scale), r
                )

        self._draw_discs(layer, list(reversed(body)), c.BODY_RADIUS, c.BODY_LAYERS, scale, origin)
        self._draw_marks(layer, game, progress, path, origin)
        self._draw_discs(layer, [body[0]], c.HEAD_RADIUS, c.HEAD_LAYERS, scale, origin)

        self.screen.blit(pygame.transform.smoothscale(layer, area.size), area.topleft)

    def _draw_marks(self, layer, game: Game, progress: float, path, origin) -> None:
        """Dark diamonds along the spine, fixed to the body so the snake visibly slides."""
        scale = c.SUPERSAMPLE
        length = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
        travelled = game.moves - 1 + progress
        distances = [
            d for d in mark_distances(travelled, c.MARK_SPACING, length) if 0.75 < d < length - 0.2
        ]
        lx, ly = c.LIGHT
        for cell in points_at(resample(path, 0.05), distances):
            x, y = self._pixels(cell)
            x += lx * c.BODY_RADIUS * 0.2
            y += ly * c.BODY_RADIUS * 0.2
            centre = ((x - origin[0]) * scale, (y - origin[1]) * scale)
            pygame.draw.circle(layer, c.MARK_COLOUR, centre, c.BODY_RADIUS * 0.36 * scale)
            pygame.draw.circle(
                layer,
                c.MARK_LIGHT_COLOUR,
                (centre[0] - scale, centre[1] - scale),
                c.BODY_RADIUS * 0.17 * scale,
            )

    def _draw_message(self, game: Game) -> None:
        """A panel over the middle of the board before the game and after it ends."""
        if game.running:
            return
        lines = []
        if game.status is Status.WON:
            lines.append((self.result_font, "You won!", c.WIN_TEXT))
        elif game.status is Status.LOST:
            lines.append((self.result_font, r"You lost! :'\(", c.LOSE_TEXT))
        lines.append((self.prompt_font, "Press [Enter] to start the game", c.WHITE))

        gap = 6
        height = sum(f.get_height() for f, _, _ in lines) + gap * (len(lines) - 1) + 40
        width = max(f.size(t)[0] for f, t, _ in lines) + 60
        board_centre = (
            c.BOARD_ORIGIN[0] + c.BOARD_WIDTH // 2,
            c.BOARD_ORIGIN[1] + int(c.BOARD_HEIGHT * c.MESSAGE_HEIGHT),
        )
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(panel, (8, 24, 30, 190), panel.get_rect(), border_radius=14)
        pygame.draw.rect(panel, (255, 255, 255, 60), panel.get_rect(), width=2, border_radius=14)
        rect = panel.get_rect(center=board_centre)
        self.screen.blit(panel, rect)

        y = rect.top + 20
        for font, text, colour in lines:
            self._text(font, text, colour, (rect.centerx, y + font.get_height() // 2))
            y += font.get_height() + gap
