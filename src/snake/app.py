"""The window, the input handling and the main loop."""

import pygame

from snake import constants as c
from snake.audio import Audio
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.render import Renderer

KEY_DIRECTIONS = {
    pygame.K_UP: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
}


PAUSE_KEYS = (pygame.K_ESCAPE, pygame.K_p)


class App:
    def __init__(self, sound: bool = True):
        pygame.init()
        pygame.display.set_caption(c.CAPTION)
        self.clock = pygame.time.Clock()
        self.screen = pygame.display.set_mode(c.SCREEN_SIZE)

        rects = cell_rects(c.COLUMNS, c.ROWS, c.CELL_SIZE, c.GAP, c.BOARD_ORIGIN)
        self.game = Game(Grid(c.COLUMNS, c.ROWS), c.START_POSITION)
        self.renderer = Renderer(self.screen, rects)
        self.audio = Audio(enabled=sound)
        self.elapsed_ms = 0  # time since the last move

    def run(self) -> None:
        dt = 0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle(event)

            self.update(dt)
            self.renderer.draw(
                self.game, self.progress, pygame.time.get_ticks(), muted=self.audio.muted
            )
            # After a long stall (a dragged window, say) move at most once, not in a burst.
            dt = min(self.clock.tick(c.FPS), c.MOVE_INTERVAL_MS)

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWFOCUSLOST:
            self.game.pause()  # don't let the snake wander off while the window is in the background
            return
        if event.type != pygame.KEYDOWN:
            return
        game = self.game
        if event.key in KEY_DIRECTIONS:
            game.steer(KEY_DIRECTIONS[event.key])
        elif event.key == pygame.K_RETURN and game.status in (
            Status.READY,
            Status.LOST,
            Status.WON,
        ):
            game.start()
            self.elapsed_ms = 0
        elif event.key in PAUSE_KEYS and game.status in (Status.PLAYING, Status.PAUSED):
            game.toggle_pause()
            self.audio.play("pause")
        elif event.key == pygame.K_m:
            self.audio.toggle_mute()

    def update(self, dt_ms: int) -> None:
        """Advance time, making a move each time a full interval has passed."""
        if not self.game.running:
            return
        self.elapsed_ms += dt_ms
        while self.elapsed_ms >= c.MOVE_INTERVAL_MS and self.game.running:
            self.game.step()
            self.elapsed_ms -= c.MOVE_INTERVAL_MS
            self.audio.play_events(self.game.take_events())

    @property
    def progress(self) -> float:
        """How far through the current move the snake is, from 0 to 1."""
        if self.game.status in (Status.PLAYING, Status.PAUSED):
            return self.elapsed_ms / c.MOVE_INTERVAL_MS  # a paused snake stays where it is
        return 1.0


def main() -> None:
    try:
        App().run()
    finally:
        pygame.quit()
