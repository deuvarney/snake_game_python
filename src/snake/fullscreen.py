"""Fullscreen, in a browser. Asks the page, which does it (web/page.tmpl); no pygame.

The Fullscreen API needs a user gesture, and the browser counts a click or a key press as one
for a few seconds, so asking from the game's next frame is soon enough. Nothing here does
anything on the desktop, where there is no page to ask.
"""

from typing import Any


def available(window: Any) -> bool:
    """Whether the page can go fullscreen: it is a browser and the browser allows it (an iPhone
    does not, for anything but video)."""
    try:
        return bool(window.document.fullscreenEnabled)
    except Exception:
        return False


def active(window: Any) -> bool:
    """Whether the page is fullscreen now."""
    try:
        return window.document.fullscreenElement is not None
    except Exception:
        return False


def toggle(window: Any) -> bool:
    """Ask the page to enter or leave fullscreen. False if it cannot be asked."""
    if not available(window):
        return False
    try:
        window.toggle_fullscreen()
    except Exception:
        return False
    return True
