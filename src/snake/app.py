"""The window, the input handling and the main loop."""

import pygame

from snake import constants as c
from snake.game import Direction, Game, Grid
from snake.layout import cell_rects, grid_lines
from snake.render import Renderer

MOVE_SNAKE_EVENT = pygame.USEREVENT + 1

KEY_DIRECTIONS = {
    pygame.K_UP: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
}


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(c.CAPTION)
        self.clock = pygame.time.Clock()
        self.screen = pygame.display.set_mode(c.SCREEN_SIZE)

        rects = cell_rects(c.SCREEN_SIZE, c.LINE_WIDTH, c.CELL_SIZE)
        lines = grid_lines(c.SCREEN_SIZE, c.LINE_WIDTH, c.CELL_SIZE)
        self.game = Game(Grid(columns=len(rects[0]), rows=len(rects)), c.START_POSITION)
        self.renderer = Renderer(self.screen, rects, lines)

    def run(self) -> None:
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return

            self.renderer.draw(self.game)
            self.clock.tick(c.FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle(event)

    def handle(self, event: pygame.event.Event) -> None:
        game = self.game
        if event.type == pygame.KEYDOWN:
            if event.key in KEY_DIRECTIONS:
                game.steer(KEY_DIRECTIONS[event.key])
            elif event.key == pygame.K_RETURN and not game.running:
                game.start()
                self._start_timer()

            # A direction key moves the snake straight away and restarts the timer.
            if game.running and event.key in KEY_DIRECTIONS:
                self._start_timer()
                game.step()
        elif event.type == MOVE_SNAKE_EVENT and game.running:
            game.step()

        if not game.running:
            self._stop_timer()

    def _start_timer(self) -> None:
        pygame.time.set_timer(MOVE_SNAKE_EVENT, c.MOVE_INTERVAL_MS)

    def _stop_timer(self) -> None:
        pygame.time.set_timer(MOVE_SNAKE_EVENT, 0)


def main() -> None:
    try:
        App().run()
    finally:
        pygame.quit()
