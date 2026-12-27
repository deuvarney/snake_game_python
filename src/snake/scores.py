"""The best scores, kept per difficulty. No pygame.

Scores made at different speeds cannot be compared, so each difficulty has its own table (and
each with Speed-up on, which changes the pace). A table holds the best few, with the initials and
the date. Saved as JSON through the same stores as the settings, loaded tolerantly: damaged data
means an empty table, never a crash.
"""

import json
import re
from dataclasses import dataclass

VERSION = 1
TABLE_SIZE = 5  # scores kept for each board
INITIALS_LENGTH = 3
DEFAULT_INITIALS = "AAA"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_SCORE = 10_000  # nothing a board can hold comes near this; a bigger number is damaged data


@dataclass(frozen=True)
class Entry:
    score: int
    initials: str
    date: str  # "2026-12-27"


def board_key(difficulty_key: str, speed_up: bool) -> str:
    """Which table a game belongs to: its difficulty, and whether the speed rose as it went."""
    return difficulty_key + ("+" if speed_up else "")


def clean_initials(text: object) -> str:
    """Three capital letters, or the default if it is not that."""
    if isinstance(text, str) and len(text) == INITIALS_LENGTH and all(ch in LETTERS for ch in text):
        return text
    return DEFAULT_INITIALS


class Scores:
    """Every board's table, best first. Ties keep the earlier score above the later one."""

    def __init__(self, tables: dict[str, list[Entry]] | None = None):
        self.tables: dict[str, list[Entry]] = tables or {}

    def table(self, key: str) -> list[Entry]:
        return list(self.tables.get(key, []))

    def best(self, key: str) -> int:
        table = self.tables.get(key)
        return table[0].score if table else 0

    def qualifies(self, key: str, score: int) -> bool:
        """Whether this score would get into the table: more than nothing, and either there is a
        free place or it beats the lowest score there."""
        if score <= 0:
            return False
        table = self.tables.get(key, [])
        return len(table) < TABLE_SIZE or score > table[-1].score

    def add(self, key: str, score: int, initials: str, date: str) -> int | None:
        """Put a score in its table. Returns its place (0 for the best), or None if it did not
        get in."""
        if not self.qualifies(key, score):
            return None
        table = self.tables.setdefault(key, [])
        place = sum(1 for entry in table if entry.score >= score)  # after equal scores
        table.insert(place, Entry(score, clean_initials(initials), date))
        del table[TABLE_SIZE:]
        return place

    def clear(self) -> None:
        """Forget every score on every board."""
        self.tables.clear()

    def is_empty(self) -> bool:
        return not any(self.tables.values())

    def to_dict(self) -> dict:
        return {
            "version": VERSION,
            "tables": {
                key: [{"score": e.score, "initials": e.initials, "date": e.date} for e in table]
                for key, table in self.tables.items()
                if table
            },
        }

    @classmethod
    def from_dict(cls, data: object) -> "Scores":
        """Read tables from saved data, dropping anything that is not a proper entry."""
        scores = cls()
        tables = data.get("tables") if isinstance(data, dict) else None
        if not isinstance(tables, dict):
            return scores
        for key, rows in tables.items():
            if not isinstance(key, str) or not isinstance(rows, list):
                continue
            entries = [e for e in map(_entry, rows) if e is not None]
            entries.sort(key=lambda e: -e.score)  # a hand-edited file may be out of order
            if entries:
                scores.tables[key] = entries[:TABLE_SIZE]
        return scores


def _entry(row: object) -> Entry | None:
    if not isinstance(row, dict):
        return None
    score, date = row.get("score"), row.get("date")
    if not isinstance(score, int) or isinstance(score, bool) or not 0 < score <= MAX_SCORE:
        return None
    return Entry(
        score,
        clean_initials(row.get("initials")),
        date if isinstance(date, str) and _DATE.match(date) else "",
    )


def load_scores(store) -> Scores:
    """Scores from a store, or empty ones if there is none or what it holds is damaged."""
    if store is None:
        return Scores()
    try:
        return Scores.from_dict(json.loads(store.read() or ""))
    except ValueError:
        return Scores()


def save_scores(scores: Scores, store) -> None:
    """Save to the store. A store that cannot be written to raises OSError."""
    if store is not None:
        store.write(json.dumps(scores.to_dict()))
