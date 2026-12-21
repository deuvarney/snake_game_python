"""Tuning values: sizes, timing, colours and where text goes."""

# Window and grid
SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480
SCREEN_SIZE = (SCREEN_WIDTH, SCREEN_HEIGHT)
CELL_SIZE = 50
LINE_WIDTH = 4
CAPTION = "Fake Snake"

# Timing
FPS = 60
MOVE_INTERVAL_MS = 250  # one cell per move; the snake slides between cells in this time

# Snake drawing
BODY_RADIUS = 20  # pixels
PATH_SPACING = 0.08  # cells between the circles the body is drawn from

# Rules
START_POSITION = (6, 4)

# Colours (red, green, blue)
Colour = tuple[int, int, int]
TEAL: Colour = (36, 188, 168)
BLACK: Colour = (0, 0, 0)
WHITE: Colour = (255, 255, 255)
GREEN: Colour = (0, 255, 0)
RED: Colour = (255, 0, 0)
FOOD: Colour = (23, 78, 200)
SNAKE_HEAD: Colour = (60, 200, 60)

# Text: font size and top-left position
SCORE_FONT_SIZE = 18
SCORE_POSITION = (10, 10)
PROMPT_FONT_SIZE = 32
PROMPT_POSITION = (180, 400)
RESULT_FONT_SIZE = 64
WIN_POSITION = (240, 160)
LOSE_POSITION = (220, 160)
