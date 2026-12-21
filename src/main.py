"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio
import sys

import pygame  # noqa: F401  (pygbag reads this to decide what to load)

from snake.app import main


async def start() -> None:
    if sys.platform != "emscripten":
        await main()
        return

    # In the browser the page shows a loading screen until the first frame is drawn.
    import platform
    import traceback

    window = platform.window
    window.console.log("game: started")
    try:
        await main(on_first_frame=lambda: window.hide_splash())
    except Exception:
        window.console.error(traceback.format_exc())  # the smoke test reads the console
        window.splash_error("Something went wrong. Please reload the page.")
        raise


if __name__ == "__main__":
    asyncio.run(start())
