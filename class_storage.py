"""Where classes are saved, and how they are read and written.

Every class has a folder of its own inside classes/, and that folder identifies the class.
The name is only a setting in it: two classes may have the same name, but never the same folder.
"""
import contextlib
import csv
import io
import itertools
import json
import logging
import os
import re
import shutil
import stat
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import room
from Student import Student

MIN_GRID_SIZE = 1
MAX_GRID_SIZE = 20
DEFAULT_ROWS = 5
DEFAULT_COLS = 6
INVALID_NAME_CHARACTERS = '/\\:*?"<>|'
DELETED = re.compile(r"\.deleted \d+")  # name of a folder that is just being deleted; the app gives it to no class
CLASS_FILES = ("settings.json", "students.csv", "seating_arrangement.csv")
STUDENT_COLUMNS = ['student_id', 'name', 'surname', 'preferred_name', 'photo_path']
SEAT_COLUMNS = ['desk_row', 'desk_col', 'student_id']
# Follows them only if a desk stands at an angle or between two steps. Earlier versions refuse such a class, which is
# better than leaving out desks, and can read all others.
ANGLE_COLUMN = 'angle'
# Saved as the number of rows. Versions without the room editor would misread the desks. They stop at this text and show it.
NEWER_VERSION = "This class was saved by a newer version of ClassroomMaster."


class ClassFileError(Exception):
    """A saved class that cannot be read completely. The text is shown to the user."""


@dataclass
class ClassData:
    """Everything that is saved for one class. room.py explains the places of the desks."""
    class_name: str
    desks: list = field(default_factory=lambda: list(room.grid(DEFAULT_ROWS, DEFAULT_COLS).values()))  # [(row, col)]
    photo_folder_path: str = ""
    students: dict = field(default_factory=dict)             # {student_id: Student}
    seating_arrangement: dict = field(default_factory=dict)  # {desk: student_id}
    room_size: tuple = None                                  # (depth, width) of the floor, None before it is chosen
    angles: dict = field(default_factory=dict)               # {desk: angle} of the desks that do not stand straight
    spreadsheet: dict = None                                 # what the app knows about its Excel file, see ClassTab
    ignored_seats: list = field(default_factory=list)        # not saved: texts for the seats load() had to leave out


# --- folders and names -----------------------------------------------------

def data_folder():
    """The folder that holds classes/ and the log: the one the program is in, however it was started.

    The environment variable CLASSROOMMASTER_DATA sets another folder. The tests depend on it
    to stay away from the real classes.
    """
    program = sys.executable if getattr(sys, 'frozen', False) else __file__
    return Path(os.path.abspath(os.environ.get('CLASSROOMMASTER_DATA') or os.path.dirname(program)))


def classes_folder():
    return data_folder() / "classes"


def saved_classes():
    """(name, folder) of every saved class, sorted by name."""
    root = classes_folder()
    if not root.is_dir():
        return []
    folders = [item for item in root.iterdir() if item.is_dir() and item.name != "__pycache__"
               and not DELETED.fullmatch(item.name)]
    return sorted(((_saved_name(folder), folder) for folder in folders),
                  key=lambda entry: (entry[0].casefold(), entry[1].name.casefold()))


def saved_classes_by_label():
    """{text to show: folder} of every saved class. Classes with the same name also show their folder."""
    classes = saved_classes()
    count = Counter(name for name, _ in classes)
    return {name if count[name] == 1 else f"{name} (folder {folder.name})": folder for name, folder in classes}


def folders_named(name):
    """The folders of all saved classes with this name. Capitals do not count."""
    return [folder for saved_name, folder in saved_classes() if saved_name.casefold() == name.casefold()]


def name_problem(name, own_folder=None):
    """Why a class cannot get this name, or None if it can. own_folder: the class that is being renamed."""
    if not name:
        return "Please enter a class name."
    found = [char for char in INVALID_NAME_CHARACTERS if char in name]
    if found:
        return ("A class name can't contain any of the following characters:\n\n"
                f"{' '.join(INVALID_NAME_CHARACTERS)}\n\nFound: {' '.join(found)}")
    if name.endswith('.'):
        return "A class name can't end with a period."
    if any(folder != own_folder for folder in folders_named(name)):
        return f"There is already a class named '{name}'."
    return None


def free_folder(name, own_folder=None):
    """A folder for a class with this name that no other class uses.

    own_folder: the folder the class has now, which it may keep.
    """
    safe_name = "".join(c for c in name if c.isalnum() or c in " -_.()[]+=")[:60].strip(" .") or "Class"
    if Path(safe_name).is_reserved():
        safe_name = f"Class {safe_name}"  # Windows allows no folder named COM1, for example
    for number in itertools.count(1):
        folder = classes_folder() / (safe_name if number == 1 else f"{safe_name} ({number})")
        if folder == own_folder or not folder.exists():
            return folder


def rename_folder(folder, name):
    """Let the folder of a renamed class follow its new name. Returns the folder the class has afterwards."""
    target = free_folder(name, own_folder=folder)
    if target.name == folder.name:
        return folder
    try:
        os.rename(folder, target)
    except OSError as e:  # for example a file of the class is open in Excel
        logging.warning(f"The folder keeps its old name, which does no harm: {e}")
        return folder
    return target


def delete(folder):
    """Delete a class with everything in its folder.

    Windows refuses to rename a folder while one of its files is open in another program. So this raises
    an exception then, before anything is deleted. Returns None, or the folder with the rest if the class
    is deleted but some of its files could not be removed.
    """
    if os.lstat(folder).st_reparse_tag in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
        raise ClassFileError(f"This folder is only a link to another one. Please delete both yourself:\n{folder}")
    # The next free number, because files of a class deleted earlier can still be left.
    doomed = next(path for path in (folder.with_name(f".deleted {n}") for n in itertools.count(1)) if not path.exists())
    _replace(folder, doomed)
    try:
        _remove_tree(doomed)
    except OSError as e:
        logging.warning(f"Files of a deleted class are left: {e}")
        return doomed
    return None


def remove_deleted():
    """Remove what is left of deleted classes, if their files could not be removed at the time."""
    for folder in classes_folder().iterdir():
        if DELETED.fullmatch(folder.name):  # not glob(): that ignores capitals, saved_classes() does not
            with contextlib.suppress(OSError):
                _remove_tree(folder)


def _remove_tree(folder):
    """Delete a folder, also with write-protected files. Tries again if a virus scanner holds a file for a moment."""
    def write_protected(function, path, error):
        if function not in (os.unlink, os.rmdir):
            raise error[1]
        os.chmod(path, stat.S_IWRITE)
        function(path)

    for attempts_left in range(4, -1, -1):
        try:
            return shutil.rmtree(folder, onerror=write_protected)
        except OSError:
            if not attempts_left:
                raise
            time.sleep(0.05)


# --- reading ---------------------------------------------------------------

def load(folder):
    """Read a saved class.

    Raises an exception if anything cannot be read. Never returns half a class: the next save
    would write that over the good files.
    """
    if not folder.is_dir():
        raise ClassFileError(f"This folder does not exist any more:\n{folder}")
    missing = [name for name in CLASS_FILES if not (folder / name).exists()]
    if 0 < len(missing) < len(CLASS_FILES):  # without any files it is a new, empty class
        raise ClassFileError(f"Missing in its folder: {', '.join(missing)}\n\nPlease put this back, for example "
                             "from a backup or the Recycle Bin.")
    settings = _read_settings(folder)
    header, *seat_lines = _read_csv(folder / "seating_arrangement.csv") or [[]]
    old_desks = None if header in (SEAT_COLUMNS, [*SEAT_COLUMNS, ANGLE_COLUMN]) else _desks_in_rows(settings)
    students = load_students(folder, seated_ids={line[2] for line in seat_lines if len(line) > 2})
    desks, angles, seating_arrangement, ignored_seats = _seats(folder, seat_lines, students, old_desks,
                                                                with_angles=ANGLE_COLUMN in header[3:])
    if not desks:
        raise ClassFileError("seating_arrangement.csv contains no desks.")
    return ClassData(
        class_name=_saved_name(folder),
        desks=desks,
        room_size=_room_size(settings.get('room_size')),
        angles=angles,
        photo_folder_path=str(settings.get('photo_folder_path') or ''),
        spreadsheet=settings.get('spreadsheet'),
        students=students,
        seating_arrangement=seating_arrangement,
        ignored_seats=ignored_seats,
    )


def load_students(folder, seated_ids=()):
    """The students of a saved class: {student_id: Student}.

    seated_ids: the IDs in the seating plan, which show whether Excel has shortened any in students.csv.
    """
    file = folder / "students.csv"
    if not file.exists():
        return {}
    header, *lines = _read_csv(file) or [[]]
    if 'student_id' not in header:
        raise ClassFileError("students.csv has no column named student_id.")
    students, repeated_ids = {}, set()
    for line in lines:
        values = dict(zip(header, line))  # in a short line the last values are missing
        if re.fullmatch(r"\d([.,]\d+)?E\+\d+", values.get('student_id', '')):
            raise ClassFileError("Excel has shortened the student IDs in students.csv, for example to 1.23E+11. "
                                 "They no longer fit the seats and photos. Please restore an older version of the file.")
        if values.get('student_id') in students:
            repeated_ids.add(values['student_id'])
            values['student_id'] = ''  # a line copied by hand: keep both students, the second gets a new ID
        student = Student.from_dict(values)
        if student.photo_path and not os.path.isabs(student.photo_path):
            # Earlier versions imported photos with a path relative to the program.
            student.photo_path = os.path.normpath(data_folder() / student.photo_path)
        students[student.student_id] = student
    return _with_leading_zeros(students, seated_ids, repeated_ids)


def _with_leading_zeros(students, seated_ids, repeated_ids):
    """Excel turns the student ID 00123 into 123. Give it back to every student whose seat still has the full ID.

    repeated_ids: IDs of several students, so it is unclear to whom the seat belongs.
    """
    full_ids = {}
    for full_id in seated_ids:
        short_id = full_id.lstrip('0') or '0'
        if (full_id.isdigit() and full_id not in students and short_id in students
                and short_id not in seated_ids and short_id not in repeated_ids):
            full_ids.setdefault(short_id, []).append(full_id)
    for short_id, candidates in full_ids.items():
        if len(candidates) == 1:  # otherwise it is unclear which one is right
            logging.info("Restored the leading zeros of a student ID.")
            students[short_id].student_id = candidates[0]
    return {student.student_id: student for student in students.values()}


def _room_size(saved):
    """(depth, width) of the floor. None if it is not saved or makes no sense: no desk depends on it."""
    if (isinstance(saved, list) and len(saved) == 2
            and all(type(length) is int and room.DESK <= length <= room.MAX_SIZE for length in saved)):
        return tuple(saved)
    return None


def _desks_in_rows(settings):
    """{(row, col): desk} of a class saved before the room editor existed. Its settings hold rows, columns and aisles."""
    if settings.get('rows') == NEWER_VERSION:
        raise ClassFileError("The first line of seating_arrangement.csv is damaged, or a very old version of the program "
                             "has saved this class since. Please restore an older version of the file. "
                             f"Its first line must be: {','.join(SEAT_COLUMNS)}")
    try:
        rows, cols = (min(max(int(settings.get(key, default)), MIN_GRID_SIZE), MAX_GRID_SIZE)
                      for key, default in (('rows', DEFAULT_ROWS), ('cols', DEFAULT_COLS)))
        aisles = [{int(n) for n in settings.get(key, []) if int(n) >= 0}
                  for key in ('aisle_after_rows', 'aisle_after_cols')]
    except (TypeError, ValueError) as e:
        raise ClassFileError(f"settings.json is damaged: {e}")
    return room.grid(rows, cols, *aisles)


def _seats(folder, lines, students, old_desks=None, with_angles=False):
    """(sorted desks, {desk: angle}, {desk: student_id}, texts for the lines that fit no student or no free desk)

    Every line is a desk, with an empty student ID if nobody sits there.
    old_desks: {(row, col): desk} of a class saved in rows and columns. Its lines are only the taken seats.
    with_angles: the fourth value of a line is an angle. Otherwise it is a note of the user, for example.
    """
    desks, angles, seats, ignored = list((old_desks or {}).values()), {}, {}, []
    for line in lines:
        student_id = line[2] if len(line) > 2 else ''
        try:
            desk = _number(line[0]), _number(line[1])
            angle = _number(line[3]) % 90 if with_angles and len(line) > 3 and line[3] else 0
        except (IndexError, ValueError, OverflowError):  # OverflowError: "inf"
            desk, angle = None, 0
        if old_desks is not None:
            desk = old_desks.get(desk)
        elif desk and _is_in_largest_room(desk, angle) and room.is_free(desk, desks, angle, angles,
                                                                                 room.LOAD_TOLERANCE):
            desks.append(desk)
            if angle:
                angles[desk] = angle
            if not student_id:
                continue
        else:
            desk = None
        if desk and desk not in seats and student_id in students and student_id not in seats.values():
            seats[desk] = student_id
        else:
            logging.warning(f"Ignored in seating_arrangement.csv of '{folder.name}': {line}")
            ignored.append(f"Student ID {student_id}" if student_id else f"Line: {','.join(line)}")
    return sorted(desks), angles, seats, ignored


def _number(text):
    """Also with a decimal comma, as Excel writes it in some countries."""
    return room.tidy(float(text.replace(',', '.')))


def _is_in_largest_room(desk, angle):
    edges = room.box([desk], {desk: angle})
    return min(edges) >= -room.LOAD_TOLERANCE and max(edges) <= room.MAX_SIZE + room.LOAD_TOLERANCE


def _saved_name(folder):
    """The name of a class, or that of its folder if there is no readable one."""
    try:
        return str(_read_settings(folder).get('class_name') or folder.name)
    except (ClassFileError, OSError):
        return folder.name


def _read_settings(folder):
    file = folder / "settings.json"
    if not file.exists():
        return {}
    try:
        settings = json.loads(file.read_text(encoding='utf-8-sig'))
    except ValueError as e:  # not JSON, or not UTF-8
        raise ClassFileError(f"settings.json is damaged: {e}")
    if not isinstance(settings, dict):
        raise ClassFileError("settings.json is damaged.")
    return settings


def _read_csv(file):
    """The lines of a CSV file without the blank ones. Also reads what Excel writes: a BOM, or semicolons."""
    if not file.exists():
        return []
    try:
        text = file.read_text(encoding='utf-8-sig')
        separator = ';' if ';' in text.partition('\n')[0] else ','
        lines = csv.reader(io.StringIO(text), delimiter=separator, strict=True)
        return [line for line in lines if any(cell.strip() for cell in line)]
    except UnicodeDecodeError:
        raise ClassFileError(f"{file.name} is not saved as UTF-8. In Excel, the file type is called 'CSV UTF-8'.")
    except csv.Error as e:
        raise ClassFileError(f"{file.name} is damaged: {e}")


# --- writing ---------------------------------------------------------------

def read_files(folder):
    """{file name: content, or None without this file}. Shows later whether another program changed something."""
    return {name: (folder / name).read_bytes() if (folder / name).exists() else None for name in CLASS_FILES}


def create(data):
    """Save a new class in a folder of its own. Returns the folder."""
    folder = free_folder(data.class_name)
    try:
        save(folder, data)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)  # it did not exist before, so nothing else is in it
        raise
    return folder


def file_contents(data):
    """What save() writes for this class: {file name: content}."""
    settings = {
        'class_name': data.class_name,
        'rows': NEWER_VERSION,
        'room_size': data.room_size,
        'photo_folder_path': data.photo_folder_path,
    }
    if data.spreadsheet:
        settings['spreadsheet'] = data.spreadsheet
    students = [[student.to_dict()[column] for column in STUDENT_COLUMNS] for student in data.students.values()]
    seats = [[*desk, data.seating_arrangement.get(desk, '')] for desk in sorted(data.desks)]
    seat_columns = SEAT_COLUMNS
    if data.angles or any(n != int(n) for desk in data.desks for n in desk):
        seat_columns = [*SEAT_COLUMNS, ANGLE_COLUMN]
        seats = [[row, col, student_id, data.angles.get((row, col), 0)] for row, col, student_id in seats]
    # The order matters if replacing stops halfway: seats without a student or place are ignored when loading.
    return {
        "students.csv": _csv_text(STUDENT_COLUMNS, students).encode('utf-8'),
        "seating_arrangement.csv": _csv_text(seat_columns, seats).encode('utf-8'),
        "settings.json": json.dumps(settings, indent=2).encode('utf-8'),
    }


def save(folder, data, known_files=None):
    """Write a class. All new files are complete before the first one replaces an old one.

    known_files: what the caller got from read_files(). Every file that is replaced is updated in it,
    so it is right even if replacing stops halfway.
    """
    contents = file_contents(data)
    folder.mkdir(parents=True, exist_ok=True)
    new_files = {name: folder / f"{name}.tmp" for name in contents}
    try:
        for name, content in contents.items():
            _write(new_files[name], content)
        for name, new_file in new_files.items():
            _replace(new_file, folder / name)
            if known_files is not None:
                known_files[name] = contents[name]
    finally:
        for new_file in new_files.values():
            with contextlib.suppress(OSError):
                new_file.unlink(missing_ok=True)


def replace_file(file, content):
    """Write one file. The old one stays until the new one is complete."""
    new_file = file.with_name(f"{file.name}.tmp")
    try:
        _write(new_file, content)
        _replace(new_file, file)
    finally:
        with contextlib.suppress(OSError):
            new_file.unlink(missing_ok=True)


def _write(file, content):
    with open(file, 'wb') as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())  # really on the disk, in case the power fails


def _csv_text(header, lines):
    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(lines)
    return buffer.getvalue()


def _replace(new_file, file):
    """os.replace (also for a folder) with a few more tries, because a virus scanner or OneDrive can hold a file for a moment."""
    for attempts_left in range(4, -1, -1):
        try:
            return os.replace(new_file, file)
        except PermissionError:
            if not attempts_left:
                raise
            time.sleep(0.05)
