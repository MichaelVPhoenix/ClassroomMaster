import os

from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QDialog, QFileDialog, QGroupBox,
                             QMessageBox, QListWidget, QListWidgetItem)
from PyQt5.QtCore import Qt


class ImportClassDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Class from HTML")
        self.setModal(True)
        self.setMinimumSize(500, 400)
        self.parser = None
        self.selected_class = None
        self.import_mode = 'single'  # Add this line
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # HTML file selection
        file_group = QGroupBox("Select HTML File")
        file_layout = QHBoxLayout(file_group)

        self.file_path_label = QLabel("No file selected")
        self.file_path_label.setStyleSheet("padding: 5px; background-color: #f0f0f0; border: 1px solid #ccc;")
        file_layout.addWidget(self.file_path_label)

        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.browse_html_file)
        file_layout.addWidget(browse_btn)

        layout.addWidget(file_group)

        # Class selection
        class_group = QGroupBox("Select Class to Import")
        class_layout = QVBoxLayout(class_group)

        self.class_list = QListWidget()
        self.class_list.setMinimumHeight(150)
        self.class_list.itemClicked.connect(self.on_class_selected)
        class_layout.addWidget(self.class_list)

        # Preview area
        self.preview_label = QLabel("Select a class to see preview")
        self.preview_label.setStyleSheet("padding: 10px; background-color: #f9f9f9; border: 1px solid #ddd;")
        self.preview_label.setWordWrap(True)
        class_layout.addWidget(self.preview_label)

        layout.addWidget(class_group)

        # Import settings
        settings_group = QGroupBox("Import Settings")
        settings_layout = QVBoxLayout(settings_group)

        grid_layout = QHBoxLayout()
        grid_layout.addWidget(QLabel("Grid Size:"))
        self.rows_label = QLabel("Rows: -")
        self.cols_label = QLabel("Cols: -")
        grid_layout.addWidget(self.rows_label)
        grid_layout.addWidget(self.cols_label)
        grid_layout.addStretch()
        settings_layout.addLayout(grid_layout)

        layout.addWidget(settings_group)

        # Buttons
        button_layout = QHBoxLayout()

        self.import_btn = QPushButton("Import Class")
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self.accept)
        button_layout.addWidget(self.import_btn)

        import_all_layout = QHBoxLayout()

        self.import_all_btn = QPushButton("Import All Classes")
        self.import_all_btn.setEnabled(False)
        self.import_all_btn.clicked.connect(self.import_all_classes)
        import_all_layout.addWidget(self.import_all_btn)

        import_all_layout.addStretch()
        button_layout.insertLayout(0, import_all_layout)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)

    def browse_html_file(self):
        """Browse for HTML file"""
        filename, _ = QFileDialog.getOpenFileName(
            self, "Select HTML File", "",
            "HTML Files (*.html *.htm);;All Files (*)"
        )

        if filename:
            try:
                # Import the parser
                from html_parser import HTMLClassParser

                self.parser = HTMLClassParser()
                classes_data = self.parser.parse_html_file(filename)

                if not classes_data:
                    QMessageBox.warning(self, "Warning", "No classes found in the HTML file.")
                    return

                # Update UI
                self.file_path_label.setText(os.path.basename(filename))
                self.populate_class_list()

            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to parse HTML file:\n{str(e)}")

    def populate_class_list(self):
        """Populate the class list with found classes"""
        self.class_list.clear()

        if self.parser:
            for class_name in self.parser.get_class_names():
                class_data = self.parser.get_class_data(class_name)
                student_count = len(class_data["students"])

                item_text = f"{class_name} ({student_count} students)"
                item = QListWidgetItem(item_text)
                item.setData(Qt.UserRole, class_name)
                self.class_list.addItem(item)

    def on_class_selected(self, item):
        """Handle class selection"""
        class_name = item.data(Qt.UserRole)
        self.selected_class = class_name

        if self.parser:
            class_data = self.parser.get_class_data(class_name)
            student_count = len(class_data["students"])

            # Calculate optimal grid size
            rows, cols = self.parser.calculate_optimal_grid_size(student_count)

            # Update preview
            preview_text = f"Class: {class_name}\n"
            preview_text += f"Students: {student_count}\n"
            preview_text += f"Suggested grid: {rows} rows × {cols} columns\n\n"

            # Show first few students as preview
            if class_data["students"]:
                preview_text += "Sample students:\n"
                for i, student in enumerate(class_data["students"][:5]):
                    # Assume surname and preferred name are in first few columns
                    surname = student[1] if len(student) > 1 else ""
                    preferred_name = student[2] if len(student) > 2 else ""
                    preview_text += f"• {preferred_name} {surname}\n"

                if len(class_data["students"]) > 5:
                    preview_text += f"... and {len(class_data['students']) - 5} more"

            self.preview_label.setText(preview_text)

            # Update grid size labels
            self.rows_label.setText(f"Rows: {rows}")
            self.cols_label.setText(f"Cols: {cols}")

            # Enable import button
            self.import_btn.setEnabled(True)

    def get_import_data(self):
        """Get the data needed for import"""
        if not self.parser or not self.selected_class:
            return None

        class_data = self.parser.get_class_data(self.selected_class)
        student_count = len(class_data["students"])
        rows, cols = self.parser.calculate_optimal_grid_size(student_count)

        return {
            'class_name': self.selected_class,
            'class_data': class_data,
            'rows': rows,
            'cols': cols
        }

    def import_all_classes(self):
        """Handle importing all classes"""
        self.import_mode = 'all'
        self.accept()

    def populate_class_list(self):
        """Populate the class list with found classes"""
        self.class_list.clear()

        if self.parser:
            for class_name in self.parser.get_class_names():
                class_data = self.parser.get_class_data(class_name)
                student_count = len(class_data["students"])

                item_text = f"{class_name} ({student_count} students)"
                item = QListWidgetItem(item_text)
                item.setData(Qt.UserRole, class_name)
                self.class_list.addItem(item)

            # Enable import all button if we have classes
            self.import_all_btn.setEnabled(len(self.parser.get_class_names()) > 0)

    def get_import_data(self):
        """Get the data needed for import"""
        if not self.parser:
            return None

        # Check if we're importing all classes
        if hasattr(self, 'import_mode') and self.import_mode == 'all':
            return {
                'import_all': True,
                'parser': self.parser
            }

        # Original single class import logic
        if not self.selected_class:
            return None

        class_data = self.parser.get_class_data(self.selected_class)
        student_count = len(class_data["students"])
        rows, cols = self.parser.calculate_optimal_grid_size(student_count)

        return {
            'import_all': False,
            'class_name': self.selected_class,
            'class_data': class_data,
            'rows': rows,
            'cols': cols
        }
