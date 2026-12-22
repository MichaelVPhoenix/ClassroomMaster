"""Saving and loading classes, also with files that were edited in Excel, copied by hand or damaged."""
import os
from pathlib import Path

import pytest

import class_storage
from class_storage import ClassData, ClassFileError
from Student import Student
from conftest import make_class, read_rows, seats_on_disk


def load(folder="A"):
    return class_storage.load(class_storage.classes_folder() / folder)


def test_create_and_load():
    zoe = Student("Zoë", "Ng", 'the "Z"', "C:/photos/7.jpg", "7")
    data = ClassData("Maths / Zoë", 3, 7, "C:/photos", [1, 3], [0], {"7": zoe}, {(2, 6): "7"})
    folder = class_storage.create(data)
    again = class_storage.load(folder)
    assert folder.name == "Maths  Zoë" and sorted(os.listdir(folder)) == [
        "seating_arrangement.csv", "settings.json", "students.csv"]
    assert again.students.pop("7").to_dict() == data.students.pop("7").to_dict() == zoe.to_dict()
    assert again == data


def test_folder_without_files_is_an_empty_class():
    Path("classes/By hand").mkdir(parents=True)
    assert load("By hand") == ClassData("By hand", 5, 6)


# --- files edited by hand --------------------------------------------------

def test_files_saved_by_excel_with_semicolons():
    folder = make_class("A")
    for name in ("students.csv", "seating_arrangement.csv"):
        text = (folder / name).read_text(encoding="utf-8")
        (folder / name).write_text(text.replace(",", ";"), encoding="utf-8-sig")
    data = load()
    assert len(data.students) == len(data.seating_arrangement) == 6 and data.students["s1"].surname == "Surname1"


@pytest.mark.parametrize("student_id", ["1.23457E+11", "1,23457E+11", "1E+11"])
def test_ids_shortened_by_excel_are_refused(student_id):
    folder = make_class("A", students=1)
    file = folder / "students.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("s0", f'"{student_id}"'), encoding="utf-8")
    with pytest.raises(ClassFileError, match="Excel has shortened"):
        load()


def test_line_copied_by_hand_becomes_a_student_of_its_own():
    with open(make_class("A", students=1) / "students.csv", "a", encoding="utf-8") as f:
        f.write("s0,Copy,Surname,,\n")
    data = load()
    assert [s.name for s in data.students.values()] == ["Name0", "Copy"] and data.seating_arrangement == {(0, 0): "s0"}
    assert all(key == student.student_id for key, student in data.students.items())


@pytest.mark.parametrize("line", ["1,1,ghost", "0,1,s0", "0,0,s1", "9,0,s1", "-1,0,s1", "x,0,s1", "1", ",,"])
def test_seats_that_fit_nobody_are_left_out(line):
    folder = make_class("A", students=2)
    (folder / "seating_arrangement.csv").write_text(f"row,col,student_id\n0,0,s0\n{line}\n", encoding="utf-8")
    assert load().seating_arrangement == {(0, 0): "s0"}


def test_relative_photo_paths_start_at_the_program(tmp_path, monkeypatch):
    file = make_class("A", students=1) / "students.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("Surname0,,", "Surname0,,./files/0.jpg"), encoding="utf-8")
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    assert load().students["s0"].photo_path == str(tmp_path / "files" / "0.jpg")


@pytest.mark.parametrize("saved, used", [(0, 1), (-3, 1), (1000, 20)])
def test_grid_size_outside_the_limits_is_corrected(saved, used):
    make_class("A", students=0, rows=saved, cols=saved)
    data = load()
    assert (data.rows, data.cols) == (used, used)


# --- damaged files ---------------------------------------------------------

@pytest.mark.parametrize("missing", [("settings.json",), ("students.csv",), ("seating_arrangement.csv",),
                                     ("settings.json", "students.csv")])
def test_class_with_a_missing_file_is_refused(missing):
    folder = make_class("A")
    for name in missing:
        (folder / name).unlink()
    with pytest.raises(ClassFileError, match=", ".join(missing)):
        load()


@pytest.mark.parametrize("filename, content", [
    ("settings.json", ""),
    ("settings.json", "[1]"),
    ("settings.json", '{"rows": "many"}'),
    ("settings.json", '{"aisle_after_cols": 3}'),
    ("students.csv", ""),
    ("students.csv", "s0,Name,Surname,,\n"),
    ("students.csv", 'student_id,name\ns0,"never closed\ns1,B\n'),
    ("seating_arrangement.csv", 'row,col,student_id\n0,0,"s0\n'),
])
def test_damaged_file_is_refused(filename, content):
    (make_class("A") / filename).write_text(content, encoding="utf-8")
    with pytest.raises(ClassFileError, match=filename):
        load()


def test_missing_folder_is_refused_and_not_created():
    with pytest.raises(ClassFileError):
        load("gone")
    assert not Path("classes").exists()


# --- writing ---------------------------------------------------------------

def test_file_locked_for_a_moment_is_still_saved(monkeypatch):
    folder = make_class("A")
    data, calls, replace = load(), [], os.replace

    def locked_twice(*args):
        calls.append(args)
        if len(calls) < 3:
            raise PermissionError("virus scanner")
        replace(*args)
    monkeypatch.setattr(class_storage.os, "replace", locked_twice)
    data.seating_arrangement.clear()
    class_storage.save(folder, data)
    assert len(calls) == 5 and seats_on_disk("A") == {}


def test_failed_new_class_leaves_no_folder(monkeypatch):
    def fail(*args):
        raise OSError("disk full")
    monkeypatch.setattr(class_storage.os, "fsync", fail)
    with pytest.raises(OSError, match="disk full"):
        class_storage.create(ClassData("A"))
    assert os.listdir("classes") == []


def test_new_class_that_fails_halfway_leaves_no_folder(monkeypatch):
    replace = os.replace

    def only_students(new_file, file):
        if Path(file).name != "students.csv":
            raise PermissionError("virus scanner")
        replace(new_file, file)
    monkeypatch.setattr(class_storage.os, "replace", only_students)
    with pytest.raises(PermissionError):
        class_storage.create(ClassData("A"))
    assert os.listdir("classes") == []


# --- names and folders -----------------------------------------------------

@pytest.mark.parametrize("name, folder", [
    ('a/b:c?"d"', "abcd"), ("10A.", "10A"), ("★★", "Class"), ("x" * 99, "x" * 60), ("COM1", "Class COM1"), ("com1.5", "Class com1.5"),
    ("Taken", "Taken (2)"), ("taken", "taken (2)"),
])
def test_folder_for_a_name(name, folder):
    make_class("Taken")
    assert class_storage.free_folder(name).name == folder
    assert class_storage.create(ClassData(name)).is_dir()


def test_name_problem():
    own = class_storage.classes_folder() / make_class("Mine", folder="somewhere").name
    assert class_storage.name_problem("New") is None
    assert "already" in class_storage.name_problem("MINE")
    assert class_storage.name_problem("MINE", own_folder=own) is None
    for name, problem in (("", "enter"), ("a/b", "Found: /"), ("a.", "period")):
        assert problem in class_storage.name_problem(name)


def test_classes_are_listed_by_name():
    make_class("b", folder="1")
    make_class("A", folder="2")
    make_class("A", folder="3")
    (make_class("c", folder="4") / "settings.json").write_text("damaged", encoding="utf-8")
    Path("classes/note.txt").write_text("not a class", encoding="utf-8")
    assert [(label, folder.name) for label, folder in class_storage.saved_classes_by_label().items()] == [
        ("4", "4"), ("A (folder 2)", "2"), ("A (folder 3)", "3"), ("b", "1")]
    assert [folder.name for folder in class_storage.folders_named("a")] == ["2", "3"]


def test_class_keeps_its_folder_if_windows_refuses_to_rename_it(open_tab, dialogs, monkeypatch):
    def fail(*args):
        raise PermissionError("students.csv is open in Excel")
    tab = open_tab("A")
    monkeypatch.setattr(class_storage.os, "rename", fail)
    dialogs.text = ("B", True)
    tab.rename_class()
    assert os.listdir("classes") == ["A"] and load("A").class_name == "B" and dialogs.kinds() == ["information"]
    tab.remove_student_from_seat(0, 0)
    assert len(seats_on_disk("A")) == 5 and len(read_rows("A", "students.csv")) == 6


def write_students(folder, *ids):
    rows = "".join(f"{student_id},Name{i},Surname{i},,\n" for i, student_id in enumerate(ids))
    (folder / "students.csv").write_text("student_id,name,surname,preferred_name,photo_path\n" + rows, encoding="utf-8")


def test_leading_zeros_come_back_from_the_seating_plan():
    folder = make_class("A", students=3, prefix="00")  # seats hold 000, 001, 002
    write_students(folder, "2", "abc", "0", "1")
    data = class_storage.load(folder)
    assert list(data.students) == ["002", "abc", "000", "001"] and data.ignored_seats == []
    assert [s.student_id for s in data.students.values()] == list(data.students)
    assert data.students["002"].name == "Name0" and len(data.seating_arrangement) == 3
    class_storage.save(folder, data)
    assert [row[0] for row in read_rows("A", "students.csv")] == ["002", "abc", "000", "001"]


@pytest.mark.parametrize("ids, seats", [
    (["7", "7"], ["007"]),           # two students with this ID: whose seat is it?
    (["7"], ["007", "0007"]),        # two seats that fit
])
def test_unclear_leading_zeros_are_not_guessed(ids, seats):
    folder = make_class("A", seated=False)
    write_students(folder, *ids)
    lines = "".join(f"0,{col},{student_id}\n" for col, student_id in enumerate(seats))
    (folder / "seating_arrangement.csv").write_text("row,col,student_id\n" + lines, encoding="utf-8")
    data = class_storage.load(folder)
    assert "007" not in data.students and "7" in data.students
    assert data.seating_arrangement == {} and len(data.ignored_seats) == len(seats)
