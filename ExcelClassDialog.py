import logging
import os
from pathlib import Path

from PyQt5.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QVBoxLayout)

import class_storage
import spreadsheet


class ExcelClassDialog(QDialog):
    """Asks for a filled-in spreadsheet and a name for the new class. Can also create the empty spreadsheet.

    It stays open while the user fills in the spreadsheet. The file is read when "Create Class" is clicked.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Class from Excel")
        self.setModal(True)
        self.setMinimumWidth(560)
        self.file = None
        self.content = None  # what spreadsheet.read() returned
        self.suggested_name = ""
        self.file_label = QLabel("No spreadsheet chosen")
        self.file_label.setWordWrap(True)
        self.name_edit = QLineEdit()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        first = QGroupBox("1. Fill in a spreadsheet")
        first_layout = QVBoxLayout(first)
        text = QLabel("Create an empty spreadsheet, type or paste your students in Excel, and save it there. "
                      "Every student needs at least a name, a surname or a preferred name. Photos are optional.")
        text.setWordWrap(True)
        first_layout.addWidget(text)
        first_layout.addLayout(self._button_row("Create Empty Spreadsheet", self.create_empty))
        layout.addWidget(first)

        second = QGroupBox("2. Choose the spreadsheet")
        second_layout = QVBoxLayout(second)
        second_layout.addWidget(self.file_label)
        second_layout.addLayout(self._button_row("Choose Spreadsheet", self.choose))
        layout.addWidget(second)

        third = QGroupBox("3. Name the class")
        third_layout = QHBoxLayout(third)
        third_layout.addWidget(QLabel("Class Name:"))
        third_layout.addWidget(self.name_edit)
        layout.addWidget(third)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Create Class")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _button_row(self, text, action):
        button = QPushButton(text)
        button.setAutoDefault(False)  # Enter in the name field means "Create Class"
        button.clicked.connect(lambda: action())
        row = QHBoxLayout()
        row.addWidget(button)
        row.addStretch()
        return row

    def create_empty(self):
        """Save an empty spreadsheet where the user wants it, and open it in Excel."""
        name = "".join(c for c in self.class_name() if c not in class_storage.INVALID_NAME_CHARACTERS).strip(" .")
        start = os.path.join(os.path.expanduser("~"), "Documents", f"{name or 'New Class'}.xlsx")
        file, _ = QFileDialog.getSaveFileName(self, "Save Empty Spreadsheet", start, "Excel Workbook (*.xlsx)")
        if not file:
            return
        if not file.lower().endswith(".xlsx"):
            file = f"{file}.xlsx"
            if os.path.exists(file) and QMessageBox.question(  # Windows has only asked about the name without the ending
                    self, "Replace File", f"This file already exists:\n{file}\n\nReplace it with an empty spreadsheet?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
        file = Path(file)
        try:
            spreadsheet.save(file, spreadsheet.write([]))
        except OSError as e:
            logging.error("Creating an empty spreadsheet failed", exc_info=True)
            QMessageBox.critical(self, "Not Saved", f"The spreadsheet could not be saved. Is it open in Excel?\n\n{e}")
            return
        self.take(file, "Fill it in and save it in Excel. Then click \"Create Class\".")
        try:
            spreadsheet.start(file)
        except spreadsheet.SpreadsheetError as e:
            QMessageBox.warning(self, "Not Opened", str(e))

    def choose(self):
        file, _ = QFileDialog.getOpenFileName(self, "Choose Spreadsheet", "", "Excel Workbook (*.xlsx *.xlsm)")
        if file and self.read(Path(file)):
            unused = self.content.unused
            self.take(Path(file), f"{len(self.content.rows)} students found."
                      + (f" Not used: {spreadsheet.short_list(unused)}" if unused else ""))

    def take(self, file, message):
        """Use this file. Its name is suggested for the class."""
        if self.class_name() in ("", self.suggested_name):
            self.name_edit.setText(file.stem)
            self.suggested_name = self.class_name()
        self.file = file
        self.file_label.setText(f"{file}\n{message}")

    def read(self, file):
        """Read the students. Without any, or if the file cannot be used, the user is told and it returns False."""
        try:
            content = spreadsheet.read(file.read_bytes(), file.parent)
            if not content.rows:
                raise spreadsheet.SpreadsheetError("There are no students in it yet. Please add at least one, and save "
                                                   "the file in Excel.")
        except (spreadsheet.SpreadsheetError, OSError) as e:
            QMessageBox.warning(self, "Spreadsheet Not Read", f"{file.name}:\n\n{e}")
            return False
        self.content = content
        return True

    def accept(self):
        if not self.file:
            QMessageBox.warning(self, "No Spreadsheet", "Please choose a spreadsheet, or create an empty one first.")
            return
        problem = class_storage.name_problem(self.class_name())
        if problem:
            QMessageBox.warning(self, "Invalid Class Name", problem)
            return
        if self.read(self.file):  # now, because it may have been saved again since it was chosen
            super().accept()

    def class_name(self):
        return self.name_edit.text().strip()
