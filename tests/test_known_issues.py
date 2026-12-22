"""One test per bug in docs/KNOWN_ISSUES.md, with its number above the test.

Each test describes what the app *should* do. While a bug is open its test has the
marker @known_issue("KI-nn") from conftest.py and is expected to fail. After the fix
it is reported as XPASS(strict): turn the marker into a comment, and the test guards the fix.
"""
import contextlib
import os
import sys
from pathlib import Path

import pytest
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QPainter, QPixmap, QWheelEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton

import ClassTab as class_tab_module
import class_storage
from ClassTab import ClassTab
from ImportClassDialog import ImportClassDialog
from SeatWidget import SeatWidget
from Student import Student
from conftest import PROJECT, in_dialog, known_issue, make_class, read_rows, reopen, seats_on_disk, seats_on_screen, survives
from test_class_tab import choose
from test_html_parser import parse, students_by_class, table
from test_main_window import class_data, home_entries, new_class, tab_names
from test_pdf_export import export  # noqa: F401  (fixture)


def open_and_close(window, name="A"):
    window.open_class(name)
    window.close_class_tab(1)


# --- crashes (run in a separate process) -----------------------------------

# KI-01
@pytest.mark.parametrize("action", ["tab.cols_spinbox.setValue(3)", "apply_aisles(tab, '', '')"],
                         ids=["resize", "remove aisles"])
def test_grid_with_aisles_can_be_rebuilt(action):
    assert survives("from test_class_tab import apply_aisles\n"
                    "make_class('A', aisle_after_cols=[1])\nw = MainWindow(); w.open_class('A')\n"
                    f"tab = w.tab_widget.widget(1)\nready(); {action}")


# KI-09
def test_right_click_remove_student():
    assert survives("make_class('A')\nw = MainWindow(); w.open_class('A')\n"
                    "s = w.tab_widget.widget(1).seat_widgets[(0, 0)]\nready(); s.remove_student()")


# KI-10
def test_dropping_text_on_a_seat():
    assert survives("from PyQt5.QtCore import *; from PyQt5.QtGui import *\n"
                    "make_class('A'); w = MainWindow(); w.open_class('A')\n"
                    "s = w.tab_widget.widget(1).seat_widgets[(0, 0)]; m = QMimeData(); m.setText('hello')\n"
                    "ready()\ns.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, m, Qt.LeftButton, Qt.NoModifier))")


# --- data loss -------------------------------------------------------------

# KI-05
def test_rename_never_replaces_another_class(open_tab, dialogs):
    make_class("B", students=3, prefix="b")
    tab = open_tab("A")
    dialogs.text = ("B", True)
    tab.rename_class()
    assert [r[0] for r in read_rows("B", "students.csv")] == ["b0", "b1", "b2"]
    assert dialogs.kinds() == ["warning"] and tab.class_name == "A"


# KI-06
@pytest.mark.parametrize("filename, content", [
    ("settings.json", b'{"class_name": "A", "ro'),
    ("students.csv", "student_id,name,surname,preferred_name,photo_path\r\ns0,Zoë,X,,\r\n".encode("cp1252")),
])
def test_unreadable_file_does_not_wipe_the_class(window, dialogs, filename, content):
    (make_class("A") / filename).write_bytes(content)
    open_and_close(window)
    assert dialogs.kinds() == ["critical"] and window.tab_widget.count() == 1
    assert len(seats_on_disk("A")) == 6 and Path("classes/A", filename).read_bytes() == content


# KI-07
def test_typing_a_two_digit_size_keeps_seats(open_tab):
    tab = open_tab("A", students=8, rows=2, cols=8)
    tab.cols_spinbox.selectAll()
    QTest.keyClicks(tab.cols_spinbox, "10")
    QTest.keyClick(tab.cols_spinbox, Qt.Key_Return)
    assert (tab.cols, len(seats_on_disk("A"))) == (10, 8)


# KI-08
def test_mouse_wheel_does_not_unseat_students(open_tab):
    tab = open_tab("A", students=8, rows=2, cols=4)
    wheel = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, -120),
                        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(tab.rows_spinbox, wheel)
    assert len(seats_on_disk("A")) == 8


# KI-12
def test_auto_assign_keeps_photos_it_cannot_match(open_tab, tmp_path):
    tab = open_tab("A", students=1)
    tab.students["s0"].photo_path = "chosen.jpg"
    tab.photo_folder_path = str(tmp_path)
    tab.auto_assign_photos()
    assert tab.students["s0"].photo_path == "chosen.jpg"


# KI-14
def test_new_class_does_not_touch_a_saved_one(window, monkeypatch):
    make_class("A", students=8)
    new_class(window, monkeypatch, "A", 1, 2)
    assert len(seats_on_disk("A")) == 8


# KI-15
def test_opening_a_copied_folder_leaves_the_original_alone(window):
    make_class("10A")
    make_class("10A", students=2, folder="10A - Copy")
    window.open_class("10A - Copy")
    window.close_class_tab(1)
    assert len(read_rows("10A", "students.csv")) == 6 and len(read_rows("10A - Copy", "students.csv")) == 2


# KI-17
def test_rename_can_change_only_the_capitals(open_tab, dialogs):
    tab = open_tab("math")
    dialogs.text = ("Math", True)
    tab.rename_class()
    assert os.listdir("classes") == ["Math"]


# KI-18
@pytest.mark.parametrize("step", ["fsync", "replace"])
def test_interrupted_save_keeps_the_old_files(open_tab, dialogs, monkeypatch, step):
    def files():
        return {file.name: file.read_bytes() for file in Path("classes/A").iterdir()}

    tab = open_tab("A")
    before = files()

    def fail(*args):
        raise OSError("disk full")
    monkeypatch.setattr(class_storage.os, step, fail)
    tab.remove_student_from_seat(0, 0)
    assert dialogs.kinds() == ["critical"] and files() == before and len(before) == 3


# KI-19
def test_students_csv_saved_by_excel_keeps_seating(window):
    file = make_class("A") / "students.csv"
    file.write_text(file.read_text(encoding="utf-8"), encoding="utf-8-sig")
    open_and_close(window)
    assert len(seats_on_disk("A")) == 6


# --- wrong behaviour -------------------------------------------------------

# KI-02
def test_aisles_are_visible_in_the_pdf(open_tab, export):  # noqa: F811
    rects, _ = export(open_tab("A", rows=1, cols=4, students=4, aisle_after_cols=[1]))
    (x1, _, w1, _), (x2, _, _, _) = rects[1:3]
    assert x2 - (x1 + w1) >= 2, "aisle should be at least 2 mm wide"


# KI-03
def test_aisle_dialog_opens_clean_after_shrinking(open_tab, dialogs):
    tab = open_tab("A", students=2, rows=1, cols=3, aisle_after_cols=[4])
    in_dialog(lambda d: next(b for b in d.findChildren(QPushButton) if b.text() == "Apply").click())
    tab.open_aisle_settings()
    assert dialogs.shown == []


# KI-04
def test_rebuilding_the_grid_clears_the_selection(open_tab):
    tab = open_tab("A")
    tab.seat_clicked(0, 0)
    tab.cols_spinbox.setValue(5)
    assert tab.selected_student_id is None


# KI-11
def test_students_can_be_dragged(open_tab):
    assert open_tab("A").student_list.dragEnabled()


# KI-13
def test_reimport_leaves_no_stale_seats(window):
    make_class("A")
    window._create_imported_class("A", class_data("One", "Two"), 2, 4, show_success=False)
    tab = window.tab_widget.widget(1)
    assert seats_on_screen(tab) == tab.seating_arrangement


# KI-13
def test_reimport_leaves_no_old_aisles(window):
    make_class("A", aisle_after_cols=[1])
    window._create_imported_class("A", class_data("One", "Two"), 2, 4, show_success=False)
    assert window.tab_widget.widget(1).aisle_after_cols == []


# KI-16
def test_deleting_one_of_two_equal_names(window, dialogs, monkeypatch):
    make_class("10A", folder="first")
    make_class("10A", folder="second")
    # The user picks the second entry, whatever text the app shows for it.
    monkeypatch.setattr("PyQt5.QtWidgets.QInputDialog.getItem",
                        staticmethod(lambda parent, title, label, items, *rest: (items[1], True)))
    window.delete_class_dialog()
    assert os.listdir("classes") == ["first"]


# KI-20
def test_blank_line_in_seating_file():
    with open(make_class("A") / "seating_arrangement.csv", "a", encoding="utf-8") as f:
        f.write("\n")
    assert len(reopen("A").seating_arrangement) == 6


# KI-21
def test_short_line_in_students_file():
    with open(make_class("A") / "students.csv", "a", encoding="utf-8") as f:
        f.write("s9,OnlyName\n")
    assert reopen("A").student_list.count() == 7


# KI-22
def test_imported_photo_paths_do_not_depend_on_the_working_folder(tmp_path):
    folder = tmp_path / "Downloads"
    folder.mkdir()
    parser = parse(folder, table("Set Name: X", [["1.", "101", "A", "", "B"]])
                   + '<table><tr><td><img src="./files/101.jpg"></td></tr></table>')
    assert os.path.isabs(parser.get_class_data("X")["students"][0][-1])


# KI-23
def test_long_name_fits_on_a_photo_seat(tmp_path):
    photo = QPixmap(80, 100)
    photo.fill(Qt.blue)
    photo.save(str(tmp_path / "p.png"))
    seat = SeatWidget(0, 0)
    seat.assign_student(Student("Christopher", "Montgomery", "Chris", str(tmp_path / "p.png"), "1"))
    image = seat.pixmap().toImage()
    # The name is drawn in the area (5, 71) to (112, 95) and cut off there, so its border must stay white.
    border = [(x, y) for x in (5, 112) for y in range(71, 96)] + [(x, y) for x in range(5, 113) for y in (71, 95)]
    assert {image.pixelColor(x, y).name() for x, y in border} == {"#ffffff"}, "the name is cut off"
    inside = {image.pixelColor(x, y).name() for x in range(6, 112) for y in range(72, 95)}
    assert len(inside) > 1, "there is no name"


# KI-24
def test_tall_grid_fits_on_the_pdf_page(open_tab, export):  # noqa: F811
    rects, page_height = export(open_tab("A", students=2, rows=8, cols=2))
    assert max(y + h for _, y, _, h in rects) <= page_height


# KI-25
def test_failed_pdf_export_is_reported(open_tab, export, dialogs):  # noqa: F811
    export(open_tab("A"), filename="missing_folder/plan.pdf")
    assert dialogs.kinds() == ["critical"]


# KI-26
def test_failed_save_is_not_called_saved(open_tab, dialogs, monkeypatch):
    tab = open_tab("A")

    def fail(*args):
        raise PermissionError("locked")
    monkeypatch.setattr(class_storage, "save", fail)
    tab.save_class_with_popup()
    assert dialogs.kinds() == ["critical"]


# KI-27
def test_data_folder_does_not_depend_on_the_working_folder(tmp_path, monkeypatch):
    # Only looks at the path. Nothing may be opened or saved here: these are the real folders.
    monkeypatch.delenv("CLASSROOMMASTER_DATA")
    assert Path.cwd() == tmp_path and class_storage.data_folder() == PROJECT
    monkeypatch.setattr(sys, "frozen", True, raising=False)  # as in the .exe
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "ClassroomMaster.exe"))
    assert class_storage.data_folder() == tmp_path / "app"


# KI-28
def test_bad_html_after_a_good_one(tmp_path, dialogs):
    dialog = ImportClassDialog()
    for name, html in (("good", table("Set Name: X", [["1.", "101", "A", "", "B"]])), ("bad", "<p></p>")):
        (tmp_path / f"{name}.html").write_text(html, encoding="utf-8")
        dialogs.open_file = str(tmp_path / f"{name}.html")
        dialog.browse_html_file()
    listed = [dialog.class_list.item(i).data(Qt.UserRole) for i in range(dialog.class_list.count())]
    assert all(dialog.parser.get_class_data(name) for name in listed)


# KI-30
def test_symbol_only_name_keeps_one_folder():
    tab = reopen(class_storage.create(class_storage.ClassData("★★")))
    assert tab.save_class_data() and tab.save_class_data()
    assert os.listdir("classes") == ["Class"] and reopen("Class").class_name == "★★"


# KI-31
def test_set_names_may_contain_spaces(tmp_path):
    parser = parse(tmp_path, table("Set Name: 10 Ma3", [["1.", "1", "A", "", "B"]])
                   + table("Set Name: 10 Ma4", [["1.", "2", "C", "", "D"]]))
    assert len(parser.get_class_names()) == 2


# KI-33
def test_aisle_dialog_counts_from_one_like_the_seats(open_tab):
    texts = []
    in_dialog(lambda d: texts.extend(label.text() for label in d.findChildren(QLabel)))
    open_tab("A").open_aisle_settings()
    assert "0-based" not in " ".join(texts)


# KI-34
def test_home_tab_shows_every_class(window):
    for i in range(9):
        make_class(f"C{i}")
    window.welcome_tab.refresh_recent_classes()
    assert window.welcome_tab.recent_classes_layout.count() == 9


# KI-35
def test_closed_tabs_are_freed(window):
    make_class("A")
    window.open_class("A")
    assert len(window.findChildren(ClassTab)) == 1
    window.close_class_tab(1)
    QApplication.sendPostedEvents(None, 52)  # QEvent.DeferredDelete
    assert window.findChildren(ClassTab) == []


# KI-36
def test_aisle_dialog_offers_no_rows_when_there_is_only_one(open_tab):
    texts = []
    in_dialog(lambda d: texts.extend(label.text() for label in d.findChildren(QLabel)))
    open_tab("A", students=2, rows=1, cols=2).open_aisle_settings()
    assert "-1" not in " ".join(texts)


# KI-37
def test_all_seats_in_the_pdf_have_the_same_outline(open_tab, export):  # noqa: F811
    export(open_tab("A", students=1, rows=1, cols=3))
    assert len(set(export.outlines)) == 1


# KI-38
def test_closing_a_class_keeps_edits_made_elsewhere(window):
    file = make_class("A") / "students.csv"
    window.open_class("A")
    with open(file, "a", encoding="utf-8") as f:
        f.write("s9,Added,In Excel,,\n")
    window.close_class_tab(1)
    assert "s9" in [row[0] for row in read_rows("A", "students.csv")]


# KI-39
def test_random_arrangement_asks_before_replacing_a_plan(open_tab, dialogs, monkeypatch):
    monkeypatch.setattr("random.shuffle", list.reverse)  # so that the new plan surely differs
    tab = open_tab("A")
    before = seats_on_disk("A")
    dialogs.answer = QMessageBox.No
    tab.random_arrangement()
    assert seats_on_disk("A") == before


# KI-40
def test_import_with_other_column_names_does_not_empty_the_class(window):
    make_class("X")
    data = {"headers": ["School ID", "Family Name", "Given Names", "Photo Path"],
            "students": [["1", "Lovelace", "Ada", ""]]}
    with contextlib.suppress(Exception):  # refusing the import is fine too
        window._import_single_class({"class_name": "X", "class_data": data, "rows": 1, "cols": 1})
    assert read_rows("X", "students.csv") != []


# KI-41
def test_failed_delete_leaves_the_class_whole(window):
    folder = class_storage.classes_folder() / make_class("A").name
    with open(folder / "students.csv", encoding="utf-8"):  # as if another program had it open
        window.delete_class("A", folder)
    left = sorted(os.listdir(folder)) if folder.exists() else []
    assert left in ([], sorted(class_storage.CLASS_FILES))


# KI-42
def test_arrow_keys_move_the_selection_too(open_tab):
    tab = open_tab("A", students=2, seated=False)
    choose(tab, "s0")
    QTest.keyClick(tab.student_list, Qt.Key_Down)
    highlighted = tab.student_id_in_list()
    if highlighted != "s1":
        raise RuntimeError("the arrow key did not move the highlight")
    assert tab.selected_student_id in (None, highlighted)


# KI-43
def test_first_name_is_not_taken_as_preferred_name(window):
    data = {"headers": ["School ID", "Surname", "Name"], "students": [["1", "Lovelace", "Ada"]]}
    [student] = window._imported_students(data).values()
    assert (student.name, student.preferred_name) == ("Ada", "")


@pytest.fixture
def texts_off_their_place(monkeypatch):
    """Export to PDF and return the texts that do not fit: the title on the page, a name in its area."""
    def run(tab, dialogs):
        cut, drawn = [], []

        class RecordingPainter(QPainter):
            def drawText(self, *args):
                text = args[-1]
                drawn.append(text)
                if isinstance(args[0], int):  # (x, y, text)
                    fits = args[0] + self.fontMetrics().horizontalAdvance(text) <= self.device().pageRect().width()
                else:  # (rectangle, flags, text)
                    needed = self.fontMetrics().boundingRect(*args)
                    fits = needed.width() <= args[0].width() and needed.height() <= args[0].height()
                if not fits:
                    cut.append(text)
                super().drawText(*args)

        monkeypatch.setattr(class_tab_module, "QPainter", RecordingPainter)
        dialogs.save_file = "plan.pdf"
        tab.export_to_pdf()
        if not drawn:
            raise RuntimeError("nothing was written into the PDF")
        return cut
    return run


# KI-44
def test_long_class_name_stays_on_the_pdf_page(open_tab, dialogs, texts_off_their_place):
    tab = open_tab("Advanced Further Mathematics and Statistics Group B", students=0)
    assert texts_off_their_place(tab, dialogs) == []


# KI-44
def test_long_student_name_is_complete_in_a_wide_pdf_grid(open_tab, dialogs, texts_off_their_place):
    tab = open_tab("A", students=1, rows=2, cols=12)
    tab.students["s0"] = Student("Christopher", "Montgomery-Featherstonehaugh", "Chris", student_id="s0")
    assert texts_off_their_place(tab, dialogs) == []


# KI-45
def test_ampersand_shows_in_the_tab_title(window):
    make_class("Maths & Art", folder="art")
    window.open_class("art")
    assert window.tab_widget.tabText(1) == "Maths && Art"  # Qt reads a single & as "underline the next letter"


# KI-46
def test_home_tab_does_not_count_a_missing_student_file_as_empty(window):
    (make_class("A") / "students.csv").unlink()
    window.welcome_tab.refresh_recent_classes()
    [entry] = home_entries(window)
    assert "0 students" not in [label.text() for label in entry.findChildren(QLabel)]


# KI-47
def test_tutor_group_that_goes_on_in_a_third_table(tmp_path):
    more = [table("", [[f"{i}.", f"{i}", "A", "", "B"]]).partition("</table>")[2] for i in (2, 3)]
    parser = parse(tmp_path, "<p>Ada - AL (Ada) Tutor List</p>"
                   + table("Tutor List", [["1.", "1", "A", "", "B"]]) + "".join(more))
    assert students_by_class(parser) == {"Tutor_AL": ["1", "2", "3"]}


# KI-48
def test_import_preview_is_shown_completely(tmp_path, dialogs):
    rows = [[f"{i}.", f"{i}", f"Surname{i}", "", f"Name{i}"] for i in range(1, 8)]
    (tmp_path / "export.html").write_text(table("Set Name: X", rows), encoding="utf-8")
    dialogs.open_file = str(tmp_path / "export.html")
    dialog = ImportClassDialog()
    dialog.show()
    dialog.browse_html_file()
    dialog.on_class_selected(dialog.class_list.item(0))
    QApplication.processEvents()  # lets the layout react to the new text
    label = dialog.preview_label
    height, needed = label.height(), label.heightForWidth(label.width())
    dialog.close()
    assert height >= needed


# KI-49
def test_student_ids_shortened_by_excel_are_reported(window, dialogs):
    folder = make_class("A", prefix="00")  # IDs 000 to 005
    file = folder / "students.csv"
    text = file.read_text(encoding="utf-8")
    for i in range(6):
        text = text.replace(f"00{i},", f"{i},")  # Excel drops the leading zeros
    file.write_text(text, encoding="utf-8")
    window.open_class("A")
    kept = len(window.tab_widget.currentWidget().seating_arrangement) == 6
    assert kept or dialogs.shown, "the seating plan is dropped without a word"
