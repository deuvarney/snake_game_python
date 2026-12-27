"""Smooth snake motion between whole-cell moves. Plain maths; no pygame.

Coordinates here are in cells, with a cell's centre at (column + 0.5, row + 0.5).
"""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Sequence

from snake.game import Position

Point = tuple[float, float]


def _centre(position: Position) -> Point:
    x, y = position
    return (x + 0.5, y + 0.5)


def _lerp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def snake_path(
    previous: Sequence[Position],
    current: Sequence[Position],
    progress: float,
    grew: bool,
) -> list[Point]:
    """The snake's centre line, head first, part-way through a move.

    previous and current are the snake before and after the move. progress runs from
    0 (the head is still at its old cell) to 1 (the head has arrived). The head slides
    into its new cell. The tail slides forward too, unless the snake grew, in which
    case it stays put and the snake gets longer.
    """
    progress = min(max(progress, 0.0), 1.0)
    points = [_centre(current[0]), *(_centre(p) for p in previous)]
    head = _lerp(points[1], points[0], progress)
    tail = points[-1] if grew else _lerp(points[-1], points[-2], progress)
    points[0] = head
    points[-1] = tail
    # At the ends of a move the head or tail sits exactly on its neighbour; drop the repeat.
    return [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]


def smooth(points: Sequence[Point], rounds: int = 2) -> list[Point]:
    """Round off the corners of a path by cutting them (Chaikin's algorithm).

    The first and last points stay where they are.
    """
    result = list(points)
    for _ in range(rounds):
        if len(result) < 3:
            break
        cut = [result[0]]
        for a, b in zip(result, result[1:], strict=False):
            cut.append(_lerp(a, b, 0.25))
            cut.append(_lerp(a, b, 0.75))
        cut.append(result[-1])
        result = cut
    return result


def resample(points: Sequence[Point], spacing: float) -> list[Point]:
    """Points along the path, `spacing` apart, including both ends."""
    out = [points[0]]
    carried = 0.0  # distance covered since the last emitted point
    for a, b in zip(points, points[1:], strict=False):
        ax, ay = a
        dx, dy = b[0] - ax, b[1] - ay
        length = (dx * dx + dy * dy) ** 0.5
        if length == 0:
            continue
        travelled = spacing - carried
        while travelled <= length:
            t = travelled / length
            out.append((ax + dx * t, ay + dy * t))
            travelled += spacing
        carried = length - (travelled - spacing)
    if out[-1] != points[-1]:
        out.append(points[-1])
    return out


def mark_distances(spacing: float, length: float, start: float = 1.0) -> list[float]:
    """Distances from the head at which markings on the snake's back lie, nearest first.

    The snake moves along its own path, so a marking fixed to its body stays the same
    distance behind the head: it rides along with the snake, round corners and all.
    start keeps the first one clear of the head; those too near the tail tip are left out.
    """
    count = max(0, math.floor((length - 0.2 - start) / spacing) + 1)
    return [start + k * spacing for k in range(count)]


def points_at(points: Sequence[Point], distances: Sequence[float]) -> list[Point]:
    """The points lying the given distances along the path. Distances must be ascending."""
    out: list[Point] = []
    wanted = iter(distances)
    target = next(wanted, None)
    walked = 0.0
    for a, b in zip(points, points[1:], strict=False):
        length = math.dist(a, b)
        while target is not None and target <= walked + length:
            out.append(_lerp(a, b, (target - walked) / length) if length else a)
            target = next(wanted, None)
        walked += length
    return out


def heading(path: Sequence[Point], fallback: Point, look_back: float = 0.45) -> Point:
    """The unit vector the head points along, taken from the path just behind it.

    Looking back a little way along the smoothed path makes the heading turn gradually
    as the head goes round a corner. fallback is used if the path has no length.
    """
    behind = points_at(path, [look_back])
    if not behind:  # the path is shorter than look_back; use its far end
        behind = [path[-1]]
    dx, dy = path[0][0] - behind[0][0], path[0][1] - behind[0][1]
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > 1e-9 else fallback


def arc_lengths(points: Sequence[Point]) -> list[float]:
    """The distance along the path to each point, starting at 0."""
    out = [0.0]
    for a, b in zip(points, points[1:], strict=False):
        out.append(out[-1] + math.dist(a, b))
    return out


# Beyond this many widths from a meal its swelling is under a billionth, so it is not worked out.
_BULGE_REACH = 4.5


def bulge_scales(
    distances: Sequence[float],
    meals: Sequence[float],
    length: float,
    size: float = 0.38,
    width: float = 0.5,
) -> list[float]:
    """How much wider the body is at each distance from the head, as a multiplier.

    Each meal (given as its distance from the head) swells the body round it, in a smooth
    bump. The swelling grows out of the head and shrinks away into the tail, so it never
    pops in or out. Overlapping swellings don't add up; the biggest wins. distances must
    be ascending, as they are along a path, so each meal need only look at the points near it.
    """
    fade_in, fade_out = 0.8, 1.0
    swells = [0.0] * len(distances)
    reach = _BULGE_REACH * width
    for meal in meals:
        strength = min(max(meal / fade_in, 0.0), 1.0) * min(
            max((length - meal) / fade_out, 0.0), 1.0
        )
        if strength <= 0:
            continue
        for i in range(bisect_left(distances, meal - reach), bisect_right(distances, meal + reach)):
            swell = strength * math.exp(-(((distances[i] - meal) / width) ** 2))
            if swell > swells[i]:
                swells[i] = swell
    return [1 + size * swell for swell in swells]


def tail_scale(distance: float, length: float, taper: float = 1.6, tip: float = 0.1) -> float:
    """How wide the body is at this distance from the head, as a multiplier, so it narrows to a
    point at the tail: 1 until `taper` before the end of the path, then falling in a straight line
    (a cone, which draws as a triangle) to `tip` at the very end. Measured from the tail, so a
    path that is shorter than the taper (a snake of one cell, mid-move) is not full width."""
    behind = min(max((length - distance) / taper, 0.0), 1.0) if taper > 0 else 1.0
    return tip + (1 - tip) * behind


def tail_scales(
    distances: Sequence[float], length: float, taper: float = 1.6, tip: float = 0.1
) -> list[float]:
    """tail_scale at each of the ascending distances. Only the points in the taper are worked
    out, since this runs every frame and the rest are 1."""
    scales = [1.0] * len(distances)
    for i in range(bisect_left(distances, length - taper), len(distances)):
        scales[i] = tail_scale(distances[i], length, taper, tip)
    return scales


def stride_indices(count: int, step: int) -> list[int]:
    """Indices 0, step, 2 * step ... of a list of `count`, and always the last one.

    For drawing only every few of a path's densely spaced points where an edge is soft or
    smooth enough not to need them all, without shortening the path at the far end.
    """
    if count <= 0:
        return []
    indices = list(range(0, count, max(1, step)))
    if indices[-1] != count - 1:
        indices.append(count - 1)
    return indices


def trim_path(points: Sequence[Point], keep: float) -> list[Point]:
    """The first `keep` of the path's length, counted from its start (the head)."""
    if keep >= sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False)):
        return list(points)
    out = [points[0]]
    walked = 0.0
    for a, b in zip(points, points[1:], strict=False):
        length = math.dist(a, b)
        if walked + length >= keep:
            out.append(_lerp(a, b, (keep - walked) / length) if length else a)
            return out
        out.append(b)
        walked += length
    return out


# --- a board whose walls are doors ------------------------------------------------------------
#
# With wrap-around walls the snake's cells jump from one edge to the other. To slide and smooth it
# like any snake it is first laid out in one unbroken run (a cell that wrapped is put where it
# would be, off the board, if the board went on), moved and smoothed there, and only the finished
# points are folded back onto the board for drawing.


def near(value: float, reference: float, size: int) -> float:
    """value moved by whole boards (size) to be as close to reference as it can be."""
    return value - size * round((value - reference) / size)


def unwrap(cells: Sequence[Position], columns: int, rows: int) -> list[Position]:
    """A snake's cells as one unbroken run, starting where its head is: each cell is put next to
    the one before, off the board if it has to be."""
    run: list[Position] = []
    for x, y in cells:
        if run:
            x, y = int(near(x, run[-1][0], columns)), int(near(y, run[-1][1], rows))
        run.append((x, y))
    return run


def unwrap_move(
    previous: Sequence[Position], current: Sequence[Position], columns: int, rows: int
) -> tuple[list[Position], list[Position]]:
    """The snake before and after a move in the same unbroken frame. Only the new head matters
    of the snake after (snake_path takes just that), and it is put next to the old head."""
    before = unwrap(previous, columns, rows)
    head = (
        int(near(current[0][0], before[0][0], columns)),
        int(near(current[0][1], before[0][1], rows)),
    )
    return before, [head, *current[1:]]


def wrap_point(point: Point, columns: int, rows: int) -> Point:
    """A point folded back onto the board."""
    return (point[0] % columns, point[1] % rows)


def seam_copies(point: Point, columns: int, rows: int, margin: float) -> list[Point]:
    """Where else a disc at this (already folded) point shows, because it is within `margin` of
    an edge and the part over the edge comes in from the other side."""
    xs = [0]
    if point[0] < margin:
        xs.append(columns)
    elif point[0] > columns - margin:
        xs.append(-columns)
    ys = [0]
    if point[1] < margin:
        ys.append(rows)
    elif point[1] > rows - margin:
        ys.append(-rows)
    return [(point[0] + dx, point[1] + dy) for dx in xs for dy in ys if dx or dy]


def shortest(delta: float, size: int) -> float:
    """The shorter way round a board from one point to another, along one axis."""
    return near(delta, 0.0, size)
