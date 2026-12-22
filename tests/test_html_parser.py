import csv
import os

import pytest

from html_parser import HTMLClassParser

HEAD = ["School ID", "Surname", "Preferred Name", "Forename (Firstname)"]


def table(label, rows, headers=HEAD):
    head = "<td></td>" + "".join(f"<td><b>{h}</b></td>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr><td>{label}</td></tr></table><table><tr>{head}</tr>{body}</table>"


def parse(tmp_path, html):
    file = tmp_path / "export.html"
    file.write_text(html, encoding="utf-8")
    parser = HTMLClassParser()
    parser.parse_html_file(str(file))
    return parser


def test_reads_classes_students_and_photos(tmp_path):
    parser = parse(tmp_path, (
        table("Set Name: 9/Ma1", [["1.", "101", "Lovelace", "Ada", "Augusta"], ["2.", "102", "Ng", "", "Zoë"]])
        + table("Set Name: 10/Ma3", [["1.", "103", "Hopper", "", "Grace"]])
        + '<table><tr><td><img src="./Set List_files/101.jpg"></td></tr></table>'))
    assert parser.get_class_names() == ["9_Ma1", "10_Ma3"]
    data = parser.get_class_data("9_Ma1")
    assert data["headers"] == HEAD + ["Photo Path"]
    assert data["students"][0][:4] == ["101", "Lovelace", "Ada", "Augusta"]
    assert data["students"][0][4].endswith("101.jpg")
    assert data["students"][1] == ["102", "Ng", "", "Zoë", ""]


@pytest.mark.parametrize("label, name", [
    ("Set Name: 10 Ma3", "10_Ma3"),
    ("<b>Set Name:</b></td><td>10/Ma3</td><td>Total: 4", "10_Ma3"),
    ("Set Name: 10 Ma3 Set Code: 77", "10_Ma3"),
])
def test_set_name(tmp_path, label, name):
    assert parse(tmp_path, table(label, [["1.", "1", "A", "", "B"]])).get_class_names() == [name]


def students_by_class(parser):
    return {name: [row[0] for row in parser.get_class_data(name)["students"]] for name in parser.get_class_names()}


def test_tutor_groups_are_told_apart(tmp_path):
    def group(heading, student_id):
        return f"<p>{heading} Tutor List</p>" + table("Tutor List</td><td>Total: 1", [["1.", student_id, "A", "", "B"]])
    parser = parse(tmp_path, group("Ada Lovelace - AL (Ada Lovelace)", "1") + group("Grace Hopper - GH (Grace Hopper)", "2"))
    assert students_by_class(parser) == {"Tutor_AL": ["1"], "Tutor_GH": ["2"]}
    parser = parse(tmp_path, group("Ada Lovelace - AL (Ada Lovelace)", "1") + group("Grace Hopper", "2"))
    assert students_by_class(parser) == {"Tutor_AL": ["1"], "Tutor": ["2"]}


def test_tutor_group_that_goes_on_in_a_second_table(tmp_path):
    second = table("", [["2.", "2", "A", "", "B"]]).partition("</table>")[2]
    parser = parse(tmp_path, "".join(
        f"<p>{name} - {name} ({name}) Tutor List</p>" + table("Tutor List", [["1.", "1", "A", "", "B"]]) + second
        for name in ("AL", "GH")))
    assert students_by_class(parser) == {"Tutor_AL": ["1", "2"], "Tutor_GH": ["1", "2"]}


@pytest.mark.parametrize("src, expected", [
    ("./My%20List_files/101.jpg?v=2", "My List_files/101.jpg"),
    ("https://example.com/101.jpg", ""),
    ("data:image/png;base64,101.x", ""),
])
def test_photo_path(tmp_path, src, expected):
    parser = parse(tmp_path, table("Set Name: X", [["1.", "101", "A", "", "B"]]) + f'<table><tr><td><img src="{src}"></td></tr></table>')
    path = parser.get_class_data("X")["students"][0][-1]
    assert path == (os.path.normpath(tmp_path / expected) if expected else "")


def test_tutor_list_is_named_tutor(tmp_path):
    parser = parse(tmp_path, table("Tutor List 9A", [["1.", "101", "Lovelace", "", "Ada"]]))
    assert parser.get_class_names() == ["Tutor"]


def test_short_and_empty_rows(tmp_path):
    parser = parse(tmp_path, table("Set Name: X", [["1.", "101", "Lovelace"], ["", ""]]))
    assert parser.get_class_data("X")["students"] == [["101", "Lovelace", "", "", ""]]


def test_page_without_classes(tmp_path):
    assert parse(tmp_path, "<p>nothing here</p>").get_class_names() == []
    assert parse(tmp_path, table("No label", [["1.", "101", "A", "", "B"]])).get_class_names() == []


def test_missing_file_raises():
    with pytest.raises(Exception, match="Error parsing HTML file"):
        HTMLClassParser().parse_html_file("missing.html")


@pytest.mark.parametrize("count, expected", [(0, (1, 1)), (1, (1, 1)), (5, (3, 2)), (16, (4, 4)), (20, (5, 4))])
def test_grid_size(count, expected):
    assert HTMLClassParser().calculate_optimal_grid_size(count) == expected


def test_grid_always_has_enough_seats():
    for n in range(1, 401):
        rows, cols = HTMLClassParser().calculate_optimal_grid_size(n)
        assert rows * cols >= n and max(rows, cols) <= 20


def test_save_class_to_csv(tmp_path):
    parser = parse(tmp_path, table("Set Name: X", [["1.", "101", "Lovelace", "", "Ada"]]))
    assert parser.save_class_to_csv("X", "out.csv")
    with open("out.csv", newline="", encoding="utf-8") as f:
        assert list(csv.reader(f))[1] == ["101", "Lovelace", "", "Ada", ""]
    assert not parser.save_class_to_csv("missing", "out2.csv")


@pytest.mark.parametrize("between", [
    "<table><tr><td>Notes</td></tr></table>",
    "<table><tr><td>Notes</td></tr></table><table><tr><td>More notes</td></tr></table>",
    "<table><tr><td></td></tr></table>",
])
def test_table_of_another_group_does_not_get_the_name_before(tmp_path, between):
    unnamed = table("", [["1.", "2", "A", "", "B"]]).partition("</table>")[2]
    parser = parse(tmp_path, table("Set Name: X", [["1.", "1", "A", "", "B"]]) + between + unnamed)
    assert students_by_class(parser) == {"X": ["1"]}
