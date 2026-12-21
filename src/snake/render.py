"""Drawing the board, the snake and the text."""

import pygame

from snake import constants as c
from snake.game import Game, Status
from snake.layout import Point, Rect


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
        self.score_font = pygame.font.Font(None, c.SCORE_FONT_SIZE)
        self.prompt_font = pygame.font.Font(None, c.PROMPT_FONT_SIZE)
        self.result_font = pygame.font.Font(None, c.RESULT_FONT_SIZE)

    def _rect(self, position: tuple[int, int]) -> Rect:
        x, y = position
        return self.rects[y][x]

    def draw(self, game: Game) -> None:
        screen = self.screen
        screen.fill(c.TEAL)

        for start, end in self.lines:
            pygame.draw.line(screen, c.BLACK, start, end, c.LINE_WIDTH)

        for index, cell in enumerate(game.snake):
            colour = c.SNAKE_HEAD if index == 0 else c.GREEN
            pygame.draw.rect(screen, colour, self._rect(cell))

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
