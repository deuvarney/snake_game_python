"""Pixel geometry of the board. Plain tuples; no pygame."""

Point = tuple[int, int]
Rect = tuple[int, int, int, int]  # left, top, width, height


def grid_lines(size: tuple[int, int], line_width: int, cell_size: int) -> list[tuple[Point, Point]]:
    """Return the (start, end) points of every vertical and horizontal grid line."""
    width, height = size
    step = cell_size + line_width
    lines = [((x, 0), (x, height)) for x in range(cell_size, width, step)]
    lines += [((0, y), (width, y)) for y in range(cell_size, height, step)]
    return lines


def _spans(length: int, line_width: int, cell_size: int) -> list[tuple[int, int]]:
    """Return (start, width) for each cell along an axis of the given length.

    Cells are cell_size - 1 wide and line_width + 1 apart from the next one. The
    last cell is cut short to end on the final pixel, so it can be narrower.
    """
    spans = []
    start = 0
    while start < length:
        end = start + cell_size
        if end > length:
            end = length - 1
        if end >= length:
            break
        spans.append((start, end - 1 - start))
        start += cell_size + line_width
    return spans


def cell_rects(size: tuple[int, int], line_width: int, cell_size: int) -> list[list[Rect]]:
    """Return the pixel rect of each cell, as rows of columns: rects[y][x]."""
    width, height = size
    columns = _spans(width, line_width, cell_size)
    rows = _spans(height, line_width, cell_size)
    return [[(left, top, w, h) for left, w in columns] for top, h in rows]
