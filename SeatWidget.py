from PyQt5.QtWidgets import QApplication, QLabel, QFrame, QMenu
from PyQt5.QtCore import Qt, QMimeData, QRect, pyqtSignal
from PyQt5.QtGui import QDrag, QFont, QPainter, QPixmap

WIDTH, HEIGHT = 120, 100  # of a seat on the screen
STEP_WIDTH, STEP_HEIGHT = WIDTH // 2 + 2, HEIGHT // 2 + 2  # half a desk with half of the gap to the next one, see room.py
STUDENT_DRAG = "application/x-classroommaster-student"  # marks a drag that holds a student ID


def drag_student(source, student_id):
    """Drag a student from this widget to a seat. Returns when the mouse button is released."""
    data = QMimeData()
    data.setData(STUDENT_DRAG, student_id.encode("utf-8"))
    drag = QDrag(source)
    drag.setMimeData(data)
    drag.exec_(Qt.MoveAction)


def set_fitting_font(painter, text, rect, fonts, flags=Qt.AlignCenter | Qt.TextWordWrap):
    """Draw with the first of these fonts in which the text fits into the rectangle, or with the last one.

    Returns whether it fits.
    """
    for font in fonts:
        painter.setFont(font)
        needed = painter.fontMetrics().boundingRect(rect, flags, text)
        if needed.width() <= rect.width() and needed.height() <= rect.height():
            return True
    return False


class SeatWidget(QLabel):
    """One seat: shows its student and reports what the user does. ClassTab decides what happens then."""
    seat_clicked = pyqtSignal(int, int)          # row, col of the desk, see room.py
    student_dropped = pyqtSignal(str, int, int)  # student ID, row, col
    remove_requested = pyqtSignal(int, int)      # row, col

    def __init__(self, row, col, number, parent=None):
        super().__init__(parent)
        self.row = row
        self.col = col
        self.number = number  # what the user sees
        self.student = None
        self.selected = False
        self.has_photo = False
        self.press_position = None  # where the left button went down, until it is a click or a drag
        self.setFixedSize(WIDTH, HEIGHT)
        self.setFrameStyle(QFrame.Box)
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setAcceptDrops(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self.assign_student(None)

    # --- what the seat shows ---

    def assign_student(self, student):
        """Show this student, or an empty seat for None."""
        self.student = student
        photo = QPixmap(student.photo_path) if student and student.photo_path else QPixmap()
        self.has_photo = not photo.isNull()
        if self.has_photo:
            self.setPixmap(self.photo_with_name(photo))
        elif student:
            self.setText(self.name_in_lines())
        else:
            self.setText(f"Seat\n{self.number}")
        self.setToolTip(student.get_full_name() if student else "")
        self.update_style()

    def photo_with_name(self, photo):
        """One picture with the photo and the name below it. A long name gets two lines or a smaller font."""
        picture = QPixmap(118, 98)
        picture.fill(Qt.white)
        painter = QPainter(picture)
        scaled = photo.scaled(100, 65, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap((118 - scaled.width()) // 2, 5, scaled)

        fonts = []
        for size in range(11, 6, -1):
            font = QFont()
            font.setPixelSize(size)
            font.setBold(True)
            fonts.append(font)
        name = self.student.get_full_name()
        name_area = QRect(5, 71, 108, 25)  # stays clear of the edges, which the border of the seat covers
        set_fitting_font(painter, name, name_area, fonts)
        painter.setPen(Qt.black)
        painter.drawText(name_area, Qt.AlignCenter | Qt.TextWordWrap, name)
        painter.end()
        return picture

    def name_in_lines(self):
        name = self.student.get_full_name()
        if len(name) <= 12:
            return name
        words = name.split()
        return f"{words[0]}\n{' '.join(words[1:])}" if len(words) > 1 else f"{name[:12]}\n{name[12:]}"

    def set_selected(self, selected):
        if selected != self.selected:
            self.selected = selected
            self.update_style()

    def update_style(self):
        """Empty, taken and selected seats have different colours."""
        if self.selected:
            border, background, hover_border, hover_background = "3px solid #ff6b35", "#ffe5d9", "#ff6b35", "#ffd4c4"
        elif self.student:
            border, background, hover_border, hover_background = "2px solid #28a745", "#d4edda", "#007acc", "#c3e6cb"
        else:
            border, background, hover_border, hover_background = "2px solid #ccc", "#f9f9f9", "#007acc", "#e6f3ff"

        if self.has_photo:
            text = ""  # padding would cut off the edges of the picture
        elif self.student:
            text = "font-size: 9px; font-weight: bold; padding: 5px;"
        else:
            text = "font-size: 10px; padding: 5px;"

        self.setStyleSheet(f"""
            QLabel {{ border: {border}; border-radius: 5px; background-color: {background}; {text} }}
            QLabel:hover {{ border-color: {hover_border}; background-color: {hover_background}; }}
        """)

    # --- what the user does ---

    def mousePressEvent(self, event):
        self.press_position = event.pos() if event.button() == Qt.LeftButton else None

    def mouseMoveEvent(self, event):
        """With the button held down, moving the mouse a little starts to drag the student."""
        if self.student is None or self.press_position is None:
            return
        if (event.pos() - self.press_position).manhattanLength() >= QApplication.startDragDistance():
            self.press_position = None  # a drag is not a click
            drag_student(self, self.student.student_id)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.press_position is not None:
            self.press_position = None
            if self.rect().contains(event.pos()):
                self.seat_clicked.emit(self.row, self.col)

    def dragEnterEvent(self, event):
        """Accept only students. Text or files from other programs are ignored."""
        if event.mimeData().hasFormat(STUDENT_DRAG):
            event.acceptProposedAction()

    def dropEvent(self, event):
        student_id = bytes(event.mimeData().data(STUDENT_DRAG)).decode("utf-8")
        if student_id:
            event.acceptProposedAction()
            self.student_dropped.emit(student_id, self.row, self.col)

    def show_context_menu(self, position):
        if not self.student:
            return
        menu = QMenu(self)
        remove_action = menu.addAction("Remove from Seating Plan")
        if menu.exec_(self.mapToGlobal(position)) == remove_action:
            self.remove_student()
        menu.deleteLater()

    def remove_student(self):
        self.remove_requested.emit(self.row, self.col)
