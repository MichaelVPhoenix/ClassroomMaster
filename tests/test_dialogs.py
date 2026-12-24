import pytest
from PyQt5.QtWidgets import QDialog

from HelpDialog import HelpDialog
from ImportClassDialog import ImportClassDialog
from NewClassDialog import NewClassDialog
from Student import Student
from StudentDialog import StudentDialog
from conftest import make_class
from test_html_parser import table


def test_student_dialog_reads_the_fields():
    dialog = StudentDialog()
    dialog.name_edit.setText("  Ada ")
    dialog.surname_edit.setText("Lovelace")
    dialog.accept()
    student = dialog.get_student()
    assert dialog.result() == QDialog.Accepted
    assert (student.name, student.surname) == ("Ada", "Lovelace") and len(student.student_id) == 8


def test_student_dialog_needs_a_name(dialogs):
    dialog = StudentDialog()
    dialog.accept()
    assert dialog.result() != QDialog.Accepted and dialogs.kinds() == ["warning"]


def test_student_dialog_accepts_a_preferred_name_alone():
    dialog = StudentDialog()
    dialog.preferred_name_edit.setText("Addie")
    dialog.accept()
    assert dialog.result() == QDialog.Accepted and dialog.get_student().get_full_name() == "Addie"


def test_student_dialog_edits_an_existing_student():
    student = Student("Ada", "Lovelace", "Addie", "gone.jpg", "42")
    assert StudentDialog(student).get_student().to_dict() == student.to_dict()


@pytest.mark.parametrize("name, ok", [("10A Maths", True), ("", False), ("a:b", False), ("ends.", False)])
def test_new_class_name_rules(dialogs, name, ok):
    dialog = NewClassDialog()
    dialog.name_edit.setText(name)
    dialog.accept()
    assert (dialog.result() == QDialog.Accepted) is ok and bool(dialogs.shown) is not ok


def test_new_class_cannot_get_the_name_of_a_saved_one(dialogs):
    make_class("10A Maths", folder="anything")
    dialog = NewClassDialog()
    dialog.name_edit.setText(" 10a maths ")
    dialog.accept()
    assert dialog.result() != QDialog.Accepted and "already" in dialogs.shown[0][2]


def test_import_dialog_starts_afresh_with_another_file(tmp_path, dialogs):
    dialog = ImportClassDialog()
    for name in ("One", "Two"):
        file = tmp_path / f"{name}.html"
        file.write_text(table(f"Set Name: {name}", [["1.", "101", "A", "", "B"]]), encoding="utf-8")
        dialogs.open_file = str(file)
        dialog.browse_html_file()
        assert dialog.get_import_data() is None and not dialog.import_btn.isEnabled()
        dialog.on_class_selected(dialog.class_list.item(0))
        assert dialog.get_import_data()["class_name"] == name


def test_import_dialog_flow(tmp_path, dialogs):
    file = tmp_path / "export.html"
    file.write_text(table("Set Name: 9/Ma1", [["1.", "101", "Lovelace", "Ada", "Augusta"]]), encoding="utf-8")
    dialogs.open_file = str(file)
    dialog = ImportClassDialog()
    assert dialog.get_import_data() is None
    dialog.browse_html_file()
    dialog.on_class_selected(dialog.class_list.item(0))
    data = dialog.get_import_data()
    assert (data["class_name"], data["rows"], data["cols"]) == ("9_Ma1", 1, 1)
    assert dialog.import_btn.isEnabled() and "Ada Lovelace" in dialog.preview_label.text()
    dialog.import_all_classes()
    assert dialog.get_import_data()["import_all"] is True


def test_help_opens():
    assert "User Guide" in HelpDialog().get_help_content()
