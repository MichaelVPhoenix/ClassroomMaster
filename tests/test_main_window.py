"""Creating, opening, closing, deleting and importing classes."""
import _winapi
import json
import os
import stat

import pytest
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QCloseEvent, QMouseEvent
from PyQt5.QtWidgets import QApplication, QDialog, QMessageBox, QPushButton

import MainWindow as main_window_module
import class_storage
from conftest import make_class, read_rows, seats_on_disk
from html_parser import HTMLClassParser

HEADERS = ["School ID", "Surname", "Preferred Name", "Forename (Firstname)", "Photo Path"]


def class_data(*names):
    return {"headers": HEADERS, "students": [[str(i), n, "", "First", ""] for i, n in enumerate(names)]}


def tab_names(window):
    return [window.tab_widget.tabText(i).replace("&&", "&") for i in range(window.tab_widget.count())][1:]


def new_class(window, monkeypatch, name, rows, cols):
    class FakeDialog:
        def __init__(self, parent): pass
        def exec_(self): return QDialog.Accepted
        def get_class_info(self): return {"name": name, "rows": rows, "cols": cols}
    monkeypatch.setattr(main_window_module, "NewClassDialog", FakeDialog)
    window.new_class()


def test_new_class_saves_its_grid(window, monkeypatch):
    new_class(window, monkeypatch, "7B", 3, 8)
    assert tab_names(window) == ["7B"]
    assert len(read_rows("7B", "seating_arrangement.csv")) == 24


def test_opening_twice_reuses_the_tab(window):
    make_class("7B")
    window.open_class("7B")
    window.open_class("7B")
    assert tab_names(window) == ["7B"]


def test_open_dialog_uses_the_display_name(window, dialogs):
    make_class("Maths & Art", folder="Maths  Art")
    dialogs.item = ("Maths & Art", True)
    window.open_class_dialog()
    assert tab_names(window) == ["Maths & Art"]
    assert len(window.tab_widget.currentWidget().students) == 6


def test_closing_a_tab_saves_it(window):
    make_class("7B")
    window.open_class("7B")
    window.tab_widget.currentWidget().students["s0"].name = "Changed"
    window.close_class_tab(1)
    assert tab_names(window) == [] and read_rows("7B", "students.csv")[0][1] == "Changed"


def test_opening_a_missing_folder_is_reported(window, dialogs):
    window.open_class("gone")
    assert dialogs.kinds() == ["critical"] and tab_names(window) == [] and os.listdir("classes") == []


def test_classes_with_the_same_name_can_be_open_together(window, dialogs):
    make_class("10A", folder="first")
    make_class("10A", students=2, folder="second")
    for label in ("10A (folder first)", "10A (folder second)"):
        dialogs.item = (label, True)
        window.open_class_dialog()
    assert tab_names(window) == ["10A", "10A"]
    assert [len(tab.students) for tab in window.class_tabs()] == [6, 2]


@pytest.fixture
def broken_save(monkeypatch):
    def fail(*args):
        raise PermissionError("locked")
    return lambda: monkeypatch.setattr(class_storage, "save", fail)


@pytest.mark.parametrize("answer, left", [(QMessageBox.Yes, []), (QMessageBox.No, ["7B"])])
def test_closing_a_tab_asks_when_saving_fails(window, dialogs, broken_save, answer, left):
    make_class("7B")
    window.open_class("7B")
    broken_save()
    dialogs.answer = answer
    window.close_class_tab(1)
    assert dialogs.kinds() == ["critical", "question"] and tab_names(window) == left


@pytest.mark.parametrize("answer, closes", [(QMessageBox.Yes, True), (QMessageBox.No, False)])
def test_closing_the_program_asks_when_saving_fails(window, dialogs, broken_save, answer, closes):
    make_class("7B")
    window.open_class("7B")
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() and dialogs.shown == []
    broken_save()
    dialogs.answer = answer
    window.closeEvent(event)
    assert event.isAccepted() is closes and dialogs.kinds() == ["critical", "question"]


def test_save_all_reports_success_only_if_everything_was_saved(window, dialogs, broken_save):
    for name in ("7B", "8B"):
        make_class(name)
        window.open_class(name)
    window.save_all_classes()
    assert dialogs.kinds() == ["information"] and "2 classes" in dialogs.shown[0][2]
    broken_save()
    window.save_all_classes()
    assert dialogs.kinds() == ["information", "critical", "critical"]


def test_home_tab_cannot_be_closed(window):
    window.close_class_tab(0)
    assert window.tab_widget.count() == 1


@pytest.mark.parametrize("answer, left", [(QMessageBox.Yes, []), (QMessageBox.No, ["7B"])])
def test_delete_class_asks_first(window, dialogs, answer, left):
    make_class("7B")
    window.open_class("7B")
    dialogs.item, dialogs.answer = ("7B", True), answer
    window.delete_class_dialog()
    assert os.listdir("classes") == left and tab_names(window) == left


def test_rename_moves_the_folder(open_tab, window, dialogs):
    tab = open_tab("7B")
    dialogs.text = ("8B", True)
    tab.rename_class()
    assert os.listdir("classes") == ["8B"] and tab_names(window) == ["8B"]
    assert len(read_rows("8B", "students.csv")) == 6


def test_rename_that_cannot_be_saved_keeps_the_old_name(open_tab, window, dialogs, broken_save):
    tab = open_tab("7B")
    broken_save()
    dialogs.text = ("8B", True)
    tab.rename_class()
    assert (tab.class_name, tab_names(window), os.listdir("classes")) == ("7B", ["7B"], ["7B"])
    assert dialogs.kinds() == ["critical"]


@pytest.mark.parametrize("name", ["a/b", "a?", "7B."])
def test_rename_rejects_bad_names(open_tab, dialogs, name):
    tab = open_tab("7B")
    dialogs.text = (name, True)
    tab.rename_class()
    assert dialogs.kinds() == ["warning"] and os.listdir("classes") == ["7B"]


def test_import_new_class(window):
    window._import_single_class({"class_name": "9_Ma1", "class_data": class_data("Lovelace", "Hopper"), "rows": 1, "cols": 2})
    assert [r[:3] for r in read_rows("9_Ma1", "students.csv")] == [["0", "First", "Lovelace"], ["1", "First", "Hopper"]]


def test_import_replaces_an_open_class(window, dialogs):
    folder = make_class("9_Ma1", folder="old folder", photo_folder_path="C:/photos")
    window.open_class("old folder")
    window._import_single_class({"class_name": "9_Ma1", "class_data": class_data("New"), "rows": 1, "cols": 1})
    assert dialogs.kinds() == ["question", "information"]
    assert tab_names(window) == ["9_Ma1"] and os.listdir("classes") == ["old folder"]
    window.close_class_tab(1)
    assert [row[2] for row in read_rows(folder.name, "students.csv")] == ["New"] and seats_on_disk(folder.name) == {}
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8"))["photo_folder_path"] == "C:/photos"


def test_import_can_replace_a_damaged_class(window):
    folder = make_class("9_Ma1")
    (folder / "students.csv").write_text("damaged", encoding="utf-8")
    window._import_single_class({"class_name": "9_Ma1", "class_data": class_data("New"), "rows": 1, "cols": 1})
    assert tab_names(window) == ["9_Ma1"] and len(read_rows("9_Ma1", "students.csv")) == 1


def test_import_does_not_guess_which_class_to_replace(window, dialogs):
    make_class("9_Ma1", folder="first")
    make_class("9_Ma1", folder="second")
    parser = HTMLClassParser()
    parser.classes = {"9_Ma1": class_data("New"), "B": class_data("One")}
    window._import_all_classes(parser)
    assert "Failed to import 1 classes" in dialogs.shown[-1][2] and tab_names(window) == ["B"]
    assert len(read_rows("first", "students.csv")) == len(read_rows("second", "students.csv")) == 6


def test_import_can_be_declined(window, dialogs):
    make_class("9_Ma1")
    dialogs.answer = QMessageBox.No
    window._import_single_class({"class_name": "9_Ma1", "class_data": class_data("New"), "rows": 1, "cols": 1})
    assert tab_names(window) == [] and len(read_rows("9_Ma1", "students.csv")) == 6


def test_import_all(window):
    parser = HTMLClassParser()
    parser.classes = {"A": class_data("One"), "B": class_data("Two", "Three")}
    window._import_all_classes(parser)
    assert tab_names(window) == ["A", "B"] and len(read_rows("B", "students.csv")) == 2


def test_import_skips_rows_without_a_name(window):
    window._import_single_class({"class_name": "X", "rows": 1, "cols": 1,
                                 "class_data": {"headers": HEADERS, "students": [["1", " ", "", "", ""], ["2", "Lovelace", "Ada", "", ""]]}})
    assert [row[0] for row in read_rows("X", "students.csv")] == ["2"]


@pytest.mark.parametrize("headers, wanted, expected", [
    (["Preferred Name", "Name"], ["Name"], 1),        # an exact match beats an earlier similar one
    (["", "Surname (legal)"], ["Surname"], 1),        # an empty header matches nothing
    (["School ID", "Forename"], ["Forename (Firstname)"], 1),
    (["School ID"], ["Photo Path"], -1),
])
def test_import_finds_the_column(window, headers, wanted, expected):
    assert window._find_column_index(headers, wanted) == expected


# --- Home tab --------------------------------------------------------------

def home_entries(window):
    layout = window.welcome_tab.recent_classes_layout
    return [layout.itemAt(i).widget() for i in range(layout.count())]


def test_home_tab_lists_saved_classes(window):
    make_class("7B")
    make_class("6A")
    window.welcome_tab.refresh_recent_classes()
    assert [entry.findChildren(QPushButton)[0].toolTip() for entry in home_entries(window)] == [
        "Delete class '6A'", "Delete class '7B'"]


def test_home_tab_opens_and_deletes_a_class(window, dialogs):
    make_class("7B")
    window.welcome_tab.refresh_recent_classes()
    position = QPointF(60, 5)  # not on the delete button
    QApplication.sendEvent(home_entries(window)[0], QMouseEvent(
        QEvent.MouseButtonPress, position, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert tab_names(window) == ["7B"]
    home_entries(window)[0].findChildren(QPushButton)[0].click()
    assert dialogs.kinds() == ["question", "information"]
    assert tab_names(window) == os.listdir("classes") == []


# --- deleting --------------------------------------------------------------

def everything(folder):
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def test_delete_with_a_file_open_elsewhere_changes_nothing(open_tab, window, dialogs):
    tab = open_tab("A")
    folder = class_storage.classes_folder() / "A"
    before = everything(folder)
    with open(folder / "students.csv", encoding="utf-8"):  # as if another program had it open
        window.delete_class("A", folder)
    assert dialogs.kinds() == ["question", "critical"] and "open in another program" in dialogs.shown[-1][2]
    assert everything(folder) == before and window.class_tabs() == [tab]
    assert os.listdir("classes") == ["A"]


def test_delete_leaves_nothing_behind(open_tab, window, dialogs):
    open_tab("A")
    window.delete_class("A", class_storage.classes_folder() / "A")
    assert os.listdir("classes") == [] and window.class_tabs() == []
    assert dialogs.kinds() == ["question", "information"]


def test_delete_removes_write_protected_files(window, dialogs):
    folder = class_storage.classes_folder() / make_class("A").name
    os.chmod(folder / "students.csv", stat.S_IREAD)
    window.delete_class("A", folder)
    assert os.listdir("classes") == [] and dialogs.kinds() == ["question", "information"]


def locked_unlink(monkeypatch, failures):
    """students.csv cannot be removed this many times."""
    real, left = os.unlink, [failures]

    def unlink(path, *args, **kwargs):
        if str(path).endswith("students.csv") and left[0]:
            left[0] -= 1
            raise PermissionError("held by another program")
        real(path, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", unlink)


def test_delete_tries_again_if_a_file_is_held_for_a_moment(window, dialogs, monkeypatch):
    folder = class_storage.classes_folder() / make_class("A").name
    locked_unlink(monkeypatch, 2)
    window.delete_class("A", folder)
    assert os.listdir("classes") == [] and dialogs.kinds() == ["question", "information"]


def test_rest_of_a_deleted_class_is_reported_hidden_and_removed_later(open_tab, window, dialogs, monkeypatch):
    open_tab("A")
    with monkeypatch.context() as patch:
        locked_unlink(patch, 1000)
        window.delete_class("A", class_storage.classes_folder() / "A")
    assert dialogs.kinds() == ["question", "warning"] and ".deleted 1" in dialogs.shown[-1][2]
    assert window.class_tabs() == [] and os.listdir("classes") == [".deleted 1"]
    assert class_storage.saved_classes() == []
    assert not [entry for entry in home_entries(window) if entry.findChildren(QPushButton)]
    main_window_module.MainWindow().deleteLater()  # the next start
    assert os.listdir("classes") == []


def test_linked_class_folder_is_not_deleted(window, dialogs, tmp_path):
    make_class("A")
    os.rename("classes/A", "elsewhere")
    link = class_storage.classes_folder() / "A"
    _winapi.CreateJunction(str(tmp_path / "elsewhere"), str(link))
    before = everything(tmp_path / "elsewhere")
    window.open_class("A")
    window.delete_class("A", link)
    assert dialogs.kinds() == ["question", "critical"] and "only a link" in dialogs.shown[-1][2]
    assert "Excel" not in dialogs.shown[-1][2]
    assert os.listdir("classes") == ["A"] and everything(tmp_path / "elsewhere") == before
    assert len(window.class_tabs()) == 1


# --- import columns, tab titles --------------------------------------------

@pytest.mark.parametrize("headers, row, expected", [
    (HEADERS, ["1", "Lovelace", "Addie", "Ada", ""], ("Ada", "Lovelace", "Addie")),
    (["School ID", "Surname", "Forename", "Preferred Name"], ["1", "Lovelace", "Ada", "Addie"],
     ("Ada", "Lovelace", "Addie")),
    (["School ID", "Name"], ["1", "Ada"], None),
])
def test_import_uses_each_column_only_once(window, headers, row, expected):
    [student] = window._imported_students({"headers": headers, "students": [row]}).values()
    found = (student.name, student.surname, student.preferred_name)
    if expected:
        assert found == expected
    else:
        assert sorted(found) == ["", "", "Ada"]


def test_ampersand_stays_after_renaming_and_loading_again(open_tab, window, dialogs):
    tab = open_tab("A")
    dialogs.text = ("Maths & Art", True)
    tab.rename_class()
    assert window.tab_widget.tabText(1) == "Maths && Art"
    window.reload_class(tab)
    assert window.class_tabs()[0] is not tab and window.tab_widget.tabText(1) == "Maths && Art"


# --- seats that cannot be read ---------------------------------------------

def drop_a_student(folder="A"):
    file = class_storage.classes_folder() / folder / "students.csv"
    lines = file.read_text(encoding="utf-8").splitlines()
    file.write_text("\n".join(line for line in lines if not line.startswith("s1,")), encoding="utf-8")


@pytest.mark.parametrize("answer", [QMessageBox.Yes, QMessageBox.No])
def test_opening_with_unreadable_seats_asks(window, dialogs, answer):
    folder = class_storage.classes_folder() / make_class("A").name
    drop_a_student()
    before = everything(folder)
    dialogs.answer = answer
    window.open_class("A")
    assert dialogs.kinds() == ["question"] and "Student ID s1" in dialogs.shown[0][2]
    assert len(window.class_tabs()) == (answer == QMessageBox.Yes)
    window.save_open_classes()
    if answer == QMessageBox.No:
        assert everything(folder) == before
    else:
        assert len(seats_on_disk("A")) == 5


def test_loading_again_with_unreadable_seats_can_be_refused(open_tab, window, dialogs):
    tab = open_tab("A")
    folder = class_storage.classes_folder() / "A"
    drop_a_student()
    before = everything(folder)
    dialogs.answer = QMessageBox.No
    window.reload_class(tab)
    assert dialogs.kinds() == ["question"] and window.class_tabs() == [tab] and len(tab.students) == 6
    assert everything(folder) == before


def test_later_class_can_be_deleted_while_the_rest_of_an_earlier_one_is_left(window, dialogs, monkeypatch):
    with monkeypatch.context() as patch:
        locked_unlink(patch, 1000)
        for _ in range(2):
            make_class("A")
            window.delete_class("A", class_storage.classes_folder() / "A")
    assert dialogs.kinds() == ["question", "warning"] * 2
    assert sorted(os.listdir("classes")) == [".deleted 1", ".deleted 2"]
    main_window_module.MainWindow().deleteLater()  # the next start
    assert os.listdir("classes") == []


def test_folders_that_only_look_like_deleted_ones_are_kept(window):
    names = [".Deleted 10", ".Deleted 10A", ".deleted notes"]
    for name in names:
        make_class(name)
    main_window_module.MainWindow().deleteLater()  # the next start
    assert sorted(os.listdir("classes")) == names
    assert sorted(folder.name for _, folder in class_storage.saved_classes()) == names


def test_class_in_a_folder_with_a_very_long_name_can_be_deleted(window, dialogs):
    # As long as Windows allows, so a longer temporary name would not fit. With long paths switched on,
    # the limit is 255 for one name; without, it is 260 for the whole path of the longest file.
    try:
        folder = make_class("x" * 250)
    except OSError:
        length = 259 - len(str(class_storage.classes_folder() / "_" / "seating_arrangement.csv"))
        assert length > 40
        folder = make_class("y" * length)
    window.delete_class("A", class_storage.classes_folder() / folder.name)
    assert dialogs.kinds() == ["question", "information"] and os.listdir("classes") == []


def test_refusing_a_room_with_the_old_first_line_changes_no_file(window, dialogs):
    folder = make_class("A")  # new settings, but the seating plan of an older version
    (folder / "seating_arrangement.csv").write_text("row,col,student_id\n0,0,s0\n", encoding="utf-8")
    before = class_storage.read_files(folder)
    window.open_class("A")
    assert tab_names(window) == [] and "very old version" in dialogs.shown[0][2]
    assert class_storage.read_files(folder) == before and sorted(p.name for p in folder.iterdir()) == sorted(before)
