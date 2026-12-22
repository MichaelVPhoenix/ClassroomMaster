"""The files of an open class are changed by another program, for example Excel."""
import json

import pytest
from PyQt5.QtCore import QEventLoop, QTimer
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QMessageBox

import class_storage
from conftest import make_class, read_rows, seats_on_disk
from test_main_window import class_data, tab_names

FILES = class_storage.CLASS_FILES


def files(folder="A"):
    path = class_storage.classes_folder() / folder
    return {name: (path / name).read_bytes() for name in FILES if (path / name).exists()}


def edit_elsewhere(folder="A"):
    """As if Excel had added a student."""
    with open(class_storage.classes_folder() / folder / "students.csv", "a", encoding="utf-8") as f:
        f.write("s9,Added,Elsewhere,,\n")


def ids(folder="A"):
    return [row[0] for row in read_rows(folder, "students.csv")]


@pytest.fixture
def fail_second_replace(monkeypatch):
    """Replacing the files stops after the first one. Call the result to allow it again."""
    real, calls = class_storage._replace, []

    def replace(new_file, file):
        calls.append(file)
        if len(calls) > 1:
            raise PermissionError("locked")
        real(new_file, file)

    def start():
        monkeypatch.setattr(class_storage, "_replace", replace)
        return lambda: monkeypatch.setattr(class_storage, "_replace", real)
    return start


@pytest.mark.parametrize("current", [True, False])
def test_change_elsewhere_alone_is_kept_and_shown(open_tab, window, dialogs, current):
    other_first, tab, other_last = open_tab("Z"), open_tab("A"), open_tab("B")
    window.tab_widget.setCurrentWidget(tab if current else other_last)
    edit_elsewhere()
    before = files()
    assert tab.save_class_data() is True
    assert files() == before and dialogs.shown == []
    QApplication.processEvents()
    new = window.tab_widget.widget(2)
    assert new is not tab and "s9" in new.students and new.student_list.count() == 7
    assert tab_names(window) == ["Z", "A", "B"]
    assert window.class_tabs()[0] is other_first and window.class_tabs()[2] is other_last
    assert window.tab_widget.currentWidget() is (new if current else other_last)


@pytest.mark.parametrize("answer", [QMessageBox.Yes, QMessageBox.No])
def test_changes_on_both_sides_are_asked_about(open_tab, window, dialogs, answer):
    tab = open_tab("A")
    edit_elsewhere()
    elsewhere = files()
    dialogs.answer = answer
    tab.students["s0"].name = "Here"
    saved = tab.save_class_data()
    assert dialogs.kinds() == ["question"] and "since the last successful save" in dialogs.shown[0][2]
    QApplication.processEvents()
    shown = window.tab_widget.widget(1)
    if answer == QMessageBox.Yes:
        assert saved and shown is tab and "s9" not in ids() and read_rows("A", "students.csv")[0][1] == "Here"
        assert tab.save_class_data() and dialogs.kinds() == ["question"]  # not asked again
    else:
        assert not saved and files() == elsewhere
        assert shown is not tab and "s9" in shown.students and shown.students["s0"].name == "Name0"


def test_no_question_after_a_save_that_stopped_halfway(open_tab, dialogs, fail_second_replace):
    tab = open_tab("A")
    tab.students["s0"].name = "Here"
    allow = fail_second_replace()
    assert tab.save_class_data() is False and dialogs.kinds() == ["critical"]
    allow()
    assert tab.save_class_data() is True and dialogs.kinds() == ["critical"]
    assert read_rows("A", "students.csv")[0][1] == "Here"


def test_no_question_after_a_rename(open_tab, window, dialogs):
    tab = open_tab("A")
    dialogs.text = ("B", True)
    tab.rename_class()
    tab.remove_student_from_seat(0, 0)
    window.close_class_tab(1)
    assert dialogs.kinds() == ["information"] and (0, 0) not in seats_on_disk("B")


def test_no_success_message_for_files_that_were_kept(open_tab, window, dialogs):
    tab = open_tab("A")
    open_tab("B")
    edit_elsewhere()
    tab.save_class_with_popup()
    assert dialogs.shown == []
    window.save_all_classes()
    assert dialogs.kinds() == ["information"] and "Saved 1 classes" in dialogs.shown[0][2]


@pytest.mark.parametrize("action", ["remove_from_seating", "auto_assign_photos"])
def test_no_success_message_after_keeping_the_files(open_tab, dialogs, tmp_path, action):
    tab = open_tab("A")
    (tmp_path / "s0.jpg").write_bytes(b"")
    tab.photo_folder_path = str(tmp_path)
    tab.student_list.setCurrentRow(0)
    edit_elsewhere()
    dialogs.answer = QMessageBox.No
    getattr(tab, action)()
    assert dialogs.kinds() == ["question"]


def test_reload_waits_while_a_dialog_is_open(open_tab, window):
    tab = open_tab("A")
    edit_elsewhere()
    outer, still_there = QEventLoop(), []

    def use_a_dialog():
        tab.save_class_data()
        dialog = QDialog(tab)
        QTimer.singleShot(250, lambda: still_there.append(window.tab_widget.widget(1) is tab))
        QTimer.singleShot(300, dialog.accept)
        dialog.exec_()
        QTimer.singleShot(400, outer.quit)

    QTimer.singleShot(0, use_a_dialog)
    outer.exec_()
    assert still_there == [True] and window.tab_widget.widget(1) is not tab
    assert "s9" in window.tab_widget.widget(1).students


def test_reload_of_a_closed_tab_does_nothing(open_tab, window, dialogs):
    tab = open_tab("A")
    edit_elsewhere()
    tab.save_class_data()
    window.close_class_tab(1)
    window.reload_class(tab)
    QApplication.processEvents()
    assert tab_names(window) == [] and dialogs.shown == [] and "s9" in ids()


@pytest.mark.parametrize("how", ["tab", "program"])
@pytest.mark.parametrize("damaged", [False, True])
def test_closing_after_keeping_the_files_asks_once(open_tab, window, dialogs, how, damaged):
    tab = open_tab("A")
    if damaged:
        (class_storage.classes_folder() / "A" / "students.csv").write_text("damaged", encoding="utf-8")
    else:
        edit_elsewhere()
    before = files()
    tab.students["s0"].name = "Here"
    dialogs.answer = QMessageBox.No
    if how == "tab":
        window.close_class_tab(1)
        assert tab_names(window) == []
    else:
        event = QCloseEvent()
        window.closeEvent(event)
        assert event.isAccepted()
    assert dialogs.kinds() == ["question"] and files() == before


@pytest.mark.parametrize("answer", [QMessageBox.Yes, QMessageBox.No])
@pytest.mark.parametrize("harm", ["damaged", "vanished"])
def test_unreadable_files_are_only_replaced_after_yes(open_tab, window, dialogs, harm, answer):
    tab = open_tab("A")
    for name in FILES:
        path = class_storage.classes_folder() / "A" / name
        if harm == "vanished":
            path.unlink()  # all of them, the folder stays
        elif name == "settings.json":
            path.write_text("{damaged", encoding="utf-8")
    before = files()
    dialogs.answer = answer
    saved = tab.save_class_data()  # nothing was changed here, but the tab may hold the only good copy
    assert dialogs.kinds() == ["question"] and "cannot be read" in dialogs.shown[0][2]
    QApplication.processEvents()
    assert window.tab_widget.widget(1) is tab
    if answer == QMessageBox.Yes:
        assert saved and len(ids()) == 6 and len(files()) == 3
    else:
        assert files() == before and tab.files_kept


def test_old_tab_can_still_save_after_a_half_finished_import(open_tab, window, dialogs, fail_second_replace):
    tab = open_tab("A")
    allow = fail_second_replace()
    with pytest.raises(PermissionError):
        window._import_single_class({"class_name": "A", "class_data": class_data("New"), "rows": 1, "cols": 1})
    assert ids() == ["0"]  # the first file was replaced
    allow()
    dialogs.shown.clear()
    assert tab.save_class_data() is True and dialogs.shown == []
    assert ids() == [f"s{i}" for i in range(6)]


def type_rows(window, tab, text):
    """A new number of rows that is not finished with Enter."""
    window.show()
    tab.rows_spinbox.setFocus()
    tab.rows_spinbox.selectAll()
    QTest.keyClicks(tab.rows_spinbox, text)
    assert tab.rows == 2


def saved_rows():
    return json.loads((class_storage.classes_folder() / "A" / "settings.json").read_text(encoding="utf-8"))["rows"]


def test_typed_grid_size_is_not_applied_to_a_tab_that_is_replaced(open_tab, window, dialogs):
    tab = open_tab("A")
    type_rows(window, tab, "3")
    edit_elsewhere()
    tab.save_class_data()
    QApplication.processEvents()
    window.hide()
    assert dialogs.shown == [] and saved_rows() == 2 and "s9" in ids()


def test_closing_a_tab_applies_a_typed_grid_size(open_tab, window):
    tab = open_tab("A")
    type_rows(window, tab, "3")
    window.close_class_tab(1)
    window.hide()
    assert saved_rows() == 3


NO_NAMES = {"headers": ["School ID", "Family Name", "Given Names"], "students": [["1", "Lovelace", "Ada"]]}


def test_import_without_names_is_refused_before_any_question(open_tab, window, dialogs):
    open_tab("A")
    before = files()
    with pytest.raises(ValueError, match="No student names"):
        window._import_single_class({"class_name": "A", "class_data": NO_NAMES, "rows": 1, "cols": 1})
    assert dialogs.shown == [] and files() == before and tab_names(window) == ["A"]


def test_import_all_goes_on_after_a_class_without_names(window, dialogs):
    make_class("A")
    before = files()

    class Parser:
        classes = {"A": NO_NAMES, "B": class_data("One")}

        def get_class_names(self):
            return list(self.classes)

        def get_class_data(self, name):
            return self.classes[name]

        def calculate_optimal_grid_size(self, count):
            return 1, 1

    window._import_all_classes(Parser())
    assert files() == before and tab_names(window) == ["B"]
    assert "Failed to import 1 classes" in dialogs.shown[-1][2]


def test_an_earlier_change_here_that_was_saved_is_not_asked_about(open_tab, dialogs):
    tab = open_tab("A")
    tab.remove_student_from_seat(0, 0)  # saved
    edit_elsewhere()
    assert tab.save_class_data() is True and dialogs.shown == [] and "s9" in ids()
