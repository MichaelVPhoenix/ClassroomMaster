import math

from PyQt5.QtWidgets import QApplication, QLabel, QFrame, QMenu
from PyQt5.QtCore import Qt, QMimeData, QRect, QRectF, pyqtSignal
from PyQt5.QtGui import QColor, QDrag, QFont, QPainter, QPen, QPixmap, QRegion, QTransform

import room

WIDTH, HEIGHT = 120, 120  # of a seat on the screen: square, so that desks at an angle keep their shape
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
    # The row and col of a desk can be fractions, see room.py. As "int", Qt would cut them off.
    seat_clicked = pyqtSignal(object, object)          # row, col of the desk
    student_dropped = pyqtSignal(str, object, object)  # student ID, row, col
    remove_requested = pyqtSignal(object, object)      # row, col

    def __init__(self, row, col, number, parent=None, angle=0):
        super().__init__(parent)
        self.row = row
        self.col = col
        self.number = number  # what the user sees
        self.angle = angle
        self.student = None
        self.selected = False
        self.has_photo = False
        self.press_position = None  # where the left button went down, until it is a click or a drag
        side = math.ceil(WIDTH * room.spread(angle)) if angle else WIDTH
        self.setFixedSize(side, side)
        if angle:
            # The widget is the upright square around the desk. Its corners belong to the seats behind it.
            middle = QTransform().translate(side / 2, side / 2).rotate(angle)
            self.setMask(QRegion(middle.mapToPolygon(QRect(-WIDTH // 2 - 1, -HEIGHT // 2 - 1, WIDTH + 2, HEIGHT + 2))))
            self.setAttribute(Qt.WA_Hover)  # repaints when the mouse enters or leaves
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
            if self.angle:
                area = self.upright_area()
                self.setPixmap(self.photo_with_name(photo, area.width(), area.height(), 34, Qt.transparent))
            else:
                self.setPixmap(self.photo_with_name(photo, WIDTH - 2, HEIGHT - 2, 25, Qt.white))
        elif student:
            self.setText(self.name_in_lines())
        else:
            self.setText(f"Seat\n{self.number}")
        self.setToolTip(student.get_full_name() if student else "")
        self.update_style()

    def photo_with_name(self, photo, width, height, name_height, background):
        """One picture with the photo and the name below it. A long name gets two lines or a smaller font."""
        picture = QPixmap(width, height)
        picture.fill(background)
        painter = QPainter(picture)
        scaled = photo.scaled(width - 18, height - name_height - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap((width - scaled.width()) // 2, 5, scaled)

        fonts = []
        for size in range(11, 6, -1):
            font = QFont()
            font.setPixelSize(size)
            font.setBold(True)
            fonts.append(font)
        name = self.student.get_full_name()
        name_area = QRect(5, height - name_height - 2, width - 10, name_height)  # stays clear of the edges, which the border of the seat covers
        flags = Qt.AlignCenter | Qt.TextWordWrap
        if not set_fitting_font(painter, name, name_area, fonts, flags):
            flags |= Qt.TextWrapAnywhere  # a very long name: break it inside a word
        painter.setPen(Qt.black)
        painter.drawText(name_area, flags, name)
        painter.end()
        return picture

    def upright_area(self):
        """The largest upright square inside a desk at an angle, for the name or photo."""
        side = int(WIDTH / room.spread(self.angle)) - 6
        return QRect((self.width() - side) // 2, (self.height() - side) // 2, side, side)

    def paintEvent(self, event):
        """Qt can only draw upright labels. So a desk at an angle is drawn here, with its name upright."""
        if not self.angle:
            super().paintEvent(event)
            return
        line, border, background, hover_border, hover_background = self.look
        if self.underMouse():
            border, background = hover_border, hover_background
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.save()
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self.angle)
        painter.setPen(QPen(QColor(border), line))
        painter.setBrush(QColor(background))
        side = WIDTH - line
        painter.drawRoundedRect(QRectF(-side / 2, -side / 2, side, side), 5, 5)
        painter.restore()

        area = self.upright_area()
        if self.has_photo:
            painter.drawPixmap(area.topLeft(), self.pixmap())
        else:
            fonts = []
            for size in range(10, 6, -1):
                font = QFont()
                font.setPixelSize(size)
                font.setBold(self.student is not None)
                fonts.append(font)
            text = self.student.get_full_name() if self.student else self.text()
            flags = Qt.AlignCenter | Qt.TextWordWrap
            if not set_fitting_font(painter, text, area, fonts, flags):
                flags |= Qt.TextWrapAnywhere  # a very long name: break it inside a word
            painter.setPen(Qt.black)
            painter.drawText(area, flags, text)
        painter.end()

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
            line, border, background, hover_border, hover_background = 3, "#ff6b35", "#ffe5d9", "#ff6b35", "#ffd4c4"
        elif self.student:
            line, border, background, hover_border, hover_background = 2, "#28a745", "#d4edda", "#007acc", "#c3e6cb"
        else:
            line, border, background, hover_border, hover_background = 2, "#ccc", "#f9f9f9", "#007acc", "#e6f3ff"
        self.look = line, border, background, hover_border, hover_background
        if self.angle:
            self.update()  # see paintEvent()
            return

        if self.has_photo:
            text = ""  # padding would cut off the edges of the picture
        elif self.student:
            text = "font-size: 9px; font-weight: bold; padding: 5px;"
        else:
            text = "font-size: 10px; padding: 5px;"

        self.setStyleSheet(f"""
            QLabel {{ border: {line}px solid {border}; border-radius: 5px; background-color: {background}; {text} }}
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
            if (self.mask() if self.angle else self.rect()).contains(event.pos()):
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
