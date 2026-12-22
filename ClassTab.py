import logging
import math
import os
from PyQt5.QtCore import Qt, QRect, QEvent, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap, QFont, QPainter, QPen
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (
    QAbstractItemView, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QDialog, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QScrollArea, QGroupBox,
    QSizePolicy, QSplitter, QInputDialog
)
import class_storage
import room
from PdfDialog import LARGEST_SEATS, ORIENTATIONS, PAPERS, PdfDialog
from RoomEditor import RoomEditor
from SeatWidget import HEIGHT, STEP_HEIGHT, STEP_WIDTH, WIDTH, SeatWidget, drag_student, set_fitting_font
from StudentDialog import StudentDialog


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
        self.room_size = data.room_size  # None if the user has not chosen it
        self.desks = data.desks  # [(row, col)], sorted; room.py explains the numbers
        self.desk_angles = data.angles  # {desk: angle} of the desks that do not stand straight
        self.students = data.students  # {student_id: Student}
        self.seating_arrangement = data.seating_arrangement  # {desk: student_id}
        self.ignored_seats = data.ignored_seats  # texts for the seats that could not be read
        self.photo_folder_path = data.photo_folder_path
        self.student_list = StudentList()
        self.photo_path_label = QLabel(
            f"Folder: {self.photo_folder_path}" if self.photo_folder_path else "No folder selected")
        self.scroll_area = QScrollArea()
        self.room_widget = QWidget()  # exactly as large as the room
        self.seat_widgets = {}  # {desk: SeatWidget}
        self.selected_student_id = None
        self.pdf_page = (LARGEST_SEATS, "A4")  # chosen last; not saved

        self.installEventFilter(self)
        self.setup_ui()
        self.update_student_list()
        self.rebuild_room()
        logging.info(f"Opened class '{self.class_name}': {len(self.students)} students, "
                     f"{len(self.seating_arrangement)} of them seated.")

    def setup_ui(self):
        """Initialize the UI layout and widgets."""
        layout = QVBoxLayout(self)

        # Top Controls
        controls_layout = QHBoxLayout()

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
        room_btn = QPushButton("Edit Room")
        room_btn.clicked.connect(self.edit_room)
        actions_layout.addWidget(room_btn)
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

        # Right: the room, in the middle of the space there is
        floor = QWidget()
        QVBoxLayout(floor).addWidget(self.room_widget, 0, Qt.AlignCenter)
        self.scroll_area.setWidget(floor)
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
            self.show_status(f"Removed {self.students[student_id].get_full_name()} from seat {self.seat_widgets[(row, col)].number}.")
        return saved

    def find_seat(self, student_id):
        """The desk (row, col) of this student, or None without a seat."""
        return next((seat for seat, sid in self.seating_arrangement.items() if sid == student_id), None)

    def edit_room(self):
        """Let the user move, rotate, add and remove desks."""
        names = {student_id: student.get_full_name() for student_id, student in self.students.items()}
        editor = RoomEditor(self.room_size, self.desks, self.desk_angles, self.seating_arrangement, names, self.folder,
                            self)
        changed = editor.exec_() == QDialog.Accepted and editor.is_changed()
        new_room = editor.get_room()
        editor.deleteLater()
        if not changed:
            return
        self.room_size, self.desks, self.desk_angles, self.seating_arrangement = new_room
        self.rebuild_room()
        if self.save_class_data():
            self.show_status(f"The room has {len(self.desks)} desks now.")

    def rebuild_room(self):
        """Create all seats anew and seat the students again."""
        logging.info(f"Creating {len(self.desks)} seats.")
        for seat in self.seat_widgets.values():
            seat.hide()  # Qt deletes them later
            seat.deleteLater()
        self.seat_widgets = {}
        # Only the part of the room with desks in it, so that nobody has to scroll past an empty floor.
        top, left, _, _ = room.box(self.desks, self.desk_angles)
        for number, (row, col) in enumerate(self.desks, 1):
            seat = SeatWidget(row, col, number, self.room_widget, self.desk_angles.get((row, col), 0))
            seat.seat_clicked.connect(self.seat_clicked)
            seat.student_dropped.connect(self.drop_student)
            seat.remove_requested.connect(self.remove_student_from_seat)
            # A seat at an angle is a larger widget with the same middle.
            seat.move(round((col - left) * STEP_WIDTH + (WIDTH - seat.width()) / 2),
                      round((row - top) * STEP_HEIGHT + (HEIGHT - seat.height()) / 2))
            seat.show()  # needed for new seats in a room that is already visible
            self.seat_widgets[(row, col)] = seat
        depth, width = room.size(self.desks, self.desk_angles)
        self.room_widget.setFixedSize(math.ceil(width * STEP_WIDTH), math.ceil(depth * STEP_HEIGHT))
        self.apply_seating_arrangement()
        self.clear_selection()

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
            message = f"Selected {student.get_full_name()} (at seat {self.seat_widgets[current_seat].number}) — click a seat to move them"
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
        if len(students) > len(self.desks):
            QMessageBox.warning(self, "Too Many", f"Too many students ({len(students)}) for {len(self.desks)} seats.")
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

        desks = random.sample(self.desks, len(students))
        for sid, desk in zip(students, desks):
            self.seating_arrangement[desk] = sid
            self.seat_widgets[desk].assign_student(self.students[sid])

        self.save_class_data()
        self.clear_selection()
        self.show_status(f"Randomly placed {len(students)} students.")

    def export_to_pdf(self):
        """Export seating plan to PDF."""
        dialog = PdfDialog(*self.pdf_page, self)
        accepted = dialog.exec_() == QDialog.Accepted
        page = dialog.get_page()
        dialog.deleteLater()
        if not accepted:
            return
        self.pdf_page = page
        safe_name = self.get_safe_filename(self.class_name)
        filename, _ = QFileDialog.getSaveFileName(self, "Export PDF", f"{safe_name}_seating_plan.pdf", "PDF (*.pdf)")
        if not filename:
            return

        try:
            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(filename)
            orientation, paper = page
            printer.setPageSize(PAPERS[paper])

            def seat_size_on_page(choice):
                printer.setOrientation(choice)
                return self.pdf_seat_size(printer)
            printer.setOrientation(max(ORIENTATIONS[orientation], key=seat_size_on_page))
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

    def pdf_seat_size(self, printer):
        """How large the square seats can be on the page of this printer, in its dots."""
        mm = printer.resolution() / 25.4
        page_w = printer.pageRect().width() - round(2 * mm)
        page_h = printer.pageRect().height() - round(2 * mm)
        depth, width = room.size(self.desks, self.desk_angles)
        start_y = round(20 * mm) + round(3 * mm)  # below the title
        return int(min(page_w * room.DESK / width, (page_h - start_y) * room.DESK / depth))

    def draw_plan(self, painter, printer):
        """Draw the seating plan on one page. All sizes are in dots of the printer, about 47 per mm."""
        mm = printer.resolution() / 25.4
        page_w = printer.pageRect().width() - round(2 * mm)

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

        # Square seats, as large as the rest of the page allows
        start_y = title_y + round(3 * mm)
        _, width = room.size(self.desks, self.desk_angles)
        cell_size = self.pdf_seat_size(printer)
        start_x = round(mm) + int(page_w - cell_size * width / room.DESK) // 2
        top, left, _, _ = room.box(self.desks, self.desk_angles)

        frame = QPen(Qt.black, 0.2 * mm)  # the normal pen is one dot wide, which is hardly visible

        for number, desk in enumerate(self.desks, 1):
            x = start_x + int((desk[1] - left) * cell_size / room.DESK)
            y = start_y + int((desk[0] - top) * cell_size / room.DESK)
            painter.setPen(frame)
            angle = self.desk_angles.get(desk, 0)
            if angle:
                painter.save()
                painter.translate(x + cell_size / 2, y + cell_size / 2)
                painter.rotate(angle)
                painter.drawRect(-cell_size // 2, -cell_size // 2, cell_size, cell_size)
                painter.restore()
            else:
                painter.drawRect(x, y, cell_size, cell_size)

            # Names and photos stay upright. At an angle, they get the upright square that fits into the desk.
            inner_size = int(cell_size / room.spread(angle) * 0.96) if angle else cell_size
            x, y = x + (cell_size - inner_size) // 2, y + (cell_size - inner_size) // 2

            if desk not in self.seating_arrangement:
                self._draw_seat_label(painter, x, y, inner_size, number)
                continue

            student = self.students[self.seating_arrangement[desk]]
            full_name = student.get_full_name()
            photo = QPixmap(student.photo_path) if student.photo_path else QPixmap()
            full_name, name_area, name_flags = self._place_for_name(
                painter, full_name, x, y, inner_size, not photo.isNull())

            if not photo.isNull():
                scaled = photo.scaled(
                    inner_size - 12, name_area.top() - y - 14,
                    Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                painter.drawPixmap(x + (inner_size - scaled.width()) // 2, y + 6, scaled)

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

    def _draw_seat_label(self, painter, x, y, cell_size, number):
        """Draw the number of an empty seat. In a tiny seat, the word "Seat" is left out."""
        rect = QRect(x + 5, y + 5, cell_size - 10, cell_size - 10)
        fonts = [QFont("Arial", size) for size in range(max(6, min(14, cell_size // 8)), 3, -1)]
        text = f"Seat {number}"
        if not set_fitting_font(painter, text, rect, fonts, Qt.AlignCenter):
            text = str(number)
            set_fitting_font(painter, text, rect, fonts, Qt.AlignCenter)
        painter.setPen(Qt.gray)
        painter.drawText(rect, Qt.AlignCenter, text)

    def save_class_data(self):
        """Save the class. Returns False if the changes made here are not saved; the user knows it then.

        Files that another program changed meanwhile are never replaced without asking.
        """
        self.files_kept = False
        try:
            data = class_storage.ClassData(
                class_name=self.class_name,
                desks=self.desks,
                room_size=self.room_size,
                angles=self.desk_angles,
                photo_folder_path=self.photo_folder_path,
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