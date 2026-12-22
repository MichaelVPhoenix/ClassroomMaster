"""Where desks can stand, and the window in which the user moves them."""
import pytest
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QColor, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton

import class_storage
import RoomEditor as editor_module
import room
from SeatWidget import STEP_HEIGHT, STEP_WIDTH
from conftest import in_dialog, make_class, read_rows, reopen, seats_on_disk, seats_on_screen

TWO_ISLANDS = [(0, 0), (0, 2), (0, 5), (0, 7)]


def from_corner(desks):
    """The same desks, or {desk: student_id}, moved to the upper left corner."""
    top, left = min(row for row, _ in desks), min(col for _, col in desks)
    moved = [(row - top, col - left) for row, col in desks]
    return dict(zip(moved, desks.values())) if isinstance(desks, dict) else moved


def press(window, text):
    next(button for button in window.findChildren(QPushButton) if button.text() == text).click()


def edit_room(tab, action, finish="Done"):
    """Open the room editor of this class, run action(view), and press a button to close it."""
    def run(editor):
        action(editor.view)
        press(editor, finish)
    in_dialog(run)
    press(tab, "Edit Room")


def desk_at(view, place):
    return next(desk for desk in view.desks if desk.place == place)


def mouse(view, kind, row, col, button=Qt.LeftButton):
    """A mouse event in the middle of a desk that would stand at this place. Fractions of steps are fine."""
    position = view.mapFromScene(QPointF((col + 1) * STEP_WIDTH, (row + 1) * STEP_HEIGHT))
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
    assert [col for _, col in room.LAYOUTS["Islands of 6"](1, 4)] == [0, 2, 4, 7]
    assert sorted(room.LAYOUTS["U-shape"](2, 3)) == [(0, 0), (0, 4), (2, 0), (2, 2), (2, 4)]


def test_free_place_fills_a_gap_before_it_starts_a_new_row():
    assert room.free_place([(0, 0), (0, 4)], (10, 10)) == (0, 2)
    assert room.free_place([(0, 0), (0, 2)], (10, 10)) == (2, 0)
    assert room.free_place([(4, 0), (4, 2)], (6, 4)) == (0, 0)  # no space for a new row, but in front
    assert room.free_place(room.LAYOUTS["Rows"](3, 3), (6, 6)) is None


def test_room_without_a_size_gets_space_on_every_side():
    floor, desks = room.furnished([(0, 0), (0, 3)], None)
    assert floor == (2 + 2 * room.MARGIN, 6 + 2 * room.MARGIN) and desks == [(4, 4), (4, 7)]
    assert room.furnished([(0, 0), (0, 3)], (10, 20)) == ((10, 20), [(0, 0), (0, 3)])  # chosen: nothing moves
    assert room.furnished([(0, 0), (6, 11)], (4, 20)) == ((8, 20), [(0, 0), (6, 11)])  # no desk stands outside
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
        assert desk_at(view, (0, 0)).pos() == QPointF(0, 0)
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
        view.select([desk_at(view, (0, 0))])
        QTest.keyClick(view, Qt.Key_Down)
        QTest.keyClick(view, Qt.Key_Right)  # still beside the other desk's corner: not possible
    edit_room(tab, action)
    assert seats_on_disk("A") == {(1, 0): "s0"}


def test_desks_stop_at_the_wall(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=4, room_size=[6, 20])

    def action(view):
        view.select([desk_at(view, (0, 4)), desk_at(view, (0, 6))])
        view.move_desks(view.selected(), 50, 50)
        assert sorted(view.state()) == [(0, 0), (0, 2), (4, 16), (4, 18)]  # side by side as before
        view.move_desks(view.selected(), -50, 0)
    edit_room(tab, action)
    assert tab.desks == [(0, 0), (0, 2), (0, 16), (0, 18)]


# --- the size of the room --------------------------------------------------

def resize_room(tab, width=None, depth=None, finish="Done"):
    def run(editor):
        for box, value in ((editor.width_spinbox, width), (editor.depth_spinbox, depth)):
            if value is not None:
                box.setValue(value)
        resize_room.shown = (editor.width_spinbox.value(), editor.depth_spinbox.value())
        resize_room.message = editor.message_label.text()
        press(editor, finish)
    in_dialog(run)
    tab.edit_room()


def test_room_size_is_saved(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=4)
    before = tab.desks
    resize_room(tab, width=50, depth=12)
    assert reopen("A").room_size == tab.room_size == (24, 100) and tab.desks == before
    resize_room(reopen("A"), finish="Cancel")
    assert resize_room.shown == (50, 12)


def test_smaller_room_pushes_the_desks_inside(open_tab):
    class_storage.create(class_storage.ClassData("Room", [(6, 4), (6, 30)], room_size=(20, 40)))
    tab = reopen("Room")
    resize_room(tab, width=14, depth=3)
    assert tab.room_size == (6, 28) and tab.desks == [(4, 0), (4, 26)]


def test_room_cannot_get_smaller_than_its_desks(open_tab):
    tab = open_tab("A", students=0, rows=2, cols=4)
    resize_room(tab, width=3)
    assert resize_room.shown == (20, 20) and "4 desks wide and 2 deep" in resize_room.message
    assert tab.room_size == (40, 40)


def test_typed_size_counts_once_when_the_box_is_left(open_tab):
    tab = open_tab("A", students=0, rows=1, cols=1)  # the room could be 1 desk wide, so "1" alone would count

    def run(editor):
        QApplication.setActiveWindow(editor)  # without it no focus moves, offscreen
        box = editor.width_spinbox
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, "12")
        assert editor.view.floor == (40, 40) and editor.view.history == []
        next(button for button in editor.findChildren(QPushButton) if button.text() == "Done").setFocus()
        assert editor.view.floor == (40, 24) and len(editor.view.history) == 1
        press(editor, "Done")
    in_dialog(run)
    tab.edit_room()
    assert tab.room_size == (40, 24)


def test_undo_brings_the_old_size_back(open_tab):
    tab = open_tab("A")

    def run(editor):
        editor.width_spinbox.setValue(30)
        editor.view.undo()
        assert editor.view.floor == (40, 40) and editor.width_spinbox.value() == 20
        press(editor, "Cancel")
    in_dialog(run)
    tab.edit_room()


def test_changing_only_the_size_is_a_change(open_tab, dialogs):
    tab = open_tab("A")
    dialogs.answer = QMessageBox.Yes
    resize_room(tab, width=30, finish="Cancel")
    assert dialogs.kinds() == ["question"] and tab.room_size == (40, 40)


def test_class_without_a_size_keeps_its_file_until_something_changes(open_tab, monkeypatch):
    tab = open_tab("A", room_size=None)
    monkeypatch.setattr(tab, "save_class_data", lambda: pytest.fail("saved"))
    edit_room(tab, lambda view: None)
    assert tab.room_size is None and min(tab.desks) == (0, 0)


# --- adding and removing desks ---------------------------------------------

def test_double_click_on_the_floor_adds_a_desk(open_tab):
    tab = open_tab("A", students=1, rows=1, cols=1)
    edit_room(tab, lambda view: mouse(view, QEvent.MouseButtonDblClick, 0.2, 3.1))
    assert tab.desks == [(0, 0), (0, 3)] and tab.seat_widgets[(0, 3)].text() == "Seat\n2"


@pytest.mark.parametrize("answer, desks", [(QMessageBox.Yes, 1), (QMessageBox.No, 2)])
def test_removing_a_taken_desk_asks(open_tab, dialogs, answer, desks):
    tab = open_tab("A", students=1, rows=1, cols=2)
    dialogs.answer = answer

    def action(view):
        view.select([desk_at(view, (0, 0))])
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
    def run(editor):
        editor.layout_box.setCurrentText(name)
        editor.rows_spinbox.setValue(rows)
        editor.cols_spinbox.setValue(cols)
        press(editor, "Use This Layout")
        press(editor, "Done")
    in_dialog(run)
    tab.edit_room()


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
    in_dialog(lambda editor: (editor.copy_room(), editor.accept()))
    tab.edit_room()
    assert tab.desks == TWO_ISLANDS and tab.room_size == (10, 30)
    assert seats_on_disk("A") == {(0, 0): "s0", (0, 2): "s1"}
    assert seats_on_disk("B") == {(0, 0): "b0", (0, 2): "b1", (0, 5): "b2"}


def test_room_of_a_damaged_class_is_not_copied(open_tab, dialogs):
    (make_class("B") / "settings.json").write_text("{", encoding="utf-8")
    tab = open_tab("A")
    dialogs.item = ("B", True)
    in_dialog(lambda editor: (editor.copy_room(), editor.accept()))
    tab.edit_room()
    assert dialogs.kinds() == ["warning"] and len(tab.desks) == 8


# --- undo, cancel and done -------------------------------------------------

def test_undo_takes_back_one_step_at_a_time(open_tab):
    tab = open_tab("A")
    before = (list(tab.desks), dict(tab.seating_arrangement))

    def action(view):
        first = view.state()
        view.add_desk()
        second = view.state()
        view.use_places((8, 12), TWO_ISLANDS + [(4, 0), (4, 2)])
        QTest.keyClick(view, Qt.Key_Z, Qt.ControlModifier)
        assert view.state() == second
        view.undo()
        assert view.state() == first
        view.undo()  # nothing left
        assert view.state() == first
    edit_room(tab, action)
    assert (tab.desks, tab.seating_arrangement) == before


@pytest.mark.parametrize("answers, asked", [([QMessageBox.Yes], 1), ([QMessageBox.No, QMessageBox.Yes], 2)])
def test_cancel_asks_before_changes_are_lost(open_tab, dialogs, answers, asked):
    tab = open_tab("A")

    def run(editor):
        editor.view.add_desk()
        for dialogs.answer in answers:
            press(editor, "Cancel")
    in_dialog(run)
    tab.edit_room()
    assert dialogs.kinds() == ["question"] * asked and len(tab.desks) == len(reopen("A").desks) == 8


def test_cancel_without_changes_asks_nothing(open_tab, dialogs):
    edit_room(open_tab("A"), lambda view: None, finish="Cancel")
    assert dialogs.shown == []


def test_done_without_changes_saves_nothing(open_tab, monkeypatch):
    tab = open_tab("A")
    monkeypatch.setattr(tab, "save_class_data", lambda: pytest.fail("saved"))
    edit_room(tab, lambda view: None)


def test_enter_in_a_number_box_changes_nothing(open_tab):
    tab = open_tab("A")

    def run(editor):
        QTest.keyClick(editor.rows_spinbox, Qt.Key_Return)
        assert editor.isVisible() and editor.view.history == []
    in_dialog(run)
    tab.edit_room()


# --- keys ------------------------------------------------------------------

def use_button(editor, text):
    """Click a button as the mouse does: it gets the focus first."""
    button = next(button for button in editor.findChildren(QPushButton) if button.text() == text)
    button.setFocus()
    button.click()


def test_keys_still_belong_to_the_desks_after_a_button(open_tab):
    tab = open_tab("A")

    def run(editor):
        use_button(editor, "Add Desk")
        QTest.keyClick(editor.focusWidget(), Qt.Key_Down)
        assert (5, 0) in editor.view.state() and (4, 0) not in editor.view.state()
        before = editor.view.state()
        use_button(editor, "Use This Layout")
        assert editor.view.state() != before
        QTest.keyClick(editor.focusWidget(), Qt.Key_Z, Qt.ControlModifier)
        assert editor.view.state() == before
    in_dialog(run)
    tab.edit_room()


@pytest.mark.parametrize("key, modifier", [(Qt.Key_Down, Qt.NoModifier), (Qt.Key_Delete, Qt.NoModifier),
                                           (Qt.Key_Z, Qt.ControlModifier)])
def test_keys_do_nothing_while_a_mouse_button_is_down(open_tab, dialogs, monkeypatch, key, modifier):
    tab = open_tab("A")

    def action(view):
        view.add_desk()
        view.select([desk_at(view, (4, 0))])
        before, steps = view.state(), len(view.history)
        with monkeypatch.context() as patch:
            patch.setattr(editor_module.QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
            QTest.keyClick(view, key, modifier)
        assert view.state() == before and len(view.history) == steps and dialogs.shown == []
        QTest.keyClick(view, key, modifier)  # with the button up again, the key works
        assert view.state() != before
    edit_room(tab, action)


# --- painting --------------------------------------------------------------

LONG_NAME = "Wolfeschlegelsteinhausenbergerdorff " * 6


def colour_at(widget_image, point):
    return QColor(widget_image.pixel(point)).name()


def test_editor_paints_taken_free_and_selected_desks(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.students["s1"].surname = LONG_NAME.strip()

    def action(view):
        view.select([desk_at(view, (0, 0))])
        image = view.window().grab().toImage()
        corners = [view.viewport().mapTo(view.window(), view.mapFromScene(desk.pos() + QPointF(10, 10)))
                   for desk in sorted(view.desks, key=lambda desk: desk.place)]
        assert [colour_at(image, corner) for corner in corners] == ["#ffe5d9", "#d4edda", "#f9f9f9"]
    edit_room(tab, action)


def test_freely_furnished_class_is_painted(open_tab):
    folder = class_storage.create(class_storage.ClassData("Room", desks=[(0, 1), (1, 3), (3, 0), (5, 4)]))
    tab = reopen("Room")
    tab.resize(900, 600)
    assert not tab.grab().isNull()
    image = tab.room_widget.grab().toImage()
    assert (image.width(), image.height()) == (6 * STEP_WIDTH, 7 * STEP_HEIGHT)
    assert len(read_rows(folder.name, "seating_arrangement.csv")) == 4


# --- the plan --------------------------------------------------------------

def test_seats_stand_where_the_desks_are(open_tab):
    class_storage.create(class_storage.ClassData("Room", desks=[(0, 3), (1, 0), (4, 5)]))
    tab = reopen("Room")
    places = {seat.text(): (seat.x(), seat.y()) for seat in tab.seat_widgets.values()}
    assert places == {"Seat\n1": (3 * STEP_WIDTH, 0), "Seat\n2": (0, STEP_HEIGHT), "Seat\n3": (5 * STEP_WIDTH, 4 * STEP_HEIGHT)}
    assert (tab.room_widget.width(), tab.room_widget.height()) == (7 * STEP_WIDTH, 6 * STEP_HEIGHT)


def test_random_arrangement_uses_only_real_desks(open_tab):
    tab = open_tab("A", students=4, rows=1, cols=4, aisle_after_cols=[1], seated=False)
    tab.random_arrangement()
    assert sorted(seats_on_disk("A")) == TWO_ISLANDS
