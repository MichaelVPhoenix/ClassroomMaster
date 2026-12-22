from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QSpinBox, QDialog,
                             QDialogButtonBox, QMessageBox, QGroupBox)

import class_storage


class NewClassDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Create New Class")
        self.setModal(True)
        self.name_edit = QLineEdit()
        self.rows_spinbox = QSpinBox()
        self.cols_spinbox = QSpinBox()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Class Name:"))
        name_layout.addWidget(self.name_edit)
        layout.addLayout(name_layout)

        grid_group = QGroupBox("Initial Grid Size")
        grid_layout = QHBoxLayout(grid_group)

        grid_layout.addWidget(QLabel("Rows:"))
        self.rows_spinbox.setRange(class_storage.MIN_GRID_SIZE, class_storage.MAX_GRID_SIZE)
        self.rows_spinbox.setValue(class_storage.DEFAULT_ROWS)
        grid_layout.addWidget(self.rows_spinbox)

        grid_layout.addWidget(QLabel("Columns:"))
        self.cols_spinbox.setRange(class_storage.MIN_GRID_SIZE, class_storage.MAX_GRID_SIZE)
        self.cols_spinbox.setValue(class_storage.DEFAULT_COLS)
        grid_layout.addWidget(self.cols_spinbox)

        layout.addWidget(grid_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_class_info(self):
        return {
            'name': self.name_edit.text().strip(),
            'rows': self.rows_spinbox.value(),
            'cols': self.cols_spinbox.value()
        }

    def accept(self):
        problem = class_storage.name_problem(self.name_edit.text().strip())
        if problem:
            QMessageBox.warning(self, "Invalid Class Name", problem)
            return
        super().accept()
