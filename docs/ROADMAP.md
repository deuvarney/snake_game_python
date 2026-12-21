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

## Animation and look (planned, in this order)

Each step is its own pull request. They build on `motion.py` and the `progress` value.

7. **Triangular tail.** Small to medium. The tail ends in a rounded point now; taper it towards a triangle, so the end of the snake reads clearly. It touches the body width in `motion` (a width profile along the path, which `bulge_scales` already gives the head and the meals) and the tail drawing, plus a test that the width reaches a minimum at the last cell. Check it on corners, where a pointed end can fold over itself.
8. **Adaptive detail by CPU speed.** Medium. Measure the time each frame takes (drawing only, averaged over about a second) and move between quality tiers: for example 2x supersampling, then 1x; fewer particles; the soft shadow replaced by a simple one. Step down quickly and up slowly, with a gap between the two thresholds so it does not flicker, and an option in Settings to fix the tier. Frames cost about 0.5 to 2 ms on a desktop now, so this is not needed there. It matters for a web build, where the same drawing is several times slower, and I would tune the thresholds on real hardware then rather than guess. The rules and the fixed timestep must not change with the tier. Only drawing and effects do.
9. **Music.** Small to medium. There is no music yet. It would be synthesised or composed in code too (a short looping tune on a few voices), with its own mute. Left out of step 5 because a tune that is pleasant to hear for ten minutes is a design job, and I cannot listen to it.
10. **Isometric camera (optional).** Large. A `to_screen(x, y, z)` projection with a diamond board and depth-sorted drawing. The rules do not care about the camera. Only if the shaded top-down look is not enough; real 3D (OpenGL or an engine) would be a rewrite of the rendering and would make a web build much harder.

## Planned: process

1. **Require the CI checks on `main`** (repository settings). Small. Keeps broken changes from merging.
2. **Add a licence.** Small. A public repo with no licence is "all rights reserved", so nobody can reuse it.
3. **Developer mode**: a `--seed N` option, a way to start with a long snake or food at a chosen cell, and a slow-motion and debug overlay for tuning animation. Small. Makes win-condition and animation checks possible without playing for ten minutes.
4. **Frame snapshots.** Small. Render a few frames offscreen and compare them, with a tolerance, against stored images, so a visual change shows up in review.
5. **Type checking** (`ty` or `pyright`) in CI. Small. The rules and motion modules are already typed.

## Planned: mechanics

Each of these changes how the game plays, so none is built until chosen.

1. **Leaderboard.** Medium. The game-over panel and settings now exist, so this is a new page. Keep the best few scores per difficulty (they are not comparable between speeds) with a date, in a JSON file beside `settings.json`, written the same safe way. Ask for initials or use a name from settings. A pure `scores.py` with tests, like `settings.py`. Online scores need a server, so that is a separate decision.
2. **Speed that rises with score.** Small. Each difficulty has a base move interval, so this is a function of score on top of it.
3. **Variants.** Medium. Wrap-around walls, bonus food that times out, obstacles and levels.
4. **Accessibility.** Small. A reduced-motion option, a colour-blind-safe palette, key rebinding, and a resizable window that scales a fixed logical surface.

## Planned: platform

- **Web build** (pygbag, browser smoke test, GitHub Pages). Large. Needs an async main loop and a browser test; the fixed-timestep loop already avoids `set_timer`. Pre-render sprites rather than scaling every frame, because that is slow in the browser. Only if you want people to play without installing anything.
