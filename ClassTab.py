import logging
import os
from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QPainter, QPen, QPixmap
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import (
    QAbstractItemView, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QDialog, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QGridLayout, QGroupBox,
    QSizePolicy, QSplitter, QInputDialog
)
import class_storage
import room
from DeskItem import drag_student
from PdfDialog import LARGEST_SEATS, ORIENTATIONS, PAPERS, PdfDialog
from RoomPanel import RoomPanel
from StudentDialog import StudentDialog
from seat_layout import SeatLayout, common_size


class StudentList(QListWidget):
    """The students of the class. They can be dragged from here to a desk."""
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
    One open class: its students, the room with the seating plan, photos and the PDF.
    """

    def __init__(self, folder, parent=None):
        """Open the class saved in this folder. Raises an exception if it cannot be read completely."""
        super().__init__(parent)
        logging.info(f"Opening class: {folder}")
        self.known_files = class_storage.read_files(folder)  # as this tab last read or wrote them
        data = class_storage.load(folder)
        self.furnish(data)
        self.saved_contents = class_storage.file_contents(data)  # differs from the current one after a change here
        self.files_kept = False  # did the last save leave the files as another program had changed them?
        self.reload_timer = QTimer(self)
        self.reload_timer.setSingleShot(True)
        self.reload_timer.timeout.connect(self.reload)
        self.folder = folder  # identifies the class, unlike its name
        self.class_name = data.class_name
        self.room_size = data.room_size  # (depth, width), see room.py
        self.desks = data.desks  # [(row, col)], sorted; room.py explains the numbers
        self.desk_angles = data.angles  # {desk: angle} of the desks that do not stand straight
        self.students = data.students  # {student_id: Student}
        self.seating_arrangement = data.seating_arrangement  # {desk: student_id}
        self.ignored_seats = data.ignored_seats  # texts for the seats that could not be read
        self.photo_folder_path = data.photo_folder_path
        self.student_list = StudentList()
        self.photo_path_label = QLabel(
            f"Folder: {self.photo_folder_path}" if self.photo_folder_path else "No folder selected")
        self.room_panel = RoomPanel(self.students, lambda: self.folder)
        self.view = self.room_panel.view  # shows the desks and students, and lets the user move them
        self.selected_student_id = None
        self.pdf_page = (LARGEST_SEATS, "A4")  # chosen last; not saved

        self.setup_ui()
        self.update_student_list()
        self.room_panel.show_room(self.room_size, {desk: self.seating_arrangement.get(desk) for desk in self.desks},
                                  self.desk_angles)
        logging.info(f"Opened class '{self.class_name}': {len(self.students)} students, "
                     f"{len(self.seating_arrangement)} of them seated.")

    @staticmethod
    def furnish(data):
        """Give a room without a size, from an older version, some space around its desks. All desks move together."""
        floor, desks, angles = room.furnished(data.desks, data.room_size, data.angles)
        new_places = dict(zip(data.desks, desks))
        data.seating_arrangement = {new_places[desk]: student_id for desk, student_id in data.seating_arrangement.items()}
        data.room_size, data.desks, data.angles = floor, desks, angles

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
        controls_layout.addWidget(actions_group)

        layout.addLayout(controls_layout)

        # Main Content (Splitter)
        main_splitter = QSplitter(Qt.Horizontal)

        # Left: Student List
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.addWidget(QLabel("Students:"))

        btn_layout = QGridLayout()  # in one row, they would take a lot of space from the room
        add_btn = QPushButton("Add Student")
        add_btn.clicked.connect(self.add_student_dialog)
        btn_layout.addWidget(add_btn, 0, 0)
        edit_btn = QPushButton("Edit Student")
        edit_btn.clicked.connect(self.edit_student_dialog)
        btn_layout.addWidget(edit_btn, 0, 1)
        remove_btn = QPushButton("Remove Student")
        remove_btn.clicked.connect(self.remove_student_dialog)
        btn_layout.addWidget(remove_btn, 1, 0)
        remove_from_seating_btn = QPushButton("Remove from Seating Plan")
        remove_from_seating_btn.clicked.connect(self.remove_from_seating)
        btn_layout.addWidget(remove_from_seating_btn, 1, 1)
        left_layout.addLayout(btn_layout)

        self.student_list.itemClicked.connect(self.on_student_list_clicked)
        self.student_list.key_pressed.connect(self.select_highlighted_student)
        # A drag moves the highlight in the list, so whoever was selected before must not stay selected.
        self.student_list.drag_ended.connect(self.clear_selection)
        left_layout.addWidget(self.student_list)
        main_splitter.addWidget(left_widget)

        # Right: the room
        self.view.seat_clicked.connect(self.seat_clicked)
        self.view.floor_clicked.connect(self.clear_selection)
        self.view.student_dropped.connect(self.drop_student)
        self.view.remove_requested.connect(self.remove_student_from_seat)
        self.view.changed.connect(self.take_over_room)
        self.room_panel.mode_changed.connect(self.clear_selection)
        main_splitter.addWidget(self.room_panel)
        main_splitter.setSizes([300, 700])
        main_splitter.setStretchFactor(1, 1)  # a larger window gives its space to the room

        layout.addWidget(main_splitter, 1)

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
        seating = dict(self.seating_arrangement)
        student_id = seating.pop((row, col), None)
        if student_id is None:
            return False
        saved = self.change_seating(seating)
        self.clear_selection()
        if saved:
            self.show_status(f"Removed {self.students[student_id].get_full_name()} from seat {self.seat_number((row, col))}.")
        return saved

    def find_seat(self, student_id):
        """The desk (row, col) of this student, or None without a seat."""
        return next((seat for seat, sid in self.seating_arrangement.items() if sid == student_id), None)

    def seat_number(self, desk):
        """The number that the user sees. The desks are sorted."""
        return self.desks.index(desk) + 1

    def take_over_room(self):
        """The user moved, rotated, added or removed desks on the canvas, or took a change back."""
        self.room_size, self.desks, self.desk_angles, self.seating_arrangement = self.view.get_room()
        self.clear_selection()
        self.save_class_data()

    def change_seating(self, seating_arrangement):
        """Seat the students like this: {desk: student_id}. Returns True if that is saved."""
        self.view.remember()
        self.seating_arrangement = seating_arrangement
        self.show_seating()
        return self.save_class_data()

    def show_seating(self):
        """Show the students at their desks. Also needed after a change of names or photos."""
        self.view.show_seating(self.seating_arrangement)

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

        # While desks are moved, a click on a seat would not place the student
        self.room_panel.students_button.setChecked(True)

        # Set as selected for placement
        self.selected_student_id = student_id

        # Highlight the student's current seat if they're seated
        current_seat = self.find_seat(student_id)
        self.view.highlight(current_seat)
        if current_seat:
            message = f"Selected {student.get_full_name()} (at seat {self.seat_number(current_seat)}) — click a seat to move them"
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

    def seat_clicked(self, row, col):
        """Handle seat click: select, move, or swap students."""
        clicked_id = self.seating_arrangement.get((row, col))

        if self.selected_student_id:
            # Already selected a student — move/swap
            if clicked_id != self.selected_student_id:
                self.assign_student_to_seat(self.selected_student_id, row, col)
            self.clear_selection()
            return

        if clicked_id:
            # Select the seated student
            self.selected_student_id = clicked_id
            self.view.highlight((row, col))
            self.select_student_in_list(self.selected_student_id)
            self.show_status(f"Selected {self.students[clicked_id].get_full_name()} — click another seat to move.")

    def drop_student(self, student_id, row, col):
        """A student was dragged onto this seat."""
        self.assign_student_to_seat(student_id, row, col)
        self.clear_selection()

    def assign_student_to_seat(self, student_id, row, col):
        """Assign student to seat, swapping if occupied."""
        target_id = self.seating_arrangement.get((row, col))
        if student_id not in self.students or target_id == student_id:
            return

        seating = dict(self.seating_arrangement)
        old_seat = self.find_seat(student_id)
        if old_seat:
            del seating[old_seat]
            if target_id:
                seating[old_seat] = target_id  # they swap places
        seating[(row, col)] = student_id
        self.change_seating(seating)

    def clear_selection(self):
        """Clear selected student and UI highlights."""
        self.selected_student_id = None
        self.view.highlight(None)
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
            self.show_seating()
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
            del self.students[student_id]
            self.show_seating()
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
            self.show_seating()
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
                "\"Undo\" brings it back.\n\nContinue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        self.change_seating(dict(zip(random.sample(self.desks, len(students)), students)))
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
        margin = min(mm, cell_size * 0.04)
        seats = {}  # {desk: SeatLayout}

        for desk in self.desks:
            x = start_x + int((desk[1] - left) * cell_size / room.DESK)
            y = start_y + int((desk[0] - top) * cell_size / room.DESK)
            angle = self.desk_angles.get(desk, 0)
            seats[desk] = SeatLayout(x + cell_size / 2, y + cell_size / 2, cell_size, angle, margin)
            painter.setPen(frame)
            if angle:
                painter.save()
                painter.translate(x + cell_size / 2, y + cell_size / 2)
                painter.rotate(angle)
                painter.drawRect(-cell_size // 2, -cell_size // 2, cell_size, cell_size)
                painter.restore()
            else:
                painter.drawRect(x, y, cell_size, cell_size)

        names, shapes, places = {}, {}, {}
        for desk, student_id in self.seating_arrangement.items():
            student = self.students[student_id]
            names[desk] = student.get_seat_name()
            photo = QPixmap(student.photo_path) if student.photo_path else QPixmap()
            if not photo.isNull():
                shapes[desk] = photo.width() / photo.height()  # not the photo: all of them could fill the memory
        for desk, name in names.items():
            places[desk] = seats[desk].place_name(painter, name, shapes.get(desk))
        largest_size = common_size([place.font.pointSize() for place in places.values() if place])

        for number, desk in enumerate(self.desks, 1):
            if desk not in names:
                painter.setPen(Qt.gray)
                place = seats[desk].place_number(painter, number)
            else:
                painter.setPen(Qt.black)
                place = places[desk]
                if place and place.font.pointSize() > largest_size:
                    place = seats[desk].place_name(painter, names[desk], shapes.get(desk), largest_size)
            if place is None:
                continue  # not even one letter fits
            if place.photo_area:
                area = place.photo_area
                photo = QPixmap(self.students[self.seating_arrangement[desk]].photo_path)
                scaled = photo.scaled(area.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                painter.drawPixmap(area.x() + (area.width() - scaled.width()) // 2, area.y(), scaled)
            place.draw_text(painter)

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

    def mousePressEvent(self, event):
        """A click beside the list and the room: nobody is selected any more."""
        if event.button() == Qt.LeftButton and self.selected_student_id:
            self.clear_selection()

    def keyPressEvent(self, event):
        """Keys that neither the list nor the canvas uses, whichever of them was clicked last."""
        if not self.view.undo_or_redo(event):
            super().keyPressEvent(event)
