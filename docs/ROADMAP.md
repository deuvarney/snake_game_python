# Roadmap

Size is a rough effort: small (an hour), medium (an afternoon), large (days). Items are ordered by value.

## Built

- uv project with `pygame-ce`, lock file and `.python-version` (Python 3.14, supports 3.12+)
- Headless tests of the rules and of the main loop driven by scripted events
- CI: Ruff lint and format check, and tests, on pull requests
- Ruff configuration, with the formatting commit listed in `.git-blame-ignore-revs`
- Restructure into `src/snake/`, rules separate from pygame
- Dependabot for uv and GitHub Actions
- Fixes: input dropped by a second event loop; moving into the tail's cell counted as a collision
- README, `AGENTS.md`, `CLAUDE.md`

## Planned: process

1. **Require the CI checks on `main`** (repository settings). Small. Keeps broken changes from merging.
2. **Add a licence.** Small. A public repo with no licence is "all rights reserved", so nobody can reuse it.
3. **Developer mode**: a `--seed N` option and a way to start with a long snake or food at a chosen cell. Small. Makes win-condition and late-game playtests possible without playing for ten minutes.
4. **Type checking** (`ty` or `pyright`) in CI. Small. The rules module is already typed.

## Planned: mechanics

Each of these changes how the game plays, so none is built until chosen.

1. **Ignore 180-degree reversals.** Small. Today, with a snake of three or more cells, pressing the opposite direction is an instant loss, which feels like a bug to most players. (With two cells it is now a legal move into the tail's cell.)
2. **Stop arrow keys from speeding the snake up.** Small. Each key press currently steps the snake and resets the timer, so mashing a key moves it faster than the half-second pace. Queue the turn for the next tick instead, which also allows buffering two quick turns.
3. **Even grid.** Small. The last column and row are narrower than the others. Pick cell and window sizes that divide evenly.
4. **Restart prompt and high score.** Medium. After a loss the screen still says "Press [Enter] to start" under the lose message; show a proper game-over state and keep the best score, saved to a file.
5. **Speed that rises with score.** Small. The half-second tick is a constant, so it only needs a function of score.
6. **Colours.** Small. The head is darker than the body and the food is an unexplained blue; use a clearer palette.
7. **Wrap-around walls option.** Medium. A variant where leaving one edge re-enters from the opposite one.

## Planned: platform

- **Web build** (pygbag, browser smoke test, GitHub Pages). Large. Needs an async main loop, a frame-based timer instead of `set_timer`, and a browser test. Only if you want people to play without installing anything.
