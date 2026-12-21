from snake import constants as c
from snake.layout import cell_rects


def test_cells_are_all_the_same_size_and_evenly_spaced():
    rects = cell_rects(12, 9, 50, 4, (24, 48))
    assert len(rects) == 9
    assert all(len(row) == 12 for row in rects)
    assert rects[0][0] == (24, 48, 50, 50)
    assert rects[0][1] == (78, 48, 50, 50)
    assert rects[1][0] == (24, 102, 50, 50)
    assert {(w, h) for row in rects for _, _, w, h in row} == {(50, 50)}


def test_the_board_fits_the_window_with_the_frame_around_it():
    rects = cell_rects(c.COLUMNS, c.ROWS, c.CELL_SIZE, c.GAP, c.BOARD_ORIGIN)
    left, top, w, h = rects[-1][-1]
    assert (left + w, top + h) == (
        c.BOARD_ORIGIN[0] + c.BOARD_WIDTH,
        c.BOARD_ORIGIN[1] + c.BOARD_HEIGHT,
    )
    assert c.SCREEN_WIDTH - (left + w) == c.MARGIN  # the same frame on the right as the left
    assert c.SCREEN_HEIGHT - (top + h) == c.MARGIN
