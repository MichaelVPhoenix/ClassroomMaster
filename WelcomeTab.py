from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea
)

import class_storage


class WelcomeTab(QWidget):
    """
    The welcome/home tab shown when no class is open.
    Provides quick actions and a list of recent classes.
    """

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setup_ui()
        self.refresh_recent_classes()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(40, 40, 40, 40)

        # === Header ===
        header_layout = QVBoxLayout()
        title = QLabel("Welcome to ClassroomMaster")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(self._create_font(24, bold=True))
        title.setStyleSheet("color: #2c3e50; margin-bottom: 10px;")
        header_layout.addWidget(title)

        subtitle = QLabel("Organize your classroom seating arrangements with ease")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setFont(self._create_font(12))
        subtitle.setStyleSheet("color: #7f8c8d; margin-bottom: 30px;")
        header_layout.addWidget(subtitle)
        layout.addLayout(header_layout)

        # === Main Content ===
        content_layout = QHBoxLayout()
        content_layout.setSpacing(30)

        # Left: Quick Actions
        content_layout.addWidget(self._create_quick_actions())

        # Right: Recent Classes
        content_layout.addWidget(self._create_recent_classes_section())

        layout.addLayout(content_layout)

        # === Footer Tips ===
        layout.addWidget(self._create_tips_section())
        layout.addStretch()

    def _create_font(self, size, bold=False):
        """Helper to create consistent fonts."""
        font = QFont()
        font.setPointSize(size)
        font.setBold(bold)
        return font

    def _create_quick_actions(self):
        """Create the left-side quick action buttons."""
        widget = QWidget()
        widget.setMaximumWidth(350)
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)

        # Title
        title = QLabel("Quick Actions")
        title.setFont(self._create_font(14, bold=True))
        title.setStyleSheet("color: #34495e; margin-bottom: 15px;")
        layout.addWidget(title)

        # Create New Class
        new_btn = self._create_action_button(
            "🎓 Create New Class",
            self.main_window.new_class,
            "#3498db"
        )
        layout.addWidget(new_btn)

        # Open Existing Class
        open_btn = self._create_action_button(
            "📂 Open Existing Class",
            self.main_window.open_class_dialog,
            "#27ae60"
        )
        layout.addWidget(open_btn)

        # Import from HTML
        import_btn = self._create_action_button(
            "📤 Import Class from HTML",
            self.main_window.import_class_from_html,
            "#f39c12"
        )
        layout.addWidget(import_btn)

        # New class from a spreadsheet
        excel_btn = self._create_action_button(
            "📊 New Class from Excel",
            self.main_window.new_class_from_excel,
            "#16a085"
        )
        layout.addWidget(excel_btn)

        layout.addStretch()
        return widget

    def _create_action_button(self, text, handler, color):
        """Helper to create styled action buttons."""
        button = QPushButton(text)
        button.setMinimumHeight(60)
        button.setFont(self._create_font(11))
        button.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 15px;
                text-align: left;
            }}
            QPushButton:hover {{ background-color: {self._lighten_color(color, -10)}; }}
            QPushButton:pressed {{ background-color: {self._lighten_color(color, -20)}; }}
        """)
        button.clicked.connect(handler)
        return button

    def _lighten_color(self, hex_color, percent):
        """Darken a hex color (used for hover/pressed states)."""
        if hex_color.startswith('#'):
            hex_color = hex_color[1:]
        r = max(0, int(hex_color[0:2], 16) + percent)
        g = max(0, int(hex_color[2:4], 16) + percent)
        b = max(0, int(hex_color[4:6], 16) + percent)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _create_recent_classes_section(self):
        """Create the right-side recent classes panel."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Title + Refresh
        title_layout = QHBoxLayout()
        title = QLabel("Recent Classes")
        title.setFont(self._create_font(14, bold=True))
        title.setStyleSheet("color: #34495e;")
        title_layout.addWidget(title)

        refresh_btn = QPushButton("🔄")
        refresh_btn.setFixedSize(30, 30)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #ecf0f1;
                border: 1px solid #bdc3c7;
                border-radius: 15px;
            }
            QPushButton:hover { background-color: #d5dbdb; }
        """)
        refresh_btn.setToolTip("Refresh class list")
        refresh_btn.clicked.connect(self.refresh_recent_classes)
        title_layout.addWidget(refresh_btn)
        title_layout.addStretch()

        layout.addLayout(title_layout)

        # Scroll area for class list
        self.recent_classes_widget = QWidget()
        self.recent_classes_layout = QVBoxLayout(self.recent_classes_widget)
        self.recent_classes_layout.setSpacing(8)
        self.recent_classes_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidget(self.recent_classes_widget)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(300)
        scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                background-color: white;
            }
        """)
        layout.addWidget(scroll)

        return widget

    def _create_tips_section(self):
        """Create the footer tips section."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 20, 0, 0)

        tips_title = QLabel("💡 Quick Tips")
        tips_title.setFont(self._create_font(12, bold=True))
        tips_title.setStyleSheet("color: #34495e;")
        layout.addWidget(tips_title)

        tips_text = QLabel("""
• Drag and drop students between seats for easy arrangement
• Use 'Auto-assign Photos' to automatically match student photos by name
• Use 'Random Arrangement' to quickly shuffle student positions
• Export your seating plans to PDF for printing
        """)
        tips_text.setStyleSheet("color: #7f8c8d; margin-left: 20px;")
        tips_text.setWordWrap(True)
        layout.addWidget(tips_text)

        return widget

    def _create_class_widget(self, class_name, folder) -> QWidget:
        """Create a clickable widget for a recent class with delete option."""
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

        # Class name
        label = QLabel(f"🏫 {class_name}")
        label.setFont(self._create_font(10, bold=True))
        label.setStyleSheet("color: #2c3e50;")
        layout.addWidget(label)

        layout.addStretch()

        # Student count
        try:
            if not (folder / "students.csv").exists():
                raise FileNotFoundError  # load_students() takes that for a new class without students
            count = len(class_storage.load_students(folder))
            count_label = QLabel(f"{count} students")
            count_label.setStyleSheet("color: #6c757d; font-size: 9px;")
            layout.addWidget(count_label)
        except Exception:
            pass  # Silently skip if count fails

        # Delete button
        del_btn = QPushButton("🗑️")
        del_btn.setFixedSize(25, 25)
        del_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff4757;
                color: white;
                border: none;
                border-radius: 12px;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #ff3742; }
            QPushButton:pressed { background-color: #ff2f3a; }
        """)
        del_btn.setToolTip(f"Delete class '{class_name}'")
        del_btn.clicked.connect(lambda: self.main_window.delete_class(class_name, folder))
        layout.addWidget(del_btn)

        # Make entire widget clickable (except delete button)
        def mousePressEvent(event):
            if not del_btn.geometry().contains(event.pos()):
                self.main_window.open_class(folder)

        widget.mousePressEvent = mousePressEvent
        widget.setCursor(Qt.PointingHandCursor)

        return widget

    def refresh_recent_classes(self):
        """Refresh the list of classes from the 'classes/' directory, sorted by name."""
        # Clear existing
        while self.recent_classes_layout.count():
            child = self.recent_classes_layout.takeAt(0).widget()
            if child:
                child.hide()
                child.deleteLater()

        classes = class_storage.saved_classes_by_label()
        for label, folder in classes.items():
            self.recent_classes_layout.addWidget(self._create_class_widget(label, folder))

        # No classes
        if not classes:
            empty_label = QLabel("No classes found. Create your first class!")
            empty_label.setStyleSheet("color: #95a5a6; font-style: italic; padding: 20px;")
            empty_label.setAlignment(Qt.AlignCenter)
            self.recent_classes_layout.addWidget(empty_label)
