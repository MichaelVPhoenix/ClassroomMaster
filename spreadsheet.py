"""The Excel file with the students of a class: "students.xlsx" in the folder of the class.

The class itself stays in the files of class_storage.py. This file is only a form to fill in: the app writes it when the
user wants to open it, and reads it again after it was saved in Excel. No window code.
"""
import difflib
import hashlib
import io
import logging
import os
import re
from dataclasses import dataclass

import class_storage
from Student import Student

# openpyxl is imported where it is needed: that takes a second, and most of the time nobody opens a spreadsheet.

FILE_NAME = "students.xlsx"
SHEET_NAME = "Students"
HEADER_ROW = 2  # above it stand the instructions
PREPARED_ROWS = 1000  # so many rows have hints and mark mistakes
NAME_FIELDS = ("name", "surname", "preferred_name")
EXCEL_ERRORS = {"#N/A", "#REF!", "#NAME?", "#DIV/0!", "#VALUE!", "#NUM!", "#NULL!", "#SPILL!", "#CALC!", "#FIELD!"}
INSTRUCTIONS = (
    "Type or paste your students below, one per row. Each needs at least a name, a surname or a preferred name. "
    "The photo path is optional.\n"
    "Then save the file (Ctrl+S) and go back to ClassroomMaster."
)


@dataclass(frozen=True)
class Column:
    field: str  # of the student
    title: str
    width: int
    hint: str  # Excel shows it next to a selected cell
    other_titles: tuple = ()  # also understood, without spaces and capitals


COLUMNS = (
    Column("name", "Name", 22, "First name", ("firstname", "forename", "givenname")),
    Column("surname", "Surname", 22, "Last name", ("lastname", "familyname")),
    Column("preferred_name", "Preferred Name", 22, "Optional if there is a name or surname", ("preferred", "nickname")),
    Column("photo_path", "Photo Path", 60, 'Optional. In Windows, right-click the photo (with Shift) and choose '
                                           '"Copy as path". Then paste it here.', ("photo", "pathtophoto", "path")),
    Column("student_id", "Student ID", 24, "Leave this as it is. For new students you can leave it empty.",
           ("id", "schoolid")),
)
FIELDS = tuple(column.field for column in COLUMNS)


class SpreadsheetError(Exception):
    """A spreadsheet that cannot be used. The text is shown to the user."""


# --- reading ---------------------------------------------------------------

@dataclass
class Content:
    """What is in a spreadsheet."""
    # One dict per student: {field: text} and "row", the number that Excel shows. Without the fields of missing columns.
    rows: list
    unused: list  # texts for columns and sheets that hold something, but nothing the app knows


def mark(content):
    """A short text that is different for every content of the file. Shows whether it was saved in Excel meanwhile."""
    return hashlib.sha256(content).hexdigest()[:32]


def read(content, folder):
    """The students in the content (bytes) of an Excel file, as Content.

    folder: where the file is. A photo path without a drive starts there.
    """
    from openpyxl import load_workbook
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheets = [sheet for sheet in workbook.worksheets if sheet.title == SHEET_NAME] or [
            sheet for sheet in workbook.worksheets if sheet.sheet_state == "visible"]
        students_sheet, lines, header, places = _find_students(sheets)
        other_sheets = [sheet.title for sheet in workbook.worksheets if sheet is not students_sheet and any(
            value is not None for line in sheet.iter_rows(values_only=True) for value in line)]
    except SpreadsheetError:
        raise
    except Exception as e:  # openpyxl raises many kinds for a file that is damaged or none of Excel's
        logging.warning(f"The spreadsheet cannot be read: {e!r}")
        raise SpreadsheetError('This is no Excel file that the app can read. In Excel, choose "Save As" and the file '
                               'type "Excel Workbook (*.xlsx)", without a password.')

    rows, nameless, errors, unused = [], [], [], set()
    for number, line in lines.items():
        if number <= header:
            continue
        filled = {place: clean(value) for place, value in enumerate(line) if clean(value)}
        if len(filled) > 1 and all(_field_of(text) for text in filled.values()):
            continue  # the titles were pasted together with the students
        unused |= filled.keys() - places.values()
        student = {name: (clean_path if name == "photo_path" else clean)(line[place] if place < len(line) else None)
                   for name, place in places.items()}
        if not any(text for name, text in student.items() if name != "student_id"):
            continue  # also if the user cleared a student and left the ID, which is the app's own
        if any(text in EXCEL_ERRORS for text in student.values()):
            errors.append(str(number))
        elif not any(student.get(name) for name in NAME_FIELDS):
            nameless.append(str(number))
        if "photo_path" in student:
            student["photo_path"] = photo_path(student["photo_path"], folder)
        rows.append({"row": number, **student})
    if errors:
        raise SpreadsheetError(f"Excel shows an error such as #N/A in row {short_list(errors)}. Please correct it.")
    if nameless:
        raise SpreadsheetError(f"There is no name in row {short_list(nameless)}. Every student needs at least a name, a "
                               "surname or a preferred name. Please add one, or clear the whole row.")
    titles = [clean(title) for title in lines[header]]
    columns = [(titles[place] if place < len(titles) else "") or _letter(place) for place in sorted(unused)]
    return Content(rows, [f"column '{column}'" for column in columns] + [f"sheet '{sheet}'" for sheet in other_sheets])


def _find_students(sheets):
    """(sheet, {number of the row: its values} without blank rows, number of the row with the titles, {field: column})"""
    for sheet in sheets:
        sheet.reset_dimensions()  # some programs save a wrong size, and rows would be missing
        lines = {number: line for number, line in enumerate(sheet.iter_rows(values_only=True), 1)
                 if any(value is not None for value in line)}
        for number in list(lines)[:20]:
            fields = [_field_of(clean(title)) for title in lines[number]]
            if any(name in fields for name in NAME_FIELDS):
                for column in COLUMNS:
                    if fields.count(column.field) > 1:
                        titles = [clean(title) for title, name in zip(lines[number], fields) if name == column.field]
                        raise SpreadsheetError(f"Two columns mean the same: {' and '.join(titles)}. Please rename or "
                                               f"remove all but one. The app's own title is '{column.title}'.")
                return sheet, lines, number, {name: place for place, name in enumerate(fields) if name}
    raise SpreadsheetError("The titles of the columns are missing. The app needs at least one of the columns Name, Surname "
                           f"and Preferred Name. It looked in: {short_list([sheet.title for sheet in sheets])}.")


def _letter(place):
    from openpyxl.utils import get_column_letter
    return get_column_letter(place + 1)


def _field_of(title):
    """The field that a column with this title holds, or None. "Forename (Firstname)" is a forename."""
    title = re.sub(r"[\W_]", "", title.partition("(")[0]).casefold()
    return next((column.field for column in COLUMNS
                 if title in (column.title.replace(" ", "").casefold(), *column.other_titles)), None)


def clean(value):
    """The text of a cell on one line, without characters that no Excel file can hold."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # a student ID that Excel took for a number
    return " ".join(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value)).split())


def clean_path(value):
    """Like clean(), but two spaces in the name of a file stay. "Copy as path" puts quotation marks around it."""
    return re.sub(r"[\x00-\x1f]", "", str(value or "")).strip().strip('"').strip()


def photo_path(text, folder):
    return os.path.normpath(os.path.join(folder, text)) if text and not os.path.isabs(text) else text


# --- comparing -------------------------------------------------------------

@dataclass
class Changes:
    """What the user did in the spreadsheet, as far as the class does not have it yet."""
    ids: list      # for every row the ID of its student in the class, None for a new one
    added: dict    # {index of the row: {field: text}} of the new students
    changed: dict  # {student_id: {field: new text}}
    removed: list  # IDs
    other_ids: list  # IDs of the students for whom the user typed another ID, which the app does not take over

    def __bool__(self):
        return bool(self.added or self.changed or self.removed)


def as_rows(students, folder):
    """The rows of these students ({ID: Student}) as read() finds them after write(). "id" is their ID in the class."""
    rows = []
    for number, (student_id, student) in enumerate(students.items(), HEADER_ROW + 1):
        row = {name: (clean_path if name == "photo_path" else clean)(getattr(student, name)) for name in FIELDS}
        rows.append({"id": student_id, "row": number, **row, "photo_path": photo_path(row["photo_path"], folder)})
    return rows


def compare(current, before, rows):
    """What the user changed in the spreadsheet.

    current: the class now, from as_rows().
    before: what the spreadsheet held when the app last wrote or read it: rows with the "id" of the student in the class.
    rows: what it holds now, from read().
    Only the difference between before and rows counts. So nothing that was changed in the app meanwhile is taken back.
    """
    in_class = {row["id"]: row for row in current}
    pairs = [None if old is not None and old["id"] not in in_class and _has_other_name(old, row) else old
             for old, row in zip(_match(before, rows), rows)]  # typed over somebody who was removed in the app: a new student
    changes = Changes([None if old is None else old["id"] for old in pairs], {}, {}, [], [])
    known = {row["id"] for row in before}
    changes.removed = [student_id for student_id in in_class if student_id in known and student_id not in changes.ids]

    # The same new student may have been added in the app too.
    only_here = [row for row in current if row["id"] not in known]
    new = [i for i, old in enumerate(pairs) if old is None]
    for i, twin in zip(new, _match([{**row, "row": None, "student_id": ""} for row in only_here],
                                   [{**rows[i], "student_id": ""} for i in new])):
        if twin is not None:
            pairs[i], changes.ids[i] = twin, twin["id"]

    for i, (row, old) in enumerate(zip(rows, pairs)):
        owner = _owner(before, row)
        texts = {name: text for name, text in row.items() if name in FIELDS and name != "student_id"
                 and not _is_left_over(name, text, owner, old)}
        if old is None:
            changes.added[i] = {**texts, "student_id": row.get("student_id", "") if owner is None else ""}
        elif old["id"] in in_class:
            here = in_class[old["id"]]
            new_texts = {name: text for name, text in texts.items() if text != old[name] and text != here[name]}
            if new_texts:
                changes.changed[old["id"]] = new_texts
            typed = row.get("student_id")
            if typed and owner is None and typed != here["id"]:
                changes.other_ids.append(old["id"])
    return changes


def _match(before, rows):
    """For every row the one in before that is the same student, or None.

    The name says who a student is, and only then the ID. If somebody pastes a new list of names over the old one,
    the names stand next to the IDs of others.
    """
    pairs, left = [None] * len(rows), list(before)
    for key_of, must_be_similar in (
            (lambda row: row.get("student_id") and (row["student_id"], *_names(row)[:2]), False),
            (lambda row: any(_names(row)) and _names(row), False),
            (lambda row: any(_names(row)[:2]) and _names(row)[:2], False),
            (lambda row: row.get("student_id"), True),
            (lambda row: not row.get("student_id") and row["row"], True)):  # typed in Excel, so without an ID
        places = {}
        for old in left:
            if key_of(old):
                places.setdefault(key_of(old), []).append(old)
        for i, row in enumerate(rows):
            olds = places.get(key_of(row)) if pairs[i] is None and key_of(row) else None
            if olds and (not must_be_similar or _is_similar(olds[0], row)):
                pairs[i] = olds.pop(0)
                left = [old for old in left if old is not pairs[i]]
    return pairs


def _names(row):
    return tuple(row.get(name, "").casefold() for name in NAME_FIELDS)


def _is_similar(old, row):
    """Was the name corrected? Otherwise somebody typed another student over the one who left."""
    olds, news = _names(old), _names(row)
    if any(olds[:2]) and any(news[:2]):  # the preferred name may be left over from the one who left
        olds, news = olds[:2], news[:2]
    return (any(a and a == b for a, b in zip(olds, news))
            or difflib.SequenceMatcher(None, " ".join(olds).strip(), " ".join(news).strip()).ratio() >= 0.6)


def _has_other_name(old, row):
    fields = NAME_FIELDS[:2] if any(_names(old)[:2]) else NAME_FIELDS
    return any(row[name].casefold() != old[name].casefold() for name in fields if name in row)


def _owner(before, row):
    """The student who stood in this row before, or None if the row is new."""
    typed = row.get("student_id", "")
    return next((old for old in before if old["student_id"] == typed and (typed or old["row"] == row["row"])), None)


def _is_left_over(name, text, owner, student):
    """Is this text still that of whoever stood in the row before? Then only the names were pasted over the old ones."""
    if name not in ("preferred_name", "photo_path") or (owner is not None and owner is student):
        return False
    return text == owner[name] if owner is not None else student is not None and not text


def describe(changes, students):
    """The changes as texts for the user. students: {ID: Student} of the class before them."""
    lines = []
    if changes.added:
        names = [_student(row).get_full_name() for row in changes.added.values()]
        lines.append(f"New ({len(names)}): {short_list(names)}")
    if changes.changed:
        texts = [_describe_change(students[student_id], new) for student_id, new in changes.changed.items()]
        lines.append(f"Changed, and keep their seats ({len(texts)}): {short_list(texts)}")
    if changes.removed:
        names = [students[student_id].get_full_name() for student_id in changes.removed]
        lines.append(f"Removed, also from their seats ({len(names)}): {short_list(names)}")
    return "\n\n".join(lines)


def _describe_change(student, new):
    old_name, new_name = student.get_full_name(), _student({**student.to_dict(), **new}).get_full_name()
    text = f"{old_name} → {new_name}" if new_name != old_name else old_name
    details = []
    if new_name == old_name and any(name in new for name in NAME_FIELDS):
        details.append("name divided differently")
    if "photo_path" in new:
        details.append("new photo" if new["photo_path"] else "photo removed")
    elif student.photo_path and ("name" in new or "surname" in new):
        details.append("keeps the photo")
    return f"{text} ({', '.join(details)})" if details else text


def _student(row):
    return Student(**{name: row.get(name, "") for name in FIELDS})


def add_student(students, row):
    """Add the student of a row to the students of a class. Returns the Student.

    An ID that is missing or taken is replaced by a new one.
    """
    student = _student(row)
    if student.student_id in students:
        student.student_id = Student(student.name, student.surname).student_id
    students[student.student_id] = student
    return student


def missing_photos(students):
    """A sentence for the user about photos that are not where the spreadsheet says, or an empty text."""
    missing = [student.get_full_name() for student in students
               if student.photo_path and not os.path.isfile(student.photo_path)]
    return "\n\nThe photo was not found for: " + short_list(missing) if missing else ""


def short_list(texts, most=10):
    return ", ".join(texts[:most]) + (f" and {len(texts) - most} more" if len(texts) > most else "")


def is_known(saved):
    """Is this from settings.json what ClassTab.spreadsheet holds? Somebody may have changed it by hand."""
    if not isinstance(saved, dict) or not isinstance(saved.get("mark"), str):
        return False
    rows = saved.get("rows")
    return rows is None or isinstance(rows, list) and all(
        isinstance(row, dict) and type(row.get("row")) is int
        and all(isinstance(row.get(name), str) for name in ("id", *FIELDS)) for row in rows)


# --- writing ---------------------------------------------------------------

def write(students, class_name=""):
    """The content of an Excel file with these students (Student objects). Without any it is an empty form."""
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.table import Table, TableStyleInfo

    workbook = Workbook()
    workbook.properties.title = clean(class_name)
    workbook.properties.creator = "ClassroomMaster"
    sheet = workbook.active
    sheet.title = SHEET_NAME
    letters = [get_column_letter(i) for i in range(1, len(COLUMNS) + 1)]
    first, last = letters[0], letters[-1]

    sheet.merge_cells(f"{first}1:{last}1")
    sheet["A1"] = INSTRUCTIONS
    sheet["A1"].alignment = Alignment(wrap_text=True, vertical="center")
    sheet["A1"].fill = PatternFill("solid", start_color="FFF2CC")
    sheet.row_dimensions[1].height = 48

    top, bottom = HEADER_ROW + 1, HEADER_ROW + PREPARED_ROWS
    for letter, column in zip(letters, COLUMNS):
        sheet.column_dimensions[letter].width = column.width
        sheet.column_dimensions[letter].number_format = "@"  # text: otherwise Excel makes 123 of the ID 00123
        sheet[f"{letter}{HEADER_ROW}"] = column.title
        sheet[f"{letter}{HEADER_ROW}"].font = Font(bold=True, color="FFFFFF")
        hint = DataValidation(allow_blank=True, showInputMessage=True, promptTitle=column.title, prompt=column.hint)
        hint.add(f"{letter}{top}:{letter}{bottom}")
        sheet.add_data_validation(hint)

    for number, student in enumerate(students, top):
        for letter, column in zip(letters, COLUMNS):
            cell = sheet[f"{letter}{number}"]
            cell.number_format = "@"
            text = getattr(student, column.field)
            cell.value = (clean_path(text) if column.field == "photo_path" else clean(text)) or None
            if cell.value:
                cell.data_type = "s"  # never a formula, also if it begins with "="

    # Red: a photo, but no name
    photo = letters[FIELDS.index("photo_path")]
    sheet.conditional_formatting.add(f"{first}{top}:{letters[len(NAME_FIELDS) - 1]}{bottom}", FormulaRule(
        formula=[f"AND(COUNTA(${first}{top}:${letters[len(NAME_FIELDS) - 1]}{top})=0,"
                 f"COUNTA(${photo}{top})>0)"],
        fill=PatternFill("solid", start_color="FFC7CE", end_color="FFC7CE")))

    # Excel makes a table longer by itself when something is typed or pasted below it
    table = Table(displayName="StudentTable", ref=f"{first}{HEADER_ROW}:{last}{HEADER_ROW + max(len(students), 1)}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    sheet.add_table(table)
    sheet.freeze_panes = f"{first}{top}"
    sheet.sheet_view.selection[-1].activeCell = sheet.sheet_view.selection[-1].sqref = f"{first}{top}"

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def save(file, content):
    """Raises PermissionError while the file is open in Excel."""
    class_storage.replace_file(file, content)


def start(file):
    """Open the file in Excel, or in whatever program opens such files."""
    try:
        os.startfile(file)
    except OSError as e:
        logging.error(f"Opening {file} failed", exc_info=True)
        raise SpreadsheetError(f"Windows found no program that opens this file. Is Excel installed?\n\n{file}\n\n{e}")
