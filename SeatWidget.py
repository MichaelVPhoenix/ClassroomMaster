import os
import logging

from PyQt5.QtWidgets import (
                             QLabel, QFrame, QMenu, QAction)
from PyQt5.QtCore import Qt, pyqtSignal, QRect
from PyQt5.QtGui import QPixmap, QFont, QDragEnterEvent, QDropEvent, QPainter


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
            self.setToolTip(f"{student.get_full_name()}")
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
            self.setToolTip("")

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
