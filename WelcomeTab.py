import csv
import json
import os
from pathlib import Path

from PyQt5.QtWidgets import (QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton,
                             QLabel, QMessageBox, QScrollArea)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont


class WelcomeTab(QWidget):
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setup_ui()
        self.refresh_recent_classes()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(40, 40, 40, 40)

        # Welcome header
        header_layout = QVBoxLayout()

        title_label = QLabel("Welcome to ClassroomMaster")
        title_label.setAlignment(Qt.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(24)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setStyleSheet("color: #2c3e50; margin-bottom: 10px;")
        header_layout.addWidget(title_label)

        subtitle_label = QLabel("Organize your classroom seating arrangements with ease")
        subtitle_label.setAlignment(Qt.AlignCenter)
        subtitle_font = QFont()
        subtitle_font.setPointSize(12)
        subtitle_label.setFont(subtitle_font)
        subtitle_label.setStyleSheet("color: #7f8c8d; margin-bottom: 30px;")
        header_layout.addWidget(subtitle_label)

        layout.addLayout(header_layout)

        # Main content area
        content_layout = QHBoxLayout()
        content_layout.setSpacing(30)

        # Left side - Quick Actions
        left_widget = QWidget()
        left_widget.setMaximumWidth(350)
        left_layout = QVBoxLayout(left_widget)

        actions_title = QLabel("Quick Actions")
        actions_title.setFont(QFont("", 14, QFont.Bold))
        actions_title.setStyleSheet("color: #34495e; margin-bottom: 15px;")
        left_layout.addWidget(actions_title)

        # Create new class button
        new_class_btn = QPushButton("🎓 Create New Class")
        new_class_btn.setMinimumHeight(60)
        new_class_btn.setFont(QFont("", 11))
        new_class_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 15px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #21618c;
            }
        """)
        new_class_btn.clicked.connect(self.main_window.new_class)
        left_layout.addWidget(new_class_btn)

        # Open existing class button
        open_class_btn = QPushButton("📂 Open Existing Class")
        open_class_btn.setMinimumHeight(60)
        open_class_btn.setFont(QFont("", 11))
        open_class_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 15px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #229954;
            }
            QPushButton:pressed {
                background-color: #1e8449;
            }
        """)
        open_class_btn.clicked.connect(self.main_window.open_class_dialog)
        left_layout.addWidget(open_class_btn)

        # Add this after the "Open Existing Class" button
        import_class_btn = QPushButton("📤 Import Class from HTML")
        import_class_btn.setMinimumHeight(60)
        import_class_btn.setFont(QFont("", 11))
        import_class_btn.setStyleSheet("""
            QPushButton {
                background-color: #f39c12;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 15px;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #e67e22;
            }
            QPushButton:pressed {
                background-color: #d35400;
            }
        """)
        import_class_btn.clicked.connect(self.main_window.import_class_from_html)
        left_layout.addWidget(import_class_btn)

        left_layout.addStretch()
        content_layout.addWidget(left_widget)

        # Right side - Recent Classes
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        recent_title_layout = QHBoxLayout()
        recent_title = QLabel("Recent Classes")
        recent_title.setFont(QFont("", 14, QFont.Bold))
        recent_title.setStyleSheet("color: #34495e;")
        recent_title_layout.addWidget(recent_title)

        refresh_btn = QPushButton("🔄")
        refresh_btn.setMaximumSize(30, 30)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #ecf0f1;
                border: 1px solid #bdc3c7;
                border-radius: 15px;
            }
            QPushButton:hover {
                background-color: #d5dbdb;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_recent_classes)
        refresh_btn.setToolTip("Refresh class list")
        recent_title_layout.addWidget(refresh_btn)
        recent_title_layout.addStretch()

        right_layout.addLayout(recent_title_layout)

        # Recent classes list
        self.recent_classes_widget = QWidget()
        self.recent_classes_layout = QVBoxLayout(self.recent_classes_widget)
        self.recent_classes_layout.setSpacing(8)

        recent_scroll = QScrollArea()
        recent_scroll.setWidget(self.recent_classes_widget)
        recent_scroll.setWidgetResizable(True)
        recent_scroll.setMinimumHeight(300)
        recent_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
            }
        """)
        right_layout.addWidget(recent_scroll)

        content_layout.addWidget(right_widget)
        layout.addLayout(content_layout)

        # Footer with tips
        footer_widget = QWidget()
        footer_layout = QVBoxLayout(footer_widget)
        footer_layout.setContentsMargins(0, 20, 0, 0)

        tips_title = QLabel("💡 Quick Tips")
        tips_title.setFont(QFont("", 12, QFont.Bold))
        tips_title.setStyleSheet("color: #34495e;")
        footer_layout.addWidget(tips_title)

        tips_text = QLabel("""
• Drag and drop students between seats for easy arrangement
• Use 'Auto-assign Photos' to automatically match student photos by name
• Use 'Random Arrangement' to quickly shuffle student positions
• Export your seating plans to PDF for printing
        """)
        tips_text.setStyleSheet("color: #7f8c8d; margin-left: 20px;")
        tips_text.setWordWrap(True)
        footer_layout.addWidget(tips_text)

        layout.addWidget(footer_widget)
        layout.addStretch()

    def _create_class_widget(self, class_name: str, folder_name: str) -> QWidget:
        """Create a widget for a recent class with delete option."""
        widget = QWidget()
        widget.setStyleSheet("""
            QWidget {
                background-color: #f8f9fa;
                border: 1px solid #e9ecef;
                border-radius: 5px;
                margin: 2px;
            }
            QWidget:hover {
                background-color: #e3f2fd;
                border-color: #2196f3;
            }
        """)

        layout = QHBoxLayout(widget)
        layout.setContentsMargins(15, 10, 15, 10)

        # Class info
        class_label = QLabel(f"🏫 {class_name}")
        class_label.setFont(QFont("", 10, QFont.Bold))
        class_label.setStyleSheet("color: #2c3e50;")
        layout.addWidget(class_label)

        layout.addStretch()

        # Student count
        try:
            students_file = Path("classes") / folder_name / "students.csv"
            student_count = 0
            if students_file.exists():
                with open(students_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    student_count = sum(1 for _ in reader)

            count_label = QLabel(f"{student_count} students")
            count_label.setStyleSheet("color: #6c757d; font-size: 9px;")
            layout.addWidget(count_label)
        except Exception:
            pass

        # Delete button
        delete_btn = QPushButton("🗑️")
        delete_btn.setMaximumSize(25, 25)
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff4757;
                color: white;
                border: none;
                border-radius: 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #ff3742;
            }
            QPushButton:pressed {
                background-color: #ff2f3a;
            }
        """)
        delete_btn.setToolTip(f"Delete class '{class_name}'")
        delete_btn.clicked.connect(lambda: self._delete_class(class_name, folder_name))
        layout.addWidget(delete_btn)

        # Make the rest of the widget clickable (but not the delete button)
        def widget_clicked(event):
            # Check if click was on delete button area
            if not delete_btn.geometry().contains(event.pos()):
                self.main_window.open_class(class_name, folder_name)

        widget.mousePressEvent = widget_clicked
        widget.setCursor(Qt.PointingHandCursor)

        return widget

    def _delete_class(self, class_name: str, folder_name: str):
        """Delete a class from the welcome tab."""
        reply = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to permanently delete the class '{class_name}'?\n\n"
            "This action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # Close tab if open
                for i in range(self.main_window.tab_widget.count()):
                    if self.main_window.tab_widget.tabText(i) == class_name:
                        self.main_window.tab_widget.removeTab(i)
                        break

                # Delete folder
                class_folder = Path("classes") / folder_name
                if class_folder.exists():
                    import shutil
                    shutil.rmtree(class_folder)

                # Update class list
                self.main_window.save_class_list()

                # Refresh the welcome tab
                self.refresh_recent_classes()

                QMessageBox.information(self, "Success", f"Class '{class_name}' has been deleted.")

                if hasattr(self.main_window, 'statusBar'):
                    self.main_window.statusBar().showMessage(f"Deleted class: {class_name}")

            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete class: {str(e)}")

    def refresh_recent_classes(self):
        # Clear existing class widgets
        while self.recent_classes_layout.count():
            child = self.recent_classes_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        # Get existing classes
        classes_dir = "classes"
        recent_classes = []

        if os.path.exists(classes_dir):
            class_list_file = os.path.join(classes_dir, "class_list.csv")

            if os.path.exists(class_list_file):
                try:
                    with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            class_name = row.get('class_name', '')
                            folder_name = row.get('folder_name', class_name)
                            if class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                                recent_classes.append((class_name, folder_name))
                except:
                    pass

            # Fallback: scan directories if no class list
            if not recent_classes:
                for item in os.listdir(classes_dir):
                    class_path = os.path.join(classes_dir, item)
                    if os.path.isdir(class_path) and item != "__pycache__":
                        display_name = item
                        settings_file = os.path.join(class_path, "settings.json")
                        if os.path.exists(settings_file):
                            try:
                                with open(settings_file, 'r', encoding='utf-8') as f:
                                    settings = json.load(f)
                                    if 'class_name' in settings:
                                        display_name = settings['class_name']
                            except:
                                pass
                        recent_classes.append((display_name, item))

        if recent_classes:
            for class_name, folder_name in recent_classes[:6]:  # Show max 6 recent classes
                widget = self._create_class_widget(class_name, folder_name)
                self.recent_classes_layout.addWidget(widget)
        else:
            no_classes_label = QLabel("No classes found. Create your first class to get started!")
            no_classes_label.setStyleSheet("color: #95a5a6; font-style: italic; padding: 20px;")
            no_classes_label.setAlignment(Qt.AlignCenter)
            self.recent_classes_layout.addWidget(no_classes_label)

    def open_class_from_widget(self, class_name, folder_name):
        self.main_window.open_class(class_name, folder_name)
