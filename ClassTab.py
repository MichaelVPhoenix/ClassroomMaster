import csv
import json
import logging
import os
from datetime import datetime
from PyQt5.QtCore import Qt, QRect, QEvent
from PyQt5.QtGui import QPixmap, QFont, QPainter
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton,
    QLabel, QSpinBox, QDialog, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QScrollArea, QGroupBox,
    QSizePolicy, QSplitter
)
from SeatWidget import SeatWidget
from Student import Student
from StudentDialog import StudentDialog

# Constants
MAX_GRID_SIZE = 20
MIN_GRID_SIZE = 1
DEFAULT_ROWS = 5
DEFAULT_COLS = 6


class ClassTab(QWidget):
    """
    A tab widget representing a class with student management,
    seating grid, and photo integration.
    """

    def __init__(self, class_name, parent=None):
        super().__init__(parent)
        self.student_list = QListWidget()
        self.class_name = class_name
        self.rows = DEFAULT_ROWS
        self.cols = DEFAULT_COLS
        self.students = {}  # {student_id: Student}
        self.seating_arrangement = {}  # {(row, col): student_id}
        self.photo_folder_path = ""
        self.seat_widgets = {}
        self.selected_student_id = None

        self.installEventFilter(self)

        try:
            logging.info(f"Initializing ClassTab for: {class_name}")
            self.load_class_data()
            self.setup_ui()
            self.rows_spinbox.setValue(self.rows)
            self.cols_spinbox.setValue(self.cols)
            self.create_grid()
            self.apply_seating_arrangement()
            logging.info(f"ClassTab '{class_name}' initialized successfully.")
        except Exception as e:
            logging.error(f"Failed to initialize ClassTab '{class_name}': {e}", exc_info=True)
            layout = QVBoxLayout(self)
            error_label = QLabel(f"Error loading class: {str(e)}")
            layout.addWidget(error_label)

    def setup_ui(self):
        """Initialize the UI layout and widgets."""
        layout = QVBoxLayout(self)

        # Top Controls
        controls_layout = QHBoxLayout()

        # Grid Size
        grid_group = QGroupBox("Grid Size")
        grid_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        grid_group.setMaximumHeight(80)
        grid_layout = QHBoxLayout(grid_group)
        grid_layout.addWidget(QLabel("Rows:"))
        self.rows_spinbox = QSpinBox()
        self.rows_spinbox.setRange(MIN_GRID_SIZE, MAX_GRID_SIZE)
        self.rows_spinbox.setValue(self.rows)
        self.rows_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.rows_spinbox)

        grid_layout.addWidget(QLabel("Columns:"))
        self.cols_spinbox = QSpinBox()
        self.cols_spinbox.setRange(MIN_GRID_SIZE, MAX_GRID_SIZE)
        self.cols_spinbox.setValue(self.cols)
        self.cols_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.cols_spinbox)
        controls_layout.addWidget(grid_group)

        # Photo Settings
        photo_group = QGroupBox("Photo Settings")
        photo_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        photo_group.setMaximumHeight(80)
        photo_layout = QHBoxLayout(photo_group)
        self.photo_path_label = QLabel("No folder selected")
        photo_layout.addWidget(self.photo_path_label)
        browse_btn = QPushButton("Browse Folder")
        browse_btn.clicked.connect(self.browse_photo_folder)
        photo_layout.addWidget(browse_btn)
        auto_assign_btn = QPushButton("Auto-assign Photos")
        auto_assign_btn.clicked.connect(self.auto_assign_photos)
        photo_layout.addWidget(auto_assign_btn)
        controls_layout.addWidget(photo_group)

        # Actions
        actions_group = QGroupBox("Actions")
        actions_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        actions_group.setMaximumHeight(80)
        actions_layout = QHBoxLayout(actions_group)
        save_btn = QPushButton("Save Class")
        save_btn.clicked.connect(self.save_class_with_popup)
        actions_layout.addWidget(save_btn)
        rename_btn = QPushButton("Rename Class")
        rename_btn.clicked.connect(self.rename_class)
        actions_layout.addWidget(rename_btn)
        random_btn = QPushButton("Random Arrangement")
        random_btn.clicked.connect(self.random_arrangement)
        actions_layout.addWidget(random_btn)
        export_pdf_btn = QPushButton("Export to PDF")
        export_pdf_btn.clicked.connect(self.export_to_pdf)
        actions_layout.addWidget(export_pdf_btn)
        controls_layout.addWidget(actions_group)

        layout.addLayout(controls_layout)

        # Main Content (Splitter)
        main_splitter = QSplitter(Qt.Horizontal)

        # Left: Student List
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.addWidget(QLabel("Students:"))

        btn_layout = QHBoxLayout()
        add_btn = QPushButton("Add Student")
        add_btn.clicked.connect(self.add_student_dialog)
        btn_layout.addWidget(add_btn)
        edit_btn = QPushButton("Edit Student")
        edit_btn.clicked.connect(self.edit_student_dialog)
        btn_layout.addWidget(edit_btn)
        remove_btn = QPushButton("Remove Student")
        remove_btn.clicked.connect(self.remove_student_dialog)
        btn_layout.addWidget(remove_btn)
        left_layout.addLayout(btn_layout)
        remove_from_seating_btn = QPushButton("Remove from Seating Plan")
        remove_from_seating_btn.clicked.connect(self.remove_from_seating)
        btn_layout.addWidget(remove_from_seating_btn)
        left_layout.addLayout(btn_layout)

        self.student_list.itemClicked.connect(self.on_student_list_clicked)
        self.student_list.setDefaultDropAction(Qt.MoveAction)
        left_layout.addWidget(self.student_list)
        main_splitter.addWidget(left_widget)

        # Right: Seating Grid
        self.scroll_area = QScrollArea()
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setSpacing(2)
        self.scroll_area.setWidget(self.grid_widget)
        self.scroll_area.setWidgetResizable(True)
        main_splitter.addWidget(self.scroll_area)
        main_splitter.setSizes([300, 700])

        layout.addWidget(main_splitter)

    def remove_from_seating(self):
        """Remove selected student from seating plan without removing from class."""
        item = self.student_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Warning", "Please select a student to remove from seating.")
            return
        student_id = item.data(Qt.UserRole)

        # Find and remove from seating
        to_remove = [pos for pos, sid in self.seating_arrangement.items() if sid == student_id]
        if not to_remove:
            QMessageBox.information(self, "Info", "This student is not currently seated.")
            return

        for pos in to_remove:
            del self.seating_arrangement[pos]
            self.seat_widgets[pos].assign_student(None)

        self.save_class_data()
        self.clear_selection()
        QMessageBox.information(self, "Success", f"Removed {self.students[student_id].get_full_name()} from seating.")

    def on_grid_changed(self):
        """Callback when grid size spinboxes change."""
        self.update_grid()
        self.save_class_data()

    def update_grid(self):
        """Update grid dimensions and reapply seating."""
        logging.info(f"Updating grid: {self.rows}x{self.cols} → {self.rows_spinbox.value()}x{self.cols_spinbox.value()}")
        old_rows, old_cols = self.rows, self.cols
        self.rows = self.rows_spinbox.value()
        self.cols = self.cols_spinbox.value()

        # Remove arrangements outside new bounds
        to_remove = [
            (r, c) for r, c in self.seating_arrangement
            if r >= self.rows or c >= self.cols
        ]
        for pos in to_remove:
            del self.seating_arrangement[pos]

        self.create_grid()
        self.apply_seating_arrangement()
        logging.info("Grid updated.")

    def create_grid(self):
        """Destroy old grid and create new seat widgets."""
        logging.info(f"Creating {self.rows}x{self.cols} grid.")
        # Clear old widgets
        if hasattr(self, 'seat_widgets'):
            for seat in self.seat_widgets.values():
                seat.setParent(None)
                seat.deleteLater()
        self.seat_widgets.clear()

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
                item.widget().deleteLater()

        # Create new seats
        for row in range(self.rows):
            for col in range(self.cols):
                seat = SeatWidget(row, col, self.grid_widget)
                seat.seat_clicked.connect(self.seat_clicked)
                seat.student_selected.connect(self.select_student_in_list)
                self.grid_layout.addWidget(seat, row, col)
                self.seat_widgets[(row, col)] = seat
                logging.info(f"Created seat at ({row}, {col})")

    def on_student_list_clicked(self, item):
        """
        Handle clicking a student in the list to select them for placement.
        Sets the student as selected, highlights their seat (if any),
        and prepares for placement on next seat click.
        """
        student_id = item.data(Qt.UserRole)
        student = self.students[student_id]

        # If already placing this student, clear selection (toggle off)
        if self.selected_student_id == student_id:
            self.clear_selection()
            return

        # Set as selected for placement
        self.selected_student_id = student_id

        # Clear any previous highlights
        self.highlight_all_seats()

        # Highlight the student's current seat if they're seated
        current_seat = None
        for (r, c), sid in self.seating_arrangement.items():
            if sid == student_id:
                current_seat = (r, c)
                break

        if current_seat:
            self.highlight_selected_seat(*current_seat)
            message = f"Selected {student.get_full_name()} (at seat {current_seat[0] + 1}-{current_seat[1] + 1}) — click a seat to move them"
        else:
            message = f"Selected {student.get_full_name()} (not seated) — click a seat to place them"

        # Highlight in list
        self.student_list.setCurrentItem(item)

        # Show status
        status_bar = self.statusBar()
        if status_bar:
            status_bar.showMessage(message)
    def apply_seating_arrangement(self):
        """Apply stored student IDs to seat widgets."""
        logging.info(f"Applying {len(self.seating_arrangement)} seating assignments.")
        applied = 0
        for (row, col), student_id in self.seating_arrangement.items():
            if (row, col) not in self.seat_widgets:
                logging.warning(f"Seat ({row}, {col}) does not exist.")
                continue
            if student_id not in self.students:
                logging.warning(f"Student {student_id} not found.")
                continue
            self.seat_widgets[(row, col)].assign_student(self.students[student_id])
            applied += 1
        logging.info(f"Applied {applied} seating assignments.")

    def seat_clicked(self, row, col):
        """Handle seat click: select, move, or swap students."""
        seat_widget = self.seat_widgets[(row, col)]

        if self.selected_student_id:
            # Already selected a student — move/swap
            if seat_widget.student and seat_widget.student.student_id == self.selected_student_id:
                self.clear_selection()
            else:
                self.assign_student_to_seat(self.selected_student_id, row, col)
                self.clear_selection()
            return

        if seat_widget.student:
            # Select the seated student
            self.selected_student_id = seat_widget.student.student_id
            self.highlight_selected_seat(row, col)
            self.select_student_in_list(self.selected_student_id)
            status_bar = self.statusBar()
            if status_bar:
                status_bar.showMessage(f"Selected {seat_widget.student.get_full_name()} — click another seat to move.")

    def assign_student_to_seat(self, student_id, row, col):
        """Assign student to seat, swapping if occupied."""
        if student_id not in self.students:
            return

        target_id = self.seating_arrangement.get((row, col))
        current_pos = None

        # Remove from current seat
        for (r, c), sid in list(self.seating_arrangement.items()):
            if sid == student_id:
                current_pos = (r, c)
                del self.seating_arrangement[(r, c)]
                self.seat_widgets[(r, c)].assign_student(None)
                break

        # Swap if target seat is occupied
        if target_id and current_pos:
            self.seating_arrangement[current_pos] = target_id
            self.seat_widgets[current_pos].assign_student(self.students[target_id])
        elif target_id:
            del self.seating_arrangement[(row, col)]

        # Assign to new seat
        self.seating_arrangement[(row, col)] = student_id
        self.seat_widgets[(row, col)].assign_student(self.students[student_id])
        self.save_class_data()

    def highlight_selected_seat(self, row, col):
        """Highlight selected seat with orange border."""
        for seat in self.seat_widgets.values():
            if seat.student:
                seat.setStyleSheet("""
                    QLabel {
                        border: 2px solid #28a745;
                        border-radius: 5px;
                        background-color: #d4edda;
                        font-size: 9px;
                        font-weight: bold;
                        padding: 5px;
                    }
                    QLabel:hover {
                        border-color: #007acc;
                        background-color: #c3e6cb;
                    }
                """)

        selected = self.seat_widgets[(row, col)]
        selected.setStyleSheet("""
            QLabel {
                border: 3px solid #ff6b35;
                border-radius: 5px;
                background-color: #ffe5d9;
                font-size: 9px;
                font-weight: bold;
                padding: 5px;
            }
            QLabel:hover {
                border-color: #ff6b35;
                background-color: #ffd4c4;
            }
        """)

    def clear_selection(self):
        """Clear selected student and UI highlights."""
        self.selected_student_id = None
        self.highlight_all_seats()
        self.student_list.clearSelection()
        status_bar = self.statusBar()
        if status_bar:
            status_bar.showMessage("Ready")

    def highlight_all_seats(self):
        """Reset all seat styles to default."""
        for seat in self.seat_widgets.values():
            if seat.student:
                seat.setStyleSheet("""
                    QLabel {
                        border: 2px solid #28a745;
                        border-radius: 5px;
                        background-color: #d4edda;
                        font-size: 9px;
                        font-weight: bold;
                        padding: 5px;
                    }
                    QLabel:hover {
                        border-color: #007acc;
                        background-color: #c3e6cb;
                    }
                """)

    def select_student_in_list(self, student_id):
        """Highlight the student in the list when seat is clicked."""
        for i in range(self.student_list.count()):
            item = self.student_list.item(i)
            if item and item.data(Qt.UserRole) == student_id:
                self.student_list.setCurrentItem(item)
                self.student_list.scrollToItem(item)
                break

    def statusBar(self):
        """Get main window's status bar."""
        parent = self.parent()
        while parent and not hasattr(parent, 'statusBar'):
            parent = parent.parent()
        return parent.statusBar() if parent else None

    def add_student_dialog(self):
        """Open dialog to add a new student."""
        dialog = StudentDialog(parent=self)
        if dialog.exec_() == QDialog.Accepted:
            student = dialog.get_student()
            self.students[student.student_id] = student
            self.update_student_list()
            self.save_class_data()
            self.refresh_welcome_tab()

    def edit_student_dialog(self):
        """Edit selected student."""
        item = self.student_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Warning", "Please select a student to edit.")
            return
        student_id = item.data(Qt.UserRole)
        student = self.students[student_id]
        dialog = StudentDialog(student=student, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            updated = dialog.get_student()
            updated.student_id = student_id
            self.students[student_id] = updated
            self.update_student_list()
            self.update_seat_displays()
            self.save_class_data()

    def remove_student_dialog(self):
        """Remove selected student."""
        item = self.student_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Warning", "Please select a student to remove.")
            return
        student_id = item.data(Qt.UserRole)
        student = self.students[student_id]
        reply = QMessageBox.question(
            self, "Confirm",
            f"Remove {student.get_full_name()}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            # Remove from seating
            to_remove = [k for k, v in self.seating_arrangement.items() if v == student_id]
            for pos in to_remove:
                del self.seating_arrangement[pos]
                self.seat_widgets[pos].assign_student(None)
            del self.students[student_id]
            self.update_student_list()
            self.save_class_data()
            self.refresh_welcome_tab()

    def update_student_list(self):
        """Update student list sorted by full name."""
        self.student_list.clear()
        sorted_students = sorted(
            self.students.items(),
            key=lambda x: x[1].get_full_name().lower()
        )
        for i, (sid, student) in enumerate(sorted_students, 1):
            item = QListWidgetItem(f"{i}. {student.get_full_name()}")
            item.setData(Qt.UserRole, sid)
            self.student_list.addItem(item)

    def update_seat_displays(self):
        """Refresh seat displays after photo/name changes."""
        for (r, c), seat in self.seat_widgets.items():
            if (r, c) in self.seating_arrangement:
                sid = self.seating_arrangement[(r, c)]
                if sid in self.students:
                    seat.assign_student(self.students[sid])

    def browse_photo_folder(self):
        """Select folder containing student photos."""
        folder = QFileDialog.getExistingDirectory(self, "Select Photo Folder")
        if folder:
            self.photo_folder_path = folder
            self.photo_path_label.setText(f"Folder: {os.path.basename(folder)}")
            self.save_class_data()

    def auto_assign_photos(self):
        """Auto-match photos by name."""
        if not self.photo_folder_path:
            QMessageBox.warning(self, "Warning", "Please select a photo folder first.")
            return

        assigned = 0
        for student in self.students.values():
            student.photo_path = ""  # Reset
            base_names = [
                f"{student.student_id}",
                f"{student.name}_{student.surname}",
                f"{student.name} {student.surname}",
                f"{student.surname}_{student.name}",
                f"{student.surname} {student.name}",
                student.get_full_name().replace(" ", "_"),
                student.get_full_name().replace(" ", "")
            ]
            for name in base_names:
                for ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']:
                    path = os.path.join(self.photo_folder_path, name + ext)
                    if os.path.exists(path):
                        student.photo_path = path
                        assigned += 1
                        break
                if student.photo_path:
                    break

        if assigned:
            self.update_seat_displays()
            self.save_class_data()
            QMessageBox.information(self, "Success", f"Assigned photos to {assigned} students.")
        else:
            QMessageBox.information(self, "Info", "No matching photos found.")

    def rename_class(self):
        """Rename class and folder safely."""
        from PyQt5.QtWidgets import QInputDialog
        import shutil

        new_name, ok = QInputDialog.getText(self, "Rename Class", "Enter new name:", text=self.class_name)
        if not ok or not new_name.strip() or new_name == self.class_name:
            return

        new_name = new_name.strip()
        invalid_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
        if any(c in new_name for c in invalid_chars):
            QMessageBox.warning(self, "Invalid", "Name contains invalid characters.")
            return
        if new_name.startswith(' ') or new_name.endswith(' ') or new_name.endswith('.'):
            QMessageBox.warning(self, "Invalid", "Name can't start/end with space or end with period.")
            return

        main_window = self.parent()
        while main_window and not hasattr(main_window, 'tab_widget'):
            main_window = main_window.parent()
        if not main_window:
            QMessageBox.critical(self, "Error", "Main window not found.")
            return

        existing = {main_window.tab_widget.tabText(i) for i in range(main_window.tab_widget.count())}
        if new_name in existing:
            QMessageBox.warning(self, "Exists", f"Class '{new_name}' already exists.")
            return

        self.save_class_data()
        old_folder = self.get_class_folder()
        old_name = self.class_name
        self.class_name = new_name
        new_folder = self.get_class_folder()

        temp_folders = []
        try:
            if os.path.exists(old_folder) and old_folder != new_folder:
                if os.path.exists(new_folder):
                    timestamp = str(int(datetime.now().timestamp()))
                    temp_folder = new_folder + "_temp_" + timestamp
                    temp_folders.append(temp_folder)
                    shutil.move(old_folder, temp_folder)
                    shutil.rmtree(new_folder)
                    shutil.move(temp_folder, new_folder)
                    temp_folders.remove(temp_folder)
                else:
                    shutil.move(old_folder, new_folder)

            idx = main_window.tab_widget.indexOf(self)
            if idx >= 0:
                main_window.tab_widget.setTabText(idx, new_name)

            self.save_class_data()
            main_window.save_class_list()
            if hasattr(main_window, 'welcome_tab'):
                main_window.welcome_tab.refresh_recent_classes()

            QMessageBox.information(self, "Success", f"Renamed to '{new_name}'")
        except Exception as e:
            self.class_name = old_name
            QMessageBox.critical(self, "Error", f"Failed to rename: {str(e)}")
        finally:
            for temp in temp_folders:
                if os.path.exists(temp):
                    try:
                        shutil.rmtree(temp)
                    except Exception as e:
                        logging.warning(f"Failed to cleanup temp folder: {temp} — {e}")

    def get_class_folder(self):
        """Get safe folder path for class data."""
        base = os.path.join(os.getcwd(), "classes")
        os.makedirs(base, exist_ok=True)

        safe_name = self.class_name
        replacements = {
            '/': '-', '\\': '-', ':': '-', '*': '_', '?': '_',
            '"': "'", '<': '(', '>': ')', '|': '-'
        }
        for a, b in replacements.items():
            safe_name = safe_name.replace(a, b)
        safe_name = "".join(c for c in safe_name if c.isalnum() or c in " -_.()[]+=")
        safe_name = safe_name.strip()

        if not safe_name:
            safe_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        path = os.path.join(base, safe_name)
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            fallback = os.path.join(base, f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
            os.makedirs(fallback, exist_ok=True)
            path = fallback
        return path

    def get_safe_filename(self, base):
        """Generate safe filename."""
        return "".join(c for c in base if c.isalnum() or c in " -_.()[]+=").strip() or "class_data"

    def random_arrangement(self):
        """Randomly assign students to seats."""
        import random
        students = list(self.students.keys())
        if not students:
            QMessageBox.warning(self, "Empty", "No students to arrange.")
            return
        if len(students) > self.rows * self.cols:
            QMessageBox.warning(self, "Too Many", f"Too many students ({len(students)}) for {self.rows * self.cols} seats.")
            return

        self.seating_arrangement.clear()
        for seat in self.seat_widgets.values():
            seat.assign_student(None)

        seats = [(r, c) for r in range(self.rows) for c in range(self.cols)]
        random.shuffle(seats)

        for sid, (r, c) in zip(students, seats):
            self.seating_arrangement[(r, c)] = sid
            self.seat_widgets[(r, c)].assign_student(self.students[sid])

        self.save_class_data()
        self.clear_selection()
        if sb := self.statusBar():
            sb.showMessage(f"Randomly placed {len(students)} students.")

    def export_to_pdf(self):
        """Export seating plan to PDF."""
        safe_name = self.get_safe_filename(self.class_name)
        filename, _ = QFileDialog.getSaveFileName(self, "Export PDF", f"{safe_name}_plan.pdf", "PDF (*.pdf)")
        if not filename:
            return

        try:
            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(filename)
            printer.setPageSize(QPrinter.A4)
            painter = QPainter(printer)

            # --- Convert 2 cm to pixels ---
            dpi = printer.resolution()  # Usually 72 for PDF, but can vary
            margin_top_cm = 2.0
            y_position = int((margin_top_cm / 2.54) * dpi)  # Convert cm to inches, then to pixels

            # Optional: Set a left margin (e.g., 2 cm as well)
            margin_left_cm = 2.0
            x_position = int((margin_left_cm / 2.54) * dpi)

            # --- Draw text 2 cm from top ---
            painter.setFont(QFont("Arial", 16, QFont.Bold))
            painter.setPen(Qt.black)
            painter.drawText(x_position, y_position, f"Seating Plan - {self.class_name}, Size = {len(self.students)}")

            # Continue with the rest of your drawing logic...
            page_w = printer.pageRect().width() - 200
            page_h = printer.pageRect().height() - 300
            cell_size = min(page_w // self.cols, page_h // self.rows)
            start_x = (page_w - cell_size * self.cols) // 2 + 100
            start_y = y_position + 50  # Start drawing seats below the text with some padding

            # ... rest of your code (seating grid, etc.)
            def get_font_size(text, rect, max_size=12, min_size=6):
                for size in range(max_size, min_size - 1, -1):
                    font = QFont("Arial", size, QFont.Bold)
                    painter.setFont(font)
                    metrics = painter.fontMetrics()
                    br_size = metrics.boundingRect(rect, Qt.AlignCenter | Qt.TextWordWrap, text).size()
                    if br_size.width() <= rect.width() and br_size.height() <= rect.height():
                        return size
                return min_size

            for r in range(self.rows):
                for c in range(self.cols):
                    x = start_x + c * cell_size
                    y = start_y + r * cell_size
                    painter.drawRect(x, y, cell_size, cell_size)

                    if (r, c) in self.seating_arrangement:
                        sid = self.seating_arrangement[(r, c)]
                        if sid in self.students:
                            student = self.students[sid]
                            full_name = student.get_full_name()
                            photo_h = int(cell_size * 0.65)
                            name_h = cell_size - photo_h

                            if student.photo_path and os.path.exists(student.photo_path):
                                pix = QPixmap(student.photo_path)
                                if not pix.isNull():
                                    scaled = pix.scaled(
                                        cell_size - 12, photo_h - 12,
                                        Qt.KeepAspectRatio, Qt.SmoothTransformation
                                    )
                                    px = x + (cell_size - scaled.width()) // 2
                                    py = y + 6
                                    painter.drawPixmap(px, py, scaled)

                            if full_name:
                                rect = QRect(x + 5, y + photo_h + 2, cell_size - 10, name_h - 7)
                                font_size = get_font_size(full_name, rect)
                                font = QFont("Arial", font_size, QFont.Bold)
                                painter.setFont(font)
                                painter.setPen(Qt.black)
                                painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, full_name)
                    else:
                        self._draw_seat_label(painter, x, y, cell_size, f"Seat {r + 1}-{c + 1}")

            painter.end()
            QMessageBox.information(self, "Success", f"Exported to {os.path.basename(filename)}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", f"Error: {str(e)}")
            logging.error(f"PDF export failed: {e}")

    def _draw_seat_label(self, painter, x, y, cell_size, text):
        """Draw placeholder label in empty seats."""
        rect = QRect(x + 5, y + 5, cell_size - 10, cell_size - 10)
        font_size = max(6, min(14, cell_size // 8))
        while font_size >= 6:
            font = QFont("Arial", font_size)
            painter.setFont(font)
            fm = painter.fontMetrics()
            if fm.horizontalAdvance(text) <= rect.width() and fm.height() <= rect.height():
                break
            font_size -= 1
        painter.setPen(Qt.gray)
        painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, text)

    def save_class_data(self):
        """Save all class data to disk."""
        try:
            folder = self.get_class_folder()
            os.makedirs(folder, exist_ok=True)

            with open(os.path.join(folder, 'settings.json'), 'w', encoding='utf-8') as f:
                json.dump({
                    'class_name': self.class_name,
                    'rows': self.rows,
                    'cols': self.cols,
                    'photo_folder_path': self.photo_folder_path
                }, f, indent=2)

            with open(os.path.join(folder, 'students.csv'), 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['student_id', 'name', 'surname', 'preferred_name', 'photo_path'])
                writer.writeheader()
                for s in self.students.values():
                    writer.writerow(s.to_dict())

            with open(os.path.join(folder, 'seating_arrangement.csv'), 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['row', 'col', 'student_id'])
                for (r, c), sid in self.seating_arrangement.items():
                    writer.writerow([r, c, sid])
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Failed to save: {str(e)}")
            logging.error(f"Save failed: {e}")

    def save_class_with_popup(self):
        """Manually save with feedback."""
        try:
            self.save_class_data()
            QMessageBox.information(self, "Saved", f"Class '{self.class_name}' saved.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Save failed: {str(e)}")

    def load_class_data(self):
        """Load class data from disk."""
        try:
            folder = self.get_class_folder()
            logging.info(f"Loading from: {folder}")

            settings_file = os.path.join(folder, 'settings.json')
            if os.path.exists(settings_file):
                with open(settings_file, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    self.class_name = settings.get('class_name', self.class_name)
                    self.rows = settings.get('rows', DEFAULT_ROWS)
                    self.cols = settings.get('cols', DEFAULT_COLS)
                    self.photo_folder_path = settings.get('photo_folder_path', '')
                    if self.photo_folder_path:
                        self.photo_path_label.setText(f"Folder: {os.path.basename(self.photo_folder_path)}")

            students_file = os.path.join(folder, 'students.csv')
            if os.path.exists(students_file):
                with open(students_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        student = Student.from_dict(row)
                        self.students[student.student_id] = student

            seating_file = os.path.join(folder, 'seating_arrangement.csv')
            if os.path.exists(seating_file):
                with open(seating_file, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    next(reader, None)
                    for r, c, sid in reader:
                        row, col = int(r), int(c)
                        if sid in self.students:
                            self.seating_arrangement[(row, col)] = sid

            self.update_student_list()
            logging.info(f"Loaded {len(self.students)} students and {len(self.seating_arrangement)} seats.")
        except Exception as e:
            logging.error(f"Load failed: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to load class: {str(e)}")

    def refresh_welcome_tab(self):
        """Refresh the welcome tab if available."""
        try:
            main_window = self.parent()
            while main_window and not hasattr(main_window, 'welcome_tab'):
                main_window = main_window.parent()
            if main_window and hasattr(main_window, 'welcome_tab'):
                main_window.welcome_tab.refresh_recent_classes()
        except Exception as e:
            logging.error(f"Failed to refresh welcome tab: {e}")

    def eventFilter(self, obj, event):
        """Clear selection when clicking outside seat widgets."""
        if obj == self and event.type() == QEvent.MouseButtonPress:
            if event.button() == Qt.LeftButton and self.selected_student_id:
                clicked = self.childAt(event.pos())
                while clicked:
                    if isinstance(clicked, SeatWidget) or clicked in self.seat_widgets.values():
                        return super().eventFilter(obj, event)
                    clicked = clicked.parent()
                self.clear_selection()
                return True
        return super().eventFilter(obj, event)
