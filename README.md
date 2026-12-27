# Snake Game in Python

A classic Snake game built with [pygame-ce](https://pyga.me/). Steer the snake around a grid, eat the food to grow, and avoid the walls and your own body. Fill every cell to win.

## Play it in your browser

**[deuvarney.github.io/snake_game_python](https://deuvarney.github.io/snake_game_python/)** — nothing to install. It is the same game, built with [pygbag](https://github.com/pygame-web/pygbag) and published by GitHub Actions each time `main` changes. It works with the keyboard, a mouse or a touch screen, and keeps your settings in the browser.

<p align="center">
  <img src="docs/screenshots/playing.png" alt="A green snake winding across a teal board; its body swells where it has eaten, and a red apple waits ahead" width="49%">
  <img src="docs/screenshots/title.png" alt="The title panel: Play, Settings and Scores over the board, with the snake's head below" width="49%">
</p>

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/) (it installs the right Python for you).

```bash
git clone https://github.com/deuvarney/snake_game_python.git
cd snake_game_python
uv run python src/main.py
```

## Controls

- **Mouse or touch**: click a menu row to choose it, and the arrows on a setting to change it. The button at the top right opens the pause menu, and closes menus again.
- **Touch**: swipe to turn (one drag can turn more than once), use the on-screen arrows, or use the virtual joystick; the arrows and the joystick sit in a bottom corner of your choice. Which one is a setting; by default a swipe steers as soon as a touch screen is detected. Held upright, a phone gets a tall board that fills the screen; held sideways, or on a computer, it is the wide board. The board changes shape between games, on the title or when you press Play, never in the middle of one. A swipe that starts outside the board steers too.
- **Arrow keys** or **W A S D** move around the menus, and steer the snake while you play. The turn happens on the snake's next move; up to two quick turns are remembered.
- **Enter** or **Space** chooses the highlighted menu item (Play, Play again, Resume, Settings...)
- **P** or **Esc** pauses and resumes (the game also pauses when you switch away from the window). After choosing Resume the game counts 3, 2, 1 before the snake moves, so you can get your hands ready; Esc during the count goes back to the menu. **Esc** or **Backspace** also leaves the settings.
- **M** mutes and unmutes the sound, on any screen
- **F** goes fullscreen and back in the browser (also a row on More options; not on the desktop or an iPhone)
- **F3** shows or hides the frame rate (fps, how long drawing takes, and how many frames came late) under the board
- **F4** shows or hides the debug overlay, but only when a [developer option](#developer-options) is set

## Settings

Open **Settings** from the title, the pause menu or the game-over panel. Left and right change a value; Enter goes through the choices. Your choices are saved between runs.

| Difficulty | One move every | Moves a second |
| ---------- | -------------- | -------------- |
| Easy       | 350 ms         | 2.9            |
| Regular    | 250 ms         | 4.0            |
| Hard       | 180 ms         | 5.6            |
| Expert     | 125 ms         | 8.0            |

A new difficulty applies from the next game, so changing it from the pause menu never speeds up the snake you are steering. **Speed-up** (off by default) makes the snake faster as your score rises: each point shortens a move by 2% of the difficulty's own, down to 60% of it, which is reached at 20 points (Expert never gets quicker than 75 ms). It, too, starts with the next game. **Sound** and **Volume** (steps of 10) apply at once.

**More options** opens a page with **Keyboard controls** (one extra key for each direction; Enter on a row, then press the key, Esc cancels, Del clears), **Fullscreen** (in a browser), **Extras** (**Experiments**: Auto quality, Fast scaling and a Tilted camera, each off by default; clearing the best scores, which asks twice, and **Variants**: wrap-around walls, obstacles and a timed bonus food, each off by default; a game with a variant is not scored), **Turn click** (the small click that sounds on each turn), **Reduced motion** (no screen shake, no white flash when you die, no flying bits when you eat, die or win, no bobbing apple and no zooming count; the snake and its face still move), **Colour-blind** (a blue snake and an orange apple with a white ring round it, in place of green and red, so the apple is told apart by its outline and not by colour alone) and **Touch controls**, which opens a page of its own: *Controls* chooses how to steer by touch (*Auto*: swipe once a touch screen is detected; *Swipe*; *Buttons*, arrows on the screen; *Joystick*, a virtual stick you hold and push the way you want to go; or *Off*), *Control side* puts the arrows or the joystick at the left or the right, *Control size* is Small, Medium or Large, and *Swipe sensitivity* is how far a finger must move to turn (Low, Medium, High).

**Graphics** is *Low*, *Medium* or *High*, and **Customise graphics** sets smooth edges, body shading, shadow, effects and the face one by one (the page then says *Custom*), and **Board shape**: *Auto* gives a phone held upright the tall board and everything else the wide one, or you can force *Wide* or *Tall* (it takes effect on the title or from the next game, and a Tall board on a computer is a 448 x 770 window, taller than some laptop screens). Lower settings draw less, which helps a slow device or a high-refresh display. **Performance**, a page inside Graphics, has *Frame rate* (*Full* draws on every screen refresh; *Half* or *Third* on every 2nd or 3rd, which keeps the pace even on a 120 Hz or faster screen the game cannot keep up with), *Body smoothness* (how finely the curve of the body is drawn: Fine, Normal or Coarse) and *Show frame rate*.

## Scores

The five best scores are kept for each difficulty, and apart for each difficulty with Speed-up on, because scores at different speeds cannot be compared. When a game ends with a score that makes the table, you are asked for three initials, set with the arrow keys like an old arcade machine (the last ones you used are already there, and Enter saves them). Skip leaves the score out. **Scores**, on the title and the game-over panel, shows the tables; the game-over panel also says whether you set a new best. They are kept in a file next to your settings, or in the browser's local storage, and are not shared.

## Rules

- The snake glides one cell every move; how long a move takes depends on the difficulty.
- It cannot turn straight back on itself.
- Eating food scores a point. You can see the meal travel down the snake's body, and the snake grows by one cell when it reaches the tail.
- Hitting a wall or the snake's own body ends the game. The cell the tail is leaving is safe to enter.
- Filling the board wins the game: the game is won when the snake, once it has digested everything it has eaten, would cover every cell.
- The tail narrows to a point over its last cell or so; that is only how it looks.

## How it works

```mermaid
flowchart LR
    Input[keys, mouse, touch] --> App
    App -->|steer, step| Game[game.py: the rules]
    Game -->|snake, meals, status| Render[render.py]
    App -->|panel and rows| Menu[menu.py]
    Menu --> UI[ui.py]
    Render --> Motion[motion.py, face.py, particles.py]
    Render --> UI
    Render --> Window[(the window or canvas)]
    Game -->|events| App
    App --> Audio[audio.py] --> Synth[synth.py: sounds made from maths]
    App <--> Settings[settings.py] <--> Storage[storage.py: a file, or the browser's local storage]
    App <--> Scores[scores.py: the best scores] <--> Storage
```

`App` runs a fixed-timestep loop: the rules move the snake once per move interval, while drawing happens every frame and is told how far through the move it is, so the snake glides between cells. The rules, the movement maths, the face, the particles, the sounds, the settings and the menus' content are plain Python with no pygame in them and are unit-tested on their own; pygame is kept to the app loop, the renderer, the sprites, the menu drawing and the audio player.

## Why it is built this way

- **Rules apart from drawing.** `game.py` knows nothing about pixels, sound or timing, so the whole game can be tested without a window, and a test checks that those modules import without pygame.
- **A fixed timestep, with no pygame timers.** Rules tick on a clock of their own and the frame rate only affects smoothness. It is also what lets the same loop run in the browser, where pygbag has no `set_timer`.
- **Eating is slow on purpose.** A meal travels down the body and the snake grows when it reaches the tail, so the swelling you see is a rule, not decoration. It changes how a tight spot plays: the tail does not move while it holds a meal.
- **Sounds made from maths.** Nothing to bundle or license, and it works the same everywhere; each sound fades in and out, because a sound that starts away from zero clicks.
- **Measured, not guessed.** Drawing cost grows with the snake's length, and the desktop hides costs that the browser shows. The numbers behind the choices are in [AGENTS.md](AGENTS.md), and the frame-rate readout (`F3`) is there to check a real device.

## Development

```bash
uv run pytest                 # tests (headless; no window opens)
uv run ruff check .           # lint
uv run ruff format .          # format
uv run ty check               # types
uv run python tools/make_screenshots.py   # redraw docs/screenshots and web/preview.png
uv run pytest tests/test_snapshots.py --update-snapshots   # redraw tests/snapshots after a look you meant to change
```

### Developer options

Options for looking at things that would otherwise take ten minutes of play. None changes how the game is played when it is not given.

```bash
uv run python src/main.py --seed 1 --length 30 --food 11,8 --slow 3 --debug
```

In the browser they go in the address: `?seed=1&length=30&food=11,8&slow=3&debug=1`.

| Option | What it does |
| ------ | ------------ |
| `--seed N` | every game has the same food (and the same flying bits), including each Play again |
| `--length N` | start with a snake this long, laid across the board (at most one cell short of full, so a win is a few moves away) |
| `--food C,R` | the first food is in this column and row, if the cell is free |
| `--slow X` | time runs X times slower: the rules, the gliding and the effects |
| `--debug` | start with the overlay on: the grid, a number on each of the snake's cells, the path its body is drawn along, the food, and the move interval, status, length and meals. F4 turns it on and off |

### The web version

```bash
uv run --group web python tools/build_web.py       # builds into src/build/web
uv run --group web python -m http.server -d src/build/web   # then open http://localhost:8000
uv run --group web playwright install chromium     # once, for the browser test
uv run --group web pytest -m web                   # builds it and plays it in a headless browser
```

The first load fetches pygbag's runtime from its CDN, so the browser needs a network connection. Publishing is the `pages` workflow, which runs on every change to `main` (and by hand from the Actions tab). One-time setup in the repository: **Settings → Pages → Source: GitHub Actions**.

The web version is also an installable app and works offline. In Chrome, Edge or Safari on a phone or computer, use the browser's *Install* or *Add to Home Screen*; it then opens in its own window, with its own icon. After the first load the game, and pygbag's runtime (about 23 MB, kept by the service worker `web/sw.js`), are stored on the device, so it starts with no network. Online, you always get the newest version; offline, the last one you had.

Code lives in `src/snake/`; see [AGENTS.md](AGENTS.md) for the layout and conventions, and [docs/ROADMAP.md](docs/ROADMAP.md) for what is planned.

## Contributing

Ideas and bug reports are welcome: open an issue or a pull request. CI runs Ruff, the type checker ([ty](https://docs.astral.sh/ty/)), the tests and a browser smoke test on every pull request.

## Licence

The code is released under the [MIT licence](LICENSE). The bundled fonts, Lilita One and Varela Round, keep their own SIL Open Font Licence 1.1 files in [`src/snake/assets/fonts/`](src/snake/assets/fonts/).
