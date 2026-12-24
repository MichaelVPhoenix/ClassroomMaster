"""The Excel file with the students: its content, a new class from it, and changes that come back from Excel."""
import io
import json
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication, QDialog, QFileDialog, QMessageBox, QPushButton

import class_storage
import spreadsheet
from ClassTab import ClassTab
from ExcelClassDialog import ExcelClassDialog
from Student import Student
from conftest import in_dialog, make_class, read_rows, reopen, seats_on_disk, seats_on_screen

TITLES = ["Name", "Surname", "Preferred Name", "Photo Path", "Student ID"]
FOLDER = Path("C:/lists")


def book(*lines, sheet="Students"):
    """The content of an Excel file with these lines."""
    workbook = Workbook()
    workbook.active.title = sheet
    for line in lines:
        workbook.active.append(line)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def students_in(content, folder=FOLDER):
    """What read() finds, without the numbers of the rows."""
    return [{name: text for name, text in row.items() if name != "row"} for row in spreadsheet.read(content, folder).rows]


def names(rows):
    return [(row["name"], row["surname"], row["preferred_name"]) for row in rows]


# --- the content of the file ------------------------------------------------

def test_students_come_back_as_they_were_written():
    students = [Student("Ada", "Example", "Addie", "C:/p/ada.jpg", "00123"), Student("Zoë", "", "", "", "x_1"),
                Student("", "Ng", "", "", "3"), Student("", "", "Pip", "", "4"), Student("=1+1", "+2", "@x", "", "5")]
    rows = students_in(spreadsheet.write(students, "Maths & Art"))
    assert rows == [student.to_dict() for student in students]


def test_empty_form_holds_no_students_and_tells_what_to_do():
    content = spreadsheet.write([])
    assert students_in(content) == []
    sheet = load_workbook(io.BytesIO(content))["Students"]
    assert [cell.value for cell in sheet[2]] == TITLES and "at least a name" in sheet["A1"].value
    assert len(sheet.data_validations.dataValidation) == 5 and sheet.column_dimensions["E"].number_format == "@"
    assert sheet.tables["StudentTable"].ref == "A2:E3"


@pytest.mark.parametrize("line, student", [
    (["Ada"], ("Ada", "", "")), ([None, "Ng"], ("", "Ng", "")), ([None, None, "Pip"], ("", "", "Pip")),
    (["  Ada\n Maria ", "Ng\xa0", None], ("Ada Maria", "Ng", "")), ([7, 8.0, 9.5], ("7", "8", "9.5"))])
def test_one_name_is_enough_and_is_cleaned(line, student):
    assert names(students_in(book(TITLES, line))) == [student]


def test_blank_rows_and_pasted_titles_are_left_out():
    content = book(TITLES, [None], ["Ada"], ["", "  "], ["Forename", "Surname"], [None, None, None, None, "17"], ["Bob"])
    assert [row["name"] for row in students_in(content)] == ["Ada", "Bob"]


def test_rows_without_a_name_are_reported_with_their_number():
    content = book(["Read this"], TITLES, ["Ada"], [None, None, None, "C:/p.jpg"], [None], [None, None, None, "C:/q.jpg"])
    with pytest.raises(spreadsheet.SpreadsheetError, match=r"row 4, 6\."):
        spreadsheet.read(content, FOLDER)


@pytest.mark.parametrize("text, path", [
    ('"C:\\my photos\\ada.jpg"', "C:\\my photos\\ada.jpg"), ("C:/p/ada.jpg", "C:/p/ada.jpg"),
    ("photos/ada.jpg", "C:\\lists\\photos\\ada.jpg"), ("", "")])
def test_photo_paths(text, path):
    assert students_in(book(TITLES, ["Ada", "", "", text]))[0]["photo_path"] == path


def test_own_lists_are_understood_too():
    """Another sheet name, other titles in another order, and lines above them."""
    content = book(["Set 9/Ma"], [], ["School ID", "Last name", "Tutor", "FORENAME"], [17, "Ng", "9X", "Ada"], sheet="Tabelle1")
    assert spreadsheet.read(content, FOLDER).unused == ["column 'Tutor'"]
    assert students_in(content) == [{"student_id": "17", "surname": "Ng", "name": "Ada"}]


@pytest.mark.parametrize("content, text", [
    (b"", "no Excel file"), (b"Name,Surname\nAda,Ng\n", "no Excel file"), (b"PK\x03\x04 damaged", "no Excel file"),
    (book(["Ada", "Ng"]), "titles of the columns"), (book(), "titles of the columns"),
    (book(["Photo Path", "Student ID"], ["C:/a.jpg", "1"]), "titles of the columns")])
def test_files_that_cannot_be_used_are_refused(content, text):
    with pytest.raises(spreadsheet.SpreadsheetError, match=text):
        students_in(content)


def test_text_that_excel_cannot_hold_does_not_stop_writing():
    rows = students_in(spreadsheet.write([Student("A\x07da\x00", "N\tg", "", "", "1")]))
    assert names(rows) == [("Ada", "N g", "")]


def test_titles_of_the_school_export_are_understood():
    content = book(["School ID", "Surname", "Preferred Name", "Forename (Firstname)"], [17, "Ng", "Addie", "Ada"])
    assert students_in(content) == [{"student_id": "17", "surname": "Ng", "preferred_name": "Addie", "name": "Ada"}]


def test_two_columns_for_the_same_are_refused():
    with pytest.raises(spreadsheet.SpreadsheetError, match="Name and First Name"):
        spreadsheet.read(book(["Name", "First Name", "Surname"], ["Ng, Ada", "Ada", "Ng"]), FOLDER)


def test_spaces_in_a_photo_path_stay():
    path = "C:\\my  photos\\Ada\xa0Ng.jpg"
    assert students_in(book(TITLES, ["Ada", "", "", f' "{path}" ']))[0]["photo_path"] == path
    students = {"1": Student("Ada", "", "", path, "1")}
    rows = spreadsheet.read(spreadsheet.write(students.values()), FOLDER).rows
    assert not spreadsheet.compare(spreadsheet.as_rows(students, FOLDER), spreadsheet.as_rows(students, FOLDER), rows)


def test_errors_of_excel_are_no_names():
    with pytest.raises(spreadsheet.SpreadsheetError, match=r"#N/A in row 3\."):
        spreadsheet.read(book(TITLES, ["Ada"], ["#N/A", "Ng"]), FOLDER)


def sheets(**lines):
    """The content of an Excel file with these sheets. A name that begins with "hidden" is hidden."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, rows in lines.items():
        sheet = workbook.create_sheet(title)
        sheet.sheet_state = "hidden" if title.startswith("hidden") else "visible"
        for line in rows:
            sheet.append(line)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_the_list_may_be_on_another_visible_sheet():
    found = spreadsheet.read(sheets(hidden=[TITLES, ["Old"]], Notes=[["Hello"]], Empty=[], List=[TITLES, ["Ada"]]), FOLDER)
    assert [row["name"] for row in found.rows] == ["Ada"] and found.unused == ["sheet 'hidden'", "sheet 'Notes'"]
    with pytest.raises(spreadsheet.SpreadsheetError, match="It looked in: Notes"):
        spreadsheet.read(sheets(hidden=[TITLES, ["Old"]], Notes=[["Hello"]]), FOLDER)


def test_sheet_with_a_wrong_size_is_read_completely():
    """Some programs save that the sheet has only one cell."""
    source, target = io.BytesIO(book(TITLES, ["Ada", "Ng"])), io.BytesIO()
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            text = old.read(name)
            if name.endswith("sheet1.xml"):
                assert b'<dimension ref="A1:E2"' in text
                text = text.replace(b'<dimension ref="A1:E2"', b'<dimension ref="A1"')
            new.writestr(name, text)
    assert names(students_in(target.getvalue())) == [("Ada", "Ng", "")]


# --- comparing --------------------------------------------------------------

def before_of(*students):
    """What the spreadsheet held before: students (name, preferred name, photo) with the IDs "1", "2", ... from row 3 on."""
    return spreadsheet.as_rows({str(i): student(*texts, student_id=str(i)) for i, texts in enumerate(students, 1)}, FOLDER)


def student(name, preferred_name="", photo_path="", student_id=None):
    first, _, last = name.partition(" ")
    return Student(first, last, preferred_name, photo_path, student_id)


def compare(before, *rows, current=None):
    """rows: (name, ID, preferred name, photo) from row 3 on."""
    found = [{**student(name, *texts, student_id="-").to_dict(), "student_id": student_id, "row": number}
             for number, (name, student_id, *texts) in enumerate(rows, 3)]
    return spreadsheet.compare(before if current is None else current, before, found)


def test_sorting_changes_nothing():
    assert not compare(before_of(["Ada Ng"], ["Bob Ox"], ["Cy Po"]), ["Cy Po", "3"], ["Ada Ng", "1"], ["Bob Ox", "2"])


def test_corrected_name_keeps_the_student():
    changes = compare(before_of(["Ada Ng", "", "C:/1.jpg"], ["Bob Ox"]), ["Ada Nguyen", "1", "", "C:/1.jpg"], ["Bob Ox", "2"])
    assert changes.changed == {"1": {"surname": "Nguyen"}} and not changes.added and not changes.removed


def test_names_pasted_over_the_old_ones_do_not_mix_up_photos():
    """A new student in the middle: all names below stand next to the ID, the photo and the preferred name of others."""
    before = before_of(["Ada Ng", "A", "C:/1.jpg"], ["Cy Po", "C", "C:/2.jpg"], ["Di Qu", "D", "C:/3.jpg"])
    changes = compare(before, ["Ada Ng", "1", "A", "C:/1.jpg"], ["Bob Ox", "2", "C", "C:/2.jpg"],
                      ["Cy Po", "3", "D", "C:/3.jpg"], ["Di Qu", ""])
    assert changes.ids == ["1", None, "2", "3"] and not changes.changed and not changes.removed and not changes.other_ids
    assert changes.added == {1: {"name": "Bob", "surname": "Ox", "student_id": ""}}


def test_new_photo_next_to_pasted_names_is_taken():
    before = before_of(["Ada Ng", "", "C:/1.jpg"], ["Cy Po", "", "C:/2.jpg"])
    changes = compare(before, ["Cy Po", "1", "", "C:/new.jpg"], ["Ada Ng", "2", "", "C:/2.jpg"])
    assert changes.changed == {"2": {"photo_path": "C:/new.jpg"}}


def test_another_student_typed_over_one_who_left():
    changes = compare(before_of(["Bob Ox", "Bobby", "C:/1.jpg"]), ["Dan Fy", "1", "Bobby", "C:/1.jpg"])
    assert changes.removed == ["1"] and changes.added == {0: {"name": "Dan", "surname": "Fy", "student_id": ""}}


def test_another_student_typed_over_one_who_was_removed_in_the_app():
    before = before_of(["Ada Smith", "", "C:/1.jpg"], ["", "Pip"])
    assert not compare(before, ["Ada Smith", "1", "Addie", "C:/1.jpg"], ["", "2", "Pip"], current=[])
    changes = compare(before, ["Ben Smith", "1", "", "C:/1.jpg"], ["", "2", "Pippa"], current=[])
    assert changes.ids == [None, None] and not changes.changed and not changes.removed
    assert changes.added == {0: {"name": "Ben", "surname": "Smith", "student_id": ""},
                             1: {"name": "", "surname": "", "preferred_name": "Pippa", "student_id": ""}}


def test_two_students_with_the_same_name_keep_their_own_id():
    changes = compare(before_of(["Ada Ng"], ["Ada Ng"]), ["Ada Ng", "2", "", "C:/2.jpg"], ["Ada Ng", "1"])
    assert changes.ids == ["2", "1"] and changes.changed == {"2": {"photo_path": "C:/2.jpg"}}


def test_missing_column_changes_nothing_in_it():
    before = before_of(["Ada Ng", "Addie", "C:/a.jpg"])
    assert not spreadsheet.compare(before, before, [{"row": 2, "name": "Ada", "surname": "Ng"}])


def test_students_with_only_a_preferred_name_are_not_mixed_up():
    changes = compare(before_of(["", "Pip"], ["", "Bo"]), ["", "", "Bo"], ["", "", "New"])
    assert changes.ids == ["2", None] and changes.removed == ["1"]


def test_changes_that_the_class_has_already_are_left_out():
    before = before_of(["Ada Ng"])
    here = before_of(["Ada Nguyen"], ["Bob Ox"])
    changes = compare(before, ["Ada Nguyen", "1"], ["Bob Ox", ""], current=here)
    assert not changes and changes.ids == ["1", "2"]


def test_other_id_is_noticed_but_not_taken():
    changes = compare(before_of(["Ada Ng"]), ["Ada Ng", "17"])
    assert not changes and changes.other_ids == ["1"]


def test_question_names_what_was_changed():
    students = {"1": Student("Ada", "Ng", "", "C:/1.jpg", "1"), "2": Student("Bob", "Ox", "", "", "2"),
                "3": Student("Cy", "Po", "", "", "3"), "4": Student("Di", "", "", "", "4"), "5": Student("Ed", "Ho", "", "C:/5.jpg", "5")}
    changes = spreadsheet.Changes([], {}, {
        "1": {"photo_path": ""}, "2": {"surname": "Fox", "photo_path": "C:/2.jpg"}, "3": {"name": "Cy Po", "surname": ""},
        "4": {"preferred_name": "Didi"}, "5": {"surname": "Hoe"}}, [], [])
    assert spreadsheet.describe(changes, students) == (
        "Changed, and keep their seats (5): Ada Ng (photo removed), Bob Ox → Bob Fox (new photo), "
        "Cy Po (name divided differently), Di → Di (Didi), Ed Ho → Ed Hoe (keeps the photo)")


@pytest.mark.parametrize("saved, known", [
    ({"mark": "x", "rows": None}, True), ({"mark": "x", "rows": before_of(["Ada Ng"])}, True), (None, False), ("x", False),
    ({"mark": 1, "rows": []}, False), ({"mark": "x", "rows": [{"id": "1"}]}, False), ({"mark": "x", "rows": "x"}, False)])
def test_only_complete_settings_are_used(saved, known):
    assert spreadsheet.is_known(saved) is known


# --- a new class from a spreadsheet -----------------------------------------

def press(parent, text):
    next(button for button in parent.findChildren(QPushButton) if button.text() == text).click()


def create_from(window, file, dialogs, name=None):
    """Go through the window "New Class from Excel" with this file."""
    dialogs.open_file = str(file)

    def action(dialog):
        press(dialog, "Choose Spreadsheet")
        if name is not None:
            dialog.name_edit.setText(name)
        press(dialog, "Create Class")
    in_dialog(action)
    window.new_class_from_excel()


def test_new_class_from_a_spreadsheet(window, dialogs, tmp_path):
    photo = tmp_path / "ada.jpg"
    photo.write_bytes(b"x")
    file = tmp_path / "9 Maths.xlsx"
    file.write_bytes(book(TITLES, ["Ada", "Ng", "", f'"{photo}"', "0017"], [None, None, "Pip"], ["Bob", "Ox", "", "C:/gone.jpg"],
                          ["Cy", "Po", "", "", "0017"]))
    create_from(window, file, dialogs)
    tab = window.tab_widget.currentWidget()
    assert tab.class_name == "9 Maths" and len(tab.desks) == 4 and tab.seating_arrangement == {}
    rows = read_rows("9 Maths", "students.csv")
    assert [line[1:4] for line in rows] == [["Ada", "Ng", ""], ["", "", "Pip"], ["Bob", "Ox", ""], ["Cy", "Po", ""]]
    assert rows[0][0] == "0017" and rows[0][4] == str(photo) and len({line[0] for line in rows}) == 4
    assert dialogs.kinds() == ["information"] and "4 students" in dialogs.shown[0][2]
    assert "spreadsheet of its own" in dialogs.shown[0][2] and "'9 Maths.xlsx' do not reach" in dialogs.shown[0][2]
    assert "not found for: Bob Ox" in dialogs.shown[0][2] and "Ada" not in dialogs.shown[0][2]
    assert [tab.student_list.item(i).text() for i in range(4)] == ["1. Ada Ng", "2. Bob Ox", "3. Cy Po", "4. Pip"]


@pytest.mark.parametrize("count, desks", [(1, 1), (30, 30), (450, 400)])
def test_new_class_has_a_desk_for_everyone_up_to_the_largest_grid(window, dialogs, tmp_path, count, desks):
    (tmp_path / "big.xlsx").write_bytes(book(TITLES, *([f"Name{i}"] for i in range(count))))
    create_from(window, tmp_path / "big.xlsx", dialogs)
    tab = window.tab_widget.currentWidget()
    assert len(tab.students) == count and len(tab.desks) == desks


@pytest.mark.parametrize("lines, text", [([], "no students in it yet"), ([[None, None, None, "C:/a.jpg"]], "no name in row 2")])
def test_no_class_without_any_name(window, dialogs, tmp_path, lines, text):
    (tmp_path / "x.xlsx").write_bytes(book(TITLES, *lines))
    create_from(window, tmp_path / "x.xlsx", dialogs, name="X")
    assert set(dialogs.kinds()) == {"warning"} and text in dialogs.shown[0][2]
    assert class_storage.saved_classes() == [] and window.class_tabs() == []


@pytest.mark.parametrize("name", ["", "a:b", "TAKEN"])
def test_new_class_needs_a_free_name(window, dialogs, tmp_path, name):
    make_class("Taken")
    (tmp_path / "x.xlsx").write_bytes(book(TITLES, ["Ada"]))
    create_from(window, tmp_path / "x.xlsx", dialogs, name=name)
    assert dialogs.shown[-1][1] == "Invalid Class Name" and len(class_storage.saved_classes()) == 1


def test_empty_spreadsheet_is_created_opened_and_read_when_the_class_is_created(dialogs, tmp_path):
    dialog = ExcelClassDialog()
    dialogs.save_file = str(tmp_path / "10B")  # without the ending
    press(dialog, "Create Empty Spreadsheet")
    file = tmp_path / "10B.xlsx"
    assert dialogs.opened == [file] and students_in(file.read_bytes()) == []
    assert dialog.name_edit.text() == "10B"
    dialog.accept()
    assert dialog.result() != QDialog.Accepted and "no students in it yet" in dialogs.shown[-1][2]
    file.write_bytes(book(TITLES, ["Ada"]))  # saved in Excel
    dialog.accept()
    assert dialog.result() == QDialog.Accepted and [row["name"] for row in dialog.content.rows] == ["Ada"]


def test_empty_spreadsheet_does_not_replace_a_file_unasked(dialogs, tmp_path):
    (tmp_path / "10B.xlsx").write_bytes(b"filled in")
    dialog = ExcelClassDialog()
    dialogs.save_file, dialogs.answer = str(tmp_path / "10B"), QMessageBox.No
    press(dialog, "Create Empty Spreadsheet")
    assert dialogs.kinds() == ["question"] and (tmp_path / "10B.xlsx").read_bytes() == b"filled in" and not dialog.file
    dialogs.answer = QMessageBox.Yes
    press(dialog, "Create Empty Spreadsheet")
    assert students_in((tmp_path / "10B.xlsx").read_bytes()) == [] and dialog.file == tmp_path / "10B.xlsx"


def test_suggested_file_name_is_valid(monkeypatch):
    offered = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *args: (offered.append(Path(args[2]).name) or "", "")))  # cancelled
    dialog = ExcelClassDialog()
    for name in ("9/Ma: a", "??", ""):
        dialog.name_edit.setText(name)
        press(dialog, "Create Empty Spreadsheet")
    assert offered == ["9Ma a.xlsx", "New Class.xlsx", "New Class.xlsx"]


def test_class_name_follows_the_file_until_the_user_types_one(dialogs, tmp_path):
    dialog = ExcelClassDialog()
    for name in ("A", "B", "C"):
        (tmp_path / f"{name}.xlsx").write_bytes(book(TITLES + ["Tutor"], ["Ada", "", "", "", "", "9X"]))
        dialogs.open_file = str(tmp_path / f"{name}.xlsx")
        press(dialog, "Choose Spreadsheet")
        if name == "B":
            assert dialog.class_name() == "B" and "Not used: column 'Tutor'" in dialog.file_label.text()
            dialog.name_edit.setText("My class")
    assert dialog.class_name() == "My class" and dialog.file.name == "C.xlsx"


def test_dialog_without_a_file_or_with_a_lost_one(dialogs, tmp_path):
    dialog = ExcelClassDialog()
    press(dialog, "Choose Spreadsheet")  # cancelled
    dialog.name_edit.setText("X")
    dialog.accept()
    assert [title for _, title, _ in dialogs.shown] == ["No Spreadsheet"]
    dialog.take(tmp_path / "gone.xlsx", "")
    dialog.accept()
    assert dialogs.shown[-1][1] == "Spreadsheet Not Read" and dialog.result() != QDialog.Accepted


def test_empty_spreadsheet_that_cannot_be_saved_is_reported(dialogs, tmp_path):
    dialog = ExcelClassDialog()
    dialogs.save_file = str(tmp_path / "no folder" / "x.xlsx")
    press(dialog, "Create Empty Spreadsheet")
    assert dialogs.kinds() == ["critical"] and dialogs.opened == [] and dialog.file is None


@pytest.mark.parametrize("way", ["button", "menu"])
def test_new_class_from_excel_can_be_chosen(window, way):
    titles = []

    def action(dialog):
        titles.append(dialog.windowTitle())
        dialog.reject()
    in_dialog(action)
    if way == "button":
        next(b for b in window.welcome_tab.findChildren(QPushButton) if "New Class from Excel" in b.text()).click()
    else:
        next(a for a in window.findChildren(QAction) if a.text() == "New Class from Excel").trigger()
    assert titles == ["New Class from Excel"] and class_storage.saved_classes() == []


# --- the spreadsheet of a class ---------------------------------------------

def file_of(tab):
    return tab.folder / "students.xlsx"


def edit_in_excel(tab, change):
    """Open the spreadsheet of the class, change it with change(sheet), and save it. Row 3 is the first student."""
    workbook = load_workbook(file_of(tab))
    change(workbook["Students"])
    workbook.save(file_of(tab))


def test_open_spreadsheet_creates_it_with_the_students(open_tab, dialogs):
    tab = open_tab("A", students=3)
    press(tab, "Open Spreadsheet")
    assert dialogs.opened == [file_of(tab)] and dialogs.shown == []
    assert [row["student_id"] for row in students_in(file_of(tab).read_bytes(), tab.folder)] == ["s0", "s1", "s2"]
    tab.check_spreadsheet()
    assert dialogs.shown == []  # written by the app itself


def test_spreadsheet_of_an_old_class(open_tab, dialogs):
    tab = open_tab("A", old_format=True)
    press(tab, "Open Spreadsheet")
    assert dialogs.opened == [file_of(tab)] and len(reopen("A").students) == 6


def test_changes_in_excel_are_taken_over(open_tab, dialogs):
    tab = open_tab("A", students=4)
    press(tab, "Open Spreadsheet")

    def change(sheet):
        sheet["B3"] = "Corrected"
        sheet["C4"] = "Nick"
        sheet["D5"] = '"C:\\p\\gone.jpg"'
        for cell in sheet[6]:
            cell.value = None
        sheet["A7"], sheet["B7"] = "Neu", "Student"
    edit_in_excel(tab, change)
    before = seats_on_disk("A")
    tab.check_spreadsheet()
    question = dialogs.shown[0]
    assert question[:2] == ("question", "Spreadsheet Changed")
    for text in ("New (1): Neu Student", "Name0 Surname0 → Name0 Corrected", "Name1 Surname1 → Name1 Surname1 (Nick)",
                 "Name2 Surname2 (new photo)", "Removed, also from their seats (1): Name3 Surname3"):
        assert text in question[2]
    assert dialogs.shown[1][0] == "information" and "Name2 Surname2" in dialogs.shown[1][2]
    rows = read_rows("A", "students.csv")
    assert [line[1:3] for line in rows] == [["Name0", "Corrected"], ["Name1", "Surname1"], ["Name2", "Surname2"], ["Neu", "Student"]]
    assert rows[1][3] == "Nick" and rows[2][4] == "C:\\p\\gone.jpg" and rows[3][0]
    left = {desk: student_id for desk, student_id in before.items() if student_id != "s3"}
    assert seats_on_disk("A") == seats_on_screen(tab) == tab.seating_arrangement == left
    assert next(desk for desk in tab.view.desks if desk.student_id == "s0").name == "Name0 Corrected"
    assert tab.student_list.count() == 4
    tab.check_spreadsheet()
    assert len(dialogs.shown) == 2 and reopen("A").spreadsheet == tab.spreadsheet  # not asked again


def test_refused_changes_leave_the_class_alone(open_tab, dialogs):
    tab = open_tab("A")
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.delete_rows(3))
    dialogs.answer = QMessageBox.No
    before = read_rows("A", "students.csv")
    tab.check_spreadsheet()
    tab.check_spreadsheet()
    assert dialogs.kinds() == ["question"] and read_rows("A", "students.csv") == before and len(tab.students) == 6
    again = reopen("A")
    again.check_spreadsheet()
    assert dialogs.kinds() == ["question"]  # remembered
    press(tab, "Open Spreadsheet")
    assert len(students_in(file_of(tab).read_bytes(), tab.folder)) == 6 and dialogs.kinds() == ["question"]


@pytest.mark.parametrize("change, default", [
    (lambda sheet: sheet.cell(4, 1, "Neu"), QMessageBox.Yes), (lambda sheet: sheet.delete_rows(3), QMessageBox.No)])
def test_enter_does_not_remove_students(open_tab, dialogs, monkeypatch, change, default):
    tab = open_tab("A", students=2)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, change)
    defaults = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *args: defaults.append(args[-1]) or QMessageBox.No))
    tab.check_spreadsheet()
    assert defaults == [default]


@pytest.mark.parametrize("saved", ["x", {"mark": 1}, {"mark": "x", "rows": [{"id": "s0"}]}])
def test_settings_about_the_spreadsheet_changed_by_hand_are_ignored(open_tab, dialogs, saved):
    folder = make_class("A", students=1)
    settings = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    (folder / "settings.json").write_text(json.dumps({**settings, "spreadsheet": saved}), encoding="utf-8")
    tab = reopen("A")
    press(tab, "Open Spreadsheet")
    assert dialogs.shown == [] and dialogs.opened == [file_of(tab)]


def test_spreadsheet_that_cannot_be_replaced_stays_without_leftovers(tmp_path, monkeypatch):
    file = tmp_path / "students.xlsx"
    file.write_bytes(b"old")

    def refuse(*args):
        raise PermissionError("in use")
    monkeypatch.setattr(class_storage, "_replace", refuse)
    with pytest.raises(PermissionError):
        spreadsheet.save(file, b"new")
    assert file.read_bytes() == b"old" and list(tmp_path.glob("students*")) == [file]


def test_changes_that_are_not_taken_over_yet_are_not_overwritten(open_tab, dialogs):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    press(tab, "Open Spreadsheet")
    assert dialogs.kinds() == ["question"] and len(tab.students) == 2
    assert [row["name"] for row in students_in(file_of(tab).read_bytes(), tab.folder)] == ["Name0", "Neu"]


def test_student_added_here_while_excel_is_open_stays(open_tab, dialogs):
    tab = open_tab("A", students=2)
    press(tab, "Open Spreadsheet")
    tab.students["here"] = Student("Added", "Here", student_id="here")
    tab.students["s1"].preferred_name = "Changed here"
    edit_in_excel(tab, lambda sheet: sheet.cell(5, 1, "Neu"))
    tab.check_spreadsheet()
    assert "New (1): Neu" in dialogs.shown[0][2] and "Removed" not in dialogs.shown[0][2] and "Changed" not in dialogs.shown[0][2]
    edit_in_excel(tab, lambda sheet: sheet.cell(6, 1, "Neu2"))
    tab.check_spreadsheet()
    assert "Removed" not in dialogs.shown[1][2]
    assert [line[1] for line in read_rows("A", "students.csv")] == ["Name0", "Name1", "Added", "Neu", "Neu2"]
    assert tab.students["s1"].preferred_name == "Changed here"
    press(tab, "Open Spreadsheet")  # brings the file up to date
    assert len(students_in(file_of(tab).read_bytes(), tab.folder)) == 5


def test_changes_made_here_are_not_taken_back_after_the_class_was_closed(open_tab, dialogs):
    tab = open_tab("A", students=3)
    press(tab, "Open Spreadsheet")
    tab.students["s0"].photo_path = "C:/assigned.jpg"
    tab.students["s1"].surname = "Corrected"
    tab.students["here"] = Student("Added", "Here", student_id="here")
    assert tab.save_class_data()
    edit_in_excel(tab, lambda sheet: sheet.cell(5, 3, "Nick"))
    again = reopen("A")
    again.check_spreadsheet()
    question = dialogs.shown[0][2]
    assert "keep their seats (1): Name2 Surname2 → Name2 Surname2 (Nick)" in question
    assert "New" not in question and "Removed" not in question
    assert [line[1:] for line in read_rows("A", "students.csv")] == [
        ["Name0", "Surname0", "", "C:/assigned.jpg"], ["Name1", "Corrected", "", ""], ["Name2", "Surname2", "Nick", ""],
        ["Added", "Here", "", ""]]


def test_unknown_which_side_is_newer(open_tab, dialogs):
    """An older version of the app has saved the class without what it knew about the spreadsheet."""
    tab = open_tab("A", students=2)
    press(tab, "Open Spreadsheet")
    tab.students["here"] = Student("Added", "Here", student_id="here")
    tab.spreadsheet = {"mark": "", "rows": None}
    tab.check_spreadsheet()
    assert "does not know which" in dialogs.shown[0][2] and "Removed" in dialogs.shown[0][2]


def test_student_added_in_excel_keeps_the_seat_when_the_name_is_corrected(open_tab, dialogs):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: (sheet.cell(4, 1, "Neu"), sheet.cell(4, 2, "Studnt")))
    tab.check_spreadsheet()
    new_id = next(student_id for student_id in tab.students if student_id != "s0")
    tab.assign_student_to_seat(new_id, 0, 2)
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 2, "Student"))  # Excel was open all the time: no ID in the row
    tab.check_spreadsheet()
    assert tab.students[new_id].surname == "Student" and seats_on_disk("A")[0, 2] == new_id
    press(tab, "Open Spreadsheet")  # now the ID gets into the file
    assert [row["student_id"] for row in students_in(file_of(tab).read_bytes(), tab.folder)] == ["s0", new_id]


def test_same_student_added_here_and_in_excel_is_added_once(open_tab, dialogs):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    dialogs.answer = QMessageBox.No
    tab.check_spreadsheet()
    tab.students["here"] = Student("Neu", student_id="here")
    dialogs.answer = QMessageBox.Yes
    edit_in_excel(tab, lambda sheet: sheet.cell(5, 1, "Neu2"))
    tab.check_spreadsheet()
    assert "New (1): Neu2" in dialogs.shown[1][2]
    assert [student.name for student in tab.students.values()] == ["Name0", "Neu", "Neu2"]


def test_other_id_typed_in_excel_is_answered_with_a_message(open_tab, dialogs):
    tab = open_tab("A", students=2)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(3, 5, "17"))
    tab.check_spreadsheet()
    tab.check_spreadsheet()
    assert [title for _, title, _ in dialogs.shown] == ["Student IDs Stay"] and list(tab.students) == ["s0", "s1"]
    press(tab, "Open Spreadsheet")
    assert [row["student_id"] for row in students_in(file_of(tab).read_bytes(), tab.folder)] == ["s0", "s1"]


def test_own_columns_and_sheets_are_not_removed_unasked(open_tab, dialogs):
    tab = open_tab("A", students=2)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: (sheet.cell(2, 6, "Target"), sheet.cell(3, 6, "7"),
                                      sheet.parent.create_sheet("Notes").append(["x"])))
    press(tab, "Open Spreadsheet")
    assert dialogs.shown == []  # nothing to write
    tab.students["s0"].name = "Here"
    own = file_of(tab).read_bytes()
    dialogs.answer = QMessageBox.No
    press(tab, "Open Spreadsheet")
    assert "column 'Target', sheet 'Notes'" in dialogs.shown[0][2] and file_of(tab).read_bytes() == own
    assert len(dialogs.opened) == 3
    dialogs.answer = QMessageBox.Yes
    press(tab, "Open Spreadsheet")
    assert file_of(tab).read_bytes() != own and tab.students["s0"].name == "Here"


def change_elsewhere(tab):
    file = tab.folder / "students.csv"
    file.write_bytes(file.read_bytes() + b"x9,Else,Where,,\r\n")


@pytest.mark.parametrize("answer", [QMessageBox.Yes, QMessageBox.No])
def test_class_files_changed_elsewhere_are_noticed_before_the_spreadsheet_is_written(open_tab, dialogs, answer):
    tab = open_tab("A", students=1)
    change_elsewhere(tab)
    tab.students["s0"].name = "Here"
    dialogs.answer = answer
    press(tab, "Open Spreadsheet")
    assert [title for _, title, _ in dialogs.shown] == ["Files Changed"]
    if answer == QMessageBox.No:
        assert dialogs.opened == [] and not file_of(tab).exists() and len(read_rows("A", "students.csv")) == 2
    else:
        assert [row["name"] for row in students_in(file_of(tab).read_bytes(), tab.folder)] == ["Here"]
        assert [line[1] for line in read_rows("A", "students.csv")] == ["Here"]


def test_class_changed_elsewhere_is_loaded_again_before_its_spreadsheet_is_written(open_tab, window, dialogs):
    tab = open_tab("A", students=1)
    change_elsewhere(tab)
    press(tab, "Open Spreadsheet")
    assert dialogs.shown == [] and dialogs.opened == [] and not file_of(tab).exists()
    QTest.qWait(20)
    new = window.tab_widget.currentWidget()
    assert new is not tab and len(new.students) == 2
    press(new, "Open Spreadsheet")
    assert len(students_in(file_of(new).read_bytes(), new.folder)) == 2


def test_student_removed_here_while_excel_is_open_does_not_come_back(open_tab, dialogs):
    tab = open_tab("A", students=2, seated=False)
    press(tab, "Open Spreadsheet")
    del tab.students["s1"]
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 3, "Nick"))
    tab.check_spreadsheet()
    assert list(tab.students) == ["s0"] and dialogs.shown == []


@pytest.mark.parametrize("change, text", [
    (lambda sheet: sheet.cell(9, 4, "C:/only/photo.jpg"), "no name in row 9"),
    (lambda sheet: sheet.delete_rows(3, 9), "no students"), (lambda sheet: sheet.delete_rows(2), "titles of the columns")])
def test_mistake_in_the_spreadsheet_is_reported_once(open_tab, dialogs, change, text):
    tab = open_tab("A")
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, change)
    wrong = file_of(tab).read_bytes()
    tab.check_spreadsheet()
    tab.check_spreadsheet()
    assert dialogs.kinds() == ["warning"] and text in dialogs.shown[0][2] and len(tab.students) == 6
    dialogs.answer = QMessageBox.No
    press(tab, "Open Spreadsheet")
    assert file_of(tab).read_bytes() == wrong and len(dialogs.opened) == 2  # open it to correct it
    dialogs.answer = QMessageBox.Yes
    press(tab, "Open Spreadsheet")
    assert len(students_in(file_of(tab).read_bytes(), tab.folder)) == 6 and len(dialogs.opened) == 3


def test_spreadsheet_still_open_in_excel(open_tab, dialogs, monkeypatch):
    tab = open_tab("A")
    press(tab, "Open Spreadsheet")

    def refuse(file, content):
        raise PermissionError("in use")
    monkeypatch.setattr(spreadsheet, "save", refuse)
    press(tab, "Open Spreadsheet")
    assert dialogs.shown == [] and len(dialogs.opened) == 2  # nothing new to write
    tab.students["s0"].name = "Here"
    press(tab, "Open Spreadsheet")
    assert [title for _, title, _ in dialogs.shown] == ["Spreadsheet Still Open"] and len(dialogs.opened) == 2


def test_locked_spreadsheet_is_opened_if_only_the_ids_are_missing(open_tab, dialogs, monkeypatch):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    tab.check_spreadsheet()
    monkeypatch.setattr(spreadsheet, "save", lambda file, content: (_ for _ in ()).throw(PermissionError("in use")))
    press(tab, "Open Spreadsheet")
    assert dialogs.kinds() == ["question"] and len(dialogs.opened) == 2


def test_names_pasted_over_the_old_ones_in_a_class(open_tab, dialogs):
    tab = open_tab("A", students=3)
    for student_id, student in tab.students.items():
        student.photo_path = f"C:/{student_id}.jpg"
    press(tab, "Open Spreadsheet")

    def paste(sheet):
        for number, name in enumerate(("Name0 Surname0", "Neu Student", "Name1 Surname1", "Name2 Surname2"), 3):
            sheet.cell(number, 1).value, sheet.cell(number, 2).value = name.split()
    edit_in_excel(tab, paste)
    seats = dict(tab.seating_arrangement)
    tab.check_spreadsheet()
    assert "New (1): Neu Student" in dialogs.shown[0][2] and "Changed" not in dialogs.shown[0][2]
    press(tab, "Open Spreadsheet")
    in_file = {row["name"]: row for row in students_in(file_of(tab).read_bytes(), tab.folder)}
    assert tab.seating_arrangement == seats and len(dialogs.shown) == 1
    assert [(in_file[f"Name{i}"]["student_id"], in_file[f"Name{i}"]["photo_path"]) for i in range(3)] == [
        (f"s{i}", f"C:/s{i}.jpg") for i in range(3)]
    assert in_file["Neu"]["photo_path"] == "" and in_file["Neu"]["student_id"] in tab.students


def test_excel_is_not_opened_if_the_class_cannot_be_saved_afterwards(open_tab, dialogs, monkeypatch):
    tab = open_tab("A")
    real_save, calls = class_storage.save, []

    def save(*args):
        calls.append(args)
        if len(calls) == 2:
            raise OSError("disk full")
        real_save(*args)
    monkeypatch.setattr(class_storage, "save", save)
    press(tab, "Open Spreadsheet")
    assert dialogs.kinds() == ["critical"] and dialogs.opened == []
    tab.check_spreadsheet()
    press(tab, "Open Spreadsheet")
    assert dialogs.kinds() == ["critical"] and len(dialogs.opened) == 1


@pytest.mark.parametrize("answer", [QMessageBox.Yes, QMessageBox.No])
def test_class_and_spreadsheet_changed_elsewhere(open_tab, window, dialogs, answer):
    """The class files come first. Without changes here nothing is asked about them."""
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    change_elsewhere(tab)
    dialogs.answer = answer
    press(tab, "Open Spreadsheet")
    assert dialogs.shown == [] and len(dialogs.opened) == 1
    window.spreadsheet_timer.setInterval(0)
    QTest.qWait(50)
    assert [title for _, title, _ in dialogs.shown] == ["Spreadsheet Changed"]
    assert "New (1): Neu" in dialogs.shown[0][2] and "Removed" not in dialogs.shown[0][2]
    assert len(read_rows("A", "students.csv")) == (3 if answer == QMessageBox.Yes else 2)


def test_damaged_class_files_are_not_asked_about_again_and_again(open_tab, dialogs):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    (tab.folder / "settings.json").write_text("damaged", encoding="utf-8")
    dialogs.answer = QMessageBox.No
    assert not tab.check_spreadsheet()
    tab.check_spreadsheet()
    assert [title for _, title, _ in dialogs.shown] == ["Files Changed"]
    dialogs.answer = QMessageBox.Yes
    press(tab, "Open Spreadsheet")  # now all is asked and done
    assert [title for _, title, _ in dialogs.shown[1:]] == ["Files Changed", "Spreadsheet Changed"]
    assert len(reopen("A").students) == 2


def test_locked_class_files_are_reported_once(open_tab, dialogs, monkeypatch):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    with monkeypatch.context() as patch:
        patch.setattr(class_storage, "read_files", lambda folder: (_ for _ in ()).throw(PermissionError("in use")))
        tab.check_spreadsheet()
        tab.check_spreadsheet()
    assert [title for _, title, _ in dialogs.shown] == ["Save Error"] and len(tab.students) == 1
    assert tab.save_class_data() and tab.check_spreadsheet()  # free again: now the question comes
    assert len(tab.students) == 2


def test_no_program_for_excel_files(open_tab, dialogs, monkeypatch):
    def fail(file):
        raise spreadsheet.SpreadsheetError("Windows found no program")
    monkeypatch.setattr(spreadsheet, "start", fail)
    press(open_tab("A"), "Open Spreadsheet")
    assert dialogs.kinds() == ["critical"] and "no program" in dialogs.shown[0][2]


def test_start_reports_that_no_program_is_found(monkeypatch, tmp_path, real_start):
    def fail(file):
        raise OSError(1155, "No application")
    monkeypatch.setattr("os.startfile", fail)
    with pytest.raises(spreadsheet.SpreadsheetError, match="Is Excel installed"):
        real_start(tmp_path / "x.xlsx")


def test_failed_save_after_taking_over_is_reported(open_tab, dialogs, monkeypatch):
    tab = open_tab("A", students=1)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.cell(4, 1, "Neu"))
    with monkeypatch.context() as patch:
        patch.setattr(class_storage, "save", lambda *args: (_ for _ in ()).throw(OSError("disk full")))
        tab.check_spreadsheet()
    assert dialogs.kinds() == ["question", "critical"] and len(tab.students) == 2
    assert tab.save_class_data() and len(reopen("A").students) == 2


def test_undo_after_taking_over_does_not_bring_back_a_removed_student(open_tab, dialogs):
    tab = open_tab("A", students=2, rows=1, cols=3)
    tab.assign_student_to_seat("s1", 0, 4)
    press(tab, "Open Spreadsheet")
    edit_in_excel(tab, lambda sheet: sheet.delete_rows(4))
    tab.check_spreadsheet()
    tab.view.undo()
    assert seats_on_disk("A") == seats_on_screen(tab) == {(0, 0): "s0"}


def test_import_over_a_class_does_not_ask_about_its_old_spreadsheet(open_tab, window, dialogs):
    from test_main_window import class_data
    tab = open_tab("A")
    press(tab, "Open Spreadsheet")
    window._create_imported_class("A", class_data("New"), 2, 2, show_success=False)
    new = window.tab_widget.currentWidget()
    new.check_spreadsheet()
    assert new is not tab and dialogs.shown == []
    press(new, "Open Spreadsheet")
    assert len(students_in(file_of(new).read_bytes(), new.folder)) == 1


def test_class_without_a_spreadsheet_saves_nothing_about_it(open_tab):
    tab = open_tab("A")
    tab.check_spreadsheet()
    assert tab.save_class_data() and not file_of(tab).exists()
    assert "spreadsheet" not in json.loads((tab.folder / "settings.json").read_text(encoding="utf-8"))


# --- when the app looks at the spreadsheet ----------------------------------

@pytest.fixture
def checks(monkeypatch):
    """The names of the classes whose spreadsheet was checked."""
    calls = []
    monkeypatch.setattr(ClassTab, "check_spreadsheet", lambda tab: calls.append(tab.class_name))
    return calls


def test_checked_when_the_window_is_active_again_and_when_the_tab_changes(open_tab, window, checks):
    open_tab("A")
    open_tab("B")
    window.spreadsheet_timer.setInterval(0)
    window.show()
    QApplication.setActiveWindow(window)
    QTest.qWait(20)
    checks.clear()
    QApplication.setActiveWindow(None)
    QTest.qWait(20)
    assert checks == []
    QApplication.setActiveWindow(window)
    QTest.qWait(20)
    assert checks == ["B"]
    window.tab_widget.setCurrentIndex(1)
    QTest.qWait(20)
    assert checks == ["B", "A"]
    window.tab_widget.setCurrentIndex(0)  # the Home tab
    QTest.qWait(20)
    assert checks == ["B", "A"]


def test_check_waits_for_the_mouse_button_and_for_open_windows(open_tab, window, checks, monkeypatch):
    open_tab("A")
    window.spreadsheet_timer.stop()
    with monkeypatch.context() as patch:
        patch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
        window.check_spreadsheet()
        assert checks == [] and window.spreadsheet_timer.isActive()
    window.spreadsheet_timer.stop()
    in_dialog(lambda dialog: window.check_spreadsheet())
    QDialog(window).exec_()
    assert checks == []
    window.check_spreadsheet()
    assert checks == ["A"]
