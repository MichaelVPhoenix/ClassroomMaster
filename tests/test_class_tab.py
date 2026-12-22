"""One open class: storage, seating, aisles, photos and students."""
import json

import pytest
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QContextMenuEvent, QDragEnterEvent, QDropEvent, QMouseEvent, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QFrame, QLineEdit, QMessageBox, QPushButton

import ClassTab as class_tab_module
import SeatWidget as seat_module
from SeatWidget import SeatWidget
from Student import Student
from conftest import in_dialog, read_rows, reopen, seats_on_disk, seats_on_screen


def choose(tab, student_id):
    """Click a student in the list."""
    for i in range(tab.student_list.count()):
        item = tab.student_list.item(i)
        if item.data(Qt.UserRole) == student_id:
            tab.student_list.setCurrentItem(item)
            tab.on_student_list_clicked(item)
            return
    raise ValueError(student_id)


# --- storage ---------------------------------------------------------------

def test_save_and_reload(open_tab):
    tab = open_tab("A", students=0, rows=3, cols=5)
    tab.students["z"] = Student("Zoë", "Ng", "Z", "C:/photos/z.jpg", "z")
    tab.assign_student_to_seat("z", 2, 4)
    tab.aisle_after_cols, tab.aisle_after_rows = [1], [0]
    tab.save_class_data()
    again = reopen("A")
    assert (again.rows, again.cols) == (3, 5)
    assert again.students["z"].to_dict() == tab.students["z"].to_dict()
    assert again.seating_arrangement == seats_on_screen(again) == {(2, 4): "z"}
    assert (again.aisle_after_cols, again.aisle_after_rows) == ([1], [0])


def test_classes_saved_before_aisles_still_open(open_tab):
    tab = open_tab("A")
    assert (tab.aisle_after_cols, tab.aisle_after_rows) == ([], [])
    assert len(seats_on_screen(tab)) == 6


# --- seating ---------------------------------------------------------------

def test_place_move_and_swap(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3, seated=False)
    tab.assign_student_to_seat("s0", 0, 0)
    tab.assign_student_to_seat("s1", 0, 1)
    tab.assign_student_to_seat("s0", 0, 2)
    assert seats_on_screen(tab) == {(0, 1): "s1", (0, 2): "s0"}
    tab.assign_student_to_seat("s0", 0, 1)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 1): "s0", (0, 2): "s1"}


def test_placing_on_taken_seat_unseats_the_occupant(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2, seated=False)
    tab.assign_student_to_seat("s0", 0, 0)
    tab.assign_student_to_seat("s1", 0, 0)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 0): "s1"}


def test_click_student_then_seat(open_tab):
    tab = open_tab("A", students=1, seated=False)
    choose(tab, "s0")
    tab.seat_clicked(1, 2)
    assert seats_on_disk("A") == {(1, 2): "s0"}
    assert tab.selected_student_id is None


def test_clicking_the_same_student_twice_cancels(open_tab):
    tab = open_tab("A", students=1, seated=False)
    choose(tab, "s0")
    choose(tab, "s0")
    assert tab.selected_student_id is None


def test_growing_the_grid_keeps_seats(open_tab):
    tab = open_tab("A", rows=2, cols=4)
    before = seats_on_screen(tab)
    tab.cols_spinbox.setValue(6)
    assert len(tab.seat_widgets) == 12
    assert seats_on_screen(tab) == seats_on_disk("A") == before


def test_shrinking_asks_before_students_lose_their_seat(open_tab, dialogs):
    tab = open_tab("A", students=8, rows=2, cols=4)
    dialogs.answer = QMessageBox.No
    tab.cols_spinbox.setValue(3)
    assert dialogs.kinds() == ["question"] and "Name3 Surname3" in dialogs.shown[0][2]
    assert (tab.cols, tab.cols_spinbox.value()) == (4, 4)
    assert len(seats_on_screen(tab)) == len(seats_on_disk("A")) == 8

    dialogs.answer = QMessageBox.Yes
    tab.cols_spinbox.setValue(3)
    assert (tab.cols, len(tab.seat_widgets), len(tab.students)) == (3, 6, 8)
    assert len(seats_on_disk("A")) == 6 and seats_on_screen(tab) == seats_on_disk("A")


def test_shrinking_does_not_ask_when_nobody_loses_a_seat(open_tab, dialogs):
    tab = open_tab("A", students=2, rows=2, cols=4)
    tab.cols_spinbox.setValue(2)
    assert dialogs.shown == [] and tab.cols == 2 and len(seats_on_disk("A")) == 2


def test_random_arrangement_seats_everyone_once(open_tab):
    tab = open_tab("A", students=8, rows=2, cols=4, seated=False)
    tab.random_arrangement()
    assert sorted(seats_on_disk("A").values()) == sorted(tab.students)
    assert seats_on_screen(tab) == seats_on_disk("A")


def test_random_arrangement_refuses_when_too_full(open_tab, dialogs):
    tab = open_tab("A", students=2, rows=1, cols=1, seated=False)
    tab.random_arrangement()
    assert dialogs.kinds() == ["warning"] and seats_on_screen(tab) == {}


def test_remove_from_seating_keeps_the_student(open_tab):
    tab = open_tab("A", students=2)
    choose(tab, "s0")
    tab.remove_from_seating()
    assert seats_on_disk("A") == {(0, 1): "s1"} and "s0" in tab.students


def test_buttons_do_not_act_on_a_student_who_is_no_longer_highlighted(open_tab, dialogs):
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    tab.seat_clicked(0, 0)
    tab.remove_from_seating()
    assert dialogs.kinds() == ["warning"] and seats_on_disk("A") == {(0, 0): "s0"}


def test_only_the_selected_seat_is_highlighted(open_tab):
    def highlighted():
        return [pos for pos, seat in tab.seat_widgets.items() if "#ffe5d9" in seat.styleSheet()]

    tab = open_tab("A", students=2)
    choose(tab, "s1")
    assert highlighted() == [(0, 1)]
    choose(tab, "s0")
    assert highlighted() == [(0, 0)]
    tab.clear_selection()
    assert highlighted() == []


# --- mouse: click, drag and right-click ------------------------------------

def mouse(seat, kind, x, y):
    """Send a mouse event with the left button to a seat."""
    button = Qt.NoButton if kind == QEvent.MouseMove else Qt.LeftButton
    held = Qt.NoButton if kind == QEvent.MouseButtonRelease else Qt.LeftButton
    QApplication.sendEvent(seat, QMouseEvent(kind, QPointF(x, y), button, held, Qt.NoModifier))


@pytest.fixture
def drop_on(monkeypatch):
    """drop_on(seat): the next drag ends on this seat, as if the user had let go there."""
    def choose_seat(seat):
        def exec_(drag, *actions):
            assert seat.acceptDrops()
            enter = QDragEnterEvent(QPoint(5, 5), Qt.MoveAction, drag.mimeData(), Qt.LeftButton, Qt.NoModifier)
            seat.dragEnterEvent(enter)
            assert enter.isAccepted()
            seat.dropEvent(QDropEvent(QPointF(5, 5), Qt.MoveAction, drag.mimeData(), Qt.LeftButton, Qt.NoModifier))
            return Qt.MoveAction
        monkeypatch.setattr(seat_module.QDrag, "exec_", exec_)
    return choose_seat


def test_drag_from_the_list_to_a_seat(open_tab, drop_on):
    tab = open_tab("A", students=2, seated=False)
    drop_on(tab.seat_widgets[(1, 2)])
    tab.student_list.setCurrentRow(1)
    tab.student_list.startDrag(Qt.MoveAction)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(1, 2): "s1"}
    assert tab.student_list.count() == 2 and tab.selected_student_id is None


def test_drag_from_seat_to_seat_swaps(open_tab, drop_on):
    tab = open_tab("A", students=2, rows=1, cols=3)
    drop_on(tab.seat_widgets[(0, 1)])
    seat = tab.seat_widgets[(0, 0)]
    mouse(seat, QEvent.MouseButtonPress, 10, 10)
    mouse(seat, QEvent.MouseMove, 60, 60)
    mouse(seat, QEvent.MouseButtonRelease, 60, 60)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 0): "s1", (0, 1): "s0"}
    assert tab.selected_student_id is None, "a drag must not count as a click too"


def test_after_a_drag_that_misses_the_seats_nobody_is_selected(open_tab, monkeypatch):
    monkeypatch.setattr(seat_module.QDrag, "exec_", lambda drag, *actions: Qt.IgnoreAction)
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    tab.student_list.setCurrentRow(1)
    tab.student_list.startDrag(Qt.MoveAction)
    tab.seat_clicked(0, 0)
    assert tab.selected_student_id is None and seats_on_disk("A") == {}


def test_a_click_may_wobble_a_little(open_tab):
    tab = open_tab("A", students=1)
    seat = tab.seat_widgets[(0, 0)]
    mouse(seat, QEvent.MouseButtonPress, 10, 10)
    mouse(seat, QEvent.MouseMove, 12, 11)
    mouse(seat, QEvent.MouseButtonRelease, 12, 11)
    assert tab.selected_student_id == "s0"


def test_right_click_menu_unseats_the_student(open_tab, monkeypatch):
    menus = []

    def exec_(menu, position):
        menus.append([action.text() for action in menu.actions()])
        return menu.actions()[0]
    monkeypatch.setattr(seat_module.QMenu, "exec_", exec_)
    tab = open_tab("A", students=2)
    for position in ((0, 0), (1, 1)):  # the second seat is empty and has no menu
        QApplication.sendEvent(tab.seat_widgets[position], QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(5, 5)))
    assert menus == [["Remove from Seating Plan"]]
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 1): "s1"} and "s0" in tab.students


# --- students --------------------------------------------------------------

def test_list_is_sorted_and_numbered(open_tab):
    tab = open_tab("A", students=0)
    for sid, name in (("1", "zed"), ("2", "Amy")):
        tab.students[sid] = Student(name, "X", student_id=sid)
    tab.update_student_list()
    assert [tab.student_list.item(i).text() for i in range(2)] == ["1. Amy X", "2. zed X"]


def test_remove_student(open_tab, dialogs):
    tab = open_tab("A", students=2)
    choose(tab, "s0")
    tab.remove_student_dialog()
    assert dialogs.kinds() == ["question"]
    assert [row[0] for row in read_rows("A", "students.csv")] == ["s1"]
    assert seats_on_disk("A") == {(0, 1): "s1"}


@pytest.mark.parametrize("action", ["remove_student_dialog", "edit_student_dialog", "remove_from_seating"])
def test_actions_need_a_selected_student(open_tab, dialogs, action):
    getattr(open_tab("A"), action)()
    assert dialogs.kinds() == ["warning"]


def test_edit_student_keeps_id_and_seat(open_tab, monkeypatch):
    class FakeDialog:
        def __init__(self, student=None, parent=None): pass
        def exec_(self): return QDialog.Accepted
        def get_student(self): return Student("New", "Name", student_id="other")

    monkeypatch.setattr(class_tab_module, "StudentDialog", FakeDialog)
    tab = open_tab("A", students=1)
    choose(tab, "s0")
    tab.edit_student_dialog()
    assert read_rows("A", "students.csv")[0][:3] == ["s0", "New", "Name"]
    assert seats_on_disk("A") == {(0, 0): "s0"}


def test_seat_shows_name_and_position(open_tab):
    tab = open_tab("A", students=1)
    assert tab.seat_widgets[(0, 0)].toolTip() == "Name0 Surname0"
    assert tab.seat_widgets[(1, 2)].text() == "Seat\n2-3"


# --- photos ----------------------------------------------------------------

@pytest.mark.parametrize("filename", ["s0.jpg", "Name0_Surname0.png", "Surname0 Name0.jpeg", "Name0Surname0.gif"])
def test_auto_assign_photo_names(open_tab, tmp_path, filename):
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / filename).write_bytes(b"")
    tab = open_tab("A", students=1)
    tab.photo_folder_path = str(photos)
    tab.auto_assign_photos()
    assert read_rows("A", "students.csv")[0][4] == str(photos / filename)


def test_photo_seat_is_not_squeezed_after_it_was_selected(open_tab, tmp_path):
    photo = QPixmap(80, 100)
    photo.fill(Qt.blue)
    photo.save(str(tmp_path / "p.png"))
    tab = open_tab("A", students=1)
    tab.students["s0"].photo_path = str(tmp_path / "p.png")
    tab.apply_seating_arrangement()
    seat = tab.seat_widgets[(0, 0)]
    before = seat.styleSheet()
    choose(tab, "s0")
    tab.clear_selection()
    assert seat.has_photo and "padding" not in before and seat.styleSheet() == before


def test_auto_assign_needs_a_folder(open_tab, dialogs):
    open_tab("A").auto_assign_photos()
    assert dialogs.kinds() == ["warning"]


# --- aisles ----------------------------------------------------------------

def test_aisles_shift_the_seats_behind_them(open_tab):
    tab = open_tab("A", rows=2, cols=6, aisle_after_cols=[1, 3], aisle_after_rows=[0])
    assert [tab._col_to_grid_col(c) for c in range(6)] == [0, 1, 3, 4, 6, 7]
    assert [tab._row_to_grid_row(r) for r in range(2)] == [0, 2]
    layout = tab.grid_layout
    assert layout.itemAtPosition(2, 7).widget() is tab.seat_widgets[(1, 5)]
    for row, col in ((0, 2), (2, 5), (1, 0)):
        widget = layout.itemAtPosition(row, col).widget()
        assert isinstance(widget, QFrame) and not isinstance(widget, SeatWidget)
    assert len(seats_on_screen(tab)) == 6


def apply_aisles(tab, cols, rows):
    def fill(dialog):
        for edit, text in zip(dialog.findChildren(QLineEdit), (cols, rows)):
            edit.setText(text)
        next(b for b in dialog.findChildren(QPushButton) if b.text() == "Apply").click()
    in_dialog(fill)
    tab.open_aisle_settings()


def test_aisle_dialog_saves_sorted_unique_values(open_tab):
    tab = open_tab("A", rows=3, cols=6)
    apply_aisles(tab, "4, 2,4", "1")  # counted from 1 on the screen, from 0 in the file
    saved = json.loads(open("classes/A/settings.json", encoding="utf-8").read())
    assert (saved["aisle_after_cols"], saved["aisle_after_rows"]) == ([1, 3], [0])
    assert len(seats_on_screen(tab)) == 6


@pytest.mark.parametrize("text", ["x", "0", "6", "-1", "1.5"])
def test_aisle_dialog_rejects_bad_values(open_tab, dialogs, text):
    tab = open_tab("A", rows=3, cols=6)
    apply_aisles(tab, text, "")
    assert dialogs.kinds() == ["warning"] and tab.aisle_after_cols == []


def test_aisle_dialog_rejects_a_bad_row_and_keeps_both_lists(open_tab, dialogs):
    tab = open_tab("A", rows=3, cols=6)
    apply_aisles(tab, "2", "3")
    assert dialogs.kinds() == ["warning"]
    assert (tab.aisle_after_cols, tab.aisle_after_rows) == ([], [])


def test_aisle_dialog_shows_and_removes_the_current_aisles(open_tab):
    tab = open_tab("A", rows=2, cols=6, aisle_after_cols=[1, 3], aisle_after_rows=[0])
    shown = []
    in_dialog(lambda d: shown.extend(edit.text() for edit in d.findChildren(QLineEdit)))
    tab.open_aisle_settings()
    assert shown == ["2, 4", "1"]
    apply_aisles(tab, "", "")
    assert tab.visible_aisles() == ([], []) and tab.grid_layout.count() == 12
    assert len(seats_on_screen(tab)) == 6


def test_aisles_return_when_the_grid_grows_again(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=4, aisle_after_cols=[0, 2])
    tab.cols_spinbox.setValue(2)
    assert tab.visible_aisles() == ([0], []) and tab.grid_layout.count() == 3
    tab.cols_spinbox.setValue(4)
    assert tab.visible_aisles() == ([0, 2], []) and tab.grid_layout.count() == 6


def test_aisle_settings_button_opens_the_dialog(open_tab):
    tab = open_tab("A")
    titles = []
    in_dialog(lambda d: titles.append(d.windowTitle()))
    next(b for b in tab.findChildren(QPushButton) if b.text() == "Aisle Settings").click()
    assert titles == ["Aisle / Path Settings"]


@pytest.mark.parametrize("seated, asked", [(True, ["question"]), (False, [])])
def test_random_arrangement_asks_only_if_someone_is_seated(open_tab, dialogs, monkeypatch, seated, asked):
    monkeypatch.setattr("random.shuffle", list.reverse)
    tab = open_tab("A", seated=seated)
    before = seats_on_disk("A")
    tab.random_arrangement()  # the answer is Yes
    assert dialogs.kinds() == asked
    assert seats_on_disk("A") != before and sorted(seats_on_disk("A").values()) == [f"s{i}" for i in range(6)]


# --- keys in the student list ----------------------------------------------

def test_arrow_key_then_a_seat_places_the_highlighted_student(open_tab):
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    QTest.keyClick(tab.student_list, Qt.Key_Down)
    tab.seat_clicked(1, 1)
    assert seats_on_disk("A") == {(1, 1): "s1"}


def test_a_key_that_moves_nothing_keeps_the_selection(open_tab):
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    QTest.keyClick(tab.student_list, Qt.Key_Up)
    assert tab.selected_student_id == "s0"
