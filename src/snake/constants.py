"""Tuning values: sizes, timing, colours and fonts."""

# Board: cells of CELL_SIZE pixels with GAP pixels between them, inside a frame
COLUMNS = 12
ROWS = 9
CELL_SIZE = 50
GAP = 4
MARGIN = 24  # frame on the left, right and bottom
HUD_HEIGHT = 48  # frame on top, with the score
BOARD_DEPTH = 8  # how thick the raised board looks, below it
BOARD_WIDTH = COLUMNS * CELL_SIZE + (COLUMNS - 1) * GAP
BOARD_HEIGHT = ROWS * CELL_SIZE + (ROWS - 1) * GAP
BOARD_ORIGIN = (MARGIN, HUD_HEIGHT)
SCREEN_WIDTH = BOARD_WIDTH + 2 * MARGIN
SCREEN_HEIGHT = HUD_HEIGHT + BOARD_HEIGHT + MARGIN
SCREEN_SIZE = (SCREEN_WIDTH, SCREEN_HEIGHT)
CAPTION = "Fake Snake"

# Timing
FPS = 60
MOVE_INTERVAL_MS = 250  # one cell per move; the snake slides between cells in this time

# Rules
START_POSITION = (6, 4)

# Drawing the snake
BODY_RADIUS = 20  # pixels
HEAD_RADIUS = 22
PATH_SPACING = 0.07  # cells between the circles the body is drawn from; small enough to look smooth
SUPERSAMPLE = 2  # the snake is drawn this many times larger, then scaled down, to smooth edges
BULGE_SIZE = 0.38  # how much wider the body gets round a meal, as a fraction of its width
BULGE_WIDTH = 0.5  # how many cells long the swelling is, roughly
MARK_SPACING = 0.9  # cells between the markings along the back
SHADOW_OFFSET = (6, 9)  # pixels
LIGHT = (-0.35, -0.45)  # which way the light comes from, as a fraction of a radius

# Face, as fractions of HEAD_RADIUS unless in pixels
EYE_FORWARD = 0.30  # how far forward of the head's centre the eyes sit
EYE_SIDE = 0.54  # and how far out to each side
EYE_RADIUS = 0.34
PUPIL_RADIUS = 0.18
PUPIL_TRAVEL = 0.14  # how far a pupil can move from the eye's centre
MOUTH_FORWARD = 0.82
TONGUE_LENGTH = 30  # pixels, fully out, measured from the head's edge
TONGUE_WIDTH = 3.2
FACE_MAX_DT_MS = 100  # a long pause between frames shouldn't jump the face's timers

# Effects
BURST_AT_PROGRESS = 0.8  # the eaten apple bursts as the head gets this far into the move after
EAT_PARTICLES = 16
WIN_PARTICLES = 48
DEATH_PARTICLES = 20
DEATH_FLASH_MS = 160  # the snake flashes white
DEATH_SHAKE_PX = 9
DEATH_SHAKE_MS = 450
DEATH_DELAY_MS = 220  # before the body starts to fall away, from the tail
DEATH_FADE_MS = 800
PANEL_DELAY_MS = 700  # the game-over panel waits for most of the death animation
PAUSE_DIM = 90  # how dark the board goes when paused, out of 255

# Food
FOOD_RADIUS = 17
BOB_HEIGHT = 3  # pixels
BOB_SPEED = 0.8  # bobs per second

# Colours (red, green, blue)
Colour = tuple[int, int, int]
FRAME: Colour = (24, 40, 48)
FRAME_EDGE: Colour = (14, 24, 30)
BOARD_SIDE: Colour = (14, 90, 84)
GROOVE: Colour = (22, 132, 120)
TILE_A: Colour = (44, 200, 178)
TILE_B: Colour = (38, 186, 166)
TILE_LIGHT: Colour = (96, 226, 206)
TILE_DARK: Colour = (28, 150, 136)
WHITE: Colour = (255, 255, 255)
TEXT_SHADOW: Colour = (0, 0, 0)
WIN_TEXT: Colour = (120, 255, 140)
LOSE_TEXT: Colour = (255, 110, 110)

# Snake shading: (radius fraction, light offset fraction, colour), outermost first
BODY_LAYERS = [
    (1.00, 0.00, (16, 84, 40)),
    (0.92, 0.18, (36, 150, 60)),
    (0.78, 0.45, (64, 188, 82)),
    (0.58, 0.70, (108, 216, 112)),
    (0.32, 0.95, (176, 244, 170)),
]
HEAD_LAYERS = [
    (1.00, 0.00, (20, 96, 44)),
    (0.92, 0.18, (52, 170, 66)),
    (0.78, 0.45, (86, 204, 88)),
    (0.58, 0.70, (130, 228, 120)),
    (0.32, 0.95, (196, 250, 180)),
]
EYE_WHITE: Colour = (248, 252, 246)
EYE_OUTLINE: Colour = (16, 70, 36)
PUPIL: Colour = (18, 22, 30)
MOUTH: Colour = (70, 12, 26)
TONGUE: Colour = (232, 44, 76)
MARK_COLOUR: Colour = (22, 112, 48)
MARK_LIGHT_COLOUR: Colour = (70, 168, 84)

# Where the message panel sits, as a fraction down the board: clear of the snake's start
MESSAGE_HEIGHT = 0.2

# Particle colours
APPLE_BITS: list = [(214, 52, 48), (176, 30, 36), (238, 96, 80), (255, 170, 150), (70, 170, 70)]
SNAKE_BITS: list = [(36, 150, 60), (64, 188, 82), (108, 216, 112), (176, 244, 170)]
CONFETTI: list = [
    (255, 210, 60),
    (255, 110, 110),
    (120, 255, 140),
    (110, 190, 255),
    (255, 255, 255),
]
HINT_TEXT: Colour = (170, 220, 214)

# Fonts: size
HUD_FONT_SIZE = 32
PROMPT_FONT_SIZE = 32
RESULT_FONT_SIZE = 64
HINT_FONT_SIZE = 24
