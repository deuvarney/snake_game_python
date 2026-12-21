"""Pixel geometry of the board. Plain tuples; no pygame."""

Point = tuple[int, int]
Rect = tuple[int, int, int, int]  # left, top, width, height


def cell_rects(
    columns: int, rows: int, cell_size: int, gap: int, origin: Point = (0, 0)
) -> list[list[Rect]]:
    """Return the pixel rect of each cell, as rows of columns: rects[y][x].

    Cells are cell_size squares with gap pixels between them; origin is the
    top-left corner of the first cell.
    """
    ox, oy = origin
    step = cell_size + gap
    return [
        [(ox + x * step, oy + y * step, cell_size, cell_size) for x in range(columns)]
        for y in range(rows)
    ]
