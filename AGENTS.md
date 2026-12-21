# Snake game

A pygame-ce Snake game. Python 3.12+ (developed on 3.14), managed with uv.

## Commands

```bash
uv run python src/main.py      # play
uv run pytest                  # tests, headless (dummy SDL drivers)
uv run ruff check .            # lint
uv run ruff format .           # format
uv add <package>               # add a dependency; commit uv.lock
```

CI (`.github/workflows/test.yml`) runs `ruff check`, `ruff format --check` and `pytest` with `--locked`.

## Layout

```
src/main.py            entry point only
src/snake/game.py      rules: Grid, Game, Direction, Status. Must not import pygame.
src/snake/layout.py    pixel geometry of the board (plain tuples). Must not import pygame.
src/snake/motion.py    smooth movement between cells: path, corner rounding, resampling. No pygame.
src/snake/render.py    drawing
src/snake/app.py       window, input handling, main loop, fixed-timestep clock
src/snake/constants.py tuning values: sizes, timing, colours, text positions
tests/                 conftest.py selects the dummy SDL drivers before pygame loads
docs/ROADMAP.md        what is built and what is planned
```

## Things to know

- Positions are `(column, row)` tuples. `layout.cell_rects(...)[row][column]` gives the pixel rect.
- Rules tick on a fixed timestep: `App.update(dt)` makes a move each time `MOVE_INTERVAL_MS` has passed, and drawing happens every frame with `progress` (0 to 1) through the current move. There are no pygame timers.
- `Game.steer()` only queues a turn (two at most); `Game.step()` makes it. Turns straight back are ignored unless the snake is one cell. Nothing moves the snake except `step()`.
- `Game` keeps `previous_snake` and `grew` from the last move so the renderer can slide between the two states (`motion.snake_path`). Anything new that changes the snake must keep these right.
- Motion and animation maths goes in pure modules with unit tests; `render.py` only draws what they return.
- The last grid column and row are narrower than the rest (44 and 46 px against 49). `layout.py` reproduces the original grid exactly.
- The fixed-timestep loop avoids `pygame.time.set_timer`, which pygbag lacks, so it suits a future web build.
- A test checks that `snake.game` and `snake.layout` import without pygame. Keep it that way.

## Conventions

- Rules go in `game.py` with a test; no drawing or timing there. Randomness comes from the injected `random.Random`.
- Tuning values go in `constants.py`, not inline.
- A bug fix comes with a test that failed before it.
- Format with Ruff, in its own commit when it touches many lines.
