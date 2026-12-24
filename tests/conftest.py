"""Shared fixtures. Every test runs in its own empty folder with made-up students.

The app saves in the folder named by CLASSROOMMASTER_DATA. Without it, that is the
project folder with the real classes, so it is set here before any app code runs.
Message boxes and pickers are replaced, because a real one would wait for a click forever.
"""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
if os.path.isdir("C:/Windows/Fonts"):  # the offscreen platform has no fonts of its own
    os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

# Outside a test nothing can be saved: this is a file, so there can be no classes folder in it.
os.environ["CLASSROOMMASTER_DATA"] = __file__

import pytest
from PyQt5.QtCore import QEvent, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox

import class_storage
import room
import spreadsheet
from PdfDialog import PdfDialog

PROJECT = Path(__file__).resolve().parent.parent
_app = QApplication.instance() or QApplication([])
_app.setFont(QFont("Tahoma"))  # as wide as the real font; the offscreen platform takes a very narrow one


def known_issue(number):
    """Mark a test that describes correct behaviour the app does not have yet.

    strict: when the bug is fixed the test starts passing and pytest reports a
    failure, as a reminder to delete the marker and update docs/KNOWN_ISSUES.md.
    """
    return pytest.mark.xfail(strict=True, raises=AssertionError,
                             reason=f"{number}, see docs/KNOWN_ISSUES.md")


def make_class(name, students=6, rows=2, cols=4, seated=True, prefix="s", folder=None, old_format=False, **settings):
    """Write a class folder to ./classes and return its path.

    old_format: as saved before the room editor existed, with rows, columns and aisles in the settings.
    The room has a size, so the canvas shows the desks at the places where they are saved.
    """
    path = Path("classes") / (folder or name)
    path.mkdir(parents=True, exist_ok=True)
    grid = room.grid(rows, cols, settings.get("aisle_after_rows", ()), settings.get("aisle_after_cols", ()))
    kind = {"rows": rows, "cols": cols} if old_format else {"rows": class_storage.NEWER_VERSION, "room_size": [40, 40]}
    data = {"class_name": name, "photo_folder_path": "", **kind, **settings}
    (path / "settings.json").write_text(json.dumps(data), encoding="utf-8")
    with open(path / "students.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["student_id", "name", "surname", "preferred_name", "photo_path"])
        for i in range(students):
            writer.writerow([f"{prefix}{i}", f"Name{i}", f"Surname{i}", "", ""])
    with open(path / "seating_arrangement.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["row", "col", "student_id"] if old_format else class_storage.SEAT_COLUMNS)
        seated_ids = [f"{prefix}{i}" for i in range(students)] if seated else []
        if old_format:
            writer.writerows([i // cols, i % cols, student_id] for i, student_id in enumerate(seated_ids))
        else:
            writer.writerows([*desk, *(seated_ids[i:i + 1] or [""])] for i, desk in enumerate(grid.values()))
    return path


def reopen(folder="A"):
    """Read a saved class again and return its ClassTab."""
    from ClassTab import ClassTab
    return ClassTab(class_storage.classes_folder() / folder)


def read_rows(folder, filename):
    """Data rows (without the header) of a saved CSV file."""
    with open(Path("classes") / folder / filename, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))[1:]


def seats_on_disk(folder):
    """{desk: student_id} of the taken seats."""
    return {(room.tidy(float(r)), room.tidy(float(c))): sid
            for r, c, sid, *_ in read_rows(folder, "seating_arrangement.csv") if sid}


def seats_on_screen(tab):
    return {desk.place: desk.student_id for desk in tab.view.desks if desk.student_id}


class Dialogs:
    """Records message boxes and supplies the answers to questions and pickers."""

    def __init__(self):
        self.shown = []            # (kind, title, text)
        self.answer = QMessageBox.Yes
        self.text = ("", False)
        self.item = ("", False)
        self.open_file = ""
        self.save_file = ""
        self.folder = ""
        self.pdf_page = ("Portrait", "A4")  # None for "Cancel"
        self.pdf_pages_offered = []         # what the page window showed when it opened
        self.opened = []                    # files that would have been opened in Excel

    def kinds(self):
        return [kind for kind, _, _ in self.shown]


@pytest.fixture(autouse=True)
def dialogs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLASSROOMMASTER_DATA", str(tmp_path))
    assert class_storage.classes_folder() == tmp_path / "classes", "the tests would change the real classes"
    d = Dialogs()

    def box(kind):
        def show(parent, title, text, *args, **kwargs):
            d.shown.append((kind, title, text))
            return d.answer if kind == "question" else QMessageBox.Ok
        return staticmethod(show)

    for kind in ("information", "warning", "critical", "question", "about"):
        monkeypatch.setattr(QMessageBox, kind, box(kind))

    def choose_page(dialog):
        d.pdf_pages_offered.append(dialog.get_page())
        if d.pdf_page is None:
            return QDialog.Rejected
        dialog.orientation_box.setCurrentText(d.pdf_page[0])
        dialog.paper_box.setCurrentText(d.pdf_page[1])
        return QDialog.Accepted
    monkeypatch.setattr(PdfDialog, "exec_", choose_page)
    monkeypatch.setattr(spreadsheet, "start", d.opened.append)
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: d.text))
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: d.item))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (d.open_file, "")))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (d.save_file, "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: d.folder))
    return d


_start = spreadsheet.start


@pytest.fixture
def real_start():
    """spreadsheet.start(), which the tests otherwise replace. Replace os.startfile() before calling it."""
    return _start


@pytest.fixture(autouse=True)
def no_hidden_errors(monkeypatch):
    """Fail the test when code called by Qt raises. In the real app that aborts the process."""
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, value, tb: errors.append(value))
    yield errors
    assert not errors, f"exception inside a Qt callback: {errors!r}"


@pytest.fixture
def window():
    from MainWindow import MainWindow
    w = MainWindow()
    yield w
    w.deleteLater()
    _app.sendPostedEvents(None, QEvent.DeferredDelete)  # processEvents() would leave it for later


@pytest.fixture
def open_tab(window):
    """Create a class on disk, open it, and return its ClassTab."""
    def _open(name="A", **kwargs):
        make_class(name, **kwargs)
        window.open_class(name)
        return window.tab_widget.currentWidget()
    return _open


def in_dialog(action):
    """Run action(dialog) inside the next modal dialog, then close it."""
    def run():
        dialog = QApplication.activeModalWidget()
        try:
            action(dialog)
        finally:
            if dialog.isVisible():  # otherwise the action has closed it, and reject() would change the result
                dialog.reject()
    QTimer.singleShot(0, run)


def survives(code):
    """Run code in a separate process, for bugs that crash Python itself.

    The code must print READY just before the risky step. A problem before that
    point is a broken test, not the known bug, so it raises RuntimeError.
    """
    preamble = (
        "import sys, os\n"
        f"sys.path[:0] = [{str(PROJECT)!r}, {str(PROJECT / 'tests')!r}]\n"
        "from conftest import *\n"
        "os.environ['CLASSROOMMASTER_DATA'] = os.getcwd()\n"
        "assert class_storage.classes_folder() == Path.cwd() / 'classes'\n"
        "from PyQt5.QtWidgets import QMessageBox\n"
        "for k in ('information', 'warning', 'critical', 'question'):\n"
        "    setattr(QMessageBox, k, staticmethod(lambda *a, **kw: QMessageBox.Yes))\n"
        "from MainWindow import MainWindow\n"
        "ready = lambda: print('READY', flush=True)\n"
    )
    ending = "\nprint('SURVIVED', flush=True)\nos._exit(0)\n"
    result = subprocess.run([sys.executable, "-B", "-c", preamble + code + ending],
                            capture_output=True, text=True, timeout=60)
    if "READY" not in result.stdout:
        raise RuntimeError(f"test setup failed:\n{result.stderr}")
    return "SURVIVED" in result.stdout
