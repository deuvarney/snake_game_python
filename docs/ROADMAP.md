# Roadmap

Size is a rough effort: small (an hour), medium (an afternoon), large (days).

## Built

- uv project with `pygame-ce`, lock file and `.python-version` (Python 3.14, supports 3.12+)
- Headless tests of the rules and of the main loop driven by scripted events
- CI: Ruff lint and format check, and tests, on pull requests
- Ruff configuration, with the formatting commit listed in `.git-blame-ignore-revs`
- Restructure into `src/snake/`, rules separate from pygame
- Dependabot for uv and GitHub Actions
- Fixes: input dropped by a second event loop; moving into the tail's cell counted as a collision
- README, `AGENTS.md`, `CLAUDE.md`

### Animation step 1: smooth movement (branch `feature/smooth-movement`)

- Fixed-timestep loop replaces `pygame.time.set_timer`; drawing runs every frame with `progress` through the current move
- Turns are queued (two at most) and made on the next move, replacing "a key press steps the snake at once"
- Reversing straight onto yourself is ignored (not for a one-cell snake)
- The snake is drawn as a rounded path that slides between cells, not as squares; `motion.py` holds the maths
- **Pace changed:** one move every 250 ms, down from 500 ms. With turns waiting for the next move, 500 ms would make the controls feel laggy. It is `MOVE_INTERVAL_MS` in `constants.py`; tune it by feel.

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

## Animation and look (planned, in this order)

Each step is its own pull request. They build on `motion.py` and the `progress` value.

5. **Music.** Small to medium. There is no music yet. It would be synthesised or composed in code too (a short looping tune on a few voices), with its own mute. Left out of step 5 because a tune that is pleasant to hear for ten minutes is a design job, and I cannot listen to it.
6. **Isometric camera (optional).** Large. A `to_screen(x, y, z)` projection with a diamond board and depth-sorted drawing. The rules do not care about the camera. Only if the shaded top-down look is not enough; real 3D (OpenGL or an engine) would be a rewrite of the rendering and would make a web build much harder.

## Planned: process

1. **Require the CI checks on `main`** (repository settings). Small. Keeps broken changes from merging.
2. **Add a licence.** Small. A public repo with no licence is "all rights reserved", so nobody can reuse it.
3. **Developer mode**: a `--seed N` option, a way to start with a long snake or food at a chosen cell, and a slow-motion and debug overlay for tuning animation. Small. Makes win-condition and animation checks possible without playing for ten minutes.
4. **Frame snapshots.** Small. Render a few frames offscreen and compare them, with a tolerance, against stored images, so a visual change shows up in review.
5. **Type checking** (`ty` or `pyright`) in CI. Small. The rules and motion modules are already typed.

## Planned: mechanics

Each of these changes how the game plays, so none is built until chosen.

1. **Restart prompt and high score.** Medium. After a loss the lose message and "Press [Enter]" show together; make a proper game-over state and keep the best score, saved to a file.
2. **Speed that rises with score.** Small. The move interval is a constant, so it only needs a function of score.
3. **Variants.** Medium. Wrap-around walls, bonus food that times out, obstacles and levels.
4. **Accessibility.** Small. A reduced-motion option, a colour-blind-safe palette, key rebinding, and a resizable window that scales a fixed logical surface.

## Planned: platform

- **Web build** (pygbag, browser smoke test, GitHub Pages). Large. Needs an async main loop and a browser test; the fixed-timestep loop already avoids `set_timer`. Pre-render sprites rather than scaling every frame, because that is slow in the browser. Only if you want people to play without installing anything.
