"""Drawing the board, the snake, the food and the text."""

import math
import random
from collections.abc import Sequence

import pygame

from snake import constants as c
from snake import palette as palettes
from snake.face import Face
from snake.game import BONUS_MOVES, Game, Status
from snake.graphics import Graphics
from snake.layout import Rect
from snake.menu import View
from snake.motion import (
    arc_lengths,
    bulge_scales,
    heading,
    mark_distances,
    points_at,
    resample,
    seam_copies,
    shortest,
    smooth,
    snake_path,
    stride_indices,
    tail_scale,
    tail_scales,
    trim_path,
    unwrap_move,
    wrap_point,
)
from snake.particles import Particles
from snake.shape import WIDE, Shape
from snake.sprites import (
    make_apple,
    make_blob_shadow,
    make_board,
    make_bonus,
    make_dpad_buttons,
    make_joystick,
    make_rock,
    make_wrap_board,
)
from snake.touch import dpad_buttons, joystick_centre
from snake.ui import Fonts, draw_menu_button, draw_panel, draw_text

Layers = Sequence[tuple[float, float, c.Colour]]


def _uniform_steps(centres_x, centres_y):
    """((first, step) for x, (first, step) for y) if the cell centres are evenly spaced, else None."""
    result = []
    for centres in (centres_x, centres_y):
        if len(centres) < 2:
            return None
        step = centres[1] - centres[0]
        if any(abs((b - a) - step) > 1e-9 for a, b in zip(centres, centres[1:], strict=False)):
            return None
        result.append((centres[0], step))
    return result[0], result[1]


class Renderer:
    def __init__(
        self,
        screen: pygame.Surface,
        rects: list[list[Rect]],
        rng: random.Random | None = None,
        shape: Shape = WIDE,
    ):
        self.shape = shape
        self.target = screen  # the window
        self.screen = pygame.Surface(
            screen.get_size()
        )  # the picture is built here, then shaken onto the window
        self.rng = rng or random.Random()  # cosmetic randomness, kept apart from the game's
        self.face = Face(random.Random(self.rng.random()))
        self.particles = Particles(random.Random(self.rng.random()))
        self._last_now_ms: int | None = None
        self._clock_ms = 0.0
        self._last_score = 0
        self._last_status = Status.READY
        self._bursts: list[tuple[int, int]] = []  # eaten apples waiting to burst
        self._death_ms: float | None = None
        self._shake_ms = 0.0
        self.rects = rects
        self._dt_ms = 0
        self.camera = "flat"  # "tilted" shows the board from an angle (experimental)
        self.tiled_scaling = False  # scale the snake's layer down only where it was drawn on
        self._tilt_plan: list[tuple[int, int, int, int, int]] | None = None
        self._wrap: tuple[int, int] | None = None  # the board's size while a wrapped snake is drawn
        self._debug_path: list[tuple[float, float]] = []  # what the snake was drawn along
        self._debug_shade: pygame.Surface | None = None
        self.centres_x = [left + w / 2 for left, _, w, _ in rects[0]]
        self.centres_y = [row[0][1] + row[0][3] / 2 for row in rects]
        self._affine = _uniform_steps(self.centres_x, self.centres_y)
        self.graphics = Graphics()  # how much to draw; the app sets this from the settings
        self.reduced_motion = False  # no shake, flash, flying bits, bobbing or zooming
        self.palette = palettes.STANDARD  # the colours of the snake and the apple
        self._scale = c.SUPERSAMPLE  # the snake's drawing size this frame (1 without smooth edges)
        self._shade: pygame.Surface | None = None  # the pause dimming, made once
        self._layer: pygame.Surface | None = None  # the snake's drawing layer, reused each frame

        self.board = make_board(rects, shape)
        self.apple = make_apple(c.FOOD_RADIUS, self.palette)
        self.apple_shadow = make_blob_shadow(c.FOOD_RADIUS)
        self.bonus = make_bonus(c.FOOD_RADIUS, self.palette)
        first = rects[0][0]
        self.rock = make_rock(first[2], first[3])
        self._wrap_board: pygame.Surface | None = (
            None  # made the first time a wrapped game is drawn
        )
        self.pad_side = "right"  # where the on-screen arrows are, and how big; the app sets these
        self.pad_size = "medium"
        self._dpad_sprites: dict[int, dict] = {}  # made once for each size that is used
        self._joystick_sprites: dict[int, tuple] = {}  # the same for the joystick
        self.fonts = Fonts()
        self.board_rect = pygame.Rect(*shape.board_origin, shape.board_width, shape.board_height)

    def set_palette(self, name: str) -> None:
        """Use the named palette (see palette.py). The apple is drawn again, once, if it changed."""
        palette = palettes.get(name)
        if palette is not self.palette:
            self.palette = palette
            self.apple = make_apple(c.FOOD_RADIUS, palette)
            self.bonus = make_bonus(c.FOOD_RADIUS, palette)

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

    def _pixels_many(self, points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        """_pixels for a whole path at once. The snake never leaves the board, so on an even
        grid (which this is) a straight formula does, without a function call for each point."""
        if self._affine is None:
            return [self._pixels(p) for p in points]
        (x0, step_x), (y0, step_y) = self._affine
        x0 -= 0.5 * step_x
        y0 -= 0.5 * step_y
        return [(x0 + p[0] * step_x, y0 + p[1] * step_y) for p in points]

    def _cell_centre(self, position: tuple[int, int]) -> tuple[float, float]:
        x, y = position
        return (self.centres_x[x], self.centres_y[y])

    # --- drawing -------------------------------------------------------------------

    def draw(
        self, game: Game, progress: float = 1.0, now_ms: int = 0, view: View | None = None
    ) -> None:
        """Draw everything.

        progress is how far through the current move the snake is, 0 to 1; now_ms is the
        time, for things that move on their own, like the food bobbing. view says what
        else to show: a menu panel, the difficulty, whether sound is off.
        """
        view = view or View()
        dt = 0 if self._last_now_ms is None else now_ms - self._last_now_ms
        self._last_now_ms = now_ms
        self._dt_ms = min(max(dt, 0), c.FACE_MAX_DT_MS)
        self._clock_ms += self._dt_ms

        self._track_effects(game, progress)
        self.particles.update(self._dt_ms)

        self.screen.blit(self._board_for(game), (0, 0))
        self._draw_obstacles(game)
        self._draw_hud(game, view)
        self._draw_stats(view)
        self._draw_footer(view)
        self._draw_food(game, progress, now_ms)
        self._draw_snake(game, progress)
        self._draw_debug(game, view)
        self._draw_particles()
        if self.camera == "tilted":
            self._tilt()
        self._draw_dpad(view)
        self._draw_joystick(view)
        if game.paused:
            self._dim()
        self._draw_countdown(view)
        self._draw_panel(game, view)

        offset = self._shake_offset()
        if offset != (0, 0):
            self.target.fill(c.FRAME_EDGE)  # the shaken picture leaves a strip of the window bare
        self.target.blit(self.screen, offset)
        pygame.display.update()

    # --- effects -------------------------------------------------------------------

    def _track_effects(self, game: Game, progress: float) -> None:
        """Notice what has happened since the last frame and start the effects for it."""
        status = game.status
        if status is not self._last_status:
            head = self._pixels((game.head[0] + 0.5, game.head[1] + 0.5))
            if status is Status.LOST:
                self._death_ms = 0.0
                self._shake_ms = 0.0 if self.reduced_motion else c.DEATH_SHAKE_MS
                self.particles.burst(
                    *head, self.palette.snake_bits, self._count(c.DEATH_PARTICLES), speed=(60, 200)
                )
            elif status is Status.WON:
                self.particles.burst(
                    *head, c.CONFETTI, self._count(c.WIN_PARTICLES), speed=(80, 260), lift=160
                )
            elif (
                status in (Status.PLAYING, Status.READY) and self._last_status is not Status.PAUSED
            ):
                self._death_ms = None  # a new game
                self._bursts = []
                self.particles.clear()
            self._last_status = status

        if game.score < self._last_score:
            self._last_score = game.score  # a new game
        if game.score > self._last_score and game.running and game.last_eaten is not None:
            self.face.flick()  # a lick of the lips after eating
            self._bursts.append(game.last_eaten)
        self._last_score = game.score

        # An eaten apple bursts as the head arrives, a little before the end of the move.
        if self._bursts and (progress >= c.BURST_AT_PROGRESS or not game.running):
            for position in self._bursts:
                x, y = self._cell_centre(position)
                self.particles.burst(
                    x, y, self.palette.apple_bits, self._count(c.EAT_PARTICLES), lift=90
                )
            self._bursts = []

        if self._death_ms is not None and game.status is Status.LOST:
            self._death_ms += self._dt_ms
        self._shake_ms = max(0.0, self._shake_ms - self._dt_ms)

    def _count(self, n: int) -> int:
        """How many of n flying bits to make at the chosen level of effects."""
        scale = self.graphics.effects_scale
        return 0 if scale == 0 or self.reduced_motion else max(1, round(n * scale))

    def _shake_offset(self) -> tuple[int, int]:
        if self._shake_ms <= 0 or self.reduced_motion:
            return (0, 0)
        amount = c.DEATH_SHAKE_PX * self.graphics.effects_scale * self._shake_ms / c.DEATH_SHAKE_MS
        t = self._clock_ms
        return (round(math.sin(t * 0.09) * amount), round(math.cos(t * 0.071) * amount))

    def _draw_particles(self) -> None:
        for p in self.particles.items:
            r = p.radius
            if r < 0.8:
                continue
            pygame.draw.circle(self.screen, p.colour, (p.x, p.y), r)
            if r > 2.5:  # a highlight, so the bits look round and lit
                light = tuple(min(255, v + 70) for v in p.colour)
                pygame.draw.circle(self.screen, light, (p.x - r * 0.3, p.y - r * 0.35), r * 0.38)

    def _dim(self) -> None:
        if self._shade is None or self._shade.get_size() != self.screen.get_size():
            self._shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            self._shade.fill((0, 10, 14, c.PAUSE_DIM))
        self.screen.blit(self._shade, (0, 0))

    def _draw_hud(self, game: Game, view: View) -> None:
        middle = c.HUD_HEIGHT // 2 + 2
        draw_text(
            self.screen,
            self.fonts,
            "display",
            c.SCORE_SIZE,
            f"Score  {game.score}",
            c.TEXT,
            (self.shape.screen_size[0] // 2, middle),
        )
        if view.difficulty:
            surface = self.fonts.text("body", c.BODY_SIZE, view.difficulty, c.MUTED)
            self.screen.blit(
                surface, surface.get_rect(midleft=(self.shape.side_margin + 4, middle))
            )
        right = self.shape.menu_button[0] - 14  # the muted note sits to the left of the button
        if view.muted:
            surface = self.fonts.text("body", c.BODY_SIZE, "Sound off", c.MUTED)
            self.screen.blit(surface, surface.get_rect(midright=(right, middle)))
        if view.button:
            draw_menu_button(self.screen, view.button, view.button_hot, self.shape.menu_button)

    @property
    def dpad_rects(self) -> dict:
        """Where each arrow is on the window now (see touch.dpad_buttons)."""
        return dpad_buttons(self.shape.screen_size, self.pad_side, c.DPAD_SIZES[self.pad_size])

    def _draw_dpad(self, view: View) -> None:
        """The on-screen arrows, over the board, when steering by buttons."""
        if not view.dpad:
            return
        size = c.DPAD_SIZES[self.pad_size]
        if size not in self._dpad_sprites:
            self._dpad_sprites[size] = make_dpad_buttons(size)
        sprites = self._dpad_sprites[size]
        for direction, (x, y, _, _) in self.dpad_rects.items():
            at_rest, pressed = sprites[direction]
            self.screen.blit(pressed if direction is view.dpad_pressed else at_rest, (x, y))

    def _draw_joystick(self, view: View) -> None:
        """The virtual joystick, over the board: the base, and the knob pulled by the thumb."""
        if not view.joystick:
            return
        size = c.DPAD_SIZES[self.pad_size]
        if size not in self._joystick_sprites:
            self._joystick_sprites[size] = make_joystick(size)
        base, rest, held = self._joystick_sprites[size]
        cx, cy = joystick_centre(self.shape.screen_size, self.pad_side, size)
        self.screen.blit(base, base.get_rect(center=(round(cx), round(cy))))
        dx, dy = view.stick if view.stick is not None else (0, 0)
        knob = rest if view.stick is None else held
        self.screen.blit(knob, knob.get_rect(center=(round(cx + dx), round(cy + dy))))

    def _draw_debug(self, game: Game, view: View) -> None:
        """Developer mode's overlay: the grid, a number on each of the snake's cells, the path the
        body is drawn along (the head's point bigger), the food's cell and some lines of text."""
        if view.debug is None:
            return
        screen = self.screen
        for row in self.rects:
            for rect in row:
                pygame.draw.rect(screen, c.DEBUG_GRID, rect, 1)
        for index, cell in enumerate(game.snake):
            label = self.fonts.text("body", c.DEBUG_TEXT_SIZE, str(index), c.DEBUG_CELL, c.OUTLINE)
            centre = self._cell_centre(cell)
            screen.blit(label, label.get_rect(center=(round(centre[0]), round(centre[1]))))
        for index, point in enumerate(self._pixels_many(self._debug_path)):
            pygame.draw.circle(screen, c.DEBUG_PATH, point, 4 if index == 0 else 2)
        if game.food is not None:
            x, y = self._cell_centre(game.food)
            pygame.draw.line(screen, c.DEBUG_FOOD, (x - 8, y), (x + 8, y), 2)
            pygame.draw.line(screen, c.DEBUG_FOOD, (x, y - 8), (x, y + 8), 2)
        if self._debug_shade is None:  # a dark panel for the words to sit on, made once
            self._debug_shade = pygame.Surface(c.DEBUG_PANEL, pygame.SRCALPHA)
            self._debug_shade.fill((0, 0, 0, 170))
        screen.blit(self._debug_shade, (self.board_rect.left, self.board_rect.top))
        top = self.board_rect.top + 4
        for line in view.debug:
            text = self.fonts.text("body", c.DEBUG_TEXT_SIZE, line, c.TEXT)
            screen.blit(text, (self.board_rect.left + 6, top))
            top += text.get_height()

    def _draw_footer(self, view: View) -> None:
        """A line of small text centred in the frame below the board (not over the readout)."""
        if view.footer and not view.stats:
            surface = self.fonts.text("body", c.STATS_SIZE, view.footer, c.TEXT)
            centre = (self.shape.screen_size[0] // 2, self.shape.stats_y)
            self.screen.blit(surface, surface.get_rect(center=centre))

    def _draw_stats(self, view: View) -> None:
        """The frame-rate readout, small, in the frame below the board."""
        if view.stats:
            surface = self.fonts.text("body", c.STATS_SIZE, view.stats, c.TEXT)
            self.screen.blit(
                surface, surface.get_rect(midleft=(self.shape.side_margin + 4, self.shape.stats_y))
            )

    def _blit_sprite(
        self, sprite: pygame.Surface, centre: tuple[float, float], scale: float
    ) -> None:
        if scale < 0.999:
            w, h = sprite.get_size()
            sprite = pygame.transform.smoothscale(
                sprite, (max(2, round(w * scale)), max(2, round(h * scale)))
            )
        self.screen.blit(sprite, sprite.get_rect(center=centre))

    def _tilt(self) -> None:
        """Show the board from an angle: the far edge is narrower and its rows are squeezed
        together (experimental). What is on the board stays flat on it, drawn as before, and is
        then taken a strip of rows at a time and squeezed. The frame colour fills what is left."""
        left, top = self.shape.board_origin
        area = pygame.Rect(
            0, top, self.screen.get_width(), self.shape.board_height + c.BOARD_DEPTH + 8
        )
        if self._tilt_plan is None:
            self._tilt_plan = self._plan_tilt(area.w, area.h)
        world = self.screen.subsurface(area).copy()
        self.screen.fill(c.FRAME, area)
        for source_y, source_h, width, out_y, out_h in self._tilt_plan:
            strip = world.subsurface((0, source_y, area.w, source_h))
            piece = pygame.transform.smoothscale(strip, (width, out_h))
            self.screen.blit(piece, (area.left + (area.w - width) // 2, area.top + out_y))

    @staticmethod
    def _plan_tilt(width: int, height: int) -> list[tuple[int, int, int, int, int]]:
        """For each strip of rows: where it is in the flat picture, how wide it comes out, and
        where and how tall. Worked out once. Rows far away are narrower and take less height;
        the near edge stays where it was."""
        far, step = c.TILT_FAR, c.TILT_STRIP

        def down(y: float) -> float:  # how far down the picture a flat row y comes out
            t = y / height
            return height * (far * t + (1 - far) * t * t / 2)

        total = down(height)
        shift = height - total  # the near edge stays at the bottom
        plan = []
        for y in range(0, height, step):
            h = min(step, height - y)
            out_top, out_bottom = round(shift + down(y)), round(shift + down(y + h))
            narrow = far + (1 - far) * (y + h / 2) / height
            plan.append(
                (y, h, max(1, round(width * narrow)), out_top, max(1, out_bottom - out_top))
            )
        return plan

    def _board_for(self, game: Game) -> pygame.Surface:
        """The board; with a dashed edge when the walls are doors."""
        if not game.wrap:
            return self.board
        if self._wrap_board is None:
            self._wrap_board = make_wrap_board(self.board, self.shape)
        return self._wrap_board

    def _draw_obstacles(self, game: Game) -> None:
        for column, row in game.obstacles:
            self.screen.blit(self.rock, self.rects[row][column])

    def _draw_bonus(self, game: Game, progress: float, lift: float) -> None:
        """The bonus, with a ring that runs down as its moves run out."""
        if game.bonus is None:
            return
        cx, cy = self._cell_centre(game.bonus)
        self._blit_sprite(self.apple_shadow, (cx + 3, cy + c.FOOD_RADIUS * 0.8), 1.0)
        self._blit_sprite(self.bonus, (cx, cy - lift), 1.0)
        left = min(max((game.bonus_left + (1 - progress)) / BONUS_MOVES, 0.0), 1.0)
        radius = c.FOOD_RADIUS + 7
        box = pygame.Rect(0, 0, 2 * radius, 2 * radius)
        box.center = (round(cx), round(cy))
        start = math.pi / 2
        end = start + 2 * math.pi * left
        pygame.draw.arc(
            self.screen, c.BONUS_RING_EDGE, box.inflate(2, 2), start, end, c.BONUS_RING_WIDTH + 2
        )
        pygame.draw.arc(self.screen, c.BONUS_RING, box, start, end, c.BONUS_RING_WIDTH)

    def _draw_food(self, game: Game, progress: float, now_ms: int) -> None:
        """The food, bobbing. Just after eating, the eaten one shrinks away as the head
        arrives and the new one grows in."""
        wave = math.sin(now_ms / 1000 * c.BOB_SPEED * 2 * math.pi)
        lift = (wave + 1) / 2 * c.BOB_HEIGHT * 2  # 0 at the bottom of the bob, up to 2 * BOB_HEIGHT
        if self.reduced_motion:
            lift = c.BOB_HEIGHT  # it sits still
        just_ate = game.last_eaten is not None and game.running
        self._draw_bonus(game, progress, lift)

        if just_ate and progress < 1:
            cx, cy = self._cell_centre(game.last_eaten)
            shrink = (1 - progress) ** 1.5
            self._blit_sprite(self.apple_shadow, (cx + 3, cy + c.FOOD_RADIUS * 0.8), shrink)
            eaten = self.bonus if game.bonus_eaten else self.apple
            self._blit_sprite(eaten, (cx, cy - lift * shrink), shrink)
            just_ate = not game.bonus_eaten  # a bonus eaten leaves the ordinary food where it was

        if game.food is not None:
            cx, cy = self._cell_centre(game.food)
            grow = min(1.0, progress * 2.5) if just_ate else 1.0
            self._blit_sprite(self.apple_shadow, (cx + 3, cy + c.FOOD_RADIUS * 0.8), grow)
            self._blit_sprite(self.apple, (cx, cy - lift), grow)

    @staticmethod
    def _stride(stride: int, spacing: float) -> int:
        """A stride (every Nth circle) counted for the standard spacing, as it is at this spacing:
        the same distance between the circles used."""
        return max(1, round(stride * c.PATH_SPACING / spacing))

    @staticmethod
    def _discs(points, radius, widths, scale, origin):
        """The discs a body is drawn from, as (x, y, radius) on the supersampled layer.

        widths multiplies the radius at each point (the swelling of a meal)."""
        ox, oy = origin
        return [
            ((x - ox) * scale, (y - oy) * scale, radius * w * scale)
            for (x, y), w in zip(points, widths, strict=True)
        ]

    @staticmethod
    def _draw_tube(layer, discs, layers: Layers, strides: list[int]) -> None:
        """Draw a shaded tube from discs given head first: for each layer, a disc at each point,
        shifted toward the light, the tail end first so the head end lies on top.

        strides says how many of the discs each layer needs: every Nth (see BODY_STRIDES)."""
        lx, ly = c.LIGHT
        circle = pygame.draw.circle
        chosen: dict[int, list] = {}  # the discs for each stride, tail first
        for (fraction, shift, colour), stride in zip(layers, strides, strict=True):
            if stride not in chosen:
                chosen[stride] = [discs[i] for i in reversed(stride_indices(len(discs), stride))]
            kx, ky = lx * shift * 0.55, ly * shift * 0.55
            for x, y, r in chosen[stride]:
                circle(layer, colour, (x + kx * r, y + ky * r), r * fraction)

    def _draw_shadow(self, layer, discs, scale, stride) -> None:
        """The soft shadow: three passes, widest and faintest first. Each disc replaces what is
        under it rather than adding, so overlaps do not darken."""
        sx, sy = c.SHADOW_OFFSET[0] * scale, c.SHADOW_OFFSET[1] * scale
        circle = pygame.draw.circle
        soft = [discs[i] for i in reversed(stride_indices(len(discs), stride))]
        for grow, alpha in c.SHADOW_PASSES[self.graphics.shadow]:
            colour, extra = (0, 30, 30, alpha), grow * scale
            for x, y, r in soft:
                circle(layer, colour, (x + sx, y + sy), r + extra)

    def _snake_layer(self, width: int, height: int) -> pygame.Surface:
        """A cleared transparent surface of this size to draw the snake on. One big surface is
        kept and a corner of it used, rather than making (and clearing) a new one every frame."""
        if (
            self._layer is None
            or self._layer.get_width() < width
            or self._layer.get_height() < height
        ):
            self._layer = pygame.Surface(
                (
                    max(width, self.screen.get_width() * c.SUPERSAMPLE),
                    max(height, self.screen.get_height() * c.SUPERSAMPLE),
                ),
                pygame.SRCALPHA,
            )
        layer = self._layer.subsurface((0, 0, width, height))
        layer.fill((0, 0, 0, 0))
        return layer

    def _draw_snake(self, game: Game, progress: float) -> None:
        # With wrap-around walls the snake is laid out as one unbroken run (off the board where
        # it crosses an edge), moved and smoothed there, and folded back to draw (see motion.py).
        wrap = (game.grid.columns, game.grid.rows) if game.wrap else None
        self._wrap = wrap
        before, after = game.previous_snake, game.snake
        if wrap:
            before, after = unwrap_move(before, after, *wrap)
        path = smooth(snake_path(before, after, progress, game.grew))
        flash = 0.0
        if self._death_ms is not None:
            # The snake flashes, then falls away from the tail, leaving puffs behind.
            flash = max(0.0, 1 - self._death_ms / c.DEATH_FLASH_MS)
            if self.graphics.effects == "off" or self.reduced_motion:
                flash = 0.0
            fade = min(max((self._death_ms - c.DEATH_DELAY_MS) / c.DEATH_FADE_MS, 0.0), 1.0)
            if fade >= 1:
                return
            if fade > 0:
                total = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
                path = trim_path(path, total * (1 - fade**1.4))
                x, y = self._pixels(wrap_point(path[-1], *wrap) if wrap else path[-1])
                self.particles.burst(
                    x,
                    y,
                    self.palette.snake_bits,
                    self._count(2),
                    speed=(15, 70),
                    life_ms=(250, 450),
                    size=(2.5, 5.0),
                )
        self._debug_path = path
        # Wider spacing draws fewer circles. The strides below are counted in circles, so they
        # shrink as the spacing grows to keep the same distance between the ones they use.
        spacing = c.SMOOTHNESS_SPACING[self.graphics.smoothness]
        cells = resample(path, spacing)
        scale = self._scale = c.SUPERSAMPLE if self.graphics.smooth else 1

        # Meals swell the body where they are. A meal in cell i is at distance
        # progress + i - 1 from the head: it moves with the body, and the head arrives
        # in a new cell as progress reaches 1.
        distances = arc_lengths(cells)
        meals = [progress + i - 1 for i in game.meals]
        widths = bulge_scales(distances, meals, distances[-1], c.BULGE_SIZE, c.BULGE_WIDTH)
        # The body narrows to a point at the tail. A meal's swelling is left to fade out before
        # it gets there (bulge_scales), so the two do not fight.
        tapers = tail_scales(distances, distances[-1], c.TAIL_TAPER, c.TAIL_TIP)
        widths = [w * t for w, t in zip(widths, tapers, strict=True)]

        head_copies: list[tuple[float, float]] = []
        if wrap:
            cells, widths, head_cells = self._fold(cells, widths, *wrap)
            head_copies = self._pixels_many(head_cells)
        body = self._pixels_many(cells)

        # Work on just the part of the screen the snake covers, at a larger size.
        pad = (
            c.HEAD_RADIUS + max(max(c.SHADOW_OFFSET), c.TONGUE_LENGTH) + 6
        )  # room for shadow and tongue
        xs, ys = [p[0] for p in body], [p[1] for p in body]
        area = pygame.Rect(
            int(min(xs)) - pad,
            int(min(ys)) - pad,
            int(max(xs) - min(xs)) + 2 * pad,
            int(max(ys) - min(ys)) + 2 * pad,
        ).clip(self.screen.get_rect())
        layer = self._snake_layer(area.w * scale, area.h * scale)
        origin = area.topleft

        discs = self._discs(body, c.BODY_RADIUS, widths, scale, origin)
        shadow_stride = self._stride(c.SHADOW_STRIDE, spacing)
        self._draw_shadow(layer, discs, scale, shadow_stride)
        if self.graphics.body == "simple":
            layers = [self.palette.body[i] for i in c.SIMPLE_BODY_LAYERS]
            strides = [c.BODY_STRIDES[i] for i in c.SIMPLE_BODY_LAYERS]
        else:
            layers, strides = self.palette.body, c.BODY_STRIDES
        strides = [self._stride(stride, spacing) for stride in strides]
        self._draw_tube(layer, discs, layers, strides)
        self._draw_marks(layer, path, origin)

        # The face: which way the head points and where the food is from it.
        fallback = (float(game.direction.value[0]), float(game.direction.value[1]))
        facing = heading(path, fallback)
        to_food = None
        if game.food is not None:
            here = wrap_point(path[0], *wrap) if wrap else path[0]
            to_food = (game.food[0] + 0.5 - here[0], game.food[1] + 0.5 - here[1])
            if wrap:  # the shorter way round, which may be through a wall
                to_food = (shortest(to_food[0], wrap[0]), shortest(to_food[1], wrap[1]))
        self.face.update(self._dt_ms, facing, to_food)

        simple_face = self.graphics.face == "simple"
        for head in (body[0], *head_copies):  # (a head at a seam shows on both sides)
            if not simple_face:
                self._draw_tongue(layer, head, facing, origin)
            head_disc = self._discs([head], c.HEAD_RADIUS, [1.0], scale, origin)
            self._draw_tube(layer, head_disc, self.palette.head, [1] * len(self.palette.head))
            if not simple_face:
                self._draw_mouth(layer, head, facing, origin)
            self._draw_eyes(layer, head, facing, origin)

        if wrap:
            self.screen.set_clip(self.board_rect)  # what crossed an edge shows only on the board
        if self.tiled_scaling and scale > 1:
            self._blit_tiles(layer, discs, area, scale, flash)
        else:
            picture = layer if scale == 1 else pygame.transform.smoothscale(layer, area.size)
            if flash > 0:
                picture.fill((int(210 * flash),) * 3, special_flags=pygame.BLEND_RGB_ADD)
            self.screen.blit(picture, area.topleft)
        self.screen.set_clip(None)

    def _blit_tiles(self, layer, discs, area, scale, flash) -> None:
        """The same as scaling the whole layer down, but only the square tiles something was drawn
        in. A long snake leaves much of its box empty, and scaling the empty part was a good part
        of the frame. The scaling is a whole number of layer pixels to one, so a tile comes out
        exactly as it would have in the whole picture."""
        tile = c.SCALE_TILE
        # Every few discs will do, with room for the ones skipped: a disc's size (the biggest it
        # swells to), its shadow and edge, and the gap to the next one used.
        step = 4
        used = discs[::step]
        gap = step * (math.dist(discs[0][:2], discs[1][:2]) if len(discs) > 1 else 0)
        reach = (
            (c.BODY_RADIUS * (1 + c.BULGE_SIZE) + 3) * scale + max(c.SHADOW_OFFSET) * scale + gap
        )
        touched: set[tuple[int, int]] = set()
        size = tile * scale
        for x, y, _ in used:
            for tx in range(int((x - reach) // size), int((x + reach) // size) + 1):
                for ty in range(int((y - reach) // size), int((y + reach) // size) + 1):
                    touched.add((tx, ty))
        # the head's face and tongue reach past the discs
        hx, hy, _ = discs[0]
        far = (c.HEAD_RADIUS + c.TONGUE_LENGTH) * scale
        for tx in range(int((hx - far) // size), int((hx + far) // size) + 1):
            for ty in range(int((hy - far) // size), int((hy + far) // size) + 1):
                touched.add((tx, ty))
        for tx, ty in touched:
            left, top = tx * tile, ty * tile
            width, height = min(tile, area.w - left), min(tile, area.h - top)
            if left < 0 or top < 0 or width <= 0 or height <= 0:
                continue
            source = layer.subsurface((left * scale, top * scale, width * scale, height * scale))
            picture = pygame.transform.smoothscale(source, (width, height))
            if flash > 0:
                picture.fill((int(210 * flash),) * 3, special_flags=pygame.BLEND_RGB_ADD)
            self.screen.blit(picture, (area.left + left, area.top + top))

    @staticmethod
    def _fold(cells, widths, columns, rows):
        """The body's points folded back onto the board, each with a copy beside it where it
        is near an edge (so what crosses an edge shows on both sides), in the same order, with
        their widths. Also the head's copies, which are drawn on their own."""
        margin = c.WRAP_MARGIN
        points, wide, head_extra = [], [], []
        for index, (cell, width) in enumerate(zip(cells, widths, strict=True)):
            here = wrap_point(cell, columns, rows)
            copies = seam_copies(here, columns, rows, margin)
            points.append(here)
            wide.append(width)
            points.extend(copies)
            wide.extend([width] * len(copies))
            if index == 0:
                head_extra = copies
        return points, wide, head_extra

    @staticmethod
    def _ellipse(layer, colour, centre, forward, semi_forward, semi_side, scale, origin, steps=24):
        """Fill an ellipse whose long or short axis lies along `forward`."""
        side = (-forward[1], forward[0])
        points = []
        for i in range(steps):
            t = 2 * math.pi * i / steps
            a, b = semi_forward * math.cos(t), semi_side * math.sin(t)
            x = centre[0] + forward[0] * a + side[0] * b
            y = centre[1] + forward[1] * a + side[1] * b
            points.append(((x - origin[0]) * scale, (y - origin[1]) * scale))
        pygame.draw.polygon(layer, colour, points)

    def _draw_tongue(self, layer, head, facing, origin) -> None:
        """A forked tongue that slips out from under the front of the head."""
        out = self.face.tongue
        if out <= 0.01:
            return
        scale = self._scale
        side = (-facing[1], facing[0])
        wiggle = math.sin(self.face.time_ms / 1000 * 38) * 2.0 * out
        start = (
            head[0] + facing[0] * c.HEAD_RADIUS * 0.5,
            head[1] + facing[1] * c.HEAD_RADIUS * 0.5,
        )
        reach = c.HEAD_RADIUS * 0.5 + c.TONGUE_LENGTH * out
        fork_base = (
            head[0] + facing[0] * (c.HEAD_RADIUS * 0.5 + reach * 0.62) + side[0] * wiggle,
            head[1] + facing[1] * (c.HEAD_RADIUS * 0.5 + reach * 0.62) + side[1] * wiggle,
        )
        spread = 5.0 * out
        tips = [
            (
                head[0]
                + facing[0] * (c.HEAD_RADIUS * 0.5 + reach)
                + side[0] * (wiggle + sign * spread),
                head[1]
                + facing[1] * (c.HEAD_RADIUS * 0.5 + reach)
                + side[1] * (wiggle + sign * spread),
            )
            for sign in (-1, 1)
        ]

        def px(p):
            return ((p[0] - origin[0]) * scale, (p[1] - origin[1]) * scale)

        width = max(1, round(c.TONGUE_WIDTH * scale))
        pygame.draw.line(layer, c.TONGUE, px(start), px(fork_base), width)
        for tip in tips:
            pygame.draw.line(layer, c.TONGUE, px(fork_base), px(tip), max(1, width - scale))

    def _draw_mouth(self, layer, head, facing, origin) -> None:
        mouth = self.face.mouth
        if mouth < 0.05:
            return
        r = c.HEAD_RADIUS
        centre = (
            head[0] + facing[0] * r * c.MOUTH_FORWARD,
            head[1] + facing[1] * r * c.MOUTH_FORWARD,
        )
        self._ellipse(
            layer,
            c.MOUTH,
            centre,
            facing,
            r * 0.30 * mouth,
            r * (0.28 + 0.22 * mouth),
            self._scale,
            origin,
        )

    def _draw_cross(self, layer, centre, size, origin) -> None:
        scale = self._scale
        cx, cy = (centre[0] - origin[0]) * scale, (centre[1] - origin[1]) * scale
        d = size * scale * 0.7
        width = max(2, round(2.2 * scale))
        pygame.draw.line(layer, c.PUPIL, (cx - d, cy - d), (cx + d, cy + d), width)
        pygame.draw.line(layer, c.PUPIL, (cx - d, cy + d), (cx + d, cy - d), width)

    def _draw_eyes(self, layer, head, facing, origin) -> None:
        scale = self._scale
        r = c.HEAD_RADIUS
        side = (-facing[1], facing[0])
        eye_r = r * c.EYE_RADIUS
        pupil_r = r * c.PUPIL_RADIUS * (1 + 0.25 * self.face.mouth)  # wider pupils near food
        blink = self.face.blink
        squash = 1 - 0.9 * blink  # an eye closes along the way the head points
        look = self.face.look
        for sign in (-1, 1):
            centre = (
                head[0] + facing[0] * r * c.EYE_FORWARD + side[0] * r * c.EYE_SIDE * sign,
                head[1] + facing[1] * r * c.EYE_FORWARD + side[1] * r * c.EYE_SIDE * sign,
            )
            self._ellipse(
                layer,
                c.EYE_OUTLINE,
                centre,
                facing,
                (eye_r + 1.5) * squash + 0.8 * blink,
                eye_r + 1.5,
                scale,
                origin,
            )
            self._ellipse(layer, c.EYE_WHITE, centre, facing, eye_r * squash, eye_r, scale, origin)
            if self._death_ms is not None:
                self._draw_cross(layer, centre, eye_r * 0.8, origin)
            elif blink < 0.85:
                travel = r * c.PUPIL_TRAVEL
                pupil = (centre[0] + look[0] * travel, centre[1] + look[1] * travel)
                self._ellipse(
                    layer, c.PUPIL, pupil, facing, pupil_r * squash, pupil_r, scale, origin
                )
                glint = (
                    pupil[0] + c.LIGHT[0] * pupil_r * 0.5,
                    pupil[1] + c.LIGHT[1] * pupil_r * 0.5,
                )
                gx, gy = (glint[0] - origin[0]) * scale, (glint[1] - origin[1]) * scale
                pygame.draw.circle(
                    layer, c.EYE_WHITE, (gx, gy), max(1.0, pupil_r * 0.32 * scale * squash)
                )

    def _draw_marks(self, layer, path, origin) -> None:
        """Dark spots along the spine. They are fixed to the body, so they ride along with it."""
        scale = self._scale
        length = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
        lx, ly = c.LIGHT
        wanted = mark_distances(c.MARK_SPACING, length)
        for cell, distance in zip(points_at(path, wanted), wanted, strict=False):
            size = tail_scale(distance, length, c.TAIL_TAPER, c.TAIL_TIP)  # narrower near the tip
            x, y = self._pixels(wrap_point(cell, *self._wrap) if self._wrap else cell)
            x += lx * c.BODY_RADIUS * 0.2
            y += ly * c.BODY_RADIUS * 0.2
            centre = ((x - origin[0]) * scale, (y - origin[1]) * scale)
            pygame.draw.circle(
                layer, self.palette.mark, centre, c.BODY_RADIUS * 0.36 * size * scale
            )
            pygame.draw.circle(
                layer,
                self.palette.mark_light,
                (centre[0] - scale, centre[1] - scale),
                c.BODY_RADIUS * 0.17 * size * scale,
            )

    def _draw_countdown(self, view: View) -> None:
        """The big number of the get-ready count: it starts large and shrinks to its size,
        then fades a little before the next one."""
        if view.countdown is None:
            return
        number, fraction = view.countdown
        surface = self.fonts.text("display", c.COUNTDOWN_SIZE, str(number), c.TEXT, c.OUTLINE, 4)
        ease = 1 - (1 - min(fraction * 1.6, 1.0)) ** 3  # settles quickly, then holds
        scale = 1 + (0 if self.reduced_motion else c.COUNTDOWN_POP) * (1 - ease)
        size = (round(surface.get_width() * scale), round(surface.get_height() * scale))
        shown = pygame.transform.smoothscale(surface, size)
        shown.set_alpha(round(255 * min(1.0, (1 - fraction) * 4 + 0.35)))
        self.screen.blit(shown, shown.get_rect(center=self.board_rect.center))

    def panel_ready(self, game: Game) -> bool:
        """Whether a menu panel may be on screen. After a loss it waits for the death animation."""
        return not (
            game.status is Status.LOST
            and self._death_ms is not None
            and self._death_ms < c.PANEL_DELAY_MS
        )

    def _draw_panel(self, game: Game, view: View) -> None:
        """The menu panel, if there is one."""
        if view.panel is None or not self.panel_ready(game):
            return
        draw_panel(self.screen, self.fonts, view.panel, self.board_rect)
