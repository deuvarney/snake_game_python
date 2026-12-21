"""Entry point, for the desktop and for pygbag in the browser."""

import asyncio

import pygame  # noqa: F401  (pygbag reads this to decide what to load)

from snake.app import main

if __name__ == "__main__":
    asyncio.run(main())
