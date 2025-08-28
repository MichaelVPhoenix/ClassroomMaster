import os

from Student import Student

from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QLineEdit, QDialog, QDialogButtonBox,
                             QFileDialog, QMessageBox, QFrame)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap


class StudentDialog(QDialog):
    def __init__(self, student=None, parent=None):
        super().__init__(parent)
        self.student = student
        self.setWindowTitle("Add Student" if student is None else "Edit Student")
        self.setModal(True)
        self.setup_ui()

        if student:
            self.name_edit.setText(student.name)
            self.surname_edit.setText(student.surname)
            self.preferred_name_edit.setText(student.preferred_name)  # Add this line
            self.photo_path = student.photo_path
            self.update_photo_display()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Name:"))
        self.name_edit = QLineEdit()
        name_layout.addWidget(self.name_edit)
        layout.addLayout(name_layout)

        surname_layout = QHBoxLayout()
        surname_layout.addWidget(QLabel("Surname:"))
        self.surname_edit = QLineEdit()
        surname_layout.addWidget(self.surname_edit)
        layout.addLayout(surname_layout)

        preferred_name_layout = QHBoxLayout()
        preferred_name_layout.addWidget(QLabel("Preferred Name:"))
        self.preferred_name_edit = QLineEdit()
        preferred_name_layout.addWidget(self.preferred_name_edit)
        layout.addLayout(preferred_name_layout)

        photo_layout = QVBoxLayout()
        photo_btn_layout = QHBoxLayout()

        browse_photo_btn = QPushButton("Browse for Photo")
        browse_photo_btn.clicked.connect(self.browse_photo)
        photo_btn_layout.addWidget(browse_photo_btn)

        clear_photo_btn = QPushButton("Clear Photo")
        clear_photo_btn.clicked.connect(self.clear_photo)
        photo_btn_layout.addWidget(clear_photo_btn)

        photo_layout.addLayout(photo_btn_layout)

        self.photo_label = QLabel("No photo selected")
        self.photo_label.setAlignment(Qt.AlignCenter)
        self.photo_label.setFixedSize(150, 150)
        self.photo_label.setFrameStyle(QFrame.Box)
        photo_layout.addWidget(self.photo_label)

        layout.addLayout(photo_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.photo_path = ""

    def browse_photo(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Select Student Photo", "",
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)"
        )

        if filename:
            self.photo_path = filename
            self.update_photo_display()

    def clear_photo(self):
        self.photo_path = ""
        self.update_photo_display()

    def update_photo_display(self):
        if self.photo_path and os.path.exists(self.photo_path):
            pixmap = QPixmap(self.photo_path)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(140, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.photo_label.setPixmap(scaled_pixmap)
                return

        self.photo_label.setPixmap(QPixmap())
        self.photo_label.setText("No photo selected")

    def get_student(self):
        return Student(
            name=self.name_edit.text().strip(),
            surname=self.surname_edit.text().strip(),
            preferred_name=self.preferred_name_edit.text().strip(),  # Add this line
            photo_path=self.photo_path
        )

    def accept(self):
        if not self.name_edit.text().strip() and not self.surname_edit.text().strip():
            QMessageBox.warning(self, "Warning", "Please enter at least a name or surname.")
            return
        super().accept()
