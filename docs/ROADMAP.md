# Roadmap

Size is a rough effort: small (an hour), medium (an afternoon), large (days).

## Built

- uv project with `pygame-ce`, lock file and `.python-version` (Python 3.14, supports 3.12+)
- Headless tests of the rules and of the main loop driven by scripted events
- CI: Ruff lint and format check, type checking (ty, as Python 3.12, on `src/` and `tools/`), and tests, on pull requests
- Ruff configuration, with the formatting commit listed in `.git-blame-ignore-revs`
- Restructure into `src/snake/`, rules separate from pygame
- Dependabot for uv and GitHub Actions
- Fixes: input dropped by a second event loop; moving into the tail's cell counted as a collision
- README, `AGENTS.md`, `CLAUDE.md`
- A **tall board** (8 columns, 13 to 16 rows to fit the screen) for a phone held upright, so the game fills the screen instead of being a small strip (cells 29 px to 47 px on a 390 px wide phone, and about 96% of a Pixel 7 Pro's height); it follows the phone between games (Auto) or can be forced with the Board shape setting, and the page no longer stays too wide after turning the phone back
- **Speed-up** (#14): an option that shortens each move by 2% of the difficulty's own per point, down to 60% of it; Touch controls and the turn click moved to a **More options** page to make room
- **A tapered tail** (#3): the body narrows to a point over its last cell or so, and the back markings shrink with it
- **Accessibility, in part** (#16): reduced motion (no shake, flash, flying bits, bobbing or zooming count) and a colour-blind palette (a blue snake and an orange apple with a white ring); WASD works everywhere
- **Developer mode** (#10): `--seed`, `--length`, `--food`, `--slow` and `--debug` (or `?seed=1&...` in the browser) and a debug overlay on F4; `Game.start` can take a snake and food
- **Frame snapshots** (#11): a dozen screens drawn offscreen from seeded scenes and compared with `tests/snapshots/`, with a tolerance and `--update-snapshots`
- **A leaderboard** (#13): the best five scores for each difficulty (and with Speed-up), with arcade-style initials, a Scores page on the title and the game-over panel, kept in a file or local storage
- The tests are type-checked too (`ty` covers `tests/`), and every unseeded random source in them is seeded
- **Touch controls** (#17): swipe, on-screen arrows and a virtual joystick, a Touch controls page, a swipe that starts outside the board; **installable and offline** (#20): manifest, icons, a service worker, share-preview tags
- **Fullscreen** (#43): F, and a Fullscreen row on More options, in the browser (the page does it; the canvas refits). Not on the desktop or an iPhone, where the row says so
- **Keys of your own** (#41): a Keyboard controls page with one extra key for each direction, beside the arrows and WASD
- **Variants** (#15, in part): wrap-around walls, obstacles and a timed bonus food, each a setting under More options > Extras > Variants, off by default; a game with one on is not scored
- **Experiments** (#4, #5, #7), each a setting under More options > Extras > Experiments, off by default: Auto quality (steps the drawing down when it is slow), Fast scaling (the snake's layer scaled in tiles; no gain on the desktop) and a Tilted camera. The profile of the frame is in `AGENTS.md`; none is tuned or measured in the browser
- **Clearing the scores**: More options > Extras > Clear all scores, which asks twice
- A fix for a flaky web smoke test: the page could leave the canvas squeezed on a slow load, so clicks missed; the game now asks the page to refit
- An MIT licence (#9); `main` requires the Ruff, Types, Tests and web smoke checks before a change merges (#8); README screenshots, a diagram and the design reasons, made by `tools/make_screenshots.py`; Open Graph and Twitter tags with a share picture

### Animation step 1: smooth movement (branch `feature/smooth-movement`)

- Fixed-timestep loop replaces `pygame.time.set_timer`; drawing runs every frame with `progress` through the current move
- Turns are queued (two at most) and made on the next move, replacing "a key press steps the snake at once"
- Reversing straight onto yourself is ignored (not for a one-cell snake)
- The snake is drawn as a rounded path that slides between cells, not as squares; `motion.py` holds the maths
- **Pace changed:** one move every 250 ms, down from 500 ms. With turns waiting for the next move, 500 ms would make the controls feel laggy. It became the Regular difficulty when step 6 added a setting for it.

### Animation step 2: shaded body and 2.5D board (branch `feature/shaded-2-5d`)

- The snake is a shaded tube with a soft drop shadow, a highlight, and dark markings along its back that slide with the body; drawn at 2x and scaled down for smooth edges
- Raised, checkered, bevelled board in a frame with a score bar; food is a shaded apple that bobs, with a shadow
- Message panel replaces the white boxed text
- Even grid: every cell is 50 px with a 4 px gap, and the window is the board plus a frame (692 x 554). The last column and row are no longer narrower. The window is bigger than before.
- New palette: the food is a red apple instead of an unexplained blue square

### Animation step 3: the snake's face (branch `feature/snake-face`)

- Eyes with a glint that look at the food (or straight ahead when there is none) and catch up smoothly rather than snapping
- Blinks every 2-6 s, brief, sometimes twice
- A forked tongue that flicks every few seconds, more often when food is near, and after eating
- The mouth opens as food comes up directly ahead; pupils widen a little
- The head points along the smoothed path, so it turns gradually round corners
- All of the timing and state is in `face.py`, pure and tested; it has its own random source, so game tests stay deterministic

### Animation step 4: digestion (branch `feature/digestion`)

- **Rules change:** eating scores a point and puts a meal at the head. The meal moves one cell down the body per move and the snake grows by one when it reaches the tail, so growth lags eating by about the snake's length in moves
- While a meal is in the tail's cell the tail stays put, so entering that cell is a collision
- Win when snake length plus pending meals fills the board
- The body visibly swells where a meal is, fading in from the head and out at the tail
- The eaten apple shrinks away as the head arrives and the new one grows in

### Animation step 5: game feel (branch `feature/game-feel`)

- The eaten apple bursts into bits as the head arrives
- Dying: the snake flashes white, the screen shakes, it gets X eyes, then falls away from the tail leaving puffs; the game-over panel waits for most of that. Winning throws confetti
- Sound effects for eating, turning, dying, winning and pausing, synthesised in code, so nothing to bundle or license; silent if there is no sound device. `M` mutes
- Pause with `P` or `Esc`, and automatically when the window loses focus; a paused snake freezes in place
- A title panel with the game's name and the controls
- A small cosmetic `Particles` system and the `Event` list that drives sound

### Step 6: text, dialogs and settings (branch `feature/settings-menu`)

- New type: Lilita One for headings, buttons and the score, Varela Round for small text, both bundled with their licences (SIL OFL 1.1)
- One panel style for every dialog: title, paused, game over, won and settings, with a highlighted row, key caps showing the controls, and arrows for values
- A settings menu: **Easy / Regular / Hard / Expert** (350 / 250 / 180 / 125 ms a move), sound on and off, and volume. Reachable from the title, the pause menu and the game-over panel; the pause menu also has "Main menu"
- The difficulty applies from the next game; sound and volume apply at once. Settings are saved between runs
- The score bar shows the difficulty and "Sound off"
- Menus use arrows and Enter; Enter on the title still starts the game

### Step 7: the web version, mouse and touch, and polish (branch `feature/web-build`)

- **Runs in the browser** with pygbag: `tools/build_web.py`, a loading page of our own (animated snake chasing a pulsing apple, a title that bounces in, a progress bar fed by the real download, a fade into the game), a generated icon, and a browser smoke test (`pytest -m web`, Playwright) that loads it, clicks through Settings and checks that the choice was saved in the browser
- **GitHub Pages**: the `pages` workflow tests, builds and publishes on every change to `main`; CI also runs the smoke test on pull requests
- Mouse and touch: menu rows and the settings arrows are clickable, the highlight follows the pointer, and a button at the top right opens the pause menu and closes menus
- After Resume, a 3-2-1 count before the snake moves; Esc, P, the corner button or losing focus cancels it
- "Game over" with the final score replaces the old lose text, and "You won!" shows the score too
- The settings page keeps one size whatever is chosen
- Settings are kept in local storage in the browser and in a file on the desktop (`storage.py`)
- **Bug found and fixed on the way:** closing and re-opening the audio mixer to match the sounds' format made the browser build stop after its first frame on about one load in ten. The sounds are now converted to the mixer's format instead.

Measured in headless Chromium: drawing costs 1-2.3 ms a frame and the loop holds 60 fps (see #4 and #5).

## Animation and look (planned)

Each is its own pull request. They build on `motion.py` and the `progress` value.

1. **Research: cheaper drawing** (#4). Small. A spike on what to precompute or cache, since the game lives on a grid: the smoothed path once per move rather than per frame, tables for cell centres and corner arcs, reusing the snake layer, caching menu panels. Profile first, then one issue per change worth making. (Some of it is done: the strides and the per-disc work, see AGENTS.md.)
2. **Adaptive detail by device speed** (#5). Medium. The presets, the frame-rate cap and the readout are built; what is left is an **Auto** choice that measures frame time and steps between presets, down quickly and up slowly with a gap between the thresholds so it does not flicker. Tune on real hardware.
3. **Music** (#6). Small to medium. A synthesised looping tune with its own volume. Needs a person to listen to it.
4. **Isometric camera or real 3D (optional)** (#7). Large. Only if the shaded top-down look is not enough; real 3D would be a rewrite of the rendering and would make the web build much harder.

## Planned: platform and web

- **Don't depend on pygbag's CDN at runtime** (#18). Small to medium. Self-host or pin the runtime; the browser gets pygame-ce 2.5.7, the desktop 2.5.8.
- **Check the sound in real browsers and on phones** (#19). Small. Nothing automated can hear it.

## Planned: mechanics

Each of these changes how the game plays, so none is built until chosen.

1. **Variants, what is left** (#15). Levels. (Wrap-around walls, obstacles and a timed bonus are built, behind settings.)
2. **Accessibility, what is left** (#16). Small. Scaling the window.
3. **Online scores.** A server, so a separate decision from the local leaderboard.

## Planned: process

1. **Dependabot alerts and security updates.** Small. Off in the repository's settings; a person turns them on (Settings, Code security).
2. **Check on real devices** (#19). The sound in Chrome, Firefox and Safari and on a phone, touch on a real phone, and the install prompt: nothing automated can do these.

## How the roadmap and the issues fit together

This file is the overview and the order of work; the details and discussion live in the GitHub issues, one per item, labelled by area (`area: graphics`, `area: ui`, `area: web`, ...) and by kind (`enhancement`, `bug`, `chore`, `question` for research). A pull request closes the issues it finishes ("Closes #N"), and the item moves from "planned" to "built" here. When something new comes up, open an issue first and add it here only if it changes the plan.
