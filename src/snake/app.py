"""The window, the input handling, the menus and the main loop."""

import asyncio
import datetime
import random
import time
from enum import Enum
from pathlib import Path

import pygame

from snake import adapt, fullscreen, keys, menu, touch
from snake import constants as c
from snake import dev as developer
from snake import graphics as gfx
from snake.audio import Audio
from snake.dev import DevOptions
from snake.game import Direction, Game, Grid, Status
from snake.layout import cell_rects
from snake.menu import Panel, View
from snake.render import Renderer
from snake.scores import LETTERS, Scores, board_key, load_scores, save_scores
from snake.settings import (
    Difficulty,
    Settings,
    load_settings,
    save_settings,
    speed_up_interval,
    variant_in_use,
)
from snake.shape import SHAPES, WIDE, Shape, pick, window_size
from snake.stats import FrameStats
from snake.storage import BrowserStore, FileStore, in_browser
from snake.touch import (
    Joystick,
    SwipeTracker,
    coarse_pointer,
    dpad_hit,
    joystick_centre,
    joystick_radius,
)
from snake.ui import panel_layout

# The arrow keys and WASD do the same everywhere: steer, and move about the menus.
KEY_DIRECTIONS = {
    pygame.K_UP: Direction.UP,
    pygame.K_w: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_s: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_a: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
    pygame.K_d: Direction.RIGHT,
}
PAUSE_KEYS = (pygame.K_ESCAPE, pygame.K_p)
SELECT_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)


class Page(Enum):
    GAME = "game"  # the board, with the title, pause or game-over panel when not playing
    SETTINGS = "settings"
    MORE = "more"  # these four are opened from the settings page (touch, from more; performance,
    TOUCH = "touch"  # from graphics); Back goes to the page they were opened from
    SCORES = "scores"  # opened from the title or the game-over panel; Back returns there
    INITIALS = "initials"  # after a game that made the table, in place of the game-over panel
    GRAPHICS = "graphics"
    PERFORMANCE = "performance"
    KEYS = "keys"  # from more: a key of your own for each direction
    EXPERIMENTS = "experiments"  # from extras: things being tried, each off by default
    VARIANTS = "variants"  # from extras: walls, obstacles, bonus food
    EXTRAS = "extras"  # from more: what is not a setting (clearing the scores)


class App:
    def __init__(
        self,
        sound: bool = True,
        store=None,
        window=None,
        dev: DevOptions | None = None,
        scores_store=None,
        today=None,
    ):
        """sound=False skips the mixer. store is where settings are kept (see storage.py); None
        keeps none (tests use that so they never touch a player's real settings). window is the
        browser page's `window`, which is told when a swipe outside the canvas should steer; by
        default the real one in a browser, and none on the desktop. dev holds the developer
        options (a seed, a long start, slow motion, the overlay; see dev.py), none by default.
        scores_store is where the best scores are kept (none keeps none, as with store); today
        gives the date to put against a score, as "2026-12-27"."""
        Audio.prepare(in_browser())
        pygame.init()
        pygame.display.set_caption(c.CAPTION)
        self.clock = pygame.time.Clock()
        self._window = window if window is not None else browser_window()
        self.store = store
        self.dev = dev or DevOptions()
        self.debug = self.dev.debug  # the developer overlay is showing
        self._dev_clock_ms = 0.0  # time as the picture sees it, which slow motion stretches
        self.settings: Settings = load_settings(store)
        self.scores_store = scores_store
        self.scores: Scores = load_scores(scores_store)
        self._today = today or (lambda: datetime.date.today().isoformat())
        self._board = (self.settings.difficulty, False)  # what the game in progress is scored as
        self._scored = True  # the last game has been looked at for the table (none to look at yet)
        self._pending = 0  # the score waiting for its initials
        self._letters: list[str] = list(self.settings.initials)
        self._scores_board = self._board  # which table the Scores page is showing
        self.shape = WIDE
        self.shape = self._wanted_shape() or WIDE
        self._build_board()
        self.audio = Audio(enabled=sound)
        self._shape_wait_ms = 0.0  # time since the page's shape was last looked at
        self._anywhere = False  # whether the page was last told a swipe outside the canvas steers
        self.touch_seen = touch_device()  # a touch has happened, or the browser says it is a phone
        self._swipe = SwipeTracker()
        self._stick = Joystick()
        self._frame_divisor = 1  # draw every this many refreshes (the frame-rate setting)
        self._pad_pressed: Direction | None = None  # the on-screen arrow a finger is on
        self.stats = FrameStats()  # for the readout under the board (Settings > Graphics, or F3)

        self.page = Page.GAME
        self.selected = 0  # the highlighted row of whichever menu is showing
        self._game_selected = 0  # where to come back to when leaving the settings page
        self._return_selected: list[int] = []  # and to each page a sub-page was opened from
        self._menu_status = self.game.status
        self.interval_ms = self.settings.difficulty.interval_ms  # for the game in progress
        self._base_interval_ms = self.interval_ms  # the difficulty's, before any speed-up
        self._speed_up = False  # whether the game in progress speeds up as it scores
        self.elapsed_ms: float = 0  # time since the last move
        self.mouse: tuple[int, int] | None = None  # where the pointer last was
        self.countdown_ms: float | None = None  # time left of the get-ready count after a pause
        self._confirm_clear = False  # Clear scores has been asked once and waits for a second
        self._auto = adapt.AutoQuality(top=len(gfx.PRESET_ORDER) - 1)  # experimental auto quality
        self._auto_key: object = None  # what the auto level was last worked out from
        self._waiting_key: str | None = None  # the direction listening for its key (Keyboard page)
        self._key_note: str | None = None  # why the last key was refused
        self._own_keys: dict[int, Direction] = {}  # the keys players added, by key code
        self._apply_settings()

    def _build_board(self) -> None:
        """The window, the game and the renderer for the current shape."""
        shape = self.shape
        self.screen = pygame.display.set_mode(shape.screen_size)
        rects = cell_rects(shape.columns, shape.rows, c.CELL_SIZE, c.GAP, shape.board_origin)
        seed = self.dev.seed
        self.game = Game(
            Grid(shape.columns, shape.rows),
            shape.start,
            random.Random(seed) if seed is not None else None,
        )
        rng = random.Random(seed) if seed is not None else None
        self.renderer = Renderer(self.screen, rects, rng=rng, shape=shape)
        self._refit_page()

    def _refit_page(self) -> None:
        """Ask the page to fit its canvas to the window now. The page starts the canvas at 1 x 1
        and fits it once, which on a slow load can happen before the game has set its real size,
        leaving it squeezed (measured: a 692 x 554 board shown 554 x 554, so clicks missed what
        they were on) with nothing to fit it again. Quietly nothing on the desktop."""
        fit = getattr(self._window, "window_resize", None)
        if fit is None:
            return
        try:
            fit()
        except Exception:
            pass

    def _wanted_shape(self) -> Shape | None:
        """The shape the setting asks for: wide or tall as chosen, or on Auto the one that suits
        the page's window (the tall one on a phone held upright). None on Auto when there is no
        page to ask (the desktop), which keeps the shape in use."""
        choice = self.settings.board_shape
        size = window_size(self._window)
        if size is None:  # no page to ask: Wide or Tall as chosen, and on Auto, as it is
            return SHAPES.get(choice)
        return pick(*size, self.shape, choice)

    def _fit_shape(self) -> None:
        """Take the board shape that is wanted now, if it is not the one in use. That is a new
        window and a new game, so it is only done between games: on the title, and when a new
        game is chosen."""
        wanted = self._wanted_shape()
        if wanted is None or wanted == self.shape:
            return
        self.shape = wanted
        self._build_board()
        self._apply_settings()
        self.elapsed_ms = 0
        self._menu_status = self.game.status

    # --- the loop ------------------------------------------------------------------------

    async def run(self, on_first_frame=None) -> None:
        """The main loop. It is async so that in a browser each frame can hand control back.
        on_first_frame, if given, is called once the first frame has been drawn."""
        dt = 0
        frame = 0  # refreshes so far, for drawing only every 2nd or 3rd
        waited_ms = 0.0  # time since the last frame that was drawn
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle(event)

            self.update(dt)
            drawing = frame % self._frame_divisor == 0
            if drawing:
                started = time.perf_counter()
                self.renderer.draw(self.game, self.progress, self._now_ms(), self.view())
                drawn_ms = (time.perf_counter() - started) * 1000
                if on_first_frame is not None:
                    on_first_frame()
                    on_first_frame = None
            period = self.clock.tick(c.FPS)
            self._dev_clock_ms += period / self.dev.slow
            frame += 1
            waited_ms += period
            if drawing:
                self.note_frame(waited_ms, drawn_ms)
                waited_ms = 0.0
            # After a long stall (a dragged window, say) move at most once, not in a burst.
            dt = min(period, self.interval_ms)
            await asyncio.sleep(0)

    def _now_ms(self) -> int:
        """The time the picture goes by: the real time, or slow motion's slowed one."""
        return int(self._dev_clock_ms) if self.dev.slow != 1 else pygame.time.get_ticks()

    def update(self, dt_ms: float) -> None:
        """Advance time, making a move each time a full interval has passed."""
        self._tell_page()
        self._check_game_over()
        dt_ms /= self.dev.slow  # slow motion: everything takes longer
        if self.countdown_ms is not None:
            self.countdown_ms -= dt_ms
            if self.countdown_ms <= 0:
                self.countdown_ms = None
                self.game.resume()
                self.audio.play("pause")
            return
        if self.game.status is Status.READY and self.page is Page.GAME:
            self._shape_wait_ms += dt_ms  # the title: follow the window if it was turned
            if self._shape_wait_ms >= c.SHAPE_CHECK_MS:
                self._shape_wait_ms = 0.0
                self._fit_shape()
        if not self.game.running:
            return
        self._hold_stick()
        self.elapsed_ms += dt_ms
        while self.elapsed_ms >= self.interval_ms and self.game.running:
            self.game.step()
            self.elapsed_ms -= self.interval_ms
            self.audio.play_events(self.game.take_events())
            if self._speed_up:
                self.interval_ms = speed_up_interval(self._base_interval_ms, self.game.score)
        self._check_game_over()

    @property
    def progress(self) -> float:
        """How far through the current move the snake is, from 0 to 1."""
        if self.game.status in (Status.PLAYING, Status.PAUSED):
            return self.elapsed_ms / self.interval_ms  # a paused snake stays where it is
        return 1.0

    # --- what is on screen ---------------------------------------------------------------

    @property
    def touch_mode(self) -> str:
        """How steering by touch is set up now: "swipe", "buttons", "joystick" or "off"."""
        return touch.resolve(self.settings.touch, self.touch_seen)

    def panel(self) -> Panel | None:
        if self.counting_down:
            return None
        self._sync_menu()
        if self.page is not Page.GAME:
            in_game = self.game.status in (Status.PAUSED, Status.PLAYING)
            if self.page is Page.SCORES:
                difficulty, speed_up = self._scores_board
                table = self.scores.table(board_key(difficulty.key, speed_up))
                return menu.scores_panel(difficulty, speed_up, table, self.selected)
            if self.page is Page.INITIALS:
                return menu.initials_panel("".join(self._letters), self._pending, self.selected)
            if self._waiting_key is not None and (
                self.page is not Page.KEYS
                or self._page_rows()[self.selected] != menu.KEY_PREFIX + self._waiting_key
            ):
                self._waiting_key = self._key_note = None  # went elsewhere: stop listening
            if self.page is Page.EXTRAS and self.selected != menu.EXTRAS_ROWS.index(
                menu.CLEAR_SCORES
            ):
                self._confirm_clear = False  # moved off the row: the question is forgotten
            return menu.page_panel(
                self.page.value,
                self.settings,
                self.selected,
                in_game,
                self._fullscreen_state(),
                self._confirm_clear,
                not self.scores.is_empty(),
                self._waiting_key,
                self._key_note,
            )
        over = self.game.status in (Status.LOST, Status.WON)
        best = self.scores.best(self._game_key) if over else None
        return menu.game_panel(
            self.game.status, self.selected, self.game.score, self.touch_mode, best
        )

    def view(self) -> View:
        button = self.button_state()
        hot = button is not None and self.mouse is not None and self._over_button(self.mouse)
        return View(
            self.panel(),
            self.settings.difficulty.label,
            not self.settings.sound,
            button,
            hot,
            self._countdown_view(),
            self._stats_text() if self.settings.show_fps else None,
            dpad=self._steering_by_touch("buttons"),
            dpad_pressed=self._pad_pressed,
            joystick=self._steering_by_touch("joystick"),
            stick=self._stick.offset if self._stick.active else None,
            footer=self._footer(),
            debug=self._debug_lines() if self.debug else None,
        )

    def _stats_text(self) -> str:
        text = self.stats.text(len(self.game.snake))
        if self.settings.auto_quality:
            text += f"   auto {gfx.PRESET_ORDER[self._auto.level]}"
        return text

    def _footer(self) -> str | None:
        """The key hints under the board on the title (a finger has its own note instead)."""
        title = self.page is Page.GAME and self.game.status is Status.READY
        return menu.TITLE_FOOTER if title and self.touch_mode == "off" else None

    @property
    def _game_key(self) -> str:
        """The table the game in progress, or the last one, is scored in."""
        return board_key(self._board[0].key, self._board[1])

    def _debug_lines(self) -> tuple[str, ...]:
        game, dev = self.game, self.dev
        speed = f"move {self.interval_ms} ms"
        if dev.slow != 1:
            speed += f", slow x{dev.slow:g}"
        if dev.seed is not None:
            speed += f", seed {dev.seed}"
        return (
            speed,
            f"{game.status.value}, progress {self.progress:.2f}",
            f"length {len(game.snake)}, meals {game.meals}, score {game.score}",
            f"head {game.head}, food {game.food}",
        )

    @property
    def counting_down(self) -> bool:
        return self.countdown_ms is not None

    def _countdown_view(self) -> tuple[int, float] | None:
        """The number to show while getting ready, and how far through it we are."""
        if self.countdown_ms is None:
            return None
        elapsed = c.COUNTDOWN_STEPS * c.COUNTDOWN_STEP_MS - self.countdown_ms
        step = min(int(elapsed // c.COUNTDOWN_STEP_MS), c.COUNTDOWN_STEPS - 1)
        return c.COUNTDOWN_STEPS - step, (
            elapsed - step * c.COUNTDOWN_STEP_MS
        ) / c.COUNTDOWN_STEP_MS

    def button_state(self) -> str | None:
        """What the corner button does now: "menu" opens the menu (pausing), "close" closes it,
        None when the menu is already the whole screen and there is nothing to close."""
        if self.page is not Page.GAME or self.game.status is Status.PAUSED:
            return "close"
        return "menu" if self.game.status is Status.PLAYING else None

    def _over_button(self, pos: tuple[int, int]) -> bool:
        return pygame.Rect(self.shape.menu_button).collidepoint(pos)

    def _sync_menu(self) -> None:
        """Start from the top of the menu whenever the game moves to a new state."""
        if self.game.status is not self._menu_status:
            self._menu_status = self.game.status
            if self.page is Page.GAME:
                self.selected = 0

    # --- input ---------------------------------------------------------------------------

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWFOCUSLOST:
            self.countdown_ms = None
            self._waiting_key = self._key_note = None
            self.game.pause()  # don't let the snake wander off while the window is in the background
            return
        if getattr(event, "touch", False) or event.type == pygame.FINGERDOWN:
            self.touch_seen = True  # a finger, not a mouse: this is a touch screen
        if event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
            if not self._touch_drag(event.pos):
                self._hover(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.mouse = event.pos
            if not self._touch_press(event.pos):
                self._click(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._swipe.release()
            self._stick.release()
            self._pad_pressed = None
            return
        if event.type != pygame.KEYDOWN:
            return
        self._sync_menu()
        key = event.key
        if self._waiting_key is not None and self.page is Page.KEYS:
            self._take_key(key)
        elif key == pygame.K_m:
            self._change_setting("sound", 0, wrap=True)
        elif key == pygame.K_f:
            self._toggle_fullscreen()
        elif key == pygame.K_F3:
            self._change_setting("fps", 0, wrap=True)
        elif key == pygame.K_F4 and self.dev.enabled:  # the overlay, in developer mode only
            self.debug = not self.debug
        elif self.counting_down:
            if key in PAUSE_KEYS:
                self.countdown_ms = None  # changed their mind: back to the pause menu
        elif self.page is not Page.GAME:
            self._settings_key(key)
        elif self.game.status is Status.PLAYING:
            way = self._direction_of(key)
            if way is not None:
                self.game.steer(way)
            elif key in PAUSE_KEYS:
                self.game.pause()
                self.audio.play("pause")
        else:
            self._menu_key(key)

    # --- the mouse (and touch, which the browser reports as the mouse) ------------------------

    # --- steering by touch: swipes and the on-screen arrows -----------------------------------

    def _steering_by_touch(self, mode: str) -> bool:
        """Whether a finger (or mouse) on the board steers in this mode right now."""
        return (
            self.touch_mode == mode
            and self.page is Page.GAME
            and self.game.status is Status.PLAYING
            and not self.counting_down
        )

    def _dpad_hit(self, pos: tuple[int, int]) -> Direction | None:
        size = c.DPAD_SIZES[self.settings.pad_size]
        return dpad_hit(pos, self.shape.screen_size, self.settings.pad_side, size)

    def _touch_press(self, pos: tuple[int, int]) -> bool:
        """A press while playing starts a swipe, or presses an arrow. True if it was used."""
        if self._over_button(pos):
            return False  # the corner button is for the menu, not for steering
        if self._steering_by_touch("swipe"):
            self._swipe.press(pos)
            return True
        if self._steering_by_touch("buttons"):
            direction = self._dpad_hit(pos)
            if direction is not None:
                self._pad_pressed = direction
                self.game.steer(direction)
                return True
        if self._steering_by_touch("joystick"):
            size = c.DPAD_SIZES[self.settings.pad_size]
            centre = joystick_centre(self.shape.screen_size, self.settings.pad_side, size)
            if self._stick.press(pos, centre, joystick_radius(size)):
                self._steer_stick(self._stick.move(pos))
                return True
        return False

    def _tell_page(self) -> None:
        """Let the page know when a swipe that starts outside the canvas should steer (only
        while a swipe would steer), so it can pass such a drag on to the game."""
        anywhere = self._steering_by_touch("swipe")
        if anywhere != self._anywhere:
            self._anywhere = anywhere
            if self._window is not None:
                touch.swipe_anywhere(self._window, anywhere)

    def _steer_stick(self, direction: Direction | None) -> None:
        if direction is not None:
            self.game.steer(direction)

    def _hold_stick(self) -> None:
        """A stick held over keeps asking for its turn, like a held key, so a turn the game could
        not take yet (two are already waiting) is not lost."""
        if self._stick.direction is not None:
            self.game.steer(self._stick.direction)

    def _touch_drag(self, pos: tuple[int, int]) -> bool:
        """A finger moving while pressed: a swipe turn, or sliding onto another arrow."""
        if self._swipe.active:
            direction = self._swipe.move(pos)
            if direction is not None:
                self.game.steer(direction)
            return True
        if self._stick.active:
            self._steer_stick(self._stick.move(pos))
            return True
        if self._pad_pressed is not None:
            direction = self._dpad_hit(pos)
            if direction is not None and direction is not self._pad_pressed:
                self._pad_pressed = direction
                self.game.steer(direction)
            return True
        return False

    def _hit(self, pos: tuple[int, int]):
        """What is under the pointer: (row index, arrow) for a row of the visible panel, where
        arrow is -1 or +1 for a choice's arrows and 0 for the rest of the row; else None."""
        view = self.view()
        if view.panel is None or not self.renderer.panel_ready(self.game):
            return None
        layout = panel_layout(self.renderer.fonts, view.panel, self.renderer.board_rect)
        for i, area in enumerate(layout.rows):
            if not area.collidepoint(pos):
                continue
            arrows = layout.arrows[i]
            if arrows and arrows[0].collidepoint(pos):
                return i, -1
            if arrows and arrows[1].collidepoint(pos):
                return i, +1
            return i, 0
        return None

    def _hover(self, pos: tuple[int, int]) -> None:
        """The highlight follows the pointer."""
        self._sync_menu()
        hit = self._hit(pos)
        if hit is not None and self._waiting_key is None:  # (a row listening for a key stays put)
            self.selected = hit[0]

    def _click(self, pos: tuple[int, int]) -> None:
        self._sync_menu()
        if self.button_state() and self._over_button(pos):
            self._press_button()
            return
        hit = self._hit(pos)
        if hit is None:
            return
        index, arrow = hit
        self.selected = index
        if self.page is not Page.GAME:
            name = self._page_rows()[index]
            if name == menu.BACK:
                self._leave_settings()
            elif name in menu.OPENS:
                self._open_page(menu.OPENS[name])
            else:
                self._change_setting(name, arrow or +1, wrap=not arrow)
        else:
            panel = menu.game_panel(self.game.status, index, self.game.score)
            if panel is not None:  # none while playing, when nothing is shown to click
                self._choose(panel.rows[index].id)

    def _press_button(self) -> None:
        if self.counting_down:
            self.countdown_ms = None
        elif self.page is not Page.GAME:
            self._leave_settings()
        elif self.game.status is Status.PLAYING:
            self.game.pause()
            self.audio.play("pause")
        elif self.game.status is Status.PAUSED:
            self._choose(menu.RESUME)

    def _menu_key(self, key: int) -> None:
        """Keys on the title, pause and game-over panels."""
        panel = menu.game_panel(self.game.status, self.selected, self.game.score)
        if panel is None:  # playing: no panel to move around
            return
        way = self._direction_of(key)
        if self.game.paused and key in PAUSE_KEYS:
            self._choose(menu.RESUME)
        elif way is Direction.UP:
            self.selected = menu.move_selection(self.selected, -1, len(panel.rows))
        elif way is Direction.DOWN:
            self.selected = menu.move_selection(self.selected, +1, len(panel.rows))
        elif key in SELECT_KEYS:
            self._choose(panel.rows[self.selected].id)

    def _choose(self, row_id: str) -> None:
        if row_id == menu.PLAY:
            self._fit_shape()  # a new game is the moment to change shape
        game = self.game
        if row_id == menu.PLAY:
            # a new speed (and the speed-up choice) starts with a new game
            self._base_interval_ms = self.interval_ms = self.settings.difficulty.interval_ms
            self._speed_up = self.settings.speed_up
            self._board = (self.settings.difficulty, self.settings.speed_up)
            game.wrap = self.settings.walls == "wrap"
            game.obstacle_level = self.settings.obstacles
            game.bonus_on = self.settings.bonus_food
            # a different game cannot be compared with the ordinary one's scores
            self._scored = variant_in_use(self.settings)
            self._start_game()
            self.elapsed_ms = 0
        elif row_id == menu.RESUME:
            # Don't let go at once: count down so the player can get their hands ready.
            self.countdown_ms = c.COUNTDOWN_STEPS * c.COUNTDOWN_STEP_MS
        elif row_id == menu.OPEN_SETTINGS:
            self._game_selected = self.selected
            self.page = Page.SETTINGS
            self.selected = 0
        elif row_id == menu.OPEN_SCORES:
            self._game_selected = self.selected
            self.page = Page.SCORES
            self.selected = 0
            over = game.status in (Status.LOST, Status.WON)
            self._scores_board = (
                self._board if over else (self.settings.difficulty, self.settings.speed_up)
            )
        elif row_id == menu.MAIN_MENU:
            game.reset()
            self.elapsed_ms = 0
            self.selected = 0

    def _start_game(self) -> None:
        """Begin a game: the ordinary start, or the one developer mode asks for."""
        game, dev = self.game, self.dev
        if dev.seed is not None:
            game.rng.seed(dev.seed)  # so every game has the same food, not just the first
        long = developer.long_snake(game.grid, dev.length)
        snake, direction = long if long else (None, Direction.RIGHT)
        food = dev.food
        if food is not None and (
            not game.grid.contains(food) or food in (snake or [game.start_position])
        ):
            food = None  # that cell is not free
        game.start(snake, direction, food)

    def _page_rows(self) -> tuple[str, ...]:
        """The ids of the rows of whichever settings page is open."""
        return menu.PAGE_ROWS[self.page.value]

    def _settings_key(self, key: int) -> None:
        if self.page is Page.INITIALS and not self.renderer.panel_ready(self.game):
            return  # still dying: a key hit as it happened is not an answer
        rows = self._page_rows()
        current = rows[self.selected]
        not_a_choice = (menu.BACK, *menu.OPENS)  # rows that go somewhere rather than change
        way = self._direction_of(key)
        if way in (Direction.UP, Direction.DOWN):
            self._confirm_clear = False
            self.selected = menu.move_selection(
                self.selected, -1 if way is Direction.UP else +1, len(rows)
            )
        elif way in (Direction.LEFT, Direction.RIGHT) and current not in not_a_choice:
            self._change_setting(current, -1 if way is Direction.LEFT else +1)
        elif key in SELECT_KEYS:
            if current == menu.BACK:
                self._leave_settings()
            elif current in menu.OPENS:
                self._open_page(menu.OPENS[current])
            else:
                self._change_setting(current, +1, wrap=True)  # Enter goes round the choices
        elif key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self._leave_settings()

    def _open_page(self, name: str) -> None:
        """Open a sub-page of the settings, remembering the row to come back to."""
        self._return_selected.append(self.selected)
        self.page = Page(name)
        self.selected = 0
        self._confirm_clear = False
        self._waiting_key = self._key_note = None

    def _leave_settings(self) -> None:
        """Back one page: from a sub-page to the one it was opened from, from the settings page
        to the game."""
        self._confirm_clear = False
        self._waiting_key = self._key_note = None
        parent = menu.PARENT.get(self.page.value)
        if parent is not None:
            self.page = Page(parent)
            self.selected = self._return_selected.pop() if self._return_selected else 0
            return
        self.page = Page.GAME
        self.selected = self._game_selected

    def _apply_settings(self) -> None:
        """Hand the settings to whatever draws, plays and listens by them."""
        settings = self.settings
        self.audio.apply(settings)
        self.renderer.camera = settings.camera
        self.renderer.tiled_scaling = settings.fast_scaling
        key = (settings.auto_quality, tuple(settings.graphics.to_dict().items()))
        if key != self._auto_key:
            self._auto_key = key
            self._auto.restart()  # a new choice starts again from the top
        self.renderer.graphics = self._effective_graphics()
        self.renderer.reduced_motion = settings.reduced_motion
        self.renderer.set_palette("colour_blind" if settings.colour_blind else "standard")
        self.renderer.pad_side = settings.pad_side
        self.renderer.pad_size = settings.pad_size
        self._swipe.distance = c.SWIPE_DISTANCES[settings.swipe_feel]
        self._frame_divisor = gfx.FRAME_DIVISOR[settings.frame_rate]
        self._own_keys = {}
        for direction, name in settings.key_bindings.items():
            try:
                self._own_keys[pygame.key.key_code(name)] = Direction[direction.upper()]
            except (ValueError, KeyError):
                pass  # a name this pygame does not know: the key just does nothing

    def note_frame(self, period_ms: float, draw_ms: float) -> None:
        """A frame was drawn: the time since the last one drawn, and how long drawing took. Feeds
        the readout and, with Auto quality on, the choice of quality."""
        self.stats.add(period_ms, draw_ms)
        if self.settings.auto_quality and self._auto.add(period_ms, draw_ms):
            self.renderer.graphics = self._effective_graphics()

    def _effective_graphics(self) -> gfx.Graphics:
        """The graphics to draw with: the player's, or with Auto quality on and drawing slow, the
        preset for the level it has stepped down to (never richer than the player's own)."""
        mine = self.settings.graphics
        if not self.settings.auto_quality or self._auto.level >= self._auto.top:
            return mine
        preset = mine.preset
        rank = gfx.PRESET_ORDER.index(preset) if preset in gfx.PRESET_ORDER else self._auto.top
        level = min(self._auto.level, rank)
        if level == rank:
            return mine
        return gfx.Graphics.from_dict(gfx.PRESETS[gfx.PRESET_ORDER[level]])

    def _check_game_over(self) -> None:
        """When a game has just ended with a score that makes its table, ask for the initials, in
        place of the game-over panel. Once a game."""
        if self._scored or self.game.status not in (Status.LOST, Status.WON):
            return
        self._scored = True
        if self.scores.qualifies(self._game_key, self.game.score):
            self._pending = self.game.score
            self._letters = list(self.settings.initials)
            self._game_selected = 0  # the game-over panel, when the initials are done
            self._return_selected.clear()
            self.page = Page.INITIALS
            self.selected = menu.INITIALS_ROWS.index(menu.SAVE_SCORE)

    def _save_initials(self) -> None:
        """Put the waiting score in its table with these initials, and go on to the game-over panel."""
        initials = "".join(self._letters)
        self.scores.add(self._game_key, self._pending, initials, self._today())
        self.settings.initials = initials  # the next entry starts from these
        try:
            save_scores(self.scores, self.scores_store)
            save_settings(self.settings, self.store)
        except OSError:
            pass  # still counted for this session; there is just nowhere to keep it
        self.page = Page.GAME
        self.selected = self._game_selected

    def _direction_of(self, key: int) -> Direction | None:
        """The way a key points: an arrow, a WASD key or one the player added."""
        return KEY_DIRECTIONS.get(key) or self._own_keys.get(key)

    def _take_key(self, key: int) -> None:
        """The Keyboard page is waiting for a key for one direction: this is it (Esc cancels,
        Delete or Backspace takes the extra key away, one the game uses is refused)."""
        direction = self._waiting_key
        if direction is None:
            return
        bindings = self.settings.key_bindings
        if key == pygame.K_ESCAPE:
            self._waiting_key = self._key_note = None
        elif key in (pygame.K_DELETE, pygame.K_BACKSPACE):
            bindings.pop(direction, None)
            self._waiting_key = self._key_note = None
            self._keys_changed()
        else:
            name = pygame.key.name(key)
            reason = keys.refusal(name, direction, bindings)
            if reason is not None:
                self._key_note = reason  # still listening: try another
                return
            bindings[direction] = name
            self._waiting_key = self._key_note = None
            self._keys_changed()

    def _keys_changed(self) -> None:
        self._apply_settings()
        try:
            save_settings(self.settings, self.store)
        except OSError:
            pass  # still bound for this session; there is just nowhere to keep it

    def _fullscreen_state(self) -> bool | None:
        """Whether the page is fullscreen, or None when it cannot be (no page, or no support)."""
        if self._window is None or not fullscreen.available(self._window):
            return None
        return fullscreen.active(self._window)

    def _toggle_fullscreen(self) -> None:
        if self._window is not None:
            fullscreen.toggle(self._window)

    def _change_page_row(self, name: str, step: int, wrap: bool) -> bool:
        """The rows that are not settings (the scores, the initials, fullscreen). True if it was one."""
        if name == "fullscreen":
            self._toggle_fullscreen()
        elif name.startswith(menu.KEY_PREFIX):
            if wrap:  # chosen (Enter, a click), not an arrow key going past it
                self._waiting_key = name.removeprefix(menu.KEY_PREFIX)
                self._key_note = None
        elif name == menu.CLEAR_SCORES:
            if wrap and not self.scores.is_empty():  # chosen, not an arrow key going past it
                if self._confirm_clear:
                    self.scores.clear()
                    self._confirm_clear = False
                    try:
                        save_scores(self.scores, self.scores_store)
                    except OSError:
                        pass  # gone for this session; there is just nowhere to keep that
                else:
                    self._confirm_clear = True
        elif name.startswith("letter_"):
            slot = int(name.removeprefix("letter_"))
            at = LETTERS.index(self._letters[slot])
            self._letters[slot] = LETTERS[(at + step) % len(LETTERS)]
        elif name == menu.SAVE_SCORE:
            if wrap:  # chosen (Enter, a click), not an arrow key going past it
                self._save_initials()
        elif name == "scores_difficulty":
            options = list(Difficulty)
            difficulty, speed_up = self._scores_board
            index = options.index(difficulty) + step
            index = index % len(options) if wrap else min(max(index, 0), len(options) - 1)
            self._scores_board = (options[index], speed_up)
        elif name == "scores_speed_up":
            difficulty, speed_up = self._scores_board
            self._scores_board = (difficulty, not speed_up if wrap else step > 0)
        elif not name.startswith("rank_"):
            return False
        return True

    def _change_setting(self, name: str, step: int, wrap: bool = False) -> None:
        if self._change_page_row(name, step, wrap):
            return
        before = self.settings.to_dict()
        self.settings.adjust(name, step, wrap)
        if self.settings.to_dict() == before:
            return
        self._apply_settings()
        if name == "volume":
            self.audio.play("eat")  # so the new loudness can be heard
        try:
            save_settings(self.settings, self.store)
        except OSError:
            pass  # settings still apply for this session; there is just nowhere to keep them


def browser_window():
    """The browser page's `window` when running in one, else None."""
    if not in_browser():
        return None
    import platform

    return platform.window  # ty: ignore[missing-attribute]  # only in pygbag's platform


def touch_device() -> bool:
    """Whether this looks like a phone or tablet before anything has been touched. Neither
    pygame nor SDL can be asked (pygame.touch is not in the browser's build); a browser can say
    its main pointer is a finger. A touch later on settles it (see App.handle)."""
    if not in_browser():
        return False
    import platform

    return coarse_pointer(platform.window)  # ty: ignore[missing-attribute]


def scores_store():
    """Where the best scores live, beside the settings: local storage in a browser, otherwise a
    file in the per-user folder; None if there is no such place."""
    if in_browser():
        return BrowserStore("fake-snake-scores")
    try:
        folder = Path(pygame.system.get_pref_path("snake-game", "fake-snake"))
    except (AttributeError, pygame.error):
        return None
    return FileStore(folder / "scores.json")


def settings_store():
    """Where this player's settings live: local storage in a browser, otherwise a file in the
    per-user folder; None if there is no such place."""
    if in_browser():
        return BrowserStore("fake-snake-settings")
    try:
        folder = Path(pygame.system.get_pref_path("snake-game", "fake-snake"))
    except (AttributeError, pygame.error):
        return None
    return FileStore(folder / "settings.json")


async def main(on_first_frame=None, dev: DevOptions | None = None) -> None:
    try:
        app = App(store=settings_store(), dev=dev, scores_store=scores_store())
        await app.run(on_first_frame)
    finally:
        pygame.quit()
