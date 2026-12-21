"""Drawing the board, the snake, the food and the text."""

import math
import random

import pygame

from snake import constants as c
from snake.face import Face
from snake.game import Game, Status
from snake.layout import Rect
from snake.motion import (
    arc_lengths,
    bulge_scales,
    heading,
    mark_distances,
    points_at,
    resample,
    smooth,
    snake_path,
    trim_path,
)
from snake.particles import Particles
from snake.sprites import make_apple, make_blob_shadow, make_board

Layers = list[tuple[float, float, c.Colour]]


class Renderer:
    def __init__(
        self, screen: pygame.Surface, rects: list[list[Rect]], rng: random.Random | None = None
    ):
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
        self.centres_x = [left + w / 2 for left, _, w, _ in rects[0]]
        self.centres_y = [row[0][1] + row[0][3] / 2 for row in rects]

        self.board = make_board(rects)
        self.apple = make_apple(c.FOOD_RADIUS)
        self.apple_shadow = make_blob_shadow(c.FOOD_RADIUS)
        self.hud_font = pygame.font.Font(None, c.HUD_FONT_SIZE)
        self.prompt_font = pygame.font.Font(None, c.PROMPT_FONT_SIZE)
        self.result_font = pygame.font.Font(None, c.RESULT_FONT_SIZE)
        self.hint_font = pygame.font.Font(None, c.HINT_FONT_SIZE)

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

    def draw(self, game: Game, progress: float = 1.0, now_ms: int = 0, muted: bool = False) -> None:
        """Draw everything.

        progress is how far through the current move the snake is, 0 to 1; now_ms is the
        time, for things that move on their own, like the food bobbing.
        """
        dt = 0 if self._last_now_ms is None else now_ms - self._last_now_ms
        self._last_now_ms = now_ms
        self._dt_ms = min(max(dt, 0), c.FACE_MAX_DT_MS)
        self._clock_ms += self._dt_ms

        self._track_effects(game, progress)
        self.particles.update(self._dt_ms)

        self.screen.blit(self.board, (0, 0))
        self._draw_hud(game, muted)
        self._draw_food(game, progress, now_ms)
        self._draw_snake(game, progress)
        self._draw_particles()
        if game.paused:
            self._dim()
        self._draw_message(game)

        self.target.fill(c.FRAME_EDGE)
        self.target.blit(self.screen, self._shake_offset())
        pygame.display.update()

    # --- effects -------------------------------------------------------------------

    def _track_effects(self, game: Game, progress: float) -> None:
        """Notice what has happened since the last frame and start the effects for it."""
        status = game.status
        if status is not self._last_status:
            head = self._pixels((game.head[0] + 0.5, game.head[1] + 0.5))
            if status is Status.LOST:
                self._death_ms = 0.0
                self._shake_ms = c.DEATH_SHAKE_MS
                self.particles.burst(*head, c.SNAKE_BITS, c.DEATH_PARTICLES, speed=(60, 200))
            elif status is Status.WON:
                self.particles.burst(*head, c.CONFETTI, c.WIN_PARTICLES, speed=(80, 260), lift=160)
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
                self.particles.burst(x, y, c.APPLE_BITS, c.EAT_PARTICLES, lift=90)
            self._bursts = []

        if self._death_ms is not None and game.status is Status.LOST:
            self._death_ms += self._dt_ms
        self._shake_ms = max(0.0, self._shake_ms - self._dt_ms)

    def _shake_offset(self) -> tuple[int, int]:
        if self._shake_ms <= 0:
            return (0, 0)
        amount = c.DEATH_SHAKE_PX * self._shake_ms / c.DEATH_SHAKE_MS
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
        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 10, 14, c.PAUSE_DIM))
        self.screen.blit(shade, (0, 0))

    def _text(self, font, text, colour, centre, shadow=True):
        if shadow:
            dark = font.render(text, True, c.TEXT_SHADOW)
            self.screen.blit(dark, dark.get_rect(center=(centre[0] + 2, centre[1] + 3)))
        surface = font.render(text, True, colour)
        rect = surface.get_rect(center=centre)
        self.screen.blit(surface, rect)
        return rect

    def _draw_hud(self, game: Game, muted: bool) -> None:
        self._text(
            self.hud_font, f"Score  {game.score}", c.WHITE, (c.SCREEN_WIDTH // 2, c.HUD_HEIGHT // 2)
        )
        if muted:
            self._text(
                self.hint_font,
                "Sound off",
                c.HINT_TEXT,
                (c.SCREEN_WIDTH - c.MARGIN - 40, c.HUD_HEIGHT // 2),
                shadow=False,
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

    def _draw_food(self, game: Game, progress: float, now_ms: int) -> None:
        """The food, bobbing. Just after eating, the eaten one shrinks away as the head
        arrives and the new one grows in."""
        wave = math.sin(now_ms / 1000 * c.BOB_SPEED * 2 * math.pi)
        lift = (wave + 1) / 2 * c.BOB_HEIGHT * 2  # 0 at the bottom of the bob, up to 2 * BOB_HEIGHT
        just_ate = game.last_eaten is not None and game.running

        if just_ate and progress < 1:
            cx, cy = self._cell_centre(game.last_eaten)
            shrink = (1 - progress) ** 1.5
            self._blit_sprite(self.apple_shadow, (cx + 3, cy + c.FOOD_RADIUS * 0.8), shrink)
            self._blit_sprite(self.apple, (cx, cy - lift * shrink), shrink)

        if game.food is not None:
            cx, cy = self._cell_centre(game.food)
            grow = min(1.0, progress * 2.5) if just_ate else 1.0
            self._blit_sprite(self.apple_shadow, (cx + 3, cy + c.FOOD_RADIUS * 0.8), grow)
            self._blit_sprite(self.apple, (cx, cy - lift), grow)

    def _draw_discs(
        self, layer, points, radius, layers: Layers, scale: int, origin, widths=None
    ) -> None:
        """Draw a shaded tube: for each layer, a disc at every point, shifted toward the light.

        widths, if given, multiplies the radius at each point (for the swelling of a meal).
        """
        lx, ly = c.LIGHT
        ox, oy = origin
        widths = widths or [1.0] * len(points)
        for fraction, shift, colour in layers:
            for (x, y), w in zip(points, widths, strict=True):
                dx = lx * radius * w * shift * 0.55
                dy = ly * radius * w * shift * 0.55
                r = radius * w * fraction * scale
                pygame.draw.circle(layer, colour, ((x - ox + dx) * scale, (y - oy + dy) * scale), r)

    def _draw_snake(self, game: Game, progress: float) -> None:
        path = smooth(snake_path(game.previous_snake, game.snake, progress, game.grew))
        flash = 0.0
        if self._death_ms is not None:
            # The snake flashes, then falls away from the tail, leaving puffs behind.
            flash = max(0.0, 1 - self._death_ms / c.DEATH_FLASH_MS)
            fade = min(max((self._death_ms - c.DEATH_DELAY_MS) / c.DEATH_FADE_MS, 0.0), 1.0)
            if fade >= 1:
                return
            if fade > 0:
                total = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
                path = trim_path(path, total * (1 - fade**1.4))
                x, y = self._pixels(path[-1])
                self.particles.burst(
                    x, y, c.SNAKE_BITS, 2, speed=(15, 70), life_ms=(250, 450), size=(2.5, 5.0)
                )
        cells = resample(path, c.PATH_SPACING)
        body = [self._pixels(p) for p in cells]
        scale = c.SUPERSAMPLE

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
        layer = pygame.Surface((area.w * scale, area.h * scale), pygame.SRCALPHA)
        layer.fill((0, 0, 0, 0))
        origin = area.topleft

        # Meals swell the body where they are. A meal in cell i is at distance
        # progress + i - 1 from the head: it moves with the body, and the head arrives
        # in a new cell as progress reaches 1.
        distances = arc_lengths(cells)
        meals = [progress + i - 1 for i in game.meals]
        widths = bulge_scales(distances, meals, distances[-1], c.BULGE_SIZE, c.BULGE_WIDTH)

        # Shadow, softest edge first; it is opaque-on-replace so overlaps don't darken.
        sx, sy = c.SHADOW_OFFSET
        for grow, alpha in ((5, 26), (3, 36), (1, 46)):
            for (x, y), w in reversed(list(zip(body, widths, strict=True))):
                r = (c.BODY_RADIUS * w + grow) * scale
                pygame.draw.circle(
                    layer,
                    (0, 30, 30, alpha),
                    ((x + sx - origin[0]) * scale, (y + sy - origin[1]) * scale),
                    r,
                )

        self._draw_discs(
            layer, body[::-1], c.BODY_RADIUS, c.BODY_LAYERS, scale, origin, widths[::-1]
        )
        self._draw_marks(layer, path, origin)

        # The face: which way the head points and where the food is from it.
        fallback = tuple(float(v) for v in game.direction.value)
        facing = heading(path, fallback)
        to_food = None
        if game.food is not None:
            to_food = (game.food[0] + 0.5 - path[0][0], game.food[1] + 0.5 - path[0][1])
        self.face.update(self._dt_ms, facing, to_food)

        head = body[0]
        self._draw_tongue(layer, head, facing, origin)
        self._draw_discs(layer, [head], c.HEAD_RADIUS, c.HEAD_LAYERS, scale, origin)
        self._draw_mouth(layer, head, facing, origin)
        self._draw_eyes(layer, head, facing, origin)

        picture = pygame.transform.smoothscale(layer, area.size)
        if flash > 0:
            picture.fill((int(210 * flash),) * 3, special_flags=pygame.BLEND_RGB_ADD)
        self.screen.blit(picture, area.topleft)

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
        scale = c.SUPERSAMPLE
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
            c.SUPERSAMPLE,
            origin,
        )

    @staticmethod
    def _draw_cross(layer, centre, size, origin) -> None:
        scale = c.SUPERSAMPLE
        cx, cy = (centre[0] - origin[0]) * scale, (centre[1] - origin[1]) * scale
        d = size * scale * 0.7
        width = max(2, round(2.2 * scale))
        pygame.draw.line(layer, c.PUPIL, (cx - d, cy - d), (cx + d, cy + d), width)
        pygame.draw.line(layer, c.PUPIL, (cx - d, cy + d), (cx + d, cy - d), width)

    def _draw_eyes(self, layer, head, facing, origin) -> None:
        scale = c.SUPERSAMPLE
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
        scale = c.SUPERSAMPLE
        length = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
        lx, ly = c.LIGHT
        for cell in points_at(resample(path, 0.05), mark_distances(c.MARK_SPACING, length)):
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
        """A panel over the board before the game, while paused, and after it ends."""
        if game.running:
            return
        if (
            game.status is Status.LOST
            and self._death_ms is not None
            and self._death_ms < c.PANEL_DELAY_MS
        ):
            return  # let the death animation play first
        lines = []
        if game.status is Status.PAUSED:
            lines.append((self.result_font, "Paused", c.WHITE))
            lines.append((self.prompt_font, "Press [P] or [Esc] to resume", c.WHITE))
        else:
            if game.status is Status.WON:
                lines.append((self.result_font, "You won!", c.WIN_TEXT))
            elif game.status is Status.LOST:
                lines.append((self.result_font, r"You lost! :'\(", c.LOSE_TEXT))
            else:
                lines.append((self.result_font, c.CAPTION, c.WHITE))
            lines.append((self.prompt_font, "Press [Enter] to start the game", c.WHITE))
        lines.append((self.hint_font, "Arrows steer   P pauses   M mutes", c.HINT_TEXT))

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
            self._text(
                font,
                text,
                colour,
                (rect.centerx, y + font.get_height() // 2),
                shadow=font is not self.hint_font,
            )
            y += font.get_height() + gap
