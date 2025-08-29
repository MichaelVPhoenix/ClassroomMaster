import csv
import json
import logging
import os
from datetime import datetime

from PyQt5.QtWidgets import (QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QPushButton,
                             QLabel, QSpinBox, QDialog,
                             QFileDialog, QMessageBox, QListWidget, QListWidgetItem,
                             QScrollArea, QGroupBox,
                             QSplitter)
from PyQt5.QtCore import Qt, QRect, QEvent
from PyQt5.QtGui import QPixmap, QFont, QPainter
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import QSizePolicy

from SeatWidget import SeatWidget
from Student import Student
from StudentDialog import StudentDialog


class ClassTab(QWidget):
    def __init__(self, class_name, parent=None):
        logging.info(f"DEBUG: Creating ClassTab for: {class_name}")
        super().__init__(parent)

        # Initialize all attributes first
        self.class_name = class_name
        self.rows = 5
        self.cols = 6
        self.students = {}
        self.seating_arrangement = {}
        self.photo_folder_path = ""
        self.seat_widgets = {}
        self.selected_student_id = None
        self.installEventFilter(self)

        try:
            logging.info(f"DEBUG: Setting up UI for class: {class_name}")
            self.setup_ui()

            logging.info(f"DEBUG: Loading class data for: {class_name}")
            self.load_class_data()

            logging.info(f"DEBUG: Creating and updating grid for class: {class_name}")
            # Make sure the grid is created with the loaded dimensions
            if hasattr(self, 'rows_spinbox') and hasattr(self, 'cols_spinbox'):
                self.rows_spinbox.setValue(self.rows)
                self.cols_spinbox.setValue(self.cols)

            # Create the grid first
            self.create_grid()

            # IMPORTANT: Apply the seating arrangement after creating the grid
            self.apply_seating_arrangement()

            logging.info(f"DEBUG: ClassTab '{class_name}' created successfully")
            logging.info(f"DEBUG: Final student count: {len(self.students)}")

        except Exception as e:
            logging.info(f"DEBUG: Error initializing ClassTab: {e}")
            import traceback
            traceback.print_exc()
            layout = QVBoxLayout(self)
            error_label = QLabel(f"Error loading class: {str(e)}")
            layout.addWidget(error_label)

    def highlight_selected_seat(self, row, col):
        """Highlight the currently selected seat"""
        # Remove highlighting from all seats first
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

        # Highlight the selected seat
        selected_seat = self.seat_widgets[(row, col)]
        selected_seat.setStyleSheet("""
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
        """Clear the selected student and remove highlighting"""
        self.selected_student_id = None

        # Remove highlighting from all seats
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

        # Clear student list selection
        self.student_list.clearSelection()

        # Clear status message
        if hasattr(self.parent(), 'statusBar'):
            self.parent().statusBar().showMessage("Ready")

    def statusBar(self):
        """Get the main window's status bar"""
        main_window = self.parent()
        while main_window and not hasattr(main_window, 'statusBar'):
            main_window = main_window.parent()
        return main_window.statusBar() if main_window else None

    def select_student_in_list(self, student_id):
        """Select the student in the left-side list when clicked on seating plan"""
        logging.info(f"Attempting to select student {student_id} in list")
        for i in range(self.student_list.count()):
            item = self.student_list.item(i)
            if item and item.data(Qt.UserRole) == student_id:
                self.student_list.setCurrentItem(item)
                self.student_list.scrollToItem(item)
                logging.info(f"Selected student {student_id} in list")
                break
        else:
            logging.warning(f"Student {student_id} not found in list")

    def apply_seating_arrangement(self):
        """Apply the loaded seating arrangement to the seat widgets"""
        logging.info(f"DEBUG: Applying seating arrangement. Total arrangements: {len(self.seating_arrangement)}")

        applied_count = 0
        for (row, col), student_id in self.seating_arrangement.items():
            logging.info(f"DEBUG: Trying to place student {student_id} at seat ({row}, {col})")

            # Check if the seat widget exists
            if (row, col) not in self.seat_widgets:
                logging.info(f"DEBUG: Seat widget ({row}, {col}) not found! Available seats: {list(self.seat_widgets.keys())}")
                continue

            # Check if the student exists
            if student_id not in self.students:
                logging.info(f"DEBUG: Student {student_id} not found in students list!")
                continue

            # Apply the student to the seat
            seat_widget = self.seat_widgets[(row, col)]
            student = self.students[student_id]
            seat_widget.assign_student(student)
            applied_count += 1
            logging.info(f"DEBUG: Successfully placed {student.get_full_name()} at seat ({row}, {col})")

        logging.info(f"DEBUG: Applied {applied_count} seating arrangements")

    def on_grid_changed(self):
        """Update grid and persist changes immediately"""
        self.update_grid()
        self.save_class_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Top controls
        controls_layout = QHBoxLayout()

        # Grid size controls
        grid_group = QGroupBox("Grid Size")
        grid_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        grid_group.setMaximumHeight(80)
        grid_layout = QHBoxLayout(grid_group)

        grid_layout.addWidget(QLabel("Rows:"))
        self.rows_spinbox = QSpinBox()
        self.rows_spinbox.setRange(1, 20)
        self.rows_spinbox.setValue(self.rows)
        self.rows_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.rows_spinbox)

        grid_layout.addWidget(QLabel("Columns:"))
        self.cols_spinbox = QSpinBox()
        self.cols_spinbox.setRange(1, 20)
        self.cols_spinbox.setValue(self.cols)
        self.cols_spinbox.valueChanged.connect(self.on_grid_changed)
        grid_layout.addWidget(self.cols_spinbox)

        controls_layout.addWidget(grid_group)

        # Photo folder selection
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

        # Action buttons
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

        # Main content area
        main_splitter = QSplitter(Qt.Horizontal)

        # Left side - Student list
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        left_layout.addWidget(QLabel("Students:"))

        # Student management buttons
        student_btn_layout = QHBoxLayout()
        add_student_btn = QPushButton("Add Student")
        add_student_btn.clicked.connect(self.add_student_dialog)
        student_btn_layout.addWidget(add_student_btn)

        edit_student_btn = QPushButton("Edit Student")
        edit_student_btn.clicked.connect(self.edit_student_dialog)
        student_btn_layout.addWidget(edit_student_btn)

        remove_student_btn = QPushButton("Remove Student")
        remove_student_btn.clicked.connect(self.remove_student_dialog)
        student_btn_layout.addWidget(remove_student_btn)

        left_layout.addLayout(student_btn_layout)

        # Student list
        self.student_list = QListWidget()
        self.student_list.setDragEnabled(True)
        self.student_list.setDefaultDropAction(Qt.MoveAction)
        left_layout.addWidget(self.student_list)

        main_splitter.addWidget(left_widget)

        # Right side - Seating grid
        self.scroll_area = QScrollArea()
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout(self.grid_widget)
        self.grid_layout.setSpacing(2)
        self.scroll_area.setWidget(self.grid_widget)
        self.scroll_area.setWidgetResizable(True)

        main_splitter.addWidget(self.scroll_area)
        main_splitter.setSizes([300, 700])

        layout.addWidget(main_splitter)

        self.seat_widgets = {}
        try:
            self.create_grid()
        except Exception as e:
            logging.info(f"Error in initial grid creation: {e}")

    def create_grid(self):
        try:
            logging.info(f"Creating grid with {self.rows} rows and {self.cols} columns")

            # Clean up existing widgets
            if hasattr(self, 'seat_widgets'):
                for seat_widget in self.seat_widgets.values():
                    try:
                        seat_widget.setParent(None)
                        seat_widget.deleteLater()
                    except:
                        pass

            if hasattr(self, 'grid_layout'):
                while self.grid_layout.count():
                    child = self.grid_layout.takeAt(0)
                    if child.widget():
                        try:
                            child.widget().setParent(None)
                            child.widget().deleteLater()
                        except:
                            pass

            self.seat_widgets = {}

            # Create new seat widgets
            for row in range(self.rows):
                for col in range(self.cols):
                    try:
                        seat = SeatWidget(row, col, self.grid_widget)
                        seat.seat_clicked.connect(self.seat_clicked)
                        seat.student_selected.connect(self.select_student_in_list)  # Add this line
                        self.grid_layout.addWidget(seat, row, col)
                        self.seat_widgets[(row, col)] = seat
                        logging.info(f"Created seat widget at ({row}, {col})")

                    except Exception as e:
                        logging.error(f"Creating seat widget at {row},{col}: {e}")

            logging.info(f"Created {len(self.seat_widgets)} seat widgets")

        except Exception as e:
            logging.error(f"Creating grid: {e}")
            import traceback
            traceback.print_exc()

    def update_grid(self):
        try:
            logging.info(
                f"DEBUG: Updating grid from {self.rows}x{self.cols} to {self.rows_spinbox.value()}x{self.cols_spinbox.value()}")

            self.rows = self.rows_spinbox.value()
            self.cols = self.cols_spinbox.value()

            # Remove arrangements that are outside the new grid
            to_remove = []
            for (row, col) in self.seating_arrangement:
                if row >= self.rows or col >= self.cols:
                    to_remove.append((row, col))

            for key in to_remove:
                del self.seating_arrangement[key]

            # Recreate the grid
            self.create_grid()

            # Reapply the seating arrangement
            self.apply_seating_arrangement()

            logging.info("DEBUG: Grid update completed")

        except Exception as e:
            logging.info(f"ERROR: Updating grid: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to update grid: {str(e)}")

    def add_student_dialog(self):
        dialog = StudentDialog(parent=self)
        if dialog.exec_() == QDialog.Accepted:
            student = dialog.get_student()
            self.students[student.student_id] = student
            self.update_student_list()
            self.save_class_data()
            # Refresh welcome tab
            try:
                # Get main window reference safely
                main_window = self.parent()
                while main_window and not hasattr(main_window, 'tab_widget'):
                    main_window = main_window.parent()

                if not main_window:
                    QMessageBox.critical(self, "Error", "Could not find main window reference.")
                    return
                if hasattr(main_window, 'welcome_tab'):
                    main_window.welcome_tab.refresh_recent_classes()
                    logging.info("Refreshed welcome tab")
            except Exception as e:
                logging.error(f"Error refreshing welcome tab: {e}")

    def edit_student_dialog(self):
        current_item = self.student_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Warning", "Please select a student to edit.")
            return

        student_id = current_item.data(Qt.UserRole)
        student = self.students[student_id]

        dialog = StudentDialog(student=student, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            updated_student = dialog.get_student()
            updated_student.student_id = student_id
            self.students[student_id] = updated_student
            self.update_student_list()
            self.update_seat_displays()
            self.save_class_data()

    def remove_student_dialog(self):
        current_item = self.student_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Warning", "Please select a student to remove.")
            return

        student_id = current_item.data(Qt.UserRole)
        student = self.students[student_id]

        reply = QMessageBox.question(self, "Confirm Removal",
                                     f"Remove {student.get_full_name()} from the class?",
                                     QMessageBox.Yes | QMessageBox.No)

        if reply == QMessageBox.Yes:
            to_remove = []
            for (row, col), sid in self.seating_arrangement.items():
                if sid == student_id:
                    to_remove.append((row, col))

            for key in to_remove:
                del self.seating_arrangement[key]
                self.seat_widgets[key].assign_student(None)

            del self.students[student_id]
            self.update_student_list()
            self.save_class_data()

        try:
            # Get main window reference safely
            main_window = self.parent()
            while main_window and not hasattr(main_window, 'tab_widget'):
                main_window = main_window.parent()

            if not main_window:
                QMessageBox.critical(self, "Error", "Could not find main window reference.")
                return
            if hasattr(main_window, 'welcome_tab'):
                main_window.welcome_tab.refresh_recent_classes()
                logging.info("Refreshed welcome tab")
        except Exception as e:
            logging.error(f"Error refreshing welcome tab: {e}")

    def update_student_list(self):
        self.student_list.clear()

        # Create a list of (full_name, student_id, student) tuples for sorting
        student_data = []
        for student_id, student in self.students.items():
            full_name = student.get_full_name()
            student_data.append((full_name, student_id, student))

        # Sort alphabetically by full name
        student_data.sort(key=lambda x: x[0].lower())

        # Add numbered items to the list
        for index, (full_name, student_id, student) in enumerate(student_data, 1):
            numbered_name = f"{index}. {full_name}"
            item = QListWidgetItem(numbered_name)
            item.setData(Qt.UserRole, student_id)
            self.student_list.addItem(item)

    def update_seat_displays(self):
        for (row, col), seat in self.seat_widgets.items():
            if (row, col) in self.seating_arrangement:
                student_id = self.seating_arrangement[(row, col)]
                if student_id in self.students:
                    seat.assign_student(self.students[student_id])

    def seat_clicked(self, row, col):
        seat_widget = self.seat_widgets[(row, col)]

        # If we have a selected student and are clicking on a different seat, perform move/swap
        if self.selected_student_id:
            # If clicking on the same seat as the selected student, just clear selection
            if seat_widget.student and seat_widget.student.student_id == self.selected_student_id:
                self.clear_selection()
                return

            # Otherwise, move the selected student to this seat (swap if occupied)
            self.assign_student_to_seat(self.selected_student_id, row, col)
            self.clear_selection()
            return

        # If clicking on an occupied seat and no student is selected, select that student
        if seat_widget.student:
            self.selected_student_id = seat_widget.student.student_id
            self.select_student_in_list(self.selected_student_id)
            self.highlight_selected_seat(row, col)

            status_bar = self.statusBar()
            if status_bar:
                status_bar.showMessage(
                    f"Selected {seat_widget.student.get_full_name()} - click another seat to move them"
                )
            return

        # ⚠️ Remove the fallback to list selection here
        # If no student is selected, and seat is empty, do nothing

    def assign_student_to_seat(self, student_id, row, col):
        if student_id not in self.students:
            return

        target_student_id = self.seating_arrangement.get((row, col))

        current_seat = None
        # Find where this student is currently seated
        for (r, c), sid in list(self.seating_arrangement.items()):
            if sid == student_id:
                current_seat = (r, c)
                del self.seating_arrangement[(r, c)]
                # This will now work correctly
                self.seat_widgets[(r, c)].assign_student(None)
                break

        # Handle seat swapping if target seat is occupied
        if target_student_id and current_seat:
            # Move the target student to the current student's old seat
            self.seating_arrangement[current_seat] = target_student_id
            self.seat_widgets[current_seat].assign_student(self.students[target_student_id])
        elif target_student_id:
            # Target seat is occupied but current student has no seat - just remove target student
            del self.seating_arrangement[(row, col)]

        # Assign the student to the new seat
        self.seating_arrangement[(row, col)] = student_id
        self.seat_widgets[(row, col)].assign_student(self.students[student_id])

        self.save_class_data()

    def remove_student_from_seat(self, row, col):
        if (row, col) in self.seating_arrangement:
            del self.seating_arrangement[(row, col)]
            # This will now work correctly
            self.seat_widgets[(row, col)].assign_student(None)
            self.save_class_data()

    def browse_photo_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Photo Folder")
        if folder:
            self.photo_folder_path = folder
            self.photo_path_label.setText(f"Folder: {os.path.basename(folder)}")
            self.save_class_data()

    def auto_assign_photos(self):
        if not self.photo_folder_path:
            QMessageBox.warning(self, "Warning", "Please select a photo folder first.")
            return

        assigned_count = 0
        for student_id, student in self.students.items():
            possible_names = [
                f"{student.student_id}",
                f"{student.name}_{student.surname}",
                f"{student.name} {student.surname}",
                f"{student.surname}_{student.name}",
                f"{student.surname} {student.name}",
                student.get_full_name().replace(" ", "_"),
                student.get_full_name().replace(" ", "")
            ]

            student.photo_path = ""
            for name in possible_names:
                for ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']:
                    photo_path = os.path.join(self.photo_folder_path, name + ext)
                    if os.path.exists(photo_path):
                        student.photo_path = photo_path
                        assigned_count += 1
                        break
                if student.photo_path:
                    break

        if assigned_count > 0:
            self.update_seat_displays()
            self.save_class_data()
            QMessageBox.information(self, "Success",
                                    f"Auto-assigned photos to {assigned_count} students.")
        else:
            QMessageBox.information(self, "Info", "No matching photos found.")

    def rename_class(self):
        """Improved rename_class method with proper temp folder cleanup"""
        from PyQt5.QtWidgets import QInputDialog
        import shutil

        try:
            # Get the new name with validation
            new_name, ok = QInputDialog.getText(
                self, "Rename Class",
                "Enter new class name:",
                text=self.class_name
            )

            if not ok:
                return

            # Validate input
            new_name = new_name.strip()
            if not new_name:
                QMessageBox.warning(self, "Warning", "Class name cannot be empty.")
                return

            if new_name == self.class_name:
                return  # No change needed

            # Check for invalid characters (same as Windows file naming restrictions)
            invalid_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
            found_invalid = [char for char in invalid_chars if char in new_name]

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
            if new_name.startswith(' ') or new_name.endswith(' ') or new_name.endswith('.'):
                QMessageBox.warning(
                    self, "Invalid Class Name",
                    "A class name cannot start or end with a space, or end with a period.\n\n"
                    "Please choose a different name."
                )
                return

            # Get main window reference safely
            main_window = self.parent()
            while main_window and not hasattr(main_window, 'tab_widget'):
                main_window = main_window.parent()

            if not main_window:
                QMessageBox.critical(self, "Error", "Could not find main window reference.")
                return

            # Check for duplicate class names
            existing_classes = []
            for i in range(main_window.tab_widget.count()):
                tab_text = main_window.tab_widget.tabText(i)
                if tab_text != "🏠 Home":  # Skip the home tab
                    existing_classes.append(tab_text)

            if new_name in existing_classes:
                QMessageBox.warning(self, "Warning", f"Class '{new_name}' already exists.")
                return

            # Save current class data before renaming
            logging.info(f"Saving current class data before rename...")
            self.save_class_data()

            # Keep track of any temporary folders created
            temp_folders_to_cleanup = []

            try:
                # Get folder paths
                old_folder = self.get_class_folder()
                old_name = self.class_name

                # Update class name first (for get_class_folder to work with new name)
                self.class_name = new_name
                new_folder = self.get_class_folder()

                logging.info(f"Renaming folder from '{old_folder}' to '{new_folder}'")

                # Handle folder renaming
                if os.path.exists(old_folder) and old_folder != new_folder:

                    if os.path.exists(new_folder):
                        # Target folder exists - we need to handle this conflict
                        logging.warning(f"Target folder {new_folder} already exists")

                        # Create a unique temporary folder name
                        timestamp = str(int(datetime.now().timestamp()))
                        temp_folder = new_folder + "_temp_" + timestamp
                        temp_folders_to_cleanup.append(temp_folder)

                        logging.info(f"Creating temporary folder: {temp_folder}")

                        # Step 1: Move old folder to temporary location
                        shutil.move(old_folder, temp_folder)
                        logging.info(f"Moved old folder to temp: {old_folder} -> {temp_folder}")

                        # Step 2: Remove the existing target folder
                        shutil.rmtree(new_folder)
                        logging.info(f"Removed existing target folder: {new_folder}")

                        # Step 3: Move from temp to final location
                        shutil.move(temp_folder, new_folder)
                        logging.info(f"Moved from temp to final: {temp_folder} -> {new_folder}")

                        # Remove from cleanup list since move was successful
                        temp_folders_to_cleanup.remove(temp_folder)

                    else:
                        # Direct move since target doesn't exist
                        shutil.move(old_folder, new_folder)
                        logging.info(f"Direct move successful: {old_folder} -> {new_folder}")

                # Update the tab text
                try:
                    current_index = main_window.tab_widget.indexOf(self)
                    if current_index >= 0:
                        main_window.tab_widget.setTabText(current_index, new_name)
                        logging.info(f"Updated tab text to: {new_name}")
                except Exception as e:
                    logging.error(f"Error updating tab text: {e}")

                # Save the updated class data
                try:
                    self.save_class_data()
                    logging.info("Saved class data with new name")
                except Exception as e:
                    logging.error(f"Error saving class data: {e}")

                # Update the main class list
                try:
                    main_window.save_class_list()
                    logging.info("Updated main class list")
                except Exception as e:
                    logging.error(f"Error updating class list: {e}")

                # Refresh welcome tab
                try:
                    if hasattr(main_window, 'welcome_tab'):
                        main_window.welcome_tab.refresh_recent_classes()
                        logging.info("Refreshed welcome tab")
                except Exception as e:
                    logging.error(f"Error refreshing welcome tab: {e}")

                # Show success message
                QMessageBox.information(self, "Success", f"Class renamed from '{old_name}' to '{new_name}'")
                logging.info(f"Successfully renamed class from '{old_name}' to '{new_name}'")

            except PermissionError as e:
                # Restore original name on permission error
                self.class_name = old_name
                QMessageBox.critical(self, "Permission Error",
                                     f"Permission denied when renaming class folder.\n\n"
                                     f"Please ensure:\n"
                                     f"• The class folder is not open in another application\n"
                                     f"• You have write permissions to the classes directory\n\n"
                                     f"Error: {str(e)}")
                logging.error(f"Permission error during rename: {e}")

            except OSError as e:
                # Restore original name on OS error
                self.class_name = old_name
                QMessageBox.critical(self, "File System Error",
                                     f"File system error when renaming class.\n\n"
                                     f"Error: {str(e)}")
                logging.error(f"OS error during rename: {e}")

            except Exception as e:
                # Restore original name on any other error
                self.class_name = old_name
                QMessageBox.critical(self, "Unexpected Error",
                                     f"An unexpected error occurred while renaming the class.\n\n"
                                     f"Error: {str(e)}")
                logging.error(f"Unexpected error during rename: {e}")
                import traceback
                logging.error(f"Full traceback: {traceback.format_exc()}")

            finally:
                # CLEANUP: Remove any temporary folders that were created
                for temp_folder in temp_folders_to_cleanup:
                    if os.path.exists(temp_folder):
                        try:
                            logging.info(f"Cleaning up temporary folder: {temp_folder}")
                            shutil.rmtree(temp_folder)
                            logging.info(f"Successfully removed temporary folder: {temp_folder}")
                        except Exception as cleanup_error:
                            logging.error(f"Failed to clean up temporary folder {temp_folder}: {cleanup_error}")
                            # Show a warning to the user about the leftover temp folder
                            QMessageBox.warning(
                                self, "Cleanup Warning",
                                f"Rename operation completed but temporary folder could not be removed:\n"
                                f"{temp_folder}\n\n"
                                f"You may manually delete this folder if needed."
                            )

        except Exception as e:
            QMessageBox.critical(self, "Critical Error", f"Critical error in rename operation: {str(e)}")
            logging.error(f"Critical error in rename_class: {e}")
            import traceback
            logging.error(f"Full traceback: {traceback.format_exc()}")

    def get_class_folder(self):
        """Improved get_class_folder method with better error handling"""
        base_folder = os.path.join(os.getcwd(), "classes")

        try:
            # Ensure base folder exists
            os.makedirs(base_folder, exist_ok=True)
        except Exception as e:
            logging.error(f"Cannot create base classes folder: {e}")
            return os.path.join(os.getcwd(), "classes", "default_class")

        # Create a safe folder name from the class name
        safe_class_name = self.class_name

        # Replace problematic characters for file systems
        replacements = {
            '/': '-', '\\': '-', ':': '-', '*': '_', '?': '_',
            '"': "'", '<': '(', '>': ')', '|': '-'
        }

        for old_char, new_char in replacements.items():
            safe_class_name = safe_class_name.replace(old_char, new_char)

        # Remove any remaining problematic characters but keep spaces, numbers, letters, and common punctuation
        safe_class_name = "".join(c for c in safe_class_name
                                  if c.isalnum() or c in (' ', '-', '_', '.', '(', ')', '[', ']', '+', '='))

        safe_class_name = safe_class_name.strip()

        # If the name becomes empty or too short, create a fallback
        if not safe_class_name or len(safe_class_name) < 1:
            safe_class_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        class_folder = os.path.join(base_folder, safe_class_name)

        logging.info(f"get_class_folder - original: '{self.class_name}' -> safe: '{safe_class_name}'")

        # Try to create the folder
        try:
            os.makedirs(class_folder, exist_ok=True)
            return class_folder
        except OSError as e:
            # If we still can't create the folder, use a timestamp-based fallback
            logging.warning(f"Could not create folder '{safe_class_name}': {e}")
            fallback_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            fallback_folder = os.path.join(base_folder, fallback_name)

            try:
                os.makedirs(fallback_folder, exist_ok=True)
                logging.info(f"Using fallback folder name: '{fallback_name}'")
                return fallback_folder
            except Exception as e2:
                logging.error(f"Even fallback folder creation failed: {e2}")
                # Return the path anyway - other methods will handle the error
                return class_folder

    def random_arrangement(self):
        import random

        student_ids = list(self.students.keys())
        if not student_ids:
            QMessageBox.warning(self, "Warning", "No students to arrange.")
            return

        # Get ALL available seats in the classroom
        total_seats = self.rows * self.cols

        # Check if there are more students than seats
        if len(student_ids) > total_seats:
            QMessageBox.warning(
                self, "Too Many Students",
                f"Cannot arrange randomly!\n\n"
                f"You have {len(student_ids)} students but only {total_seats} seats available.\n\n"
            )
            return

        available_seats = [(r, c) for r in range(self.rows) for c in range(self.cols)]

        # Clear current seating arrangement
        self.seating_arrangement.clear()
        for seat in self.seat_widgets.values():
            seat.assign_student(None)

        # Randomly shuffle the available seats
        random.shuffle(available_seats)

        # Assign students to randomly selected seats
        for i, student_id in enumerate(student_ids):
            if i < len(available_seats):  # Make sure we don't exceed available seats
                row, col = available_seats[i]
                self.seating_arrangement[(row, col)] = student_id
                self.seat_widgets[(row, col)].assign_student(self.students[student_id])

        self.save_class_data()

        # Clear any selection
        self.clear_selection()

        # Update status
        status_bar = self.statusBar()
        if status_bar:
            status_bar.showMessage(f"Randomly arranged {len(student_ids)} students")

    def get_safe_filename(self, base_name):
        """Create a safe filename from the class name, similar to folder name logic"""
        safe_name = base_name

        # Replace problematic characters for file systems
        replacements = {
            '/': '-',
            '\\': '-',
            ':': '-',
            '*': '_',
            '?': '_',
            '"': "'",
            '<': '(',
            '>': ')',
            '|': '-'
        }

        for old_char, new_char in replacements.items():
            safe_name = safe_name.replace(old_char, new_char)

        # Remove any remaining problematic characters but keep spaces, numbers, letters, and common punctuation
        safe_name = "".join(c for c in safe_name
                            if c.isalnum() or c in (' ', '-', '_', '.', '(', ')', '[', ']', '+', '='))

        safe_name = safe_name.strip()

        # If the name becomes empty or too short, create a fallback
        if not safe_name or len(safe_name) < 1:
            safe_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        return safe_name

    def export_to_pdf(self):
        # Generate safe filename for the PDF
        safe_class_name = self.get_safe_filename(self.class_name)
        default_filename = f"{safe_class_name}_seating_plan.pdf"

        filename, _ = QFileDialog.getSaveFileName(
            self, "Export Seating Plan",
            default_filename,
            "PDF Files (*.pdf)"
        )

        if filename:
            try:
                printer = QPrinter(QPrinter.HighResolution)
                printer.setOutputFormat(QPrinter.PdfFormat)
                printer.setOutputFileName(filename)
                printer.setPageSize(QPrinter.A4)

                painter = QPainter(printer)

                # Draw title using the original class name (for display purposes)
                title_font = QFont("Arial", 16, QFont.Bold)
                painter.setFont(title_font)
                painter.drawText(100, 100, f"Seating Plan - {self.class_name}")

                # Calculate grid dimensions
                page_width = printer.pageRect().width() - 200
                page_height = printer.pageRect().height() - 300

                cell_width = page_width // self.cols
                cell_height = page_height // self.rows
                cell_size = min(cell_width, cell_height)

                start_x = (page_width - (cell_size * self.cols)) // 2 + 100
                start_y = 200

                # Helper function to calculate optimal font size
                def get_optimal_font_size(text, rect, painter, min_size=6, max_size=12):
                    """Calculate the optimal font size for text to fit in given rectangle"""
                    best_size = min_size

                    for size in range(max_size, min_size - 1, -1):
                        test_font = QFont("Arial", size)
                        test_font.setBold(True)
                        painter.setFont(test_font)

                        font_metrics = painter.fontMetrics()
                        text_rect = font_metrics.boundingRect(
                            rect, Qt.AlignCenter | Qt.TextWordWrap, text
                        )

                        if text_rect.width() <= rect.width() and text_rect.height() <= rect.height():
                            best_size = size
                            break

                    return best_size

                # Draw grid
                for row in range(self.rows):
                    for col in range(self.cols):
                        x = start_x + col * cell_size
                        y = start_y + row * cell_size

                        # Draw seat border
                        painter.setPen(Qt.black)
                        painter.drawRect(x, y, cell_size, cell_size)

                        if (row, col) in self.seating_arrangement:
                            student_id = self.seating_arrangement[(row, col)]
                            if student_id in self.students:
                                student = self.students[student_id]
                                full_name = student.get_full_name()

                                # Calculate areas
                                photo_area_height = int(cell_size * 0.65)
                                name_area_height = cell_size - photo_area_height

                                # --- PHOTO SECTION ---
                                if student.photo_path and os.path.exists(student.photo_path):
                                    pixmap = QPixmap(student.photo_path)
                                    if not pixmap.isNull():
                                        # Scale photo to fit in photo area with some padding
                                        photo_width = cell_size - 12
                                        photo_height = photo_area_height - 12

                                        scaled_photo = pixmap.scaled(
                                            photo_width,
                                            photo_height,
                                            Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation
                                        )

                                        # Center the photo in the photo area
                                        photo_x = x + (cell_size - scaled_photo.width()) // 2
                                        photo_y = y + 6
                                        painter.drawPixmap(photo_x, photo_y, scaled_photo)

                                # --- NAME SECTION ---
                                if full_name:
                                    name_rect = QRect(
                                        x + 5,
                                        y + photo_area_height + 2,
                                        cell_size - 10,
                                        name_area_height - 7
                                    )

                                    # Get optimal font size for the name
                                    font_size = get_optimal_font_size(full_name, name_rect, painter, 6, 12)

                                    # Set the font
                                    name_font = QFont("Arial", font_size)
                                    name_font.setBold(True)
                                    painter.setFont(name_font)
                                    painter.setPen(Qt.black)

                                    # Draw the name with word wrapping and center alignment
                                    painter.drawText(name_rect, Qt.AlignCenter | Qt.TextWordWrap, full_name)

                            else:
                                # Handle case where student_id exists but student data is missing
                                self._draw_seat_label(painter, x, y, cell_size, f"Seat {row + 1}-{col + 1}")

                        else:
                            # Empty seat
                            self._draw_seat_label(painter, x, y, cell_size, f"Seat {row + 1}-{col + 1}")

                painter.end()

                # Show success message with the safe filename used
                QMessageBox.information(self, "Success",
                                        f"Seating plan exported successfully!\n\nFile: {os.path.basename(filename)}")

            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to export PDF: {str(e)}")
                logging.info(f"PDF Export error details: {e}")

    def _draw_seat_label(self, painter, x, y, cell_size, text):
        """Helper method to draw seat labels for empty seats or error cases"""
        seat_rect = QRect(x + 5, y + 5, cell_size - 10, cell_size - 10)

        # Calculate font size based on cell size - more conservative approach
        base_font_size = max(8, min(cell_size // 8, 14))

        # Test if text fits, reduce if necessary
        test_font = QFont("Arial", base_font_size)
        painter.setFont(test_font)
        font_metrics = painter.fontMetrics()

        # Reduce font size if text doesn't fit
        while (font_metrics.horizontalAdvance(text) > seat_rect.width() or
               font_metrics.height() > seat_rect.height()) and base_font_size > 6:
            base_font_size -= 1
            test_font.setPointSize(base_font_size)
            painter.setFont(test_font)
            font_metrics = painter.fontMetrics()

        painter.setPen(Qt.gray)
        painter.drawText(seat_rect, Qt.AlignCenter | Qt.TextWordWrap, text)

    def get_class_folder(self):
        base_folder = os.path.join(os.getcwd(), "classes")

        # Create a safe folder name from the class name - more permissive approach
        safe_class_name = self.class_name

        # Replace problematic characters for file systems
        replacements = {
            '/': '-',
            '\\': '-',
            ':': '-',
            '*': '_',
            '?': '_',
            '"': "'",
            '<': '(',
            '>': ')',
            '|': '-'
        }

        for old_char, new_char in replacements.items():
            safe_class_name = safe_class_name.replace(old_char, new_char)

        # Remove any remaining problematic characters but keep spaces, numbers, letters, and common punctuation
        safe_class_name = "".join(c for c in safe_class_name
                                  if c.isalnum() or c in (' ', '-', '_', '.', '(', ')', '[', ']', '+', '='))

        safe_class_name = safe_class_name.strip()

        # If the name becomes empty or too short, create a fallback
        if not safe_class_name or len(safe_class_name) < 1:
            safe_class_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        class_folder = os.path.join(base_folder, safe_class_name)

        logging.info(f"DEBUG: get_class_folder - original: '{self.class_name}' -> safe: '{safe_class_name}'")

        try:
            os.makedirs(class_folder, exist_ok=True)
        except OSError as e:
            # If we still can't create the folder, use a timestamp-based fallback
            logging.info(f"WARNING: Could not create folder '{safe_class_name}': {e}")
            fallback_name = f"Class_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            class_folder = os.path.join(base_folder, fallback_name)
            os.makedirs(class_folder, exist_ok=True)
            logging.info(f"DEBUG: Using fallback folder name: '{fallback_name}'")

        return class_folder

    def save_class_data(self):
        try:
            class_folder = self.get_class_folder()

            settings = {
                'class_name': self.class_name,
                'rows': self.rows,
                'cols': self.cols,
                'photo_folder_path': self.photo_folder_path
            }

            with open(os.path.join(class_folder, 'settings.json'), 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)

            with open(os.path.join(class_folder, 'students.csv'), 'w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=['student_id', 'name', 'surname', 'preferred_name',
                                                       'photo_path'])  # Add 'preferred_name'
                writer.writeheader()
                for student in self.students.values():
                    writer.writerow(student.to_dict())

            with open(os.path.join(class_folder, 'seating_arrangement.csv'), 'w', encoding='utf-8', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['row', 'col', 'student_id'])
                for (row, col), student_id in self.seating_arrangement.items():
                    writer.writerow([row, col, student_id])

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save class data: {str(e)}")

    def save_class_with_popup(self):
        """Save class and show confirmation popup (manual trigger only)."""
        try:
            self.save_class_data()  # do the actual saving

            QMessageBox.information(
                self,
                "Save Successful",
                f"Class '{self.class_name}' has been saved successfully!"
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Save Error",
                f"Failed to save class '{self.class_name}':\n{str(e)}"
            )

    def load_class_data(self):
        try:
            class_folder = self.get_class_folder()
            logging.info(f"DEBUG: Loading class data from: {class_folder}")

            # Load settings
            settings_file = os.path.join(class_folder, 'settings.json')
            logging.info(f"DEBUG: Settings file exists: {os.path.exists(settings_file)}")

            if os.path.exists(settings_file):
                with open(settings_file, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    if 'class_name' in settings:
                        self.class_name = settings['class_name']
                    self.rows = settings.get('rows', 5)
                    self.cols = settings.get('cols', 6)
                    self.photo_folder_path = settings.get('photo_folder_path', '')

                    if self.photo_folder_path:
                        self.photo_path_label.setText(f"Folder: {os.path.basename(self.photo_folder_path)}")

            # Load students
            students_file = os.path.join(class_folder, 'students.csv')
            logging.info(f"DEBUG: Students file exists: {os.path.exists(students_file)}")

            if os.path.exists(students_file):
                student_count = 0
                with open(students_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        student = Student.from_dict(row)
                        self.students[student.student_id] = student
                        student_count += 1
                        logging.info(f"DEBUG: Loaded student: {student.get_full_name()}")
                logging.info(f"DEBUG: Total students loaded: {student_count}")

            # Load seating arrangement
            seating_file = os.path.join(class_folder, 'seating_arrangement.csv')
            logging.info(f"DEBUG: Seating file exists: {os.path.exists(seating_file)}")

            if os.path.exists(seating_file):
                seating_count = 0
                with open(seating_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    next(reader)  # Skip header
                    for row_data in reader:
                        if len(row_data) >= 3:
                            row, col, student_id = int(row_data[0]), int(row_data[1]), row_data[2]
                            if student_id in self.students:
                                self.seating_arrangement[(row, col)] = student_id
                                seating_count += 1
                                logging.info(
                                    f"DEBUG: Loaded seating: {self.students[student_id].get_full_name()} at ({row}, {col})")
                            else:
                                logging.info(f"DEBUG: Student {student_id} not found for seating at ({row}, {col})")
                logging.info(f"DEBUG: Total seating arrangements loaded: {seating_count}")

            # Update student list
            self.update_student_list()
            logging.info(f"DEBUG: Student list updated with {len(self.students)} students")

        except Exception as e:
            logging.info(f"DEBUG: Error loading class data: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to load class data: {str(e)}")

    def eventFilter(self, obj, event):
        """Filter events to detect clicks on empty areas"""
        if obj == self and event.type() == QEvent.MouseButtonPress:
            if event.button() == Qt.LeftButton and self.selected_student_id:
                # Get the widget that was actually clicked
                clicked_widget = self.childAt(event.pos())

                # Check if the clicked widget is a seat widget or child of one
                clicked_on_seat = False

                # Walk up the widget hierarchy to check if we hit a seat widget
                current_widget = clicked_widget
                while current_widget:
                    if isinstance(current_widget, SeatWidget):
                        clicked_on_seat = True
                        break
                    # Also check if it's one of our known seat widgets
                    if current_widget in self.seat_widgets.values():
                        clicked_on_seat = True
                        break
                    current_widget = current_widget.parent()

                # If not clicked on a seat widget, clear selection
                if not clicked_on_seat:
                    self.clear_selection()
                    return True  # Event handled

        return super().eventFilter(obj, event)
