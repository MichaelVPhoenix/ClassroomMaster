"""Where desks can stand, and the canvas on which the user moves them."""
import os
import random

import pytest
from PyQt5.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt
from PyQt5.QtGui import (QColor, QContextMenuEvent, QDragMoveEvent, QDropEvent, QFocusEvent, QImage, QKeyEvent, QMouseEvent,
                         QPainter, QPixmap, QTransform, QWheelEvent)
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton, QStyleOptionGraphicsItem

import class_storage
import room
import RoomView as view_module
from DeskItem import STEP, STUDENT_DRAG, DeskItem
from Student import Student
from conftest import make_class, read_rows, reopen, seats_on_disk, seats_on_screen
from test_class_tab import choose

TWO_ISLANDS = [(0, 0), (0, 2), (0, 5), (0, 7)]


def from_corner(desks):
    """The same desks, or {desk: student_id}, moved to the upper left corner."""
    top, left = min(row for row, _ in desks), min(col for _, col in desks)
    moved = [(row - top, col - left) for row, col in desks]
    return dict(zip(moved, desks.values())) if isinstance(desks, dict) else moved


def press(window, text):
    next(button for button in window.findChildren(QPushButton) if button.text() == text).click()


def show(tab):
    """Give the canvas its real size, so that a position on it is exact enough."""
    window = tab.window()
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()


def edit_room(tab, action):
    """Run action(view) while dragging moves desks."""
    show(tab)
    press(tab, "Desks")
    action(tab.view)
    press(tab, "Students")


def mouse(view, kind, row, col, button=Qt.LeftButton):
    """A mouse event in the middle of a desk that would stand at this place. Fractions of steps are fine."""
    position = view.mapFromScene(QPointF((col + 1) * STEP, (row + 1) * STEP))
    held = Qt.NoButton if kind == QEvent.MouseButtonRelease else button
    changed = Qt.NoButton if kind == QEvent.MouseMove else button
    QApplication.sendEvent(view.viewport(), QMouseEvent(
        kind, QPointF(position), QPointF(view.viewport().mapToGlobal(position)), changed, held, Qt.NoModifier))


def drag(view, start, end):
    mouse(view, QEvent.MouseButtonPress, *start)
    mouse(view, QEvent.MouseMove, (start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    mouse(view, QEvent.MouseMove, *end)
    mouse(view, QEvent.MouseButtonRelease, *end)


# --- the places of desks ---------------------------------------------------

@pytest.mark.parametrize("name", room.LAYOUTS)
@pytest.mark.parametrize("rows, cols", [(1, 1), (1, 5), (5, 1), (5, 6), (20, 20)])
def test_layouts_have_no_desks_on_top_of_each_other(name, rows, cols):
    desks = room.LAYOUTS[name](rows, cols)
    assert desks and max(room.size(desks)) <= room.MAX_SIZE and len(set(desks)) == len(desks)
    assert all(room.is_free(desk, desks[:i]) for i, desk in enumerate(desks))


def test_layouts():
    assert room.LAYOUTS["Pairs"](1, 4) == TWO_ISLANDS
    assert room.LAYOUTS["Islands of 4"](3, 2) == [(0, 0), (0, 2), (2, 0), (2, 2), (5, 0), (5, 2)]
    assert sorted(room.LAYOUTS["U-shape"](2, 3)) == [(0, 0), (0, 4), (2, 0), (2, 2), (2, 4)]
    assert sorted(room.LAYOUTS["n-shape"](2, 3)) == [(0, 0), (0, 2), (0, 4), (2, 0), (2, 4)]
    assert list(room.LAYOUTS) == ["Rows", "Pairs", "Islands of 4", "U-shape", "n-shape"]  # what the user can choose


def test_free_place_fills_a_gap_before_it_starts_a_new_row():
    assert room.free_place([(0, 0), (0, 4)], (10, 10)) == (0, 2)
    assert room.free_place([(0, 0), (0, 2)], (10, 10)) == (2, 0)
    assert room.free_place([(4, 0), (4, 2)], (6, 4)) == (0, 0)  # no space for a new row, but in front
    assert room.free_place(room.LAYOUTS["Rows"](3, 3), (6, 6)) is None


def test_room_without_a_size_gets_space_on_every_side():
    floor, desks, _ = room.furnished([(0, 0), (0, 3)], None)
    assert floor == (2 + 2 * room.MARGIN, 6 + 2 * room.MARGIN) and desks == [(4, 4), (4, 7)]
    assert room.furnished([(0, 0), (0, 3)], (10, 20)) == ((10, 20), [(0, 0), (0, 3)], {})  # chosen: nothing moves
    assert room.furnished([(0, 0), (6, 11)], (4, 20)) == ((8, 20), [(0, 0), (6, 11)], {})  # no desk stands outside
    largest = room.furnished(room.LAYOUTS["Islands of 4"](20, 20), None)[0]
    assert max(largest) <= room.MAX_SIZE


# --- moving desks ----------------------------------------------------------

def test_dragged_desk_snaps_into_place_with_its_student(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)
    edit_room(tab, lambda view: drag(view, (0, 0), (2.8, 1.3)))
    assert tab.desks == [(0, 2), (3, 1)]
    assert seats_on_screen(tab) == seats_on_disk("A") == {(3, 1): "s0"}
    assert reopen("A").desks == tab.desks


def test_desk_dropped_on_another_one_goes_back(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2)

    def action(view):
        drag(view, (0, 0), (0, 1))
        assert set(view.state()) == {(0, 0), (0, 2)} and view.history == []
        assert view.desk_at((0, 0)).pos() == QPointF(0, 0)
    edit_room(tab, action)
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 2): "s1"}


def test_double_click_selects_the_island_and_dragging_moves_all_of_it(open_tab):
    tab = open_tab("A", students=4, rows=1, cols=4, aisle_after_cols=[1])

    def action(view):
        mouse(view, QEvent.MouseButtonDblClick, 0, 5)
        assert sorted(desk.place for desk in view.selected()) == [(0, 5), (0, 7)]
        drag(view, (0, 5), (2, 6))
    edit_room(tab, action)
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 2): "s1", (2, 6): "s2", (2, 8): "s3"}


def test_arrow_keys_move_the_selected_desks(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)

    def action(view):
        view.select([view.desk_at((0, 0))])
        QTest.keyClick(view, Qt.Key_Down)
        QTest.keyClick(view, Qt.Key_Right)  # still beside the other desk's corner: not possible
    edit_room(tab, action)
    assert seats_on_disk("A") == {(1, 0): "s0"}


def test_desks_stop_at_the_wall(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=4, room_size=[6, 20])

    def action(view):
        view.select([view.desk_at((0, 4)), view.desk_at((0, 6))])
        view.move_desks(view.selected(), 50, 50)
        assert sorted(view.state()) == [(0, 0), (0, 2), (4, 16), (4, 18)]  # side by side as before
        view.move_desks(view.selected(), -50, 0)
    edit_room(tab, action)
    assert tab.desks == [(0, 0), (0, 2), (0, 16), (0, 18)]


# --- desks at an angle ------------------------------------------------------

def test_turned_desk_needs_more_space():
    assert room.size([(4, 4)], {(4, 4): 45}) == (2.828, 2.828) and room.size([(4, 4)]) == (2, 2)
    assert room.is_free((0, 2), [(0, 0)]) and not room.is_free((0, 2), [(0, 0)], 45)
    assert room.is_free((0, 2.42), [(0, 0)], 45) and room.is_free((0, 2.83), [(0, 0)], 45, {(0, 0): 45})
    assert not room.is_free((0, 2.6), [(0, 0)], 45, {(0, 0): 45})
    assert room.is_free((1.414, 1.414), [(0, 0)], 45, {(0, 0): 45})  # edge to edge, although their squares overlap


@pytest.mark.parametrize("degrees", [15, -15, 45, 90])
def test_turned_island_stays_together(degrees):
    desks, angles = room.LAYOUTS["Rows"](2, 3), {}
    for step in range(1, 360 // abs(degrees) + 1):
        desks, angles = room.turned(desks, angles, degrees)
        assert all(room.is_free(desk, desks[:i], angles.get(desk, 0), angles) for i, desk in enumerate(desks))
        assert [angles.get(desk, 0) for desk in desks] == [step * degrees % 90] * 6 and len(set(desks)) == 6
        assert room.touches(desks[0], desks[1], angles) and not room.touches(desks[0], desks[4], angles)  # only a corner
    assert angles == {} and desks == room.LAYOUTS["Rows"](2, 3)


def test_mixed_group_at_the_wall():
    desks, angles = [(4, 4), (4, 8)], {(4, 8): 45}  # the second one needs 0.414 steps more on every side
    assert room.shift(desks, angles, (20, 20), 0, 50) == (0, 9)  # up to 9.586, but the straight desk stays on whole steps
    assert room.shift(desks, angles, (20, 20), -50, 0) == (-3, 0)
    assert room.shift(desks, angles, (20, 20), 50, -50) == (13, -4)
    # Here it has no whole step to stand on. Staying in the room is more important.
    rows, cols = room.shift(desks, angles, (3, 20))
    assert room.box(*room.moved(desks, angles, rows, cols))[2] <= 3 + room.TOLERANCE and cols == 0


def test_desks_rotated_one_by_one_and_then_together(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2, aisle_after_cols=[0])
    edit_room(tab, lambda view: view.move_desks(view.desks, 10, 10))

    def action(view):
        view.move_desks([view.desks[1]], 0, 2)
        for desks in ([view.desks[0]], [view.desks[1]], view.desks):
            view.select(desks)
            for _ in range(3):
                view.rotate_selected(-room.TURN)
    edit_room(tab, action)
    assert tab.desk_angles == {} and len(tab.desks) == 2
    assert any(isinstance(n, float) for desk in tab.desks for n in desk)  # they cannot both be on whole steps
    again = reopen("A")
    assert (again.desks, again.seating_arrangement) == (tab.desks, tab.seating_arrangement) and len(tab.seating_arrangement) == 2


def test_new_desk_stands_below_a_rotated_one():
    assert room.free_place([(4, 4)], (20, 20), {(4, 4): 45}) == (7, 4)


def test_rotating_an_island_keeps_its_students(open_tab):
    tab = open_tab("A", students=4, rows=1, cols=2, aisle_after_cols=[1])
    edit_room(tab, lambda view: view.move_desks(view.desks, 10, 10))

    def action(view):
        view.select(view.desks)
        steps = len(view.history)  # moving the desks above is still in it
        view.rotate_selected(30)
        assert {desk.angle for desk in view.desks} == {30} and len(view.history) == steps + 1
    edit_room(tab, action)
    left, right = tab.desks  # clockwise: the right desk is the lower one now
    assert right[0] - left[0] == pytest.approx(1, abs=0.01) and right[1] - left[1] == pytest.approx(1.732, abs=0.01)
    assert tab.seating_arrangement == {left: "s0", right: "s1"} == seats_on_screen(tab) == seats_on_disk("A")
    again = reopen("A")
    assert (again.desks, again.desk_angles) == (tab.desks, tab.desk_angles) and set(tab.desk_angles.values()) == {30}


def test_rotating_back_leaves_straight_desks_on_whole_steps(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2)

    def action(view):  # in the corner of the room, so the desks have to move away from the wall
        view.select(view.desks)
        for degrees in (15, 15, -15, -15):
            view.rotate_selected(degrees)
            top, left, _, _ = room.box(view.state(), view.angles())
            assert top >= 0 and left >= 0
    edit_room(tab, action)
    assert tab.desk_angles == {} and all(isinstance(n, int) for desk in tab.desks for n in desk)


def test_desk_between_others_cannot_rotate(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=3)

    def action(view):
        view.select([view.desk_at((0, 2))])
        press(tab, "Rotate Right")
        assert "not enough space" in tab.room_panel.message_label.text() and view.history == []
    edit_room(tab, action)
    assert tab.desk_angles == {} and tab.desks == [(0, 0), (0, 2), (0, 4)]


def test_buttons_and_keys_rotate_and_undo_takes_it_back(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=1)

    def action(view):
        press(tab, "Rotate Right")
        assert "Click the desks" in tab.room_panel.message_label.text()
        view.select(view.desks)
        press(tab, "Rotate Right")
        QTest.keyClick(view, Qt.Key_R)
        assert view.desks[0].angle == 30
        QTest.keyClick(view, Qt.Key_R, Qt.ShiftModifier)
        assert view.desks[0].angle == 15
        press(tab, "Rotate Left")
        press(tab, "Rotate Left")
        assert view.desks[0].angle == 75  # looks the same as -15
        assert list(reopen("A").desk_angles.values()) == [75]
        for angle in (0, 15, 30, 15, 0):
            press(tab, "Undo")
            assert view.desks[0].angle == angle
            assert list(reopen("A").desk_angles.values()) == ([angle] if angle else [])
    edit_room(tab, action)


def test_desks_at_an_angle_move_in_fine_steps(open_tab):
    class_storage.create(class_storage.ClassData("Room", [(4, 4), (8, 4)], room_size=(20, 20), angles={(4, 4): 45}))
    tab = reopen("Room")

    def action(view):
        view.select([view.desk_at((4, 4))])
        QTest.keyClick(view, Qt.Key_Right)
        assert (4, 4.25) in view.state()
        view.select([view.desk_at((8, 4))])
        QTest.keyClick(view, Qt.Key_Right)
        assert (8, 5) in view.state()
        view.move_desks([view.desk_at((4, 4.25))], -10, 0)
        assert room.box([desk.place for desk in view.desks if desk.angle], view.angles())[0] == 0  # at the wall
    edit_room(tab, action)


def test_arrow_keys_with_a_mixed_or_empty_selection(open_tab):
    class_storage.create(class_storage.ClassData("Room", [(4, 4), (8, 4)], room_size=(20, 20), angles={(4, 4): 45}))
    tab = reopen("Room")

    def action(view):
        view.select([])
        QTest.keyClick(view, Qt.Key_Right)
        assert sorted(view.state()) == [(4, 4), (8, 4)] and view.history == []
        view.select(view.desks)
        QTest.keyClick(view, Qt.Key_Right)  # one desk stands straight: a whole step for both
        assert sorted(view.state()) == [(4, 5), (8, 5)]
    edit_room(tab, action)


def test_room_of_another_class_is_copied_with_its_angles(open_tab, dialogs):
    class_storage.create(class_storage.ClassData("B", [(4, 4), (8, 4)], room_size=(20, 20), angles={(4, 4): 45}))
    tab = open_tab("A", students=2)
    dialogs.item = ("B", True)
    edit_room(tab, lambda view: press(tab, "Copy From Another Class"))
    assert tab.desks == [(4, 4), (8, 4)] and tab.desk_angles == {(4, 4): 45} == reopen("A").desk_angles


DOUBLE_BARRELLED = ("Anne-Charlotte", "Montgomery-Featherstonehaugh")


def photo_file(tmp_path, width=60, height=60):
    picture = QPixmap(width, height)
    picture.fill(QColor("#ff00ff"))
    assert picture.save(str(tmp_path / "p.png"))
    return str(tmp_path / "p.png")


def painted(desk, size=200):
    """A picture of one desk, on dark blue, and the texts in it: (text, does it fit into its area?)."""
    texts = []

    class RecordingPainter(QPainter):
        def drawText(self, area, flags, text):
            needed = self.fontMetrics().boundingRect(area, flags, text)
            texts.append((text, needed.width() <= area.width() and needed.height() <= area.height()))
            super().drawText(area, flags, text)

    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(QColor("#000080"))
    painter = RecordingPainter(image)
    middle = desk.boundingRect().center()
    painter.translate(size / 2, size / 2)
    painter.rotate(desk.angle)  # as the canvas does it
    painter.translate(-middle)
    desk.paint(painter, QStyleOptionGraphicsItem())
    painter.end()
    return image, texts


@pytest.mark.parametrize("angle", [0, 15, 45])
@pytest.mark.parametrize("photo", [False, True])
def test_long_name_is_not_cut_off(tmp_path, angle, photo):
    desk = DeskItem((0, 0), angle)
    picture = (QPixmap(photo_file(tmp_path)), 1) if photo else None
    desk.assign_student("s0", Student(*DOUBLE_BARRELLED, student_id="s0"), picture)
    _, texts = painted(desk)
    assert texts == [(" ".join(DOUBLE_BARRELLED), True)]


@pytest.mark.parametrize("angle", [0, 45])
@pytest.mark.parametrize("state", ["empty", "student", "photo"])
@pytest.mark.parametrize("highlighted", [False, True])
def test_desk_is_painted(tmp_path, angle, state, highlighted):
    desk = DeskItem((0, 0), angle)
    desk.set_number(7)
    if state != "empty":
        picture = (QPixmap(photo_file(tmp_path)), 1) if state == "photo" else None
        desk.assign_student("s0", Student("Ada", "Example", student_id="s0"), picture)
    desk.set_highlighted(highlighted)
    image, texts = painted(desk)
    background = {False: {"empty": "#f9f9f9"}.get(state, "#d4edda"), True: "#ffe5d9"}[highlighted]
    # just inside the desk: its upper left corner if it stands straight, which no photo covers, or its upper tip
    inside = (46, 46) if angle == 0 else (100, 100 - 85 + 8)
    assert image.pixelColor(*inside).name() == background
    assert image.pixelColor(35, 35).name() == "#000080"  # beside the desk
    colours = {image.pixelColor(x, y).name() for x in range(60, 140) for y in range(40, 160)}
    assert ("#ff00ff" in colours) == (state == "photo")
    assert texts == [("Seat 7" if state == "empty" else "Ada Example", True)]
    assert any(QColor(colour).lightness() < 125 for colour in colours - {"#000080"}), "no text"


def slanted_seats(name="Ada"):
    """Two seats at 45 degrees, edge to edge. A student sits at the first one."""
    student = Student(name, "Example", student_id="s0")
    class_storage.create(class_storage.ClassData("Room", [(4, 4), (5.414, 5.414)], "", {"s0": student}, {(4, 4): "s0"},
                                                 (20, 20), {(4, 4): 45, (5.414, 5.414): 45}))
    tab = reopen("Room")
    show(tab)
    return tab


def position_of(view, place, down=0, right=0):
    """Where the middle of this desk is on the canvas, in pixels. down, right: distance from it, in steps"""
    return view.mapFromScene(QPointF((place[1] + 1 + right) * STEP, (place[0] + 1 + down) * STEP))


def test_seat_at_an_angle_takes_clicks_only_inside_its_shape():
    tab = slanted_seats()
    view = tab.view
    first, second = view.desk_at((4, 4)), view.desk_at((5.414, 5.414))
    assert view.itemAt(position_of(view, (4, 4))) is first
    assert view.itemAt(position_of(view, (4, 4), 1.2, 0)) is first        # its lower tip
    assert view.itemAt(position_of(view, (4, 4), 0.9, 0.9)) is second     # already the other desk
    assert view.itemAt(position_of(view, (4, 4), -0.9, -0.9)) is None     # the floor beside it
    for place in ((4, 4), (5.414, 5.414)):
        QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, position_of(view, place))
    assert seats_on_disk("Room") == {(5.414, 5.414): "s0"} == seats_on_screen(tab)


def drop_event(kind, position, data):
    return kind(position, Qt.MoveAction, data, Qt.LeftButton, Qt.NoModifier)


def test_drop_and_right_click_on_a_seat_at_an_angle(monkeypatch):
    tab = slanted_seats()
    view = tab.view
    data = QMimeData()
    data.setData(STUDENT_DRAG, b"s0")
    view.dropEvent(drop_event(QDropEvent, QPointF(position_of(view, (5.414, 5.414))), data))
    assert seats_on_disk("Room") == {(5.414, 5.414): "s0"} == seats_on_screen(tab)
    monkeypatch.setattr(view_module.QMenu, "exec_", lambda menu, position: menu.actions()[0])
    event = QContextMenuEvent(QContextMenuEvent.Mouse, position_of(view, (5.414, 5.414)))
    QApplication.sendEvent(view.viewport(), event)
    assert seats_on_disk("Room") == {} == seats_on_screen(tab)


def test_student_dropped_on_the_floor_stays_seated():
    tab = slanted_seats()
    view = tab.view
    data = QMimeData()
    data.setData(STUDENT_DRAG, b"s0")
    for down, taken in ((0, True), (-3, False)):
        event = drop_event(QDragMoveEvent, position_of(view, (4, 4), down), data)
        view.dragMoveEvent(event)
        assert event.isAccepted() == taken
    view.dropEvent(drop_event(QDropEvent, QPointF(position_of(view, (4, 4), -3)), data))
    assert seats_on_disk("Room") == {(4, 4): "s0"} == seats_on_screen(tab)


def test_random_rotations_and_moves_keep_the_room_valid():
    random_ = random.Random(1)
    floor = (20, 24)
    places = room.moved(sorted(room.grid(2, 5, (), (1, 3)).values()), {}, 6, 6)[0]
    students = {f"s{i}": Student("Ada", str(i), student_id=f"s{i}") for i in range(len(places))}
    view = view_module.RoomView(students)
    view.show_state(floor, dict(zip(places, students)), {})
    view.set_moving_desks(True)
    changes = {"rotated": 0, "moved": 0}
    for step in range(600):
        if random_.random() < 0.3:  # a whole island, otherwise any few desks
            island = [random_.choice(view.desks)]
            for desk in island:
                island += [o for o in view.desks if o not in island and room.touches(desk.place, o.place, view.angles())]
            view.select(island)
        else:
            view.select(random_.sample(view.desks, random_.choice([1, 1, 2, 3, len(view.desks)])))
        before = view.state(), view.angles()
        if random_.random() < 0.5:
            view.rotate_selected(random_.choice([-1, 1]) * room.TURN)
            kind = "rotated"
        else:
            view.move_desks(view.selected(), random_.uniform(-4, 4), random_.uniform(-4, 4))
            kind = "moved"
        changes[kind] += (view.state(), view.angles()) != before

        state, angles = view.state(), view.angles()
        assert len(state) == len(places), f"step {step}: two desks have the same place"
        desks = list(state)
        for i, desk in enumerate(desks):
            assert room.is_free(desk, desks[:i], angles.get(desk, 0), angles, room.LOAD_TOLERANCE), f"step {step}"
        top, left, bottom, right = room.box(desks, angles)
        assert min(top, left) >= -room.LOAD_TOLERANCE and bottom <= floor[0] + room.LOAD_TOLERANCE, f"step {step}"
        assert right <= floor[1] + room.LOAD_TOLERANCE, f"step {step}"

        if step % 20 == 19:
            data = class_storage.ClassData(f"R{step}", sorted(state), "", students, dict(state), floor, angles)
            loaded = class_storage.load(class_storage.create(data))
            assert loaded.ignored_seats == [] and loaded.seating_arrangement == state, f"step {step}"
            assert (loaded.desks, loaded.angles) == (sorted(state), angles), f"step {step}"
    assert min(changes.values()) > 60, changes  # enough of the steps did something


# --- the size of the room --------------------------------------------------

def resize_room(tab, width=None, depth=None):
    panel = tab.room_panel
    for box, value in ((panel.width_spinbox, width), (panel.depth_spinbox, depth)):
        if value is not None:
            box.setValue(value)


def shown_size(tab):
    return tab.room_panel.width_spinbox.value(), tab.room_panel.depth_spinbox.value()


def test_room_size_is_saved(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=4)
    before = tab.desks
    resize_room(tab, width=50, depth=12)
    assert reopen("A").room_size == tab.room_size == (24, 100) and tab.desks == before
    assert shown_size(reopen("A")) == (50, 12)


def test_smaller_room_pushes_the_desks_inside(open_tab):
    class_storage.create(class_storage.ClassData("Room", [(6, 4), (6, 30)], room_size=(20, 40)))
    tab = reopen("Room")
    resize_room(tab, width=14, depth=3)
    assert tab.room_size == (6, 28) and tab.desks == [(4, 0), (4, 26)]


def test_room_cannot_get_smaller_than_its_desks(open_tab):
    tab = open_tab("A", students=0, rows=2, cols=4)
    resize_room(tab, width=3)
    assert shown_size(tab) == (20, 20) and "4 desks wide and 2 deep" in tab.room_panel.message_label.text()
    assert tab.room_size == (40, 40)


def test_typed_size_counts_once_when_the_box_is_left(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=1)  # the room could be 1 desk wide, so "1" alone would count

    def action(view):
        QApplication.setActiveWindow(tab.window())  # without it no focus moves, offscreen
        box = tab.room_panel.width_spinbox
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, "12")
        assert view.floor == (40, 40) and view.history == []
        view.setFocus()
        assert view.floor == (40, 24) and len(view.history) == 1
    edit_room(tab, action)
    assert tab.room_size == (40, 24) == reopen("A").room_size


def test_undo_brings_the_old_size_back(open_tab):
    tab = open_tab("A")
    resize_room(tab, width=30)
    tab.view.undo()
    assert tab.view.floor == (40, 40) == reopen("A").room_size and shown_size(tab) == (20, 20)


def test_class_without_a_size_gets_space_around_its_desks(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2, room_size=None)
    assert tab.room_size == (2 + 2 * room.MARGIN, 4 + 2 * room.MARGIN) and tab.desks == [(4, 4), (4, 6)]
    assert seats_on_screen(tab) == tab.seating_arrangement == {(4, 4): "s0", (4, 6): "s1"}
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 2): "s1"}  # opening alone saves nothing
    assert tab.save_class_data()
    again = reopen("A")
    assert (again.room_size, again.desks, again.seating_arrangement) == (tab.room_size, tab.desks, tab.seating_arrangement)


# --- adding and removing desks ---------------------------------------------

def test_double_click_on_the_floor_adds_a_desk(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=1)
    edit_room(tab, lambda view: mouse(view, QEvent.MouseButtonDblClick, 0.2, 3.1))
    assert tab.desks == [(0, 0), (0, 3)] and tab.view.desk_at((0, 3)).number == 2


@pytest.mark.parametrize("answer, desks", [(QMessageBox.Yes, 1), (QMessageBox.No, 2)])
def test_removing_a_taken_desk_asks(open_tab, dialogs, answer, desks):
    tab = open_tab("A", students=1, rows=1, cols=2)
    dialogs.answer = answer

    def action(view):
        view.select([view.desk_at((0, 0))])
        QTest.keyClick(view, Qt.Key_Delete)
    edit_room(tab, action)
    assert dialogs.kinds() == ["question"] and "Name0 Surname0" in dialogs.shown[0][2]
    assert len(tab.desks) == desks and len(seats_on_disk("A")) == desks - 1 and "s0" in tab.students


def test_last_desk_stays(open_tab, dialogs):
    tab = open_tab("A", students=0)

    def action(view):
        view.select(view.desks)
        view.remove_selected()
    edit_room(tab, action)
    assert dialogs.kinds() == ["warning"] and len(tab.desks) == 8


# --- layouts and other classes ---------------------------------------------

def choose_layout(tab, name, rows, cols):
    panel = tab.room_panel
    panel.layout_box.setCurrentText(name)
    panel.rows_spinbox.setValue(rows)
    panel.cols_spinbox.setValue(cols)
    press(tab, "Use This Layout")


def test_new_layout_keeps_everyone_seated_if_there_are_enough_desks(open_tab, dialogs):
    tab = open_tab("A", students=4, rows=2, cols=4)
    tab.assign_student_to_seat("s3", 2, 6)  # the last desk; the new room has fewer
    choose_layout(tab, "Pairs", 1, 4)
    assert dialogs.shown == [] and from_corner(tab.desks) == TWO_ISLANDS
    assert tab.desks[0] == (19, 15) and tab.room_size == (40, 40)  # in the middle of the room
    assert from_corner(seats_on_disk("A")) == dict(zip(TWO_ISLANDS, ["s0", "s1", "s2", "s3"]))


def test_new_layout_with_too_few_desks_asks(open_tab, dialogs):
    tab = open_tab("A", students=4, rows=1, cols=4)
    dialogs.answer = QMessageBox.No
    choose_layout(tab, "Rows", 1, 3)
    assert "Name3 Surname3" in dialogs.shown[0][2] and len(seats_on_disk("A")) == 4
    dialogs.answer = QMessageBox.Yes
    choose_layout(tab, "Rows", 1, 3)
    assert len(tab.desks) == 3 and len(seats_on_disk("A")) == 3 and len(tab.students) == 4


def test_room_of_another_class_can_be_copied(open_tab, dialogs):
    make_class("B", students=3, rows=1, cols=4, prefix="b", aisle_after_cols=[1], room_size=[10, 30])
    tab = open_tab("A", students=2, rows=2, cols=4)
    dialogs.item = ("B", True)
    edit_room(tab, lambda view: press(tab, "Copy From Another Class"))
    assert tab.desks == TWO_ISLANDS and tab.room_size == (10, 30)
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 2): "s1"}
    assert seats_on_disk("B") == {(0, 0): "b0", (0, 2): "b1", (0, 5): "b2"}


def test_room_of_a_damaged_class_is_not_copied(open_tab, dialogs):
    (make_class("B") / "settings.json").write_text("{", encoding="utf-8")
    tab = open_tab("A")
    dialogs.item = ("B", True)
    edit_room(tab, lambda view: press(tab, "Copy From Another Class"))
    assert dialogs.kinds() == ["warning"] and len(tab.desks) == 8


# --- undo and saving --------------------------------------------------------

def test_undo_takes_back_one_step_at_a_time(open_tab):
    tab = open_tab("A")
    before = (list(tab.desks), dict(tab.seating_arrangement))

    def action(view):
        first = view.state()
        view.add_desk()
        second = view.state()
        view.use_places((8, 12), TWO_ISLANDS + [(4, 0), (4, 2)], {})
        assert reopen("A").desks == tab.desks and len(tab.desks) == 6  # every step is saved at once
        QTest.keyClick(view, Qt.Key_Z, Qt.ControlModifier)
        assert view.state() == second
        view.undo()
        assert view.state() == first
        view.undo()  # nothing left
        assert view.state() == first
    edit_room(tab, action)
    assert (tab.desks, tab.seating_arrangement) == before == (reopen("A").desks, seats_on_disk("A"))


def test_undo_also_brings_students_back(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s0", 0, 2)
    tab.view.move_desks([tab.view.desk_at((0, 4))], 3, 0)
    tab.remove_student_from_seat(0, 0)
    tab.random_arrangement()
    for seats, desks in (({(0, 2): "s0"}, [(0, 0), (0, 2), (3, 4)]),
                         ({(0, 0): "s1", (0, 2): "s0"}, [(0, 0), (0, 2), (3, 4)]),
                         ({(0, 0): "s1", (0, 2): "s0"}, [(0, 0), (0, 2), (0, 4)]),
                         ({(0, 0): "s0", (0, 2): "s1"}, [(0, 0), (0, 2), (0, 4)])):
        press(tab, "Undo")
        assert seats_on_screen(tab) == tab.seating_arrangement == seats_on_disk("A") == seats
        assert tab.desks == desks == reopen("A").desks
    press(tab, "Undo")
    assert "nothing to undo" in tab.room_panel.message_label.text()


def test_redo_makes_every_change_again(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    view, states = tab.view, []

    def current():
        state = tab.room_size, tab.desks, tab.desk_angles, tab.seating_arrangement
        again = reopen("A")
        assert state == (again.room_size, again.desks, again.desk_angles, again.seating_arrangement) == view.get_room()
        return state

    def rotate():
        view.set_moving_desks(True)
        view.select([view.desk_at((6, 6))])
        view.rotate_selected(30)

    for change in (lambda: None, lambda: tab.assign_student_to_seat("s0", 0, 4),
                   lambda: view.move_desks([view.desk_at((0, 2))], 6, 4), rotate,
                   lambda: view.set_floor((30, 30)), view.add_desk, tab.random_arrangement):
        change()
        states.append(current())
    for _ in range(2):
        for state in states[-2::-1]:
            press(tab, "Undo")
            assert current() == state
        for state in states[1:]:
            press(tab, "Redo")
            assert current() == state
    before = current()
    press(tab, "Redo")
    assert current() == before and "nothing to redo" in tab.room_panel.message_label.text()


def test_new_change_after_undo_ends_redo(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s0", 0, 4)
    tab.view.undo()
    tab.assign_student_to_seat("s1", 0, 4)
    tab.view.redo()
    assert seats_on_disk("A") == seats_on_screen(tab) == {(0, 0): "s0", (0, 4): "s1"}


def test_redo_does_not_bring_back_a_removed_student(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s0", 0, 4)
    tab.view.undo()
    choose(tab, "s0")
    tab.remove_student_dialog()
    tab.view.redo()
    assert tab.seating_arrangement == seats_on_screen(tab) == seats_on_disk("A") == {(0, 2): "s1"}


def test_undo_does_not_bring_back_a_removed_student(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2)
    tab.assign_student_to_seat("s0", 0, 2)
    choose(tab, "s0")
    tab.remove_student_dialog()
    tab.view.undo()
    assert tab.seating_arrangement == seats_on_screen(tab) == seats_on_disk("A") == {(0, 2): "s1"}
    assert list(reopen("A").students) == ["s1"]


@pytest.mark.parametrize("target", ["view", "student_list"])
def test_ctrl_z_and_ctrl_y(open_tab, target):
    tab = open_tab("A", students=2, rows=1, cols=2)
    tab.assign_student_to_seat("s0", 0, 2)
    for key, seats in ((Qt.Key_Z, {(0, 0): "s0", (0, 2): "s1"}), (Qt.Key_Y, {(0, 0): "s1", (0, 2): "s0"})):
        QTest.keyClick(getattr(tab, target), key, Qt.ControlModifier)
        assert seats_on_disk("A") == seats


@pytest.mark.parametrize("target", ["view", "student_list"])
def test_ctrl_z_and_ctrl_y_wait_until_the_mouse_button_is_up(open_tab, monkeypatch, target):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s0", 0, 4)
    tab.assign_student_to_seat("s1", 0, 0)
    tab.view.undo()
    before = seats_on_disk("A")
    monkeypatch.setattr(view_module.QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
    for key in (Qt.Key_Z, Qt.Key_Y):
        QTest.keyClick(getattr(tab, target), key, Qt.ControlModifier)
        assert seats_on_disk("A") == before


def test_looking_at_the_desks_saves_nothing(open_tab, monkeypatch):
    tab = open_tab("A")
    monkeypatch.setattr(tab, "save_class_data", lambda: pytest.fail("saved"))
    edit_room(tab, lambda view: (view.select(view.desks), view.select([]), view.set_zoom(2), view.show_whole_class()))


# --- students or desks ------------------------------------------------------

def test_dragging_moves_desks_only_if_desks_are_chosen(open_tab, monkeypatch):
    dragged = []
    monkeypatch.setattr(view_module, "drag_student", lambda source, student_id: dragged.append(student_id))
    tab = open_tab("A", students=1, rows=1, cols=2)
    show(tab)
    drag(tab.view, (0, 0), (3, 0))
    assert dragged == ["s0"] and tab.desks == [(0, 0), (0, 2)] and not tab.room_panel.desk_tools.isVisible()
    edit_room(tab, lambda view: drag(view, (0, 0), (3, 0)))
    assert dragged == ["s0"] and tab.desks == [(0, 2), (3, 0)]
    drag(tab.view, (3, 0), (0, 0))  # "Students" is chosen again
    assert dragged == ["s0", "s0"] and tab.desks == [(0, 2), (3, 0)]


def test_keys_and_double_clicks_change_no_desks_while_students_are_moved(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)
    show(tab)
    for key in (Qt.Key_Delete, Qt.Key_R, Qt.Key_Down, Qt.Key_A):
        QTest.keyClick(tab.view, key)
    mouse(tab.view, QEvent.MouseButtonDblClick, 0, 0)
    mouse(tab.view, QEvent.MouseButtonDblClick, 0.9, 0.9)
    assert tab.desks == [(0, 0), (0, 2)] and tab.desk_angles == {} and tab.view.history == []


def test_switching_clears_the_selection(open_tab):
    tab = open_tab("A")
    tab.seat_clicked(0, 0)
    press(tab, "Desks")
    assert tab.selected_student_id is None and not any(desk.highlighted for desk in tab.view.desks)
    tab.view.select(tab.view.desks)
    press(tab, "Students")
    assert tab.view.selected() == []


def test_arrow_key_after_the_students_button_does_not_switch_to_desks(open_tab):
    tab = open_tab("A")
    show(tab)
    QApplication.setActiveWindow(tab.window())
    press(tab, "Desks")
    use_button(tab, "Students")
    for key in (Qt.Key_Right, Qt.Key_Down):
        QTest.keyClick(tab.window().focusWidget(), key)
    assert tab.room_panel.students_button.isChecked() and not tab.view.moving_desks


def test_long_message_fits_into_a_narrow_window(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=3)
    show(tab)
    tab.window().resize(950, 700)
    press(tab, "Desks")
    tab.view.select([tab.view.desk_at((0, 2))])
    press(tab, "Rotate Right")
    QApplication.processEvents()
    label = tab.room_panel.message_label
    assert "Move the desks away" in label.text() and label.fontMetrics().horizontalAdvance(label.text()) <= label.width()


def test_choosing_a_student_in_the_list_goes_back_to_moving_students(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    show(tab)
    press(tab, "Desks")
    tab.view.select(tab.view.desks)
    choose(tab, "s1")
    assert tab.room_panel.students_button.isChecked() and not tab.view.moving_desks and tab.view.selected() == []
    assert tab.selected_student_id == "s1" == tab.student_id_in_list()
    assert [desk.place for desk in tab.view.desks if desk.highlighted] == [(0, 2)]
    QTest.mouseClick(tab.view.viewport(), Qt.LeftButton, Qt.NoModifier, position_of(tab.view, (0, 4)))
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 4): "s1"}


# --- zoom -------------------------------------------------------------------

def visible_desks(view):
    """How many desks can be seen completely without scrolling."""
    window = view.viewport().rect().adjusted(-1, -1, 1, 1)
    return sum(window.contains(view.mapFromScene(desk.sceneBoundingRect()).boundingRect()) for desk in view.desks)


@pytest.mark.parametrize("rows, cols, room_size", [(1, 1, [2, 2]), (5, 6, [40, 40]), (20, 20, [100, 100])])
def test_whole_class_is_visible_at_first_and_after_a_resize(open_tab, rows, cols, room_size):
    tab = open_tab("A", students=0, rows=rows, cols=cols, room_size=room_size)
    show(tab)
    zoom = tab.view.zoom()
    assert visible_desks(tab.view) == rows * cols and zoom <= view_module.MAX_FITTED_ZOOM
    tab.window().resize(1150, 620)
    QApplication.processEvents()
    assert visible_desks(tab.view) == rows * cols and tab.view.zoom() <= zoom
    edit_room(tab, lambda view: pytest.fail("not all desks") if visible_desks(view) < rows * cols else None)


def test_zoom_stays_until_the_whole_class_is_wanted_again(open_tab):
    tab = open_tab("A", students=0, rows=5, cols=6)
    show(tab)
    view, fitted = tab.view, tab.view.zoom()
    press(tab, "+")
    assert view.zoom() == pytest.approx(fitted * view_module.ZOOM_STEP)
    tab.room_panel.zoom_slider.setValue(200)
    assert view.zoom() == 2 and tab.room_panel.zoom_label.text() == "200%" and visible_desks(view) < 30
    tab.window().resize(1300, 900)
    QApplication.processEvents()
    press(tab, "Desks")
    assert view.zoom() == 2
    press(tab, "Students")
    press(tab, "Whole Class")
    assert visible_desks(view) == 30 and tab.room_panel.zoom_slider.value() == round(view.zoom() * 100)


def test_zoom_has_limits(open_tab):
    view = open_tab("A").view
    for factor in (0.5, 2):
        for _ in range(12):
            view.set_zoom(view.zoom() * factor)
        assert view.zoom() == pytest.approx(view_module.MIN_ZOOM if factor < 1 else view_module.MAX_ZOOM)


def test_new_desk_is_visible_when_zoomed(open_tab):
    tab = open_tab("A", students=0, rows=8, cols=8, room_size=[40, 40])

    def action(view):
        view.set_zoom(2.5)
        view.centerOn(view.desk_at((0, 0)))
        press(tab, "Add Desk")
        (desk,) = view.selected()
        assert desk.place == (16, 0)
        assert view.viewport().rect().contains(view.mapFromScene(desk.sceneBoundingRect().center()))
    edit_room(tab, action)


@pytest.mark.parametrize("mode", ["Students", "Desks"])
def test_window_fits_into_half_a_screen(open_tab, mode):
    tab = open_tab("A")
    show(tab)
    press(tab, mode)
    QApplication.processEvents()
    # The font of the tests is wider than the real one. The seating plan before the canvas moved here needed 1077.
    assert tab.minimumSizeHint().width() < 1080


def wheel(view, delta, modifier):
    position = QPointF(view.viewport().rect().center())
    event = QWheelEvent(position, QPointF(view.viewport().mapToGlobal(position.toPoint())), QPoint(), QPoint(0, delta),
                        Qt.NoButton, modifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(view.viewport(), event)


def test_wheel_zooms_only_with_ctrl(open_tab):
    tab = open_tab("A", students=0, rows=8, cols=8)
    show(tab)
    view, before = tab.view, tab.view.zoom()
    wheel(view, 120, Qt.NoModifier)
    assert view.zoom() == before and visible_desks(view) == 64  # everything is visible, so nothing scrolls
    wheel(view, 120, Qt.ControlModifier)
    assert view.zoom() == pytest.approx(before * view_module.ZOOM_STEP)
    wheel(view, -240, Qt.ControlModifier)
    assert view.zoom() == pytest.approx(before / view_module.ZOOM_STEP)
    view.set_zoom(2)
    zoom, position = view.zoom(), view.verticalScrollBar().value()
    wheel(view, -120, Qt.NoModifier)
    assert view.zoom() == zoom and view.verticalScrollBar().value() > position


def test_clicks_hit_the_right_seat_when_zoomed_and_scrolled(open_tab):
    tab = open_tab("A", students=1, rows=8, cols=8)
    show(tab)
    view = tab.view
    view.set_zoom(2.5)
    for place in ((0, 0), (14, 14)):
        view.centerOn(view.desk_at(place))
        QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, position_of(view, place))
    assert seats_on_disk("A") == {(14, 14): "s0"}


# --- photos -----------------------------------------------------------------

def test_large_photos_are_kept_small_and_read_once(open_tab, tmp_path, monkeypatch):
    tab = open_tab("A", students=2, rows=1, cols=2)
    path = photo_file(tmp_path, 1200, 900)
    for student in tab.students.values():
        student.photo_path = path
    read = []
    monkeypatch.setattr(view_module, "QPixmap", lambda path: read.append(path) or QPixmap(path))
    tab.show_seating()
    tab.assign_student_to_seat("s0", 0, 2)
    assert read == [path]
    for desk in tab.view.desks:
        photo, shape = desk.photo
        assert (photo.width(), photo.height()) == (300, 225) and shape == pytest.approx(4 / 3)


def test_changed_photo_file_is_read_again(open_tab, tmp_path):
    tab = open_tab("A", students=1)
    path = tab.students["s0"].photo_path = photo_file(tmp_path, 60, 60)
    tab.show_seating()
    photo_file(tmp_path, 60, 120)
    os.utime(path, (1, 1))
    tab.show_seating()
    assert tab.view.desk_at((0, 0)).photo[1] == 0.5


@pytest.mark.parametrize("content", [None, b"no picture"])
def test_missing_or_damaged_photo_leaves_the_name(open_tab, tmp_path, content):
    path = tmp_path / "p.png"
    if content:
        path.write_bytes(content)
    tab = open_tab("A", students=1)
    tab.students["s0"].photo_path = str(path)
    tab.show_seating()
    desk = tab.view.desk_at((0, 0))
    assert desk.photo is None and painted(desk)[1] == [("Name0 Surname0", True)]


# --- keys ------------------------------------------------------------------

def use_button(tab, text):
    """Click a button as the mouse does: it gets the focus first."""
    button = next(button for button in tab.findChildren(QPushButton) if button.text() == text)
    button.setFocus()
    button.click()


def test_keys_still_belong_to_the_desks_after_a_button(open_tab):
    tab = open_tab("A")

    def action(view):
        QApplication.setActiveWindow(tab.window())
        use_button(tab, "Add Desk")
        QTest.keyClick(tab.window().focusWidget(), Qt.Key_Down)
        assert (5, 0) in view.state() and (4, 0) not in view.state()
        before = view.state()
        use_button(tab, "Use This Layout")
        assert view.state() != before
        QTest.keyClick(tab.window().focusWidget(), Qt.Key_Z, Qt.ControlModifier)
        assert view.state() == before
    edit_room(tab, action)


@pytest.mark.parametrize("key, modifier", [(Qt.Key_Down, Qt.NoModifier), (Qt.Key_Delete, Qt.NoModifier),
                                           (Qt.Key_Z, Qt.ControlModifier)])
def test_keys_do_nothing_while_a_mouse_button_is_down(open_tab, dialogs, monkeypatch, key, modifier):
    tab = open_tab("A")

    def action(view):
        view.add_desk()
        view.select([view.desk_at((4, 0))])
        before, steps = view.state(), len(view.history)
        with monkeypatch.context() as patch:
            patch.setattr(view_module.QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
            QTest.keyClick(view, key, modifier)
        assert view.state() == before and len(view.history) == steps and dialogs.shown == []
        QTest.keyClick(view, key, modifier)  # with the button up again, the key works
        assert view.state() != before
    edit_room(tab, action)


def hold(view, key, times):
    """Press a key and hold it down, so that it repeats."""
    for i in range(times):
        QApplication.sendEvent(view, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", i > 0))


def test_holding_an_arrow_key_is_one_step_for_undo(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)
    before = tab.desks

    def action(view):
        view.select([view.desk_at((0, 2))])
        hold(view, Qt.Key_Left, 2)  # the other desk is in the way, so nothing moves
        assert view.history == []
        hold(view, Qt.Key_Down, 5)
        assert (5, 2) in view.state() and len(view.history) == 1
        hold(view, Qt.Key_Right, 3)
        hold(view, Qt.Key_R, 2)
        assert (5, 5) in view.state() and len(view.history) == 3
        for desk in ((5, 5), (5, 2), (0, 2)):
            view.undo()
            assert desk in view.state() and not view.angles()
    edit_room(tab, action)
    assert tab.desks == before == reopen("A").desks


@pytest.mark.parametrize("target", ["view", "student_list"])
def test_holding_ctrl_z_or_ctrl_y_is_only_one_step(open_tab, target):
    def hold_ctrl(key):
        for repeated in (False, True, True):
            QApplication.sendEvent(getattr(tab, target), QKeyEvent(QEvent.KeyPress, key, Qt.ControlModifier, "", repeated))

    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s0", 0, 4)
    tab.assign_student_to_seat("s1", 0, 0)
    hold_ctrl(Qt.Key_Z)
    assert seats_on_disk("A") == {(0, 2): "s1", (0, 4): "s0"} and len(tab.view.history) == 1
    tab.view.undo()
    hold_ctrl(Qt.Key_Y)
    assert seats_on_disk("A") == {(0, 2): "s1", (0, 4): "s0"} and len(tab.view.undone) == 1


def test_delete_in_the_student_list_removes_no_desks(open_tab, dialogs):
    tab = open_tab("A")
    press(tab, "Desks")
    tab.view.select(tab.view.desks[:2])
    QTest.keyClick(tab.student_list, Qt.Key_Delete)
    assert len(tab.desks) == 8 and dialogs.shown == []


# --- the mouse and message boxes --------------------------------------------

def lose_focus(view):
    """As if a message box appeared while the mouse button is held down. It takes the release of the button."""
    QApplication.sendEvent(view, QFocusEvent(QEvent.FocusOut, Qt.ActiveWindowFocusReason))


def test_desk_goes_back_if_a_box_appears_while_it_is_dragged(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)

    def action(view):
        desk = view.desk_at((0, 0))
        mouse(view, QEvent.MouseButtonPress, 0, 0)
        mouse(view, QEvent.MouseMove, 2, 0)
        mouse(view, QEvent.MouseMove, 4, 0)
        assert desk.pos() != QPointF(0, 0)
        lose_focus(view)
        assert desk.pos() == QPointF(0, 0) and view.scene().mouseGrabberItem() is None
        drag(view, (0, 2), (4, 2))  # the next drag moves only the desk under the mouse
    edit_room(tab, action)
    assert tab.desks == [(0, 0), (4, 2)] == reopen("A").desks


def test_no_student_is_dragged_after_the_button_was_let_go_over_a_box(open_tab, monkeypatch):
    monkeypatch.setattr(view_module, "drag_student", lambda *args: pytest.fail("dragged"))
    tab = open_tab("A", students=1, rows=1, cols=2)
    show(tab)
    mouse(tab.view, QEvent.MouseButtonPress, 0, 0)
    lose_focus(tab.view)
    mouse(tab.view, QEvent.MouseMove, 3, 0)
    mouse(tab.view, QEvent.MouseButtonPress, 0, 0)
    mouse(tab.view, QEvent.MouseMove, 3, 0, Qt.NoButton)  # the mouse moves without a button
    assert tab.view.pressed is None


def test_other_mouse_buttons_move_nothing(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=2)

    def action(view):
        mouse(view, QEvent.MouseButtonPress, 0, 0, Qt.RightButton)
        mouse(view, QEvent.MouseMove, 4, 0, Qt.RightButton)
        mouse(view, QEvent.MouseButtonRelease, 4, 0, Qt.RightButton)
        mouse(view, QEvent.MouseButtonPress, 0, 0)
        mouse(view, QEvent.MouseMove, 2, 0)
        mouse(view, QEvent.MouseMove, 4, 0)
        mouse(view, QEvent.MouseButtonRelease, 4, 0, Qt.MiddleButton)
        assert view.history == []  # the left button is still down
        mouse(view, QEvent.MouseButtonRelease, 4, 0)
        assert len(view.history) == 1
    edit_room(tab, action)
    assert tab.desks == [(0, 2), (4, 0)]


@pytest.mark.parametrize("change", ["move", "undo", "redo"])
def test_failed_save_after_a_change_of_desks_is_reported(open_tab, dialogs, monkeypatch, change):
    tab = open_tab("A", students=1, rows=1, cols=2)
    view = tab.view
    view.move_desks([view.desk_at((0, 0))], 4, 0)
    if change == "redo":
        view.undo()
    before = seats_on_disk("A")
    with monkeypatch.context() as patch:
        patch.setattr(class_storage, "save", lambda *args: (_ for _ in ()).throw(OSError("disk full")))
        {"undo": view.undo, "redo": view.redo, "move": lambda: view.move_desks([view.desk_at((0, 2))], 4, 4)}[change]()
    assert dialogs.kinds() == ["critical"] and seats_on_disk("A") == before
    assert sorted(view.state()) == tab.desks and seats_on_screen(tab) == tab.seating_arrangement
    assert tab.save_class_data() and reopen("A").desks == tab.desks  # the next save has everything


# --- painting --------------------------------------------------------------

LONG_NAME = "Wolfeschlegelsteinhausenbergerdorff " * 6


def colour_at(widget_image, point):
    return QColor(widget_image.pixel(point)).name()


def test_canvas_paints_taken_free_and_selected_desks(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.students["s1"].surname = LONG_NAME.strip()
    tab.show_seating()

    def action(view):
        view.select([view.desk_at((0, 0))])
        view.set_zoom(1)
        view.centerOn(view.desk_at((0, 2)))  # the floor is much larger than the canvas
        image = view.viewport().grab().toImage()
        corners = [view.mapFromScene(desk.pos() + QPointF(10, 10)) for desk in sorted(view.desks, key=lambda desk: desk.place)]
        assert [colour_at(image, corner) for corner in corners] == ["#ffe5d9", "#d4edda", "#f9f9f9"]
    edit_room(tab, action)


def test_freely_furnished_class_is_painted():
    folder = class_storage.create(class_storage.ClassData("Room", desks=[(0, 1), (1, 3), (3, 0), (5, 4)]))
    tab = reopen("Room")
    show(tab)
    assert not tab.grab().isNull() and visible_desks(tab.view) == 4
    assert len(read_rows(folder.name, "seating_arrangement.csv")) == 4


# --- the plan --------------------------------------------------------------

def test_seats_stand_where_the_desks_are():
    class_storage.create(class_storage.ClassData("Room", desks=[(0, 3), (1, 0), (4, 5)], room_size=(20, 20)))
    places = {desk.number: (desk.x(), desk.y()) for desk in reopen("Room").view.desks}
    assert places == {1: (3 * STEP, 0), 2: (0, STEP), 3: (5 * STEP, 4 * STEP)}


def test_random_arrangement_uses_only_real_desks(open_tab):
    tab = open_tab("A", students=4, rows=1, cols=4, aisle_after_cols=[1], seated=False)
    tab.random_arrangement()
    assert sorted(seats_on_disk("A")) == TWO_ISLANDS


def test_enter_in_a_number_box_changes_nothing(open_tab):
    tab = open_tab("A")

    def action(view):
        before = view.state(), view.floor
        for box in (tab.room_panel.rows_spinbox, tab.room_panel.width_spinbox):
            QTest.keyClick(box, Qt.Key_Return)
        assert (view.state(), view.floor) == before and view.history == []
    edit_room(tab, action)


def test_selecting_a_seat_does_not_squeeze_its_photo(tmp_path):
    desk = DeskItem((0, 0))
    desk.assign_student("s0", Student("Ada", "Example", student_id="s0"), (QPixmap(photo_file(tmp_path)), 1))

    def photo_pixels():
        image = painted(desk)[0]
        return {(x, y) for x in range(40, 160) for y in range(40, 160) if image.pixelColor(x, y).name() == "#ff00ff"}

    before = photo_pixels()
    desk.set_highlighted(True)
    assert photo_pixels() == before
    desk.set_highlighted(False)
    assert len(before) > 1000 and photo_pixels() == before


def test_layout_of_a_desk_is_worked_out_again_only_if_needed():
    desk, student = DeskItem((0, 0)), Student("Ada", "Example", student_id="s0")
    desk.assign_student("s0", student)
    painted(desk)
    contents = desk.contents
    desk.assign_student("s0", student)
    desk.set_highlighted(True)
    assert contents is not None and desk.contents is contents
    student.surname = "Another"
    desk.assign_student("s0", student)
    assert painted(desk)[1] == [("Ada Another", True)]


# --- everything in turn -----------------------------------------------------

def check_everything_agrees(tab, step):
    """The tab, the canvas and the files on disk show the same class."""
    view = tab.view
    here = tab.room_size, tab.desks, tab.desk_angles, tab.seating_arrangement
    assert view.get_room() == here, step
    assert tab.desks == sorted(set(tab.desks)) and set(tab.seating_arrangement) <= set(tab.desks), step
    seated = list(tab.seating_arrangement.values())
    assert set(seated) <= set(tab.students) and len(seated) == len(set(seated)), step
    for desk in view.desks:
        assert desk.scene() is view.scene() and desk.pos() == QPointF(desk.place[1] * STEP, desk.place[0] * STEP), step
        assert desk.rotation() == desk.angle and desk.number == tab.desks.index(desk.place) + 1, step
        student = tab.students.get(desk.student_id)
        assert desk.name == (student.get_seat_name() if student else ""), step
        assert desk.highlighted == (tab.selected_student_id is not None and desk.student_id == tab.selected_student_id), step
    assert sum(isinstance(item, DeskItem) for item in view.scene().items()) == len(view.desks), step
    saved = class_storage.load(tab.folder)
    assert (saved.room_size, saved.desks, saved.angles, saved.seating_arrangement) == here, step
    assert sorted(saved.students) == sorted(tab.students) and saved.ignored_seats == [], step


def random_actions(tab, seed, steps):
    random_ = random.Random(seed)
    view, panel = tab.view, tab.room_panel

    def some_desks():
        view.select(random_.sample(view.desks, min(len(view.desks), random_.choice([1, 1, 2, 4, len(view.desks)]))))

    def key(k, modifier=Qt.NoModifier):
        press(tab, "Desks")
        some_desks()
        QTest.keyClick(view, k, modifier)

    def mouse_drag():
        press(tab, "Desks")
        view.show_whole_class()
        start = random_.choice(view.desks).place
        drag(view, start, (start[0] + random_.randint(-4, 4), start[1] + random_.randint(-4, 4)))

    def turn():
        press(tab, "Desks")
        view.show_whole_class()
        some_desks()
        middle, arm = view.handle().middle, view.handle().arm
        for kind, degrees in ((QEvent.MouseButtonPress, 0), (QEvent.MouseMove, 40), (QEvent.MouseMove, random_.uniform(-180, 180))):
            turn = QTransform().translate(middle.x(), middle.y()).rotate(degrees)
            end = turn.map(QPointF(0, -arm)) - QPointF(STEP, STEP)
            mouse(view, kind, end.y() / STEP, end.x() / STEP)
        assert view.turning
        mouse(view, QEvent.MouseButtonRelease, end.y() / STEP, end.x() / STEP)
        assert not view.turning and not view.desks_in_the_air()

    def seat():
        if tab.students:
            tab.drop_student(random_.choice(sorted(tab.students)), *random_.choice(tab.desks))

    def click():
        view.seat_clicked.emit(*random_.choice(tab.desks))

    def pick():
        if tab.students:
            choose(tab, random_.choice(sorted(tab.students)))

    def remove_student():
        if tab.students and random_.random() < 0.3:
            choose(tab, random_.choice(sorted(tab.students)))
            tab.remove_student_dialog()

    actions = [
        lambda: key(random_.choice([Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right])),
        lambda: key(Qt.Key_R, random_.choice([Qt.NoModifier, Qt.ShiftModifier])),
        lambda: key(Qt.Key_Delete), mouse_drag, mouse_drag, turn, turn, lambda: view.add_desk(), lambda: view.add_desk(),
        lambda: view.set_floor((random_.randint(8, 30), random_.randint(8, 30))),
        lambda: view.use_places(*room.centred(room.LAYOUTS[random_.choice(list(room.LAYOUTS))](
            random_.randint(1, 3), random_.randint(1, 4)), view.floor)),
        seat, seat, seat, click, click, pick, remove_student, tab.random_arrangement, tab.clear_selection,
        view.undo, view.undo, view.undo, view.redo, view.redo,
        lambda: press(tab, random_.choice(["Students", "Desks"])),
        lambda: view.set_zoom(random_.uniform(0.2, 2)), view.show_whole_class,
    ]
    state = random.getstate()
    random.seed(seed)  # random_arrangement() uses the global one; without this a failure could not be repeated
    try:
        for step in range(steps):
            number = random_.randrange(len(actions))
            actions[number]()
            check_everything_agrees(tab, f"seed {seed}, step {step}, action {number}")
    finally:
        random.setstate(state)


def test_random_actions_on_one_tab_keep_canvas_tab_and_files_alike(open_tab):
    tab = open_tab("A", students=7, rows=2, cols=4)
    show(tab)
    random_actions(tab, 1, 150)
