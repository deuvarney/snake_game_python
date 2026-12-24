"""Where small bits of saved data live: a file on the desktop, the browser's local storage on
the web. No pygame. A store is anything with `read() -> str | None` and `write(text)`."""

import os
import sys
from pathlib import Path


class FileStore:
    """A text file. Writes go to a temporary file that is then renamed, so a crash can't leave
    half a file behind."""

    def __init__(self, path: Path | str):
        self.path = Path(path)

    def read(self) -> str | None:
        try:
            return self.path.read_text(encoding="utf-8")
        except (OSError, ValueError):
            return None  # not there yet, or not text

    def write(self, text: str) -> None:
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, self.path)


class BrowserStore:
    """One key in the browser's local storage (kept per site, between visits)."""

    def __init__(self, key: str):
        self.key = key

    def read(self) -> str | None:
        import platform  # the browser's module in pygbag

        try:
            value = platform.window.localStorage.getItem(self.key)  # ty: ignore[missing-attribute]
        except Exception:  # storage can be switched off, and then JavaScript throws
            return None
        return None if value is None else str(value)

    def write(self, text: str) -> None:
        import platform

        try:
            platform.window.localStorage.setItem(self.key, text)  # ty: ignore[missing-attribute]
        except Exception as error:  # full or switched off: say so the way the app expects
            raise OSError(str(error)) from error


class MemoryStore:
    """Keeps the text for as long as the program runs. For tests, and a last resort."""

    def __init__(self, text: str | None = None):
        self.text = text

    def read(self) -> str | None:
        return self.text

    def write(self, text: str) -> None:
        self.text = text


def in_browser() -> bool:
    return sys.platform == "emscripten"
