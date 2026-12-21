"""The window, the input handling and the main loop."""

import pygame

from snake import constants as c
from snake.game import Direction, Game, Grid
from snake.layout import cell_rects, grid_lines
from snake.render import Renderer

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
        self.elapsed_ms = 0  # time since the last move

    def run(self) -> None:
        dt = 0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle(event)

            self.update(dt)
            self.renderer.draw(self.game, self.progress)
            # After a long stall (a dragged window, say) move at most once, not in a burst.
            dt = min(self.clock.tick(c.FPS), c.MOVE_INTERVAL_MS)

    def handle(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key in KEY_DIRECTIONS:
            self.game.steer(KEY_DIRECTIONS[event.key])
        elif event.key == pygame.K_RETURN and not self.game.running:
            self.game.start()
            self.elapsed_ms = 0

    def update(self, dt_ms: int) -> None:
        """Advance time, making a move each time a full interval has passed."""
        if not self.game.running:
            return
        self.elapsed_ms += dt_ms
        while self.elapsed_ms >= c.MOVE_INTERVAL_MS and self.game.running:
            self.game.step()
            self.elapsed_ms -= c.MOVE_INTERVAL_MS

    @property
    def progress(self) -> float:
        """How far through the current move the snake is, from 0 to 1."""
        if not self.game.running:
            return 1.0
        return self.elapsed_ms / c.MOVE_INTERVAL_MS


def main() -> None:
    try:
        App().run()
    finally:
        pygame.quit()
