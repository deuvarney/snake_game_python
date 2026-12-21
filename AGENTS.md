# Snake game

A pygame-ce Snake game. Python 3.12+ (developed on 3.14), managed with uv.

## Commands

```bash
uv run python src/main.py      # play
uv run pytest                  # tests, headless (dummy SDL drivers)
uv run ruff check .            # lint
uv run ruff format .           # format
uv add <package>               # add a dependency; commit uv.lock
uv run --group web python tools/build_web.py   # web build into src/build/web
uv run --group web pytest -m web               # builds it and plays it in a headless browser (needs network + `playwright install chromium`)
```

CI (`.github/workflows/test.yml`) runs `ruff check`, `ruff format --check`, `pytest` and the web smoke test, with `--locked`. The `pages` workflow (`.github/workflows/pages.yml`) tests, builds and publishes the web version to GitHub Pages whenever `main` changes.

## Layout

```
src/main.py            entry point for the desktop and for pygbag; in the browser it also hides the page's loading screen and reports errors to the console
src/snake/game.py      rules: Grid, Game, Direction, Status. Must not import pygame.
src/snake/layout.py    pixel rect of each cell (plain tuples). Must not import pygame.
src/snake/motion.py    smooth movement between cells: path, corner rounding, resampling, heading, the swelling of a meal. No pygame.
src/snake/face.py      the face's timing and state: look, blink, mouth, tongue. No pygame.
src/snake/particles.py flying specks for effects (position, velocity, life). No pygame.
src/snake/synth.py     the sound effects, made from maths (no audio files). No pygame.
src/snake/audio.py     plays the synth sounds through the pygame mixer; silent if there is no device
src/snake/storage.py   where settings are kept: FileStore (desktop), BrowserStore (local storage), MemoryStore. No pygame.
src/snake/settings.py  Difficulty (name -> move interval) and Settings; load/save as JSON. No pygame.
src/snake/menu.py      what each menu shows: Panel and Row data for the title, pause, game-over and settings screens. No pygame.
src/snake/ui.py        fonts (bundled, cached) and drawing a Panel: rows, arrows, key caps
src/snake/assets/      fonts/ holds Lilita One and Varela Round, with their OFL licences
src/snake/sprites.py   surfaces drawn once at start: the board and the apple
src/snake/render.py    drawing each frame
src/snake/app.py       window, input handling, main loop, fixed-timestep clock
src/snake/constants.py tuning values: sizes, timing, colours, text positions
tests/                 conftest.py selects the dummy SDL drivers before pygame loads; tests/web/ is the browser smoke test (marker `web`, off by default)
tools/                 build_web.py (the web build), make_icon.py (draws web/icon.png)
web/                   page.tmpl (the loading page pygbag fills in) and icon.png
.github/workflows/     test.yml, pages.yml
docs/ROADMAP.md        what is built and what is planned
```

## Things to know

- Positions are `(column, row)` tuples. `layout.cell_rects(...)[row][column]` gives the pixel rect. The window is the board plus a frame and a score bar; all sizes derive from `COLUMNS`, `ROWS`, `CELL_SIZE`, `GAP`, `MARGIN` and `HUD_HEIGHT` in `constants.py`.
- Rules tick on a fixed timestep: `App.update(dt)` makes a move each time `App.interval_ms` (set by the difficulty) has passed, and drawing happens every frame with `progress` (0 to 1) through the current move. There are no pygame timers.
- `Game.steer()` only queues a turn (two at most); `Game.step()` makes it. Turns straight back are ignored unless the snake is one cell. Nothing moves the snake except `step()`.
- `Game` keeps `previous_snake` and `grew` from the last move so the renderer can slide between the two states (`motion.snake_path`). Anything new that changes the snake must keep these right.
- Motion and animation maths goes in pure modules with unit tests; `render.py` only draws what they return.
- The fixed-timestep loop avoids `pygame.time.set_timer`, which pygbag lacks, so the same loop runs in the browser.
- A test checks that `snake.game`, `snake.layout`, `snake.motion`, `snake.face`, `snake.particles`, `snake.synth`, `snake.settings`, `snake.menu` and `snake.storage` import without pygame. Keep it that way.

## Conventions

- Rules go in `game.py` with a test; no drawing or timing there. Randomness comes from the injected `random.Random`.
- Tuning values go in `constants.py`, not inline.
- A bug fix comes with a test that failed before it.
- Format with Ruff, in its own commit when it touches many lines.

## Drawing

- The board and the apple are pre-rendered once in `sprites.py` (drawn at 4x, scaled down for smooth edges). Do not build surfaces or fonts per frame.
- The snake is drawn per frame onto a transparent layer covering only its bounding box at 2x (`SUPERSAMPLE`), then scaled down and blitted. The layer holds the shadow, then the body as discs drawn layer by layer, each shifted toward the light (`BODY_LAYERS`), then the spine markings, then the head. Anything new on the snake goes on this layer. The layer is padded to leave room for the shadow and tongue; if you add something that reaches further, widen `pad` in `_draw_snake` or it will be clipped.
- The spine markings sit at fixed distances behind the head (`motion.mark_distances`). The snake moves along its own path, so a marking fixed to its body stays the same distance behind the head and rides along with it. Measuring from anything that grows with time (distance travelled, say) pins the markings to the board instead, so the snake slides under them.
- Light comes from the top left (`LIGHT`), for the snake, the apple and the shadows alike.
- Checking a visual change: render frames offscreen (dummy driver, `pygame.image.save`) and look at them.
- The face (`face.py`) is cosmetic: it has its own `random.Random` and never touches the game's. The renderer updates it each frame with the time since the last frame (capped at `FACE_MAX_DT_MS`), which way the head points (`motion.heading`, taken from the smoothed path so it turns gradually) and the vector to the food. Eyes follow the food, the mouth opens when food is close and ahead, the tongue flicks every few seconds (sooner near food, and after eating).
- **Digestion is a rule, not just an animation.** Eating scores a point and puts a meal at the head (`Game.meals`, the index of the cell each is in). Each move shifts every meal one cell down the body; when one reaches the tail the tail stays put that move and the snake grows by one. So length lags eating by about the snake's length in moves. Consequences: while a meal is in the tail's cell, entering the tail's cell is a collision; the game is won when snake length plus meals equals the number of cells (the snake will fill the board once digested); `Game.grew` means "the tail stayed", not "food was eaten", and `Game.last_eaten` is the food just eaten.
- The renderer puts a meal in cell `i` at distance `progress + i - 1` from the head (`motion.bulge_scales` makes the body wider there). The cells shift back one as the meal's index goes up one, so on the board the swelling stays where the food was eaten while the body glides through it; that is how this mechanic looks in every snake game. The eaten apple shrinks away while the head arrives and the new one grows in.

## Effects, sound and pausing

- `Game.take_events()` hands over what happened during moves (`Event.TURNED`, `ATE`, `DIED`, `WON`). The app turns them into sounds; the renderer works out its own effects from the game's state (status changes, score going up, `last_eaten`). The rules never know about either.
- `Status.PAUSED` exists: `Game.step()` and `steer()` do nothing while paused. A paused snake must stay where it is on screen, so `App.progress` keeps the elapsed fraction while paused rather than jumping to 1. Enter only starts a game from the title, lost or won states, never from a paused one.
- The renderer draws to an offscreen canvas (`Renderer.screen`) and then blits it to the window (`Renderer.target`) with a shake offset. Tests and anything that looks at pixels read `Renderer.screen`.
- Effects are driven by `_track_effects` once per frame: eating queues a burst that fires as the head arrives (`BURST_AT_PROGRESS`); dying starts the death animation (white flash, shake, bits, then the body falls away from the tail, X eyes) and delays the game-over panel; winning throws confetti; a new game clears them all. Pausing and resuming must not clear or restart anything.
- Sounds are synthesised in `synth.py` and played from memory, so there is nothing to bundle or license. `Audio` re-initialises the mixer to the synth's format (22.05 kHz, mono) and catches `pygame.error`, so a machine without a sound device plays silently. Add a sound by adding it to `make_sounds` and mapping an event to it in `audio.EVENT_SOUNDS`.
- The window pauses itself when it loses focus.

## Menus, settings and text

- The speed is no longer a constant: each `Difficulty` has its own `interval_ms` (Easy 350, Regular 250, Hard 180, Expert 125). `App.interval_ms` is copied from the settings when a game starts, so changing difficulty from the pause menu applies to the next game only.
- `menu.py` decides what a screen says (`game_panel`, `settings_panel` return a `Panel`); `ui.draw_panel` draws it; `App` owns the selection and the page (`Page.GAME` or `Page.SETTINGS`) and passes the renderer a `View`. To add a menu row: add its id in `menu.py`, handle it in `App._choose` or `_change_setting`, and give it a line in the panel.
- Enter on the title starts the game because "Play" is highlighted first. The highlight resets when the game's status changes.
- Settings are saved to `settings.json` in the per-user folder from `pygame.system.get_pref_path("snake-game", "fake-snake")`, written to a temporary file and renamed. A missing or damaged file means defaults; a write failure is ignored. **`App()` with no `settings_path` never reads or writes a file**, so tests pass `settings_path=tmp_path / "settings.json"` when they want persistence.
- Fonts are bundled (Lilita One for headings, buttons and the score; Varela Round for small text) because a web build has no system fonts. Keep each font's licence beside it. `Fonts` caches the fonts and the rendered text, so draw text through it and never build a font per frame.
- The title panel sits at the top of the board so it does not cover the snake's start cell; a test checks that. Keep new title content short enough to stay clear of it.

## Mouse, touch and the corner button

- The mouse is handled in `App.handle` (`MOUSEMOTION` moves the highlight, `MOUSEBUTTONDOWN` button 1 clicks). The browser reports touch as the mouse too. The geometry comes from `ui.panel_layout`, the same numbers `draw_panel` uses, so what is drawn is what is clickable. A choice row's arrows have their own, wider, hit areas.
- `MENU_BUTTON` (in `constants.py`) is the button at the top right of the score bar. `App.button_state()` says what it does: `"menu"` pauses a playing game, `"close"` resumes (via the count) or leaves the settings, `None` when the title or game-over panel is already the menu. A hidden game-over panel (during the death animation) cannot be clicked: `Renderer.panel_ready()`.
- **Resuming counts down.** Choosing Resume starts `App.countdown_ms` (`COUNTDOWN_STEPS` x `COUNTDOWN_STEP_MS`); the game stays paused, the board stays dimmed and a big 3, 2, 1 is drawn (`View.countdown`). Esc, P, the corner button or losing focus cancels it. Only `App.update` ends it, by calling `Game.resume()`; the rules know nothing about it.
- A panel whose text changes must not change size (`Panel.min_width`; a test covers every combination for the settings page).

## The web version

- Built with pygbag 0.9.3 (CPython 3.12 and its own pygame-ce, currently 2.5.7, in WebAssembly). The runtime is fetched from pygbag's CDN at load. Build only with `tools/build_web.py` so that our page, icon and `--ume_block 0` (start without a click) are used. pygbag bundles everything under `src/`, so tests and tools stay outside it.
- The browser runs Python 3.12: no newer syntax. `main()` is async and `App.run` awaits `asyncio.sleep(0)` each frame; keep that. Never block in the loop.
- **Do not close and re-open the mixer.** `Audio` converts its sounds to whatever format the mixer already has (`synth.to_format`). Calling `mixer.quit()` and `mixer.init()` made the browser build stop after its first frame about one load in ten. Measured with scripted loads that click Settings and check the page reacted: about 1 load in 5 to 10 stalled with the re-open; 50 loads with sound off and then 40 with the converted sounds never did.
- Settings go to local storage (`storage.BrowserStore`); on the desktop to a file. `App(store=None)` keeps nothing, which is what tests use.
- `web/page.tmpl` is pygbag 0.9.3's default page with our loading screen (animated snake and apple, a title that bounces in, a progress bar fed by the real download progress, fading into the game when `main.py` calls `hide_splash()`). Compare it with the new default when upgrading pygbag. Avoid `{{` and `{%` in it: it is a template. `tools/build_web.py` copies the Lilita One font next to the page for the title.
- A Python error in the browser leaves the last frame on screen. `src/main.py` sends the traceback to the console and the smoke test reads it ("game: started" and no "Traceback").
- Chromium driven by a script allows sound without a click, a visitor's browser does not; the smoke test blocks `play()` until the first input to behave like one.
