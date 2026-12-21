# Snake Game in Python

A classic Snake game built with [pygame-ce](https://pyga.me/). Steer the snake around a grid, eat the food to grow, and avoid the walls and your own body. Fill every cell to win.

## Run it

You need [uv](https://docs.astral.sh/uv/) (it installs the right Python for you).

```bash
git clone https://github.com/deuvarney/snake_game_python.git
cd snake_game_python
uv run python src/main.py
```

## Controls

- **Enter**: start a new game (from the title screen or after winning or losing)
- **P** or **Esc**: pause and resume (the game also pauses when you switch away from the window)
- **M**: mute and unmute the sound
- **Arrow keys**: steer. The turn happens on the snake's next move; up to two quick turns are remembered.

## Rules

- The snake glides one cell every quarter of a second.
- It cannot turn straight back on itself.
- Eating food scores a point. You can see the meal travel down the snake's body, and the snake grows by one cell when it reaches the tail.
- Hitting a wall or the snake's own body ends the game. The cell the tail is leaving is safe to enter.
- Filling the board wins the game: the game is won when the snake, once it has digested everything it has eaten, would cover every cell.

## Development

```bash
uv run pytest                 # tests (headless; no window opens)
uv run ruff check .           # lint
uv run ruff format .          # format
```

Code lives in `src/snake/`; see [AGENTS.md](AGENTS.md) for the layout and conventions, and [docs/ROADMAP.md](docs/ROADMAP.md) for what is planned.

## Contributing

Ideas and bug reports are welcome: open an issue or a pull request. CI runs the tests and Ruff on every pull request.
