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

- **Arrow keys** move around the menus, and steer the snake while you play. The turn happens on the snake's next move; up to two quick turns are remembered.
- **Enter** or **Space** chooses the highlighted menu item (Play, Play again, Resume, Settings...)
- **P** or **Esc** pauses and resumes (the game also pauses when you switch away from the window). **Esc** or **Backspace** also leaves the settings.
- **M** mutes and unmutes the sound, on any screen

## Settings

Open **Settings** from the title, the pause menu or the game-over panel. Left and right change a value; Enter goes through the choices. Your choices are saved between runs.

| Difficulty | One move every | Moves a second |
| ---------- | -------------- | -------------- |
| Easy       | 350 ms         | 2.9            |
| Regular    | 250 ms         | 4.0            |
| Hard       | 180 ms         | 5.6            |
| Expert     | 125 ms         | 8.0            |

A new difficulty applies from the next game, so changing it from the pause menu never speeds up the snake you are steering. **Sound** and **Volume** (steps of 10) apply at once.

## Rules

- The snake glides one cell every move; how long a move takes depends on the difficulty.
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
