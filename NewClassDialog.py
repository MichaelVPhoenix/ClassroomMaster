from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QSpinBox, QDialog,
                             QDialogButtonBox, QMessageBox, QGroupBox)


class NewClassDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Create New Class")
        self.setModal(True)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Class Name:"))
        self.name_edit = QLineEdit()
        name_layout.addWidget(self.name_edit)
        layout.addLayout(name_layout)

        grid_group = QGroupBox("Initial Grid Size")
        grid_layout = QHBoxLayout(grid_group)

        grid_layout.addWidget(QLabel("Rows:"))
        self.rows_spinbox = QSpinBox()
        self.rows_spinbox.setRange(1, 20)
        self.rows_spinbox.setValue(5)
        grid_layout.addWidget(self.rows_spinbox)

        grid_layout.addWidget(QLabel("Columns:"))
        self.cols_spinbox = QSpinBox()
        self.cols_spinbox.setRange(1, 20)
        self.cols_spinbox.setValue(6)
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
        class_name = self.name_edit.text().strip()

        if not class_name:
            QMessageBox.warning(self, "Warning", "Please enter a class name.")
            return

        # Check for invalid characters (same as Windows file naming restrictions)
        invalid_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
        found_invalid = [char for char in invalid_chars if char in class_name]

        if found_invalid:
            invalid_str = ', '.join(f"'{char}'" for char in found_invalid)
            QMessageBox.warning(
                self, "Invalid Class Name",
                f"A class name can't contain any of the following characters:\n\n"
                f"/ \\ : * ? \" < > |\n\n"
                f"Found invalid character(s): {invalid_str}\n\n"
                f"Please choose a different name."
            )
            return

        # Check if name starts or ends with spaces or dots (Windows restriction)
        if class_name.startswith(' ') or class_name.endswith(' ') or class_name.endswith('.'):
            QMessageBox.warning(
                self, "Invalid Class Name",
                "A class name cannot start or end with a space, or end with a period.\n\n"
                "Please choose a different name."
            )
            return

        super().accept()
