# Snake game

A pygame-ce Snake game. Python 3.12+ (developed on 3.14), managed with uv.

## Commands

```bash
uv run python src/main.py      # play
uv run pytest                  # tests, headless (dummy SDL drivers)
uv run ruff check .            # lint
uv run ruff format .           # format
uv run ty check                # types: src/ and tools/, as Python 3.12 (what the browser runs)
uv add <package>               # add a dependency; commit uv.lock
uv run --group web python tools/build_web.py   # web build into src/build/web
uv run --group web pytest -m web               # builds it and plays it in a headless browser (needs network + `playwright install chromium`)
```

CI (`.github/workflows/test.yml`) runs `ruff check`, `ruff format --check`, `ty check`, `pytest` and the web smoke test, with `--locked`. The `pages` workflow (`.github/workflows/pages.yml`) tests, builds and publishes the web version to GitHub Pages whenever `main` changes.

## Layout

```
src/main.py            entry point for the desktop and for pygbag; in the browser it also hides the page's loading screen and reports errors to the console
src/snake/game.py      rules: Grid, Game, Direction, Status. Must not import pygame.
src/snake/layout.py    pixel rect of each cell (plain tuples). Must not import pygame.
src/snake/shape.py     the board's two shapes (wide, tall), the window geometry each gives, and which suits the page. No pygame.
src/snake/motion.py    smooth movement between cells: path, corner rounding, resampling, heading, the swelling of a meal. No pygame.
src/snake/face.py      the face's timing and state: look, blink, mouth, tongue. No pygame.
src/snake/particles.py flying specks for effects (position, velocity, life). No pygame.
src/snake/synth.py     the sound effects, made from maths (no audio files). No pygame.
src/snake/audio.py     plays the synth sounds through the pygame mixer; silent if there is no device
src/snake/storage.py   where settings are kept: FileStore (desktop), BrowserStore (local storage), MemoryStore. No pygame.
src/snake/settings.py  Difficulty (name -> move interval) and Settings; load/save as JSON. No pygame.
src/snake/graphics.py  the graphics options (smooth edges, body shading, shadow, effects, face), their presets, what the renderer asks. No pygame.
src/snake/stats.py     rolling frame timing for the on-screen readout. No pygame.
src/snake/touch.py     steering by touch: SwipeTracker, Joystick, the d-pad's and joystick's geometry and hit test, the modes, asking a browser if it is a phone, telling the page when a swipe outside the canvas should steer. No pygame.
src/snake/menu.py      what each menu shows: Panel and Row data for the title, pause, game-over and settings screens. No pygame.
src/snake/ui.py        fonts (bundled, cached) and drawing a Panel: rows, arrows, key caps
src/snake/assets/      fonts/ holds Lilita One and Varela Round, with their OFL licences
src/snake/sprites.py   surfaces drawn once at start: the board and the apple
src/snake/render.py    drawing each frame
src/snake/app.py       window, input handling, main loop, fixed-timestep clock
src/snake/constants.py tuning values: sizes, timing, colours, text positions
tests/                 conftest.py selects the dummy SDL drivers before pygame loads; tests/web/ is the browser smoke test (marker `web`, off by default)
tools/                 build_web.py (the web build, then adds the app files and stamps the service worker), make_icon.py (draws the icons in web/), make_screenshots.py (draws docs/screenshots/ and web/preview.png from the real game)
web/                   page.tmpl (the loading page pygbag fills in, with the share-preview tags), manifest.webmanifest, sw.js (the service worker), icon.png and the app icons, preview.png (the link-preview picture)
.github/workflows/     test.yml, pages.yml
docs/ROADMAP.md        what is built and what is planned
```

## Things to know

- Positions are `(column, row)` tuples. `layout.cell_rects(...)[row][column]` gives the pixel rect. The window is the board plus a frame and a score bar; for the wide board (the desktop's) all sizes derive from `COLUMNS`, `ROWS`, `CELL_SIZE`, `GAP`, `MARGIN` and `HUD_HEIGHT` in `constants.py`.
- Rules tick on a fixed timestep: `App.update(dt)` makes a move each time `App.interval_ms` (set by the difficulty) has passed, and drawing happens every frame with `progress` (0 to 1) through the current move. There are no pygame timers.
- `Game.steer()` only queues a turn (two at most); `Game.step()` makes it. Turns straight back are ignored unless the snake is one cell. Nothing moves the snake except `step()`.
- `Game` keeps `previous_snake` and `grew` from the last move so the renderer can slide between the two states (`motion.snake_path`). Anything new that changes the snake must keep these right.
- Motion and animation maths goes in pure modules with unit tests; `render.py` only draws what they return.
- The fixed-timestep loop avoids `pygame.time.set_timer`, which pygbag lacks, so the same loop runs in the browser.
- A test checks that `snake.game`, `snake.layout`, `snake.motion`, `snake.face`, `snake.particles`, `snake.synth`, `snake.settings`, `snake.graphics`, `snake.stats`, `snake.shape`, `snake.touch`, `snake.menu` and `snake.storage` import without pygame. Keep it that way.

## Conventions

- Rules go in `game.py` with a test; no drawing or timing there. Randomness comes from the injected `random.Random`.
- Tuning values go in `constants.py`, not inline.
- A bug fix comes with a test that failed before it.
- Format with Ruff, in its own commit when it touches many lines.

## Drawing

- The board and the apple are pre-rendered once in `sprites.py` (drawn at 4x, scaled down for smooth edges). Do not build surfaces or fonts per frame.
- The snake is drawn per frame onto a transparent layer covering only its bounding box at 2x (`SUPERSAMPLE`), then scaled down and blitted. The layer holds the shadow, then the body as discs drawn layer by layer, each shifted toward the light (`BODY_LAYERS`), then the spine markings, then the head. The layer is one surface kept on the renderer and a cleared corner of it used each frame (`_snake_layer`), not a new surface per frame. Anything new on the snake goes on this layer. The layer is padded to leave room for the shadow and tongue; if you add something that reaches further, widen `pad` in `_draw_snake` or it will be clipped.
- **The snake's cost grows with its length, and that is what made long games stutter** (about 20 points in, on a fast PC in the browser). Per frame it is a few hundred discs times the layers, plus Python around each. Measured in headless Chromium on the web build, `Renderer.draw`: 8.5 ms at 20 cells and 14.5 ms at 40 before; 6.2 and 8.0 ms after. The browser loop is paced by the display's refresh (`clock.tick` costs nothing there), so on a 144 Hz screen the budget is under 7 ms. What keeps it down: the shadow and the wide shading layers use only every Nth disc (`SHADOW_STRIDE`, `BODY_STRIDES`; the outline layer and the one inside it stay dense because their edge shows against the board; check by eye before raising any); `motion.bulge_scales` only looks at points near a meal; each disc's position is worked out once, not once per layer; `_pixels_many` is one formula, not a call per point. Anything that adds work per body point per frame needs a number from the browser build, not the desktop: the desktop hides it (0.5 ms to 1.7 ms for the same 3 to 25 cells).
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
- Sounds are synthesised in `synth.py` and played from memory, so there is nothing to bundle or license. `Audio` re-initialises the mixer to the synth's format (22.05 kHz, mono) and catches `pygame.error`, so a machine without a sound device plays silently. Every tone and noise burst fades in and out over a few milliseconds (`synth._fade`): a sound that starts or stops while the wave is away from zero is a click, and the notes of a tune are joined end to start, so each join clicked too. A test checks that every sound starts and ends at silence. Add a sound by adding it to `make_sounds` and mapping an event to it in `audio.EVENT_SOUNDS`.
- The window pauses itself when it loses focus.

## Menus, settings and text

- The speed is no longer a constant: each `Difficulty` has its own `interval_ms` (Easy 350, Regular 250, Hard 180, Expert 125). `App.interval_ms` is copied from the settings when a game starts, so changing difficulty from the pause menu applies to the next game only.
- `menu.py` decides what a screen says (`game_panel`, `settings_panel` return a `Panel`); `ui.draw_panel` draws it; `App` owns the selection and the page (`Page.GAME` or `Page.SETTINGS`) and passes the renderer a `View`. To add a menu row: add its id in `menu.py`, handle it in `App._choose` or `_change_setting`, and give it a line in the panel.
- Enter on the title starts the game because "Play" is highlighted first. The highlight resets when the game's status changes.
- Settings are saved to `settings.json` in the per-user folder from `pygame.system.get_pref_path("snake-game", "fake-snake")`, written to a temporary file and renamed. A missing or damaged file means defaults; a write failure is ignored. **`App()` with no `settings_path` never reads or writes a file**, so tests pass `settings_path=tmp_path / "settings.json"` when they want persistence.
- Fonts are bundled (Lilita One for headings, buttons and the score; Varela Round for small text) because a web build has no system fonts. Keep each font's licence beside it. `Fonts` caches the fonts and the rendered text, so draw text through it and never build a font per frame.
- **Two board shapes.** Wide (12 x 9, the desktop and a phone held sideways) and tall (8 columns and 13 to 16 rows, a phone held upright): `shape.Shape` has the columns, rows, side margin and everything derived (`screen_size`, `board_origin`, `menu_button`, `stats_y`, `start`). `constants.py` keeps the wide numbers (`COLUMNS`, `SCREEN_SIZE`, ...; a test checks `WIDE` agrees), so use `app.shape`/`renderer.shape` for anything that must follow the shape, never `c.SCREEN_SIZE`. Why: the page scales one fixed canvas to the screen, so a wide board on a phone held upright was a 390 x 312 strip on a 390 x 844 screen (cells 29 px); the tall board fills it (cells 47 px, measured at a 390 px width). **The tall board's rows follow the screen** (`shape.tall_for`, `pick`): the page fits the board to the screen's width, so a fixed 13 rows left a gap on a longer phone (a Pixel 7 Pro, 412 x 892, showed it at 79% of the height); now the rows make the board about as tall as the screen, within `TALL_ROWS` to `TALL_MAX_ROWS`, and a board in use changes rows only for a difference of `TALL_ROWS_SLACK` (a toolbar showing or hiding is about one). Shapes compare with `==`, not `is`: there are many tall ones. `App` picks the shape from the page's size when it starts (`shape.choose`, with a gap between the two thresholds so a window near square does not flip), looks again every `SHAPE_CHECK_MS` on the title, and when Play is chosen; **never mid-game**, because a new shape is a new window, game and renderer. The desktop never asks, so Auto stays wide there. **The setting** `Settings.board_shape` (`shape.CHOICES`: Auto, Wide, Tall; a row on the Graphics page, because Settings is at `MAX_ROWS`) overrides the page: `App._wanted_shape` is the one place that decides, and it is applied the same way, between games, so changing it from a paused game waits for the next one. The tall frame is thinner at the sides (`TALL_SIDE_MARGIN`): width is what limits a phone, so each pixel of frame there takes from every cell; the bottom keeps `MARGIN` for the board's raised edge.
- **A panel wider than the board is drawn smaller to fit** (`ui._measure` gives a `scale`; `PanelLayout.scale`), because the settings pages need about 450 px and the tall board is 428. The rows' and arrows' hit areas are scaled with it, so draw and click still agree. Finished panels are cached on `Fonts` (bounded), which made drawing them cheaper than before the scaling.
- **The game asks the page to refit its canvas** (`App._refit_page`, after every `set_mode`). The page starts the canvas at 1 x 1 and fits it once; on a slow load that ran before Python set the real size, so a 692 x 554 board was shown 554 x 554 and clicks landed on the wrong place, with the game running fine. Found as a CI flake (the web smoke test's click on Settings, about 1 run in 4), reproduced by throttling the browser's CPU 6x (2 of 16, 2 of 20 loads failed; the failing ones had `canvas.getBoundingClientRect()` 554 x 554) and gone with the refit (0 of 40). **To test anything timing-sensitive in the browser, throttle the CPU** (CDP `Emulation.setCPUThrottlingRate`, 6): the desktop and a fast machine hide it.
- **The page is pinned to the screen, and is the frame's colour** (`html { position: fixed; inset: 0; overflow: hidden }` in `web/page.tmpl`). Measured: without it a canvas wider than the screen (the wide board, from holding the phone sideways) stretched the phone's page, and turning it upright again left the page that wide, so the game overflowed. A browser test turns a phone and back. The page and `theme-color` are the canvas frame's colour (`--frame`, a test checks it equals `constants.FRAME`) so the page above and below the board looks like more frame; the loading screen has its own background.
- The title panel sits at the top of the board so it does not cover the snake's start cell; a test checks that. Keep new title content short enough to stay clear of it.

## Graphics options and the frame-rate readout

- Settings has a **Graphics** row (Low, Medium, High, or Custom) and a **Customise graphics** row that opens `Page.GRAPHICS`: one row per option, then a row that opens `Page.PERFORMANCE` (frame rate, body smoothness, show frame rate). Settings also has a **Touch controls** row that opens `Page.TOUCH`. Pages are a table in `menu.py` (`PAGE_ROWS`, `OPENS`, `PARENT`, at most `MAX_ROWS` rows); Back and Esc go to the parent (performance to graphics to settings to the game) and the highlight returns to the row that opened the page (`App._return_selected`). To add a page: ids and rows in `menu.py`, a `Page` member, and a panel function in `page_panel`. Changes apply at once: `App._change_setting` hands `settings.graphics` to `Renderer.graphics`.
- `graphics.OPTIONS` lists each option's choices from cheapest to richest; `PRESETS` sets all of them; any mix that matches no preset is "Custom". The default is High, which is how the game always looked. To add an option: add it to `OPTIONS` and to every preset (a test checks), a field on `Graphics`, and use it in `render.py`. The menu rows, saving and the size tests follow from `OPTIONS`.
- What each option does in `render.py`: *smooth edges* off draws the snake at 1x (no `smoothscale`); *body shading* simple keeps three of the five layers (`SIMPLE_BODY_LAYERS`); *shadow* picks a row of `SHADOW_PASSES`; *effects* scales the flying bits (`_count`) and the shake, and off drops the death flash; *face* simple has no tongue or open mouth.
- Saved settings gain a `graphics` object and `show_fps`; an older file without them loads with the defaults, and an unknown choice falls back to the default for that option.
- **Performance page.** *Frame rate* (`Settings.frame_rate`, `graphics.FRAME_DIVISOR`): `App.run` draws only on every Nth display refresh and the loop still awaits each refresh, so the rules, input and the `progress` fraction are unaffected; it is there because at 144 Hz a draw that takes longer than 6.9 ms makes the cadence alternate between 6.9 and 13.8 ms, and a steady 72 or 48 is smoother than that. The readout counts only drawn frames. *Body smoothness* (`graphics.smoothness`, part of the presets) spaces the body's discs further apart (`SMOOTHNESS_SPACING`); the strides in `render.py` are scaled to match (`_stride`) so the layers keep the same look.
- The frame-rate readout (`F3`, or Settings > Graphics > Show frame rate, remembered) shows fps, the average and worst `Renderer.draw` time over the last couple of seconds, the snake's length and **late** (a running count of frames that took over `LATE_FRAME_FACTOR` times the usual frame, the median of the recent ones, so a steady Half or Third frame rate is not late; not judged until `LATE_FRAME_MIN_SAMPLES` frames, so the load is not counted), small under the board. A stall is what starves the browser's audio buffer, so note whether a pop comes with the count going up. `App.run` times `draw` and passes it to `stats.FrameStats`. Use it on a real device before guessing: the desktop hides what the browser shows.

## Steering by touch

- Touch options live on `Page.TOUCH`: the mode, the side and size of the arrows (`pad_side`, `pad_size`; `touch.dpad_*` take both, the renderer keeps one sprite set per size) and the swipe distance (`swipe_feel`, `SWIPE_DISTANCES`). `Settings.CHOICE_FIELDS` and `SWITCH_FIELDS` drive `adjust`, saving and loading for every simple setting, so a new one is a field, a tuple of choices and a row.
- **Joystick** (`touch.Joystick`, `sprites.make_joystick`, `Renderer._draw_joystick`): a base in the d-pad's corner, side and size (the same two settings), a knob pulled up to `JOYSTICK_TRAVEL` of the radius. The pull's dominant axis is the way (a diagonal keeps the old way until one axis wins, like a swipe); near the middle (`JOYSTICK_DEADZONE`) it points nowhere. It steers when the way changes **and** `App._hold_stick` asks every update while held, like a held key, so a turn the game could not take yet (two already waiting) is not lost; `Game.steer` ignores a repeat. The base and knob are pre-rendered per size and the knob is a blit at an offset, so the stick costs about the same as the arrows. A press within `JOYSTICK_REACH` of the base picks it up.
- **WASD** works like the arrow keys everywhere (`UP_KEYS` and so on in `app.py`): steering, the menus and the settings pages.
- **A swipe that starts outside the canvas.** Measured (a scratch page whose game only logged events): a gesture that starts on the canvas keeps arriving when it leaves it (positions clamp at the edge), but one that starts outside reaches the game as nothing, because SDL listens on the canvas. The canvas is not enlarged (it would be CSS-stretched, or SDL's coordinates would be wrong, and a bigger surface costs more to draw). Instead a script in `web/page.tmpl` passes a touch that starts outside the canvas on to it as a mouse drag, **moved to start at the canvas centre**: a swipe only matters by its direction, and from the centre it can never land on the menu button or a menu row. It only does so while Python has said a swipe would steer (`App._tell_page` calls `window.swipe_anywhere(on)` on a change, not per frame). Mouse drags that start outside are deliberately not passed on: SDL then captures the mouse and the browser's own moves leak through with wrong positions. `html, body` have `touch-action: none` so a stray swipe does not scroll, zoom or pull to refresh.
- Every value must fit between its row's arrows (`test_every_value_fits_between_its_arrows...`): a long one ("Every frame") ran into them once.

- **What the browser sends** (measured in the web build with emulated touch, not assumed): a touch arrives as mouse events with `touch=True` (`MOUSEMOTION`, `MOUSEBUTTONDOWN`, `MOUSEBUTTONUP`, a drag is motion with button 1 held, about 20 px apart) and also as `FINGERDOWN/MOTION/UP`. A real mouse has `touch=False`. We use the mouse events, so the same code serves a mouse drag, a finger and a touch-screen laptop, and ignore the finger events apart from noticing them.
- **Telling a touch device apart:** `pygame.touch` does not exist in the browser's pygame-ce (2.5.7), nor in 2.5.8 on the desktop here, so nothing can be asked of pygame. `App.touch_seen` becomes true on the first event with `touch=True` (or `FINGERDOWN`), and starts true when a browser says its main pointer is a finger (`touch.coarse_pointer`: `navigator.maxTouchPoints` and `(pointer: coarse)`), so a phone shows the right hint on the title before anything is touched. A laptop with a touch screen and a mouse is not taken for a phone until it is touched.
- **The setting** "Touch controls": *Auto* (swipe once a touch is seen, otherwise nothing), *Swipe*, *Buttons*, *Off*. `touch.resolve` gives what is in force; `App.touch_mode`. Only the title panel changes (a note replaces the key hints, `menu.TOUCH_NOTES`).
- **Swipe:** `SwipeTracker` makes the turn as soon as the finger has moved `SWIPE_DISTANCE` from where it was anchored, not when it lifts, then anchors again there, so one drag can turn twice. A near-diagonal waits (`SWIPE_DOMINANCE`). It feeds `Game.steer`, which already queues two turns and ignores reversing. A press on the corner button is the menu's, not a swipe's.
- **Buttons:** four translucent arrows in the bottom right corner, pre-rendered (`sprites.make_dpad_buttons`), placed by `touch.dpad_buttons`, drawn only while playing. Hit-testing is generous (`touch.dpad_hit`: the nearest way anywhere in the square the pad sits in, outside the middle) so a thumb can slide from one arrow to another and the gaps are not dead. They hide part of the board, which is the cost of this option; they are kept translucent so an apple under one can still be seen.
- Menus need nothing extra: a tap is a click. Swipes and buttons only act while `Status.PLAYING`, not during the get-ready count.
- Checked in headless Chromium with a phone profile and real touch events (CDP `Input.dispatchTouchEvent`). **Not checked on a real phone or tablet, in Safari, or with the page scaled by the browser's address bar changes.**

## Mouse, touch and the corner button

- The mouse is handled in `App.handle` (`MOUSEMOTION` moves the highlight, `MOUSEBUTTONDOWN` button 1 clicks). The browser reports touch as the mouse too. The geometry comes from `ui.panel_layout`, the same numbers `draw_panel` uses, so what is drawn is what is clickable. A choice row's arrows have their own, wider, hit areas.
- `MENU_BUTTON` (in `constants.py`) is the button at the top right of the score bar. `App.button_state()` says what it does: `"menu"` pauses a playing game, `"close"` resumes (via the count) or leaves the settings, `None` when the title or game-over panel is already the menu. A hidden game-over panel (during the death animation) cannot be clicked: `Renderer.panel_ready()`.
- **Resuming counts down.** Choosing Resume starts `App.countdown_ms` (`COUNTDOWN_STEPS` x `COUNTDOWN_STEP_MS`); the game stays paused, the board stays dimmed and a big 3, 2, 1 is drawn (`View.countdown`). Esc, P, the corner button or losing focus cancels it. Only `App.update` ends it, by calling `Game.resume()`; the rules know nothing about it.
- A panel whose text changes must not change size (`Panel.min_width`; a test covers every combination for the settings page).

## The web version

- **Installable and offline** (`web/manifest.webmanifest`, `web/sw.js`, the icons made by `tools/make_icon.py`; `tools/build_web.py` copies them and stamps the worker's build id, a hash of the page and the game, so each build is a new worker and old copies are dropped). Our own files are network first (a visitor online gets the newest game; a slow or missing network falls back to the copy kept last time); pygbag's runtime from its CDN (about 23 MB: `main.wasm` 13 MB, `main.data` 7 MB, pygame's wheel) is cache first, since its URLs carry a version. **On a first visit those files are fetched before the worker is in charge, so it never sees them**: once the splash is gone the page sends the worker the list of CDN addresses it used (`performance.getEntriesByType("resource")`) and the worker fetches (cors) and keeps them. There is no list in the code to go out of date when pygbag is upgraded, but the CDN host name is in `sw.js` and the page script. The worker's `SHELL` is precached with `addAll`, which fails the whole install if one file is missing; a test checks every name is something the build makes. pygbag's own service worker registration is commented out in its template, and ours is `sw.js` in the build root, so its scope is the page's folder (GitHub Pages serves under `/snake_game_python/`: keep every address in the manifest and worker relative). The maskable icon is the picture alone on a full square (a phone cuts it to any shape); the others are the tile. Tested in headless Chromium: installed, runtime kept, then `set_offline(True)`, reload, game starts. **Not checked: the actual install prompt, iOS Add to Home Screen, or a real phone.**

- Built with pygbag 0.9.3 (CPython 3.12 and its own pygame-ce, currently 2.5.7, in WebAssembly). The runtime is fetched from pygbag's CDN at load. Build only with `tools/build_web.py` so that our page, icon and `--ume_block 0` (start without a click) are used. pygbag bundles everything under `src/`, so tests and tools stay outside it.
- The browser runs Python 3.12: no newer syntax. `main()` is async and `App.run` awaits `asyncio.sleep(0)` each frame; keep that. Never block in the loop.
- **The mixer's buffer is bigger in the browser** (`constants.WEB_MIXER_BUFFER`, set by `Audio.prepare` before `pygame.init()`). SDL mixes the sound in a `ScriptProcessorNode` on the page's main thread, the same one that draws, so a long frame starves a small buffer and the sound crackles. Measured in headless Chromium with a wrapper around the page's audio callback: at pygame's default of 512 samples (11 ms at 48 kHz) callbacks arrived up to 35 ms apart with the CPU slowed 4x, at 2048 (43 ms) they kept up. The cost is a sound that starts up to 43 ms late. Set with `pygame.mixer.pre_init` only, never by re-opening the mixer. **Not checked by ear.**
- **Do not close and re-open the mixer.** `Audio` converts its sounds to whatever format the mixer already has (`synth.to_format`). Calling `mixer.quit()` and `mixer.init()` made the browser build stop after its first frame about one load in ten. Measured with scripted loads that click Settings and check the page reacted: about 1 load in 5 to 10 stalled with the re-open; 50 loads with sound off and then 40 with the converted sounds never did.
- Settings go to local storage (`storage.BrowserStore`); on the desktop to a file. `App(store=None)` keeps nothing, which is what tests use.
- `web/page.tmpl` is pygbag 0.9.3's default page with our loading screen (animated snake and apple, a title that bounces in, a progress bar fed by the real download progress, fading into the game when `main.py` calls `hide_splash()`). Compare it with the new default when upgrading pygbag. Avoid `{{` and `{%` in it: it is a template. `tools/build_web.py` copies the Lilita One font next to the page for the title.
- A Python error in the browser leaves the last frame on screen. `src/main.py` sends the traceback to the console and the smoke test reads it ("game: started" and no "Traceback").
- Chromium driven by a script allows sound without a click, a visitor's browser does not; the smoke test blocks `play()` until the first input to behave like one.

## How we build things

- **Keep the rules, the drawing and the interface apart.** `game.py` knows nothing about pixels, sound, menus or timing. Everything that is only about how it looks or feels (effects, the face, the get-ready count, the corner button) lives in `App`, the renderer or a pure module, and reads the game's state. Pure modules (no pygame) hold the maths and the data and have unit tests; `render.py` and `ui.py` only draw what they return.
- **One source of geometry.** A menu is data (`menu.py`), measured once (`ui.panel_layout`), then both drawn and hit-tested from the same numbers. Do the same for anything clickable.
- **Seams for tests.** `App(sound=False, store=None)` touches no sound device and no files. Inject randomness and storage; never reach for globals.
- **Look at it.** Render frames offscreen (dummy driver, `pygame.image.save`) and view them before calling a visual change done. For the browser, drive the real build in headless Chromium (Playwright), take screenshots, and read the console.
- **Measure before optimising, and again after.** Time `Renderer.draw` in the browser build, not only on the desktop (see issues #4 and #5).
- **Small steps, one change per issue.** Work in stacked branches with a pull request each; a pull request closes its issues; `docs/ROADMAP.md` is the overview and the issues hold the detail. Bug fixes come with a test that failed first.
- **Tell the user what was not checked** (sound heard by a person, Safari, a real phone, a workflow that has not run yet).

## What to avoid (each of these cost us time)

- **Pinning something to the board when it should ride with the body.** The back markings first used distance travelled, so the snake slid under them. Measure from the head along the snake's own path (`motion.mark_distances`).
- **Closing and re-opening the mixer in the browser.** It stalled the game loop on about one load in ten. Convert the sounds to the mixer's format (`synth.to_format`).
- **`pygame.time.set_timer`, blocking waits, or a loop that never awaits.** None of them work in pygbag. Use the fixed-timestep loop and `await asyncio.sleep(0)`.
- **Syntax newer than Python 3.12**, which is what the browser runs, and `{{` or `{%` in `web/page.tmpl` (it is a template).
- **Building surfaces or fonts every frame.** Pre-render, cache, and bound the cache.
- **A dialog that changes size when a value changes.** Give a panel with changing text a `min_width` wide enough for its longest text, and test every combination.
- **Tests that race a moving game.** The snake dies into the wall in about 1.5 s, so a screenshot loop can miss what it looks for. Test against a static screen (the settings page, a paused game) or step the game by hand.
- **Probing pixels where text or icons are.** A button's centre is covered by its bars; probe a plain spot. Compare layout numbers from `panel_layout` rather than guessing positions.
- **Assuming headless Chromium behaves like a visitor's browser.** It lets sound play without a click; the smoke test blocks `play()` until the first input to match real browsers.
- **Running scripts that splice text into documents without reading the result.** We once duplicated a block of `AGENTS.md` that way. Read the diff.
- **Fonts that look fine in a browser but thin in pygame** (Nunito's variable font). Try the font in the game before adopting it, and keep its licence beside it.
- **Treating "the tests pass" as "it works".** The browser stall, and the dialog that grew were both invisible to the unit tests.
- **Pushing, opening pull requests or issues, enabling Pages, or merging without being asked.** These leave the machine; ask first.
