import math
from dataclasses import dataclass, field

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPen, QPolygonF

# In pixels on the screen: the handle has the same size at every zoom.
RADIUS = 10
REACH = 13     # it can be grabbed this far from its middle
DISTANCE = 24  # from the frame to the middle of the handle

COLOUR, IMPOSSIBLE = "#ff6b35", "#c0392b"


@dataclass
class RotateHandle:
    """The frame around the selected desks and the round arrow at it, which turns them. All places are in the scene."""
    middle: QPointF  # the desks turn around this point
    frame: QRectF    # as seen from the middle
    arm: float       # from the middle up to the arrow, below 0 if the arrow is under the frame
    zoom: float

    @classmethod
    def at(cls, middle, box, area, zoom):
        """The handle for desks in this box. It is above them, or below them if it would leave the visible area there."""
        distance, radius = DISTANCE / zoom, RADIUS / zoom
        above, below = middle.y() - box.top() + distance, middle.y() - box.bottom() - distance
        if not area.intersects(box) or box.top() - distance - radius >= area.top():
            arm = above
        elif box.bottom() + distance + radius <= area.bottom():
            arm = below
        else:  # no space on both sides, so it is on the desks
            arm = middle.y() - area.top() - radius
            if abs(arm) < distance:  # so close to the middle, nobody could turn anything with it
                arm = above
        return cls(middle, box.translated(-middle), arm, zoom)

    def is_hit(self, point):
        x, y = point.x() - self.middle.x(), point.y() - self.middle.y() + self.arm
        return math.hypot(x, y) * self.zoom <= REACH

    def paint(self, painter, degrees=0, is_possible=True):
        colour = QColor(COLOUR if is_possible else IMPOSSIBLE)
        painter.save()
        painter.translate(self.middle)
        painter.rotate(degrees)
        line = QPen(colour, 1.5)
        line.setCosmetic(True)  # as thin at every zoom
        painter.setPen(line)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(self.frame)
        edge = self.frame.top() if self.arm > 0 else self.frame.bottom()
        painter.drawLine(QPointF(0, edge), QPointF(0, -self.arm))

        painter.translate(0, -self.arm)
        painter.scale(1 / self.zoom, 1 / self.zoom)
        painter.setBrush(Qt.white)
        painter.drawEllipse(QPointF(0, 0), RADIUS, RADIUS)
        painter.setPen(QPen(colour, 2))
        painter.drawArc(QRectF(-5, -5, 10, 10), 20 * 16, 270 * 16)  # open at the lower right
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        painter.drawPolygon(QPolygonF([QPointF(1.5, -2), QPointF(8, -2), QPointF(5, 2.5)]))
        painter.restore()


@dataclass
class Turning:
    """What is known while the user drags the handle."""
    handle: RotateHandle
    desks: list            # DeskItem
    start: float           # where the mouse was at the beginning, see direction()
    centre: QPointF = field(init=False)
    degrees: int = 0       # how far the desks are turned on the screen
    has_turned: bool = False
    problem: str = ""      # why they cannot stay like this

    def __post_init__(self):
        self.centre = self.handle.middle


def direction(centre, point):
    """Degrees clockwise from the top. None if the point is so close that a tiny movement would change it a lot."""
    x, y = point.x() - centre.x(), point.y() - centre.y()
    return math.degrees(math.atan2(x, -y)) if math.hypot(x, y) > 5 else None
