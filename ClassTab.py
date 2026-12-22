import logging
import os
from PyQt5.QtCore import Qt, QRect, QEvent, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap, QFont, QPainter, QPen
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (
    QAbstractItemView, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton,
    QLabel, QSpinBox, QDialog, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QScrollArea, QGroupBox,
    QSizePolicy, QSplitter, QFrame, QInputDialog, QLineEdit
)
import class_storage
from class_storage import MAX_GRID_SIZE, MIN_GRID_SIZE
from SeatWidget import SeatWidget, drag_student, set_fitting_font
from StudentDialog import StudentDialog


class GridSizeBox(QSpinBox):
    """A number box for the grid size, which must not change by accident."""

    def __init__(self):
        super().__init__()
        self.setRange(MIN_GRID_SIZE, MAX_GRID_SIZE)
        self.setKeyboardTracking(False)  # typing "10" counts when it is finished, not already at the "1"

    def wheelEvent(self, event):
        event.ignore()


class StudentList(QListWidget):
    """The students of the class. They can be dragged from here onto a seat."""
    drag_ended = pyqtSignal()
    key_pressed = pyqtSignal()  # the key may have moved the highlight

    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.DragOnly)

    def startDrag(self, supported_actions):
        # Replaces Qt's own drag, which would delete the student's line after the drop.
        item = self.currentItem()
        if item:
            drag_student(self, item.data(Qt.UserRole))
            self.drag_ended.emit()

    def keyPressEvent(self, event):
        super().keyPressEvent(event)
        self.key_pressed.emit()


class ClassTab(QWidget):
    """
    A tab widget representing a class with student management,
    seating grid, and photo integration.
    """

    def __init__(self, folder, parent=None):
        """Open the class saved in this folder. Raises an exception if it cannot be read completely."""
        super().__init__(parent)
        logging.info(f"Opening class: {folder}")
        self.known_files = class_storage.read_files(folder)  # as this tab last read or wrote them
        data = class_storage.load(folder)
        self.saved_contents = class_storage.file_contents(data)  # differs from the current one after a change here
        self.files_kept = False  # did the last save leave the files as another program had changed them?
        self.reload_timer = QTimer(self)
        self.reload_timer.setSingleShot(True)
        self.reload_timer.timeout.connect(self.reload)
        self.folder = folder  # identifies the class, unlike its name
        self.class_name = data.class_name
        self.rows = data.rows
        self.cols = data.cols
        self.students = data.students  # {student_id: Student}
        self.seating_arrangement = data.seating_arrangement  # {(row, col): student_id}
        self.ignored_seats = data.ignored_seats  # texts for the seats that could not be read
        self.photo_folder_path = data.photo_folder_path
        self.aisle_after_cols = data.aisle_after_cols   # e.g. [1, 3] -> aisle after col 1 and col 3
        self.aisle_after_rows = data.aisle_after_rows   # e.g. [2]    -> aisle after row 2
        self.aisle_col_width = 18    # pixels wide for path separator
        self.aisle_row_height = 18   # pixels tall for path separator
        self.student_list = StudentList()
        self.rows_spinbox = GridSizeBox()
        self.cols_spinbox = GridSizeBox()
        self.photo_path_label = QLabel(
            f"Folder: {self.photo_folder_path}" if self.photo_folder_path else "No folder selected")
        self.scroll_area = QScrollArea()
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout(self.grid_widget)
        self.seat_widgets = {}
        self.selected_student_id = None

        self.installEventFilter(self)
        self.setup_ui()
        self.update_student_list()
        self.rebuild_grid()
        logging.info(f"Opened class '{self.class_name}': {len(self.students)} students, "
                     f"{len(self.seating_arrangement)} of them seated.")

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

        self.rows_spinbox.setValue(self.rows)
        self.rows_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.rows_spinbox)

        grid_layout.addWidget(QLabel("Columns:"))

        self.cols_spinbox.setValue(self.cols)
        self.cols_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.cols_spinbox)
        controls_layout.addWidget(grid_group)

        # Photo Settings
        photo_group = QGroupBox("Photo Settings")
        photo_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        photo_group.setMaximumHeight(80)
        photo_layout = QHBoxLayout(photo_group)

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
        aisle_btn = QPushButton("Aisle Settings")
        aisle_btn.clicked.connect(self.open_aisle_settings)
        actions_layout.addWidget(aisle_btn)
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
        remove_from_seating_btn = QPushButton("Remove from Seating Plan")
        remove_from_seating_btn.clicked.connect(self.remove_from_seating)
        btn_layout.addWidget(remove_from_seating_btn)
        left_layout.addLayout(btn_layout)

        self.student_list.itemClicked.connect(self.on_student_list_clicked)
        self.student_list.key_pressed.connect(self.select_highlighted_student)
        # A drag moves the highlight in the list, so whoever was selected before must not stay selected.
        self.student_list.drag_ended.connect(self.clear_selection)
        left_layout.addWidget(self.student_list)
        main_splitter.addWidget(left_widget)

        # Right: Seating Grid
        self.grid_layout.setSpacing(2)
        self.scroll_area.setWidget(self.grid_widget)
        self.scroll_area.setWidgetResizable(True)
        main_splitter.addWidget(self.scroll_area)
        main_splitter.setSizes([300, 700])

        layout.addWidget(main_splitter)

    def remove_from_seating(self):
        """Remove selected student from seating plan without removing from class."""
        student_id = self.student_id_in_list()
        if not student_id:
            QMessageBox.warning(self, "Warning", "Please select a student to remove from seating.")
            return
        seat = self.find_seat(student_id)
        if not seat:
            QMessageBox.information(self, "Info", "This student is not currently seated.")
            return

        if self.remove_student_from_seat(*seat):
            QMessageBox.information(self, "Success",
                                    f"Removed {self.students[student_id].get_full_name()} from seating.")

    def remove_student_from_seat(self, row, col):
        """Empty this seat. The student stays in the class. Returns True if that is saved."""
        student_id = self.seating_arrangement.pop((row, col), None)
        if student_id is None:
            return False
        self.seat_widgets[(row, col)].assign_student(None)
        saved = self.save_class_data()
        self.clear_selection()
        if saved:
            self.show_status(f"Removed {self.students[student_id].get_full_name()} from seat {row + 1}-{col + 1}.")
        return saved

    def find_seat(self, student_id):
        """(row, col) of this student, or None without a seat."""
        return next((seat for seat, sid in self.seating_arrangement.items() if sid == student_id), None)

    def on_grid_changed(self):
        """A grid size box has a new value: resize the grid, but never unseat anyone without asking."""
        rows, cols = self.rows_spinbox.value(), self.cols_spinbox.value()
        outside = [(r, c) for r, c in self.seating_arrangement if r >= rows or c >= cols]
        if outside:
            names = [self.students[self.seating_arrangement[seat]].get_full_name() for seat in outside]
            shown = "\n".join(f"• {name}" for name in names[:10])
            more = f"\n... and {len(names) - 10} more" if len(names) > 10 else ""
            reply = QMessageBox.question(
                self, "Make Grid Smaller",
                f"In a grid of {rows} rows × {cols} columns these students lose their seat:\n\n{shown}{more}\n\n"
                "They stay in the class. Make the grid smaller?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                self.show_grid_size()
                return
            for seat in outside:
                del self.seating_arrangement[seat]

        logging.info(f"Updating grid: {self.rows}x{self.cols} → {rows}x{cols}")
        self.rows, self.cols = rows, cols
        self.rebuild_grid()
        self.save_class_data()

    def show_grid_size(self):
        """Show the current grid size in the boxes again, without triggering a change."""
        for box, value in ((self.rows_spinbox, self.rows), (self.cols_spinbox, self.cols)):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)

    def rebuild_grid(self):
        """Create all seats and aisles anew and seat the students again."""
        self.create_grid()
        self.apply_seating_arrangement()
        self.clear_selection()

    def _make_aisle_widget(self, orientation='col'):
        """Create a thin coloured separator widget representing a walking path."""
        sep = QFrame(self.grid_widget)
        if orientation == 'col':
            sep.setFrameShape(QFrame.VLine)
            sep.setMinimumWidth(self.aisle_col_width)
            sep.setMaximumWidth(self.aisle_col_width)
            sep.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        else:
            sep.setFrameShape(QFrame.HLine)
            sep.setMinimumHeight(self.aisle_row_height)
            sep.setMaximumHeight(self.aisle_row_height)
            sep.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        sep.setStyleSheet("""
            QFrame {
                background-color: #e8f4fd;
                border: 1px dashed #90caf9;
                border-radius: 2px;
            }
        """)
        return sep

    def visible_aisles(self):
        """The aisles between two seats of the grid: (after these columns, after these rows).

        When the grid shrinks, the others stay in the lists, so they are back if it grows again.
        "Apply" in the aisle settings removes them: from then on only the aisles shown there exist.
        """
        return ([c for c in self.aisle_after_cols if c < self.cols - 1],
                [r for r in self.aisle_after_rows if r < self.rows - 1])

    def _col_to_grid_col(self, col):
        """Map a logical seat column to its physical grid column (accounting for aisle columns)."""
        offset = sum(1 for ac in self.aisle_after_cols if ac < col)
        return col + offset

    def _row_to_grid_row(self, row):
        """Map a logical seat row to its physical grid row (accounting for aisle rows)."""
        offset = sum(1 for ar in self.aisle_after_rows if ar < row)
        return row + offset

    def create_grid(self):
        """Destroy old grid and create new seat widgets, inserting aisle separators."""
        logging.info(f"Creating {self.rows}x{self.cols} grid.")
        # Clear old widgets (seats and aisles). Qt deletes them later, so hide them now.
        self.seat_widgets.clear()
        while self.grid_layout.count():
            widget = self.grid_layout.takeAt(0).widget()
            if widget:
                widget.hide()
                widget.deleteLater()

        aisle_cols, aisle_rows = self.visible_aisles()

        # Insert aisle column separators
        for ac in aisle_cols:
            phys_col = self._col_to_grid_col(ac + 1) - 1
            for row in range(self.rows):
                phys_row = self._row_to_grid_row(row)
                aisle_w = self._make_aisle_widget('col')
                self.grid_layout.addWidget(aisle_w, phys_row, phys_col)

        # Insert aisle row separators
        for ar in aisle_rows:
            phys_row = self._row_to_grid_row(ar + 1) - 1
            for col in range(self.cols):
                phys_col = self._col_to_grid_col(col)
                aisle_w = self._make_aisle_widget('row')
                self.grid_layout.addWidget(aisle_w, phys_row, phys_col)

        # Create seat widgets at their physical positions
        for row in range(self.rows):
            for col in range(self.cols):
                seat = SeatWidget(row, col, self.grid_widget)
                seat.seat_clicked.connect(self.seat_clicked)
                seat.student_dropped.connect(self.drop_student)
                seat.remove_requested.connect(self.remove_student_from_seat)
                phys_row = self._row_to_grid_row(row)
                phys_col = self._col_to_grid_col(col)
                self.grid_layout.addWidget(seat, phys_row, phys_col)
                self.seat_widgets[(row, col)] = seat
                logging.info(f"Created seat at ({row}, {col}) -> grid ({phys_row}, {phys_col})")

    def open_aisle_settings(self):
        """Open a dialog to configure aisle positions."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Aisle / Path Settings")
        dialog.setMinimumWidth(420)
        layout = QVBoxLayout(dialog)

        info = QLabel(
            "Enter the columns after which to insert a vertical aisle. The first column is 1.\n"
            "E.g. for pairs-of-2 in 6 columns: enter  2, 4\n"
            "For groups-of-4 with one central aisle: enter  4\n\n"
            "Enter the rows after which to insert a horizontal aisle in the same way.\n"
            "Separate multiple values with commas."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        aisle_cols, aisle_rows = self.visible_aisles()

        def add_field(direction, unit, aisles, count, example):
            """An input for aisles, shown counted from 1. It is disabled if there is only one column or row."""
            if count > 1:
                text = f"{direction} aisles after {unit}(s)  [1 – {count - 1}]:"
            else:
                text = f"{direction} aisles need at least two {unit}s."
            layout.addWidget(QLabel(text))
            edit = QLineEdit(", ".join(str(n + 1) for n in aisles))
            edit.setPlaceholderText(f"e.g.  {example}")
            edit.setEnabled(count > 1)
            layout.addWidget(edit)
            return edit

        col_edit = add_field("Vertical", "column", aisle_cols, self.cols, "2, 4")
        row_edit = add_field("Horizontal", "row", aisle_rows, self.rows, "3")

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("Apply")
        cancel_btn = QPushButton("Cancel")
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

        cancel_btn.clicked.connect(dialog.reject)

        def apply():
            def parse_aisles(text, max_val):
                """Numbers from 1 to max_val as a sorted list counted from 0, or None after a warning."""
                aisles = []
                for part in text.split(','):
                    part = part.strip()
                    if part == '':
                        continue
                    try:
                        v = int(part)
                        if 1 <= v <= max_val:
                            aisles.append(v - 1)
                        else:
                            raise ValueError
                    except ValueError:
                        QMessageBox.warning(dialog, "Invalid", f"'{part}' is not a number from 1 to {max_val}.")
                        return None
                return sorted(set(aisles))

            new_cols = parse_aisles(col_edit.text(), self.cols - 1)
            if new_cols is None:
                return
            new_rows = parse_aisles(row_edit.text(), self.rows - 1)
            if new_rows is None:
                return

            self.aisle_after_cols = new_cols
            self.aisle_after_rows = new_rows
            self.rebuild_grid()
            self.save_class_data()
            dialog.accept()

        ok_btn.clicked.connect(apply)
        dialog.exec_()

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

        # Highlight the student's current seat if they're seated
        current_seat = self.find_seat(student_id)
        self.highlight_seat(current_seat)
        if current_seat:
            message = f"Selected {student.get_full_name()} (at seat {current_seat[0] + 1}-{current_seat[1] + 1}) — click a seat to move them"
        else:
            message = f"Selected {student.get_full_name()} (not seated) — click a seat to place them"

        # Highlight in list
        self.student_list.setCurrentItem(item)

        self.show_status(message)

    def select_highlighted_student(self):
        """After a key such as an arrow in the student list: select whoever is highlighted now."""
        highlighted_id = self.student_id_in_list()
        if highlighted_id == self.selected_student_id:
            return
        if highlighted_id is None:
            self.clear_selection()
        else:
            self.on_student_list_clicked(self.student_list.selectedItems()[0])

    def apply_seating_arrangement(self):
        """Show the seated students in their seats. Also needed after a change of names or photos."""
        for seat, student_id in self.seating_arrangement.items():
            self.seat_widgets[seat].assign_student(self.students[student_id])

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
            self.highlight_seat((row, col))
            self.select_student_in_list(self.selected_student_id)
            self.show_status(f"Selected {seat_widget.student.get_full_name()} — click another seat to move.")

    def drop_student(self, student_id, row, col):
        """A student was dragged onto this seat."""
        self.assign_student_to_seat(student_id, row, col)
        self.clear_selection()

    def assign_student_to_seat(self, student_id, row, col):
        """Assign student to seat, swapping if occupied."""
        target_id = self.seating_arrangement.get((row, col))
        if student_id not in self.students or target_id == student_id:
            return

        # Remove from current seat
        current_pos = self.find_seat(student_id)
        if current_pos:
            del self.seating_arrangement[current_pos]
            self.seat_widgets[current_pos].assign_student(None)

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

    def highlight_seat(self, position=None):
        """Highlight the seat at this (row, col) and no other one."""
        for pos, seat in self.seat_widgets.items():
            seat.set_selected(pos == position)

    def clear_selection(self):
        """Clear selected student and UI highlights."""
        self.selected_student_id = None
        self.highlight_seat(None)
        self.student_list.clearSelection()
        self.show_status("Ready")

    def select_student_in_list(self, student_id):
        """Highlight the student in the list when seat is clicked."""
        for i in range(self.student_list.count()):
            item = self.student_list.item(i)
            if item and item.data(Qt.UserRole) == student_id:
                self.student_list.setCurrentItem(item)
                self.student_list.scrollToItem(item)
                break

    def student_id_in_list(self):
        """ID of the student highlighted in the list, or None.

        Not currentItem(): that can be a student who is not highlighted, so the user would not see it.
        """
        items = self.student_list.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def tab_title(self):
        """The class name for the title of the tab, where a single & would underline the next letter."""
        return self.class_name.replace("&", "&&")

    def main_window(self):
        """The main window, or None while this tab is not in one."""
        window = self.window()
        return window if hasattr(window, 'tab_widget') else None

    def show_status(self, message):
        """Show a message in the status bar of the main window."""
        main_window = self.main_window()
        if main_window:
            main_window.statusBar().showMessage(message)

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
        student_id = self.student_id_in_list()
        if not student_id:
            QMessageBox.warning(self, "Warning", "Please select a student to edit.")
            return
        student = self.students[student_id]
        dialog = StudentDialog(student=student, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            updated = dialog.get_student()
            updated.student_id = student_id
            self.students[student_id] = updated
            self.update_student_list()
            self.apply_seating_arrangement()
            self.save_class_data()

    def remove_student_dialog(self):
        """Remove selected student."""
        student_id = self.student_id_in_list()
        if not student_id:
            QMessageBox.warning(self, "Warning", "Please select a student to remove.")
            return
        student = self.students[student_id]
        reply = QMessageBox.question(
            self, "Confirm",
            f"Remove {student.get_full_name()}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            # Remove from seating
            seat = self.find_seat(student_id)
            if seat:
                del self.seating_arrangement[seat]
                self.seat_widgets[seat].assign_student(None)
            del self.students[student_id]
            self.update_student_list()
            self.save_class_data()
            self.refresh_welcome_tab()

    def update_student_list(self):
        """Update student list sorted by full name. Nobody is selected afterwards."""
        self.student_list.clear()
        sorted_students = sorted(
            self.students.items(),
            key=lambda x: x[1].get_full_name().lower()
        )
        for i, (sid, student) in enumerate(sorted_students, 1):
            item = QListWidgetItem(f"{i}. {student.get_full_name()}")
            item.setData(Qt.UserRole, sid)
            self.student_list.addItem(item)
        self.clear_selection()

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
            base_names = [
                f"{student.student_id}",
                f"{student.name}_{student.surname}",
                f"{student.name} {student.surname}",
                f"{student.surname}_{student.name}",
                f"{student.surname} {student.name}",
                student.get_full_name().replace(" ", "_"),
                student.get_full_name().replace(" ", "")
            ]
            for path in (os.path.join(self.photo_folder_path, name + ext)
                         for name in base_names for ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']):
                if os.path.exists(path):
                    student.photo_path = path
                    assigned += 1
                    break

        if assigned:
            self.apply_seating_arrangement()
            if not self.save_class_data():
                return
            message = f"Assigned photos to {assigned} students."
            if assigned < len(self.students):
                message += f"\n\nNo matching photo for the other {len(self.students) - assigned}. Nothing changed for them."
            QMessageBox.information(self, "Success", message)
        else:
            QMessageBox.information(self, "Info", "No matching photos found.")

    def rename_class(self):
        """Rename the class, and its folder too if possible."""
        new_name, ok = QInputDialog.getText(self, "Rename Class", "Enter new name:", text=self.class_name)
        new_name = new_name.strip()
        if not ok or not new_name or new_name == self.class_name:
            return
        problem = class_storage.name_problem(new_name, own_folder=self.folder)
        if problem:
            QMessageBox.warning(self, "Invalid Class Name", problem)
            return

        old_name, self.class_name = self.class_name, new_name
        if not self.save_class_data():
            self.class_name = old_name
            return
        self.folder = class_storage.rename_folder(self.folder, new_name)

        main_window = self.main_window()
        if main_window:
            main_window.tab_widget.setTabText(main_window.tab_widget.indexOf(self), self.tab_title())
        self.refresh_welcome_tab()
        QMessageBox.information(self, "Success", f"Renamed to '{new_name}'")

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
        if self.seating_arrangement:
            reply = QMessageBox.question(
                self, "Random Arrangement",
                f"This replaces the current seating plan ({len(self.seating_arrangement)} students are seated). "
                "It cannot be undone.\n\nContinue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply != QMessageBox.Yes:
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
        self.show_status(f"Randomly placed {len(students)} students.")

    def export_to_pdf(self):
        """Export seating plan to PDF."""
        safe_name = self.get_safe_filename(self.class_name)
        filename, _ = QFileDialog.getSaveFileName(self, "Export PDF", f"{safe_name}_seating_plan.pdf", "PDF (*.pdf)")
        if not filename:
            return

        try:
            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(filename)
            printer.setPageSize(QPrinter.A4)
            painter = QPainter()
            if not painter.begin(printer):
                raise OSError("The file cannot be written. Is it open in another program?")
            try:
                self.draw_plan(painter, printer)
            finally:
                painter.end()
        except Exception as e:
            logging.error(f"PDF export failed: {e}")
            QMessageBox.critical(self, "Export Failed", f"Error: {str(e)}")
            return
        QMessageBox.information(self, "Success", f"Exported to {os.path.basename(filename)}")

    def draw_plan(self, painter, printer):
        """Draw the seating plan on one page. All sizes are in dots of the printer, about 47 per mm."""
        mm = printer.resolution() / 25.4
        page_w = printer.pageRect().width() - round(2 * mm)
        page_h = printer.pageRect().height() - round(2 * mm)

        # Title, 2 cm from the top and from the left
        title_y = round(20 * mm)
        title_w = page_w - round(20 * mm)
        title_start, title_end = "Seating Plan - ", f", Size = {len(self.students)}"
        for size in range(16, 7, -1):
            painter.setFont(QFont("Arial", size, QFont.Bold))
            metrics = painter.fontMetrics()
            name_w = title_w - metrics.horizontalAdvance(title_start + title_end) - round(mm)
            if metrics.horizontalAdvance(self.class_name) <= name_w:
                break
        painter.setPen(Qt.black)
        # Only a name too long for the smallest font is shortened, with three dots at its end.
        painter.drawText(round(20 * mm), title_y,
                         title_start + metrics.elidedText(self.class_name, Qt.ElideRight, name_w) + title_end)

        # Square seats, as large as the rest of the page allows. An aisle is a fifth of a seat wide.
        aisle_cols, aisle_rows = self.visible_aisles()
        start_y = title_y + round(3 * mm)
        cell_size = int(min(page_w / (self.cols + len(aisle_cols) / 5),
                            (page_h - start_y) / (self.rows + len(aisle_rows) / 5)))
        aisle = cell_size // 5
        start_x = round(mm) + (page_w - cell_size * self.cols - aisle * len(aisle_cols)) // 2

        def seat_x(col):
            """X position of seat column in PDF, accounting for aisles."""
            return start_x + col * cell_size + aisle * sum(ac < col for ac in aisle_cols)

        def seat_y(row):
            """Y position of seat row in PDF, accounting for aisles."""
            return start_y + row * cell_size + aisle * sum(ar < row for ar in aisle_rows)

        frame = QPen(Qt.black, 0.2 * mm)  # the normal pen is one dot wide, which is hardly visible

        for r in range(self.rows):
            for c in range(self.cols):
                x = seat_x(c)
                y = seat_y(r)
                painter.setPen(frame)
                painter.drawRect(x, y, cell_size, cell_size)

                if (r, c) not in self.seating_arrangement:
                    self._draw_seat_label(painter, x, y, cell_size, f"Seat {r + 1}-{c + 1}")
                    continue

                student = self.students[self.seating_arrangement[(r, c)]]
                full_name = student.get_full_name()
                photo = QPixmap(student.photo_path) if student.photo_path else QPixmap()
                full_name, name_area, name_flags = self._place_for_name(
                    painter, full_name, x, y, cell_size, not photo.isNull())

                if not photo.isNull():
                    scaled = photo.scaled(
                        cell_size - 12, name_area.top() - y - 14,
                        Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                    painter.drawPixmap(x + (cell_size - scaled.width()) // 2, y + 6, scaled)

                painter.drawText(name_area, name_flags, full_name)

    def _place_for_name(self, painter, name, x, y, cell_size, has_photo):
        """Set the font for a name in the PDF. Returns (the name, its rectangle, flags for drawText)."""
        def lower_part(share):
            top = round(cell_size * (1 - share)) + 2
            return QRect(x + 5, y + top, cell_size - 10, cell_size - top - 5)

        # A long name in a small seat gets more room, then a tiny font, and at last line breaks inside words.
        normal, large = lower_part(0.35), lower_part(0.55 if has_photo else 1)
        words = Qt.AlignCenter | Qt.TextWordWrap
        for area, sizes, flags in ((normal, range(12, 5, -1), words),
                                   (large, range(12, 5, -1), words),
                                   (large, (5, 4), words),
                                   (large, (4,), words | Qt.TextWrapAnywhere)):
            fonts = [QFont("Arial", size, QFont.Bold) for size in sizes]
            if set_fitting_font(painter, name, area, fonts, flags):
                return name, area, flags
        # Only a very long name in a tiny seat gets here. Three dots show that something is missing.
        length = len(name)
        while length > 1 and not set_fitting_font(painter, name[:length] + "...", area, fonts, flags):
            length -= 1
        return name[:length] + "...", area, flags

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
        """Save the class. Returns False if the changes made here are not saved; the user knows it then.

        Files that another program changed meanwhile are never replaced without asking.
        """
        self.files_kept = False
        try:
            data = class_storage.ClassData(
                class_name=self.class_name,
                rows=self.rows,
                cols=self.cols,
                photo_folder_path=self.photo_folder_path,
                aisle_after_cols=self.aisle_after_cols,
                aisle_after_rows=self.aisle_after_rows,
                students=self.students,
                seating_arrangement=self.seating_arrangement,
            )
            contents = class_storage.file_contents(data)
            if class_storage.read_files(self.folder) != self.known_files:
                nothing_new_here = contents == self.saved_contents
                if not self.may_replace_changed_files(nothing_new_here):
                    self.files_kept = True
                    return nothing_new_here
            class_storage.save(self.folder, data, self.known_files)
            self.saved_contents = contents
            return True
        except Exception as e:
            logging.error(f"Save failed: {e}", exc_info=True)
            QMessageBox.critical(self, "Save Error", f"Class '{self.class_name}' could not be saved:\n\n{e}")
            return False

    def may_replace_changed_files(self, nothing_new_here):
        """Another program, such as Excel, changed the files of this class. May they be replaced?

        If not, the class is loaded again as soon as possible, so that this tab shows what is in the files.
        """
        logging.warning(f"The files in {self.folder} were changed by another program.")
        try:
            class_storage.load(self.folder)
            files = class_storage.read_files(self.folder)
            missing = [name for name in files if files[name] is None and self.known_files[name] is not None]
            if missing:  # without any files, load() takes the folder for a new, empty class
                raise class_storage.ClassFileError(f"Missing in its folder: {', '.join(missing)}")
        except Exception as e:
            question = (f"The files of class '{self.class_name}' were changed by another program, and now they cannot "
                        f"be read:\n\n{e}\n\nReplace them with the class as it is shown here? "
                        "If you choose No, the files stay as they are, and changes made here since the last "
                        "successful save are not saved.")
            readable = False
        else:
            if nothing_new_here:
                self.reload_timer.start(0)
                return False
            question = (f"The files of class '{self.class_name}' were changed by another program, for example Excel.\n\n"
                        "Replace them with the class as it is shown here? The changes made there are lost then.\n\n"
                        "If you choose No, the files stay as they are, and changes made here since the last "
                        "successful save are lost.")
            readable = True
        reply = QMessageBox.question(self, "Files Changed", question,
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            return True
        if readable:
            self.reload_timer.start(0)
        return False

    def reload(self):
        """Replace this tab by a new one that shows what is in the files now."""
        if QThread.currentThread().loopLevel() > 1:  # a dialog is open, and its code still needs this tab
            self.reload_timer.start(100)
            return
        main_window = self.main_window()
        if main_window:
            main_window.reload_class(self)

    def save_class_with_popup(self):
        """Manually save with feedback."""
        if self.save_class_data() and not self.files_kept:
            QMessageBox.information(self, "Saved", f"Class '{self.class_name}' saved.")

    def refresh_welcome_tab(self):
        """Refresh the welcome tab if available."""
        main_window = self.main_window()
        if main_window:
            main_window.welcome_tab.refresh_recent_classes()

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