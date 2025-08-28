import logging
import sys
import os
from pathlib import Path
from HelpDialog import HelpDialog

# Add this with the other imports at the top
try:
    from bs4 import BeautifulSoup
    HTML_IMPORT_AVAILABLE = True
except ImportError:
    HTML_IMPORT_AVAILABLE = False

# Setup logging to file instead of console
log_file = os.path.join(os.getcwd(), "classroommaster.log")
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, mode='w', encoding='utf-8'),  # 'w' mode overwrites the file each time
    ],
    force=True
)

# Redirect stdout and stderr to the log file
class LogRedirect:
    def __init__(self, logger, log_level):
        self.logger = logger
        self.log_level = log_level

    def write(self, message):
        if message.strip():
            try:
                self.logger.log(self.log_level, message.strip())
            except UnicodeEncodeError:
                # Fallback: encode to UTF-8 and decode with replacement for safety
                safe_message = message.strip().encode('utf-8', errors='replace').decode('utf-8')
                self.logger.log(self.log_level, safe_message)

    def flush(self):
        pass


# Redirect print statements to log file
sys.stdout = LogRedirect(logging.getLogger(), logging.INFO)
sys.stderr = LogRedirect(logging.getLogger(), logging.ERROR)

# Add debug information at the start
logging.info("=== ClassroomMaster Starting ===")
logging.info(f"Python version: {sys.version}")
logging.info(f"Current working directory: {os.getcwd()}")

# Check if PyQt5 is installed
try:
    from PyQt5.QtWidgets import QApplication

    logging.info("PyQt5 successfully imported")
except ImportError as e:
    logging.info(f"ERROR: PyQt5 not found: {e}")
    logging.info("Please install PyQt5 with: pip install PyQt5")
    sys.exit(1)

import json
import csv
from datetime import datetime

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QTabWidget, QPushButton,
                             QLabel, QLineEdit, QSpinBox, QDialog, QDialogButtonBox,
                             QFileDialog, QMessageBox, QListWidget, QListWidgetItem,
                             QFrame, QScrollArea, QGroupBox,
                             QSplitter, QMenu, QAction)
from PyQt5.QtCore import Qt, pyqtSignal, QRect
from PyQt5.QtGui import QPixmap, QFont, QDragEnterEvent, QDropEvent, QPainter
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import QSizePolicy

logging.info("All imports successful")


class Student:
    def __init__(self, name="", surname="", preferred_name="", photo_path="", student_id=None):
        self.name = name
        self.surname = surname
        self.preferred_name = preferred_name
        self.photo_path = photo_path
        self.student_id = student_id or f"{name}_{surname}_{datetime.now().timestamp()}"

    def get_full_name(self):
        return f"{self.name} {self.surname}" + (f" ({self.preferred_name})" if self.preferred_name.strip() else "")

    def to_dict(self):
        return {
            'student_id': self.student_id,
            'name': self.name,
            'surname': self.surname,
            'preferred_name': self.preferred_name,  # Add this line
            'photo_path': self.photo_path
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data.get('name', ''),
            surname=data.get('surname', ''),
            preferred_name=data.get('preferred_name', ''),  # Add this line
            photo_path=data.get('photo_path', ''),
            student_id=data.get('student_id')
        )


class SeatWidget(QLabel):
    seat_clicked = pyqtSignal(int, int)
    student_selected = pyqtSignal(str)  # New signal for student selection

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # If there's a student in this seat, select them in the list
            if self.student:
                self.student_selected.emit(self.student.student_id)

            # Always emit the seat clicked signal for assignment functionality
            self.seat_clicked.emit(self.row, self.col)

    def __init__(self, row, col, parent=None):
        try:
            super().__init__(parent)
            self.row = row
            self.col = col
            self.student = None
            self.setFixedSize(120, 100)
            self.setFrameStyle(QFrame.Box)
            self.setAlignment(Qt.AlignCenter)
            self.setStyleSheet("""
                QLabel {
                    border: 2px solid #ccc;
                    border-radius: 5px;
                    background-color: #f9f9f9;
                    font-size: 10px;
                    padding: 5px;
                }
                QLabel:hover {
                    border-color: #007acc;
                    background-color: #e6f3ff;
                }
            """)
            self.setText(f"Seat\n{row + 1}-{col + 1}")
            self.setAcceptDrops(True)
            self.setContextMenuPolicy(Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(self.show_context_menu)
        except Exception as e:
            logging.error(f"Error initializing SeatWidget: {e}")
            super().__init__(parent)
            self.row = row
            self.col = col
            self.student = None

    def assign_student(self, student):
        """Simplified and working assign_student method"""
        self.student = student
        if student:
            self.update_display()
        else:
            # Restore default seat text and styling - DON'T clear pixmap explicitly
            self.setText(f"Seat\n{self.row + 1}-{self.col + 1}")
            self.setStyleSheet("""
                QLabel {
                    border: 2px solid #ccc;
                    border-radius: 5px;
                    background-color: #f9f9f9;
                    font-size: 10px;
                    padding: 5px;
                }
                QLabel:hover {
                    border-color: #007acc;
                    background-color: #e6f3ff;
                }
            """)

    def update_display(self):
        """Updated display method - clear pixmap only when necessary"""
        if not self.student:
            return

        full_name = self.student.get_full_name()

        # Try to load student photo
        if self.student.photo_path and os.path.exists(self.student.photo_path):
            try:
                original_pixmap = QPixmap(self.student.photo_path)
                if not original_pixmap.isNull():
                    combined_pixmap = QPixmap(118, 98)
                    combined_pixmap.fill(Qt.white)

                    painter = QPainter(combined_pixmap)
                    scaled_photo = original_pixmap.scaled(100, 65, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    photo_x = (118 - scaled_photo.width()) // 2
                    painter.drawPixmap(photo_x, 5, scaled_photo)

                    if full_name:
                        painter.setPen(Qt.black)
                        font = QFont()
                        font.setPointSize(8)
                        font.setBold(True)
                        painter.setFont(font)

                        text_rect = QRect(0, 75, 118, 20)
                        painter.fillRect(text_rect, Qt.white)
                        painter.drawText(text_rect, Qt.AlignCenter, full_name)

                    painter.end()
                    self.setText("")
                    self.setPixmap(combined_pixmap)
                    self.setStyleSheet("""
                        QLabel {
                            border: 2px solid #28a745;
                            border-radius: 5px;
                            background-color: #d4edda;
                        }
                        QLabel:hover {
                            border-color: #007acc;
                            background-color: #c3e6cb;
                        }
                    """)
                    return
            except Exception as e:
                logging.info(f"Error creating combined image: {e}")

        # Show student name only - clear pixmap here since we're showing text
        self.setPixmap(QPixmap())
        if full_name:
            if len(full_name) > 12:
                words = full_name.split()
                if len(words) > 1:
                    self.setText(f"{words[0]}\n{' '.join(words[1:])}")
                else:
                    self.setText(full_name[:12] + "\n" + full_name[12:])
            else:
                self.setText(full_name)

        self.setStyleSheet("""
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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.seat_clicked.emit(self.row, self.col)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        student_id = event.mimeData().text()
        self.parent().parent().assign_student_to_seat(student_id, self.row, self.col)
        event.acceptProposedAction()

    def show_context_menu(self, position):
        menu = QMenu(self)
        if self.student:
            remove_action = QAction("Remove Student", self)
            remove_action.triggered.connect(self.remove_student)
            menu.addAction(remove_action)
        if menu.actions():
            menu.exec_(self.mapToGlobal(position))

    def remove_student(self):
        self.parent().parent().remove_student_from_seat(self.row, self.col)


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
        save_btn.clicked.connect(self.save_class_data)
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
        self.student_list.itemClicked.connect(lambda: self.clear_selection())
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
            self.connect_seat_signals()
        except Exception as e:
            logging.info(f"Error in initial grid creation: {e}")

    # def connect_seat_signals(self):
    #     """Connect seat widget signals after they are created"""
    #     for seat_widget in self.seat_widgets.values():
    #         seat_widget.student_selected.connect(self.select_student_in_list)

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

        # Fallback to old behavior - use selected student from list for empty seats
        current_item = self.student_list.currentItem()
        if current_item:
            student_id = current_item.data(Qt.UserRole)
            self.assign_student_to_seat(student_id, row, col)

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
                f"{student.name}_{student.surname}",
                f"{student.name} {student.surname}",
                f"{student.surname}_{student.name}",
                f"{student.surname} {student.name}",
                student.get_full_name().replace(" ", "_"),
                student.get_full_name().replace(" ", "")
            ]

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
        import tempfile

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

    # def create_class_widget(self, class_name, folder_name):
    #     widget = QWidget()
    #     widget.setStyleSheet("""
    #         QWidget {
    #             background-color: #f8f9fa;
    #             border: 1px solid #e9ecef;
    #             border-radius: 5px;
    #             margin: 2px;
    #         }
    #         QWidget:hover {
    #             background-color: #e3f2fd;
    #             border-color: #2196f3;
    #         }
    #     """)
    #
    #     layout = QHBoxLayout(widget)
    #     layout.setContentsMargins(15, 10, 15, 10)
    #
    #     # Class icon and name
    #     class_label = QLabel(f"🏫 {class_name}")
    #     class_label.setFont(QFont("", 10, QFont.Bold))
    #     class_label.setStyleSheet("color: #2c3e50;")
    #     layout.addWidget(class_label)
    #
    #     layout.addStretch()
    #
    #     # Student count (if we can determine it)
    #     try:
    #         students_file = os.path.join("classes", folder_name, "students.csv")
    #         student_count = 0
    #         if os.path.exists(students_file):
    #             with open(students_file, 'r', newline='') as f:
    #                 reader = csv.DictReader(f)
    #                 student_count = sum(1 for _ in reader)
    #
    #         count_label = QLabel(f"{student_count} students")
    #         count_label.setStyleSheet("color: #6c757d; font-size: 9px;")
    #         layout.addWidget(count_label)
    #     except:
    #         pass
    #
    #     # Make the widget clickable
    #     widget.mousePressEvent = lambda event: self.open_class_from_widget(class_name, folder_name)
    #     widget.setCursor(Qt.PointingHandCursor)
    #
    #     return widget

    def open_class_from_widget(self, class_name, folder_name):
        self.main_window.open_class(class_name, folder_name)

    # def show_import_info(self):
    #     QMessageBox.information(
    #         self, "Import Feature",
    #         "Import functionality will be available in a future update!\n\n"
    #         "This feature will allow you to:\n"
    #         "• Import student lists from CSV files\n"
    #         "• Import class data from other systems\n"
    #         "• Bulk import student photos"
    #     )


class MainWindow(QMainWindow):
    def __init__(self):
        logging.info("Creating MainWindow...")
        super().__init__()
        self.setWindowTitle("ClassroomMaster Desktop - Seating Plan Manager")
        self.setGeometry(100, 100, 1200, 800)

        os.makedirs("classes", exist_ok=True)

        self.setup_ui()
        self.load_existing_classes()
        logging.info("MainWindow created successfully")

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        self.create_menu_bar()

        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_class_tab)

        # Add welcome tab as the first tab
        self.welcome_tab = WelcomeTab(self)
        self.tab_widget.addTab(self.welcome_tab, "🏠 Home")

        # Make the home tab non-closable
        self.tab_widget.tabBar().setTabButton(0, self.tab_widget.tabBar().RightSide, None)

        layout.addWidget(self.tab_widget)

        self.statusBar().showMessage("Welcome to ClassroomMaster - Ready to organize your classroom!")

    def create_menu_bar(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu('File')

        new_class_action = QAction('New Class', self)
        new_class_action.setShortcut('Ctrl+N')
        new_class_action.triggered.connect(self.new_class)
        file_menu.addAction(new_class_action)

        open_class_action = QAction('Open Class', self)
        open_class_action.setShortcut('Ctrl+O')
        open_class_action.triggered.connect(self.open_class_dialog)
        file_menu.addAction(open_class_action)

        file_menu.addSeparator()

        delete_class_action = QAction('Delete Class', self)
        delete_class_action.triggered.connect(self.delete_class_dialog)
        file_menu.addAction(delete_class_action)

        file_menu.addSeparator()

        save_all_action = QAction('Save All Classes', self)
        save_all_action.setShortcut('Ctrl+S')
        save_all_action.triggered.connect(self.save_all_classes)
        file_menu.addAction(save_all_action)

        file_menu.addSeparator()

        help_menu = menubar.addMenu('Help')

        user_guide_action = QAction('User Guide', self)
        user_guide_action.setShortcut('F1')
        user_guide_action.triggered.connect(self.show_user_guide)
        help_menu.addAction(user_guide_action)

        help_menu.addSeparator()

        exit_action = QAction('Exit', self)
        exit_action.setShortcut('Ctrl+Q')
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu.addSeparator()

        about_action = QAction('About', self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def new_class(self):
        try:
            dialog = NewClassDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                class_info = dialog.get_class_info()
                class_name = class_info['name']

                existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]
                if class_name in existing_classes:
                    QMessageBox.warning(self, "Warning", f"Class '{class_name}' is already open.")
                    return

                try:
                    class_tab = ClassTab(class_name)
                    class_tab.rows = class_info['rows']
                    class_tab.cols = class_info['cols']

                    if hasattr(class_tab, 'rows_spinbox') and hasattr(class_tab, 'cols_spinbox'):
                        class_tab.rows_spinbox.setValue(class_info['rows'])
                        class_tab.cols_spinbox.setValue(class_info['cols'])
                        class_tab.create_grid()

                    tab_index = self.tab_widget.addTab(class_tab, class_name)
                    self.tab_widget.setCurrentIndex(tab_index)

                    self.save_class_list()

                    self.statusBar().showMessage(f"Created new class: {class_name}")
                    self.welcome_tab.refresh_recent_classes()

                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to create class tab: {str(e)}")
                    logging.info(f"Class creation error: {e}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create new class: {str(e)}")
            logging.info(f"New class dialog error: {e}")

    def open_class_dialog(self):
        classes_dir = "classes"
        if not os.path.exists(classes_dir):
            QMessageBox.information(self, "Info", "No classes found.")
            return

        existing_classes = []
        class_list_file = os.path.join(classes_dir, "class_list.csv")

        if os.path.exists(class_list_file):
            try:
                with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        class_name = row.get('class_name', '')
                        folder_name = row.get('folder_name', class_name)
                        if class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                            existing_classes.append((class_name, folder_name))
            except:
                pass

        if not existing_classes:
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
                    existing_classes.append((display_name, item))

        if not existing_classes:
            QMessageBox.information(self, "Info", "No classes found.")
            return

        class_names = [name for name, folder in existing_classes]
        from PyQt5.QtWidgets import QInputDialog
        selected_name, ok = QInputDialog.getItem(
            self, "Open Class", "Select a class to open:",
            class_names, 0, False
        )

        if ok and selected_name:
            folder_name = selected_name
            for name, folder in existing_classes:
                if name == selected_name:
                    folder_name = folder
                    break

            self.open_class(selected_name, folder_name)

    def open_class(self, class_name, folder_name=None):
        if folder_name is None:
            folder_name = class_name

        existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]
        if class_name in existing_classes:
            for i in range(self.tab_widget.count()):
                if self.tab_widget.tabText(i) == class_name:
                    self.tab_widget.setCurrentIndex(i)
                    break
            return

        try:
            # Create ClassTab with the folder_name, which will be used to find the correct folder
            class_tab = ClassTab(folder_name)

            # If the class has a different display name in settings, use that
            display_name = class_tab.class_name if hasattr(class_tab, 'class_name') else class_name

            tab_index = self.tab_widget.addTab(class_tab, display_name)
            self.tab_widget.setCurrentIndex(tab_index)
            self.statusBar().showMessage(f"Opened class: {display_name}")

            # Refresh the welcome tab
            self.welcome_tab.refresh_recent_classes()

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open class '{class_name}': {str(e)}")

    def close_class_tab(self, index):
        # Don't allow closing the home tab
        if index == 0:
            return

        class_name = self.tab_widget.tabText(index)

        class_tab = self.tab_widget.widget(index)
        if class_tab and hasattr(class_tab, 'save_class_data'):  # Add this check
            class_tab.save_class_data()

        self.tab_widget.removeTab(index)
        self.statusBar().showMessage(f"Closed class: {class_name}")

        # Refresh the welcome tab to update recent classes
        self.welcome_tab.refresh_recent_classes()

    def delete_class_dialog(self):
        classes_dir = "classes"
        if not os.path.exists(classes_dir):
            QMessageBox.information(self, "Info", "No classes found to delete.")
            return

        existing_classes = []
        class_list_file = os.path.join(classes_dir, "class_list.csv")

        if os.path.exists(class_list_file):
            try:
                with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        class_name = row.get('class_name', '')
                        folder_name = row.get('folder_name', class_name)
                        if class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                            existing_classes.append((class_name, folder_name))
            except:
                pass

        if not existing_classes:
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
                    existing_classes.append((display_name, item))

        if not existing_classes:
            QMessageBox.information(self, "Info", "No classes found to delete.")
            return

        class_names = [name for name, folder in existing_classes]
        from PyQt5.QtWidgets import QInputDialog
        selected_name, ok = QInputDialog.getItem(
            self, "Delete Class", "Select a class to delete:",
            class_names, 0, False
        )

        if ok and selected_name:
            reply = QMessageBox.question(
                self, "Confirm Deletion",
                f"Are you sure you want to permanently delete the class '{selected_name}'?\n\nThis action cannot be undone.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )

            if reply == QMessageBox.Yes:
                try:
                    folder_name = selected_name
                    for name, folder in existing_classes:
                        if name == selected_name:
                            folder_name = folder
                            break

                    for i in range(self.tab_widget.count()):
                        if self.tab_widget.tabText(i) == selected_name:
                            self.tab_widget.removeTab(i)
                            break

                    class_folder = os.path.join(classes_dir, folder_name)
                    if os.path.exists(class_folder):
                        import shutil
                        shutil.rmtree(class_folder)

                    self.save_class_list()

                    QMessageBox.information(self, "Success", f"Class '{selected_name}' has been deleted.")
                    self.statusBar().showMessage(f"Deleted class: {selected_name}")
                    self.welcome_tab.refresh_recent_classes()

                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to delete class: {str(e)}")

    def save_all_classes(self):
        """Save all currently open classes"""
        saved_count = 0
        for i in range(self.tab_widget.count()):
            class_tab = self.tab_widget.widget(i)
            if class_tab and hasattr(class_tab, 'save_class_data'):  # Add this check
                class_tab.save_class_data()
                saved_count += 1

        self.statusBar().showMessage(f"Saved {saved_count} classes")
        if saved_count > 0:
            QMessageBox.information(self, "Success", f"Saved {saved_count} classes successfully.")

    def load_existing_classes(self):
        classes_dir = "classes"
        if os.path.exists(classes_dir):
            pass

    def save_class_list(self):
        try:
            classes_dir = "classes"
            class_list_file = os.path.join(classes_dir, "class_list.csv")

            existing_classes = []
            if os.path.exists(classes_dir):
                for item in os.listdir(classes_dir):
                    class_path = os.path.join(classes_dir, item)
                    if os.path.isdir(class_path) and item != "__pycache__":
                        settings_file = os.path.join(class_path, "settings.json")
                        actual_class_name = item

                        if os.path.exists(settings_file):
                            try:
                                with open(settings_file, 'r', encoding='utf-8') as f:
                                    settings = json.load(f)
                                    if 'class_name' in settings:
                                        actual_class_name = settings['class_name']
                            except:
                                pass

                        existing_classes.append((actual_class_name, item))

            with open(class_list_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['class_name', 'folder_name', 'created_date'])
                for class_name, folder_name in existing_classes:
                    writer.writerow([class_name, folder_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')])

        except Exception as e:
            logging.info(f"Error saving class list: {e}")

    def show_about(self):
        QMessageBox.about(self, "About ClassroomMaster Desktop",
                          """ClassroomMaster Desktop - Seating Plan Manager

 Version 1.0

 A desktop application for creating and managing classroom 
 seating plans.

 Features:
 • Create multiple classes with customizable grid layouts
 • Add students with photos and personal information
 • Drag-and-drop seat assignment
 • Auto photo assignment from folder
 • Random seating arrangement
 • Export seating plans to PDF
 • Save and load class data
 • Importing classes from existing HTML
 

 Created for teachers who need a simple, efficient way to manage 
 classroom seating arrangements.
 
 
 
 Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). 
 All rights reserved.
 Redistribution, modification, or commercial use without 
 explicit permission is strictly prohibited.
 """)

    def closeEvent(self, event):
        self.save_all_classes()
        event.accept()

    def import_class_from_html(self):
        """Import class from HTML file"""
        try:
            dialog = ImportClassDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                import_data = dialog.get_import_data()

                if not import_data:
                    QMessageBox.warning(self, "Warning", "No class data to import.")
                    return

                # Check if importing all classes
                if import_data.get('import_all', False):
                    self._import_all_classes(import_data['parser'])
                else:
                    # Original single class import
                    self._import_single_class(import_data)

        except ImportError:
            QMessageBox.critical(
                self, "Missing Dependency",
                "BeautifulSoup4 is required for HTML import.\n\n"
                "Please install it with: pip install beautifulsoup4"
            )
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"Failed to import class:\n{str(e)}")

    def _import_single_class(self, import_data):
        """Import a single class (original logic moved here)"""
        class_name = import_data['class_name']
        class_data = import_data['class_data']
        rows = import_data['rows']
        cols = import_data['cols']

        # Check if class already exists (use the updated logic from Issue 1)
        existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]

        # Also check saved classes on disk
        classes_dir = "classes"
        saved_classes = []
        if os.path.exists(classes_dir):
            class_list_file = os.path.join(classes_dir, "class_list.csv")
            if os.path.exists(class_list_file):
                try:
                    with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            saved_class_name = row.get('class_name', '')
                            folder_name = row.get('folder_name', saved_class_name)
                            if saved_class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                                saved_classes.append(saved_class_name)
                except:
                    pass

        # Check if class exists
        class_exists_in_tabs = class_name in existing_classes
        class_exists_on_disk = class_name in saved_classes

        if class_exists_in_tabs or class_exists_on_disk:
            if class_exists_on_disk and not class_exists_in_tabs:
                reply = QMessageBox.question(
                    self, "Class Already Exists",
                    f"Class '{class_name}' already exists on disk.\n\n"
                    f"Do you want to replace the existing class data?\n\n"
                    f"Warning: This will permanently delete the existing class data.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
            elif class_exists_in_tabs:
                reply = QMessageBox.question(
                    self, "Class Already Open",
                    f"Class '{class_name}' is currently open.\n\n"
                    f"Do you want to replace it with imported data?\n\n"
                    f"Warning: This will close the current tab and replace all data.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
                else:
                    # Close existing tab
                    for i in range(self.tab_widget.count()):
                        if self.tab_widget.tabText(i) == class_name:
                            self.tab_widget.removeTab(i)
                            break

        # Create and import the class
        self._create_imported_class(class_name, class_data, rows, cols)

    def _import_all_classes(self, parser):
        """Import all classes from the parser"""
        class_names = parser.get_class_names()

        if not class_names:
            QMessageBox.warning(self, "Warning", "No classes found to import.")
            return

        # Show confirmation dialog
        reply = QMessageBox.question(
            self, "Import All Classes",
            f"This will import {len(class_names)} classes:\n\n" +
            "\n".join([f"• {name}" for name in class_names[:10]]) +
            (f"\n... and {len(class_names) - 10} more" if len(class_names) > 10 else "") +
            f"\n\nAny existing classes with the same names will be replaced.\n\n"
            f"Continue with import?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.No:
            return

        # Import each class
        imported_count = 0
        failed_imports = []

        for class_name in class_names:
            try:
                class_data = parser.get_class_data(class_name)
                student_count = len(class_data["students"])
                rows, cols = parser.calculate_optimal_grid_size(student_count)

                # Close existing tab if open
                for i in range(self.tab_widget.count()):
                    if self.tab_widget.tabText(i) == class_name:
                        self.tab_widget.removeTab(i)
                        break

                # Create the class
                self._create_imported_class(class_name, class_data, rows, cols, show_success=False)
                imported_count += 1

            except Exception as e:
                failed_imports.append(f"{class_name}: {str(e)}")

        # Show results
        message = f"Successfully imported {imported_count} classes."
        if failed_imports:
            message += f"\n\nFailed to import {len(failed_imports)} classes:\n"
            message += "\n".join(failed_imports[:5])
            if len(failed_imports) > 5:
                message += f"\n... and {len(failed_imports) - 5} more"

        QMessageBox.information(self, "Import Complete", message)

        self.statusBar().showMessage(f"Imported {imported_count} classes")
        self.welcome_tab.refresh_recent_classes()

    def _create_imported_class(self, class_name, class_data, rows, cols, show_success=True):
        """Helper method to create an imported class"""
        # Create new class tab
        class_tab = ClassTab(class_name)
        class_tab.rows = rows
        class_tab.cols = cols

        # Update spinboxes and create grid
        if hasattr(class_tab, 'rows_spinbox') and hasattr(class_tab, 'cols_spinbox'):
            class_tab.rows_spinbox.setValue(rows)
            class_tab.cols_spinbox.setValue(cols)
            class_tab.create_grid()

        # Import students
        self._import_students_from_data(class_tab, class_data)

        # Add tab and switch to it
        tab_index = self.tab_widget.addTab(class_tab, class_name)
        self.tab_widget.setCurrentIndex(tab_index)

        # Save the class
        class_tab.save_class_data()
        self.save_class_list()

        if show_success:
            # Show success message
            student_count = len(class_data['students'])
            QMessageBox.information(
                self, "Import Successful",
                f"Successfully imported class '{class_name}' with {student_count} students.\n"
                f"Grid size: {rows} rows × {cols} columns"
            )

            self.statusBar().showMessage(f"Imported class: {class_name} ({student_count} students)")
            self.welcome_tab.refresh_recent_classes()

    def _import_students_from_data(self, class_tab, class_data):
        """Import students from parsed class data"""

        headers = class_data['headers']
        students_data = class_data['students']

        # Find relevant column indices
        surname_idx = self._find_column_index(headers, ['Surname', 'Last Name', 'lastname'])
        firstname_idx = self._find_column_index(headers,
                                                ['Forename (Firstname)', 'Forename', 'First Name', 'firstname'])
        preferred_idx = self._find_column_index(headers, ['Preferred Name', 'preferred_name'])  # Add this line
        photo_idx = self._find_column_index(headers, ['Photo Path', 'photo_path'])

        for student_row in students_data:
            # Extract student information
            surname = student_row[surname_idx] if surname_idx >= 0 and len(student_row) > surname_idx else ""
            firstname = student_row[firstname_idx] if firstname_idx >= 0 and len(student_row) > firstname_idx else ""
            preferred_name = student_row[preferred_idx] if preferred_idx >= 0 and len(
                student_row) > preferred_idx else ""  # Add this line
            photo_path = student_row[photo_idx] if photo_idx >= 0 and len(student_row) > photo_idx else ""

            # Clean up names
            surname = surname.strip()
            firstname = firstname.strip()
            preferred_name = preferred_name.strip()  # Add this line

            # Skip if both names are empty
            if not surname and not firstname:
                continue

            # Create student object
            student = Student(
                name=firstname,
                surname=surname,
                preferred_name=preferred_name,  # Add this line
                photo_path=photo_path
            )

            # Add to class
            class_tab.students[student.student_id] = student

        # Update the student list
        class_tab.update_student_list()

    def _find_column_index(self, headers, possible_names):
        """Find the index of a column by trying multiple possible names"""
        for i, header in enumerate(headers):
            header_clean = header.strip().lower()
            for name in possible_names:
                if name.lower() in header_clean or header_clean in name.lower():
                    return i
        return -1  # Not found

    def show_user_guide(self):
        """Show the user guide dialog"""
        help_dialog = HelpDialog(self)
        help_dialog.exec_()


def main():
    logging.info("Starting application...")
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("ClassroomMaster Desktop")
        app.setOrganizationName("Educational Tools")

        app.setStyle('Fusion')

        # Set a custom palette for a more modern look
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QPalette, QColor

        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(240, 240, 240))
        palette.setColor(QPalette.WindowText, Qt.black)
        palette.setColor(QPalette.Base, Qt.white)
        palette.setColor(QPalette.AlternateBase, QColor(245, 245, 245))
        app.setPalette(palette)

        logging.info("Creating main window...")
        window = MainWindow()

        logging.info("Showing window...")
        window.show()

        logging.info("Application window should now be visible!")
        logging.info("Entering event loop...")

        sys.exit(app.exec_())

    except Exception as e:
        logging.info(f"CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
