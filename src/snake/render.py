"""Drawing the board, the snake and the text."""

import pygame

from snake import constants as c
from snake.game import Game, Status
from snake.layout import Point, Rect
from snake.motion import resample, smooth, snake_path


class Renderer:
    def __init__(
        self,
        screen: pygame.Surface,
        rects: list[list[Rect]],
        lines: list[tuple[Point, Point]],
    ):
        self.screen = screen
        self.rects = rects
        self.lines = lines
        self.centres_x = [left + w / 2 for left, _, w, _ in rects[0]]
        self.centres_y = [row[0][1] + row[0][3] / 2 for row in rects]
        self.score_font = pygame.font.Font(None, c.SCORE_FONT_SIZE)
        self.prompt_font = pygame.font.Font(None, c.PROMPT_FONT_SIZE)
        self.result_font = pygame.font.Font(None, c.RESULT_FONT_SIZE)

    def _rect(self, position: tuple[int, int]) -> Rect:
        x, y = position
        return self.rects[y][x]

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

    def draw(self, game: Game, progress: float = 1.0) -> None:
        """Draw everything. progress is how far through the current move the snake is, 0 to 1."""
        screen = self.screen
        screen.fill(c.TEAL)

        for start, end in self.lines:
            pygame.draw.line(screen, c.BLACK, start, end, c.LINE_WIDTH)

        path = snake_path(game.previous_snake, game.snake, progress, game.grew)
        body = [self._pixels(p) for p in resample(smooth(path), c.PATH_SPACING)]
        for point in reversed(body):  # tail first, so the head ends up on top
            pygame.draw.circle(screen, c.GREEN, point, c.BODY_RADIUS)
        pygame.draw.circle(screen, c.SNAKE_HEAD, body[0], c.BODY_RADIUS)

        if game.food is not None:
            pygame.draw.rect(screen, c.FOOD, self._rect(game.food))

        score = self.score_font.render(f"{game.score}", True, c.BLACK)
        screen.blit(score, c.SCORE_POSITION)

        if not game.running:
            prompt = self.prompt_font.render(
                "Press [Enter] to start the game", True, c.BLACK, c.WHITE
            )
            screen.blit(prompt, c.PROMPT_POSITION)

        if game.status is Status.WON:
            text = self.result_font.render("You won!", True, c.GREEN, c.WHITE)
            screen.blit(text, c.WIN_POSITION)

        if game.status is Status.LOST:
            text = self.result_font.render(r"You lost! :'\(", True, c.RED, c.WHITE)
            screen.blit(text, c.LOSE_POSITION)

        pygame.display.update()
