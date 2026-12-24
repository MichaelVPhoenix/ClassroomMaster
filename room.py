"""Where the desks of a room stand, and at which angle.

A desk is its place (row, col): the upper left corner, counted in steps of half a desk. So two desks side by side
are (0, 0) and (0, 2), and (0, 5) leaves an aisle of half a desk after them. Sorted desks are in reading order,
which gives the seats their numbers.

Desks at an angle are in a dict {desk: angle}, called angles: the degrees they are turned clockwise around their middle.
All other desks stand straight. Desks are square, so 90 degrees look like 0 and every angle is below 90.
The place of a desk at an angle is the one it would have if it stood straight. It can lie between two steps.

The floor (depth, width) is how large the room is, in the same steps. It starts at (0, 0).
"""
import math

DESK = 2        # a desk is this many steps wide and deep
MAX_SIZE = 100  # steps a floor can be deep and wide
MARGIN = 2 * DESK  # free floor on every side of the desks, as long as the user has not chosen a size
TURN = 15       # degrees that desks turn at a time
FINE_STEP = 0.25  # desks at an angle move this far at a time, so that they can stand close together
TOLERANCE = 0.05  # steps two desks may overlap: places are rounded
LOAD_TOLERANCE = 0.2  # the same for a saved room: rounding again and again must never cost a desk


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


def _n_shape(rows, cols):
    """Open at the bottom."""
    return [desk for (row, col), desk in grid(rows, cols).items() if row == 0 or col in (0, cols - 1)]


# {name: function that returns the desks for a number of rows and columns}
LAYOUTS = {
    "Rows": lambda rows, cols: list(grid(rows, cols).values()),
    "Pairs": lambda rows, cols: _blocks(rows, cols, rows, 2),
    "Islands of 4": lambda rows, cols: _blocks(rows, cols, 2, 2),
    "U-shape": _u_shape,
    "n-shape": _n_shape,
}


def tidy(number):
    """Rounded to 3 digits, and a whole number if it is as good as one. Keeps rounding errors from adding up."""
    whole = round(number)
    return whole if abs(number - whole) < 0.01 else round(number, 3)


def spread(angle):
    """How many times wider a desk is at this angle than a straight one: 1 to 1.41."""
    return abs(math.cos(math.radians(angle))) + abs(math.sin(math.radians(angle))) if angle else 1


def box(desks, angles={}):
    """(top, left, bottom, right) of the space that the desks take up."""
    edges = [(row + DESK / 2, col + DESK / 2, DESK / 2 * spread(angles.get((row, col), 0))) for row, col in desks]
    return tuple(tidy(edge) for edge in (min(row - half for row, _, half in edges), min(col - half for _, col, half in edges),
                                         max(row + half for row, _, half in edges), max(col + half for _, col, half in edges)))


def size(desks, angles={}):
    """(depth, width) that the desks take up, from the first to the last edge of a desk."""
    top, left, bottom, right = box(desks, angles)
    return tidy(bottom - top), tidy(right - left)


def _distances(desk, other, angle):
    """How far apart the middles of two desks are, along both edges of a desk at this angle."""
    down, across = other[0] - desk[0], other[1] - desk[1]
    if not angle:
        return abs(down), abs(across)
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return abs(down * cos - across * sin), abs(down * sin + across * cos)


def gap(desk, other, angle=0, other_angle=0):
    """The free space between two desks in steps, below 0 if one stands on the other."""
    # Two squares are apart if they are apart in the direction of an edge of one of them.
    farthest = max(*_distances(desk, other, angle), *_distances(desk, other, other_angle))
    return farthest - DESK / 2 * (1 + spread(angle - other_angle))


def touches(desk, other, angles={}):
    """Do these desks stand edge to edge or on top of each other? Corners alone do not count.

    Desks at an angle cannot always be placed exactly, so a narrow gap between them does not count either.
    """
    if max(abs(desk[0] - other[0]), abs(desk[1] - other[1])) > 2 * DESK:
        return False  # quickly, because an island is searched desk by desk
    angle, other_angle = angles.get(desk, 0), angles.get(other, 0)
    near = gap(desk, other, angle, other_angle) <= (FINE_STEP if angle or other_angle else 0) + TOLERANCE
    return near and (angle != other_angle or min(_distances(desk, other, angle)) < DESK - TOLERANCE)


def is_free(place, desks, angle=0, angles={}, tolerance=TOLERANCE):
    """Can a desk stand here at this angle without standing on one of these?"""
    for desk in desks:
        farthest = max(abs(place[0] - desk[0]), abs(place[1] - desk[1]))
        if farthest < DESK * 1.42:  # farther apart, they are free at any angle
            other_angle = angles.get(desk, 0)
            space = gap(place, desk, angle, other_angle) if angle or other_angle else farthest - DESK
            if space < -tolerance:
                return False
    return True


def free_place(desks, floor, angles={}):
    """A place for one more desk: the first gap between the desks, then a new row, then anywhere. None if there is none."""
    rows, cols = zip(*desks)
    near = [(row, col) for row in range(int(min(rows)), int(max(rows)) + DESK + 2)
            for col in range(int(min(cols)), int(max(cols)) + 1)]
    anywhere = [(row, col) for row in range(floor[0] - DESK + 1) for col in range(floor[1] - DESK + 1)]
    return next((place for place in near + anywhere
                 if place[0] <= floor[0] - DESK and is_free(place, desks, 0, angles)), None)


def shift(desks, angles, floor, rows=0, cols=0):
    """(rows, cols) that all these desks can move together if the user wants to move them this far.

    They stay in the room. The first straight desk ends on a whole step if the room has space for that, so an island
    of straight desks does too. Desks at an angle move in fine steps.
    """
    top, left, bottom, right = box(desks, angles)
    straight = next((desk for desk in desks if desk not in angles), None)
    result = []
    for axis, wanted, first, last in ((0, rows, top, bottom), (1, cols, left, right)):
        lowest, highest = -first, floor[axis] - last
        if straight is None:
            wanted = math.floor(wanted / FINE_STEP + 0.5) * FINE_STEP
        moved = min(max(wanted, lowest), highest)
        if straight is not None:
            whole = math.floor(straight[axis] + moved + 0.5) - straight[axis]
            # Other desks of the group can touch the wall between two steps. Then take the step before it, if there is one.
            choices = [n for n in (whole, whole - 1, whole + 1) if lowest - TOLERANCE <= n <= highest + TOLERANCE]
            moved = choices[0] if choices else moved
        result.append(moved)
    return tuple(result)


def moved(desks, angles, rows, cols):
    """(desks, angles) after moving all of them this far. The desks keep their order."""
    places = [(tidy(row + rows), tidy(col + cols)) for row, col in desks]
    return places, {place: angles[desk] for place, desk in zip(places, desks) if desk in angles}


def turned(desks, angles, degrees):
    """(desks, angles) after turning all of them together clockwise around their middle. The desks keep their order."""
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    middle_row, middle_col = (sum(numbers) / len(desks) for numbers in zip(*desks))
    places = []
    for row, col in desks:
        down, across = row - middle_row, col - middle_col
        places.append((tidy(middle_row + across * sin + down * cos), tidy(middle_col + across * cos - down * sin)))
    new_angles = {place: (angles.get(desk, 0) + degrees) % 90 for place, desk in zip(places, desks)}
    return places, {place: angle for place, angle in new_angles.items() if angle}


def nearest_turn(degrees):
    """The nearest number of degrees that desks can be turned by, from -180 to 165."""
    return (math.floor(degrees / TURN + 0.5) * TURN + 180) % 360 - 180


def whole_desks(length):
    """The length in steps, rounded up to whole desks."""
    return math.ceil((length - TOLERANCE) / DESK) * DESK


def centred(desks, floor=(0, 0), angles={}):
    """(floor, desks, angles) with the desks in the middle. The floor gets larger if they do not fit."""
    top, left, _, _ = box(desks, angles)
    needed = size(desks, angles)
    floor = tuple(max(old, whole_desks(new)) for old, new in zip(floor, needed))
    down, across = math.floor((floor[0] - needed[0]) / 2 - top), math.floor((floor[1] - needed[1]) / 2 - left)
    return floor, *moved(desks, angles, *shift(desks, angles, floor, down, across))


def furnished(desks, floor, angles={}):
    """(floor, desks, angles) of a saved room. Without a floor, it gets one with some space around the desks."""
    if floor is None:
        space = tuple(min(whole_desks(length) + 2 * MARGIN, MAX_SIZE) for length in size(desks, angles))
        return centred(desks, space, angles)
    _, _, bottom, right = box(desks, angles)
    return tuple(whole_desks(max(old, end)) for old, end in zip(floor, (bottom, right))), list(desks), dict(angles)
