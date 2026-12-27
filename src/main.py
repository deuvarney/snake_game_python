"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio
import sys

import pygame  # noqa: F401  (pygbag reads this to decide what to load)

from snake import dev
from snake.app import main


async def start() -> None:
    if sys.platform != "emscripten":
        await main(dev=dev.parse_args(sys.argv[1:]))
        return

    # In the browser the page shows a loading screen until the first frame is drawn.
    import platform
    import traceback

    window = platform.window
    window.console.log("game: started")
    try:
        # Developer options come from the address: ?seed=1&length=30&food=3,4&slow=4&debug=1
        options = dev.parse_query(str(window.location.search))
        await main(on_first_frame=lambda: window.hide_splash(), dev=options)
    except Exception:
        window.console.error(traceback.format_exc())  # the smoke test reads the console
        window.splash_error("Something went wrong. Please reload the page.")
        raise


if __name__ == "__main__":
    asyncio.run(start())
