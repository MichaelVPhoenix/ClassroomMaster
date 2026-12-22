"""Saving and loading classes, also with files that were edited in Excel, copied by hand or damaged."""
import json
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
    data = ClassData("Maths / Zoë", [(0, 0), (0, 5), (3, 1)], "C:/photos", {"7": zoe}, {(3, 1): "7"}, (12, 20))
    folder = class_storage.create(data)
    again = class_storage.load(folder)
    assert folder.name == "Maths  Zoë" and sorted(os.listdir(folder)) == [
        "seating_arrangement.csv", "settings.json", "students.csv"]
    assert again.students.pop("7").to_dict() == data.students.pop("7").to_dict() == zoe.to_dict()
    assert again == data


def test_folder_without_files_is_an_empty_class():
    Path("classes/By hand").mkdir(parents=True)
    assert load("By hand") == ClassData("By hand")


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


@pytest.mark.parametrize("line", ["1,1,ghost", "0,1,s0", "0,0,s1", "9,0,s1", "-1,0,s1", "x,0,s1", "1"])
def test_seats_that_fit_nobody_are_left_out(line):
    folder = make_class("A", students=2, old_format=True)
    (folder / "seating_arrangement.csv").write_text(f"row,col,student_id\n0,0,s0\n{line}\n", encoding="utf-8")
    data = load()
    assert data.seating_arrangement == {(0, 0): "s0"} and len(data.desks) == 8 and len(data.ignored_seats) == 1


def test_line_without_any_text_is_no_seat():
    with open(make_class("A") / "seating_arrangement.csv", "a", encoding="utf-8") as f:
        f.write(",,\n")
    data = load()
    assert len(data.desks) == 8 and data.ignored_seats == []


@pytest.mark.parametrize("line, desks", [
    ("0,2,ghost", 2), ("0,2,s0", 2),                                      # the desk stays, but nobody sits there
    ("0,1,s1", 1), ("-2,0,s1", 1), ("0,99,s1", 1), ("x,2,s1", 1), ("4", 1), (",,s1", 1),  # no place for a desk
])
def test_desks_that_do_not_fit_are_left_out(line, desks):
    folder = make_class("A", students=2)
    (folder / "seating_arrangement.csv").write_text(f"desk_row,desk_col,student_id\n0,0,s0\n{line}\n", encoding="utf-8")
    data = load()
    assert data.seating_arrangement == {(0, 0): "s0"} and len(data.desks) == desks and len(data.ignored_seats) == 1


def write_seats(*lines):
    folder = make_class("A", students=2)
    (folder / "seating_arrangement.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_small_overlap_of_saved_desks_costs_no_seat():  # rounding can add up when desks are rotated again and again
    write_seats("desk_row,desk_col,student_id,angle", "4,4,s0,0", "4,5.93,s1,0", "-0.06,0,,0")
    data = load()
    assert data.seating_arrangement == {(4, 4): "s0", (4, 5.93): "s1"} and len(data.desks) == 3 and data.ignored_seats == []


def test_straight_desk_between_two_steps_is_saved_with_the_new_column():  # earlier versions would leave it out
    folder = class_storage.create(class_storage.ClassData("A", [(1.879, 6.121), (4, 4)]))
    assert (folder / "seating_arrangement.csv").read_text(encoding="utf-8").startswith("desk_row,desk_col,student_id,angle")
    assert load().desks == [(1.879, 6.121), (4, 4)] and load().angles == {}


@pytest.mark.parametrize("header", ["desk_row,desk_col,student_id", "desk_row,desk_col,student_id,angle"])
def test_note_after_a_seat_is_no_angle(header):
    note = "window" if header.endswith("student_id") else "0,window"
    write_seats(header, f"4,4,s0,{note}")
    assert load().seating_arrangement == {(4, 4): "s0"} and load().angles == {}


def test_note_column_in_an_old_class_costs_no_seat():
    folder = make_class("A", students=1, old_format=True)
    (folder / "seating_arrangement.csv").write_text("row,col,student_id,note\n0,0,s0,window\n", encoding="utf-8")
    assert load().seating_arrangement == {(0, 0): "s0"}


def test_decimal_commas_from_excel_are_understood():
    write_seats("desk_row;desk_col;student_id;angle", "0,5;3,414;s1;45")
    assert load().seating_arrangement == {(0.5, 3.414): "s1"} and load().angles == {(0.5, 3.414): 45}


def test_angles_are_saved():
    desks, angles = [(0, 0), (0.5, 3.414), (4, 0)], {(0.5, 3.414): 45}
    student = Student("Ada", "Example", student_id="s1")
    folder = class_storage.create(class_storage.ClassData("A", desks, "", {"s1": student}, {(0.5, 3.414): "s1"}, angles=angles))
    lines = (folder / "seating_arrangement.csv").read_text(encoding="utf-8").split()
    assert lines == ["desk_row,desk_col,student_id,angle", "0,0,,0", "0.5,3.414,s1,45", "4,0,,0"]
    data = load()
    assert (data.desks, data.angles, data.seating_arrangement) == (desks, angles, {(0.5, 3.414): "s1"})


def test_without_angles_the_file_stays_as_earlier_versions_know_it():
    folder = make_class("A")
    before = (folder / "seating_arrangement.csv").read_bytes()
    class_storage.save(folder, load())
    assert (folder / "seating_arrangement.csv").read_bytes() == before and before.startswith(b"desk_row,desk_col,student_id\r\n")


@pytest.mark.parametrize("line, angle", [("4,4,s1,30", 30), ("4,4,s1,120", 30), ("4,4,s1,-15", 75), ("4,4,s1,90", 0),
                                         ("4,4,s1,", 0), ("4,4,s1", 0)])
def test_angles_are_read(line, angle):
    folder = make_class("A", students=2)
    (folder / "seating_arrangement.csv").write_text(f"desk_row,desk_col,student_id,angle\n{line}\n", encoding="utf-8")
    data = load()
    assert data.seating_arrangement == {(4, 4): "s1"} and data.angles.get((4, 4), 0) == angle and data.ignored_seats == []


@pytest.mark.parametrize("line", ["4,4,s1,slanted", "4,4,s1,nan", "inf,4,s1,0", "nan,4,s1,0",
                                  "1,2,s1,45",    # stands on the desk beside it
                                  "0,20,s1,45"])  # stands in the wall
def test_desks_at_an_angle_that_do_not_fit_are_left_out(line):
    folder = make_class("A", students=2)
    (folder / "seating_arrangement.csv").write_text(f"desk_row,desk_col,student_id,angle\n0,0,s0,0\n{line}\n", encoding="utf-8")
    data = load()
    assert data.desks == [(0, 0)] and data.seating_arrangement == {(0, 0): "s0"} and len(data.ignored_seats) == 1


def test_class_saved_in_rows_and_columns_keeps_its_plan():
    folder = make_class("A", students=6, rows=2, cols=4, old_format=True, aisle_after_cols=[1, 9], aisle_after_rows=[0])
    data = load()
    assert data.desks == [(row, col) for row in (0, 3) for col in (0, 2, 5, 7)] and data.ignored_seats == []
    assert data.seating_arrangement == {(0, 0): "s0", (0, 2): "s1", (0, 5): "s2", (0, 7): "s3", (3, 0): "s4", (3, 2): "s5"}
    class_storage.save(folder, data)
    # Student has no ==, so the students are compared as they are written.
    assert class_storage.file_contents(load()) == class_storage.file_contents(data)


@pytest.mark.parametrize("stops_at", ["seating_arrangement.csv", "settings.json"])
def test_conversion_that_stops_halfway_keeps_the_plan(monkeypatch, stops_at):
    folder = make_class("A", students=3, rows=2, cols=4, old_format=True, aisle_after_cols=[1])
    data = load()
    replace = class_storage._replace

    def stop(new_file, file):
        if file.name == stops_at:
            raise OSError("stopped")
        replace(new_file, file)
    monkeypatch.setattr(class_storage, "_replace", stop)
    with pytest.raises(OSError):
        class_storage.save(folder, data)
    header = (folder / "seating_arrangement.csv").read_text(encoding="utf-8").splitlines()[0]
    assert header.startswith("desk_row" if stops_at == "settings.json" else "row")  # it really is halfway
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8"))["rows"] == 2
    again = load()
    assert (again.desks, again.seating_arrangement, again.ignored_seats) == (data.desks, data.seating_arrangement, [])


@pytest.mark.parametrize("saved", [None, "large", 40, [40], [40, "wide"], [40, 1000], [0, 40], [True, True], {"a": 1, "b": 2}])
def test_room_size_that_makes_no_sense_is_left_out(saved):
    make_class("A", room_size=saved)
    data = load()
    assert data.room_size is None and len(data.desks) == 8


def test_older_versions_cannot_misread_a_class():
    folder = class_storage.create(ClassData("A"))
    with pytest.raises(ValueError, match="newer version"):  # they turn the number of rows into an int first
        int(json.loads((folder / "settings.json").read_text(encoding="utf-8"))["rows"])


@pytest.mark.parametrize("content, message", [
    ("row,col,student_id\n0,0,s0\n", "first line"), ("0,0,s0\n", "first line"), ("", "first line"),
    ("desk_row,desk_col,student_id\n", "no desks"),
])
def test_damaged_room_is_refused(content, message):
    (make_class("A") / "seating_arrangement.csv").write_text(content, encoding="utf-8")
    with pytest.raises(ClassFileError, match=message):
        load()


def test_relative_photo_paths_start_at_the_program(tmp_path, monkeypatch):
    file = make_class("A", students=1) / "students.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("Surname0,,", "Surname0,,./files/0.jpg"), encoding="utf-8")
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    assert load().students["s0"].photo_path == str(tmp_path / "files" / "0.jpg")


@pytest.mark.parametrize("saved, used", [(0, 1), (-3, 1), (1000, 20)])
def test_grid_size_outside_the_limits_is_corrected(saved, used):
    make_class("A", students=0, rows=saved, cols=saved, old_format=True)
    assert len(load().desks) == used * used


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
    (make_class("A", old_format=True) / filename).write_text(content, encoding="utf-8")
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
    folder = make_class("A", seated=False, old_format=True)
    write_students(folder, *ids)
    lines = "".join(f"0,{col},{student_id}\n" for col, student_id in enumerate(seats))
    (folder / "seating_arrangement.csv").write_text("row,col,student_id\n" + lines, encoding="utf-8")
    data = class_storage.load(folder)
    assert "007" not in data.students and "7" in data.students
    assert data.seating_arrangement == {} and len(data.ignored_seats) == len(seats)
