"""One open class: storage, seating, photos and students."""
import pytest
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QContextMenuEvent, QDragEnterEvent, QDropEvent, QMouseEvent, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog

import ClassTab as class_tab_module
import SeatWidget as seat_module
from SeatWidget import SeatWidget
from Student import Student
from conftest import read_rows, reopen, seats_on_disk, seats_on_screen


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
    tab.assign_student_to_seat("z", 4, 8)
    again = reopen("A")
    assert again.desks == tab.desks and len(again.desks) == 15
    assert again.students["z"].to_dict() == tab.students["z"].to_dict()
    assert again.seating_arrangement == seats_on_screen(again) == {(4, 8): "z"}


# --- seating ---------------------------------------------------------------

def test_place_move_and_swap(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=3, seated=False)
    tab.assign_student_to_seat("s0", 0, 0)
    tab.assign_student_to_seat("s1", 0, 2)
    tab.assign_student_to_seat("s0", 0, 4)
    assert seats_on_screen(tab) == {(0, 2): "s1", (0, 4): "s0"}
    tab.assign_student_to_seat("s0", 0, 2)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 2): "s0", (0, 4): "s1"}


def test_placing_on_taken_seat_unseats_the_occupant(open_tab):
    tab = open_tab("A", students=2, rows=1, cols=2, seated=False)
    tab.assign_student_to_seat("s0", 0, 0)
    tab.assign_student_to_seat("s1", 0, 0)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 0): "s1"}


def test_click_student_then_seat(open_tab):
    tab = open_tab("A", students=1, seated=False)
    choose(tab, "s0")
    tab.seat_clicked(2, 4)
    assert seats_on_disk("A") == {(2, 4): "s0"}
    assert tab.selected_student_id is None


def test_clicking_the_same_student_twice_cancels(open_tab):
    tab = open_tab("A", students=1, seated=False)
    choose(tab, "s0")
    choose(tab, "s0")
    assert tab.selected_student_id is None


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
    assert seats_on_disk("A") == {(0, 2): "s1"} and "s0" in tab.students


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
    assert highlighted() == [(0, 2)]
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
    drop_on(tab.seat_widgets[(2, 4)])
    tab.student_list.setCurrentRow(1)
    tab.student_list.startDrag(Qt.MoveAction)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(2, 4): "s1"}
    assert tab.student_list.count() == 2 and tab.selected_student_id is None


def test_drag_from_seat_to_seat_swaps(open_tab, drop_on):
    tab = open_tab("A", students=2, rows=1, cols=3)
    drop_on(tab.seat_widgets[(0, 2)])
    seat = tab.seat_widgets[(0, 0)]
    mouse(seat, QEvent.MouseButtonPress, 10, 10)
    mouse(seat, QEvent.MouseMove, 60, 60)
    mouse(seat, QEvent.MouseButtonRelease, 60, 60)
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 0): "s1", (0, 2): "s0"}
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
    for position in ((0, 0), (2, 2)):  # the second seat is empty and has no menu
        QApplication.sendEvent(tab.seat_widgets[position], QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(5, 5)))
    assert menus == [["Remove from Seating Plan"]]
    assert seats_on_screen(tab) == seats_on_disk("A") == {(0, 2): "s1"} and "s0" in tab.students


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
    assert seats_on_disk("A") == {(0, 2): "s1"}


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
    assert tab.seat_widgets[(2, 4)].text() == "Seat\n7"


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


@pytest.mark.parametrize("seated, asked", [(True, ["question"]), (False, [])])
def test_random_arrangement_asks_only_if_someone_is_seated(open_tab, dialogs, monkeypatch, seated, asked):
    monkeypatch.setattr("random.sample", lambda desks, count: desks[::-1][:count])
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
    tab.seat_clicked(2, 2)
    assert seats_on_disk("A") == {(2, 2): "s1"}


def test_a_key_that_moves_nothing_keeps_the_selection(open_tab):
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    QTest.keyClick(tab.student_list, Qt.Key_Up)
    assert tab.selected_student_id == "s0"
