"""Where the desks of a room stand.

A desk is its place (row, col): the upper left corner, counted in steps of half a desk. So two desks side by side
are (0, 0) and (0, 2), and (0, 5) leaves an aisle of half a desk after them. Sorted desks are in reading order,
which gives the seats their numbers.

The floor (depth, width) is how large the room is, in the same steps. It starts at (0, 0).
"""
DESK = 2        # a desk is this many steps wide and deep
MAX_SIZE = 100  # steps a floor can be deep and wide
MARGIN = 2 * DESK  # free floor on every side of the desks, as long as the user has not chosen a size


def grid(rows, cols, aisles_after_rows=(), aisles_after_cols=()):
    """{(row, col): desk} for desks in rows and columns. Everything here is counted from 0."""
    def place(number, aisles):
        return number * DESK + sum(aisle < number for aisle in aisles)

    return {(row, col): (place(row, aisles_after_rows), place(col, aisles_after_cols))
            for row in range(rows) for col in range(cols)}


def _blocks(rows, cols, block_rows, block_cols):
    """Desks in rows and columns, with an aisle after every few of them."""
    return list(grid(rows, cols, range(block_rows - 1, rows, block_rows),
                     range(block_cols - 1, cols, block_cols)).values())


def _u_shape(rows, cols):
    """Open at the top."""
    return [desk for (row, col), desk in grid(rows, cols).items() if row == rows - 1 or col in (0, cols - 1)]


# {name: function that returns the desks for a number of rows and columns}
LAYOUTS = {
    "Rows": lambda rows, cols: list(grid(rows, cols).values()),
    "Pairs": lambda rows, cols: _blocks(rows, cols, rows, 2),
    "Islands of 4": lambda rows, cols: _blocks(rows, cols, 2, 2),
    "Islands of 6": lambda rows, cols: _blocks(rows, cols, 2, 3),
    "U-shape": _u_shape,
}


def size(desks):
    """(depth, width) that the desks take up, from the first to the last edge of a desk."""
    rows, cols = zip(*desks)
    return max(rows) - min(rows) + DESK, max(cols) - min(cols) + DESK


def touches(desk, other):
    """Do these desks stand edge to edge or on top of each other? Corners alone do not count."""
    down, across = abs(desk[0] - other[0]), abs(desk[1] - other[1])
    return max(down, across) <= DESK and min(down, across) < DESK


def is_free(place, desks):
    """Can a desk stand here without standing on one of these?"""
    return all(abs(place[0] - row) >= DESK or abs(place[1] - col) >= DESK for row, col in desks)


def free_place(desks, floor):
    """A place for one more desk: the first gap between the desks, then a new row, then anywhere. None if there is none."""
    rows, cols = zip(*desks)
    near = [(row, col) for row in range(min(rows), max(rows) + DESK + 1) for col in range(min(cols), max(cols) + 1)]
    anywhere = [(row, col) for row in range(floor[0] - DESK + 1) for col in range(floor[1] - DESK + 1)]
    return next((place for place in near + anywhere if place[0] <= floor[0] - DESK and is_free(place, desks)), None)


def whole_desks(length):
    """The length in steps, rounded up to whole desks."""
    return -(-length // DESK) * DESK


def centred(desks, floor=(0, 0)):
    """(floor, desks) with the desks in the middle. The floor gets larger if they do not fit."""
    needed = size(desks)
    floor = tuple(max(old, whole_desks(new)) for old, new in zip(floor, needed))
    down = (floor[0] - needed[0]) // 2 - min(row for row, _ in desks)
    across = (floor[1] - needed[1]) // 2 - min(col for _, col in desks)
    return floor, [(row + down, col + across) for row, col in desks]


def furnished(desks, floor):
    """(floor, desks) of a saved room. Without a floor, it gets one with some space around the desks."""
    if floor is None:
        return centred(desks, tuple(min(whole_desks(length) + 2 * MARGIN, MAX_SIZE) for length in size(desks)))
    ends = (max(row for row, _ in desks) + DESK, max(col for _, col in desks) + DESK)
    return tuple(whole_desks(max(old, end)) for old, end in zip(floor, ends)), list(desks)
