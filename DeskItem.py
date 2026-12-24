from PyQt5.QtCore import QMimeData, QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QDrag, QPen
from PyQt5.QtWidgets import QGraphicsItem, QStyle

import room
from seat_layout import ScreenSeatLayout

SIDE = 120                # of a desk on the screen without zoom
STEP = SIDE // 2 + 2      # half a desk with half of the gap to the next one, see room.py
STUDENT_DRAG = "application/x-classroommaster-student"  # marks a drag that holds a student ID

# (width of the border, border, background, border and background under the mouse)
SELECTED = 3, "#ff6b35", "#ffe5d9", "#ff6b35", "#ffd4c4"
TAKEN = 2, "#28a745", "#d4edda", "#007acc", "#c3e6cb"
EMPTY = 2, "#bbbbbb", "#f9f9f9", "#007acc", "#e6f3ff"


def drag_student(source, student_id):
    """Drag a student from this widget to a desk. Returns when the mouse button is released."""
    data = QMimeData()
    data.setData(STUDENT_DRAG, student_id.encode("utf-8"))
    drag = QDrag(source)
    drag.setMimeData(data)
    drag.exec_(Qt.MoveAction)


class DeskItem(QGraphicsItem):
    """One desk on the canvas, with its student or its number. RoomView handles the mouse."""

    def __init__(self, place, angle=0):
        super().__init__()
        self.angle = 0
        self.shown_angle = 0  # another one than angle only while the user turns the desk
        self.number = 0  # what the user sees
        self.student_id = None  # None for an empty desk
        self.name = ""
        self.photo = None  # (QPixmap, its width divided by its height)
        self.highlighted = False  # is its student selected?
        self.contents = None  # where the name, photo or number goes; worked out when it is painted
        self.setAcceptHoverEvents(True)  # repaints when the mouse enters or leaves
        self.setTransformOriginPoint(self.boundingRect().center())
        self.put(place, angle)

    def put(self, place, angle):
        """Let the desk stand at this (row, col) and angle, see room.py."""
        self.place = place
        self.angle = angle
        self.show_at(place, angle)

    def show_at(self, place, angle):
        """Only show the desk there. It still belongs to its old place."""
        if angle != self.shown_angle:
            self.shown_angle = angle
            self.contents = None
        self.setRotation(angle)
        self.setPos(place[1] * STEP, place[0] * STEP)
        self.update()

    def set_number(self, number):
        if number != self.number:
            self.number = number
            self.contents = None
            self.update()

    def assign_student(self, student_id, student=None, photo=None):
        """Show this student, or an empty desk for None."""
        name = student.get_seat_name() if student else ""
        if bool(student_id) != bool(self.student_id) or name != self.name or photo is not self.photo:
            self.contents = None  # only then, because working it out takes a while
        self.student_id = student_id
        self.name = name
        self.photo = photo
        self.setToolTip(student.get_full_name() if student else "")
        self.update()

    def set_highlighted(self, highlighted):
        if highlighted != self.highlighted:
            self.highlighted = highlighted
            self.update()

    def is_in_the_air(self):
        """Is the user moving or turning it right now?"""
        return self.shown_angle != self.angle or self.pos() != QPointF(self.place[1] * STEP, self.place[0] * STEP)

    def look(self):
        if self.highlighted or self.isSelected():
            return SELECTED
        return TAKEN if self.student_id else EMPTY

    def boundingRect(self):
        return QRectF(0, 0, room.DESK * STEP, room.DESK * STEP)

    def paint(self, painter, option, widget=None):
        line, border, background, hover_border, hover_background = self.look()
        if option.state & QStyle.State_MouseOver:
            border, background = hover_border, hover_background
        painter.setPen(QPen(QColor(border), line))
        painter.setBrush(QColor(background))
        edge = 2 + line / 2
        painter.drawRoundedRect(self.boundingRect().adjusted(edge, edge, -edge, -edge), 5, 5)

        # Names and photos stay upright, also if the desk stands at an angle.
        painter.translate(self.boundingRect().center())
        painter.rotate(-self.shown_angle)
        if self.contents is None:
            layout = ScreenSeatLayout(0, 0, SIDE, self.shown_angle, 6)
            if self.student_id:
                self.contents = layout.place_name(painter, self.name, self.photo[1] if self.photo else None)
            else:
                self.contents = layout.place_number(painter, self.number)
        if self.contents is None:
            return
        if self.contents.photo_area:
            painter.drawPixmap(self.contents.photo_area, self.photo[0])
        painter.setPen(Qt.black if self.student_id else QColor("#777777"))
        self.contents.draw_text(painter)
