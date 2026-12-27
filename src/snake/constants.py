"""Tuning values: sizes, timing, colours and fonts."""

# Board: cells of CELL_SIZE pixels with GAP pixels between them, inside a frame. The numbers below
# are for the wide shape, which is the desktop window; see shape.py for the tall one.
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
MENU_BUTTON_SIZE = (48, 32)
MENU_BUTTON = (SCREEN_WIDTH - MARGIN - MENU_BUTTON_SIZE[0], HUD_HEIGHT // 2 - 13, *MENU_BUTTON_SIZE)
# Speed-up: with it on, each point shortens the move interval by SPEEDUP_STEP of the difficulty's
# own, down to SPEEDUP_FLOOR of it (reached at 20 points), so Expert never gets faster than 75 ms.
SPEEDUP_STEP = 0.02
SPEEDUP_FLOOR = 0.6
# The tall board, for a window taller than it is wide (a phone held upright). About as many cells as
# the wide one, so a game is about as long. Chosen by the page's width / height: below TALL_BELOW it
# is tall, above WIDE_ABOVE it is wide, and in between whichever it was (so it does not flip back
# and forth). Checked on the title every SHAPE_CHECK_MS, and when a game starts; never mid-game.
TALL_COLUMNS = 8
# How many rows the tall board has depends on how tall the screen is (see shape.tall_for): enough
# to fill it, never fewer than TALL_ROWS or more than TALL_MAX_ROWS. A phone's screen is much taller
# than 8 x 13 cells are, and the board is scaled to the screen's width, so a fixed 13 left a gap.
TALL_ROWS = 13
TALL_MAX_ROWS = 16
TALL_ROWS_SLACK = (
    2  # a window that was already tall changes rows only when it wants this many more or fewer
)
# The frame at the sides of the tall board. A phone's width is what limits the size of the board,
# so every pixel of frame there is a pixel off each cell; the bottom keeps MARGIN for the board's edge.
TALL_SIDE_MARGIN = 10
TALL_BELOW = 0.85
WIDE_ABOVE = 0.95
SHAPE_CHECK_MS = 500
CAPTION = "Fake Snake"

# Timing
FPS = 60
# How long one move takes depends on the difficulty setting (see settings.py).

# Rules
START_POSITION = (6, 4)

# Sound
# The mixer's buffer, in samples, in a browser. There the sound is mixed on the thread that draws, so a
# frame that runs long starves a small buffer and the sound crackles. pygame's default of 512 is 11 ms at
# the browser's 48 kHz; measured in headless Chromium, its callbacks came up to 35 ms apart on a slowed
# CPU, while 2048 (43 ms) kept up. The cost is a sound that starts up to 43 ms late. The desktop keeps
# pygame's default, whose mixing runs on its own thread.
WEB_MIXER_BUFFER = 2048

# Drawing the snake
BODY_RADIUS = 20  # pixels
HEAD_RADIUS = 22
PATH_SPACING = 0.07  # cells between the circles the body is drawn from; small enough to look smooth
# The same by the "body smoothness" option: wider apart draws fewer circles, and looks a little beaded.
SMOOTHNESS_SPACING = {"fine": PATH_SPACING, "normal": 0.10, "coarse": 0.14}
SUPERSAMPLE = 2  # the snake is drawn this many times larger, then scaled down, to smooth edges
# The body is a chain of discs PATH_SPACING apart, which is closer than most of its layers need:
# a disc's edge scallops by about spacing**2 / (8 * radius). Fewer discs is most of what the snake
# costs each frame, so a layer whose edge is soft or low in contrast uses every Nth disc (see
# BODY_STRIDES, one per body layer), and so does the shadow. Check by eye before raising these.
SHADOW_STRIDE = 3
# The shadow's passes, widest and faintest first: (pixels wider than the body, alpha).
SHADOW_PASSES = {"soft": ((5, 26), (3, 36), (1, 46)), "simple": ((3, 46),), "off": ()}
SIMPLE_BODY_LAYERS = (0, 2, 4)  # which of BODY_LAYERS "simple" body shading keeps
BULGE_SIZE = 0.38  # how much wider the body gets round a meal, as a fraction of its width
BULGE_WIDTH = 0.5  # how many cells long the swelling is, roughly
TAIL_TAPER = 1.3  # cells over which the body narrows to the tail's tip, so it ends in a point
TAIL_TIP = 0.1  # how wide the very end is, as a fraction of the body (not quite nothing: a point
# one disc wide would show as a speck)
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

# Snake shading: (radius fraction, light offset fraction, colour), outermost first
BODY_LAYERS = [
    (1.00, 0.00, (16, 84, 40)),
    (0.92, 0.18, (36, 150, 60)),
    (0.78, 0.45, (64, 188, 82)),
    (0.58, 0.70, (108, 216, 112)),
    (0.32, 0.95, (176, 244, 170)),
]
BODY_STRIDES = [1, 1, 2, 2, 1]  # the discs each of those layers uses: every Nth. The dark outline
# and the layer inside it stay dense, because their edges are what you see against the board.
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

# The apple's shading, like the snake's: (radius fraction, light offset fraction, colour)
APPLE_LAYERS = [
    (1.00, 0.00, (110, 16, 24)),
    (0.94, 0.15, (176, 30, 36)),
    (0.80, 0.40, (214, 52, 48)),
    (0.60, 0.65, (238, 96, 80)),
    (0.30, 0.90, (255, 170, 150)),
    (0.12, 1.00, (255, 235, 225)),
]
APPLE_RING = 3  # pixels wide, the ring round the apple in the colour-blind palette (and its edge)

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

# The debug overlay (developer mode, F4): the grid, the snake's cells, the smoothed path, the food
DEBUG_GRID: Colour = (255, 255, 255)
DEBUG_CELL: Colour = (255, 235, 90)  # the numbers of the snake's cells
DEBUG_PATH: Colour = (255, 70, 200)
DEBUG_FOOD: Colour = (255, 255, 255)
DEBUG_TEXT_SIZE = 14
DEBUG_PANEL = (300, 78)  # the dark panel the overlay's words are on

# Type: font sizes in pixels. Headings, buttons and the score use the display font, the rest the body font.
HEADING_SIZE = 44
SCORE_SIZE = 34
ROW_SIZE = 28
BODY_SIZE = 20
SMALL_SIZE = 17
STATS_SIZE = 14  # the frame-rate readout, in the frame under the board
# A frame is "late" in the readout when it took this many times longer than the usual frame (the
# median of the last couple of seconds), which a stall, a garbage collection or a heavy draw does. Not
# judged until this many frames have been seen, so the page loading is not counted.
LATE_FRAME_FACTOR = 1.5
LATE_FRAME_MIN_SAMPLES = 10
STATS_Y = SCREEN_HEIGHT - MARGIN // 2 + 1
KEY_SIZE = 16

# Menu panels
PANEL_PAD_X = 34
PANEL_PAD_Y = 14
PANEL_TOP = 8  # gap between the top of the board and a "top" panel
PANEL_MIN_WIDTH = 428
ROW_HEIGHT = 36
ROW_GAP = 4
SECTION_GAP = 8  # between the heading, rows, note and hints
KEY_HEIGHT = 24
VALUE_SPREAD = 70  # how far each arrow sits from the middle of a choice's value

# Text and menu colours
TEXT: Colour = (246, 252, 250)
MUTED: Colour = (160, 205, 198)
OUTLINE: Colour = (6, 20, 26)
HEADING_TONES: dict = {
    "normal": (246, 252, 250),
    "win": (130, 255, 150),
    "lose": (255, 124, 124),
}
PANEL_BG = (8, 24, 30, 242)
PANEL_BORDER = (255, 255, 255, 56)
ROW_FILL_TOP: Colour = (104, 222, 120)
ROW_FILL_BOTTOM: Colour = (48, 164, 80)
ROW_TEXT_SELECTED: Colour = (8, 44, 22)
ROW_VALUE: Colour = (255, 218, 110)
ROW_VALUE_SELECTED: Colour = (8, 44, 22)
ROW_DISABLED: Colour = (96, 136, 134)
KEY_FILL: Colour = (234, 242, 240)
KEY_EDGE: Colour = (132, 156, 156)
KEY_TEXT: Colour = (24, 40, 48)
MENU_BUTTON_FILL: Colour = (196, 222, 218)

# Getting ready after a pause: a short countdown before the snake moves again
COUNTDOWN_STEPS = 3
COUNTDOWN_STEP_MS = 500
COUNTDOWN_SIZE = 110
COUNTDOWN_POP = 0.55  # how much bigger a number starts than it ends, as a share of its size

# Touch controls
SWIPE_DISTANCE = 24  # pixels of the window a finger moves before it counts as a swipe (Medium)
SWIPE_DISTANCES = {
    "low": 36,
    "medium": SWIPE_DISTANCE,
    "high": 14,
}  # by sensitivity: high turns sooner
SWIPE_DOMINANCE = 1.25  # one way must beat the other by this much, so a diagonal waits
DPAD_BUTTON = 60  # the on-screen arrows: each button's size (Medium), the gap between, the margin
DPAD_SIZES = {"small": 48, "medium": DPAD_BUTTON, "large": 76}
DPAD_GAP = 6
DPAD_MARGIN = 14  # from the bottom corner of the window, on the side chosen
DPAD_ALPHA = 105  # translucent, so the snake and the apple can be seen through them
DPAD_FILL: Colour = (8, 24, 30)
DPAD_PRESSED: Colour = (96, 226, 206)
# The joystick takes the d-pad's corner and size (it fills the same square), so a player's choice
# of side and size serves both. Its numbers are shares of the base's radius.
JOYSTICK_KNOB = 0.32  # the knob's radius
JOYSTICK_TRAVEL = 0.62  # how far from the middle the knob can be pulled
JOYSTICK_DEADZONE = 0.28  # pulled less than this, it points nowhere
JOYSTICK_REACH = 1.2  # a press this near the base (generous, for a thumb) picks up the stick
JOYSTICK_KNOB_ALPHA = 170
DPAD_ARROW: Colour = (246, 252, 250)

WRAP_MARGIN = 0.7  # cells: how near an edge a disc is drawn again on the far side (wrap-around)

# Variants: the obstacle blocks, and the ring that runs down on a bonus
ROCK_BASE: Colour = (96, 104, 122)
ROCK_DARK: Colour = (52, 58, 74)
ROCK_LIGHT: Colour = (150, 160, 180)
ROCK_TOP: Colour = (186, 196, 212)
BONUS_RING: Colour = (255, 214, 64)
BONUS_RING_EDGE: Colour = (60, 40, 0)
BONUS_RING_WIDTH = 4
BONUS_LAYERS = [
    (1.00, 0.00, (120, 80, 0)),
    (0.94, 0.15, (190, 130, 10)),
    (0.80, 0.40, (236, 176, 24)),
    (0.60, 0.65, (255, 212, 70)),
    (0.30, 0.90, (255, 236, 150)),
    (0.12, 1.00, (255, 252, 225)),
]

# Auto quality (experimental): step down when drawing averages over AUTO_DOWN_MS across a window,
# step up after AUTO_UP_AFTER windows in a row under AUTO_UP_MS. The gap keeps it from flickering.
AUTO_DOWN_MS = 10.0
AUTO_UP_MS = 5.5
AUTO_WINDOW_MS = 1000.0
AUTO_UP_AFTER = 5

# Tilted camera (experimental): the board is seen from an angle, the far edge narrower.
TILT_FAR = 0.7  # the far edge's width, as a share of the near edge's
TILT_STRIP = 3  # pixel rows taken at a time

# Fast scaling (experimental): the snake's layer is scaled down in tiles of this many pixels,
# only where something was drawn.
SCALE_TILE = 64
